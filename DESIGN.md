# Design guide

Black, one green, two typefaces. The interface borrows the restraint of fashion retail sites (large serif, small sans, square edges, no decoration) and uses it for a reference tool: the clause is the product.

## Two rules

**Green is the documents.** On the start screen the green side lists what they contain. In a reply it holds the clause that answers. When the documents hold no answer, the green leaves.

**Large type goes to words people need.** Chapter names, clause titles and answers are set large. Clause numbers are references, so they stay small.

## Colour

Defined once in `web/app.css` under `:root`.

| Token | Hex | Use |
| --- | --- | --- |
| `--black` | `#000000` | Page |
| `--surface` | `#0E120A` | The empty source field, a clause pointed out in its chapter |
| `--line` | `#2A3318` | Rules between clauses |
| `--bone` | `#EDEFE6` | Text |
| `--muted` | `#9AA088` | Secondary text |
| `--green` | `#ADD83D` | The source field, citations, found words |
| `--on-green` | `#0A0D05` | Text on green |
| `--error` | `#FF8A7F` | Failed requests only |

Never set green text on white. A refusal or an error always says so in words.

## Type

- **Bodoni Moda** for the wordmark, chapter names and clause titles. Below about 36 px set a lower optical size (`font-variation-settings: "opsz" 28`), otherwise the thin strokes disappear. Never for clause numbers at small sizes: 1.4 reads as 1.1.
- **Hanken Grotesk** for everything else. Body 17 px, nothing below 13 px.
- Uppercase only on controls of up to four words. Labels, captions and sentences stay in sentence case.

Both fonts are self-hosted in `web/fonts/` under the SIL Open Font License.

## Layout

- Seven columns of conversation, five of source. The source never changes place.
- Square corners, no shadows, no icons, no cards. Space does the grouping.
- The library shows one chapter at a time, index on the left, clauses in full on the right. Nothing has to be opened to be read.
- Every chapter ends with questions to ask about it, and every answer offers questions from the chapter it cites.

## Motion

- One signature: the source field wipes up in 800 ms.
- The wordmark travels from the start screen to the corner in 640 ms where the browser supports view transitions.
- A chapter change is a 320 ms fade. Everything else is faster. `prefers-reduced-motion` turns all of it off.

## Words

- Short and literal: Ask, Copy, Also checked, Show in chapter.
- No exclamation marks, no system terms. The page says "No answer found in these documents", not "distance gate".
