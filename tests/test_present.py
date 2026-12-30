"""What the web page receives: the clause library, and answers split into text and citations."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from rag.chunking import split_html_sections, split_pdf_clauses
from rag.config import HTML_PATH, NOT_FOUND, PDF_PATH
from rag.loaders import load_pdf
from rag.present import build_library, present
from rag.search import Hit, chunk_id

REFUSED = {"refused": True, "parts": [], "cited": [], "consulted": [], "complete": True}


def result(text: str) -> SimpleNamespace:
    docs = [
        Document(page_content="", metadata={"source_type": "pdf", "clause_id": c, "citation": f"{c}, p. 1"})
        for c in ("EIR-2.4", "EIR-5.6", "EIR-6.7")
    ]
    return SimpleNamespace(text=text, sources=[Hit(d) for d in docs])


def test_library_ids_match_the_ids_in_the_vector_store() -> None:
    chunks = split_pdf_clauses(load_pdf(PDF_PATH)) + split_html_sections(HTML_PATH)
    assert [item["id"] for item in build_library(PDF_PATH, HTML_PATH)] == [chunk_id(c) for c in chunks]


def test_clause_is_split_into_number_title_and_body() -> None:
    item = next(i for i in build_library(PDF_PATH, HTML_PATH) if i["id"] == "pdf:EIR-3.6")
    assert (item["number"], item["title"], item["note"]) == ("3.6", "Embodied carbon", "New in Revision 3")
    assert item["section"] == "Information Content"
    assert item["body"][0].startswith("From the technical design stage")


def test_every_library_item_has_a_title_and_text() -> None:
    assert all(item["title"] and all(item["body"]) for item in build_library(PDF_PATH, HTML_PATH))


def test_citation_becomes_a_part_and_the_full_stop_moves_in_front_of_it() -> None:
    data = present(result("No, email is not accepted [EIR-2.4, p. 1]."))
    assert data["parts"] == [{"text": "No, email is not accepted."}, {"cite": "pdf:EIR-2.4"}]
    assert data["cited"] == ["pdf:EIR-2.4"]
    assert data["consulted"] == ["pdf:EIR-5.6", "pdf:EIR-6.7"]


def test_adjacent_and_repeated_citations() -> None:
    data = present(result("One [EIR-2.4, p. 1][EIR-5.6, p. 1]. Two [EIR-2.4, p. 1]."))
    assert data["cited"] == ["pdf:EIR-2.4", "pdf:EIR-5.6"]
    assert "".join(p.get("text", "|") for p in data["parts"]) == "One.|| Two.|"


def test_a_label_that_was_not_retrieved_is_left_as_text() -> None:
    data = present(result("Yes [EIR-9.9, p. 1]."))
    assert data["parts"] == [{"text": "Yes [EIR-9.9, p. 1]."}]
    assert data["cited"] == []


def test_refusal_carries_no_sources() -> None:
    assert present(result(NOT_FOUND)) == REFUSED


@pytest.mark.parametrize(
    "text",
    [
        f'"{NOT_FOUND}"',
        NOT_FOUND.rstrip("."),
        NOT_FOUND.replace("'", "\u2019"),
        f"{NOT_FOUND} However, doors usually need 30 minutes.",
        f"{NOT_FOUND} [EIR-2.4, p. 1]",
    ],
)
def test_a_near_refusal_is_a_refusal_and_its_additions_are_dropped(text: str) -> None:
    assert present(result(text)) == REFUSED


@pytest.mark.parametrize("label", ["EIR-2.4, p. 1; EIR-5.6, p. 1", "EIR-2.4, p. 1, EIR-5.6, p. 1", "EIR-2.4; EIR-5.6"])
def test_two_clauses_in_one_bracket_are_both_cited(label: str) -> None:
    assert present(result(f"Yes [{label}]."))["cited"] == ["pdf:EIR-2.4", "pdf:EIR-5.6"]


def test_an_unknown_label_does_not_take_a_valid_one_down_with_it() -> None:
    data = present(result("Yes [EIR-2.4, p. 1][EIR-9.9, p. 4]."))
    assert data["cited"] == ["pdf:EIR-2.4"]
    assert "[EIR-9.9, p. 4]" in data["parts"][0]["text"]


def test_an_uncited_last_statement_is_flagged() -> None:
    assert present(result("Email is not accepted [EIR-2.4, p. 1]."))["complete"]
    assert not present(result("Email is not accepted [EIR-2.4, p. 1]. Contractors are fined 500 euro."))["complete"]
    assert not present(result("Email is not accepted."))["complete"]


def test_the_space_after_a_citation_survives() -> None:
    parts = present(result("One [EIR-2.4, p. 1]. Two [EIR-5.6, p. 1]."))["parts"]
    assert parts[2] == {"text": " Two."}


def test_guide_lists_keep_each_label_in_front_of_its_text() -> None:
    item = next(i for i in build_library(PDF_PATH, HTML_PATH) if i["title"] == "What an EIR usually contains")
    assert item["body"][1].startswith("Information content: which properties")
