"""Project 01 demo. Forms are request-local and the app does not store submissions."""
from html import escape
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from agents import FAQ, read
from mas_v2 import CoordinatorV2 as Coordinator, MODEL_VERSION, VERSION
from v2_ui import report_details, monitoring_page
from large_model import CATEGORIES, FIELDS

if __name__ == "__main__" and os.getenv("RENDER") == "true" and not os.getenv("NEO4J_URI"):
    from render_start import install_signal_handler, serve
    install_signal_handler()
    raise SystemExit(serve())

def initialize_engine():
    if os.getenv("RENDER") != "true" and os.getenv("DIAAGENT_STARTING_DB") != "1":
        return Coordinator()
    # Render uses TCP readiness. Bind the port only after reading the graph.
    deadline = time.monotonic() + 360
    while True:
        try:
            return Coordinator(require_neo4j=True)
        except Exception as error:
            if time.monotonic() >= deadline:
                raise RuntimeError("Neo4j initialization timed out") from error
            print(f"Waiting for Neo4j ({type(error).__name__})", flush=True)
            time.sleep(3)


engine = initialize_engine()

stats = read("results/large_metrics.json")
ROOT = Path(__file__).resolve().parent
CSS = (ROOT/"style.css").read_text(encoding="utf-8")
INTERFACE = (ROOT/"interface.js").read_text(encoding="utf-8")
DEMO = dict(zip(FIELDS, ["Female","54","0","0","No Info","27.32","6.6","140"]))
LABELS = ["Giới tính", "Tuổi", "Tăng huyết áp (0/1)", "Bệnh tim (0/1)", "Tiền sử hút thuốc",
          "BMI · kg/m²", "HbA1c · % (tùy chọn)", "Glucose máu · mg/dL (tùy chọn)"]
OPTIONS = {"Female":"Nữ","Male":"Nam","No Info":"Không có thông tin","never":"Chưa từng",
           "current":"Đang hút","former":"Đã bỏ","ever":"Từng hút","not current":"Hiện không hút"}


def profile_input(field, label, value):
    if field not in CATEGORIES:
        return f'<label>{label}<input type="text" inputmode="decimal" name="{field}" value="{escape(value)}"></label>'
    choices = "".join(f'<option value="{option}" {"selected" if option==value else ""}>{OPTIONS[option]}</option>'
                      for option in CATEGORIES[field])
    return f'<label>{label}<select name="{field}">{choices}</select></label>'



def page(title, description, content):
    return f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | DiaAgent</title><style>{CSS}</style><script src="/interface.js" defer></script><body>
<header><a class="brand" href="/">DiaAgent <small>PROJECT 01 · V3</small></a>
<nav><a href="/">Phân tích</a><a href="/tri-thuc">Hỏi đáp</a><a href="/faq">FAQ</a><a href="/tra-cuu">Tra cứu</a><a href="/thuc-nghiem">Thực nghiệm</a><a href="/giam-sat">Giám sát</a><button type="button" id="theme" aria-pressed="false">Sáng / tối</button></nav></header>
<main><div class="hero"><div class="eyebrow">PHÁT TRIỂN CÁC HỆ THỐNG THÔNG MINH</div>
<h1>{title}</h1><p>{description}</p></div>
<div class="notice">Bản demo học thuật dùng hồ sơ giả định. Kết quả mô hình chỉ phục vụ minh họa và không thay thế đánh giá y tế.</div>
{content}<footer>PTIT · Project 01 &nbsp; / &nbsp; Nguồn tri thức: {engine.backend}</footer></main></body></html>"""


def evidence(hits):
    items = []
    for hit in hits:
        path = hit.get("path")
        graph = f'<p class="graph-path">{escape(" → ".join(path))}</p>' if path else ""
        if hit.get("excerpt"):
            graph += f'<p><strong>Đoạn trong tài liệu gốc</strong><br>{escape(hit["excerpt"])}</p>'
        if hit.get("graph_read") == "cypher":
            graph += f'<p>Neo4j · {escape(hit["id"])} → FROM_SOURCE → {escape(hit["source"])}</p>'
        if hit["id"] == "K24" and engine.knowledge.driver:
            graph += '<p><a href="/do-thi/k24">Xem đường đi bằng Cypher</a></p>'
        items.append(f'<li><a href="{escape(hit["url"])}" rel="noreferrer">'
                     f'{hit["id"]} · {escape(hit["title"])}</a><br><small>{escape(hit["source"])}</small>'
                     f'<details><summary>Xem bằng chứng</summary>{graph}<p>{escape(hit["text"])}</p></details></li>')
    return "".join(items)


def graph_demo():
    query = (ROOT / "data/demo_k24.cypher").read_text("utf8").strip().rstrip(";")
    driver = engine.knowledge.driver
    if driver is None:
        return page("Đồ thị bằng chứng K24", "Neo4j chưa kết nối.", "")
    rows, _, _ = driver.execute_query(query, database_=os.getenv("NEO4J_DATABASE", "neo4j"))
    cards = []
    for row in rows:
        path = row["path"]
        nodes = list(path.nodes)
        labels = [nodes[0]["name"], nodes[1]["name"], nodes[2]["id"], nodes[3]["name"]]
        steps = []
        for i, label in enumerate(labels):
            rel = path.relationships[i].type if i < len(path.relationships) else ""
            steps.append(f"<li><strong>{escape(label)}</strong><br><small>{escape(rel)}</small></li>")
        cards.append('<ol class="architecture-steps">' + "".join(steps) + "</ol>"
                     + f'<p><a href="{escape(row["source"])}">Mở trang PDF {row["page"]} của CDC</a></p>'
                     + f'<p>{escape(row["excerpt"])}</p>')
    return page("Đồ thị bằng chứng K24", "Kết quả truy vấn trực tiếp trong Neo4j.",
                '<section class="panel"><h2>Đường đi đến nguồn</h2>' + "".join(cards)
                + '<h3>Truy vấn Cypher</h3><pre style="white-space:pre-wrap">' + escape(query) + "</pre></section>")


def architecture_overview():
    backend = escape(engine.backend)
    return f"""<section class="panel architecture" aria-label="Kiến trúc Project 01">
    <div class="architecture-heading"><h2>Kiến trúc Project 01</h2>
    <span class="backend">Kho tri thức · {backend}</span></div>
    <ol class="architecture-steps">
      <li><b>01 · Dữ liệu và học sâu</b><span>Kaggle → MLP → dự đoán và phân loại</span></li>
      <li><b>02 · Điều phối</b><span>Data → dự đoán → luật → giải thích</span></li>
      <li><b>03 · Tri thức và trợ giúp</b><span>Long Châu + CDC → {backend} → BM25, đồ thị, RRF</span></li>
    </ol></section>"""


def analysis(values=None):
    fields = values if values is not None else dict(DEMO,scope=True)
    inputs = "".join(profile_input(key,label,str(fields.get(key,""))) for key,label in zip(FIELDS,LABELS))
    checks = "".join(f'<label class="check"><input type="checkbox" name="{k}" {"checked" if fields.get(k) else ""}> {label}</label>'
                     for k,label in [("scope","Hồ sơ giả định dùng để minh họa mô hình"),
                                     ("active","Có vận động thường xuyên"),
                                     ("urgent","Có dấu hiệu nghiêm trọng như khó thở hoặc nôn liên tục")])
    panel = '<div class="panel"><span class="tag">LUỒNG AGENT</span><h2>Kết quả phân tích</h2><p>Chạy hồ sơ demo để xem điểm mô hình, luật được kích hoạt và nguồn trích dẫn.</p></div>'
    if values is not None:
        try:
            result = engine.run(fields)
            p = result["prediction"]
            score = (f'<div class="prediction-pair">'
                     f'<div><span>Dự đoán MLP</span><strong>{p["score"]:.1%}</strong><small>{'Đủ xét nghiệm' if result["model_name"]=="full" else 'Sàng lọc thiếu xét nghiệm'}</small></div>'
                     f'<div><span>Phân loại</span><strong>Lớp {p["label"]}</strong><small>Ngưỡng {p["threshold"]:.2f}</small></div>'
                     f'</div>' if p else "")
            comparison = ""
            if p and fields.get("compare_value"):
                try:
                    before, after = engine.compare(fields, fields.get("compare_field"), fields["compare_value"])
                    delta = (after["score"] - before["score"]) * 100
                    comparison = (f'<aside class="comparison"><h3>So sánh giả định</h3><p>{before["score"]:.1%}'
                                  f' → {after["score"]:.1%} ({delta:+.1f} điểm phần trăm), lớp '
                                  f'{before["label"]} → {after["label"]}. Các trường khác giữ nguyên.</p>'
                                  f'<small>Phản ứng của mô hình với đầu vào giả định.</small></aside>')
                except ValueError as exc:
                    comparison = f'<p class="notice">{escape(str(exc))}</p>'
            explanation = ""
            if result.get("effects"):
                rows = "".join(f"<li>{escape(field)}: {effect * 100:+.1f} điểm phần trăm</li>"
                               for field, effect in result["effects"][:5])
                explanation = (f'<details open><summary>Độ nhạy từng biến</summary>'
                               f'<p>Thay riêng từng biến bằng giá trị tham chiếu từ tập train. '
                               f'Tối đa năm đóng góp lớn nhất theo trị tuyệt đối.</p>'
                               f'<ul>{rows}</ul><small>Chênh lệch điểm khi thay một biến. Các chênh lệch này không cộng thành điểm dự đoán.</small></details>')
            imputed = ", ".join(result.get("imputed", []))
            panel = (f'<div class="panel {"alert" if result["rule"]=="R0" else ""}"><span class="tag">LUẬT {result["rule"]}</span>'
                     f'<h2>{result["topic"] or "Kết quả kiểm tra hồ sơ"}</h2>{score}{report_details(result)}{comparison}{explanation}<p>{escape(result["answer"])}</p>'
                     + (f'<p><small>Biến điền trung vị: {escape(imputed)}</small></p>' if imputed else "")
                     + f'<ul>{evidence(result["evidence"])}</ul><hr><h3>Vết điều phối</h3>'
                     + '<div class="flow">' + "".join(f'<span>{a}</span>' for a in result["trace"]) + '</div></div>')
        except ValueError as error:
            panel = f'<div class="panel alert" role="alert"><h2>Kiểm tra dữ liệu</h2><p>{escape(str(error))}</p></div>'
    explain = ('<label class="check"><input type="checkbox" name="explain" '
               f'{"checked" if fields.get("explain") else ""}> Giải thích đóng góp của các biến</label>')
    selected = " selected" if fields.get("compare_field") == "bmi" else ""
    value = escape(fields.get("compare_value", ""))
    what_if = ('<details class="what-if"><summary>Thử một giá trị giả định</summary>'
               '<label>Trường so sánh<select name="compare_field"><option value="blood_glucose_level">Glucose máu</option>'
               f'<option value="bmi"{selected}>BMI</option></select></label>'
               f'<label>Giá trị giả định<input name="compare_value" inputmode="decimal" value="{value}"></label></details>')
    return page("Hệ đa agent hỗ trợ đái tháo đường","DiaAgent v3 kết hợp mô hình, cờ luật, bằng chứng và giám sát từng lượt.",
                f'{architecture_overview()}<div class="columns"><form class="panel" method="post"><span class="tag">HỒ SƠ GIẢ ĐỊNH</span><h2>Dữ liệu đầu vào</h2>'
                f'<div class="fields">{inputs}</div>'
                '<label>Thời điểm đo glucose<select name="glucose_timing"><option value="unknown">Chưa rõ</option>'
                f'<option value="fasting" {"selected" if fields.get("glucose_timing")=="fasting" else ""}>Lúc đói</option>'
                f'<option value="random" {"selected" if fields.get("glucose_timing")=="random" else ""}>Bất kỳ</option></select></label>'
                f'<label>Câu hỏi kèm hồ sơ<input name="question" maxlength="600" value="{escape(str(fields.get("question","")))}"></label>'
                f'{checks}{explain}{what_if}<button>Chạy phân tích</button></form>{panel}</div>')


def knowledge(values=None):
    question = values.get("question", "") if values else ""
    answer = ""
    if question.strip():
        context = values.get("context", "")
        result=engine.assess(question=question, allow_external=values.get("external")=="on", context=context)
        message, hits, mode=result["answer"],result["evidence"],result["answer_mode"]
        if any(f["id"] in ("R00","R01") for f in result["flags"]):
            mode="Luật an toàn"
        elif question in FAQ:
            mode="FAQ"
        context = hits[0]["id"] if hits and mode != "Luật an toàn" else ""
        answer = (f'<article id="current-answer" data-context="{context}"><h2>{"Phản hồi có nguồn" if hits else "Phản hồi"}</h2>'
                  f'<p><small>{escape(mode)}</small></p><p class="answer-text" style="white-space:pre-line">{escape(message)}</p>'
                  f'<ul>{evidence(hits)}</ul>{report_details(result)}</article>')
    consent = ""
    if os.getenv("GEMINI_API_KEY"):
        consent = ('<label class="check"><input type="checkbox" name="external"> '
                   'Dùng Gemini để diễn giải. Chỉ nhập câu hỏi kiến thức chung.</label>')
    return page("Hỏi đáp tri thức", "Hỏi bằng tiếng Việt. Tra cứu kiến thức từ Nhà thuốc FPT Long Châu và CDC, có liên kết tới trang tài liệu.",
                f'<div class="panel"><form id="knowledge-form" action="/tri-thuc" method="post">'
                f'<label>Câu hỏi<input name="question" maxlength="300" list="sample-questions" required value="{escape(question)}" '
                f'placeholder="Ví dụ: Xét nghiệm HbA1c phản ánh bao lâu?"></label>'
                '<datalist id="sample-questions"><option value="Tiền đái tháo đường là gì?"></option>'
                '<option value="Xét nghiệm HbA1c phản ánh bao lâu?"></option><option value="Hạ đường huyết có biểu hiện gì?"></option>'
                '<option value="Người đái tháo đường nên chọn thực phẩm nào?"></option><option value="Metformin là thuốc gì?"></option></datalist>'
                f'{consent}<button type="submit">Tra cứu</button></form><p id="chat-status" role="status"></p>'
                f'<div id="answer-slot">{answer}</div></div>'
                '<details class="panel"><summary>Lịch sử hỏi đáp trên trình duyệt</summary>'
                '<p>Giữ tối đa 12 lượt trên trình duyệt này.</p><div id="conversation"></div>'
                '<button id="export-chat" type="button">Xuất hội thoại</button> '
                '<button id="clear-chat" type="button">Xóa hội thoại</button></details>')


def faq_page():
    docs = {doc["id"]: doc for doc in engine.kb.docs}
    cards = "".join(f'<details class="panel"><summary>{escape(question)}</summary>'
                    f'<p>{escape(docs[id_]["text"])}</p><ul>{evidence([docs[id_]])}</ul></details>'
                    for question,id_ in FAQ.items() if id_ in docs)
    return page("Câu hỏi thường gặp", "Mở một câu để xem đáp án đã biên soạn và nguồn.", cards)


def search_page(query, topic):
    topics = sorted({doc["topic"] for doc in engine.kb.docs})
    topic = topic if topic in topics else ""
    options = '<option value="">Tất cả chủ đề</option>' + "".join(
        f'<option {"selected" if item == topic else ""}>{escape(item)}</option>' for item in topics)
    hits = engine.kb.retrieve(query, topic or None) if query.strip() else [
        dict(doc, path=[edge["head"], edge["relation"], edge["tail"]]) if
        (edge := engine.kb.relations.get(doc["id"])) else doc
        for doc in engine.kb.docs if not topic or doc["topic"] == topic
    ]
    return page("Tra cứu kho tri thức", f"{len(engine.kb.docs)} đoạn nguồn · {engine.backend}",
                f'<div class="panel"><form action="/tra-cuu" method="get"><label>Từ khóa'
                f'<input name="q" maxlength="300" value="{escape(query)}"></label>'
                f'<label>Chủ đề<select name="topic">{options}</select></label><button>Tìm nguồn</button></form>'
                f'<h2>{len(hits)} kết quả</h2><ul>{evidence(hits)}</ul></div>')


def experiments():
    rows = "".join(f'<tr><th>{name}</th>'+ "".join(f'<td>{m[k]:.3f}</td>' for k in
                   ["auc","ap","f1","brier","threshold"])+'</tr>' for name,m in stats["models"].items())
    return page("Kết quả thực nghiệm","Diabetes Prediction Dataset",f"""
        <section class="panel"><h2>Đánh giá trên {stats['split'][2]:,} mẫu test</h2>
        <p>{stats['raw']:,} dòng gốc · {stats['clean']:,} dòng sau làm sạch.</p>
        <div class="table"><table><tr><th>MLP</th><th>ROC-AUC</th><th>AP</th><th>F1</th><th>Brier</th><th>Ngưỡng</th></tr>
        {rows}</table></div><p>full dùng đủ hai xét nghiệm. screening dùng sáu trường còn lại.</p></section>""" + v2_experiments())

def v2_experiments():
    evaluation=read("results/v2_evaluation.json")
    rows="".join(f'<tr><th>{escape(name)}</th><td>{m["hit1"]:.1%}</td><td>{m["hit3"]:.1%}</td></tr>' for name,m in evaluation["retrieval"].items())
    return (f'<section class="panel"><h2>Đánh giá truy xuất v2</h2><p>40 câu thử trên cùng kho nguồn. Tập kiểm thử nội bộ.</p>'
            '<div class="table"><table><tr><th>Cách tìm kiếm</th><th>Hit@1</th><th>Hit@3</th></tr>'+rows+'</table></div>'
            f'<p>{evaluation["checks"]} kiểm tra tích hợp đã qua, gồm 6 lượt gây lỗi ở dự đoán, truy xuất và giải thích.</p></section>')


class Handler(BaseHTTPRequestHandler):
    def respond(self, data, kind="text/html; charset=utf-8", status=200):
        payload = data.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        request = urlsplit(self.path)
        path = request.path
        if path == "/interface.js":
            return self.respond(INTERFACE, "text/javascript; charset=utf-8")
        if path in ("/health", "/api/health"):
            return self.respond(json.dumps({"status": "ok", "version": VERSION, "model_version": MODEL_VERSION,
                                "knowledge_backend": engine.backend,
                                "degraded": engine.backend != "Neo4j"}), "application/json")
        if path=="/api/agents":
            return self.respond(json.dumps(engine.contracts(),ensure_ascii=False),"application/json")
        if path=="/api/model-card":
            return self.respond(json.dumps(read("results/model_card_v2.json"),ensure_ascii=False),"application/json")
        if path=="/api/metrics":
            return self.respond(json.dumps(engine.monitor.metrics()),"application/json")
        if path.startswith("/api/trace/"):
            record=engine.monitor.trace(path.rsplit("/",1)[-1])
            return self.respond(json.dumps(record or {"error":"Không tìm thấy mã lượt."},ensure_ascii=False),
                                "application/json",200 if record else 404)
        if path == "/do-thi/k24":
            try:
                return self.respond(graph_demo())
            except Exception:
                return self.respond("Neo4j tạm thời chưa trả kết quả.", "text/plain; charset=utf-8", 503)
        if path == "/tra-cuu":
            try:
                params = parse_qs(request.query, max_num_fields=8)
            except ValueError:
                return self.respond("Bộ lọc không hợp lệ.", "text/plain; charset=utf-8", 400)
            return self.respond(search_page(params.get("q", [""])[0][:300], params.get("topic", [""])[0]))
        pages = {"/":analysis,"/tri-thuc":knowledge,"/faq":faq_page,"/thuc-nghiem":experiments, "/giam-sat":lambda: monitoring_page(page,engine)}
        if path not in pages:
            return self.respond("Không tìm thấy trang.","text/plain; charset=utf-8",404)
        self.respond(pages[path]())

    def do_POST(self):
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            return self.api_post(path)
        try:
            size = int(self.headers.get("Content-Length",0))
            if not 0<size<=8192:
                raise ValueError
            fields = {k:v[-1] for k,v in parse_qs(self.rfile.read(size).decode("utf-8"),
                                                  keep_blank_values=True,max_num_fields=20).items()}
        except ValueError:
            return self.respond("Dữ liệu biểu mẫu không hợp lệ.","text/plain; charset=utf-8",400)
        if path=="/":
            self.respond(analysis(fields))
        elif path=="/tri-thuc":
            fields["question"] = fields.get("question","")[:300]
            self.respond(knowledge(fields))
        else:
            self.respond("Không tìm thấy trang.","text/plain; charset=utf-8",404)


    def api_post(self, path):
        if path not in ("/api/assess","/api/ask","/api/simulate"):
            return self.respond('{"error":"Unknown endpoint"}',"application/json",404)
        try:
            if self.headers.get_content_type() != "application/json":
                raise ValueError("API yêu cầu application/json.")
            size=int(self.headers.get("Content-Length",0))
            if not 0 < size <= 32768:
                raise ValueError("Kích thước JSON không hợp lệ.")
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict):
                raise ValueError("Body cần là object.")
            if path=="/api/simulate":
                seed=body.get("seed",42)
                if isinstance(seed,bool) or not isinstance(seed,int):
                    raise ValueError("seed phải là số nguyên.")
                result=engine.rl.process(seed=seed,episodes=body.get("episodes",3000))
            else:
                profile=body.get("profile") if path=="/api/assess" else None
                if path=="/api/assess" and not isinstance(profile,dict):
                    raise ValueError("Cần object profile.")
                result=engine.assess(profile,body.get("question",""),context=body.get("context",""),
                                     allow_external=False)
            status=422 if result.get("status")=="invalid" else 200
            self.respond(json.dumps(result,ensure_ascii=False,allow_nan=False),"application/json",status)
        except (ValueError,TypeError,UnicodeDecodeError) as error:
            self.respond(json.dumps({"error":str(error)},ensure_ascii=False),"application/json",400)


if __name__=="__main__":
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8000"))),Handler).serve_forever()

