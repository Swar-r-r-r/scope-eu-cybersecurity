"""Run the loaders on the real files and print what came out. Usage: python -m scripts.check_loaders"""

from __future__ import annotations

from rag.config import HTML_PATH, PDF_PATH
from rag.loaders import load_html, load_pdf

NOISE = ("Home | Guides", "Contact", "©", "Related", "Subscribe")


def main() -> None:
    pages = load_pdf(PDF_PATH)
    print(f"PDF: {len(pages)} pages")
    for page in pages:
        print(f"  page {page.metadata['page_number']}: {len(page.page_content)} chars")

    for main_only in (False, True):
        doc = load_html(HTML_PATH, main_only=main_only)[0]
        text = doc.page_content
        hits = [n for n in NOISE if n in text]
        print(f"HTML main_only={main_only}: {len(text)} chars, noise found: {hits}")
        print(f"  title: {doc.metadata['title']!r}")
        print(f"  first 120 chars: {text.strip()[:120]!r}")


if __name__ == "__main__":
    main()
