"""문장 임베딩(의미 검색). sentence-transformers 가 없으면 None 을 돌려주고
앱은 키워드(BM25) 검색만으로 동작합니다."""
from __future__ import annotations

import logging
from typing import Callable, Optional

import numpy as np

log = logging.getLogger(__name__)


class Embedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        # e5 계열 모델은 query:/passage: 접두어를 붙여야 성능이 제대로 나옵니다.
        self._e5 = "e5" in model_name.lower()

    def _encode(self, texts: list[str]) -> np.ndarray:
        vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)

    def embed_passages(
        self,
        texts: list[str],
        batch_size: int = 32,
        progress: Optional[Callable[[int, int], None]] = None,
    ) -> np.ndarray:
        prefix = "passage: " if self._e5 else ""
        parts = []
        for start in range(0, len(texts), batch_size):
            batch = [prefix + t for t in texts[start : start + batch_size]]
            parts.append(self._encode(batch))
            if progress:
                progress(min(start + batch_size, len(texts)), len(texts))
        return np.vstack(parts) if parts else np.zeros((0, 0), dtype=np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        prefix = "query: " if self._e5 else ""
        return self._encode([prefix + query])[0]


def load_embedder(model_name: str) -> Optional[Embedder]:
    try:
        return Embedder(model_name)
    except Exception as exc:  # noqa: BLE001 - 패키지 미설치·모델 다운로드 실패 등
        log.warning("임베딩 모델을 불러오지 못해 키워드 검색만 사용합니다: %s", exc)
        return None
