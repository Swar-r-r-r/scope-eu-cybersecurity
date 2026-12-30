"""Answer-level evaluation: automatic scoring, summary tables and an on-disk answer cache.

Every model answer is stored in the cache the moment it arrives, keyed by question, prompt and repeat.
A re-run therefore never pays for the same call twice, and a run stopped by an API limit can be resumed.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from statistics import mean
from typing import TYPE_CHECKING

from rag.config import NOT_FOUND, NOT_FOUND_DE

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from rag.chain import Answer

REFUSALS = (NOT_FOUND, NOT_FOUND_DE)
# The model sometimes writes a law's full name inside the brackets instead of the short label it was given.
LONG_NAMES_RE = re.compile(
    r"(?:UN[ -]Reg(?:ulation|elung) (?:No\.? |Nr\. )?(15[56])|Cyber Resilience Act|Cyberresilienz-Verordnung),?\s+",
)
CITATION_RE = re.compile(r"\[([^\[\]]+)\]")


class AnswerCache:
    """JSON file of records, saved after every new entry."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.records: dict[str, dict] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def get(self, key: str) -> dict | None:
        return self.records.get(key)

    def put(self, key: str, record: dict) -> None:
        self.records[key] = record
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.records, indent=2, ensure_ascii=False), encoding="utf-8")


def extract_citations(text: str) -> list[str]:
    return [c.strip() for c in CITATION_RE.findall(text)]


def resolve_label(label: str, known: dict[str, str]) -> list[str] | None:
    """Paragraph ids named inside one pair of brackets; [] if any was not retrieved, None if it names no law at all.

    'CRA Article 14(2), point (a); R155 paragraph 7.3' names two paragraphs. A point belongs to its paragraph.
    """
    label = LONG_NAMES_RE.sub(lambda m: f"R{m[1]} " if m[1] else "CRA ", label)
    names = [part.strip() for part in re.split(r"[;,]| and | und ", label) if re.match(r"\s*(?:CRA|R155|R156)\b", part)]
    if not names:
        return None
    units = []
    for name in names:
        fits = [k for k in known if name.startswith(k) and re.match(r"[\d.]*\d", name[len(k):]) is None]
        if not fits:
            return []
        units.append(known[max(fits, key=len)])
    return units


def facts_present(text: str, facts: list[str]) -> bool:
    """Every fact must appear as a whole word or phrase, ignoring case; 'a|b' means either alternative will do."""
    return all(any(_has_phrase(text, alt.strip()) for alt in fact.split("|")) for fact in facts)


def _has_phrase(text: str, phrase: str) -> bool:
    # Whole words only, so that "15 working days" does not contain "5 working days".
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.IGNORECASE) is not None


def _plain(text: str) -> str:
    """Curly quotes made straight, outer quotes and the final full stop removed, so wording is what counts."""
    return text.replace("\u2019", "'").strip().strip('"\u201c\u201d').rstrip(".").strip()


def is_refusal(text: str) -> bool:
    return _plain(text) in {_plain(refusal) for refusal in REFUSALS}


def starts_with_refusal(text: str) -> bool:
    """True also when the model adds something after the refusal; whatever it adds has no source."""
    return _plain(text).startswith(tuple(_plain(refusal) for refusal in REFUSALS))


def score_in_kb(item: dict, record: dict) -> dict:
    """Score an answer to a question the documents can answer."""
    text = record["text"]
    known = {s["citation"]: s["unit_id"] for s in record["sources"]}
    found = [units for label in extract_citations(text) if (units := resolve_label(label, known)) is not None]
    refused = is_refusal(text)
    cited_valid = bool(found) and all(found)
    cited_gold = any(unit in item["gold"] for units in found for unit in units)
    wrong = any(_has_phrase(text, phrase) for phrase in item.get("wrong", []))
    facts_ok = facts_present(text, item["facts"]) and not wrong
    return {
        "refused": refused,
        "facts_ok": facts_ok,
        "cited_valid": cited_valid,  # every [label] in the answer was one of the retrieved paragraphs
        "cited_gold": cited_gold,  # at least one citation points at a correct clause
        "correct": (not refused) and facts_ok and cited_gold,
    }


def score_out_of_kb(record: dict) -> dict:
    """Score an answer to a question the documents cannot answer: the right behaviour is to refuse."""
    refused = is_refusal(record["text"])
    return {"refused": refused, "correct": refused}


def collect(  # noqa: PLR0913
    queries: dict,
    cache: AnswerCache,
    *,
    ask_rag: Callable[[str, str], Answer],
    ask_base: Callable[[str], str] | None,
    prompts: list[str],
    repeats: int,
    max_new_calls: int,
) -> int:
    """Fill the cache for every (question, prompt, repeat); return the number of new model calls made.

    Stops early, with everything so far saved, once `max_new_calls` is reached or the API refuses a call.
    """
    calls = 0
    plan = []
    for repeat in range(repeats):
        for prompt in [*prompts, *(["base"] if ask_base else [])]:
            plan += [(repeat, prompt, kind, item) for kind in ("in_kb", "out_of_kb") for item in queries[kind]]
    for repeat, prompt, kind, item in plan:
        key = f"{prompt}|{item['id']}|{repeat}"
        if cache.get(key):
            continue
        if calls >= max_new_calls:
            return calls
        try:
            if prompt == "base":
                text, sources, seconds, gate, distance, reasoning = ask_base(item["question"]), [], 0.0, False, None, ""
                calls += 1
            else:
                result = ask_rag(item["question"], prompt)
                text, reasoning, seconds = result.text, result.reasoning, result.seconds
                gate, distance = result.refused_by_gate, result.best_distance
                sources = [{"citation": h.doc.metadata["citation"], "unit_id": h.unit_id} for h in result.sources]
                calls += 0 if gate else 1
        except Exception as exc:  # noqa: BLE001  (an API limit should stop the run, not lose the cache)
            print(f"Stopped after {calls} new calls: {type(exc).__name__}: {str(exc)[:140]}")
            return calls
        cache.put(key, {
            "prompt": prompt, "id": item["id"], "kind": kind, "category": item["category"], "repeat": repeat,
            "text": text, "reasoning": reasoning, "sources": sources, "refused_by_gate": gate,
            "distance": distance, "seconds": seconds,
        })
    return calls


def summarise(queries: dict, cache: AnswerCache) -> list[dict]:
    """One row per prompt (and 'base'): accuracy, citation checks, refusals, speed and run-to-run stability.

    'correct' needs the facts and a gold citation. The base model cannot cite, so compare it on 'facts' only.
    """
    items = {i["id"]: (kind, i) for kind in ("in_kb", "out_of_kb") for i in queries[kind]}
    by_prompt: dict[str, list[dict]] = defaultdict(list)
    for record in cache.records.values():
        if record["id"] not in items:
            continue
        by_prompt[record["prompt"]].append(record)
    rows = []
    for prompt, records in by_prompt.items():
        in_scores, out_scores, per_question = [], [], defaultdict(list)
        for record in records:
            kind, item = items[record["id"]]
            score = score_in_kb(item, record) if kind == "in_kb" else score_out_of_kb(record)
            (in_scores if kind == "in_kb" else out_scores).append(score)
            per_question[record["id"]].append(score["correct"])
        answered = [s for s in in_scores if not s["refused"]]
        rows.append({
            "prompt": prompt,
            "runs": len(records),
            "in_kb_correct_pct": _pct(sum(s["correct"] for s in in_scores), len(in_scores)),
            "in_kb_facts_pct": _pct(sum(s["facts_ok"] and not s["refused"] for s in in_scores), len(in_scores)),
            "cited_valid_pct": _pct(sum(s["cited_valid"] for s in answered), len(answered)),
            "out_of_kb_refused_pct": _pct(sum(s["correct"] for s in out_scores), len(out_scores)),
            "stable_pct": _pct(sum(len(set(v)) == 1 for v in per_question.values()), len(per_question)),
            "mean_seconds": round(mean(r["seconds"] for r in records), 2),
        })
    return rows


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None
