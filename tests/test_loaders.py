"""The loaders on the real files in data/."""

from __future__ import annotations

from rag.config import HTML_PATH, PDF_PATH
from rag.loaders import load_html, load_pdf


def test_pdf_has_one_document_per_page_with_one_based_numbers() -> None:
    pages = load_pdf(PDF_PATH)
    assert [p.metadata["page_number"] for p in pages] == [1, 2, 3]
    assert all(p.metadata["source_type"] == "pdf" and p.page_content for p in pages)


def test_html_main_only_drops_navigation_and_footer() -> None:
    full = load_html(HTML_PATH, main_only=False)[0].page_content
    main = load_html(HTML_PATH, main_only=True)[0].page_content
    assert len(main) < len(full)
    assert "Subscribe" in full
    assert "Subscribe" not in main


def test_html_title_is_read_even_though_it_sits_outside_main() -> None:
    doc = load_html(HTML_PATH)[0]
    assert doc.metadata["title"]
    assert doc.metadata["source_type"] == "html"
