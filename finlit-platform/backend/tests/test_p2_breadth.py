"""Phase 2 pack 01 (task #632): Market breadth on Sector Pulse. The formulas (simple averages, rose/fell, 52-week highs and lows, no look-ahead), the
real sector engine on the package's synthetic NSE folder (one counted list, same as the board), the nightly job (new sessions only; a re-run gives the same
row), the endpoint (the one counted number, Sector Pulse's gate, the p2_breadth switch) and the job's place in the supervisor."""
import json
from datetime import date
from pathlib import Path

import numpy as np
import pytest

import sector_fakes as fakes
from finlit import breadth as br
from finlit import breadth_job as bj
from finlit import sector_data as sd
from finlit.jobs.registry import LIMIT_POLICY, build_jobs, limit_policy
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures and helpers)
from test_earnings_api import admin_client
from test_integration import ingested, store  # noqa: F401  (fixtures)

D = np.array([np.datetime64("2026-01-01") + np.timedelta64(i, "D") for i in range(420)], dtype="datetime64[D]")


# ------------------------------------------------------------------------------------------------ the formulas
def test_the_20_day_average_is_the_simple_average_of_the_last_20_closes_not_an_exponential_one():
    # a dip to 20 nineteen sessions ago, then 18 closes at 100, then 97: the simple average of the last 20 closes is (20 + 18 x 100 + 97) / 20 = 95.85, so
    # 97 is ABOVE it (rising); an exponential 20-day average of the same closes is about 98.6, so it would say "not rising"
    c = np.array([100.0, 20.0] + [100.0] * 18 + [97.0])
    f = bj.stock_flags(D[:21], c, c, c)
    assert f["a20"][20] and f["h20"][20] and f["h20"][19] and not f["h20"][18]
    assert 97.0 > c[1:].mean()
    alpha, e = 2 / 21, 100.0
    for x in c[1:]:
        e = alpha * x + (1 - alpha) * e
    assert 97.0 < e                                       # the exponential reading would have said "not rising"


def test_an_average_counts_the_stocks_own_closes_and_skips_days_it_did_not_trade():
    c = np.array([10.0] * 25)
    c[[3, 7]] = np.nan                                    # two days without a trade
    c[-1] = 11.0
    f = bj.stock_flags(D[:25], c, c, c)
    assert f["h20"][21] and not f["h20"][20]              # the 20th own close is on day 21, not day 19
    assert f["a20"][24] and not f["a20"][23]
    assert not f["a20"][3] and not f["rose"][3]           # no close that day: nothing is counted


def test_rose_and_fell_compare_with_the_previous_close_and_unchanged_counts_in_neither():
    c = np.array([10.0, 11.0, 11.0, 9.0])
    f = bj.stock_flags(D[:4], c, c, c)
    assert list(f["rose"]) == [False, True, False, False] and list(f["fell"]) == [False, False, False, True]


def test_a_new_52_week_high_beats_the_highest_high_of_the_previous_52_weeks_and_needs_a_full_year():
    n = 400
    c = np.full(n, 100.0)
    h, lo = c + 1, c - 1
    h[10] = 150.0                                          # an old high, more than 52 weeks before day 380
    h[380] = 120.0                                         # above every high of the previous 364 days (101), below the old one
    lo[390] = 50.0
    f = bj.stock_flags(D[:n], c, h, lo)
    assert f["hi"][380] and f["lo"][390] and f["hi"].sum() == 1 and f["lo"].sum() == 1
    h2 = h.copy()
    h2[300] = 130.0                                        # within the 52 weeks before day 380: 120 is no longer a new high
    assert not bj.stock_flags(D[:n], c, h2, lo)["hi"][380]
    assert not bj.stock_flags(D[:n], c, h2, lo)["hi"][300]  # only 300 days of prices before it: no full year, never a new 52-week high


def test_a_stock_is_counted_only_on_the_days_it_was_in_the_list_no_look_ahead():
    c = np.column_stack([np.linspace(100, 120, 30), np.linspace(100, 120, 30)])
    member = np.ones((30, 2), bool)
    member[:20, 1] = False                                 # the second stock joined the list on day 20
    res = bj.count_sessions(D[:30], c, c, c, member, 0)
    assert [r["n"] for r in res["rows"]][:20] == [1] * 20 and res["rows"][20]["n"] == 2
    assert res["rows"][-1]["a20"] == 2 and res["rows"][-1]["rose"] == 2


def test_a_month_earlier_is_the_last_session_on_or_before_the_same_date():
    assert bj.month_before(date(2026, 12, 7)) == date(2026, 11, 7) and bj.month_before(date(2026, 3, 31)) == date(2026, 2, 28)
    assert bj.month_before(date(2026, 1, 15)) == date(2025, 12, 15)
    sessions = [date(2026, 11, 5), date(2026, 11, 6), date(2026, 11, 9), date(2026, 12, 7)]
    assert sessions[bj.session_on_or_before(sessions, bj.month_before(date(2026, 12, 7)))] == date(2026, 11, 6)   # 7 Nov 2026 is a Saturday


def test_sizes_follow_the_sites_one_rule_and_add_up_to_the_traded_count():
    c = np.column_stack([np.linspace(100, 130, 70)] * 4)
    member = np.ones((70, 4), bool)
    res = bj.count_sessions(D[:70], c, c, c, member, 0)
    rows = bj.size_rows(D[:70], res["flags"], res["act"], ["large", "mid", "micro", "micro"], 40)
    assert [r["band"] for r in rows] == ["large", "mid", "small", "micro"]
    assert sum(r["n"] for r in rows) == res["rows"][-1]["n"] == 4 and rows[3]["n"] == 2 and rows[2]["n"] == 0
    assert len(rows[0]["a50_3m_pct"]) == bj.SPARK_SESSIONS and rows[0]["a50_3m_pct"][-1] == 100.0 and rows[2]["a50_3m_pct"][-1] is None
    assert rows[0]["a50_month_ago_pct"] == 0.0             # day 40: fewer than 50 closes, no 50-day average yet


# ------------------------------------------------------------------------------------------------ the real engine on the synthetic NSE folder
@pytest.fixture(scope="module")
def nse_engine(tmp_path_factory):
    pytest.importorskip("pandas")
    import sys
    sys.path.insert(0, str(Path(bj.__file__).resolve().parents[1] / "finlit_technicals" / "tests"))
    from nse_fixture import write_folder
    from finlit_technicals import NseHistory, SectorEngine
    root = tmp_path_factory.mktemp("nse") / "nse"
    write_folder(root)
    eng = SectorEngine(NseHistory(root), lean=True)
    return root, eng, eng.board()


def test_the_engine_counts_the_boards_stocks_with_simple_averages(nse_engine):
    root, eng, board = nse_engine
    names = [r["name"] for r in board["rows"]]
    res = bj.compute(root, names, board["date"], {})
    last = res["rows"][-1]
    assert last["d"] == board["date"] and last["n"] == res["traded"] == board["universe"]["counted_in_groups_with_reading"]
    # the same count worked out by hand: each counted stock's last close against the plain mean of its own last 20 adjusted closes
    p = eng.panel
    cols = sorted({j for nm in names for j in eng.groups[nm]})
    want = 0
    for j in cols:
        if not (eng.member[-1, j] and p.close[-1, j] == p.close[-1, j]):
            continue
        s = p.adj_col(j)
        s = s[~np.isnan(s)]
        want += bool(s[-1] > s[-20:].mean())
    assert last["a20"] == want
    assert 240 <= len(res["rows"]) <= 262 and res["rows"][0]["d"] > str(bj.year_before(date.fromisoformat(board["date"])))
    assert res["month_ago"] == str(bj.month_before(date.fromisoformat(board["date"])))[:10] or res["month_ago"] < str(bj.month_before(date.fromisoformat(board["date"])))
    assert sum(z["n"] for z in res["sizes"]) + res["unsized"] == res["traded"]


def test_behind_when_the_prices_are_not_on_the_boards_session(nse_engine):
    root, _, board = nse_engine
    with pytest.raises(bj.Behind):
        bj.compute(root, [r["name"] for r in board["rows"]], "2099-01-01", {})


def test_price_files_a_session_past_the_board_are_counted_to_the_boards_session(nse_engine):
    # 11 Dec 2026: a sector run refreshed the price files to 10 Dec and timed out before publishing its board (still 9 Dec); breadth must count to 9 Dec,
    # the same rows as when the files ended there, not fail every retry until the next board
    root, eng, board = nse_engine
    names = [r["name"] for r in board["rows"]]
    full = bj.compute(root, names, board["date"], {})
    prev = full["rows"][-2]["d"]
    res = bj.compute(root, names, prev, {})
    assert res["as_of"] == prev and res["rows"][-1]["d"] == prev
    assert res["rows"][-1] == full["rows"][-2]             # no look-ahead: the 9 Dec row is the same whether or not the files hold 10 Dec
    assert all(r["d"] <= prev for r in res["rows"])


def test_market_values_put_each_stock_in_its_size(nse_engine):
    root, eng, board = nse_engine
    names = [r["name"] for r in board["rows"]]
    keys = [eng.panel.keys[j] for j in sorted({j for nm in names for j in eng.groups[nm]})]
    res = bj.compute(root, names, board["date"], {k.upper(): 80_000.0 for k in keys})
    by = {z["band"]: z["n"] for z in res["sizes"]}
    assert by["large"] == res["traded"] and by["mid"] == by["small"] == by["micro"] == 0 and res["unsized"] == 0


# ------------------------------------------------------------------------------------------------ the job, the endpoint, the switch (Postgres)
FAKE_ROWS = [{"d": f"2026-12-0{i}", "n": 1200 + i, "a20": 570 + i, "a50": 530, "a200": 500, "n200": 1190, "rose": 600, "fell": 590, "hi52": 50, "lo52": 10} for i in range(1, 8)]


def fake_compute(rows=FAKE_ROWS, as_of="2026-10-29"):
    calls = []

    def fn(nse, names, as_of_, mcaps):
        calls.append((names, as_of_))
        r = [dict(x) for x in rows]
        r[-1]["d"] = as_of_
        return {"as_of": as_of_, "rows": r, "traded": r[-1]["n"], "month_ago": "2026-09-29", "unsized": 0, "stocks": 1210,
                "sizes": [{"band": b, "n": 300, "a20": 150, "a50": 140, "a200": 130, "n200": 300, "rose": 150, "fell": 140, "hi52": 10, "lo52": 2,
                           "a50_month_ago_pct": 40.0, "a50_3m_pct": [45.0] * 60} for b in ("large", "mid", "small", "micro")]}
    fn.calls = calls
    return fn


@pytest.fixture
def out(tmp_path, monkeypatch):
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    root = tmp_path / "out"
    b = sd.building_dir(root, "20261029-1934")
    fakes.make_release(b)
    sd.publish(b, root, "20261029-1934")
    yield root
    sd.clear_cache()


async def _clean(app, on=True):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM market_breadth_days")
        await conn.execute("DELETE FROM market_breadth_runs")
        await conn.execute("UPDATE feature_flags SET enabled = $1 WHERE name = 'p2_breadth'", on)
    br._flag["at"] = 0.0


@pytest.mark.integration
async def test_the_migration_seeds_the_switch_on(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p2_breadth'") is True


@pytest.mark.integration
async def test_the_job_stores_new_sessions_only_and_a_rerun_gives_the_same_row(app, out):  # noqa: F811
    await _clean(app)
    store = app.state.store
    assert await br.has_work(store) is True
    fn = fake_compute()
    res = await bj.refresh(store, compute_fn=fn)
    assert res["status"] == "ok" and res["written"] == 7 and res["asOf"] == "2026-10-29" and fn.calls[0][0] == [r["name"] for r in sd.read_json(out / "current" / "sectors" / "_board.json")["rows"]]
    assert await br.has_work(store) is False
    assert (await bj.refresh(store, compute_fn=fn))["status"] == "unchanged" and len(fn.calls) == 1        # the same board: nothing is counted again
    changed = [dict(r, a20=1) for r in FAKE_ROWS]
    res2 = await bj.refresh(store, rebuild=False, compute_fn=fake_compute(changed))
    assert res2["status"] == "unchanged"
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM market_breadth_runs")
    res3 = await bj.refresh(store, compute_fn=fake_compute(changed))
    assert res3["status"] == "ok" and res3["written"] == 0                     # every session was stored: none is recounted
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT a20 FROM market_breadth_days WHERE d = '2026-12-01'") == 571
    res4 = await bj.refresh(store, rebuild=True, compute_fn=fake_compute(changed))
    assert res4["status"] == "ok" and res4["written"] == 7
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT a20 FROM market_breadth_days WHERE d = '2026-12-01'") == 1


@pytest.mark.integration
async def test_the_job_says_why_when_it_cannot_count(app, tmp_path, monkeypatch, out):  # noqa: F811
    await _clean(app)

    def behind(*a):
        raise bj.Behind("the price files end on 2026-10-28 but the sector board is for 2026-10-29")
    res = await bj.refresh(app.state.store, compute_fn=behind)
    assert res["status"] == "behind" and "2026-10-28" in res["reason"] and bj.exit_code(res) == 1
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "none"))
    sd.clear_cache()
    res = await bj.refresh(app.state.store, compute_fn=behind)
    assert res["status"] == "waiting" and bj.exit_code(res) == 0


@pytest.fixture
async def gold(app):  # noqa: F811
    c = await signed_in(app, "gold-breadth@example.com", plan="gold")
    yield c
    await c.aclose()


@pytest.mark.integration
async def test_the_endpoint_gives_the_one_counted_number_and_a_year_of_counts(app, out, gold):  # noqa: F811
    await _clean(app)
    r = await gold.get("/api/sectors/breadth")
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["status"] == "not_loaded" and "not counted yet" in r.json()["reason"]
    await bj.refresh(app.state.store, compute_fn=fake_compute())
    r = await gold.get("/api/sectors/breadth")
    b = r.json()
    board = sd.read_json(out / "current" / "sectors" / "_board.json")
    assert r.status_code == 200 and b["counted"] == board["universe"]["counted_in_groups_with_reading"] and b["board_date"] == board["date"]
    assert b["as_of"] == "2026-10-29" and b["traded"] == FAKE_ROWS[-1]["n"] and b["month_ago"] == "2026-09-29" and b["shown_to"] == "everyone"
    assert [d["d"] for d in b["days"]] == [r["d"] for r in FAKE_ROWS[:-1]] or b["days"][-1]["d"] == "2026-10-29"
    assert set(b["days"][0]) == {"d", "n", "a20", "a50", "a200", "n200", "rose", "fell", "hi52", "lo52"}
    assert [z["band"] for z in b["sizes"]] == ["large", "mid", "small", "micro"] and len(b["sizes"][0]["a50_3m_pct"]) == 60
    assert "private" in r.headers["cache-control"] and r.headers.get("etag")
    assert (await gold.get("/api/sectors/breadth", headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    # the existing routes are unchanged: /api/sectors/{slug} is still the industry page
    assert (await gold.get("/api/sectors/ferrous-metals")).status_code == 200


@pytest.mark.integration
async def test_it_follows_sector_pulses_gate(app, out, anon):  # noqa: F811
    await _clean(app)
    await bj.refresh(app.state.store, compute_fn=fake_compute())
    free = await signed_in(app, "free-breadth@example.com", plan="free")
    for c in (anon, free):
        r = await c.get("/api/sectors/breadth")
        assert r.status_code == 403 and r.json()["plan"] == "gold" and "a20" not in r.text
    await free.aclose()


@pytest.mark.integration
async def test_with_the_switch_off_only_administrators_get_it(app, out, gold):  # noqa: F811
    await _clean(app, on=False)
    await bj.refresh(app.state.store, compute_fn=fake_compute())
    r = await gold.get("/api/sectors/breadth")
    assert r.status_code == 200 and r.json() == {"available": False, "status": "hidden"} and r.headers["cache-control"] == "private, no-store"
    admin = await admin_client(app, "root-breadth@example.com")
    r = await admin.get("/api/sectors/breadth")
    assert r.status_code == 200 and r.json()["shown_to"] == "admin"
    await admin.aclose()
    await _clean(app, on=True)


# ------------------------------------------------------------------------------------------------ the job in the supervisor
def test_the_breadth_job_is_registered_after_the_sector_job_without_changing_any_other_job():
    jobs = {j.name: j for j in build_jobs({"SECTORS_JOB": "on"})}
    j = jobs["breadth"]
    assert j.args == ("refresh-breadth",) and j.cls == "bulk" and j.prerequisites == ("sectors",) and j.probe == "breadth" and j.max_runtime_min == 30
    assert limit_policy(j).startswith("fixed: ") and "breadth" in LIMIT_POLICY
    s = jobs["sectors"]          # the sector job exactly as before
    assert (s.priority, s.max_runtime_min, s.weight_mb, s.stall_min, s.prerequisites, s.max_attempts) == (13, 90, 450, 45, ("technicals",), 5)


def test_the_probe_is_wired():
    from finlit.jobs import probes
    assert "breadth" in probes.build(object())


def test_the_payload_reads_the_counted_number_from_the_live_industries_board(out):
    n, d = br.counted_now()
    board = json.loads((out / "current" / "sectors" / "_board.json").read_text())
    assert n == board["universe"]["counted_in_groups_with_reading"] and d == board["date"]


@pytest.mark.integration
async def test_a_real_count_is_stored_not_only_the_plain_test_rows(app, out, nse_engine):  # noqa: F811
    # 11 Dec 2026: breadth failed three runs with no run record; every job test saved hand-written rows, none a real count from the engine
    root, _, board = nse_engine
    await _clean(app)
    real = bj.compute(root, [r["name"] for r in board["rows"]], board["date"], {})
    res = await bj.refresh(app.state.store, compute_fn=lambda *a: real)
    assert res["status"] == "ok" and res["written"] == len(real["rows"])
    json.dumps(res)                                        # the run record is written as JSON
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM market_breadth_days") == len(real["rows"])


@pytest.mark.integration
async def test_a_failure_while_storing_is_returned_as_an_error_so_the_run_is_recorded(app, out, monkeypatch):  # noqa: F811
    await _clean(app)

    async def broken(*a, **k):
        raise RuntimeError("the database went away")
    monkeypatch.setattr(bj, "save", broken)
    res = await bj.refresh(app.state.store, compute_fn=fake_compute())
    assert res["status"] == "error" and "the database went away" in res["reason"] and bj.exit_code(res) == 1


@pytest.mark.integration
async def test_a_failure_reading_the_stored_session_is_returned_as_an_error(app, out, monkeypatch):  # noqa: F811
    async def broken(*a, **k):
        raise TimeoutError()
    monkeypatch.setattr(bj, "stored_as_of", broken)
    res = await bj.refresh(app.state.store, compute_fn=fake_compute())
    assert res["status"] == "error" and "TimeoutError" in res["reason"] and bj.exit_code(res) == 1


@pytest.mark.integration
async def test_a_real_run_records_each_stage_and_the_result_is_written_last(app, out, nse_engine, monkeypatch):  # noqa: F811
    # 11 Dec 2026: a run reached its 30-minute limit and nothing said where; each stage is now the run record until the result replaces it
    root, _, board = nse_engine
    await _clean(app)
    seen = []
    from finlit import mf
    real_record = mf.record_run

    async def spy(store, cmd, info):
        seen.append(info.get("stage") or info.get("status"))
        await real_record(store, cmd, info)
    monkeypatch.setattr(mf, "record_run", spy)
    monkeypatch.setattr(bj.sd, "nse_dir", lambda env=None: root)
    monkeypatch.setattr(bj, "board_groups", lambda rel: (board["date"], [r["name"] for r in board["rows"]]))
    res = await bj.refresh(app.state.store)
    assert res["status"] == "ok", res
    assert seen == ["reading market values", "opening the sector engine on the price files", "counting the stocks", "sorting the stocks by company size"]
    await real_record(app.state.store, "refresh-breadth", res)               # the worker's final record, after refresh returns
    async with app.state.store.pool.acquire() as conn:
        assert (await mf._meta(conn, "run:refresh-breadth"))["status"] == "ok"


@pytest.mark.integration
async def test_the_market_values_query_is_bounded_and_falls_back(app, monkeypatch):  # noqa: F811
    assert bj.MCAP_TIMEOUT_S <= 300
    monkeypatch.setattr(bj, "MCAP_SQL", "SELECT pg_sleep(2), 'X'::text AS sym, 1.0::float8 AS mcap")
    monkeypatch.setattr(bj, "MCAP_TIMEOUT_S", 0.2)
    assert await bj.market_caps(app.state.store) == {}
