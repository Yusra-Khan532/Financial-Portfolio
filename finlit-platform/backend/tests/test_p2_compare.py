"""Phase 2 pack 04: Compare two figures in Query builder. The 11 new fields (sales_fy/fy1/fy2, profit_fy/fy1/fy2, avg50, avg200, and pack 05's three
scores), their typed names and kinds, the p2_compare switch, and the checks the pack asks for before it ships."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from finlit import compare_fields as cf
from finlit import p2a_flags
from finlit.compare import MetricsIn
from finlit.screener import compute as compute_mod
from finlit.screener import data, qcompare
from finlit.screener.catalog import BY_KEY, CATALOG, P2_CHECK_KEYS, P2_COMPARE_KEYS
from finlit.screener.data import Table
from finlit.screener.qaliases import ALIAS, CURATED, norm
from finlit.screener.qapi import EXAMPLES
from finlit.screener.ql import analyze, canonical
from test_auth import ORIGIN, anon, app, login, new_client, signed_in, signup  # noqa: F401  (fixtures + helpers)
from test_integration import ingested, store  # noqa: F401

FIX = Path(__file__).parent / "fixtures"
TYPED = {   # the pack's table of typed names (README "New fields"), each with the field it must reach
    "sales fy": "sales_fy", "sales_fy": "sales_fy", "Sales FY-1": "sales_fy1", "sales_fy1": "sales_fy1", "Sales FY-2": "sales_fy2", "sales_fy2": "sales_fy2",
    "net profit fy": "profit_fy", "profit fy": "profit_fy", "profit_fy": "profit_fy", "Net profit FY-1": "profit_fy1", "profit fy-1": "profit_fy1",
    "profit_fy1": "profit_fy1", "Net profit FY-2": "profit_fy2", "profit_fy2": "profit_fy2",
    "50-day average": "avg50", "50 day average": "avg50", "ema50": "avg50", "200-day average": "avg200", "200 day average": "avg200", "ema200": "avg200",
    "piotroski f": "piotroski_f", "f-score": "piotroski_f", "Piotroski F": "piotroski_f", "beneish m": "beneish_m", "m-score": "beneish_m",
    "altman z": "altman_z", "z-score": "altman_z",
}
EXAMPLE_CHIPS = ["Sales FY > Sales FY-1\nSales FY-1 > Sales FY-2", "Price > 200-day average", "50-day average > 200-day average", "ROCE > ROE",
                 "Net profit FY >= 1.25 * Net profit FY-1", "Piotroski F >= 7\nDebt to equity < 0.5"]


@pytest.fixture(autouse=True)
def _fresh_switch():
    p2a_flags.reset()
    yield
    p2a_flags.reset()


# ------------------------------------------------------------------------------------------------ the eight new figures
def test_yearly_figures_from_the_statements():
    fin = json.loads((FIX / "p2_checks" / "TCS.json").read_text())["financials"]
    y = cf.yearly_fields(fin)
    assert y == {"p2_fy": 2026.0, "sales_fy": 267021.0, "sales_fy1": 255324.0, "sales_fy2": 240893.0, "profit_fy": 49210.0, "profit_fy1": 48553.0, "profit_fy2": 45908.0}
    # a company listed two years ago has no FY-2: missing, never 0; a gap in the years leaves the field empty instead of shifting it
    young = cf.yearly_fields({"yearly": {"pl": {"periods": ["FY25", "FY26"], "rows": {"revenue": [10, 20], "net_profit": [-1, 2]}}}})
    assert young["sales_fy2"] is None and young["profit_fy2"] is None and young["sales_fy1"] == 10
    gap = cf.yearly_fields({"yearly": {"pl": {"periods": ["FY12", "FY13", "FY25", "FY26"], "rows": {"revenue": [1, 2, 3, 4], "net_profit": [1, 2, 3, 4]}}}})
    assert (gap["sales_fy"], gap["sales_fy1"], gap["sales_fy2"]) == (4, 3, None)
    assert cf.yearly_fields({})["sales_fy"] is None


def test_the_averages_are_simple_averages_of_finished_sessions():
    days = [f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(250)]
    closes = [float(i + 1) for i in range(250)]          # 1, 2, ... 250
    evening = datetime(2026, 12, 9, 18, 0, tzinfo=cf.IST)
    a = cf.average_fields({"price": {"daily": {"t": days, "c": closes}}}, evening)
    assert a == {"avg50": sum(range(201, 251)) / 50, "avg200": sum(range(51, 251)) / 200}     # 225.5 and 150.5: plain averages, not exponential
    # a bar dated today counts only once the session is over (15:30 IST)
    days[-1] = "2026-12-10"
    morning = cf.average_fields({"price": {"daily": {"t": days, "c": closes}}}, datetime(2026, 12, 10, 11, 0, tzinfo=cf.IST))
    assert morning["avg50"] == sum(range(200, 250)) / 50
    after = cf.average_fields({"price": {"daily": {"t": days, "c": closes}}}, datetime(2026, 12, 10, 15, 31, tzinfo=cf.IST))
    assert after["avg50"] == 225.5
    short = cf.average_fields({"price": {"daily": {"t": days[:120], "c": closes[:120]}}}, evening)
    assert short["avg50"] is not None and short["avg200"] is None      # fewer than 200 sessions: no 200-day average


def test_sales_rose_two_years_running_on_the_147_largest():
    """The pack's check: Sales FY > Sales FY-1 and Sales FY-1 > Sales FY-2 on the preview's 147 largest companies gives 119 (live statements, 8 Dec)."""
    pls = json.loads((FIX / "p2_compare" / "largest147_pl.json").read_text())
    n = 0
    for pl in pls.values():
        y = cf.yearly_fields({"yearly": {"pl": pl}})
        if None not in (y["sales_fy"], y["sales_fy1"], y["sales_fy2"]) and y["sales_fy"] > y["sales_fy1"] > y["sales_fy2"]:
            n += 1
    assert len(pls) == 147 and n == 119


def test_the_fields_are_stored_and_change_nothing_else(reliance_sections, monkeypatch):
    m = compute_mod.compute(reliance_sections)
    assert {"sales_fy", "sales_fy1", "sales_fy2", "profit_fy", "profit_fy1", "profit_fy2", "p2_fy"} <= set(m)
    monkeypatch.setattr(compute_mod.compare_fields, "screener_fields", lambda _s: (_ for _ in ()).throw(RuntimeError("left out")))
    without = compute_mod.compute(reliance_sections)
    assert {k: v for k, v in m.items() if k not in P2_COMPARE_KEYS + ("p2_fy",)} == without
    assert not set(P2_COMPARE_KEYS) & {x.key for x in CATALOG}     # outside the catalogue: no existing list grows unless the switch is on


# ------------------------------------------------------------------------------------------------ names and kinds
def test_every_typed_name_reaches_its_field_only_with_the_switch():
    for name, key in TYPED.items():
        a = analyze(f"{name} > 1", "gold", extra=True)
        assert a.ok and a.root.l.key == key, (name, [p.message for p in a.problems])
        off = analyze(f"{name} > 1", "gold")
        assert not off.ok and off.problems[0].code in ("unknown_metric", "missing_operator"), name     # switched off: today's error


def test_no_existing_name_changes():
    """Every name the builder knows today reads the same with the new fields on; so every saved basket and example reads the same."""
    assert {k: v for k, v in qcompare.ALIAS_X.items() if k in ALIAS} == ALIAS
    for m in CATALOG:
        for name in [m.label] + CURATED.get(m.key, []):
            on, off = analyze(f"{name} > 1", "gold", extra=True), analyze(f"{name} > 1", "gold")
            assert on.ok == off.ok and (not off.ok or canonical(on.root) == canonical(off.root)), name
    for ex in EXAMPLES:
        assert canonical(analyze(ex["query"], "gold", True).root) == canonical(analyze(ex["query"], "gold").root)


def test_figures_of_different_kinds_cannot_be_compared():
    pe_roe = analyze("P/E > ROE", "gold", extra=True)
    assert [p.code for p in pe_roe.problems] == ["unit_mismatch"] and "P/E is a multiple (times) but Return on equity is a percentage (%)" in pe_roe.problems[0].message
    for q, a, b in (("Piotroski F > Altman Z", "a score out of 9", "the Altman Z index"), ("Beneish M > Altman Z", "the Beneish M index", "the Altman Z index"),
                    ("Sales FY > 200-day average", "an amount in ₹ crore", "an amount in rupees (₹)"), ("Piotroski F > ROE", "a score out of 9", "a percentage (%)")):
        r = analyze(q, "gold", extra=True)
        assert not r.ok and r.problems[0].code == "unit_mismatch" and a in r.problems[0].message and b in r.problems[0].message, q
    for q in EXAMPLE_CHIPS + ["Sales FY > Market cap", "200-day average > Price", "Altman Z > 2.99", "Beneish M < -1.78", "Piotroski F >= 1.5 * Piotroski F"]:
        assert analyze(q, "gold", extra=True).ok, q
    assert analyze("roe5 > 1", "gold", extra=True).problems[0].code == "unknown_metric"


# ------------------------------------------------------------------------------------------------ the endpoints
def _row(sym, **m):
    return {"symbol": sym, "name": sym.title(), "sector": "IT", "industry": None, "band": "mixed", "metrics": json.dumps(m)}


@pytest.fixture
def table():
    rows = [
        _row("UPUP", market_cap=900, price=110, roce=20, roe=15, sales_fy=300, sales_fy1=200, sales_fy2=100, profit_fy=50, profit_fy1=30, profit_fy2=20, avg50=100, avg200=90,
             piotroski_f=7, beneish_m=-2.5, altman_z=4.0, debt_to_equity=0.2, p2_fy=2026),
        _row("UPDN", market_cap=800, price=80, roce=10, roe=12, sales_fy=300, sales_fy1=310, sales_fy2=100, profit_fy=10, profit_fy1=9, profit_fy2=8, avg50=90, avg200=95,
             piotroski_f=4, beneish_m=-1.5, altman_z=1.2, debt_to_equity=1.5, p2_fy=2026),
        _row("YOUNG", market_cap=700, price=50, sales_fy=300, sales_fy1=200, profit_fy=5, profit_fy1=1, p2_fy=2026),        # no FY-2 yet: never matches a line on it
        _row("BANK", market_cap=600, price=40, sales_fy=90, sales_fy1=80, sales_fy2=70, piotroski_f=8, p2_fy=2025),          # a lender: no M and no Z
    ]
    data._table = Table(rows, {}, {})
    yield data._table
    data.reset()


async def _switch(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'p2_compare'", on)
    p2a_flags.reset()


async def _admin(app, email):  # noqa: F811
    c = new_client(app)
    await signup(app, c, email)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET role = 'admin' WHERE lower(email) = $1", email)
    r = await login(c, email)
    c.headers.update({**ORIGIN, "X-CSRF-Token": r.json()["csrf"]})
    return c


async def test_migration_seeds_the_switch_on(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p2_compare'") is True


async def test_run_compares_figures_and_adds_their_columns(app, table):  # noqa: F811
    silver = await signed_in(app, "c4@example.com", plan="silver")
    r = (await silver.post("/api/screener/ql/run", json={"query": "Sales FY > Sales FY-1 and Sales FY-1 > Sales FY-2"})).json()
    assert r["ok"] and [x["symbol"] for x in r["rows"]] == ["UPUP", "BANK"]     # YOUNG has no FY-2: it does not match (not treated as 0)
    assert r["columns"] == ["market_cap", "price", "sales_fy", "sales_fy1", "sales_fy2"] and [x["fy"] for x in r["rows"]] == ["FY26", "FY25"]
    assert r["leftOut"]["total"] == 1
    k = (await silver.post("/api/screener/ql/run", json={"query": "Net profit FY >= 1.25 * Net profit FY-1"})).json()
    assert [x["symbol"] for x in k["rows"]] == ["UPUP", "YOUNG"]                # 50 >= 37.5 and 5 >= 1.25; UPDN 10 < 11.25
    a = (await silver.post("/api/screener/ql/run", json={"query": "50-day average > 200-day average"})).json()
    assert [x["symbol"] for x in a["rows"]] == ["UPUP"] and "fy" not in a["rows"][0]
    z = (await silver.post("/api/screener/ql/run", json={"query": "Altman Z > 1"})).json()
    assert [x["symbol"] for x in z["rows"]] == ["UPUP", "UPDN"]                 # the lender has no Z: never matched
    bad = (await silver.post("/api/screener/ql/run", json={"query": "P/E > ROE"})).json()
    assert bad["ok"] is False and bad["errors"][0]["code"] == "unit_mismatch"     # the kind error, not an empty result
    ok_or = (await silver.post("/api/screener/ql/run", json={"query": "(Piotroski F >= 8 OR Altman Z > 3)"})).json()
    assert [x["symbol"] for x in ok_or["rows"]] == ["UPUP", "BANK"]               # OR works as it does today
    await silver.aclose()


async def test_ratios_list_the_new_fields(app, table):  # noqa: F811
    silver = await signed_in(app, "c5@example.com", plan="silver")
    on = (await silver.get("/api/screener/ql/ratios")).json()
    new = [r for r in on["ratios"] if r.get("new")]
    assert [r["key"] for r in new] == list(qcompare.NEW_KEYS) and len(new) == 11
    assert all(r["group"] == "p2new" and r["groupLabel"] == "New fields" and not r["locked"] for r in new)
    assert new[0]["names"] == ["Sales FY", "sales_fy", "revenue fy"] and [r["unit"] for r in new][:8] == ["Cr"] * 6 + ["Rs"] * 2
    await _switch(app, False)
    off = (await silver.get("/api/screener/ql/ratios")).json()
    assert len(on["ratios"]) == len(off["ratios"]) + 11 and not any(r.get("new") for r in off["ratios"])
    assert [r["key"] for r in off["ratios"]] == [r["key"] for r in on["ratios"] if not r.get("new")]
    assert on["aliases"] > off["aliases"] and off["aliases"] == len(ALIAS)
    await _switch(app, True)
    await silver.aclose()


async def test_switched_off_the_builder_is_todays(app, table):  # noqa: F811
    silver = await signed_in(app, "c6@example.com", plan="silver")
    await _switch(app, False)
    v = (await silver.post("/api/screener/ql/validate", json={"query": "Sales FY > Sales FY-1"})).json()
    assert v["ok"] is False and v["errors"][0]["code"] == "unknown_metric"
    for body in ({"query": "ROE > 1", "columns": ["sales_fy"]}, {"query": "ROE > 1", "sort": {"key": "avg200", "dir": "desc"}}, {"query": "ROE > 1", "columns": ["piotroski_f"]}):
        r = (await silver.post("/api/screener/ql/run", json=body)).json()
        assert r["ok"] is False and r["errors"][0]["code"] in ("unknown_column", "unknown_sort"), body
    r = (await silver.post("/api/screener/ql/run", json={"query": "ROCE > ROE"})).json()
    assert r["ok"] and all("fy" not in x for x in r["rows"])
    admin = await _admin(app, "boss4@example.com")
    assert (await admin.post("/api/screener/ql/validate", json={"query": "Sales FY > Sales FY-1"})).json()["ok"] is True
    await _switch(app, True)
    await silver.aclose()


async def test_baskets_keep_their_results_and_can_use_the_new_fields(app, table):  # noqa: F811
    silver = await signed_in(app, "c7@example.com", plan="silver")
    old = await silver.post("/api/screener/baskets", json={"name": "Old one", "query": "ROCE > ROE"})
    assert old.status_code == 201, old.text
    before = old.json()["basket"]["count"]
    await _switch(app, False)
    after_off = (await silver.get("/api/screener/baskets")).json()["baskets"][0]["count"]
    await _switch(app, True)
    assert before == after_off
    new = await silver.post("/api/screener/baskets", json={"name": "New one", "query": "Sales FY > Sales FY-1", "columns": ["avg200"]})
    assert new.status_code == 201, new.text
    await silver.aclose()


async def test_the_other_screeners_do_not_take_the_new_fields(app):  # noqa: F811
    silver = await signed_in(app, "c8@example.com", plan="silver")
    for body in ({"columns": ["market_cap", "sales_fy"]}, {"filters": {"avg200": {"min": 1}}}, {"sort": {"key": "profit_fy", "dir": "desc"}}):
        assert (await silver.post("/api/screener/query", json=body)).status_code == 400, body
    for key in P2_COMPARE_KEYS + P2_CHECK_KEYS:
        assert key in BY_KEY and norm(BY_KEY[key].label) in qcompare.EXTRA
        with pytest.raises(ValueError):          # nor the stock compare's measures
            MetricsIn(symbols=["TCS", "INFY"], keys=[key])
    await silver.aclose()
