
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from .chunking import chunk_pages
from .config import INSUFFICIENT_INFO, Settings
from .embeddings import Embedder
from .llm import GroqLLM
from .loader import list_documents, load_corpus
from .prompting import build_condense_messages, build_messages, format_source
from .vectorstore import RetrievedChunk, VectorStore


def normalize_citations(text: str) -> str:
    """Uniformise les citations : 【1】, ［1］ ou [1, 2] → [1] / [1][2]."""
    text = re.sub(r"[【［]\s*([\d,\s]+?)\s*[】］]", r"[\1]", text)
    return re.sub(r"\[(\d+(?:\s*,\s*\d+)+)\]",
                  lambda m: "".join(f"[{n}]" for n in re.findall(r"\d+", m.group(1))), text)


@dataclass
class RAGAnswer:
    question: str
    search_query: str
    answer: str
    retrieved: list[RetrievedChunk]
    cited: list[RetrievedChunk]
    insufficient: bool
    messages: list[dict] = field(default_factory=list)
    timings: dict = field(default_factory=dict)

    def sources_summary(self) -> list[str]:
        """Sources uniques citées (ou récupérées si le LLM n'a rien cité)."""
        chunks = self.cited or ([] if self.insufficient else self.retrieved)
        seen, out = set(), []
        for c in chunks:
            label = format_source(c.metadata)
            if label not in seen:
                seen.add(label)
                out.append(label)
        return out


class RAGPipeline:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.embedder = Embedder(self.settings.embedding_model)
        self.store = VectorStore(self.settings.chroma_dir, self.settings.collection_name)
        self._llm: GroqLLM | None = None

    # ------------------------------------------------------------------ #
    # Ingestion : Loading → Parsing → Chunking → Embeddings → Indexing
    # ------------------------------------------------------------------ #
    def build_index(self, reset: bool = True) -> dict:
        s = self.settings
        t0 = time.perf_counter()
        docs = list_documents(s.corpus_dir)
        if not docs:
            raise FileNotFoundError(
                f"Aucun document dans {s.corpus_dir}. Lancez : python scripts/download_corpus.py"
            )
        pages = load_corpus(s.corpus_dir)
        chunks = chunk_pages(pages, s.chunk_size, s.chunk_overlap)
        if reset:
            self.store.reset()
        self.store.add_chunks(chunks, self.embedder)
        return {
            "documents": len(docs),
            "pages": len(pages),
            "chunks": len(chunks),
            "seconds": round(time.perf_counter() - t0, 1),
        }

    def ensure_index(self) -> dict | None:
        """Construit l'index s'il est vide ; renvoie les stats si construit."""
        if self.store.count() == 0:
            return self.build_index()
        return None

    # ------------------------------------------------------------------ #
    # Requête : Retrieval → Context Augmentation → Generation
    # ------------------------------------------------------------------ #
    @property
    def llm(self) -> GroqLLM:
        if self._llm is None:
            s = self.settings
            self._llm = GroqLLM(s.groq_api_key, s.groq_model, s.temperature, s.max_tokens)
        return self._llm

    def set_model(self, model: str) -> None:
        self.settings.groq_model = model
        if self._llm is not None:
            self._llm.model = model

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        return self.store.search(self.embedder.embed_query(query), top_k or self.settings.top_k)

    def condense_question(self, question: str, history: list[dict]) -> str:
        if not history:
            return question
        try:
            rewritten = self.llm.chat(build_condense_messages(question, history), max_tokens=200)
            return rewritten.strip().strip('"«» ') or question
        except Exception:
            return question

    def ask(self, question: str, history: list[dict] | None = None,
            top_k: int | None = None, min_score: float | None = None,
            use_history: bool = True) -> RAGAnswer:
        timings: dict[str, float] = {}
        min_score = self.settings.min_score if min_score is None else min_score

        t = time.perf_counter()
        search_query = self.condense_question(question, history or []) if use_history else question
        timings["reformulation"] = time.perf_counter() - t

        t = time.perf_counter()
        retrieved = self.retrieve(search_query, top_k)
        timings["retrieval"] = time.perf_counter() - t

        best = retrieved[0].score if retrieved else 0.0
        if not retrieved or best < min_score:
            # Garde-fou : aucun passage suffisamment proche → pas d'appel au LLM.
            return RAGAnswer(question, search_query, INSUFFICIENT_INFO, retrieved, [], True,
                             timings={k: round(v, 2) for k, v in timings.items()})

        messages = build_messages(search_query, retrieved)
        t = time.perf_counter()
        answer = self.llm.chat(messages)
        timings["generation"] = time.perf_counter() - t

        answer = normalize_citations(answer)
        insufficient = INSUFFICIENT_INFO.lower()[:60] in answer.lower()
        cited_ids = {int(n) for group in re.findall(r"\[([\d,\s]+)\]", answer)
                     for n in re.findall(r"\d+", group)}
        cited = [c for c in retrieved if c.rank in cited_ids]
        return RAGAnswer(question, search_query, answer, retrieved, cited, insufficient, messages,
                         timings={k: round(v, 2) for k, v in timings.items()})
