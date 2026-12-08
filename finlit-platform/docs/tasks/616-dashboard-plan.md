# Task #616 "dashboard update": build plan

Workspace task #616 (Pranjal Jain, 7 Dec 2026, urgent): "revamping the whole dashboard", 14 design packs (`finlit-dashboard-00..13-*-8dec.zip`,
attached to the task). Checklist: `616-dashboard-checklist.md` (214 lines, word for word). Claimed by Claude on 8 Dec 2026, 06:27 IST.

## How it ships
One pull request per pack, in this order, each titled "Task #616 (part NN): ...", each proven in the four views (desktop/phone, light/dark)
at 1440, 1280, 1024 and 390 px, with the pack's own checks (no sideways scroll, nothing clipped, no console errors):

| Part | Pack | What |
|---|---|---|
| 00 | overview | the frame: greeting header, Set up for (persona), Compact / Detailed, Customise (order, width, hide, "In plain words", saved on the account), Today in five figures, the sticky numbered section bar, the tour, the before-the-open strip, the card look (`fd-` classes). Today's cards sit in the new 14 slots until their part is built, so nothing disappears. |
| 01 | your money | All / Equity / Mutual funds / ETFs / Watchlist; Hide amounts (eye, Alt+H); the Equity table with group bands, Sort and Columns |
| 02 | week ahead | Results, Analyst and investor meets, Record dates (phone switch) |
| 03 | alerts | folds unless something is new; Triggered and Your industries |
| 04 | news, results, IPOs | Your stocks / Whole market; Just reported, IPOs open now (no GMP), Filings |
| 05 | dividends | received since 1 Apr, payouts, payouts by month, coming up |
| 06 | your funds | SIP debits, fund manager changed, slipped in its category (sample until fund data is wired) |
| 07 | the market | Lightweight Charts v5 (candles, 50/200 EMA), indices table, breadth with index picker |
| 08 | sectors | today's move (22 sectors) and Sector Pulse states, Sectors / Industries |
| 09 | FII / DII | 30-session bars, totals |
| 10 | global markets | US / Europe / Asia tiles, table, commodities, currency and yields |
| 11 | index heatmap | 14 indices, Grid / List, holdings dot |
| 12 | screens and baskets | joined / left since the last close (off by default except "Researches stocks") |
| 13 | learn and shortcuts | term of the day, next thing to learn; Shortcuts off by default |

## The 14 blocks (preview `BLOCKS`)
money (full) · alerts (full) · news (full) · market (full) · sectors (full) · flows (half) · global (half) · heat (full) · week (full) ·
funds (half) · income (half) · screens (full) · learn (half) · tools / Shortcuts (full).

## Personas (preview `PEOPLE`): order, hidden, density, plain words, default tab
- Starting out: money, week, learn, alerts, funds, income, market, news, sectors, heat, screens, tools, flows, global · hide flows, global, screens, income · compact · plain words on · tab All
- Long-term investor (default): money, week, alerts, news, income, funds, market, sectors, flows, global, heat, screens, tools, learn · hide learn, tools, screens · detailed · tab All
- Follows the market daily: market, sectors, flows, global, heat, alerts, money, week, news, screens, income, funds, tools, learn · hide learn, tools, funds, income · detailed · tab Equity
- Mostly mutual funds: money, funds, week, news, market, alerts, income, flows, global, tools, sectors, heat, screens, learn · hide sectors, heat, learn, tools, screens · compact · tab Mutual funds
- Researches stocks: screens, market, sectors, money, alerts, news, week, heat, flows, global, income, funds, learn, tools · hide funds, learn, tools · detailed · tab All
- Invests for income: money, income, week, alerts, news, funds, market, global, flows, sectors, heat, screens, learn, tools · hide heat, screens, learn, tools, flows · compact · plain words on · tab All

## FINDINGS that need data (each is built, or shown as waiting with its reason; nothing is invented)
1. One "as of" per card from the data, refreshed after the close. 2. Daily index OHLC for every index (stored closes only today).
3. One Sensex code. 4. BSE-only companies by name. 5. Plan limits that disagree (baskets, FinLit AI). 6. GIFT Nifty feed.
7. Upcoming record dates.
