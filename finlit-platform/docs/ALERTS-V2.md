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
| `send --max-minutes 4` | every minute while a WhatsApp message is due | the WhatsApp queue (below) |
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

## WhatsApp

Meta's own Cloud API: `alerts2/meta.py` (the call, the templates, the signature), `contacts.py` (the number, the code, Meta's events), `deliver.py` (the queue). It is
separate from today's gateway (`finlit/whatsapp.py`, docs/WHATSAPP.md), which is not changed.

* An alert is saved first; the queue holds only ids. Before each message the number, the pause, the quiet hours and the month's limit are read again.
* Quiet hours (20:00 to 08:00) and a pause hold messages; they go as one when it ends. What is more than a day late is not sent and stays on the dashboard.
* A failed message gets 3 more tries in 30 minutes, then "WhatsApp failed, kept here". When Meta gives no answer, its event settles it, or a new try after 10 minutes.
* 100 messages a month for each paid plan (setting `whatsapp_per_month`), one notice at 80% and one at 100%; the code, the notices and the plan reminder do not count.
* STOP works at once, also when Meta sends Meta's own id of the person in place of the number (WhatsApp usernames, 2026). A late or repeated event changes nothing.
* The number is kept encrypted, with a keyed hash and its last 4 digits. A number that was typed but not confirmed is deleted after a day. Turning WhatsApp off on
  the page deletes the number. Changing `SECRET_KEY` makes the stored numbers unreadable: members then connect again.
* `whatsapp_sending` off (on `/admin/alerts-news`) stops every message at once. The team gets one mail a day when more than 5% of an hour's messages fail.
* A developer's computer: `WHATSAPP_META_FAKE=1` takes the messages and sends none. It does nothing in production.

### WhatsApp: what must be added

Until then the page says "WhatsApp is not ready yet" and nothing is sent.

1. At Meta (business.facebook.com and developers.facebook.com): a verified business, an app with the WhatsApp product, and a phone number that is not in use on WhatsApp.
2. In `/opt/finlit/.env.aws` on the server, never in chat or in this repository: `META_WA_TOKEN` (a system user's permanent token with `whatsapp_business_messaging`),
   `META_WA_PHONE_ID` (the phone number's id, not the number), `META_WA_APP_SECRET` (the app's secret), `META_WA_VERIFY_TOKEN` (any long random word of our own).
   `META_WA_VERSION` is optional.
3. At Meta, WhatsApp > Configuration: the address `https://finlitventures.com/api/webhooks/whatsapp`, the same verify token, and the fields `messages`,
   `template_category_update` and `message_template_status_update`.
4. At Meta, the templates below: language English (`en`), category Utility, the footer `Information only. Reply STOP to end.`, and one button "Open in FinLit" of type
   URL, dynamic, `https://finlitventures.com/alerts/sent?id={{1}}`. `finlit_code` is of category Authentication, with a copy-code button, the security line and a
   10-minute expiry. A template with another name: the setting `templates`.

| Template | Words |
|---|---|
| `finlit_price_move` | Your FinLit alert: {{1}} is {{2}} {{3}} today, at {{4}}. You asked to know when it moves {{5}} or more. |
| `finlit_price_moves_many` | Your FinLit alert: {{1}} of your stocks moved {{2}} or more today. They are {{3}}. Open FinLit for the full list. |
| `finlit_ready_alert` | Your FinLit alert for {{1}}: {{2}}. The latest figure is {{3}} as of {{4}}. |
| `finlit_results_reminder` | Results reminder: {{1}} will share its {{2}} results on {{3}}. We will send you the numbers once they are out. |
| `finlit_concall_today` | Investor call today: {{1}} at {{2}}. You can join from the link in FinLit. |
| `finlit_results_out` | Results are out for {{1}}, {{2}}. Sales were {{3}}, {{4}} from last year. Profit was {{5}}, {{6}} from last year. |
| `finlit_shareholding` | Shareholding for {{1}} is in. {{2}} of your companies had a change. The main ones are {{3}}. Open FinLit for all of them. |
| `finlit_company_news` | News on {{1}}: {{2}}. It was filed with the exchange at {{3}}. |
| `finlit_corporate_action` | Date reminder for {{1}}: the ex-date for its {{2}} is {{3}}. Buyers from that day do not get it. |
| `finlit_weekly` | Your FinLit week: {{1}} big deals and {{2}} fund score changes. The main ones are {{3}}. Open FinLit for the rest. |
| `finlit_monthly` | Your FinLit digest for {{1}}: stocks {{2}}, funds {{3}}. Funds behind their category: {{4}}. Pairs of funds that overlap: {{5}}. Open FinLit for details. |
| `finlit_plan_expiring` | Your FinLit {{1}} plan ends on {{2}}. After that, alerts above the Free limit will be paused. |
| `finlit_limit` | You have used {{1}} of {{2}} WhatsApp alerts this month. When they run out, alerts stay on your FinLit dashboard until {{3}}. Nothing is lost. |
| `finlit_held` | Your FinLit alerts that waited: {{1}} in all. The main ones are {{2}}. Open FinLit for all of them. |

### Left out, because FinLit does not have the figure

* Expense ratio of a fund's **regular** plan: only the direct plan's history is kept, so a regular plan's rise is not told.
* "Fund falling behind" compares with the category average only: no benchmark return is stored for each fund.
* Corporate actions of type rights: the pack names dividend, bonus, split and buyback.

## WhatsApp Community

`alerts2/community.py` prepares the texts, `/admin/community` shows them (administrators only; nothing on the site links to it). A person copies a text, posts it in WhatsApp
and taps Posted. Nothing is posted by software: Meta has no official way for it.

| Text | From | Ready |
| --- | --- | --- |
| IPO opens, last day to apply; listing day | the IPO calendar (`ipos`) | 9:00 |
| IPO allotment | the planned allotment day of the calendar | 9:00 on that day; the team posts it once the registrar's site shows it, because FinLit has the day and not the minute |
| Market close note | closing levels of the index page, FII and DII figures (`flows_daily`, the exchange's), 14 sector indices | when the FII and DII figures are in, else 18:30 with "not out yet"; the figures are added when they come |
| News insight | a post published in Console > News journal | within 10 minutes |

* A text is worked out again until it is posted; after that it does not change. No close note is made on a day without a session, or from a level read before 15:45.
* "Late" is 30 minutes after the ready time (setting `community_late_min`); the allotment text is late at 21:00. After two days a text is under Missed.

## Undo

`backend/finlit/alerts2/undo.sql`, by hand, after the switch is off and after a backup.

## Settings

`alerts2/options.py` lists every value the pack marks (setting) and every open decision, with the pack's starting value. A row of `alert_options` replaces one.
