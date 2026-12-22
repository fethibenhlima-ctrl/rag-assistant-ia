"""Outils des agents : recherche documentaire, SQL en lecture seule et recherche Web.

Chaque outil est une classe Python simple (testable, réutilisée par le serveur MCP) ;
`langchain_tools()` les expose aussi comme outils LangChain.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.tools import StructuredTool

from rag_core.pipeline import RAGPipeline
from rag_core.prompting import format_source
from rag_core.vectorstore import RetrievedChunk

from .config import AgenticSettings
from .guardrails import sanitize_web_text, validate_sql


# --------------------------------------------------------------------------- #
# Documents : retriever du projet RAG précédent (ChromaDB + multilingual-e5)
# --------------------------------------------------------------------------- #
class DocumentTool:
    def __init__(self, pipeline: RAGPipeline):
        self.pipeline = pipeline
        self.pipeline.ensure_index()

    @property
    def min_score(self) -> float:
        return self.pipeline.settings.min_score

    def search(self, query: str, k: int | None = None) -> list[RetrievedChunk]:
        return self.pipeline.retrieve(query, k or self.pipeline.settings.top_k)

    def search_text(self, query: str, k: int = 5) -> str:
        chunks = self.search(query, k)
        if not chunks:
            return "Aucun extrait trouvé."
        return "\n\n".join(f"[{c.rank}] ({format_source(c.metadata)}, score {c.score:.2f})\n{c.text}"
                           for c in chunks)


# --------------------------------------------------------------------------- #
# SQL : SQLite ouvert en lecture seule (mode=ro + PRAGMA query_only)
# --------------------------------------------------------------------------- #
class SQLQueryError(Exception):
    pass


@dataclass
class SQLResult:
    sql: str
    columns: list[str]
    rows: list[tuple]
    seconds: float
    truncated: bool = False

    def to_markdown(self, max_rows: int = 30) -> str:
        if not self.rows:
            return "(aucune ligne)"
        head = "| " + " | ".join(self.columns) + " |"
        sep = "|" + "---|" * len(self.columns)
        body = ["| " + " | ".join("NULL" if v is None else str(v) for v in r) + " |" for r in self.rows[:max_rows]]
        more = [f"… ({len(self.rows) - max_rows} lignes supplémentaires)"] if len(self.rows) > max_rows else []
        return "\n".join([head, sep, *body, *more])


class SQLTool:
    TIMEOUT_S = 5.0

    def __init__(self, db_path: Path, max_rows: int = 50):
        if not db_path.exists():
            raise FileNotFoundError(f"Base SQL introuvable ({db_path}). Lancez : python scripts/build_db.py")
        self.db_path = db_path
        self.max_rows = max_rows
        self._schema: str | None = None

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        con.execute("PRAGMA query_only = ON")
        return con

    def schema(self) -> str:
        """Schéma (CREATE TABLE) + exemples de valeurs, injecté dans le prompt de l'agent SQL."""
        if self._schema is None:
            con = self._connect()
            try:
                parts = []
                tables = [r[0] for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY rowid")]
                for t in tables:
                    ddl = con.execute("SELECT sql FROM sqlite_master WHERE name=?", (t,)).fetchone()[0]
                    n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    cur = con.execute(f"SELECT * FROM {t} LIMIT 3")
                    cols = [d[0] for d in cur.description]
                    sample = "\n".join("  " + ", ".join(f"{c}={v!r}" for c, v in zip(cols, row)) for row in cur)
                    parts.append(f"{ddl};\n-- {n} lignes. Exemples :\n{sample}")
                # Valeurs catégorielles utiles pour écrire des filtres exacts
                cats = {
                    "organisations.pays": "SELECT DISTINCT pays FROM organisations",
                    "organisations.nom": "SELECT nom FROM organisations",
                    "modeles.licence": "SELECT DISTINCT licence FROM modeles",
                    "resultats_benchmarks.benchmark": "SELECT DISTINCT benchmark FROM resultats_benchmarks",
                }
                vals = "\n".join(f"-- {k} ∈ {[r[0] for r in con.execute(q)]}" for k, q in cats.items())
                self._schema = "\n\n".join(parts) + "\n\n-- Valeurs possibles :\n" + vals
            finally:
                con.close()
        return self._schema

    def run(self, sql: str) -> SQLResult:
        ok, checked = validate_sql(sql, self.max_rows)
        if not ok:
            raise SQLQueryError(checked)
        con = self._connect()
        deadline = time.perf_counter() + self.TIMEOUT_S
        con.set_progress_handler(lambda: 1 if time.perf_counter() > deadline else 0, 10_000)
        t = time.perf_counter()
        try:
            cur = con.execute(checked)
            rows = cur.fetchmany(self.max_rows + 1)
            cols = [d[0] for d in cur.description or []]
        except sqlite3.Error as e:
            msg = "délai d'exécution dépassé" if "interrupted" in str(e) else str(e)
            raise SQLQueryError(f"Erreur SQLite : {msg}") from e
        finally:
            con.close()
        truncated = len(rows) > self.max_rows
        return SQLResult(checked, cols, rows[:self.max_rows], round(time.perf_counter() - t, 3), truncated)


# --------------------------------------------------------------------------- #
# Web : Tavily si une clé est fournie, sinon DuckDuckGo (bibliothèque ddgs)
# --------------------------------------------------------------------------- #
@dataclass
class WebResult:
    title: str
    url: str
    content: str
    provider: str
    extra: dict = field(default_factory=dict)


class WebSearchTool:
    def __init__(self, tavily_api_key: str = "", max_results: int = 5):
        self.tavily_api_key = tavily_api_key
        self.max_results = max_results

    @property
    def provider(self) -> str:
        return "tavily" if self.tavily_api_key else "duckduckgo"

    def search(self, query: str, max_results: int | None = None) -> list[WebResult]:
        n = max_results or self.max_results
        errors = []
        if self.tavily_api_key:
            try:
                return self._tavily(query, n)
            except Exception as e:  # repli automatique
                errors.append(f"Tavily : {e}")
        for backend in ("auto", "google"):
            try:
                res = self._ddg(query, n, backend)
                if res:
                    return res
            except Exception as e:
                errors.append(f"DuckDuckGo ({backend}) : {e}")
        if errors and len(errors) >= 2:
            raise RuntimeError(" ; ".join(errors))
        return []

    def _tavily(self, query: str, n: int) -> list[WebResult]:
        from langchain_tavily import TavilySearch
        tool = TavilySearch(max_results=n, tavily_api_key=self.tavily_api_key)
        data = tool.invoke({"query": query})
        if isinstance(data, str):
            raise RuntimeError(data)
        return [WebResult(r.get("title", ""), r.get("url", ""), sanitize_web_text(r.get("content", "")), "tavily",
                          {"score": r.get("score")}) for r in data.get("results", [])]

    def _ddg(self, query: str, n: int, backend: str) -> list[WebResult]:
        from ddgs import DDGS
        raw = DDGS(timeout=15).text(query, max_results=n + 3, backend=backend)
        out = []
        for r in raw:
            url = r.get("href", "")
            if not url.startswith("http"):  # liens de redirection internes : inexploitables
                continue
            out.append(WebResult(r.get("title", ""), url, sanitize_web_text(r.get("body", "")), "duckduckgo"))
        return out[:n]


# --------------------------------------------------------------------------- #
# Façade : instancie les trois outils une seule fois
# --------------------------------------------------------------------------- #
class Toolbox:
    def __init__(self, settings: AgenticSettings, pipeline: RAGPipeline | None = None):
        self.settings = settings
        self.pipeline = pipeline or RAGPipeline(settings.rag)
        self.documents = DocumentTool(self.pipeline)
        self.sql = SQLTool(settings.sql_db_path, settings.sql_max_rows)
        self.web = WebSearchTool(settings.tavily_api_key, settings.web_max_results)

    def langchain_tools(self) -> list[StructuredTool]:
        def search_documents(query: str, k: int = 5) -> str:
            """Recherche sémantique dans le corpus documentaire sur l'IA (LLM, RAG, transformeurs, prompting)."""
            return self.documents.search_text(query, k)

        def sql_schema() -> str:
            """Renvoie le schéma de la base SQL (organisations, modeles, resultats_benchmarks)."""
            return self.sql.schema()

        def sql_query(sql: str) -> str:
            """Exécute une requête SQL SELECT en lecture seule sur la base des modèles de langage."""
            try:
                return self.sql.run(sql).to_markdown()
            except SQLQueryError as e:
                return f"ERREUR : {e}"

        def web_search(query: str, max_results: int = 5) -> str:
            """Recherche Web d'informations externes et récentes ; renvoie titre, URL et extrait."""
            try:
                res = self.web.search(query, max_results)
            except Exception as e:
                return f"ERREUR : {e}"
            return "\n\n".join(f"- {r.title}\n  {r.url}\n  {r.content}" for r in res) or "Aucun résultat."

        return [StructuredTool.from_function(f) for f in (search_documents, sql_schema, sql_query, web_search)]
