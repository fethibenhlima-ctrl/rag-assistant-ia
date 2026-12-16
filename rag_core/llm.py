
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

    def chat(self, messages: list[dict], max_tokens: int | None = None) -> str:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_tokens=max_tokens or self.max_tokens,
        )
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
