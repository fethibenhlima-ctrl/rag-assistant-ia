
from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer


@lru_cache(maxsize=2)
def _load_model(name: str) -> SentenceTransformer:
    return SentenceTransformer(name)


class Embedder:
    def __init__(self, model_name: str):
        self.model_name = model_name
        self.model = _load_model(model_name)
        self._e5 = "e5" in model_name.lower()

    def _prefix(self, texts: list[str], kind: str) -> list[str]:
        return [f"{kind}: {t}" for t in texts] if self._e5 else texts

    def embed_documents(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        vectors = self.model.encode(
            self._prefix(texts, "passage"),
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > 64,
        )
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.model.encode(self._prefix([text], "query"), normalize_embeddings=True)[0].tolist()
