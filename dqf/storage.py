"""SQLite persistence: imported questions, pairs, import log and saved results.

Everything the app needs after a restart lives in DATA_DIR (default ./data).
"""
import json
import os
import sqlite3
import time

DEFAULT_DATA_DIR = os.environ.get(
    "DQF_DATA_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    qid INTEGER PRIMARY KEY,          -- id from the Kaggle file (qid1 / qid2)
    original_text TEXT NOT NULL,      -- text exactly as in the CSV
    norm_text TEXT NOT NULL           -- lower-cased, punctuation removed
);
CREATE TABLE IF NOT EXISTS pairs (
    pair_id INTEGER PRIMARY KEY,      -- 'id' column of the Kaggle file
    qid1 INTEGER NOT NULL,
    qid2 INTEGER NOT NULL,
    is_duplicate INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS import_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, source_file TEXT, rows_read INTEGER, question_slots INTEGER,
    accepted INTEGER, skipped_blank INTEGER, skipped_duplicate INTEGER,
    skipped_bad_row INTEGER, pairs_kept INTEGER
);
CREATE TABLE IF NOT EXISTS searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, kind TEXT, query TEXT, query2 TEXT, threshold REAL, result_json TEXT
);
"""


def db_path(data_dir=None):
    return os.path.join(data_dir or DEFAULT_DATA_DIR, "dqf.sqlite")


def connect(data_dir=None):
    data_dir = data_dir or DEFAULT_DATA_DIR
    os.makedirs(data_dir, exist_ok=True)
    # check_same_thread=False: Streamlit may reuse the cached connection from
    # another worker thread; we only ever write from one request at a time.
    con = sqlite3.connect(db_path(data_dir), check_same_thread=False)
    con.executescript(SCHEMA)
    return con


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def save_result(con, kind, query, threshold, result, query2=None):
    cur = con.execute(
        "INSERT INTO searches (ts, kind, query, query2, threshold, result_json) VALUES (?,?,?,?,?,?)",
        (now(), kind, query, query2, threshold, json.dumps(result)),
    )
    con.commit()
    return cur.lastrowid


def load_results(con, limit=50):
    rows = con.execute(
        "SELECT id, ts, kind, query, query2, threshold, result_json FROM searches "
        "ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    keys = ("id", "ts", "kind", "query", "query2", "threshold", "result")
    out = []
    for r in rows:
        d = dict(zip(keys, r))
        d["result"] = json.loads(d["result"])
        out.append(d)
    return out


def last_import(con):
    row = con.execute("SELECT * FROM import_log ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        return None
    cols = [c[0] for c in con.execute("SELECT * FROM import_log LIMIT 0").description]
    return dict(zip(cols, row))


def all_questions(con):
    """Return (qids, norm_texts) ordered by qid."""
    rows = con.execute("SELECT qid, norm_text FROM questions ORDER BY qid").fetchall()
    return [r[0] for r in rows], [r[1] for r in rows]


def get_questions(con, qids):
    if not qids:
        return {}
    out = {}
    qids = list(qids)
    for i in range(0, len(qids), 900):
        chunk = qids[i : i + 900]
        marks = ",".join("?" * len(chunk))
        for qid, text in con.execute(
            f"SELECT qid, original_text FROM questions WHERE qid IN ({marks})", chunk
        ):
            out[qid] = text
    return out
