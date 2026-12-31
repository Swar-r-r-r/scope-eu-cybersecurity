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

from rag.chunking import load_laws, split_laws
from rag.config import EVAL_DIR, LANGUAGES, RESULTS_DIR, ROOT
from rag.present import build_library, present
from rag.search import Hit

if TYPE_CHECKING:
    from langchain_core.documents import Document

PROMPT = "zero_shot"  # the prompt the app uses


def recorded_answers(
    queries: dict, cache: dict, chunks: dict[str, Document], reviews: dict,
) -> dict[str, dict]:
    """Question -> page data, from the first recorded run of the production prompt, with any correction beside it."""
    answers = {}
    for item in queries["in_kb"] + queries["out_of_kb"]:
        record = cache[f"{PROMPT}|{item['id']}|0"]
        sources = [Hit(chunks[s["unit_id"]]) for s in record["sources"]]
        answers[item["question"]] = present(SimpleNamespace(text=record["text"], sources=sources))
        if item["id"] in reviews:
            answers[item["question"]]["review"] = reviews[item["id"]]
    return answers


def static_page(html: str) -> str:
    """The app's page with relative addresses, marked as the recorded version."""
    return (
        html.replace('"/web/', '"web/')
        .replace('href="/"', 'href="./"')
        .replace('<body data-view="home">', '<body data-view="home" data-recorded>')
    )


def build(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "web", out / "web", dirs_exist_ok=True, ignore=shutil.ignore_patterns("index.html", ".*"))
    page = static_page((ROOT / "web/index.html").read_text(encoding="utf-8"))
    (out / "index.html").write_text(page, encoding="utf-8")
    total = 0
    reviews = json.loads((EVAL_DIR / "review.json").read_text(encoding="utf-8"))
    for lang, language in LANGUAGES.items():
        suffix = "" if lang == "en" else f"-{lang}"
        entries = load_laws(language.laws)
        chunks = {chunk.metadata["unit_id"]: chunk for chunk in split_laws(entries)}
        cache = json.loads((RESULTS_DIR / f"answer_cache{suffix.replace('-', '_')}.json").read_text(encoding="utf-8"))
        queries = json.loads(language.queries.read_text(encoding="utf-8"))
        answers = recorded_answers(queries, cache, chunks, reviews[lang])
        for name, data in (("library", build_library(entries, lang)), ("answers", answers)):
            (out / f"{name}{suffix}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        total += len(answers)
    (out / ".nojekyll").touch()  # GitHub Pages: serve the files as they are
    return total


if __name__ == "__main__":
    target = Path(sys.argv[1])
    print(f"{build(target)} recorded answers in {target}")
