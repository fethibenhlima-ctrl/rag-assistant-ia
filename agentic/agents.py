"""Agents spécialisés (Documents, SQL, Web) et agent Vérificateur.

Chaque agent spécialisé est un sous-graphe LangGraph avec sa propre boucle :
action (outil) → observation → décision (suffisant ? sinon reformulation / correction) → …
dans la limite de `max_agent_attempts` essais. Les appels au LLM ne sont faits que lorsqu'ils
apportent une décision (génération SQL, reformulation après un échec), pour économiser le quota.
"""
from __future__ import annotations

import time
from typing import Annotated, Any, Literal, TypedDict
import operator

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from rag_core.prompting import format_source

from .config import AgenticSettings
from .llm import clean_text, invoke_llm, invoke_structured, make_backup, make_chat, role_config
from .prompts import DOC_REFORMULATE, SQL_SYSTEM, VERIFIER_SYSTEM, WEB_REFORMULATE
from .tools import SQLQueryError, Toolbox


def event(node: str, kind: str, content: str, agent: str = "", **data: Any) -> dict:
    """Entrée de trace : action, observation, décision ou erreur."""
    return {"time": time.time(), "node": node, "agent": agent, "type": kind, "content": content, "data": data}


class SubState(TypedDict, total=False):
    query: str                       # requête courante
    alt_query: str                   # question autonome de l'utilisateur (multi-requêtes, agent Documents)
    tried: list[str]                 # requêtes déjà essayées
    attempts: int
    items: list[dict]                # éléments de preuve retenus
    best: float
    status: str                      # ok | insufficient | empty | error
    error: str
    feedback: str                    # retour d'erreur pour l'auto-correction (SQL)
    trace: Annotated[list[dict], operator.add]


# --------------------------------------------------------------------------- #
# Agent Documents
# --------------------------------------------------------------------------- #
def build_document_agent(tb: Toolbox, s: AgenticSettings):
    llm = make_chat(s, s.agent_model, temperature=0.3, max_tokens=400, reasoning_effort=s.reasoning_effort)
    backup = make_backup(s, s.agent_model, 600)
    threshold = tb.documents.min_score

    def retrieve(state: SubState) -> dict:
        q = state["query"]
        chunks = tb.documents.search(q)
        alt = state.get("alt_query", "")
        if not state.get("attempts") and alt and alt.strip().lower() != q.strip().lower():
            # Multi-requêtes : requête de l'orchestrateur + question d'origine, fusion par meilleur score.
            merged = {c.id: c for c in tb.documents.search(alt)}
            for c in chunks:
                if c.id not in merged or c.score > merged[c.id].score:
                    merged[c.id] = c
            chunks = sorted(merged.values(), key=lambda c: -c.score)[:tb.pipeline.settings.top_k]
            q = f"{q} | {alt}"
        best = chunks[0].score if chunks else 0.0
        ok = bool(chunks) and best >= threshold
        items = [{"kind": "document", "id": c.id, "label": format_source(c.metadata), "text": c.text,
                  "score": round(c.score, 3), "source": c.metadata.get("source"), "page": c.metadata.get("page")}
                 for c in chunks] if ok else []
        obs = (f"{len(chunks)} extraits, meilleur score {best:.2f} (seuil {threshold:.2f}) → "
               + ("pertinent" if ok else "insuffisant"))
        return {
            "attempts": state.get("attempts", 0) + 1, "tried": [*state.get("tried", []), q],
            "best": max(best, state.get("best", 0.0)), "items": items or state.get("items", []),
            "status": "ok" if ok else "insufficient",
            "trace": [event("documents", "action", f"search_documents(« {q} »)", "documents"),
                      event("documents", "observation", obs, "documents",
                            scores=[round(c.score, 3) for c in chunks],
                            sources=[format_source(c.metadata) for c in chunks])],
        }

    def reformulate(state: SubState, config) -> dict:
        prompt = DOC_REFORMULATE.format(query=state["query"], best=state.get("best", 0.0), threshold=threshold,
                                        tried=state.get("tried", []))
        new_q = clean_text(invoke_llm(llm, [HumanMessage(prompt)], role_config(config, "agent_documents"), backup).content)
        new_q = new_q.strip().strip('"«» ').splitlines()[0] if new_q else state["query"]
        return {"query": new_q, "trace": [event("documents", "decision",
                                                f"Résultats insuffisants → reformulation : « {new_q} »", "documents")]}

    def route(state: SubState) -> str:
        if state["status"] == "ok" or state["attempts"] >= s.max_agent_attempts:
            return END
        return "reformulate"

    g = StateGraph(SubState)
    g.add_node("retrieve", retrieve)
    g.add_node("reformulate", reformulate)
    g.add_edge(START, "retrieve")
    g.add_conditional_edges("retrieve", route, ["reformulate", END])
    g.add_edge("reformulate", "retrieve")
    return g.compile(name="agent_documents", checkpointer=False)


# --------------------------------------------------------------------------- #
# Agent SQL (Text-to-SQL avec auto-correction)
# --------------------------------------------------------------------------- #
class SQLPlan(BaseModel):
    reasoning: str = Field(description="Tables, jointures, filtres et agrégations nécessaires (une phrase).")
    sql: str = Field(description="Une seule requête SQLite SELECT, sans point-virgule final.")


def build_sql_agent(tb: Toolbox, s: AgenticSettings):
    llm = make_chat(s, s.agent_model, temperature=0.0, max_tokens=1200, reasoning_effort=s.reasoning_effort)
    backup = make_backup(s, s.agent_model)
    system = SystemMessage(SQL_SYSTEM.format(schema=tb.sql.schema()))

    def generate(state: SubState, config) -> dict:
        user = f"Question : {state['query']}"
        if state.get("feedback"):
            user += f"\n\nTentative précédente :\n{state['feedback']}\nCorrige la requête."
        plan = invoke_structured(llm, SQLPlan, [system, HumanMessage(user)], role_config(config, "agent_sql"), backup)
        return {"tried": [*state.get("tried", []), plan.sql],
                "trace": [event("sql", "decision", plan.reasoning, "sql", sql=plan.sql)],
                "feedback": ""}

    def execute(state: SubState) -> dict:
        sql = state["tried"][-1]
        attempts = state.get("attempts", 0) + 1
        try:
            res = tb.sql.run(sql)
        except SQLQueryError as e:
            return {"attempts": attempts, "status": "error", "error": str(e),
                    "feedback": f"SQL : {sql}\nErreur : {e}",
                    "trace": [event("sql", "action", "sql_query", "sql", sql=sql),
                              event("sql", "error", str(e), "sql")]}
        status = "ok" if res.rows else "empty"
        item = {"kind": "sql", "label": "Base SQL llm_ecosystem", "sql": res.sql, "columns": res.columns,
                "rows": [list(r) for r in res.rows], "text": res.to_markdown(), "truncated": res.truncated}
        fb = (f"SQL : {res.sql}\nRésultat : 0 ligne. Vérifie l'orthographe des valeurs, utilise LIKE et "
              "des filtres moins stricts.") if not res.rows else ""
        return {"attempts": attempts, "status": status, "items": [item], "error": "", "feedback": fb,
                "trace": [event("sql", "action", "sql_query", "sql", sql=res.sql),
                          event("sql", "observation", f"{len(res.rows)} ligne(s) en {res.seconds} s", "sql",
                                columns=res.columns, preview=res.to_markdown(5))]}

    def route(state: SubState) -> str:
        if state["status"] == "ok" or state["attempts"] >= s.max_agent_attempts:
            return END
        # erreur → auto-correction ; 0 ligne → une seule nouvelle tentative
        if state["status"] == "empty" and state["attempts"] >= 2:
            return END
        return "generate"

    g = StateGraph(SubState)
    g.add_node("generate", generate)
    g.add_node("execute", execute)
    g.add_edge(START, "generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", route, ["generate", END])
    return g.compile(name="agent_sql", checkpointer=False)


# --------------------------------------------------------------------------- #
# Agent Web
# --------------------------------------------------------------------------- #
def build_web_agent(tb: Toolbox, s: AgenticSettings):
    llm = make_chat(s, s.agent_model, temperature=0.3, max_tokens=300, reasoning_effort=s.reasoning_effort)
    backup = make_backup(s, s.agent_model, 600)

    def search(state: SubState) -> dict:
        q = state["query"]
        attempts = state.get("attempts", 0) + 1
        try:
            results = tb.web.search(q)
        except Exception as e:
            return {"attempts": attempts, "tried": [*state.get("tried", []), q], "status": "error",
                    "error": str(e), "trace": [event("web", "action", f"web_search(« {q} »)", "web"),
                                               event("web", "error", str(e), "web")]}
        items = [{"kind": "web", "label": r.title, "url": r.url, "text": r.content, "provider": r.provider}
                 for r in results]
        return {"attempts": attempts, "tried": [*state.get("tried", []), q],
                "status": "ok" if items else "insufficient", "items": items,
                "trace": [event("web", "action", f"web_search(« {q} ») via {tb.web.provider}", "web"),
                          event("web", "observation", f"{len(items)} résultat(s)", "web",
                                urls=[i["url"] for i in items])]}

    def reformulate(state: SubState, config) -> dict:
        prompt = WEB_REFORMULATE.format(query=state["query"], tried=state.get("tried", []))
        new_q = clean_text(invoke_llm(llm, [HumanMessage(prompt)], role_config(config, "agent_web"), backup).content)
        new_q = new_q.strip().strip('"«» ').splitlines()[0] if new_q else state["query"]
        return {"query": new_q, "trace": [event("web", "decision", f"Aucun résultat → reformulation : « {new_q} »", "web")]}

    def route(state: SubState) -> str:
        if state["status"] == "ok" or state["attempts"] >= min(2, s.max_agent_attempts):
            return END
        return "reformulate"

    g = StateGraph(SubState)
    g.add_node("search", search)
    g.add_node("reformulate", reformulate)
    g.add_edge(START, "search")
    g.add_conditional_edges("search", route, ["reformulate", END])
    g.add_edge("reformulate", "search")
    return g.compile(name="agent_web", checkpointer=False)


# --------------------------------------------------------------------------- #
# Agent Vérificateur (bonus) : fact-checking de la réponse avant affichage
# --------------------------------------------------------------------------- #
class Verdict(BaseModel):
    verdict: Literal["valide", "a_corriger"]
    unsupported_claims: list[str] = Field(description="Affirmations non étayées par les sources (vide si aucune).")
    feedback: str = Field(description="Consignes de correction brèves (vide si valide).")


class VerifierAgent:
    def __init__(self, s: AgenticSettings):
        self.llm = make_chat(s, s.verifier_model, temperature=0.0, max_tokens=2500,
                             reasoning_effort=s.reasoning_effort)
        self.backup = make_backup(s, s.verifier_model)

    def check(self, question: str, sources_block: str, answer: str, config: dict | None) -> Verdict:
        user = f"QUESTION : {question}\n\nSOURCES :\n{sources_block}\n\n=====\n\nRÉPONSE À VÉRIFIER :\n{answer}"
        return invoke_structured(self.llm, Verdict, [SystemMessage(VERIFIER_SYSTEM), HumanMessage(user)],
                                 role_config(config, "verificateur"), self.backup)
