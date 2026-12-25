"""Global Desk Part 8 (docs/WORLD.md D49-D52, task #582): the economic calendar and the world macro tiles. The parsers against recorded answers
(Nasdaq's calendar of 4 Dec 2026, the FOMC, ECB and Bank of Japan meeting pages, the Cleveland Fed's nowcast file), the times through every
summer-time change (stored in UTC, shown in IST), FinLit's catalogue (importance, driver, event type, India angle), the forecast cell and the reason
beside every blank, the merge (an editor's values are never overwritten, a Nasdaq row for an official meeting fills it), the job (release windows,
the full read, a source that fails), and the routes (behind the world_desk switch; the Console's editor and yearly import)."""
import asyncio
import json
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from finlit import wording
from finlit.auth import crypto
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import api as wapi
from finlit.world import calendar as C
from finlit.world import calendar_api as CA
from finlit.world import calendar_data as D
from finlit.world import register
from finlit.world.adapters.http import Http
from finlit.world.entity_data import DRIVERS, EVENT_TYPES
from finlit.world.register_data import SOURCES
from finlit.world.topics import TOPICS
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures" / "world" / "calendar"
UTC = timezone.utc
NY, LDN, FRA, IST = ZoneInfo("America/New_York"), ZoneInfo("Europe/London"), ZoneInfo("Europe/Berlin"), ZoneInfo("Asia/Kolkata")
SEED = {s["id"]: s for s in SOURCES}
DRIVER_CODES = {d["code"] for d in DRIVERS}
EVENT_CODES = {e["code"] for e in EVENT_TYPES}
NAMES = CA.names()


def _fix(name: str) -> str:
    return (FIX / name).read_text()


def _nasdaq():
    return C.parse_nasdaq(date(2026, 12, 4), json.loads(_fix("nasdaq_20261204.json")))


# ------------------------------------------------------------------------------------------------ the parsers, on recorded answers
def test_nasdaq_rows_are_read_in_new_york_time_and_classified():
    rows = {r["key"]: r for r in _nasdaq()}
    assert len(rows) == 54 and sum(1 for r in rows.values() if r["code"]) == 34
    rbi = rows["nasdaq:2026-12-04:23:30:IN:interest-rate-decision:1"]
    # Nasdaq lists the RBI's 10:00 IST decision at 23:30 the day before in New York
    assert rbi["scheduled_at"] == datetime(2026, 12, 5, 4, 30, tzinfo=UTC) and C.ist_text(rbi["scheduled_at"]) == "Sat 5 Dec, 10:00 IST"
    assert (rbi["code"], rbi["importance"], rbi["category"], rbi["driver"]) == ("in-rbi-policy", 3, "policy", "rbi-policy")
    assert (rbi["actual"], rbi["consensus"], rbi["prior"]) == ("6.00%", "5.75%", "5.50%")
    claims = rows["nasdaq:2026-12-04:08:30:US:initial-jobless-claims:1"]
    assert claims["scheduled_at"] == datetime(2026, 12, 4, 13, 30, tzinfo=UTC) and claims["code"] == "us-claims"
    ism = rows["nasdaq:2026-12-04:10:00:US:ism-non-manufacturing-pmi:1"]
    assert ism["code"] == "us-ism-svc" and ism["importance"] == 3 and C.tile_label("us-ism-svc")
    assert rows["nasdaq:2026-12-04:10:00:US:ism-non-manufacturing-employment:1"]["code"] == "us-ism-detail"   # a sub-index is not the headline
    india = rows["nasdaq:2026-12-04:day:IN:hsbc-india-services-pmi:1"]
    assert india["all_day"] and india["code"] == "in-pmi-svc" and india["time_note"] == "Nasdaq lists this release under the day with no time."
    assert rows["nasdaq:2026-12-04:day:IN:hsbc-manufacturing-services-pmi:1"]["code"] == "in-pmi-comp"
    # two series under one name: kept apart and said so, never merged or guessed
    a, b = rows["nasdaq:2026-12-04:05:30:US:challenger-job-cuts:1"], rows["nasdaq:2026-12-04:05:30:US:challenger-job-cuts:2"]
    assert a["title"].endswith("(1 of 2)") and b["title"].endswith("(2 of 2)") and "without saying which is which" in a["time_note"]
    speech = rows["nasdaq:2026-12-04:04:00:EA:ecb-president-lagarde-speaks:1"]
    assert speech["category"] == "speech" and speech["actual"] is None


def test_the_official_meeting_pages():
    fomc = C.parse_fomc(_fix("fomc.html"))
    assert len(fomc) == 16 and fomc[0]["key"].startswith("us-fomc:2026-")
    dec = next(r for r in fomc if r["key"] == "us-fomc:2026-12-09")
    assert dec["scheduled_at"] == datetime(2026, 12, 9, 19, 0, tzinfo=UTC) and C.ist_text(dec["scheduled_at"]) == "Thu 10 Dec, 00:30 IST"
    june = next(r for r in fomc if r["key"].startswith("us-fomc:2026-06-"))
    assert june["scheduled_at"].hour == 18                                    # 14:00 New York in summer is 18:00 UTC
    assert next(r for r in fomc if r["key"] == "us-fomc:2027-10-27")["time_note"].endswith("The Fed's page marks it: Monetary Policy Strategy Meeting.")
    assert all(r["source_id"] == "fomc-calendar" and r["importance"] == 3 and r["india_angle"] for r in fomc)
    ecb = C.parse_ecb(_fix("ecb_meetings.html"))
    assert len(ecb) == 17 and ecb[0]["key"] == "ea-ecb:2026-12-17" and ecb[0]["scheduled_at"] == datetime(2026, 12, 17, 13, 15, tzinfo=UTC)
    assert len({r["scheduled_at"].date() for r in ecb}) == 17                 # one decision per meeting, never its first day too
    boj = C.parse_boj(_fix("boj_mpm.html"))
    assert len(boj) == 16 and "jp-boj:2026-12-18" in {r["key"] for r in boj} and boj[0]["time_note"].startswith("No fixed time")
    assert next(r for r in boj if r["key"] == "jp-boj:2026-12-18")["scheduled_at"] == datetime(2026, 12, 18, 3, 0, tzinfo=UTC)


def test_the_cleveland_nowcast_file():
    rows = C.parse_cleveland(_fix("cleveland_nowcast_month.json"))
    assert len(rows) == 12 and {r["target"] for r in rows} == {"2026-10", "2026-11", "2026-12"}
    assert {r["series"] for r in rows} == {"cpi", "core-cpi", "pce", "core-pce"} and all(r["as_of"] == date(2026, 12, 4) for r in rows)
    with pytest.raises(Exception):
        C.parse_cleveland("[]")


# ------------------------------------------------------------------------------------------------ the clocks: stored in UTC, shown in IST
@pytest.mark.parametrize("day,zone,hhmm,utc,ist", [
    (date(2026, 3, 6), NY, (8, 30), (13, 30), "19:00"),     # New York in winter
    (date(2026, 3, 9), NY, (8, 30), (12, 30), "18:00"),     # the day after the US change (8 Mar 2026)
    (date(2026, 3, 27), LDN, (7, 0), (7, 0), "12:30"),      # the UK still on GMT while New York is on summer time
    (date(2026, 3, 30), LDN, (7, 0), (6, 0), "11:30"),      # the day after the UK and EU change (29 Mar 2026)
    (date(2026, 3, 27), FRA, (14, 15), (13, 15), "18:45"),  # an ECB decision in winter
    (date(2026, 7, 23), FRA, (14, 15), (12, 15), "17:45"),  # and in summer
    (date(2026, 10, 23), FRA, (14, 15), (12, 15), "17:45"),
    (date(2026, 10, 26), FRA, (14, 15), (13, 15), "18:45"), # after the EU change back (25 Oct 2026)
    (date(2026, 10, 30), NY, (8, 30), (12, 30), "18:00"),   # New York still on summer time for one more week
    (date(2026, 11, 2), NY, (8, 30), (13, 30), "19:00"),    # after the US change back (1 Nov 2026)
])
def test_times_through_every_summer_time_change(day, zone, hhmm, utc, ist):
    at = C.at_local(day, hhmm, zone)
    assert at.tzinfo is not None and (at.hour, at.minute) == utc
    assert C.ist_text(at).endswith(f"{ist} IST")
    assert C.ist_text(at, all_day=True) == at.astimezone(IST).strftime("%a %-d %b")


def test_nasdaq_new_york_column_follows_new_yorks_clock():
    payload = {"data": {"rows": [{"gmt": "04:00", "country": "Euro Zone", "eventName": "HCOB Eurozone Manufacturing PMI", "actual": "", "consensus": "", "previous": ""}]}}
    winter, summer = C.parse_nasdaq(date(2026, 3, 2), payload)[0], C.parse_nasdaq(date(2026, 3, 23), payload)[0]
    assert winter["scheduled_at"] == datetime(2026, 3, 2, 9, 0, tzinfo=UTC) and summer["scheduled_at"] == datetime(2026, 3, 23, 8, 0, tzinfo=UTC)


# ------------------------------------------------------------------------------------------------ FinLit's catalogue (D50)
def test_every_catalogue_line_describes_and_names_real_codes():
    for e in D.EVENTS:
        country, has, hasnt, code, cat, imp, drv, evt, angle, _tile = e
        assert cat in D.CATEGORIES and imp in (1, 2, 3), e
        assert drv is None or drv in DRIVER_CODES, (code, drv)
        assert evt is None or evt in EVENT_CODES, (code, evt)
        assert angle and not wording.problems(angle), (code, angle)
    for line in (*D.A.values(), D.NO_ANGLE, *(t[3] for t in D.TILES), CA.DISCLAIMER, CA.FED_ODDS["note"], *D.TIME_NOTES.values()):
        assert not wording.problems(line), line
    for code, (country, title, _hm, tz, sid) in D.OFFICIAL.items():
        assert any(e[3] == code for e in D.EVENTS) and sid in SEED and ZoneInfo(tz) and country in D.COUNTRY_NAME
    assert all(t[2] in DRIVER_CODES for t in D.TILES) and all(p[2] in DRIVER_CODES and p[3] in D.A for p in D.PEERS)
    assert set(D.FOCUS) <= set(D.COUNTRY_NAME)


@pytest.mark.parametrize("country,title,code", [
    ("US", "Nonfarm Payrolls", "us-payrolls"), ("US", "Core CPI (MoM)", "us-core-cpi"), ("US", "CPI (YoY)", "us-cpi"), ("IN", "CPI (YoY)", "in-cpi"),
    ("US", "ISM Manufacturing PMI", "us-ism-mfg"), ("US", "ISM Non-Manufacturing PMI", "us-ism-svc"), ("IN", "HSBC India Manufacturing PMI", "in-pmi-mfg"),
    ("CN", "Caixin Manufacturing PMI", "cn-pmi-caixin"), ("US", "Fed Interest Rate Decision", "us-fomc"), ("EA", "Deposit Facility Rate", "ea-ecb"),
])
def test_known_releases_get_their_code(country, title, code):
    assert C.classify(country, title)["code"] == code


def test_an_unknown_release_is_low_with_no_angle():
    got = C.classify("BR", "Something Nobody Catalogued")
    assert got["importance"] == 1 and got["code"] is None and got["india_angle"] is None


# ------------------------------------------------------------------------------------------------ the forecast cell and every blank's reason (D51)
def _ev(**kw):
    base = {"id": 1, "key": "k", "country": "US", "country_name": "United States", "code": None, "title": "T", "all_day": False,
            "scheduled_at": datetime(2026, 12, 10, 13, 30, tzinfo=UTC), "importance": 2, "category": "inflation", "driver": None, "event_type": None,
            "india_angle": None, "source_id": "nasdaq-econ-calendar", "source_url": None, "actual": None, "consensus": None, "prior": None,
            "values_source": None, "values_at": None, "forecast": None, "forecast_kind": None, "forecast_source": None, "forecast_as_of": None,
            "forecast_url": None, "note": None, "status": "scheduled", "edited": False, "time_note": None}
    return {**base, **kw}


def test_the_forecast_cell_order():
    read = datetime(2026, 12, 9, 2, 0, tzinfo=UTC)
    fc, why = C.forecast_cell(_ev(consensus="0.3%", values_source="nasdaq-econ-calendar", values_at=read), {}, NAMES)
    assert fc["kind"] == "consensus" and fc["source"] == "Nasdaq" and fc["asOf"] == "2026-12-09" and why is None
    nc = {("cpi", "2026-11"): {"value": 0.2421, "as_of": date(2026, 12, 4)}}
    fc, why = C.forecast_cell(_ev(code="us-cpi"), nc, NAMES)       # a December release reports November
    assert fc["kind"] == "nowcast" and fc["value"] == "+0.24% m/m" and fc["label"] == "Nowcast for Nov CPI" and fc["source"] == "Cleveland Fed"
    assert fc["asOf"] == "2026-12-04" and fc["url"].startswith("https://www.clevelandfed.org/")
    fc, why = C.forecast_cell(_ev(country="IN", forecast="4.1%", forecast_kind="survey", forecast_source="rbi-spf", forecast_as_of=date(2026, 11, 28)), {}, NAMES)
    assert fc["kind"] == "survey" and fc["label"] == "Survey median" and fc["source"].startswith("RBI Survey") and fc["asOf"] == "2026-11-28"
    assert C.forecast_cell(_ev(country="IN"), {}, NAMES) == (None, "No consensus from Nasdaq, and no survey median entered for this release yet")
    assert C.forecast_cell(_ev(code="us-cpi"), {}, NAMES)[1] == "No consensus from Nasdaq and no nowcast for this release"
    assert C.forecast_cell(_ev(category="speech"), {}, NAMES)[1] == "No forecast figure for this kind of event"


def test_every_blank_has_its_reason_and_nothing_is_filled_in():
    at = datetime(2026, 12, 10, 13, 30, tzinfo=UTC)
    assert C.blank_reason(_ev(), at - timedelta(hours=1), NAMES) == {"actual": "Not released yet", "prior": "Not given by the source"}
    assert C.blank_reason(_ev(values_source="nasdaq-econ-calendar"), at + timedelta(minutes=10), NAMES)["actual"] == \
        "Due at Thu 10 Dec, 19:00 IST; Nasdaq has not shown the figure yet"
    assert C.blank_reason(_ev(), at + timedelta(days=1), NAMES)["actual"] == "Nasdaq gave no figure for this release"
    assert C.blank_reason(_ev(status="cancelled"), at, NAMES)["actual"] == "Cancelled"
    off = _ev(source_id="fomc-calendar", category="policy")
    assert C.blank_reason(off, at + timedelta(hours=1), NAMES) == {"actual": "The figure is filled from Nasdaq's calendar once it lists this event",
                                                                     "prior": "Filled from Nasdaq's calendar once it lists this event"}
    v = CA.view(_ev(actual="0.4%", consensus="0.3%", prior="0.2%", values_source="nasdaq-econ-calendar", values_at=at), at, {}, NAMES)
    assert v["surprise"]["text"] == "0.1 points above the consensus" and v["actualWhy"] is None and v["angle"] is None and v["angleWhy"] == D.NO_ANGLE
    assert v["source"]["credit"] == SEED["nasdaq-econ-calendar"]["attribution"] and v["valuesSource"] == "Nasdaq"
    for r in _nasdaq():       # the recorded day, as the page shows it: a value or a reason in every cell
        r = {**_ev(), **r, "values_source": "nasdaq-econ-calendar", "values_at": at}
        v = CA.view(r, at, {}, NAMES)
        assert (v["actual"] or v["actualWhy"]) and (v["forecast"] or v["forecastWhy"]) and (v["angle"] or v["angleWhy"]), v["title"]
        assert v["prior"] or v["priorWhy"] or r["category"] in ("speech", "earnings"), v["title"]


def test_surprise_is_said_only_in_the_same_unit():
    assert C.surprise("181K", "192K", "191K")["text"] == "11K below the consensus"
    assert C.surprise("6.00%", "5.75%", "5.50%")["text"] == "0.25 points above the consensus"
    assert C.surprise("1,730K", None, "1,686K")["text"] == "44K above the prior"
    assert C.surprise("51.0", "51.0", None)["text"] == "In line with the consensus"
    assert C.surprise("5.6%", None, "75K") is None and C.surprise(None, "1", "1") is None


# ------------------------------------------------------------------------------------------------ the register, the topics and the job's declaration
def test_register_topics_and_the_job():
    assert register.validate(SOURCES) == []
    for sid in ("nasdaq-econ-calendar", "fomc-calendar", "ecb-mpm-calendar", "boj-mpm-schedule", "cleveland-fed-nowcast"):
        assert SEED[sid]["status"] == "active" and SEED[sid]["attribution"], sid
    assert {s["group"] for s in SOURCES} <= set(TOPICS)
    job = {j.name: j for j in build_jobs()}["world-calendar"]
    assert job.args[0] == "refresh-world-calendar" and job.probe == "world-calendar" and job.min_gap_min == 5 and job.weight_mb == 180   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert job.sla.kind == "hours" and "world-calendar" in LIMIT_POLICY and LIMIT_POLICY["world-calendar"].startswith("deadline:")
    from finlit.jobs import probes
    assert "world-calendar" in probes.build(None)
    assert C.UA == "FinLit/1.0 (+https://finlitventures.com; market data)"
    h = C.make_http()      # the job's own client: every request names FinLit in the product/version form
    try:
        assert h.client.headers["User-Agent"] == C.UA
    finally:
        asyncio.run(h.close())


# ------------------------------------------------------------------------------------------------ the store: merge, fold, editors, release windows
async def _reset(st):
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM econ_events")
        await conn.execute("DELETE FROM econ_nowcasts")
        await conn.execute("DELETE FROM macro_meta WHERE key = $1", C.META)
    await C.forget(st)


@pytest.mark.integration
async def test_merge_keeps_editors_values_and_folds_official_meetings(store):  # noqa: F811
    await _reset(store)
    now = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
    async with store.pool.acquire() as conn:
        await C.write(conn, _nasdaq(), now, [date(2026, 12, 4)])
        assert await conn.fetchval("SELECT count(*) FROM econ_events") == 54
        rbi = await conn.fetchrow("SELECT * FROM econ_events WHERE code = 'in-rbi-policy'")
        assert rbi["status"] == "released" and rbi["values_source"] == "nasdaq-econ-calendar" and rbi["values_at"] == now
        # an editor corrects a row: the next fetch never overwrites what the editor wrote, and only fills what the editor left blank
        await conn.execute("UPDATE econ_events SET edited = true, title = 'Edited title', actual = '6.25%', consensus = NULL, values_source = 'rbi-mpc-schedule' "
                           "WHERE id = $1", rbi["id"])
        await C.write(conn, _nasdaq(), now + timedelta(hours=1), [date(2026, 12, 4)])
        r = await conn.fetchrow("SELECT * FROM econ_events WHERE id = $1", rbi["id"])
        assert (r["title"], r["actual"], r["consensus"], r["values_source"]) == ("Edited title", "6.25%", "5.75%", "rbi-mpc-schedule")
        # a Nasdaq row that leaves the day's list without ever having a figure goes; one with a figure stays
        rows = [x for x in _nasdaq() if x["code"] != "ea-ecb-speech"]
        await C.write(conn, rows, now, [date(2026, 12, 4)])
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE code = 'ea-ecb-speech'") == 0
        # an official FOMC meeting, then Nasdaq's row for it: one row, the official one, with Nasdaq's figures
        fomc = [r for r in C.parse_fomc(_fix("fomc.html")) if r["key"] == "us-fomc:2026-12-09"]
        await C.write(conn, fomc, now)
        nas = C.parse_nasdaq(date(2026, 12, 9), {"data": {"rows": [{"gmt": "14:00", "country": "United States", "eventName": "Fed Interest Rate Decision",
                                                                     "actual": "", "consensus": "3.50%", "previous": "3.75%"}]}})
        await C.write(conn, nas, now, [date(2026, 12, 9)])
        got = await conn.fetch("SELECT * FROM econ_events WHERE code = 'us-fomc'")
        assert len(got) == 1 and got[0]["key"] == "us-fomc:2026-12-09" and got[0]["prior"] == "3.75%" and got[0]["consensus"] == "3.50%"
        assert got[0]["values_source"] == "nasdaq-econ-calendar" and got[0]["source_id"] == "fomc-calendar"
    await _reset(store)


def _transport(calls, nasdaq=None, pages=True, nasdaq_fail=False):
    """Recorded answers by exact host; Nasdaq's day from the `date` query (the 4 Dec file, or `nasdaq` {day: rows}); empty days otherwise; the
    stand-in calendar's week of 6-12 Dec (task #654) from nfs.faireconomy.media."""
    def h(req: httpx.Request):
        host = req.url.host
        calls.append((host, req.url.params.get("date")))
        if host == "api.nasdaq.com":
            if nasdaq_fail:
                return httpx.Response(403)
            d = req.url.params.get("date")
            if nasdaq and d in nasdaq:
                return httpx.Response(200, json={"data": {"rows": nasdaq[d]}})
            if d == "2026-12-04":
                return httpx.Response(200, text=_fix("nasdaq_20261204.json"))
            return httpx.Response(200, json={"data": {"rows": []}})
        if not pages:
            return httpx.Response(503)
        if host == "nfs.faireconomy.media":
            return httpx.Response(200, text=_fix("ff_thisweek_20261211.json"))
        if host == "www.federalreserve.gov":
            return httpx.Response(200, text=_fix("fomc.html"))
        if host == "www.ecb.europa.eu":
            return httpx.Response(200, text=_fix("ecb_meetings.html"))
        if host == "www.boj.or.jp":
            return httpx.Response(200, text=_fix("boj_mpm.html"))
        if host == "www.clevelandfed.org":
            return httpx.Response(200, text=_fix("cleveland_nowcast_month.json"))
        return httpx.Response(404)
    return httpx.MockTransport(h)


@pytest.mark.integration
async def test_the_job_full_read_then_a_release_window(store):  # noqa: F811
    await register.sync(store.pool)
    await _reset(store)
    now = datetime(2026, 12, 4, 23, 0, tzinfo=UTC)          # 18:00 in New York on 4 Dec
    calls: list = []
    async with httpx.AsyncClient(transport=_transport(calls)) as c:
        out = await C.refresh(store, now=now, http=Http(client=c, gap_s=0))
    assert out["status"] == "ok" and out["days"] == 15 and out["official"] == {"fomc-calendar": 10, "ecb-mpm-calendar": 17, "boj-mpm-schedule": 10}, out   # meetings from 60 days back
    assert out["nowcasts"] == 12 and out["requests"] == 20 and out["standin"] == 102 and out["via"] == "direct"
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE source_id = 'nasdaq-econ-calendar'") == 54
        health = {r["id"]: r for r in await conn.fetch("SELECT id, last_success_at, last_error FROM world_sources WHERE id = ANY($1::text[])",
                                                      ["nasdaq-econ-calendar", "fomc-calendar", "cleveland-fed-nowcast"])}
        assert all(h["last_success_at"] for h in health.values()), health
        meta = await C._meta(conn)
        assert meta["full"] == now.isoformat() and meta["ran"] == now.isoformat()
    # the next run, an hour later: nothing is due and no release is in its window, so nothing is asked
    calls.clear()
    assert await C.has_work(store, now + timedelta(hours=1)) is False
    async with httpx.AsyncClient(transport=_transport(calls)) as c:
        out = await C.refresh(store, now=now + timedelta(hours=1), http=Http(client=c, gap_s=0))
    assert calls == [] and out["status"] == "ok" and out["windows"] == []
    # a release due 10 minutes ago without its figure: the probe says yes; the run asks for that one day, and the figure lands
    due = datetime(2026, 12, 8, 13, 30, tzinfo=UTC)
    row = {"gmt": "08:30", "country": "United States", "eventName": "Core CPI (MoM)", "actual": "", "consensus": "0.3%", "previous": "0.2%"}
    async with store.pool.acquire() as conn:
        await C.write(conn, C.parse_nasdaq(date(2026, 12, 8), {"data": {"rows": [row]}}), due - timedelta(days=1))
        await C._set_meta(conn, {**await C._meta(conn), "full": (due - timedelta(hours=2)).isoformat()})   # that morning's full read was done
    assert await C.has_work(store, due + timedelta(minutes=10)) is True
    assert await C.has_work(store, due + timedelta(minutes=C.WINDOW_MIN + 1)) is False      # the window closes
    calls.clear()
    async with httpx.AsyncClient(transport=_transport(calls, nasdaq={"2026-12-08": [{**row, "actual": "0.4%"}]})) as c:
        out = await C.refresh(store, now=due + timedelta(minutes=10), http=Http(client=c, gap_s=0))
    assert calls == [("api.nasdaq.com", "2026-12-08")] and out["windows"] == ["2026-12-08"]
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM econ_events WHERE code = 'us-core-cpi' AND key LIKE 'nasdaq:%'")   # the stand-in's week has its own CPI rows
        assert r["actual"] == "0.4%" and r["status"] == "released" and r["values_at"] == due + timedelta(minutes=10)
    assert await C.has_work(store, due + timedelta(minutes=15)) is False
    await _reset(store)


@pytest.mark.integration
async def test_a_source_that_fails_leaves_the_run_partial_and_keeps_what_is_held(store):  # noqa: F811
    await register.sync(store.pool)
    await _reset(store)
    now = datetime(2026, 12, 4, 23, 0, tzinfo=UTC)
    async with store.pool.acquire() as conn:
        await C.write(conn, _nasdaq(), now - timedelta(hours=12), [date(2026, 12, 4)])
    calls: list = []
    async with httpx.AsyncClient(transport=_transport(calls, pages=False, nasdaq_fail=True)) as c:
        out = await C.refresh(store, now=now, http=Http(client=c, gap_s=0))
    assert out["status"] == "partial" and out["days"] == 0
    assert sum(1 for h, _ in calls if h == "api.nasdaq.com") == 1                   # a refused day ends the Nasdaq step for the run
    assert any("answered HTTP 403" in p for p in out["problems"]) and any(p.startswith("fomc-calendar:") for p in out["problems"])
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM econ_events") == 54           # nothing held is dropped
        assert "full" not in await C._meta(conn)                                       # the freshness check sees no full read
        err = await conn.fetchval("SELECT last_error FROM world_sources WHERE id = 'nasdaq-econ-calendar'")
        assert err and "403" in err
    await _reset(store)


# ------------------------------------------------------------------------------------------------ the routes
async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _desk(app, on: bool):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


@pytest.mark.integration
async def test_the_page_follows_the_desk_switch_and_shows_every_cell(app, anon):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    await _reset(st)
    now = datetime.now(UTC)
    today = now.astimezone(IST).date()
    # seed today's rows (the page reads the real clock): a released figure, one waiting, and an official meeting
    rows = C.parse_nasdaq(today, {"data": {"rows": [
        {"gmt": "00:30", "country": "India", "eventName": "HSBC India Manufacturing PMI", "actual": "57.1", "consensus": "56.8", "previous": "56.5"},
        {"gmt": "23:00", "country": "United States", "eventName": "Nonfarm Payrolls", "actual": "", "consensus": "", "previous": "119K"}]}})
    async with st.pool.acquire() as conn:
        await C.write(conn, rows, now - timedelta(days=1))
        await C.write(conn, [C.official_row("ea-ecb", today + timedelta(days=3), C.ECB_URL)], now)
    await _desk(app, False)
    try:
        for path in ("/api/world/calendar", "/api/world/calendar/markers"):
            r = await anon.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed", path
        member = await signed_in(app, "calendar-member@example.com")
        assert (await member.get("/api/world/calendar")).status_code == 403
        admin = await _mfa_admin(app, "calendar-admin@example.com")
        r = await admin.get("/api/world/calendar")
        assert r.status_code == 200 and "private" in r.headers["cache-control"]
        b = r.json()
        assert b["disclaimer"].endswith("not investment advice.") and b["timeNote"].startswith("Times are in IST")
        evs = {e["code"]: e for e in b["events"]}
        pmi, nfp, ecb = evs["in-pmi-mfg"], evs["us-payrolls"], evs["ea-ecb"]
        assert pmi["actual"] == "57.1" and pmi["forecast"]["kind"] == "consensus" and pmi["surprise"]["text"] == "0.3 above the consensus"
        assert pmi["driverHref"] == f"/world/drivers/{pmi['driver']}" and pmi["driverName"] and pmi["angle"] and pmi["source"]["name"] == "Nasdaq"
        assert nfp["actual"] is None and nfp["actualWhy"] and nfp["forecast"] is None and nfp["forecastWhy"] and nfp["prior"] == "119K"
        assert ecb["source"]["name"] == "ECB" and ecb["actualWhy"] == "Not released yet" and ecb["time"] in ("18:45", "17:45")
        assert {c["code"] for c in b["countries"]} >= {"IN", "US", "EA"} and b["countries"][0]["code"] == "IN"
        tiles = b["tiles"]
        assert [m["key"] for m in tiles["macro"]] == [t[0] for t in D.TILES]
        assert all((m["value"] is not None and m["source"] and m["asOf"]) or m["why"] for m in tiles["macro"])
        assert all(m["driverHref"].startswith("/world/drivers/") for m in tiles["macro"])
        assert tiles["policy"]["fedOdds"]["url"].startswith("https://www.atlantafed.org/")
        pol = {p["code"]: p for p in tiles["policy"]["items"]}
        assert pol["ea-ecb"]["next"] and pol["in-rbi-policy"]["nextWhy"].startswith("No date entered yet")
        india = next(i for i in tiles["pmi"]["items"] if i["code"] == "in-pmi-mfg")
        assert india["value"] == "57.1" and india["side"] == "above 50" and india["change"] == 0.6 and india["credit"]
        assert all(i["value"] is not None or i["why"] for i in tiles["pmi"]["items"])
        mk = (await admin.get("/api/world/calendar/markers", params={"min": "3"})).json()["markers"]
        assert {m["title"] for m in mk} >= {"Nonfarm Payrolls", "ECB monetary policy decision"}
        await _desk(app, True)
        assert (await anon.get("/api/world/calendar")).status_code == 200
        assert (await anon.get("/api/world/calendar", params={"from": "nope"})).status_code == 400
        assert await st.redis.get(f"{C.CACHE}{b['from']}:{b['to']}")
    finally:
        await _desk(app, False)
        await _reset(st)


@pytest.mark.integration
async def test_the_console_editor_and_the_yearly_import(app, anon):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    await _reset(st)
    member = await signed_in(app, "calendar-editor-member@example.com")
    assert (await member.get("/api/world/admin/calendar")).status_code in (401, 403)
    assert (await member.post("/api/world/admin/calendar", json={})).status_code in (401, 403, 422)
    admin = await _mfa_admin(app, "calendar-editor@example.com")
    cat = (await admin.get("/api/world/admin/calendar")).json()["catalogue"]
    assert "in-rbi-policy" in cat["official"] and cat["csvHeader"].startswith("date,time,tz,country,title")
    rbi = {"country": "IN", "title": "RBI repo rate decision (MPC)", "date": "2027-02-05", "time": "10:00", "tz": "Asia/Kolkata", "code": "in-rbi-policy",
           "importance": 3, "category": "policy", "source_id": "rbi-mpc-schedule", "source_url": "https://www.rbi.org.in/", "reason": "MPC schedule 2026-27"}
    r = await admin.post("/api/world/admin/calendar", json=rbi)
    assert r.status_code == 200, r.text
    ev = r.json()["event"]
    assert ev["key"] == "in-rbi-policy:2027-02-05" and ev["at"] == "2027-02-05T04:30:00+00:00" and ev["edited"] and ev["driver"] == "rbi-policy"
    assert ev["angle"] and ev["source"]["name"] == "RBI"
    # a check failing says each reason; nothing is saved
    bad = {**rbi, "title": "Buy banks before the RBI", "category": "nope", "driver": "nope", "source_id": "nope", "forecast": "6.0%"}
    r = await admin.post("/api/world/admin/calendar", json=bad)
    assert r.status_code == 422
    probs = r.json()["detail"]["problems"]
    assert any("reads like advice" in p for p in probs) and any("category" in p for p in probs) and any("driver" in p for p in probs)
    assert any("forecast needs" in p for p in probs) and any("source" in p for p in probs)
    # the Nasdaq row for the same meeting folds into the editor's row; the editor's time and title stand
    async with st.pool.acquire() as conn:
        nas = C.parse_nasdaq(date(2027, 2, 4), {"data": {"rows": [{"gmt": "23:30", "country": "India", "eventName": "Interest Rate Decision",
                                                                    "actual": "5.75%", "consensus": "5.75%", "previous": "6.00%"}]}})
        await C.write(conn, nas, datetime(2027, 2, 5, 5, 0, tzinfo=UTC), [date(2027, 2, 4)])
        got = await conn.fetch("SELECT * FROM econ_events WHERE code = 'in-rbi-policy'")
    assert len(got) == 1 and got[0]["actual"] == "5.75%" and got[0]["title"] == "RBI repo rate decision (MPC)" and got[0]["status"] == "released"
    # edit, then delete: an official row is set to cancelled (a fetch would bring it back), an editor's own row goes
    r = await admin.put(f"/api/world/admin/calendar/{ev['id']}", json={**rbi, "note": "Moved by a day in the RBI's notice", "date": "2027-02-06"})
    assert r.status_code == 200 and r.json()["event"]["note"].startswith("Moved")
    assert (await admin.put("/api/world/admin/calendar/999999999", json=rbi)).status_code == 404
    assert (await admin.delete(f"/api/world/admin/calendar/{ev['id']}")).json()["outcome"] == "cancelled"
    # the yearly import: a dry run first, all or nothing, the same list twice updates rather than doubles
    csv_text = ("date,time,tz,country,title,code,importance,category,driver,source_id,source_url,note,india_angle\n"
                "2027-01-21,,America/New_York,US,Accenture quarterly results,,2,earnings,it-peers,peer-results-ir,https://investor.accenture.com/,,"
                "\"A global IT services peer's results and guidance are read for the demand outlook of Indian IT services companies.\"\n"
                "2027-02-12,16:00,Asia/Kolkata,IN,CPI (YoY),in-cpi,3,inflation,india-cpi,mospi-arc,https://www.mospi.gov.in/,,\n")
    r = (await admin.post("/api/world/admin/calendar/import", json={"csv": csv_text, "dry_run": True})).json()
    assert r["ok"] and r["saved"] == 0 and r["rows"] == 2 and r["preview"][0]["key"] == "editor:peer-results-ir:2027-01-21:accenture-quarterly-results"
    broken = csv_text + "2027-13-40,,UTC,US,Bad day,,2,other,,peer-results-ir,,,\n"
    r = (await admin.post("/api/world/admin/calendar/import", json={"csv": broken, "dry_run": False})).json()
    assert not r["ok"] and r["saved"] == 0 and any(p.startswith("row 3:") for p in r["problems"])
    for _ in range(2):
        r = (await admin.post("/api/world/admin/calendar/import", json={"csv": csv_text, "dry_run": False, "reason": "2027 list"})).json()
        assert r["ok"] and r["saved"] == 2, r
    async with st.pool.acquire() as conn:
        peer = await conn.fetchrow("SELECT * FROM econ_events WHERE key LIKE 'editor:peer-results-ir:%'")
        assert await conn.fetchval("SELECT count(*) FROM econ_events WHERE key LIKE 'editor:%'") == 2
        assert peer["all_day"] and peer["driver"] == "it-peers" and peer["edited"] and peer["category"] == "earnings"
        cpi = await conn.fetchrow("SELECT * FROM econ_events WHERE key LIKE 'editor:mospi-arc:%'")
        assert cpi["code"] == "in-cpi" and cpi["india_angle"] and cpi["scheduled_at"] == datetime(2027, 2, 12, 10, 30, tzinfo=UTC)
        acts = [r["action"] for r in await conn.fetch("SELECT action FROM audit_events WHERE action LIKE 'world_calendar_%'")]
    assert {"world_calendar_add", "world_calendar_edit", "world_calendar_delete", "world_calendar_import"} <= set(acts)
    assert (await admin.delete(f"/api/world/admin/calendar/{peer['id']}")).json()["outcome"] == "deleted"
    await _reset(st)
