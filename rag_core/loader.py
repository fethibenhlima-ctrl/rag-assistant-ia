
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz  # PyMuPDF

from .config import SUPPORTED_EXTENSIONS


@dataclass
class Page:
    text: str
    metadata: dict = field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def list_documents(corpus_dir: Path) -> list[Path]:
    """Liste les fichiers supportés du corpus (tri alphabétique, reproductible)."""
    if not corpus_dir.exists():
        return []
    return sorted(
        p for p in corpus_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
_SUPERSCRIPT = 1  # bit « exposant » des spans PyMuPDF


def _page_text_without_superscripts(page) -> str:
    """Texte d'une page en ignorant les exposants (appels de notes [1], [2]…).

    Les blocs sont triés en ordre de lecture (haut→bas, gauche→droite).
    """
    data = page.get_text("dict", sort=True)
    blocks = []
    for block in data["blocks"]:
        if block.get("type") != 0:  # 0 = texte, 1 = image
            continue
        lines = []
        for line in block["lines"]:
            text = "".join(s["text"] for s in line["spans"] if not s["flags"] & _SUPERSCRIPT)
            if text.strip():
                lines.append(text)
        if lines:
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _parse_pdf(path: Path) -> tuple[list[str], str]:
    pages: list[str] = []
    with fitz.open(path) as doc:
        title = (doc.metadata or {}).get("title") or path.stem
        title = re.sub(r"\s+[—-]\s+Wikipédia$", "", title)
        for page in doc:
            pages.append(_page_text_without_superscripts(page))
    return pages, title


def _parse_text(path: Path, chars_per_page: int = 3000) -> tuple[list[str], str]:
    """Fichiers texte : découpe en pages virtuelles sur les sauts de paragraphe."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    title = path.stem
    first_line = raw.strip().splitlines()[0] if raw.strip() else ""
    if first_line.startswith("#"):
        title = first_line.lstrip("# ").strip()

    pages, current = [], ""
    for para in re.split(r"\n\s*\n", raw):
        if current and len(current) + len(para) > chars_per_page:
            pages.append(current)
            current = ""
        current += para + "\n\n"
    if current.strip():
        pages.append(current)
    return pages, title


# --------------------------------------------------------------------------- #
# Preprocessing
# --------------------------------------------------------------------------- #
_PAGE_NUMBER = re.compile(r"^\s*(page\s*)?\d{1,4}(\s*/\s*\d{1,4})?\s*$", re.IGNORECASE)
# Lignes ne contenant que des appels de notes résiduels : « 11, 12, 13, 14 »
_NOTE_CALLS = re.compile(r"^\s*\d{1,3}(\s*,\s*\d{1,3})+\s*$")


def _repeated_lines(pages: list[str], min_ratio: float = 0.5) -> set[str]:
    """Lignes courtes présentes sur au moins `min_ratio` des pages (en-têtes, pieds)."""
    if len(pages) < 3:
        return set()
    counter: Counter[str] = Counter()
    for text in pages:
        lines = {l.strip() for l in text.splitlines() if 0 < len(l.strip()) < 120}
        counter.update(lines)
    threshold = max(2, int(len(pages) * min_ratio))
    return {line for line, n in counter.items() if n >= threshold}


_BACK_MATTER = re.compile(
    r"^\s*(notes et références|références|notes|bibliographie|voir aussi|liens externes|"
    r"articles connexes|references|see also|external links|bibliography)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def _cut_back_matter(raw: str) -> tuple[str, bool]:
    """Tronque la page au premier titre de section annexe (références, liens…).

    Ces sections (listes de citations, URL) n'apportent pas de contenu et
    attirent à tort des questions hors sujet lors du retrieval.
    """
    m = _BACK_MATTER.search(raw)
    return (raw[:m.start()], True) if m else (raw, False)


def clean_text(text: str, boilerplate: set[str] | None = None) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "")              # tirets conditionnels
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    lines = []
    for line in text.split("\n"):
        stripped = line.strip()
        if boilerplate and stripped in boilerplate:
            continue
        if _PAGE_NUMBER.match(stripped) or _NOTE_CALLS.match(stripped):
            continue
        lines.append(stripped)
    text = "\n".join(lines)

    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)      # mots coupés en fin de ligne
    text = re.sub(r"(?<![.!?:;\n])\n(?!\n)", " ", text)  # lignes d'un même paragraphe
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# --------------------------------------------------------------------------- #
# Pipeline Loading + Parsing + Preprocessing
# --------------------------------------------------------------------------- #
def load_document(path: Path) -> list[Page]:
    ext = path.suffix.lower()
    if ext == ".pdf":
        raw_pages, title = _parse_pdf(path)
        page_label = True
    else:
        raw_pages, title = _parse_text(path)
        page_label = False

    boilerplate = _repeated_lines(raw_pages)
    pages: list[Page] = []
    for i, raw in enumerate(raw_pages, start=1):
        raw, reached_back_matter = _cut_back_matter(raw)
        text = clean_text(raw, boilerplate)
        if len(text) >= 30:  # ignore les pages vides / quasi vides
            pages.append(Page(
                text=text,
                metadata={
                    "source": path.name,
                    "title": title,
                    "file_type": ext.lstrip("."),
                    # numéro de page réel pour les PDF ; section virtuelle sinon
                    "page": i if page_label else 0,
                    "section": i,
                    "total_pages": len(raw_pages),
                },
            ))
        if reached_back_matter:
            break  # la suite = notes, références, bibliographie, liens
    return pages


def load_corpus(corpus_dir: Path) -> list[Page]:
    pages: list[Page] = []
    for path in list_documents(corpus_dir):
        pages.extend(load_document(path))
    return pages
