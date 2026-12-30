"""Turn documents and answers into the plain data the web page shows.

The page never sees distances, prompts or method names. It gets the clause library once,
then for each question the answer text, which clauses it cites and which others were read.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from rag.chunking import FRONT_MATTER, split_html_sections, split_pdf_clauses
from rag.evaluation import starts_with_refusal
from rag.loaders import load_pdf
from rag.search import chunk_id

if TYPE_CHECKING:
    from pathlib import Path

    from langchain_core.documents import Document

    from rag.chain import Answer

GUIDE = "Guide"
CLAUSE_TEXT_RE = re.compile(r"EIR-(?P<number>\d+\.\d+) (?P<title>[^.]*)\. (?P<body>.*)", re.DOTALL)
NEW_RE = re.compile(r"\s*\((new in [^)]*)\)", re.IGNORECASE)
# One or more bracketed labels, with any punctuation that follows, so it can be moved in front of the citation.
CITATIONS_RE = re.compile(r"\s*(?P<labels>\[[^\[\]]+\](?:\s*\[[^\[\]]+\])*)(?P<punctuation>[.,;:]?)")
MIN_CLAIM_WORDS = 3  # a shorter remainder after the last citation is not a claim of its own


def _clause(chunk: Document) -> dict:
    meta = chunk.metadata
    match = CLAUSE_TEXT_RE.match(chunk.page_content)
    if meta["clause_id"] == FRONT_MATTER or match is None:
        number, title, body, note = "", "Cover page", chunk.page_content, ""
    else:
        number, title, body = match["number"], match["title"], match["body"]
        new = NEW_RE.search(title)
        note = new[1].capitalize().replace("revision", "Revision") if new else ""
        title = NEW_RE.sub("", title)
    return {
        "id": chunk_id(chunk),
        "number": number,
        "title": title,
        "section": re.sub(r"^\d+\.\s*", "", meta["section"]),
        "body": [body],
        "note": note,
        "where": f"Page {meta['page_number']}",
    }


def _guide_section(chunk: Document) -> dict:
    heading, *blocks = chunk.page_content.split("\n")
    return {
        "id": chunk_id(chunk),
        "number": "",
        "title": heading,
        "section": GUIDE,
        "body": blocks,
        "note": "",
        "where": GUIDE,
    }


def build_library(pdf_path: Path, html_path: Path) -> list[dict]:
    """Every clause and guide section in reading order: the same chunks, and ids, the vector store holds."""
    clauses = [_clause(chunk) for chunk in split_pdf_clauses(load_pdf(pdf_path))]
    return clauses + [_guide_section(chunk) for chunk in split_html_sections(html_path)]


def _resolve(label: str, sources: list[Document]) -> list[str]:
    """Chunk ids named inside one pair of brackets, or [] if any clause in it was not among the sources."""
    label = label.replace("\u2018", "'").replace("\u2019", "'")
    by_clause = {doc.metadata.get("clause_id"): chunk_id(doc) for doc in sources}
    clauses = re.findall(r"EIR-\d+\.\d+|" + FRONT_MATTER, label)
    if clauses:
        return [by_clause[c] for c in clauses] if all(c in by_clause for c in clauses) else []
    return [chunk_id(d) for d in sources if d.metadata["source_type"] == "html" and d.metadata["section"] in label]


def present(result: Answer) -> dict:
    """The answer as text and citation parts, plus the ids of cited and merely consulted sources.

    `complete` is False when the answer ends in a statement that no citation follows.
    """
    if starts_with_refusal(result.text):
        return {"refused": True, "parts": [], "cited": [], "consulted": [], "complete": True}

    sources = [hit.doc for hit in result.sources]
    parts: list[dict] = []
    cited: list[str] = []

    def add_text(text: str) -> None:
        if not text:
            return
        if parts and "text" in parts[-1]:
            parts[-1]["text"] += text
        else:
            parts.append({"text": text})

    text = result.text.replace("**", "").replace("`", "")
    position = 0
    for match in CITATIONS_RE.finditer(text):
        labels = re.findall(r"\[([^\[\]]+)\]", match["labels"])
        resolved = [_resolve(label, sources) for label in labels]
        if not any(resolved):
            continue  # not one of our sources: leave the brackets as the model wrote them
        unknown = "".join(f" [{label}]" for label, ids in zip(labels, resolved, strict=True) if not ids)
        add_text(text[position : match.start()] + unknown + match["punctuation"])
        for source in dict.fromkeys(source for ids in resolved for source in ids):
            parts.append({"cite": source})
            if source not in cited:
                cited.append(source)
        position = match.end()
    add_text(text[position:])

    tail = parts[-1].get("text", "") if parts else ""
    consulted = [hit.chunk_id for hit in result.sources if hit.chunk_id not in cited]
    return {
        "refused": False,
        "parts": parts,
        "cited": cited,
        "consulted": consulted,
        "complete": bool(cited) and len(tail.split()) < MIN_CLAIM_WORDS,
    }
