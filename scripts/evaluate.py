
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag_core import RAGPipeline  # noqa: E402


def cell(text: str, limit: int = 220) -> str:
    text = " ".join(text.split()).replace("|", "\\|")
    return text if len(text) <= limit else text[:limit] + "…"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-k", type=int, default=None)
    args = parser.parse_args()

    pipe = RAGPipeline()
    pipe.ensure_index()
    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))

    rows, details = [], []
    hits = refusals_ok = n_ans = n_unans = 0
    for i, q in enumerate(questions, 1):
        t = time.perf_counter()
        res = pipe.ask(q["question"], top_k=args.top_k, use_history=False)
        latency = time.perf_counter() - t
        sources_ret = [c.metadata["source"] for c in res.retrieved]
        best = res.retrieved[0].score if res.retrieved else 0.0

        if q["answerable"]:
            n_ans += 1
            rank = next((c.rank for c in res.retrieved if c.metadata["source"] == q["expected_source"]), None)
            ok = rank is not None
            hits += ok
            verdict = f"{'✅' if ok else '❌'} (rang {rank})" if ok else "❌"
        else:
            n_unans += 1
            ok = res.insufficient
            refusals_ok += ok
            verdict = "✅ refus" if ok else "❌ a répondu"

        rows.append(f"| {i} | {cell(q['question'], 90)} | {cell(res.answer)} | "
                    f"{cell(', '.join(res.sources_summary()) or '—', 120)} | {verdict} | "
                    f"{best:.3f} | {latency:.1f} s | |")
        details.append({**q, "answer": res.answer, "sources": res.sources_summary(),
                        "retrieved": sources_ret, "best_score": round(best, 4),
                        "insufficient": res.insufficient, "latency_s": round(latency, 2)})
        print(f"[{i}/{len(questions)}] {verdict} — {q['question']}")
        time.sleep(1)  # limite de débit Groq (offre gratuite)

    s = pipe.settings
    md = [
        "# Résultats de l'évaluation",
        "",
        f"Modèle LLM : `{s.groq_model}` · Embeddings : `{s.embedding_model}` · "
        f"Top-k : {args.top_k or s.top_k} · Chunks : {s.chunk_size}/{s.chunk_overlap} · Seuil : {s.min_score}",
        "",
        f"- Retrieval (document attendu dans le Top-k) : **{hits}/{n_ans}**",
        f"- Questions hors corpus correctement refusées : **{refusals_ok}/{n_unans}**",
        "",
        "| # | Question | Réponse | Sources | Retrieval / Refus | Score top-1 | Latence | Pertinence (1-5) |",
        "|---|---|---|---|---|---|---|---|",
        *rows,
    ]
    out = ROOT / "eval"
    (out / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (out / "results.json").write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRetrieval : {hits}/{n_ans} · Refus corrects : {refusals_ok}/{n_unans}")
    print("Résultats écrits dans eval/results.md et eval/results.json")


if __name__ == "__main__":
    main()
