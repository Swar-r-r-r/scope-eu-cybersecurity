"""The search comparison, with stand-ins for the models it would download."""

from __future__ import annotations

import math

from langchain_core.documents import Document

from rag.config import SearchSettings
from rag.rerank import load_reranker, rerank
from rag.search import Hit, tokenize
from scripts import compare_search


class WordEmbeddings:
    """Texts that share words point the same way. Enough to exercise the code without a model."""

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * 64
        for word in tokenize(text):
            vector[sum(map(ord, word)) % 64] += 1
        length = math.sqrt(sum(v * v for v in vector)) or 1
        return [v / length for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


def shared_words(pairs: list[tuple[str, str]]) -> list[float]:
    return [float(len(set(tokenize(question)) & set(tokenize(text)))) for question, text in pairs]


def test_the_second_look_reorders_and_keeps_the_search_order_on_ties() -> None:
    hits = [Hit(Document(page_content=text, metadata={"unit_id": text})) for text in ("brakes", "lights", "fines rise")]
    assert [h.unit_id for h in rerank("fines", hits, shared_words, 2)] == ["fines rise", "brakes"]
    assert rerank("fines", [], shared_words, 2) == []


def test_no_reranker_is_loaded_when_none_is_set() -> None:
    assert load_reranker("") is None


def test_measure_scores_both_languages_and_all_question_sets() -> None:
    result = compare_search.measure(SearchSettings(), WordEmbeddings(), shared_words, ["en", "de"])
    assert set(result["scores"]) == {f"{lang} set {n}" for lang in ("en", "de") for n in (1, 2, 3)}
    assert all(0 < s["mrr"] <= 1 for s in result["scores"].values())
    assert set(result["distances"]["de"]) == {"in_kb", "out_of_kb"}


def test_a_larger_setup_must_be_clearly_better_and_set_two_never_decides() -> None:
    def result(name: str, first: float, second: float) -> dict:
        scores = {f"{lang} set {n}": {"mrr": mrr} for lang in ("en", "de") for n, mrr in ((1, first), (2, second))}
        return {"name": name, "scores": scores}

    small, big, best = result("small", 0.70, 0.1), result("big", 0.71, 0.9), result("best", 0.80, 0.2)
    assert compare_search.choose([small, big])["name"] == "small"
    assert compare_search.choose([small, big, best])["name"] == "best"
