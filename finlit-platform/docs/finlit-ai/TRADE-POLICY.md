# Trade policy and tariffs (FinLit AI plan A8 gap, task #884)

The A8 coverage check (`backend/finlit/ask/coverage.py`, task #823) listed "Trade policy and tariffs" as a Learn hub only: no store, tool or job. Since task #884 FinLit keeps the official notices, one row per notice, reads them in FinLit AI with `get_trade_policy`, and refreshes them every night with the job `trade-policy`. Nothing here calls an outside AI model (docs/finlit-ai/NO-API.md): the lists are read by rules.

**Describe only.** A notice is shown as it was published: its number, date of issue, title and the link to the official document. FinLit says what was notified and when; never what it means for a stock.

## What is read, and from where (checked 20 Dec 2026)

| Family | Page | State | What a row holds |
|---|---|---|---|
| `dgft_notification`: DGFT's notifications (Foreign Trade Policy, ITC (HS) import and export policy, minimum import prices, export bans and quotas) | `https://www.dgft.gov.in/CP/?opt=notification` | read: the saved page of 20 Dec 2026 has **228 rows, all parsed**; 227 distinct notices (45/2025-26 is listed twice, uploaded again six days later); 4 corrigenda, each linked to the notice it corrects | number, year, subject, date of issue (dd/mm/yyyy), the upload time, a PDF on `content.dgft.gov.in` |
| `dgft_public_notice`: DGFT's public notices (procedures, the Handbook of Procedures, SION norms, quota allocations) | `https://www.dgft.gov.in/CP/?opt=public-notice` | read: the same layout (one request with FinLit's agent on 20 Dec 2026, saved as a test fixture): **178 rows, 177 parsed**, 1 refused (row 123 has no number: a corrigendum DGFT listed with an empty number cell); 176 distinct (40/2024-25 is listed twice) | the same |
| `dgft_trade_notice`: DGFT's trade notices | `https://www.dgft.gov.in/CP/?opt=trade-notice` | read the same way by the job; not checked live in this step (one live request was allowed, used for the public notices). If its page has another layout, the family is recorded as failed with that reason and nothing is guessed | the same, when it shares the layout |
| `cbic_customs`: CBIC's customs tariff notifications (the duty rates) | none | **refused**: from FinLit's network `https://www.cbic.gov.in` fails TLS certificate verification (an incomplete certificate chain: "unable to get local issuer certificate", seen 20 Dec 2026 with the system's and the proxy's CA bundles). FinLit never turns verification off and never reads the site another way. **Not covered: no CBIC reader is built, and nothing asks www.cbic.gov.in** (a static row since 23 Dec 2026, the coordinator's decision; reading it again is a code change, made once its chain is known to verify) | - |

**Not covered yet (the next families, not in this step):** partner measures on Indian goods. **USTR** (`ustr.gov`: US tariff actions) first, then the **EU Official Journal** (`eur-lex.europa.eu`: EU trade-defence measures). They come after DGFT's lists are proven live, each with its own reader, robots check and refusal record, the same way. The API names them in `notReadYet`.

## How the lists are read (politely)

- FinLit's own agent on every request (`world/adapters/http.py`, the one the alt-data job uses); never disguised.
- robots.txt first (`world/adapters/robots.py`); dgft.gov.in has none, and a 404 means every address may be read.
- One request at a time, 4 s apart per host, at most 8 requests a host a run (robots.txt and three lists need 4).
- A family stops at its first refusal: 401, 403 or 429, robots.txt saying no, or a captcha page instead of the list. A refusal by DGFT's host also stops the other DGFT lists for the rest of the run; they are recorded as not asked, with the reason.
- A family failing never stops another and never fails the run: the run is `partial` with the reason (degraded, never a failure). CBIC's not-covered row is recorded each run without any request and does not make the run partial.

## What is kept

- **Every row is parsed.** A row without a number, a date of issue (dd/mm/yyyy) or an official link (https on DGFT's own hosts) is refused with the reason, in `trade_source.why` and the run, never guessed. The store refuses such a notice too.
- **New notices only:** a notice is kept once, by family, number and the financial year it is numbered in (from its number, "64/2025-26", else the year column). The number and year are also kept as published (DGFT writes "2025-2026", "35 / 2025-26", zero-width spaces).
- **Never changed in place:** the table refuses an UPDATE. A **corrigendum** is its own row (`kind = 'corrigendum'`), told apart by the notice it corrects and its own date (DGFT sometimes numbers it only "Corrigendum"), with `corrects` (the corrected notice's number, when its number or title names it) and `corrects_id` (the link to that notice, when FinLit holds it). Notices are stored oldest first, so a corrected notice read in the same run is there first.
- With each notice: the title as published, the date of issue, the official link, DGFT's upload time, when FinLit first saw it, and the SHA-256 of the row's source cells.

## HS codes, chapters and industries (the mapping rule)

- Codes and chapters are taken **only from what the title states**: "ITC (HS) code 71131144", "HS Code 1101", "HSN 1006", "Exim Code 170114", "CTH 7113", "Chapter 95", "Chapter 70, 73, 84 and 85". A code's chapter is its first two digits. "ITC (HS) 2022" is the classification's year, not a code. A chapter of the Foreign Trade Policy ("Chapter 4 of Foreign Trade Policy 2023") is not an HS chapter. A range ("Chapter 01-39": a whole schedule) is not spread over its chapters.
- Chapters map to FinLit's Learn industries through the checked file `backend/finlit/tradepolicy/hs_chapters.json`, **only where the whole chapter is one industry's goods**: 10 and 11 (cereals, milling) agricultural food products; 17 sugar; 22 beverages; 24 tobacco; 30 pharmaceuticals; 31 fertilisers; 48 paper; 50, 51, 52, 54, 55, 60 textiles; 61, 62 garments; 71 gems and jewellery; 72 iron and steel; 73 iron and steel products; 74 copper; 76 aluminium; 87 automobiles.
- Every other chapter stays **unmapped**: the notice keeps its chapter and codes, with no industry. Left out on purpose because a chapter spans industries: 09, 15, 27, 28, 29, 38, 53, 70, 84, 85 (the file says why for each). The test checks every mapped doc id exists in the Learn tree.
- On the saved notifications list: 115 of 228 rows state a chapter or code, 66 state a code, 51 map to an industry.
- An industry's page takes its sub-industries' notices (agricultural food products also shows the sugar notices); a sub-industry takes only its own (rice notices are not sugar's).

## Where it is

- **Code:** `backend/finlit/tradepolicy/` (families, readers, store, job, api), migration 323 (docs/STORAGE.md), the job `trade-policy` (docs/JOBS.md).
- **Public API, the same for every visitor and cached for 10 minutes:**
  - `GET /api/trade-policy`: the notices newest first (filters `family`, `industry` = a Learn doc id, `since` = yyyy-mm-dd; `limit` up to 200), each with its official link and date; each family's state; `refused`: the families that could not be read and why; `notReadYet`: USTR and the EU Official Journal.
  - `GET /api/trade-policy/industry/{doc_id}`: the notices whose title names one Learn industry's goods.
- **On the Learn docs (23 Dec 2026):** "Trade-policy notices" (`frontend/src/learn/TradeNotices.tsx`, under the doc beside "Official monthly figures") on every industry or sub-industry doc a notice names: the newest 8 from `/api/trade-policy/industry/{doc_id}`, each with its number, date, title as published and the publisher's own link, a corrigendum saying what it corrects, and a family FinLit does not read named plainly (CBIC). Nothing is drawn for a doc no notice names. Tests: `frontend/src/learn/tradeNotices884.test.tsx`.
- **FinLit AI:** `get_trade_policy` (`backend/finlit/ask/tradepolicy.py`) reads `/api/trade-policy` and returns each notice's number, date, title as published and link, with the rule "describe only: what was notified and when; never what it means for a stock" in its description and its result, and the refused families named.
- **Tests:** `backend/tests/test_tradepolicy_884.py` on the saved pages (`backend/tests/fixtures/tradepolicy/`), with no network.
- **Measured:** the saved lists parsed and stored (403 notices) in 0.33 s at 123 MB peak for the whole worker process; 376 KB for those 403 rows with indexes. A live run is not measured yet.

## Open

- The trade notices page's layout: checked by the first live run (its state says so).
- CBIC: needs its certificate chain fixed on CBIC's side (or a data feed the team can ask for).
- USTR, then the EU Official Journal.
- The Learn hub "Trade policy and tariffs" (template T11) reading these notices into its own text (the industry docs show them since 23 Dec 2026).
