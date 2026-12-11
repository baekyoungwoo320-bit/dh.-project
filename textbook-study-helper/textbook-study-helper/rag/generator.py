"""검색된 근거 조각을 바탕으로 Claude 가 학생 눈높이의 설명을 만듭니다."""
from __future__ import annotations

import re
from typing import Iterator

from .retriever import Hit

MODE_LABELS = {
    "explain": "📖 개념·용어 설명",
    "qa": "💬 자유 질문",
}

SYSTEM_PROMPT = """너는 대학생의 전공서적 학습을 돕는 친절한 튜터다.

[규칙]
1. [참고 자료]는 학생이 업로드한 전공서적에서 검색된 일부 구절이다. 설명은 반드시 이 자료에 근거한다.
2. 저작권 보호를 위해 원문을 길게 옮겨 적지 않는다. 직접 인용은 꼭 필요할 때만 한 문장 이내로, 따옴표와 쪽 번호를 붙여서 쓴다. 나머지는 모두 너의 말로 풀어서 설명한다.
3. 교재에 근거한 문장 뒤에는 (p.쪽번호) 형식으로 출처를 단다.
4. 자료에 없는 내용을 보충할 때는 '📌 교재 밖 보충'이라고 분명히 표시한다. 자료로 답할 수 없으면 솔직하게 그렇다고 말한다.
5. 한국어로 답하되, 전문 용어는 처음 나올 때 원어(영문)를 괄호 안에 함께 적는다.
6. 마크다운으로 읽기 쉽게 정리한다.
7. 답변의 맨 마지막 줄에는 교재 안에서 함께 공부하면 좋은 관련 용어 3~5개를 정확히 아래 형식으로 적는다.
RELATED: 용어1, 용어2, 용어3
"""

MODE_INSTRUCTIONS = {
    "explain": (
        "학생이 입력한 용어·개념을 아래 구조로 설명하라.\n"
        "#### 한 줄 정의\n"
        "#### 쉽게 풀어 보기\n(비유나 간단한 예시를 들어 처음 배우는 사람도 이해하게)\n"
        "#### 교재에서는 이렇게 다룬다\n(어느 쪽에서 어떤 맥락으로 나오는지, 다른 개념과 어떻게 연결되는지)\n"
        "#### 헷갈리기 쉬운 점\n"
    ),
    "qa": (
        "학생의 질문에 답하라. 먼저 핵심 답을 2~3문장으로 제시하고, "
        "이어서 근거와 자세한 설명을 단계적으로 덧붙여라. "
        "마지막에 이해를 점검할 수 있는 짧은 확인 질문을 1개 제시하라."
    ),
}


def build_prompt(query: str, hits: list[Hit], mode: str, book_title: str) -> str:
    context = "\n\n".join(
        f"[자료 {i}] (p.{hit.page})\n{hit.text}" for i, hit in enumerate(hits, start=1)
    )
    return (
        f"교재: {book_title}\n\n"
        f"[참고 자료]\n{context}\n\n"
        f"[요청 방식]\n{MODE_INSTRUCTIONS.get(mode, MODE_INSTRUCTIONS['qa'])}\n\n"
        f"[학생 입력]\n{query}"
    )


def stream_answer(
    *, api_key: str, model: str, max_tokens: int, query: str, hits: list[Hit], mode: str, book_title: str
) -> Iterator[str]:
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    with client.messages.stream(
        model=model,
        max_tokens=max_tokens,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": build_prompt(query, hits, mode, book_title)}],
    ) as stream:
        yield from stream.text_stream


_RELATED_RE = re.compile(r"^\s*\**RELATED\**\s*[:：]\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)


def split_related(answer: str) -> tuple[str, list[str]]:
    """답변 끝의 'RELATED: a, b, c' 줄을 떼어 내 관련 용어 목록으로 돌려줍니다."""
    matches = list(_RELATED_RE.finditer(answer))
    if not matches:
        return answer.strip(), []
    last = matches[-1]
    body = (answer[: last.start()] + answer[last.end() :]).strip()
    terms = [t.strip(" .`*") for t in re.split(r"[,，、]", last.group(1))]
    return body, [t for t in terms if t][:5]
