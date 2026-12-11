"""서재(Library): 책마다 색인 폴더 하나.

data/library/<book_id>/
    meta.json        제목·과목·쪽 수 등
    chunks.json      검색용 텍스트 조각 (쪽 번호 포함)
    embeddings.npy   의미 검색 벡터 (선택)

원본 PDF 는 저장하지 않으며, data/ 폴더는 .gitignore 로 GitHub 에 올라가지 않습니다.
"""
from __future__ import annotations

import json
import re
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import numpy as np

_ID_RE = re.compile(r"^[a-f0-9]{12}$")


@dataclass
class Book:
    meta: dict
    chunks: list[dict]
    embeddings: Optional[np.ndarray] = None


class Library:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _dir(self, book_id: str) -> Path:
        if not _ID_RE.match(book_id or ""):
            raise ValueError("잘못된 책 ID 입니다.")
        return self.root / book_id

    def list_books(self) -> list[dict]:
        books = []
        for meta_path in self.root.glob("*/meta.json"):
            try:
                books.append(json.loads(meta_path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return sorted(books, key=lambda m: m.get("created_at", ""), reverse=True)

    def get_meta(self, book_id: str) -> Optional[dict]:
        try:
            path = self._dir(book_id) / "meta.json"
        except ValueError:
            return None
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def save(
        self,
        *,
        title: str,
        subject: str,
        chunks: list[dict],
        num_pages: int,
        embeddings: Optional[np.ndarray] = None,
        embedding_model: Optional[str] = None,
    ) -> str:
        book_id = uuid.uuid4().hex[:12]
        folder = self._dir(book_id)
        folder.mkdir(parents=True)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        meta = {
            "id": book_id,
            "title": title.strip(),
            "subject": subject.strip(),
            "num_pages": num_pages,
            "num_chunks": len(chunks),
            "embedding_model": embedding_model if embeddings is not None else None,
            "created_at": now,
            "updated_at": now,
        }
        (folder / "chunks.json").write_text(
            json.dumps(chunks, ensure_ascii=False), encoding="utf-8"
        )
        if embeddings is not None:
            np.save(folder / "embeddings.npy", embeddings.astype(np.float32))
        # meta.json 을 마지막에 써야 반쯤 저장된 책이 목록에 나타나지 않습니다.
        (folder / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return book_id

    def load(self, book_id: str) -> Book:
        folder = self._dir(book_id)
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        chunks = json.loads((folder / "chunks.json").read_text(encoding="utf-8"))
        emb_path = folder / "embeddings.npy"
        embeddings = np.load(emb_path) if emb_path.exists() else None
        return Book(meta=meta, chunks=chunks, embeddings=embeddings)

    def delete(self, book_id: str) -> None:
        folder = self._dir(book_id)
        if folder.exists():
            shutil.rmtree(folder)
