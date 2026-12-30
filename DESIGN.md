# Design guide

Cool graphite, one muted cyan, two typefaces. Large serif, small sans, square edges, no decoration. The law is the content.

## Two rules

**Colour is the law.** On the start screen the coloured side names the three laws. In a reply it holds the paragraph that answers. When there is no answer, the colour leaves.

**Large type goes to words people need.** Law names, chapter names, headings and answers are set large. Article numbers are references, so they stay small.

## Colour

Defined once in `web/app.css` under `:root`.

| Token | Hex | Use |
| --- | --- | --- |
| `--ground` | `#0D1216` | Page |
| `--surface` | `#151C22` | The empty source field, a paragraph pointed out in its chapter |
| `--line` | `#2B363F` | Rules between articles |
| `--silver` | `#E6EBEE` | Text |
| `--muted` | `#97A4AE` | Secondary text |
| `--accent` | `#7FCCD8` | Citations and notes on the dark side |
| `--field` | `#8BB6C1` | The source field, found words |
| `--on-field` | `#071A20` | Text on the field |
| `--error` | `#FF8A7F` | Failed requests only |

## Type

- **Libre Bodoni** for the wordmark, law names, chapters and headings. It keeps the Bodoni shapes with thin strokes sturdy enough for a dark background; finer cuts disappear there.
- **Hanken Grotesk** for everything else. Body 17 px, nothing below 13 px.
- Uppercase only on controls of up to four words.

Both fonts are self-hosted in `web/fonts/` under the SIL Open Font License.

## Layout

- Seven columns of conversation, five of source. The source never changes place.
- Square corners, no shadows, no icons, no cards. Space does the grouping.
- The library shows one chapter at a time, grouped by law. A heading appears once, above its paragraphs. References between paragraphs are links.

## Motion

- One signature: the source field wipes up in 800 ms.
- The wordmark travels from the start screen to the corner in 640 ms where the browser supports view transitions.
- A chapter change is a 320 ms fade. `prefers-reduced-motion` turns all of it off.

## Words

- Plain first, legal second: "Fines and dates" for the chapters on penalties and entry into force.
- The page never says a product is compliant. It shows what the law says.
