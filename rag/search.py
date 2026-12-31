"""Four ways to retrieve chunks, behind one function so they can be compared.

similarity: cosine nearest neighbours over the embeddings (score = cosine distance, lower is better).
mmr:        embedding search with maximal-marginal-relevance re-ranking, which trades a little
            relevance for diversity so the top k are not near-duplicates (no score is returned).
keyword:    BM25 over the same chunks. No embeddings, so exact identifiers match exactly.
hybrid:     reciprocal rank fusion of similarity and keyword rankings, so a chunk that either method
            ranks high survives (no score is returned; chain.py asks for the closest distance separately).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from langchain_core.documents import Document

if TYPE_CHECKING:
    from langchain_chroma import Chroma

Method = Literal["similarity", "mmr", "keyword", "hybrid"]
METHODS: tuple[Method, ...] = ("similarity", "mmr", "keyword", "hybrid")
RRF_K = 60  # standard damping constant for reciprocal rank fusion


@dataclass(frozen=True)
class Hit:
    """One retrieved chunk. `score` is a cosine distance for 'similarity', a BM25 score for 'keyword', else None."""

    doc: Document
    score: float | None = None

    @property
    def unit_id(self) -> str:
        """The paragraph this chunk belongs to, such as 'cra:14.2'. Citations and scores use paragraphs."""
        return self.doc.metadata["unit_id"]


def one_per_paragraph(hits: list[Hit], k: int) -> list[Hit]:
    """The best chunk of each paragraph, in rank order: two halves of one rule must not take two places."""
    best: dict[str, Hit] = {}
    for hit in hits:
        best.setdefault(hit.unit_id, hit)
    return list(best.values())[:k]


def tokenize(text: str) -> list[str]:
    """Lower-case word tokens."""
    return re.findall(r"\w+", text.lower())


class KeywordIndex:
    """Small in-memory BM25 index over a list of Documents."""

    def __init__(self, docs: list[Document], k1: float = 1.5, b: float = 0.75) -> None:
        self.docs = docs
        self.k1, self.b = k1, b
        self.tokens = [Counter(tokenize(d.page_content)) for d in docs]
        self.lengths = [sum(c.values()) for c in self.tokens]
        self.avg_length = sum(self.lengths) / len(docs)
        self.doc_freq: Counter[str] = Counter()
        for counts in self.tokens:
            self.doc_freq.update(counts.keys())

    def _score(self, query_terms: list[str], index: int) -> float:
        n = len(self.docs)
        total = 0.0
        for term in set(query_terms):
            freq = self.tokens[index][term]
            if not freq:
                continue
            df = self.doc_freq[term]
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            norm = freq + self.k1 * (1 - self.b + self.b * self.lengths[index] / self.avg_length)
            total += idf * freq * (self.k1 + 1) / norm
        return total

    def search(self, query: str, k: int, law: str | None = None) -> list[Hit]:
        terms = tokenize(query)
        scored = [(self._score(terms, i), i) for i, doc in enumerate(self.docs)
                  if law is None or doc.metadata["law"] == law]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return one_per_paragraph([Hit(self.docs[i], score) for score, i in scored if score > 0], k)


def build_keyword_index(store: Chroma) -> KeywordIndex:
    """Index every chunk currently in the vector store."""
    data = store.get()
    docs = [
        Document(page_content=text, metadata=meta)
        for text, meta in zip(data["documents"], data["metadatas"], strict=True)
    ]
    return KeywordIndex(docs)


def fuse(rankings: list[list[Hit]], k: int) -> list[Hit]:
    """Reciprocal rank fusion: each paragraph scores the sum of 1 / (RRF_K + rank) over the rankings it appears in."""
    scores: dict[str, float] = {}
    docs: dict[str, Document] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.unit_id] = scores.get(hit.unit_id, 0.0) + 1 / (RRF_K + rank)
            docs[hit.unit_id] = hit.doc
    best = sorted(scores, key=lambda cid: scores[cid], reverse=True)[:k]
    return [Hit(docs[cid]) for cid in best]


def search(  # noqa: PLR0913
    store: Chroma,
    query: str,
    *,
    method: Method = "similarity",
    k: int = 3,
    law: str | None = None,
    fetch_k: int = 20,
    lambda_mult: float = 0.5,
    keyword_index: KeywordIndex | None = None,
) -> list[Hit]:
    """The top `k` paragraphs for `query`, optionally from one law only.

    `fetch_k` is how many chunks are looked at first; 'hybrid' takes that many from each of its two rankings.
    `lambda_mult` only affects 'mmr' (1 = pure relevance, 0 = pure diversity).
    'keyword' and 'hybrid' need a `keyword_index` from build_keyword_index().
    """
    where = {"law": law} if law else None
    depth = max(fetch_k, 3 * k)
    if method in ("keyword", "hybrid") and keyword_index is None:
        msg = f"method={method!r} needs keyword_index=build_keyword_index(store)"
        raise ValueError(msg)
    if method == "mmr":
        docs = store.max_marginal_relevance_search(query, k=2 * k, fetch_k=depth, lambda_mult=lambda_mult, filter=where)
        return one_per_paragraph([Hit(d) for d in docs], k)
    if method == "keyword":
        return keyword_index.search(query, k, law)
    if method in ("similarity", "hybrid"):
        dense = [Hit(d, s) for d, s in store.similarity_search_with_score(query, k=depth, filter=where)]
        if method == "similarity":
            return one_per_paragraph(dense, k)
        return fuse([one_per_paragraph(dense, depth), keyword_index.search(query, depth, law)], k)
    msg = f"Unknown method {method!r}; choose from {METHODS}"
    raise ValueError(msg)
