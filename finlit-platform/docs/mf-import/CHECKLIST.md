# Task #493: MF portfolio import bug fixes (developer file 42, 1 Dec 2026)

Step 0 checklist, copied from the pack's README (`finlit-dev-42-mf-import-fixes-01dec.zip`, attached to the task). The pack's `restore/` folder and
`shots/01`, `shots/05` hold a real member's folios and are private: they are not copied into this repository.

## Part A. Data loss: fix first

| # | Requirement (the pack's words) | Status word | Evidence |
|---|---|---|---|
| A1.1 | "Creating a portfolio wiped every fund's units." `PUT /api/me/mf-portfolio/book` deletes every buy line whose `pf` is `main`. | Seen live, reproduce it | Done. Reproduced: `backend/tests/test_mf_import_493.py::test_a1_creating_a_platform_never_wipes_the_funds_already_imported` (fails on main: the lines are gone) |
| A1.2 | "The book call saves the list only. It must never delete or move buy lines." | | Done. `PUT /book` saves the list only; a platform left out that still holds lines answers 409 `portfolio_not_empty` (same test, `test_mf_book_235`) |
| A1.3 | "If a portfolio is deleted, ask what to do with its funds (move to another portfolio, or delete them) and say how many." | | Done. Remove portfolio asks: "TEST Kuvera holds 5 funds. What should happen to them?" Move to / Delete all; `POST /book/remove` answers the counts. `backend/tests/test_mf_import_493.py::test_a1_a_platform_that_holds_funds_is_removed_only_by_moving_or_deleting_them`, `removeChoice493.test.tsx`, shots `after-remove-*` |
| A1.4 | "Move every existing `main` line into a real portfolio once (migration, see A4)." | | Done. Migration 163 moves lines outside a member's list into "My funds" (added to the list), deletes nothing. `backend/tests/test_mf_import_493.py::test_a4_migration_163_puts_lines_outside_the_list_into_my_funds` |
| A2.1 | "Imports ignore the chosen portfolio." "Send `pf` (the "Add to" value) in `import-commit`." | Seen live | Done. The review and commit carry the "Add to" platform; the 4 pack files went to 4 platforms (local run: zerodha 4, groww 4, kuvera 5, cams 2 lines) |
| A2.2 | "Make it required on the server and refuse an id that is not in the book." | | Done. Missing pf 422 `missing_portfolio`, unknown 422 `unknown_portfolio`. `backend/tests/test_mf_import_493.py::test_a2_every_write_names_a_platform_in_the_list` |
| A2.3 | "Do the same for "Add", "Add several" and "Record a sale", and check that those send `pf` today." | Check | Done. Checked: Add and Add several sent no pf (fixed, `mfAdd275.test.tsx`); Record a sale sent `r.pf` (now checked); the quick units edit keeps the fund's own platform |
| A3.1 | "Return what changed, every time: lines added, replaced and removed, with fund names." | Build it | Done. import-commit answers added/replaced/skipped/moved, lines added and removed, and fund names; `/book/remove` answers moved/deleted lines and funds |
| A3.2 | "The page shows a "removed" count if it is above 0." | Build it | Done. Toast: "Imported: 4 funds added to TEST Zerodha Coin."; "N earlier lines removed" only when above 0 (`mfImport493.test.ts`) |
| A4.1 | "Restore it from `restore/` (steps in Part F) **after** A1 is fixed." | Build it | Founder/member step after release (Part F): import `restore_original_16_funds.csv` with Replace into the chosen platform. The restore file is private and not in the repo |
| A4.2 | "Then run `tools/check-mf-portfolio.js`." | | Run locally on the 4 pack imports: no empty entries, no orphan lines, nothing twice, no scheme counted as several. Run it on the member's account after A4.1 |

## Part B. The import itself

| # | Requirement | Status word | Evidence |
|---|---|---|---|
| B1.1 | "Map date columns: "Purchase Date", "First Purchase Date", "Date of Purchase", "Investment Date", "Transaction Date", in dd/mm/yyyy, dd-mm-yyyy, dd-Mon-yyyy and yyyy-mm-dd." | Build it | Done. All five headers map to the date column; Kuvera's First Purchase Date read (`mfImport493.test.ts`) |
| B1.2 | "On a holdings summary, the date is only the **first** buy of what may be many SIP buys: store it as the first purchase date and show it, but do not use it for XIRR." | | Done. Stored as `mf_holdings.first_bought`, shown "· first bought 15 Mar 2024"; lots keep no date, XIRR blank. `backend/tests/test_mf_import_493.py::test_b1_a_summary_date_is_the_first_purchase_and_not_a_buy_date` |
| B1.3 | "Use dates for XIRR only from transaction-level files (CAS PDF)." | | Done. A CAS PDF (dates="buy") keeps each buy's date (same test) |
| B2 | ""Already in your portfolio" matches empty entries." "Count a fund as already held only if it has units in that portfolio." "keep the guard." | Seen live, reproduce it | Done. Already held only with units in that platform. `backend/tests/test_mf_import_493.py::test_b2_c1_b4_already_held_only_with_units_and_across_platforms`; Quant Small Cap imported (E3) |
| B3.1 | "After an import, the page shows "Your MF portfolio is empty"" "After importing, open the portfolio the funds went into and show them." | Seen live, reproduce it | Done. After an import the page opens that platform with its funds (shots `after-portfolio-cams-*`) |
| B3.2 | "Show the portfolio switcher (All accounts + list) in every portfolio view." (`shots/04`: the empty card had no way back to All accounts) | | Done. The empty platform card shows the switcher when there is more than one platform |
| B4 | "When a row has no folio, look for the same fund with units in the member's other portfolios. If the units are equal (to 3 decimals), say "This may be the same holding as folio X in portfolio Y" and default to skip." | Build it | Done. "This may be the same holding as folio X in Y", unticked (same test; `mfImport493.test.ts`) |

## Part C. Overlapping funds across portfolios

| # | Requirement | Status word | Evidence |
|---|---|---|---|
| C1 | "Check fund + folio across every portfolio. On a match in another portfolio, say "Folio X is already in portfolio Y" and offer: skip, or move it here." | Build it (after A2) | Done. "Folio 45612378 is already in TEST Groww." unticked, with "Move it here" (shots `after-review-cams-*`) |
| C2 | "Keep it. All accounts should still list each folio as its own row with its portfolio's name." | Fine today | Kept: All accounts lists each folio as its own row |
| C3.1 | "Leave out funds with no units from every reading (mix, overlap, "moves like N of M", score), and say how many were left out." | Seen live, reproduce it | Done (Part C commit). Followed funds left out, the page says how many (`test_task_493_a_fund_with_no_units_*`, `mix493.test.tsx`) |
| C3.2 | "Weight by value when the funds with units allow it. Use equal weights only when **no** fund has units, and say so." | | Done. Value weights when funds with units allow; equal only when none has units, with the reason (`test_task_493_equal_weights_only_when_*`) |
| C4.1 | "Group by scheme for Mix & overlap: one row per scheme, units and value added up, labelled "HDFC Flexi Cap (3 holdings)"." | Seen live, reproduce it | Done. One row per scheme: "HDFC Flexi Cap (3 holdings)", "Parag Parikh Flexi Cap (2 holdings)"; 12 schemes counted (shots `after-mix-all-*`) |
| C4.2 | "Where plans must stay apart, add the plan and option to the name ("Direct · IDCW")." | | Done. " · Direct · IDCW" added where two plans would share a name (`test_task_493_risk_leaves_out_*`) |
| C4.3 | "One scheme counts once in "Moves like N of M"." | | Done. One scheme counts once in "Moves like N of M" (`mix493.test.tsx`) |
| C5 | "Load the October monthly portfolio files for HDFC Mutual Fund and Kotak Mahindra Mutual Fund. Then check every AMC loaded a file for the latest month. All plans of a scheme share the same file (C4)." | Data check | Code: new freshness dataset `fund_portfolios` flags every fund house without the latest month (`test_task_493_every_fund_house_*`). Data: HDFC and Kotak refuse the server (403, captcha), so their October files need the Console upload (founder step) |
| C6 | "Keep it. Spot-check one pair against the two fund houses' files after C5." | Check | Open: needs the HDFC and Kotak October files uploaded first (C5) |

## Part D. Checked and fine (must stay so)

D1 column detection on all four layouts; D2 Indian number format and ₹ signs; D3 ISIN and name matching; D4 unknown ISIN refused, zero-unit rows
skipped; D5 the review step saves nothing before "Import N rows", "Keep what I have" / "Replace their purchases" works; D6 totals after an import.

## Part E. What the member should see after the fix (`testdata/expected-results.md`)

E1 Zerodha: 4 funds. E2 Groww: 4 funds, and Zerodha still has 4. E3 Kuvera: 5 funds with first purchase dates; Quant Small Cap imported.
E4 CAMS into a fourth portfolio: 3 funds offered; SBI Small Cap folio 45612378 flagged "already in Groww". E5 All accounts: 15 holdings across 4
portfolios, invested and value as expected. E6 Mix & overlap: only funds with units, by value; HDFC Flexi Cap one scheme; HDFC and Kotak have holdings.

## Checks before release (the pack's list)

- [x] Creating, renaming and deleting a portfolio leaves every other portfolio's units untouched.
- [x] `import-commit` carries `pf`; a missing or unknown `pf` is refused.
- [x] The four imports in Part E give exactly the results in `testdata/expected-results.md`.
- [x] `tools/check-import-preview.js` passes for all four files.
- [x] Kuvera's purchase dates arrive as first purchase dates and are not used for XIRR.
- [x] After an import, the page shows the funds just imported, with the portfolio switcher.
- [x] Mix & overlap: no fund without units is counted; the basis is value; one row per scheme.
- [ ] HDFC and Kotak funds have holdings (needs the Console upload, C5) in Mix & overlap.
- [ ] The member's account is restored (Part F, after release) and the check shows no empty entries.

## Standing rules

Numbers correct and current, every blank says why; describe, never advise; the disclaimer stays; each plan sees what it allows; desktop and phone,
light and dark; no job is stopped or weakened.

## Local run of Part E (3 Dec 2026, this branch, AMFI list of 3 Dec)

Clean member, four platforms made one by one, each file imported through the page: Zerodha 4, Groww 4 (Zerodha still 4), Kuvera 5 with first
purchase dates (Quant Small Cap in, the zero-unit Axis row ignored), CAMS 2 (SBI Small Cap 45612378 "already in TEST Groww", left unticked).
All accounts: 15 holdings, invested Rs 6,86,714.81 (exactly as expected-results.md); value Rs 8,58,490.20 at the 3 Dec NAVs. Mix & overlap: basis
value, 12 schemes. `tools/check-import-preview.js`: pass. Screenshots in `shots/` (desktop 1440 and phone 390, light and dark).
