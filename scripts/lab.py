"""Developer console: every retrieval and prompt setting exposed. Usage: python -m scripts.lab

The app people use is app.py. This page is for comparing settings.
"""

from __future__ import annotations

from functools import cache
from typing import TYPE_CHECKING

import gradio as gr

from rag.chain import answer, get_llm
from rag.config import MAX_DISTANCE, TOP_K
from rag.prompts import PROMPTS
from rag.rerank import load_reranker
from rag.search import METHODS, build_keyword_index
from rag.vectorstore import load_vectorstore

if TYPE_CHECKING:
    from rag.chain import Answer

EXAMPLES = [
    ["Does the Cyber Resilience Act apply to cars?"],
    ["When is the final report about a severe incident due?"],
    ["What must a car do when a software update fails halfway?"],
    ["What is the highest fine under the GDPR?"],
]
SNIPPET_CHARS = 320

THEME = gr.themes.Base(primary_hue="cyan", neutral_hue="slate")
CSS = ".gradio-container { max-width: 960px !important; }"


@cache
def _resources() -> tuple:
    """Load the heavy objects once, on the first question."""
    store = load_vectorstore()
    return store, build_keyword_index(store), get_llm(), load_reranker()


def render(result: Answer) -> tuple[str, str, str, str]:
    """Turn an Answer into the four text blocks the UI shows: answer, status, sources, reasoning."""
    distance = f"{result.best_distance:.2f}" if result.best_distance is not None else "n/a"
    gate = "yes, no model call" if result.refused_by_gate else "no"
    status = (
        f"Best distance {distance} | refused by distance gate: {gate} | "
        f"{result.seconds:.1f} s | prompt: {result.prompt_name}"
    )
    blocks = []
    for i, hit in enumerate(result.sources, 1):
        score = f" (score {hit.score:.2f})" if hit.score is not None else ""
        text = hit.doc.metadata["full_text"]
        text = text if len(text) <= SNIPPET_CHARS else text[:SNIPPET_CHARS].rstrip() + "..."
        blocks.append(f"**{i}. {hit.doc.metadata['citation']}**{score}\n\n> {text}")
    return result.text, status, "\n\n".join(blocks) or "No sources retrieved.", result.reasoning or "none"


def ask(  # noqa: PLR0913, PLR0917
    question: str,
    prompt_name: str,
    method: str,
    k: int,
    max_distance: float,
    use_gate: bool,  # noqa: FBT001
    use_reranker: bool,  # noqa: FBT001
) -> tuple[str, str, str, str]:
    if not question.strip():
        return "Please type a question.", "", "", ""
    store, keyword_index, llm, scorer = _resources()
    result = answer(
        question.strip(),
        store,
        k=int(k),
        max_distance=max_distance if use_gate else None,
        prompt_name=prompt_name,
        method=method,
        llm=llm,
        keyword_index=keyword_index,
        scorer=scorer if use_reranker else None,
    )
    return render(result)


with gr.Blocks(title="Scope lab") as demo:
    gr.Markdown(
        "# Scope lab\nCompare search methods, prompts and cut-offs on the three laws. "
        "Answers come only from the loaded documents and cite their source.",
    )
    question = gr.Textbox(label="Question", lines=2, placeholder="e.g. How fast must a manufacturer report?")
    with gr.Row():
        prompt_name = gr.Dropdown(choices=list(PROMPTS), value="zero_shot", label="Prompt")
        method = gr.Dropdown(choices=list(METHODS), value="hybrid", label="Search method")
        k = gr.Slider(1, 8, value=TOP_K, step=1, label="Paragraphs retrieved (k)")
    with gr.Row():
        use_gate = gr.Checkbox(value=True, label="Refuse off-topic questions before calling the model")
        max_distance = gr.Slider(0.1, 1.0, value=MAX_DISTANCE, step=0.01, label="Distance cut-off")
        use_reranker = gr.Checkbox(value=True, label="Second look with the reranker, if one is set")
    button = gr.Button("Ask", variant="primary")
    out_answer = gr.Markdown(label="Answer")
    out_status = gr.Markdown()
    gr.Markdown("### Retrieved sources")
    out_sources = gr.Markdown()
    with gr.Accordion("Model reasoning (cot and tot prompts only)", open=False):
        out_reasoning = gr.Markdown()
    gr.Examples(examples=EXAMPLES, inputs=question)

    inputs = [question, prompt_name, method, k, max_distance, use_gate, use_reranker]
    outputs = [out_answer, out_status, out_sources, out_reasoning]
    button.click(ask, inputs=inputs, outputs=outputs)
    question.submit(ask, inputs=inputs, outputs=outputs)

if __name__ == "__main__":
    demo.launch(server_port=7861, theme=THEME, css=CSS)
