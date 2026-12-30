"""ChromaDB vector store with embeddings from a local model."""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

from rag.config import CHROMA_DIR, LANGUAGES, SEARCH, SearchSettings

if TYPE_CHECKING:
    from langchain_core.documents import Document


def get_embeddings(settings: SearchSettings = SEARCH) -> HuggingFaceEmbeddings:
    """The embedding model. Vectors are normalised so cosine distance behaves consistently."""
    return HuggingFaceEmbeddings(
        model_name=settings.embedding_model,
        encode_kwargs={"normalize_embeddings": True, "prompt": settings.passage_prefix},
        query_encode_kwargs={"normalize_embeddings": True, "prompt": settings.query_prefix},
    )


def _open(embeddings: HuggingFaceEmbeddings, lang: str) -> Chroma:
    return Chroma(
        collection_name=LANGUAGES[lang].collection,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
        collection_configuration={"hnsw": {"space": "cosine"}},  # Chroma's default is squared L2
    )


def build_vectorstore(
    chunks: list[Document], embeddings: HuggingFaceEmbeddings | None = None, *, lang: str = "en",
) -> Chroma:
    """Embed the chunks into a fresh collection. Re-running replaces the old one instead of duplicating."""
    ids = [c.metadata["chunk_id"] for c in chunks]
    if len(set(ids)) != len(ids):
        msg = "Chunk IDs are not unique"
        raise ValueError(msg)
    embeddings = embeddings or get_embeddings()
    _open(embeddings, lang).delete_collection()
    store = _open(embeddings, lang)
    store.add_documents(chunks, ids=ids)
    return store


def load_vectorstore(embeddings: HuggingFaceEmbeddings | None = None, *, lang: str = "en") -> Chroma:
    """Open the existing collection without re-embedding anything."""
    return _open(embeddings or get_embeddings(), lang)
