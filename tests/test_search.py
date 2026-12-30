"""Keyword index, rank fusion and chunk IDs. None of these needs embeddings or a database."""

from __future__ import annotations

import pytest
from langchain_core.documents import Document

from rag.search import Hit, KeywordIndex, chunk_id, fuse, search, tokenize


def pdf(clause: str, text: str) -> Document:
    return Document(page_content=text, metadata={"source_type": "pdf", "clause_id": clause})


def test_chunk_ids_for_both_source_types() -> None:
    assert chunk_id(pdf("EIR-3.2", "x")) == "pdf:EIR-3.2"
    html = Document(page_content="x", metadata={"source_type": "html", "section": "Checking a delivery!"})
    assert chunk_id(html) == "html:checking-a-delivery"


def test_tokenize_keeps_identifiers_whole() -> None:
    assert tokenize("Set FireRating_Minutes, EPSG:25833") == ["set", "firerating_minutes", "epsg", "25833"]


def test_keyword_index_ranks_the_chunk_with_the_rare_term_first() -> None:
    docs = [
        pdf("EIR-1.1", "Models shall be delivered through the common data environment"),
        pdf("EIR-2.4", "Information sent by email is not accepted as a delivery"),
        pdf("EIR-3.1", "Doors shall carry a fire rating"),
    ]
    hits = KeywordIndex(docs).search("can I send it by email", k=3)
    assert hits[0].chunk_id == "pdf:EIR-2.4"


def test_keyword_index_returns_nothing_when_no_term_matches() -> None:
    assert KeywordIndex([pdf("EIR-1.1", "alpha beta")]).search("gamma", k=3) == []


def test_fusion_prefers_chunks_ranked_well_by_both_methods() -> None:
    dense = [Hit(pdf(c, c), 0.1) for c in ("A", "B", "C")]
    sparse = [Hit(pdf(c, c), 1.0) for c in ("D", "A", "B")]
    assert [h.chunk_id for h in fuse([dense, sparse], k=3)] == ["pdf:A", "pdf:B", "pdf:D"]


def test_fusion_keeps_a_chunk_only_one_method_found() -> None:
    dense = [Hit(pdf(c, c), 0.1) for c in ("A", "B")]
    sparse = [Hit(pdf("Z", "Z"), 1.0)]
    assert "pdf:Z" in [h.chunk_id for h in fuse([dense, sparse], k=3)]


def test_keyword_and_hybrid_need_an_index() -> None:
    for method in ("keyword", "hybrid"):
        with pytest.raises(ValueError, match="keyword_index"):
            search(None, "q", method=method)  # type: ignore[arg-type]


def test_unknown_method_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown method"):
        search(None, "q", method="magic")  # type: ignore[arg-type]
