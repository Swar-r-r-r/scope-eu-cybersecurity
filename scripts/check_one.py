"""Show the top results and distances for one question. Makes no API call.

Usage: python -m scripts.check_one "Can I send the models to the client by email?"
"""

from __future__ import annotations

import sys

from rag.config import MAX_DISTANCE
from rag.search import METHODS, search
from rag.vectorstore import load_vectorstore


def main() -> None:
    question = " ".join(sys.argv[1:]) or "Can I send the models to the client by email?"
    store = load_vectorstore()
    print(f"question: {question}")
    print(f"methods : {METHODS}   gate: {MAX_DISTANCE}\n")
    for hit in search(store, question, method=METHODS[0], k=5):
        flag = "within gate" if hit.score is not None and hit.score <= MAX_DISTANCE else "beyond gate"
        print(f"{hit.score:.3f}  {flag:12}  {hit.chunk_id}")


if __name__ == "__main__":
    main()
