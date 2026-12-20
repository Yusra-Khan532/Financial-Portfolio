# The morning brief and trend alerts (FinLit AI plan D10, task #831)

PLAN.md D10: "a morning brief per member (new filings, results and policy moves touching their holdings and follows, each with its figure and source) and alerts when a holding's measure breaks its own trend or a company reports outside what it said it would; describe only."

## What a member gets

Each weekday morning, the job `member-brief` builds the brief in the MORNING window (05:00 to 08:00 IST, before the market opens).

**Who gets one:** active, verified members whose plan has the equity portfolio and watchlists (Silver, Gold, Equity, Combined, Platinum), who have not switched it off, and who have something new since their last brief (at most 3 days back). Each brief arrives as one bell item that opens `/brief`.

| Line | From | Figure | Source |
|---|---|---|---|
| Results of a company held or followed | the exchange filing (`feed_items`, kind result) | FinLit's quarterly figures for that quarter: revenue and net profit with their year-on-year change (`quarter_light`); "figures not in FinLit yet" when they are not | the filing's link |
| Other filings | `feed_items`, under FinLit's topic (orders, management, deals, ...); routine filings (trading window, ESOP allotments, newspaper copies, ...) are left out | none | the filing's link |
| Insider and SAST trades | `insider_trade` (task #820), read only once that table exists | shares and the holding before and after | the disclosure's link |
| Policy releases | FinLit's economic calendar: Indian releases of medium or high importance whose figure came out in the window | the figure and the previous one | the publisher's page |
| Trend alert (holdings) | `quarter_light`, when a holding's newest quarter arrives | the value and the range of the previous 8 quarters | the company's page |

**Trend alert:** the newest quarter's operating margin, net margin, revenue growth or profit growth is outside its own range of the previous 8 quarters *and* at least two standard deviations from their mean. At least 6 earlier quarters must be known. Each alert also gets its own bell item, sent once per member, company, quarter and measure.

**How the lines are ordered:** the lines are grouped as Your holdings, then Your watchlists, then The economy, at most 25 a day. Every line names its source and, where there is one, its number.

## Rules

- **Describes, never advises.** No buy, sell or hold, and no "best"; every page carries the disclaimer.
- **Built by code** from FinLit's own tables. There is no outside model and no network call.
- **Personal:** `GET /api/me/brief` answers only the signed-in member, with `Cache-Control: no-store`. A brief holds companies, figures and links, never anything the member typed.
- **Members choose:** the switch on `/brief` writes `prefs.morningBrief`. When it is false, no brief and no trend alert are built.

## Where it is

- **Backend:** `backend/finlit/brief/` (build, job, api), migration 310 (docs/STORAGE.md), and the job row in docs/JOBS.md.
- **Frontend:** `frontend/src/pages/Brief.tsx` (route `/brief`), `styles/brief831.css`, and the `morningBrief` preference in `lib/prefs.ts` (the server's `PrefsIn`).
- **Measured on a local copy:** 1,000 members (10 companies each, 400 filings, 200 companies' quarters) in 2 s, 106 MB peak for the whole process, about 830 bytes a brief stored.

## Open

- **"A company reports outside what it said it would":** the alert needs C1's guidance facts (#1790, not merged yet). It is added once C1 is on main.
- **A6 government schemes** join the economy lines once A6 is built.
- **D15:** the brief as a web push.
