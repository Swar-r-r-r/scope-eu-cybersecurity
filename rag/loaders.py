"""Document loaders: one function per source type, each returning LangChain Documents.

Every Document carries `source_type` and `file` in its metadata so that answers can
be cited later. PDF pages also get a 1-based `page_number`.

The loaders call `pypdf` and `beautifulsoup4` directly. They replace the loaders from
`langchain_community`, which is no longer actively maintained; the output is identical.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, SoupStrainer
from langchain_core.documents import Document
from pypdf import PdfReader

if TYPE_CHECKING:
    from pathlib import Path


def load_pdf(path: Path) -> list[Document]:
    """Load a PDF as one Document per page."""
    reader = PdfReader(str(path))
    return [
        Document(
            page_content=page.extract_text().strip(),
            metadata={"source": str(path), "source_type": "pdf", "file": path.name, "page_number": number},
        )
        for number, page in enumerate(reader.pages, start=1)
    ]


def load_html(path: Path, *, main_only: bool = True) -> list[Document]:
    """Load an HTML file as a single Document.

    With `main_only`, only the <main> element is parsed, which drops the navigation,
    sidebar and footer. The <title> sits outside <main>, so it is read from a separate
    full parse.
    """
    markup = path.read_text(encoding="utf-8")
    title_tag = BeautifulSoup(markup, "lxml").title
    title = str(title_tag.string) if title_tag and title_tag.string else ""

    strainer = SoupStrainer("main") if main_only else None
    soup = BeautifulSoup(markup, "lxml", parse_only=strainer)
    metadata = {"source": str(path), "source_type": "html", "file": path.name, "title": title}
    return [Document(page_content=soup.get_text(separator="\n"), metadata=metadata)]
