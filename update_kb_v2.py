"""Version the teaching thresholds and export the active graph as self-contained Cypher."""
from source_evidence import attach_evidence
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

def literal(value):
    if isinstance(value, dict):
        return "{" + ", ".join("`" + k + "`: " + literal(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(literal(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)

def export():
    docs = json.loads((DATA / "kb.json").read_text(encoding="utf8"))
    relations = json.loads((DATA / "relations.json").read_text(encoding="utf8"))
    source = "https://www.cdc.gov/diabetes/diabetes-testing/index.html"
    additions = [
        dict(id="K22", topic="Xét nghiệm", title="Ngưỡng HbA1c tham khảo",
             text="CDC nêu HbA1c dưới 5,7% thuộc mức bình thường, 5,7–6,4% thuộc tiền đái tháo đường và từ 6,5% thuộc ngưỡng đái tháo đường. Kết quả cá nhân cần nhân viên y tế đánh giá và xác nhận.",
             keys="ngưỡng hba1c a1c 6.5 tiền đái tháo đường", url=source, source="CDC"),
        dict(id="K23", topic="Xét nghiệm", title="Ngưỡng glucose phụ thuộc thời điểm đo",
             text="CDC nêu glucose lúc đói từ 126 mg/dL và glucose bất kỳ từ 200 mg/dL thuộc ngưỡng tham khảo đái tháo đường. Cần biết thời điểm đo và được nhân viên y tế xác nhận. Dataset không ghi thời điểm đo glucose.",
             keys="ngưỡng glucose lúc đói bất kỳ thời điểm đo đường huyết", url=source, source="CDC"),
        dict(id="K24", topic="Theo dõi", title="Sổ theo dõi tiểu đường khi tái khám",
             text="Mẫu sổ của CDC có chỗ ghi mục tiêu HbA1c, huyết áp và cholesterol. Với mỗi chỉ số, ghi ngày kiểm tra và kết quả tương ứng. Mang sổ đến buổi tái khám để cùng nhân viên y tế xem lại.",
             keys="sổ theo dõi tiểu đường tái khám ghi chép mục tiêu kết quả xét nghiệm",
             url="https://www.cdc.gov/diabetes/pdfs/library/Steps-care-record-508.pdf#page=1",
             source="CDC · My Diabetes Care Record · trang PDF 1 (trang in 5)", page=1),
        dict(id="K25", topic="Theo dõi", title="Phiếu kiểm tra khi tái khám",
             text="Ở trang thứ hai, mẫu sổ CDC dành các ô để ghi ngày và kết quả kiểm tra bàn chân, cân nặng, rà soát kế hoạch tự chăm sóc và danh sách thuốc. Người bệnh trao đổi với nhân viên y tế về lịch kiểm tra phù hợp.",
             keys="phiếu kiểm tra bàn chân cân nặng rà soát danh sách thuốc kế hoạch tự chăm sóc khi tái khám",
             url="https://www.cdc.gov/diabetes/pdfs/library/Steps-care-record-508.pdf#page=2",
             source="CDC · My Diabetes Care Record · trang PDF 2 (trang in 6)", page=2)
    ]
    docs = [d for d in docs if d["id"] not in {"K22", "K23", "K24", "K25"}] + additions
    relations = [r for r in relations if r["id"] not in {"K22", "K23", "K24", "K25"}] + [
        dict(id="K22", head="HbA1c", relation="Ngưỡng tham khảo", tail="HbA1c từ 6,5%", aliases=["nguong hba1c", "hba1c cao", "chi so hba1c"]),
        dict(id="K23", head="Glucose", relation="Ngưỡng theo thời điểm", tail="Lúc đói hoặc bất kỳ", aliases=["nguong glucose", "glucose luc doi", "glucose bat ky"]),
        dict(id="K24", head="Sổ theo dõi tiểu đường", relation="Ghi nhận",
             tail="Mục tiêu, ngày kiểm tra và kết quả", aliases=["so theo doi tieu duong", "so theo doi dai thao duong", "so tai kham"]),
        dict(id="K25", head="Phiếu kiểm tra khi tái khám", relation="Theo dõi",
             tail="Bàn chân, cân nặng, kế hoạch tự chăm sóc và thuốc",
             aliases=["phieu kiem tra", "ke hoach tu cham soc", "ra soat danh sach thuoc"])

    ]
    attach_evidence(docs)
    for name, rows in (("kb.json", docs), ("relations.json", relations)):
        (DATA / name).write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (DATA / "thresholds_v2.json").write_text(json.dumps(dict(version="cdc-testing-2024-v2",
        source=source, hba1c_diabetes=6.5, hba1c_prediabetes=5.7, glucose_fasting=126,
        glucose_random=200, professional_review=False), indent=2), encoding="utf8")
    text = """// DiaAgent v2 — dùng database Neo4j riêng cho Project 01.
// Chạy được bằng cypher-shell -f data/DB_diabet.cypher
CREATE CONSTRAINT p1_passage_id IF NOT EXISTS FOR (p:P1Passage) REQUIRE p.id IS UNIQUE;
CREATE CONSTRAINT p1_topic_name IF NOT EXISTS FOR (p:P1Topic) REQUIRE p.name IS UNIQUE;
CREATE CONSTRAINT p1_source_url IF NOT EXISTS FOR (p:P1Source) REQUIRE p.url IS UNIQUE;
CREATE CONSTRAINT p1_concept_name IF NOT EXISTS FOR (p:P1Concept) REQUIRE p.name IS UNIQUE;
"""
    text += "\nUNWIND " + literal(docs) + """ AS row
MERGE (p:P1Passage {id: row.id})
SET p.title=row.title, p.text=row.text, p.keys=row.keys, p.page=row.page, p.excerpt=row.excerpt, p.section=row.section, p.source_sha256=row.source_sha256
MERGE (t:P1Topic {name: row.topic})
MERGE (s:P1Source {url: row.url})
SET s.name=row.source
MERGE (p)-[:ABOUT]->(t)
MERGE (p)-[:FROM_SOURCE]->(s);
"""
    text += "\nUNWIND " + literal(relations) + """ AS row
MATCH (p:P1Passage {id: row.id})
MERGE (head:P1Concept {name: row.head})
MERGE (tail:P1Concept {name: row.tail})
MERGE (head)-[r:KNOWLEDGE_LINK {evidence_id: row.id}]->(tail)
SET r.kind=row.relation, r.aliases=row.aliases
MERGE (tail)-[:SUPPORTED_BY]->(p);
"""
    (DATA / "DB_diabet.cypher").write_text(text, encoding="utf8")
    (DATA / "kb_diabet.cypher").write_text(text, encoding="utf8")
    return len(docs), len(relations)

if __name__ == "__main__":
    print(export())

