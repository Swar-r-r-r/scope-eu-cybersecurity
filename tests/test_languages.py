"""The German version must hold the same paragraphs, questions and page wording as the English one."""

from __future__ import annotations

import json
import re

from fastapi.testclient import TestClient

import app as web
from rag.chunking import full_text, load_laws
from rag.config import LANGUAGES, NOT_FOUND_DE, ROOT
from rag.evaluation import facts_present, is_refusal, resolve_label
from rag.prompts import PROMPTS_BY_LANGUAGE

LAWS = {code: {e["id"]: e for e in load_laws(language.laws)} for code, language in LANGUAGES.items()}
QUESTIONS = {code: json.loads(language.queries.read_text(encoding="utf-8")) for code, language in LANGUAGES.items()}


def test_both_versions_hold_the_same_paragraphs_in_the_same_order() -> None:
    assert list(LAWS["en"]) == list(LAWS["de"])
    assert [e["chapter"] for e in LAWS["en"].values()] == [e["chapter"] for e in LAWS["de"].values()]


def test_critical_products_are_in_both_versions() -> None:
    assert "Smart meter gateways" in full_text(LAWS["en"]["cra:annex-iv.2"])
    assert "Smart-Meter-Gateways" in full_text(LAWS["de"]["cra:annex-iv.2"])


def test_german_questions_expect_the_same_paragraphs_and_their_facts_are_in_them() -> None:
    for english, german in zip(QUESTIONS["en"]["in_kb"], QUESTIONS["de"]["in_kb"], strict=True):
        assert (english["id"], english["gold"]) == (german["id"], german["gold"])
        entries = [LAWS["de"][uid] for uid in german["gold"]]
        source = " ".join(f"{e['label']} {e['heading']} {full_text(e)}" for e in entries)
        assert facts_present(source, german["facts"]), german["id"]


def test_german_labels_and_refusals_are_recognised() -> None:
    known = {"CRA Artikel 14 Absatz 2": "cra:14.2", "R155 Nummer 7.3": "r155:7.3"}
    assert resolve_label("CRA Artikel 14 Absatz 2 Buchstabe a und R155 Nummer 7.3", known) == ["cra:14.2", "r155:7.3"]
    assert resolve_label("UN-Regelung Nr. 155, Nummer 7.3", known) == ["r155:7.3"]
    assert resolve_label("Cyberresilienz-Verordnung, Artikel 14 Absatz 2", known) == ["cra:14.2"]
    assert resolve_label("UN-Regelung Nr. 155, Nummer 9.9", known) == []
    assert is_refusal(NOT_FOUND_DE)
    assert NOT_FOUND_DE in PROMPTS_BY_LANGUAGE["de"]["zero_shot"].messages[0].prompt.template


def test_the_page_offers_only_questions_from_the_evaluation() -> None:
    words = (ROOT / "web/words.js").read_text(encoding="utf-8")
    asked = {q["question"] for data in QUESTIONS.values() for q in data["in_kb"]}
    offered = {q for q in re.findall(r'"([^"]+\?)"', words) if len(q.split()) > 5}
    assert offered
    assert offered <= asked


def test_library_is_served_in_german() -> None:
    first = TestClient(web.app).get("/api/library?lang=de").json()[0]
    assert first["law"] == "Cyberresilienz-Verordnung"
