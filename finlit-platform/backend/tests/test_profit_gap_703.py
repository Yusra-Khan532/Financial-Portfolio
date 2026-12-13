"""Task #703: the built-in profit-gap alert selected members with plan IN ('silver', 'gold'). Since migration 146 moved every old Silver and Gold account to
Platinum no account is on silver, so only Gold members got it, while the Account page offers it to every plan with a watchlist. It now reaches the same
plans as the price targets (targetalerts.py): Equity Portfolio, Combined, Gold and Platinum (and an old silver key, if one is left). Made-up accounts only."""
import json
from datetime import date, timedelta

from finlit import alertengine as eng
from test_auth import app, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

LISTS = {"lists": [{"id": "main", "name": "Main", "symbols": ["RELIANCE"]}], "meta": {}}


async def _gap_quarter(app):
    """RELIANCE's last quarter: sales +37%, profit -36% against the same quarter a year ago (a gap well over 15 points)."""
    end = (date.today() - timedelta(days=20)).isoformat()
    async with app.state.store.pool.acquire() as conn:
        for r in await conn.fetch("SELECT statement, body FROM snapshots WHERE symbol = 'RELIANCE' AND section = 'financials'"):
            d = json.loads(r["body"])
            d["quarterly"]["pl"].update({"periods": ["Q1", "Q2", "Q3", "Q4", "Q5"], "periodEnds": ["a", "b", "c", "d", end],
                                         "rows": {**d["quarterly"]["pl"]["rows"], "revenue": [772, 800, 900, 929, 1057.8], "net_profit": [115.5, 100, 90, 115.3, 73.9]}})
            await conn.execute("UPDATE snapshots SET body = $2 WHERE symbol = 'RELIANCE' AND section = 'financials' AND statement = $1", r["statement"], json.dumps(d))


async def _member(app, email, plan):
    """A made-up member on `plan` whose watchlist holds RELIANCE (saved on Platinum, so a plan without watchlists still has one stored)."""
    c = await signed_in(app, email, plan="platinum")
    assert (await c.put("/api/me/watchlist", json=LISTS)).status_code == 200
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = $2 WHERE lower(email) = $1", email, plan)
    return c


async def test_profit_gap_reaches_every_plan_with_a_watchlist_and_no_other(app):
    want = {"equity": True, "combined": True, "gold": True, "platinum": True, "mfetf": False, "free": False}
    members = {plan: await _member(app, f"gap-{plan}@example.com", plan) for plan in want}
    await _gap_quarter(app)
    assert await eng.auto_profit_gap(app.state.store.pool, app.state.mailer, "http://test") == sum(want.values())
    for plan, c in members.items():
        got = [n for n in (await c.get("/api/notifications")).json()["notifications"] if "revenue and profit growth are" in n["title"]]
        assert bool(got) is want[plan], plan
    assert await eng.auto_profit_gap(app.state.store.pool, app.state.mailer, "http://test") == 0   # still once per company and quarter
    for c in members.values():
        await c.aclose()


async def test_switching_it_off_still_wins(app):
    c = await _member(app, "gap-off@example.com", "platinum")
    assert (await c.put("/api/me/prefs", json={"profitGap": False})).status_code in (200, 204)
    await _gap_quarter(app)
    assert await eng.auto_profit_gap(app.state.store.pool, app.state.mailer, "http://test") == 0
    await c.aclose()
