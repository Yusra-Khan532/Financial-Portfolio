# Task #660: the list of 28 Dec 2026, what was changed and how it was proven

The list is "FULL LIST FROM THE CHECK OF THE WHOLE WEBSITE (28 Dec 2026)" on workspace task #660. A point is done only once the live page is checked;
"built" below means tested here and waiting for the merge.

## Group 1: wrong figures (W) and broken controls (X)

| Point | Cause | Change | Proof |
|---|---|---|---|
| W1 Totals change while the page loads | The sum was shown as soon as the shares had loaded, before funds and ETFs | "Adding up…" until every kind of holding is in (`dashboard/fd/Money.tsx`, `Brief.tsx`, `Frame.tsx`) | `total660w.test.tsx` |
| O4 The total leaves funds and ETFs out without saying so | The plan gate | A line under the total says it counts shares only, with the plans link | `total660w.test.tsx` |
| W3 Results calendar, a day to come | The day's list asked for declared results only | A future day asks for upcoming companies | Browser: 30 Dec opens "3 companies due"; `list660w.test.ts` |
| W4 GIFT Nifty's gap | Compared with a Nifty close of an older session | Only the last completed session's close is used; otherwise no gap, with the reason | `test_world_screen.py` |
| W5 Stress Lab's market value | The value of the stress run was shown beside today's price | The company report's current value, with its date when it differs | `test_stress_api.py` |
| W6 "Reported" counted notices | One company with two notices counted twice | The market line says "notices"; your companies are counted once each | `rework616.test.tsx`, `list660w.test.ts` |
| W7 Alerts tile and bell differ | Two different counts | The tile shows the bell's unread count | `rework616.test.tsx` |
| W8 ETFs on the close of 24 Dec | The ETF job was waiting for its turn | The most traded ETFs take the day's close from NSE's end-of-day file; the ETF job is unchanged and brings the rest | `test_etf.py` (two tests), `test_eod_closing_prices.py` |
| W9 "Updated daily" on the sector pages | The words did not say when | "updated every morning, with the last close" (in the generator) | `sectorPages753.test.ts`, `list660w.test.ts` |
| W11 SIP Pulse "rose most" was a fall | The first of the list was used whatever its sign | "None rose this month" and "smallest fall"; the two net inflow figures say what they count | Browser; `sipPulse550.test.tsx` |
| X1 SIP ring past its card | Fixed width | 240 px at most | Browser, 390 px |
| X2 ETFs, Columns list past the screen | A drop-down wider than the phone | Opens as a sheet from the bottom | Browser: 0 to 390 px |
| X3 Research reports, choosing companies | A box for codes | The site's own company search, with chips | `ResearchReports.test.tsx` |
| X8 A company name in the sector pages opened nothing | The sector was read first | The company is read first (in the generator) | `list660w.test.ts` |
| X9 Company report, Trends "Expand" opened out of view | The order on a phone, and no scroll on a wide screen | The chart is brought into view | `list660w.test.ts` |

Not in this group: W2 (task #942), W10 and X7 (task #751), X5 (task #752), X4 (preview first), X6 (its own change).
