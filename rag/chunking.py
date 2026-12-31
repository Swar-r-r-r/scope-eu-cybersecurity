"""From law paragraphs to searchable chunks.

data/laws.json holds one entry per numbered paragraph (built by scripts/prepare_laws.py). The search works on
small chunks, because one vector for a long paragraph blurs its separate rules. The language model and the reader
get the whole paragraph a chunk came from, so an answer never rests on half a rule.
"""

from __future__ import annotations

import json
from statistics import mean
from typing import TYPE_CHECKING

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import MAX_CHUNK_CHARS
from rag.notes import NOTES

if TYPE_CHECKING:
    from pathlib import Path


def load_laws(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def full_text(entry: dict) -> str:
    """The paragraph as written: opening words, list points, closing words."""
    points = [f"{marker} {text}" for marker, text in entry["points"]]
    return " ".join(part for part in [entry.get("lead", ""), entry["text"], *points, entry["end"]] if part)


def _by_sentence(text: str, limit: int) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=limit, chunk_overlap=0, separators=[". ", "; ", ", ", " "],
                                              keep_separator="end")
    return splitter.split_text(text)


def _pieces(entry: dict, limit: int) -> list[str]:
    """The paragraph in parts of at most `limit` characters, cut between list points where it has any."""
    whole = full_text(entry)
    if len(whole) <= limit:
        return [whole]
    if not entry["points"]:
        return _by_sentence(whole, limit)
    opening = " ".join(part for part in [entry.get("lead", ""), entry["text"]] if part)
    repeat = len(opening) <= limit // 3  # short opening words go in front of every part, long ones stand alone
    pieces, current = [] if repeat else [opening], ""
    for point in [*(f"{marker} {text}" for marker, text in entry["points"]), entry["end"]]:
        if current and len(opening) * repeat + len(current) + len(point) > limit:
            pieces.append(f"{opening} {current}" if repeat else current)
            current = ""
        current = f"{current} {point}".strip()
    pieces.append(f"{opening} {current}" if repeat else current)
    return [part for piece in pieces if piece.strip() for part in _by_sentence(piece.strip(), limit)]


def split_laws(entries: list[dict], limit: int = MAX_CHUNK_CHARS) -> list[Document]:
    """One or more chunks per paragraph. Each opens with its law and heading, which the paragraph itself omits."""
    chunks = []
    for entry in entries:
        note = NOTES.get(entry["label"], "")
        for number, piece in enumerate(_pieces(entry, limit), start=1):
            metadata = {
                "chunk_id": f"{entry['id']}#{number}",
                "unit_id": entry["id"],
                "law": entry["law"],
                "heading": entry["heading"],
                "citation": entry["label"],
                "full_text": full_text(entry),
                "note": note,
            }
            text = f"{entry['law']}. {entry['heading']}. {entry['label']}\n{piece}" + (f"\n{note}" if note else "")
            chunks.append(Document(page_content=text, metadata=metadata))
    return chunks


def recursive_split(entries: list[dict], chunk_size: int, chunk_overlap: int) -> list[Document]:
    """Size-based baseline: the same text as one stream per law, cut without regard to paragraphs."""
    streams: dict[str, list[str]] = {}
    for entry in entries:
        streams.setdefault(entry["law"], []).append(full_text(entry))
    docs = [Document(page_content="\n".join(texts), metadata={"law": law}) for law, texts in streams.items()]
    return RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap).split_documents(docs)


def _norm(text: str) -> str:
    return " ".join(text.split())


def compare_chunking(entries: list[dict], settings: list[tuple[int, int]]) -> list[dict]:
    """Chunk count, size, share of paragraphs whole in one chunk, and share of chunks that mix paragraphs."""
    wholes = [_norm(full_text(entry)) for entry in entries]
    rows = []
    for size, overlap in settings:
        chunks = recursive_split(entries, size, overlap)
        texts = [_norm(chunk.page_content) for chunk in chunks]
        rows.append({
            "strategy": "recursive", "chunk_size": size, "overlap": overlap, "chunks": len(texts),
            "mean_chars": round(mean(map(len, texts))), "max_chars": max(map(len, texts)),
            "whole_pct": round(100 * sum(any(w in t for t in texts) for w in wholes) / len(wholes), 1),
            "mixed_pct": round(100 * mean("\n" in chunk.page_content for chunk in chunks), 1),  # a line per paragraph
        })
    ours = split_laws(entries)
    alone = sum(chunk.metadata["chunk_id"].endswith("#1") and _norm(chunk.metadata["full_text"])
                in _norm(chunk.page_content) for chunk in ours)
    lengths = [len(chunk.page_content) for chunk in ours]
    rows.insert(0, {
        "strategy": "by paragraph", "chunk_size": MAX_CHUNK_CHARS, "overlap": 0, "chunks": len(ours),
        "mean_chars": round(mean(lengths)), "max_chars": max(lengths),
        "whole_pct": round(100 * alone / len(entries), 1),
        "mixed_pct": 0.0,
    })
    return rows
