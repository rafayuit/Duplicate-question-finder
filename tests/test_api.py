"""Tests for the Flask web API (server.py) using a tiny imported corpus."""
import csv
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dqf import storage  # noqa: E402
from dqf.finder import build  # noqa: E402
from dqf.importer import import_csv  # noqa: E402
from server import create_app, segments  # noqa: E402

ROWS = [
    (0, 1, 2, "How do I reset my password?", "How can I change my password?", 1),
    (1, 3, 4, "How do I reset my router?", "Why is the sky blue?", 0),
    (2, 5, 6, "How do I learn Python fast?", "What is the best way to learn Python?", 1),
]


@pytest.fixture()
def client(tmp_path):
    path = tmp_path / "pairs.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "qid1", "qid2", "question1", "question2", "is_duplicate"])
        w.writerows(ROWS)
    d = str(tmp_path / "data")
    con = storage.connect(d)
    import_csv(str(path), con)
    con.close()
    build(d, log=lambda *_: None)
    return create_app(d).test_client()


def test_find_returns_ranked_results_with_highlights(client):
    r = client.post("/api/find", json={"query": "reset password", "threshold": 0.3})
    assert r.status_code == 200
    data = r.get_json()
    assert "password" in data["results"][0]["text"].lower()
    assert any(hit for _, hit in data["results"][0]["segments"])


def test_find_empty_input_gives_400_with_message(client):
    r = client.post("/api/find", json={"query": "   "})
    assert r.status_code == 400 and "empty" in r.get_json()["error"].lower()


def test_compare_and_char_analyzer(client):
    r = client.post("/api/compare", json={"a": "reset my password", "b": "reset my passwrd",
                                          "analyzer": "char"})
    data = r.get_json()
    assert r.status_code == 200 and data["analyzer"] == "char" and data["cosine"] > 0.5


def test_history_lists_saved_results(client):
    client.post("/api/find", json={"query": "learn python"})
    items = client.get("/api/history").get_json()["items"]
    assert items[0]["query"] == "learn python"


def test_questions_lookup_rejects_non_numeric_qid(client):
    assert client.get("/api/questions?qid=abc").status_code == 400
    assert client.get("/api/questions?qid=1").get_json()["rows"][0]["qid"] == 1


def test_segments_marks_only_shared_terms():
    segs = segments("How do I reset my password?", ["password"])
    assert ["password?", True] in segs and all(not h for p, h in segs if "reset" in p)
