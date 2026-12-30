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
from rag.search import METHODS, build_keyword_index
from rag.vectorstore import load_vectorstore

if TYPE_CHECKING:
    from rag.chain import Answer

EXAMPLES = [
    ["Which fire resistance ratings may a door carry?"],
    ["What new property was added for structural elements in the latest revision?"],
    ["How is an EIR different from a BIM Execution Plan?"],
    ["When is the technical design delivery due for the Hamburg office project?"],
]
SNIPPET_CHARS = 320

# Palette from DESIGN.md: black base, one green accent.
THEME = gr.themes.Base(
    primary_hue=gr.themes.Color(
        c50="#F4FADF", c100="#E6F4B8", c200="#D2EC86", c300="#BFE25F",
        c400="#ADD83D", c500="#ADD83D", c600="#8DB32E", c700="#6F8F24",
        c800="#52671D", c900="#3A4A15", c950="#232D0C",
    ),
    neutral_hue="neutral",
    font=[gr.themes.GoogleFont("Inter"), "system-ui", "sans-serif"],
    font_mono=[gr.themes.GoogleFont("JetBrains Mono"), "ui-monospace", "monospace"],
).set(
    body_background_fill="#000000",
    body_text_color="#EDEFE6",
    block_background_fill="#0E120A",
    block_border_color="#2A3318",
    block_label_text_color="#9AA088",
    input_background_fill="#0E120A",
    button_primary_background_fill="#ADD83D",
    button_primary_background_fill_hover="#BFE25F",
    button_primary_text_color="#0A0D05",
)
CSS = "blockquote { border-left: 1px solid #2A3318; } .gradio-container { max-width: 960px !important; }"


@cache
def _resources() -> tuple:
    """Load the heavy objects once, on the first question."""
    store = load_vectorstore()
    return store, build_keyword_index(store), get_llm()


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
        text = hit.doc.page_content.replace("\n", " ")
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
) -> tuple[str, str, str, str]:
    if not question.strip():
        return "Please type a question.", "", "", ""
    store, keyword_index, llm = _resources()
    result = answer(
        question.strip(),
        store,
        k=int(k),
        max_distance=max_distance if use_gate else None,
        prompt_name=prompt_name,
        method=method,
        llm=llm,
        keyword_index=keyword_index,
    )
    return render(result)


with gr.Blocks(title="EIR lab") as demo:
    gr.Markdown(
        "# EIR lab\nCompare search methods, prompts and cut-offs on the Spreeblick Office Campus "
        "Employer's Information Requirements. "
        "Answers come only from the loaded documents and cite their source.",
    )
    question = gr.Textbox(label="Question", lines=2, placeholder="e.g. Which fire ratings may a door carry?")
    with gr.Row():
        prompt_name = gr.Dropdown(choices=list(PROMPTS), value="zero_shot", label="Prompt")
        method = gr.Dropdown(choices=list(METHODS), value="hybrid", label="Search method")
        k = gr.Slider(1, 8, value=TOP_K, step=1, label="Chunks retrieved (k)")
    with gr.Row():
        use_gate = gr.Checkbox(value=True, label="Refuse off-topic questions before calling the model")
        max_distance = gr.Slider(0.3, 1.0, value=MAX_DISTANCE, step=0.05, label="Distance cut-off")
    button = gr.Button("Ask", variant="primary")
    out_answer = gr.Markdown(label="Answer")
    out_status = gr.Markdown()
    gr.Markdown("### Retrieved sources")
    out_sources = gr.Markdown()
    with gr.Accordion("Model reasoning (cot and tot prompts only)", open=False):
        out_reasoning = gr.Markdown()
    gr.Examples(examples=EXAMPLES, inputs=question)

    inputs = [question, prompt_name, method, k, max_distance, use_gate]
    outputs = [out_answer, out_status, out_sources, out_reasoning]
    button.click(ask, inputs=inputs, outputs=outputs)
    question.submit(ask, inputs=inputs, outputs=outputs)

if __name__ == "__main__":
    demo.launch(server_port=7861, theme=THEME, css=CSS)
