# Scope: which EU cybersecurity rules apply to my product?

Ask a question in English or German. Scope answers from three laws and shows the paragraph it used. If it finds no answer in them, it says so.

| Law | What it covers |
| --- | --- |
| [Cyber Resilience Act](https://eur-lex.europa.eu/eli/reg/2024/2847/oj/eng), Regulation (EU) 2024/2847 | Most hardware and software on the EU market that can connect to a device or network. Cars and medical devices are excluded |
| [UN Regulation 155](https://eur-lex.europa.eu/eli/reg/2025/5/oj/eng) | Cybersecurity of road vehicles |
| [UN Regulation 156](https://eur-lex.europa.eu/eli/reg/2021/388/oj/eng) | Software updates in vehicles |

Manufacturers have had to report actively exploited vulnerabilities since 11 September 2026. The whole Cyber Resilience Act applies from 11 December 2027.

**Try it:** [swar-r-r-r.github.io/scope-eu-cybersecurity](https://swar-r-r-r.github.io/scope-eu-cybersecurity/). The online version replays the 144 answers recorded in the evaluation, so it needs no server or API key. The full app answers new questions.

![The app: a question and its answer on the left, the paragraph of the law it cites in full on the right](assets/demo.png)

**How this was built:** a solo project by Saif Dahab, vibe coded. I set the topic, the direction and the design, ran everything on my machine and decided what to change. An AI coding assistant wrote most of the code, the tests, the test questions and this text. The first version answered from invented building documents; I replaced them with laws that anyone can check, and asked for the German version to be written as German, not translated.

Not legal advice.

## Results

| Questions, first run of round 3 | English | German |
| --- | --- | --- |
| **Set 3: 10 questions written after the last change to rules and settings** | **9 of 10** | **8 of 10** |
| Set 2: 16 questions, used to find problems after round 2 | 11 of 16 | 12 of 16 |
| Set 1: 28 questions, used to choose settings | 25 of 28 | 25 of 28 |
| Questions the laws don't answer, refused | 18 of 18 | 18 of 18 |

An answer counts as correct if it states the required facts, contains no known wrong wording and cites an expected paragraph.

**How far to trust this.** Ten questions is a small sample: 9 of 10 fits a true rate anywhere from about 60% to 98%. The AI assistant that helped build the system also wrote the questions, and all three rounds went into the repository in one commit, so the git history does not prove the order.

**What the score misses.** The AI assistant also read the 144 answers against the law; no lawyer checked them. At least ten are misleading. Both languages answer "Since when do companies have to report?" with the 24-hour deadline instead of the date. Both say "yes" to "Does my device need a serial number?", although a batch number is enough, and the scorer passed them. The German version says a parts list is not required when it is. Others leave out a condition. The online version shows a correction under these and other incomplete answers, from [`eval/review.json`](eval/review.json).

## What went wrong, and what I did about it

**The first version could not find the right paragraph.** It scored 75% on set 1. "What must a car do when a software update fails halfway?" got no answer, although UN Regulation 156 has a paragraph on it. The search now collects 30 paragraphs, and a second small model reads each one together with the question and keeps the best 6.

**That improvement broke an answer that had been right.** Round 1 correctly said that the Cyber Resilience Act does not apply to cars. In round 2 the new search pushed Article 2(2) out of the six paragraphs, the model misread Recital 27, and the answer became "yes" while the score rose to 86%. Article 2(2) excludes cars only through the number of another regulation, so it now carries a short reading note, marked as not being part of the law. The prompt also tells the model to look for exclusions.

**A list was missing.** Both languages must contain the same 723 paragraphs. Checking that showed that the list of critical products (Annex IV) had been dropped from the English file. A test now compares the two files.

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
  -> some clearly off-topic questions refused without a model call     rag/chain.py
  -> language model gets the whole paragraphs and must cite each claim rag/prompts.py
  -> page shows the answer beside the paragraph it cites               app.py, web/
```

Search models run locally. Only the language model is called over an API.

All measurements, including the comparison of search models, prompts and chunk sizes: [EVALUATION.md](EVALUATION.md).

## Run it

Python 3.11 or newer, developed on 3.14.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then put your OpenAI key in .env
python -m rag.ingest      # first run downloads the search models
python app.py             # open http://127.0.0.1:7860
```

| Command | What it does | Also needs |
| --- | --- | --- |
| `python -m pytest` | 85 tests, no API calls and no model download | `pip install pytest httpx` |
| `python -m scripts.run_eval --lang de --report` | Scores the recorded answers again, no API calls | |
| `python -m scripts.compare_search` | Compares the search setups and saves the best one, no API calls | |
| `python -m scripts.lab` | Second page with every search and prompt setting | |
| `python -m scripts.check_german` | Grammar and wording check of the German page and answers | Java, Node.js, `pip install language_tool_python` |
| `bash scripts/get_laws.sh`, then `python -m scripts.prepare_laws` | Downloads the laws again and rebuilds `data/` | `pip install pdfplumber beautifulsoup4 lxml` |

With `LLM_PROVIDER=ollama` in `.env` the app uses a local model instead of OpenAI. I have not tested that path.

## Limits

- None of the test questions come from people who work with these laws.
- Scoring is automatic and strict about the cited paragraph. One set 3 answer that failed in both languages (protecting update files) cites two other paragraphs that also answer the question.
- Some expected facts are loose: a wrong answer that contains the right word and cites the right paragraph can pass.
- Only 8 of the Cyber Resilience Act's recitals are included, the ones that explain its scope. The forms in the annexes of the UN Regulations are left out.
- Later acts are not part of the text. One matters for the scope: [Delegated Regulation (EU) 2025/1535](https://eur-lex.europa.eu/eli/reg_del/2025/1535/oj/eng) also excludes motorcycles and similar vehicles. A reading note at Article 2(5) says so. The notes at Article 2(3), 2(4) and 2(5) were changed or added after round 3. The search and the model read them, so the published code differs slightly from the measured system, and the questions were not asked again.
- One official correction (Article 67, a list number) was found in English only, so the German text still shows the old number.

## Sources

Law texts: © European Union, [eur-lex.europa.eu](https://eur-lex.europa.eu). Only the versions published in the Official Journal are authentic. The texts were split into paragraphs and official corrections were applied; nothing else was changed. Fonts: Libre Bodoni and Hanken Grotesk, SIL Open Font License.
