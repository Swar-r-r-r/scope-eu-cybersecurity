"""The laws file is complete and correct, and chunks keep rules readable and traceable."""

from __future__ import annotations

import pytest

from rag.chunking import compare_chunking, full_text, load_laws, split_laws
from rag.config import LAWS_PATH, MAX_CHUNK_CHARS

ENTRIES = load_laws(LAWS_PATH)
BY_ID = {e["id"]: e for e in ENTRIES}


def test_every_article_of_the_cyber_resilience_act_is_there() -> None:
    articles = {int(i.removeprefix("cra:").split(".")[0]) for i in BY_ID
                if i.startswith("cra:") and i[4].isdigit()}
    assert articles == set(range(1, 72))


@pytest.mark.parametrize(("uid", "words"), [
    ("cra:14.2", "within 24 hours"),
    ("cra:71.2", "11 December 2027"),
    ("cra:64.2", "EUR 15 000 000"),
    ("cra:annex-iii-ii.2", "Firewalls"),
    ("r155:6.7", "maximum of three years"),
    ("r155:annex-5-m10", "authenticity and integrity"),
    ("r156:7.2.2.1.1", "previous version"),
])
def test_known_rules_sit_under_their_own_number(uid: str, words: str) -> None:
    assert words in full_text(BY_ID[uid])


def test_official_corrections_are_applied() -> None:
    assert "from paragraphs 2 to 9" in full_text(BY_ID["cra:64.10"])
    assert "72." in full_text(BY_ID["cra:67"])


def test_ids_and_labels_are_unique_and_nothing_is_empty() -> None:
    assert len(BY_ID) == len(ENTRIES)
    assert len({e["label"] for e in ENTRIES}) == len(ENTRIES)
    assert all(full_text(e) and e["heading"] and e["chapter"] for e in ENTRIES)


def test_chunks_fit_the_embedding_model_and_name_their_paragraph() -> None:
    chunks = split_laws(ENTRIES)
    header = 160  # law, heading and label in front of the text
    assert all(len(c.page_content) <= MAX_CHUNK_CHARS + header for c in chunks)
    assert all(c.metadata["citation"] in c.page_content for c in chunks)
    assert {c.metadata["unit_id"] for c in chunks} == set(BY_ID)
    assert len({c.metadata["chunk_id"] for c in chunks}) == len(chunks)


def test_a_long_paragraph_is_cut_between_its_points_with_the_opening_repeated() -> None:
    parts = [c.page_content for c in split_laws([BY_ID["cra:14.2"]])]
    assert len(parts) > 1
    assert all("the manufacturer shall submit:" in part for part in parts)


def test_no_text_is_lost_when_a_paragraph_is_cut() -> None:
    for entry in ENTRIES:
        joined = " ".join(c.page_content for c in split_laws([entry]))
        assert set(full_text(entry).split()) <= set(joined.split())


def test_fixed_size_chunks_break_more_paragraphs() -> None:
    ours, small = compare_chunking(ENTRIES, [(200, 20)])
    assert ours["whole_pct"] > small["whole_pct"]
