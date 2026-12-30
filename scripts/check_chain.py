"""Ask the RAG chain a few questions from the terminal.

Usage:
    python -m scripts.check_chain                          # zero_shot only (at most 6 model calls)
    python -m scripts.check_chain --prompts zero_shot cot  # compare prompts (2 calls per question)
"""

from __future__ import annotations

import argparse

from rag.chain import answer, get_llm
from rag.prompts import PROMPTS
from rag.vectorstore import load_vectorstore

QUESTIONS = [
    ("in KB", "Which fire resistance ratings may a door carry?"),
    ("in KB", "What new property was added for structural elements in the latest revision?"),
    ("in KB", "Who wins if the contract and the requirements document contradict each other?"),
    ("out, easy", "What is the capital of Australia?"),
    ("out, hard", "What fire rating do doors need in the Munich airport project?"),
    ("out, hard", "When is the technical design delivery due for the Hamburg office project?"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prompts", nargs="+", default=["zero_shot"], choices=list(PROMPTS))
    names = parser.parse_args().prompts
    print(f"Up to {len(QUESTIONS) * len(names)} model calls (questions refused by the distance gate cost none).")

    store, llm = load_vectorstore(), get_llm()
    for kind, question in QUESTIONS:
        print(f"\n[{kind}] {question}")
        for name in names:
            try:
                result = answer(question, store, llm=llm, prompt_name=name)
            except Exception as exc:  # noqa: BLE001  (usually an API limit: stop cleanly instead of a traceback)
                print(f"  {name:<15} STOPPED: {type(exc).__name__}: {str(exc)[:160]}")
                return
            distance = f"{result.best_distance:.2f}" if result.best_distance is not None else "-"
            note = " (gate, no model call)" if result.refused_by_gate else ""
            print(f"  {name:<15} d={distance} {result.seconds:.1f}s{note}\n    {result.text}")


if __name__ == "__main__":
    main()
