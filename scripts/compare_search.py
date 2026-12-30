"""Try several search setups on the test questions, in English and German, and save the best one.

Usage: python -m scripts.compare_search   (free: no language model; the first run downloads about 2 GB of search models)

The setup is chosen on the first set of questions only: the highest mean MRR over both languages, where a larger setup
must beat a smaller one by MIN_GAIN. The later sets were not looked at for the choice.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from statistics import mean
from typing import TYPE_CHECKING

from rag.chunking import load_laws, split_laws
from rag.config import LANGUAGES, RERANK_DEPTH, RESULTS_DIR, SETTINGS_PATH, TOP_K, SearchSettings
from rag.rerank import load_reranker, rerank
from rag.retrieval_eval import load_queries
from rag.search import KeywordIndex, search

if TYPE_CHECKING:
    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings

    from rag.rerank import Scorer

FIRST_ROUND = SearchSettings()
E5 = {"query_prefix": "query: ", "passage_prefix": "passage: "}
RERANKER = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
CANDIDATES = [  # smallest first; all of them read German and English
    SearchSettings("intfloat/multilingual-e5-small", **E5),
    SearchSettings("intfloat/multilingual-e5-small", **E5, reranker=RERANKER),
    SearchSettings("intfloat/multilingual-e5-base", **E5),
    SearchSettings("intfloat/multilingual-e5-base", **E5, reranker=RERANKER),
]
MIN_GAIN = 0.02
MARGIN = 1.1  # the cut-off lies this much above the farthest question that the laws do answer


@dataclass
class MemoryStore:
    """The part of a vector store that search() uses, kept in memory so that trying a model leaves nothing behind."""

    docs: list[Document]
    vectors: list[list[float]]
    embeddings: Embeddings

    def similarity_search_with_score(self, query: str, k: int, **_: object) -> list[tuple[Document, float]]:
        wanted = self.embeddings.embed_query(query)
        far = [1 - sum(a * b for a, b in zip(wanted, vector, strict=True)) for vector in self.vectors]
        return [(self.docs[i], far[i]) for i in sorted(range(len(far)), key=far.__getitem__)[:k]]


def rank_of_gold(store: MemoryStore, index: KeywordIndex, item: dict, scorer: Scorer | None) -> int | None:
    if scorer:
        found = search(store, item["question"], method="hybrid", k=RERANK_DEPTH, keyword_index=index)
        hits = rerank(item["question"], found, scorer, TOP_K)
    else:
        hits = search(store, item["question"], method="hybrid", k=TOP_K, keyword_index=index)
    return next((i for i, hit in enumerate(hits, 1) if hit.unit_id in item["gold"]), None)


def score(ranks: list[int | None]) -> dict:
    found = [r for r in ranks if r]
    return {"n": len(ranks), "hit@1": sum(r == 1 for r in found), f"hit@{TOP_K}": len(found),
            "mrr": round(sum(1 / r for r in found) / len(ranks), 3)}


def measure(settings: SearchSettings, embeddings: Embeddings, scorer: Scorer | None, languages: list[str]) -> dict:
    result: dict = {"settings": asdict(settings), "scores": {}, "missed": {}, "distances": {}}
    for lang in languages:
        docs = split_laws(load_laws(LANGUAGES[lang].laws))
        vectors = embeddings.embed_documents([doc.page_content for doc in docs])
        store, index = MemoryStore(docs, vectors, embeddings), KeywordIndex(docs)
        queries = load_queries(LANGUAGES[lang].queries)
        for number in (1, 2, 3):
            items = [q for q in queries["in_kb"] if q.get("set", 1) == number]
            ranks = [rank_of_gold(store, index, item, scorer) for item in items]
            result["scores"][f"{lang} set {number}"] = score(ranks)
            result["missed"][f"{lang} set {number}"] = [q["id"] for q, r in zip(items, ranks, strict=True) if not r]
        first = {kind: [q for q in queries[kind] if q.get("set", 1) == 1] for kind in ("in_kb", "out_of_kb")}
        result["distances"][lang] = {
            kind: {q["id"]: round(store.similarity_search_with_score(q["question"], k=1)[0][1], 3) for q in items}
            for kind, items in first.items()}
    return result


def choose(results: list[dict]) -> dict:
    def merit(result: dict) -> float:
        return mean(result["scores"][f"{lang} set 1"]["mrr"] for lang in LANGUAGES)

    best = results[0]
    for result in results[1:]:
        if merit(result) >= merit(best) + MIN_GAIN:
            best = result
    return best


def main() -> None:
    from rag.vectorstore import get_embeddings  # noqa: PLC0415  (slow to import)

    models: dict[str, Embeddings] = {}
    results = []
    print(f"{'search setup':<34} {'questions':<9} {'n':>3} {'1st':>4} {f'top {TOP_K}':>6} {'MRR':>6}", flush=True)
    for settings in [FIRST_ROUND, *CANDIDATES]:
        if settings.embedding_model not in models:
            models[settings.embedding_model] = get_embeddings(settings)
        languages = ["en"] if settings is FIRST_ROUND else list(LANGUAGES)
        result = measure(settings, models[settings.embedding_model], load_reranker(settings.reranker), languages)
        results.append(result)
        name = settings.embedding_model.split("/")[1] + (" + second look" if settings.reranker else "")
        for group, s in result["scores"].items():
            print(f"{name:<34} {group:<9} {s['n']:>3} {s['hit@1']:>4} {s[f'hit@{TOP_K}']:>6} {s['mrr']:>6}", flush=True)
    best = choose(results[1:])
    farthest = max(d for by_kind in best["distances"].values() for d in by_kind["in_kb"].values())
    best["settings"]["max_distance"] = round(farthest * MARGIN, 3)
    SETTINGS_PATH.write_text(json.dumps(best["settings"], indent=2) + "\n", encoding="utf-8")
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "search_comparison.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"\nChosen: {best['settings']}")


if __name__ == "__main__":
    main()
