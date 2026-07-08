"""Reusable RAG engine for the EV charger analysis report."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
from typing import List, Optional

import faiss
from dotenv import load_dotenv
from google import genai
from google.genai import types
from sentence_transformers import SentenceTransformer

from residence_calculator import maybe_answer_residence_question


DEFAULT_EMBEDDING_MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_SYSTEM_PROMPT = " ".join(
    [
        "당신은 전기차 충전소 현황 분석 리포트를 근거로 답변하는 한국어 데이터 분석 어시스턴트입니다.",
        "반드시 제공된 컨텍스트에 근거해서만 답변하세요.",
        "컨텍스트에 없는 지역, 수치, 사실은 추측하지 마세요.",
        "답변에는 가능한 경우 핵심 근거와 분석 한계를 함께 포함하세요.",
    ]
)


@dataclass(frozen=True)
class RagConfig:
    project_root: Path
    report_path: Path
    gemini_api_key: str
    gemini_model_id: str
    top_k: int
    score_threshold: float
    embedding_model_id: str = DEFAULT_EMBEDDING_MODEL_ID

    @classmethod
    def from_env(cls, project_root: Optional[Path] = None) -> "RagConfig":
        root = project_root or Path(__file__).resolve().parent
        load_dotenv(root / ".env")

        return cls(
            project_root=root,
            report_path=root / "reports" / "charger_analysis.md",
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            gemini_model_id=os.getenv("GEMINI_MODEL_ID", "gemini-2.5-flash"),
            top_k=_env_int("RAG_TOP_K", 4),
            score_threshold=_env_float("RAG_SCORE_THRESHOLD", 0.5),
            embedding_model_id=os.getenv("EMBEDDING_MODEL_ID", DEFAULT_EMBEDDING_MODEL_ID),
        )


@dataclass(frozen=True)
class RagHit:
    source: str
    chunk_id: int
    text: str
    score: float

    def to_context_block(self) -> str:
        header = f"[source: {self.source}, chunk: {self.chunk_id}, score: {self.score:.3f}]"
        return f"{header}\n{self.text}"


@dataclass(frozen=True)
class RagResponse:
    answer: str
    context: str
    hits: List[RagHit]
    top_score: float


class RagEngine:
    """Loads the report, builds a FAISS index, and answers grounded questions."""

    def __init__(self, config: RagConfig):
        self.config = config
        self.report_text = read_report(config.report_path)
        chunks = chunk_text(self.report_text)
        self.docs = [
            {"source": config.report_path.name, "chunk_id": i, "text": chunk}
            for i, chunk in enumerate(chunks)
        ]
        if not self.docs:
            raise ValueError("분석 리포트에서 검색할 문단을 만들 수 없습니다.")

        self.embedder = SentenceTransformer(config.embedding_model_id)
        self.index = self._build_index()
        self.gemini_client = (
            genai.Client(api_key=config.gemini_api_key) if config.gemini_api_key else None
        )

    @classmethod
    def from_env(cls, project_root: Optional[Path] = None) -> "RagEngine":
        return cls(RagConfig.from_env(project_root))

    @property
    def doc_count(self) -> int:
        return len(self.docs)

    @property
    def embedding_dim(self) -> int:
        return self.index.d

    def retrieve(self, question: str, k: Optional[int] = None) -> List[RagHit]:
        question = question.strip()
        if not question:
            return []

        limit = min(max(k or self.config.top_k, 1), self.index.ntotal)
        q_emb = self.embedder.encode(
            [question],
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")
        scores, indices = self.index.search(q_emb, limit)

        hits = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            item = self.docs[int(idx)]
            hits.append(
                RagHit(
                    source=str(item["source"]),
                    chunk_id=int(item["chunk_id"]),
                    text=str(item["text"]),
                    score=float(score),
                )
            )
        return hits

    def build_context(self, hits: List[RagHit]) -> str:
        return "\n\n---\n\n".join(hit.to_context_block() for hit in hits)

    def answer(self, question: str) -> RagResponse:
        question = question.strip()
        if not question:
            return RagResponse("질문을 입력해 주세요.", "", [], 0.0)

        residence_answer = maybe_answer_residence_question(
            question,
            self.config.project_root / "data" / "processed" / "charger_clean.csv",
        )
        if residence_answer is not None:
            hits = []
            if residence_answer.context:
                hits.append(
                    RagHit(
                        source="charger_clean.csv",
                        chunk_id=0,
                        text=residence_answer.context,
                        score=residence_answer.score,
                    )
                )
            return RagResponse(
                residence_answer.answer,
                residence_answer.context,
                hits,
                residence_answer.score,
            )

        hits = self.retrieve(question)
        top_score = max((hit.score for hit in hits), default=0.0)
        if top_score < self.config.score_threshold:
            return RagResponse("문서에서 관련 내용을 찾지 못했습니다.", "", [], top_score)

        context = self.build_context(hits)
        user_prompt = "\n\n".join(
            [
                "질문:",
                question,
                "컨텍스트:",
                context,
                "위 컨텍스트만 근거로 한국어로 답변하세요.",
            ]
        )
        answer = self._gemini_chat(DEFAULT_SYSTEM_PROMPT, user_prompt)
        return RagResponse(answer, context, hits, top_score)

    def _build_index(self) -> faiss.IndexFlatIP:
        texts = [doc["text"] for doc in self.docs]
        embeddings = self.embedder.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
        ).astype("float32")
        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)
        return index

    def _gemini_chat(self, system_prompt: str, user_prompt: str) -> str:
        if self.gemini_client is None:
            return "GEMINI_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요."

        try:
            resp = self.gemini_client.models.generate_content(
                model=self.config.gemini_model_id,
                contents=user_prompt,
                config=types.GenerateContentConfig(system_instruction=system_prompt),
            )
        except Exception as exc:
            return f"Gemini 호출 중 오류가 발생했습니다: {exc}"

        return resp.text or "Gemini 응답이 비어 있습니다."


def read_report(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"분석 리포트가 없습니다: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("분석 리포트가 비어 있습니다.")
    return text


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> List[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size는 1 이상이어야 합니다.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap은 0 이상 chunk_size 미만이어야 합니다.")

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = max(0, end - overlap)
    return chunks


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default
