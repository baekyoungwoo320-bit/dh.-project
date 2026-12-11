"""앱 전역 설정. 모든 값은 환경 변수(.env)로 바꿀 수 있습니다."""
from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv 가 없어도 동작
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

# 색인(조각 + 벡터)이 저장되는 곳. 원본 PDF 는 저장하지 않습니다.
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data" / "library"))

# 의미 검색용 임베딩 모델 (한국어·영어 모두 지원하는 다국어 모델)
USE_EMBEDDINGS = os.getenv("USE_EMBEDDINGS", "true").lower() in ("1", "true", "yes")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")

# 설명을 만들어 주는 LLM (Anthropic Claude)
LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "1500"))

# 조각 나누기 / 검색
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "700"))        # 글자 수
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "120"))  # 앞 조각과 겹치는 글자 수
TOP_K = int(os.getenv("TOP_K", "5"))                    # LLM 에 넘길 근거 조각 수
DENSE_WEIGHT = float(os.getenv("DENSE_WEIGHT", "0.6"))  # 의미 검색 : 키워드 검색 비중

# 저작권 보호: 화면에 보여 주는 원문 발췌의 최대 길이
MAX_EXCERPT_CHARS = int(os.getenv("MAX_EXCERPT_CHARS", "200"))
