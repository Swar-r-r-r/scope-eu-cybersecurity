"""Prompt templates: every strategy renders, and the rules each one claims are really in it."""

from __future__ import annotations

import pytest

from rag.config import NOT_FOUND
from rag.prompts import EXAMPLES, FINAL_MARKER, PROMPTS, split_final


def system_text(name: str) -> str:
    return PROMPTS[name].format_messages(context="CTX", question="QST")[0].content


@pytest.mark.parametrize("name", list(PROMPTS))
def test_every_prompt_renders_with_context_and_question(name: str) -> None:
    messages = PROMPTS[name].format_messages(context="CTX", question="QST")
    assert "CTX" in messages[-1].content
    assert "QST" in messages[-1].content
    assert NOT_FOUND in system_text(name)


def test_the_first_prompt_has_no_scope_or_yes_no_rule() -> None:
    assert "another project" not in system_text("zero_shot_basic")
    for name in ("zero_shot", "few_shot", "cot", "tot"):
        assert "another project" in system_text(name)
        assert "can I" in system_text(name)


def test_few_shot_adds_one_exchange_per_example() -> None:
    plain = len(PROMPTS["zero_shot"].format_messages(context="c", question="q"))
    shots = len(PROMPTS["few_shot"].format_messages(context="c", question="q"))
    assert shots - plain == 2 * len(EXAMPLES)


def test_examples_do_not_use_clauses_from_the_real_documents() -> None:
    assert all("EIR-7." in context for context, _question, _reply in EXAMPLES)


def test_split_final_separates_reasoning_from_the_answer() -> None:
    final, reasoning = split_final(f"Reasoning: step one\n{FINAL_MARKER} Yes [EIR-2.4, p. 1].")
    assert final == "Yes [EIR-2.4, p. 1]."
    assert reasoning == "step one"


def test_split_final_leaves_a_plain_reply_alone() -> None:
    assert split_final("  Just an answer.  ") == ("Just an answer.", "")
