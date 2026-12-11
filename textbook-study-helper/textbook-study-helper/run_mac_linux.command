#!/bin/bash
# 더블클릭(macOS) 또는 ./run_mac_linux.command (Linux) 로 실행합니다.
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10 이상이 필요합니다: https://www.python.org/downloads/"
  read -r -p "Enter 를 누르면 창이 닫힙니다." _
  exit 1
fi

# 처음 한 번만: 가상환경 만들기
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate

# requirements.txt 가 바뀌었을 때만 패키지 설치
if ! cmp -s requirements.txt .venv/requirements.installed; then
  echo "필요한 패키지를 설치합니다. 처음에는 몇 분 걸릴 수 있습니다…"
  pip install --upgrade pip >/dev/null
  pip install -r requirements.txt && cp requirements.txt .venv/requirements.installed
fi

# 설정 파일이 없으면 예시에서 복사 (API 키는 .env 에 직접 넣으세요)
[ -f .env ] || cp .env.example .env

echo "앱을 시작합니다. 브라우저가 열리지 않으면 http://localhost:8501 로 접속하세요. 끄려면 이 창에서 Ctrl+C."
streamlit run app.py
