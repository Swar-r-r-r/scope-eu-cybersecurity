"""Turn documents and answers into the plain data the web page shows.

The page never sees distances, prompts or method names. It gets the library of paragraphs once,
then for each question the answer text, which paragraphs it cites and which others were read.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from rag.evaluation import resolve_label, starts_with_refusal
from rag.notes import NOTES

if TYPE_CHECKING:
    from rag.chain import Answer

CORRECTED = {"en": "Includes the official correction of 2025", "de": "Enthält die amtliche Berichtigung von 2025"}
TITLES = {"Scope": "Scope of this law"}  # the bare heading looks like the name of the site
SHORT_NAMES = ("CRA ", "R155 ", "R156 ")
# One or more bracketed labels, with any punctuation that follows, so it can be moved in front of the citation.
CITATIONS_RE = re.compile(r"\s*(?P<labels>\[[^\[\]]+\](?:\s*\[[^\[\]]+\])*)(?P<punctuation>[.,;:]?)")
MIN_CLAIM_WORDS = 3  # a shorter remainder after the last citation is not a claim of its own


def build_library(entries: list[dict], lang: str = "en") -> list[dict]:
    """Every paragraph in reading order, with the ids that citations use."""
    library = []
    for e in entries:
        place = e["label"]
        for name in SHORT_NAMES:
            place = place.removeprefix(name)
        opening = " ".join(part for part in [e.get("lead", ""), e["text"]] if part)
        library.append({
            "id": e["id"],
            "label": e["label"],
            "place": place[0].upper() + place[1:],
            "title": TITLES.get(e["heading"], e["heading"]),
            "law": e["law"],
            "section": e["chapter"],
            "body": [part for part in [opening, *(f"{m} {t}" for m, t in e["points"]), e["end"]] if part],
            "note": NOTES.get(e["label"], CORRECTED[lang] if e.get("corrected") else ""),
        })
    return library


def present(result: Answer) -> dict:
    """The answer as text and citation parts, plus the ids of cited and merely consulted sources.

    `complete` is False when the answer ends in a statement that no citation follows.
    """
    if starts_with_refusal(result.text):
        return {"refused": True, "parts": [], "cited": [], "consulted": [], "complete": True}

    known = {hit.doc.metadata["citation"]: hit.unit_id for hit in result.sources}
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
        resolved = [resolve_label(label, known) or [] for label in labels]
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
    consulted = [hit.unit_id for hit in result.sources if hit.unit_id not in cited]
    return {
        "refused": False,
        "parts": parts,
        "cited": cited,
        "consulted": consulted,
        "complete": bool(cited) and len(tail.split()) < MIN_CLAIM_WORDS,
    }
