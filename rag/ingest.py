"""Chunk, embed and store the laws. Usage: python -m rag.ingest"""

from __future__ import annotations

from collections import Counter

from rag.chunking import load_laws, split_laws
from rag.config import CHROMA_DIR, LANGUAGES
from rag.vectorstore import build_vectorstore, get_embeddings


def main() -> None:
    embeddings = get_embeddings()
    for lang, language in LANGUAGES.items():
        entries = load_laws(language.laws)
        chunks = split_laws(entries)
        build_vectorstore(chunks, embeddings, lang=lang)
        print(f"{lang}: stored {len(chunks)} chunks from {len(entries)} paragraphs in {CHROMA_DIR}")
        print(dict(Counter(chunk.metadata["law"] for chunk in chunks)))


if __name__ == "__main__":
    main()
