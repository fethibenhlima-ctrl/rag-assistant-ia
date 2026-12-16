
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag_core import RAGPipeline  # noqa: E402
from rag_core.chunking import chunk_pages  # noqa: E402
from rag_core.loader import load_corpus  # noqa: E402

pipe = RAGPipeline()
stats = pipe.build_index(reset=True)
print(f"Index construit en {stats['seconds']} s : {stats['documents']} documents, "
      f"{stats['pages']} pages, {stats['chunks']} chunks.")
for src, n in pipe.store.sources().items():
    print(f"  - {src} : {n} chunks")

# Aperçu d'un chunk pour la fiche-réponse
chunks = chunk_pages(load_corpus(pipe.settings.corpus_dir), pipe.settings.chunk_size, pipe.settings.chunk_overlap)
if chunks:
    c = chunks[len(chunks) // 2]
    print("\nExemple de chunk :")
    print(f"  id = {c.id}\n  metadata = {c.metadata}\n  texte = {c.text[:300]}…")
