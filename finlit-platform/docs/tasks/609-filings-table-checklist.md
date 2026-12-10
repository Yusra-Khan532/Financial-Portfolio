# Task #609 — IPO and news on the dashboard like the first image

Area: https://finlitventures.com/dashboard (Results and news) · Raised by the team, 7 Dec 2026, with two pictures: the first is the wanted design
(Filings and news as a full-width table with a sentiment key), the second the dashboard then (Filings and news at half width, nothing beside it).

## The task, word for word

> 2nd image shows the current state of ipo and news in dashboard make it like the first image so that people understand what is being shown by score make proper alignment

## Points

| # | Point | Done? | Evidence |
|---|-------|-------|----------|
| 1 | Make it like the first image | Yes | `Filings and news` is a table: the column heads **Company / Update · Sentiment ⓘ · Time**; each row a logo, the name and its type tag over the one-line summary, the score as a coloured pill with an arrow (▲ up, – level, ▼ down), the number and its word, and the day. The sub line is the picture's: "Exchange filings, press releases and key updates". The card's expand and ⋯ buttons stay. |
| 2 | So that people understand what is being shown by score | Yes | A key in the card's head, as in the picture: "Sentiment score: AI score from −1 to +1 · ● Positive (≥ +0.10) · ● Neutral (−0.10 to +0.10) · ● Negative (≤ −0.10)"; the ⓘ on the key and on the column head gives the full reading (`SENT_HELP`: the five bands, routine filings, "not a recommendation"). Each score now shows its word ("Neutral", "Clearly positive"), not a bare "0.00". **The edges are the site's own** (`lib/sentiment.ts` `bandOf`, the backend's bands), not the picture's ±0.25: the chips are coloured by those edges, so a key with ±0.25 would mislabel every score between 0.10 and 0.25. An item not read yet shows "—". |
| 3 | Make proper alignment | Yes | Filings and news takes the full row (its default width is now full; a layout saved before moves once from half to full, `to609`, with nothing else changed: order, other widths and on/off stay). Results today and IPO open now sit side by side as two equal-height halves of one row above it (they were one stack beside a half-width Filings, or beside nothing in the second picture). A member who sets Filings back to half keeps the old stack beside it. |
| 4 | "ipo and news" | Yes | IPO open now is in the aligned pair above (point 3); its own content is unchanged. |

## Phone

Each filing stacks: logo, name, tag and the day on one line, the summary, then the score pill. The column heads hide (the key above says what the
score is); the key sits under the card's two buttons at the card's full width.

## Tests

- `frontend/src/components/dashboard/filings609.test.tsx` (new, 7 tests): the key's words and edges against `bandOf`; the three column heads and
  one row a filing; the word beside each score and "—" for an unread item; the arrows; the default width and the one-time move; the side-by-side
  pair; the site's cell fills kept off.
- `frontend/src/lib/dashboard.test.ts`: Filings and news moves from the half-width list to the full-width list.

## Views checked

Desktop 1440 and iPhone 13, light and dark: the Results and news section and the filings rows.
