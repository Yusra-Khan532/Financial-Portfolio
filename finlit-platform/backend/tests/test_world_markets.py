"""Global Desk Part 1 (docs/WORLD.md): the world data store (world/markets.py, table world_quotes_daily, migration 183), the shared official
fetchers (world/series.py, moved from lab/global_cues.py), the register's display class (world_sources.display), the world-markets job and its
freshness datasets, and the public tracker (/api/global-markets): every row with its source, delay and as-of date, or a dash and the reason."""
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from finlit import global_markets as gm
from finlit import wording
from finlit.jobs import freshness
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.lab import global_cues as G
from finlit.world import markets as wm
from finlit.world import register, series
from finlit.world.adapters import us_rates
from finlit.world.register_data import SOURCES
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

SEED = {s["id"]: s for s in SOURCES}
NOW = datetime(2026, 12, 7, 2, 0, tzinfo=timezone.utc)


# ------------------------------------------------------------------------------------------------ the fetchers moved, nothing else changed
def test_the_lab_and_the_adapters_read_the_one_set_of_fetchers():
    for name in ("refresh", "collect", "parse_frb", "parse_treasury", "parse_eia", "parse_nyfed", "parse_csv", "frb_url", "_source_of"):
        assert getattr(G, name) is getattr(series, name), name
    assert G.FRED is series.FRED and G.SERIES is series.SERIES and G.SOURCES_META == series.SOURCES_META == "glob.sources"
    assert us_rates.parse_frb is series.parse_frb and us_rates.parse_treasury is series.parse_treasury
    assert set(series.SERIES.values()) == {"glob." + v[0].lower() for v in series.FRED.values()}       # the macro_points glob.* keys stay
    assert all(series.REGISTER[via] in SEED for via in series.PUBLISHER)                             # every publisher is a register row
    assert series._source_of("us10y", "frb_h15", 2026)["sourceId"] == "fed-h15" and series._source_of("brent", "fred", 2026)["sourceId"] == "fred-csv"


# ------------------------------------------------------------------------------------------------ the register says where figures may appear
def test_the_register_says_where_each_source_may_appear():
    assert register.validate(SOURCES) == []
    assert {register.display_of(SEED[s]) for s in ("yahoo-chart", "twelvedata-free", "eodhd-free", "alphavantage-free")} == {"lab"}
    for s in ("fed-h15", "fed-h10", "treasury-yield-curve", "nyfed-effr", "eia-spot-hist", "fbil-ref-rate", "fred-csv", "tv-ticker-tape"):
        assert register.display_of(SEED[s]) == "public", s
    assert register.display_of(SEED["coinbase-ticker"]) == "internal"           # a market source shows nothing until its entry says so
    assert SEED["twelvedata-free"]["status"] == SEED["eodhd-free"]["status"] == "planned"   # the public card no longer reads them
    bad = [{**SEED["fed-h15"], "display": "everywhere"}]
    assert register.validate(bad) == ["fed-h15: display 'everywhere'"]
    from finlit.world import api as world_api                                   # the public /world/sources list says where each one is shown
    assert world_api.SHOWN_LABEL[register.display_of(SEED["fed-h15"])] == "On FinLit's public pages"
    assert world_api.SHOWN_LABEL[register.display_of(SEED["yahoo-chart"])] == "Trading Lab only"
    assert set(world_api.SHOWN_LABEL) == set(register.DISPLAYS)


def test_every_public_row_maps_to_a_register_row_that_allows_display():
    """Every source a tracker row may be drawn from is a register row; a row is drawn only from one whose display is public, never from a Lab
    source, even when the store holds closes from it."""
    reg = wm.seed_register()
    for s in gm.SERIES:
        assert s["chain"] and all(c in SEED for c in s["chain"]), s["key"]
        assert s.get("why") or any(reg[c]["display"] == "public" for c in s["chain"]), s["key"]
    # every source of every chain has closes stored: only public ones may show
    pts = [(date(2026, 12, 3), 1.0), (date(2026, 12, 4), 1.1)]
    out = gm.build({s["key"]: wm.pick(s["chain"], {c: pts for c in s["chain"]}, reg, s.get("why")) for s in gm.SERIES}, NOW)
    shown = [r for r in out["rows"] if r["last"] is not None]
    assert {r["key"] for r in shown} == {"brent", "wti", "usdinr", "dxy", "eurusd", "us10y", "us2y"}
    for r in shown:
        src = SEED[r["sourceId"]]
        assert register.display_of(src) == "public" and src["status"] == "active" and r["class"] == "public", r["key"]
        assert r["source"] and r["delay"] in ("End of day", "End of day, published weekly", "Daily reference rate, 13:30 IST") and r["as_of"] == "2026-12-04"
    for r in out["rows"]:
        if r["last"] is None:
            assert r["source"] is None and r["why"] in (gm.NO_INDEX, gm.NO_GOLD) and r["d1"] is None and r["line"] == []
    # the register's widget fallback keys are tracker rows with a public source
    strip = SEED["tv-ticker-tape"]["widget"]["fallback"]
    assert set(strip) <= {r["key"] for r in shown}


@pytest.mark.parametrize("keys", [{}, {"TWELVEDATA_API_KEY": "x", "EODHD_API_KEY": "y"}], ids=["no keys", "keys set"])
def test_the_no_key_dash(keys):
    """Index levels and gold read free-key feeds before Part 1. Whether or not those keys are set on the server, the rows show a dash and the
    reason; and a public source that needs a key the server does not have says so."""
    reg = wm.seed_register()
    for key in ("sp500", "ftse", "nikkei", "gold"):
        s = next(x for x in gm.SERIES if x["key"] == key)
        got = wm.pick(s["chain"], {}, reg, s.get("why"), env=keys)
        assert got["points"] == [] and got["source"] is None and got["why"] == s["why"]
    keyed = {"kx": {"id": "kx", "name": "Example data service", "status": "active", "enabled": True, "display": "public", "key_env": "EXAMPLE_KEY",
                    "delay": "eod"}}
    assert wm.pick(("kx",), {}, keyed, env={})["why"] == "Not connected yet: Example data service needs a key on the server, which is not set."
    assert wm.pick(("kx",), {}, keyed, env={"EXAMPLE_KEY": "set"})["why"] == wm.NO_DATA
    got = wm.pick(("kx",), {"kx": [(date(2026, 12, 4), 2.0)]}, keyed, env={})
    assert got["points"] == [(date(2026, 12, 4), 2.0)] and got["why"] is None   # what is stored still shows after a key is removed


def test_pick_follows_the_chain_the_console_switch_and_the_newest_day():
    reg = wm.seed_register()
    h15 = [(date(2026, 12, 2), 4.10), (date(2026, 12, 3), 4.12)]
    tsy = [(date(2026, 12, 3), 4.99), (date(2026, 12, 4), 4.15)]               # the Treasury has a newer day
    got = wm.pick(gm.RATES, {"fed-h15": h15, "treasury-yield-curve": tsy}, reg)
    assert got["points"] == [(date(2026, 12, 2), 4.10), (date(2026, 12, 3), 4.12), (date(2026, 12, 4), 4.15)]   # H.15 wins a day both have
    assert got["sourceId"] == "treasury-yield-curve" and got["source"] == "US Treasury"
    reg["fed-h15"] = {**reg["fed-h15"], "enabled": False}                    # switched off in Console > World sources
    assert wm.pick(gm.RATES, {"fed-h15": h15}, reg)["why"] == "FinLit has paused Federal Reserve H.15 data download for now."
    fred = wm.pick(gm.CRUDE, {"fred-csv": h15}, reg, fred_of="U.S. EIA")
    assert fred["source"] == "FRED (copy of U.S. EIA)" and fred["delay"] == "End of day"
    assert wm.pick(("fed-h10",), {"fed-h10": h15}, reg)["delay"] == "End of day, published weekly"
    assert wm.pick(("fbil-ref-rate",), {"fbil-ref-rate": h15}, reg)["delay"] == "Daily reference rate, 13:30 IST"


def test_the_words_describe_and_never_advise():
    text = [gm.NO_INDEX, gm.NO_GOLD, gm.DISCLAIMER, wm.NO_DATA, wm.no_key("X"), wm.paused("X"), *wm.DELAY.values(), *wm.DELAY_OF.values(),
            *wm.SHORT.values(), *(s["label"] for s in gm.SERIES), series.__doc__, wm.__doc__, gm.__doc__]
    for t in text:
        assert not wording.problems(t), (t, wording.problems(t))
    page = " ".join([gm.NO_INDEX, gm.NO_GOLD, gm.DISCLAIMER, wm.NO_DATA, wm.no_key("X"), wm.paused("X")]).lower()
    assert not any(w in page for w in ("licen", "permission", "allowed to"))


# ------------------------------------------------------------------------------------------------ the job and its datasets
def test_the_world_markets_job_is_declared():
    job = next(j for j in build_jobs({}) if j.name == "world-markets")
    assert job.args == ("refresh-world-markets", "--max-minutes", "2") and job.cls == "light" and job.max_runtime_min == 5 and job.weight_mb == 60
    assert job.sla.kind == "hours" and job.sla.hours == 30 and {w.window for w in job.windows} == {"MORNING", "AFTER_CLOSE"}
    assert job.owns == ("world_rates", "world_crude") and LIMIT_POLICY["world-markets"].startswith("deadline")
    assert next(j for j in build_jobs({}) if j.name == "global-cues").args == ("refresh-global-cues", "--max-minutes", "2")   # the Lab's job unchanged


def test_freshness_judges_the_store():
    fresh, crude = freshness.judge_world(date(2026, 12, 4), date(2026, 11, 28), datetime(2026, 12, 8, 23, 0, tzinfo=timezone.utc))
    assert fresh.key == "world_rates" and fresh.status == "fresh" and fresh.jobs == ["world-markets"]       # Friday's close on Tuesday night
    assert crude.key == "world_crude" and crude.status == "fresh"
    late = freshness.judge_world(date(2026, 11, 27), None, datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc))
    assert late[0].status == "stale" and late[1].status == "unknown"
    rep = freshness.evaluate_facts({"world_rates_newest": date(2026, 12, 4)}, datetime(2026, 12, 7, 2, 0, tzinfo=timezone.utc), disk=10.0)
    assert {"world_rates", "world_crude"} <= {d["key"] for d in rep["datasets"]}


# ------------------------------------------------------------------------------------------------ the store, filled and read
def _fail_transport(calls):
    async def h(req: httpx.Request):
        calls.append(req.url.host)
        return httpx.Response(503)
    return httpx.MockTransport(h)


async def _seed_macro(conn, fetched: datetime, keys=None):
    days = [date(2026, 12, 2), date(2026, 12, 3), date(2026, 12, 4)]
    for key in keys or series.FRED:
        await conn.executemany("INSERT INTO macro_points (series, d, v) VALUES ($1, $2, $3) ON CONFLICT (series, d) DO UPDATE SET v = EXCLUDED.v",
                               [(series.SERIES[key], d, 4.0 + i / 100) for i, d in enumerate(days)])
    await conn.executemany("INSERT INTO macro_points (series, d, v) VALUES ('usdinr_d', $1, $2) ON CONFLICT (series, d) DO UPDATE SET v = EXCLUDED.v",
                           [(d, 90.0 + i / 10) for i, d in enumerate(days)])
    meta = {k: {"via": "frb_h15" if k in ("us10y", "us2y") else "eia" if k in ("brent", "wti") else "nyfed" if k == "fedfunds" else "frb_h10",
                "fetchedAt": fetched.isoformat()} for k in series.FRED}
    meta["us2y"] = {"via": "fred", "fetchedAt": fetched.isoformat()}  # FRED gave it (its publishers did not answer)
    await conn.execute("INSERT INTO macro_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body",
                       series.SOURCES_META, json.dumps(meta))


async def _clean(conn):
    await conn.execute("DELETE FROM world_quotes_daily")
    await conn.execute("DELETE FROM macro_points WHERE series LIKE 'glob.%' OR series = 'usdinr_d'")
    await conn.execute("DELETE FROM macro_meta WHERE key = $1", series.SOURCES_META)


@pytest.mark.integration
async def test_the_job_fills_the_store_without_asking_again_what_global_cues_just_fetched(app, anon):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    now = datetime.now(timezone.utc)
    async with st.pool.acquire() as conn:
        await _clean(conn)
        await _seed_macro(conn, now - timedelta(hours=1))
    calls: list = []
    async with httpx.AsyncClient(transport=_fail_transport(calls)) as c:
        out = await wm.refresh(st, client=c, now=now)
    assert calls == [] and out["asked"] == [] and out["status"] == "ok" and set(out["stored"]) == set(wm.SYMBOLS)
    assert out["latest"]["usdinr"] == "2026-12-04"
    async with st.pool.acquire() as conn:
        rows = {(r["symbol"], r["date"]): r for r in await conn.fetch("SELECT * FROM world_quotes_daily")}
    r = rows[("us10y", date(2026, 12, 4))]
    assert r["source"] == "fed-h15" and r["class"] == "public" and r["close"] == 4.02 and r["prev"] == 4.01
    assert rows[("us2y", date(2026, 12, 4))]["source"] == "fred-csv" and rows[("usdinr", date(2026, 12, 4))]["source"] == "fbil-ref-rate"
    assert rows[("brent", date(2026, 12, 2))]["prev"] is None
    # a second run writes nothing new (an unchanged row is not rewritten) and still says ok
    assert (await wm.refresh(st, client=None, now=now))["status"] == "ok"
    # the public answer, rebuilt from the store at once
    b = (await anon.get("/api/global-markets")).json()
    rows = {x["key"]: x for x in b["rows"]}
    assert rows["usdinr"]["last"] == 90.2 and rows["usdinr"]["source"] == "FBIL" and rows["usdinr"]["delay"] == "Daily reference rate, 13:30 IST"
    assert rows["us2y"]["source"] == "FRED (copy of Federal Reserve (H.15))" and rows["dxy"]["delay"] == "End of day, published weekly"
    assert all(x["as_of"] == "2026-12-04" for x in b["rows"] if x["last"] is not None)
    assert all(x["last"] is None and x["why"] for x in b["rows"] if x["key"] in ("sp500", "dax", "hangseng", "gold"))
    async with st.pool.acquire() as conn:
        await _clean(conn)
    gm.forget()


@pytest.mark.integration
async def test_the_job_asks_only_for_series_not_fetched_lately_and_a_silent_publisher_leaves_it_partial(app):  # noqa: F811
    st = app.state.store
    now = datetime.now(timezone.utc)
    async with st.pool.acquire() as conn:
        await _clean(conn)
        await _seed_macro(conn, now - timedelta(hours=1))
        meta = json.loads(await conn.fetchval("SELECT body FROM macro_meta WHERE key = $1", series.SOURCES_META))
        meta["brent"]["fetchedAt"] = (now - timedelta(hours=8)).isoformat()   # global-cues fetched it this morning, 8 hours ago
        del meta["us2y"]["fetchedAt"]                                          # stored before Part 1: no fetch time
        await conn.execute("UPDATE macro_meta SET body = $2::jsonb WHERE key = $1", series.SOURCES_META, json.dumps(meta))
    calls: list = []
    async with httpx.AsyncClient(transport=_fail_transport(calls)) as c:
        out = await wm.refresh(st, client=c, now=now, max_minutes=0.2, request_s=1.0)
    assert out["asked"] == ["brent", "us2y"] or set(out["asked"]) == {"brent", "us2y"}     # us2y has no fetch time (stored before Part 1)
    assert set(calls) <= {"www.eia.gov", "www.federalreserve.gov", "home.treasury.gov", "fred.stlouisfed.org"} and "www.eia.gov" in calls
    assert out["status"] == "partial" and set(out["failed"]) == {"brent", "us2y"} and "brent" in out["stored"]   # what is held keeps serving
    async with st.pool.acquire() as conn:
        await _clean(conn)
    gm.forget()
