# Task #624 — Mutual funds QA audit, part 2 (P2)

Area: the Mutual funds section (/funds, /funds/:code, /fund-score-screener, /sip-pulse, the side menu). Part 1 (P0 and P1) is
[#1359](https://github.com/Yusra-Khan532/Financial-Portfolio/pull/1359). P3 follows in its own pull request.

## The task, word for word (P2 and the closing lines)

> You are fixing UI/UX defects in the Mutual Funds section of finlitventures.com (React SPA). Do NOT change any financial data, copy meaning or business logic — presentation/interaction only.
>
> P2 (Medium)
> - MF-06 Ops alert toast ("FinLit job failing…") shown over /funds data — admin-only, auto-dismiss.
> - MF-08 Overview cards mix scopes (all schemes vs "this page"); median return changes per table page — label scope per card.
> - MF-13 P/R/C/Q badge tooltip: tiny, different style, covers next row — reuse shared Popover, add legend.
> - MF-15 Return range accepts from>to (50 to 10) silently; layout collapses at 0 results — validate, keep frame mounted.
> - MF-16 Pagination and browser Back jump to page top — scroll to table header / restore scroll.
> - MF-17 Compare tray shows "Scheme 120334", duplicate-looking chips without plan, no per-chip ×, 4 funds pre-ticked.
> - MF-21 Fund detail "Deeper falls" shown when fund −0.1% equals median −0.1% — add threshold/precision; card leaves empty row.
> - MF-23 Fund detail section nav scroll-spy off by one (click 05 Cost → 04 Risk active) — account for sticky nav offset.
> - MF-24 Sidebar "Mutual funds" not active on /fund-score-screener.
> - MF-28 Score screener duplicate fund rows without plan label, ALL-CAPS names, column widths jump after filtering.
> - MF-35 /sip-pulse blank cards 10–15s with no loader.
> - MF-37 Wishlist/compare aria-labels identical across plans — include plan+option.
> - MF-38 /funds rows differing only by IDCW frequency look identical; Kotak option label truncated "…optio".
>
> After fixing: retest every item at 1920, 1440, 1366, 1024, 768, 390, 360px widths (not covered by the original audit), and report back per MF-ID with fixed / not-fixed / needs-discussion.

## Points

| MF-ID | Point | Result | Evidence |
|---|---|---|---|
| MF-06 | Ops alert admin-only | Already in place | The "FinLit job failing" toast is sent only to accounts with `users.role = 'admin'`; a member or visitor never gets it. No change. |
| MF-06 | Auto-dismiss | Already in place | The toast closes by itself after 6 s (`TOAST_MS`). No change. |
| MF-08 | Label the scope per card | Fixed | `mf/Summary.tsx`: each overview card's grey line now says what it covers: "across all categories", "on this page gained in a year", "a year on this page · 3Y … · 5Y …", "a year, all plans on this page", "<fund> · On this page". Figures unchanged. |
| MF-13 | Tooltip size and place | Fixed | `styles/mfaudit624b.css`: from 561 px up, the tip sits beside the badge (to its right, centred on it), up to 220 px wide, in the site's 13 px text, so it no longer covers the next row. |
| MF-13 | Reuse the shared Popover | Not fixed | The badge keeps its own tip (CSS only). Moving it to the shared Popover changes the score badge used across the site, which is outside this section; it belongs with P3's "one Popover" item. |
| MF-13 | Add a legend | Fixed | The Mutual Fund Score note in /funds now reads "Under it, P Performance · R Risk · C Cost · Q Quality, each coloured by its own band." |
| MF-15 | Validate from > to | Fixed | `mf/Controls.tsx` `RangeBox`: a "from" above "to" is not applied; both boxes are marked `aria-invalid` and a message (role alert) says "“From” is above “to”. Set a lower “from” or a higher “to”; the list is unchanged until then." Typing 50 then 10: the address keeps only `min1y=50`; changing "to" to 80 applies both. |
| MF-15 | Keep the frame at 0 results | Fixed | The table card stays (task #481's empty state under the column names); the "Clear" link now always holds its place (hidden while there is nothing to clear), so the filter row no longer changes width when it appears. Checked at all 7 widths: card present, no page overflow. |
| MF-16 | Pager scrolls to the table head | Fixed | `pages/Funds.tsx`: moving to another page puts the table card's top just under the top bar (desktop 73 under 65; tablet 124 under 116; phone 116/117 under 108), rather than the page top. |
| MF-16 | Back restores the place | Fixed | `lib/keepPlace.ts`: the list's scroll is saved per history entry and restored on Back. Left at 1227 → back at 1227 (1920, 1440, 1366); 2079 → 2079 (1024); 2244 → 2244 (768); 1752 → 1752 (390); 1751 → 1751 (360). |
| MF-17 | "Scheme 120334" | Fixed | A picked fund's name is kept across visits (localStorage, `rememberName`); a fund whose name was never seen shows as a link "Fund 120334" to its page, not a bare code. |
| MF-17 | Chips without plan | Fixed | Each chip reads name · plan · option: "SBI Nifty 50 ETF · ETF · Growth", "Parag Parikh Flexi Cap Fund · Direct · Growth". |
| MF-17 | Per-chip × | Fixed | Each chip has a × button, "Remove <name> from the comparison"; two picked → one left after a ×, at all 7 widths. |
| MF-17 | 4 funds pre-ticked | Needs discussion | Ticked funds are the reader's own earlier picks, kept on purpose across visits (task #375) so a comparison survives a refresh. Nothing is ticked for a new reader. Clearing them on each visit would change that behaviour, so it is left for a decision. |
| MF-21 | Threshold and precision | Fixed | `lib/mfReport.ts`: "Deeper falls" shows only when the fund's fall is beyond the category's by at least 0.5 percentage points (`FALL_GAP_PP`) as well as past the band; where one decimal would print the two figures as equal, two decimals are shown. Fund −0.1% against median −0.1% is no longer flagged. |
| MF-21 | Card leaves an empty row | Fixed | From 721 px up the at-a-glance cards share each row (`flex: 1 1` a third), so one or two cards fill the row: right gap 0 at all 7 widths (funds 119771, 122639, 120503); on phones they stack. |
| MF-23 | Off by one after a click | Fixed | `mf/report/FundReport.tsx`: the clicked section is marked at once and held until the reader scrolls (wheel, touch or key), and its place is re-aligned for 1.2 s while the page settles. Cost → 05 Cost, Risk → 04 Risk, Returns → 03 Returns at 1920–768; on phones the "Jump to a section" box shows the picked section (05 Cost and exit load, 04 Risk, 03 Returns, 06 What it invests in, 09 Fund facts and data). |
| MF-24 | Sidebar active on /fund-score-screener | Fixed | `lib/navMenu.ts` `SECTION_ALSO`: /fund-score-screener and /methodology/mf-score count as Mutual funds; the side menu (and the phone's section chip) marks "Mutual funds" there at all 7 widths. |
| MF-28 | Plan label on each row | Fixed | `pages/FundScoreScreener.tsx`: under each name, the AMC and the plan ("Direct", "Regular", "ETF"); the compare tick's label includes the plan. |
| MF-28 | ALL-CAPS names | Fixed | Names go through the site's `displayName` (as /funds does): "SBI LIQUID FUND" → "SBI Liquid Fund". |
| MF-28 | Column widths jump after filtering | Not reproduced | The Gold score list does not load for a test session (the screener answers "No scored fund matches these filters."), so the jump could not be seen or measured; no change made. To check on the live site with a Gold account. |
| MF-35 | Loader instead of blank cards | Fixed | `sippulse/SipPulse.tsx`: the first card shows "Loading SIP data…" while the data comes; it goes when the cards fill. With the data held 3 s: loader at 1.5 s, gone and cards filled by 5.5 s, at all 7 widths. The live `/api/mf/sip-pulse` took 51 s on a cold call and 0.7 s cached (10 Dec): the wait is the server's; the server is not changed here (presentation only). |
| MF-37 | Include plan + option in the labels | Fixed | `mf/FundTable.tsx`: "Compare SBI Nifty 50 ETF, ETF · Growth", "Add …, Direct · IDCW · Monthly · Payout, to your wishlist". Where two rows still read the same because the data has nothing else to tell them apart (SBI Liquid Fund's two "Regular · Growth" schemes, 105274 and 105280), the scheme code is added ("…, scheme 105280"). Measured on /funds: no compare or wishlist label repeats on a page (the repeats left are status notes such as "No checklist…", which say the same thing on purpose). |
| MF-38 | Rows differing only by IDCW frequency | Partly fixed | Where the data carries the frequency, the row says it in full: "IDCW · Monthly · Payout", "IDCW · Quarterly · Reinvestment". For some schemes (SBI Liquid Fund's IDCW rows) the API sends only "IDCW" with no frequency, so those rows still look alike; showing them needs the frequency from the backend (for example from the AMFI scheme name), which is outside presentation-only. |
| MF-38 | Kotak "…optio" truncated | Fixed | `mf/Bits.tsx` `optionWords`: the option is written in full without a trailing "option", and the chip is not cut: 0 of 50 plan chips clipped at any of the 7 widths. |

## Tests

- `frontend/src/mf/mfAudit624b.test.tsx` (new, 18 tests): side menu section for the score screener; plan and option words (IDCW frequency,
  payout/reinvestment, no "…option"); the row labels and the scheme code for look-alike rows; the compare tray's names, plan and ×; the range
  check; the overview scope lines; deeper falls' gap and decimals; the section nav's hold; the score screener's plan line; SIP Pulse's loader.
- Updated for the new wording: `mf/fundWishlist375.test.tsx`, `mf/scoreUp.test.tsx`, `mf/overview468.test.tsx`.

## Widths retested (dark, local build with live data, mocked Gold member)

| Width | Page overflow | MF-08 | MF-15 | MF-16 pager / Back | MF-17 | MF-21 | MF-23 | MF-24 | MF-35 | MF-37 | MF-38 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1920 | 0 | ok | ok | 73 under 65 / 1227 → 1227 | ok | ok | ok | ok | ok | ok | ok |
| 1440 | 0 | ok | ok | 73 under 65 / 1227 → 1227 | ok | ok | ok | ok | ok | ok | ok |
| 1366 | 0 | ok | ok | 73 under 65 / 1227 → 1227 | ok | ok | ok | ok | ok | ok | ok |
| 1024 | 0 | ok | ok | 73 under 65 / 2079 → 2079 | ok | ok | ok | ok | ok | ok | ok |
| 768 | 0 | ok | ok | 124 under 116 / 2244 → 2244 | ok | ok | ok | ok | ok | ok | ok |
| 390 | 0 | ok | ok | 116 under 108 / 1752 → 1752 | ok | ok | ok (jump box) | ok | ok | ok | ok |
| 360 | 0 | ok | ok | 117 under 108 / 1751 → 1751 | ok | ok | ok (jump box) | ok | ok | ok | ok |

MF-13's tip beside the badge and MF-28 could not be seen in a test session (the scores and the Gold list are locked there); both are to be
checked on the live site with a Gold account.
