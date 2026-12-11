"""한국어/영어 혼용 전공서적을 위한 가벼운 텍스트 처리 도구.

형태소 분석기 없이도 한국어 검색이 잘 되도록
'어절 + 조사 제거 + 글자 2-gram' 방식으로 토큰을 만듭니다.
"""
from __future__ import annotations

import html
import re

_TOKEN_RE = re.compile(r"[가-힣]+|[a-zA-Z][a-zA-Z0-9\-]*|\d+(?:\.\d+)?")
_KOREAN_RE = re.compile(r"[가-힣]")

# 길이가 긴 것부터 검사해야 '에서는'이 '는'보다 먼저 잘립니다.
_JOSA = sorted(
    [
        "으로서", "으로써", "에서는", "에게서", "이라는", "이라고", "에서의", "으로는",
        "으로", "에서", "에게", "까지", "부터", "처럼", "보다", "라는", "이란", "이며",
        "에는", "와의", "과의", "하는", "하고", "하여", "해서", "이다", "입니다", "란",
        "은", "는", "이", "가", "을", "를", "의", "에", "와", "과", "도", "로", "만",
    ],
    key=len,
    reverse=True,
)

_EN_STOPWORDS = {
    "the", "a", "an", "of", "to", "in", "and", "or", "is", "are", "for", "on",
    "with", "as", "by", "be", "this", "that", "it", "at", "from", "what", "how", "why",
}


def strip_josa(word: str) -> str:
    """어절 끝의 조사를 떼어 냅니다. 남는 부분이 2글자 이상일 때만 자릅니다."""
    for josa in _JOSA:
        if word.endswith(josa) and len(word) - len(josa) >= 2:
            return word[: -len(josa)]
    return word


def tokenize(text: str) -> list[str]:
    """검색 색인용 토큰. 한국어는 어절·어간·글자 2-gram 을 모두 넣습니다."""
    tokens: list[str] = []
    for match in _TOKEN_RE.finditer(text.lower()):
        word = match.group()
        if _KOREAN_RE.match(word):
            stem = strip_josa(word)
            tokens.append(stem)
            if stem != word:
                tokens.append(word)
            if len(stem) >= 2:
                tokens.extend(stem[i : i + 2] for i in range(len(stem) - 1))
        elif word not in _EN_STOPWORDS:
            tokens.extend(_english_forms(word))
    return tokens


def _english_stem(word: str) -> str:
    """아주 가벼운 영어 복수형 정규화: faults→fault, processes→process, policies→policy."""
    if len(word) <= 3 or word.endswith("ss"):
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("sses", "xes", "ches", "shes")):
        return word[:-2]
    if word.endswith("s"):
        return word[:-1]
    return word


def _english_forms(word: str) -> list[str]:
    """'Round-robin' 은 'round-robin', 'round', 'robin' 으로 모두 색인합니다."""
    forms = [word]
    parts = [p for p in word.split("-") if p]
    if len(parts) > 1:
        forms.extend(p for p in parts if p not in _EN_STOPWORDS)
    stems = [_english_stem(f) for f in forms]
    return forms + [s for s, f in zip(stems, forms) if s != f]


def query_terms(query: str) -> list[str]:
    """하이라이트·발췌 위치를 찾을 때 쓰는 검색어 핵심 단어(중복 제거)."""
    terms: list[str] = []
    for match in _TOKEN_RE.finditer(query):
        word = match.group()
        if _KOREAN_RE.match(word):
            word = strip_josa(word)
        elif word.lower() in _EN_STOPWORDS:
            continue
        if len(word) >= 2 and word.lower() not in (t.lower() for t in terms):
            terms.append(word)
    return terms


def make_excerpt(text: str, terms: list[str], max_chars: int) -> str:
    """검색어가 처음 나오는 곳 주변으로 max_chars 이내의 짧은 발췌만 만듭니다."""
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    lowered = text.lower()
    positions = [lowered.find(t.lower()) for t in terms]
    positions = [p for p in positions if p >= 0]
    pos = min(positions) if positions else 0
    start = max(0, pos - max_chars // 4)
    end = min(len(text), start + max_chars)
    start = max(0, end - max_chars)
    excerpt = text[start:end].strip()
    return ("…" if start > 0 else "") + excerpt + ("…" if end < len(text) else "")


def highlight_html(text: str, terms: list[str]) -> str:
    """HTML 이스케이프 후 검색어를 <mark> 로 감쌉니다."""
    escaped = html.escape(text)
    if not terms:
        return escaped
    pattern = "|".join(re.escape(html.escape(t)) for t in sorted(terms, key=len, reverse=True))
    return re.sub(f"({pattern})", r"<mark>\1</mark>", escaped, flags=re.IGNORECASE)
