"""Compare similarity, MMR and keyword retrieval on the labelled questions. Usage: python -m scripts.check_search"""

from __future__ import annotations

import json

from rag.config import QUERIES_PATH, RESULTS_DIR
from rag.retrieval_eval import evaluate_method, load_queries, threshold_table, top1_distances
from rag.search import METHODS, build_keyword_index
from rag.vectorstore import load_vectorstore

THRESHOLDS = [0.4, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8]


def main() -> None:
    store = load_vectorstore()
    keyword_index = build_keyword_index(store)
    queries = load_queries(QUERIES_PATH)

    results: dict = {"retrieval": {}}
    print(f"{'method':<11} {'questions':<11} {'n':>3} {'hit@1':>6} {'hit@3':>6} {'hit@5':>6} {'MRR':>6}")
    for method in METHODS:
        scores = evaluate_method(store, queries["in_kb"], method, keyword_index=keyword_index)
        results["retrieval"][method] = scores
        for category, s in scores.items():
            cells = f"{s['n']:>3} {s['hit@1']:>6} {s['hit@3']:>6} {s['hit@5']:>6} {s['mrr']:>6}"
            print(f"{method:<11} {category:<11} {cells}")

    in_kb = top1_distances(store, queries["in_kb"])
    out_easy = top1_distances(store, [q for q in queries["out_of_kb"] if q["category"] == "easy"])
    out_hard = top1_distances(store, [q for q in queries["out_of_kb"] if q["category"] == "hard"])
    print(f"\nTop-1 cosine distance  in-KB: {min(in_kb):.2f}-{max(in_kb):.2f}")
    print(f"  out-of-KB easy: {min(out_easy):.2f}-{max(out_easy):.2f}")
    print(f"  out-of-KB hard: {min(out_hard):.2f}-{max(out_hard):.2f}")
    table = threshold_table(in_kb, out_easy + out_hard, THRESHOLDS)
    print(f"\n{'cut-off':>8} {'in-KB answered %':>17} {'out-of-KB refused %':>20}")
    for row in table:
        print(f"{row['threshold']:>8} {row['answered_in_kb_pct']:>17} {row['refused_out_of_kb_pct']:>20}")
    results["distances"] = {"in_kb": in_kb, "out_easy": out_easy, "out_hard": out_hard, "thresholds": table}

    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "retrieval_eval.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {RESULTS_DIR / 'retrieval_eval.json'}")


if __name__ == "__main__":
    main()
