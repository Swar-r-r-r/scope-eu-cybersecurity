# Scope: which EU cybersecurity rules apply to my product?

Ask a question in your own words, in English or German. Scope answers from three real laws and shows the paragraph it used. If the laws don't contain the answer, it says so.

| Law | What it covers |
| --- | --- |
| [Cyber Resilience Act](https://eur-lex.europa.eu/eli/reg/2024/2847/oj/eng), Regulation (EU) 2024/2847 | Hardware and software sold in the EU that connects to a device or network |
| [UN Regulation 155](https://eur-lex.europa.eu/eli/reg/2025/5/oj/eng) | Cybersecurity of road vehicles |
| [UN Regulation 156](https://eur-lex.europa.eu/eli/reg/2021/388/oj/eng) | Software updates in vehicles |

Manufacturers have had to report exploited vulnerabilities since 11 September 2026. The whole Cyber Resilience Act applies from 11 December 2027.

**Try it:** [swar-r-r-r.github.io/scope-eu-cybersecurity](https://swar-r-r-r.github.io/scope-eu-cybersecurity/). The online version replays the 144 answers recorded in the evaluation, so it needs no server or API key. The full app answers new questions.

![The app: a question and its answer on the left, the paragraph of the law it cites in full on the right](assets/demo.png)

Not legal advice.

## Results

The last question set was written after every setting and rule was fixed, and asked once the system was final. That is the score to look at.

| Questions | English | German |
| --- | --- | --- |
| **Set 3: 10 unseen questions** | **9 of 10** | **8 of 10** |
| Set 2: 16 questions, unseen in round 2 only | 11 of 16 | 12 of 16 |
| Set 1: 28 questions, used to choose settings | 25 of 28 | 25 of 28 |
| Questions the laws don't answer, refused | 18 of 18 | 18 of 18 |

An answer counts as correct only if it states the required facts, contains no known wrong wording and cites a correct paragraph. Ten questions is a small sample: one answer moves that score by 10 points.

All 144 final answers were also compared with the law one by one, by the AI assistant. Most answers scored as wrong are refusals, or correct statements that cite a different paragraph than expected. Three are worse: both languages answer "Since when do companies have to report?" with the 24-hour deadline instead of the start date, and the German version says a parts list is not required when it is.

## What went wrong, and what I did about it

**The first version could not find the right paragraph.** It scored 75% on set 1. "What must a car do when a software update fails halfway?" got no answer, although UN Regulation 156 has a paragraph on exactly that. The search now collects 30 paragraphs, and a second small model reads each one together with the question and keeps the best 6.

**The second version said the Cyber Resilience Act applies to cars.** It does not. The score had gone up to 86%, and only reading the answers showed how bad this one was. Article 2(2) excludes cars, but only through the number of another regulation, so nothing in its text matched the question. That paragraph now carries a short reading note, marked as not being part of the law, and the prompt tells the model to look for exclusions.

**A list was missing.** Building the German version showed it. Both languages must contain the same 723 paragraphs, and while checking that I found that the list of critical products (Annex IV) had been dropped from the English file. A test now compares the two files.

**The language model was about to be switched off.** OpenAI ends `gpt-4o-mini` on 14 January 2027. Round 3 uses its suggested successor, `gpt-6-luna`.

## How it works

```
EUR-Lex files (HTML, PDF), English and German
  -> one entry per numbered paragraph, official corrections applied   scripts/prepare_laws.py
  -> chunks of up to 900 characters, each with law, heading and label  rag/chunking.py
  -> multilingual embeddings, stored in ChromaDB                       rag/vectorstore.py

Question
  -> hybrid search: embeddings + BM25 keywords, ranks fused            rag/search.py
  -> second look at 30 paragraphs by a cross-encoder, best 6 kept      rag/rerank.py
  -> off-topic questions refused by distance, without a model call     rag/chain.py
  -> language model gets the whole paragraphs and must cite each claim rag/prompts.py
  -> page shows the answer beside the paragraph it cites               app.py, web/
```

Search models run locally. Only the last step calls an API.

## Measurements

### Three rounds

| | Round 1 | Round 2 | Round 3 |
| --- | --- | --- | --- |
| Search | hybrid, English model | hybrid, multilingual model, second look | as round 2 |
| Language model | gpt-4o-mini | gpt-4o-mini | gpt-6-luna |
| Prompt | first version | the same | checks exclusions and conditions |
| Set 1, English / German | 75% / not built | 86% / 86% | 89% / 91% |
| Set 2, English / German | not written | 63% / 63% | 69% / 75% |
| Set 3, English / German | not written | not written | 90% / 80% |

Round 3 changed the model, the prompt and the reading note together, so the table does not show which of them helped. Each question was asked three times in round 1, once in round 2 and twice in round 3. All rounds are scored with the final, stricter scorer.

### Search

How often a correct paragraph is among the 6 that the language model gets to read. The setup was chosen by a fixed rule on set 1 only.

| Search setup | Set 1 EN | Set 1 DE | Set 2 EN | Set 2 DE |
| --- | --- | --- | --- | --- |
| all-MiniLM-L6-v2 (round 1) | 23 of 28 | English only | 7 of 16 | English only |
| multilingual-e5-small | 24 | 22 | 9 | 11 |
| multilingual-e5-small + second look | 24 | 25 | 13 | 11 |
| multilingual-e5-base | 25 | 22 | 9 | 12 |
| **multilingual-e5-base + second look** | **26** | **26** | **12** | **12** |

### Prompts

Round 1, set 1, 38 questions asked three times each. "Base" is the language model without the laws.

| Prompt | Correct | Trap questions refused | Same verdict every time | Seconds |
| --- | --- | --- | --- | --- |
| zero_shot | 75.0% | 100% | 100% | 1.4 |
| few_shot | 75.0% | 100% | 100% | 1.3 |
| tot (tree of thought in one call) | 75.0% | 100% | 100% | 2.3 |
| zero_shot_basic | 71.4% | 100% | 100% | 1.3 |
| cot (chain of thought) | 32.1% | 100% | 84.2% | 2.0 |
| base | facts right in 27.4%, no sources | 0% | 100% | not measured |

Chain of thought scored low mainly because only 44% of its answers cited their sources properly. Longer prompts did not beat the short one, so the app uses `zero_shot`.

### Chunks

| Method | Chunks | Paragraphs kept whole |
| --- | --- | --- |
| **By paragraph, up to 900 characters** | 797 | 93.4% |
| Recursive, 200 characters, 20 overlap | 1,686 | 39.0% |
| Recursive, 500, 50 | 710 | 80.5% |
| Recursive, 500, 150 | 761 | 80.5% |
| Recursive, 1000, 100 | 350 | 94.2% |

Recursive 1000/100 keeps slightly more paragraphs whole, but it mixes several paragraphs in one chunk, so a citation would no longer point to one rule.

## Run it

Python 3.11 or newer, developed on 3.14.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then put your OpenAI key in .env
python -m rag.ingest      # first run downloads the search models
python app.py             # open http://127.0.0.1:7860
```

| Command | What it does |
| --- | --- |
| `python -m pytest` | 83 tests, no API calls and no model download |
| `python -m scripts.compare_search` | Compares the search setups and saves the best one, no API calls |
| `python -m scripts.run_eval --lang de --max-calls 160` | Asks the test questions; answers are cached, so it can stop and resume |
| `python -m scripts.check_german` | Grammar and wording check of the German page and answers |
| `python -m scripts.lab` | Second page with every search and prompt setting |
| `bash scripts/get_laws.sh`, then `python -m scripts.prepare_laws` | Downloads the laws again and rebuilds `data/` |

With `LLM_PROVIDER=ollama` in `.env` the app uses a local model instead of OpenAI. I have not tested that path.

## Limits

- An AI assistant wrote the test questions. None come from people who work with these laws.
- Set 2 was used to find problems after round 2, so its round 3 score is no longer an unseen result.
- Scoring is automatic and strict about the cited paragraph. It can also miss a misleading sentence in an answer that otherwise passes, which is why the answers were read as well.
- After round 3, one fix let the program recognise law names written out in full inside a citation. No answer was generated again. It changed one of the 20 German set 3 results.
- Only 8 of the Cyber Resilience Act's recitals are included, the ones that explain its scope. The forms in the annexes of the UN Regulations are left out.
- One official correction (Article 67, a list number) was available in English only, so the German text still shows the old number.
- The laws are a snapshot of December 2026. Later changes are not picked up automatically.

## Sources

Law texts: © European Union, [eur-lex.europa.eu](https://eur-lex.europa.eu). Only the versions published in the Official Journal are authentic. The texts were split into paragraphs and official corrections were applied; nothing else was changed. Fonts: Libre Bodoni and Hanken Grotesk, SIL Open Font License.

## How this was built

A solo project by Saif Dahab, vibe coded: I set the topic, the direction and the design, ran everything on my machine and decided what to change. An AI coding assistant wrote most of the code, the tests, the test questions and this text.
