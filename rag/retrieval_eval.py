"""Retrieval metrics over the labelled question set in eval/retrieval_queries.json."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from rag.search import search
from rag.vectorstore import chunk_id

if TYPE_CHECKING:
    from pathlib import Path

    from langchain_chroma import Chroma

    from rag.search import KeywordIndex, Method


def load_queries(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _summarise(ranks: list[int | None]) -> dict:
    n = len(ranks)

    def hit(k: int) -> float:
        return round(100 * sum(1 for r in ranks if r and r <= k) / n, 1)

    mrr = round(sum(1 / r for r in ranks if r) / n, 3)
    return {"n": n, "hit@1": hit(1), "hit@3": hit(3), "hit@5": hit(5), "mrr": mrr}


def evaluate_method(
    store: Chroma,
    questions: list[dict],
    method: Method,
    *,
    keyword_index: KeywordIndex | None = None,
    max_k: int = 5,
) -> dict[str, dict]:
    """hit@1/3/5 and MRR for one method, overall and per question category.

    One ranking of `max_k` results is enough for every smaller k: all three methods pick greedily in rank order.
    """
    ranks: dict[str, list[int | None]] = {"all": []}
    for item in questions:
        hits = search(store, item["question"], method=method, k=max_k, keyword_index=keyword_index)
        gold = set(item["gold"])
        rank = next((i for i, h in enumerate(hits, 1) if chunk_id(h.doc) in gold), None)
        ranks["all"].append(rank)
        ranks.setdefault(item["category"], []).append(rank)
    return {key: _summarise(values) for key, values in ranks.items()}


def top1_distances(store: Chroma, questions: list[dict]) -> list[float]:
    """Cosine distance of the best match for each question (the number a 'don't know' cut-off would use)."""
    return [search(store, q["question"], method="similarity", k=1)[0].score for q in questions]


def threshold_table(in_kb: list[float], out_kb: list[float], thresholds: list[float]) -> list[dict]:
    """For each cut-off: share of in-KB questions answered and share of out-of-KB questions refused."""
    return [
        {
            "threshold": t,
            "answered_in_kb_pct": round(100 * sum(d <= t for d in in_kb) / len(in_kb), 1),
            "refused_out_of_kb_pct": round(100 * sum(d > t for d in out_kb) / len(out_kb), 1),
        }
        for t in thresholds
    ]
