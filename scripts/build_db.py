"""Crée et alimente la base SQLite data/sql/llm_ecosystem.db à partir de schema.sql et seed.sql."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentic.config import AgenticSettings  # noqa: E402

SQL_DIR = ROOT / "data" / "sql"


def build(db_path: Path) -> dict[str, int]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    try:
        con.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        con.executescript((SQL_DIR / "seed.sql").read_text(encoding="utf-8"))
        con.commit()
        problems = con.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            raise RuntimeError(f"Violations de clés étrangères : {problems}")
        return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                for t in ("organisations", "modeles", "resultats_benchmarks")}
    finally:
        con.close()


if __name__ == "__main__":
    path = AgenticSettings().sql_db_path
    counts = build(path)
    print(f"Base créée : {path.relative_to(ROOT)}")
    for table, n in counts.items():
        print(f"  {table:22s} {n:4d} lignes")
