# 프로젝트 계획

## 프로젝트명

공공데이터 API 기반 전기차 충전소 현황 분석 RAG 챗봇

## 목표

공공데이터 API로 수집한 전기차 충전소 데이터를 간단히 분석하고, 분석 결과 리포트를 RAG 챗봇이 근거로 활용해 자연어 질의응답을 제공합니다.

## MVP 범위

- 분석 지역: 대구광역시
- 핵심 지표 3개
  - 지역별 충전소 수
  - 급속충전기 비율
  - 이용 가능 충전기 비율
- RAG 기능
  - Markdown 리포트 로딩
  - 문서 청킹
  - FAISS 벡터 검색
  - Gemini 기반 답변 생성
  - 참조 컨텍스트 표시
  - 문서 밖 질문 거부

## 역할 분담

| 담당 | 역할 | 산출물 |
|---|---|---|
| 개발자 A | API 수집, 전처리, EDA, 리포트 생성 | `01_data_analysis.ipynb`, `charger_analysis.md`, 그래프 |
| 개발자 B | GitHub 구조, RAG, Streamlit 웹 UI, README | `02_rag_chatbot.ipynb`, `streamlit_app.py`, RAG 데모, 실행 가이드 |

## 2일 일정

### Day 1

- A: API 연결, 샘플 수집, 전처리, 기본 EDA
- B: GitHub 구조 세팅, RAG 코드 골격, Gemini 연결 테스트

### Day 2

- A: 분석 결과 확정, 리포트 업데이트, 발표용 그래프 정리
- B: Streamlit 챗봇 UI 완성, 문서 밖 질문 거부 처리, README 보완

## 완료 기준

- `notebooks/01_data_analysis.ipynb` 실행 결과로 분석 리포트가 생성됨
- `notebooks/02_rag_chatbot.ipynb`에서 분석 리포트를 기반으로 답변 생성 가능
- 답변과 함께 참조 컨텍스트가 표시됨
- 분석 범위 밖 질문에 대해 거부 메시지를 반환함
