"""Small steps around the model call."""

from __future__ import annotations

from rag.chain import drop_stray_refusal, format_context
from rag.chunking import load_laws, split_laws
from rag.config import LANGUAGES, NOT_FOUND, NOT_FOUND_DE
from rag.search import Hit


def test_a_refusal_after_a_sourced_answer_is_dropped() -> None:
    answer = "Eine Chipkarte ist ein kritisches Produkt [CRA Anhang IV Nummer 3]."
    assert drop_stray_refusal(f"{answer} {NOT_FOUND_DE}", NOT_FOUND_DE) == answer
    assert drop_stray_refusal(NOT_FOUND, NOT_FOUND) == NOT_FOUND
    assert drop_stray_refusal(f"Maybe. {NOT_FOUND}", NOT_FOUND) == f"Maybe. {NOT_FOUND}"


def test_the_model_is_told_which_law_number_means_cars_and_that_this_is_a_note() -> None:
    for lang, word in (("en", "cars"), ("de", "Autos")):
        chunk = next(c for c in split_laws(load_laws(LANGUAGES[lang].laws)) if c.metadata["unit_id"] == "cra:2.2")
        assert word in chunk.page_content
        assert word not in chunk.metadata["full_text"]
        assert "not part of the law" in format_context([Hit(chunk)])
