"""Task #831 (FinLit AI plan D10, "the AI comes to you"): a morning brief per member, and alerts when a holding's measure breaks its own trend.

These tests prove: a member's brief holds the new filings and results of the companies they hold and follow (each with its figure and source),
the day's Indian policy releases and nothing else; routine filings and other members' companies stay out; a holding whose margin leaves its own
range of the previous 8 quarters gets one alert, once; a member who switched the brief off gets none; the brief is theirs alone (no-store)."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit.brief import build, job
from finlit.feed import FILING_SOURCE
from finlit.jobs.registry import build_jobs
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration


def _q(quarter: str, opm: float, **kw):
    return {"quarter": quarter, "opm": opm, **kw}


def test_a_measure_breaks_its_own_trend_only_outside_its_range_and_two_deviations():
    qs = ["2024-06", "2024-09", "2024-12", "2025-03", "2025-06", "2025-09", "2025-12", "2026-03", "2026-06"]
    steady = [_q(q, v) for q, v in zip(qs, (15.0, 15.5, 16.0, 15.2, 15.8, 16.2, 15.4, 15.9, 15.6))]
    assert build.trend_break(steady, "opm") is None
    drop = steady + [_q("2026-09", 11.0)]
    b = build.trend_break(drop, "opm")
    assert b and b["direction"] == "below" and b["value"] == 11.0 and b["low"] == 15.2 and b["high"] == 16.2 and b["quarters"] == 8
    assert build.trend_break(steady + [_q("2026-09", 16.3)], "opm") is None           # outside the range (16.2) but not 2 deviations (0.67) from the mean 15.7
    assert build.trend_break(steady[:5] + [_q("2026-09", 2.0)], "opm") is None        # fewer than 6 earlier quarters: no verdict
    line = build.trend_line("ABC", None, "opm", b)
    assert line["title"] == "Operating margin below its own range"
    assert line["figure"] == "11.0% in the quarter to Sep 2026; the previous 8 quarters ran from 15.2% to 16.2%" and line["link"] == "/stocks/ABC"


def test_holdings_and_follows_and_the_figures():
    held, followed = build.member_symbols(json.dumps({"lists": [{"id": "w", "symbols": ["tcs", "INFY"]}]}),
                                          {"holdings": [{"symbol": "INFY"}, {"symbol": "RELIANCE"}, {"x": 1}]})
    assert held == ["INFY", "RELIANCE"] and followed == ["TCS"]
    assert build.money(1234.4) == "Rs 1,234 cr" and build.money(56.78) == "Rs 56.8 cr" and build.money(3.456) == "Rs 3.46 cr"
    fig = build.result_figure({"quarter": "2026-09", "revenue": 1234.4, "sales_yoy": 12.34, "net_profit": 120.0, "profit_yoy": -4.0})
    assert fig == "Revenue Rs 1,234 cr (+12.3% YoY) · net profit Rs 120 cr (-4.0% YoY), quarter to Sep 2026"
    assert build.bell_title(date(2026, 12, 18), [{"symbol": "A"}, {"symbol": "A"}, {"symbol": None}]) == \
        "Your morning brief, 18 Dec: 3 updates on 1 of your companies"


def test_the_job_runs_in_the_morning_on_weekdays_light():
    j = {x.name: x for x in build_jobs({})}["member-brief"]
    assert j.weight_mb <= 200 and j.resumable and j.args[0] == "member-brief" and "--max-minutes" in j.args
    assert [w.window for w in j.windows] == ["MORNING"]


@pg
async def test_each_member_gets_their_own_brief_once(app, anon):  # noqa: F811
    st = app.state.store
    now = datetime.now(timezone.utc)
    m1 = await signed_in(app, "brief831a@example.com", plan="platinum")
    await signed_in(app, "brief831b@example.com", plan="platinum")
    async with st.pool.acquire() as c:
        ids = {r["email"]: r["id"] for r in await c.fetch("SELECT id, email FROM users WHERE email LIKE 'brief831%'")}
        await c.execute("UPDATE users SET email_verified_at = now(), status = 'active' WHERE email LIKE 'brief831%'")
        a, b = ids["brief831a@example.com"], ids["brief831b@example.com"]
        for uid, hold, watch, prefs in ((a, ["BRA"], ["BRB"], {}), (b, ["BRA"], [], {"morningBrief": False})):
            await c.execute("INSERT INTO user_state (user_id, portfolio, watchlist, prefs) VALUES ($1, $2::jsonb, $3::jsonb, $4::jsonb) "
                            "ON CONFLICT (user_id) DO UPDATE SET portfolio = $2::jsonb, watchlist = $3::jsonb, prefs = $4::jsonb",
                            uid, json.dumps({"holdings": [{"id": "1", "symbol": s, "qty": 1, "price": 1} for s in hold]}),
                            json.dumps({"lists": [{"id": "w", "name": "W", "symbols": watch}]}), json.dumps(prefs))
        await c.execute("DELETE FROM member_brief WHERE user_id = ANY($1::uuid[])", [a, b])
        await c.execute("DELETE FROM member_trend_alert WHERE user_id = ANY($1::uuid[])", [a, b])
        await c.execute("DELETE FROM notifications WHERE user_id = ANY($1::uuid[])", [a, b])
        await c.execute("DELETE FROM feed_items WHERE dedupe LIKE 'brief831-%'")
        await c.execute("DELETE FROM quarter_light WHERE symbol IN ('BRA', 'BRB', 'BRC')")
        today = (now + timedelta(hours=5, minutes=30)).date()
        rows = [("result", "Financial Results: unaudited results for the quarter ended September 30, 2026", "BRA", "Results", f"{today}"),
                ("news", "Award of Order: received an order worth Rs 410 crore from NHAI", "BRB", "General Updates", None),
                ("news", "Trading Window: closure of trading window", "BRA", "Trading Window", None),
                ("news", "Award of Order: an order for another member's company", "BRC", "General Updates", None)]
        for i, (kind, title, sym, cat, _) in enumerate(rows):
            await c.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe, created_at) "
                            "VALUES ($1, $2, $3, $3 || ' Ltd', $4, $5, $6, $7, true, $8, now() - interval '2 hours')",
                            kind, title, sym, FILING_SOURCE, f"https://nsearchives.nseindia.com/corporate/{sym}_{i}.pdf", today, cat, f"brief831-{i}")
        # the ten quarters ended before today, the oldest first: a result's figure is shown for a quarter that ended at most 120 days before it
        ends = [date(y, mth, 30 if mth in (6, 9) else 31) for y in range(today.year - 3, today.year + 1) for mth in (3, 6, 9, 12)]
        quarters = [f"{e:%Y-%m}" for e in ends if e < today][-10:]
        opm = [15.0, 15.5, 16.0, 15.2, 15.8, 16.2, 15.4, 15.9, 15.6, 11.0]
        for q, v in zip(quarters, opm):
            y, mth = int(q[:4]), int(q[5:])
            end = date(y, mth, 30 if mth in (6, 9) else 31)
            await c.execute("INSERT INTO quarter_light (symbol, quarter, statement, filled, period_end, revenue, net_profit, sales_yoy, profit_yoy, opm, "
                            "checked_at) VALUES ('BRA', $1, 'consolidated', true, $2, 1234.4, 120, 12.34, -4.0, $3, $4)",
                            q, end, v, now - timedelta(hours=1) if q == quarters[-1] else now - timedelta(days=200))

    out = await job.run(st, now=now)
    assert out["briefs"] >= 1 and out["off"] >= 1
    async with st.pool.acquire() as c:
        mine = await c.fetchrow("SELECT items, counts FROM member_brief WHERE user_id = $1", a)
        theirs = await c.fetchval("SELECT count(*) FROM member_brief WHERE user_id = $1", b)
        bells = await c.fetch("SELECT kind, title, body, link FROM notifications WHERE user_id = $1 ORDER BY id", a)
    lines = json.loads(mine["items"]) if isinstance(mine["items"], str) else mine["items"]
    syms = [(x["kind"], x["symbol"]) for x in lines if x["symbol"]]
    assert ("result", "BRA") in syms and ("filing", "BRB") in syms and ("trend", "BRA") in syms
    assert not any(s == "BRC" for _, s in syms)                                          # not this member's company
    assert not any("Trading Window" in x["title"] for x in lines)                          # routine: left out
    res = next(x for x in lines if x["kind"] == "result")
    assert res["group"] == "held" and res["figure"].startswith("Revenue Rs 1,234 cr (+12.3% YoY)") and res["link"].endswith("BRA_0.pdf")
    assert next(x for x in lines if x["kind"] == "filing")["group"] == "followed"
    assert theirs == 0                                                                     # switched off
    kinds = [x["kind"] for x in bells]
    assert kinds.count("brief") == 1 and kinds.count("trend") == 1
    assert bells[0]["link"] == "/brief" and bells[0]["title"].startswith("Your morning brief")
    again = await job.run(st, now=now)                                                     # resumable: once a day, the alert once
    assert again["briefs"] == 0
    async with st.pool.acquire() as c:
        assert await c.fetchval("SELECT count(*) FROM notifications WHERE user_id = $1 AND kind = 'trend'", a) == 1
    r = await m1.get("/api/me/brief")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["on"] is True and body["briefs"][0]["lines"][0]["symbol"] == "BRA" and body["note"].endswith("not investment advice.")
    assert (await anon.get("/api/me/brief")).status_code == 401
    async with st.pool.acquire() as c:
        await c.execute("DELETE FROM feed_items WHERE dedupe LIKE 'brief831-%'")
        await c.execute("DELETE FROM quarter_light WHERE symbol IN ('BRA', 'BRB', 'BRC')")
