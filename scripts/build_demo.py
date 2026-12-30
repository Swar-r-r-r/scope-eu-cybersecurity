"""Build the static online demo: the same page, replaying recorded answers. Usage: python -m scripts.build_demo OUT_DIR

It needs no server, no API key and no model. Every answer in it is one the system gave in the evaluation.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

from rag.chunking import split_html_sections, split_pdf_clauses
from rag.config import HTML_PATH, PDF_PATH, QUERIES_PATH, RESULTS_DIR, ROOT
from rag.loaders import load_pdf
from rag.present import build_library, present
from rag.search import Hit, chunk_id

if TYPE_CHECKING:
    from langchain_core.documents import Document

PROMPT = "zero_shot"  # the prompt the app uses
CACHE = RESULTS_DIR / "answer_cache.json"


def recorded_answers(queries: dict, cache: dict, chunks: dict[str, Document]) -> dict[str, dict]:
    """Question -> page data, from the first recorded run of the production prompt."""
    answers = {}
    for item in queries["in_kb"] + queries["out_of_kb"]:
        record = cache[f"{PROMPT}|{item['id']}|0"]
        sources = [Hit(chunks[s["chunk_id"]]) for s in record["sources"]]
        answers[item["question"]] = present(SimpleNamespace(text=record["text"], sources=sources))
    return answers


def static_page(html: str) -> str:
    """The app's page with relative addresses, marked as the recorded version."""
    return (
        html.replace('"/web/', '"web/')
        .replace('href="/"', 'href="./"')
        .replace('<body data-view="home">', '<body data-view="home" data-recorded>')
    )


def build(out: Path) -> int:
    chunks = {chunk_id(c): c for c in split_pdf_clauses(load_pdf(PDF_PATH)) + split_html_sections(HTML_PATH)}
    queries = json.loads(QUERIES_PATH.read_text(encoding="utf-8"))
    answers = recorded_answers(queries, json.loads(CACHE.read_text(encoding="utf-8")), chunks)

    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "web", out / "web", dirs_exist_ok=True, ignore=shutil.ignore_patterns("index.html", ".*"))
    page = static_page((ROOT / "web/index.html").read_text(encoding="utf-8"))
    (out / "index.html").write_text(page, encoding="utf-8")
    for name, data in (("library", build_library(PDF_PATH, HTML_PATH)), ("answers", answers)):
        (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (out / ".nojekyll").touch()  # GitHub Pages: serve the files as they are
    return len(answers)


if __name__ == "__main__":
    target = Path(sys.argv[1])
    print(f"{build(target)} recorded answers in {target}")
