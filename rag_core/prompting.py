
from __future__ import annotations
from .config import INSUFFICIENT_INFO
from .vectorstore import RetrievedChunk

SYSTEM_PROMPT = f"""Tu es un assistant documentaire. Tu réponds en français, de façon précise et structurée, \
UNIQUEMENT à partir des extraits numérotés fournis dans le CONTEXTE.

Règles :
1. N'utilise aucune connaissance extérieure au CONTEXTE.
2. Après chaque affirmation, cite le ou les extraits utilisés avec leur numéro entre crochets, par exemple [1] ou [2][4].
3. Si le CONTEXTE ne contient pas l'information nécessaire, réponds exactement : "{INSUFFICIENT_INFO}"
4. Si le CONTEXTE ne répond que partiellement, donne la partie disponible puis précise ce qui manque.
5. N'invente jamais de numéro d'extrait, de chiffre ou de référence."""


def format_source(meta: dict) -> str:
    label = meta.get("source", "?")
    if meta.get("page"):
        label += f", p. {meta['page']}"
    return label


def build_context(chunks: list[RetrievedChunk]) -> str:
    blocks = []
    for c in chunks:
        blocks.append(f"[{c.rank}] (source : {format_source(c.metadata)})\n{c.text}")
    return "\n\n---\n\n".join(blocks)


def build_messages(question: str, chunks: list[RetrievedChunk]) -> list[dict]:
    user = f"CONTEXTE :\n\n{build_context(chunks)}\n\n=====\n\nQUESTION : {question}\n\nRÉPONSE (avec citations [n]) :"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


CONDENSE_PROMPT = """Voici un historique de conversation et une nouvelle question de l'utilisateur.
Réécris la nouvelle question pour qu'elle soit compréhensible seule (remplace les pronoms et références implicites \
par les termes explicites de l'historique). Si elle est déjà autonome, renvoie-la telle quelle.
Réponds uniquement par la question réécrite, sans guillemets ni commentaire.

HISTORIQUE :
{history}

NOUVELLE QUESTION : {question}

QUESTION AUTONOME :"""


def build_condense_messages(question: str, history: list[dict], max_turns: int = 3) -> list[dict]:
    recent = history[-2 * max_turns:]
    lines = []
    for msg in recent:
        role = "Utilisateur" if msg["role"] == "user" else "Assistant"
        content = msg["content"]
        if len(content) > 600:
            content = content[:600] + "…"
        lines.append(f"{role} : {content}")
    return [{"role": "user", "content": CONDENSE_PROMPT.format(history="\n".join(lines), question=question)}]
