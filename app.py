"""The EIR assistant as a web app. Usage: python app.py, then open the printed local address."""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager
from functools import cache
from typing import TYPE_CHECKING

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rag.config import HTML_PATH, PDF_PATH, ROOT
from rag.present import build_library, present

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from rag.chain import Answer

WEB_DIR = ROOT / "web"
HOST, PORT = "127.0.0.1", 7860
MAX_QUESTION_CHARS = 400

log = logging.getLogger("uvicorn.error")
_loading = threading.Lock()


@cache
def _load() -> Callable[[str], Answer]:
    # Imported here because the embedding model takes several seconds to load.
    from rag.chain import answer, get_llm  # noqa: PLC0415
    from rag.vectorstore import load_vectorstore  # noqa: PLC0415

    store, llm = load_vectorstore(), get_llm()
    store.similarity_search("warm up", k=1)
    return lambda question: answer(question, store, llm=llm)


def get_answerer() -> Callable[[str], Answer]:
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


app = FastAPI(title="EIR assistant", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/web", StaticFiles(directory=WEB_DIR), name="web")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@cache
def _library() -> list[dict]:
    return build_library(PDF_PATH, HTML_PATH)


@app.get("/api/library")
def library() -> list[dict]:
    return _library()


@app.post("/api/ask", response_model=None)
def ask(body: Question) -> dict | JSONResponse:
    try:
        return present(get_answerer()(body.question.strip()))
    except Exception:
        log.exception("Question failed")  # details go to the terminal, never to the page
        return JSONResponse({"error": "unavailable"}, status_code=503)


if __name__ == "__main__":
    print(f"EIR assistant: http://{HOST}:{PORT}")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
