
from __future__ import annotations

import json
from datetime import datetime

import streamlit as st

from rag_core import RAGPipeline, Settings
from rag_core.prompting import format_source

st.set_page_config(page_title="Assistant documentaire RAG", page_icon="📚", layout="wide")


@st.cache_resource(show_spinner="Chargement du modèle d'embeddings et de l'index…")
def get_pipeline() -> RAGPipeline:
    pipe = RAGPipeline(Settings())
    stats = pipe.ensure_index()
    if stats:
        st.toast(f"Index construit : {stats['chunks']} chunks issus de {stats['documents']} documents.")
    return pipe


try:
    pipe = get_pipeline()
except FileNotFoundError as e:
    st.error(str(e))
    st.stop()

if "history" not in st.session_state:
    st.session_state.history = []  # [{role, content, sources?, retrieved?, ...}]

# --------------------------------------------------------------------------- #
# Barre latérale : paramètres, diagnostic, corpus
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("⚙️ Paramètres")
    if not pipe.settings.groq_api_key:
        st.error("GROQ_API_KEY absente. Créez un fichier `.env` (voir `.env.example`) puis relancez.")
        models = [pipe.settings.groq_model]
    else:
        models = pipe.llm.available_models()
    default = pipe.settings.groq_model
    model = st.selectbox("Modèle LLM (Groq)", models,
                         index=models.index(default) if default in models else 0)
    pipe.set_model(model)

    top_k = st.slider("Top-k chunks récupérés", 1, 10, pipe.settings.top_k)
    min_score = st.slider("Score minimal (cosinus) du meilleur chunk", 0.0, 1.0,
                          pipe.settings.min_score, 0.01,
                          help="En dessous de ce seuil, l'assistant déclare l'information insuffisante "
                               "sans interroger le LLM.")
    use_history = st.toggle("Reformuler les questions de suivi avec l'historique", value=True)
    diagnostic = st.toggle("🔍 Mode diagnostic", value=False,
                           help="Affiche les chunks récupérés, leurs scores et le prompt envoyé au LLM.")

    st.divider()
    st.subheader("📁 Corpus indexé")
    sources = pipe.store.sources()
    for src, n in sources.items():
        st.caption(f"• {src} — {n} chunks")
    st.caption(f"Total : {sum(sources.values())} chunks · embeddings : `{pipe.settings.embedding_model}`")
    if st.button("🔄 Reconstruire l'index"):
        with st.spinner("Indexation en cours…"):
            stats = pipe.build_index()
        st.success(f"{stats['documents']} documents, {stats['pages']} pages, "
                   f"{stats['chunks']} chunks ({stats['seconds']} s)")
        st.rerun()

    st.divider()
    col1, col2 = st.columns(2)
    if col1.button("🗑️ Effacer l'historique"):
        st.session_state.history = []
        st.rerun()
    export = [{k: v for k, v in m.items() if k in ("role", "content", "sources", "time")}
              for m in st.session_state.history]
    col2.download_button("💾 Exporter", json.dumps(export, ensure_ascii=False, indent=2),
                         file_name="historique_rag.json", mime="application/json",
                         disabled=not export)

# --------------------------------------------------------------------------- #
# Zone principale : conversation
# --------------------------------------------------------------------------- #
st.title("📚 Assistant documentaire — Intelligence artificielle")
st.caption("Posez une question : la réponse est générée uniquement à partir du corpus, avec ses sources.")


def render_diagnostic(msg: dict) -> None:
    with st.expander(f"🔍 Diagnostic — {len(msg['retrieved'])} chunks récupérés"):
        if msg.get("search_query") and msg["search_query"] != msg.get("question"):
            st.markdown(f"**Requête de recherche reformulée :** {msg['search_query']}")
        st.markdown(f"**Temps (s) :** {msg.get('timings', {})}")
        for c in msg["retrieved"]:
            cited = "✅ cité" if c["rank"] in msg.get("cited_ranks", []) else ""
            st.markdown(f"**[{c['rank']}] {c['label']}** — score `{c['score']:.3f}` {cited}")
            st.text(c["text"])
        if msg.get("messages"):
            st.markdown("**Prompt envoyé au LLM :**")
            st.code(msg["messages"][-1]["content"], language="markdown")


def render_message(msg: dict) -> None:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] != "assistant":
            return
        if msg.get("insufficient"):
            st.warning("Information insuffisante dans le corpus.")
        elif msg.get("sources"):
            st.markdown("**Sources :** " + " · ".join(f"`{s}`" for s in msg["sources"]))
        if diagnostic and msg.get("retrieved"):
            render_diagnostic(msg)


for m in st.session_state.history:
    render_message(m)

if question := st.chat_input("Votre question sur le corpus…"):
    user_msg = {"role": "user", "content": question, "time": datetime.now().isoformat(timespec="seconds")}
    render_message(user_msg)
    prior = [{"role": m["role"], "content": m["content"]} for m in st.session_state.history]
    st.session_state.history.append(user_msg)

    with st.spinner("Recherche dans le corpus et génération…"):
        try:
            res = pipe.ask(question, history=prior, top_k=top_k, min_score=min_score,
                           use_history=use_history)
        except Exception as e:  # erreur réseau, clé invalide, modèle retiré…
            st.error(f"Erreur : {e}")
            st.session_state.history.pop()
            st.stop()

    assistant_msg = {
        "role": "assistant",
        "content": res.answer,
        "question": question,
        "search_query": res.search_query,
        "insufficient": res.insufficient,
        "sources": res.sources_summary(),
        "cited_ranks": [c.rank for c in res.cited],
        "retrieved": [{"rank": c.rank, "label": format_source(c.metadata), "score": c.score,
                       "text": c.text} for c in res.retrieved],
        "messages": res.messages,
        "timings": res.timings,
        "time": datetime.now().isoformat(timespec="seconds"),
    }
    st.session_state.history.append(assistant_msg)
    render_message(assistant_msg)
