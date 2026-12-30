"""Scope as a web app. Usage: python app.py, then open the printed local address."""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from functools import cache
from typing import TYPE_CHECKING, Literal

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rag.chunking import load_laws
from rag.config import LANGUAGES, ROOT
from rag.present import build_library, present

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from rag.chain import Answer

WEB_DIR = ROOT / "web"
HOST, PORT = "127.0.0.1", 7860
MAX_QUESTION_CHARS = 400

log = logging.getLogger("uvicorn.error")
_loading = threading.Lock()
Lang = Literal["en", "de"]


@cache
def _load() -> Callable[[str, str], Answer]:
    # Imported here because the embedding model takes several seconds to load.
    from rag.chain import answer, get_llm  # noqa: PLC0415
    from rag.rerank import load_reranker  # noqa: PLC0415
    from rag.vectorstore import get_embeddings, load_vectorstore  # noqa: PLC0415

    embeddings, llm, scorer = get_embeddings(), get_llm(), load_reranker()  # the models serve both languages
    stores = {lang: load_vectorstore(embeddings, lang=lang) for lang in LANGUAGES}
    stores["en"].similarity_search("warm up", k=1)
    return lambda question, lang: answer(question, stores[lang], llm=llm, scorer=scorer, lang=lang)


def get_answerer() -> Callable[[str, str], Answer]:
    """The question-answering function. Loaded once, even if two requests arrive together."""
    with _loading:
        return _load()


def _warm_up() -> None:
    try:
        get_answerer()
        log.info("Ready to answer questions")
    except Exception:
        log.exception("The models did not load; questions will fail until this is fixed")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(title="Scope", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    lang: Lang = "en"


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@cache
def _library(lang: str) -> list[dict]:
    return build_library(load_laws(LANGUAGES[lang].laws), lang)


@app.get("/api/library")
def library(lang: Lang = "en") -> list[dict]:
    return _library(lang)


@app.post("/api/ask", response_model=None)
def ask(body: Question) -> dict | JSONResponse:
    try:
        return present(get_answerer()(body.question.strip(), body.lang))
    except Exception:
        log.exception("Question failed")  # details go to the terminal, never to the page
        return JSONResponse({"error": "unavailable"}, status_code=503)


if __name__ == "__main__":
    print(f"Scope: http://{HOST}:{PORT}")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
