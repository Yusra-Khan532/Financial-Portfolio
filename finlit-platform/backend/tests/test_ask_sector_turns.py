"""Task #562: FinLit AI reads Sector Pulse history and NSDL's FPI flows by sector (finlit/ask/sector_turns.py; docs/ASK-AI.md).

The failed prompt T1 of the 6 Dec head-to-head: "Which NSE sectors shifted from weak to broad-based strength during November 2026? Was the move FII-
or DII-led?". No database and no model here: the three routes answer through a fake gateway, in the shapes the site serves (/api/sector-history:
dates, groups with daily states and near-term breadth; /api/flows/sectors: finlit/flows_sectors.build; /api/flows: days). What must hold: the
month's week closes with the close before it as the baseline; each shift into broad strength with its first day and whether it came from weak;
the NSDL fortnight that holds that day with FPIs' net buying of the sector, the market-wide FII and DII figures for the same days, and the plain
statement that DII flows by sector are not published; a fortnight or week with no data carries its reason; a plan without Sector Pulse still gets
the flows and is told why the history is missing; nothing reads as advice."""
import json
import re
from datetime import date, timedelta

import pytest

from finlit.ask import pages as P, routing as R, tools as T
from finlit.ask import sector_turns as ST
from finlit.mcp.gateway import ToolError

T1 = "Which NSE sectors shifted from weak to broad-based strength during November 2026? Was the move FII- or DII-led?"
ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|recommend)\b", re.I)


def sessions(start=date(2026, 6, 8), end=date(2026, 12, 4), skip=()):
    out, d = [], start
    while d <= end:
        if d.weekday() < 5 and d not in skip:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


DIWALI = {date(2026, 11, 9) + timedelta(days=i) for i in range(5)}       # a whole week with no stored session (to see its reason)


def series(dates, *spans):
    """States from (first day, state) steps."""
    out, cur = [], None
    steps = sorted(spans)
    for d in dates:
        for when, st in steps:
            if d >= when:
                cur = st
        out.append(cur)
    return out


def history(show="sectors"):
    ds = sessions(skip=DIWALI)
    names = {"sectors": ["Healthcare", "Capital Goods", "Power", "Realty"],
             "industries": ["Pharmaceuticals & Biotechnology", "Aerospace & Defense", "Banks"]}[show]
    plans = {
        "Healthcare": [("2026-06-01", "sold_off"), ("2026-11-17", "bouncing"), ("2026-11-24", "rising")],
        "Capital Goods": [("2026-06-01", "sold_off")],
        "Power": [("2026-06-01", "no_signal"), ("2026-11-04", "rising")],
        "Realty": [("2026-06-01", "losing"), ("2026-10-20", "rising")],              # turned in October: not a November shift
        "Pharmaceuticals & Biotechnology": [("2026-06-01", "sold_off"), ("2026-11-17", "rising")],
        "Aerospace & Defense": [("2026-06-01", "no_signal"), ("2026-12-03", "rising")],
        "Banks": [("2026-06-01", "rising")],
    }
    groups = []
    for n in names:
        st = series(ds, *plans[n])
        rising = [None if s is None else (72.0 if s in ("rising", "bouncing") else 31.0) for s in st]
        groups.append({"name": n, "slug": n.lower().replace(" ", "-"), "kind": "sector" if show == "sectors" else "industry", "states": st, "rising": rising})
    return {"dates": ds, "groups": groups, "date": ds[-1]}


def sector_flows():
    def secs(hc, pw, cg):
        return [{"sector": "Healthcare", "equityNetCr": hc, "equityNetUsdMn": round(hc * 10 / 94.2, 2), "equityHoldingsCr": 421000.0, "allAssetsNetCr": hc},
                {"sector": "Power", "equityNetCr": pw, "equityNetUsdMn": round(pw * 10 / 94.2, 2), "equityHoldingsCr": 250000.0, "allAssetsNetCr": pw},
                {"sector": "Capital Goods", "equityNetCr": cg, "equityNetUsdMn": round(cg * 10 / 94.2, 2), "equityHoldingsCr": 470000.0, "allAssetsNetCr": cg}]
    return {"fortnights": [
        {"start": "2026-11-16", "end": "2026-11-30", "label": "16–30 Nov 2026", "status": "missing", "url": None,
         "reason": "NSDL had not posted the report for 16–30 Nov 2026 yet when FinLit checked on 06 Dec 2026"},
        {"start": "2026-11-01", "end": "2026-11-15", "label": "1–15 Nov 2026", "status": "ok", "url": "x", "sectors": secs(-850.0, 1200.0, -3781.0),
         "total": {"equityNetCr": -3431.0}},
        {"start": "2026-10-16", "end": "2026-10-31", "label": "16–31 Oct 2026", "status": "ok", "url": "x", "sectors": secs(-2100.0, 300.0, 500.0),
         "total": {"equityNetCr": -1300.0}},
    ], "dii": {"available": False, "reason": "Domestic institutions (DIIs) are not reported by sector by any official source."},
        "coverage": {"to": "2026-11-15"}}


def market():
    days = []
    for d in sessions(date(2026, 10, 1), date(2026, 12, 4)):
        src = "nse" if d >= "2026-11-27" else "nsdl"            # the last days still NSE provisional, as /api/flows marks them (task #564)
        days.append({"d": d, "fii": {"net": -1000.0, "src": src}, "dii": {"net": 1500.0, "src": src}})
    return {"days": days}


class Gw:
    def __init__(self, answers):
        self.answers, self.calls = answers, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.calls.append((path, dict(params or {})))
        a = self.answers.get((path, (params or {}).get("show"))) or self.answers.get(path)
        if isinstance(a, Exception):
            raise a
        if a is None:
            raise ToolError(f"{subject} was not found in FinLit's data.")
        return a


def gold(over=None):
    ans = {("/api/sector-history", "sectors"): history("sectors"), ("/api/sector-history", "industries"): history("industries"),
           "/api/flows/sectors": sector_flows(), "/api/flows": market()}
    ans.update(over or {})
    return Gw(ans)


async def run(gw, args):
    r = await T.run(gw, "get_sector_history", args)
    assert not r["error"], r["text"]
    assert len(r["text"]) <= T.RESULT_CAP + 2000
    return json.loads(r["text"])


async def test_t1_november_shifts_with_their_first_day_fortnight_flows_and_the_dii_gap():
    gw = gold()
    out = await run(gw, {"month": "2026-11"})
    d = out["data"]
    assert ("/api/sector-history", {"show": "sectors"}) in gw.calls and ("/api/flows/sectors", {}) in gw.calls and out["truncated"] is False
    assert d["window"]["label"] == "1 Nov 2026 to 30 Nov 2026"
    assert d["weekCloses"] == ["30 Oct 2026 (baseline, before the window)", "6 Nov 2026", "20 Nov 2026", "27 Nov 2026"]
    assert d["weeksWithNoSession"] == [{"week": "week of 9 Nov 2026", "reason": "no trading session of that week is in the stored history "
                                        "(a market holiday week or a gap in the nightly build)"}]
    hc = next(g for g in d["groups"] if g["name"] == "Healthcare")
    assert hc["weekly"] == "Washout (31) > Washout (31) > Thrust C (72) > Confirmed (72)"
    assert d["weakToBroadStrength"] == ["Healthcare"]                                 # Power came from Neutral; Realty turned in October
    shifts = {s["group"]: s for s in d["shiftsIntoBroadStrength"]}
    assert set(shifts) == {"Healthcare", "Power"} and shifts["Power"]["fromWeak"] is False and shifts["Power"]["lastWeakDay"] is None
    s = shifts["Healthcare"]
    assert (s["firstDay"], s["from"], s["to"], s["fromWeak"], s["lastWeakDay"]) == ("2026-11-17", "Washout", "Thrust C", True, "2026-11-16")
    assert s["stateAtWindowEnd"] == "Confirmed" and s["nearTermBreadthBefore"] == 31.0 and s["nearTermBreadthOnTheDay"] == 72.0
    # 17 Nov falls in 16-30 Nov, which NSDL has not posted: said with its reason, never a number; the fortnight before is there
    assert s["turnFortnightFpi"]["status"] == "missing" and "had not posted" in s["turnFortnightFpi"]["reason"]
    assert s["fortnightBeforeFpi"] == {"fortnight": "1–15 Nov 2026", "status": "ok", "fpiEquityNetCr": -850, "netAsPctOfFpiHoldings": -0.2}
    p = shifts["Power"]
    assert p["firstDay"] == "2026-11-04" and p["turnFortnightFpi"]["fpiEquityNetCr"] == 1200.0 and p["turnFortnightFpi"]["netAsPctOfFpiHoldings"] == 0.48
    early = d["marketWideByFortnight"]["1–15 Nov 2026"]
    assert {k: early[k] for k in ("sessions", "from", "to", "fiiNetCr", "diiNetCr")} == {"sessions": 10, "from": "2026-11-02", "to": "2026-11-13",
                                                                                         "fiiNetCr": -10000, "diiNetCr": 15000}
    assert "10 sessions" in early["basis"] and "trade dates" in early["basis"] and "cash market" in early["basis"] and "10 from NSDL" in early["basis"]
    late = d["marketWideByFortnight"]["16–30 Nov 2026"]                      # mixed sources: the total's label counts each (task #564's basis_text)
    assert "2 from NSE" in late["basis"] and "9 from NSDL" in late["basis"]
    assert "all routes" in d["fpiBasis"] and "fortnight's dates" in d["fpiBasis"]
    assert list(d["marketWideByFortnight"]) == ["16–31 Oct 2026", "1–15 Nov 2026", "16–30 Nov 2026"]
    assert "DII buying by sector is not published" in d["unexplained"] and "cannot be split by sector" in d["unexplained"]
    assert d["diiBySector"]["available"] is False and "not reported by sector" in d["diiBySector"]["reason"]
    fl = {f["fortnight"]: f for f in d["fpiFlowsBySector"]}
    assert list(fl) == ["16–31 Oct 2026", "1–15 Nov 2026", "16–30 Nov 2026"] and fl["16–30 Nov 2026"]["reason"]
    assert fl["1–15 Nov 2026"]["fpiEquityNetCrBySector"]["Capital Goods"] == -3781 and fl["1–15 Nov 2026"]["allSectorsFpiEquityNetCr"] == -3431.0
    assert any("never call it DII-led by sector" in n for n in out["notes"]) and out["asOf"] == "2026-12-04"
    assert not ADVICE.search(json.dumps(d)), ADVICE.search(json.dumps(d))


async def test_the_default_window_is_the_last_eight_weeks_and_one_group_by_name():
    d = (await run(gold(), {}))["data"]
    assert d["window"]["to"] == "2026-12-04" and len(d["weekCloses"]) == 8           # 8 weeks, one with no session, plus the baseline
    one = (await run(gold(), {"slug": "health care", "start": "2026-11-01", "end": "2026-11-30"}))["data"]
    assert [g["name"] for g in one["groups"]] == ["Healthcare"] and one["weakToBroadStrength"] == ["Healthcare"]
    many = (await run(gold(), {"slug": "zz"}))["data"]
    assert many["found"] is False and "Healthcare" in many["groups"]


async def test_the_industries_view_reads_its_sectors_flows():
    d = (await run(gold(), {"show": "industries", "month": "2026-11"}))["data"]
    s = {x["group"]: x for x in d["shiftsIntoBroadStrength"]}
    assert set(s) == {"Pharmaceuticals & Biotechnology"} and s["Pharmaceuticals & Biotechnology"]["nsdlSector"] == "Healthcare"
    dec = (await run(gold(), {"show": "industries", "start": "2026-12-01", "end": "2026-12-04"}))["data"]
    assert [x["group"] for x in dec["shiftsIntoBroadStrength"]] == ["Aerospace & Defense"]          # N3: Confirmed on 3 Dec
    assert dec["shiftsIntoBroadStrength"][0]["firstDay"] == "2026-12-03" and dec["shiftsIntoBroadStrength"][0]["nsdlSector"] == "Capital Goods"


async def test_a_plan_without_sector_pulse_still_gets_the_flows_and_is_told_why():
    locked = ToolError("Sector Pulse and Sector Rotation are part of the Gold and Platinum plans.")
    gw = gold({("/api/sector-history", "sectors"): locked, ("/api/sector-history", "industries"): locked})
    out = await run(gw, {"month": "2026-11"})
    d = out["data"]
    assert d["sectorHistory"] == {"available": False, "reason": "Sector Pulse and Sector Rotation are part of the Gold and Platinum plans."}
    assert ("/api/sector-history", {"show": "industries"}) not in gw.calls                 # a plan refusal is not retried in the other view
    assert d["fpiFlowsBySector"][1]["sectors"]["Healthcare"] == -850.0 and d["diiBySector"]["available"] is False


async def test_missing_flows_never_break_the_history():
    gw = gold({"/api/flows/sectors": ToolError("NSDL's fortnightly FPI flows by sector was not found in FinLit's data."), "/api/flows": ToolError("down")})
    d = (await run(gw, {"month": "2026-11"}))["data"]
    s = next(x for x in d["shiftsIntoBroadStrength"] if x["group"] == "Healthcare")
    assert s["turnFortnightFpi"]["status"] == "missing" and d["marketWideByFortnight"]["status"] == "missing"
    assert d["fpiFlowsBySector"][0]["status"] == "missing" and "not found" in d["fpiFlowsBySector"][0]["reason"]


async def test_bad_dates_are_refused_in_plain_words():
    r = await T.run(gold(), "get_sector_history", {"month": "2026-13"})
    assert r["error"] and "month" in r["text"]
    r = await T.run(gold(), "get_sector_history", {"month": "Nov-26"})
    assert r["error"] and "format" in r["text"]


def test_t1_is_routed_to_the_sector_tools_with_the_history_and_links_the_pages():
    assert R.classify(T1) == ["sectors"]
    assert "get_sector_history" in R.note(["sectors"]) and "get_sector_history" in R.note(["sector:pharma"])
    assert P.page_links([("get_sector_history", {})]) == [{"to": "/sectors?show=sectors", "label": "Sector Pulse"}, {"to": "/fii-dii", "label": "FII & DII flows"}]
    assert T.label("get_sector_history", {}) == "Reading Sector Pulse history and sector flows"
    names = [x["name"] for x in T.definitions()]
    assert names[names.index("get_sector_rotation") + 1] == "get_sector_history"


@pytest.mark.parametrize("q", ["which industries turned to Confirmed last month", "which sectors improved in October", "sector flows by FPIs"])
def test_history_questions_reach_the_sector_tools(q):
    kinds = R.classify(q)
    assert "sectors" in kinds or any(k.startswith("sector:") for k in kinds)
