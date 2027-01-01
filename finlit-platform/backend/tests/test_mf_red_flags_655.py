"""Task #655: the mutual fund red flags (finlit/mfflags). Pure rule cases on a hand-built universe, then the nightly job and the API end to end on the
screener's synthetic funds."""

from __future__ import annotations

import json
import random
import re
from datetime import date, timedelta

import httpx
import pytest
from fastapi import FastAPI

from finlit import mf
from finlit.jobs.registry import by_name
from finlit.mfflags import calc as C, catalog, config, defaults, engine, job
from finlit.mfscreen import calc as SC

RUN = date(2026, 12, 12)
ANCHOR = SC.month_key(date(2026, 11, 30))
ADVICE = re.compile(r"\b(buy|sell|hold|switch|redeem|avoid|exit the|stay invested|should|recommend)\b", re.I)


def navs(months: int, monthly: float, seed: int, wobble: float = 0.01, end: int = ANCHOR, tail=None) -> dict:
    """{month key: NAV} for `months` month-ends up to `end`; `tail` (a dict {months back: return}) overrides chosen months' returns."""
    rnd, v, out = random.Random(seed), 10.0, {}
    for i in range(months, -1, -1):
        mk = end - i
        r = monthly + rnd.uniform(-wobble, wobble)
        if tail and i in tail:
            r = tail[i]
        v *= 1 + r
        out[mk] = round(v, 6)
    return out


def fund(fk: str, ckey="large-cap", tab="equity", by=None, **kw) -> engine.Fund:
    return engine.Fund(fkey=fk, code=abs(hash(fk)) % 10**6, name=kw.pop("name", fk.title() + " Fund"), amc=kw.pop("amc", "Alpha Mutual Fund"), ckey=ckey,
                       tab=tab, launch=kw.pop("launch", date(2015, 1, 1)), by_month=by if by is not None else navs(84, 0.01, hash(fk) % 1000), **kw)


def universe(funds, as_written=False, **kw) -> engine.Universe:
    """as_written: the rulebook's own levels, without the owner's softer ones (27 Dec 2026), for the tests of the triggers themselves."""
    T = config.default_thresholds()
    if as_written:
        T.v = {k: v for k, v in T.v.items() if k[3] not in ("red_shows_as_amber", "one_level_softer", "shows_as_watch")}
    return engine.Universe(funds={f.fkey: f for f in funds}, T=T, run=RUN, anchor=ANCHOR, **kw)


def peers(n=10, ckey="large-cap", tab="equity", monthly=0.01, **kw):
    return [fund(f"{ckey}-peer{i}", ckey, tab, navs(84, monthly, 100 + i), **kw) for i in range(n)]


def flags_of(res, fk):
    return {x["id"]: x for x in res[fk]["flags"]}


# ---------------------------------------------------------------------------------------------- the rulebook's list and the threshold table

def test_every_rule_of_the_rulebook_is_in_the_catalog_once_and_every_rule_worked_out_has_its_numbers_in_the_table():
    ids = [r.id for r in catalog.RULES]
    assert len(ids) == len(set(ids)) == 112
    for sec in "GAPRICEDHM":
        assert any(r.section == sec for r in catalog.RULES), sec
    assert {"A1", "A11", "P10", "R12", "I9", "C9", "E17", "D14", "H12", "M11"} <= set(ids)
    seeded = {f for f, *_ in defaults.D}
    no_numbers = {"H11"}                                       # lock-in: a fact, its years are in the table as a "param" row
    for r in catalog.RULES:
        if r.state != "data":
            assert r.id in seeded or r.id in no_numbers, r.id
        if r.state == "data":
            assert r.missing, r.id                              # a rule FinLit cannot work out always names the missing field
    gaps = catalog.gaps()
    assert {g["id"] for g in gaps} >= {"A8", "D1", "D2", "M2"} and all(g["missing"] or g["state"] == "recording" for g in gaps)
    assert set(catalog.CRITICAL_AT_RED) == {"E1", "E4", "E8", "D1", "D2", "D3", "D7", "D9", "D10", "D13", "H1", "H2", "M8"}
    for f, cls, lv, p, v, _ in defaults.D:
        assert lv in ("amber", "red", "watch", "param") and isinstance(v, (int, float)), (f, cls, lv, p)


def test_the_table_takes_the_most_specific_asset_class_and_falls_back_to_all():
    T = config.Thresholds([("X", "all", "red", "p", 1), ("X", "debt", "red", "p", 2), ("X", "liquid", "red", "p", 3)])
    assert T.get("X", "red", "p", ["liquid", "debt"]) == 3 and T.get("X", "red", "p", ["short-duration", "debt"]) == 2
    assert T.get("X", "red", "p", ["equity"]) == 1 and T.get("X", "amber", "p", ["equity"]) is None
    assert config.default_thresholds().get("C1", "red", "gap_above", ["short-duration", "debt", "active"]) == 0.30


# ---------------------------------------------------------------------------------------------- performance, persistence, not enough history

def test_a_fund_at_the_bottom_of_its_category_is_red_only_when_that_held_at_two_of_three_month_ends():
    lag = fund("laggard", by=navs(84, 0.002, 1))                           # far behind its 10 peers for years: Red at every month-end
    res = engine.evaluate(universe([*peers(), lag]))
    p1 = flags_of(res, "laggard")["P1"]
    assert p1["level"] == "red" and p1["dataDate"] == "2026-11-30" and "bottom tenth" in p1["sentence"] and p1["value"] < 10
    # the same fund, Red only at the latest month-end: the persistence filter keeps it at Amber
    U = universe([*peers(), lag])
    U._lv[("laggard", ANCHOR)] = {"P1": ("red", 5.0, "Ranked in the bottom tenth of its category over 3 years (to Nov 2026).")}
    U._lv[("laggard", ANCHOR - 1)] = {}
    U._lv[("laggard", ANCHOR - 2)] = {"P1": ("amber", 20.0, "x")}
    assert engine.nav_hits(U, lag)["P1"].level == "amber"
    U._lv[("laggard", ANCHOR - 2)] = {"P1": ("red", 6.0, "x")}
    assert engine.nav_hits(U, lag)["P1"].level == "red"


def test_percentile_rules_need_eight_funds_in_the_category():
    lag = fund("laggard", by=navs(84, 0.002, 1))
    res = engine.evaluate(universe([*peers(6), lag]))                       # 7 funds in all
    fl = flags_of(res, "laggard")
    assert "P1" not in fl and "P7" not in fl and "R5" not in fl            # no percentile rule with 7 funds
    assert "below zero" in fl["R4"]["sentence"]                             # R4 still reads a Sharpe ratio under zero, which needs no peers


def test_a_young_fund_gets_not_enough_history_and_the_new_fund_watch_never_a_silent_gap():
    young = fund("young", by=navs(7, 0.01, 3), launch=date(2026, 4, 20))
    res = engine.evaluate(universe([*peers(), young]))
    fl = flags_of(res, "young")
    assert fl["G1"]["level"] == "watch" and fl["G1"]["dataDate"] == "2026-04-20" and "20 Apr 2026" in fl["G1"]["sentence"]
    short = {x["id"]: x["why"] for x in res["young"]["notEnough"]}
    assert {"P1", "P7", "R4", "R5", "R1", "R2"} <= set(short) and "less than 1 year old" in short["P1"]
    assert not any(x in fl for x in ("P1", "R1", "R4"))
    mid = fund("mid", by=navs(20, 0.01, 4), launch=date(2025, 3, 1))     # 20 month-ends: 1-year rules run, 3-year ones say why not
    short = {x["id"]: x["why"] for x in engine.evaluate(universe([*peers(), mid]))["mid"]["notEnough"]}
    assert "P1" in short and "20 on file" in short["P1"] and "P7" not in short


def test_debt_funds_are_measured_against_their_category_median_and_liquid_funds_by_yield_gap():
    deb = [fund(f"d{i}", "short-duration", "debt", navs(84, 0.006, 200 + i, wobble=0.0005)) for i in range(10)]
    bad = fund("dbad", "short-duration", "debt", navs(84, 0.0035, 9, wobble=0.0005))
    liq = [fund(f"l{i}", "liquid", "debt", navs(84, 0.0055, 300 + i, wobble=0.0001)) for i in range(10)]
    slow = fund("lslow", "liquid", "debt", navs(84, 0.0040, 8, wobble=0.0001))
    res = engine.evaluate(universe([*deb, bad, *liq, slow]))
    fb = flags_of(res, "dbad")
    assert fb["PX1Y"]["level"] == "red" and "Trailed its category median by" in fb["PX1Y"]["sentence"]
    assert flags_of(res, "lslow")["PXY"]["level"] == "red" and "annualised yield" in flags_of(res, "lslow")["PXY"]["sentence"]
    assert not any(k.startswith("PX") for k in flags_of(res, "d1"))


# ---------------------------------------------------------------------------------------------- AUM, de-duplication, portfolio, Critical first

def aum_series(start: float, monthly: float, n=24) -> dict:
    return {ANCHOR - i: start * (1 + monthly) ** (n - i) for i in range(n, -1, -1)}


def test_outflow_rules_count_once_at_the_worst_level_with_the_others_named():
    # NAV up 1% a month; assets down 6% a month: a net outflow over 3, 6 and 12 months, all three past Red
    f = fund("leaky", aum_m=aum_series(5000, -0.06))
    res = engine.evaluate(universe([*peers(), f], as_written=True))
    fl = flags_of(res, "leaky")
    out = [k for k in fl if k in ("A3", "A4", "A5")]
    assert len(out) == 1 and fl[out[0]]["level"] == "red" and set(fl[out[0]]["alsoCounts"]) == {"A3", "A4", "A5"} - {out[0]}
    assert "Investors took out a net" in fl[out[0]]["sentence"] and "after taking out market moves" in fl[out[0]]["sentence"]


def holdings(weights, cls="e"):
    return [[f"Stock {i}", f"INE{i:09d}", "Banks", cls, w, 1, 1] for i, w in enumerate(weights)]


def test_a_critical_flag_sorts_first_and_says_the_funds_own_value_never_the_trigger():
    hs = holdings([12.0] + [2.9] * 30) + [["Cash", None, None, "c", 1.0, None, None]]
    f = fund("heavy", ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": hs}], aum_m=aum_series(5000, -0.06))
    res = engine.evaluate(universe([*peers(), f]))
    first = res["heavy"]["flags"][0]
    assert first["id"] == "E4" and first["level"] == "red" and first["critical"] is True
    assert "Stock 0" in first["sentence"] and "12.0%" in first["sentence"] and first["dataDate"] == "2026-11-30"
    levels = [(0 if x["critical"] else 1, engine.LEVEL_RANK[x["level"]]) for x in res["heavy"]["flags"]]
    assert levels == sorted(levels)
    for x in res["heavy"]["flags"]:
        assert set(x) <= {"id", "title", "section", "level", "critical", "value", "dataDate", "sentence", "alsoCounts"}


def test_hybrid_bands_and_index_fund_cash():
    hy = [fund(f"h{i}", "aggressive-hybrid", "hybrid", navs(84, 0.008, 400 + i),
               ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": holdings([7.0] * 10) + holdings([30.0], "d")}]) for i in range(3)]
    low = fund("hlow", "aggressive-hybrid", "hybrid", navs(84, 0.008, 5),
               ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": holdings([5.5] * 10) + holdings([45.0], "d")}])
    idx = fund("idx", "index-funds", "other", navs(84, 0.01, 6),
               ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": holdings([9.5] * 10) + [["Cash", None, None, "c", 5.0, None, None]]}])
    res = engine.evaluate(universe([*hy, low, idx], as_written=True))
    h1 = flags_of(res, "hlow")["H1"]
    assert h1["level"] == "red" and h1["critical"] and "Equity was 55.0%" in h1["sentence"]
    assert flags_of(res, "hlow")["H2"]["level"] == "red"                   # 55% gross equity: under the 65% tax line
    assert "H2" not in flags_of(res, "h0")                                    # 70%: clear of it
    assert "H1" not in flags_of(res, "h0")                                    # 70% equity: inside the band
    assert flags_of(res, "idx")["I5"]["level"] == "red" and not any(k.startswith("E") for k in flags_of(res, "idx"))


def test_costs_against_the_category_median_and_the_regular_plan_gap():
    ps = peers(ter_direct=0.6, ter_regular=1.4, ter_date=date(2026, 12, 11))
    dear = fund("dear", ter_direct=1.3, ter_regular=2.4, ter_date=date(2026, 12, 11))
    fl = flags_of(engine.evaluate(universe([*ps, dear], as_written=True)), "dear")
    assert fl["C1"]["level"] == "red" and "0.70 percentage points above its category median" in fl["C1"]["sentence"]
    assert fl["C5"]["dataDate"] == "2026-12-11" and fl["C5"]["level"] in ("amber", "red")


# ---------------------------------------------------------------------------------------------- recorded histories

def test_history_rules_wait_for_their_window_then_fire_on_a_recorded_change():
    f = fund("t", ter_direct=0.9, ter_date=RUN, managers=["A. Rao"], benchmark="Nifty 100 TRI")
    U = universe([*peers(), f])
    rows = job.new_history(U, {"t": "Equity Scheme - Large Cap Fund"})
    assert {(r[1]) for r in rows if r[0] == "t"} == {"ter_direct", "managers", "benchmark", "category"}
    assert job.new_history(U, {"t": "Equity Scheme - Large Cap Fund"}) == []              # the same values again: nothing new
    short = {x["id"] for x in engine.evaluate(U)["t"]["notEnough"]}
    assert {"C3", "P10", "M1"} <= short
    # four months later: the TER rose 0.30 points, the lead manager and the benchmark changed
    U2 = universe([*peers(), fund("t", ter_direct=1.2, ter_date=RUN, managers=["B. Shah"], benchmark="BSE 100 TRI")],
                  history={"t": {"ter_direct": [(date(2026, 8, 1), 0.9)], "managers": [(date(2026, 8, 1), ["A. Rao"])],
                                 "benchmark": [(date(2026, 8, 1), "Nifty 100 TRI")], "category": [(date(2026, 8, 1), "Equity Scheme - Large Cap Fund")]}})
    new = job.new_history(U2, {"t": "Equity Scheme - Large Cap Fund"})
    assert sorted(r[1] for r in new) == ["benchmark", "managers", "ter_direct"]
    fl = flags_of(engine.evaluate(U2), "t")
    assert fl["C3"]["level"] == "red" and "rose 0.30 percentage points over 3 months" in fl["C3"]["sentence"]
    assert fl["M1"]["level"] == "amber" and fl["P10"]["level"] == "watch" and "M9" not in fl


# ---------------------------------------------------------------------------------------------- wording and the back-test

def test_no_sentence_gives_advice_or_shows_a_threshold():
    ps = peers(ter_direct=0.6, ter_regular=1.4)
    odd = [fund("lag", by=navs(84, 0.002, 1), aum_m=aum_series(500, -0.06), ter_direct=1.6, ter_regular=2.6, exit_pct=2.0, exit_days=730,
                ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": holdings([12.0] + [2.9] * 30)}], managers=["A. Rao"]),
           fund("young", by=navs(5, 0.01, 2), launch=date(2026, 6, 1)), fund("elss", "elss", by=navs(84, 0.01, 3))]
    res = engine.evaluate(universe([*ps, *odd]))
    seen = [x for r in res.values() for x in r["flags"]]
    assert len({x["id"] for x in seen}) >= 8
    for x in seen:
        assert not ADVICE.search(x["sentence"]), x
        assert "threshold" not in x["sentence"].lower() and "trigger" not in x["sentence"].lower()
    assert flags_of(res, "elss")["H11"]["sentence"] == "Money put in is locked in for 3 years from each purchase."


def test_the_back_test_counts_each_category_over_five_years_of_month_ends():
    U = universe([*peers(), fund("laggard", by=navs(84, 0.002, 1))])
    bt = engine.backtest(U)
    assert bt["monthEnds"] == 60 and bt["to"] == "2026-11-30" and bt["from"] == "2021-12-31"
    c = bt["categories"]["large-cap"]
    assert c["fundMonths"] == 11 * 60 and 0 < c["redPct"] < 100 and bt["rules"]["P1"]["red"] > 0
    assert bt["overall"]["fundMonths"] == 660


# ---------------------------------------------------------------------------------------------- the job's own pure parts

def scheme(code, family, plan, category="Equity Scheme - Large Cap Fund", **kw):
    base = {"code": code, "name": f"{family} {plan}", "amc": "Alpha Mutual Fund", "category": category, "plan": plan, "option_class": "Growth", "family": family,
            "isin": f"INF{code:09d}", "isin_reinvest": None, "nav": 12.0, "nav_date": date(2026, 12, 11), "prev_nav": 12.1, "active": True,
            "aum_lakh": 250000.0, "aum_asof": date(2026, 9, 30), "scheme_type": "Open Ended"}
    return {**base, **kw}


def empty_data(schemes):
    return {"schemes": schemes, "monthly": {}, "launch": {}, "ters": {}, "exits": {}, "bench": {}, "managers": {}, "aum_m": {}, "ports": {}, "etf": {},
            "cap_lists": [], "loss": {}, "prism": {}, "history": {}}


def test_the_job_reads_the_direct_growth_option_and_a_one_plan_etfs_only_ter():
    d = empty_data([scheme(1, "fam", "Regular"), scheme(2, "fam", "Direct"), scheme(3, "etf", "Regular", "Other Scheme - Other ETFs"),
                    scheme(4, "gone", "Direct", active=False)])
    d["ters"] = {1: (1.5, 0.7, date(2026, 12, 10)), 3: (0.05, None, date(2026, 12, 10))}
    d["monthly"] = {2: ([SC.month_last(ANCHOR - i) for i in range(3, -1, -1)], [10, 10.1, 10.2, 10.3])}
    d["etf"] = {"INF000000003": 2.5e6}
    U = job.build_universe(d, config.default_thresholds(), RUN)
    assert set(U.funds) == {"fam", "etf"} and U.funds["fam"].code == 2 and U.funds["fam"].ter_direct == 0.7 and U.funds["fam"].ter_regular == 1.5
    assert U.funds["etf"].ter_direct == 0.05 and U.funds["etf"].etf_traded == 2.5e6 and U.funds["fam"].aum_now == 2500.0
    assert U.anchor == ANCHOR and U.funds["fam"].by_month[ANCHOR] == 10.3
    assert U.funds["fam"].scheme_type == "Open"                                 # AMFI's "Open Ended": the exit-load rule reads it
    assert [job.scheme_kind(x) for x in ("Open Ended", "Close Ended", "Closed Ended", "Interval Fund", None)] == ["Open", "Closed", "Closed", "Interval", "Open"]


def test_rules_follow_sebis_categorisation_circular_of_26_feb_2026():
    T = config.default_thresholds()
    for k in ("value", "contra", "focused", "dividend-yield"):
        assert T.get("E1", "param", "min_equity", [k]) == 80, k
    assert T.get("E1", "param", "min_equity", ["multi-cap"]) == 75 and T.get("E1", "param", "max_stocks", ["focused"]) == 30
    # Value fund at 75% equity: under the new 80% floor
    v = fund("val", "value", ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": holdings([7.5] * 10) + holdings([25.0], "d")}])
    assert flags_of(engine.evaluate(universe([*peers(), v], as_written=True)), "val")["E1"]["level"] == "red"
    # two sectoral / thematic schemes of one house overlapping above 50%: the SEBI cap applies between them too
    same = holdings([4.0] * 25)
    a = fund("th1", "sectoral-thematic", ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": same}])
    b = fund("th2", "sectoral-thematic", ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": same}])
    assert flags_of(engine.evaluate(universe([a, b], as_written=True)), "th1")["E8"]["level"] == "red"
    # a Life Cycle Fund's 3% first-year load is SEBI's own, not a flag
    lc = fund("lc", "life-cycle", "solution", exit_pct=3.0, exit_days=365)
    assert "C6" not in flags_of(engine.evaluate(universe([lc], as_written=True)), "lc")
    oe = fund("oe", exit_pct=3.0, exit_days=365)
    assert flags_of(engine.evaluate(universe([*peers(), oe], as_written=True)), "oe")["C6"]["level"] == "red"


def test_the_job_is_registered_after_the_nightly_fund_loads_and_has_a_worker_command():
    j = by_name()["mf-flags"]
    assert j.args == ("refresh-mf-flags",) and j.group == "funds" and set(j.prerequisites) == {"mf", "facts", "portfolios"} and j.cls == "bulk"
    from pathlib import Path
    assert 'add_parser("refresh-mf-flags"' in (Path(__file__).resolve().parents[1] / "finlit/worker.py").read_text()


def test_money_and_dates_are_written_the_indian_way():
    assert C.inr_crore(12345.6) == "₹12,346 crore" and C.day_label(date(2026, 4, 20)) == "20 Apr 2026" and C.mk_label(ANCHOR) == "Nov 2026"


# ---------------------------------------------------------------------------------------------- end to end: the job on the screener's synthetic funds, then the API

from test_mf import needs_db, store  # noqa: E402,F401  (fixture)


@pytest.fixture
async def flagged(store):
    from mfscreen_synth import build, seed
    funds = build()
    await seed(store, funds)
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE mf_red_flags, mf_flag_history, mf_aum_month")
        for f in funds[:6]:
            await conn.execute("INSERT INTO disclosure_facts (fkey, kind, as_of, value, source) VALUES ($1,'managers','2026-11-30',$2::jsonb,'test') ON CONFLICT DO NOTHING",
                               f.family, json.dumps({"names": ["A. Rao", "B. Shah"]}))
            for i in range(14):                                                 # Aug 2025 to Sep 2026, the synthetic NAVs' last month-end
                m = date(2025 + (7 + i) // 12, (7 + i) % 12 + 1, 1)
                await conn.execute("INSERT INTO mf_aum_month (fkey, month, day, aum_crore, grp, grp_name) VALUES ($1,$2,$2,$3,'1','x')", f.family, m, 4000 * (0.9 ** i))
    res = await job.run(store)
    assert res["status"] == "ok", res
    app = FastAPI()
    from finlit.mfflags import api as flags_api
    app.include_router(flags_api.router)
    app.include_router(mf.router)
    app.state.store = store
    app.state.settings = None
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        c.funds, c.res = funds, res
        yield c


@needs_db
async def test_the_nightly_job_writes_one_row_per_fund_records_history_once_and_the_api_sends_no_thresholds(flagged):
    c = flagged
    pool = c._transport.app.state.store.pool
    assert c.res["funds"] == len(c.funds) and c.res["history"] > 0
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_red_flags") == len(c.funds)
        assert await conn.fetchval("SELECT count(*) FROM mf_flag_thresholds") >= len(defaults.D)
        n_hist = await conn.fetchval("SELECT count(*) FROM mf_flag_history")
        bt = await mf._meta(conn, "mfflags:backtest")
        assert bt["monthEnds"] > 0 and bt["categories"]
    again = await job.run(c._transport.app.state.store)                      # a second run: same rows, nothing recorded twice
    assert again["status"] == "ok" and again["history"] == 0
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_flag_history") == n_hist
    leaky = c.funds[0]
    r = await c.get(f"/api/mf/{leaky.codes['Regular|Growth']}/red-flags")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["readFrom"] == leaky.codes["Direct|Growth"] and body["computedAt"] and body["notWorkedOut"]
    ids = {x["id"] for x in body["flags"]}
    assert ids & {"A3", "A4", "A5"} and "M3" not in ids
    text = json.dumps(body).lower()
    for word in ("amber_", "red_", "pct_below", "gap_above", "threshold"):
        assert word not in text
    assert (await c.get("/api/mf/99999999/red-flags")).status_code == 404
    assert (await c.get("/api/mf/123456/red-flags")).status_code == 404
    # the administrators' view (admin_ctx itself is tested with the auth routes): counts, the back-test, the table and the gap list
    from finlit.auth.routes import Ctx, admin_ctx
    app = c._transport.app
    app.dependency_overrides[admin_ctx] = lambda: Ctx(user_id="u1", role="admin", mfa_ok=True)
    try:
        a = (await c.get("/api/admin/mf-red-flags")).json()
    finally:
        app.dependency_overrides.pop(admin_ctx, None)
    assert a["table"]["funds"] == len(c.funds) and a["backtest"]["monthEnds"] > 0 and a["latest"]["categories"]
    assert len(a["rules"]) == 112 and len(a["gaps"]) == len(catalog.gaps()) and len(a["thresholds"]) >= len(defaults.D)
    assert {r["kind"] for r in a["recorded"]} >= {"category", "managers"}


@needs_db
async def test_the_run_record_carries_counts_per_category_and_no_threshold(flagged):
    rec = flagged.res["byCategory"]
    assert "large-cap" in rec and set(rec["large-cap"]) == {"funds", "amberPct", "redPct", "criticalFunds", "backtestAmberPct", "backtestRedPct"}
    assert sum(v["funds"] or 0 for v in rec.values()) == len(flagged.funds)


def test_the_doc_lists_every_rule_finlit_cannot_work_out():
    from pathlib import Path
    doc = (Path(__file__).resolve().parents[2] / "docs/MF-RED-FLAGS.md").read_text()
    gap_part = doc.split("## Data FinLit does not have")[1]
    for g in catalog.gaps():
        if g["state"] == "data":
            assert re.search(rf"\b{g['id']}\b", gap_part) or (g["id"].startswith("PX") and "PX3M-PX5Y" in gap_part), g["id"]
    assert "docs/MF-RED-FLAGS.md" in (Path(__file__).resolve().parents[2] / "docs/JOBS.md").read_text()


def test_every_flag_carries_the_date_of_the_data_it_rests_on():
    """#655 asks for the data date on every flag. On 2 Jan 2027 the live run had 508 of 4,518 flags without one: all of I8 (thin ETF trading), M3 (manager
    load), M5 (manager's record elsewhere) and H11 (lock-in), and G1 / C6 where the launch date or the TER date was missing."""
    d = empty_data([scheme(1, "etf", "Regular", "Other Scheme - Other ETFs", launch=None), scheme(2, "elss", "Direct", "Equity Scheme - ELSS"),
                    *[scheme(10 + i, f"m{i}", "Direct") for i in range(12)], scheme(40, "young", "Direct")])
    d["monthly"] = {**{c: ([SC.month_last(ANCHOR - i) for i in range(48, -1, -1)], [10 * 1.01 ** (48 - i) for i in range(48, -1, -1)]) for c in [2, *range(10, 22)]},
                    40: ([SC.month_last(ANCHOR - i) for i in range(3, -1, -1)], [10, 10.1, 10.2, 10.3])}
    d["etf"] = {"INF000000001": 3.0e5}
    d["managers"] = {f"m{i}": ["A. Rao"] for i in range(12)}
    d["exits"] = {"m0": "3% if redeemed within 1 year"}
    d["dates"] = {"etf": {"INF000000001": date(2026, 12, 31)}, "managers": {f"m{i}": date(2026, 11, 30) for i in range(12)},
                  "exitload": {"m0": date(2026, 12, 20)}}
    U = job.build_universe(d, config.default_thresholds(), RUN)
    assert U.funds["etf"].etf_traded_date == date(2026, 12, 31) and U.funds["m0"].managers_date == date(2026, 11, 30)
    res = engine.evaluate(U)
    got = {(fk, x["id"]): x["dataDate"] for fk, r in res.items() for x in r["flags"]}
    assert got[("etf", "I8")] == "2026-12-31"                         # the last session the 20-session average covers
    assert got[("m0", "M3")] == "2026-11-30"                          # the disclosure that names the manager
    assert got[("m0", "C6")] == "2026-12-20"                          # the disclosure that gives the exit load, not the TER date
    assert got[("elss", "H11")] == RUN.isoformat()
    assert got[("young", "G1")] == SC.month_last(ANCHOR - 3).isoformat()   # no launch date: the first stored month-end its age is counted from
    assert all(v for v in got.values()), [k for k, v in got.items() if not v]


def test_the_managers_record_elsewhere_is_dated_at_the_month_end_of_the_ranks():
    weak = [fund(f"w{i}", by=navs(84, 0.001, i), managers=["A. Rao"]) for i in range(4)]
    res = engine.evaluate(universe([*peers(20), *weak, fund("mine", by=navs(84, 0.03, 77), managers=["A. Rao"])], as_written=True))
    m5 = flags_of(res, "mine")["M5"]
    assert m5["dataDate"] == SC.month_last(ANCHOR).isoformat()
