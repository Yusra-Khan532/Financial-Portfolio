"""Task #654 (docs/WORLD.md D133-D137): api.nasdaq.com gives the AWS server no answer, so the world_calendar lane read "Nasdaq economic calendar
has not given a good read yet (no answer within 15 s)" (seen live on 11 Dec 2026). Proven here:
  * the relay: a Nasdaq day with no answer is asked again through FinLit's Cloudflare relay, with FinLit's own User-Agent; a relay that could not
    reach Nasdaq (X-Relay-Error, or an answer the relay did not write) never stands in for Nasdaq; the worker allows only Nasdaq's calendar path;
  * the stand-in: the ForexFactory weekly calendar (recorded answer of 11 Dec 2026) is read into rows with their own source, never Nasdaq's;
  * the merge: a stand-in row gives its forecast or prior to the same Nasdaq release only where Nasdaq gave none, naming its source, and no
    release is listed twice; a day Nasdaq did not read keeps the stand-in's rows until Nasdaq answers;
  * the lane: fresh when either calendar gave a full read, and its detail names which one."""
import json
import shutil
import subprocess  # nosec B404 - runs node on the repository's own worker in a test
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit.jobs import freshness as F
from finlit.world import calendar as C
from finlit.world import calendar_api as CA
from finlit.world import register
from finlit.world.adapters.http import Http
from finlit.world.register_data import SOURCES
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures" / "world" / "calendar"
WORKER = Path(__file__).resolve().parents[2] / "deploy" / "amfi-relay" / "worker.js"
UTC = timezone.utc
H = timedelta(hours=1)
RELAY = ("https://finlit-relay.example.workers.dev", "test-key")
NAMES = CA.names()


def _ff():
    return json.loads((FIX / "ff_thisweek_20261211.json").read_text())


def _nas(day, rows):
    return C.parse_nasdaq(day, {"data": {"rows": rows}})


def _row(t, country, name, actual="", consensus="", previous=""):
    return {"gmt": t, "country": country, "eventName": name, "actual": actual, "consensus": consensus, "previous": previous}


# ------------------------------------------------------------------------------------------------ the stand-in's parser
def test_the_stand_in_is_read_with_its_own_source_never_as_nasdaq():
    rows = C.parse_ff(_ff())
    assert len(rows) == 102                                            # 103 in the file; the Italian bank holiday is not a release
    assert all(r["source_id"] == C.FF_ID and r["source_url"] == C.FF_PAGE for r in rows)
    assert not any(r["source_id"] == C.NASDAQ_ID or "nasdaq" in (r["source_url"] or "") for r in rows)
    assert all(r["actual"] is None for r in rows)                      # the file never gives a released figure
    assert len({r["key"] for r in rows}) == len(rows) and all(r["key"].startswith("ff:") for r in rows)
    by = {(r["country"], r["title"]): r for r in rows}
    cpi = by[("US", "CPI m/m")]                                        # 08:30 New York on 10 Dec = 13:30 UTC = 19:00 IST
    assert cpi["scheduled_at"] == datetime(2026, 12, 10, 13, 30, tzinfo=UTC) and C.ist_text(cpi["scheduled_at"]) == "Thu 10 Dec, 19:00 IST"
    assert (cpi["code"], cpi["consensus"], cpi["prior"]) == ("us-cpi", "-0.1%", "0.4%") and cpi["key"] == "ff:2026-12-10:08:30:US:cpi-m-m:1"
    assert by[("US", "Federal Funds Rate")]["code"] == "us-fomc" and by[("US", "Unemployment Claims")]["code"] == "us-claims"
    assert by[("DE", "German Factory Orders m/m")]["country_name"] == "Germany"      # a euro member named in the title
    assert by[("FR", "French Final CPI m/m")]["country"] == "FR" and by[("EA", "Revised GDP q/q")]["code"] == "ea-gdp"
    assert by[("US", "10-y Bond Auction")]["prior"] == "5.02"          # "5.02|2.5": the yield, not the bid-to-cover
    assert by[("US", "ADP Weekly Employment Change")]["code"] == "us-adp"
    assert not any(r["title"] == "Italian Bank Holiday" for r in rows)
    with pytest.raises(C.NoAnswer):
        C.parse_ff({"error": "rate limited"})


def test_the_stand_ins_cells_say_where_they_come_from():
    now = datetime(2026, 12, 10, 20, 0, tzinfo=UTC)
    ev = {**next(r for r in C.parse_ff(_ff()) if r["title"] == "CPI m/m"), "values_source": C.FF_ID, "consensus_source": C.FF_ID, "status": "scheduled"}
    fc, why = C.forecast_cell(ev, {}, NAMES)
    assert why is None and (fc["value"], fc["label"], fc["source"]) == ("-0.1%", "Forecast", "ForexFactory")
    blank = C.blank_reason(ev, now, NAMES)["actual"]
    assert "ForexFactory" in blank and "gives no released figures" in blank and "Nasdaq" in blank
    assert C.blank_reason(ev, ev["scheduled_at"] - H, NAMES)["actual"] == "Not released yet"
    # a Nasdaq row whose consensus was filled by the stand-in names the stand-in in the forecast cell
    nas = {**_nas(date(2026, 12, 10), [_row("08:30", "United States", "CPI (MoM)", previous="0.4%")])[0], "consensus": "-0.1%",
           "values_source": C.NASDAQ_ID, "consensus_source": C.FF_ID}
    assert C.forecast_cell(nas, {}, NAMES)[0]["source"] == "ForexFactory"
    nas["consensus_source"] = None
    assert C.forecast_cell(nas, {}, NAMES)[0]["source"] == "Nasdaq" and C.forecast_cell(nas, {}, NAMES)[0]["label"] == "Consensus"


def test_the_register_row_and_the_sources_page():
    assert register.validate(SOURCES) == []
    ff = next(s for s in SOURCES if s["id"] == C.FF_ID)
    assert ff["status"] == "active" and ff["endpoint"] == C.FF_URL and ff["relay"] is False and ff["group"] == "consensus"
    assert NAMES[C.FF_ID] == "ForexFactory" and NAMES[C.NASDAQ_ID] == "Nasdaq"


# ------------------------------------------------------------------------------------------------ pairing one release across the two calendars
def test_pairing_by_country_time_and_name():
    d = date(2026, 12, 10)
    nas = _nas(d, [_row("08:30", "United States", "Core CPI (MoM)"), _row("08:30", "United States", "CPI (MoM)"),
                   _row("08:30", "United States", "Initial Jobless Claims"), _row("08:30", "United States", "Continuing Jobless Claims"),
                   _row("10:30", "United States", "Natural Gas Storage")])
    ff = [r for r in C.parse_ff(_ff()) if r["key"].startswith("ff:2026-12-10:")]
    got = {f["title"]: n["title"] for f, n in C.pair_releases(nas, ff)}
    assert got == {"Core CPI m/m": "Core CPI (MoM)", "CPI m/m": "CPI (MoM)", "Unemployment Claims": "Initial Jobless Claims",
                   "Natural Gas Storage": "Natural Gas Storage"}
    assert C.release_name("Core CPI (MoM) (1 of 2)") == C.release_name("Core CPI m/m") == "core cpi mom"
    # two Nasdaq rows that Nasdaq does not tell apart ("(1 of 2)", "(2 of 2)") are never guessed at by code
    twin = _nas(d, [_row("08:30", "United States", "Retail Sales"), _row("08:30", "United States", "Retail Sales")])
    one = [{**ff[0], "title": "Retail Sales m/m", "code": "us-retail", "country": "US", "scheduled_at": twin[0]["scheduled_at"], "key": "ff:x:1"}]
    assert C.pair_releases(twin, one) == []
    # a different time or country never pairs
    assert C.pair_releases(_nas(d, [_row("08:31", "United States", "CPI (MoM)")]), [f for f in ff if f["title"] == "CPI m/m"]) == []


# ------------------------------------------------------------------------------------------------ the store: merge without duplicates
async def _reset(st):
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM econ_events")
        await conn.execute("DELETE FROM macro_meta WHERE key = $1", C.META)
    await C.forget(st)


@pytest.mark.integration
async def test_the_stand_in_merges_into_nasdaq_without_duplicates(store):  # noqa: F811
    await _reset(store)
    now = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    ff = C.parse_ff(_ff())
    d10 = date(2026, 12, 10)
    nas = _nas(d10, [_row("08:30", "United States", "Core CPI (MoM)", actual="0.3%", previous="0.3%"),
                     _row("08:30", "United States", "CPI (MoM)", actual="0.0%", consensus="-0.1%"),
                     _row("08:30", "United States", "Initial Jobless Claims", actual="188K")])
    async with store.pool.acquire() as conn:
        # the stand-in alone first (Nasdaq gave no answer): its rows are the calendar, with their own source
        await C.write(conn, ff, now)
        n_ff = await conn.fetchval("SELECT count(*) FROM econ_events WHERE source_id = $1", C.FF_ID)
        assert n_ff >= 90 and await conn.fetchval("SELECT count(*) FROM econ_events WHERE source_id = $1", C.NASDAQ_ID) == 0
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE key LIKE 'ff:%' AND values_source = $1", C.NASDAQ_ID) == 0
        # the stand-in's FOMC rate folds into the Fed's official meeting (fill-only), never a second FOMC row
        fomc = [r for r in C.parse_fomc((FIX / "fomc.html").read_text()) if r["key"] == "us-fomc:2026-12-09"]
        await C.write(conn, fomc, now)
        await C.write(conn, ff, now)
        got = await conn.fetch("SELECT * FROM econ_events WHERE code = 'us-fomc'")
        assert len(got) == 1 and got[0]["key"] == "us-fomc:2026-12-09" and (got[0]["consensus"], got[0]["prior"]) == ("4.25%", "4.00%")
        assert got[0]["consensus_source"] == C.FF_ID and got[0]["prior_source"] == C.FF_ID and got[0]["source_id"] == "fomc-calendar"
        day10 = await conn.fetchval("SELECT count(*) FROM econ_events WHERE key LIKE 'ff:2026-12-10:%'")
        assert day10 > 3
        # Nasdaq then answers for 10 Dec: the day's list is Nasdaq's; a stand-in figure fills only a blank cell, naming its source
        await C.write(conn, nas, now + H, [d10])
        rows = {r["title"]: r for r in await conn.fetch("SELECT * FROM econ_events WHERE scheduled_at >= $1 AND scheduled_at < $2",
                                                         datetime(2026, 12, 10, 5, tzinfo=UTC), datetime(2026, 12, 11, 5, tzinfo=UTC))}
        assert set(rows) == {"Core CPI (MoM)", "CPI (MoM)", "Initial Jobless Claims"}, set(rows)       # nothing listed twice
        core, cpi, claims = rows["Core CPI (MoM)"], rows["CPI (MoM)"], rows["Initial Jobless Claims"]
        assert (core["actual"], core["consensus"], core["prior"]) == ("0.3%", "0.2%", "0.3%")
        assert (core["consensus_source"], core["prior_source"], core["values_source"]) == (C.FF_ID, C.NASDAQ_ID, C.NASDAQ_ID)
        assert (cpi["consensus"], cpi["consensus_source"], cpi["prior"], cpi["prior_source"]) == ("-0.1%", C.NASDAQ_ID, "0.4%", C.FF_ID)
        assert (claims["actual"], claims["consensus"], claims["prior"]) == ("188K", "192K", "181K") and claims["source_id"] == C.NASDAQ_ID
        # the stand-in read again: still one row a release, and Nasdaq's own figures are never replaced
        await C.write(conn, ff, now + 2 * H)
        again = await conn.fetch("SELECT title, consensus, consensus_source FROM econ_events WHERE key LIKE 'ff:2026-12-10:%' OR key LIKE 'nasdaq:2026-12-10:%'")
        assert len(again) == 3 and {r["title"]: r["consensus"] for r in again}["CPI (MoM)"] == "-0.1%"
        # Nasdaq later gives a consensus of its own: it takes the cell and its source
        await C.write(conn, _nas(d10, [_row("08:30", "United States", "Core CPI (MoM)", actual="0.3%", consensus="0.25%", previous="0.3%"),
                                       _row("08:30", "United States", "CPI (MoM)", actual="0.0%", consensus="-0.1%"),
                                       _row("08:30", "United States", "Initial Jobless Claims", actual="188K")]), now + 3 * H, [d10])
        core = await conn.fetchrow("SELECT * FROM econ_events WHERE title = 'Core CPI (MoM)'")
        assert (core["consensus"], core["consensus_source"]) == ("0.25%", C.NASDAQ_ID)
        # the page: the stand-in's cell is labelled with its own source
        cpi = dict(await conn.fetchrow("SELECT * FROM econ_events WHERE title = 'CPI (MoM)'"))
        v = CA.view(cpi, now, {}, NAMES)
        assert v["priorSource"] == "ForexFactory" and v["valuesSource"] == "Nasdaq" and v["source"]["name"] == "Nasdaq"
        claims = dict(await conn.fetchrow("SELECT * FROM econ_events WHERE title = 'Initial Jobless Claims'"))
        assert CA.view(claims, now, {}, NAMES)["forecast"]["source"] == "ForexFactory"
        # a day Nasdaq has not read keeps the stand-in's rows (11 Dec here)
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE key LIKE 'ff:2026-12-11:%'") > 0
    await _reset(store)


# ------------------------------------------------------------------------------------------------ the job: relay on no answer, the stand-in
def _transport(calls, relay="ok", ff="ok", direct="timeout"):
    """api.nasdaq.com: no answer (ConnectTimeout, as from the AWS server), 403, or the 4 Dec file; the relay: Nasdaq's answer with X-Relay,
    its own failure (X-Relay-Error), or a page it did not write; the stand-in: the recorded week, or no answer."""
    def h(req: httpx.Request):
        host = req.url.host
        calls.append((host, req.url.params.get("date") or req.url.params.get("u"), dict(req.headers)))
        if host == "api.nasdaq.com":
            if direct == "timeout":
                raise httpx.ConnectTimeout("no answer", request=req)
            if direct == "403":
                return httpx.Response(403)
            return httpx.Response(200, text=(FIX / "nasdaq_20261204.json").read_text())
        if host == "finlit-relay.example.workers.dev":
            u = httpx.URL(req.url.params.get("u"))
            assert u.host == "api.nasdaq.com" and u.path == "/api/calendar/economicevents"
            if relay == "error":
                return httpx.Response(502, text="could not reach Nasdaq", headers={"X-Relay": "1", "X-Relay-Error": "could not reach Nasdaq"})
            if relay == "foreign":
                return httpx.Response(200, text='{"data": {"rows": []}}')                  # no X-Relay: not the relay's answer
            if relay == "redirect":
                return httpx.Response(302, headers={"X-Relay": "1", "Location": "https://api.nasdaq.com/elsewhere"})
            body = (FIX / "nasdaq_20261204.json").read_text() if u.params.get("date") == "2026-12-04" else '{"data": {"rows": []}}'
            return httpx.Response(200, text=body, headers={"X-Relay": "1", "X-Relay-Final": "api.nasdaq.com/api/calendar/economicevents"})
        if host == "nfs.faireconomy.media":
            if ff == "down":
                raise httpx.ConnectTimeout("no answer", request=req)
            return httpx.Response(200, text=(FIX / "ff_thisweek_20261211.json").read_text())
        return httpx.Response(503)                                    # the meeting pages and the nowcast are not this test's business
    return httpx.MockTransport(h)


async def _run(store, now, calls, **kw):  # noqa: F811
    relay = kw.pop("use_relay", RELAY)
    async with httpx.AsyncClient(transport=_transport(calls, **kw), headers={"User-Agent": C.UA}) as c:
        return await C.refresh(store, now=now, http=Http(client=c, gap_s=0), relay=relay, full=True)


@pytest.mark.integration
async def test_a_nasdaq_day_with_no_answer_is_asked_through_the_relay(store):  # noqa: F811
    await register.sync(store.pool)
    await _reset(store)
    now = datetime(2026, 12, 4, 23, 0, tzinfo=UTC)
    calls: list = []
    out = await _run(store, now, calls)
    nasdaq = [c for c in calls if c[0] == "api.nasdaq.com"]
    via = [c for c in calls if c[0] == "finlit-relay.example.workers.dev"]
    assert len(nasdaq) == 1 and len(via) == 15 and out["days"] == 15 and out["via"] == "relay"     # one wait for the direct read, then the relay
    for _, _, hdr in via:
        assert hdr["x-relay-key"] == RELAY[1] and hdr["x-fwd-user-agent"] == C.UA and hdr["user-agent"] == C.UA
        assert "mozilla" not in json.dumps(hdr).lower()                                                 # never a browser's name
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE source_id = $1", C.NASDAQ_ID) == 54    # Nasdaq's own rows
        meta = await C._meta(conn)
        assert meta["full"] == now.isoformat() and meta["full_via"] == "relay" and meta["standin_full"] == now.isoformat()
        assert await conn.fetchval("SELECT last_success_at FROM world_sources WHERE id = $1", C.NASDAQ_ID) == now
        facts = F.calendar_facts(json.dumps(meta))
    assert facts == {"world_calendar_full": now, "world_calendar_by": "Nasdaq through FinLit's relay"}
    await _reset(store)


@pytest.mark.integration
@pytest.mark.parametrize("relay", ["error", "foreign", "redirect"])
async def test_a_relay_that_did_not_reach_nasdaq_never_stands_in_for_it(store, relay):  # noqa: F811
    await register.sync(store.pool)
    await _reset(store)
    now = datetime(2026, 12, 4, 23, 0, tzinfo=UTC)
    calls: list = []
    out = await _run(store, now, calls, relay=relay)
    assert out["days"] == 0 and out["via"] is None and out["status"] == "partial"
    assert [c[0] for c in calls].count("finlit-relay.example.workers.dev") == 1 and [c[0] for c in calls].count("api.nasdaq.com") == 1
    assert not any(c[0] == "api.nasdaq.com" and c[1] is None for c in calls)        # a redirect handed back is never followed from here
    prob = next(p for p in out["problems"] if p.startswith("Nasdaq "))
    assert "no answer within 15 s" in prob and "through FinLit's relay" in prob
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE source_id = $1", C.NASDAQ_ID) == 0
        meta = await C._meta(conn)
        assert "full" not in meta and meta["standin_full"] == now.isoformat()        # the stand-in still gave a full read
        err = await conn.fetchval("SELECT last_error FROM world_sources WHERE id = $1", C.NASDAQ_ID)
        assert "relay" in err and "test-key" not in err
    await _reset(store)


@pytest.mark.integration
async def test_without_a_relay_or_with_a_404_nothing_changes(store):  # noqa: F811
    await register.sync(store.pool)
    await _reset(store)
    now = datetime(2026, 12, 4, 23, 0, tzinfo=UTC)
    calls: list = []
    out = await _run(store, now, calls, use_relay=None)
    assert [c[0] for c in calls].count("api.nasdaq.com") == 1 and not any(c[0].endswith("workers.dev") for c in calls)
    assert any("no answer within 15 s" in p for p in out["problems"]) and out["standin"] == 102
    # Nasdaq answering directly: the relay is never asked
    await _reset(store)
    calls.clear()
    out = await _run(store, now, calls, direct="ok")
    assert out["via"] == "direct" and not any(c[0].endswith("workers.dev") for c in calls)
    # the stand-in is asked at most every FF_EVERY_MIN minutes, and its failure is its own, recorded on its row
    calls.clear()
    out = await _run(store, now + timedelta(minutes=10), calls, direct="ok")
    assert not any(c[0] == "nfs.faireconomy.media" for c in calls) and out["standin"] is None
    calls.clear()
    out = await _run(store, now + H, calls, direct="ok", ff="down")
    assert any(p.startswith("ff-weekly-calendar:") for p in out["problems"])
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT last_error FROM world_sources WHERE id = $1", C.FF_ID)
        assert (await C._meta(conn))["full"] == (now + H).isoformat()
    await _reset(store)


# ------------------------------------------------------------------------------------------------ the lane: fresh from either calendar
NOW = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


def _src(id, ok=None, err=None, error="", name=None):
    return {"id": id, "name": name or id, "grp": "consensus", "delay": "release", "max_age_h": 48, "enabled": True, "last_success_at": ok,
            "last_error_at": err, "last_error": error, "newest_item_at": ok}


def _lane():
    return next(x for x in F.WORLD_LANES if x.key == "world_calendar")


def test_the_lane_is_fresh_from_either_calendar_and_names_which():
    assert set(_lane().primary) == {C.NASDAQ_ID, C.FF_ID}
    nas_down = _src(C.NASDAQ_ID, err=NOW - H, error="no answer within 15 s", name="Nasdaq economic calendar")
    # the live case of 11 Dec: Nasdaq never answers; the stand-in read in full 2 hours ago
    f = {"world_sources": [nas_down, _src(C.FF_ID, ok=NOW - 2 * H, name="ForexFactory weekly calendar")],
         **F.calendar_facts({"standin_full": (NOW - 2 * H).isoformat()})}
    ds = F.judge_lane(_lane(), f, NOW)
    assert ds.status == "fresh" and "last full read from the ForexFactory weekly calendar (standing in for Nasdaq)" in ds.detail
    assert "Nasdaq economic calendar (not answering" in ds.detail                       # the late source is still named
    # Nasdaq through the relay
    f2 = {"world_sources": [_src(C.NASDAQ_ID, ok=NOW - H, name="Nasdaq economic calendar")],
          **F.calendar_facts({"full": (NOW - H).isoformat(), "full_via": "relay", "standin_full": (NOW - 5 * H).isoformat()})}
    ds2 = F.judge_lane(_lane(), f2, NOW)
    assert ds2.status == "fresh" and "last full read from Nasdaq through FinLit's relay" in ds2.detail
    assert F.calendar_facts({"full": (NOW - H).isoformat()})["world_calendar_by"] == "Nasdaq"
    # neither has read: stale, naming both
    f3 = {"world_sources": [nas_down, _src(C.FF_ID, err=NOW - H, error="HTTP 429", name="ForexFactory weekly calendar")],
          "world_calendar_data": NOW - 20 * H, **F.calendar_facts(None)}
    ds3 = F.judge_lane(_lane(), f3, NOW)
    assert ds3.status == "stale" and ds3.detail.startswith("Nasdaq economic calendar and ForexFactory weekly calendar have not given a good read yet")
    # one calendar read 30 h ago, the other never: stale by age; both last tries failed after a good read: late
    assert F.judge_lane(_lane(), {"world_sources": [nas_down], **F.calendar_facts({"standin_full": (NOW - 31 * H).isoformat()})}, NOW).status == "stale"
    f5 = {"world_sources": [_src(C.NASDAQ_ID, ok=NOW - 3 * H, err=NOW - H), _src(C.FF_ID, ok=NOW - 3 * H, err=NOW - H)],
          **F.calendar_facts({"full": (NOW - 3 * H).isoformat()})}
    assert F.judge_lane(_lane(), f5, NOW).status == "late"
    assert asdict(ds)["key"] == "world_calendar"


# ------------------------------------------------------------------------------------------------ the worker's allowlist
HARNESS = """
const mod = await import(process.argv[2]);
const seen = [];
globalThis.fetch = async (u, opt) => { seen.push([String(u), opt.headers["User-Agent"]]); return new Response('{"data":{"rows":[]}}', {status: 200}); };
const env = { RELAY_KEY: "k" };
const ask = async (u, method = "GET", h = {}) => { const r = await mod.default.fetch(new Request("https://relay.example/fetch?u=" + encodeURIComponent(u),
  { method, headers: { "X-Relay-Key": "k", ...h } }), env); return [r.status, r.headers.get("X-Relay")]; };
const out = {
  ok: await ask("https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-11", "GET", {"X-Fwd-User-Agent": "FinLit/1.0"}),
  noua: await ask("https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-11"),
  otherPath: await ask("https://api.nasdaq.com/api/quote/AAPL/info"),
  sub: await ask("https://x.api.nasdaq.com/api/calendar/economicevents"),
  lookalike: await ask("https://api.nasdaq.com.evil.example/api/calendar/economicevents"),
  www: await ask("https://www.nasdaq.com/api/calendar/economicevents"),
  plain: await ask("http://api.nasdaq.com/api/calendar/economicevents"),
  port: await ask("https://api.nasdaq.com:8443/api/calendar/economicevents"),
  post: await ask("https://api.nasdaq.com/api/calendar/economicevents", "POST"),
  nokey: (await mod.default.fetch(new Request("https://relay.example/fetch?u=" + encodeURIComponent("https://api.nasdaq.com/api/calendar/economicevents")), env)).status,
};
console.log(JSON.stringify({ out, seen }));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_worker_allows_only_nasdaqs_calendar_path_by_get(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS)
    res = subprocess.run([shutil.which("node"), str(h), WORKER.as_uri()], capture_output=True, text=True, timeout=60, check=True)  # nosec B603
    got = json.loads(res.stdout)
    o = got["out"]
    assert o["ok"] == [200, "1"] and o["noua"] == [200, "1"]
    for k in ("otherPath", "sub", "lookalike", "www", "plain", "port"):
        assert o[k][0] == 404, k
    assert o["post"][0] == 405 and o["nokey"] == 403
    assert got["seen"] == [["https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-11", "FinLit/1.0"],
                           ["https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-11", "FinLitRelay/1.0 (+https://finlitventures.com)"]]
