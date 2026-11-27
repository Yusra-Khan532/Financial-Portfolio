"""Trading Lab > Order Flow, Global: the largest companies outside the US beside the US 500 (lab/world_flow.py; job global-flow-world; region filter
on /api/lab/flow/global and /money). Real Yahoo answers recorded on 27 Nov 2026 (Toyota and Tencent live in the Tokyo lunch break and the Hong Kong
morning, Shell, Novo Nordisk and Saudi Aramco from their Thursday 26 Nov sessions) and a real NSE IX market watch for GIFT Nifty."""
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
import orjson
import pytest

from finlit import worker
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.lab import global_cues as GC
from finlit.lab import global_flow as G
from finlit.lab import world_flow as W
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_lab_access import admin_with_mfa

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures/global"
REAL = {s: json.loads((FIX / f"yahoo_world_{s}.json").read_text()) for s in ("7203.T", "SHEL.L", "2222.SR", "NOVO-B.CO", "0700.HK")}
FX = json.loads((FIX / "yahoo_fx_JPY=X.json").read_text())             # a real "JPY=X" answer (yen for one US dollar)
SHARES = json.loads((FIX / "yahoo_shares_7203.T.json").read_text())     # a real fundamentals-series answer for Toyota
NASDAQ = json.loads((FIX / "nasdaq_screener.json").read_text())
BANNED = re.compile(r"\b(buy|sell|hold|target|best|top pick|recommended|forecast|likely|will rise|will fall|bullish|bearish|signal)s?\b", re.I)
SECTORS = {"Technology", "Finance", "Health Care", "Consumer Discretionary", "Consumer Staples", "Energy", "Industrials", "Basic Materials",
           "Telecommunications", "Utilities", "Real Estate", "Miscellaneous"}
SUFFIX = {"TSE": ".T", "KRX": ".KS", "TWSE": ".TW", "HKEX": ".HK", "SSE": ".SS", "SZSE": ".SZ", "NSE": ".NS", "ASX": ".AX", "SGX": ".SI", "LSE": ".L",
          "XETRA": ".DE", "EPA": ".PA", "AMS": ".AS", "BRU": ".BR", "MIL": ".MI", "BME": ".MC", "SIX": ".SW", "CPH": ".CO", "STO": ".ST", "OSL": ".OL",
          "TADAWUL": ".SR", "QSE": ".QA", "TSX": ".TO"}
CURRENCY = {"TSE": "JPY", "KRX": "KRW", "TWSE": "TWD", "HKEX": "HKD", "SSE": "CNY", "SZSE": "CNY", "NSE": "INR", "ASX": "AUD", "SGX": "SGD", "LSE": "GBp",
            "XETRA": "EUR", "EPA": "EUR", "AMS": "EUR", "BRU": "EUR", "MIL": "EUR", "BME": "EUR", "SIX": "CHF", "CPH": "DKK", "STO": "SEK", "OSL": "NOK",
            "TADAWUL": "SAR", "QSE": "QAR", "TSX": "CAD"}
FRI_0300 = datetime(2026, 11, 27, 3, 0, tzinfo=timezone.utc)            # 08:30 IST: Tokyo at lunch, Hong Kong open, Europe and Riyadh closed


# ------------------------------------------------------------------------------------------------------------------ the list

def test_the_list_is_about_a_hundred_large_companies_outside_the_us_each_at_its_home_exchange():
    assert 100 <= len(W.COMPANIES) <= 130
    regions = {W.EXCHANGES[v[1]][5] for v in W.COMPANIES.values()}
    assert regions == {"asia", "europe", "me", "americas"}                       # no US company: the US 500 comes from Nasdaq's screener
    for sym, (name, code, country, cur, sector, us) in W.COMPANIES.items():
        assert code in W.EXCHANGES and sym.endswith(SUFFIX[code]), sym           # the Yahoo symbol is the home listing
        assert cur == CURRENCY[code], sym                                         # the currency the exchange quotes in (London in pence)
        assert sector in SECTORS, sym                                             # the Nasdaq screener's sector words, so US and world group together
        assert name and country and country != "United States", sym
    twins = [v[5] for v in W.COMPANIES.values() if v[5]]
    assert len(twins) == len(set(twins))                                          # one home company per US-listed share
    names = [v[0] for v in W.COMPANIES.values()]
    assert len(names) == len(set(names))
    for must in ("7203.T", "2330.TW", "005930.KS", "ASML.AS", "0700.HK", "NESN.SW", "SHEL.L", "MC.PA", "NOVO-B.CO", "SAP.DE", "ROP.SW", "2222.SR", "RELIANCE.NS"):
        assert must in W.COMPANIES


def test_every_exchange_has_sane_hours_and_the_us_twins_in_nasdaqs_list_are_named():
    for code, (name, city, zone, days, sessions, region) in W.EXCHANGES.items():
        assert all(a < b for a, b in sessions) and all(sessions[i][1] <= sessions[i + 1][0] for i in range(len(sessions) - 1)), code
        assert set(days) <= set(range(7)) and len(days) == 5, code
    assert W.EXCHANGES["TADAWUL"][3] == W.SUN_THU and W.EXCHANGES["QSE"][3] == W.SUN_THU
    in_fixture = {r["symbol"] for r in NASDAQ["data"]["rows"]}
    assert {"TSM", "SKHY", "ASML"} <= in_fixture & {v[5] for v in W.COMPANIES.values()}


# ------------------------------------------------------------------------------------------------------------------ parsing real answers

def test_a_real_tokyo_answer_in_the_lunch_break():
    e = W.parse_chart("7203.T", REAL["7203.T"])
    assert (e["currency"], e["price"], e["previousClose"], e["changePct"]) == ("JPY", 3397.0, 3377.0, 0.59)
    assert e["sessionDate"] == "2026-11-27" and e["lastTrade"] == "2026-11-27T11:30+09:00"
    assert len(e["bars"]) == 30 and e["bars"][-1][0] == "08:00"                  # the morning session ends 11:30 Tokyo = 08:00 IST
    assert e["bars"][-1][3] == max(b[3] for b in e["bars"])                       # cumulative volume
    q = REAL["7203.T"]["chart"]["result"][0]["indicators"]["quote"][0]
    value = sum(v * c for c, v in zip(q["close"], q["volume"]) if c and v)
    assert e["turnover"] == round(value, 2)                                       # value traded = each bar's volume x its close


def test_pence_become_pounds_and_a_closed_market_keeps_its_last_session():
    e = W.parse_chart("SHEL.L", REAL["SHEL.L"])
    raw = REAL["SHEL.L"]["chart"]["result"][0]["meta"]
    assert raw["currency"] == "GBp" and e["currency"] == "GBP" and e["price"] == round(raw["regularMarketPrice"] / 100, 4)
    assert e["sessionDate"] == "2026-11-26" and e["bars"][0][0] == "13:30" and e["bars"][-1][0] == "22:00"   # 08:00 to 16:30 London
    a = W.parse_chart("2222.SR", REAL["2222.SR"])
    assert a["currency"] == "SAR" and a["sessionDate"] == "2026-11-26"           # Thursday: Riyadh's week ends on Thursday
    assert W.parse_chart("7203.T", {"chart": {"result": None}}) is None
    assert W.parse_chart("7203.T", {"chart": {"result": [{"meta": {"regularMarketPrice": 10}}]}}) is None    # no previous close: left out


def test_exchange_rates_and_share_counts_from_real_answers():
    per_usd, at = W.parse_fx(FX)
    assert per_usd > 100 and at                                                   # yen for one dollar, with enough precision
    assert W.parse_shares(SHARES) == (11778247313.0, "2026-09-30")                # the latest reported quarter wins over the annual count
    assert W.parse_shares({}) is None


def test_market_value_and_value_traded_in_us_dollars_at_the_days_rate():
    e = {**W.parse_chart("7203.T", REAL["7203.T"]), "fetchedAt": FRI_0300.isoformat()}
    per_usd = W.parse_fx(FX)[0]
    fx = {"JPY": {"usd": 1 / per_usd, "perUsd": per_usd, "asOf": "2026-11-27T08:31+05:30"}}
    rows, points = W.world_rows({"companies": {"7203.T": e}}, {"7203.T": {"shares": 11778247313.0, "asOf": "2026-09-30"}}, fx, FRI_0300)
    r = rows[0]
    assert r["marketCap"] == round(3397.0 * 11778247313.0 / per_usd, 0) and 150e9 < r["marketCap"] < 400e9
    assert r["turnoverUsd"] == round(e["turnover"] / per_usd, 0) and r["currency"] == "JPY" and r["price"] == 3397.0
    assert points[0][1]["7203.T"][2] == round(e["bars"][0][2] / per_usd, 4)      # the bars' prices in US$ for Money Flow
    none, _ = W.world_rows({"companies": {"7203.T": e}}, {}, fx, FRI_0300)
    assert none[0]["marketCap"] is None and "share count" in none[0]["notes"][0]  # never guessed
    nofx, pts = W.world_rows({"companies": {"7203.T": e}}, {"7203.T": {"shares": 1e9}}, {}, FRI_0300)
    assert nofx[0]["marketCap"] is None and nofx[0]["turnoverUsd"] is None and pts[0][1]["7203.T"][2] is None


# ------------------------------------------------------------------------------------------------------------------ each market's clock

def test_each_market_keeps_its_own_hours_breaks_weekend_and_holidays():
    assert W.clock_state("TSE", FRI_0300) == ("break", "lunch break")             # 12:00 Tokyo
    assert W.clock_state("HKEX", FRI_0300)[0] == "open"                           # 11:00 Hong Kong
    assert W.clock_state("LSE", FRI_0300) == ("closed", "before the open")
    assert W.clock_state("TADAWUL", FRI_0300) == ("closed", "weekend")            # Friday in Riyadh
    assert W.clock_state("TADAWUL", datetime(2026, 11, 29, 8, 0, tzinfo=timezone.utc))[0] == "open"   # Sunday 11:00 Riyadh
    assert W.clock_state("LSE", datetime(2026, 12, 25, 11, 0, tzinfo=timezone.utc)) == ("closed", "holiday")
    assert W.clock_state("TSE", datetime(2026, 12, 25, 1, 0, tzinfo=timezone.utc))[0] == "open"       # Tokyo trades on Christmas Day
    assert "04:30–10:30 IST" in W.hours_text("ASX", date(2026, 11, 27))           # Sydney summer time
    assert "15:30–22:00 IST" in W.hours_text("XETRA", date(2026, 7, 1)) or "12:30–21:00 IST" in W.hours_text("XETRA", date(2026, 7, 1))
    assert W.last_end("LSE", FRI_0300) == datetime(2026, 11, 26, 16, 30, tzinfo=timezone.utc)


def test_a_closed_market_is_labelled_with_its_last_session_and_a_silent_holiday_is_seen():
    s = W.session("LSE", FRI_0300, "2026-11-26")
    assert s["state"] == "closed" and s["label"] == "London closed · last session Thu 26 Nov" and "IST" in s["hours"]
    assert W.session("HKEX", FRI_0300, "2026-11-27")["label"] == "Hong Kong open"
    assert W.session("TSE", FRI_0300, "2026-11-27")["label"] == "Tokyo lunch break"
    late = datetime(2026, 11, 27, 4, 0, tzinfo=timezone.utc)                     # Hong Kong open for 2.5 hours but its latest bars are Thursday's
    h = W.session("HKEX", late, "2026-11-26")
    assert h["state"] == "closed" and "no trades reported today" in h["reason"] and "last session Thu 26 Nov" in h["label"]


def test_only_open_markets_and_each_final_read_after_a_close_are_due():
    def entry(sym, session_date, fetched):
        return {"sessionDate": session_date, "fetchedAt": fetched.isoformat()}
    assert len(W.due({}, FRI_0300)) == len(W.COMPANIES)                           # nothing read yet: everyone
    tokyo = [s for s, v in W.COMPANIES.items() if v[1] == "TSE"]
    read_before_lunch = {s: entry(s, "2026-11-27", datetime(2026, 11, 27, 2, 25, tzinfo=timezone.utc)) for s in tokyo}
    assert set(tokyo) <= set(W.due(read_before_lunch, FRI_0300))                  # the morning session's final bars are read once
    read_in_lunch = {s: entry(s, "2026-11-27", datetime(2026, 11, 27, 2, 45, tzinfo=timezone.utc)) for s in tokyo}
    assert not set(tokyo) & set(W.due(read_in_lunch, FRI_0300))                  # then nothing until the afternoon session
    hk = [s for s, v in W.COMPANIES.items() if v[1] == "HKEX"]
    fresh = {s: entry(s, "2026-11-27", FRI_0300) for s in hk}
    assert set(hk) <= set(W.due(fresh, FRI_0300))                                 # an open market is read every run
    late = datetime(2026, 11, 27, 3, 55, tzinfo=timezone.utc)                    # 11:55 Hong Kong, open for 2.5 hours
    silent = {s: entry(s, "2026-11-26", datetime(2026, 11, 27, 3, 50, tzinfo=timezone.utc)) for s in hk}
    assert not set(hk) & set(W.due(silent, late))                                 # a holiday seen in the data is not read again and again
    london = [s for s, v in W.COMPANIES.items() if v[1] == "LSE"]
    final = {s: entry(s, "2026-11-26", datetime(2026, 11, 26, 17, 0, tzinfo=timezone.utc)) for s in london}
    assert not set(london) & set(W.due(final, FRI_0300))


# ------------------------------------------------------------------------------------------------------------------ the job

class _Redis:
    def __init__(self):
        self.kv = {}

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, ex=None):
        self.kv[k] = v


class _Store:
    def __init__(self):
        self.redis = _Redis()


def _yahoo(calls, limited=()):
    seen = set()

    def h(req):
        path = req.url.path
        calls.append(path)
        sym = path.rsplit("/", 1)[-1]
        if sym in limited and sym not in seen:
            seen.add(sym)
            return httpx.Response(429, text="Too Many Requests")
        if "timeseries" in path:
            return httpx.Response(200, json=SHARES) if sym == "7203.T" else httpx.Response(200, json={"timeseries": {"result": []}})
        if sym.endswith("=X"):
            per = W.parse_fx(FX)[0] if sym == "JPY=X" else 1.0
            body = json.loads(json.dumps(FX))
            body["chart"]["result"][0]["meta"]["regularMarketPrice"] = per
            return httpx.Response(200, json=body)
        return httpx.Response(200, json=REAL[sym]) if sym in REAL else httpx.Response(404, json={"chart": {"result": None}})
    return h


async def test_the_job_reads_only_what_is_due_paces_itself_and_keeps_what_it_had():
    store, calls = _Store(), []
    async with httpx.AsyncClient(transport=httpx.MockTransport(_yahoo(calls, limited={"7203.T"}))) as c:
        out = await W.refresh(store, client=c, now=FRI_0300, pause=0, force=True, shares_per_run=500)
    snap = orjson.loads(store.redis.kv[W.LATEST_KEY])
    assert out["status"] == "ok" and out["read"] == 5 and out["limited"] == 1      # the 429 was retried once and answered
    assert set(snap["companies"]) == set(REAL) and len(out["missing"]) == len(W.COMPANIES) - 5
    fx = orjson.loads(store.redis.kv[W.FX_KEY])
    assert len(fx) == 18 and fx["USD"]["usd"] == 1.0 and fx["JPY"]["source"] == "Yahoo Finance (JPY=X)"
    charts = [p for p in calls if not p.endswith("=X") and "timeseries" not in p]
    assert len(charts) == len(W.COMPANIES) + 1 and out["calls"] == len(calls) and out["shares"] == len(W.COMPANIES)
    shares = orjson.loads(store.redis.kv[W.SHARES_KEY])
    assert list(shares) == ["7203.T"] and shares["7203.T"]["shares"] == 11778247313.0 and shares["7203.T"]["asOf"] == "2026-09-30"
    # the next run, a minute later: only the open markets (Hong Kong, Shanghai ...) are read; Tokyo's lunch break and closed Europe are not
    calls.clear()
    later = datetime(2026, 11, 27, 3, 1, tzinfo=timezone.utc)
    async with httpx.AsyncClient(transport=httpx.MockTransport(_yahoo(calls))) as c:
        out2 = await W.refresh(store, client=c, now=later, pause=0, shares_per_run=0)
    read = {p.rsplit("/", 1)[-1] for p in calls if "chart" in p and not p.endswith("=X")}
    assert "0700.HK" in read and "7203.T" not in read and "SHEL.L" not in read and "2222.SR" not in read
    assert all(W.COMPANIES[s][1] in ("HKEX", "SSE", "SZSE", "KRX", "TWSE", "ASX", "SGX") or s not in snap["companies"] for s in read)
    assert not [p for p in calls if p.endswith("=X")]                              # the rates are kept 30 minutes
    assert set(orjson.loads(store.redis.kv[W.LATEST_KEY])["companies"]) == set(REAL)    # a company not answering keeps its last good entry
    assert out2["status"] in ("ok", "partial")


async def test_the_job_stops_starting_batches_at_its_deadline_and_fails_only_when_nothing_answers():
    store, calls = _Store(), []
    async with httpx.AsyncClient(transport=httpx.MockTransport(_yahoo(calls))) as c:
        out = await W.refresh(store, client=c, now=FRI_0300, pause=0, force=True, max_minutes=0, shares_per_run=0)
    assert out["status"] == "partial" and out["left"] == len(W.COMPANIES) and out["read"] == 0 and not calls
    dead = httpx.MockTransport(lambda req: httpx.Response(503))
    async with httpx.AsyncClient(transport=dead) as c:
        out = await W.refresh(_Store(), client=c, now=FRI_0300, pause=0, force=True, shares_per_run=0)
    assert out["status"] == "failed" and out["error"].startswith("Yahoo Finance did not answer")
    quiet = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)                    # Saturday: every market closed
    s2 = _Store()
    s2.redis.kv[W.LATEST_KEY] = orjson.dumps({"companies": {s: {"sessionDate": "2026-11-27", "fetchedAt": quiet.isoformat(), "price": 1}
                                                             for s in W.COMPANIES}})
    s2.redis.kv[W.SHARES_KEY] = orjson.dumps({s: {"shares": 1.0, "asOf": "2026-09-30", "readAt": quiet.timestamp()} for s in W.COMPANIES})
    assert (await W.refresh(s2, client=None, now=quiet))["skipped"].startswith("every market in the list is closed")


def test_the_job_is_registered_with_its_own_schedule_and_the_us_job_is_unchanged():
    jobs = {j.name: j for j in build_jobs({"FUND_LOADS_ENABLED": "1", "DHAN_CLIENT_ID": "x"})}
    w, us = jobs["global-flow-world"], jobs["global-flow"]
    assert w.args == ("refresh-global-flow-world", "--max-minutes", "4") and w.interval_min == 10 and w.max_runtime_min == 8
    assert w.max_runtime_min - float(w.args[2]) >= 3 and LIMIT_POLICY["global-flow-world"].startswith("deadline: ")
    assert us.args == ("refresh-global-flow",) and us.interval_min == 5 and us.max_runtime_min == 3 and us.priority == 7   # never weakened
    args = worker.build_parser().parse_args(list(w.args))
    assert args.cmd == "refresh-global-flow-world" and args.max_minutes == 4.0 and args.force is False


# ------------------------------------------------------------------------------------------------------------------ the region filter and the routes

def _world_snapshot(now=FRI_0300):
    return {"companies": {s: {**W.parse_chart(s, REAL[s]), "fetchedAt": now.isoformat()} for s in REAL}, "missing": ["005930.KS"]}


def test_all_joins_the_us_and_the_world_without_counting_a_company_twice():
    body = json.loads(json.dumps(NASDAQ))
    tm = dict(next(r for r in body["data"]["rows"] if r["symbol"] == "AAPL"), symbol="TM", name="Toyota Motor Corporation Common Stock")
    body["data"]["rows"].append(tm)
    us_rows = G.rows_from_screener(body)
    us = {"tradeDay": "2026-11-25", "takenAt": "2026-11-26T02:30:00+05:30", "stocks": us_rows}
    us_points = [["20:00", {r["symbol"]: [r["changePct"], None, r["price"], r["volume"]] for r in us_rows}]]
    fx = {"JPY": {"usd": 0.0064}, "GBP": {"usd": 1.31}, "SAR": {"usd": 0.2667}, "DKK": {"usd": 0.155}, "HKD": {"usd": 0.1285}}
    rows, points, markets, notes, counts = W.combine(us, us_points, _world_snapshot(), {}, fx, "all", FRI_0300)
    syms = {r["symbol"] for r in rows}
    assert "TM" not in syms and "7203.T" in syms and "AAPL" in syms and counts["all"] == len(rows) == len(us_rows) - 1 + 5
    assert any("TM = 7203.T" in n for n in notes) and any("one IST clock" in n for n in notes)
    keys = [W.wkey(p[0]) for p in points]
    assert keys == sorted(keys) and W.wkey("05:35") < W.wkey("13:30") < W.wkey("20:00") < W.wkey("02:00")
    assert [m["city"] for m in markets][:2] == ["Hong Kong", "Tokyo"] and markets[-1]["code"] == "US"     # Asia first, the US last
    eu, *_r, c2 = W.combine(us, us_points, _world_snapshot(), {}, fx, "europe", FRI_0300)
    assert {r["symbol"] for r in eu} == {"SHEL.L", "NOVO-B.CO"} and all(r["session"]["state"] == "closed" for r in eu)
    me, *_ = W.combine(us, us_points, _world_snapshot(), {}, fx, "me", FRI_0300)
    assert [r["symbol"] for r in me] == ["2222.SR"] and me[0]["session"]["label"] == "Riyadh closed · last session Thu 26 Nov"
    only_us, pts, mk, nt, _c = W.combine(us, us_points, _world_snapshot(), {}, fx, "us", FRI_0300)
    assert len(only_us) == len(us_rows) and pts == us_points and [m["code"] for m in mk] == ["US"]
    assert c2 == {"all": len(us_rows) - 1 + 5, "us": len(us_rows), "europe": 2, "asia": 2, "me": 1, "americas": 0}


@pg
async def test_the_routes_filter_by_region_for_lab_members_only_and_are_never_cached(app):  # noqa: F811
    redis = app.state.store.redis
    for k in (W.LATEST_KEY, W.SHARES_KEY, W.FX_KEY, G.LATEST_KEY):
        await redis.delete(k)
    async with new_client(app) as anon:
        assert (await anon.get("/api/lab/flow/global?region=asia")).status_code == 401
        assert (await anon.get("/api/lab/flow/global/money?region=asia")).status_code == 401
    member = await signed_in(app, "wflow-member@example.com", plan="gold")
    assert (await member.get("/api/lab/flow/global?region=europe")).status_code == 403
    admin = await admin_with_mfa(app, "wflow-boss@example.com")
    r = await admin.get("/api/lab/flow/global?region=asia")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and r.json()["ready"] is False
    await redis.set(W.LATEST_KEY, orjson.dumps(_world_snapshot()))
    await redis.set(W.FX_KEY, orjson.dumps({"JPY": {"usd": 0.0064, "asOf": "2026-11-27T08:31+05:30"}, "HKD": {"usd": 0.1285}, "GBP": {"usd": 1.31},
                                            "DKK": {"usd": 0.155}, "SAR": {"usd": 0.2667}}))
    await redis.set(W.SHARES_KEY, orjson.dumps({"7203.T": {"shares": 11778247313.0, "asOf": "2026-09-30"}}))
    r = await admin.get("/api/lab/flow/global?region=asia")
    body = r.json()
    assert r.headers["cache-control"] == "no-store" and body["ready"] and body["region"] == "asia" and body["market"] == "world"
    assert {s["symbol"] for s in body["stocks"]} == {"7203.T", "0700.HK"} and body["stocks"][0]["symbol"] == "7203.T"   # largest market value first
    assert body["summary"]["stocks"] == 2 and body["lines"]["times"][0] < body["lines"]["times"][-1]
    assert {m["city"] for m in body["markets"]} == {"Tokyo", "Hong Kong"} and body["regions"]["asia"] == 2
    # all: the world alone until the first US snapshot, said plainly
    a = (await admin.get("/api/lab/flow/global")).json()
    assert a["ready"] and a["summary"]["stocks"] == 5 and any("US 500 joins" in n for n in a["notes"])
    m = (await admin.get("/api/lab/flow/global/money?region=europe")).json()
    assert m["ready"] and m["unit"] == "US$ million" and {s["symbol"] for s in m["stocks"]} <= {"SHEL.L", "NOVO-B.CO"} and m["in"] > 0
    assert all(s["market"] in ("London", "Copenhagen") and s["open"] is False for s in m["stocks"])
    assert not BANNED.search(json.dumps(body["notes"]) + json.dumps(body["markets"]) + json.dumps(m.get("notes", [])))
    assert (await admin.get("/api/lab/flow/global?region=moon")).json()["region"] == "all"     # an unknown region is All
    for k in (W.LATEST_KEY, W.SHARES_KEY, W.FX_KEY):
        await redis.delete(k)


# ------------------------------------------------------------------------------------------------------------------ GIFT Nifty

NSEIX = json.loads((FIX / "nseix_market_watch.json").read_text())       # NSE IX's own public market watch, 27 Nov 2026 08:21 IST
NSESTATUS = json.loads((FIX / "nse_market_status.json").read_text())    # NSE's market status (its giftnifty block), the same morning


def test_gift_nifty_from_nse_ix_the_nearest_contract_with_its_own_time_stamp():
    now = datetime(2026, 11, 27, 2, 55, tzinfo=timezone.utc)                     # 08:25 IST
    c = GC.parse_nseix(NSEIX, now)
    assert (c["key"], c["group"], c["label"], c["exchange"]) == ("giftnifty", "india", "GIFT Nifty", "NSE IX")
    assert c["symbol"] == "NIFTY 29-Dec-2026" and c["value"] == 25952.5 and c["prev"] == 25995.5 and c["change"] == -43.0 and c["changePct"] == -0.17
    assert c["asOf"] == "2026-11-27T08:21:46+05:30" and c["live"] is True and "3 min before this read" in c["delay"]
    assert (c["dayLow"], c["dayHigh"], c["volume"]) == (25948.0, 26012.5, 1153.0)
    stale = GC.parse_nseix(NSEIX, datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc))
    assert stale["live"] is False and stale["date"] == "2026-11-27"              # an old last trade is shown as the last trade, never as live
    s = GC.parse_nse_status(NSESTATUS, now)
    assert s["value"] == 25956.5 and s["change"] == -39.0 and s["prev"] == 25995.5 and s["source"].startswith("NSE (market status")
    assert GC.parse_nseix({"MBP_data_Market_Watch": []}, now) is None and GC.parse_nse_status({}, now) is None
    assert not BANNED.search(json.dumps(c))


async def test_gift_nifty_falls_back_to_nse_when_nse_ix_does_not_answer_and_names_itself():
    seen = []

    def h(req):
        seen.append((req.url.host, req.headers.get("user-agent")))
        if req.url.host == "www.nseix.com":
            return httpx.Response(503)
        return httpx.Response(200, json=NSESTATUS)
    async with httpx.AsyncClient(transport=httpx.MockTransport(h), headers={"User-Agent": "FinLit (finlitventures.com) market data"}) as c:
        got = await GC.gift_nifty(c, datetime(2026, 11, 27, 2, 55, tzinfo=timezone.utc))
    assert got["value"] == 25956.5 and [x[0] for x in seen] == ["www.nseix.com", "www.nseindia.com"]
    assert all(ua.startswith("FinLit") for _h, ua in seen)                      # an honest User-Agent, no browser name
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(403))) as c:
        assert await GC.gift_nifty(c) is None


def test_nothing_in_the_modules_reads_as_advice():
    for mod in (W, G):
        src = Path(mod.__file__).read_text()
        strings = re.findall(r'"[^"\n]*"', src) + re.findall(r'"""[\s\S]*?"""', src)
        assert [s for s in strings if BANNED.search(s)] == [], mod.__name__
    assert not BANNED.search(GC.GIFT_WHAT)
