"""Responsive Streamlit UI for the EV charger RAG assistant."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import streamlit as st

from rag_engine import RagEngine, RagResponse


PROJECT_ROOT = Path(__file__).resolve().parent
EXAMPLE_QUESTIONS = [
    "대구에서 충전소가 가장 많은 구는 어디야?",
    "급속충전기 비율이 높은 지역은 어디야?",
    "충전기가 가장 많이 설치된 곳과 적게 설치된 곳을 비교해줘.",
    "동대구역과 가장 가까운 충전소까지의 거리는 얼마야?",
    "서울 강남구 충전소 현황 알려줘.",
]


def main() -> None:
    st.set_page_config(
        page_title="대구 EV 충전소 RAG",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    inject_styles()
    ensure_session_state()

    try:
        engine = load_engine()
    except Exception as exc:
        st.error(f"RAG 엔진 초기화에 실패했습니다: {exc}")
        st.stop()

    prompt = st.chat_input("질문 입력")
    if prompt:
        st.session_state.pending_question = prompt

    pending_question = st.session_state.pop("pending_question", None)
    if pending_question:
        submit_question(engine, pending_question)

    render_header(engine)
    chat_col, context_col = st.columns([1.25, 0.85], gap="large")

    with chat_col:
        render_examples()
        render_chat_history()

    with context_col:
        render_context_panel()


@st.cache_resource(show_spinner="RAG 인덱스를 준비하는 중입니다.")
def load_engine() -> RagEngine:
    return RagEngine.from_env(PROJECT_ROOT)


def ensure_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = []


def submit_question(engine: RagEngine, question: str) -> None:
    question = question.strip()
    if not question:
        return

    st.session_state.messages.append({"role": "user", "content": question})
    with st.spinner("답변 생성 중입니다."):
        response = engine.answer(question)
    st.session_state.messages.append(response_to_message(response))


def response_to_message(response: RagResponse) -> Dict[str, Any]:
    return {
        "role": "assistant",
        "content": response.answer,
        "context": response.context,
        "top_score": response.top_score,
        "hits": [
            {
                "source": hit.source,
                "chunk_id": hit.chunk_id,
                "score": hit.score,
                "text": hit.text,
            }
            for hit in response.hits
        ],
    }


def render_header(engine: RagEngine) -> None:
    st.markdown(
        f"""
        <section class="app-header">
          <div>
            <p class="eyebrow">Daegu EV Charger Report</p>
            <h1>대구 전기차 충전소 RAG</h1>
            <p class="lede">분석 리포트 기반으로 지역별 충전소 현황과 근거 컨텍스트를 확인합니다.</p>
          </div>
          <div class="header-stats">
            <span>{engine.doc_count} chunks</span>
            <span>{engine.embedding_dim} dim</span>
            <span>top-{engine.config.top_k}</span>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def render_examples() -> None:
    st.markdown(
        '<div class="panel-title" style="color:#182026;">예시 질문</div>',
        unsafe_allow_html=True,
    )
    cols = st.columns(2)
    for index, question in enumerate(EXAMPLE_QUESTIONS):
        with cols[index % 2]:
            st.button(
                question,
                key=f"example_{index}",
                use_container_width=True,
                on_click=queue_question,
                args=(question,),
            )


def queue_question(question: str) -> None:
    st.session_state.pending_question = question


def render_chat_history() -> None:
    st.markdown(
        '<div class="panel-title chat-title" style="color:#182026;">질문과 답변</div>',
        unsafe_allow_html=True,
    )
    if not st.session_state.messages:
        st.info("대구 충전소 수, 급속 비율, 이용 가능 상태 등을 질문해 보세요.")
        return

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and message.get("context"):
                score = message.get("top_score", 0.0)
                with st.expander(f"참조 컨텍스트 보기 · 최고 점수 {score:.3f}", expanded=False):
                    st.code(message["context"], language="markdown")


def render_context_panel() -> None:
    st.markdown(
        '<div class="panel-title" style="color:#182026;">최근 근거</div>',
        unsafe_allow_html=True,
    )
    latest = latest_assistant_message()
    if latest is None:
        st.info("답변이 생성되면 검색된 문서 청크가 여기에 표시됩니다.")
        return

    st.metric("검색 최고 점수", f"{latest.get('top_score', 0.0):.3f}")
    hits = latest.get("hits", [])
    if not hits:
        st.warning("표시할 참조 컨텍스트가 없습니다.")
        return

    for hit in hits:
        label = f"{hit['source']} · chunk {hit['chunk_id']} · score {hit['score']:.3f}"
        with st.expander(label, expanded=False):
            st.markdown(hit["text"])


def latest_assistant_message() -> Optional[Dict[str, Any]]:
    for message in reversed(st.session_state.messages):
        if message.get("role") == "assistant":
            return message
    return None


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --surface: #ffffff;
            --ink: #182026;
            --muted: #5f6f7a;
            --line: #dbe5df;
            --green: #16775b;
            --blue: #265fbd;
            --amber: #9a6a12;
        }

        .stApp {
            background: #f6f8f7;
            color: var(--ink);
        }

        .block-container {
            max-width: 1180px;
            padding-top: 2rem;
            padding-bottom: 5rem;
        }

        .app-header {
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 1.5rem;
            padding: 1.4rem 0 1.2rem;
            border-bottom: 1px solid var(--line);
            margin-bottom: 1.4rem;
        }

        .eyebrow {
            color: var(--green);
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0;
            margin: 0 0 0.35rem;
        }

        .app-header h1 {
            font-size: 3.1rem;
            line-height: 1.03;
            margin: 0;
            letter-spacing: 0;
            color: var(--ink);
        }

        .lede {
            margin: 0.75rem 0 0;
            color: var(--muted);
            font-size: 1rem;
            max-width: 40rem;
        }

        .header-stats {
            display: flex;
            gap: 0.55rem;
            flex-wrap: wrap;
            justify-content: flex-end;
            min-width: 12rem;
        }

        .header-stats span {
            background: var(--surface);
            border: 1px solid var(--line);
            color: var(--muted);
            border-radius: 999px;
            padding: 0.42rem 0.7rem;
            font-size: 0.82rem;
            white-space: nowrap;
        }

        .panel-title {
            color: var(--ink) !important;
            font-weight: 700;
            margin: 0.25rem 0 0.75rem;
        }

        .panel-title * {
            color: var(--ink) !important;
        }

        .chat-title {
            margin-top: 1.2rem;
        }

        div[data-testid="stChatMessage"] {
            background: var(--surface);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.85rem;
            margin-bottom: 0.85rem;
        }

        div[data-testid="stChatMessage"] p,
        div[data-testid="stChatMessage"] li,
        div[data-testid="stChatMessage"] span,
        div[data-testid="stChatMessage"] div {
            color: var(--ink) !important;
        }

        div[data-testid="stButton"] button {
            border-radius: 8px;
            border: 1px solid var(--line);
            background: var(--surface);
            color: var(--ink);
            min-height: 2.8rem;
            white-space: normal;
            text-align: left;
        }

        div[data-testid="stButton"] button:hover {
            border-color: var(--green);
            color: var(--green);
        }

        div[data-testid="stMetric"] {
            background: var(--surface);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 0.8rem;
        }

        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] div,
        div[data-testid="stMetric"] p {
            color: var(--ink) !important;
        }

        div[data-testid="stExpander"] details {
            background: var(--surface);
            border-color: var(--line);
            color: var(--ink);
        }

        div[data-testid="stExpander"] summary,
        div[data-testid="stExpander"] summary p,
        div[data-testid="stExpander"] summary span,
        div[data-testid="stExpander"] div,
        div[data-testid="stExpander"] p {
            color: var(--ink) !important;
        }

        div[data-testid="stCodeBlock"],
        div[data-testid="stCodeBlock"] pre,
        div[data-testid="stCodeBlock"] code {
            background: #eef3f1 !important;
            color: var(--ink) !important;
        }

        @media (max-width: 760px) {
            .block-container {
                padding: 1rem 0.8rem 5rem;
            }

            .app-header {
                align-items: flex-start;
                flex-direction: column;
            }

            .app-header h1 {
                font-size: 2.15rem;
            }

            .header-stats {
                justify-content: flex-start;
                min-width: 0;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
