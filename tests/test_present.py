"""What the web page receives: the library of paragraphs, and answers split into text and citations."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from rag.chunking import load_laws
from rag.config import LAWS_PATH, NOT_FOUND
from rag.present import build_library, present
from rag.search import Hit

REFUSED = {"refused": True, "parts": [], "cited": [], "consulted": [], "complete": True}
A, B, C = "CRA Article 14(2)", "CRA Article 71(2)", "R155 paragraph 6.7"
IDS = {A: "cra:14.2", B: "cra:71.2", C: "r155:6.7"}


def result(text: str) -> SimpleNamespace:
    docs = [Document(page_content="", metadata={"unit_id": uid, "citation": label}) for label, uid in IDS.items()]
    return SimpleNamespace(text=text, sources=[Hit(d) for d in docs])


def test_library_has_every_paragraph_with_its_place_and_words() -> None:
    entries = load_laws(LAWS_PATH)
    library = build_library(entries)
    assert [item["id"] for item in library] == [e["id"] for e in entries]
    item = next(i for i in library if i["id"] == "cra:14.2")
    assert (item["label"], item["place"]) == ("CRA Article 14(2)", "Article 14(2)")
    assert item["section"] == "Duties of manufacturers"
    assert item["body"][1].startswith("(a) an early warning")


def test_citation_becomes_a_part_and_the_full_stop_moves_in_front_of_it() -> None:
    data = present(result(f"Within 24 hours [{A}]."))
    assert data["parts"] == [{"text": "Within 24 hours."}, {"cite": "cra:14.2"}]
    assert data["cited"] == ["cra:14.2"]
    assert data["consulted"] == ["cra:71.2", "r155:6.7"]


def test_a_cited_point_leads_to_its_paragraph() -> None:
    assert present(result(f"Within 24 hours [{A}(a)]."))["cited"] == ["cra:14.2"]


def test_adjacent_and_repeated_citations() -> None:
    data = present(result(f"One [{A}][{B}]. Two [{A}]."))
    assert data["cited"] == ["cra:14.2", "cra:71.2"]
    assert "".join(p.get("text", "|") for p in data["parts"]) == "One.|| Two.|"


def test_a_label_that_was_not_retrieved_is_left_as_text() -> None:
    data = present(result("Yes [CRA Article 99(9)]."))
    assert data["parts"] == [{"text": "Yes [CRA Article 99(9)]."}]
    assert data["cited"] == []


@pytest.mark.parametrize("text", [
    NOT_FOUND,
    f'"{NOT_FOUND}"',
    NOT_FOUND.rstrip("."),
    NOT_FOUND.replace("'", "\u2019"),
    f"{NOT_FOUND} However, 256 bits are common.",
    f"{NOT_FOUND} [{A}]",
])
def test_a_refusal_carries_no_sources_and_no_additions(text: str) -> None:
    assert present(result(text)) == REFUSED


def test_an_unknown_label_does_not_take_a_valid_one_down_with_it() -> None:
    data = present(result(f"Yes [{A}][CRA Article 99(9)]."))
    assert data["cited"] == ["cra:14.2"]
    assert "[CRA Article 99(9)]" in data["parts"][0]["text"]


def test_an_uncited_last_statement_is_flagged() -> None:
    assert present(result(f"Within 24 hours [{A}]."))["complete"]
    assert not present(result(f"Within 24 hours [{A}]. Offenders are always caught."))["complete"]
    assert not present(result("Within 24 hours."))["complete"]
