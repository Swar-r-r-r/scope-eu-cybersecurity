"""The static online demo replays recorded answers and needs nothing from a server."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from scripts.build_demo import build

if TYPE_CHECKING:
    from pathlib import Path


def test_demo_is_complete_and_has_no_server_addresses(tmp_path: Path) -> None:
    assert build(tmp_path) == 26
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "data-recorded" in page
    assert '"/' not in page
    answers = json.loads((tmp_path / "answers.json").read_text(encoding="utf-8"))
    ids = {item["id"] for item in json.loads((tmp_path / "library.json").read_text(encoding="utf-8"))}
    assert all(set(a["cited"] + a["consulted"]) <= ids for a in answers.values())
    assert answers["Can I send the models to the client by email?"]["cited"] == ["pdf:EIR-2.4"]
    assert answers["What fire rating do doors need in the Munich airport project?"]["refused"]
    for name in ("web/app.js", "web/app.css", "web/fonts/bodoni-moda.woff2"):
        assert (tmp_path / name).exists()
