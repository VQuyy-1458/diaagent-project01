"""Refresh three source headings and short extracts; map reviewed PDF passages to physical pages."""
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

DATA = Path(__file__).resolve().parent / "data"
WEB_IDS = ("K02", "K14", "K07")


class Sections(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tag = None
        self.heading = ""
        self.sections = []

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "p"):
            self.tag = tag
            self.parts = []

    def handle_data(self, text):
        if self.tag:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        text = " ".join("".join(self.parts).split())
        if tag == "h2":
            self.heading = text
        elif self.heading and len(text) > 45:
            self.sections.append((self.heading, text))
        self.tag = None


def refresh_web():
    docs = {d["id"]: d for d in json.loads((DATA / "kb.json").read_text("utf8"))}
    terms = {"K02": ("hba1c",), "K14": ("cai thuốc lá",), "K07": ("ăn", "dinh dưỡng")}
    cache = {}
    for key in WEB_IDS:
        url = docs[key]["url"]
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as response:
            html = response.read()
        parser = Sections()
        parser.feed(html.decode("utf8"))
        heading, paragraph = next((h, p) for h, p in parser.sections
                                  if any(term in h.casefold() for term in terms[key]))
        cache[key] = dict(url=url, section=heading, excerpt=" ".join(paragraph.split()[:18]),
                          source_sha256=hashlib.sha256(html).hexdigest())
    target = DATA / "web_evidence.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(cache, ensure_ascii=False, indent=2), "utf8")
    temporary.replace(target)


PDF_URL = "https://www.cdc.gov/diabetes/pdfs/library/Steps-care-record-508.pdf"
FIELD_NAMES = {"a1c": "HbA1c", "blood pressure": "huyết áp", "cholesterol": "cholesterol",
               "foot check": "bàn chân", "weight check": "cân nặng",
               "review self-care plan": "kế hoạch tự chăm sóc", "review medicines": "danh sách thuốc"}


def extract_pdf_records(path):
    """Parse goal rows and visit checklist labels from the CDC care-record form."""
    from pypdf import PdfReader
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    docs, edges = [], []
    for page, sheet in enumerate(PdfReader(path).pages, 1):
        text = " ".join(sheet.extract_text().split())
        goals = re.findall(r"My ([A-Za-z0-9 ]+?) Goal:", text)
        visit = re.search(r"OR REVIEW (?:DATE RESULTS )+(.+?) Exams, vaccines,", text)
        for key, labels in (("K24", goals), ("K25", (re.findall(
                r"\b[A-Z-]+(?: [A-Z-]+)*? (?:CHECK|PLAN|MEDICINES)\b", visit[1]) if visit else []))):
            if not labels:
                continue
            names = [FIELD_NAMES.get(label.lower(), label) for label in labels]
            values = ", ".join(names)
            if key == "K24":
                title, relation = "Sổ theo dõi tiểu đường khi tái khám", "Ghi nhận"
                excerpt = text[text.index("My Diabetes Care Record"):text.rindex("RESULT")+6]
                answer = f"Mẫu sổ CDC có ô ghi mục tiêu cho các chỉ số sau: {values}."
                if "DATE" in excerpt and "RESULT" in excerpt:
                    answer += " Với mỗi chỉ số, sổ có cột ngày kiểm tra và kết quả."
                if "Take this record with you" in excerpt:
                    answer += " CDC đề nghị mang sổ đến buổi khám."
                aliases = ["so theo doi tieu duong", "so theo doi dai thao duong", "so tai kham"]
            else:
                title, relation = "Phiếu kiểm tra khi tái khám", "Theo dõi"
                excerpt = visit[1]
                answer = f"Trong phần theo dõi mỗi lần khám, mẫu CDC liệt kê các mục: {values}."
                aliases = ["phieu kiem tra", "ke hoach tu cham soc", "ra soat danh sach thuoc"]
            printed = re.search(r" (\d+)$", text)
            citation = f"CDC · My Diabetes Care Record · trang PDF {page}"
            if printed:
                citation += f" (trang in {printed[1]})"
            docs.append(dict(id=key, topic="Theo dõi", title=title, text=answer,
                             keys=f"{title} {values}", url=f"{PDF_URL}#page={page}", source=citation,
                             page=page, excerpt=excerpt, source_sha256=digest, section="My Diabetes Care Record"))
            edges.append(dict(id=key, head=title, relation=relation, tail=values, aliases=aliases))
    if sorted(d["id"] for d in docs) != ["K24", "K25"]:
        raise ValueError("CDC form sections missing or ambiguous; check the source PDF.")
    return docs, edges


def attach_web_evidence(docs):
    web = json.loads((DATA / "web_evidence.json").read_text("utf8"))
    for d in docs:
        if d["id"] in web:
            item = web[d["id"]]
            if d["url"] != item["url"]:
                raise ValueError(f"Source mismatch: {d['id']}")
            d.update(item)


if __name__ == "__main__":
    refresh_web()
