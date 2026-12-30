"""The static online demo replays recorded answers and needs nothing from a server."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from rag.config import LANGUAGES
from scripts import build_demo

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_demo_is_complete_and_has_no_server_addresses(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    labels = {"en": "CRA Article 14(2)", "de": "CRA Artikel 14 Absatz 2"}
    asked = {}
    for lang, language in LANGUAGES.items():
        queries = asked[lang] = json.loads(language.queries.read_text(encoding="utf-8"))
        record = {"text": f"24 [{labels[lang]}].", "sources": [{"citation": labels[lang], "unit_id": "cra:14.2"}]}
        cache = {f"zero_shot|{q['id']}|0": {"text": language.not_found, "sources": []} for q in queries["out_of_kb"]}
        cache |= {f"zero_shot|{q['id']}|0": record for q in queries["in_kb"]}
        name = "answer_cache.json" if lang == "en" else "answer_cache_de.json"
        (tmp_path / name).write_text(json.dumps(cache), encoding="utf-8")
    monkeypatch.setattr(build_demo, "RESULTS_DIR", tmp_path)

    out = tmp_path / "site"
    assert build_demo.build(out) == sum(len(q["in_kb"]) + len(q["out_of_kb"]) for q in asked.values())
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "data-recorded" in page
    assert '"/' not in page
    for lang, name in (("en", "answers.json"), ("de", "answers-de.json")):
        answers = json.loads((out / name).read_text(encoding="utf-8"))
        assert answers[asked[lang]["in_kb"][0]["question"]]["cited"] == ["cra:14.2"]
        assert answers[asked[lang]["out_of_kb"][0]["question"]]["refused"]
    for name in (
        "web/app.js", "web/app.css", "web/fonts/libre-bodoni.woff2", "web/words.js", "library.json", "library-de.json",
    ):
        assert (out / name).exists()
