# Fund checks: every mutual fund and ETF figure against its public source

Task #656, part F, from the team's "FinLit MF, ETF and SIP Pulse change list" ("Data freshness and validation rules"). The nightly job compares each
figure the site shows with its public source, lists every failure in an admin report, and hides the cells the rules say to hide.

- **Job:** `fund-checks` in `finlit/jobs/registry.py`, worker command `python -m finlit.worker check-funds`. It runs NIGHT and MORNING, after that
  night's `mf`, `facts` and `portfolios` jobs.
- **Code:** `finlit/fundcheck.py` (the rules and the run) and `finlit/fundcheck_api.py` (the report).
- **Tables:** migration `242_fund_checks.sql`.
- **Report:** Console > Data health > "Fund figures checked against their sources", from `GET /api/admin/fund-checks` (administrators only).
- **Run record:** `/api/mf/status` (`run:check-funds`) and `mf_meta` key `fundcheck:run`.

## The rules

| Figure | Compared with | Fails when | What the site does |
|---|---|---|---|
| NAV (every live scheme) | AMFI's NAV file, downloaded again by the job | AMFI has a newer date than the site (**stale**); the site's date is older than the NAV in use and AMFI has nothing newer, so the fund house has not published (**late**); the same day's value differs (**mismatch**) | the amber date and "Fund house has not published today's NAV yet" (PR #1505) |
| NAV (every ETF) | the same file, by ISIN | as above, against `etf_funds.nav` | as above |
| AUM (one row per scheme family) | AMFI's quarterly average AUM, the fund house's month-end net assets, and AMFI's month-end daily AUM | a newer month is published than the one shown (**stale**); the value is more than `aum_pct` (1%) from AMFI's month-end of the same month, or from the figure it was taken from (**mismatch**); no figure at all (**missing**) | keeps the last good value and shows its month (as before) |
| Expense ratio (every live scheme) | AMFI's TER file, the plan's own row | none shown (**missing**); more than `ter_pp` (0.01 percentage points) from AMFI's (**mismatch**) | "—" with "Not published yet" on the /funds list, the screener and the ETF list |
| Expense ratio (every live ETF) | AMFI's TER file, or the fund house's TER page | none (**missing**) | as above |
| Returns 1Y, 3Y, 5Y | worked out again from the stored NAV history (funds with a full stored series) or the stored closing prices (ETFs with a stored series) | more than `ret_pp` (0.01 percentage points) from the shown figure, or not computable while one is shown (**mismatch**) | the cell is hidden on the list (`ret_hold`), with "Held back: ..." on hover, while the stored figures are still of the day checked |
| ETF price | the last trading day (the newest closing price stored for any ETF) | the price's date is older (**stale**) | the price's own date in grey (PR #1501) |
| ETF premium to NAV | NSE close against AMFI's NAV of the same day | beyond `premium_pct` (10%) either way (**review**); once an administrator has checked it (**checked**) | held back on every page until checked (below); then shown with the team's note |
| Index tracked (every live ETF) | the scheme's stated benchmark, else its name (the same test as the ETF page's "Tracks") | no index can be told (**missing**) | listed |

Returns are compared only for the funds and ETFs whose full history is stored here (the funds kept ready and the 100 most-traded ETFs). The other
funds' returns come from AMFI's history, read at the three start dates by `mf.refresh_anchors`, and are not recomputed here. Each run records how many
were compared (`checked.returns`).

## A premium to NAV beyond the limit (task #656 F2)

The brief: "Above 10% either way goes to review first. Show after review, with a note." `finlit/etf.py premium_gate` decides, inside `row_view`,
so every place that shows an ETF's premium follows it: the ETF list (also the ready-made list of the 100 most-traded ETFs, worked out again from
the current row), the ETF page, ETF compare, ETF vs index fund, the ETF portfolio, My investments, and the MF Score (a held premium is not scored:
"the price and the NAV are far apart and our team has not checked the gap yet").

- Within `premium_pct` of the NAV: shown as before.
- Beyond it, not checked: shown as "—" with "The exchange price and the NAV are more than 10% apart, so this figure is held back until our team has
  checked it against the fund house's notices."
- Checked: an administrator opens Console > Data health > "Fund figures checked against their sources", lists Premium to NAV, chooses **Mark as
  checked** and writes what was found (10 to 400 characters). The figure then shows, with "Checked by our team on <day>: <note>" on the ETF page.
  The check covers the ETF while today's gap stays within `premium_pct` of the checked one; a gap that moves further is held again until a new check.
- **Withdraw the check** holds the figure again while it is beyond the limit.

The check is `etf_funds.premium_review` (`{"premium", "navDate", "note", "at"}`; the nightly ETF job never writes it); every check and withdrawal is
logged in `etf_premium_review_log` with who did it. The website's database role may update that one column of `etf_funds` only (migration 243).
Other web processes see a check within two minutes; the ETF vs index fund page within half an hour (its own cache).

Undo: `REVOKE UPDATE (premium_review) ON etf_funds FROM finlit_api; ALTER TABLE etf_funds DROP COLUMN premium_review; DROP TABLE
etf_premium_review_log;` and revert the code (with the column gone, every wide premium would stay held).

## Limits

The limits are in `fund_check_limits`, seeded with the brief's starting values, so the team can tune them after the first week of reports without a
deploy:

```sql
UPDATE fund_check_limits SET value = 2 WHERE param = 'aum_pct';
```

| param | starting value |
|---|---|
| `aum_pct` | 1 % |
| `ter_pp` | 0.01 pp |
| `ret_pp` | 0.01 pp |
| `premium_pct` | 10 % |
| `price_days` | 0 days |
| `nav_days` | 0 days |

## Tables

- `fund_check_findings`: the latest run's failures. One row per scheme or ETF, figure and rule, holding the source, the source value and date, the
  site value and date, the days stale, a note, and `first_seen`. `first_seen` is carried over while the same failure stays.
- `fund_check_runs`: one row per run, with the counts by figure and rule, how many were checked, and the seconds taken.
- `mf_schemes.ret_hold`, `etf_funds.ret_hold`: the returns held back, as `{"date", "keys"}`. NULL everywhere else.

If AMFI's file cannot be downloaded, the NAV rows are left out, the run is recorded as `partial` with the reason, and every other check still runs.

Undo: drop the three tables and the two `ret_hold` columns. Nothing else reads them. The migration header has the exact statements.
