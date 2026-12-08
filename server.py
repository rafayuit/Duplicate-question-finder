"""Web app: Flask JSON API + a single-page frontend in ./web.

Run:   python server.py          then open http://localhost:5000
       python server.py --port 8000 --data-dir data
"""
import argparse
import json
import os
import re
import threading

from flask import Flask, jsonify, request, send_from_directory

from dqf import storage
from dqf.evaluation import default_paths
from dqf.finder import DEFAULT_THRESHOLD, DuplicateFinder, InvalidInput, is_built
from dqf.text import normalize, stem

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


def segments(text, shared_terms):
    """Split text into [piece, is_shared_term] so the UI can highlight words safely."""
    terms = set(shared_terms)
    out = []
    for piece in re.split(r"(\s+)", text):
        norm = normalize(piece)
        hit = bool(norm) and any(stem(w) in terms for w in norm.split())
        if out and out[-1][1] == hit:
            out[-1][0] += piece
        else:
            out.append([piece, hit])
    return out


def create_app(data_dir=None, preload=False):
    app = Flask(__name__, static_folder=None)
    app.json.sort_keys = False  # keep query weights ordered by weight
    state = {"finder": None}
    lock = threading.Lock()  # one SQLite connection is shared, so serialise requests

    def finder():
        if state["finder"] is None:
            if not is_built(data_dir):
                return None
            state["finder"] = DuplicateFinder(data_dir)
        return state["finder"]

    def params():
        body = request.get_json(silent=True) or {}
        analyzer = body.get("analyzer", "word")
        if analyzer not in ("word", "char"):
            analyzer = "word"
        try:
            threshold = min(max(float(body.get("threshold", DEFAULT_THRESHOLD)), 0.0), 1.0)
        except (TypeError, ValueError):
            threshold = DEFAULT_THRESHOLD
        try:
            top_n = min(max(int(body.get("top_n", 10)), 1), 50)
        except (TypeError, ValueError):
            top_n = 10
        return body, analyzer, threshold, top_n

    if preload:
        finder()

    def not_ready():
        return jsonify(error="No dataset imported yet. Run: python scripts/import_data.py "
                             "data/raw/questions.csv"), 503

    # ---------------------------------------------------------------- pages
    @app.get("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html", max_age=0)

    @app.get("/static/<path:name>")
    def static_files(name):
        return send_from_directory(WEB_DIR, name, max_age=0)  # always serve the latest CSS/JS

    # ------------------------------------------------------------------ API
    @app.get("/api/stats")
    def stats():
        f = finder()
        if f is None:
            return not_ready()
        with lock:
            log = storage.last_import(f.con)
        return jsonify(questions=len(f.qids), trigrams=len(f.index.vocab),
                       default_threshold=DEFAULT_THRESHOLD, import_log=log)

    @app.post("/api/find")
    def find():
        f = finder()
        if f is None:
            return not_ready()
        body, analyzer, threshold, top_n = params()
        try:
            with lock:
                res = f.find(body.get("query"), top_n=top_n, threshold=threshold, analyzer=analyzer)
        except InvalidInput as e:
            return jsonify(error=str(e)), 400
        for r in res["results"]:
            terms = [t["term"] for t in r["shared_terms"]] if analyzer == "word" else []
            r["segments"] = segments(r["text"], terms)
        return jsonify(res)

    @app.post("/api/compare")
    def compare():
        f = finder()
        if f is None:
            return not_ready()
        body, analyzer, threshold, _ = params()
        try:
            with lock:
                res = f.compare(body.get("a"), body.get("b"), threshold=threshold, analyzer=analyzer)
        except InvalidInput as e:
            return jsonify(error=str(e)), 400
        return jsonify(res)

    @app.post("/api/compare_batch")
    def compare_batch():
        f = finder()
        if f is None:
            return not_ready()
        body, analyzer, threshold, _ = params()
        rows = []
        for pair in (body.get("pairs") or [])[:50]:
            a, b = (list(pair) + ["", ""])[:2] if isinstance(pair, (list, tuple)) else ("", "")
            try:
                with lock:
                    c = f.compare(a, b, threshold=threshold, analyzer=analyzer, save=False)
                rows.append({"a": c["a"], "b": c["b"], "cosine": c["cosine"],
                             "crosses_threshold": c["crosses_threshold"],
                             "exact_match": c["baseline_exact_match"]})
            except InvalidInput as e:
                rows.append({"a": a, "b": b, "error": str(e)})
        return jsonify(rows=rows)

    @app.get("/api/history")
    def history():
        f = finder()
        if f is None:
            return not_ready()
        with lock:
            items = storage.load_results(f.con, 40)
        slim = []
        for h in items:
            r = h["result"]
            if h["kind"] == "find":
                top = [{"qid": x["qid"], "text": x["text"], "cosine": x["cosine"],
                        "crosses_threshold": x["crosses_threshold"]} for x in r.get("results", [])[:5]]
                slim.append({**{k: h[k] for k in ("id", "ts", "kind", "query", "threshold")},
                             "analyzer": r.get("analyzer"), "top": top,
                             "n_dup": sum(x["crosses_threshold"] for x in r.get("results", []))})
            else:
                slim.append({**{k: h[k] for k in ("id", "ts", "kind", "query", "query2", "threshold")},
                             "analyzer": r.get("analyzer"), "cosine": r.get("cosine"),
                             "crosses_threshold": r.get("crosses_threshold")})
        return jsonify(items=slim)

    @app.get("/api/evaluation")
    def evaluation():
        path = os.path.join(default_paths()[1], "evaluation.json")
        if not os.path.exists(path):
            return jsonify(error="Run python scripts/evaluate.py first."), 404
        with open(path, encoding="utf-8") as fh:
            return jsonify(json.load(fh))

    @app.get("/api/questions")
    def questions():
        f = finder()
        if f is None:
            return not_ready()
        qid = request.args.get("qid", "").strip()
        with lock:
            if qid:
                if not qid.isdigit():
                    return jsonify(error="qid must be a number"), 400
                found = storage.get_questions(f.con, [int(qid)])
                rows = [{"qid": int(qid), "original_text": found[int(qid)]}] if found else []
            else:
                rows = [{"qid": q, "original_text": t, "norm_text": n} for q, t, n in f.con.execute(
                    "SELECT qid, original_text, norm_text FROM questions LIMIT 50")]
        return jsonify(rows=rows)

    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to accept connections from other machines")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--open", action="store_true", help="open the app in the default browser")
    args = ap.parse_args()
    print("Loading saved index (a few seconds) ...")
    application = create_app(args.data_dir, preload=True)
    url = f"http://localhost:{args.port}"
    print(f"\n  App is running:  {url}\n  (keep this window open; press Ctrl+C to stop)\n")
    if args.open:
        import webbrowser
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    application.run(host=args.host, port=args.port, debug=False, threaded=True)
