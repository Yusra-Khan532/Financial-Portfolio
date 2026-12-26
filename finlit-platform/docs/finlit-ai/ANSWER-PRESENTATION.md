# FinLit AI's answer presentation system (27 Dec 2026)

**The owner, 27 Dec 2026:** how an answer is represented is very important: not only values and data, but a particular way of presenting the
answer. Make a full system, and make it perfect. This is the top priority of the FinLit AI work, together with what the answer says
(`ANSWER-PIPELINE.md`, whose stage S6 this file replaces).

## 1. Why answers look weak today
In the member run of 24 Dec our answers scored about 1 of 5 on "visual" and 2 of 5 on "readable"; the other product's scored about 4 and 4 to 5.
Three causes, in order of weight:
1. **There is no answer format.** Every path sends plain text, and the page guesses the layout from it (a line becomes a bullet, "1. " a heading).
   A results answer, a comparison and a definition all come out as the same list.
2. **The parts exist but don't work together.** A table, a chart and follow-up chips each arrive by a separate road, and only some answers get them.
3. **Nobody measures the drawn answer.** The graders read text, so a table that is missing or cut off on a phone never costs a point.

## 2. The rule of the system
> **An answer is a document made of typed blocks. Code fills every figure, table and chart from what FinLit read. The writer (or our own
> composer) writes only the words around them.**

This makes answers look right, and makes them safer: a figure in a block can't be wrong by a slip of the writer, as the writer never types it.

## 3. The blocks (one closed list; nothing else may be drawn)
| Block | What it is | Limits |
|---|---|---|
| `verdict` | the direct answer to what was asked, in one or two sentences, with the weak side in the same breath | always first; at most 45 words |
| `scope` | what the figures are: company, period, basis (consolidated or standalone), as-of date | one line, always present when there are figures |
| `keyfigures` | 2 to 4 tiles: name, figure, change, and a few words on what it says | never a tile without a period |
| `table` | columns with a type (text, money, percent, multiple, date), a unit and a priority; a "What it means" column where it helps | 2 to 10 rows; at most 5 columns |
| `chart` | a series over time or a ranking, titled with its finding | 3 or more points; at most 3 series; one axis |
| `points` | a heading that states a finding, then 2 to 5 points: **claim**, its figure, what it means | no point that is only a figure |
| `twosides` | two lists side by side: went well / did not; strengths / risks; for / against | 2 to 4 points a side; both sides filled, or the empty one says why |
| `definition` | what a term is, in plain words; the formula in words; a worked example with round numbers marked as made up | at most 120 words |
| `timeline` | dated events: date, what happened, why it matters | 2 to 6, newest first |
| `quote` | the company's own words, with speaker, document, date and page | exact words only |
| `howtoread` | the method behind the answer, so the reader learns it | 2 to 4 sentences, from FinLit Learn or the Glossary |
| `watch` | the measures and the dated event that will show the next change | 1 to 3; never a price level |
| `nothold` | what the member asked that FinLit doesn't hold, and where it is published | never first unless it is the whole answer |
| `sources` | numbered; each figure's block points to its number; name, date, page, link | drawn as small numbers, full on tap |
| `followups` | 2 or 3 questions FinLit can answer | chips |

## 4. The answer types (which blocks, in which order)
| Type | Blocks after `verdict` and `scope` |
|---|---|
| Results of a quarter | keyfigures, table (this quarter, a year earlier, change, what it means), twosides, chart (8 quarters), howtoread, watch |
| Company overview | points (what it does), keyfigures, table (5 years), twosides, watch |
| How a business has changed | table (first year, latest, change), chart, points (3 drivers), twosides |
| Comparison | table (one column each; what it means), points (what stands out), howtoread, watch |
| Valuation | table (today, own 5-year median, high, low, peers), chart (multiple over time), points (why), howtoread |
| Sector | definition, table (segment, what it makes, listed companies), points (drivers), twosides, watch |
| Concept | definition, table (how to use it for each kind of company), howtoread, followups |
| Why a price or index moved | keyfigures, chart, points (dated reasons, each with its source), nothold |
| What happened lately | timeline, table (last quarter), watch |
| Ranking or screen | table (ranked; the method in `scope`), points (who stands out) |
| Dividend, ownership, history of one measure | table, chart, points |
| What management said | quote, table (company, date, what was said), points |
| "Should I buy?" | verdict that FinLit doesn't advise, then the valuation table, twosides, watch |
| How to use FinLit | numbered steps with the page link |
| One figure | verdict only, with its source; no other block unless asked |

The question's own parts win: "what went well and what did not" become the two headings. The size follows the question: a one-line question
gets one line, never a report. A block with nothing held behind it is left out; it is never padded.

## 5. How it is built
1. **Contract** (`ask/answerdoc.py`): the blocks as typed records, one `validate()`, one `to_text()` (for copy, share, history, memory, the graders
   and older pages) and the version number. The page checks the same contract again (`lib/answerDoc.ts`) and draws nothing invalid.
2. **Plan**: the type and its blocks from the question (`ask/blueprints.py`), before anything is written.
3. **Fill**: tables, tiles and charts from the evidence pack (`ask/companyblock.py` and the tools' own replies), each cell with its source number.
4. **Write**: the writer gets the filled blocks and returns only words, by block: verdict, "what it means" cells, claims, method, watch. It refers to
   a figure by its cell, never by typing it. Our composer writes the same fields when the writer is off or a line fails its check.
5. **Check**: each written line on its own (`ask/writercheck.py`); a line that fails is replaced by the composer's line, so the answer keeps its shape.
6. **Draw** (`components/answer/`): one component per block, FinLit's own tokens, light and dark, phone first. A block appears whole when it is ready;
   the verdict comes first. A stream cut short still leaves complete blocks.
7. **Every path uses it**: written answers, the composer, answer cards, Glossary and Learn answers, refusals. No path sends bare text any more.

## 6. How it must look
- The verdict is the largest text; everything under it is quieter. One serif line, then sans.
- **The pattern to match is `answer-look-sample.html`** (three answers: a bank's results, a comparison with a loss, a concept).
- On a phone a table stays a table: up to three figure columns beside the row's name, and "What it means" on its own full-width line under the row. Only a
  table of words (no figures) stacks, each cell under its column's name. Never a tall box per row, never a sideways scroll, never text cut with "…".
- A chart has its own phone drawing (fewer labels, the same text size), never the desktop one shrunk.
- Figures: Indian grouping, ₹ crore, one decimal for percentages, right-aligned, the same number of decimals in a column; a loss says "loss".
- Colour never carries the meaning alone: "+5.6%" and "−26.4%" have their signs, and up is not painted good where it isn't (costs, bad loans).
- No web address in the text, no repeated source, no glossary longer than the answer.
- Reads aloud in order; tables have headers; keyboard reaches each source and chip.

## 7. How "perfect" is measured
1. **Drawn, not read:** each answer is rendered at 390 px and 1280 px, light and dark. Fail on: a sideways scroll, a cut word, an empty block, a missing
   verdict, a table where the type needs one and there is none, a figure with no period or source.
2. **Side by side:** the owner's 35 questions, our drawn answer beside the notes on the other product's, scored on the same ten points by a reader who
   doesn't write the code. Bar: at least 4 of 5 on visual, readable, direct and explains, and 42 of 50 in all.
3. **Unseen:** a second set of questions that nobody who builds has seen, held by the coordinator. The bar is the same.
4. **The owner looks** at the drawn answers before the switch is turned on.

## 8. Open-source projects looked at (27 Dec 2026)
- **tool-ui** (MIT; its repository is archived) and **AI Elements** (Apache 2.0; its page says it is being retired) both need another styling system
  (Tailwind and shadcn) that FinLit doesn't use. Not installed.
- **Streamdown** (Apache 2.0) draws markdown text, which is the approach this system leaves behind. Not installed.
- **Ideas taken, written in our own code:** a checked schema per block; column priorities on a phone; a block drawn only when
  it is complete; source cards that show plain text when a link isn't safe.

## 8a. The 17 faults of the first audit (A14, the owner's 35 questions drawn 116 ways, 27 Dec 2026)
None of the 35 was free of faults. Most common: a source without a link (24), empty sections as filler (18), raw dates such as 2026-12-26 (15), the
answer not in the first line (11, and 8 more opening with "Here is what FinLit's own data shows"), tables stacked into tall cards on a phone (10), figures
in lines that belong in a table (9), the same source after every line (9). The blocks remove each of these by design; the new drawing is checked against
all 17.

## 9. Who does what
| Part | Owner |
|---|---|
| Contract, answer types, fill (sections 3 to 5.3) | the answer-format session |
| Drawing on the page, phone and desktop (5.6, 6) | A14 |
| Words by block, checks per line (5.4, 5.5) | WRITER |
| Composer's words by block | B7 |
| Cards, Glossary and Learn answers moved to blocks; the drawn-answer grader (7.1) | B3, OWN-AI |
| Unseen set, side by side, approval | the coordinator |

Order: contract and one type (results) drawn end to end first, then comparison, valuation, concept, company overview, then the rest. Behind the same
switch as the new answers (`ask_explain`), so members see nothing half-done.
