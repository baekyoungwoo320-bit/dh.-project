"""PDF 에서 쪽 번호와 함께 텍스트를 뽑아 냅니다. 원본 파일은 디스크에 저장하지 않습니다."""
from __future__ import annotations

import io
import re

from pypdf import PdfReader


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # 줄 끝 하이픈으로 끊긴 영단어 잇기
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def extract_pages(file_bytes: bytes) -> tuple[list[tuple[int, str]], int]:
    """(쪽 번호, 본문) 목록과 전체 쪽 수를 돌려줍니다. 글자가 없는 쪽은 건너뜁니다."""
    reader = PdfReader(io.BytesIO(file_bytes))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # noqa: BLE001
            raise ValueError("암호가 걸린 PDF 는 읽을 수 없습니다.") from exc

    pages: list[tuple[int, str]] = []
    for number, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001 - 깨진 쪽 하나 때문에 전체가 실패하지 않도록
            text = ""
        text = _clean(text)
        if text:
            pages.append((number, text))
    return pages, len(reader.pages)
