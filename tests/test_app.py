"""The web app, with the models replaced by a stand-in."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app as web
from rag.chunking import load_laws
from rag.config import LAWS_PATH, NOT_FOUND


@pytest.fixture
def client() -> TestClient:
    return TestClient(web.app)  # not used as a context manager, so the model warm-up never runs


def test_page_and_its_files_are_served(client: TestClient) -> None:
    assert "<title>Scope</title>" in client.get("/").text
    for name in ("app.css", "app.js", "fonts/libre-bodoni.woff2", "fonts/hanken-grotesk.woff2"):
        assert client.get(f"/web/{name}").status_code == 200


def test_library_lists_every_paragraph(client: TestClient) -> None:
    assert len(client.get("/api/library").json()) == len(load_laws(LAWS_PATH))


def test_ask_returns_only_what_the_page_needs(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web, "get_answerer", lambda: lambda _q, _lang: SimpleNamespace(text=NOT_FOUND, sources=[]))
    response = client.post("/api/ask", json={"question": "Munich?"})
    assert response.json() == {"refused": True, "parts": [], "cited": [], "consulted": [], "complete": True}


def test_failure_details_never_reach_the_page(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> None:
        msg = "401 bad key sk-secret"
        raise RuntimeError(msg)

    monkeypatch.setattr(web, "get_answerer", broken)
    response = client.post("/api/ask", json={"question": "Anything"})
    assert response.status_code == 503
    assert "secret" not in response.text


@pytest.mark.parametrize("question", ["", "x" * 401])
def test_empty_and_oversized_questions_are_rejected(client: TestClient, question: str) -> None:
    assert client.post("/api/ask", json={"question": question}).status_code == 422
