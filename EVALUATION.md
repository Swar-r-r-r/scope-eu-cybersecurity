# Evaluation

Every answer is stored in `results/`, so all numbers here can be recomputed without API calls. All rounds are scored with the final scorer.

## Three rounds

| | Round 1 | Round 2 | Round 3 |
| --- | --- | --- | --- |
| Search | hybrid, English model | hybrid, multilingual model, second look | as round 2 |
| Language model | gpt-4o-mini | gpt-4o-mini | gpt-6-luna |
| Prompt | first version | the same | checks exclusions and conditions |
| Runs per question | 3 | 1 | 2 |
| Set 1, English / German | 75% / not built | 86% / 86% | 89% / 91% |
| Set 2, English / German | not written | 63% / 63% | 69% / 75% |
| Set 3, English / German | not written | not written | 90% / 80% |
| Refused, English / German | 100% / not built | 100% / 93% | 100% / 100% |

- Percentages are averages over all runs. The README counts the first run only, which is why German set 1 is 25 of 28 (89%) there and 91% here.
- Set 2 scored 63% when it was new, and set 3 scored 90% and 80%. Part of that gap can be easier questions, not a better system.
- Round 3 changed the model, the prompt and the reading note together, so the table does not show which of them helped.
- After round 3, one fix let the program recognise law names written out in full inside a citation. No answer was generated again. It changed four German results, one of them in set 3.
- `version` in `scripts/rebuild_and_eval.sh` counts 3, 4 and 5 for these rounds. 1 and 2 belonged to the earlier topic.

## Search

How often an expected paragraph is among the 6 that the language model gets to read. Measured offline before round 2, without the reading note. The setup was chosen by a fixed rule on set 1 only.

| Search setup | Set 1 EN | Set 1 DE | Set 2 EN | Set 2 DE |
| --- | --- | --- | --- | --- |
| all-MiniLM-L6-v2 (round 1) | 23 of 28 | English only | 7 of 16 | English only |
| multilingual-e5-small | 24 | 22 | 9 | 11 |
| multilingual-e5-small + second look | 24 | 25 | 13 | 11 |
| multilingual-e5-base | 25 | 22 | 9 | 12 |
| **multilingual-e5-base + second look** | **26** | **26** | **12** | **12** |

In the app itself, in round 3, it was 25 and 26 of 28 for set 1, 12 and 12 of 16 for set 2, and 9 and 8 of 10 for set 3.

The distance check that refuses off-topic questions before any model call caught 3 of 18 in English and 2 of 18 in German. The prompt refused the rest.

## Prompts

Round 1, set 1, 38 questions asked three times each, `gpt-4o-mini`. "Base" is the language model without the laws.

| Prompt | Correct | Facts right | Same verdict every time | Seconds |
| --- | --- | --- | --- | --- |
| zero_shot | 75.0% | 82.1% | 100% | 1.4 |
| few_shot | 75.0% | 82.1% | 100% | 1.3 |
| tot (tree of thought in one call) | 75.0% | 82.1% | 100% | 2.3 |
| zero_shot_basic | 71.4% | 81.0% | 100% | 1.3 |
| cot (chain of thought) | 32.1% | 78.6% | 84.2% | 2.0 |
| base | no sources | 27.4% | not comparable | not measured |

- All five prompts refused every question the laws don't answer. The base model was never told how to refuse, so it is not comparable there.
- Chain of thought scored low mostly because it cited in its reasoning, which is removed before scoring. That measures the output format used here, not the method.
- `few_shot` and `tot` tied with `zero_shot`, so the app uses the shorter one. The comparison was not repeated with the new language model.

## Chunks

| Method | Chunks | Paragraphs kept whole | Chunks that mix paragraphs |
| --- | --- | --- | --- |
| **By paragraph, up to 900 characters** | 797 | 93.4% | 0% |
| Recursive, 200 characters, 20 overlap | 1,686 | 39.0% | 2.4% |
| Recursive, 500, 50 | 710 | 80.5% | 19.3% |
| Recursive, 500, 150 | 761 | 80.5% | 21.9% |
| Recursive, 1000, 100 | 350 | 94.2% | 50.3% |

Recursive 1000/100 keeps slightly more paragraphs whole, but half of its chunks mix paragraphs, so a citation would no longer point to one rule.
