"""Second look at the search results: a small model reads the question and each paragraph together.

The hybrid search compares question and paragraph as two separate summaries, which is fast but loose. A cross-encoder
reads both at once, which is slower and more exact, so it only sees the paragraphs the hybrid search found.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rag.config import SEARCH

if TYPE_CHECKING:
    from collections.abc import Callable

    from rag.search import Hit

    Scorer = Callable[[list[tuple[str, str]]], list[float]]


def load_reranker(name: str = SEARCH.reranker) -> Scorer | None:
    """The scoring function of the chosen model, or None when no reranker is used."""
    if not name:
        return None
    from sentence_transformers import CrossEncoder  # noqa: PLC0415  (slow to import)
    from torch.nn import Identity  # noqa: PLC0415

    model = CrossEncoder(name, max_length=512)
    raw = Identity()  # scores as they are: squeezing them into 0 to 1 would make good paragraphs look equal
    return lambda pairs: [float(score) for score in model.predict(pairs, activation_fn=raw, show_progress_bar=False)]


def rerank(question: str, hits: list[Hit], scorer: Scorer, k: int) -> list[Hit]:
    """The `k` best paragraphs by the scorer's judgement. Equal scores keep the order of the search."""
    if not hits:
        return []
    scores = scorer([(question, hit.doc.page_content) for hit in hits])
    order = sorted(range(len(hits)), key=lambda i: -scores[i])
    return [hits[i] for i in order[:k]]
