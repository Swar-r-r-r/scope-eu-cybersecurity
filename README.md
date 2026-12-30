# EIR assistant: cited answers over BIM requirements documents

A retrieval-augmented generation (RAG) system that answers questions about a construction project's Employer's Information Requirements (EIR) and cites the clause each answer comes from. If the documents don't contain the answer, it says so instead of guessing.

The documents are synthetic: a made-up EIR for a fictional project, "Spreeblick Office Campus". ISO 19650 is named as the standard the EIR refers to; none of its text is copied.

**Try it:** [swar-r-r-r.github.io/eir-assistant](https://swar-r-r-r.github.io/eir-assistant/). The online version replays the answers recorded in the evaluation, so it needs no server or API key. The full app answers new questions.

![The app: the question and a one-sentence answer on black, the clause it cites in full on green beside it](assets/demo.png)

## Why this problem

A project's requirements are private and differ from project to project, so a general language model cannot know them. On the 20 test questions the documents can answer, the plain model without retrieval stated the right facts in 13% of its answers, mostly where the question itself gives them away. With retrieval that rises to 95%, with the source cited. The harder part is the opposite case: a question about a project the documents don't cover must be refused, not answered with this project's rules.

## Results at a glance

- **Answers:** the best prompt answers 19 of 20 in-scope questions correctly, with the right source cited, and refuses all 6 out-of-scope questions, in three out of three runs. The one miss is a refusal, not a wrong answer.
- **Retrieval:** hybrid search (similarity plus keyword) puts the correct clause first for 90% of the questions and in the top 3 for 95%. Similarity alone manages 65% and 90%.
- **Chunking:** one chunk per clause keeps every clause intact. The best size-based setting keeps 97%, but its chunks mix several clauses, which makes citations vague.
- **Caveat:** several fixes were chosen after studying these same questions, so the numbers are not a held-out result. See [Limitations](#limitations).

## Three things that went wrong

**"Can I send the models to the client by email?"** failed twice, for different reasons. Similarity search did not retrieve the answering clause (EIR-2.4, which says email is not accepted as a delivery). Keyword search found it immediately, so I added hybrid retrieval that fuses both rankings. The model then still refused, because my prompt said to refuse when the context "does not state" the answer, and the clause is phrased as a rule. A short prompt rule fixed that.

**"What fire rating do doors need in the Munich airport project?"** was answered with the Spreeblick clause by the first version of the prompt, as if the documents covered Munich. That is the failure that matters most in practice: a confident answer about the wrong project. I added a rule limiting answers to the one project the documents cover.

**My evaluation said 100%, and that was wrong.** "How much detail is needed in early design?" was answered from the general guide although a project clause (EIR-3.1) sets the actual requirement, and the scorer accepted it. An adversarial review found this, a contradiction between two clauses, and several ways a wrong answer could pass. I corrected the documents, made the scorer stricter, told the model that project clauses outrank the guide, and measured everything again. The question now fails openly: retrieval does not find EIR-3.1, and the system says it has no answer. I left it that way instead of tuning for one question.

## How it works

```
PDF / HTML
  -> loaders (pypdf, BeautifulSoup)
  -> structure-aware chunking (one clause or section per chunk)
  -> all-MiniLM-L6-v2 embeddings (local)
  -> ChromaDB (cosine distance, citation metadata)
  -> search: similarity, MMR, BM25 or hybrid, top-k configurable
  -> distance gate (refuses clearly off-topic questions)
  -> prompt (5 strategies) -> gpt-4o-mini, or a local Ollama model
  -> answer with citations -> web app (FastAPI, plain HTML, CSS and JavaScript)
```

| Source | Type | Content |
| --- | --- | --- |
| `data/Spreeblick_EIR_Rev3.pdf` | PDF/A-2b, 3 pages | 34 clauses, EIR-1.1 to EIR-6.7 |
| `data/bim_eir_guide.html` | HTML | 8 sections, with navigation, sidebar and footer that the loader strips |

After chunking, the store holds 43 chunks: 35 from the PDF (34 clauses plus a front-matter chunk) and 8 from the HTML guide. `data/build_eir.py` regenerates the PDF.

## Setup

Python 3.11 or newer. Developed on Python 3.14.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then put your OpenAI key in .env
python -m rag.ingest      # build the vector store in chroma_db/
python app.py             # open http://127.0.0.1:7860
```

`python -m scripts.build_demo OUT_DIR` builds the static online version. `python -m scripts.lab` opens a second page on port 7861 where search method, prompt, k and distance cut-off can be changed. The app itself uses the best measured setting and shows none of this.

Embeddings run locally. Only answer generation calls a model API.

**Without an OpenAI key:** install [Ollama](https://ollama.com), run `ollama pull llama3.2`, then `pip install langchain-ollama` and set `LLM_PROVIDER=ollama` in `.env`. This path is implemented but I have not tested it end to end.

## Reproducing the measurements

```bash
python -m scripts.check_chunking       # chunking experiments -> results/chunking_experiments.json
python -m scripts.check_search         # compare the four search methods, no API calls
bash scripts/rebuild_and_eval.sh       # rebuild the store and repeat the full evaluation (about 470 model calls)
python -m pytest                       # unit tests, no API calls, no model download
```

`run_eval` caches every answer in `results/answer_cache.json`, so it can be stopped and resumed, and a rate limit never costs finished work. `scripts/` holds the other check scripts (`check_loaders`, `check_store`, `check_chain`, `check_one`, `check_misses`).

## Layout

| Path | Purpose |
| --- | --- |
| `data/` | The documents the system answers from, and the script that builds the PDF |
| `rag/` | Loaders, chunking, vector store, search, prompts, chain, evaluation |
| `eval/retrieval_queries.json` | 20 in-scope and 6 out-of-scope questions with gold chunk IDs and expected facts |
| `scripts/` | Scripts that run and measure each stage |
| `tests/` | Unit tests for loaders, chunking, search, scoring, prompts and the web app |
| `results/` | Output of the experiments |
| `app.py`, `web/` | The web app: a small FastAPI server and the page it serves |
| `scripts/lab.py` | Developer console with every retrieval and prompt setting |

## Design decisions

**Chunking follows document structure.** The PDF is split at clause boundaries (`EIR-3.2`) and the HTML at `h2` sections. Size-based splitting with `RecursiveCharacterTextSplitter` was tested at four settings and is kept as the baseline.

**Four retrieval methods.** Cosine similarity, maximal marginal relevance (MMR), BM25 keyword search and a hybrid that fuses the similarity and keyword rankings with reciprocal rank fusion. They are compared on hit@1, hit@3, hit@5 and mean reciprocal rank.

**Two layers of "I don't know".** A distance gate (`MAX_DISTANCE = 0.75`) refuses questions whose best match is too far away, before any model call. The prompt also tells the model to answer only from the retrieved text. Keyword and MMR search return no distance, so only the prompt layer applies to them. Hybrid search takes the distance of its closest chunk by similarity, so the gate still works. The gate is weak on its own: it refuses 2 of the 6 out-of-scope test questions, because the hard ones sit at distances of 0.48-0.68, inside the in-scope range of 0.36-0.68. The prompt does most of the work.

**The interface shows the cited source.** An answer sits next to the full text it cites. An answer without a citation is marked as such, and no clause is put beside it. Distances, methods and prompts stay in the developer console. When nothing in the documents answers, no clause is shown.

**Five prompt strategies.** `zero_shot_basic`, `zero_shot` (adds a scope rule, a rule for "can I" questions and priority of project clauses over the guide), `few_shot`, `cot` (chain of thought) and `tot` (tree of thought, approximated in one call).

**Loaders call `pypdf` and `beautifulsoup4` directly.** The `langchain_community` loaders are no longer actively maintained, and they were thin wrappers. The replacement produced identical chunks when it was introduced.

## Results

### Chunking

Share of source units (PDF clauses, HTML sections) that stay whole in one chunk.

| Document | Method | Setting (size/overlap) | Units kept whole |
| --- | --- | --- | --- |
| PDF | one chunk per clause | none | 100% |
| PDF | recursive | 200/20 | 55.9% |
| PDF | recursive | 500/50 | 85.3% |
| PDF | recursive | 500/150 | 94.1% |
| PDF | recursive | 1000/100 | 97.1% |
| HTML | one chunk per section | none | 100% |
| HTML | recursive | 200/20 | 0% |
| HTML | recursive | 500/50 | 0% |
| HTML | recursive | 500/150 | 0% |
| HTML | recursive | 1000/100 | 62.5% |

Recursive 1000/100 keeps most PDF clauses whole, but its chunks average 808 characters and often hold several clauses, which blurs what a citation points to.

### Retrieval

20 in-knowledge-base questions (16 paraphrased, 4 asking for an exact identifier), one gold chunk each.

| Method | hit@1 | hit@3 | hit@5 | MRR |
| --- | --- | --- | --- | --- |
| similarity | 65.0 | 90.0 | 95.0 | 0.760 |
| MMR | 65.0 | 80.0 | 80.0 | 0.725 |
| keyword (BM25) | 60.0 | 90.0 | 95.0 | 0.746 |
| hybrid | 90.0 | 95.0 | 95.0 | 0.917 |

The two methods fail on different questions, which is why fusing them helps. The question hybrid search still misses is "How much detail is needed in early design?".

### Answer quality

26 questions (20 in the documents, 6 outside), five prompts and the plain model without retrieval, three answers per question: 468 answers. Retrieval is hybrid search throughout. "Stable" is the share of questions with the same verdict in all three runs.

| Prompt | Facts right | Facts right and cited | Citations valid | Out-of-scope refused | Stable | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| zero_shot_basic (no scope or priority rule) | 90.0% | 90.0% | 100.0% | 100.0% | 100.0% | 1.3 |
| zero_shot | 95.0% | 95.0% | 100.0% | 100.0% | 100.0% | 1.5 |
| few_shot | 90.0% | 90.0% | 100.0% | 100.0% | 100.0% | 1.4 |
| cot (chain of thought) | 88.3% | 88.3% | 100.0% | 100.0% | 96.2% | 1.9 |
| tot (tree of thought, one call) | 85.0% | 85.0% | 100.0% | 100.0% | 88.5% | 2.2 |
| base model, no documents | 13.3% | not possible | not possible | 0.0% | 100.0% | not measured |

- **What counts as right.** The required facts must appear as whole words, known wrong phrasings must not, and a citation must point at a correct clause. The final `zero_shot` answers were also compared with the source text one by one: no unsupported statement was found.
- **Prompt complexity.** Plain `zero_shot` scored highest. Chain of thought and tree of thought were slower and less stable, and often repeated a property code from the question without explaining it. With 26 questions, gaps of a few points are within noise.
- **Scope.** In this round every prompt refused the Munich question, including the first one without the scope rule, so this table does not show the rule's effect. The wrong answer appeared in the first round, before the documents, chunks and prompt context were corrected.
- **Base model.** It cannot know a private document and cannot cite it, so it is compared on facts only. It also never refuses. Some of its general answers, such as which software exports IFC, are not wrong, so 0% refused does not mean it hallucinated each time.

## Limitations

- The documents are synthetic and small (43 chunks). Results show how the methods compare here, not how they would perform on a large real document set.
- The test questions were written during development with an AI assistant, and the hybrid search and several prompt rules were added after studying the questions they fix. A fairer test needs questions written by someone else, which is the next step.
- Chunking depends on how `pypdf` extracts the PDF text, and that output differs between releases (7.0.1 works, and 7.2.0 broke the clause detection). The version is pinned.
- Scoring is automatic: it looks for required facts, a few known wrong phrasings and a correct citation. It can miss an extra false claim in an otherwise right answer, so the final answers were also compared with the source.
- Model output varies between runs even at temperature 0, so the answer evaluation repeats each question and reports stability.
- With 26 questions, differences of two or three percentage points between prompts are within noise.
- The Ollama option is implemented but untested.

## Next steps

- Add held-out test questions written by a second person and report them separately.
- Add a third source type, a transcribed audio recording, to test retrieval across spoken and written text.
- Host the full app, with a spending limit, so visitors can ask new questions.

## How this was built

A solo project by Saif Dahab, vibe coded: I set the topic, the direction and the design, ran everything on my machine and decided what to change. An AI coding assistant wrote most of the code, the tests, the synthetic documents and this text.
