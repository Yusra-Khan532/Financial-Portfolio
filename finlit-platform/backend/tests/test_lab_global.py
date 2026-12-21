"""Trading Lab > Global cues (lab/global_cues.py): public-domain FRED series stored by the global-cues job, the international ETFs on NSE and
India VIX read live, USD/INR from the macro store. Facts only; never an index level (those are licensed by the index owners)."""
import asyncio
from datetime import date
from pathlib import Path

import httpx
import pytest

from finlit.lab import global_cues as G
from finlit.world import series as S
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_lab_access import admin_with_mfa

pg = pytest.mark.integration


def test_fred_csv_skips_blank_days_and_never_fills_them():
    assert G.parse_csv("observation_date,DGS10\n2026-11-20,4.41\n2026-11-21,.\n2026-11-24,4.38\n2026-11-25,\n") == {date(2026, 11, 20): 4.41, date(2026, 11, 24): 4.38}


def test_a_rate_changes_in_points_and_a_price_also_in_per_cent():
    pts = {date(2026, 11, 20): 4.41, date(2026, 11, 24): 4.33}
    c = G.cue("us10y", "US 10y", "%", "rates", "w", "Fed", "u", pts, bp=True)
    assert (c["value"], c["prev"], c["change"], c["changePct"], c["date"], c["prevDate"]) == (4.33, 4.41, -0.08, None, "2026-11-24", "2026-11-20")
    o = G.cue("brent", "Brent", "US$/bbl", "oil", "w", "EIA", "u", {date(2026, 11, 20): 80.0, date(2026, 11, 24): 82.0})
    assert o["change"] == 2.0 and o["changePct"] == 2.5 and (o["yearLow"], o["yearHigh"]) == (80.0, 82.0)
    assert G.cue("x", "x", "%", "rates", "w", "s", "u", {}) is None


def test_a_yahoo_chart_answer_becomes_a_cue_against_the_previous_session():
    import json
    from pathlib import Path
    body = json.loads((Path(__file__).parent / "fixtures/global/yahoo_gspc.json").read_text())   # a real answer of 26 Nov 2026, trimmed
    c = G.parse_chart("^GSPC", body)
    assert (c["key"], c["group"], c["value"]) == ("sp500", "us", 7182.78)
    assert c["prev"] == 7201.0898 and c["change"] == round(7182.78 - 7201.0898, 4) and c["changePct"] == round((7182.78 - 7201.0898) / 7201.0898 * 100, 2)
    assert c["date"] == "2026-11-25" and c["spark"][-1] == ["2026-11-25", 7182.7798] and len(c["spark"]) == 8
    assert (c["yearLow"], c["yearHigh"], c["dayLow"], c["dayHigh"]) == (6316.91, 7844.52, 6970.11, 7199.31)
    assert G.parse_chart("^GSPC", {"chart": {"result": None}}) is None
    assert G.parse_chart("^GSPC", {"chart": {"result": [{"meta": {"regularMarketPrice": None}}]}}) is None


async def test_yahoo_symbols_that_do_not_answer_are_named_and_left_out():
    import json
    from pathlib import Path
    body = json.loads((Path(__file__).parent / "fixtures/global/yahoo_gspc.json").read_text())

    def h(req):
        return httpx.Response(200, json=body) if req.url.path.endswith("%5EGSPC") or req.url.path.endswith("^GSPC") else httpx.Response(404)
    async with httpx.AsyncClient(transport=httpx.MockTransport(h)) as c:
        items, missing = await G.yahoo_cues(c)
    assert [i["key"] for i in items] == ["sp500"] and "Nikkei 225" in missing and len(missing) == len(G.YAHOO) - 1


def test_live_cues_read_the_etfs_and_india_vix_from_one_quote_answer():
    ids = {s: fb for s, (_l, _w, fb) in G.ETFS.items()}
    data = {"NSE_EQ": {"22739": {"last_price": 231.5, "net_change": 2.5, "ohlc": {"open": 230, "high": 232, "low": 229, "close": 229.0}}},
            "IDX_I": {"21": {"last_price": 13.2, "net_change": -0.4, "ohlc": {"close": 13.6}}}}
    got = {c["key"]: c for c in G.live_cues(data, ids)}
    assert set(got) == {"mon100", "indiavix"}                                  # an ETF with no quote is left out, never shown as 0
    assert got["mon100"]["value"] == 231.5 and got["mon100"]["changePct"] == round(2.5 / 229 * 100, 2) and got["mon100"]["group"] == "etf"
    assert "rupees" in got["mon100"]["what"] and got["indiavix"]["change"] == -0.4


FIX = Path(__file__).parent / "fixtures/global"


def _fix(name: str) -> str:
    return (FIX / name).read_text()


def test_the_treasury_yield_curve_csv_is_read_by_column_name_and_blanks_are_skipped():
    cols = G.parse_treasury(_fix("treasury_yield_curve_2026.csv"))            # a real answer of 28 Nov 2026, trimmed to its first rows
    assert cols["10 Yr"][date(2026, 11, 27)] == 4.94 and cols["2 Yr"][date(2026, 11, 27)] == 4.69
    assert cols["10 Yr"][date(2026, 11, 17)] == 5.10 and len(cols["10 Yr"]) == 8
    old = G.parse_treasury(_fix("treasury_yield_curve_2025.csv"))             # 2025: the 1.5 Month column was still blank in January
    assert date(2025, 1, 3) not in old["1.5 Month"] and old["10 Yr"][date(2025, 1, 3)] == 4.60 and old["2 Yr"][date(2025, 12, 31)] == 3.47
    assert G.parse_treasury("<html>not a csv</html>") == {} and G.parse_treasury("") == {}
    new = G.parse_treasury(_fix("treasury_par_yield_curve_rates_2026.csv"))   # the yearly file its TextView page reads since Dec 2026 (3 Dec 2026)
    assert new["10 Yr"][date(2026, 12, 2)] == 5.07 and new["2 Yr"][date(2026, 11, 27)] == 4.69 and new["10 Yr"][date(2026, 10, 27)] == 4.99


def test_the_board_h15_file_gives_both_yields_and_no_data_days_are_skipped():
    cols = G.parse_frb(_fix("frb_h15_tcm.csv"))   # H.15 "Treasury Constant Maturities" package, a real answer of 3 Dec 2026, trimmed to a few weeks
    ten, two = cols[G.OWN["us10y"][1]], cols[G.OWN["us2y"][1]]
    assert (G.OWN["us10y"][1], G.OWN["us2y"][1]) == ("RIFLGFCY10_N.B", "RIFLGFCY02_N.B")
    assert ten[date(2026, 12, 1)] == 5.06 and two[date(2026, 12, 1)] == 4.84 and ten[date(2026, 11, 27)] == 4.94 and two[date(2026, 11, 27)] == 4.69
    assert ten[date(2025, 9, 24)] == 4.16 and two[date(2025, 12, 31)] == 3.47
    for holiday in (date(2026, 11, 26), date(2026, 11, 11), date(2026, 1, 1), date(2025, 12, 25)):   # "ND": no yield published, none stored
        assert holiday not in ten and holiday not in two
    assert all(d.weekday() < 5 for d in ten) and len(cols) == 11                # all eleven maturities, read by series name
    # the same numbers as the Treasury's own par yield curve on the days both files have (the H.15 yields are the Treasury's)
    tsy = G.parse_treasury(_fix("treasury_yield_curve_2026.csv"))
    both = [d for d in tsy["10 Yr"] if d in ten]
    assert both and all(ten[d] == tsy["10 Yr"][d] and two[d] == tsy["2 Yr"][d] for d in both)


def test_the_board_url_carries_each_packages_own_release():
    first, last = date(2025, 9, 24), date(2026, 11, 28)
    assert G.frb_url("h15_tcm", first, last) == ("https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series=bf17364827e38702b42a58cf8eaa3f78"
                                                 "&lastobs=&from=09/24/2025&to=11/28/2026&filetype=csv&label=include&layout=seriescolumn&type=package")
    assert "?rel=H10&series=122e3bcb627e8e53f1bf72a1a09cfb81&" in G.frb_url("h10_indexes", first, last)
    assert "?rel=H10&series=60f32914ab61dfab590e0e470153e3ae&" in G.frb_url("h10_rates", first, last)


def test_the_new_york_fed_effr_answer_is_one_rate_a_business_day():
    import json
    pts = G.parse_nyfed(json.loads(_fix("nyfed_effr.json")))                  # a real answer of 28 Nov 2026
    assert pts[date(2026, 11, 25)] == 3.88 and date(2026, 11, 22) not in pts  # a Sunday: no rate published, none stored
    assert all(d.weekday() < 5 for d in pts)
    assert G.parse_nyfed({"refRates": [{"effectiveDate": "2026-11-25", "type": "SOFR", "percentRate": 3.9}]}) == {}
    assert G.parse_nyfed([]) == {} and G.parse_nyfed(None) == {}


def test_the_board_h10_files_are_read_by_series_name_and_no_data_days_are_skipped():
    idx = G.parse_frb(_fix("frb_h10_indexes.csv"))                            # the Board's preformatted H.10 packages, real answers of 28 Nov 2026
    assert idx["JRXWTFB_N.B"][date(2026, 11, 20)] == 123.5978 and date(2026, 11, 11) not in idx["JRXWTFB_N.B"]   # 11 Nov: "ND", a US holiday
    rates = G.parse_frb(_fix("frb_h10_rates.csv"))
    assert rates["RXI$US_N.B.EU"][date(2026, 11, 20)] == 1.0981 and rates["RXI_N.B.JA"][date(2026, 11, 20)] == 158.76
    assert rates["RXI_N.B.CH"][date(2026, 11, 13)] == 6.671 and date(2025, 9, 1) not in rates["RXI_N.B.CH"]
    assert G.parse_frb("") == {} and G.parse_frb("<html></html>") == {}


def test_the_eia_spot_price_page_gives_each_weekday_and_its_release_date():
    pts, released = G.parse_eia(_fix("eia_rbrted.htm"))                       # EIA's Brent history page of 28 Nov 2026, trimmed to a few weeks
    assert released == date(2026, 11, 25)
    assert pts[date(2026, 11, 24)] == 91.8 and pts[date(2026, 11, 23)] == 91.2 and date(2026, 11, 25) not in pts
    assert pts[date(2025, 12, 29)] == 63.1 and pts[date(2026, 1, 2)] == 61.98 and date(2026, 1, 1) not in pts   # the week runs into the new year
    assert G.parse_eia("<html>nothing</html>") == ({}, None)


# ------------------------------------------------------------------ the job (no network: every publisher is a MockTransport handler)
class _Conn:
    def __init__(self, db):
        self.db = db

    async def fetchrow(self, _sql, series):
        pts = self.db["points"].get(series) or {}
        return {"n": len(pts), "first": min(pts) if pts else None}

    async def executemany(self, _sql, rows):
        for series, d, v in rows:
            self.db["points"].setdefault(series, {})[d] = v

    async def fetchval(self, _sql, key):
        return self.db["meta"].get(key)

    async def execute(self, _sql, key, body):
        self.db["meta"][key] = body


class _Store:
    """Just what refresh() touches: macro_points (series, d, v) and macro_meta, in memory, so these tests share no data with any other."""

    def __init__(self):
        self.db = {"points": {}, "meta": {}}
        db = self.db

        class _Pool:
            def acquire(self):
                class _Ctx:
                    async def __aenter__(self):
                        return _Conn(db)

                    async def __aexit__(self, *a):
                        return False
                return _Ctx()
        self.pool = _Pool()


TODAY = date(2026, 11, 28)
FRED_CSV = {fid: f"observation_date,{fid}\n2026-11-24,1.5\n2026-11-25,1.6\n" for fid, *_r in G.FRED.values()}


def _frb_answer(req: httpx.Request) -> httpx.Response:
    """The Board's saved answer for the package asked (by its id in the URL)."""
    url = str(req.url)
    name = next(n for n, (_rel, pid) in G.FRB_PACKAGES.items() if pid in url)
    return httpx.Response(200, text=_fix({"h10_indexes": "frb_h10_indexes.csv", "h10_rates": "frb_h10_rates.csv", "h15_tcm": "frb_h15_tcm.csv"}[name]))


def _package(req: httpx.Request, name: str) -> bool:
    return G.FRB_PACKAGES[name][1] in str(req.url)


def _publishers(calls, **override):
    """A handler answering like each real publisher (the saved samples), FRED from FRED_CSV; `override[name]` replaces one publisher."""
    async def h(req: httpx.Request):
        host, path = req.url.host, req.url.path
        name = ("treasury" if host == "home.treasury.gov" else "nyfed" if host == "markets.newyorkfed.org" else
                "frb" if host == "www.federalreserve.gov" else "eia" if host == "www.eia.gov" else "fred" if host == "fred.stlouisfed.org" else host)
        calls.append((name, str(req.url)))
        if name in override:
            return await override[name](req)
        if name == "treasury":
            return httpx.Response(200, text=_fix("treasury_par_yield_curve_rates_2026.csv" if path.endswith("-2026.csv") else "treasury_yield_curve_2025.csv"))
        if name == "nyfed":
            return httpx.Response(200, text=_fix("nyfed_effr.json"))
        if name == "frb":
            return _frb_answer(req)
        if name == "eia":
            return httpx.Response(200, text=_fix("eia_rbrted.htm"))
        if name == "fred":
            return httpx.Response(200, text=FRED_CSV[req.url.params["id"]])
        return httpx.Response(404)
    return h


async def _hang(_req):
    await asyncio.sleep(60)
    return httpx.Response(200)


async def _run(st, calls, **kw):
    handlers = {k: v for k, v in kw.items() if k in ("treasury", "nyfed", "frb", "eia", "fred")}
    args = {k: v for k, v in kw.items() if k not in handlers}
    async with httpx.AsyncClient(transport=httpx.MockTransport(_publishers(calls, **handlers))) as c:
        return await G.refresh(st, client=c, today=TODAY, **args)


async def test_every_series_comes_from_its_own_publisher_and_fred_is_not_asked():
    st, calls = _Store(), []
    out = await _run(st, calls)
    assert out["status"] == "ok" and out["failed"] == {} and set(out["series"]) == set(G.FRED)
    assert not [c for c in calls if c[0] in ("fred", "treasury")]              # the Board gave the yields: neither fallback is asked
    assert out["from"]["us10y"] == out["from"]["us2y"] == "Federal Reserve Board (H.15)"
    assert out["from"]["fedfunds"] == "Federal Reserve Bank of New York (EFFR)"
    assert out["from"]["dxy"] == "Federal Reserve Board (H.10)" and out["from"]["brent"] == "U.S. EIA, release of 25 Nov 2026"
    pts = st.db["points"]
    assert set(pts) == set(G.SERIES.values())                                  # the same stored keys as before (glob.<FRED id>)
    assert pts["glob.dgs10"][date(2026, 11, 27)] == 4.94 and pts["glob.dgs2"][date(2025, 12, 31)] == 3.47   # about 14 months, first run
    assert date(2026, 11, 26) not in pts["glob.dgs10"] and date(2026, 12, 1) not in pts["glob.dgs10"]     # a holiday; a day after "today"
    assert pts["glob.dff"][date(2026, 11, 25)] == 3.88 and pts["glob.dtwexbgs"][date(2026, 11, 20)] == 123.5978
    assert pts["glob.dexuseu"][date(2026, 11, 20)] == 1.0981 and pts["glob.dcoilbrenteu"][date(2026, 11, 24)] == 91.8
    assert out["latest"]["us10y"] == "2026-11-27"
    meta = st.db["meta"][G.SOURCES_META]
    meta = meta if isinstance(meta, dict) else __import__("json").loads(meta)
    assert meta["fedfunds"]["via"] == "nyfed" and meta["us10y"]["via"] == "frb_h15" and meta["us10y"]["sourceUrl"] == "https://www.federalreserve.gov/releases/h15/"
    assert "fallbackBecause" not in meta["us10y"] and meta["dxy"]["sourceUrl"] == "https://www.federalreserve.gov/releases/h10/current/"
    assert meta["brent"]["sourceUrl"] == "https://www.eia.gov/dnav/pet/hist/RBRTEd.htm"
    frb = [u for n, u in calls if n == "frb"]
    assert len(frb) == 3 and all("from=09/24/2025&to=11/28/2026" in u for u in frb)   # the slashes as they are: an encoded %2F gives an empty file
    assert sorted(httpx.URL(u).params["rel"] for u in frb) == ["H10", "H10", "H15"]


async def test_the_treasury_gives_the_yields_when_the_board_does_not_and_fred_is_not_asked():
    async def h15_down(req):
        return httpx.Response(500) if _package(req, "h15_tcm") else _frb_answer(req)
    st, calls = _Store(), []
    out = await _run(st, calls, frb=h15_down)
    assert out["status"] == "ok" and out["failed"] == {} and not [c for c in calls if c[0] == "fred"]
    assert out["from"]["us10y"] == out["from"]["us2y"] == "U.S. Treasury (daily par yield curve)" and out["from"]["dxy"] == "Federal Reserve Board (H.10)"
    tsy = [u for n, u in calls if n == "treasury"]
    assert len(tsy) == 2 and tsy[0].endswith("/daily-treasury-rate-archives/par-yield-curve-rates-2026.csv")   # newest year first
    assert st.db["points"]["glob.dgs10"][date(2026, 11, 27)] == 4.94 and st.db["points"]["glob.dgs2"][date(2025, 12, 31)] == 3.47
    meta = st.db["meta"][G.SOURCES_META]
    meta = meta if isinstance(meta, dict) else __import__("json").loads(meta)
    assert meta["us10y"]["via"] == "treasury" and meta["us10y"]["sourceUrl"].startswith("https://home.treasury.gov/")
    assert meta["us10y"]["fallbackBecause"] == "Federal Reserve Board (H.15): answered HTTP 500"


async def test_fred_is_asked_for_the_yields_only_when_neither_the_board_nor_the_treasury_gives_them(monkeypatch):
    monkeypatch.setattr(S, "FRB_RETRY_S", 0.0)          # the fetchers live in world/series.py (Part 1)

    async def h15_empty(req):     # the Board still building the file at the last try
        return httpx.Response(200, text="") if _package(req, "h15_tcm") else _frb_answer(req)

    async def gone(_req):         # the Treasury's old CSV and XML on 3 Dec 2026
        return httpx.Response(404)
    st, calls = _Store(), []
    out = await _run(st, calls, frb=h15_empty, treasury=gone)
    assert out["status"] == "ok" and out["failed"] == {}
    assert sorted(httpx.URL(u).params["id"] for n, u in calls if n == "fred") == ["DGS10", "DGS2"]   # FRED for the two yields only
    assert out["from"]["us10y"] == "Federal Reserve (H.15) via FRED" and out["from"]["dxy"] == "Federal Reserve Board (H.10)"
    assert len([u for n, u in calls if n == "frb" and _package(httpx.Request("GET", u), "h15_tcm")]) == G.FRB_TRIES
    meta = st.db["meta"][G.SOURCES_META]
    meta = meta if isinstance(meta, dict) else __import__("json").loads(meta)
    assert meta["us2y"]["fallbackBecause"] == (f"Federal Reserve Board (H.15): answered with an empty file {G.FRB_TRIES} times; "
                                              "U.S. Treasury (daily par yield curve): answered HTTP 404")


async def test_a_publisher_that_hangs_is_given_up_and_the_run_still_ends_well_inside_its_deadline():
    import time
    st, calls = _Store(), []
    t0 = time.monotonic()
    out = await _run(st, calls, frb=_hang, treasury=_hang, fred=_hang, request_s=0.3, max_minutes=0.2)
    took = time.monotonic() - t0
    assert took < 6.0, took                                                    # well inside the run's 12 s deadline, the hangs are 60 s each
    # "0.3 s a round, never 0.3 s a request" is proven by the call counts below (was took < 2.0 on the wall clock) (CI, 21 Dec 2026: the limit sits far between the time the cut-off takes and the hang, so a busy runner cannot fail it while a run that waits still does)
    assert len([c for c in calls if c[0] == "frb"]) == 2                       # H.15 once, H.10 once: its second package is not asked
    assert len([c for c in calls if c[0] == "treasury"]) == 1                  # its other year file is not asked once it did not answer
    assert len([c for c in calls if c[0] == "fred"]) == 1                      # FRED: asked for us10y, not again for the others
    board = {"us10y", "us2y", "dxy", "eurusd", "usdjpy", "usdcny"}
    assert out["status"] == "ok" and set(out["failed"]) == board and len(out["series"]) == len(G.FRED) - len(board)
    assert out["failed"]["us10y"] == ("US 10-year Treasury yield: Federal Reserve Board (H.15): no answer within 0.3 s; "
                                      "U.S. Treasury (daily par yield curve): no answer within 0.3 s; FRED: no answer within 0.3 s")
    assert out["failed"]["us2y"] == ("US 2-year Treasury yield: Federal Reserve Board (H.15): no answer within 0.3 s; "
                                     "U.S. Treasury (daily par yield curve): no answer within 0.3 s; "
                                     "FRED: not asked, it did not answer an earlier request (no answer within 0.3 s)")
    assert out["failed"]["eurusd"] == ("Euro: Federal Reserve Board (H.10): not asked, it did not answer an earlier request (no answer within 0.3 s); "
                                       "FRED: not asked, it did not answer an earlier request (no answer within 0.3 s)")
    assert "glob.dgs10" not in st.db["points"]                              # nothing filled in for what did not come


async def test_the_run_stops_asking_at_its_own_deadline_and_saves_what_came():
    import time

    async def slow(req):
        await asyncio.sleep(0.8)
        return httpx.Response(200, text=_fix("eia_rbrted.htm"))
    st, calls = _Store(), []
    t0 = time.monotonic()
    out = await _run(st, calls, eia=slow, fred=_hang, request_s=30, max_minutes=1.6 / 60)   # a 1.6-second deadline for the whole run
    assert time.monotonic() - t0 < 15                                       # the 1.6 s deadline ended it, not the 30 s request limit
    # (was request_s=5 and < 2.5 s) (CI, 21 Dec 2026: the limit sits far between the time the cut-off takes and the hang, so a busy runner cannot fail it while a run that waits still does)
    assert out["status"] == "ok" and "us10y" in out["series"] and "brent" in out["series"]     # Brent came (0.8 s) and is saved
    assert out["failed"]["wti"] == "WTI crude: U.S. EIA: not asked: the run's deadline was reached; FRED: not asked: the run's deadline was reached"
    assert not [c for c in calls if c[0] == "fred"]


async def test_a_partial_answer_saves_what_came_and_lists_the_rest_with_the_reason():
    async def rates_down(req):
        if _package(req, "h10_rates"):
            return httpx.Response(500)
        return _frb_answer(req)

    async def fred_some(req):
        fid = req.url.params["id"]
        return httpx.Response(200, text=FRED_CSV[fid]) if fid == "DEXUSEU" else httpx.Response(500)
    st, calls = _Store(), []
    out = await _run(st, calls, frb=rates_down, fred=fred_some)
    assert out["status"] == "ok"
    assert out["from"]["dxy"] == "Federal Reserve Board (H.10)" and out["from"]["eurusd"] == "Federal Reserve (H.10) via FRED"
    assert set(out["failed"]) == {"usdjpy", "usdcny"}
    assert out["failed"]["usdjpy"] == "Japanese yen: Federal Reserve Board (H.10): answered HTTP 500; FRED: answered HTTP 500"
    assert st.db["points"]["glob.dexuseu"] == {date(2026, 11, 24): 1.5, date(2026, 11, 25): 1.6}
    assert "glob.dexjpus" not in st.db["points"]
    # FRED only for the three series the Board did not give; an HTTP error is not "not answering", so FRED's other series are still asked
    assert sorted(httpx.URL(u).params["id"] for n, u in calls if n == "fred") == ["DEXCHUS", "DEXJPUS", "DEXUSEU"]


async def test_nothing_saved_is_a_failed_run_with_every_reason():
    st, calls = _Store(), []
    down = {n: _hang for n in ("treasury", "nyfed", "frb", "eia", "fred")}
    out = await _run(st, calls, request_s=0.2, max_minutes=0.2, **down)
    assert out["status"] == "failed" and out["series"] == {} and len(out["failed"]) == len(G.FRED)
    assert "no publisher and not FRED answered" in out["error"] and st.db["points"] == {}


async def test_the_board_is_asked_again_while_it_builds_a_new_file(monkeypatch):
    monkeypatch.setattr(S, "FRB_RETRY_S", 0.0)          # the fetchers live in world/series.py (Part 1)
    seen = {"n": 0}

    async def builds(req):
        seen["n"] += 1
        if seen["n"] <= 2:
            return httpx.Response(200, text="", headers={"content-type": "text/html"})
        return _frb_answer(req)
    st, calls = _Store(), []
    out = await _run(st, calls, frb=builds)
    assert out["failed"] == {} and out["from"]["dxy"] == "Federal Reserve Board (H.10)" and out["from"]["us10y"] == "Federal Reserve Board (H.15)"
    assert not [c for c in calls if c[0] in ("fred", "treasury")]


async def test_a_series_with_a_year_stored_asks_only_the_last_45_days():
    st, calls = _Store(), []
    for s in G.SERIES.values():
        st.db["points"][s] = {date(2025, 6, 2): 1.0, date(2026, 11, 20): 1.0}
    await _run(st, calls)
    assert all("from=10/14/2026&to=11/28/2026" in u for n, u in calls if n == "frb") and not [c for c in calls if c[0] == "treasury"]
    assert any("startDate=2026-10-14" in u for n, u in calls if n == "nyfed")

    async def h15_down(req):
        return httpx.Response(500) if _package(req, "h15_tcm") else _frb_answer(req)
    calls = []
    await _run(st, calls, frb=h15_down)
    tsy = [u for n, u in calls if n == "treasury"]
    assert len(tsy) == 1 and tsy[0].endswith("-2026.csv")                     # the Treasury: one year file, not two


def test_the_job_has_its_own_deadline_three_minutes_under_its_limit():
    from finlit.jobs.registry import build_jobs, limit_policy
    from finlit.worker import build_parser
    job = next(j for j in build_jobs({}) if j.name == "global-cues")
    assert job.args == ("refresh-global-cues", "--max-minutes", "2") and job.max_runtime_min == 5
    assert limit_policy(job).startswith("deadline:")
    assert build_parser().parse_args(list(job.args)).max_minutes == 2.0
    assert G.REQUEST_S == 15.0 and G.DEADLINE_MIN == 2.0


def test_no_advice_words_in_the_job_and_page_strings():
    import re
    text = " ".join([G.__doc__ or "", G.NYFED_NOTICE, *G.PUBLISHER.values(), *(v[4] for v in G.FRED.values())]).lower()
    text = text.replace("noon buying rate", "")          # the Federal Reserve's own name for its New York exchange rates (H.10), not advice
    for w in ("buy", "sell", "hold ", "target", "best", "top pick", "recommend", "forecast", "likely", "will rise", "will fall", "bullish", "bearish", "signal"):
        assert not re.search(r"\b" + re.escape(w), text), w


@pg
async def test_the_route_is_for_lab_members_and_shows_the_stored_series(app, monkeypatch):  # noqa: F811
    member = await signed_in(app, "global-member@example.com", plan="gold")
    assert (await member.get("/api/lab/global")).status_code == 403
    from finlit.macro import save_points, set_meta
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM macro_points WHERE series LIKE 'glob.%' OR series = 'usdinr_d'")   # only this test's rows, whatever ran before
        await conn.execute("DELETE FROM macro_meta WHERE key = $1", G.SOURCES_META)
        await set_meta(conn, G.SOURCES_META, {"us10y": G._source_of("us10y", "frb_h15", 2026), "us2y": G._source_of("us2y", "frb_h15", 2026),
                                              "fedfunds": G._source_of("fedfunds", "nyfed", 2026)})
        await save_points(conn, "glob.dff", {date(2026, 11, 24): 3.88, date(2026, 11, 25): 3.88})
        await save_points(conn, "glob.dexuseu", {date(2026, 11, 19): 1.0981, date(2026, 11, 20): 1.0981})
        await save_points(conn, "glob.dgs10", {date(2026, 11, 20): 4.41, date(2026, 11, 24): 4.33})
        await save_points(conn, "glob.dgs2", {date(2026, 11, 20): 4.0, date(2026, 11, 24): 3.9})
        await save_points(conn, "usdinr_d", {date(2026, 11, 24): 84.1, date(2026, 11, 25): 84.3})

    async def no_dhan(*_a, **_k):
        raise RuntimeError("Dhan off")
    import finlit.options as O
    monkeypatch.setattr(O, "_ask", no_dhan)

    async def no_yahoo(_app):
        return [], ["S&P 500"]
    monkeypatch.setattr(G, "_yahoo", no_yahoo)
    admin = await admin_with_mfa(app, "global-boss@example.com")
    body = (await admin.get("/api/lab/global")).json()
    groups = {g["key"]: {i["key"]: i for i in g["items"]} for g in body["groups"]}
    assert groups["rates"]["us10y"]["change"] == -0.08 and groups["rates"]["spread"]["value"] == 0.43
    assert groups["india"]["usdinr"]["value"] == 84.3
    r = groups["rates"]
    assert r["us10y"]["source"] == "Federal Reserve Board (H.15)" and r["us10y"]["sourceUrl"] == "https://www.federalreserve.gov/releases/h15/"
    assert r["spread"]["source"] == "Worked out from Federal Reserve Board (H.15)" and r["us2y"]["source"] == "Federal Reserve Board (H.15)"
    assert r["fedfunds"]["source"] == "Federal Reserve Bank of New York (EFFR)" and "Terms of Use posted at newyorkfed.org" in r["fedfunds"]["notice"]
    assert "notice" not in r["us10y"]
    eur = groups["fx"]["eurusd"]                                               # no source recorded yet (stored before this version): FRED's copy
    assert eur["source"] == "Federal Reserve (H.10) via FRED" and eur["sourceUrl"] == "https://fred.stlouisfed.org/series/DEXUSEU"
    assert "etf" not in groups and body["notes"] == ["Live ETF prices could not be read right now; they come back by themselves.",
                                                     "Not answering right now: S&P 500. They come back by themselves."]
