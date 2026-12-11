# 📚 전공서적 학습 도우미 (Textbook Study Helper)

학생이 직접 올린 전공서적(PDF)을 **RAG(검색 증강 생성)** 방식으로 색인해 두고,
모르는 **전문 용어나 개념을 검색하면 교재의 해당 부분을 근거로 쉽게 풀어 설명**해 주는 웹 앱입니다.

![서재 화면](docs/screenshot-library.png)

## 주요 기능

| 화면 | 기능 |
|---|---|
| **① 서재** | 이미 배운(등록된) 전공서적 중 하나를 선택 · 새 전공서적 PDF 업로드 · 책 삭제 |
| **② 학습** | 선택한 책 안에서 검색 → **AI 설명** + **교재 근거(쪽 번호와 짧은 발췌)** |

- **두 가지 검색 방식**
  - 📖 *개념·용어 설명*: 한 줄 정의 → 쉽게 풀어 보기(비유·예시) → 교재에서 다루는 맥락 → 헷갈리기 쉬운 점
  - 💬 *자유 질문*: 핵심 답 → 단계별 설명 → 이해 확인 질문
- **함께 보면 좋은 용어**: 설명 끝에 교재 속 관련 용어 버튼이 나오고, 누르면 바로 그 용어를 검색합니다.
- **하이브리드 검색**: 키워드(BM25, 한국어 조사 제거 + 2-gram) + 의미(다국어 임베딩) 검색을 합쳐서
  “교착 상태”로 검색해도 “deadlock”이 쓰인 부분까지 찾아냅니다.
- **API 키가 없어도 동작**: AI 설명 없이 관련 쪽 찾기만으로도 쓸 수 있습니다.

## 저작권을 지키기 위한 설계

전공서적은 대부분 저작물이므로, 앱은 “책을 대신 나눠 주는 도구”가 아니라 **“가진 책을 더 잘 읽게 돕는 도구”**가 되도록 만들었습니다.

1. **원본 PDF를 저장하지 않습니다.** 업로드 시 메모리에서 텍스트만 뽑아 검색 색인(조각 + 벡터)을 만들고 원본은 버립니다.
2. **화면에는 짧은 발췌만** 보여 줍니다. 검색어 주변 최대 200자(`MAX_EXCERPT_CHARS`)와 쪽 번호만 표시하고, 전체 내용은 실제 책의 해당 쪽에서 보도록 안내합니다.
3. **AI가 원문을 옮겨 적지 않도록** 지시합니다. 직접 인용은 한 문장 이내로 제한하고, 나머지는 모두 풀어서 설명하며 `(p.쪽번호)` 출처를 답니다.
4. **업로드 전 이용 권한 확인**: 본인이 정당하게 소유·이용할 수 있는 자료인지 체크해야 업로드됩니다.
5. **색인은 GitHub에 올라가지 않습니다.** `data/`, `*.pdf`, `.env`는 `.gitignore`에 들어 있습니다.

> ⚠️ 여러 사람이 함께 쓰는 공개 서버에 배포하면 한 사람이 올린 책의 색인을 다른 사람도 검색할 수 있습니다.
> 공개 배포 시에는 로그인 기능을 붙여 사용자별 서재로 나누거나, 각자 로컬에서 실행하도록 안내하세요.
> (이 앱은 법률 자문이 아니며, 소속 학교·출판사의 이용 규정을 함께 확인하세요.)

## 동작 구조

```mermaid
flowchart LR
    A[PDF 업로드] --> B[쪽별 텍스트 추출<br/>pypdf]
    B --> C[조각 나누기<br/>700자, 120자 겹침]
    C --> D[(색인 저장<br/>chunks.json + embeddings.npy)]
    Q[학생 검색어] --> R{하이브리드 검색}
    D --> R
    R -->|상위 5개 조각| G[Claude<br/>근거 기반 설명 생성]
    R -->|짧은 발췌 + 쪽 번호| S[교재 근거 탭]
    G --> U[설명 탭 + 관련 용어]
```

## 빠른 시작 (더블클릭)

1. [Python 3.10 이상](https://www.python.org/downloads/)을 설치합니다. (Windows 는 설치 화면에서 **Add python.exe to PATH** 체크)
2. 실행 파일을 더블클릭합니다.
   - **Windows**: `run_windows.bat`
   - **macOS**: `run_mac_linux.command` (처음 한 번은 *우클릭 → 열기* 로 보안 경고를 통과)
   - **Linux**: 터미널에서 `./run_mac_linux.command`
3. 처음 실행 때 필요한 패키지를 자동 설치하고, 브라우저에서 http://localhost:8501 이 열립니다.
4. AI 설명을 쓰려면 자동으로 생긴 `.env` 파일에 `ANTHROPIC_API_KEY` 를 넣고 다시 실행하세요.

끌 때는 실행 창에서 `Ctrl + C` 를 누르거나 창을 닫으면 됩니다.

> **Windows 에서 “Python 3.10 or newer was not found” 가 나오면**
> Windows 에 기본으로 들어 있는 `python` 은 Microsoft Store 안내용 바로가기일 뿐 실제 Python 이 아닙니다.
> python.org 에서 Python 을 설치하고(**Add python.exe to PATH** 체크), 필요하면
> *설정 → 앱 → 고급 앱 설정 → 앱 실행 별칭* 에서 `python.exe`, `python3.exe` 를 끈 뒤 다시 실행하세요.

## 빠른 시작 (터미널)

```bash
git clone https://github.com/<your-id>/textbook-study-helper.git
cd textbook-study-helper
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # ANTHROPIC_API_KEY 값을 채우세요
streamlit run app.py
```

브라우저에서 http://localhost:8501 이 열립니다.

- **가볍게 실행하고 싶다면**: `requirements.txt`에서 `sentence-transformers`를 빼고 `.env`에 `USE_EMBEDDINGS=false`를 두면 키워드 검색만으로 동작합니다(설치 용량이 크게 줄어듭니다).
- 처음 의미 검색을 켜면 임베딩 모델(약 470MB)을 한 번 내려받습니다.

## 무료 배포 (Streamlit Community Cloud)

1. 이 저장소를 GitHub에 올립니다.
2. [share.streamlit.io](https://share.streamlit.io)에서 저장소와 `app.py`를 선택해 배포합니다.
3. 앱 설정 → **Secrets**에 `.streamlit/secrets.toml.example`의 내용을 붙여 넣고 API 키를 넣습니다.

> 참고: Community Cloud의 파일 저장소는 앱이 재시작되면 초기화되므로 올린 책을 다시 업로드해야 할 수 있습니다.
> 오래 보관하려면 `DATA_DIR`을 영구 디스크로 지정할 수 있는 서버(예: 학교 서버, Docker)에 배포하세요.

## 설정 (`.env`)

| 이름 | 기본값 | 설명 |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | AI 설명에 필요. 없으면 근거 찾기만 동작 |
| `LLM_MODEL` | `claude-sonnet-5-5` | 설명을 만드는 모델 |
| `USE_EMBEDDINGS` | `true` | 의미 검색 사용 여부 |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-small` | 한국어·영어 지원 임베딩 모델 |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `700` / `120` | 조각 크기와 겹침(글자 수) |
| `TOP_K` | `5` | AI에게 넘길 근거 조각 수 |
| `MAX_EXCERPT_CHARS` | `200` | 화면에 보여 줄 원문 발췌 최대 길이 |
| `DATA_DIR` | `data/library` | 색인 저장 위치 |

## 폴더 구조

```
textbook-study-helper/
├── app.py                 # Streamlit 화면 (서재 / 학습)
├── run_windows.bat        # Windows 더블클릭 실행
├── run_mac_linux.command  # macOS·Linux 더블클릭 실행
├── rag/
│   ├── config.py          # 환경 변수 설정
│   ├── pdf_loader.py      # PDF → (쪽 번호, 텍스트)
│   ├── chunker.py         # 쪽 단위 조각 나누기
│   ├── text_utils.py      # 한국어 토큰화, 발췌, 하이라이트
│   ├── bm25.py            # 키워드 검색
│   ├── embedder.py        # 의미 검색 임베딩
│   ├── retriever.py       # 하이브리드 검색
│   ├── store.py           # 서재(색인 저장/불러오기/삭제)
│   └── generator.py       # Claude 프롬프트·스트리밍·관련 용어 추출
├── tests/                 # pytest (GitHub Actions에서 자동 실행)
├── .streamlit/            # 업로드 한도, 테마, secrets 예시
├── requirements.txt
└── .env.example
```

## 테스트

```bash
pip install pytest reportlab
USE_EMBEDDINGS=false pytest -q
```

## 한계와 다음 단계

- **스캔(이미지)본 PDF**는 글자가 없어 색인되지 않습니다. OCR 처리된 PDF를 올리거나, `ocrmypdf` 같은 도구로 먼저 변환하세요.
- 수식·표·그림 속 글자는 추출이 불완전할 수 있습니다.
- 확장 아이디어: 사용자 로그인과 개인 서재, 단원(목차) 범위 지정 검색, 검색 기록 기반 복습 퀴즈, 용어집 내보내기.
