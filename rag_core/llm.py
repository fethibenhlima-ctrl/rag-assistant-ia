
from __future__ import annotations

import re

from groq import Groq

# Utilisé si la liste des modèles ne peut pas être récupérée.
FALLBACK_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
# Modèles audio, de modération ou à trop petit contexte : inutilisables ici.
_EXCLUDED = ("whisper", "orpheus", "tts", "guard", "embed")
_MIN_CONTEXT = 8192
_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


class GroqLLM:
    def __init__(self, api_key: str, model: str, temperature: float = 0.1, max_tokens: int = 1024):
        if not api_key:
            raise ValueError(
                "GROQ_API_KEY manquante : copiez .env.example en .env et renseignez votre clé "
                "(https://console.groq.com/keys)."
            )
        self.client = Groq(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.reset_usage()

    def reset_usage(self) -> None:
        """Compteurs cumulés (appels, tokens) utilisés par l'étude comparative."""
        self.usage = {"llm_calls": 0, "input_tokens": 0, "output_tokens": 0}

    def chat(self, messages: list[dict], max_tokens: int | None = None) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=max_tokens or self.max_tokens,
        )
        if resp.usage is not None:
            self.usage["llm_calls"] += 1
            self.usage["input_tokens"] += resp.usage.prompt_tokens or 0
            self.usage["output_tokens"] += resp.usage.completion_tokens or 0
        content = resp.choices[0].message.content or ""
        # Certains modèles de raisonnement (Qwen) incluent leur réflexion dans la réponse.
        return _THINK.sub("", content).strip()

    def available_models(self) -> list[str]:
        try:
            models = self.client.models.list().data
            names = sorted(
                m.id for m in models
                if getattr(m, "active", True)
                and (getattr(m, "context_window", None) or _MIN_CONTEXT) >= _MIN_CONTEXT
                and not any(x in m.id for x in _EXCLUDED)
            )
            return names or FALLBACK_MODELS
        except Exception:
            return FALLBACK_MODELS
