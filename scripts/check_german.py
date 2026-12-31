"""Grammar and wording check of all German text written for this project. The law texts are official and left out.

It finds wrong endings, agreement, spelling and known anglicisms. It does not reliably find odd word order or stiff
phrasing, so new German text still has to be read by a person who speaks German well.

Usage: python -m scripts.check_german   (needs Java, Node.js and: pip install language_tool_python)
Covers the page, the test questions, the fixed sentences and, once they exist, the model's German answers.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from bisect import bisect_right

import language_tool_python

from rag.config import EVAL_DIR, LANGUAGES, NOT_FOUND_DE, RESULTS_DIR, ROOT
from rag.notes import NOTES
from rag.present import CORRECTED

ANSWERS = RESULTS_DIR / "answer_cache_de.json"
KNOWN = {
    "Cyberresilienz", "RXSWIN", "Scope", "CSIRT", "ENISA", "Softwarekomponenten", "GitHub", "NIS", "Denial-of-Service",
}
# Wording that is correct grammar but reads like translated English, with what to write instead.
TRANSLATED = {
    r"\bin 20\d\d\b": "im Jahr 20..", r"\bmacht Sinn\b": "ist sinnvoll", r"\bam Ende des Tages\b": "letztlich",
    r"\brealisier\w+, dass\b": "erkennen, dass", r"\badressier\w+\b": "behandeln, regeln",
    r"\bnicht notwendigerweise\b": "nicht unbedingt", r"\bEs ist wichtig zu (?:beachten|wissen)\b": "weglassen",
    r"\bauf einer (?:jährlichen|täglichen) Basis\b": "jährlich, täglich", r"\bin Bezug zu\b": "in Bezug auf",
    r"\bCyber Resilience Act\b": "Cyberresilienz-Verordnung", r"\bFinen?\b": "Geldbuße",
    r"\bVulnerabilit\w+": "Schwachstelle",
    r"\blimitiert\b": "begrenzt", r"\bsupport\w*\b": "unterstützen",
}


# Sentences with a number in them are functions on the page: call them, so that they are checked whole.
LIST_WORDS = """
const { WORDS } = await import(process.argv[1]);
const { tag, title, common, reference, article, chapters, lawList, sameMeaning, ...rest } = WORDS.de;
const flat = (v) => typeof v === "string" ? [v] : typeof v === "function" ? [v(38, 60), v(38, 0)]
  : Array.isArray(v) ? v.flatMap(flat) : [];
console.log(JSON.stringify([...Object.values(rest).flatMap(flat), ...Object.values(chapters).flatMap(flat),
  ...lawList.flatMap(([name, about]) => [name, about])]));
"""


def page_texts() -> dict[str, str]:
    node = shutil.which("node")
    if not node:
        sys.exit("This check reads the page's wording with Node.js, which is not installed.")
    command = [node, "--input-type=module", "-e", LIST_WORDS, (ROOT / "web/words.js").as_uri()]
    listed = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)  # noqa: S603
    return {f"page: {text[:30]}": text for text in dict.fromkeys(listed)}


def texts() -> dict[str, str]:
    questions = json.loads(LANGUAGES["de"].queries.read_text(encoding="utf-8"))
    out = page_texts()
    out |= {q["id"]: q["question"] for kind in ("in_kb", "out_of_kb") for q in questions[kind]}
    out |= {"refusal": NOT_FOUND_DE, "corrected": CORRECTED["de"], **{k: v for k, v in NOTES.items() if "Artikel" in k}}
    reviews = json.loads((EVAL_DIR / "review.json").read_text(encoding="utf-8"))
    out |= {f"correction {key}": review["text"] for key, review in reviews["de"].items()}
    if ANSWERS.exists():
        records = json.loads(ANSWERS.read_text(encoding="utf-8"))
        out |= {f"answer {key}": re.sub(r"\s*\[[^\]]*\]", "", r["text"]) for key, r in records.items()}
    return out


def main() -> None:
    items, problems = texts(), 0
    joined, starts = "", []
    for text in items.values():  # one request for everything: each request costs about a second
        starts.append(len(joined))
        joined += f"{text}\n\n"
    names = list(items)
    with language_tool_python.LanguageTool("de-DE") as tool:
        for m in tool.check(joined):
            word = joined[m.offset : m.offset + m.error_length]
            # Texts from different places stand next to each other here, so repetition between them means nothing.
            if any(known in word for known in KNOWN) or "aufeinanderfolgende" in m.message:
                continue
            problems += 1
            name = names[bisect_right(starts, m.offset) - 1]
            print(f"{name}\n   {items[name]}\n   '{word}': {m.message} {m.replacements[:3]}")
    for name, text in items.items():
        for pattern, better in TRANSLATED.items():
            if found := re.search(pattern, text):
                problems += 1
                print(f"{name}\n   {text}\n   '{found[0]}' reads like translated English. Better: {better}")
    print(f"{len(items)} German texts checked, {problems} to look at")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
