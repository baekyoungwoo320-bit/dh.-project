"""하이브리드 검색: BM25(키워드) + 임베딩(의미)을 섞어 가장 관련 있는 조각을 찾습니다."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from .bm25 import BM25
from .embedder import Embedder
from .store import Book
from .text_utils import tokenize


@dataclass
class Hit:
    chunk: dict
    score: float

    @property
    def page(self) -> int:
        return self.chunk["page"]

    @property
    def text(self) -> str:
        return self.chunk["text"]


def _minmax(x: np.ndarray) -> np.ndarray:
    if x.size == 0:
        return x
    lo, hi = float(x.min()), float(x.max())
    if hi - lo < 1e-9:
        return np.zeros_like(x)
    return (x - lo) / (hi - lo)


class Retriever:
    def __init__(self, book: Book, embedder: Optional[Embedder] = None, dense_weight: float = 0.6):
        self.book = book
        self.chunks = book.chunks
        self.bm25 = BM25([tokenize(c["text"]) for c in self.chunks])
        self.dense_weight = dense_weight

        same_model = embedder is not None and book.meta.get("embedding_model") == embedder.model_name
        usable = same_model and book.embeddings is not None and len(book.embeddings) == len(self.chunks)
        self.embedder = embedder if usable else None
        self.embeddings = book.embeddings if usable else None

    @property
    def semantic(self) -> bool:
        return self.embeddings is not None

    def search(self, query: str, k: int = 5) -> list[Hit]:
        if not self.chunks or not query.strip():
            return []
        keyword = self.bm25.get_scores(tokenize(query))
        scores = _minmax(keyword)

        if self.semantic:
            dense = self.embeddings @ self.embedder.embed_query(query)
            scores = self.dense_weight * _minmax(dense) + (1 - self.dense_weight) * scores
        elif keyword.max() <= 0:
            return []  # 키워드 검색만 가능한데 일치하는 단어가 없음

        order = np.argsort(-scores)[:k]
        return [Hit(self.chunks[i], float(scores[i])) for i in order if scores[i] > 0]
