
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


@dataclass
class Settings:
    # Chemins
    corpus_dir: Path = field(default_factory=lambda: ROOT_DIR / _env("CORPUS_DIR", "data/corpus"))
    chroma_dir: Path = field(default_factory=lambda: ROOT_DIR / _env("CHROMA_DIR", "storage/chroma"))
    collection_name: str = field(default_factory=lambda: _env("COLLECTION_NAME", "corpus_ia"))

    # Chunking
    chunk_size: int = field(default_factory=lambda: int(_env("CHUNK_SIZE", "900")))
    chunk_overlap: int = field(default_factory=lambda: int(_env("CHUNK_OVERLAP", "150")))

    # Embeddings (modèle multilingue : corpus et questions en français)
    embedding_model: str = field(default_factory=lambda: _env("EMBEDDING_MODEL", "intfloat/multilingual-e5-small"))

    # Retrieval
    top_k: int = field(default_factory=lambda: int(_env("TOP_K", "5")))
    # Score cosinus minimal du meilleur chunk ; en dessous, on déclare
    # l'information insuffisante sans appeler le LLM. Calibré sur le corpus :
    # questions du corpus 0.84–0.93, questions hors sujet 0.75–0.84.
    min_score: float = field(default_factory=lambda: float(_env("MIN_SCORE", "0.80")))

    # LLM (Groq)
    groq_api_key: str = field(default_factory=lambda: _env("GROQ_API_KEY", ""))
    groq_model: str = field(default_factory=lambda: _env("GROQ_MODEL", "openai/gpt-oss-120b"))
    temperature: float = field(default_factory=lambda: float(_env("TEMPERATURE", "0.1")))
    # Marge suffisante : les modèles de raisonnement consomment des tokens avant la réponse.
    max_tokens: int = field(default_factory=lambda: int(_env("MAX_TOKENS", "2048")))


SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}

# Phrase sentinelle renvoyée quand le corpus ne permet pas de répondre.
INSUFFICIENT_INFO = "Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question."
