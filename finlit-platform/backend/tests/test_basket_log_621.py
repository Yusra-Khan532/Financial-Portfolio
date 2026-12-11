"""Task #621 part F (pack 02, "Basket change log and alerts"): the diff of a saved basket after each close, the job, the endpoints, the plan gate and the
alert allowance."""

import json
from datetime import date

import pytest

from finlit.jobs.registry import build_jobs
from finlit.screener import basket_log as bl
from finlit.screener import data
from finlit.screener.data import Table
from test_auth import app, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

D1, D2, D3 = date(2026, 12, 4), date(2026, 12, 7), date(2026, 12, 8)


def row(sym, **m):
    return {"symbol": sym, "name": sym.title() + " Ltd", "sector": "IT", "industry": None, "band": "mixed", "metrics": json.dumps(m)}


def table(changes=None, drop=()):
    """Ten companies: P/E 10..19, ROCE 30..21 (%), price 100; `changes` overrides some figures, `drop` leaves companies out."""
    rows = []
    for i in range(10):
        m = {"market_cap": 1000 + i, "pe": 10 + i, "roce": 30 - i, "price": 100.0, "q_period_end": 20260930}
        m.update((changes or {}).get(f"C{i}", {}))
        if f"C{i}" not in drop:
            rows.append(row(f"C{i}", **m))
    return Table(rows, {}, {})


# ------------------------------------------------------------------------------------------------------------------ the words (no database)
def test_figures_use_the_members_units_and_a_true_minus():
    assert bl.fmt_value("pe", 15.44) == "15.4"
    assert bl.fmt_value("roce", 21.6) == "21.6%"
    assert bl.fmt_value("roce", -3.25) == "−3.2%" or bl.fmt_value("roce", -3.25) == "−3.3%"
    assert bl.fmt_value("market_cap", 123456.0) == "₹1,23,456 Cr"
    assert bl.fmt_value("pe", float("nan")) == "not available"
    assert "-" not in bl.fmt_value("roce", -1.0)


def test_chip_says_after_which_close():
    assert bl.chip_text(1, 2, D2) == "+1 joined · 2 left after the 7 Dec close"
    assert bl.chip_text(0, 0, D2) == "No change after the 7 Dec close"
    assert bl.chip_text(3, 0, D3) == "+3 joined after the 8 Dec close"


def test_diff_names_the_rule_crossed_and_the_new_value():
    t1 = table()
    q = "Market Cap > 500 Cr\nP/E < 15\nROCE > 22%"
    a = bl.evaluate(t1, q, False, "silver")
    assert a["status"] == "ok" and a["members"] == {"C0", "C1", "C2", "C3", "C4"}
    # after the next close: C2's P/E rose to 15.4, C3's ROCE fell to 21.6 in new results, C8 (P/E 18, ROCE 22%) now meets every rule
    t2 = table({"C2": {"pe": 15.4}, "C3": {"roce": 21.6, "q_period_end": 20261231}, "C8": {"pe": 14.6, "roce": 23}})
    b = bl.evaluate(t2, q, False, "silver")
    joined, left = bl.diff(t2, b, a["members"], bl.unpack_states(a["states"]))
    assert [c["symbol"] for c in joined] == ["C8"] and [c["symbol"] for c in left] == ["C2", "C3"]
    assert left[0]["rules"][0]["text"] == "P/E rose to 15.4 (rule: P/E < 15)"
    assert left[0]["rules"][0] == {"field": "pe", "op": "<", "limit": 15.0, "value": 15.4, "text": "P/E rose to 15.4 (rule: P/E < 15)"}
    assert left[1]["rules"][0]["text"] == "ROCE fell to 21.6% in its new results (rule: ROCE > 22%)"
    # the joined company: every clause that flipped from false to true (P/E fell, ROCE rose), and only those
    assert [r["text"] for r in joined[0]["rules"]] == ["P/E fell to 14.6 (rule: P/E < 15)", "ROCE rose to 23.0% (rule: ROCE > 22%)"]


def test_a_missing_figure_or_a_company_gone_is_said_plainly():
    t1 = table()
    q = "P/E < 12"
    a = bl.evaluate(t1, q, False, "silver")
    t2 = Table([row("C0", pe=11)] + [row("C1", market_cap=5)], {}, {})
    b = bl.evaluate(t2, q, False, "silver")
    _, left = bl.diff(t2, b, a["members"], bl.unpack_states(a["states"]))
    assert left[0]["symbol"] == "C1" and left[0]["rules"][0]["text"] == "P/E is not available now (rule: P/E < 12)"
    t3 = Table([row("C1", pe=11)], {}, {})
    _, gone = bl.diff(t3, bl.evaluate(t3, q, False, "silver"), {"C0", "C1"}, {})
    assert gone[0]["symbol"] == "C0" and gone[0]["rules"][0]["text"] == "is no longer in FinLit's company list"


def test_an_or_query_and_a_reversed_comparison():
    t1 = table()
    q = "(P/E < 11 OR ROCE > 28%) AND 15 > P/E"
    a = bl.evaluate(t1, q, False, "silver")
    assert a["members"] == {"C0", "C1"}
    t2 = table({"C1": {"roce": 27}})
    b = bl.evaluate(t2, q, False, "silver")
    _, left = bl.diff(t2, b, a["members"], bl.unpack_states(a["states"]))
    assert [c["symbol"] for c in left] == ["C1"] and left[0]["rules"][0]["text"] == "ROCE fell to 27.0% (rule: ROCE > 28%)"
    t3 = table({"C0": {"pe": 16}})
    c = bl.evaluate(t3, q, False, "silver")
    _, left = bl.diff(t3, c, a["members"], bl.unpack_states(a["states"]))
    assert [r["text"] for r in left[0]["rules"]] == ["P/E rose to 16.0 (rule: P/E < 11)", "P/E rose to 16.0 (rule: 15 > P/E)"]   # every clause that flipped


def test_a_locked_ratio_is_not_run_for_a_lower_plan():
    assert bl.evaluate(table(), "Prism score > 50", False, "silver")["status"] == "locked"
    assert bl.evaluate(table(), "ROE >", False, "gold")["status"] == "invalid"


def test_drift_of_an_equal_weight_basket():
    t = table({"C0": {"price": 300.0}})
    base = {"C0": 100.0, "C1": 100.0, "C2": 100.0, "C3": 100.0}
    moves = dict(bl.drift_moves(t, base, 5))
    # C0 tripled: 3 / 6 = 50% against an equal 25% (+25 points); the others 1 / 6 = 16.7% (-8.3 points)
    assert moves == {"C0": 25.0, "C1": -8.3, "C2": -8.3, "C3": -8.3}
    assert bl.drift_moves(t, base, 30) == []


def test_the_job_is_registered_after_presets_with_a_probe():
    j = next(j for j in build_jobs({}) if j.name == "basket-changes")
    assert j.args == ("log-baskets",) and j.prerequisites == ("presets",) and j.probe == "basket-changes" and j.sla is not None
    from finlit.jobs.registry import LIMIT_POLICY
    assert LIMIT_POLICY["basket-changes"].startswith("database:")


# ------------------------------------------------------------------------------------------------------------------ the job and the endpoints


async def _clean(store_):
    async with store_.pool.acquire() as conn:    # baskets left by an earlier test (or run) would be logged too
        await conn.execute("DELETE FROM query_baskets")
        await conn.execute("DELETE FROM notifications WHERE kind = 'basket'")


async def _day(conn, d):
    await conn.execute("INSERT INTO preset_meta (key, value) VALUES ('last_run', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value = $1::jsonb",
                       json.dumps({"asOf": d.isoformat()}))


@pytest.mark.integration
async def test_job_logs_changes_and_the_endpoints_show_them(app):  # noqa: F811
    store_ = app.state.store
    await _clean(store_)
    c = await signed_in(app, "bk@example.com", plan="silver")
    data._table = table()
    made = (await c.post("/api/screener/baskets", json={"name": "Low P/E, high ROCE", "query": "Market Cap > 500 Cr\nP/E < 15\nROCE > 22%"})).json()["basket"]
    bid = made["id"]
    async with store_.pool.acquire() as conn:
        await _day(conn, D1)
    assert await bl.has_work(store_) is True
    s1 = await bl.run(store_, table=table())
    assert s1["day"] == "2026-12-04" and s1["start"] == 1 and s1["joined"] == 0
    assert await bl.has_work(store_) is False                       # the day is done: the probe is quiet
    assert (await bl.run(store_, table=table()))["baskets"] == 0     # and a second run does nothing (never two runs a day)
    t2 = table({"C2": {"pe": 15.4}, "C3": {"roce": 21.6, "q_period_end": 20261231}, "C7": {"pe": 14.6, "roce": 23}})
    async with store_.pool.acquire() as conn:
        await _day(conn, D2)
    s2 = await bl.run(store_, table=t2)
    assert s2["compared"] == 1 and s2["joined"] == 1 and s2["left"] == 2

    lst = (await c.get("/api/screener/baskets")).json()["baskets"][0]
    assert lst["lastRun"]["chip"] == "+1 joined · 2 left after the 7 Dec close" and lst["lastRun"]["count"] == 4 and lst["unseen_changes"] == 3
    assert (lst["unseen_joined"], lst["unseen_left"]) == (1, 2)       # task #616 (pack 12): the same changes, split for the dashboard
    ch = (await c.get(f"/api/screener/baskets/{bid}/changes")).json()
    assert [r["d"] for r in ch["runs"]] == ["2026-12-07", "2026-12-04"] and ch["runs"][1]["kind"] == "start" and ch["start"]["count"] == 5
    run = ch["runs"][0]
    assert [x["name"] for x in run["joined"]] == ["C7 Ltd"] and [x["symbol"] for x in run["left"]] == ["C2", "C3"]
    assert run["left"][0]["rules"] == [{"text": "P/E rose to 15.4 (rule: P/E < 15)"}]
    assert {"d", "kind", "isin", "name", "rules"} <= set(ch["changes"][0])          # the pack's flat shape too
    assert (await c.post(f"/api/screener/baskets/{bid}/seen")).status_code == 200
    seen = (await c.get("/api/screener/baskets")).json()["baskets"][0]
    assert seen["unseen_changes"] == 0 and (seen["unseen_joined"], seen["unseen_left"]) == (0, 0)
    assert (await c.get(f"/api/screener/baskets/{bid}/changes?before=2026-12-05")).json()["runs"][0]["d"] == "2026-12-04"
    assert (await c.get(f"/api/screener/baskets/{bid}/changes?before=7-12-2026")).status_code == 422

    # a changed query starts the log again: nothing is compared across two different queries
    await c.put(f"/api/screener/baskets/{bid}", json={"query": "P/E < 12"})
    async with store_.pool.acquire() as conn:
        await _day(conn, D3)
    s3 = await bl.run(store_, table=t2)
    assert s3["rules"] == 1 and s3["joined"] == 0 and s3["left"] == 0

    # someone else cannot read or change it (the saved-basket gate)
    other = await signed_in(app, "ot@example.com", plan="gold")
    for path in ("changes", "alerts"):
        assert (await other.get(f"/api/screener/baskets/{bid}/{path}")).status_code == 404
    assert (await other.post(f"/api/screener/baskets/{bid}/seen")).status_code == 404
    assert (await other.put(f"/api/screener/baskets/{bid}/alerts", json={"on_change": True})).status_code == 404
    await c.aclose(); await other.aclose()


@pytest.mark.integration
async def test_alert_counts_against_the_allowance_and_is_sent_once_a_day(app):  # noqa: F811
    store_ = app.state.store
    await _clean(store_)
    c = await signed_in(app, "al@example.com", plan="basic")       # the Free plan: 3 alerts at a time
    data._table = table()
    bid = (await c.post("/api/screener/baskets", json={"name": "Cheap", "query": "P/E < 15"})).json()["basket"]["id"]
    off = (await c.get(f"/api/screener/baskets/{bid}/alerts")).json()
    assert off["on_change"] is False and off["limit"] == 3 and off["used"] == 0 and off["where_to"] == "bell_email"
    async with store_.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = 'al@example.com'")
        for s in ("C1", "C2", "C3"):
            await conn.execute("INSERT INTO alerts (user_id, symbol, metric, op, value) VALUES ($1, $2, 'price', 'above', 1)", uid, s)
    full = await c.put(f"/api/screener/baskets/{bid}/alerts", json={"on_change": True, "where_to": "bell"})
    assert full.status_code == 409 and full.json()["detail"]["reason"] == "allowance_used" and full.json()["detail"]["resets"] is None
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM alerts WHERE user_id = $1 AND symbol = 'C3'", uid)
    on = await c.put(f"/api/screener/baskets/{bid}/alerts", json={"on_change": True, "where_to": "bell"})
    assert on.status_code == 200 and on.json()["on_change"] is True and on.json()["used"] == 3 and on.json()["where_to"] == "bell"
    assert (await c.get(f"/api/screener/baskets/{bid}/alerts")).json()["on_change"] is True        # the switch persists
    assert (await c.get("/api/alerts")).json()["basketAlerts"] == 1                                 # the Alerts page counts it
    # the basket's alert is one of the plan's alerts: no room for a fourth alert on the Alerts page either
    r = await c.post("/api/alerts", json={"symbol": "C4", "metric": "price", "op": "above", "value": 5})
    assert r.status_code in (403, 404) and (r.status_code == 404 or r.json()["detail"]["status"] == "plan_limit")
    assert (await c.put(f"/api/screener/baskets/{bid}/alerts", json={"on_change": True, "where_to": "nowhere"})).status_code == 422

    async with store_.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'p1_baskets_log'")
        await _day(conn, D1)
    await bl.run(store_, table=table())
    async with store_.pool.acquire() as conn:
        await _day(conn, D2)
    s = await bl.run(store_, table=table({"C9": {"pe": 14}}))
    assert s["joined"] == 1 and s["alerts"] == 0               # the page switch is off: the log is written, no alert goes out
    async with store_.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'p1_baskets_log'")
        await conn.execute("DELETE FROM basket_runs WHERE trade_date = $1", D2)
        await conn.execute("DELETE FROM basket_changes WHERE trade_date = $1", D2)
        await conn.execute("DELETE FROM basket_members")
        await conn.execute("INSERT INTO basket_members (basket_id, trade_date, symbol) SELECT $1::uuid, $2, s FROM unnest($3::text[]) s", bid, D1, ["C0", "C1", "C2", "C3", "C4"])
    s = await bl.run(store_, table=table({"C9": {"pe": 14}}))
    assert s["alerts"] == 1
    async with store_.pool.acquire() as conn:
        n = await conn.fetchrow("SELECT kind, title, body, link FROM notifications WHERE user_id = $1 AND kind = 'basket'", uid)
        assert n["title"] == "Basket “Cheap”: +1 joined after the 7 Dec close" and "C9 Ltd" in n["body"] and n["link"] == "/query-builder#qb-baskets"
        assert "not advice" in n["body"]
        # at most one alert a day: the same day again sends nothing
        await conn.execute("DELETE FROM basket_runs WHERE trade_date = $1", D2)
    assert (await bl.run(store_, table=table({"C9": {"pe": 14}, "C8": {"pe": 14}})))["alerts"] == 0
    async with store_.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM notifications WHERE user_id = $1 AND kind = 'basket'", uid) == 1
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'p1_baskets_log'")
    # switching off frees the allowance
    assert (await c.put(f"/api/screener/baskets/{bid}/alerts", json={"on_change": False})).json()["used"] == 2
    await c.aclose()


@pytest.mark.integration
async def test_twelve_months_are_kept(app):  # noqa: F811
    store_ = app.state.store
    await _clean(store_)
    c = await signed_in(app, "pr@example.com", plan="silver")
    data._table = table()
    bid = (await c.post("/api/screener/baskets", json={"name": "Old", "query": "P/E < 15"})).json()["basket"]["id"]
    async with store_.pool.acquire() as conn:
        await conn.execute("INSERT INTO basket_runs (basket_id, trade_date, kind, count) VALUES ($1, '2025-11-01', 'run', 3), ($1, '2026-01-02', 'run', 3)", bid)
        await conn.execute("INSERT INTO basket_changes (basket_id, trade_date, symbol, kind) VALUES ($1, '2025-11-01', 'C1', 'left')", bid)
        assert await bl.prune(conn, D2) == 2
        assert await conn.fetchval("SELECT count(*) FROM basket_runs WHERE basket_id = $1", bid) == 1
    await c.aclose()
