"""Evaluation: TF-IDF cosine (our method) vs exact matching (baseline), F1.

Protocol (fair comparison)
  1. eval/eval_cases.csv was written by hand BEFORE any tuning (40 pairs).
  2. The threshold is tuned only on a sample of Kaggle labelled pairs (dev set).
  3. Both methods are then run once on the same 40 unseen cases.
"""
import csv
import json
import os
import random

from . import storage
from .finder import exact_match


def prf(gold, pred):
    tp = sum(1 for g, p in zip(gold, pred) if g and p)
    fp = sum(1 for g, p in zip(gold, pred) if not g and p)
    fn = sum(1 for g, p in zip(gold, pred) if g and not p)
    tn = len(gold) - tp - fp - fn
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    acc = (tp + tn) / len(gold) if gold else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4),
            "accuracy": round(acc, 4), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def load_cases(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [dict(r, expected=int(r["expected"])) for r in csv.DictReader(f)]


def dev_pairs(con, n=3000, seed=13):
    rows = con.execute(
        "SELECT p.is_duplicate, a.original_text, b.original_text FROM pairs p "
        "JOIN questions a ON a.qid = p.qid1 JOIN questions b ON b.qid = p.qid2"
    ).fetchall()
    random.Random(seed).shuffle(rows)
    return rows[:n]


def tune_threshold(model, pairs):
    scores = [model.cosine(a, b) for _, a, b in pairs]
    gold = [lab for lab, _, _ in pairs]
    best = (0.5, -1.0)
    for i in range(5, 96):
        t = i / 100
        f1 = prf(gold, [s >= t for s in scores])["f1"]
        if f1 > best[1]:
            best = (t, f1)
    return best


def run(finder, cases_path, out_dir, dev_n=3000):
    cases = load_cases(cases_path)
    gold = [c["expected"] for c in cases]
    dev = dev_pairs(finder.con, dev_n)
    report = {"n_cases": len(cases), "n_dev_pairs": len(dev), "methods": {}, "cases": []}

    preds = {"exact_match_baseline": [exact_match(c["question1"], c["question2"]) for c in cases]}
    scores = {}
    for analyzer, model in finder.models.items():
        t, dev_f1 = tune_threshold(model, dev) if dev else (0.5, None)
        name = f"tfidf_{analyzer}"
        scores[name] = [model.cosine(c["question1"], c["question2"]) for c in cases]
        preds[name] = [s >= t for s in scores[name]]
        report["methods"][name] = {"threshold": t, "dev_f1": dev_f1}
    report["methods"]["exact_match_baseline"] = {"threshold": None, "dev_f1": (
        prf([d[0] for d in dev], [exact_match(d[1], d[2]) for d in dev])["f1"] if dev else None)}

    for name, p in preds.items():
        report["methods"][name].update(prf(gold, p))

    for i, c in enumerate(cases):
        row = {"case_id": c["case_id"], "question1": c["question1"], "question2": c["question2"],
               "expected": c["expected"], "note": c.get("note", "")}
        for name in preds:
            row[name] = int(preds[name][i])
            if name in scores:
                row[name + "_score"] = round(scores[name][i], 4)
        report["cases"].append(row)

    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "evaluation.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(out_dir, "evaluation.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(report))
    return report


def to_markdown(rep):
    lines = ["# Evaluation results", "",
             f"Unseen hand-written cases: {rep['n_cases']}  |  Kaggle dev pairs used for "
             f"threshold tuning: {rep['n_dev_pairs']}", "",
             "| Method | Threshold (tuned on dev) | Dev F1 | Precision | Recall | **F1** | Accuracy |",
             "|---|---|---|---|---|---|---|"]
    for name, m in rep["methods"].items():
        lines.append(f"| {name} | {m['threshold']} | {m['dev_f1']} | {m['precision']} | "
                     f"{m['recall']} | **{m['f1']}** | {m['accuracy']} |")
    for name in rep["methods"]:
        wrong = [c for c in rep["cases"] if c[name] != c["expected"]]
        lines += ["", f"## Mistakes of {name} ({len(wrong)})", ""]
        for c in wrong:
            sc = c.get(name + "_score")
            lines.append(f"- case {c['case_id']} expected={c['expected']} predicted={c[name]}"
                         f"{'' if sc is None else f' score={sc}'}: \"{c['question1']}\" vs "
                         f"\"{c['question2']}\" ({c['note']})")
    return "\n".join(lines) + "\n"


def default_paths():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "eval", "eval_cases.csv"), os.path.join(root, "results")


__all__ = ["run", "prf", "tune_threshold", "load_cases", "default_paths", "storage"]
