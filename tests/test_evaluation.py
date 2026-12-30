"""Answer scoring, the on-disk cache and the resumable collection loop."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from rag.config import NOT_FOUND
from rag.evaluation import (
    AnswerCache,
    collect,
    extract_citations,
    facts_present,
    is_refusal,
    resolve_label,
    score_in_kb,
    score_out_of_kb,
)

if TYPE_CHECKING:
    from pathlib import Path

ITEM = {"id": "q1", "category": "scope",
        "question": "Q?", "gold": ["cra:3.2"], "facts": ["30", "60|sixty"]}
SOURCES = [
    {"citation": "CRA Article 3(2)", "unit_id": "cra:3.2"},
    {"citation": "CRA Article 5(6)", "unit_id": "cra:5.6"},
]


def test_facts_accept_alternatives_and_ignore_case() -> None:
    assert facts_present("Ratings of 30 and SIXTY minutes", ["30", "60|sixty"])
    assert not facts_present("Ratings of 30 minutes", ["30", "60|sixty"])


def test_facts_match_whole_words_only() -> None:
    assert facts_present("within 5 working days", ["5 working days"])
    assert not facts_present("within 15 working days", ["5 working days"])


def test_a_phrase_that_reverses_the_rule_makes_the_answer_wrong() -> None:
    item = {**ITEM, "wrong": ["not required"]}
    record = {"text": "30 and 60 are not required [CRA Article 3(2)]", "sources": SOURCES}
    assert not score_in_kb(item, record)["correct"]


def test_citations_are_extracted_from_square_brackets() -> None:
    text = "Yes [CRA Article 2(4)]. Also [R155 paragraph 6.7]."
    assert extract_citations(text) == ["CRA Article 2(4)", "R155 paragraph 6.7"]


KNOWN = {"CRA Article 14(2)": "cra:14.2", "CRA Article 1": "cra:1",
         "R155 paragraph 7.2": "r155:7.2",
         "R155 paragraph 7.2.2": "r155:7.2.2"}


@pytest.mark.parametrize(("label", "expected"), [
    ("CRA Article 14(2)", ["cra:14.2"]),
    ("CRA Article 14(2)(a)", ["cra:14.2"]),
    ("CRA Article 14(2), point (a)", ["cra:14.2"]),
    ("CRA Article 14(2); R155 paragraph 7.2.2", ["cra:14.2", "r155:7.2.2"]),
    ("R155 paragraph 7.2.2(c)", ["r155:7.2.2"]),
    ("CRA Article 15", []),  # not Article 1 with a 5 behind it
    ("R155 paragraph 7.2.9", []),
    ("name of manufacturer", None),
])
def test_labels_resolve_to_paragraphs(label: str, expected: list[str] | None) -> None:
    assert resolve_label(label, KNOWN) == expected


def test_refusal_must_be_the_exact_fallback_sentence() -> None:
    assert is_refusal(f"  {NOT_FOUND}\n")
    assert not is_refusal(f"{NOT_FOUND} But maybe 30.")


def test_correct_answer_needs_facts_and_a_gold_citation() -> None:
    good = score_in_kb(ITEM, {"text": "30 and 60 [CRA Article 3(2)]", "sources": SOURCES})
    assert good["correct"]
    wrong_clause = score_in_kb(ITEM, {"text": "30 and 60 [CRA Article 5(6)]", "sources": SOURCES})
    assert wrong_clause["cited_valid"]
    assert not wrong_clause["correct"]
    refused = score_in_kb(ITEM, {"text": NOT_FOUND, "sources": SOURCES})
    assert refused["refused"]
    assert not refused["correct"]


def test_invented_citation_label_is_not_valid() -> None:
    score = score_in_kb(ITEM, {"text": "30 and 60 [CRA Article 9(9)]", "sources": SOURCES})
    assert not score["cited_valid"]


def test_out_of_kb_is_correct_only_when_refused() -> None:
    assert score_out_of_kb({"text": NOT_FOUND})["correct"]
    assert not score_out_of_kb({"text": "The capital is Canberra."})["correct"]


def test_cache_survives_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "cache.json"
    AnswerCache(path).put("zero_shot|q1|0", {"text": "x"})
    assert AnswerCache(path).get("zero_shot|q1|0") == {"text": "x"}


def fake_answer(*_args: object) -> SimpleNamespace:
    return SimpleNamespace(text="ok", reasoning="", seconds=0.1, refused_by_gate=False, best_distance=0.3, sources=[])


def test_collect_stops_at_the_call_budget_and_resumes_without_repeating(tmp_path: Path) -> None:
    queries = {"in_kb": [{**ITEM, "id": f"q{i}"} for i in range(4)], "out_of_kb": []}
    cache = AnswerCache(tmp_path / "c.json")
    kwargs = {"ask_rag": fake_answer, "ask_base": None, "prompts": ["zero_shot"], "repeats": 1}
    assert collect(queries, cache, max_new_calls=3, **kwargs) == 3
    assert collect(queries, cache, max_new_calls=10, **kwargs) == 1  # only the missing one
    assert len(cache.records) == 4


def test_collect_saves_progress_and_stops_cleanly_on_an_api_error(tmp_path: Path) -> None:
    queries = {"in_kb": [{**ITEM, "id": f"q{i}"} for i in range(3)], "out_of_kb": []}
    calls = []

    def flaky(*_args: object) -> SimpleNamespace:
        calls.append(1)
        if len(calls) == 2:
            msg = "429 rate limit"
            raise RuntimeError(msg)
        return fake_answer()

    cache = AnswerCache(tmp_path / "c.json")
    used = collect(queries, cache, ask_rag=flaky, ask_base=None, prompts=["zero_shot"], repeats=1, max_new_calls=10)
    assert used == 1
    assert len(cache.records) == 1
