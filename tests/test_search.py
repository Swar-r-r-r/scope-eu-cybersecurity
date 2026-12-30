"""Keyword index, rank fusion and paragraph ids. None of these needs embeddings or a database."""

from __future__ import annotations

import pytest
from langchain_core.documents import Document

from rag.search import Hit, KeywordIndex, fuse, one_per_paragraph, search


def chunk(unit: str, text: str, part: int = 1, law: str = "A") -> Document:
    return Document(page_content=text, metadata={"unit_id": unit, "chunk_id": f"{unit}#{part}", "law": law})


def test_two_chunks_of_one_paragraph_count_once() -> None:
    hits = [Hit(chunk("a", "1", 2)), Hit(chunk("a", "2", 1)), Hit(chunk("b", "3"))]
    assert [h.doc.metadata["chunk_id"] for h in one_per_paragraph(hits, k=2)] == ["a#2", "b#1"]


def test_keyword_search_can_be_limited_to_one_law() -> None:
    index = KeywordIndex([chunk("a", "software update", law="A"), chunk("b", "software update", law="B")])
    assert [h.unit_id for h in index.search("update", k=5, law="B")] == ["b"]


def test_keyword_index_ranks_the_chunk_with_the_rare_term_first() -> None:
    docs = [
        chunk("a", "Manufacturers shall handle vulnerabilities"),
        chunk("b", "A firewall is an important product of class II"),
        chunk("c", "Importers shall keep the declaration"),
    ]
    hits = KeywordIndex(docs).search("is a firewall important", k=3)
    assert hits[0].unit_id == "b"


def test_keyword_index_returns_nothing_when_no_term_matches() -> None:
    assert KeywordIndex([chunk("a", "alpha beta")]).search("gamma", k=3) == []


def test_fusion_prefers_chunks_ranked_well_by_both_methods() -> None:
    dense = [Hit(chunk(c, c), 0.1) for c in ("A", "B", "C")]
    sparse = [Hit(chunk(c, c), 1.0) for c in ("D", "A", "B")]
    assert [h.unit_id for h in fuse([dense, sparse], k=3)] == ["A", "B", "D"]


def test_fusion_keeps_a_chunk_only_one_method_found() -> None:
    dense = [Hit(chunk(c, c), 0.1) for c in ("A", "B")]
    sparse = [Hit(chunk("Z", "Z"), 1.0)]
    assert "Z" in [h.unit_id for h in fuse([dense, sparse], k=3)]


def test_keyword_and_hybrid_need_an_index() -> None:
    for method in ("keyword", "hybrid"):
        with pytest.raises(ValueError, match="keyword_index"):
            search(None, "q", method=method)  # type: ignore[arg-type]


def test_unknown_method_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown method"):
        search(None, "q", method="magic")  # type: ignore[arg-type]
