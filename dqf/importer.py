"""Import the Kaggle Quora Question Pairs CSV into SQLite.

Expected columns (Kaggle "quora/question-pairs-dataset" questions.csv, and the
competition train.csv use the same names):
    id, qid1, qid2, question1, question2, is_duplicate

Every question appears in one or more pairs. We turn the pairs into a table of
unique questions keyed by the original qid, keeping the original text.

Cleaning rules (counts are reported and stored in import_log):
  * blank   - text empty after stripping whitespace           -> skipped
  * exact duplicate - identical text (after strip) already kept
                      under another qid                          -> skipped,
                      and pairs pointing to it are re-mapped to the kept qid
  * bad row - missing/non-numeric qid or label                    -> skipped
"""
import csv
import sys

from . import storage
from .text import normalize

REQUIRED = ("id", "qid1", "qid2", "question1", "question2", "is_duplicate")

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))


def import_csv(path, con, max_rows=None):
    stats = dict(rows_read=0, question_slots=0, accepted=0, skipped_blank=0,
                 skipped_duplicate=0, skipped_bad_row=0, pairs_kept=0)
    text_to_qid = {}   # stripped original text -> kept qid
    qid_map = {}       # qid -> kept qid (identity, or the earlier exact duplicate)
    questions = []     # (qid, original_text, norm_text)
    pairs = []

    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"CSV is missing columns: {missing}. Found: {reader.fieldnames}")

        for row in reader:
            if max_rows is not None and stats["rows_read"] >= max_rows:
                break
            stats["rows_read"] += 1
            try:
                pid, q1, q2 = int(row["id"]), int(row["qid1"]), int(row["qid2"])
                label = int(row["is_duplicate"])
            except (TypeError, ValueError):
                stats["skipped_bad_row"] += 1
                continue

            ok = True
            for qid, text in ((q1, row["question1"]), (q2, row["question2"])):
                stats["question_slots"] += 1
                if qid in qid_map:          # same qid seen in an earlier pair
                    continue
                stripped = (text or "").strip()
                if not stripped or not normalize(stripped):
                    stats["skipped_blank"] += 1
                    ok = False
                    continue
                if stripped in text_to_qid:
                    stats["skipped_duplicate"] += 1
                    qid_map[qid] = text_to_qid[stripped]
                    continue
                text_to_qid[stripped] = qid
                qid_map[qid] = qid
                questions.append((qid, text, normalize(stripped)))
                stats["accepted"] += 1

            if ok and q1 in qid_map and q2 in qid_map:
                pairs.append((pid, qid_map[q1], qid_map[q2], label))
                stats["pairs_kept"] += 1

    con.execute("DELETE FROM questions")
    con.execute("DELETE FROM pairs")
    con.executemany("INSERT INTO questions VALUES (?,?,?)", questions)
    con.executemany("INSERT INTO pairs VALUES (?,?,?,?)", pairs)
    con.execute(
        "INSERT INTO import_log (ts, source_file, rows_read, question_slots, accepted, "
        "skipped_blank, skipped_duplicate, skipped_bad_row, pairs_kept) VALUES (?,?,?,?,?,?,?,?,?)",
        (storage.now(), str(path), stats["rows_read"], stats["question_slots"],
         stats["accepted"], stats["skipped_blank"], stats["skipped_duplicate"],
         stats["skipped_bad_row"], stats["pairs_kept"]),
    )
    con.commit()
    return stats
