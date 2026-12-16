
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from langchain_text_splitters import RecursiveCharacterTextSplitter

from .loader import Page


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict = field(default_factory=dict)


def chunk_pages(pages: list[Page], chunk_size: int, chunk_overlap: int) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", "; ", ", ", " ", ""],
        keep_separator="end",
    )
    chunks: list[Chunk] = []
    counters: dict[str, int] = {}
    for page in pages:
        for piece in splitter.split_text(page.text):
            piece = piece.strip()
            if len(piece) < 40:
                continue
            source = page.metadata["source"]
            idx = counters.get(source, 0)
            counters[source] = idx + 1
            digest = hashlib.md5(f"{source}|{page.metadata['section']}|{idx}|{piece}".encode()).hexdigest()[:10]
            chunks.append(Chunk(
                id=f"{source}::{idx}::{digest}",
                text=piece,
                metadata={**page.metadata, "chunk_index": idx, "n_chars": len(piece)},
            ))
    return chunks
