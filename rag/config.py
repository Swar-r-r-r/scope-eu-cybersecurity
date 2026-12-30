"""Paths and constants shared across the pipeline."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

LAWS_PATH = DATA_DIR / "laws.json"
LAWS_DE_PATH = DATA_DIR / "laws_de.json"  # the same paragraphs in German
RESULTS_DIR = ROOT / "results"

# Chunk-size experiments: (chunk_size, chunk_overlap) in characters, applied to each source type.
CHUNK_SETTINGS = [(200, 20), (500, 50), (1000, 100), (500, 150)]

MAX_CHUNK_CHARS = 900  # about 200 tokens; the embedding model reads 256 and ignores the rest

CHROMA_DIR = ROOT / "chroma_db"
COLLECTION_NAME = "laws"

EVAL_DIR = ROOT / "eval"
QUERIES_PATH = EVAL_DIR / "retrieval_queries.json"
QUERIES_DE_PATH = EVAL_DIR / "retrieval_queries_de.json"  # the same questions in German

LLM_MODEL = "gpt-6-luna"  # rounds 1 and 2 used gpt-4o-mini, which OpenAI switches off on 14 January 2027
LLM_EFFORT = "low"  # how much the model thinks before it answers; it has no temperature setting
OLLAMA_MODEL = "llama3.2"  # used when LLM_PROVIDER=ollama; any model pulled with `ollama pull`
TOP_K = 6  # paragraphs sent to the model


@dataclass(frozen=True)
class SearchSettings:
    """What scripts/compare_search.py chose by measurement. The defaults are the first round's setup."""

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    query_prefix: str = ""  # some models are trained with a word in front of each text
    passage_prefix: str = ""
    reranker: str = ""  # reads question and paragraph together; empty = keep the order of the hybrid search
    max_distance: float = 0.85  # best match farther than this = off-topic: refuse without calling the model


SETTINGS_PATH = Path(__file__).resolve().parent / "search_settings.json"
SEARCH = SearchSettings(**json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))) if SETTINGS_PATH.exists() \
    else SearchSettings()
MAX_DISTANCE = SEARCH.max_distance
RERANK_DEPTH = 30  # paragraphs the hybrid search hands to the reranker

NOT_FOUND = "I can't find this in the three laws."
NOT_FOUND_DE = "Dazu enthalten die drei Regelwerke keine Angaben."


@dataclass(frozen=True)
class Language:
    """The files and fixed wording of one language version. Paragraph ids are the same in both."""

    code: str
    laws: Path
    queries: Path
    collection: str
    not_found: str


LANGUAGES = {
    "en": Language("en", LAWS_PATH, QUERIES_PATH, COLLECTION_NAME, NOT_FOUND),
    "de": Language("de", LAWS_DE_PATH, QUERIES_DE_PATH, f"{COLLECTION_NAME}_de", NOT_FOUND_DE),
}
