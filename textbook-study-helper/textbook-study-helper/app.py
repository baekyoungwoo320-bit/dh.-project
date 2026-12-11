"""전공서적 학습 도우미 (Streamlit)

화면 1: 공부할 책 선택 + 새 전공서적(PDF) 업로드
화면 2: 선택한 책 안에서 검색 → 교재 근거 + AI 설명

실행: streamlit run app.py
"""
from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from rag import config, generator
from rag.chunker import chunk_pages
from rag.embedder import load_embedder
from rag.pdf_loader import extract_pages
from rag.retriever import Retriever
from rag.store import Library
from rag.text_utils import highlight_html, make_excerpt, query_terms

st.set_page_config(page_title="전공서적 학습 도우미", page_icon="📚", layout="wide")

st.markdown(
    """
    <style>
      .src-card {border-left: 3px solid #4f7cff; padding: .45rem .8rem; margin: .4rem 0;
                 background: rgba(79,124,255,.06); border-radius: 4px; font-size: .92rem; line-height: 1.55;}
      .src-card .pg {font-weight: 700; color: #4f7cff; margin-right: .4rem;}
      mark {background: #ffe58a; padding: 0 .1rem; border-radius: 2px;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- 공용 리소스
@st.cache_resource
def get_library() -> Library:
    return Library(config.DATA_DIR)


@st.cache_resource(show_spinner="의미 검색 모델을 불러오는 중… (처음 한 번만)")
def get_embedder():
    return load_embedder(config.EMBEDDING_MODEL) if config.USE_EMBEDDINGS else None


@st.cache_resource(show_spinner="교재 색인을 불러오는 중…", max_entries=8)
def get_retriever(book_id: str, updated_at: str) -> Retriever:  # updated_at: 캐시 무효화용
    return Retriever(get_library().load(book_id), get_embedder(), config.DENSE_WEIGHT)


def get_api_key() -> str | None:
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return key
    try:
        return st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:  # noqa: BLE001 - secrets.toml 이 없을 때
        return None


def init_state() -> None:
    defaults = {"page": "library", "book_id": None, "history": [], "pending": None, "flash": None}
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def go(page: str, book_id: str | None = None) -> None:
    st.session_state.page = page
    if book_id is not None:
        st.session_state.book_id = book_id
        st.session_state.history = []
    st.rerun()


# ---------------------------------------------------------------- 화면 1: 서재
def ingest(file, title: str, subject: str) -> None:
    progress = st.progress(0, text="PDF 에서 글자를 추출하는 중…")
    try:
        pages, total_pages = extract_pages(file.getvalue())
    except Exception as exc:  # noqa: BLE001
        progress.empty()
        st.error(f"PDF 를 읽지 못했습니다: {exc}")
        return
    if not pages:
        progress.empty()
        st.error("텍스트를 찾지 못했습니다. 스캔(이미지)본 PDF 라면 OCR 처리된 PDF 로 다시 올려 주세요.")
        return

    progress.progress(15, text="본문을 검색용 조각으로 나누는 중…")
    chunks = chunk_pages(pages, config.CHUNK_SIZE, config.CHUNK_OVERLAP)

    embedder = get_embedder()
    embeddings = None
    if embedder is not None:
        def on_progress(done: int, total: int) -> None:
            progress.progress(15 + int(80 * done / total), text=f"의미 검색 색인 만드는 중… ({done}/{total})")

        embeddings = embedder.embed_passages([c["text"] for c in chunks], progress=on_progress)

    get_library().save(
        title=title,
        subject=subject,
        chunks=chunks,
        num_pages=total_pages,
        embeddings=embeddings,
        embedding_model=embedder.model_name if embedder else None,
    )
    progress.progress(100, text="완료!")
    skipped = total_pages - len(pages)
    note = f" (글자가 없는 {skipped}쪽은 건너뜀)" if skipped else ""
    st.session_state.flash = f"‘{title}’ 등록 완료 — {total_pages}쪽, 검색 조각 {len(chunks)}개{note}"
    st.rerun()


def render_library() -> None:
    st.title("📚 전공서적 학습 도우미")
    st.caption("이미 배운 전공서적을 고르고, 모르는 용어나 개념을 교재 내용에 근거해 찾아보세요.")

    if st.session_state.flash:
        st.success(st.session_state.flash)
        st.session_state.flash = None

    library = get_library()
    books = library.list_books()
    left, right = st.columns([3, 2], gap="large")

    with left:
        st.subheader("① 공부할 책 선택")
        if not books:
            st.info("아직 등록된 전공서적이 없습니다. 오른쪽에서 PDF 를 업로드해 주세요.")
        else:
            by_id = {b["id"]: b for b in books}
            selected = st.radio(
                "내 서재",
                list(by_id),
                format_func=lambda i: f"{by_id[i]['title']}  ·  {by_id[i].get('subject') or '과목 미지정'}",
                label_visibility="collapsed",
            )
            book = by_id[selected]
            search_kind = "의미 + 키워드 검색" if book.get("embedding_model") else "키워드 검색"
            st.caption(
                f"{book['num_pages']}쪽 · 검색 조각 {book['num_chunks']}개 · {search_kind} · 등록 {book['created_at'][:10]}"
            )
            c1, c2 = st.columns([3, 1])
            if c1.button("이 책으로 공부하기 →", type="primary"):
                go("study", selected)
            with c2.popover("🗑 삭제"):
                st.write(f"‘{book['title']}’의 색인을 삭제합니다. 되돌릴 수 없습니다.")
                if st.button("삭제", key=f"delete_{selected}"):
                    library.delete(selected)
                    get_retriever.clear()
                    st.rerun()

    with right:
        st.subheader("② 새 전공서적 업로드")
        with st.form("upload", clear_on_submit=True):
            file = st.file_uploader("PDF 파일", type=["pdf"])
            title = st.text_input("책 제목", placeholder="예: 운영체제 (10판)")
            subject = st.text_input("과목", placeholder="예: 운영체제")
            agree = st.checkbox("본인이 정당하게 소유하거나 이용 권한이 있는 자료이며, 개인 학습 목적으로만 사용합니다.")
            submitted = st.form_submit_button("업로드하고 색인 만들기", type="primary")

        if submitted:
            if file is None:
                st.warning("PDF 파일을 선택해 주세요.")
            elif not agree:
                st.warning("이용 권한 확인란에 체크해 주세요.")
            else:
                ingest(file, title.strip() or Path(file.name).stem, subject)

        st.caption(
            "🔒 원본 PDF 는 저장하지 않고, 검색에 필요한 색인만 이 서버에 보관합니다. "
            "검색 결과에는 원문 전체가 아닌 짧은 발췌와 쪽 번호만 표시됩니다."
        )


# ---------------------------------------------------------------- 화면 2: 학습
def request_search(term: str) -> None:
    """관련 용어 버튼 → 그 용어로 바로 다시 검색."""
    st.session_state.pending = (term, "explain")


def run_search(query: str, mode: str, retriever: Retriever, book: dict) -> None:
    hits = retriever.search(query, config.TOP_K)
    terms = query_terms(query)
    result = {
        "query": query,
        "mode": mode,
        "sources": [
            {"page": h.page, "excerpt": make_excerpt(h.text, terms, config.MAX_EXCERPT_CHARS)} for h in hits
        ],
        "answer": None,
        "related": [],
        "error": None,
    }

    api_key = get_api_key()
    if hits and api_key:
        st.markdown(f"#### 🔎 {query}")
        try:
            full = st.write_stream(
                generator.stream_answer(
                    api_key=api_key,
                    model=config.LLM_MODEL,
                    max_tokens=config.LLM_MAX_TOKENS,
                    query=query,
                    hits=hits,
                    mode=mode,
                    book_title=book["title"],
                )
            )
            result["answer"], result["related"] = generator.split_related(str(full))
        except Exception as exc:  # noqa: BLE001
            result["error"] = f"AI 설명을 만들지 못했습니다: {exc}"

    st.session_state.history.insert(0, result)
    st.rerun()


def render_result(result: dict, idx: int) -> None:
    terms = query_terms(result["query"])
    if not result["sources"]:
        st.warning("이 책에서 관련 내용을 찾지 못했습니다. 다른 표현이나 영어 원어로도 검색해 보세요.")
        return

    tab_answer, tab_sources = st.tabs(["설명", f"교재 근거 ({len(result['sources'])})"])
    with tab_answer:
        if result["answer"]:
            st.markdown(result["answer"])
        elif result["error"]:
            st.error(result["error"])
        else:
            st.info(
                "AI 설명을 보려면 ANTHROPIC_API_KEY 를 설정하세요. (README 참고) "
                "지금은 ‘교재 근거’ 탭에서 관련 쪽을 확인할 수 있습니다."
            )
        if result["related"]:
            st.markdown("**함께 보면 좋은 용어**")
            with st.container(horizontal=True):
                for j, term in enumerate(result["related"]):
                    st.button(term, key=f"rel_{idx}_{j}", on_click=request_search, args=(term,))

    with tab_sources:
        for src in result["sources"]:
            st.markdown(
                f"<div class='src-card'><span class='pg'>p.{src['page']}</span>"
                f"{highlight_html(src['excerpt'], terms)}</div>",
                unsafe_allow_html=True,
            )
        st.caption("저작권 보호를 위해 원문은 검색어 주변 일부만 보여 줍니다. 전체 내용은 책의 해당 쪽에서 확인하세요.")


def render_study() -> None:
    library = get_library()
    book = library.get_meta(st.session_state.book_id)
    if book is None:
        go("library")
        return

    retriever = get_retriever(book["id"], book["updated_at"])

    with st.sidebar:
        st.markdown(f"### 📘 {book['title']}")
        st.caption(book.get("subject") or "과목 미지정")
        if st.button("← 다른 책 고르기"):
            go("library")
        st.divider()
        st.markdown(f"**검색 방식**: {'의미 + 키워드' if retriever.semantic else '키워드'}")
        st.markdown(f"**AI 설명**: {'켜짐' if get_api_key() else '꺼짐 (API 키 없음)'}")
        if st.session_state.history and st.button("검색 기록 지우기"):
            st.session_state.history = []
            st.rerun()

    st.title(f"📘 {book['title']}")
    st.caption("궁금한 용어나 질문을 입력하면, 이 책에서 관련된 부분을 찾아 쉽게 설명해 드립니다.")

    with st.form("search", clear_on_submit=False):
        c1, c2, c3 = st.columns([6, 2, 1], vertical_alignment="bottom")
        query = c1.text_input("검색", placeholder="예: 교착 상태 / 페이지 교체 알고리즘은 왜 필요한가요?")
        mode = c2.selectbox("방식", list(generator.MODE_LABELS), format_func=generator.MODE_LABELS.get)
        submitted = c3.form_submit_button("검색", type="primary")

    if st.session_state.pending:
        query, mode = st.session_state.pending
        st.session_state.pending = None
        submitted = True

    if submitted and query.strip():
        run_search(query.strip(), mode, retriever, book)

    history = st.session_state.history
    for idx, result in enumerate(history):
        label = f"{generator.MODE_LABELS[result['mode']].split(' ', 1)[0]} {result['query']}"
        if idx == 0:
            st.markdown(f"#### 🔎 {result['query']}")
            render_result(result, idx)
            if len(history) > 1:
                st.divider()
                st.markdown("##### 이전 검색")
        else:
            with st.expander(label):
                render_result(result, idx)


# ---------------------------------------------------------------- 진입점
init_state()
if st.session_state.page == "study" and st.session_state.book_id:
    render_study()
else:
    render_library()
