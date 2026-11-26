"""Refresh three source headings and short extracts; map reviewed PDF passages to physical pages."""
import hashlib
import json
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


def attach_evidence(docs):
    from pypdf import PdfReader
    path = DATA / "Steps-care-record-508.pdf"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    pages = [" ".join(p.extract_text().split()) for p in PdfReader(path).pages]
    web = json.loads((DATA / "web_evidence.json").read_text("utf8"))
    anchors = {"K24": ("Write down goals", "A1C TEST RESULT", "CHOLESTEROL TEST RESULT"),
               "K25": ("FOOT CHECK", "REVIEW SELF-CARE PLAN", "REVIEW MEDICINES")}
    for d in docs:
        key = d["id"]
        if key in web:
            if d["url"] != web[key]["url"]:
                raise ValueError(f"Source mismatch: {key}")
            d.update(web[key])
        if key in anchors:
            first, middle, last = anchors[key]
            matches = [(i, t) for i, t in enumerate(pages, 1) if all(x in t for x in anchors[key])]
            if len(matches) != 1:
                raise ValueError(f"Cannot locate reviewed evidence for {key}")
            page, text = matches[0]
            d.update(page=page, source_sha256=digest,
                     excerpt=text[text.index(first):text.index(last)+len(last)],
                     section="My Diabetes Care Record", url=d["url"].split("#")[0]+f"#page={page}")


if __name__ == "__main__":
    refresh_web()
