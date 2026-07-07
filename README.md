# EV Charger RAG Assistant

공공데이터 API 기반 전기차 충전소 현황 분석 결과를 RAG 챗봇으로 질의응답하는 2일 미니 프로젝트입니다.

## 프로젝트 목표

- 공공데이터포털 전기차 충전소 API로 충전소 데이터를 수집합니다.
- pandas로 지역별 충전소 수, 급속/완속 비율, 이용 가능 상태를 간단히 분석합니다.
- 분석 결과를 Markdown 리포트로 정리합니다.
- 리포트를 FAISS 기반 RAG 인덱스로 만들고 Streamlit 반응형 웹 UI에서 근거 기반 답변을 제공합니다.

## 2인 역할 분담

| 담당 | 역할 | 주요 산출물 |
|---|---|---|
| 김재민 | 데이터/API/분석 | `notebooks/01_data_analysis.ipynb`, `reports/charger_analysis.md`, `figures/` |
| 김태환 | RAG/챗봇/GitHub | `notebooks/02_rag_chatbot.ipynb`, `streamlit_app.py`, GitHub 구조, README |

## 폴더 구조

```text
naver-clova-project/
├─ README.md
├─ requirements.txt
├─ .env.example
├─ .gitignore
├─ rag_engine.py
├─ streamlit_app.py
├─ notebooks/
│  ├─ 01_data_analysis.ipynb
│  └─ 02_rag_chatbot.ipynb
├─ data/
│  ├─ raw/
│  ├─ processed/
│  └─ sample/
├─ reports/
│  └─ charger_analysis.md
├─ figures/
├─ rag_index/
└─ docs/
   ├─ ncp_jupyter_setup.md
   ├─ project_plan.md
   └─ demo_questions.md
```

## Naver Cloud Jupyter 실행 방법

이 프로젝트는 **Naver Cloud 서버의 Jupyter Notebook**에서 실행하는 것을 기준으로 합니다. 서버에서 Jupyter가 이미 열려 있다면 아래만 진행하면 됩니다.

```bash
cd ~
git clone https://github.com/Just-Simple0/naver-clova-project.git
cd naver-clova-project
git checkout feat/rag-chatbot
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
cp .env.example .env
```

`.env` 파일에 개인 API 키를 입력합니다. `.env`는 GitHub에 올리지 않습니다.

```env
DATA_GO_KR_SERVICE_KEY=your_public_data_key
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_ID=gemini-2.5-flash
RAG_TOP_K=4
RAG_SCORE_THRESHOLD=0.5
STREAMLIT_SERVER_PORT=7860
```

Jupyter 화면에서 아래 노트북을 순서대로 실행합니다.

1. `notebooks/01_data_analysis.ipynb`  
   API 수집, 전처리, EDA, 분석 리포트 생성

2. `notebooks/02_rag_chatbot.ipynb`  
   분석 리포트 로딩, 청킹, FAISS 인덱스 생성, Streamlit 웹 UI 실행

Naver Cloud 서버/Jupyter 최초 설정은 `docs/ncp_jupyter_setup.md`를 참고합니다.

## NCP 포트 체크

- Jupyter 접속: 서버 공인 IP의 `8888` 포트 사용
- Streamlit 접속: 서버 공인 IP의 `7860` 포트 사용 가능

포트가 막혀 있으면 Naver Cloud ACG에서 해당 포트를 허용해야 합니다.

Streamlit 앱을 터미널에서 직접 실행할 수도 있습니다.

```bash
streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port 7860
```

## 로컬 실행 방법

로컬 PC에서 테스트할 때만 가상환경을 사용합니다.

```bash
git clone https://github.com/Just-Simple0/naver-clova-project.git
cd naver-clova-project
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port 7860
```

## Git 협업 규칙

- `main`: 발표 가능한 안정 버전
- `feat/data-analysis`: 개발자 A 작업 브랜치
- `feat/rag-chatbot`: 개발자 B 작업 브랜치

커밋 메시지 예시:

```text
feat: add rag chatbot notebook skeleton
feat: generate charger analysis report
fix: handle empty report file in rag loader
docs: update demo questions
```

## 발표 데모 질문

- 대구에서 충전소가 가장 많은 구는 어디야?
- 급속충전기 비율이 높은 지역은 어디야?
- 이용 가능한 충전기가 많은 지역은 어디야?
- 이 분석에 사용한 데이터 기준을 설명해줘.
- 서울 강남구 충전소 현황 알려줘.  
  → 분석 범위 밖이면 문서에 근거가 없다고 답변
