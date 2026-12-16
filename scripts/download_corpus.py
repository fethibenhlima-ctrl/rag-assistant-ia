
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pymupdf as fitz
import requests

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "sources.json"
CORPUS = ROOT / "data" / "corpus"
HEADERS = {"User-Agent": "rag-mini-projet/1.0 (projet etudiant; python-requests)"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="re-télécharger les fichiers existants")
    args = parser.parse_args()

    CORPUS.mkdir(parents=True, exist_ok=True)
    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    total_pages = 0
    for src in sources:
        dest = CORPUS / src["file"]
        if dest.exists() and not args.force:
            print(f"✓ déjà présent : {dest.name}")
        else:
            print(f"↓ {src['title']} …", end=" ", flush=True)
            for attempt in range(4):
                r = requests.get(src["url"], headers=HEADERS, timeout=120)
                if r.status_code == 429:
                    time.sleep(int(r.headers.get("Retry-After", 10)))
                    continue
                break
            r.raise_for_status()
            if not r.content.startswith(b"%PDF"):
                print("ERREUR : la réponse n'est pas un PDF")
                return 1
            dest.write_bytes(r.content)
            print(f"{len(r.content) / 1024:.0f} Ko")
            time.sleep(2)  # politesse envers l'API Wikimedia
        with fitz.open(dest) as doc:
            total_pages += doc.page_count
            print(f"   {doc.page_count} pages")
    print(f"\nTotal : {len(sources)} documents, {total_pages} pages.")
    if not 15 <= total_pages <= 40:
        print("⚠ Le total sort de la fourchette 15–40 pages : retirez ou ajoutez un document dans data/sources.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
