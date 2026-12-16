
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from .chunking import Chunk
from .embeddings import Embedder


@dataclass
class RetrievedChunk:
    rank: int
    id: str
    text: str
    metadata: dict
    score: float  # similarité cosinus (1 = identique)


class VectorStore:
    def __init__(self, persist_dir: Path, collection_name: str):
        persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(
            path=str(persist_dir), settings=ChromaSettings(anonymized_telemetry=False)
        )
        self.collection_name = collection_name
        self.collection = self._get_collection()

    def _get_collection(self):
        return self.client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"}
        )

    def count(self) -> int:
        return self.collection.count()

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass
        self.collection = self._get_collection()

    def add_chunks(self, chunks: list[Chunk], embedder: Embedder, batch_size: int = 128) -> None:
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start:start + batch_size]
            texts = [c.text for c in batch]
            self.collection.add(
                ids=[c.id for c in batch],
                documents=texts,
                embeddings=embedder.embed_documents(texts),
                metadatas=[c.metadata for c in batch],
            )

    def search(self, query_embedding: list[float], top_k: int) -> list[RetrievedChunk]:
        if self.count() == 0:
            return []
        res = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, self.count()),
            include=["documents", "metadatas", "distances"],
        )
        return [
            RetrievedChunk(rank=i + 1, id=cid, text=doc, metadata=meta, score=1.0 - dist)
            for i, (cid, doc, meta, dist) in enumerate(zip(
                res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
            ))
        ]

    def sources(self) -> dict[str, int]:
        """Nombre de chunks par document indexé."""
        data = self.collection.get(include=["metadatas"])
        counts: dict[str, int] = {}
        for meta in data["metadatas"]:
            counts[meta["source"]] = counts.get(meta["source"], 0) + 1
        return dict(sorted(counts.items()))
