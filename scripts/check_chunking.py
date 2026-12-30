"""Chunk both sources, print the comparison table and save it. Usage: python -m scripts.check_chunking"""

from __future__ import annotations

import json

from rag.chunking import run_experiments, split_html_sections, split_pdf_clauses
from rag.config import CHUNK_SETTINGS, HTML_PATH, PDF_PATH, RESULTS_DIR
from rag.loaders import load_html, load_pdf


def main() -> None:
    pages = load_pdf(PDF_PATH)
    html_doc = load_html(HTML_PATH, main_only=True)[0]

    clauses = split_pdf_clauses(pages)
    print(f"PDF clauses: {len(clauses)}")
    for page_number in (1, 2, 3):
        ids = [c.metadata["clause_id"] for c in clauses if c.metadata["page_number"] == page_number]
        print(f"  page {page_number}: {ids[0]} .. {ids[-1]} ({len(ids)} chunks)")
    sections = split_html_sections(HTML_PATH)
    print(f"HTML sections: {len(sections)}")
    for section in sections:
        print(f"  {len(section.page_content):>5} chars  {section.metadata['section']!r}")

    rows = run_experiments(pages, html_doc, HTML_PATH, CHUNK_SETTINGS)
    header = f"{'source':<5} {'strategy':<10} {'size':>5} {'ovl':>4} {'chunks':>6} {'mean':>5} {'max':>5} {'whole%':>7}"
    print(f"\n{header}")
    for r in rows:
        print(
            f"{r['source']:<5} {r['strategy']:<10} {r['chunk_size'] or '-':>5} {r['overlap'] or '-':>4} "
            f"{r['chunks']:>6} {r['mean_chars']:>5} {r['max_chars']:>5} {r['intact_pct']:>7}",
        )

    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "chunking_experiments.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"\nSaved {RESULTS_DIR / 'chunking_experiments.json'}")


if __name__ == "__main__":
    main()
