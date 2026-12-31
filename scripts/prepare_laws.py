"""Turn the downloaded laws into data/laws.json and data/laws_de.json: one entry per numbered paragraph.

Usage: bash scripts/get_laws.sh, then python -m scripts.prepare_laws   (needs: pip install pdfplumber)
Official corrections are applied. Both files hold the same paragraphs under the same ids, which main() checks.
The app only reads the two JSON files, so this runs again only when a law changes.
"""

from __future__ import annotations

import itertools
import json
import re
from collections import Counter
from dataclasses import dataclass

import pdfplumber
from bs4 import BeautifulSoup, Tag

from rag.config import DATA_DIR, LAWS_DE_PATH, LAWS_PATH

SOURCES = DATA_DIR / "laws"
SAME_START = 30  # two wordings of one mitigation share at least this many characters
SCOPE_RECITALS = (11, 12, 18, 19, 25, 26, 27, 29)
NUMBER_RE = re.compile(r"(?P<number>\d{1,2}(?:\.\d{1,2})*)\.?\s+(?P<text>\S.*)")


@dataclass(frozen=True)
class Language:
    """Everything that differs between the two official language versions."""

    laws: tuple[str, str, str]
    article: str  # label patterns: n = number, p = paragraph
    article_paragraph: str
    definition: str
    recital: str
    annex: str
    annex_point: str
    un_paragraph: str
    threat: str
    mitigation: str
    groups: tuple[str, str, str, str, str]  # chapter, recitals, annexes, regulation, annex 5
    scope_heading: str
    threats_heading: str
    titles: tuple[str, ...]  # headings the source prints in capitals, in normal case
    part: str  # how a part of an annex opens
    point: str  # list markers inside running text
    point_break: str  # what may stand before a marker
    sentence_end: str  # a numbered line that ends otherwise is a heading
    # Official corrigenda: (paragraph, wrong text, right text, source file)
    corrections: tuple[tuple[str, str, str, str], ...]


EN = Language(
    laws=("Cyber Resilience Act", "UN Regulation 155", "UN Regulation 156"),
    article="CRA Article {n}", article_paragraph="CRA Article {n}({p})", definition="CRA Article 3({n})",
    recital="CRA Recital {n}", annex="CRA Annex {n}", annex_point="{base}({p})",
    un_paragraph="{law} paragraph {n}", threat="R155 Annex 5 threat {n}", mitigation="R155 Annex 5 mitigation {n}",
    groups=("Chapter", "Recitals", "Annexes", "Regulation", "Annex 5"),
    scope_heading="Scope explained", threats_heading="Threats to vehicles and mitigations",
    titles=("EU declaration of conformity", "Simplified EU declaration of conformity"),
    part=r"(?:Part|Class) [IVX]+", point=r"\([a-z]\)", point_break=r"(?:[:;]|; or|; and)$",
    sentence_end=r"[.;:]$|if needed$|; (?:or|and)$",
    corrections=(
        ("cra:64.10", "from paragraphs 3 to 9", "from paragraphs 2 to 9", "cra_fix_2025_07.html"),
        ("cra:67", "69. Regulation (EU) 2024/2847", "72. Regulation (EU) 2024/2847", "cra_fix_2025_10.html"),
    ),
)
DE = Language(
    laws=("Cyberresilienz-Verordnung", "UN-Regelung Nr. 155", "UN-Regelung Nr. 156"),
    article="CRA Artikel {n}", article_paragraph="CRA Artikel {n} Absatz {p}", definition="CRA Artikel 3 Nummer {n}",
    recital="CRA Erwägungsgrund {n}", annex="CRA Anhang {n}", annex_point="{base} Nummer {p}",
    un_paragraph="{law} Nummer {n}", threat="R155 Anhang 5 Bedrohung {n}", mitigation="R155 Anhang 5 Maßnahme {n}",
    groups=("Kapitel", "Erwägungsgründe", "Anhänge", "Regelung", "Anhang 5"),
    scope_heading="Anwendungsbereich erläutert", threats_heading="Bedrohungen für Fahrzeuge und Minderungsmaßnahmen",
    titles=(
        "Grundlegende Cybersecurityanforderungen", "Informationen und Anleitungen für den Nutzer",
        "Wichtige Produkte mit digitalen Elementen", "Kritische Produkte mit digitalen Elementen",
        "EU-Konformitätserklärung", "Vereinfachte EU-Konformitätserklärung", "Inhalt der technischen Dokumentation",
        "Anwendungsbereich", "Begriffsbestimmungen", "Antrag auf Genehmigung", "Kennzeichnung", "Genehmigung",
        "Konformitätsbescheinigung für das Softwareaktualisierungsmanagementsystem", "Vorschriften",
        "Allgemeine Vorschriften", "Änderung des Fahrzeugtyps und Erweiterung der Typgenehmigung",
        "Übereinstimmung der Produktion", "Massnahmen bei Abweichungen der Produktion",
        "Endgültige Einstellung der Produktion",
        ("Namen und Anschriften der technischen Dienste, die die Prüfung für die Genehmigung durchführen, "
         "und der Typgenehmigungsbehörden"),
    ),
    part=r"(?:Teil|Klasse) [IVX]+", point=r"[a-z]\)", point_break=r"(?<!Buchstabe)(?<!Buchstaben)$",
    sentence_end=r"[.,;:]$| (?:oder|und|aus|dann)$",
    corrections=(
        ("cra:13.8", "während der erwarteten Produktlebensdauer und des Unterstützungszeitraums",
         "während des Unterstützungszeitraums", "cra_fix_2025_07_de.html"),
        ("cra:64.10", "von den Absätzen 3 bis 9", "von den Absätzen 2 bis 9", "cra_fix_2025_07_de.html"),
    ),
)


def clean(text: str) -> str:
    text = " ".join(text.replace("\xa0", " ").split())
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\(\s+", "(", text))


def read_html(name: str) -> BeautifulSoup:
    soup = BeautifulSoup((SOURCES / name).read_text(encoding="utf-8"), "lxml")
    for note in soup.select("a:has(.oj-note-tag), p.oj-note"):  # footnote marks and footnotes
        note.decompose()
    return soup


def cell_text(cell: Tag) -> str:
    """A cell's own text followed by its nested list points: 'intro (a) first point (b) second point'."""
    if not cell.find(["table", "p", "div"]):
        return clean(cell.get_text())
    spans = [clean(span.get_text()) for span in cell.find_all("span", recursive=False)]
    return " ".join([*spans, *(" ".join(part for part in block if part) for block in blocks(cell))]).strip()


def table_rows(table: Tag) -> list[list[str]]:
    rows = []
    for row in table.find_all("tr"):
        cells = [c for c in row.find_all("td", recursive=False) if clean(c.get_text())]
        if not cells or row.find_parent("table") is not table:
            continue
        if len(cells) == 2:  # noqa: PLR2004  (marker and text)
            rows.append([clean(cells[0].get_text()), cell_text(cells[1])])
        else:  # quoted wording, or a row of a real table
            rows.append(["", " | ".join(cell_text(cell) or clean(cell.get_text()) for cell in cells)])
    return rows


def blocks(node: Tag) -> list[list[str]]:
    """Paragraphs and list points in reading order, as [marker, text]. Nested points join their parent's text."""
    found: list[list[str]] = []
    for child in node.find_all(["p", "table", "div"], recursive=False):
        if child.name == "p":
            found.append(["", clean(child.get_text())])
        elif child.name == "div":
            found += blocks(child)
        else:
            found += table_rows(child)
    return [block for block in found if block[1]]


def title(text: str, lang: Language) -> str:
    known = {t.lower(): t for t in lang.titles}
    if text.lower() in known:
        return known[text.lower()]
    return text if lang is DE and not text.isupper() else text.capitalize()


def entry(uid: str, law: str, label: str, heading: str, group: str, parts: list[list[str]]) -> dict:  # noqa: PLR0913, PLR0917
    """`text` opens the paragraph, `points` are its list items, `end` is anything after the list."""
    first = next((i for i, (marker, _) in enumerate(parts) if marker), len(parts))
    last = max((i for i, (marker, _) in enumerate(parts) if marker), default=len(parts))
    points: list[list[str]] = []
    for marker, text in parts[first : last + 1]:
        if marker or not points:
            points.append([marker, text])
        else:
            points[-1][1] += f" {text}"
    return {
        "id": uid, "law": law, "label": label, "heading": heading, "group": group,
        "text": " ".join(text for _, text in parts[:first]),
        "points": points,
        "end": " ".join(text for _, text in parts[last + 1 :]),
    }


def cra_articles(soup: BeautifulSoup, lang: Language) -> list[dict]:
    entries = []
    for article in soup.find_all(id=re.compile(r"^art_\d+$")):
        number = article["id"].removeprefix("art_")
        heading = clean(article.find(class_="oj-sti-art").get_text())
        chapter = article.find_parent(id=re.compile(r"^cpt_[IVX]+$"))["id"].removeprefix("cpt_")
        for title in article.select(".oj-ti-art, .eli-title"):
            title.decompose()
        group = f"{lang.groups[0]} {chapter}"
        numbered = article.find_all("div", id=re.compile(r"^\d{3}\.\d{3}$"), recursive=False)
        for position, paragraph in enumerate(numbered, start=1):
            parts = blocks(paragraph)
            parts[0][1] = re.sub(rf"^\(?{position}[.)]\s*", "", parts[0][1])
            label = lang.article_paragraph.format(n=number, p=position)
            entries.append(entry(f"cra:{number}.{position}", lang.laws[0], label, heading, group, parts))
        if numbered:
            continue
        parts = blocks(article)
        if number == "3":  # one entry per definition, so each can be cited on its own
            entries += [entry(f"cra:3.{m.strip('().')}", lang.laws[0], lang.definition.format(n=m.strip("().")),
                              heading, group, [["", text]]) for m, text in parts if m]
        else:
            entries.append(entry(f"cra:{number}", lang.laws[0], lang.article.format(n=number), heading, group, parts))
    return entries


def cra_recitals(soup: BeautifulSoup, lang: Language) -> list[dict]:
    """Only the recitals that explain scope in words. Article 2 itself names excluded laws by number alone."""
    entries = []
    for number in SCOPE_RECITALS:
        parts = [block[1] for block in blocks(soup.find(id=f"rct_{number}"))]
        text = re.sub(rf"^\({number}\)\s*", "", " ".join(parts))
        entries.append(entry(f"cra:recital-{number}", lang.laws[0], lang.recital.format(n=number),
                             lang.scope_heading, lang.groups[1], [["", text]]))
    return entries


def split_points(text: str, lang: Language) -> list[list[str]]:
    """'intro: (a) first; (b) second' -> [['', 'intro:'], ['(a)', 'first;'], ['(b)', 'second']]."""
    parts, start, expected = [["", ""]], 0, "a"
    for found in re.finditer(rf"(?:^|(?<= )){lang.point} ", text):
        marker = found[0].strip()
        letter, before = marker.strip("()"), text[start : found.start()].rstrip()
        # A list opens with a and runs in order; "point (b)" inside a sentence is a reference.
        if letter not in {"a", expected} or (before and not re.search(lang.point_break, before)):
            continue
        parts[-1][1] = before
        parts.append([marker, ""])
        start, expected = found.end(), chr(ord(letter) + 1)
    parts[-1][1] = text[start:]
    return [part for part in parts if part[1]]


def cra_annexes(soup: BeautifulSoup, lang: Language) -> list[dict]:
    entries = []
    for annex in soup.find_all(id=re.compile(r"^anx_[IVX]+$")):
        name = annex["id"].removeprefix("anx_")
        titles = [clean(p.get_text()) for p in annex.select(".oj-doc-ti")]
        heading = title(titles[1], lang) if len(titles) > 1 else ""
        part, intro, count = "", "", 0
        waiting = ""
        for marker, text in blocks(annex):
            if text in titles:
                continue
            if re.fullmatch(r"\d{1,2}\.", text):  # Annex IV prints the number and its text as two paragraphs
                waiting = text
                continue
            marker, waiting = marker or waiting, ""  # noqa: PLW2901
            new_part = re.match(lang.part, text)
            if new_part and not marker:
                part, intro, count = new_part[0], "", 0
                continue
            number = marker.strip("().")
            base = f"cra:annex-{name}".lower() + (f"-{part.split()[1].lower()}" if part else "")
            label = lang.annex.format(n=name) + (f" {part}" if part else "")
            if number.isdigit():
                count += 1
                entries.append(entry(f"{base}.{number}", lang.laws[0], lang.annex_point.format(base=label, p=number),
                                     heading, lang.groups[2], split_points(text, lang)))
                entries[-1]["lead"] = intro
            elif entries and count:
                entries[-1]["text"] += f" {marker} {text}".replace("  ", " ")
            else:
                intro = f"{intro} {text}".strip()
        if name == "VI":
            entries.append(entry("cra:annex-vi", lang.laws[0], label, heading, lang.groups[2], [["", intro]]))
    return entries


def numbered_lines(lines: list[str], prefix: str, law: str, lang: Language) -> list[dict]:
    """UN Regulations: every paragraph opens with its own number ('7.2.2.1. The vehicle manufacturer shall ...')."""
    entries: list[dict] = []
    headings: dict[str, str] = {}
    section, last, buffer, number = "", (0,), [], ""

    def flush() -> None:
        if not number or not buffer:
            return
        text = clean(" ".join(buffer).replace("- organ", "-organ"))
        if not re.search(lang.sentence_end, text):
            headings[number] = text  # "7.2. Requirements for the Cyber Security Management System"
            return
        above = [headings[n] for n in headings if number.startswith(f"{n}.")]
        heading = above[-1] if above else section
        entries.append(entry(f"{prefix}:{number}", law, lang.un_paragraph.format(law=prefix.upper(), n=number), heading,
                             lang.groups[3], split_points(text, lang)))

    for line in lines:
        match = NUMBER_RE.fullmatch(line)
        key = tuple(int(n) for n in match["number"].split(".")) if match else ()
        in_order = bool(match) and key > last and key[0] - last[0] in (0, 1)
        starts = in_order and (len(key) > 1 or match["text"][0].isupper())
        if starts:
            flush()
            last, buffer = key, []
            if len(key) == 1:
                section, number = title(clean(match["text"]), lang), ""
            else:
                number, buffer = match["number"], [match["text"]]
        elif number:
            buffer.append(line)
    flush()
    return entries


def un_lines(soup: BeautifulSoup) -> list[str]:
    """The numbered sections 1 to 12 of a UN Regulation published as a web page."""
    lines: list[str] = []
    for heading in soup.select("p.oj-ti-grseq-1"):
        if not NUMBER_RE.fullmatch(clean(heading.get_text())):
            continue
        lines.append(clean(heading.get_text()))
        for element in heading.find_next_siblings():
            if "oj-ti-grseq-1" in element.get("class", []) or "oj-doc-ti" in element.get("class", []):
                break
            if element.name == "table":
                lines += [" ".join(block) for block in table_rows(element)]
            elif text := clean(element.get_text()):
                lines.append(text)
        if lines[-1].startswith("12."):
            break
    return lines


def r155_pdf() -> list[dict]:
    lines: list[str] = []
    with pdfplumber.open(SOURCES / "r155.pdf") as pdf:
        for page in pdf.pages[1:]:  # page 1 is the title and contents
            text = page.extract_text()
            if "ANNEX 1" in text.splitlines():
                break
            for raw in text.splitlines():
                line = raw.strip()
                if re.match(r"\(\d{1,2}\) ", line):
                    break  # footnotes close the page
                if line != "EN" and not line.startswith("OJ L, 10.1.2025") and "ELI: " not in line:
                    # footnote marks go
                    lines.append(re.sub(r" ?\(\d\)(?=[ .;,]|$)|(?<=[,y])\(\d\)(?=[a-z])", " ", line).strip())
        return [*numbered_lines(lines, "r155", EN.laws[1], EN), *r155_annex(pdf_rows(pdf), EN)]


def pdf_rows(pdf: pdfplumber.PDF) -> list[list[str]]:
    # The tables have no outer border, so their left and right edges are given in points.
    settings = {"explicit_vertical_lines": [68, 94, 527.5], "intersection_tolerance": 12}
    return [[clean(re.sub(r"-\n(?=[a-z])", "", cell)) for cell in row if cell]
            for page in pdf.pages for table in page.extract_tables(settings) for row in table]


def html_rows(soup: BeautifulSoup) -> list[list[str]]:
    return [[clean(cell.get_text(" ")) for cell in row.find_all("td", recursive=False) if clean(cell.get_text())]
            for row in soup.select("table.oj-table tr")]


def r155_annex(rows: list[list[str]], lang: Language) -> list[dict]:
    """Annex 5: threats from table A1, mitigations from tables B and C, each once."""
    threats: dict[str, str] = {}
    mitigations: dict[str, list[str]] = {}
    for cells in rows:
        for cell, text in itertools.pairwise(cells):
            if re.fullmatch(r"\d{1,2}\.\d", cell):
                threats.setdefault(cell, text)  # part A comes first and has the full wording
            names = re.findall(r"M\d{1,2}", cell) if re.fullmatch(r"(?:M\d{1,2} ?)+", cell) else []
            if not names:
                continue
            for name in names[:-1]:  # one cell can hold two mitigations; the first is known by then
                text = text.replace(mitigations[name][0], "", 1).strip()  # noqa: PLW2901
            known = mitigations.setdefault(names[-1], [])
            # The same mitigation is worded slightly longer in some rows: keep every distinct sentence.
            known += [s for s in (part.strip(" .") for part in re.split(r"\.\s+(?=[A-Z])", text))
                      if s and not any(s[:SAME_START] == other[:SAME_START] for other in known)]
    law, group = lang.laws[1], lang.groups[4]
    out = [entry(f"r155:annex-5-{ref}", law, lang.threat.format(n=ref), lang.threats_heading, group, [["", text]])
           for ref, text in sorted(threats.items(), key=lambda t: [int(n) for n in t[0].split(".")])]
    out += [entry(f"r155:annex-5-{ref.lower()}", law, lang.mitigation.format(n=ref), lang.threats_heading, group,
                  [["", ". ".join(sentences) + "."]])
            for ref, sentences in sorted(mitigations.items(), key=lambda t: int(t[0][1:]))]
    return out


CRA_CHAPTERS = [  # last article of each part, in the page's own plain words
    (2, "What is covered"), (3, "Definitions"), (12, "What is covered"), (17, "Duties of manufacturers"),
    (26, "Importers, sellers and open source"), (34, "Conformity and CE marking"), (51, "Testing bodies"),
    (60, "Market checks"), (71, "Fines and dates"),
]
CRA_MOVED = {  # articles whose subject belongs to another chapter than their neighbours
    6: "Security requirements", 7: "Important and critical products", 8: "Important and critical products",
    9: "Fines and dates", 10: "Fines and dates", 26: "Fines and dates",
}
CRA_ANNEX_CHAPTERS = {
    "i": "Security requirements", "ii": "Security requirements", "iii": "Important and critical products",
    "iv": "Important and critical products",
}


def chapter_of(e: dict) -> str:
    law, _, rest = e["id"].partition(":")
    if law == "r155":
        return "Threats and defences" if rest.startswith("annex") else "Vehicle cybersecurity"
    if law == "r156":
        return "Vehicle software updates"
    if rest.startswith("recital"):
        return "What is covered"
    if rest.startswith("annex"):
        return CRA_ANNEX_CHAPTERS.get(re.split(r"[-.]", rest)[1], "Declarations and files")
    article = int(rest.split(".")[0])
    if article in CRA_MOVED:
        return CRA_MOVED[article]
    return next(name for last, name in CRA_CHAPTERS if article <= last)


def correct(entries: list[dict], lang: Language) -> None:
    by_id = {e["id"]: e for e in entries}
    for uid, wrong, right, source in lang.corrections:
        official = clean(read_html(source).get_text())
        if wrong not in official or right not in official:
            msg = f"{source} does not contain the correction for {uid}"
            raise ValueError(msg)
        marker = (f"\u2018{wrong[:3]}", f"\u2018{right[:3]}") if wrong[:2].isdigit() else ("", "")
        changed = json.dumps(by_id[uid], ensure_ascii=False).replace(wrong, right).replace(*marker)
        if changed == json.dumps(by_id[uid], ensure_ascii=False):
            msg = f"{uid}: text to correct not found"
            raise ValueError(msg)
        by_id[uid].update(json.loads(changed), corrected=True)


def finish(entries: list[dict], lang: Language) -> list[dict]:
    entries = [e for e in entries if e["text"] or e["points"]]
    correct(entries, lang)
    for e in entries:
        e["chapter"] = chapter_of(e)
    repeated = [uid for uid, n in Counter(e["id"] for e in entries).items() if n > 1]
    if repeated:
        msg = f"Repeated ids: {repeated}"
        raise ValueError(msg)
    return entries


def cra(name: str, lang: Language) -> list[dict]:
    soup = read_html(name)
    return [*cra_articles(soup, lang), *cra_recitals(soup, lang), *cra_annexes(soup, lang)]


def main() -> None:
    english = finish([*cra("cra.html", EN), *r155_pdf(),
                      *numbered_lines(un_lines(read_html("r156.html")), "r156", EN.laws[2], EN)], EN)
    soup = read_html("r155_de.html")
    german = finish([*cra("cra_de.html", DE), *numbered_lines(un_lines(soup), "r155", DE.laws[1], DE),
                     *r155_annex(html_rows(soup), DE),
                     *numbered_lines(un_lines(read_html("r156_de.html")), "r156", DE.laws[2], DE)], DE)
    ids, ids_de = [e["id"] for e in english], [e["id"] for e in german]
    if ids != ids_de:
        only = sorted(set(ids) - set(ids_de)), sorted(set(ids_de) - set(ids))
        msg = f"Paragraphs only in English: {only[0]}\nParagraphs only in German: {only[1]}"
        raise ValueError(msg)
    for path, entries in ((LAWS_PATH, english), (LAWS_DE_PATH, german)):
        path.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")
        print(path.name, Counter(e["law"] for e in entries))


if __name__ == "__main__":
    main()
