"""Chunking: structure-aware splitters plus the size/overlap experiments.

PDF  -> one chunk per EIR clause (clause ID, section and page in the metadata).
HTML -> one chunk per <h2> section of the <main> element.
The size-based RecursiveCharacterTextSplitter runs are the baseline these are compared against.
"""

from __future__ import annotations

import re
from statistics import mean
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

if TYPE_CHECKING:
    from pathlib import Path

PAGE_HEADER_RE = re.compile(r"\A[^\n]*\|[^\n]*\nPage \d+\n")  # running header: "<doc> | <note>\nPage N"
SECTION_RE = re.compile(r"\d+\. [A-Z][^\n]*")  # "6. Quality Checks"
# A clause starts with its ID and a capitalised title ending in a period ("EIR-3.5 Asset data. ...").
# A wrapped line such as "EIR-3.5 is due within 60 days" is a reference, not a new clause.
CLAUSE_RE = re.compile(r"(EIR-\d+\.\d+) [A-Z][^.\n]*\.")
FRONT_MATTER = "front-matter"


def _clause_key(clause_id: str) -> tuple[int, ...]:
    return tuple(int(part) for part in clause_id.removeprefix("EIR-").split("."))


def _make_chunk(buffer: list[str], clause_id: str | None, section: str, page: Document) -> list[Document]:
    text = " ".join(buffer).strip()
    if not text:
        return []
    label = clause_id or FRONT_MATTER
    metadata = {
        "source_type": "pdf",
        "file": page.metadata["file"],
        "page_number": page.metadata["page_number"],
        "clause_id": label,
        "section": section,
        "citation": f"{label}, p. {page.metadata['page_number']}",
    }
    return [Document(page_content=text, metadata=metadata)]


def split_pdf_clauses(pages: list[Document]) -> list[Document]:
    """Split PDF pages into one Document per clause.

    Raises ValueError if text appears outside a clause (for example a clause that
    continues on the next page) or if clause IDs are not strictly increasing.
    """
    chunks: list[Document] = []
    section = ""
    last_key: tuple[int, ...] = ()
    for page in pages:
        clause_id: str | None = None
        buffer: list[str] = []
        body = PAGE_HEADER_RE.sub("", page.page_content, count=1)
        for raw in body.splitlines():
            line = raw.strip()
            if not line:
                continue
            if SECTION_RE.fullmatch(line):
                chunks += _make_chunk(buffer, clause_id, section, page)
                buffer, clause_id, section = [], None, line
                continue
            match = CLAUSE_RE.match(line)
            if match:
                key = _clause_key(match.group(1))
                if key <= last_key:
                    msg = f"Clause {match.group(1)} out of order on page {page.metadata['page_number']}"
                    raise ValueError(msg)
                last_key = key
                chunks += _make_chunk(buffer, clause_id, section, page)
                buffer, clause_id = [line], match.group(1)
                continue
            if clause_id is None and section:
                msg = f"Text outside a clause on page {page.metadata['page_number']} under {section!r}: {line!r}"
                raise ValueError(msg)
            buffer.append(line)
        chunks += _make_chunk(buffer, clause_id, section, page)
    return chunks


def split_html_sections(path: Path) -> list[Document]:
    """Split an HTML file into one Document per <h2> section of its <main> element."""
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "lxml")
    if soup.main is None:
        msg = f"{path.name} has no <main> element"
        raise ValueError(msg)
    title = soup.title.get_text(strip=True) if soup.title else ""
    chunks = []
    for heading in soup.main.find_all("h2"):
        section = heading.get_text(strip=True)
        blocks: list[str] = []
        for element in heading.find_all_next(["h2", "p", "li"]):
            if element.name == "h2" or not any(parent is soup.main for parent in element.parents):
                break
            blocks.append(_norm(element.get_text()))
        metadata = {
            "source_type": "html",
            "file": path.name,
            "title": title,
            "section": section,
            "citation": f"Guide, section '{section}'",
        }
        chunks.append(Document(page_content="\n".join([section, *blocks]), metadata=metadata))
    return chunks


def recursive_split(docs: list[Document], chunk_size: int, chunk_overlap: int) -> list[Document]:
    """Size-based baseline: LangChain's RecursiveCharacterTextSplitter."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return splitter.split_documents(docs)


def _norm(text: str) -> str:
    return " ".join(text.split())


def html_reference_sections(text: str, headings: list[str]) -> list[str]:
    """Cut loader text at the known heading lines; each body is the 'ground truth' of one section."""
    wanted = set(headings)
    bodies: list[list[str]] = []
    for line in text.splitlines():
        if line.strip() in wanted:
            bodies.append([])
        elif bodies:
            bodies[-1].append(line)
    return [_norm(" ".join(body)) for body in bodies]


def measure(chunks: list[Document], references: list[str]) -> dict:
    """Chunk count, size, and the share of reference units (clauses/sections) kept whole in one chunk."""
    lengths = [len(c.page_content) for c in chunks]
    haystack = [_norm(c.page_content) for c in chunks]
    intact = sum(any(ref in h for h in haystack) for ref in references)
    return {
        "chunks": len(chunks),
        "mean_chars": round(mean(lengths)),
        "max_chars": max(lengths),
        "intact_pct": round(100 * intact / len(references), 1),
    }


def run_experiments(
    pdf_pages: list[Document],
    html_doc: Document,
    html_path: Path,
    settings: list[tuple[int, int]],
) -> list[dict]:
    """Compare structural chunking with size-based chunking at each (size, overlap) setting."""
    clauses = split_pdf_clauses(pdf_pages)
    pdf_refs = [_norm(c.page_content) for c in clauses if c.metadata["clause_id"] != FRONT_MATTER]
    sections = split_html_sections(html_path)
    html_refs = html_reference_sections(html_doc.page_content, [s.metadata["section"] for s in sections])

    rows: list[dict] = []
    for source, structural, refs, docs in (
        ("pdf", clauses, pdf_refs, pdf_pages),
        ("html", sections, html_refs, [html_doc]),
    ):
        # The structural chunks are the reference units, so they are intact by construction.
        stats = measure(structural, refs) | {"intact_pct": 100.0}
        rows.append({"source": source, "strategy": "structure", "chunk_size": None, "overlap": None, **stats})
        for size, overlap in settings:
            stats = measure(recursive_split(docs, size, overlap), refs)
            rows.append({"source": source, "strategy": "recursive", "chunk_size": size, "overlap": overlap, **stats})
    return rows
