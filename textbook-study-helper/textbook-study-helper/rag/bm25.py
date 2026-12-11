"""의존성 없는 BM25 키워드 검색 (역색인 사용)."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np


class BM25:
    def __init__(self, corpus: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.n_docs = len(corpus)
        self.doc_len = np.array([len(doc) for doc in corpus], dtype=np.float32)
        self.avgdl = float(self.doc_len.mean()) if self.n_docs else 0.0

        self.index: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for doc_id, doc in enumerate(corpus):
            for term, freq in Counter(doc).items():
                self.index[term].append((doc_id, freq))

        self.idf = {
            term: math.log((self.n_docs - len(postings) + 0.5) / (len(postings) + 0.5) + 1)
            for term, postings in self.index.items()
        }

    def get_scores(self, query_tokens: list[str]) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype=np.float32)
        if not self.n_docs or not self.avgdl:
            return scores
        for term in set(query_tokens):
            postings = self.index.get(term)
            if not postings:
                continue
            idf = self.idf[term]
            for doc_id, freq in postings:
                norm = self.k1 * (1 - self.b + self.b * self.doc_len[doc_id] / self.avgdl)
                scores[doc_id] += idf * freq * (self.k1 + 1) / (freq + norm)
        return scores
