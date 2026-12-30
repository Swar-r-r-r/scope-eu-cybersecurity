"""Paths and constants shared across the pipeline."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

PDF_PATH = DATA_DIR / "Spreeblick_EIR_Rev3.pdf"
HTML_PATH = DATA_DIR / "bim_eir_guide.html"
RESULTS_DIR = ROOT / "results"

# Chunk-size experiments: (chunk_size, chunk_overlap) in characters, applied to each source type.
CHUNK_SETTINGS = [(200, 20), (500, 50), (1000, 100), (500, 150)]

CHROMA_DIR = ROOT / "chroma_db"
COLLECTION_NAME = "eir"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

EVAL_DIR = ROOT / "eval"
QUERIES_PATH = EVAL_DIR / "retrieval_queries.json"

LLM_MODEL = "gpt-4o-mini"
OLLAMA_MODEL = "llama3.2"  # used when LLM_PROVIDER=ollama; any model pulled with `ollama pull`
TOP_K = 3  # chunks sent to the model (hit@3 was 95% in the retrieval test)
MAX_DISTANCE = 0.75  # best match farther than this = off-topic: refuse without calling the model
NOT_FOUND = "I can't find this in the provided documents."
PROJECT_NAME = "Spreeblick Office Campus"
