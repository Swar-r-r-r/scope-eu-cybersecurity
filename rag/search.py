"""Four ways to retrieve chunks, behind one function so they can be compared.

similarity: cosine nearest neighbours over the embeddings (score = cosine distance, lower is better).
mmr:        embedding search with maximal-marginal-relevance re-ranking, which trades a little
            relevance for diversity so the top k are not near-duplicates (no score is returned).
keyword:    BM25 over the same chunks. No embeddings, so exact identifiers match exactly.
hybrid:     reciprocal rank fusion of similarity and keyword rankings, so a chunk that either method
            ranks high survives (no score is returned, so the distance gate does not apply).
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
    def chunk_id(self) -> str:
        return chunk_id(self.doc)


def chunk_id(doc: Document) -> str:
    """Stable ID per chunk: 'pdf:EIR-3.2' or 'html:level-of-information-need'."""
    meta = doc.metadata
    if meta["source_type"] == "pdf":
        return f"pdf:{meta['clause_id']}"
    return "html:" + re.sub(r"[^a-z0-9]+", "-", meta["section"].lower()).strip("-")


def tokenize(text: str) -> list[str]:
    """Lower-case word tokens; identifiers such as FireRating_Minutes stay whole, EPSG:25833 splits at the colon."""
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

    def search(self, query: str, k: int, source_type: str | None = None) -> list[Hit]:
        terms = tokenize(query)
        scored = [
            (self._score(terms, i), i)
            for i, doc in enumerate(self.docs)
            if source_type is None or doc.metadata["source_type"] == source_type
        ]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [Hit(self.docs[i], score) for score, i in scored[:k] if score > 0]


def build_keyword_index(store: Chroma) -> KeywordIndex:
    """Index every chunk currently in the vector store."""
    data = store.get()
    docs = [
        Document(page_content=text, metadata=meta)
        for text, meta in zip(data["documents"], data["metadatas"], strict=True)
    ]
    return KeywordIndex(docs)


def fuse(rankings: list[list[Hit]], k: int) -> list[Hit]:
    """Reciprocal rank fusion: each chunk scores the sum of 1 / (RRF_K + rank) over the rankings it appears in."""
    scores: dict[str, float] = {}
    docs: dict[str, Document] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1 / (RRF_K + rank)
            docs[hit.chunk_id] = hit.doc
    best = sorted(scores, key=lambda cid: scores[cid], reverse=True)[:k]
    return [Hit(docs[cid]) for cid in best]


def search(  # noqa: PLR0913
    store: Chroma,
    query: str,
    *,
    method: Method = "similarity",
    k: int = 3,
    source_type: str | None = None,
    fetch_k: int = 10,
    lambda_mult: float = 0.5,
    keyword_index: KeywordIndex | None = None,
) -> list[Hit]:
    """Retrieve the top `k` chunks for `query`, optionally only from one source type ('pdf' or 'html').

    `fetch_k` and `lambda_mult` only affect 'mmr' (candidates fetched, and 1 = pure relevance, 0 = pure diversity);
    'hybrid' also uses `fetch_k` as the depth taken from each of its two rankings.
    'keyword' and 'hybrid' need a `keyword_index` from build_keyword_index().
    """
    where = {"source_type": source_type} if source_type else None
    if method == "similarity":
        return [Hit(d, s) for d, s in store.similarity_search_with_score(query, k=k, filter=where)]
    if method == "mmr":
        docs = store.max_marginal_relevance_search(query, k=k, fetch_k=fetch_k, lambda_mult=lambda_mult, filter=where)
        return [Hit(d) for d in docs]
    if method in ("keyword", "hybrid"):
        if keyword_index is None:
            msg = f"method={method!r} needs keyword_index=build_keyword_index(store)"
            raise ValueError(msg)
        if method == "keyword":
            return keyword_index.search(query, k, source_type)
        depth = max(fetch_k, k)
        dense = [Hit(d, sc) for d, sc in store.similarity_search_with_score(query, k=depth, filter=where)]
        return fuse([dense, keyword_index.search(query, depth, source_type)], k)
    msg = f"Unknown method {method!r}; choose from {METHODS}"
    raise ValueError(msg)
