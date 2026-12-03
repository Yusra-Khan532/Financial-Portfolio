# Task #493: MF portfolio import bug fixes (developer file 42, 1 Dec 2026)

Step 0 checklist, copied from the pack's README (`finlit-dev-42-mf-import-fixes-01dec.zip`, attached to the task). The pack's `restore/` folder and
`shots/01`, `shots/05` hold a real member's folios and are private: they are not copied into this repository.

## Part A. Data loss: fix first

| # | Requirement (the pack's words) | Status word |
|---|---|---|
| A1.1 | "Creating a portfolio wiped every fund's units." `PUT /api/me/mf-portfolio/book` deletes every buy line whose `pf` is `main`. | Seen live, reproduce it |
| A1.2 | "The book call saves the list only. It must never delete or move buy lines." | |
| A1.3 | "If a portfolio is deleted, ask what to do with its funds (move to another portfolio, or delete them) and say how many." | |
| A1.4 | "Move every existing `main` line into a real portfolio once (migration, see A4)." | |
| A2.1 | "Imports ignore the chosen portfolio." "Send `pf` (the "Add to" value) in `import-commit`." | Seen live |
| A2.2 | "Make it required on the server and refuse an id that is not in the book." | |
| A2.3 | "Do the same for "Add", "Add several" and "Record a sale", and check that those send `pf` today." | Check |
| A3.1 | "Return what changed, every time: lines added, replaced and removed, with fund names." | Build it |
| A3.2 | "The page shows a "removed" count if it is above 0." | Build it |
| A4.1 | "Restore it from `restore/` (steps in Part F) **after** A1 is fixed." | Build it |
| A4.2 | "Then run `tools/check-mf-portfolio.js`." | |

## Part B. The import itself

| # | Requirement | Status word |
|---|---|---|
| B1.1 | "Map date columns: "Purchase Date", "First Purchase Date", "Date of Purchase", "Investment Date", "Transaction Date", in dd/mm/yyyy, dd-mm-yyyy, dd-Mon-yyyy and yyyy-mm-dd." | Build it |
| B1.2 | "On a holdings summary, the date is only the **first** buy of what may be many SIP buys: store it as the first purchase date and show it, but do not use it for XIRR." | |
| B1.3 | "Use dates for XIRR only from transaction-level files (CAS PDF)." | |
| B2 | ""Already in your portfolio" matches empty entries." "Count a fund as already held only if it has units in that portfolio." "keep the guard." | Seen live, reproduce it |
| B3.1 | "After an import, the page shows "Your MF portfolio is empty"" "After importing, open the portfolio the funds went into and show them." | Seen live, reproduce it |
| B3.2 | "Show the portfolio switcher (All accounts + list) in every portfolio view." (`shots/04`: the empty card had no way back to All accounts) | |
| B4 | "When a row has no folio, look for the same fund with units in the member's other portfolios. If the units are equal (to 3 decimals), say "This may be the same holding as folio X in portfolio Y" and default to skip." | Build it |

## Part C. Overlapping funds across portfolios

| # | Requirement | Status word |
|---|---|---|
| C1 | "Check fund + folio across every portfolio. On a match in another portfolio, say "Folio X is already in portfolio Y" and offer: skip, or move it here." | Build it (after A2) |
| C2 | "Keep it. All accounts should still list each folio as its own row with its portfolio's name." | Fine today |
| C3.1 | "Leave out funds with no units from every reading (mix, overlap, "moves like N of M", score), and say how many were left out." | Seen live, reproduce it |
| C3.2 | "Weight by value when the funds with units allow it. Use equal weights only when **no** fund has units, and say so." | |
| C4.1 | "Group by scheme for Mix & overlap: one row per scheme, units and value added up, labelled "HDFC Flexi Cap (3 holdings)"." | Seen live, reproduce it |
| C4.2 | "Where plans must stay apart, add the plan and option to the name ("Direct · IDCW")." | |
| C4.3 | "One scheme counts once in "Moves like N of M"." | |
| C5 | "Load the October monthly portfolio files for HDFC Mutual Fund and Kotak Mahindra Mutual Fund. Then check every AMC loaded a file for the latest month. All plans of a scheme share the same file (C4)." | Data check |
| C6 | "Keep it. Spot-check one pair against the two fund houses' files after C5." | Check |

## Part D. Checked and fine (must stay so)

D1 column detection on all four layouts; D2 Indian number format and ₹ signs; D3 ISIN and name matching; D4 unknown ISIN refused, zero-unit rows
skipped; D5 the review step saves nothing before "Import N rows", "Keep what I have" / "Replace their purchases" works; D6 totals after an import.

## Part E. What the member should see after the fix (`testdata/expected-results.md`)

E1 Zerodha: 4 funds. E2 Groww: 4 funds, and Zerodha still has 4. E3 Kuvera: 5 funds with first purchase dates; Quant Small Cap imported.
E4 CAMS into a fourth portfolio: 3 funds offered; SBI Small Cap folio 45612378 flagged "already in Groww". E5 All accounts: 15 holdings across 4
portfolios, invested and value as expected. E6 Mix & overlap: only funds with units, by value; HDFC Flexi Cap one scheme; HDFC and Kotak have holdings.

## Checks before release (the pack's list)

- [ ] Creating, renaming and deleting a portfolio leaves every other portfolio's units untouched.
- [ ] `import-commit` carries `pf`; a missing or unknown `pf` is refused.
- [ ] The four imports in Part E give exactly the results in `testdata/expected-results.md`.
- [ ] `tools/check-import-preview.js` passes for all four files.
- [ ] Kuvera's purchase dates arrive as first purchase dates and are not used for XIRR.
- [ ] After an import, the page shows the funds just imported, with the portfolio switcher.
- [ ] Mix & overlap: no fund without units is counted; the basis is value; one row per scheme.
- [ ] HDFC and Kotak funds have holdings in Mix & overlap.
- [ ] The member's account is restored (Part F) and the check shows no empty entries.

## Standing rules

Numbers correct and current, every blank says why; describe, never advise; the disclaimer stays; each plan sees what it allows; desktop and phone,
light and dark; no job is stopped or weakened.
