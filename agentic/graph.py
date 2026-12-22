"""Graphe multi-agent LangGraph : orchestrateur + agents Documents, SQL, Web + Vérificateur.

    START → garde-fou d'entrée → planification (LLM) ─┬─ hors périmètre / conversation ──────────────┐
                                                      └─ Send ×N → agents spécialisés (parallèles)   │
                                                             ↓                                       │
                                     revue (LLM si échec ou enchaînement) ─ nouvelles tâches ↺       │
                                                             ↓                                       │
                                     synthèse (LLM) → vérificateur (LLM) ─ à corriger ↺ synthèse     │
                                                             ↓                                       │
                                                         finalisation ←──────────────────────────────┘ → END
"""
from __future__ import annotations

import re
import time
from datetime import date
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Send
from pydantic import BaseModel, Field

from rag_core.config import INSUFFICIENT_INFO

from .agents import VerifierAgent, build_document_agent, build_sql_agent, build_web_agent, event
from .config import ALL_AGENTS, AgenticSettings
from .guardrails import check_input, filter_citations
from .llm import clean_text, invoke_llm, invoke_structured, make_backup, make_chat, role_config
from .prompts import REVIEW_SYSTEM, SYNTHESIS_SYSTEM, planner_system
from .tools import Toolbox

RESET = {"__reset__": True}
OUT_OF_SCOPE = ("Cette demande sort du périmètre de l'assistant, spécialisé en intelligence artificielle "
                "(LLM, RAG, transformeurs, ingénierie de prompt, modèles, organisations et benchmarks d'IA). "
                "Je ne peux donc pas y répondre ; n'hésitez pas à me poser une question sur ces sujets.")
MAX_ITEMS = {"document": 8, "sql": 3, "web": 6}


def accumulate(old: list | None, new: list | None) -> list:
    """Réducteur : concatène, ou repart de zéro si la mise à jour commence par RESET (nouvelle question)."""
    if not new:
        return old or []
    if new[0] == RESET:
        return list(new[1:])
    return (old or []) + list(new)


class GraphState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]   # mémoire conversationnelle (par thread)
    question: str
    options: dict                                           # agents activés, vérificateur…
    standalone: str
    scope: str
    plan_reasoning: str
    needs_followup: bool
    tasks: list[dict]
    deferred: list[dict]                                    # tâches dépendant d'un résultat (enchaînement)
    synth_insufficient: bool                                # la synthèse juge les résultats insuffisants
    retried_insufficient: bool
    round: int
    executed: Annotated[list[dict], accumulate]
    evidence: Annotated[list[dict], accumulate]
    answer: str
    verification: dict
    revisions: int
    sources: list[dict]
    status: str
    trace: Annotated[list[dict], accumulate]


class Task(BaseModel):
    agent: Literal["documents", "sql", "web"]
    query: str = Field(description="Requête autonome et précise destinée à cet agent.")


class PlannedTask(Task):
    depends_on_results: bool = Field(
        description="true si la requête a besoin du résultat d'une autre tâche (ex. « le modèle trouvé »).")


class Plan(BaseModel):
    scope: Literal["in_scope", "out_of_scope", "conversation"]
    standalone_question: str
    reasoning: str
    tasks: list[PlannedTask]
    needs_followup: bool
    direct_answer: str


class Review(BaseModel):
    sufficient: bool
    reasoning: str
    tasks: list[Task]


# --------------------------------------------------------------------------- #
# Catalogue des sources : identifiants stables [D1] [S1] [W1]
# --------------------------------------------------------------------------- #
def build_catalog(evidence: list[dict]) -> list[dict]:
    catalog: list[dict] = []
    seen: set[str] = set()
    counts = {"document": 0, "sql": 0, "web": 0}
    prefix = {"document": "D", "sql": "S", "web": "W"}
    docs = sorted((i for e in evidence for i in e.get("items", []) if i["kind"] == "document"),
                  key=lambda i: -i.get("score", 0))
    others = [i for e in evidence for i in e.get("items", []) if i["kind"] != "document"]
    for item in docs + others:
        key = item.get("id") or item.get("url") or item.get("sql") or item["text"][:80]
        kind = item["kind"]
        if key in seen or counts[kind] >= MAX_ITEMS[kind]:
            continue
        seen.add(key)
        counts[kind] += 1
        catalog.append({**item, "sid": f"{prefix[kind]}{counts[kind]}"})
    order = {"D": 0, "S": 1, "W": 2}
    return sorted(catalog, key=lambda c: (order[c["sid"][0]], int(c["sid"][1:])))


def render_sources(catalog: list[dict]) -> str:
    blocks = []
    for c in catalog:
        if c["kind"] == "document":
            head = f"[{c['sid']}] Document — {c['label']}"
        elif c["kind"] == "sql":
            head = f"[{c['sid']}] Base SQL — requête : {c['sql']}"
        else:
            head = f"[{c['sid']}] Web — {c['label']} ({c['url']})"
        blocks.append(f"{head}\n{c['text']}")
    return "\n\n---\n\n".join(blocks)


def source_entry(c: dict) -> dict:
    entry = {"id": c["sid"], "type": c["kind"], "label": c["label"]}
    if c["kind"] == "web":
        entry["url"] = c["url"]
    if c["kind"] == "sql":
        entry["sql"] = c["sql"]
    if c["kind"] == "document":
        entry["score"] = c.get("score")
    return entry


def _history_text(messages: list[AnyMessage], turns: int) -> str:
    lines = []
    for m in messages[-2 * turns:]:
        role = "Utilisateur" if isinstance(m, HumanMessage) else "Assistant"
        content = clean_text(m.content)
        lines.append(f"{role} : {content[:800]}{'…' if len(content) > 800 else ''}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Construction du graphe
# --------------------------------------------------------------------------- #
def build_graph(toolbox: Toolbox, s: AgenticSettings, checkpointer=None):
    planner_llm = make_chat(s, s.orchestrator_model, temperature=0.0, max_tokens=1500,
                            reasoning_effort=s.reasoning_effort)
    # Synthèse : même modèle et mêmes réglages que le RAG classique (conditions comparables).
    synth_llm = make_chat(s, s.synthesis_model, max_tokens=s.rag.max_tokens)
    planner_backup = make_backup(s, s.orchestrator_model)
    synth_backup = make_backup(s, s.synthesis_model, s.rag.max_tokens)
    verifier = VerifierAgent(s)
    agents = {
        "documents": build_document_agent(toolbox, s),
        "sql": build_sql_agent(toolbox, s),
        "web": build_web_agent(toolbox, s),
    }

    def enabled(state: GraphState) -> list[str]:
        return [a for a in (state.get("options") or {}).get("agents", ALL_AGENTS) if a in ALL_AGENTS]

    # ---------------- 1. Garde-fou d'entrée (règles, sans LLM) ---------------- #
    def guard(state: GraphState) -> dict:
        q = state["question"]
        res = check_input(q, s.max_question_chars)
        base = {"evidence": [RESET], "executed": [RESET], "tasks": [], "deferred": [], "round": 1, "answer": "",
                "synth_insufficient": False, "retried_insufficient": False,
                "verification": {}, "revisions": 0, "sources": [], "standalone": q, "scope": "",
                "plan_reasoning": "", "needs_followup": False, "status": ""}
        if not res.allowed:
            return {**base, "status": "blocked", "answer": res.message,
                    "trace": [RESET, event("guardrail", "decision", f"Question bloquée ({res.reason})")]}
        return {**base, "trace": [RESET, event("guardrail", "observation", "Question acceptée")]}

    # ---------------- 2. Planification par l'orchestrateur (LLM) ---------------- #
    def plan(state: GraphState, config) -> dict:
        avail = enabled(state)
        history = _history_text(state.get("messages", []), s.history_turns)
        user = (f"HISTORIQUE DE LA CONVERSATION :\n{history or '(aucun)'}\n\n"
                f"NOUVEAU MESSAGE : {state['question']}")
        try:
            p = invoke_structured(planner_llm, Plan,
                                  [SystemMessage(planner_system(avail, date.today().isoformat())), HumanMessage(user)],
                                  role_config(config, "orchestrateur_plan"), planner_backup)
        except Exception as e:  # repli : interroger tous les agents disponibles
            tasks = [{"agent": a, "query": state["question"]} for a in avail]
            return {"scope": "in_scope", "tasks": tasks,
                    "trace": [event("orchestrateur", "error", f"Planification impossible ({e}) → repli sur tous les agents")]}
        tasks, deferred, seen = [], [], set()
        for t in p.tasks:
            key = (t.agent, t.query.strip().lower())
            if t.agent in avail and key not in seen and t.query.strip():
                seen.add(key)
                (deferred if t.depends_on_results else tasks).append({"agent": t.agent, "query": t.query.strip()})
        if not tasks:  # rien d'indépendant : on exécute tout de suite
            tasks, deferred = deferred, []
        tasks = tasks[:4]
        if p.scope == "in_scope" and not tasks:
            tasks = [{"agent": avail[0], "query": p.standalone_question}]
        update = {"scope": p.scope, "standalone": p.standalone_question or state["question"],
                  "plan_reasoning": p.reasoning, "needs_followup": p.needs_followup or bool(deferred),
                  "tasks": tasks, "deferred": deferred}
        if p.scope == "out_of_scope":
            update |= {"status": "out_of_scope", "answer": OUT_OF_SCOPE, "tasks": []}
        elif p.scope == "conversation":
            update |= {"status": "conversation", "answer": p.direct_answer or "Avec plaisir !", "tasks": []}
        desc = ", ".join(f"{t['agent']} ← « {t['query']} »" for t in update["tasks"]) or "aucun agent"
        if update.get("deferred") and p.scope == "in_scope":
            desc += " ; en attente : " + ", ".join(f"{t['agent']} ← « {t['query']} »" for t in deferred)
        update["trace"] = [event("orchestrateur", "decision",
                                 f"Périmètre : {p.scope}. {p.reasoning} Délégation : {desc}",
                                 standalone=update["standalone"], needs_followup=update["needs_followup"])]
        return update

    def dispatch(state: GraphState):
        tasks = state.get("tasks") or []
        if state.get("status") in ("blocked", "out_of_scope", "conversation") or not tasks:
            return "synthesize" if state.get("evidence") else "finalize"
        return [Send("worker", {"task": t, "round": state.get("round", 1), "standalone": state.get("standalone", "")})
                for t in tasks]

    # ---------------- 3. Agents spécialisés (exécutés en parallèle) ---------------- #
    def worker(payload: dict, config) -> dict:
        task, rnd = payload["task"], payload["round"]
        agent = task["agent"]
        t0 = time.perf_counter()
        cfg = {**(config or {}), "recursion_limit": 4 * s.max_agent_attempts + 4}
        try:
            inp = {"query": task["query"], "trace": []}
            if agent == "documents":
                inp["alt_query"] = payload.get("standalone", "")
            out = agents[agent].invoke(inp, config=cfg)
            status, items, err = out.get("status", "error"), out.get("items", []), out.get("error", "")
            sub_trace = out.get("trace", [])
        except Exception as e:  # erreur d'outil, quota LLM, limite d'itérations…
            status, items, err = "error", [], f"{type(e).__name__} : {e}"
            sub_trace = [event(agent, "error", err, agent)]
        ev = {"agent": agent, "query": task["query"], "round": rnd, "status": status, "items": items,
              "error": err, "seconds": round(time.perf_counter() - t0, 2)}
        summary = event(agent, "observation", f"Agent {agent} terminé : {status} ({len(items)} élément(s))",
                        agent, seconds=ev["seconds"])
        return {"evidence": [ev], "executed": [{**task, "round": rnd, "status": status}],
                "trace": [*sub_trace, summary]}

    # ---------------- 4. Revue : reformulation / enchaînement ---------------- #
    def review(state: GraphState, config) -> dict:
        rnd = state.get("round", 1)
        current = [e for e in state.get("evidence", []) if e["round"] == rnd]
        failed = [e for e in current if e["status"] in ("insufficient", "error", "empty")]
        if state.get("synth_insufficient"):  # résultats jugés hors sujet par la synthèse
            failed = current
        if rnd >= s.max_rounds or not (failed or state.get("needs_followup")):
            msg = ("Limite de tours atteinte" if rnd >= s.max_rounds and (failed or state.get("needs_followup"))
                   else "Résultats suffisants")
            nxt = "fin" if state.get("status") == "insufficient" else "synthèse"
            return {"tasks": [], "synth_insufficient": False,
                    "trace": [event("orchestrateur", "decision", f"{msg} → {nxt}")]}
        summary = []
        for e in state.get("evidence", []):
            content = "\n".join(i["text"][:500] for i in e["items"][:4]) or e.get("error") or "(rien)"
            summary.append(f"- Agent {e['agent']} ← « {e['query']} » : {e['status']}\n{content[:1500]}")
        pending = "\n".join(f"- {t['agent']} ← « {t['query']} »" for t in state.get("deferred") or [])
        user = (f"QUESTION : {state.get('standalone') or state['question']}\n\n"
                f"AGENTS DISPONIBLES : {', '.join(enabled(state))}\n"
                f"ENCHAÎNEMENT PRÉVU : {'oui' if state.get('needs_followup') else 'non'}\n"
                + ("ATTENTION : la synthèse a jugé ces résultats insuffisants pour répondre (extraits hors sujet) ; "
                   "propose des requêtes reformulées ou un autre agent.\n" if state.get("synth_insufficient") else "")
                + (f"TÂCHES EN ATTENTE (à réécrire avec les valeurs concrètes trouvées) :\n{pending}\n" if pending else "")
                + "\nRÉSULTATS OBTENUS :\n" + "\n\n".join(summary))
        try:
            r = invoke_structured(planner_llm, Review, [SystemMessage(REVIEW_SYSTEM), HumanMessage(user)],
                                  role_config(config, "orchestrateur_revue"), planner_backup)
        except Exception as e:
            return {"tasks": [], "trace": [event("orchestrateur", "error", f"Revue impossible ({e}) → synthèse")]}
        done = {(t["agent"], t["query"].strip().lower()) for t in state.get("executed", [])}
        new = [{"agent": t.agent, "query": t.query.strip()} for t in r.tasks
               if t.agent in enabled(state) and (t.agent, t.query.strip().lower()) not in done][:3]
        if r.sufficient or not new:
            return {"tasks": [], "needs_followup": False, "deferred": [], "synth_insufficient": False,
                    "trace": [event("orchestrateur", "decision", f"{r.reasoning} → synthèse")]}
        desc = ", ".join(f"{t['agent']} ← « {t['query']} »" for t in new)
        return {"tasks": new, "round": rnd + 1, "needs_followup": False, "deferred": [], "synth_insufficient": False,
                "status": "",  # nouvelles preuves à venir : la synthèse sera refaite
                "trace": [event("orchestrateur", "decision", f"{r.reasoning} Nouvelle délégation : {desc}")]}

    def after_review(state: GraphState):
        tasks = state.get("tasks") or []
        if tasks:
            return [Send("worker", {"task": t, "round": state["round"], "standalone": state.get("standalone", "")})
                    for t in tasks]
        if state.get("retried_insufficient") and state.get("status") == "insufficient":
            return "finalize"  # aucune nouvelle piste après une synthèse insuffisante
        return "synthesize"

    # ---------------- 5. Synthèse (et correction après vérification) ---------------- #
    def synthesize(state: GraphState, config) -> dict:
        catalog = build_catalog(state.get("evidence", []))
        question = state.get("standalone") or state["question"]
        if not catalog:
            return {"answer": INSUFFICIENT_INFO, "status": "insufficient",
                    "trace": [event("synthese", "decision", "Aucune source exploitable → information insuffisante")]}
        failed = [f"{e['agent']} (« {e['query']} » : {e['status']})" for e in state.get("evidence", [])
                  if e["status"] in ("insufficient", "error")]
        user = f"SOURCES :\n\n{render_sources(catalog)}\n\n=====\n\n"
        if failed:
            user += f"Recherches sans résultat : {'; '.join(failed)}\n\n"
        user += f"QUESTION : {question}\n\n"
        revising = bool(state.get("verification", {}).get("verdict") == "a_corriger")
        if revising:
            v = state["verification"]
            user += (f"RÉPONSE PRÉCÉDENTE :\n{state['answer']}\n\nRETOUR DU VÉRIFICATEUR :\n{v.get('feedback')}\n"
                     f"Affirmations non étayées : {v.get('unsupported_claims')}\n\n"
                     "Réécris la réponse en corrigeant ces points (supprime ce qui n'est pas étayé).\n\n")
        user += "RÉPONSE (avec citations [D1], [S1], [W1]…) :"
        role = "orchestrateur_correction" if revising else "orchestrateur_synthese"
        try:
            msg = invoke_llm(synth_llm, [SystemMessage(SYNTHESIS_SYSTEM), HumanMessage(user)],
                             role_config(config, role), synth_backup)
        except Exception as e:
            return {"status": "error", "answer": f"Une erreur est survenue pendant la rédaction de la réponse : {e}",
                    "trace": [event("synthese", "error", str(e))]}
        answer, cited = filter_citations(clean_text(msg.content), {c["sid"] for c in catalog})
        insufficient = INSUFFICIENT_INFO.lower()[:60] in answer.lower()
        retry = (insufficient and not state.get("retried_insufficient")
                 and state.get("round", 1) < s.max_rounds)
        return {"answer": answer, "status": "insufficient" if insufficient else "ok",
                "synth_insufficient": retry, "retried_insufficient": state.get("retried_insufficient") or retry,
                "trace": [event("synthese", "action", ("Réponse corrigée" if revising else "Réponse rédigée")
                                + f" à partir de {len(catalog)} sources", cited=cited)]}

    def after_synthesis(state: GraphState) -> str:
        if state.get("synth_insufficient"):
            return "review"  # reformuler avant de conclure à l'information insuffisante
        opts = state.get("options") or {}
        if state.get("status") != "ok" or not opts.get("verifier", s.verifier_enabled):
            return "finalize"
        return "verify"

    # ---------------- 6. Agent Vérificateur (Reflection) ---------------- #
    def verify(state: GraphState, config) -> dict:
        catalog = build_catalog(state.get("evidence", []))
        try:
            v = verifier.check(state.get("standalone") or state["question"], render_sources(catalog),
                               state["answer"], config)
        except Exception as e:
            return {"verification": {"verdict": "non_verifie", "error": str(e)},
                    "trace": [event("verificateur", "error", f"Vérification impossible : {e}", "verificateur")]}
        verdict = v.model_dump()
        detail = "Réponse validée" if v.verdict == "valide" else f"À corriger : {v.feedback}"
        return {"verification": verdict, "revisions": state.get("revisions", 0) + (v.verdict == "a_corriger"),
                "trace": [event("verificateur", "decision", detail, "verificateur",
                                unsupported=v.unsupported_claims)]}

    def after_verify(state: GraphState) -> str:
        v = state.get("verification", {})
        if v.get("verdict") == "a_corriger" and state.get("revisions", 0) <= s.max_revisions:
            return "synthesize"
        return "finalize"

    # ---------------- 7. Finalisation : sources, avertissements, mémoire ---------------- #
    def finalize(state: GraphState) -> dict:
        answer = state.get("answer") or INSUFFICIENT_INFO
        catalog = build_catalog(state.get("evidence", []))
        cited = list(dict.fromkeys(re.findall(r"\[([DSW]\d+)\]", answer)))
        by_id = {c["sid"]: c for c in catalog}
        sources = [source_entry(by_id[i]) for i in cited if i in by_id]
        v = state.get("verification") or {}
        if v.get("verdict") == "a_corriger" and v.get("unsupported_claims"):
            answer += ("\n\n> ⚠️ Vérification : certaines affirmations n'ont pas pu être confirmées par les "
                       "sources : " + " ; ".join(v["unsupported_claims"][:3]))
        status = state.get("status") or "ok"
        return {"answer": answer, "sources": sources, "status": status,
                "messages": [HumanMessage(state["question"]), AIMessage(answer)],
                "trace": [event("finalisation", "observation", f"Statut : {status} · {len(sources)} source(s) citée(s)")]}

    g = StateGraph(GraphState)
    g.add_node("guard", guard)
    g.add_node("plan", plan)
    g.add_node("worker", worker)
    g.add_node("review", review)
    g.add_node("synthesize", synthesize)
    g.add_node("verify", verify)
    g.add_node("finalize", finalize)
    g.add_edge(START, "guard")
    g.add_conditional_edges("guard", lambda st: "finalize" if st.get("status") == "blocked" else "plan",
                            ["plan", "finalize"])
    g.add_conditional_edges("plan", dispatch, ["worker", "synthesize", "finalize"])
    g.add_edge("worker", "review")
    g.add_conditional_edges("review", after_review, ["worker", "synthesize", "finalize"])
    g.add_conditional_edges("synthesize", after_synthesis, ["verify", "finalize", "review"])
    g.add_conditional_edges("verify", after_verify, ["synthesize", "finalize"])
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
                     name="agentic_rag")
