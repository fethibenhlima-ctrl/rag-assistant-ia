"""Interface Streamlit de l'Agentic RAG multi-sources (orchestrateur + agents Documents, SQL, Web)."""
from __future__ import annotations

import json
from datetime import datetime

import streamlit as st

from agentic.config import ALL_AGENTS, AgenticSettings
from agentic.service import AgenticRAG

st.set_page_config(page_title="Agentic RAG — IA", page_icon="🤖", layout="wide")

AGENT_LABELS = {"documents": "📄 Documents", "sql": "🗄️ SQL", "web": "🌐 Web"}
STATUS_LABELS = {
    "ok": ("✅", "Réponse sourcée"), "insufficient": ("⚠️", "Information insuffisante"),
    "out_of_scope": ("🚫", "Hors périmètre"), "blocked": ("🛡️", "Bloquée par un garde-fou"),
    "conversation": ("💬", "Conversation"), "error": ("❌", "Erreur"),
}
NODE_LABELS = {
    "guard": "🛡️ Garde-fou d'entrée", "plan": "🧭 Orchestrateur : planification", "worker": "🤖 Agent spécialisé",
    "review": "🔁 Orchestrateur : revue des résultats", "synthesize": "✍️ Orchestrateur : synthèse",
    "verify": "🔎 Agent vérificateur", "finalize": "📦 Finalisation",
}
EXAMPLES = [
    "Qu'est-ce que la chaîne de pensée en ingénierie de prompt ?",
    "Quels sont les 5 modèles ayant le meilleur score HumanEval dans la base ?",
    "Quelles sont les dernières annonces de Mistral AI ?",
    "Qu'est-ce qu'un modèle MoE et quels modèles de la base utilisent cette architecture ?",
    "Quel modèle a le meilleur score MMLU dans la base, et que dit l'actualité récente à son sujet ?",
]


@st.cache_resource(show_spinner="Chargement des agents, du modèle d'embeddings et des index…")
def get_assistant() -> AgenticRAG:
    return AgenticRAG(AgenticSettings())


try:
    assistant = get_assistant()
except (FileNotFoundError, ValueError) as e:
    st.error(str(e))
    st.stop()

if "thread_id" not in st.session_state:
    st.session_state.thread_id = AgenticRAG.new_thread()
    st.session_state.chat = []

s = assistant.settings

# --------------------------------------------------------------------------- #
# Barre latérale
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("⚙️ Agents")
    agents = [a for a in ALL_AGENTS if st.toggle(AGENT_LABELS[a], value=True, key=f"ag_{a}")]
    verifier = st.toggle("🔎 Agent vérificateur (Reflection)", value=s.verifier_enabled)
    show_trace = st.toggle("🧾 Afficher la trace détaillée", value=True)
    if not agents:
        st.warning("Activez au moins un agent.")

    st.divider()
    st.subheader("🧠 Modèles (Groq)")
    st.caption(f"Orchestrateur : `{s.orchestrator_model}`  \nSynthèse : `{s.synthesis_model}`  \n"
               f"Agents : `{s.agent_model}`  \nVérificateur : `{s.verifier_model}`")
    st.caption(f"Recherche Web : **{assistant.toolbox.web.provider}** · Base : `{s.sql_db_path.name}`")
    st.caption(f"Limites : {s.max_rounds} tours de délégation, {s.max_agent_attempts} essais/agent, "
               f"{s.max_revisions} correction(s)")

    st.divider()
    st.subheader("💬 Conversation")
    st.caption(f"Thread `{st.session_state.thread_id}` · {len(st.session_state.chat) // 2} échange(s) en mémoire")
    c1, c2 = st.columns(2)
    if c1.button("🆕 Nouvelle"):
        st.session_state.thread_id = AgenticRAG.new_thread()
        st.session_state.chat = []
        st.rerun()
    c2.download_button("💾 Exporter", json.dumps(st.session_state.chat, ensure_ascii=False, indent=2, default=str),
                       file_name=f"agentic_rag_{st.session_state.thread_id}.json", mime="application/json",
                       disabled=not st.session_state.chat)

    with st.expander("🗺️ Graphe LangGraph"):
        st.code(assistant.graph.get_graph().draw_mermaid(), language="text")

# --------------------------------------------------------------------------- #
# Rendu des messages
# --------------------------------------------------------------------------- #
st.title("🤖 Assistant Agentic RAG — Intelligence artificielle")
st.caption("Un orchestrateur délègue votre question aux agents Documents (corpus), SQL (base des LLM) et Web, "
           "puis un agent vérificateur contrôle la réponse avant affichage.")


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    st.markdown("**Sources citées**")
    for src in sources:
        if src["type"] == "web":
            st.markdown(f"- `{src['id']}` 🌐 [{src['label']}]({src['url']})")
        elif src["type"] == "sql":
            st.markdown(f"- `{src['id']}` 🗄️ {src['label']}")
            st.code(src["sql"], language="sql")
        else:
            st.markdown(f"- `{src['id']}` 📄 {src['label']} (score {src.get('score', 0):.2f})")


def render_trace(msg: dict) -> None:
    with st.expander(f"🧾 Trace — {len(msg['trace'])} étapes · {msg['usage']['llm_calls']} appels LLM"):
        if msg.get("standalone") and msg["standalone"] != msg.get("question"):
            st.markdown(f"**Question reformulée (mémoire) :** {msg['standalone']}")
        icons = {"action": "▶️", "observation": "👁️", "decision": "🧭", "error": "❗"}
        for ev in msg["trace"]:
            who = ev.get("agent") or ev["node"]
            st.markdown(f"`{ev.get('t', 0):5.2f}s` {icons.get(ev['type'], '•')} **{who}** — {ev['content']}")
            data = ev.get("data") or {}
            if data.get("sql"):
                st.code(data["sql"], language="sql")
            if data.get("preview"):
                st.markdown(data["preview"])
            if data.get("urls"):
                st.caption(" · ".join(data["urls"]))
        st.markdown("**Consommation par rôle**")
        st.table([{"rôle": r, **v} for r, v in msg["usage"]["by_role"].items()])
        if msg.get("verification"):
            st.markdown("**Verdict du vérificateur**")
            st.json(msg["verification"])


def render_message(msg: dict) -> None:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] != "assistant":
            return
        icon, label = STATUS_LABELS.get(msg["status"], ("•", msg["status"]))
        used = " ".join(AGENT_LABELS.get(a, a) for a in msg.get("agents", [])) or "aucun agent"
        u = msg["usage"]
        st.caption(f"{icon} {label} · {used} · ⏱️ {msg['seconds']} s · {u['llm_calls']} appels LLM · "
                   f"{u['input_tokens']} tokens entrée / {u['output_tokens']} sortie")
        render_sources(msg.get("sources", []))
        if show_trace and msg.get("trace"):
            render_trace(msg)


for m in st.session_state.chat:
    render_message(m)

if not st.session_state.chat:
    st.markdown("**Exemples :**")
    for ex in EXAMPLES:
        if st.button(ex, key=f"ex_{ex}"):
            st.session_state.pending = ex
            st.rerun()

question = st.chat_input("Votre question sur l'IA, les LLM, la base de modèles ou l'actualité…", disabled=not agents)
question = question or st.session_state.pop("pending", None)

if question and agents:
    user_msg = {"role": "user", "content": question, "time": datetime.now().isoformat(timespec="seconds")}
    st.session_state.chat.append(user_msg)
    render_message(user_msg)

    with st.status("L'orchestrateur analyse la question…", expanded=True) as status:
        def on_step(node: str, update: dict) -> None:
            label = NODE_LABELS.get(node, node)
            for ev in update.get("trace", []) if isinstance(update, dict) else []:
                if isinstance(ev, dict) and ev.get("content") and ev.get("type") in ("decision", "action", "error"):
                    st.write(f"{label} — {ev['content'][:220]}")
            status.update(label=label + "…")

        res = assistant.ask(question, thread_id=st.session_state.thread_id, agents=agents, verifier=verifier,
                            on_step=on_step)
        status.update(label=f"Terminé en {res.seconds} s", state="complete" if res.status != "error" else "error",
                      expanded=False)

    msg = {
        "role": "assistant", "content": res.answer, "question": question, "standalone": res.standalone,
        "status": res.status, "agents": res.agents_used, "sources": res.sources, "trace": res.trace,
        "usage": {k: v for k, v in res.usage.items() if k != "calls"}, "seconds": res.seconds,
        "verification": res.verification, "time": datetime.now().isoformat(timespec="seconds"),
    }
    st.session_state.chat.append(msg)
    render_message(msg)
