"""List in-KB questions whose cached answer is missing an expected fact.

Reads results/answer_cache.json and eval/retrieval_queries.json. Makes no API calls.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "results" / "answer_cache.json"
QUERIES = ROOT / "eval" / "retrieval_queries.json"


def find_items(node: object) -> list[dict]:
    """Collect every dict that looks like a test question."""
    found: list[dict] = []
    if isinstance(node, dict):
        if "question" in node and "id" in node:
            found.append(node)
        else:
            for value in node.values():
                found.extend(find_items(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(find_items(value))
    return found


def answer_text(entry: object) -> str:
    """Return the answer text from a cache entry of unknown shape."""
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for key in ("text", "answer"):
            if isinstance(entry.get(key), str):
                return entry[key]
    return json.dumps(entry, ensure_ascii=False)


def missing_facts(text: str, facts: list[str]) -> list[str]:
    """Facts with no alternative ("a|b") present in the text."""
    low = text.lower()
    return [f for f in facts if not any(alt.lower() in low for alt in f.split("|"))]


def gold_ids(item: dict) -> list[str]:
    """Gold chunk IDs of a question, whatever the key is called."""
    for key, value in item.items():
        if "gold" in key.lower():
            return [value] if isinstance(value, str) else list(value)
    return []


def cited_ids(entry: object) -> list[str]:
    """Chunk IDs of the sources whose citation appears in the answer text."""
    if not isinstance(entry, dict):
        return []
    text = entry.get("text", "")
    return [s["chunk_id"] for s in entry.get("sources", []) if s.get("citation", "\x00") in text]


def main() -> None:
    items = {i["id"]: i for i in find_items(json.loads(QUERIES.read_text()))}
    cache = json.loads(CACHE.read_text())
    shown = 0
    checked = 0
    sample = next(iter(cache.items()), None)
    print("sample cache key  :", sample[0] if sample else None)
    print("sample cache entry:", str(sample[1])[:400] if sample else None)
    print("question ids known:", len(items))
    for key, entry in cache.items():
        prompt, qid, *_ = key.split("|")
        item = items.get(qid)
        if not item or not item.get("facts"):
            continue
        checked += 1
        text = answer_text(entry)
        miss = missing_facts(text, item["facts"])
        if miss:
            shown += 1
            print(f"\n[{prompt}] {qid}: {item['question']}")
            print(f"  expected facts : {item['facts']}")
            print(f"  missing        : {miss}")
            print(f"  answer         : {text[:600]}")
    print("\n--- citation check: cited chunk is not a gold chunk ---")
    bad = 0
    for key, entry in cache.items():
        prompt, qid, *_ = key.split("|")
        item = items.get(qid)
        if not item or not item.get("facts"):
            continue
        gold, cited = gold_ids(item), cited_ids(entry)
        if not set(gold) & set(cited):
            bad += 1
            print(f"[{prompt}] {qid}: {item['question']}")
            print(f"  gold  : {gold}\n  cited : {cited}")
            print(f"  answer: {answer_text(entry)[:500]}")
    print(f"{bad} answer(s) cite no gold chunk.")
    print(f"\nchecked {checked} cached answers; {shown} with missing facts.")


if __name__ == "__main__":
    main()
