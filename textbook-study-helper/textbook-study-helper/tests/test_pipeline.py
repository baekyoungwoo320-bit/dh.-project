import io

import numpy as np
import pytest

from rag.chunker import chunk_pages
from rag.generator import build_prompt, split_related
from rag.retriever import Hit, Retriever
from rag.store import Book, Library
from rag.text_utils import highlight_html, make_excerpt, query_terms, strip_josa, tokenize

PAGES = [
    (12, "교착 상태(deadlock)는 두 개 이상의 프로세스가 서로가 가진 자원을 기다리며 무한히 멈춰 있는 상태이다. "
         "교착 상태가 발생하려면 상호 배제, 점유 대기, 비선점, 순환 대기의 네 조건이 동시에 성립해야 한다."),
    (45, "페이지 교체 알고리즘은 물리 메모리가 가득 찼을 때 어떤 페이지를 내보낼지 결정한다. "
         "대표적으로 FIFO, LRU, 최적(OPT) 알고리즘이 있다."),
    (78, "스케줄링(scheduling)은 CPU 를 어떤 프로세스에 할당할지 정하는 일이다. 라운드 로빈은 시간 할당량을 사용한다."),
]


def test_strip_josa_and_tokenize():
    assert strip_josa("교착상태는") == "교착상태"
    assert strip_josa("메모리에서") == "메모리"
    toks = tokenize("교착상태는 Deadlock")
    assert "교착상태" in toks and "교착" in toks and "deadlock" in toks


def test_query_terms():
    assert query_terms("교착 상태란 무엇인가요?")[:2] == ["교착", "상태"]


def test_chunking_keeps_pages_and_size():
    long_page = [(3, " ".join(f"문장 번호 {i} 입니다." for i in range(200)))]
    chunks = chunk_pages(long_page + PAGES, chunk_size=200, overlap=40)
    assert all(len(c["text"]) <= 200 for c in chunks)
    assert {c["page"] for c in chunks} == {3, 12, 45, 78}
    assert [c["id"] for c in chunks] == list(range(len(chunks)))


def _retriever():
    return Retriever(Book(meta={"id": "x", "embedding_model": None}, chunks=chunk_pages(PAGES)))


def test_keyword_retrieval_finds_right_page():
    r = _retriever()
    assert r.search("교착상태의 조건", k=1)[0].page == 12
    assert r.search("LRU 알고리즘", k=1)[0].page == 45
    assert r.search("라운드 로빈", k=1)[0].page == 78
    assert r.search("양자역학", k=3) == []


def test_excerpt_is_short_and_centered():
    text = "가" * 500 + " 교착 상태 " + "나" * 500
    ex = make_excerpt(text, ["교착"], 200)
    assert "교착" in ex and len(ex) <= 202
    assert "<mark>교착</mark>" in highlight_html(ex, ["교착"])
    assert "&lt;b&gt;" in highlight_html("<b>", [])


def test_split_related():
    body, rel = split_related("설명입니다.\n\nRELATED: 상호 배제, 순환 대기, 은행원 알고리즘")
    assert body == "설명입니다."
    assert rel == ["상호 배제", "순환 대기", "은행원 알고리즘"]
    assert split_related("관련 없음") == ("관련 없음", [])


def test_prompt_contains_pages():
    hits = [Hit({"page": 12, "text": "본문"}, 1.0)]
    prompt = build_prompt("교착 상태", hits, "explain", "운영체제")
    assert "(p.12)" in prompt and "한 줄 정의" in prompt


def test_library_roundtrip(tmp_path):
    lib = Library(tmp_path)
    chunks = chunk_pages(PAGES)
    emb = np.random.rand(len(chunks), 4).astype(np.float32)
    book_id = lib.save(title="운영체제", subject="OS", chunks=chunks, num_pages=100,
                       embeddings=emb, embedding_model="m")
    assert lib.list_books()[0]["title"] == "운영체제"
    book = lib.load(book_id)
    assert book.chunks == chunks and book.embeddings.shape == emb.shape
    with pytest.raises(ValueError):
        lib.load("../../etc")
    lib.delete(book_id)
    assert lib.list_books() == []


def test_pdf_extraction():
    pytest.importorskip("reportlab")
    from reportlab.pdfgen import canvas

    from rag.pdf_loader import extract_pages

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 720, "A deadlock occurs when processes wait for each other forever.")
    c.showPage()
    c.showPage()  # 빈 쪽
    c.drawString(72, 720, "Page replacement: FIFO, LRU and OPT.")
    c.save()
    pages, total = extract_pages(buf.getvalue())
    assert total == 3
    assert [p for p, _ in pages] == [1, 3]
    assert "deadlock" in pages[0][1]


class _FakeEmbedder:
    """의미 검색 경로 테스트용: 단어 존재 여부로 만든 가짜 벡터."""
    model_name = "fake"
    vocab = ["교착", "페이지", "스케줄링"]

    def _vec(self, text):
        v = np.array([1.0 if w in text else 0.0 for w in self.vocab], dtype=np.float32)
        return v / (np.linalg.norm(v) or 1)

    def embed_query(self, q):
        return self._vec(q)


def test_hybrid_retrieval_uses_embeddings():
    emb = _FakeEmbedder()
    chunks = chunk_pages(PAGES)
    vectors = np.vstack([emb._vec(c["text"]) for c in chunks])
    book = Book(meta={"id": "x", "embedding_model": "fake"}, chunks=chunks, embeddings=vectors)
    r = Retriever(book, emb)
    assert r.semantic
    assert r.search("페이지", k=1)[0].page == 45
    # 모델이 다르면 의미 검색을 끄고 키워드 검색으로 돌아감
    book.meta["embedding_model"] = "other"
    assert not Retriever(book, emb).semantic


EN_PAGES = [
    (7, "A deadlock is a situation in which every process in a set is waiting for another process. "
        "Four necessary conditions: mutual exclusion, hold-and-wait, no preemption, and circular wait."),
    (10, "Page replacement is required when a page fault occurs. Algorithms include FIFO, LRU and OPT. "
         "Belady's anomaly: more frames can cause more page faults."),
    (5, "Round-robin scheduling assigns each process a fixed time quantum. "
        "Shortest-job-first may cause starvation, which aging prevents."),
]


@pytest.mark.parametrize(
    "query,page",
    [
        ("What is a deadlock?", 7), ("deadlocks", 7), ("hold and wait", 7),
        ("page faults", 10), ("LRU", 10), ("Belady's anomaly", 10),
        ("round robin", 5), ("shortest job first", 5), ("starvation", 5),
    ],
)
def test_english_textbook_retrieval(query, page):
    r = Retriever(Book(meta={"id": "x", "embedding_model": None}, chunks=chunk_pages(EN_PAGES)))
    assert r.search(query, k=1)[0].page == page


def test_english_tokenize_hyphen_and_plural():
    toks = tokenize("Round-robin faults policies class")
    assert {"round-robin", "round", "robin", "fault", "policy", "class"} <= set(toks)
