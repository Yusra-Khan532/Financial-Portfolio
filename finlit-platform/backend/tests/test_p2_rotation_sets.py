"""Phase 2 pack 02 (task #632): Company size and My stocks on the rotation map. The real rotation engine on the package's synthetic NSE folder (the size
groups add up to the counted stocks; a group passed through this path reads exactly as the live rotation reads it; a stock's own group is its return against
the average group), the nightly job, the additions to GET /api/rotation (sectors and industries byte for byte as before, the p2_rotation_sets switch, the
gate, the person's own lists only, 404 for anyone else's, 30 largest) and the job's place in the supervisor."""
import json
from pathlib import Path

import numpy as np
import pytest

import sector_fakes as fakes
from finlit import rotation_sets as rs
from finlit import rotation_sets_job as rj
from finlit import sector_data as sd
from finlit.jobs.registry import LIMIT_POLICY, build_jobs, limit_policy
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures and helpers)
from test_earnings_api import admin_client
from test_integration import ingested, store  # noqa: F401  (fixtures)


# ------------------------------------------------------------------------------------------------ the engine on the synthetic NSE folder
@pytest.fixture(scope="module")
def nse(tmp_path_factory):
    pytest.importorskip("pandas")
    import sys
    sys.path.insert(0, str(Path(rj.__file__).resolve().parents[1] / "finlit_technicals" / "tests"))
    from nse_fixture import write_folder
    from finlit_technicals import NseHistory, SectorEngine
    root = tmp_path_factory.mktemp("nse") / "nse"
    write_folder(root)
    eng = SectorEngine(NseHistory(root), lean=True)
    board = eng.board()
    res = rj.compute(root, [r["name"] for r in board["rows"]], board["date"], {}, eng=eng)
    return root, eng, board, res


def test_the_size_groups_hold_sector_pulses_counted_stocks(nse):
    _, eng, board, res = nse
    assert res["counted"] == sum(int(eng.member[-1, j]) for j in {j for r in board["rows"] for j in eng.groups[r["name"]]})
    assert sum(r["n"] for r in res["sizes"]) + res["unsized"] == res["counted"]
    for r in res["sizes"]:
        assert r["slug"] in ("large", "mid", "small", "micro") and r["kind"] == "size" and r["corner"] and len(r["tail"]) == 8
        assert set(r["vs_average"]) >= {"21d", "126d"} and r["strength_pts"] == r["vs_average"]["126d"]


def test_a_group_passed_through_this_path_reads_as_the_live_rotation_reads_it(nse):
    """The same engine, the same yardstick: an industry group built the way the size groups are gives the live map's own figures and box."""
    import pandas as pd
    from finlit_technicals import rotation as RT
    from finlit_technicals.sectors import run_group
    _, eng, board, _ = nse
    rot = RT.Rotation(eng)
    g = rot.group_names()[0]
    p = eng.panel
    closes, masks = {}, {}
    for j in eng.groups[g]:
        s = pd.Series(p.adj_col(j), index=p.dates).dropna()
        if len(s):
            closes[p.keys[j]] = s
            masks[p.keys[j]] = eng.member[:, j]
    again = RT.Rotation(groups={g: run_group(g, list(closes), closes, p.dates, eng.p, kind="industry", masks=masks)}, bench=rot.bench).row(g)
    live = rot.row(g)
    assert (again["strength_pts"], again["change_pts"], again["corner"], again["tail"]) == (live["strength_pts"], live["change_pts"], live["corner"], live["tail"])


def test_a_stock_is_its_own_group_measured_against_the_average_group(nse):
    from finlit_technicals import rotation as RT
    _, eng, _, res = nse
    rot = RT.Rotation(eng)
    p = eng.panel
    sym, row = next((s, r) for s, r in sorted(res["stocks"].items()) if r)
    j = [k.upper() for k in p.keys].index(sym)
    c = np.asarray(p.adj_col(j), float)
    t = len(c) - 1                                           # the latest session closes the current week
    own = (c[t] / c[t - 126] - 1) * 100
    bench = (rot.bench.iloc[t] / rot.bench.iloc[t - 126] - 1) * 100
    assert row["strength_pts"] == pytest.approx(own - bench, abs=0.06)
    assert row["kind"] == "stock" and row["symbol"] == sym and row["rank"] is None and len(row["tail"]) == 8 and row["close"] > 0


def test_a_stock_with_too_little_history_has_no_row():
    pytest.importorskip("pandas")
    import pandas as pd
    from finlit_technicals import rotation as RT
    from finlit_technicals.sectors import SectorParams, run_group
    cal = pd.bdate_range("2025-01-01", periods=200)
    bench = pd.Series(np.linspace(100, 110, 200), index=cal)
    s = pd.Series(np.linspace(50, 60, 60), index=cal[-60:])            # listed 60 sessions ago: no 6-month figure
    g = run_group("NEWCO", ["NEWCO"], {"NEWCO": s}, cal, SectorParams(min_mem=1, min_ret=1), kind="stock")
    assert RT.Rotation(groups={"NEWCO": g}, params=RT.RotationParams(min_mem=1), bench=bench).group_names() == []


def test_behind_when_the_prices_are_not_on_the_boards_session(nse):
    root, eng, board, _ = nse
    with pytest.raises(rj.Behind):
        rj.compute(root, [r["name"] for r in board["rows"]], "2099-01-01", {}, eng=eng)


def test_holdings_are_counted_as_the_page_counts_them():
    hs = [{"symbol": "NSE:TCS", "qty": 10, "owned": True, "date": "2024-01-01"}, {"symbol": "TCS", "qty": 4, "side": "sell", "owned": True, "date": "2024-02-01"},
          {"symbol": "INFY", "qty": 5, "date": "2024-01-01"}, {"symbol": "INFY", "qty": 5, "side": "sell", "date": "2024-03-01"},
          {"symbol": "HDFCBANK.NS", "qty": 3, "pf": "b2"}, {"symbol": "ITC", "qty": 9, "owned": False}, {"symbol": "LT", "qty": 0}]
    assert rs.net_shares(hs) == {"TCS": 6.0, "HDFCBANK": 3.0, "LT": None}


# ------------------------------------------------------------------------------------------------ the job, the endpoint, the switch (Postgres)
@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    root = tmp_path / "out"
    b = sd.building_dir(root, "20261029-1934")
    fakes.make_release(b, rotation=True)
    sd.publish(b, root, "20261029-1934")
    yield root
    sd.clear_cache()


def fake_compute(res, n_stocks=None):
    calls = []

    def fn(nse_dir, names, as_of, mcaps):
        calls.append(as_of)
        stocks = dict(res["stocks"])
        if n_stocks:                                         # more companies than the map draws
            base = next(r for r in stocks.values() if r)
            for i in range(n_stocks):
                stocks[f"ZZ{i:02d}"] = {**base, "symbol": f"ZZ{i:02d}", "slug": f"zz{i:02d}", "name": f"ZZ{i:02d}", "mcap": 1000.0 + i, "close": 10.0 + i}
        stocks["SHORTCO"] = None
        return {**res, "as_of": as_of, "stocks": stocks}
    fn.calls = calls
    return fn


async def _clean(app, on=True, rows=True):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        if rows:
            await conn.execute("DELETE FROM rotation_set_runs")
            await conn.execute("DELETE FROM rotation_set_stocks")
        await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'p2_rotation_sets'", on)
    rs._flag["at"] = 0.0


async def _uid(app, email):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        return await conn.fetchval("SELECT id FROM users WHERE lower(email) = $1", email)


async def _state(app, uid, watchlist=None, portfolio=None):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO user_state (user_id, watchlist, portfolio) VALUES ($1, $2::jsonb, $3::jsonb) ON CONFLICT (user_id) DO UPDATE "
                           "SET watchlist = EXCLUDED.watchlist, portfolio = EXCLUDED.portfolio", uid, json.dumps(watchlist or {}), json.dumps(portfolio or {}))


@pytest.fixture
async def gold(app):  # noqa: F811
    c = await signed_in(app, "gold-rotsets@example.com", plan="gold")
    yield c
    await c.aclose()


@pytest.mark.integration
async def test_the_migration_seeds_the_switch_on(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p2_rotation_sets'") is True


@pytest.mark.integration
async def test_the_job_stores_the_rows_once_per_board(app, out, nse):  # noqa: F811
    await _clean(app)
    store = app.state.store
    assert await rs.has_work(store) is True
    fn = fake_compute(nse[3])
    res = await rj.refresh(store, compute_fn=fn)
    assert res["status"] == "ok" and res["asOf"] == "2026-10-29" and res["sizes"] == len(nse[3]["sizes"]) and fn.calls == ["2026-10-29"]
    assert await rs.has_work(store) is False
    assert (await rj.refresh(store, compute_fn=fn))["status"] == "unchanged" and len(fn.calls) == 1
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT row FROM rotation_set_stocks WHERE sym = 'SHORTCO'") is None
        assert await conn.fetchval("SELECT count(*) FROM rotation_set_stocks") == len(nse[3]["stocks"]) + 1

    def behind(*a):
        raise rj.Behind("the price files end on 2026-10-28 but the sector board is for 2026-10-29")
    res = await rj.refresh(store, force=True, compute_fn=behind)
    assert res["status"] == "behind" and rj.exit_code(res) == 1


@pytest.mark.integration
async def test_sectors_and_industries_answers_are_byte_for_byte_as_before(app, out, gold):  # noqa: F811
    await _clean(app)
    await rj.refresh(app.state.store, compute_fn=fake_compute({"sizes": [], "stocks": {}, "week": "2026-10-29", "unsized": 0, "counted": 0}))
    asks = ["/api/rotation", "/api/rotation?show=sectors", "/api/rotation?show=industries", "/api/rotation?show=other"]
    now = [await gold.get(u) for u in asks]
    at = [i for i, r in enumerate(app.router.routes) if getattr(r, "endpoint", None) is rs.rotation_map or getattr(r, "original_router", None) is rs.router]
    assert len(at) == 1
    mine = app.router.routes.pop(at[0])                      # the site as it was before this pack
    try:
        assert (await gold.get("/api/rotation?show=size")).json().get("show") == "industries"     # the pack's route is really gone
        before = [await gold.get(u) for u in asks]
    finally:
        app.router.routes.insert(at[0], mine)
    for a, b in zip(now, before):
        assert (a.status_code, a.content, a.headers.get("etag")) == (b.status_code, b.content, b.headers.get("etag"))


@pytest.mark.integration
async def test_company_size_rows_read_like_the_sector_rows(app, out, gold, nse):  # noqa: F811
    await _clean(app)
    r = await gold.get("/api/rotation?show=size")
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["status"] == "not_loaded"
    await rj.refresh(app.state.store, compute_fn=fake_compute(nse[3]))
    b = (await gold.get("/api/rotation?show=size")).json()
    sec = (await gold.get("/api/rotation?show=industries")).json()
    assert b["available"] is True and b["show"] == "size" and b["shown_to"] == "everyone" and [x["slug"] for x in b["rows"]] == [x["slug"] for x in nse[3]["sizes"]]
    assert set(sec["rows"][0]) - set(b["rows"][0]) <= {"leader_flags", "rank_note"}          # every field the map reads
    assert all(len(x["tail"]) == 8 and x["corner_name"] and x["n"] > 0 for x in b["rows"])
    assert sum(x["n"] for x in b["rows"]) + b["unsized"] == b["counted"]


@pytest.mark.integration
async def test_my_stocks_portfolio_watchlist_and_basket_are_the_persons_own(app, out, gold, nse):  # noqa: F811
    await _clean(app)
    await rj.refresh(app.state.store, compute_fn=fake_compute(nse[3], n_stocks=33))
    have = sorted(s for s, r in nse[3]["stocks"].items() if r)
    a, b = have[0], have[1]
    uid = await _uid(app, "gold-rotsets@example.com")
    await _state(app, uid, watchlist={"lists": [{"id": "main", "name": "Core", "symbols": [a, "SHORTCO", "NOSUCH"]}]},
                 portfolio={"holdings": [{"symbol": a, "qty": 10, "owned": True}, {"symbol": b, "qty": 30, "owned": True}]})
    p = (await gold.get("/api/rotation?show=list&portfolio=all")).json()
    rows = {x["symbol"]: x for x in p["rows"]}
    va, vb = 10 * nse[3]["stocks"][a]["close"], 30 * nse[3]["stocks"][b]["close"]
    assert p["list"]["kind"] == "portfolio" and set(rows) == {a, b} and rows[a]["weight_pct"] == round(100 * va / (va + vb), 1)
    assert all(len(x["tail"]) == 8 and x["corner"] for x in p["rows"]) and "no-store" in (await gold.get("/api/rotation?show=list&portfolio=all")).headers["cache-control"]
    w = (await gold.get("/api/rotation?show=list&watchlist=main")).json()
    assert w["list"]["name"] == "Core" and [x["symbol"] for x in w["rows"]] == [a] and "weight_pct" not in w["rows"][0]
    assert {(x["symbol"], x["reason"]) for x in w["list"]["left_off"]} == {("SHORTCO", "too little price history"), ("NOSUCH", "no NSE daily prices")}
    # over 30 companies: the 30 largest by market value
    big = [f"ZZ{i:02d}" for i in range(33)]
    await _state(app, uid, watchlist={"lists": [{"id": "big", "name": "Many", "symbols": big}]})
    m = (await gold.get("/api/rotation?show=list&watchlist=big")).json()
    assert m["list"]["drawn"] == 33 and m["list"]["shown"] == 30 and [x["symbol"] for x in m["rows"]][:2] == ["ZZ32", "ZZ31"] and "ZZ00" not in {x["symbol"] for x in m["rows"]}
    # a saved basket of one's own; another person's list or basket is 404
    made = (await gold.post("/api/screener/baskets", json={"name": "Mine", "query": "ROE >= 38"})).json()["basket"]
    k = await gold.get(f"/api/rotation?show=list&basket={made['id']}")
    assert k.status_code == 200 and k.json()["list"]["kind"] == "basket" and k.json()["list"]["name"] == "Mine"
    other = await signed_in(app, "other-rotsets@example.com", plan="gold")
    assert (await other.get("/api/rotation?show=list&watchlist=big")).status_code == 404
    assert (await other.get(f"/api/rotation?show=list&basket={made['id']}")).status_code == 404
    assert (await other.get("/api/rotation?show=list&basket=not-a-uuid")).status_code == 404
    e = (await other.get("/api/rotation?show=list&portfolio=all")).json()
    assert e["available"] is True and e["rows"] == [] and e["list"]["companies"] == 0
    assert (await other.get("/api/rotation?show=list&portfolio=all&watchlist=big")).status_code == 400
    await other.aclose()


@pytest.mark.integration
async def test_it_follows_the_gate_and_the_switch(app, out, anon, nse):  # noqa: F811
    await _clean(app)
    await rj.refresh(app.state.store, compute_fn=fake_compute(nse[3]))
    free = await signed_in(app, "free-rotsets@example.com", plan="free")
    for c in (anon, free):
        for u in ("/api/rotation?show=size", "/api/rotation?show=list&portfolio=all"):
            r = await c.get(u)
            assert r.status_code == 403 and r.json()["plan"] == "gold"
    await free.aclose()
    await _clean(app, on=False, rows=False)
    try:
        await _switched_off(app)
    finally:
        await _clean(app, on=True)


async def _switched_off(app):  # noqa: F811
    gold2 = await signed_in(app, "gold2-rotsets@example.com", plan="gold")
    for u in ("/api/rotation?show=size", "/api/rotation?show=list&portfolio=all"):
        r = await gold2.get(u)
        assert r.status_code == 200 and r.json() == {"available": False, "status": "hidden"}
    await gold2.aclose()
    admin = await admin_client(app, "root-rotsets@example.com")
    ra = (await admin.get("/api/rotation?show=size")).json()
    assert ra.get("shown_to") == "admin", ra
    await admin.aclose()


# ------------------------------------------------------------------------------------------------ the job in the supervisor
def test_the_job_is_registered_after_the_sector_job_without_changing_any_other_job():
    jobs = {j.name: j for j in build_jobs({"SECTORS_JOB": "on"})}
    j = jobs["rotation-sets"]
    assert j.args == ("refresh-rotation-sets",) and j.cls == "bulk" and j.prerequisites == ("sectors",) and j.probe == "rotation-sets" and j.max_runtime_min == 45
    assert limit_policy(j).startswith("fixed: ") and "rotation-sets" in LIMIT_POLICY
    s = jobs["sectors"]
    assert (s.priority, s.max_runtime_min, s.weight_mb, s.stall_min, s.prerequisites, s.max_attempts) == (13, 90, 450, 45, ("technicals",), 5)
    b = jobs["breadth"]
    assert (b.priority, b.max_runtime_min, b.weight_mb, b.prerequisites) == (16, 30, 490, ("sectors",))   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)


def test_the_probe_is_wired():
    from finlit.jobs import probes
    assert "rotation-sets" in probes.build(object())
