# AI portfolio summary (SWOT), task #551

A SWOT summary (Strengths, Weaknesses, Opportunities, Threats) of a member's own mutual fund and stock holdings. The spec is the team's document
"FinLit AI: SWOT framework for portfolio summaries" (6 Dec 2026). Describes, never advises; every figure is computed in code and dated.

## Where it shows

| Place | What |
|---|---|
| `/mf-portfolio`, `/holdings`, `/my-investments` | The "AI summary" card at the top (`id="ai-summary"`), tabs Overall (only when the member holds funds and stocks), Mutual funds, Stocks. Headline, snapshot, the 2×2 grid, "Worth reviewing first", data notes, checks not run, data dates, disclaimer. Collapsed: headline + four counts. |
| Dashboard | A tile: headline and the top "Worth reviewing first" item, linking to the card. |
| Fund page, Stock page | "In your portfolio": the member's own lines about that scheme or stock (nothing when there are none). |
| FinLit AI | The chip "Summarise my portfolio (SWOT)" next to "What's new in my holdings?". The answer is the same cached summary (no model call); its figures go back with the next question. "Which fund should I exit?" after it is declined politely, pointing to Compare. |

Nothing shows to a visitor or in the demo preview.

## Plans

The portfolio pages' own rules: the fund summary needs the mutual fund area (Mutual Fund + ETF, combined, Gold, Platinum), the stock summary
the equity area (Equity Portfolio, combined, Gold, Platinum), Overall both. The Mutual Fund Score is open to every fund-area member and may be
used; Prism (the stock score) is never used or mentioned.

## How a summary is made

1. `swot/data.py` reads the member's own holdings (MF lots, the equity list in `user_state.portfolio`, first in first out) and FinLit's data
   (NAVs, `mf_screen` ranks and win rates, fund files, expense ratios, `scores.metrics`, prices, shareholding, results dates, index closes).
   Every read filters on the signed-in member's id.
2. `swot/metrics.py` computes every metric: value, unit, as-of date, source; missing data is `null` with the reason, never 0 or estimated.
3. `swot/engine.py` runs `swot/swot_rules.json` (one row per spec table row: id, portfolio_type, quadrant, focus, metric, comparator, threshold,
   severity, extra conditions, the plain sentence). Score = share affected × severity; ties go to the point with a rupee figure; at most
   3 points per quadrant (2 in Overall); one point per focus; fewer than 2 funds or 3 stocks shows only Strengths and Weaknesses with a note.
4. `swot/writer.py` sends the spec's prompt template (verbatim) with holdings, metrics, the fired checks and the goal to FinLit AI (the site's
   existing key and model; no new key), in the background. It only rewords the engine's points; each sentence is checked (no advice words, no
   number that is not in the metrics, under 25 words, holding in bold, tax caveat kept) and regenerated once, then the rules' own sentence stays.
   At most 12 model wordings per member per day.
5. Cached in Redis per member, view, goal and holdings fingerprint (holdings, NAV day, date) for 26 hours, so a change of holdings, a new NAV
   day or a new date gives a fresh summary. The card reads it again 2.5 seconds after the page's holdings change. "Updated <date time>" shows.

## Thresholds to tune

Edit `backend/finlit/swot/swot_rules.json` (bump `version`), run `pytest tests/test_swot_engine.py` (every rule is tested at its threshold edge).

## Checks not run, and stand-ins (stated in the card under "Checks not run")

Not run (FinLit has no data for them yet): SIP step-up, overseas fund pauses, corporate actions, groups of holdings with the same driver, sector
events, fund manager changes. Stand-ins, said in the card: bond credit ratings (the Credit Risk category instead), duration (the Long Duration
category instead), win rate (share of the last 36 month-ends ahead of the category), ROE (3-year average), Nifty 500 sector weights (FinLit's
market-cap weights), Nifty profit growth (Nifty 50 companies' latest quarter against a year ago), SIPs (inferred from monthly purchases),
benchmarks (index price closes), sector medians (FinLit's macro sectors, 5 companies or more).

## Feedback

Thumbs up / down and "Report a mistake" on each point: `POST /api/me/portfolio-summary/feedback`, stored in `swot_feedback` with the point and
its input metrics and the rules version. Only the member's own current summary can be rated (409 after a refresh).

## Tests

`backend/tests/test_swot_engine.py` (every rule at its edges, metrics, ranking, T1–T10, 50 random portfolios: no advice word, no invented
number, source and date on every point), `backend/tests/test_swot_api.py` (plans, own holdings only, refresh, feedback, the model's wording
guarded, the assistant), `frontend/src/swot/AiSummary551.test.tsx`, `frontend/src/components/AskSwot551.test.tsx`.
