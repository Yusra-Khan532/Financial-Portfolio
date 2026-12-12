"""Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), Mutual Fund Score screener, "2. Filters on top": the filter row holds "Search, Score
range, Score label, Category, Plan, Fund house" and More filters "Returns, Fund size, Expense ratio, Status". The screener gains the Fund house filter,
1, 3 and 5-year return ranges and an expense ratio "from"; its facets give each fund house and each score label with its count per plan, for the bar."""

import pytest

from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfscore_upgrade import seed

pytestmark = pytest.mark.integration


async def test_fund_house_returns_and_expense_from_filter_the_list(app):
    funds, _ = await seed(app, n=10)
    async with app.state.store.pool.acquire() as conn:   # two fund houses: the first three schemes move to another house
        await conn.execute("UPDATE mf_schemes SET amc = 'Other AMC' WHERE code = ANY($1::int[])", [f.code for f in funds[:3]])
    gold = await signed_in(app, "g@example.com", plan="gold")
    g = lambda q: gold.get("/api/mf/score-screener?plan=all&limit=200&" + q)  # noqa: E731
    every = (await g("")).json()["items"]
    assert len(every) == 20
    other = (await g("amc=Other%20AMC")).json()
    assert other["total"] == 3 and {i["amc"] for i in other["items"]} == {"Other AMC"}        # the three schemes moved
    assert (await g("amc=Test%20AMC")).json()["total"] == 17 and (await g("amc=No%20such%20house")).json()["total"] == 0
    for per in ("r1y", "r3y", "r5y"):
        vals = sorted(i[per] for i in every if i[per] is not None)
        mid = vals[len(vals) // 2]
        lo = (await g(f"{per}_min={mid}")).json()["items"]
        hi = (await g(f"{per}_max={mid}")).json()["items"]
        assert lo and all(i[per] >= mid for i in lo) and hi and all(i[per] <= mid for i in hi), per
        assert len(lo) == sum(1 for v in vals if v >= mid)
    ters = sorted(i["ter"] for i in every if i["ter"] is not None)
    t = ters[len(ters) // 2]
    got = (await g(f"ter_min={t}")).json()["items"]
    assert got and all(i["ter"] >= t for i in got) and len(got) == sum(1 for v in ters if v >= t)
    assert (await g(f"ter_min={t}&ter_max={t}")).json()["total"] == sum(1 for v in ters if v == t)
    for bad in ("ter_min=abc", "ter_min=21", "r1y_min=x", "r5y_max=-101"):
        assert (await g(bad)).status_code == 400, bad


async def test_facets_give_fund_houses_and_labels_with_counts(app):
    funds, scores = await seed(app, n=10)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE mf_schemes SET amc = 'Other AMC' WHERE code = ANY($1::int[])", [f.code for f in funds[:3]])
    gold = await signed_in(app, "g@example.com", plan="gold")
    fx = (await gold.get("/api/mf/score-screener/facets")).json()
    houses = {a["name"]: a["n"] for a in fx["amcs"]}
    moved = {}
    for f in funds[:3]:
        moved[f.plan] = moved.get(f.plan, 0) + 1
    assert houses["Other AMC"] == moved and sum(houses["Test AMC"].values()) == 17 and set(houses["Test AMC"]) == {"Direct", "Regular"}
    labels = fx["labels"]
    rated = [s for s in scores if s.final is not None]
    assert sum(sum(v.values()) for v in labels.values()) == len(rated)
    assert set(labels) <= {"Strong", "Healthy", "Average", "Weak", "Poor"}


async def test_the_new_filters_stay_gold_only(app):
    await seed(app, n=4)
    for plan in ("silver", "basic"):
        c = await signed_in(app, f"{plan}@example.com", plan=plan)
        d = (await c.get("/api/mf/score-screener?amc=Test%20AMC&r1y_min=0")).json()
        assert d["locked"] is True and not d["items"]
        f = (await c.get("/api/mf/score-screener/facets")).json()
        assert f["locked"] is True and "amcs" not in f and "labels" not in f
