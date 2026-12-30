"""The RAG chain: retrieve, gate on distance, format context, generate a cited answer."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from functools import cache
from typing import TYPE_CHECKING

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_openai import ChatOpenAI

from rag.config import LANGUAGES, LLM_EFFORT, LLM_MODEL, MAX_DISTANCE, OLLAMA_MODEL, RERANK_DEPTH, ROOT, TOP_K
from rag.prompts import PROMPTS_BY_LANGUAGE, split_final
from rag.rerank import rerank
from rag.search import build_keyword_index, search

if TYPE_CHECKING:
    from langchain_chroma import Chroma
    from langchain_core.language_models import BaseChatModel

    from rag.rerank import Scorer
    from rag.search import Hit, KeywordIndex, Method


@dataclass
class Answer:
    question: str
    text: str
    sources: list[Hit] = field(default_factory=list)
    refused_by_gate: bool = False  # True when no model call was made
    best_distance: float | None = None
    seconds: float = 0.0
    prompt_name: str = "zero_shot"
    reasoning: str = ""  # filled for the cot and tot prompts


def get_llm() -> BaseChatModel:
    """The generation model: OpenAI by default, or a local Ollama model with LLM_PROVIDER=ollama.

    override=True so the key in .env wins over any key exported in the shell.
    """
    load_dotenv(ROOT / ".env", override=True)
    if os.getenv("LLM_PROVIDER", "openai").lower() == "ollama":
        from langchain_ollama import ChatOllama  # noqa: PLC0415  (optional dependency, only needed here)

        return ChatOllama(model=os.getenv("OLLAMA_MODEL", OLLAMA_MODEL), temperature=0)
    return ChatOpenAI(model=LLM_MODEL, reasoning_effort=LLM_EFFORT)


def format_context(hits: list[Hit]) -> str:
    """Whole paragraphs, each headed by the citation label the model must reuse."""
    metas = [hit.doc.metadata for hit in hits]
    blocks = [f"[{m['citation']}]\n{m['law']}, {m['heading']}:\n{m['full_text']}"
              + (f"\n(Reading note, not part of the law: {m['note']})" if m.get("note") else "") for m in metas]
    return "\n\n".join(blocks)


def drop_stray_refusal(text: str, not_found: str) -> str:
    """Remove the refusal sentence when it follows an answer with a source: the two contradict each other."""
    answered = text.strip().removesuffix(not_found).strip()
    return answered if "[" in answered else text.strip()


@cache
def _keyword_index(store: Chroma) -> KeywordIndex:
    """Build the BM25 index once per store, so callers need not pass one."""
    return build_keyword_index(store)


def top_distance(store: Chroma, question: str) -> float | None:
    """Cosine distance of the single closest chunk; the distance gate is based on this."""
    nearest = store.similarity_search_with_score(question, k=1)
    return nearest[0][1] if nearest else None


def answer(  # noqa: PLR0913
    question: str,
    store: Chroma,
    *,
    k: int = TOP_K,
    max_distance: float | None = MAX_DISTANCE,
    prompt_name: str = "zero_shot",
    method: Method = "hybrid",
    llm: BaseChatModel | None = None,
    keyword_index: KeywordIndex | None = None,
    scorer: Scorer | None = None,
    lang: str = "en",
) -> Answer:
    """Answer `question` from the stored documents, with citations, or refuse. `store` holds the laws in `lang`.

    With a `scorer`, the search finds more paragraphs and the scorer picks the best `k` of them.
    """
    start = time.perf_counter()
    if method in ("keyword", "hybrid") and keyword_index is None:
        keyword_index = _keyword_index(store)
    if scorer:
        found = search(store, question, method=method, k=RERANK_DEPTH, keyword_index=keyword_index)
        hits = rerank(question, found, scorer, k)
    else:
        hits = search(store, question, method=method, k=k, keyword_index=keyword_index)
    # Only methods built on embeddings have a distance. Hybrid takes it from the closest chunk by similarity.
    best = top_distance(store, question) if method in ("similarity", "hybrid") else None

    if not hits or (best is not None and max_distance is not None and best > max_distance):
        return Answer(question, LANGUAGES[lang].not_found, hits, refused_by_gate=True, best_distance=best,
                      seconds=time.perf_counter() - start, prompt_name=prompt_name)

    chain = PROMPTS_BY_LANGUAGE[lang][prompt_name] | (llm or get_llm()) | StrOutputParser()
    final, reasoning = split_final(chain.invoke({"context": format_context(hits), "question": question}))
    final = drop_stray_refusal(final, LANGUAGES[lang].not_found)
    return Answer(question, final, hits, best_distance=best, seconds=time.perf_counter() - start,
                  prompt_name=prompt_name, reasoning=reasoning)
