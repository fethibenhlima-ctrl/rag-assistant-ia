"""Construit les tableaux et graphiques de l'étude comparative à partir de eval/comparison/results.json.

Sorties : eval/comparison/comparison.md et eval/comparison/*.png
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "eval" / "comparison"
sys.stdout.reconfigure(encoding="utf-8")

CONFIGS = {"rag_classique": "RAG classique", "agentic_docs": "Agentic (documents seuls)",
           "agentic_full": "Agentic (3 sources)"}
COLORS = {"rag_classique": "#257de0", "agentic_docs": "#f47230", "agentic_full": "#00b894"}  # slots 1-3 validés
SUBSETS = {"docs_only": "Sources identiques (documents)", "multi_source": "Questions SQL / Web / mixtes"}
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(st.mean(xs), 3) if xs else None


def aggregate(rows: list[dict]) -> dict:
    ans = [r for r in rows if r["answerable"]]
    una = [r for r in rows if not r["answerable"]]
    return {
        "n": len(rows),
        "exactitude": mean([float(r["correct"]) for r in rows]),
        "faits": mean([r["fact_score"] for r in ans]),
        "repondues_correctes": mean([float(r["correct"]) for r in ans]),
        "refus_corrects": mean([float(r["refused"]) for r in una]) if una else None,
        "refus_a_tort": mean([float(r["refused"]) for r in ans]),
        "latence": mean([r["seconds"] for r in rows]),
        "latence_med": round(st.median([r["seconds"] for r in rows]), 2) if rows else None,
        "appels": mean([r["usage"]["llm_calls"] for r in rows]),
        "tok_in": mean([r["usage"]["input_tokens"] for r in rows]),
        "tok_out": mean([r["usage"]["output_tokens"] for r in rows]),
        "tok_total": sum(r["usage"]["input_tokens"] + r["usage"]["output_tokens"] for r in rows),
        "appels_total": sum(r["usage"]["llm_calls"] for r in rows),
        "agents_ok": mean([float(r["agents_ok"]) for r in rows if "agents_ok" in r]),
        "corrigees": sum(bool(r.get("revised")) for r in rows),
        "verif_ok": sum(r.get("verification") == "valide" for r in rows),
    }


def pct(x):
    return "—" if x is None else f"{100 * x:.0f} %"


def num(x, d=1):
    return "—" if x is None else f"{x:.{d}f}"


def style(ax, title: str, ylabel: str = ""):
    ax.set_title(title, loc="left", fontsize=11, color=TEXT, fontweight="bold")
    ax.set_ylabel(ylabel, color=TEXT2, fontsize=9)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=9, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def grouped(ax, groups: list[str], series: list[str], values: dict, fmt):
    """Barres groupées fines, espacées de 2 px, étiquetées (peu de barres)."""
    width = 0.8 / max(1, len(series))
    for i, cfg in enumerate(series):
        xs = [g + (i - (len(series) - 1) / 2) * width for g in range(len(groups))]
        ys = [values.get((grp, cfg)) for grp in groups]
        for x, y in zip(xs, ys):
            if y is None:
                continue
            ax.bar(x, y, width * 0.92, color=COLORS[cfg], edgecolor="white", linewidth=2, zorder=3)
            ax.text(x, y, fmt(y), ha="center", va="bottom", fontsize=8, color=TEXT)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([SUBSETS.get(g, g) for g in groups], fontsize=9)


def legend(fig, series):
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[c]) for c in series]
    fig.legend(handles, [CONFIGS[c] for c in series], loc="upper center", ncol=len(series), frameon=False,
               fontsize=9, labelcolor=TEXT, bbox_to_anchor=(0.5, 1.0))


def main() -> None:
    data = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
    meta = data.pop("_meta", {})
    rows = [r for r in data.values() if r.get("status") != "error" or "429" not in r.get("answer", "")]
    groups = [g for g in SUBSETS if any(r["subset"] == g for r in rows)]
    series = [c for c in CONFIGS if any(r["config"] == c for r in rows)]
    agg = {(g, c): aggregate([r for r in rows if r["subset"] == g and r["config"] == c])
           for g in groups for c in series if any(r["subset"] == g and r["config"] == c for r in rows)}

    # --------------------------- Graphiques --------------------------- #
    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    panels = [("exactitude", "Réponses correctes", "% des questions", lambda v: f"{100 * v:.0f} %", 100),
              ("latence", "Temps moyen par question", "secondes", lambda v: f"{v:.1f} s", 1),
              ("appels", "Appels au LLM par question", "appels", lambda v: f"{v:.1f}", 1),
              ("tok_total_q", "Tokens par question (entrée + sortie)", "tokens", lambda v: f"{v:,.0f}".replace(",", " "), 1)]
    for ax, (key, title, ylabel, fmt, scale) in zip(axes.flat, panels):
        vals = {}
        for k, a in agg.items():
            v = (a["tok_in"] or 0) + (a["tok_out"] or 0) if key == "tok_total_q" else a[key]
            vals[k] = None if v is None else (v * 100 if scale == 100 else v)
        grouped(ax, groups, series, vals, (lambda f: (lambda y: f(y / 100)))(fmt) if scale == 100 else fmt)
        style(ax, title, ylabel)
    legend(fig, series)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(OUT / "comparaison_globale.png", dpi=150)
    plt.close(fig)

    # Exactitude par catégorie (questions multi-sources)
    ms = [r for r in rows if r["subset"] == "multi_source"]
    if ms:
        cats = list(dict.fromkeys(r["category"] for r in ms))
        fig, ax = plt.subplots(figsize=(12, 4.2))
        vals = {}
        for c in series:
            for cat in cats:
                sel = [r for r in ms if r["config"] == c and r["category"] == cat]
                if sel:
                    vals[(cat, c)] = 100 * st.mean(r["fact_score"] or 0.0 for r in sel)
        grouped(ax, cats, [c for c in series if c != "agentic_docs"], vals, lambda y: f"{y:.0f} %")
        style(ax, "Faits attendus présents dans la réponse, par type de question (valeur ajoutée SQL / Web)", "%")
        legend(fig, [c for c in series if c != "agentic_docs"])
        fig.tight_layout(rect=(0, 0, 1, 0.9))
        fig.savefig(OUT / "exactitude_par_categorie.png", dpi=150)
        plt.close(fig)

    # Latence par question (docs_only), pour voir la dispersion
    do = [r for r in rows if r["subset"] == "docs_only"]
    if do:
        ids = list(dict.fromkeys(r["id"] for r in do))
        fig, ax = plt.subplots(figsize=(12, 4))
        vals = {(r["id"], r["config"]): r["seconds"] for r in do}
        grouped(ax, ids, [c for c in series if c != "agentic_full"], vals, lambda y: "")
        style(ax, "Latence par question — sources identiques", "secondes")
        legend(fig, [c for c in series if c != "agentic_full"])
        fig.tight_layout(rect=(0, 0, 1, 0.9))
        fig.savefig(OUT / "latence_par_question.png", dpi=150)
        plt.close(fig)

    # --------------------------- Markdown --------------------------- #
    L = ["# Analyse comparative : RAG classique vs Agentic RAG", "",
         f"Exécution du {meta.get('date', '?')} · synthèse et RAG classique : `{meta.get('synthesis_model')}` · "
         f"orchestrateur : `{meta.get('orchestrator_model')}` · agents : `{meta.get('agent_model')}` · "
         f"vérificateur : `{meta.get('verifier_model')}` · Top-k {meta.get('top_k')} · seuil {meta.get('min_score')} · "
         f"Web : {meta.get('web_provider')}", "",
         "Conditions comparables : même corpus, même retriever (ChromaDB + multilingual-e5-small, Top-k et seuil "
         "identiques), même modèle et mêmes réglages pour la génération finale, mêmes questions, exécution "
         "séquentielle avec pause entre les questions.", "",
         "## Synthèse des métriques", "",
         "| Jeu de questions | Système | n | Correctes | Faits attendus couverts | Refus corrects (hors périmètre) | "
         "Refus à tort | Latence moy. | Latence méd. | Appels LLM / q | Tokens entrée / q | Tokens sortie / q | "
         "Tokens totaux | Appels totaux |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for (g, c), a in agg.items():
        L.append(f"| {SUBSETS[g]} | {CONFIGS[c]} | {a['n']} | {pct(a['exactitude'])} | {pct(a['faits'])} | "
                 f"{pct(a['refus_corrects'])} | {pct(a['refus_a_tort'])} | {num(a['latence'], 2)} s | "
                 f"{num(a['latence_med'], 2)} s | {num(a['appels'], 2)} | {num(a['tok_in'], 0)} | "
                 f"{num(a['tok_out'], 0)} | {a['tok_total']} | {a['appels_total']} |")
    L += ["", "![Comparaison globale](comparaison_globale.png)", ""]
    if ms:
        L += ["![Faits attendus par catégorie](exactitude_par_categorie.png)", ""]
    if do:
        L += ["![Latence par question](latence_par_question.png)", ""]

    agentic = [a for (g, c), a in agg.items() if c.startswith("agentic")]
    if agentic:
        L += ["## Comportement agentique", ""]
        for (g, c), a in agg.items():
            if c.startswith("agentic"):
                L.append(f"- **{CONFIGS[c]} — {SUBSETS[g]}** : réponses validées par le vérificateur "
                         f"{a['verif_ok']}/{a['n']}, réponses corrigées après vérification {a['corrigees']}"
                         + (f", agents attendus sélectionnés {pct(a['agents_ok'])}" if a["agents_ok"] is not None else ""))
        L.append("")

    L += ["## Détail par question", "",
          "| Id | Catégorie | Question | Système | Statut | Correct | Faits | Agents | Latence | Appels | Tokens |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (list(SUBSETS).index(r["subset"]), int(r["id"][1:]), r["config"])):
        u = r["usage"]
        L.append(f"| {r['id']} | {r['category']} | {r['question']} | {CONFIGS[r['config']]} | {r['status']} | "
                 f"{'✅' if r['correct'] else '❌'} | {pct(r['fact_score'])} | {', '.join(r.get('agents', []))} | "
                 f"{r['seconds']} s | {u['llm_calls']} | {u['input_tokens'] + u['output_tokens']} |")
    L += ["", "## Réponses", ""]
    for r in sorted(rows, key=lambda r: (list(SUBSETS).index(r["subset"]), int(r["id"][1:]), r["config"])):
        L += [f"<details><summary>{r['id']} — {CONFIGS[r['config']]} — {r['question']}</summary>", "",
              r["answer"], "", "</details>", ""]
    (OUT / "comparison.md").write_text("\n".join(L), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps({f"{g}|{c}": a for (g, c), a in agg.items()},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    for (g, c), a in agg.items():
        print(f"{g:13s} {c:14s} n={a['n']:2d} correct={pct(a['exactitude']):>5s} faits={pct(a['faits']):>5s} "
              f"lat={num(a['latence'], 2)}s appels={num(a['appels'], 2)} tokens/q="
              f"{num((a['tok_in'] or 0) + (a['tok_out'] or 0), 0)}")
    print(f"→ {(OUT / 'comparison.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
