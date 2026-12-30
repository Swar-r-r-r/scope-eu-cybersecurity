"""Load, chunk, embed and store every source. Usage: python -m rag.ingest"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rag.chunking import split_html_sections, split_pdf_clauses
from rag.config import CHROMA_DIR, HTML_PATH, PDF_PATH
from rag.loaders import load_pdf
from rag.vectorstore import build_vectorstore

if TYPE_CHECKING:
    from langchain_core.documents import Document


def build_chunks() -> list[Document]:
    """All chunks from all sources, structure-aware."""
    return split_pdf_clauses(load_pdf(PDF_PATH)) + split_html_sections(HTML_PATH)


def main() -> None:
    chunks = build_chunks()
    store = build_vectorstore(chunks)
    by_type: dict[str, int] = {}
    for chunk in chunks:
        by_type[chunk.metadata["source_type"]] = by_type.get(chunk.metadata["source_type"], 0) + 1
    print(f"Stored {len(chunks)} chunks {by_type} in {CHROMA_DIR}")
    print(f"Collection count: {store._collection.count()}")  # noqa: SLF001


if __name__ == "__main__":
    main()
