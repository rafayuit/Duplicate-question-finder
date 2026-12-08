import csv
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dqf import storage  # noqa: E402
from dqf.evaluation import prf  # noqa: E402
from dqf.finder import DuplicateFinder, InvalidInput, build, exact_match  # noqa: E402
from dqf.importer import import_csv  # noqa: E402
from dqf.text import char_trigrams, normalize, stem, word_terms  # noqa: E402
from dqf.tfidf import TfidfModel  # noqa: E402
from dqf.trigram_index import TrigramIndex  # noqa: E402

PAIRS = [
    # id, qid1, qid2, q1, q2, dup
    (0, 1, 2, "How do I reset my password?", "How can I change my password?", 1),
    (1, 3, 4, "How do I reset my router?", "Why is the sky blue?", 0),
    (2, 5, 6, "What is the best way to learn Python?", "How do I learn Python fast?", 1),
    (3, 7, 8, "   ", "How can I lose weight quickly?", 0),                    # blank
    (4, 9, 10, "How do I reset my password?", "What is machine learning?", 0),  # 9 = exact dup of 1
    (5, 11, 12, "How do I delete my Facebook account?", "How to delete a Facebook account?", 1),
    ("bad", 13, 14, "x", "y", 0),                                             # bad row
    (6, 2, 15, "How can I change my password?", "Best laptops under $500?", 0),  # qid 2 repeated
]


@pytest.fixture()
def data_dir(tmp_path):
    path = tmp_path / "pairs.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "qid1", "qid2", "question1", "question2", "is_duplicate"])
        w.writerows(PAIRS)
    d = str(tmp_path / "data")
    con = storage.connect(d)
    import_csv(str(path), con)
    con.close()
    build(d, log=lambda *_: None)
    return d


# --------------------------------------------------------------- text basics
def test_normalize_and_trigrams():
    assert normalize("  How do I RESET my Password?? ") == "how do i reset my password"
    tris = char_trigrams("reset my")
    assert {" re", "res", "ese", "set", "et ", " my", "my "} <= tris
    assert char_trigrams("") == set() and char_trigrams("?!") == set()


def test_stemmer_and_stopwords():
    assert stem("passwords") == "password" and stem("resetting") == "reset"
    assert stem("class") == "class"
    assert word_terms("How do I reset my passwords?") == ["how", "reset", "password"]


# ----------------------------------------------------------- trigram index
def test_trigram_index_finds_candidate_and_reports_unknown():
    idx = TrigramIndex().build(["how do i reset my password", "why is the sky blue",
                                "how do i reset my router"])
    cands, ev = idx.candidates("reset passwrd zzqx", k=10, min_jaccard=0.0)
    assert cands[0][0] == 0                      # password question ranks first despite typo
    assert "zzq" in ev["unknown"]                # unfamiliar trigrams reported, no crash
    assert all(d != 1 for d, _, _ in cands)      # sky question shares nothing


def test_trigram_index_empty_query():
    idx = TrigramIndex().build(["abc def"])
    cands, ev = idx.candidates("???")
    assert cands == [] and ev["query_trigrams"] == []


# ------------------------------------------------------------------ TF-IDF
def test_tfidf_cosine_properties():
    m = TfidfModel().fit(["reset password", "change password", "reset router", "sky blue"])
    assert math.isclose(m.cosine("reset my password", "reset my password"), 1.0, abs_tol=1e-3)
    assert m.cosine("reset my password", "why is the sky blue") == 0.0
    ex = m.explain("How do I reset my password?", "How can I change my password?")
    assert [s["term"] for s in ex["shared_terms"]] == ["password", "how"] or \
           {s["term"] for s in ex["shared_terms"]} == {"password", "how"}
    assert math.isclose(sum(s["contribution"] for s in ex["shared_terms"]), ex["cosine"], abs_tol=1e-3)


def test_tfidf_unfamiliar_word_gets_max_idf():
    m = TfidfModel().fit(["reset password", "change password"])
    ex = m.explain("reset my blorptastic password", "reset password")
    assert "blorptast" in ex["unfamiliar"] or "blorptastic" in ex["unfamiliar"]
    assert m.idf("neverseen") > m.idf("password")
    assert 0 < ex["cosine"] < 1


# ------------------------------------------------------------------ import
def test_import_counts_and_preserves_ids(data_dir):
    con = storage.connect(data_dir)
    log = storage.last_import(con)
    assert log["skipped_blank"] == 1
    assert log["skipped_duplicate"] == 1
    assert log["skipped_bad_row"] == 1
    assert storage.get_questions(con, [11])[11] == "How do I delete my Facebook account?"
    assert 9 not in storage.get_questions(con, [9])          # duplicate text not stored twice
    # pair (4) pointing to the duplicate qid 9 is remapped to the kept qid 1
    assert con.execute("SELECT qid1 FROM pairs WHERE pair_id = 4").fetchone()[0] == 1


# ----------------------------------------------------------- full pipeline
def test_find_end_to_end(data_dir):
    f = DuplicateFinder(data_dir)
    res = f.find("how to reset password", threshold=0.3)
    assert res["results"], "expected at least one candidate"
    assert "password" in res["results"][0]["text"].lower()
    assert res["results"][0]["shared_trigrams"]


def test_invalid_input_messages(data_dir):
    f = DuplicateFinder(data_dir)
    for bad in ["", "   ", None, "?!?!", "x" * 600]:
        with pytest.raises(InvalidInput):
            f.find(bad)
    with pytest.raises(InvalidInput):
        f.compare("hello", "")


def test_compare_acceptance_example_and_baseline(data_dir):
    f = DuplicateFinder(data_dir)
    a = f.compare("How do I reset my password?", "How can I change my password?", threshold=0.3)
    b = f.compare("How do I reset my password?", "How do I reset my router?", threshold=0.3)
    assert "password" in [s["term"] for s in a["shared_terms"]]
    assert "reset" in [s["term"] for s in b["shared_terms"]]
    assert a["baseline_exact_match"] is False and b["baseline_exact_match"] is False
    assert exact_match("Reset my password!", "reset my password")


def test_results_and_index_survive_restart(data_dir):
    f1 = DuplicateFinder(data_dir)
    out = f1.find("delete facebook account")
    f1.con.close()
    f2 = DuplicateFinder(data_dir)                         # simulates an app restart
    hist = storage.load_results(f2.con)
    assert hist[0]["id"] == out["saved_id"] and hist[0]["query"] == "delete facebook account"
    assert f2.find("delete facebook account", save=False)["results"][0]["qid"] == \
        out["results"][0]["qid"]


def test_prf():
    m = prf([1, 1, 0, 0], [1, 0, 1, 0])
    assert m["precision"] == 0.5 and m["recall"] == 0.5 and m["f1"] == 0.5
    assert prf([1, 1], [0, 0])["f1"] == 0.0
