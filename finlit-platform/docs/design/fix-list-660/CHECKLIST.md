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

## Group 2: faults on the phone (P) and four texts

| Point | Cause | Change | Proof |
|---|---|---|---|
| P1, P2 | The page never told the phone's browser that light mode is meant, so its own dark mode recoloured it; a first visit ignored a dark phone | `light only` on the page, the address-bar colour follows the theme (built on 2 Jan 2027: the live check found it missing), a first visit on a dark phone opens dark | theme.test; browser: dark and light phone, dark desktop |
| P3 | Each page styled its own date box | One shared rule | Browser: XIRR boxes 44 px, inside the card |
| P4 | Text under 16 px in the sector search box; the list opened over it | 16 px, the list opens below | list660p.test |
| P5 | The Columns list had no way to close | Done button; a tap outside or Esc closes it | list660p.test, browser |
| P7 | Name, code, size and date shared one line of the card | The name has its own line | list660p.test |
| P8 | Chips and controls overlapped on Compare | Chips under the box, one Prism number | Browser |
| P9 | The DCF showed the example's numbers as if they were the reader's | "No value yet" until the reader starts; a thin strip that hides while typing, and is not drawn at all while it is away (2 Jan 2027: 12 px of it still showed on a phone) | Dcf732, DcfFields |
| P10 | The AI summary stood last in the call window | It comes first | list660p.test |
| P12 | The guide was open on every first visit | Closed first; the box is on the first screen | queryBuilder501, browser |
| P13 | A bin beside the bell on every row; codes before names | On a phone the bin is inside Details; the name comes first | Watchlist.test; a signed-in phone after the merge |
| P14 | The closed Global Desk pages were linked from an open page | The driver library is linked only while the desk is open; no menu, footer or open page links to the desk, the calendar or the pre-open brief. News Journal stays in the menus (the owner, 29 Dec 2026) | WorldMethodology test |
| P15 | "Ctrl K" on touch screens | Hidden there | Browser |
| P17 | AMFI's bracket about segregated portfolios was part of the name | Left out of the list; the fund's own page keeps it | list660p.test |
| P18 | The calendar sent codes only; every filing was listed | Company names; rows that say nothing and repeats are left out and counted under the table | list660p.test |
| P19 | "Net" shown on days without one | Shown only when it is not zero | deals727 |
| P20 | Every link of the footer was open, some twice | Six folds on a phone, each link once | SocialFollow549, browser: 710 px |
| P21 | Four old texts | Corrected; no arrow at zero | glossaryPack, Glossary tests |

Not in this group: P6 (#659), P11 (preview first), P16 (#751). The Global Desk's own tab bar is left for its opening: members see it only then.

## Group 2 also holds O1

| Point | Cause | Change | Proof |
|---|---|---|---|
| O1 | FinEdge files the BSE indices days late, and Dhan's closing levels were dropped at midnight | The closing levels are kept until the next ones and used for every index whose FinEdge row is older; only a level read from 15:50 on, once the closing auction is over, counts as a closing one (task #960); while it is missing it is asked for again until 23:00; a level older than the page's date shows its own date | test_indices_dhan (660), list660p.test; the live page on the evening after the merge |

## Group 3: X6, pages that slide sideways at 320 px

| Page | What was too wide | Change | Proof |
|---|---|---|---|
| Dashboard (40 px) | The tour and setup buttons and the heat map's scope could not wrap | They wrap at 345 px and under | Demo build at 320 and 344 px: 0 px over |
| World markets (30 px) | The New York table's cell padding | 4 px at the sides | Built site at 320 px: 0 px over |
| Sharpe, Sortino (16 px) | The guide's heading and button in one row | The row wraps | Demo build: 0 px over |
| Prism report (10 px) | Chart boxes of at least 300 px | At least 300 px or the width there is | Built site; the full report needs a Gold screenshot |
| Superinvestors (20 px) | The drop-down takes the width of the longest investor name | It may shrink | Built site with sample data; needs a Gold screenshot |
| Research reports (62 px) | Three choices in one row | Fixed with X3 in group 1 | Built site at 320 px: 0 px over |
| SIP calculator (14 px), home page (2 px): found on the way | Form rows; the headline's second line | They wrap | Demo build |

The site header for visitors ("Start free") is 22 px too wide at 320 px; pull request 2906 (#937) already rebuilds that header, so it is checked there and not changed here.
The team's width check is `npm run layout-guard` (`ui-check` reads colours and sizes, not widths): 344 and 320 px and the pages above are now in it.

## Group 4: points the owner decided

| Point | Cause | Change | Proof |
|---|---|---|---|
| O7 | The Services page and its links were still open | Not in this pull request: the page got new wording and a repaired form on 31 Dec 2026, so the owner is asked again whether it is hidden; the change is ready apart | waits for the owner |
| O8 | The Forecast sent and showed the model's weights to every member | The server sends them only to people who may see everything; the page shows no weight, no "adds" and no totals; the cache keeps the two answers apart | test_outlook, outlook.test, list660p.test |
| O2 | A fund's price in pence stood in for the FTSE 100 | The index level, or a dash with its reason; never the fund | test_world_markets |
| O3 | In a month when a kind of fund lost money the shares passed 100% or fell below 0 | Rupees instead of a share in such a month, and the note says why | sipPulse550 |
| O5 | One class name was used by two pages | Renamed on Companies | build, browser |
| F8 | "Click", "hover" and "Ctrl" on touch screens | Tap words on a phone (lib/touchWords.ts); the portfolio pages are left for #929 | list660p.test |

## Group 5: other screens

| Point | Cause | Change | Proof |
|---|---|---|---|
| O6 | The home page promised WhatsApp and email alerts; emails are off and no test WhatsApp has been recorded as received | Both promises are gone; the "Every pillar" line changes on the day #930 goes live | list660p.test |
| F4 | Buttons and links of 14 to 30 px | 40 px for a finger; an i keeps its small ring with its 44 px area. 2 Jan 2027: the live check measured eighteen pages and found about 150 controls still under 40 px (Discover's tabs, Block deals' companies, the ETF page's lists, SIP calculator); they have it too | Browser: eighteen pages, by touching each control; list660p.test |
| F6 | 10 to 11.5 px text | 12 px at least on Block deals (23% was smaller) and Discover (3%); News is with #752 | Browser: 0% |
| F7, G2 | Boxes under 16 px on phones and iPads | 16 px on every touch screen up to 1024 px | Browser at 820 px, twelve pages |
| F9 | The + button came back while the page still moved, so it crossed what stood below it | It hides while the page moves; its whole circle is measured | Browser, scrolling up: Companies 3 and Compare 5 crossings before, none after |
| F10 | The questions card ran from edge to edge | The page's own margins | Browser: 14 to 376 of 390 px |
| F11 | The hint was longer than the box | A short hint on a phone | Browser at 344 px: needs 130 px, has 218 |
| F12 | Notices were remembered for one visit only, and the card covered the title | Once in a browser; the summary once a day; below the title | Browser: 237 px, title ends at 219; none on the next pages |
| G1 | Header, section bar and the page's own bar kept half of a phone on its side | Only the header stays | Browser at 844 x 390 |
| G6 | White on mid-green and mid-red heatmap steps: 3.3 to 3.9 to 1 | 4.5 to 1 or better on every step, light and dark; the Discover plans link too. News is with #752, the screener with #659 | list660p.test; Results, Sector Pulse and India economy measured, none found |
| G7 | A fact that is a date was printed as stored | 26 Dec 2016 | list660p.test |
| G8, M17 | The number stood on the words; the photo stopped at 320 px | The number stands above; the photo fills the column | Browser |
| M2 | Markets read the S&P 500 only from FRED, a working day late | S&P 500, Nasdaq, Dow and Nikkei read the closes World markets stores, FRED behind them | test_world_markets |
| M3 | A closed section kept 58 px for its chart's hidden button | Closed sections line up as one list | Browser |
| M4 | A long symbol pushed the price under the next column | The price has its own line; the wide tables slide | Browser |
| M5 | Words were drawn before the lines | Drawn after, with an edge; crowded neighbours are left out | Browser, list660p.test |
| M6 | The first column had no smallest width | 150 px on a phone | list660p.test; the page itself needs Platinum |
| M13 | One count of 846, one of 901 | One count: 901 added or changed | glossaryPack, Glossary tests |
| M16 | Opening one question closed another, which moved the page | Each opens on its own | Browser |
| M18 | Not seen again: no card passes its panel at 390, 1100 or 1440 px | None | Browser, sample member |

## Group 6: notes, the dashboard's jump and the slow block

| Point | Cause | Change | Proof |
|---|---|---|---|
| F5 | A title="..." note shows only under a resting mouse | On a touch screen a tap opens it; the next tap, a scroll or Esc closes it. A link or a button keeps its own tap, so a note on one stays for the mouse | tapTitle.test; browser: Results, ETFs, company report |
| M9 | On a phone each section grew as it loaded (Market today 619 to 1,228 px) | Each starts with its last height, or a measured one on the first visit | heldHeight.test; browser as a Gold member: 4 px at most |
| S2 | The first request of the day worked out the whole answer (BANKBEES 5.7 s) | The last answer is served at once and refreshed behind it. The Global Desk's two are closed to members, so they stay for its own task | test_last_answer_660 |

Approved on 29 Dec 2026, built in pull request 2969, seen on the live site on 2 Jan 2027: X4, P11, F1, G4, M14 (names without Ltd or Limited) and F3. In F3 the live check found one fault: SIP Pulse's first-visit tour opened every section on a phone and left them open (17 screens instead of 7); the tour now folds them again when it ends (fold660.test, browser).

Still open: S3 (see below); F2 waits for the parts of #929; P16 is with #751.

# The lists of 27 December 2026 (notes 7309 and 7518)

Every point was first looked at on the live site on 1 January 2027 (1366 x 768 and a 390 px phone). "Browser" means: this branch's build opened with the live site's own data, read only; a signed-in view uses a stand-in for the account's answer.

| Point | Cause | Change | Proof |
|---|---|---|---|
| A2 | The fund report's reset gave its headings the body font | Source Serif for the name and section titles | list660q.test; browser |
| A4 | A signed-in member saw the door to the dashboard and the visitor's start button | On a phone only the door stays for a member | list660q.test |
| A6 | The Glossary drew the letters twice | One letter bar | Glossary tests; browser |
| A9 | India VIX had its note on one page only | One sentence (VIX_NOTE) on Markets today and both Dashboard places | list660q.test |
| B5 | The announcement's text had the narrowest column, and long names ran over the next one | Fixed widths, the text has the widest; names and categories wrap | Browser as Gold, 1366 and 390 px: 537 px for the text |
| B2 | Six pages each drew their own lock, and the button said "Unlock with Gold" though Gold cannot be bought yet | One lock card (components/PlanLock.tsx), approved by the owner on 1 January; "Tell me when Gold opens", and the plan page it opens says which press asks for it | list660q.test, gate411.test; browser: Market events, fund report, screener |
| B7 | The Stock screener opened with one figure, and matches of "Search filters" stood about 800 px lower | Price, 1-day change, market cap, P/E, ROE and 1-year return; matches stand right under the box; the table fits 1366 px | test_screener_04; browser: 914 of 914 px |
| B8 | Results mixed companies without figures among the others and closed every figure | Companies with figures first, newest first; revenue open to everyone | test_results; browser |
| B9 | "This list is full: 0 stocks on Free" | "Comes with Gold" in the box, "Watchlists come with Gold" (task #959; was Equity Portfolio) in the empty list | list660q.test; browser |
| B10 | Two rows of controls and each chart's own settings stood above the plot, which began at 587 px | One row, the settings under the chart, saving and sharing behind one button; approved by the owner on 1 January | list660q.test; browser at 1366 x 768: the first plot from 381 to 681 px |
| C5 | "cr", "crore" and "Cr" beside figures | "Cr" beside figures on the four pages named (Block deals, DCF, Reverse valuation, Fund trends), Discover, the dashboard and the articles. Sentences that name the unit, file downloads, FinLit AI's answers and the Academy's lessons keep "crore" | list660q.test, assume621.test; no hyphen stands for a minus on the four pages named |
| C7 | Five counts from five places; A to Z and the Dashboard also counted names that no longer trade | The screener's count everywhere; the words "5,600+" come from lib/companyCount.js. Results and Superinvestors count something else and now say what | list660q.test, headFigures660.test |
| C9 | The price strip knew ten pages by name | The whole Markets and Results group, except the News Journal (a reading page) | list660q.test; browser: Results, Seasonality |
| C10 | "New" was written by hand, with no end date | One NewTag with the day each feature came; it goes after 14 days | list660q.test |
| C11 | Compare printed the Prism parts as they are stored, with decimals, to Gold members | Whole numbers in the bars and the notes | list660q.test; browser as Gold with stand-in scores |
| D | FinEdge's name on public pages | "the data provider". Admin pages keep the name | list660q.test, test_superinvestors |
| L | With All pages open at 1366 px a headline had 54 px, and Discover's tabs touched | The reader stands below the list, an empty Tone column goes, tabs are as wide as their words | Browser: 500 px; no tab touches the next |
| M | The search waited for the news search (10.5 s on "infosis"), and a question's words were searched as a name | Each group shows as it arrives; question words are left out; a calculator asked for by name comes first | searchPanel750.test, searchOverlay750.test; browser: "infosis" answers in 0.8 s |

In other branches of #660 or other tasks: A3 (#930), A5 and C1 (F3), B4 (O2), B6 and B11 (#751), C6 (O11), C8 (G7), 7518 A (O1), F (O3), G (O6), I (O4), J (O5), K (#752), N (O8).
Kept as they are, as the list says: A7, A8, A10. C2 was taken off the list by note 7518.
Waits for the owner or the lawyer: B1, B3, H, C12. C3 and C4 after #929, C13 after #930 and #937 are live.
C14 and E: the signed-in and real-device checks, after the release.

## S3, the Status page (server log read on 1 January 2027)

Cause: the server runs short of memory. "Company report data" failed 5 of its last 100 checks, each time only because the answer took 3.5 to 12.7 s (the limit is 3 s; the status was 200); asked at a quiet moment it takes 0.3 to 0.4 s. Deploys that restarted the website in place, an image built on the server and the website's container stopped at its memory limit account for the rest.
Changed here, without touching a job: "Background jobs" was red all the time because two data sets wait for files uploaded by hand, so a job that really failed sent no new mail; jobs and data freshness are now two checks, both for administrators and both mailing. Each record says how long it is, as 100 checks are 1 h 39 min of one service and 8 hours of another. Proof: test_status_checks_660, test_monitoring, monitorText.test.
Not changed: the 3 s limit (a higher one would hide real waiting). Still open until the page shows 99% or more for a full day, which needs the memory work of #898 and #899.
