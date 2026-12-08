"""Pipeline: input validation -> trigram candidates -> TF-IDF cosine ranking.

Also holds the build step that turns the imported SQLite questions into the
saved index files, and the exact-match baseline.
"""
import json
import os
import time

from . import storage
from .text import char_trigrams, normalize
from .tfidf import TfidfModel
from .trigram_index import TrigramIndex

DEFAULT_THRESHOLD = 0.45  # tuned on Kaggle dev pairs (scripts/evaluate.py)
MAX_CHARS = 500


class InvalidInput(ValueError):
    """Raised with a user-friendly message for input we cannot process."""


def validate(text, label="Question"):
    if text is None or not str(text).strip():
        raise InvalidInput(f"{label} is empty. Please type a question.")
    if len(text) > MAX_CHARS:
        raise InvalidInput(f"{label} is too long ({len(text)} characters, max {MAX_CHARS}).")
    if not normalize(text):
        raise InvalidInput(f"{label} has no letters or digits, only symbols.")
    return text.strip()


def exact_match(a, b):
    """Baseline: duplicates only if the normalised texts are identical."""
    return normalize(a) == normalize(b) and normalize(a) != ""


def paths(data_dir):
    return {
        "index": os.path.join(data_dir, "trigram_index"),
        "tfidf": os.path.join(data_dir, "tfidf_{}.json"),
        "meta": os.path.join(data_dir, "build_meta.json"),
    }


def build(data_dir=None, log=print):
    """Build and save the trigram index and TF-IDF statistics."""
    data_dir = data_dir or storage.DEFAULT_DATA_DIR
    con = storage.connect(data_dir)
    qids, texts = storage.all_questions(con)
    con.close()
    if not qids:
        raise RuntimeError("No questions imported yet. Run scripts/import_data.py first.")
    p = paths(data_dir)
    t0 = time.time()
    log(f"Building trigram index for {len(texts):,} questions ...")
    TrigramIndex().build(texts).save(p["index"])
    for analyzer in ("word", "char"):
        log(f"Computing TF-IDF document frequencies ({analyzer}) ...")
        TfidfModel(analyzer).fit(texts).save(p["tfidf"].format(analyzer))
    with open(p["meta"], "w", encoding="utf-8") as f:
        json.dump({"n_docs": len(qids), "built": storage.now(),
                   "seconds": round(time.time() - t0, 1)}, f)
    log(f"Done in {time.time() - t0:.1f}s")


def is_built(data_dir=None):
    data_dir = data_dir or storage.DEFAULT_DATA_DIR
    p = paths(data_dir)
    return TrigramIndex.exists(p["index"]) and os.path.exists(p["tfidf"].format("word"))


class DuplicateFinder:
    def __init__(self, data_dir=None, analyzer="word"):
        self.data_dir = data_dir or storage.DEFAULT_DATA_DIR
        p = paths(self.data_dir)
        self.con = storage.connect(self.data_dir)
        self.qids, self.texts = storage.all_questions(self.con)
        self.index = TrigramIndex.load(p["index"])
        self.models = {a: TfidfModel.load(p["tfidf"].format(a)) for a in ("word", "char")}
        self.analyzer = analyzer
        self._by_norm = {}
        for qid, t in zip(self.qids, self.texts):
            self._by_norm.setdefault(t, qid)

    @property
    def model(self):
        return self.models[self.analyzer]

    def find(self, query, top_n=10, threshold=DEFAULT_THRESHOLD, k_candidates=200, save=True,
             analyzer=None):
        """analyzer=None uses self.analyzer; pass it explicitly from web requests."""
        analyzer = analyzer or self.analyzer
        model = self.models[analyzer]
        query = validate(query)
        cands, tri_ev = self.index.candidates(query, k=k_candidates)
        qvec = model.vector(query)
        qtris = set(tri_ev["query_trigrams"])
        ranked = []
        for doc, shared, jacc in cands:
            ex = model.explain(query, self.texts[doc], a_vec=qvec)
            ranked.append((ex["cosine"], jacc, doc, shared, ex))
        ranked.sort(key=lambda r: (-r[0], -r[1]))
        top = ranked[:top_n]
        originals = storage.get_questions(self.con, [self.qids[r[2]] for r in top])
        results = []
        for cos, jacc, doc, shared, ex in top:
            qid = self.qids[doc]
            doc_tris = char_trigrams(self.texts[doc])
            results.append({
                "qid": qid,
                "text": originals.get(qid, self.texts[doc]),
                "cosine": cos,
                "crosses_threshold": cos >= threshold,
                "trigram_jaccard": round(jacc, 4),
                "shared_trigrams": sorted(qtris & doc_tris),
                "shared_terms": ex["shared_terms"],
                "only_query": ex["only_query"],
                "only_doc": ex["only_doc"],
            })
        exact = self._by_norm.get(normalize(query))
        out = {
            "query": query,
            "normalized": normalize(query),
            "terms": model.terms(query),
            "query_weights": {t: round(w, 4) for t, w in sorted(qvec.items(), key=lambda x: -x[1])},
            "unfamiliar": sorted(t for t in qvec if model.df.get(t, 0) == 0),
            "analyzer": analyzer,
            "threshold": threshold,
            "trigram_evidence": tri_ev,
            "n_candidates": len(cands),
            "results": results,
            "baseline_exact_qid": exact,
        }
        if save:
            out["saved_id"] = storage.save_result(self.con, "find", query, threshold, out)
        return out

    def compare(self, a, b, threshold=DEFAULT_THRESHOLD, save=True, analyzer=None):
        analyzer = analyzer or self.analyzer
        model = self.models[analyzer]
        a, b = validate(a, "Question A"), validate(b, "Question B")
        ta, tb = char_trigrams(a), char_trigrams(b)
        union = ta | tb
        ex = model.explain(a, b)
        out = {
            "a": a, "b": b, "analyzer": analyzer, "threshold": threshold,
            "cosine": ex["cosine"], "crosses_threshold": ex["cosine"] >= threshold,
            "shared_terms": ex["shared_terms"], "only_a": ex["only_query"],
            "only_b": ex["only_doc"], "unfamiliar": ex["unfamiliar"],
            "shared_trigrams": sorted(ta & tb),
            "trigram_jaccard": round(len(ta & tb) / len(union), 4) if union else 0.0,
            "baseline_exact_match": exact_match(a, b),
        }
        if save:
            out["saved_id"] = storage.save_result(self.con, "compare", a, threshold, out, query2=b)
        return out
