"""쪽 단위 텍스트를 검색하기 좋은 크기의 조각(chunk)으로 나눕니다.

조각은 쪽 경계를 넘지 않으므로 모든 근거에 정확한 쪽 번호를 붙일 수 있습니다.
"""
from __future__ import annotations

import re

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?。])\s+|\n+")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_SPLIT.split(text) if s and s.strip()]


def chunk_pages(
    pages: list[tuple[int, str]], chunk_size: int = 700, overlap: int = 120
) -> list[dict]:
    chunks: list[dict] = []

    def flush(page: int, sentences: list[str]) -> None:
        text = " ".join(sentences).strip()
        if text:
            chunks.append({"id": len(chunks), "page": page, "text": text})

    for page, text in pages:
        sentences: list[str] = []
        for sentence in split_sentences(text):
            if len(sentence) > chunk_size:  # 너무 긴 문장은 강제로 자름
                sentences.extend(
                    sentence[i : i + chunk_size] for i in range(0, len(sentence), chunk_size)
                )
            else:
                sentences.append(sentence)

        buffer: list[str] = []
        length = 0
        for sentence in sentences:
            if buffer and length + len(sentence) + 1 > chunk_size:
                flush(page, buffer)
                # 문맥이 끊기지 않도록 끝부분 몇 문장을 다음 조각에 겹쳐 둠
                kept: list[str] = []
                kept_len = 0
                for prev in reversed(buffer):
                    if kept_len + len(prev) > overlap:
                        break
                    kept.insert(0, prev)
                    kept_len += len(prev) + 1
                buffer, length = kept, kept_len
            buffer.append(sentence)
            length += len(sentence) + 1
        flush(page, buffer)

    return chunks
