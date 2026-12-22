"""Façade de l'Agentic RAG : une question → réponse, sources, trace, tokens, latence."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from rag_core.pipeline import RAGPipeline

from .config import ALL_AGENTS, AgenticSettings
from .graph import build_graph
from .llm import UsageTracker
from .tools import Toolbox


@dataclass
class AgenticAnswer:
    question: str
    standalone: str
    answer: str
    status: str                  # ok | insufficient | out_of_scope | conversation | blocked | error
    sources: list[dict]
    trace: list[dict]
    evidence: list[dict]
    executed: list[dict]
    verification: dict
    usage: dict
    seconds: float
    plan_reasoning: str = ""
    rounds: int = 1
    meta: dict = field(default_factory=dict)

    @property
    def agents_used(self) -> list[str]:
        return list(dict.fromkeys(t["agent"] for t in self.executed))


class AgenticRAG:
    def __init__(self, settings: AgenticSettings | None = None, pipeline: RAGPipeline | None = None):
        self.settings = settings or AgenticSettings()
        self.toolbox = Toolbox(self.settings, pipeline)
        self.graph = build_graph(self.toolbox, self.settings)

    @staticmethod
    def new_thread() -> str:
        return uuid.uuid4().hex[:12]

    def ask(self, question: str, thread_id: str = "default", agents: list[str] | None = None,
            verifier: bool | None = None, on_step=None) -> AgenticAnswer:
        """Exécute le graphe. `on_step(node, update)` est appelé après chaque nœud (affichage en direct)."""
        tracker = UsageTracker()
        options = {"agents": list(agents or ALL_AGENTS),
                   "verifier": self.settings.verifier_enabled if verifier is None else verifier}
        config = {"configurable": {"thread_id": thread_id}, "callbacks": [tracker], "recursion_limit": 40}
        t0 = time.perf_counter()
        try:
            inputs = {"question": question, "options": options}
            if on_step is None:
                state = self.graph.invoke(inputs, config=config)
            else:
                for chunk in self.graph.stream(inputs, config=config, stream_mode="updates"):
                    for node, update in chunk.items():
                        on_step(node, update or {})
                state = self.graph.get_state(config).values
        except Exception as e:  # filet de sécurité ultime (quota épuisé, réseau…)
            seconds = round(time.perf_counter() - t0, 2)
            return AgenticAnswer(question, question, f"Une erreur inattendue est survenue : {type(e).__name__} : {e}",
                                 "error", [], [], [], [], {}, tracker.summary(), seconds)
        seconds = round(time.perf_counter() - t0, 2)
        trace = state.get("trace", [])
        for ev in trace:  # temps relatif au début de la requête
            ev["t"] = round(ev["time"] - (trace[0]["time"] if trace else ev["time"]), 2)
        return AgenticAnswer(
            question=question,
            standalone=state.get("standalone", question),
            answer=state.get("answer", ""),
            status=state.get("status", "ok"),
            sources=state.get("sources", []),
            trace=trace,
            evidence=state.get("evidence", []),
            executed=state.get("executed", []),
            verification=state.get("verification", {}),
            usage=tracker.summary(),
            seconds=seconds,
            plan_reasoning=state.get("plan_reasoning", ""),
            rounds=state.get("round", 1),
        )

    def history(self, thread_id: str) -> list:
        snap = self.graph.get_state({"configurable": {"thread_id": thread_id}})
        return snap.values.get("messages", []) if snap and snap.values else []
