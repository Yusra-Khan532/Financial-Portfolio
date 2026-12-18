# Insider and SAST trades (FinLit AI plan A10, task #820)

PLAN.md A10: "the exchanges' insider-trading and substantial-acquisition disclosures, by company, in the ownership pages and readable by FinLit AI."

## What is read

Two SEBI forms that listed companies file with the exchanges. Both are filed as "Insider Trading / SAST" announcements, which FinLit's filing feed (`feed_items`) already holds for every listed company.

| Form | Who files it | What FinLit keeps |
|---|---|---|
| **Form C**: Prohibition of Insider Trading Regulations 2015, Regulation 7(2) read with 6(2) | promoters, the promoter group, directors, key managerial persons, designated persons, employees and their immediate relatives, for trades over Rs 10 lakh in a quarter | each trade: the person's name and category as printed, held before, traded, held after (shares and %), its value as filed, how (purchase, sale, gift, ESOP, allotment, pledge, ...), the mode (on market, off market, ...) and the dates |
| **Regulation 29(1)/(2)**: SAST Regulations 2011 | an acquirer with the persons acting in concert, on crossing 5% or on a change of 2% or more in a holding of 5% or more | the holding before and after and the change (shares, % of the share capital), the first named acquirer, whether in the promoter group, the mode and the date |

FinLit never keeps a PAN, an address or a telephone number from a form. The value is the one the filer wrote. FinLit works out nothing from a price.

## How it is read (`backend/finlit/insider/`)

- `forms.py`: rules only, with no outside model.
  - **Form C:** the reader looks for three counts in the order the form prints them (held before, traded, held after). It keeps a row only when before + traded = after or before − traded = after, exactly, and the holding is at least 100 shares.
    - The column numbers (1 2 3 …) and regulation references are taken out first.
    - Only the text after the form's title is read, never the cover letter.
  - **Regulation 29:** the reader works on the layout text (`pypdf` layout mode), so the columns stay on their rows.
    - It looks for the before, change and after parts, and row (a) ("Total (a)" when the holding is listed person by person) or row (e).
    - The shares must add up. When the change's number is unreadable (a bad scan), the percentages must agree within 0.01 point instead.
  - A form that does not add up gives no row, and the reason is kept.
- `job.py`: the nightly `insider-trades` job (docs/JOBS.md).
  - It takes the feed's insider and SAST filings of the last 120 days, newest first, 150 a run.
  - Each PDF is fetched once with the filing-text job's polite fetcher, and every outcome is kept in `insider_read`.
- `api.py`: two public endpoints. The answer is the same for every visitor and cached for 10 minutes.
  - `GET /api/insider/{symbol}`: one company's trades.
  - `GET /api/insider`: the latest trades and what the reader has read so far.

## Checked on real filings (18 Dec 2026)

The exchange's archive does not answer the build container, so these were taken from the companies' own websites (each link is in its fixture). Their text, with PAN, telephone, e-mail and personal addresses masked, is in `backend/tests/fixtures/insider/`.

| Filing | Result |
|---|---|
| Kamat Hotels, Reg 29(2), warrants converted (4 pages, 12 persons acting in concert) | 1 row: 1,51,54,326 + 12,53,601 = 1,64,07,927 shares (61.47% to 63.35%) |
| Ducon Infratechnologies, Reg 29(2), shares pledged | 1 row: total (e) 17,42,49,038 − 60,00,000 = 16,82,49,038 |
| Chembond Chemicals, Reg 29(2), a bad scan | 1 row by the percentages: 9.63% + 0.083% ≈ 9.71%, 11,201 shares |
| Dabur, a batch of 20 Form Cs (35 pages) | 20 rows (ESOP allotments), one for each form; a nil percentage printed "0" is not taken for the traded count |
| Laurus Labs, Form C, six purchases | 6 rows; each one's after is the next one's before |
| IRIS Business Services, Form C, a gift | 1 row: 48,72,168 − 1,00,000 = 47,72,168 |
| Carborundum Universal, Form C with an empty "after" column | refused: no row adds up |
| ONGC Petro additions, a scanned Form C | refused: the cover letter's crores add up by chance and are not read |

Measured: 40 filings in 15.5 s (the 9 above, repeated), 165 MB peak for the whole process (on a local copy).

## In the ownership pages and FinLit AI (task #842)

- **The company report:** Ownership has a tab, "Insider & SAST trades" (`frontend/src/stock/own/OwnInsider.tsx`). It lists the latest 20 trades as filed: the date and form, who (the name and category as printed), acquired or disposed with how and the mode, the shares with the value as filed, the holding before and after, and the filing's link. It says so when none is held. It is not a signal: the source line ends with the disclaimer.
- **FinLit AI:** the tool `get_insider_trades` (`backend/finlit/ask/insider.py`, after `get_unlisted_company`) reads `/api/insider/{symbol}` through the gateway. Its rule travels with the result: describe each trade as disclosed, never call it a buy or sell signal, never judge the person.

## Open

- **The second source:** the exchanges' own insider and SAST lists (NSE `corporates-pit` and `corporate-sast-reg29`). They go into the same table as `source = 'exchange'` once the server's read-only fetch is on task #820. The exchanges refuse this build container.
- **The live share of filings read:** the first night's `insider_read` counts by status, at `/api/insider` under `reader`.
