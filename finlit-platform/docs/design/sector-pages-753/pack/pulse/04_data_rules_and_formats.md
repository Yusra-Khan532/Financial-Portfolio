# 04 · Data rules and formats (both pages)

The preview runs on a snapshot of the live data to the close of **Tue 15 Dec 2026** (industry stock lists: 16 Dec). The live build uses the live APIs. Every figure on both pages must come from the rules below, so that every section agrees with every other section. Where this file says "the API", the field already exists on the live site unless it is marked **new**.

## 1. What is counted
- **Counted stocks:** 1,208 actively traded NSE stocks at today's close. Stocks that are too small, too thinly traded or too recently listed are left out; the list is reviewed on the first trading day of each month. Use one figure everywhere (header, guide, every "of N"). The live help text says 1,240 (`stocks_counted`); the header says 1,208. Use the counted figure for the close shown.
- **Sectors:** 22 NSE sectors. **19 with a reading** and **3 too small** for one (Diversified 5, Forest Materials 2, Utilities 6). Same line on both pages: "19 sectors read, 3 too small" (Pulse) and "19 sectors ranked, 3 too small" (Rotation). Sectors that are too small still appear in search and on their sector pages; they just have no state, box or rank.
- **Industries:** 38 with a reading on Sector Pulse, 37 ranked on Sector Rotation (an industry needs enough stocks; one with 15 or fewer shows all of its stocks and no "weakest" list).
- **Duplicate sector:** the live list has a stray "CHEMICALS" (0 counted stocks) next to "Chemicals". Remove it on the back end. Ranks then run 1–19 without a gap.
- **Display names:** "Oil, Gas & Consumable Fuels", "Media, Entertainment & Publication", "Paper, Forest & Jute Products" (with commas), the same everywhere. Company names in proper case ("KDDL", not "Kddl"; "Kolte-Patil Developers", not "Kolte - Patil").

## 2. Sector Pulse: the state and its figures
| Figure | Rule | Shown as |
|---|---|---|
| State | From the API (D Bouncing back after a deep fall, U Bouncing back, R Rising together, L Losing steam, B Below trend, N No clear signal). One state per weekly close. | Pill with arrow icon |
| Turning up / not rising | D, U and R are "turning up"; L, B and N are "not rising". The Today chart puts turning-up counts above the line and the others below. | — |
| Stocks rising | round(counted × share above the medium trend ÷ 100). Medium trend ≈ the average price of about the last month. | "16 of 36" + bar; the % in the tooltip |
| Short / medium / longer trend | Share of counted stocks above their short (last few weeks), medium (≈ 1 month) and longer (≈ 2½ months) average price | % with a small bar |
| Below 1-yr high | How far the sector, its stocks averaged equally, is from its highest close of the past year. At −0.05% or closer it reads "at its high". | "8.1% below" (one decimal) |
| Last broad bounce | Sessions since most of its stocks last turned up together, and whether it came after a fall or a deep fall | "126d ago · after a fall" |
| Weeks in its state | Length of the run of the current state at the end of the weekly list | "4 wk", "14 weeks" |
| Usual stay | The middle (median) length of finished runs of that state across all sectors over the history held | "usually about 3" |
| Last 6 months | One square per weekly close, coloured by that week's state; the current week is outlined | 26 squares |
| Held up | Share of counted stocks that held up through the sector's latest fall, from FinLit's held-up measure. Higher is better. | % |
| Standout stocks | A stock at a new 1-year high while its own sector is still well below its high. **Strong:** well clear of its old high. **Early:** only just past it. | Count; list with "Today / N sessions ago" |
| Early sign | Still Below trend, but most of its stocks are already above their short trend: a bounce may be forming | Label in the guide and tooltips |

**Fixes:** the Healthcare last broad bounce is dated 15 Apr **2025** in the API ("414d"). It should be 15 Apr 2026 (about 166 sessions). Week labels use the Friday close (one week is labelled Sun 8 Nov; it should be Fri 6 Nov).

## 3. Sector Rotation: the box and its figures (one rule everywhere)
**Yardstick:** the average sector (equal weight).

| Figure | Rule |
|---|---|
| 6 months | Sector's 6-month return minus the average sector's, in % points |
| Last month | Sector's last-month return minus the average sector's, in % points |
| **Box** | 6 months ≥ 0 → **Ahead**, else **Behind**; last month ≥ 0 → **gaining**, else **slowing**. So: Ahead and gaining (AG), Ahead but slowing (AS), Behind but gaining (BG), Behind and slowing (BS). |
| Box at each of the last 8 weekly closes | The same rule applied to that week's two numbers (the API's weekly tail). |
| Last week's box | The box at the previous weekly close (from the same 8-week list) |
| Changed box this week | Last week's box ≠ this week's box |
| Weeks in its box | The run of the current box at the end of the 8-week list. If the whole list is the same box, show "8+ weeks". |
| Usual stay in a box | Ahead and gaining 6, Ahead but slowing 5, Behind but gaining 3, Behind and slowing 5 (weeks; from history) |
| ↺ mark | Last month goes the other way to the 6 months (one is + and the other −) |
| Rank | From the API rank, which blends several periods (so it can differ from the 6-month order). Renumber 1…N over the sectors with a reading, with no gaps. Show "#7 of 19". **Dev:** put the formula in the (i) tip. |
| 4-week move | Rank 4 weeks ago minus rank now: ▲ up, ▼ down, "no change" when 0 |
| Best / worst | Best and worst rank over the last 6 months |
| May change box next week | Did not change this week **and** last month is within 0.3 points of the average (either side). It shows which box it could move to: slip to (box with "slowing") if last month is ≥ 0, move to (box with "gaining") if it is < 0. |
| What a change means | From → to, word for word: see `02_info_texts_and_labels.md` (Turnaround, Early turn, Now ahead, Bounce faded, Slowing, Lead lost, Back to gaining, Sharp fall, Back ahead, Mixed) |

This replaces the live mix of labels, where the box label, "weeks in box" and "changed this week" disagree. For example, Services is labelled Ahead and gaining with last month at −1.5%, and Textiles is "in Ahead and gaining for 15 weeks" though on the 13 Nov close its last month was behind. On the 15 Dec close the rule gives: changed this week = Capital Goods (AG→AS), Services (AG→AS), Consumer Durables (BS→AS); last week 2 / 8 / 1 / 8, this week 2 / 6 / 4 / 7 (BG / AG / AS / BS).

## 4. Both pages read together
- **Zone** of a sector (Price checks matrix, "Both pages" column, Strong/mixed/weak lists): it is **turning up** if its state is R, U or D (D sits in the U row, "incl. after a deep fall"). It is **ahead** if its box is AG or AS. Turning up + ahead = **Strong on both**; not turning up + behind = **Weak on both**; anything else = **Mixed**.
- Matrix rows (top to bottom): Rising together, Bouncing back, Losing steam, Below trend. Columns (left to right): Behind and slowing, Behind but gaining, Ahead but slowing, Ahead and gaining. A sector with no box is "not ranked" and counted in the lead sentence.

## 5. Price against results (Pulse "Against results" tab, Rotation "Ranking checks")
- Quarter: **Jul–Sep 2026 (Q2 FY27)** on both pages. Market's typical company: revenue +16.8%, profit +10.8% year on year (the middle company).
- For each industry: number of companies that reported ("cos"), the middle company's revenue and profit growth, and **Vs market**: Ahead / In line / Behind.
- A sector shows up to three of its industries, largest first; "N more industries" opens the rest in place.
- **Read together** for a sector, from its industries' Vs market: A = Ahead count, B = Behind count, I = the rest.
  - No industries with results → **No results yet**.
  - A > B and A ≥ I → results **ahead**; B > A and B ≥ I → results **behind**; A = 0 and B = 0 → results **in line**; otherwise **Mixed by industry**.
  - Price side: Pulse uses the state (turning up = strong, else weak). Rotation uses the box (ahead = ahead, else behind).
  - Labels, Pulse: Price weak, results ahead · Price weak, results in line · Price strong, results in line · Both ahead · Both behind · Price strong, results behind · Mixed by industry · No results yet.
  - Labels, Rotation: the same with "Price behind" / "Price ahead" in place of "Price weak" / "Price strong".
- Default order: your sectors first, then by stocks rising (Pulse) or rank (Rotation).

## 6. Stocks inside a sector (Inside a sector, opened full-table rows, drawer)
| Figure | Rule |
|---|---|
| Strongest 12 | The 12 best 6-month returns among its counted stocks. Stocks with no return go last (live lists Hindware Home Innovation first with no return). |
| Opened row: Stocks tab | Top 10 and bottom 5 by 6-month return (industries with 15 or fewer stocks: all of them), the middle stock's return, and the count |
| Against its peers | Leader / In line / Laggard against its own **sub-industry** over 6 months; No label when it has too few peers. The tooltip explains that a big riser can be In line when its peers rose as much. |
| In its sector | Which quarter of the sector its 6-month return falls in: Top / Second / Third / Bottom quarter |
| Prism Fundamental | 0–100 from filings: Strong 80+, Healthy 65–79, Average 50–64, Weak 35–49, Poor below 35; "Not rated" when missing |
| Short / Long-term technical | −100 to +100: Strong uptrend +50 or more, Uptrend above +20, Sideways −20 to +20, Downtrend below −20, Strong downtrend −50 or less. Periods as on the Prism report (5–20 sessions; 6–18 months). |
| Size | Large above ₹75,000 Cr, Mid ₹25,000–75,000 Cr, Small ₹10,000–25,000 Cr, Micro below ₹10,000 Cr |
| Sub-industries tab | Each sub-industry's middle 6-month return (bar with a dark tick for the whole sector), stocks counted, its best and weakest stock (**ticker** shown, full name in the tooltip) |
| Standout stocks tab | Its stocks at a new 1-year high, Strong / Early, sessions ago |
| Scores in the preview | About half the industry stocks have no score in the snapshot ("–"). Live must fill them from the score API by NSE symbol. |

## 7. Your shares (portfolio and watchlist)
- Holdings are grouped by the sector of each company. "Sectors of": My portfolio / My watchlist / Both (a stock in both is counted once).
- **Share** of a sector: by value (default) or by number of shares ("Count by").
- Holdings with no NSE sector are left out of the shares and named in the (i): "111 of your 114 shares, in 17 sectors; 3 have no NSE sector". Never "Your 114 shares in 17 sectors".
- **Your stocks:** count, the biggest holding by value with a dot coloured by its peer label. The line reads "27 stocks · biggest" with the full company name below (it wraps; never cut off).
- Share formats: "<0.1%" below 0.1, one decimal below 1 ("0.4%"), whole numbers from 1.
- The wallet icon marks a sector you hold shares in, with a key in the header ("you hold shares").

## 8. Market line (page header)
"Market: +6.5% above Nifty 50's 200-day avg" (Nifty 50 at the close against its 200-day average). The Today card also shows "40 of every 100 stocks rising · 1,208 counted", "down from 77 a month ago" and "45 of every 100 above their 200-day average". Always say "of every 100"; never "37.1 fewer" with no unit.

## 9. Formats
- True minus sign (−), not a hyphen. Percent with one decimal; signs on changes (+18.0%, −2.7%).
- Indian grouping (1,208; ₹75,000 Cr). Dates "15 Dec" (add the year only when it is not 2026), weekly closes on Fridays.
- Counts and plurals: "1 week", "2 weeks", "1 stock", "1 industry".
- Articles follow the Show switch: "a sector" / "an industry".
- Lists of names: "A and B"; "A, B and C"; when any name contains "and", use a comma before the last "and" ("Textiles, Healthcare, and Automobile and Auto Components"); when any name contains a comma, separate with semicolons ("Capital Goods; Services; Consumer Durables; and Oil, Gas & Consumable Fuels").
- Missing values: "–". Ranks "#7 of 19". Weeks capped at the history held: "8+ weeks".

## 10. Link to this view (page state in the URL)
The URL holds `page` (pulse | rot; or the path /sectors and /sectors/rotation), `show` (sectors | industries), `view` (simple | full), `sec` (section number, or `all`) and `tab` (Pulse: state, map, time for section 3; grid, results, next for section 4. Rotation: boxes, map, ahead, moves for section 3; results, history for section 5). Update it on every change (replaceState). Opening a link restores the same view. The ⋯ menu has "Copy a link to this view". The preview uses the hash (`#page=pulse&show=sectors&view=full&sec=all`); the test script `compare_live.py` takes `?` or `#`.

## 11. Remembered choices
The theme is remembered site-wide. Show, View, the section and the tab live in the URL (section 10), so a reload or a shared link keeps the view. The other switches (Key figures / All columns, Matrix / Strong-mixed-weak, Sectors of, Count by, chips, sort) start at their defaults on every load, as in the preview. Opened rows are not kept.

## 12. APIs (dev)
- Rotation makes about 45 calls on load (one per sector and industry). **New:** one batched endpoint for all sectors and industries (states, weekly lists, 8-week tail, ranks, results), plus one for a sector's stock panel.
- Known endpoints used for the preview snapshot: `/api/sectors/{slug}` (stock panel), `/api/taxonomy/companies` (company → sector / industry / sub-industry), `/api/stocks/search-index` (NSE symbol for tickers).
- The "3 things to know", "Next week" and all sentences are built on the page from the same numbers it shows. Do not use free-text sentences from the API (the live sentence "Most Realty stocks are below trend: 61% of them are above their 50-day average" contradicts itself).
