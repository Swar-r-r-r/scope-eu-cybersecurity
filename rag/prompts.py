"""Prompt templates. One entry per prompting strategy so they can be compared.

zero_shot_basic: use the excerpts, cite them, refuse when they do not answer. No help with scope.
zero_shot:       adds four rules: only these three laws, yes/no questions are answered by a rule that permits or
                 forbids, exclusions and conditions count, and each answer names which law applies, because
                 vehicles and other products differ.
few_shot:        zero_shot plus three worked examples (a lookup, a two-paragraph answer, a refusal).
cot:             chain-of-thought: short written reasoning first, then the final answer.
tot:             tree-of-thought approximation in ONE call: weigh three candidate readings, discard the
                 unsupported ones, then answer. A full tree-of-thought would use several calls.
"""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from rag.config import NOT_FOUND, NOT_FOUND_DE

FINAL_MARKER = "Answer:"

INTRO = """You answer questions about three laws: the EU Cyber Resilience Act (labels starting with CRA), \
UN Regulation 155 on vehicle cybersecurity (R155) and UN Regulation 156 on vehicle software updates (R156).
Use only the labelled excerpts below."""

RULE_USE = "Use only facts stated in the excerpts. Do not use outside knowledge."
RULE_CITE = (
    "After every claim, cite its source in square brackets with the excerpt's exact label, "
    "e.g. [CRA Article 99(1)] or [R155 paragraph 99.1]."
)
RULE_NOT_FOUND = f'If the excerpts do not contain the answer, reply exactly: "{NOT_FOUND}" and nothing else.'
RULE_NOT_FOUND_FINAL = (
    f'If the excerpts do not contain the answer, the text after "{FINAL_MARKER}" must be exactly: "{NOT_FOUND}"'
)
RULE_SCOPE = (
    "If the question asks what another law, standard or country requires, or for a detail the excerpts do not state, "
    "reply with the sentence from rule 3."
)
RULE_YESNO = (
    "A rule that includes, excludes, permits or forbids what the question asks about answers it, even when its "
    "wording differs: for a yes or no question, answer yes or no first, then give the rule and its condition."
)
RULE_LIMITS = (
    "Check what each excerpt excludes: a sentence such as 'should not be subject to this Regulation' or 'does not "
    "apply to' means no, even at the end of a long paragraph. If a rule holds only in some cases, say in which. "
    "If the question is only a term or an abbreviation, say what the excerpts say it means."
)
RULE_LAW = (
    "Say which law a rule comes from. The three laws cover different products, so never apply a rule for vehicles "
    "to other products, or the other way round."
)
RULE_SHORT = (
    "Answer in at most three short sentences of plain language. Keep numbers, dates, deadlines and defined terms "
    "exactly as written."
)
RULE_REASON = (
    f'Work in two parts. First write "Reasoning:" and, in at most four short lines, list the excerpts that matter '
    f"and check that they answer the question for this kind of product. "
    f'Then write "{FINAL_MARKER}" followed by only the final answer.'
)
RULE_TREE = (
    f'Work in two parts. First write "Reasoning:" and, in at most six short lines, list three different readings '
    f"of the question or three candidate answers, say which excerpts support each, and discard those the excerpts "
    f'do not support. Then write "{FINAL_MARKER}" followed by only the final answer.'
)

HUMAN = "Excerpts:\n{context}\n\nQuestion: {question}"

# Worked examples use invented paragraphs that are NOT in the three laws.
EXAMPLES = [
    (
        "[CRA Article 98(1)]\nCyber Resilience Act, Labels:\nLabels shall be at least 5 mm high.",
        "How tall must the label be?",
        "Under the Cyber Resilience Act, labels must be at least 5 mm high [CRA Article 98(1)].",
    ),
    (
        (
            "[R155 paragraph 98.1]\nUN Regulation 155, Audits:\nAudits shall take place every 12 months.\n\n"
            "[R155 paragraph 98.2]\nUN Regulation 155, Audits:\nAudit reports shall be sent within 5 working days."
        ),
        "How often are car makers audited and when is the report due?",
        (
            "Under UN Regulation 155, audits take place every 12 months [R155 paragraph 98.1]. "
            "The report must be sent within 5 working days [R155 paragraph 98.2]."
        ),
    ),
    (
        "[CRA Article 98(1)]\nCyber Resilience Act, Labels:\nLabels shall be at least 5 mm high.",
        "What colour must the label be in Japan?",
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
            messages += [("human", f"Excerpts:\n{context}\n\nQuestion: {question}"), ("ai", reply)]
    return ChatPromptTemplate.from_messages([*messages, ("human", HUMAN)])


_BASIC = _rules(RULE_USE, RULE_CITE, RULE_NOT_FOUND, RULE_SHORT)
_SCOPED = _rules(RULE_USE, RULE_CITE, RULE_NOT_FOUND, RULE_SCOPE, RULE_YESNO, RULE_LIMITS, RULE_LAW, RULE_SHORT)

_FINAL = (RULE_USE, RULE_CITE, RULE_NOT_FOUND_FINAL, RULE_SCOPE, RULE_YESNO, RULE_LIMITS, RULE_LAW, RULE_SHORT)

PROMPTS: dict[str, ChatPromptTemplate] = {
    "zero_shot_basic": _template(_BASIC),
    "zero_shot": _template(_SCOPED),
    "few_shot": _template(_SCOPED, shots=True),
    "cot": _template(_rules(*_FINAL, RULE_REASON)),
    "tot": _template(_rules(*_FINAL, RULE_TREE)),
}

# German: the production prompt with German labels, the German refusal sentence and one more rule.
RULE_GERMAN = (
    "Write the answer in German, whatever language the question is in. Compose it in German from the German excerpts; "
    "do not think of an English sentence and translate it. Write formal, natural German as in a guidance note from a "
    "German authority: the verb in its proper place, active verbs instead of chains of nouns, and the exact legal "
    "terms of the excerpts, e.g. Hersteller, Schwachstelle, Geldbuße, in Verkehr bringen. "
    'Use "Sie" only if the question is about the reader. Name the laws "Cyberresilienz-Verordnung", '
    '"UN-Regelung Nr. 155" and "UN-Regelung Nr. 156".'
)
_GERMAN = _rules(
    RULE_USE,
    RULE_CITE.replace("CRA Article 99(1)", "CRA Artikel 99 Absatz 1").replace("paragraph", "Nummer"),
    RULE_NOT_FOUND.replace(NOT_FOUND, NOT_FOUND_DE),
    RULE_SCOPE, RULE_YESNO, RULE_LIMITS, RULE_LAW, RULE_SHORT, RULE_GERMAN,
)
PROMPTS_BY_LANGUAGE = {"en": PROMPTS, "de": {"zero_shot": _template(_GERMAN)}}


def split_final(text: str) -> tuple[str, str]:
    """Split a reasoning-style reply into (final answer, reasoning). Plain replies come back unchanged."""
    if FINAL_MARKER not in text:
        return text.strip(), ""
    reasoning, _, final = text.rpartition(FINAL_MARKER)
    return final.strip(), reasoning.replace("Reasoning:", "", 1).strip()
