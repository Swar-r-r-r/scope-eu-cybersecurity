"""Prompt templates. One entry per prompting strategy so they can be compared.

zero_shot_basic: first version. It answered a question about another project with this project's rule.
zero_shot:       adds a scope rule so questions about anything the documents do not cover get the fallback,
                 and a yes/no rule so a clause that forbids or permits something answers "can I" questions,
                 and a priority rule so a project clause beats the general guide.
few_shot:        zero_shot plus three worked examples (a lookup, a two-clause answer, a refusal).
cot:             chain-of-thought: short written reasoning first, then the final answer.
tot:             tree-of-thought approximation in ONE call: weigh three candidate readings, discard the
                 unsupported ones, then answer. A full tree-of-thought would use several calls.
"""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from rag.config import NOT_FOUND, PROJECT_NAME

FINAL_MARKER = "Answer:"

INTRO = """You answer questions about a construction project's Employer's Information Requirements (EIR).
Use only the numbered context excerpts below."""

RULE_USE = "Use only facts stated in the context. Do not use outside knowledge."
RULE_CITE = (
    "After every claim, cite its source in square brackets with the excerpt's exact label, e.g. [EIR-3.2, p. 1]."
)
RULE_NOT_FOUND = f'If the context does not contain the answer, reply exactly: "{NOT_FOUND}" and nothing else.'
RULE_NOT_FOUND_FINAL = (
    f'If the context does not contain the answer, the text after "{FINAL_MARKER}" must be exactly: "{NOT_FOUND}"'
)
RULE_SCOPE = (
    f"The documents cover only the {PROJECT_NAME} project. If the question is about another project, place or "
    f"standard, or asks for something the context does not state, reply with the sentence from rule 3."
)
RULE_YESNO = (
    "A clause that permits or forbids what the question asks about answers it, even when its wording differs: "
    'for a "can I" or "may I" question, answer yes or no and cite the clause. '
    "This never applies to questions about another project or place."
)
RULE_PRIORITY = (
    "Excerpts labelled EIR are this project's binding requirements; excerpts labelled Guide are general background. "
    "If an EIR excerpt addresses the question, answer from it and cite it, not the Guide."
)
RULE_SHORT = "Keep the answer short. Keep numbers, dates, property names and codes exactly as written."
RULE_REASON = (
    f'Work in two parts. First write "Reasoning:" and, in at most four short lines, list the excerpts that matter '
    f"and check that the question is about the project the documents cover. "
    f'Then write "{FINAL_MARKER}" followed by only the final answer.'
)
RULE_TREE = (
    f'Work in two parts. First write "Reasoning:" and, in at most six short lines, list three different readings '
    f"of the question or three candidate answers, say which excerpts support each, and discard those the excerpts "
    f'do not support. Then write "{FINAL_MARKER}" followed by only the final answer.'
)

HUMAN = "Context:\n{context}\n\nQuestion: {question}"

# Worked examples use an invented clause set that is NOT in the knowledge base.
EXAMPLES = [
    (
        "[EIR-7.1, p. 4]\nEIR-7.1 Bicycle bays. Every bicycle bay shall be at least 2.0 m long.",
        "How long must a bicycle bay be?",
        "At least 2.0 m [EIR-7.1, p. 4].",
    ),
    (
        (
            "[EIR-7.2, p. 4]\nEIR-7.2 Lift inspection. Lifts shall be inspected every 12 months.\n\n"
            "[EIR-7.3, p. 5]\n"
            "EIR-7.3 Inspection reports. Reports shall be uploaded within 5 working days."
        ),
        "How often are lifts inspected and when must the report be uploaded?",
        (
            "Lifts are inspected every 12 months [EIR-7.2, p. 4]. "
            "The report must be uploaded within 5 working days [EIR-7.3, p. 5]."
        ),
    ),
    (
        "[EIR-7.1, p. 4]\nEIR-7.1 Bicycle bays. Every bicycle bay shall be at least 2.0 m long.",
        "How wide must a bicycle bay be in the Frankfurt project?",
        NOT_FOUND,
    ),
]


def _rules(*rules: str) -> str:
    numbered = "\n".join(f"{i}. {rule}" for i, rule in enumerate(rules, 1))
    return f"{INTRO}\n\nRules:\n{numbered}"


def _template(system: str, *, shots: bool = False) -> ChatPromptTemplate:
    messages = [("system", system)]
    if shots:
        for context, question, reply in EXAMPLES:
            messages += [("human", f"Context:\n{context}\n\nQuestion: {question}"), ("ai", reply)]
    return ChatPromptTemplate.from_messages([*messages, ("human", HUMAN)])


_BASIC = _rules(RULE_USE, RULE_CITE, RULE_NOT_FOUND, RULE_SHORT)
_SCOPED = _rules(RULE_USE, RULE_CITE, RULE_NOT_FOUND, RULE_SCOPE, RULE_YESNO, RULE_PRIORITY, RULE_SHORT)

_FINAL = (RULE_USE, RULE_CITE, RULE_NOT_FOUND_FINAL, RULE_SCOPE, RULE_YESNO, RULE_PRIORITY, RULE_SHORT)

PROMPTS: dict[str, ChatPromptTemplate] = {
    "zero_shot_basic": _template(_BASIC),
    "zero_shot": _template(_SCOPED),
    "few_shot": _template(_SCOPED, shots=True),
    "cot": _template(_rules(*_FINAL, RULE_REASON)),
    "tot": _template(_rules(*_FINAL, RULE_TREE)),
}


def split_final(text: str) -> tuple[str, str]:
    """Split a reasoning-style reply into (final answer, reasoning). Plain replies come back unchanged."""
    if FINAL_MARKER not in text:
        return text.strip(), ""
    reasoning, _, final = text.rpartition(FINAL_MARKER)
    return final.strip(), reasoning.replace("Reasoning:", "", 1).strip()
