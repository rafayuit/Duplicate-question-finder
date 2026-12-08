"""Method 1 - inverted index of three-character sequences (candidate search).

Built from scratch: trigram -> sorted array of document numbers (a posting
list). A query is split into trigrams, the posting lists are merged with
numpy.bincount to count how many trigrams every document shares with the
query, and the best documents by Jaccard overlap become candidates for the
TF-IDF ranker.

Edge cases handled
  * empty / punctuation-only query -> no trigrams -> empty candidate list
  * trigrams never seen in the corpus (unfamiliar words) are reported and ignored
  * very common trigrams (e.g. ' th', 'the', 'ow ') are skipped for speed
    when df > max(1000, max_df_ratio * N), unless that would leave nothing to search
"""
import json
import os

import numpy as np

from .text import char_trigrams


class TrigramIndex:
    def __init__(self):
        self.vocab = {}                       # trigram -> row in offsets
        self.offsets = np.zeros(1, np.int64)  # postings[offsets[i]:offsets[i+1]]
        self.postings = np.zeros(0, np.int32)
        self.doc_sizes = np.zeros(0, np.int32)  # number of distinct trigrams per doc

    # ------------------------------------------------------------------ build
    def build(self, texts):
        lists = {}
        sizes = np.zeros(len(texts), np.int32)
        for doc, text in enumerate(texts):
            tris = char_trigrams(text)
            sizes[doc] = len(tris)
            for t in tris:
                lst = lists.get(t)
                if lst is None:
                    lists[t] = [doc]
                else:
                    lst.append(doc)
        keys = sorted(lists)
        self.vocab = {t: i for i, t in enumerate(keys)}
        lengths = np.fromiter((len(lists[t]) for t in keys), np.int64, len(keys))
        self.offsets = np.concatenate([[0], np.cumsum(lengths)]).astype(np.int64)
        self.postings = np.fromiter(
            (d for t in keys for d in lists[t]), np.int32, int(self.offsets[-1])
        )
        self.doc_sizes = sizes
        return self

    @property
    def n_docs(self):
        return len(self.doc_sizes)

    def df(self, trigram):
        i = self.vocab.get(trigram)
        return 0 if i is None else int(self.offsets[i + 1] - self.offsets[i])

    def posting(self, trigram):
        i = self.vocab.get(trigram)
        if i is None:
            return self.postings[:0]
        return self.postings[self.offsets[i] : self.offsets[i + 1]]

    # ----------------------------------------------------------------- search
    def candidates(self, query, k=200, max_df_ratio=0.05, min_jaccard=0.1):
        """Return (candidates, evidence).

        candidates: list of (doc_number, shared_trigram_count, jaccard)
        evidence:   dict with the query trigrams and what happened to each.
        """
        q = char_trigrams(query)
        known = sorted(t for t in q if t in self.vocab)
        unknown = sorted(q - set(known))
        limit = max(1000, int(max_df_ratio * self.n_docs))  # never skip in small corpora
        used = [t for t in known if self.df(t) <= limit]
        skipped = [t for t in known if self.df(t) > limit]
        if not used:            # every trigram is common: search with all of them
            used, skipped = known, []
        evidence = {
            "query_trigrams": sorted(q),
            "used": {t: self.df(t) for t in used},
            "skipped_common": {t: self.df(t) for t in skipped},
            "unknown": unknown,
        }
        if not used or self.n_docs == 0:
            return [], evidence

        merged = np.concatenate([self.posting(t) for t in used])
        shared = np.bincount(merged, minlength=self.n_docs)
        # Jaccard on the full trigram sets; skipped common trigrams are assumed
        # shared in proportion, which is fine for ranking candidates.
        q_size = len(q)
        scale = len(q) / len(used) if used else 1.0
        inter = np.minimum(shared * scale, np.minimum(q_size, self.doc_sizes))
        union = q_size + self.doc_sizes - inter
        jacc = np.divide(inter, union, out=np.zeros(self.n_docs), where=union > 0)
        jacc[shared == 0] = 0.0

        hits = np.flatnonzero((shared > 0) & (jacc >= min_jaccard))
        if len(hits) > k:
            hits = hits[np.argpartition(-jacc[hits], k - 1)[:k]]
        hits = hits[np.argsort(-jacc[hits], kind="stable")]
        evidence["documents_touched"] = int(np.count_nonzero(shared))
        return [(int(d), int(shared[d]), float(jacc[d])) for d in hits], evidence

    # ------------------------------------------------------------ persistence
    def save(self, path_prefix):
        keys = sorted(self.vocab, key=self.vocab.get)
        np.savez(path_prefix + ".npz", offsets=self.offsets, postings=self.postings,
                 doc_sizes=self.doc_sizes)
        with open(path_prefix + ".vocab.json", "w", encoding="utf-8") as f:
            json.dump(keys, f)

    @classmethod
    def load(cls, path_prefix):
        idx = cls()
        with np.load(path_prefix + ".npz") as z:
            idx.offsets, idx.postings, idx.doc_sizes = z["offsets"], z["postings"], z["doc_sizes"]
        with open(path_prefix + ".vocab.json", encoding="utf-8") as f:
            idx.vocab = {t: i for i, t in enumerate(json.load(f))}
        return idx

    @staticmethod
    def exists(path_prefix):
        return os.path.exists(path_prefix + ".npz") and os.path.exists(path_prefix + ".vocab.json")
