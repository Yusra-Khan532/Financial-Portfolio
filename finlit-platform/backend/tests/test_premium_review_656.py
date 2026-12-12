"""Task #656 (F2, "Missing and suspect figures"): an ETF premium to NAV beyond fund_check_limits.premium_pct is held back on every page until an
administrator checks it, then shown with the team's note while the gap stays near the checked one; the check can be withdrawn and every step is
logged. The ETF page of an ETF whose index we do not carry still shows its stated benchmark and its expense ratio."""

from __future__ import annotations

import json
import os
from datetime import date

import httpx
import pytest

from finlit import etf
from finlit.etf import premium_gate, row_view, checked_text

SYMS = ["ZZ656P", "ZZ656Q"]
D = date(2098, 12, 30)


def r_(p, review=None, **kw):
    base = {"symbol": "ZZ656P", "display_name": "ZZ FANG ETF", "isin": "INFZZ656P001", "category": None, "price": 243.46, "price_date": D, "nav": 151.0855,
            "nav_date": D, "nav_premium": p, "premium_review": json.dumps(review) if review else None, "reasons": {}, "updated_at": None}
    return {**base, **kw}


def test_within_the_limit_shown_beyond_it_held_until_checked():
    etf.PREMIUM_GATE["limit"] = 10.0
    assert premium_gate(r_(0.4)) == (0.4, None, None) and premium_gate(r_(-10.0))[0] == -10.0 and premium_gate(r_(None)) == (None, None, None)
    p, why, chk = premium_gate(r_(68.4))
    assert p is None and chk is None and "more than 10% apart" in why and "held back until our team has checked it" in why
    v = row_view(r_(68.4))   # every reader (list, page, compare, portfolio, ETF vs index) goes through row_view
    assert v["premium"] is None and v["premiumHeld"] and not v["premiumWide"] and v["why"]["nav_premium"] == why and v["premiumChecked"] is None
    rv = {"premium": 65.0, "navDate": "2098-12-29", "note": "Fund house paused new units (overseas limit).", "at": "2098-12-30T10:00:00+00:00"}
    v = row_view(r_(68.4, rv))   # checked at 65%: 3.4 points away, inside the limit of the checked gap
    assert v["premium"] == 68.4 and v["premiumWide"] and not v["premiumHeld"] and "nav_premium" not in v["why"]
    assert v["premiumChecked"] == "Checked by our team on 30 Dec 2098: Fund house paused new units (overseas limit)."
    v = row_view(r_(80.0, rv))   # moved 15 points from the checked gap: held again
    assert v["premium"] is None and v["premiumHeld"]
    etf.PREMIUM_GATE["limit"] = 20.0   # the limit is the fund check's own (read from fund_check_limits)
    assert premium_gate(r_(15.0))[0] == 15.0 and premium_gate(r_(80.0, rv))[0] == 80.0
    etf.PREMIUM_GATE["limit"] = 10.0
    assert checked_text(None) is None and checked_text({"note": "x", "at": "bad"}) == "Checked by our team: x"


def test_the_ready_made_list_item_takes_the_gate_from_the_current_row():
    etf.PREMIUM_GATE["limit"] = 10.0
    item = {"symbol": "ZZ656P", "premium": 68.4, "premiumWide": True, "why": {"ret_1y": "x"}}   # built before the gate (or before the check)
    out = etf.fresh_premium(item, r_(68.4))
    assert out["premium"] is None and out["premiumHeld"] and out["why"]["ret_1y"] == "x" and "nav_premium" in out["why"] and item["premium"] == 68.4
    assert etf.fresh_premium(item, None) is item


def test_the_nightly_check_lists_a_checked_premium_apart():
    from finlit import fundcheck as F
    rv = {"premium": 66.0, "note": "n", "at": "2098-12-30T10:00:00+00:00"}
    got = {(f.key, f.rule) for f in F.check_premium([r_(68.4, rv), r_(80.0, rv, symbol="ZZ656Q"), r_(3.0, symbol="ZZ656R")], dict(F.DEFAULT_LIMITS))}
    assert got == {("ZZ656P", "checked"), ("ZZ656Q", "review")}


def test_the_score_does_not_use_a_held_premium():
    from finlit.mfscore.metrics import etf_premium
    from finlit.mfscore import model
    assert model.FundIn.__dataclass_fields__["premium_held"].default is False
    texts = json.load(open(os.path.join(os.path.dirname(etf.__file__), "mfscore", "reasons.json")))
    assert "not used" in texts["gaps"]["premium_held"] and etf_premium.__code__.co_names.count("premium_held") >= 1


@pytest.fixture
async def store():
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s, migrate=True)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")

    async def clean(c):
        await c.execute("DELETE FROM etf_funds WHERE symbol = ANY($1::text[])", SYMS)
        await c.execute("DELETE FROM etf_premium_review_log WHERE symbol = ANY($1::text[])", SYMS)
        await c.execute("DELETE FROM fund_check_findings WHERE key = ANY($1::text[])", SYMS)
    async with st.pool.acquire() as c:
        await clean(c)
        e = ("INSERT INTO etf_funds (symbol, isin, instrument_key, exchange_name, display_name, scheme_name, fund_house, category, asset_class, price, price_date, "
             "nav, nav_date, nav_premium) VALUES ($1,$2,$3,$4,$4,$4,'ZZ House','international','international',$5,$6,$7,$6,$8)")
        await c.execute(e, "ZZ656P", "INFZZ656P001", "NSE_EQ|INFZZ656P001", "ZZ NYSE FANG+ ETF", 243.46, D, 151.0855, 61.14)
        await c.execute(e, "ZZ656Q", "INFZZ656Q001", "NSE_EQ|INFZZ656Q001", "ZZ Calm ETF", 100.5, D, 100.0, 0.5)
        await c.execute("INSERT INTO fund_check_findings (kind, key, figure, rule, name, source, site_value) VALUES ('etf','ZZ656P','premium','review','ZZ NYSE FANG+ ETF','s','+61.14%')")
    yield st
    async with st.pool.acquire() as c:
        await clean(c)
    await st.close()


async def test_an_admin_checks_the_premium_then_withdraws_the_check(store):
    from fastapi import FastAPI
    from finlit.auth.routes import Ctx, admin_ctx
    from finlit.fundcheck_api import router
    app = FastAPI()
    app.include_router(router)
    app.state.store = store
    app.dependency_overrides[admin_ctx] = lambda: Ctx(user_id="u1", email="admin@example.test", role="admin", mfa_ok=True)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        assert (await c.post("/api/admin/fund-checks/premium/ZZ656P", json={"note": "short"})).status_code == 422
        r = await c.post("/api/admin/fund-checks/premium/ZZ656Q", json={"note": "Nothing to see here at all."})
        assert r.status_code == 409 and "nothing is held" in r.text           # inside the limit: no check to make
        assert (await c.post("/api/admin/fund-checks/premium/ZZ656X", json={"note": "Nothing to see here at all."})).status_code == 404
        r = await c.post("/api/admin/fund-checks/premium/zz656p", json={"note": "  Fund house   paused new units: overseas limit.  "})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["symbol"] == "ZZ656P" and body["premium"] == 61.14 and body["note"] == "Fund house paused new units: overseas limit."
        assert body["shown"].startswith("Checked by our team on ") and body["shown"].endswith(": Fund house paused new units: overseas limit.")
        async with store.pool.acquire() as conn:
            row = dict(await conn.fetchrow("SELECT * FROM etf_funds WHERE symbol = 'ZZ656P'"))
            assert await conn.fetchval("SELECT rule FROM fund_check_findings WHERE key = 'ZZ656P' AND figure = 'premium'") == "checked"
        v = row_view(row)
        assert v["premium"] == 61.14 and v["premiumChecked"] == body["shown"]
        assert (await c.delete("/api/admin/fund-checks/premium/ZZ656P")).status_code == 200
        assert (await c.delete("/api/admin/fund-checks/premium/ZZ656P")).status_code == 404
        async with store.pool.acquire() as conn:
            row = dict(await conn.fetchrow("SELECT * FROM etf_funds WHERE symbol = 'ZZ656P'"))
            log = [dict(x) for x in await conn.fetch("SELECT action, premium, note, by_email FROM etf_premium_review_log WHERE symbol = 'ZZ656P' ORDER BY id")]
            assert await conn.fetchval("SELECT rule FROM fund_check_findings WHERE key = 'ZZ656P' AND figure = 'premium'") == "review"
        assert row["premium_review"] is None and row_view(row)["premium"] is None
        assert [x["action"] for x in log] == ["checked", "withdrawn"] and all(x["by_email"] == "admin@example.test" and x["premium"] == 61.14 for x in log)
    app.dependency_overrides.clear()


async def test_an_etf_on_an_index_we_do_not_carry_shows_its_benchmark_and_expense_ratio(store, monkeypatch):
    from types import SimpleNamespace
    from finlit import etf_vs_index as E

    async def facts(pool, key):
        return {"benchmark": {"value": "NYSE FANG+ TRI", "asOf": "2098-12-10", "source": "AMFI fund performance"}}

    async def ters(app, rows):
        return {"INFZZ656P001": {"value": 0.66, "asOf": "2098-11-30", "source": "AMFI TER file"}}

    async def opts(app, plan="Direct"):
        return {"etfs": [], "funds": []}
    monkeypatch.setattr(E, "facts_of", facts)
    monkeypatch.setattr(E, "cached_options", opts)
    monkeypatch.setattr(etf, "_ters", ters)
    app = SimpleNamespace(state=SimpleNamespace(store=store))
    out = await E.for_payload(SimpleNamespace(app=app), "ZZ656P")
    assert out["index"] is None and out["stated"]["value"] == "NYSE FANG+ TRI" and "Its stated benchmark is the NYSE FANG+ TRI" in out["why"]
    assert out["terPct"] == 0.66 and out["ter"]["value"] == "0.66%" and out["ter"]["source"] == "AMFI TER file"
