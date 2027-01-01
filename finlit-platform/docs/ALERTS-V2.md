# Alerts (task #958)

The new Alerts feature, built from the team's developer pack of 29 Dec 2026 ("FinLit Alerts", attached to workspace task #958). The pack itself is not in this
repository. Code: `backend/finlit/alerts2/`. Everything stands behind the switch `alerts_v2`, which is **off**.

## The switch

| State | What happens |
|---|---|
| Off (now) | The site looks and works as before, for administrators too. The new addresses answer 404. The new jobs end at once. |
| Off, with testers | The members in `alert_testers` see the new page and get the new alerts; nobody else does. |
| On | Everyone. `PUT /api/admin/features/alerts_v2 {"enabled": true}` |

To turn it off in one step: the same call with `false`. Today's page and engine then have every old alert again, as they were.

## Today's alerts

`alerts2/copyold.py`. An old alert is copied when one of the 32 ready-made alerts says exactly the same; the others stay in the old table, are checked by
today's engine and still show under "Alerts you added". The old table is only read. `python -m finlit.worker copy-alerts --dry-run` prints how many are read,
copied and skipped, with the reasons; without `--dry-run` it copies. It can run any number of times.

## When an alert fires

One small function for each of the 32 ready-made alerts (`alerts2/rules.py`), the figures read once for all members (`facts.py`), and one place that decides
whether it may fire and saves it (`fire.py`). The order never changes: saved in `alert_events` (and in the bell) first, then queued for WhatsApp
(`alert_messages`). `alert_events.dedupe_key` is unique for each member, so a run that starts twice gives one alert.

| Run (`python -m finlit.worker alerts2 <run>`) | When | What |
|---|---|---|
| `market` | every 5 minutes, 9:15 to 15:45 on trading days | price, volume, circuit, 52-week |
| `evening` | 20:15, and again in the morning for what the night worked out | averages, RSI, results, scores, owners, funds, the Prism change |
| `hourly` | every 10 minutes, 8:00 to 22:00 | results dates, results, calls, corporate actions, shareholding, plans that end, the weekly and the monthly message |
| `news --max-minutes 4` | every 5 minutes while a filing is new, a file is unread or approved news is unsent | company news (below) |
| `trial --days 30 [--sample]` | by hand | what would have fired on the last trading days, by member and week; everything is undone at the end |

* A price older than 15 minutes, or without its time, is not used. When more than half of the names have no fresh price, the team gets one mail that day.
* On the day of a split, bonus or rights issue a move is not judged; a price level is judged from the new price on.
* Figures that were out before an alert was added never fire it. The first look at a price level only learns on which side the price is.
* Trading days come from `finedge_capture.exchange_holidays()`: **the 2027 holidays must be added there** (or in `FINEDGE_CAPTURE_HOLIDAYS`). On a holiday that
  is not listed nothing wrong is sent: no price is of that day.
* Members above their plan's number of alerts keep their oldest ones running; the others wait and nothing is deleted.

## Company news

The filings come from FinLit's own feed (`feed_items`). `alerts2/newssort.py` puts each into one of the 10 kinds, the review list ("not sure") or "left out", by
fixed rules; no AI. `alerts2/news.py` then

1. reads the file when the line does not say enough (PDF up to 4 MB, 4 pages, 20 files a run, one polite request at a time, 3 tries 40 minutes apart);
2. measures the kinds that count only when large: an order against last year's sales (5%), a deal against the market value (5%), a tax action against the profit
   (5%). Below it: left out. Size or yearly figure missing: review list, with the reason. Nothing is estimated and no foreign currency is converted;
3. joins the same news from NSE and BSE (same company and kind within 24 hours);
4. waits for the team, then sends once to every follower. "Once a day" members get one message at 19:00.

Promoter sales and pledges come from the insider trades FinLit already stores (1 percentage point and more), once for each trade.

**Review page: `/admin/alerts-news`** (administrators with the authenticator code; nothing links to it). Headline and kind can be changed; a headline that reads
like advice, or has "Ltd", is refused. News more than 4 days old is not sent. The page counts the share of wrong ones: when it stays below 1 in 20 the setting
`news_review` can be turned off there; "not sure" still waits for a person. The same page holds the settings and the members who may look before the feature opens.
It works while the switch is off, so that a tester can be named.

Limits: in market hours the feed is filled every 30 minutes, so an alert cannot be earlier than that; companies listed only on BSE are in the feed in part; a scanned
or zipped file goes to the review list. Filings older than 120 days leave `company_news_filings`; `company_news` stays.

### Left out, because FinLit does not have the figure

* Expense ratio of a fund's **regular** plan: only the direct plan's history is kept, so a regular plan's rise is not told.
* "Fund falling behind" compares with the category average only: no benchmark return is stored for each fund.
* Corporate actions of type rights: the pack names dividend, bonus, split and buyback.

## Undo

`backend/finlit/alerts2/undo.sql`, by hand, after the switch is off and after a backup.

## Settings

`alerts2/options.py` lists every value the pack marks (setting) and every open decision, with the pack's starting value. A row of `alert_options` replaces one.
