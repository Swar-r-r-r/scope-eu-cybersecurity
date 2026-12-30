"""Query the stored collection with a few test questions. Usage: python -m scripts.check_store"""

from __future__ import annotations

from rag.vectorstore import load_vectorstore

QUERIES = [
    ("in KB, PDF", "What fire rating values are allowed for walls and doors?"),
    ("in KB, PDF", "How often must the federated model be uploaded?"),
    ("in KB, HTML", "How is an EIR different from a BIM Execution Plan?"),
    ("out of KB", "What is the capital of Australia?"),
]


def main() -> None:
    store = load_vectorstore()
    for kind, query in QUERIES:
        print(f"\n[{kind}] {query}")
        for doc, distance in store.similarity_search_with_score(query, k=3):
            print(f"  distance {distance:.3f}  {doc.metadata['citation']:<45} {doc.page_content[:60]!r}")


if __name__ == "__main__":
    main()
