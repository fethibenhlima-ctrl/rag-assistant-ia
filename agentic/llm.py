"""Fabrique de modèles Groq (LangChain), comptage des tokens et sorties structurées."""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, TypeVar

from groq import BadRequestError, RateLimitError
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult
from langchain_groq import ChatGroq
from pydantic import BaseModel, ValidationError

from .config import AgenticSettings

T = TypeVar("T", bound=BaseModel)
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


def make_chat(settings: AgenticSettings, model: str, *, temperature: float | None = None,
              max_tokens: int = 1500, reasoning_effort: str | None = None) -> ChatGroq:
    """Crée un ChatGroq adapté à la famille du modèle."""
    if not settings.groq_api_key:
        raise ValueError("GROQ_API_KEY manquante : copiez .env.example en .env et renseignez votre clé.")
    kwargs: dict[str, Any] = {}
    if "gpt-oss" in model:
        if reasoning_effort:
            kwargs["reasoning_effort"] = reasoning_effort
    elif "qwen" in model:
        kwargs["reasoning_format"] = "hidden"  # pas de balises <think> dans la réponse
    return ChatGroq(
        model=model,
        api_key=settings.groq_api_key,
        temperature=settings.rag.temperature if temperature is None else temperature,
        max_tokens=max_tokens,
        max_retries=settings.llm_max_retries,
        timeout=settings.llm_timeout,
        **kwargs,
    )


def clean_text(content: Any) -> str:
    if isinstance(content, list):  # contenu multi-blocs
        content = "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return _THINK.sub("", content or "").strip()


class UsageTracker(BaseCallbackHandler):
    """Compte les appels LLM, les tokens d'entrée/sortie et la durée de chaque appel.

    Thread-safe : les agents spécialisés s'exécutent en parallèle.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._starts: dict[Any, tuple[float, str]] = {}
        self.calls: list[dict] = []

    def on_chat_model_start(self, serialized, messages, *, run_id, tags=None, metadata=None, **kw):
        role = (metadata or {}).get("role") or next((t for t in (tags or []) if t.startswith("role:")), "")
        with self._lock:
            self._starts[run_id] = (time.perf_counter(), str(role).removeprefix("role:"))

    def on_llm_end(self, response: LLMResult, *, run_id, **kw):
        with self._lock:
            start, role = self._starts.pop(run_id, (time.perf_counter(), ""))
        inp = out = 0
        model = ""
        for gens in response.generations:
            for g in gens:
                msg = getattr(g, "message", None)
                usage = getattr(msg, "usage_metadata", None) or {}
                inp += usage.get("input_tokens", 0)
                out += usage.get("output_tokens", 0)
                model = (getattr(msg, "response_metadata", None) or {}).get("model_name", model)
        with self._lock:
            self.calls.append({"role": role, "model": model, "input_tokens": inp, "output_tokens": out,
                               "seconds": round(time.perf_counter() - start, 2)})

    def on_llm_error(self, error, *, run_id, **kw):
        with self._lock:
            self._starts.pop(run_id, None)

    def summary(self) -> dict:
        with self._lock:
            calls = list(self.calls)
        by_role: dict[str, dict] = {}
        for c in calls:
            r = by_role.setdefault(c["role"] or "autre", {"calls": 0, "input_tokens": 0, "output_tokens": 0})
            r["calls"] += 1
            r["input_tokens"] += c["input_tokens"]
            r["output_tokens"] += c["output_tokens"]
        return {
            "llm_calls": len(calls),
            "input_tokens": sum(c["input_tokens"] for c in calls),
            "output_tokens": sum(c["output_tokens"] for c in calls),
            "by_role": by_role,
            "calls": calls,
        }


def role_config(config: dict | None, role: str) -> dict:
    """Ajoute le rôle (planificateur, agent SQL…) dans les métadonnées de l'appel."""
    cfg = dict(config or {})
    cfg["metadata"] = {**(cfg.get("metadata") or {}), "role": role}
    cfg["run_name"] = role
    return cfg


def _extract_json(text: str) -> dict:
    text = clean_text(text)
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            text = text[start:end + 1]
    return json.loads(text)


def _backup_config(config: dict | None) -> dict:
    cfg = dict(config or {})
    role = (cfg.get("metadata") or {}).get("role", "")
    cfg["metadata"] = {**(cfg.get("metadata") or {}), "role": f"{role}_secours"}
    return cfg


def make_backup(settings: AgenticSettings, model: str, max_tokens: int = 2500) -> ChatGroq | None:
    """Modèle de secours utilisé quand le quota du modèle principal est épuisé (erreur 429)."""
    backup = settings.fallback_model if settings.fallback_model != model else settings.agent_model
    if not backup or backup == model:
        return None
    return make_chat(settings, backup, temperature=0.0, max_tokens=max_tokens,
                     reasoning_effort=settings.reasoning_effort)


def invoke_llm(llm: ChatGroq, messages: list, config: dict | None, backup: ChatGroq | None = None):
    """Appel simple avec bascule sur le modèle de secours en cas de quota atteint."""
    try:
        return llm.invoke(messages, config=config)
    except RateLimitError:
        if backup is None:
            raise
        return backup.invoke(messages, config=_backup_config(config))


def invoke_structured(llm: ChatGroq, schema: type[T], messages: list[BaseMessage], config: dict | None,
                      backup: ChatGroq | None = None) -> T:
    """Sortie structurée ; bascule sur le modèle de secours en cas de quota atteint (429)."""
    try:
        return _invoke_structured(llm, schema, messages, config)
    except RateLimitError:
        if backup is None:
            raise
        return _invoke_structured(backup, schema, messages, _backup_config(config))


def _invoke_structured(llm: ChatGroq, schema: type[T], messages: list[BaseMessage], config: dict | None) -> T:
    """Sortie structurée (JSON Schema) avec repli sur l'analyse du JSON brut."""
    try:
        # Mode strict (décodage contraint) disponible sur les modèles gpt-oss de Groq ; sans lui,
        # le modèle recopie parfois le schéma au lieu de le remplir.
        strict = "gpt-oss" in llm.model_name
        structured = llm.with_structured_output(schema, method="json_schema", include_raw=True,
                                                **({"strict": True} if strict else {}))
        res = structured.invoke(messages, config=config)
        if res.get("parsed") is not None:
            return res["parsed"]
        raw = res.get("raw")
        if raw is not None and raw.content:
            return schema.model_validate(_extract_json(raw.content))
        raise ValueError(f"Sortie structurée invalide : {res.get('parsing_error')}")
    except (ValidationError, json.JSONDecodeError, ValueError, BadRequestError) as e:
        # Repli : demande explicite de JSON (un seul appel supplémentaire).
        hint = (f"Réponds uniquement par un objet JSON valide conforme à ce schéma :\n"
                f"{json.dumps(schema.model_json_schema(), ensure_ascii=False)}")
        msg = llm.invoke([*messages, ("user", hint)], config=config)
        try:
            return schema.model_validate(_extract_json(msg.content))
        except Exception:
            raise ValueError(f"Impossible d'obtenir une sortie structurée : {e}") from e
