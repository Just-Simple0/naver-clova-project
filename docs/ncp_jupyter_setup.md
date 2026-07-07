# Naver Cloud Jupyter 실행 가이드

이 문서는 Naver Cloud 서버의 Jupyter Notebook에서 프로젝트를 실행하기 위한 최소 절차입니다.

## 1. 서버 접속 및 Jupyter 확인

강의 환경 기준으로 Jupyter는 서버 공인 IP의 8888 포트로 접속합니다.

```text
http://서버공인IP:8888
```

Naver Cloud ACG에서 8888 포트가 허용되어 있어야 합니다.

## 2. Jupyter가 아직 설치되지 않은 경우

서버 터미널에서 아래 명령어를 실행합니다.

```bash
apt-get update
apt install python3-pip -y
pip3 install jupyter
jupyter notebook --generate-config
jupyter notebook password
```

외부 접속을 허용하려면 Jupyter 설정 파일에서 아래 값을 수정합니다.

```python
c.ServerApp.ip = '*'
```

그 후 Jupyter를 실행합니다.

```bash
jupyter notebook --allow-root
```

## 3. GitHub Repository 가져오기

Jupyter Terminal 또는 서버 SSH 터미널에서 실행합니다.

```bash
cd ~
git clone https://github.com/Just-Simple0/naver-clova-project.git
cd naver-clova-project
git checkout feat/rag-chatbot
```

## 4. 패키지 설치

Naver Cloud Jupyter에서는 서버의 Python 환경에 바로 설치하는 방식이 가장 단순합니다.

```bash
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

Jupyter Notebook 셀에서 설치할 경우:

```python
%pip install --upgrade pip
%pip install -r ../requirements.txt
```

## 5. API 키 설정

```bash
cp .env.example .env
vi .env
```

`.env` 예시:

```env
DATA_GO_KR_SERVICE_KEY=your_public_data_key
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL_ID=gemini-2.5-flash
RAG_TOP_K=4
RAG_SCORE_THRESHOLD=0.5
STREAMLIT_SERVER_PORT=7860
```

API 키는 절대 GitHub에 커밋하지 않습니다.

## 6. 노트북 실행 순서

Jupyter 화면에서 아래 순서대로 실행합니다.

```text
notebooks/01_data_analysis.ipynb
notebooks/02_rag_chatbot.ipynb
```

개발자 B만 먼저 테스트할 경우 `reports/charger_analysis.md` placeholder 문서로도 RAG 구조 실행은 가능합니다. 다만 최종 답변 품질은 개발자 A가 실제 분석 결과를 리포트에 반영한 뒤 확인합니다.

## 7. Streamlit 접속

`notebooks/02_rag_chatbot.ipynb` 마지막 셀은 Streamlit 앱을 실행합니다.

노트북 밖 터미널에서 직접 실행할 경우:

```bash
streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port 7860
```

- `--server.address 0.0.0.0`: 서버 외부 접속 허용
- `--server.port 7860`: 서버 공인 IP의 7860 포트 사용

직접 접속 URL 예시:

```text
http://서버공인IP:7860
```

직접 접속을 사용할 경우 Naver Cloud ACG에서 7860 포트를 허용해야 합니다.

## 8. 포트 충돌 해결

Jupyter 8888 포트가 이미 점유된 경우:

```bash
sudo netstat -nap | grep 8888
sudo kill -9 <프로세스번호>
```

Streamlit 7860 포트가 이미 점유된 경우:

```bash
sudo netstat -nap | grep 7860
sudo kill -9 <프로세스번호>
```

## 9. 자주 나는 오류

### `No module named faiss`

```bash
python3 -m pip install faiss-cpu
```

### `GEMINI_API_KEY가 설정되지 않았습니다`

`.env` 파일 위치가 프로젝트 루트인지 확인합니다.

```text
naver-clova-project/.env
```

### 정상 질문도 거부됨

`RAG_SCORE_THRESHOLD` 값을 낮춥니다.

```env
RAG_SCORE_THRESHOLD=0.35
```

### 관계없는 질문도 답변함

`RAG_SCORE_THRESHOLD` 값을 높입니다.

```env
RAG_SCORE_THRESHOLD=0.55
```
