"""Étude comparative : RAG classique vs Agentic RAG, sur un ensemble commun de questions.

Configurations :
  - rag_classique  : pipeline du projet précédent (retrieval → prompt → 1 appel LLM)
  - agentic_docs   : système multi-agent restreint à l'agent Documents (sources identiques)
  - agentic_full   : système multi-agent complet (Documents + SQL + Web + vérificateur)

Jeux de questions (eval/agentic_questions.json) :
  - docs_only    → rag_classique vs agentic_docs   (comparaison à sources identiques)
  - multi_source → rag_classique vs agentic_full   (valeur ajoutée des sources SQL et Web)

Les résultats sont enregistrés au fil de l'eau dans eval/comparison/results.json : le script peut être
relancé pour compléter une exécution interrompue (quota Groq), sans refaire les questions déjà traitées.

Usage : python scripts/compare.py [--only docs_only|multi_source] [--pause 10] [--force] [--limit N]
Puis :  python scripts/report_comparison.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from agentic.config import AgenticSettings  # noqa: E402
from agentic.service import AgenticRAG  # noqa: E402

QUESTIONS = ROOT / "eval" / "agentic_questions.json"
OUT_DIR = ROOT / "eval" / "comparison"
RESULTS = OUT_DIR / "results.json"
REFUSAL_STATUSES = {"insufficient", "out_of_scope", "blocked"}
QUOTA_MARKERS = ("rate_limit", "rate limit", "429", "tokens per day", "requests per day")


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[\u2010-\u2015\u2011]", "-", text).replace("\u202f", " ").replace("\xa0", " ")


def fact_score(answer: str, facts: list[list[str]]) -> float | None:
    if not facts:
        return None
    a = norm(answer)
    return round(sum(any(norm(v) in a for v in group) for group in facts) / len(facts), 3)


def evaluate(q: dict, answer: str, refused: bool, sources: list[dict]) -> dict:
    fs = fact_score(answer, q.get("facts", []))
    if not q["answerable"]:
        correct = refused
    else:
        correct = (not refused) and fs == 1.0
        if q.get("needs_web_source"):
            correct = correct and any(s.get("type") == "web" for s in sources)
    return {"fact_score": fs, "refused": refused, "correct": bool(correct)}


def run_classic(rag: AgenticRAG, q: dict) -> dict:
    pipe = rag.toolbox.pipeline
    pipe.set_model(rag.settings.synthesis_model)  # même modèle que la synthèse agentique
    pipe.llm.reset_usage()
    t0 = time.perf_counter()
    res = pipe.ask(q["question"], use_history=False)
    seconds = round(time.perf_counter() - t0, 2)
    sources = [{"type": "document", "label": s} for s in res.sources_summary()]
    return {"answer": res.answer, "status": "insufficient" if res.insufficient else "ok", "seconds": seconds,
            "usage": dict(pipe.llm.usage), "sources": sources, "agents": ["documents"],
            "best_score": round(res.retrieved[0].score, 3) if res.retrieved else None,
            **evaluate(q, res.answer, res.insufficient, sources)}


def run_agentic(rag: AgenticRAG, q: dict, agents: list[str] | None) -> dict:
    res = rag.ask(q["question"], thread_id=f"eval-{q['id']}-{time.time_ns()}", agents=agents)
    refused = res.status in REFUSAL_STATUSES
    out = {"answer": res.answer, "status": res.status, "seconds": res.seconds,
           "usage": {k: v for k, v in res.usage.items() if k != "calls"}, "sources": res.sources,
           "agents": res.agents_used, "rounds": res.rounds, "verification": res.verification.get("verdict"),
           "revised": any(e["node"] == "synthese" and "corrigée" in e["content"] for e in res.trace),
           "trace": [{k: e.get(k) for k in ("t", "node", "type", "content")} for e in res.trace],
           **evaluate(q, res.answer, refused, res.sources)}
    if q.get("expected_agents"):
        out["agents_ok"] = set(q["expected_agents"]) <= set(res.agents_used)
    return out


def is_quota_error(r: dict) -> bool:
    return r["status"] == "error" and any(m in r["answer"].lower() for m in QUOTA_MARKERS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["docs_only", "multi_source"])
    ap.add_argument("--pause", type=float, default=10.0, help="pause entre deux exécutions (limite de tokens/min)")
    ap.add_argument("--force", action="store_true", help="refaire les questions déjà traitées")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() and not args.force else {}
    rag = AgenticRAG(AgenticSettings())
    s = rag.settings
    results["_meta"] = {
        "synthesis_model": s.synthesis_model, "orchestrator_model": s.orchestrator_model,
        "agent_model": s.agent_model, "verifier_model": s.verifier_model,
        "classic_model": s.synthesis_model, "top_k": s.rag.top_k, "min_score": s.rag.min_score,
        "web_provider": rag.toolbox.web.provider, "date": time.strftime("%Y-%m-%d %H:%M"),
    }

    plan = []
    if args.only in (None, "docs_only"):
        plan += [("docs_only", q, cfg) for q in data["docs_only"] for cfg in ("rag_classique", "agentic_docs")]
    if args.only in (None, "multi_source"):
        plan += [("multi_source", q, cfg) for q in data["multi_source"] for cfg in ("rag_classique", "agentic_full")]

    done = 0
    for subset, q, cfg in plan:
        key = f"{subset}|{q['id']}|{cfg}"
        if key in results and not is_quota_error(results[key]):
            continue
        if args.limit and done >= args.limit:
            break
        print(f"[{subset}] {q['id']} · {cfg} : {q['question'][:70]}", flush=True)
        try:
            if cfg == "rag_classique":
                r = run_classic(rag, q)
            else:
                r = run_agentic(rag, q, ["documents"] if cfg == "agentic_docs" else None)
        except Exception as e:
            r = {"answer": f"{type(e).__name__} : {e}", "status": "error", "seconds": 0,
                 "usage": {"llm_calls": 0, "input_tokens": 0, "output_tokens": 0}, "sources": [], "agents": [],
                 "fact_score": None, "refused": False, "correct": False}
        r.update({"id": q["id"], "subset": subset, "config": cfg, "category": q["category"],
                  "question": q["question"], "answerable": q["answerable"]})
        results[key] = r
        RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        u = r["usage"]
        print(f"    → {r['status']} · correct={r['correct']} · faits={r['fact_score']} · {r['seconds']} s · "
              f"{u['llm_calls']} appels · {u['input_tokens']}+{u['output_tokens']} tokens", flush=True)
        if is_quota_error(r):
            print("Quota Groq atteint : relancez le script plus tard pour compléter.")
            break
        done += 1
        time.sleep(args.pause if u["llm_calls"] else 0.5)

    print(f"\nRésultats : {RESULTS.relative_to(ROOT)} — lancez scripts/report_comparison.py")


if __name__ == "__main__":
    main()
