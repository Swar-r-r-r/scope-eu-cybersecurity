"""Checks on the page's words and links that need no browser."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from rag.chunking import load_laws
from rag.config import EVAL_DIR, LANGUAGES, ROOT

FIND_LINKS = """
const { WORDS } = await import(process.argv[1]);
const texts = JSON.parse(process.argv[2]);
const found = texts.map((t) => t.split(WORDS[process.argv[3]].reference).filter((_, i) => i % 2));
console.log(JSON.stringify(found));
"""


def links(texts: list[str], lang: str) -> list[list[str]]:
    node = shutil.which("node")
    if not node:
        pytest.skip("needs Node.js")
    page = (ROOT / "web/words.js").as_uri()
    command = [node, "--input-type=module", "-e", FIND_LINKS, page, json.dumps(texts), lang]
    return json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)  # noqa: S603


def test_a_reference_to_another_law_is_not_turned_into_a_link_to_this_one() -> None:
    texts = ["Article 15 of Regulation (EU) 2024/1689", "Article 14(2) and Article 71", "paragraph 7.2.2.2 of this"]
    assert links(texts, "en") == [[], ["Article 14(2)", "Article 71"], ["paragraph 7.2.2.2"]]
    texts = ["Artikel 15 der Verordnung (EU) 2024/1689", "nach Artikel 14 Absatz 2 und Artikel 71"]
    assert links(texts, "de") == [[], ["Artikel 14 Absatz 2", "Artikel 71"]]


def test_corrections_belong_to_real_questions_and_paragraphs() -> None:
    reviews = json.loads((EVAL_DIR / "review.json").read_text(encoding="utf-8"))
    for lang, language in LANGUAGES.items():
        asked = {q["id"] for q in json.loads(language.queries.read_text(encoding="utf-8"))["in_kb"]}
        known = {e["id"] for e in load_laws(language.laws)}
        assert reviews[lang]
        for question, review in reviews[lang].items():
            assert question in asked
            assert review["cite"] in known
