"""Method 2 - TF-IDF vectors and cosine similarity, written from scratch.

    tf(t, d)  = 1 + ln(count of t in d)                (sublinear term frequency)
    idf(t)    = ln((1 + N) / (1 + df(t))) + 1           (smoothed)
    w(t, d)   = tf * idf
    cos(a, b) = sum_t w(t,a) * w(t,b) / (|a| * |b|)

Each shared term's contribution w(t,a)*w(t,b)/(|a||b|) is returned so the UI
can show *why* two questions are similar; contributions add up to the cosine.

Unfamiliar words (df = 0) get the highest idf and are listed in the evidence;
they can only add similarity if both texts contain them, so they never crash
or distort the score.

analyzer = "word": stemmed words without stop-words (default)
analyzer = "char": character trigrams (more tolerant of typos)
"""
import json
import math
from collections import Counter

from .text import char_trigram_list, word_terms


class TfidfModel:
    def __init__(self, analyzer="word"):
        if analyzer not in ("word", "char"):
            raise ValueError("analyzer must be 'word' or 'char'")
        self.analyzer = analyzer
        self.n_docs = 0
        self.df = Counter()

    def terms(self, text):
        return word_terms(text) if self.analyzer == "word" else char_trigram_list(text)

    def fit(self, texts):
        self.df = Counter()
        self.n_docs = 0
        for text in texts:
            self.df.update(set(self.terms(text)))
            self.n_docs += 1
        return self

    def idf(self, term):
        return math.log((1 + self.n_docs) / (1 + self.df.get(term, 0))) + 1.0

    def vector(self, text):
        counts = Counter(self.terms(text))
        return {t: (1.0 + math.log(c)) * self.idf(t) for t, c in counts.items()}

    @staticmethod
    def norm(vec):
        return math.sqrt(sum(w * w for w in vec.values()))

    def cosine(self, a_text, b_text):
        return self.explain(a_text, b_text)["cosine"]

    def explain(self, a_text, b_text, a_vec=None):
        a = a_vec if a_vec is not None else self.vector(a_text)
        b = self.vector(b_text)
        na, nb = self.norm(a), self.norm(b)
        shared = []
        if na > 0 and nb > 0:
            for t in a.keys() & b.keys():
                shared.append({"term": t, "w_query": round(a[t], 4), "w_doc": round(b[t], 4),
                               "contribution": a[t] * b[t] / (na * nb)})
        shared.sort(key=lambda s: -s["contribution"])
        score = sum(s["contribution"] for s in shared)
        for s in shared:
            s["contribution"] = round(s["contribution"], 4)
        return {
            "cosine": round(min(score, 1.0), 4),
            "shared_terms": shared,
            "only_query": sorted(a.keys() - b.keys()),
            "only_doc": sorted(b.keys() - a.keys()),
            "unfamiliar": sorted(t for t in (a.keys() | b.keys()) if self.df.get(t, 0) == 0),
        }

    # ------------------------------------------------------------ persistence
    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"analyzer": self.analyzer, "n_docs": self.n_docs, "df": self.df}, f)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        m = cls(d["analyzer"])
        m.n_docs, m.df = d["n_docs"], Counter(d["df"])
        return m
