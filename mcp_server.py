"""Serveur MCP (bonus) : expose les outils de l'Agentic RAG à tout client MCP
(MCP Inspector, assistants de bureau compatibles MCP, LangChain via langchain-mcp-adapters…).

Outils exposés (lecture seule) :
  - search_documents : recherche sémantique dans le corpus (ChromaDB)
  - sql_schema       : schéma de la base des modèles de langage
  - sql_query        : requête SELECT en lecture seule
  - web_search       : recherche Web (Tavily ou DuckDuckGo)
  - ask_assistant    : question complète traitée par le système multi-agent

Lancement (transport stdio) :  python mcp_server.py
Transport HTTP :               python mcp_server.py --http   (http://127.0.0.1:8000/mcp)
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import os  # noqa: E402

os.environ.setdefault("TQDM_DISABLE", "1")  # stdout est réservé au protocole MCP

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

from agentic.config import AgenticSettings  # noqa: E402

server = MCPServer(
    name="agentic-rag-ia",
    title="Agentic RAG — Intelligence artificielle",
    instructions="Outils de recherche sur l'IA : corpus documentaire, base SQL des LLM (lecture seule) et Web.",
    version="1.0.0",
    log_level="WARNING",
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)


@lru_cache(maxsize=1)
def _toolbox():
    from agentic.tools import Toolbox  # chargement paresseux (modèle d'embeddings)
    return Toolbox(AgenticSettings())


@lru_cache(maxsize=1)
def _assistant():
    from agentic.service import AgenticRAG
    tb = _toolbox()
    return AgenticRAG(tb.settings, tb.pipeline)


@server.tool(annotations=READ_ONLY)
def search_documents(query: str, k: int = 5) -> str:
    """Recherche sémantique dans le corpus (articles Wikipédia FR : LLM, RAG, transformeur, ingénierie de prompt).
    Renvoie les k extraits les plus proches avec source, page et score cosinus."""
    return _toolbox().documents.search_text(query, max(1, min(k, 10)))


@server.tool(annotations=READ_ONLY)
def sql_schema() -> str:
    """Schéma de la base SQLite (organisations, modeles, resultats_benchmarks) avec exemples de valeurs."""
    return _toolbox().sql.schema()


@server.tool(annotations=READ_ONLY)
def sql_query(sql: str) -> str:
    """Exécute UNE requête SQL SELECT en lecture seule et renvoie le résultat en tableau Markdown."""
    from agentic.tools import SQLQueryError
    try:
        res = _toolbox().sql.run(sql)
    except SQLQueryError as e:
        return f"ERREUR : {e}"
    return f"Requête exécutée :\n{res.sql}\n\n{res.to_markdown()}"


@server.tool(annotations=READ_ONLY)
def web_search(query: str, max_results: int = 5) -> str:
    """Recherche Web d'informations récentes ; renvoie titre, URL et extrait de chaque résultat."""
    try:
        results = _toolbox().web.search(query, max(1, min(max_results, 10)))
    except Exception as e:
        return f"ERREUR : {e}"
    return "\n\n".join(f"- {r.title}\n  {r.url}\n  {r.content}" for r in results) or "Aucun résultat."


@server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
def ask_assistant(question: str, thread_id: str = "mcp") -> str:
    """Pose une question au système multi-agent complet (orchestrateur + agents Documents, SQL, Web +
    vérificateur). Renvoie la réponse sourcée. Consomme des appels au LLM (Groq)."""
    r = _assistant().ask(question, thread_id=thread_id)
    lines = [r.answer, "", f"Agents : {', '.join(r.agents_used) or 'aucun'} · statut : {r.status}"]
    for s in r.sources:
        lines.append(f"[{s['id']}] {s['label']}" + (f" — {s['url']}" if s.get("url") else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    server.run("streamable-http" if "--http" in sys.argv else "stdio")
