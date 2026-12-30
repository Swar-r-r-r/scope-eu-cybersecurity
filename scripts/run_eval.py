"""Answer-level evaluation with an on-disk cache. Safe to stop and resume.

Usage:
    python -m scripts.run_eval                                   # zero_shot, 1 repeat, at most 20 new model calls
    python -m scripts.run_eval --lang de --max-calls 60          # the same questions in German
    python -m scripts.run_eval --prompts zero_shot cot --repeats 3 --max-calls 200 --base
    python -m scripts.run_eval --report                          # only print the table from what is cached
"""

from __future__ import annotations

import argparse
import json

from rag.chain import answer, get_llm
from rag.config import LANGUAGES, RESULTS_DIR
from rag.evaluation import AnswerCache, collect, summarise
from rag.prompts import PROMPTS
from rag.rerank import load_reranker
from rag.retrieval_eval import load_queries
from rag.vectorstore import load_vectorstore


def print_table(title: str, rows: list[dict]) -> None:
    columns = f"{'in-KB correct%':>15} {'cites valid%':>13} {'out-KB refused%':>16} {'stable%':>8} {'sec':>6}"
    print(f"\n{title}\n{'prompt':<16} {'runs':>5} {columns}")
    for r in rows:
        print(
            f"{r['prompt']:<16} {r['runs']:>5} {r['in_kb_correct_pct']!s:>15} {r['cited_valid_pct']!s:>13} "
            f"{r['out_of_kb_refused_pct']!s:>16} {r['stable_pct']!s:>8} {r['mean_seconds']:>6}",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lang", default="en", choices=list(LANGUAGES))
    parser.add_argument("--prompts", nargs="+", default=["zero_shot"], choices=list(PROMPTS))
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--max-calls", type=int, default=20, help="stop after this many NEW model calls")
    parser.add_argument("--base", action="store_true", help="also ask the plain model with no documents")
    parser.add_argument("--report", action="store_true", help="no model calls, just summarise the cache")
    args = parser.parse_args()

    suffix = "" if args.lang == "en" else f"_{args.lang}"
    queries, cache = load_queries(LANGUAGES[args.lang].queries), AnswerCache(RESULTS_DIR / f"answer_cache{suffix}.json")
    if not args.report:
        store, llm, scorer = load_vectorstore(lang=args.lang), get_llm(), load_reranker()
        used = collect(
            queries,
            cache,
            ask_rag=lambda q, prompt: answer(q, store, llm=llm, scorer=scorer, prompt_name=prompt, lang=args.lang),
            ask_base=(lambda q: llm.invoke(q).content.strip()) if args.base else None,
            prompts=args.prompts,
            repeats=args.repeats,
            max_new_calls=args.max_calls,
        )
        print(f"New model calls this run: {used}. Cached answers: {len(cache.records)} in {cache.path.name}")
    summary = {}
    for number in (1, 2, 3):
        subset = {kind: [q for q in queries[kind] if q.get("set", 1) == number] for kind in ("in_kb", "out_of_kb")}
        summary[f"set {number}"] = summarise(subset, cache)
        print_table(f"{args.lang}, question set {number}", summary[f"set {number}"])
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / f"answer_eval{suffix}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
