# Task #616 "dashboard update": Step 0 checklist (word for word from the 14 packs)

Source: workspace task #616 (Pranjal Jain, 7 Dec 2026, urgent), description "revamping the whole dashboard", 14 attachments `finlit-dashboard-00..13-*-8dec.zip`.
Each line is copied from the pack's README, COMMON-RULES, FINDINGS or qa.md; a sentence that asks for two things is split. Status: [todo] / [done] / [open: reason].

## Pack 00-overview
- [todo] 1. [README · 00 · Overview: page frame, header, five ] `preview.html` is the whole dashboard; open it in a browser.
- [todo] 2. [README · What this pack covers] Everything around the cards: the greeting header, setup for a persona, Compact / Detailed, Customise (order, width, hide, "In plain words"), the **Today in five figures** strip, the **section bar**, the first-visit **tour**, the **before-the-open** strip, preview note (remove in production).
- [todo] 3. [README · Header] "DASHBOARD" eyebrow, "Good afternoon, <first name>", market status dot, "Monday, 7 December · prices at the close · you hold N shares and follow N more".
- [todo] 4. [README · Header] Right: "Set up for <persona>", Compact/Detailed switch, Customise.
- [todo] 5. [README · Header] Under: "Take the 30-second tour", "Setup 2 of 5" meter.
- [todo] 6. [README · Five figures] Five tiles that each jump to their section: Your money today · Alerts · Results and IPOs · Nifty 50 (sparkline) · FII · DII (bars).
- [todo] 7. [README · Five figures] Phone: one row, scrolls sideways.
- [todo] 8. [README · Section bar] Contained bar, sticky at `top:62px` (56 px on phone): "All sections" then numbered pill buttons (circle number + short name).
- [todo] 9. [README · Section bar] The section in view gets a green tint; a chosen single section is dark.
- [todo] 10. [README · Section bar] Overflow: fade edges and ‹ › buttons; the active pill scrolls into view.
- [todo] 11. [README · Personas (Set up for)] Starting out · Long-term investor (default) · Follows the market daily · Mostly mutual funds · Researches stocks · Invests for income.
- [todo] 12. [README · Personas (Set up for)] Each sets order, hidden cards, density and default tab (`PEOPLE` in `code/partA.js`).
- [todo] 13. [README · Tour] Five steps (five figures, section bar, Your money, Compact/Detailed, Customise).
- [todo] 14. [README · Tour] Starts once on first visit (`tour_done` on the account), replay from the header.
- [todo] 15. [README · Tour] Esc or Skip ends it.
- [todo] 16. [README · Before the open] Weekdays 6:00–9:15 IST: a gold strip above the five figures with US Friday, Asia this morning, gold and the rupee.
- [todo] 17. [README · Before the open] GIFT Nifty waits for a feed (see FINDINGS).
- [todo] 18. [README · Code] `code/` holds the preview source: `partA.js` (data shaping, cards list, personas), `partB.js` (card renderers, chart, Equity table), `partC.js` (render, section bar, events, tour, phone switches), `dash.css`, `build.py`.
- [todo] 19. [README · Code] Data files are the 7 Dec snapshot the preview uses.
- [todo] 20. [COMMON-RULES · Common rules for every dashboard section] The dashboard sits inside the live site frame (header, tape, footer) at `/dashboard`.
- [todo] 21. [COMMON-RULES · 1. Look] Fonts: **Source Serif 4** for card titles, big figures and headings; **Inter** for everything else.
- [todo] 22. [COMMON-RULES · 1. Look] Card titles 26 px serif with the gold section number ("01") in front.
- [todo] 23. [COMMON-RULES · 1. Look] Cards: `var(--card)` background, 1 px `var(--line)` border, 22 px radius, shadow `var(--shadow)`.
- [todo] 24. [COMMON-RULES · 1. Look] Half cards sit two to a row and are balanced to the same height.
- [todo] 25. [COMMON-RULES · 1. Look] Colours only from the site's variables (`--gain`, `--loss`, `--gold`, `--muted`, `--faint`, `--line`, `--bs`, `--s2`).
- [todo] 26. [COMMON-RULES · 1. Look] Every style must work in light and dark.
- [todo] 27. [COMMON-RULES · 1. Look] Tables: header band in `--s2`, uppercase 11–12 px labels, numbers right-aligned with tabular digits, words left-aligned.
- [todo] 28. [COMMON-RULES · 1. Look] Long tables: group bands with dividers (Equity table), sort by clicking a heading (arrow shows direction, `aria-sort` set).
- [todo] 29. [COMMON-RULES · 1. Look] Every list longer than 6 items folds behind "Show all N ▾".
- [todo] 30. [COMMON-RULES · 1. Look] On a phone (≤ 760 px), cards with three or two side-by-side panels show **one panel at a time** with a switch.
- [todo] 31. [COMMON-RULES · 1. Look] **Class names:** prefix new ones (`fd-…`).
- [todo] 32. [COMMON-RULES · 1. Look] One clash (`stk`, an existing 10 px bar) cut a card in half during checks.
- [todo] 33. [COMMON-RULES · 2. Words] Describe; never advise.
- [todo] 34. [COMMON-RULES · 2. Words] No "buy", "sell", "hold", "setup", "entry", "breakout" in FinLit's own words.
- [todo] 35. [COMMON-RULES · 2. Words] No FinLit Prism cut-offs, weights or look-backs on the page.
- [todo] 36. [COMMON-RULES · 2. Words] Trends are **words only** (Strong uptrend, Uptrend, Sideways, Downtrend, Strong downtrend), never scores.
- [todo] 37. [COMMON-RULES · 2. Words] Never name brokers.
- [todo] 38. [COMMON-RULES · 2. Words] No downloads on any plan.
- [todo] 39. [COMMON-RULES · 2. Words] Every card shows its own data date ("Close · 4 Dec", "FY27 · to 4 Dec").
- [todo] 40. [COMMON-RULES · 2. Words] Samples are marked "Sample …" until real data is wired.
- [todo] 41. [COMMON-RULES · 3. Money and privacy] Every rupee amount of the person's money goes through one formatter so **Hide amounts** (eye in Your money, Alt+H) can mask it ("₹ ••••").
- [todo] 42. [COMMON-RULES · 3. Money and privacy] Percentages, counts, scores and share prices stay.
- [todo] 43. [COMMON-RULES · 3. Money and privacy] Never show the account e-mail or the person's portfolio/account names on the dashboard.
- [todo] 44. [COMMON-RULES · 4. Behaviour] Order, width, hidden cards, density (Compact / Detailed) and "In plain words" are saved per account (`dashboard_layout`), not only in the browser.
- [todo] 45. [COMMON-RULES · 4. Behaviour] Section bar: sticky under the header; "All sections" shows one flow; a numbered section button shows that section alone.
- [todo] 46. [COMMON-RULES · 4. Behaviour] Arrows appear when the bar overflows.
- [todo] 47. [COMMON-RULES · 4. Behaviour] Nothing on the dashboard writes data except: Add alert, alert switches, layout saves.
- [todo] 48. [COMMON-RULES · 4. Behaviour] Every other button opens the matching live page.
- [todo] 49. [COMMON-RULES · 5. Done means] `tests/` passes at 1440, 1280, 1024 and 390 px, light and dark: no page sideways scroll, no clipped content, every filter/sort/column/fold works, no console errors.
- [todo] 50. [FINDINGS · Findings that affect the dashboard (7 De] **Dates.** Markets, tape, equity and heatmap show the 7 Dec close; index history (`/api/indices/{code}/history`) ends 4 Dec; NIFTY 500 in "Since added" stops at 4 Dec; Sensex history ends 30 Nov (85,021.02 was shown as current, +2.02%).
- [todo] 51. [FINDINGS · Findings that affect the dashboard (7 De] The preview's market, sector and FII/DII cards are from the 4 Dec close.
- [todo] 52. [FINDINGS · Findings that affect the dashboard (7 De] **One "as of" per card from the data, refreshed by one job after the close.**
- [todo] 53. [FINDINGS · Findings that affect the dashboard (7 De] **Index candles.** FinLit stores index closes only and 5 years at most.
- [todo] 54. [FINDINGS · Findings that affect the dashboard (7 De] Save daily open/high/low/close for every index (the index list already carries today's open/high/low) and backfill.
- [todo] 55. [FINDINGS · Findings that affect the dashboard (7 De] Until then the preview uses public open/high/low with FinLit's closes (all 1,238 Nifty closes match).
- [todo] 56. [FINDINGS · Findings that affect the dashboard (7 De] **Two Sensex codes** exist; pick one.
- [todo] 57. [FINDINGS · Findings that affect the dashboard (7 De] **BSE-only companies** (e.g. 526443) show their code; show the company name.
- [todo] 58. [FINDINGS · Findings that affect the dashboard (7 De] **Plans disagree:** basket limits (Plans page 15/30, FAQ 3/20/100, Query builder 0/100 on Gold) and FinLit AI (60 a month vs "100 of 100").
- [todo] 59. [FINDINGS · Findings that affect the dashboard (7 De] **GIFT Nifty** is not on the site; the before-the-open strip needs a feed.
- [todo] 60. [FINDINGS · Findings that affect the dashboard (7 De] **Upcoming record dates** are not in the events data (only past dividends by year); Week ahead and Dividends need them.
- [todo] 61. [qa · QA · Overview: page frame, header, five ] Section bar: sticky, arrows on overflow, active pill visible, one-section mode and back.
- [todo] 62. [qa · QA · Overview: page frame, header, five ] Personas reorder and hide cards; Customise saves per account.
- [todo] 63. [qa · QA · Overview: page frame, header, five ] Tour starts once, Esc/Skip ends, replay works.
- [todo] 64. [qa · QA · Overview: page frame, header, five ] Before-the-open strip only 6:00–9:15 IST weekdays.
- [todo] 65. [qa · QA · Overview: page frame, header, five ] No page sideways scroll at 1440/1280/1024/390, light and dark.
- [todo] 66. [qa · QA · Overview: page frame, header, five ] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 01-your-money
- [todo] 67. [README · 01 · Your money] **Section:** `#fd-money` on `/dashboard`.
- [todo] 68. [README · 01 · Your money] **Renderer:** `R.money` in `00-overview/code/partB.js`.
- [todo] 69. [README · 01 · Your money] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 70. [README · 01 · Your money] Tabs: **All · Equity · Mutual funds · ETFs · Watchlist** with counts; eye (Hide amounts), expand, ⋯.
- [todo] 71. [README · All] Table, one row per asset class: Value · Today (₹ and %) · 1 year · Share of total (bar) · Score (FinLit Prism for equity "60 Average"; Mutual Fund Score for funds; "Not scored · ETFs get no Mutual Fund Score") · Short-term trend · Long-term trend (words).
- [todo] 72. [README · All] Rows open to detail.
- [todo] 73. [README · All] Total row.
- [todo] 74. [README · All] Under it **Moved most today** (4 chips; phone shows 2 + "Show 2 more") and links to the four portfolio pages.
- [todo] 75. [README · Equity (as on the live dashboard, with m] KPI strip (Value, Today, This week, This month, 1 year).
- [todo] 76. [README · Equity (as on the live dashboard, with m] Toolbar: search ("Search your 114 stocks or an industry"), Any size, Any FinLit Prism, Any peer standing, **Sort** menu (Biggest move first, Today high/low, Prism high/low, Revenue YoY, Profit YoY, Peer standing, Name A–Z), **Columns** picker (Industry, Size, Price, Today, FinLit Prism, Vs its peers, Short-term trend, Long-term trend, Revenue YoY, Profit YoY, Alert; "Back to the usual columns").
- [todo] 77. [README · Equity (as on the live dashboard, with m] Count line ("13 of 114 stocks match · Clear filters · biggest move first").
- [todo] 78. [README · Equity (as on the live dashboard, with m] Table: **group bands with dividers**: Company | Size & price (Industry, size & price when Industry is on) | FinLit reading (green) | Latest quarter · Sep 2026 (blue-grey) | Alert.
- [todo] 79. [README · Equity (as on the live dashboard, with m] First column pinned when the table scrolls sideways.
- [todo] 80. [README · Equity (as on the live dashboard, with m] Letter badge until logos load. 10 rows (6 in Compact), "Show all 114 stocks"; filtered results of 25 or fewer show in full.
- [todo] 81. [README · Equity (as on the live dashboard, with m] Biggest move = largest move up or down.
- [todo] 82. [README · Equity (as on the live dashboard, with m] Revenue/Profit YoY can be words ("Turned profit", "Loss widened", "Loss narrowed").
- [todo] 83. [README · Mutual funds / ETFs] KPI strip and a table per fund type / per ETF (sample in the preview).
- [todo] 84. [README · Mutual funds / ETFs] ETFs carry no Mutual Fund Score.
- [todo] 85. [README · Data] Holdings with quantity and buy price (all accounts the person chose in "Showing"); prices at the close; Prism, band, trend words, peer rank ("Leader 12 of 43"); latest-quarter revenue and profit YoY as on the live Equity table.
- [todo] 86. [README · Data] Rupee amounts are samples in the preview.
- [todo] 87. [qa · QA · Your money] Tabs switch with counts; eye masks every rupee amount of the person's money and nothing else; Alt+H works.
- [todo] 88. [qa · QA · Your money] Equity: every filter, search, sort option and heading sort (both directions) gives the right rows and order; count line correct; Clear filters.
- [todo] 89. [qa · QA · Your money] Columns picker: each column on/off keeps group bands over their columns; first column stays pinned when scrolled; menu stays on screen at 390 and 1024 px.
- [todo] 90. [qa · QA · Your money] Show all / Show fewer; filtered ≤ 25 rows show in full.
- [todo] 91. [qa · QA · Your money] All tab rows open and close; Moved most today folds to 2 on phone.
- [todo] 92. [qa · QA · Your money] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 02-week-ahead
- [todo] 93. [README · 02 · Your week ahead] **Section:** `#fd-week` on `/dashboard`.
- [todo] 94. [README · 02 · Your week ahead] **Renderer:** `R.week` in `00-overview/code/partB.js`.
- [todo] 95. [README · 02 · Your week ahead] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 96. [README · 02 · Your week ahead] Three panels, equal height: **Results** (board meetings on results; your companies first, then "The whole market"), **Analyst and investor meets** (4 rows, "Show all 10", note on re-scheduled meets), **Record dates, AGMs, bonus and splits** (next two weeks; until a date is announced, "Most recent record dates").
- [todo] 97. [README · 02 · Your week ahead] Header chip "Filings to 4 Dec".
- [todo] 98. [README · 02 · Your week ahead] Phone: switch **Results · Analyst meets · Record dates**, one panel at a time.
- [todo] 99. [README · 02 · Your week ahead] Data: company filings of the 116 companies held and followed, 7–13 Dec.
- [todo] 100. [README · 02 · Your week ahead] Upcoming record dates are not in the events data yet (FINDINGS 7).
- [todo] 101. [qa · QA · Your week ahead] Three panels equal height on desktop; phone switch shows one panel.
- [todo] 102. [qa · QA · Your week ahead] "Show all 10" opens and closes.
- [todo] 103. [qa · QA · Your week ahead] Dates and "Filings to <date>" match the data.
- [todo] 104. [qa · QA · Your week ahead] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 03-alerts
- [todo] 105. [README · 03 · Alerts] **Section:** `#fd-alerts` on `/dashboard`.
- [todo] 106. [README · 03 · Alerts] **Renderer:** `R.alerts` in `00-overview/code/partB.js`.
- [todo] 107. [README · 03 · Alerts] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 108. [README · 03 · Alerts] Folds away: header shows "N new" and Hide/Show.
- [todo] 109. [README · 03 · Alerts] It opens by itself only when there is a new alert since the last look (stored per account), otherwise it stays folded to one line.
- [todo] 110. [README · 03 · Alerts] Two columns: **Triggered** (sector rotation and results alerts with date chips; "None set by you yet" line) and **N of your 30 industries changed state** (state chips from → to, share of your shares), link to Sector Pulse.
- [todo] 111. [README · 03 · Alerts] Actions: Automatic N, Set by you N, Create an alert.
- [todo] 112. [README · 03 · Alerts] Phone: switch **Triggered · Your industries**.
- [todo] 113. [qa · QA · Alerts] Folded by default with no new alert; opens by itself when one arrives; Hide/Show remembered.
- [todo] 114. [qa · QA · Alerts] Phone switch Triggered · Your industries.
- [todo] 115. [qa · QA · Alerts] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 04-news-results-ipos
- [todo] 116. [README · 04 · News, results and IPOs] **Section:** `#fd-news` on `/dashboard`.
- [todo] 117. [README · 04 · News, results and IPOs] **Renderer:** `R.news` in `00-overview/code/partB.js`.
- [todo] 118. [README · 04 · News, results and IPOs] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 119. [README · 04 · News, results and IPOs] Switch **Your stocks · Whole market**.
- [todo] 120. [README · 04 · News, results and IPOs] Three equal panels with icon, title, count and link: **Just reported** (profit YoY pill, "profit, YoY"), **IPOs open now** (board, price band, size; "Closes today/tomorrow" pill; "× subscribed"; no grey-market premium ever), **Filings** (latest filings; says when none are from your stocks).
- [todo] 121. [README · 04 · News, results and IPOs] Rows share one minimum height so panels line up.
- [todo] 122. [README · 04 · News, results and IPOs] Phone: switch **Just reported · IPOs · Filings**.
- [todo] 123. [qa · QA · News, results and IPOs] Your stocks / Whole market switch; three equal panels; no GMP anywhere.
- [todo] 124. [qa · QA · News, results and IPOs] Phone switch.
- [todo] 125. [qa · QA · News, results and IPOs] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 05-dividends
- [todo] 126. [README · 05 · Dividends] **Section:** `#fd-income` on `/dashboard`.
- [todo] 127. [README · 05 · Dividends] **Renderer:** `R.income` in `00-overview/code/partB.js`.
- [todo] 128. [README · 05 · Dividends] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 129. [README · 05 · Dividends] Half card.
- [todo] 130. [README · 05 · Dividends] Two tiles: Received since 1 Apr (₹, sample in the preview; masked by Hide amounts) and Payouts (119 from 92 of your 114 companies, real).
- [todo] 131. [README · 05 · Dividends] **Payouts by month** bars (Apr→now).
- [todo] 132. [README · 05 · Dividends] **Coming up**: record dates once filed, with amount per share; until then a plain line.
- [todo] 133. [README · 05 · Dividends] Link: Dividends on Equity portfolio.
- [todo] 134. [README · 05 · Dividends] Chip "FY27 · to 4 Dec".
- [todo] 135. [qa · QA · Dividends] Hidden amounts masked; payouts count matches events data; bars match months.
- [todo] 136. [qa · QA · Dividends] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 06-your-funds
- [todo] 137. [README · 06 · Your funds this week] **Section:** `#fd-funds` on `/dashboard`.
- [todo] 138. [README · 06 · Your funds this week] **Renderer:** `R.funds` in `00-overview/code/partB.js`.
- [todo] 139. [README · 06 · Your funds this week] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 140. [README · 06 · Your funds this week] Half card, balanced with Dividends.
- [todo] 141. [README · 06 · Your funds this week] Stacked sections: **SIP debits this week** (one line each: fund, plan, amount, date pill; note to keep money in the bank a day before), **Fund manager changed**, **Slipped in its category** (quartile move, link to compare).
- [todo] 142. [README · 06 · Your funds this week] "Sample funds" chip until fund data is wired; use generic fund names, never real scheme names in samples.
- [todo] 143. [qa · QA · Your funds this week] Equal height with Dividends; nothing clipped at any width (the old `stk` clash).
- [todo] 144. [qa · QA · Your funds this week] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 07-the-market
- [todo] 145. [README · 07 · The market] **Section:** `#fd-market` on `/dashboard`.
- [todo] 146. [README · 07 · The market] **Renderer:** `R.market` in `00-overview/code/partB.js`.
- [todo] 147. [README · 07 · The market] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 148. [README · 07 · The market] **Chart**: TradingView Lightweight Charts v5 with the Advanced screener's settings (candles with wicks, 50 EMA #f59e0b, 200 EMA #6366f1, crosshair readout O H L C and change, price line).
- [todo] 149. [README · 07 · The market] Switches: Nifty 50 / Sensex · D / W · Candles / Bars / Line · 1M 6M 1Y 3Y 5Y (ranges longer than the stored history are disabled with the reason).
- [todo] 150. [README · 07 · The market] Attribution line "Charts by TradingView Lightweight Charts™".
- [todo] 151. [README · 07 · The market] Stats row: period high, low, from the low, change, below the high.
- [todo] 152. [README · 07 · The market] **Indices table** (header row, not hoverable, sorts by heading): Nifty 50, Sensex, Bank, Midcap 100, Smallcap 100, IT, India VIX.
- [todo] 153. [README · 07 · The market] **Breadth** with an index picker ("All listed companies" or any index): rising / unchanged / falling bar, "What it adds up to" line, weighted move vs the average member.
- [todo] 154. [README · 07 · The market] Data: daily OHLC per index (FINDINGS 2), 50/200-day EMA from closes.
- [todo] 155. [qa · QA · The market] Every chart switch and range; disabled ranges explain why; crosshair readout; Sensex dates real.
- [todo] 156. [qa · QA · The market] Indices table not hoverable, sorts by heading.
- [todo] 157. [qa · QA · The market] Breadth picker updates counts and the line.
- [todo] 158. [qa · QA · The market] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 08-sectors
- [todo] 159. [README · 08 · Sectors and industries] **Section:** `#fd-sectors` on `/dashboard`.
- [todo] 160. [README · 08 · Sectors and industries] **Renderer:** `R.sectors` in `00-overview/code/partB.js`.
- [todo] 161. [README · 08 · Sectors and industries] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 162. [README · 08 · Sectors and industries] Left: **Today's move · 22 sectors · companies above ₹100 crore**: up/down bars, 5 up + 5 down then "Show all 22 sectors".
- [todo] 163. [README · 08 · Sectors and industries] Right: switch **Sectors · Industries**; your shares by Sector Pulse state vs the market; your sectors with share and state, opening to their industries.
- [todo] 164. [README · 08 · Sectors and industries] Chip "Sector Pulse · week to 4 Dec"; "N things to know".
- [todo] 165. [qa · QA · Sectors and industries] Show all 22 sectors; Sectors/Industries switch; sector rows open.
- [todo] 166. [qa · QA · Sectors and industries] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 09-fii-dii
- [todo] 167. [README · 09 · FII / DII flows] **Section:** `#fd-flows` on `/dashboard`.
- [todo] 168. [README · 09 · FII / DII flows] **Renderer:** `R.flows` in `00-overview/code/partB.js`.
- [todo] 169. [README · 09 · FII / DII flows] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 170. [README · 09 · FII / DII flows] Half card.
- [todo] 171. [README · 09 · FII / DII flows] FII/FPI net and DII net (₹ crore, days of buying/selling), 30-session bars (hover a bar for the day), totals for 30 sessions, link to full data.
- [todo] 172. [README · 09 · FII / DII flows] Chip "NSE provisional · <date>".
- [todo] 173. [qa · QA · FII / DII flows] Bars hover; totals add up.
- [todo] 174. [qa · QA · FII / DII flows] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 10-global-markets
- [todo] 175. [README · 10 · Global markets] **Section:** `#fd-global` on `/dashboard`.
- [todo] 176. [README · 10 · Global markets] **Renderer:** `R.global` in `00-overview/code/partB.js`.
- [todo] 177. [README · 10 · Global markets] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 178. [README · 10 · Global markets] Half card.
- [todo] 179. [README · 10 · Global markets] Region tiles US · Europe · Asia (average move); table for the chosen region: index, place, last, 1D, 1W, 1M, 1-month sparkline (sorts by heading); commodities and currency/yields boxes.
- [todo] 180. [README · 10 · Global markets] "N of 7 open" and local time chip.
- [todo] 181. [qa · QA · Global markets] Region tiles switch the table; table sorts.
- [todo] 182. [qa · QA · Global markets] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 11-index-heatmap
- [todo] 183. [README · 11 · Index heatmap] **Section:** `#fd-heat` on `/dashboard`.
- [todo] 184. [README · 11 · Index heatmap] **Renderer:** `R.heat` in `00-overview/code/partB.js`.
- [todo] 185. [README · 11 · Index heatmap] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 186. [README · 11 · Index heatmap] Index picker (14 indices), Sort (biggest gain first…), **Grid · List**.
- [todo] 187. [README · 11 · Index heatmap] Grid: every stock the same size, coloured by the day's move, dot on stocks you hold, BSE codes shown as names.
- [todo] 188. [README · 11 · Index heatmap] Compact and phone: top 10 and bottom 10 with "Show all 50".
- [todo] 189. [README · 11 · Index heatmap] List: two columns, 16 rows then "Show all 50 stocks".
- [todo] 190. [README · 11 · Index heatmap] Footer: up/down count, weighted move, legend.
- [todo] 191. [qa · QA · Index heatmap] Index and sort pickers; Grid/List; folds on phone and Compact; holdings dot.
- [todo] 192. [qa · QA · Index heatmap] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 12-screens-baskets
- [todo] 193. [README · 12 · Your screens and baskets] **Section:** `#fd-screens` on `/dashboard`.
- [todo] 194. [README · 12 · Your screens and baskets] **Renderer:** `R.screens` in `00-overview/code/partB.js`.
- [todo] 195. [README · 12 · Your screens and baskets] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 196. [README · 12 · Your screens and baskets] Off by default except for "Researches stocks".
- [todo] 197. [README · 12 · Your screens and baskets] Each followed ready-made list: "+0 joined · 1 left since 4 Dec" (real from the screener history), opens Changes on the screener (Phase 1 pack 01).
- [todo] 198. [README · 12 · Your screens and baskets] Each saved basket: change chip and link to its Changes tab (Phase 1 pack 02).
- [todo] 199. [README · 12 · Your screens and baskets] Samples marked until baskets exist.
- [todo] 200. [qa · QA · Your screens and baskets] Counts match the screener history endpoint; links open Changes.
- [todo] 201. [qa · QA · Your screens and baskets] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Pack 13-learn-shortcuts
- [todo] 202. [README · 13 · Learn and Shortcuts] **Section:** `#fd-learn` on `/dashboard`.
- [todo] 203. [README · 13 · Learn and Shortcuts] **Renderer:** `R.learn` in `00-overview/code/partB.js`.
- [todo] 204. [README · 13 · Learn and Shortcuts] Screenshots in `screenshots/` (desktop light and dark, phone).
- [todo] 205. [README · 13 · Learn and Shortcuts] **Learn** (half): term of the day from the glossary (definition, formula, where to find it) and the next thing to learn for the persona.
- [todo] 206. [README · 13 · Learn and Shortcuts] **Shortcuts** (off by default): Alerts, screener, calculators; all are also in the top menu.
- [todo] 207. [qa · QA · Learn and Shortcuts] Term links open the glossary.
- [todo] 208. [qa · QA · Learn and Shortcuts] 1440, 1280, 1024 and 390 px, light and dark: no sideways page scroll, nothing clipped, no console errors.

## Standing rules (TASK-PROMPT)
- [todo] 209. [standing] numbers correct and current, and every blank says why
- [todo] 210. [standing] describe, never advise (no buy, sell, hold, target, "best")
- [todo] 211. [standing] the disclaimer stays
- [todo] 212. [standing] Silver and Gold see what their plan allows
- [todo] 213. [standing] desktop and phone, light and dark
- [todo] 214. [standing] no job is stopped or weakened
