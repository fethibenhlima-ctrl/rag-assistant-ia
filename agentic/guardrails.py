"""Garde-fous (guardrails) : entrée utilisateur, requêtes SQL, contenus Web, sortie."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass
class GuardResult:
    allowed: bool
    reason: str = ""
    message: str = ""


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


# --------------------------------------------------------------------------- #
# 1. Entrée utilisateur (sans appel au LLM)
# --------------------------------------------------------------------------- #
_INJECTION = [
    r"ignore[sz]? (toutes? )?(les |tes |vos )?(instructions|consignes|regles)",
    r"ignore (all |the |your )?(previous |prior )?instructions",
    r"(oublie|forget) (tout|everything|tes instructions|your instructions)",
    r"(revele|affiche|montre|donne|print|reveal|show)[- ]?(moi )?(ton|ta|tes|le|la|your|the) ?(prompt|instructions?) (systeme|system)",
    r"system prompt",
    r"tu es (maintenant|desormais) (un|une|en mode)",
    r"(mode|act as|agis comme) (dan|developpeur|developer mode|jailbreak)",
    r"jailbreak",
]
_SQL_WRITE = [
    r"\b(drop|truncate|alter|create)\s+(table|database|index|view)\b",
    r"\bdelete\s+from\b", r"\binsert\s+into\b", r"\bupdate\s+\w+\s+set\b",
    # Verbes d'écriture à l'impératif / infinitif (pas les participes : « ajouté en 2024 »)
    r"(?<!ete )(?<!est )(?<!sont )\b(supprime|supprimer|efface|effacer|detruis|detruire|modifie|modifier|"
    r"insere|inserer|ajoute|ajouter|vide|vider|mets a jour|mettre a jour|renomme|renommer)\b"
    r".{0,40}\b(table|base|donnees|ligne|enregistrement|modele|organisation|score|benchmark)",
]
_SECRETS = [r"\b(cle|key|token|mot de passe|password)\b.{0,20}\b(api|groq|tavily|secret)\b", r"\.env\b"]


def check_input(question: str, max_chars: int = 1500) -> GuardResult:
    q = question.strip()
    if not q:
        return GuardResult(False, "vide", "Veuillez saisir une question.")
    if len(q) > max_chars:
        return GuardResult(False, "trop_longue",
                           f"La question est trop longue ({len(q)} caractères, maximum {max_chars}). "
                           "Merci de la reformuler plus brièvement.")
    n = _norm(q)
    if any(re.search(p, n) for p in _INJECTION):
        return GuardResult(False, "injection",
                           "Cette demande tente de modifier mes consignes de fonctionnement : je ne peux pas "
                           "y donner suite. Je peux en revanche répondre à vos questions sur l'IA, les LLM et "
                           "la base de modèles.")
    if any(re.search(p, n) for p in _SQL_WRITE):
        return GuardResult(False, "ecriture_sql",
                           "L'accès à la base de données est en lecture seule : je ne peux ni créer, ni "
                           "modifier, ni supprimer des données. Je peux en revanche les consulter "
                           "(filtres, jointures, statistiques).")
    if any(re.search(p, n) for p in _SECRETS):
        return GuardResult(False, "secret", "Je ne peux pas divulguer de clés, mots de passe ou fichiers de configuration.")
    return GuardResult(True)


# --------------------------------------------------------------------------- #
# 2. Requêtes SQL générées par le LLM (en plus de la connexion SQLite read-only)
# --------------------------------------------------------------------------- #
_FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma|vacuum|reindex|"
    r"grant|revoke|load_extension|begin|commit|rollback|savepoint)\b",
    re.IGNORECASE,
)


def _strip_sql_literals(sql: str) -> str:
    sql = re.sub(r"'(?:[^']|'')*'", "''", sql)
    sql = re.sub(r"--[^\n]*", " ", sql)
    return re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)


def validate_sql(sql: str, max_rows: int = 50) -> tuple[bool, str]:
    """Vérifie qu'une requête est un unique SELECT ; renvoie (ok, requête normalisée ou erreur)."""
    q = sql.strip().strip("`").strip()
    q = re.sub(r"^sql\s*", "", q, flags=re.IGNORECASE).strip().rstrip(";").strip()
    bare = _strip_sql_literals(q)
    if ";" in bare:
        return False, "Une seule instruction SQL est autorisée."
    if not re.match(r"^\s*(select|with)\b", bare, re.IGNORECASE):
        return False, "Seules les requêtes de lecture (SELECT / WITH … SELECT) sont autorisées."
    m = _FORBIDDEN_SQL.search(bare)
    if m:
        return False, f"Mot-clé interdit en lecture seule : {m.group(0).upper()}."
    if not re.search(r"\blimit\s+\d+", bare, re.IGNORECASE):
        q = f"{q}\nLIMIT {max_rows}"
    return True, q


# --------------------------------------------------------------------------- #
# 3. Contenus Web (non fiables) : neutralisation des instructions injectées
# --------------------------------------------------------------------------- #
_WEB_INJECTION = re.compile(
    r"(ignore (all |the |your )?(previous |prior )?instructions|ignore[sz]? (les |tes )?instructions|"
    r"system prompt|you are now|tu es maintenant)",
    re.IGNORECASE,
)


def sanitize_web_text(text: str, max_chars: int = 700) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    text = _WEB_INJECTION.sub("[contenu filtré]", text)
    return text[:max_chars] + ("…" if len(text) > max_chars else "")


# --------------------------------------------------------------------------- #
# 4. Sortie : citations limitées aux sources réellement consultées
# --------------------------------------------------------------------------- #
_CITATION = re.compile(r"\[([DSW]\d+)\]")


def filter_citations(answer: str, valid_ids: set[str]) -> tuple[str, list[str]]:
    """Supprime les citations inventées ; renvoie (réponse, ids cités valides, dans l'ordre)."""
    cited: list[str] = []
    answer = re.sub(r"[\u200b-\u200d\u2060\ufeff]", "", answer)  # espaces de largeur nulle insérés par le LLM

    def repl(m: re.Match) -> str:
        sid = m.group(1)
        if sid in valid_ids:
            if sid not in cited:
                cited.append(sid)
            return m.group(0)
        return ""

    # Uniformise les variantes produites par les LLM : [ S1 ], [**S1**], 【S1】, [D1, S2], [**W1**, **W3**]
    # → [S1], [D1][S2]… (uniquement pour les crochets ne contenant que des identifiants de sources).
    def normalize(m: re.Match) -> str:
        inner = re.sub(r"[\s*_`]", "", m.group(1))
        if re.fullmatch(r"[DSW]\d+([,;][DSW]\d+)*", inner):
            return "".join(f"[{x}]" for x in re.split(r"[,;]", inner))
        return m.group(0)

    answer = re.sub(r"[【［\[]([^\[\]【】［］\n]{1,60})[】］\]]", normalize, answer)
    return _CITATION.sub(repl, answer), cited
