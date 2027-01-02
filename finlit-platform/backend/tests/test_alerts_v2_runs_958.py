"""Task #958, step 4: the runs of the new Alerts on a real database: how often an alert fires, many shares on one day, two runs at once, prices that stop,
plans, lists, the automatic alerts, and the weekly and monthly messages. The clock is always given; no run reads the time itself."""
import asyncio
import json
from datetime import date, datetime, timedelta

import pytest

from finlit.alerts2 import auto, facts, fire, jobs, options
from finlit.alerts2.text import IST
from finlit.mf import pack_series
from test_integration import store  # noqa: F401  (fixture)

pytestmark = pytest.mark.integration
WED = date(2026, 12, 23)


def at(h, m=0, d=WED):
    return datetime(d.year, d.month, d.day, h, m, tzinfo=IST)


class World:
    """A small FinLit: members, names, and prices that a test sets by hand."""

    def __init__(self, store):  # noqa: F811
        self.store, self.pool, self.price, self.told = store, store.pool, {}, []
        self.prev, self.stopped = {}, None

    async def sql(self, q, *a):
        async with self.pool.acquire() as conn:
            return await conn.fetch(q, *a)

    async def member(self, name="asha", plan="platinum", held=(), watch=(), funds=(), on=True, **kw):
        u = (await self.sql("INSERT INTO users (email, password_hash, plan, email_verified_at, plan_until) VALUES ($1, 'x', $2, now(), $3) RETURNING id", f"{name}@example.com", plan, kw.get("until")))[0][0]
        rows = [{"symbol": s, "qty": 10, "owned": True, "price": 50, "date": "2026-01-05"} for s in held]
        await self.sql("INSERT INTO user_state (user_id, portfolio, watchlist) VALUES ($1, $2, $3)", u, json.dumps({"holdings": rows}), json.dumps({"lists": [{"id": "a", "name": "A", "symbols": list(watch)}]}))
        for f in funds:
            h = (await self.sql("INSERT INTO mf_holdings (user_id, code) VALUES ($1, $2) RETURNING id", u, f))[0][0]
            await self.sql("INSERT INTO mf_holding_lots (holding_id, units, invested, bought_on) VALUES ($1, 100, 1000, '2026-01-05')", h)
        if on:
            await self.sql("INSERT INTO whatsapp_contacts (user_id, phone_enc, phone_hash, phone_end, status, confirmed_at) VALUES ($1, 'x', $2, '4321', 'on', now())", u, str(u)) if kw.get("wa") else None
        return u

    async def names(self, *syms):
        for s in syms:
            await self.sql("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT DO NOTHING", s, s.title() + " Limited")
            self.prev[s] = self.price[s] = 100.0

    async def rule(self, u, alert="price_move_day", value=5, freq="day", code=None, target="one", kind="stock", channel="dashboard", last=None, made=None):
        r = (await self.sql("INSERT INTO alert_rules (user_id, target, kind, code, alert, value, frequency, channel, created_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) RETURNING id", u, target,
                            kind if target == "one" else None, code, alert, value, freq, channel, made or at(8) - timedelta(days=30)))[0][0]
        if last is not None:
            await self.sql("INSERT INTO alert_rule_state (rule_id, kind, code, last_value) VALUES ($1, $2, $3, $4)", r, kind, code, last)
        return r

    async def tell(self, subject, text):
        self.told.append((subject, text))

    async def market(self, now):
        async def quotes(store, client, keys, t):  # noqa: F811
            return {k: {"price": self.price[k[1]], "previousClose": self.prev[k[1]], "asOf": (self.stopped or t).isoformat()} for k in keys if k[1] in self.price}
        facts.quotes, real = quotes, facts.quotes
        try:
            return await jobs.market(self.store, now, None, self.tell)
        finally:
            facts.quotes = real

    async def sent(self, u=None):
        return await self.sql("SELECT * FROM alert_events WHERE $1::uuid IS NULL OR user_id = $1 ORDER BY id", u)

    async def queue(self):
        return await self.sql("SELECT m.*, (SELECT count(*) FROM alert_message_events e WHERE e.message_id = m.id) AS n FROM alert_messages m ORDER BY id")


@pytest.fixture
async def w(store):  # noqa: F811
    await store.redis.flushdb()
    x = World(store)
    await x.sql("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
    await x.names("SATPURA", "MALABAR")
    return x


async def test_off_means_off(w):
    u = await w.member()
    await w.rule(u, code="SATPURA")
    w.price["SATPURA"] = 120.0
    await w.sql("UPDATE feature_flags SET enabled = false WHERE name = 'alerts_v2'")
    assert (await w.market(at(11)))["status"] == "off" and (await jobs.evening(w.store, at(20, 15)))["status"] == "off" and (await jobs.hourly(w.store, at(11)))["status"] == "off"
    assert not await jobs.hourly_due(w.store) and not await jobs.market_due(w.store)
    other = await w.member("ravi")
    await w.rule(other, code="SATPURA")
    await w.sql("INSERT INTO alert_testers (user_id) VALUES ($1)", other)              # one tester: only that member's alerts run
    assert (await w.market(at(11)))["fired"] == 1 and {r["user_id"] for r in await w.sent()} == {other}


async def test_goes_above_fires_on_the_crossing_only(w):
    u = await w.member()
    await w.rule(u, "price_above", 800, "day", "SATPURA", last=795)
    for m, p in ((15, 798), (20, 802), (25, 805), (30, 803)):
        w.price["SATPURA"] = w.prev["SATPURA"] = float(p)
        await w.market(at(10, m))
    rows = await w.sent()
    assert [(r["title"], r["body"]) for r in rows] == [("Satpura went above ₹800", "₹802 at 10:20 am.")]
    n = (await w.sql("SELECT * FROM notifications"))[0]
    assert n["id"] == rows[0]["notification_id"] and n["link"] == "/stocks/SATPURA" and n["push"] is False and await w.queue() == []


async def test_once_then_off(w):
    u = await w.member()
    r = await w.rule(u, "price_below", 155, "once", "SATPURA", last=160)
    for m, p in ((10, 154.6), (15, 156), (20, 154)):
        w.price["SATPURA"] = w.prev["SATPURA"] = float(p)
        await w.market(at(14, m))
    rows = await w.sent()
    assert len(rows) == 1 and rows[0]["title"] == "Satpura fell below ₹155" and rows[0]["body"] == "₹154.60 at 2:10 pm. This alert was set to once, so it is now off."
    assert (await w.sql("SELECT status FROM alert_rules WHERE id = $1", r))[0][0] == "sent"


async def test_every_time_waits_for_the_condition_to_end_and_30_minutes(w):
    u = await w.member()
    await w.rule(u, "price_above", 800, "every", "SATPURA", last=795)
    await w.rule(u, "price_move_day", 5, "every", "MALABAR")
    for h, m, p, q in ((10, 0, 802, 106), (10, 5, 799, 107), (10, 10, 803, 100), (10, 15, 798, 106), (10, 35, 804, 104), (10, 40, 805, 106), (10, 45, 806, 107)):
        w.price["SATPURA"] = w.prev["SATPURA"] = float(p)
        w.price["MALABAR"] = float(q)
        await w.market(at(h, m))
    got = [(r["code"], r["created_at"].astimezone(IST).strftime("%H:%M")) for r in await w.sent()]
    assert got == [("SATPURA", "10:00"), ("MALABAR", "10:00"), ("SATPURA", "10:35"), ("MALABAR", "10:40")]


async def test_exactly_5_percent_counts_and_twice_at_once_is_one_alert(w):
    u = await w.member()
    await w.rule(u, code="SATPURA")
    w.price["SATPURA"] = 104.99
    await w.market(at(10))
    assert await w.sent() == []
    w.price["SATPURA"] = 105.0
    await asyncio.gather(*(w.market(at(10, 5)) for _ in range(4)))
    await w.market(at(10, 10))
    rows = await w.sent()
    assert len(rows) == 1 and rows[0]["title"] == "Satpura up 5% today" and rows[0]["body"] == "₹105 at 10:05 am. You asked to know when it moves 5% or more."
    assert len(await w.sql("SELECT 1 FROM notifications")) == 1


async def test_twelve_shares_on_one_day_are_at_most_two_messages(w):
    syms = [f"SHARE{i:02d}" for i in range(12)]
    await w.names(*syms)
    u = await w.member(held=syms[:7], watch=syms[5:])                                  # two shares are in both lists
    await w.rule(u, target="all_stocks", channel="whatsapp")
    for i, s in enumerate(syms):
        w.price[s] = 106.0
        await w.market(at(10, 0) + timedelta(minutes=5 * i))
    rows = await w.sent()
    assert sorted(r["code"] for r in rows) == syms                                     # the dashboard has all 12, each once
    q = await w.queue()
    assert [(m["group_key"][-2:], m["n"]) for m in q] == [(":1", 2), (":2", 10)], [dict(m) for m in q]
    assert q[0]["send_after"] == at(10, 10) and q[1]["send_after"] == at(15, 45)


async def test_a_feed_that_stops_gives_no_alert_and_the_team_is_told_once(w):
    u = await w.member()
    await w.rule(u, code="SATPURA")
    w.price["SATPURA"], w.stopped = 120.0, at(11)
    assert (await w.market(at(11, 20)))["old_price"] == 1 and await w.sent() == []
    await w.market(at(11, 25))
    assert len(w.told) == 1 and "1 of 1 names had no price of the last 15 minutes" in w.told[0][1]
    w.stopped = None
    assert (await w.market(at(11, 30)))["fired"] == 1


async def test_holiday_night_and_split(w):
    u = await w.member()
    await w.rule(u, code="SATPURA")
    await w.rule(u, "price_below", 80, "day", "SATPURA", last=100)
    w.price["SATPURA"] = 50.0                                                          # half of the last close: a split
    for now in (at(11, d=date(2026, 12, 25)), at(11, d=date(2026, 12, 26)), at(16), at(9, 14)):
        assert (await w.market(now))["status"] == "closed"
    await w.market(at(11))
    assert await w.sent() == []


async def test_the_plan_decides_and_the_oldest_alerts_stay(w):
    free = await w.member("free", plan="free")
    for s in ("SATPURA", "MALABAR"):
        w.price[s] = 110.0
    await w.names("A1", "A2", "A3")
    for s in ("A1", "A2", "A3"):
        w.price[s] = 110.0
    for s in ("A1", "A2", "SATPURA", "MALABAR", "A3"):
        await w.rule(free, code=s)
    await w.rule(free, "volume_spike", 2, code="SATPURA")
    out = await w.market(at(11))
    assert [r["code"] for r in await w.sent(free)] == ["A1", "A2", "SATPURA"] and out["alerts"] == 3
    gone = await w.member("gone")
    await w.rule(gone, code="SATPURA")
    await w.sql("UPDATE users SET status = 'deleted' WHERE id = $1", gone) if (await w.sql("SELECT 1 FROM users WHERE status = 'deleted'")) else await w.sql("UPDATE users SET email_verified_at = NULL WHERE id = $1", gone)
    await w.market(at(11, 5))
    assert await w.sent(gone) == []


# ------------------------------------------------------------------------------------------------------------------ evening

async def candles(w, sym, closes, last=WED):
    d, days = last, []
    while len(days) < len(closes):
        if facts.trading_day(d):
            days.append(d)
        d -= timedelta(days=1)
    for d, c in zip(reversed(days), closes):
        await w.sql("INSERT INTO daily_candles (symbol, exch, day, open, high, low, close, volume) VALUES ($1, 'NSE', $2, $3, $3, $3, $3, 1000) ON CONFLICT DO NOTHING", sym, d, float(c))


async def test_the_evening_run_and_its_second_time_in_the_morning(w):
    u = await w.member()
    await candles(w, "SATPURA", [100] * 60 + [103])
    await candles(w, "MALABAR", [100] * 60 + [112])
    await w.rule(u, "dma_50_cross", None, "now", "SATPURA")
    await w.rule(u, "price_move_week", 10, "wks", "MALABAR")
    out = await jobs.evening(w.store, at(20, 15))
    assert out["status"] == "ok" and out["fired"] == 1 and out["weekly"] == 1
    assert (await jobs.evening(w.store, at(8, 10, date(2026, 12, 24))))["fired"] == 0
    assert [(r["title"], r["body"]) for r in await w.sent()] == [("Satpura crossed above its 50-day average", "It closed at ₹103 on 23 Dec. The average is ₹100.06.")]
    assert [r["line"] for r in await w.sql("SELECT line FROM alert_weekly")] == ["Malabar: up 12% in a week"]


async def test_results_that_were_out_before_the_alert_was_added_say_nothing(w):
    m = {"q_period_end": 20260930, "q_net_profit": 120.0, "q_revenue": 900.0, "q_profit_yoy": 40.0, "q_sales_yoy": 10.0, "ttm_net_profit": 400.0}
    for s in ("SATPURA", "MALABAR"):
        await w.sql("INSERT INTO scores (symbol, statement, model, metrics, pe, dividend_yield, price) VALUES ($1, 'consolidated', 'v1', $2, 14, 1, 100)", s, json.dumps(m))
    await w.sql("INSERT INTO feed_items (kind, title, symbol, item_date, dedupe) VALUES ('result', 'x', 'SATPURA', '2026-10-20', 'a'), ('result', 'x', 'MALABAR', '2026-12-22', 'b')")
    u = await w.member()
    for s in ("SATPURA", "MALABAR"):
        await w.rule(u, "profit_up", 25, "now", s, made=at(8, d=date(2026, 12, 1)))
    await jobs.evening(w.store, at(20, 15))
    assert [(r["title"], r["body"]) for r in await w.sent()] == [("Malabar: quarterly profit up 40%", "Profit was ₹120 Cr in July to September, up 40% from the same quarter last year.")]


async def test_each_insider_trade_is_told_once(w):
    u = await w.member()
    r = await w.rule(u, "insider_trade", None, "now", "SATPURA", made=at(8, d=date(2026, 12, 20)))
    ins = ("INSERT INTO insider_trade (checked, direction, doc_key, filed, form, shares, symbol, person, how, mode, value_rs) VALUES ('ok', 'acquired', $1, $2, 'pit_form_c', $3, 'SATPURA', $4, 'purchase', 'on market', 5000000)")
    await w.sql(ins, "old", date(2026, 12, 15), 10, "Old Trade")
    await w.sql(ins, "a", date(2026, 12, 22), 12000, "R. Rao")
    await jobs.evening(w.store, at(20, 15, date(2026, 12, 22)))
    await w.sql(ins, "b", date(2026, 12, 23), 500, "S. Iyer")
    await jobs.evening(w.store, at(20, 15))
    assert [x["body"] for x in await w.sent()] == ["R. Rao bought 12,000 shares worth ₹0.50 Cr, 22 Dec. From the company's filing with the exchange.",
                                                   "S. Iyer bought 500 shares worth ₹0.50 Cr, 23 Dec. From the company's filing with the exchange."], r


async def test_prism_change(w):
    u = await w.member(held=["SATPURA"])
    await w.sql("INSERT INTO prism_reports (id, symbol, statement, report) VALUES ('1', 'SATPURA', 'consolidated', '{}')")
    for d, f, s in ((date(2026, 12, 22), 64.0, 10.0), (WED, 66.0, 12.0)):
        await w.sql("INSERT INTO prism_history (symbol, statement, day, model_version, p_fundamental, st_score, lt_score) VALUES ('SATPURA', 'consolidated', $1, 'v', $2, $3, 30)", d, f, s)
    await jobs.evening(w.store, at(20, 15))
    await jobs.evening(w.store, at(8, 10, date(2026, 12, 24)))
    assert [(r["title"], r["body"], r["channel"]) for r in await w.sent(u)] == [("Satpura: Prism score changed", "Fundamental score 64 to 66, from Average to Healthy.", "dashboard")]


# ------------------------------------------------------------------------------------------------------------------ dates, results, holdings, plans

async def test_results_date_and_the_call(w):
    u = await w.member(held=["SATPURA"], watch=["SATPURA", "MALABAR"])
    await w.sql("INSERT INTO alert_automatic (user_id, alert, frequency, channel, is_on) VALUES ($1, 'results_date_concall', 'q3', 'whatsapp', true)", await w.member("ravi", watch=["SATPURA"]))
    await w.sql("INSERT INTO feed_items (kind, title, symbol, item_date, dedupe) VALUES ('result', 'x', 'SATPURA', '2027-01-14', 'a')")
    await w.sql("INSERT INTO concall_docs (link, symbol, kind, filed, call_date, call_time) VALUES ('l', 'MALABAR', 'schedule', '2026-12-20', '2026-12-23', '16:00')")
    await jobs.hourly(w.store, at(9))
    await jobs.hourly(w.store, at(9, 10))
    rows = await w.sent(u)
    assert [(r["title"], json.loads(r["facts"])["tpl"]) for r in rows] == [("Malabar concall today at 4:00 pm", ["finlit_concall_today", ["Malabar", "4:00 pm"]])]
    for d in (11, 12, 13, 14):
        await jobs.hourly(w.store, at(9, d=date(2027, 1, d)))
    all_ = [(r["user_id"] == u, r["created_at"].astimezone(IST).day, r["title"]) for r in await w.sent() if r["alert"] == "results_date_concall" and "results on" in r["title"]]
    assert all_ == [(False, 11, "Satpura: results on 14 January"), (True, 13, "Satpura: results on 14 January")]
    assert json.loads((await w.sent(u))[1]["facts"])["tpl"] == ["finlit_results_reminder", ["Satpura", "October to December", "14 January"]]


async def test_results_out_and_one_summary(w):
    a, b = await w.member(held=["SATPURA", "MALABAR"]), await w.member("ravi", held=["SATPURA", "MALABAR"])
    await w.sql("INSERT INTO alert_automatic (user_id, alert, frequency, channel, is_on) VALUES ($1, 'results_out', 'qs', 'whatsapp', true)", b)
    day = date(2027, 1, 14)
    await w.sql("INSERT INTO feed_items (kind, title, symbol, item_date, dedupe) VALUES ('result', 'x', 'SATPURA', $1, 'a')", day)
    await jobs.hourly(w.store, at(17, d=day))
    assert await w.sent() == []                                                         # filed, and not read yet: no figure, no alert
    q = "INSERT INTO quarter_light (symbol, statement, quarter, period_end, filled, revenue, net_profit, sales_yoy, profit_yoy) VALUES ($1, 'consolidated', '2026-12', '2026-12-31', true, $2, $3, $4, $5)"
    await w.sql(q, "SATPURA", 1240.0, 86.0, 12.0, -4.0)
    for _ in range(2):
        await jobs.hourly(w.store, at(17, 10, d=day))
    rows = await w.sent()
    assert [(r["user_id"], r["title"], r["body"]) for r in rows] == [(a, "Satpura: October to December results are out", "Sales ₹1,240 Cr, up 12% from last year. Profit ₹86 Cr, down 4% from last year.")]
    await w.sql("INSERT INTO feed_items (kind, title, symbol, item_date, dedupe) VALUES ('result', 'x', 'MALABAR', $1, 'b')", day + timedelta(days=5))
    await w.sql(q, "MALABAR", 500.0, -20.0, 3.0, None)
    await jobs.hourly(w.store, at(17, d=day + timedelta(days=5)))
    mine = await w.sent(b)
    assert [(r["title"], r["body"]) for r in mine] == [("October to December results: 2 of your 2 companies", "Satpura: sales up 12%, profit down 4%, Malabar: sales up 3%, profit after a loss.")]
    assert len(await w.sent(a)) == 2


async def test_corporate_action_the_day_before(w):
    await w.member(held=["SATPURA"])
    acts = [{"date": "2026-12-24", "type": "final_dividend", "amount": 5, "ratio": None}, {"date": "2026-12-24", "type": "rights", "ratio": "1:2"}, {"date": "2027-01-05", "type": "bonus", "ratio": "1:2"}]
    await w.sql("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('SATPURA', 'consolidated', 'events', $1, 'x', now())", json.dumps({"actions": acts}))
    await jobs.hourly(w.store, at(9))
    await jobs.hourly(w.store, at(21))
    assert [(r["title"], r["body"]) for r in await w.sent()] == [("Satpura: ex-date of its final dividend of ₹5 per share is 24 December", "From that day a buyer no longer gets it.")]


async def test_shareholding_once_and_a_late_filing_waits_for_the_week(w):
    u = await w.member(held=["SATPURA"], watch=["MALABAR"])

    async def filing(sym, periods, prom, fii):
        await w.sql("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'ownership', $2, 'x', now()) ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body",
                    sym, json.dumps({"periods": periods, "series": {"promoters": prom, "fii": fii, "dii": [1, 1]}}))
    await filing("SATPURA", ["Sep 2026", "Dec 2026"], [60.0, 58.5], [14.2, 15.6])
    await filing("MALABAR", ["Jun 2026", "Sep 2026"], [50.0, 40.0], [1, 1])              # the older quarter: not in this message
    await jobs.hourly(w.store, at(9, d=date(2027, 1, 24)))
    assert await w.sent() == []
    for d in (25, 26):
        await jobs.hourly(w.store, at(9, d=date(2027, 1, d)))
    rows = await w.sent(u)
    assert [(r["title"], r["body"]) for r in rows] == [("Shareholding for the December quarter: 1 of your companies changed", "Satpura: promoter share down from 60% to 58.5%.")]
    assert json.loads(rows[0]["facts"])["lines"] == ["Satpura: promoter share down from 60% to 58.5%, FII share up from 14.2% to 15.6%"]
    await filing("MALABAR", ["Sep 2026", "Dec 2026"], [40.0, 41.0], [1, 1])
    await jobs.hourly(w.store, at(12, d=date(2027, 1, 27)))
    await jobs.hourly(w.store, at(9, d=date(2027, 1, 30)))                               # Saturday
    rows = await w.sent(u)
    assert len(rows) == 2 and rows[1]["title"] == "Your week: 1 other alert" and rows[1]["body"] == "Malabar: promoter share up from 40% to 41%."


async def test_plan_that_ends(w):
    u = await w.member(until=at(23, 0, date(2026, 12, 30)))
    await w.member("free", plan="free")
    for d in (22, 23, 24, 28, 29, 30):
        await jobs.hourly(w.store, at(9, d=date(2026, 12, d)))
    assert [(r["created_at"].astimezone(IST).day, r["title"]) for r in await w.sent()] == [(23, "Your Platinum plan ends in 7 days"), (29, "Your Platinum plan ends tomorrow")]
    assert {m["counts"] for m in await w.queue()} == {False} and (await w.sent())[0]["user_id"] == u
    old = await w.member("old", until=at(23, 0, date(2026, 12, 30)), plan="equity")                       # task #959: no longer offered, so not named; the notice still comes
    await jobs.hourly(w.store, at(10, d=date(2026, 12, 29)))
    assert [r["title"] for r in await w.sent(old)] == ["Your paid plan ends tomorrow"]


# ------------------------------------------------------------------------------------------------------------------ weekly and monthly

async def fund(w, code, name, navs, last, family=None):
    days, d = [], last
    while len(days) < len(navs):
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    days.reverse()
    await w.sql("INSERT INTO mf_schemes (code, name, amc, category, family, option_class, plan, scheme_type, nav, nav_date) VALUES ($1, $2, 'a', 'c', $3, 'growth', 'direct', 'x', $4, $5)", code, name, family or f"f{code}", navs[-1], days[-1])
    await w.sql("INSERT INTO mf_history (code, n, d0, d1, blob) VALUES ($1, $2, $3, $4, $5)", code, len(navs), days[0], days[-1], pack_series([x.toordinal() for x in days], navs))


SAT = date(2026, 12, 26)


async def test_the_weekly_message(w):
    u = await w.member(held=["SATPURA"], funds=[101])
    quiet = await w.member("quiet", held=["MALABAR"])
    late = await w.member("late", held=["SATPURA"])
    await w.sql("INSERT INTO alert_settings (user_id, weekly_at) VALUES ($1, 'sun_1800')", late)
    await fund(w, 101, "Deccan Midcap Fund", [10.0] * 30, WED)
    for run, f in ((date(2026, 12, 14), 71), (date(2026, 12, 21), 62)):
        await w.sql("INSERT INTO mf_score_history (key, week, run_date, kind, code, plan, grp, sub, final, status) VALUES ('mf:101', $1, $1, 'mf', 101, 'direct', 'g', 's', $2, 'ok')", run, float(f))
    await w.sql("INSERT INTO scores (symbol, statement, model, metrics, market_cap, price) VALUES ('SATPURA', 'consolidated', 'v1', '{}', 2000, 100)")      # 20 crore shares
    deal = "INSERT INTO market_deals (exchange, kind, day, symbol, client, side, qty, price, source, also_block, fetched_at) VALUES ('NSE', $1, $2, 'SATPURA', $3, $4, 1200000, 100, 'nse-archive', $5, $6)"
    for side in ("buy", "sell"):
        await w.sql(deal, "block", date(2026, 12, 21), side + "er", side, False, at(20, d=date(2026, 12, 21)))
        await w.sql(deal, "bulk", date(2026, 12, 21), side + "er", side, True, at(20, d=date(2026, 12, 21)))         # the same trade in the other list
    assert (await jobs.hourly(w.store, at(8, 50, SAT)))["weekly_messages"] == 0
    for m in (0, 10):
        await jobs.hourly(w.store, at(9, m, SAT))
    rows = await w.sent(u)
    assert [(r["title"], r["body"]) for r in rows] == [("Your week: 1 big deal, 1 fund score changed", "Block deal in Satpura: 12,00,000 shares, 0.6% of the company, on 21 Dec. Deccan Midcap Fund score 71 to 62.")]
    assert json.loads(rows[0]["facts"])["tpl"] == ["finlit_weekly", ["1", "1", "Block deal in Satpura: 12,00,000 shares, 0.6% of the company, on 21 Dec, Deccan Midcap Fund score 71 to 62"]]
    assert await w.sent(quiet) == [] and await w.sent(late) == []                        # no change, no message; the other one asked for Sunday
    await jobs.hourly(w.store, at(18, 0, SAT + timedelta(days=1)))
    assert len(await w.sent(late)) == 1


async def test_the_monthly_message(w):
    u = await w.member(held=["SATPURA"], funds=[101, 102])
    none = await w.member("none", watch=["SATPURA"])
    await candles(w, "SATPURA", [100] * 10 + [100 + i * 0.05 for i in range(1, 25)], date(2026, 12, 31))
    await fund(w, 101, "Deccan Midcap Fund", [10.0] * 30 + [10.08], date(2026, 12, 31))
    await fund(w, 102, "Konkan Flexi Fund", [20.0] * 31, date(2026, 12, 31))
    await w.sql("INSERT INTO mf_screen (x_code, x_run, x_ex1y) VALUES (101, '2026-12-31', -2.4), (102, '2026-12-31', 1.0)")
    for f, pct in (("f101", 46), ("f102", 41)):
        await w.sql("INSERT INTO mf_screen_hold (fkey, isin, pct, as_of) VALUES ($1, 'INE1', $2, '2026-11-30'), ($1, $3, 50, '2026-11-30')", f, float(pct), "X" + f)
    first = date(2027, 1, 1)
    await jobs.hourly(w.store, at(8, 50, first))
    assert await w.sent() == []
    for m in (0, 10):
        await jobs.hourly(w.store, at(9, m, first))
    rows = await w.sent(u)
    assert len(rows) == 1 and rows[0]["title"] == "Your December digest" and await w.sent(none) == []
    f = json.loads(rows[0]["facts"])
    assert f["lines"][1:] == ["Deccan Midcap Fund: 1-year return 2.4 points below its category's average", "Deccan Midcap Fund and Konkan Flexi Fund hold 41% the same by weight"], f["lines"]
    assert f["lines"][0].startswith("Stocks up 1.") and f["lines"][0].endswith(", funds up 0.3%")
    assert f["tpl"][0] == "finlit_monthly" and f["tpl"][1][0] == "December" and f["tpl"][1][3:] == ["Deccan Midcap Fund", "1"]


async def test_settings_change_what_counts(w):
    u = await w.member(funds=[101, 102])
    for c, f in ((101, "f101"), (102, "f102")):
        await fund(w, c, f"Fund {c}", [10.0] * 30, date(2026, 12, 31))
        await w.sql("INSERT INTO mf_screen_hold (fkey, isin, pct, as_of) VALUES ($1, 'INE1', 30, '2026-11-30')", f)
    async with w.pool.acquire() as conn:
        ms = await auto.members(conn, at(9))
        assert await auto.overlaps(conn, ms, (await options.read(conn))["fund_overlap_pct"]) == {}
        assert list(await auto.overlaps(conn, ms, 30)) == [str(u)]


def test_small_helpers():
    assert auto.quarter_before(date(2027, 1, 14)) == date(2026, 12, 31) and auto.quarter_before(date(2026, 12, 23)) == date(2026, 9, 30)
    assert auto.results_deadline(date(2026, 12, 31)) == date(2027, 2, 14) and auto.results_deadline(date(2027, 3, 31)) == date(2027, 5, 30)
    assert auto.month_before(date(2027, 1, 1)) == (date(2026, 11, 30), date(2026, 12, 31))
    assert auto.slot_of("sat_0900", at(9, 0, SAT)) == at(9, 0, SAT) and auto.slot_of("sat_0900", at(8, 59, SAT)) is None and auto.slot_of("fri_1900", at(6, 0, SAT)) == at(19, 0, date(2026, 12, 25))
    assert fire.same_side(798, 799, 800) and not fire.same_side(799, 801, 800) and not fire.same_side(800, 801, 800)


async def test_the_trial_run_leaves_nothing_behind(w):
    from finlit.alerts2 import trial
    await w.member(held=["SATPURA", "MALABAR"])
    await candles(w, "SATPURA", [100] * 40 + [100, 106, 106, 99, 99])
    await candles(w, "MALABAR", [100] * 45)
    await w.sql("UPDATE feature_flags SET enabled = false WHERE name = 'alerts_v2'")
    async with w.pool.acquire() as conn:
        assert await trial.run(conn, at(18), 30) == {"status": "off"}
        out = await trial.run(conn, at(18), 30, sample=True)
    assert out["members"] == 1 and out["names"] == 2 and out["by_alert"]["price_move_day"] == 2 and sum(x["whatsapp_messages"]["all"] for x in out["weeks"].values()) >= 2, out
    assert await w.sent() == [] and await w.queue() == [] and await w.sql("SELECT 1 FROM alert_rules UNION ALL SELECT 1 FROM feature_flags WHERE name = 'alerts_v2' AND enabled") == []
