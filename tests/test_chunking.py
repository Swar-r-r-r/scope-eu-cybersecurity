"""Structure-aware chunking: one chunk per clause (PDF) and per h2 section (HTML)."""

from __future__ import annotations

import pytest
from langchain_core.documents import Document

from rag.chunking import CLAUSE_RE, split_html_sections, split_pdf_clauses
from rag.config import HTML_PATH, PDF_PATH
from rag.loaders import load_pdf


def page(text: str, number: int = 1) -> Document:
    return Document(page_content=text, metadata={"file": "x.pdf", "page_number": number, "source_type": "pdf"})


def test_real_pdf_gives_one_chunk_per_clause_plus_front_matter() -> None:
    chunks = split_pdf_clauses(load_pdf(PDF_PATH))
    ids = [c.metadata["clause_id"] for c in chunks]
    assert len(ids) == len(set(ids)) == 35
    assert ids.count("front-matter") == 1
    assert {"EIR-1.1", "EIR-2.4", "EIR-6.7"} <= set(ids)


def test_every_chunk_carries_a_citation() -> None:
    chunks = split_pdf_clauses(load_pdf(PDF_PATH)) + split_html_sections(HTML_PATH)
    assert len(chunks) == 43
    for chunk in chunks:
        assert chunk.metadata["source_type"] in {"pdf", "html"}
        assert chunk.page_content.strip()
    for chunk in chunks[:-8]:
        assert chunk.metadata["citation"].startswith(chunk.metadata["clause_id"])


def test_real_html_gives_eight_sections() -> None:
    chunks = split_html_sections(HTML_PATH)
    assert len(chunks) == 8
    assert all(c.metadata["section"] for c in chunks)
    assert not any("Subscribe" in c.page_content for c in chunks)


def test_clause_pattern_ignores_a_reference_in_running_text() -> None:
    assert CLAUSE_RE.match("EIR-3.5 Asset data for handover. Every item shall...")
    assert CLAUSE_RE.match("EIR-3.5 is due within 60 days") is None


def test_clauses_out_of_order_are_rejected() -> None:
    text = "1. Scope\nEIR-1.2 Second thing. Body.\nEIR-1.1 First thing. Body."
    with pytest.raises(ValueError, match="out of order"):
        split_pdf_clauses([page(text)])


def test_text_outside_a_clause_is_rejected() -> None:
    with pytest.raises(ValueError, match="outside a clause"):
        split_pdf_clauses([page("1. Scope\nstray words before any clause")])
