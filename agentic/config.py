"""Configuration de l'Agentic RAG (complète rag_core.config.Settings)."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rag_core.config import ROOT_DIR, Settings, _env


def _bool(name: str, default: str) -> bool:
    return _env(name, default).lower() in ("1", "true", "yes", "oui")


@dataclass
class AgenticSettings:
    rag: Settings = field(default_factory=Settings)

    # Un modèle par rôle : répartit les appels sur plusieurs quotas Groq
    # (offre gratuite : ~100 requêtes / jour et 8 000 tokens / minute par modèle).
    orchestrator_model: str = field(default_factory=lambda: _env("ORCHESTRATOR_MODEL", "openai/gpt-oss-20b"))
    synthesis_model: str = field(default_factory=lambda: _env("SYNTHESIS_MODEL", "openai/gpt-oss-120b"))
    agent_model: str = field(default_factory=lambda: _env("AGENT_MODEL", "openai/gpt-oss-20b"))
    verifier_model: str = field(default_factory=lambda: _env("VERIFIER_MODEL", "qwen/qwen3.8-27b"))
    # Modèle de secours si le quota d'un modèle est épuisé (erreur 429)
    fallback_model: str = field(default_factory=lambda: _env("FALLBACK_MODEL", "qwen/qwen3.8-27b"))
    # Effort de raisonnement des modèles gpt-oss pour les appels de routage (planification, SQL…).
    reasoning_effort: str = field(default_factory=lambda: _env("REASONING_EFFORT", "low"))
    llm_max_retries: int = field(default_factory=lambda: int(_env("LLM_MAX_RETRIES", "3")))
    llm_timeout: float = field(default_factory=lambda: float(_env("LLM_TIMEOUT", "90")))

    # Sources
    sql_db_path: Path = field(default_factory=lambda: ROOT_DIR / _env("SQL_DB_PATH", "data/sql/llm_ecosystem.db"))
    sql_max_rows: int = field(default_factory=lambda: int(_env("SQL_MAX_ROWS", "50")))
    tavily_api_key: str = field(default_factory=lambda: _env("TAVILY_API_KEY", ""))
    web_max_results: int = field(default_factory=lambda: int(_env("WEB_MAX_RESULTS", "5")))

    # Limites d'itération
    max_rounds: int = field(default_factory=lambda: int(_env("MAX_ROUNDS", "2")))           # tours de délégation
    max_agent_attempts: int = field(default_factory=lambda: int(_env("MAX_AGENT_ATTEMPTS", "3")))  # essais / agent
    max_revisions: int = field(default_factory=lambda: int(_env("MAX_REVISIONS", "1")))     # corrections après vérification
    history_turns: int = field(default_factory=lambda: int(_env("HISTORY_TURNS", "4")))     # tours de mémoire injectés
    verifier_enabled: bool = field(default_factory=lambda: _bool("VERIFIER_ENABLED", "true"))
    max_question_chars: int = field(default_factory=lambda: int(_env("MAX_QUESTION_CHARS", "1500")))

    @property
    def groq_api_key(self) -> str:
        return self.rag.groq_api_key


ALL_AGENTS = ("documents", "sql", "web")
