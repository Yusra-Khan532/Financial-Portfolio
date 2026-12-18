# FinLit "News & filings" page — Developer pack

Final merged page: **News & filings + News sentiment** in one screen. Light mode (cream, same as the screener pages) is the default; dark mode is built in.

Live design (view only): https://claude.ai/artifact/NBVisj2sQ6s4G3EzedG83p
Pack date: 17 Dec 2026

## What is in this zip

| Path | What it is |
|---|---|
| `01_PROMPT_AND_BRIEF.md` | The full product brief: every request that shaped the page (verbatim, Hinglish kept) plus a clean English prompt you can hand to a developer or an AI coding tool |
| `02_UI_SPEC.md` | Layout, grid, fonts, colour tokens (light and dark), components, states, motion, responsive rules, accessibility, and the UI/UX audit that was run before this pack |
| `03_DATA_AND_LOGIC.md` | Data model, impact rule, tone, topics, filters, sorting, period control, reader pane, Decode quiz, heat-map maths, API suggestion, known gaps |
| `source/Main.dc.html` | The design source exactly as built (single file: markup + CSS + logic). `source/canvas.json` is its frame setup (1440 px wide) |
| `extracted/styles.css` | All CSS from the design, untouched (colour tokens are at the top: `.th-light`, `.th-dark`) |
| `extracted/logic.js` | All logic from the design: constants, `okF` (filter), `impactOf`, `fView`, `TI`, `renderVals` |
| `extracted/markup.html` | The page markup, with `{{holes}}`, `<sc-for>` and `<sc-if>` in place |
| `extracted/fonts.html` | The Google Fonts links |
| `data/sample-filings.json` | The 144 sample filings (7–13 Dec 2026) the design runs on, as plain JSON |
| `screenshots/` | Light-mode views of the final build |

## How to use it

1. Read `01` → `02` → `03` in that order. `02` is the one to build the front end from.
2. `source/Main.dc.html` is written for the Claude Design runtime, so it does not open as a normal web page by itself. Treat it as a pixel-exact reference: copy the CSS from `extracted/styles.css` as it is, rebuild the markup in your stack (React, Vue, plain HTML) using `extracted/markup.html`, and port `extracted/logic.js` function by function.
3. Replace the sample data with the real filings API (shape in `03`).
4. Check the result against the screenshots and the checklist at the end of `02`.

## Read this before you build

- 30D and 90D are controls only. The sample holds just 7–13 Dec, so they show a note. A real build needs 30/90 days of filings.
- The topic chips and the heat map show the whole week's exchange volume (for example "All topics 860"), while Impact and Tone chips count only the loaded sample (120). In production all counts must come from one query. Details in `03`, section 10.
- `logic.js` still holds some code from earlier versions that the final page does not show (price-move data `MOVE`, bulk/block deals `DEALS`, `ACTIVE`, `CLIENTS`, `STORY`). It is safe to delete. List in `03`, section 11.
- Dark mode was kept from the earlier approved version and was not re-inspected after the final cream restyle. Check it once in your build.
- Filings are the companies' own exchange filings. The page says "Information only, not investment advice"; keep that footer.
