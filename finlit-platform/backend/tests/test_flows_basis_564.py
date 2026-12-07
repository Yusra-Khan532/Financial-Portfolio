"""Task #564: every FII/DII figure says where it comes from and every total what it sums; NSDL's figures are filed under the session their trades were
made, so a month that mixes NSE's provisional report and NSDL's never counts a session twice or skips one; the monthly check against NSE.

November 2026, as checked on 6 Dec 2026: FinLit's page summed 20 sessions to FII +1,36,451.24 / DII -67,946.65 crore. 18 of them were NSE's provisional
report (trade date); 25 and 26 Nov kept NSDL's figure under NSDL's own date. NSDL dates a figure by the day it was reported, which holds the previous
session's trades (NSDL's figure for each day matches NSE's for the session before, below), so 23 Nov was counted twice (NSE's 23 Nov and NSDL's 25 Nov
report) and 26 Nov's trades (in NSDL's 27 Nov report, which NSE's 27 Nov figure replaced) were missing. Filed by trade date, November is FII
+1,35,911.86 crore, 27.86 crore from NSE's published +1,35,884; the rest of the DII difference is NSDL's compilation for the two sessions NSE refused us."""
from datetime import date

import httpx
import pytest

from finlit import flows
from finlit.mcp import tools as mcp_tools
from test_flows import client, fake_sites, fstore, nifty  # noqa: F401  (fixtures)

D = date
NSE_NOV = {   # trade date: (FII net, DII net), NSE's provisional report as FinLit stored it
    "11-02": (3114.68, -392.2), "11-03": (6836.81, -3678.85), "11-04": (7284.03, -3712.23), "11-05": (14974.68, -10444.54), "11-06": (13749.82, -5968.7),
    "11-08": (-0.25, -700.31), "11-09": (7212.22, -7172.53), "11-11": (12563.33, -8434.53), "11-12": (7830.6, -6331.17), "11-13": (5736.55, -2253.58),
    "11-16": (4864.68, -3519.05), "11-17": (4195.38, 196.93), "11-18": (5866.78, -3159.9), "11-19": (7411.41, -1356.57), "11-20": (10308.42, -4859.8),
    "11-23": (5672.99, -2760.12), "11-27": (1634.33, -556.42), "11-30": (6305.37, -2305.55),
}
NSDL_NOV = {  # reporting date: (FII net, DII net), NSDL's FPI (stock-exchange route) and DII reports, read on 6 Dec 2026
    "10-30": (3598.54, -817.51), "11-02": (4318.9, 368.13), "11-03": (3271.21, -437.87), "11-04": (6898.62, -4059.79), "11-05": (7861.18, -4581.81),
    "11-06": (16168.66, -11956.13), "11-09": (14729.37, -6373.46), "11-11": (6967.23, -8643.64), "11-12": (14678.72, -8135.16), "11-13": (8884.07, -6876.65),
    "11-16": (5564.89, -3148.84), "11-17": (5107.61, -3748.27), "11-18": (5914.86, -821.07), "11-19": (5993.34, -4078.92), "11-20": (7361.32, -2208.55),
    "11-23": (11191.72, -5907.27), "11-25": (8022.5, -3287.64), "11-26": (2866.91, 2750.11), "11-27": (7483.12, 3574.18), "11-30": (2778.24, -1283.89),
    "12-01": (4011.0, -1500.0),
}


def recs(kept: bool):
    """flows_daily as stored: NSE's figure where it was read; NSDL's under its reporting date elsewhere. kept = NSDL's own figures are kept beside NSE's
    (migration 186 and the refill); not kept = as stored before (NSE's figure replaced NSDL's and NSDL's was lost)."""
    out = {}
    for md, (f, d) in NSDL_NOV.items():
        day = D(2026, int(md[:2]), int(md[3:]))
        out[day] = {"d": day, "fii_source": "nsdl", "fii_net": f, "dii_source": "nsdl", "dii_net": d, "nsdl_fii_net": f, "nsdl_dii_net": d}
    for md, (f, d) in NSE_NOV.items():
        day = D(2026, int(md[:2]), int(md[3:]))
        r = out.setdefault(day, {"d": day})
        r.update(fii_source="nse", fii_net=f, dii_source="nse", dii_net=d)
        if not kept:
            r.update(nsdl_fii_net=None, nsdl_dii_net=None)
    return [out[k] for k in sorted(out)]


def november(kept: bool):
    rows, awaited = flows.align(recs(kept))
    rows, issues = flows.checked(rows, D(2026, 12, 6))
    return [r for r in rows if r.d.month == 11], awaited, issues


def test_the_old_mixed_series_is_what_the_page_showed():
    """The live page's November total is reproduced from the stored mix (NSDL figures under NSDL's own dates), so the cause is the one fixed here."""
    f = sum(v[0] for v in NSE_NOV.values()) + NSDL_NOV["11-25"][0] + NSDL_NOV["11-26"][0]
    d = sum(v[1] for v in NSE_NOV.values()) + NSDL_NOV["11-25"][1] + NSDL_NOV["11-26"][1]
    assert (round(f, 2), round(d, 2)) == (136451.24, -67946.65)


def test_nsdl_reports_the_previous_sessions_trades():
    """NSDL's figure for a reporting day is close to NSE's for the session before it, never to NSE's for the same day: the basis of align()."""
    days = sorted(NSDL_NOV)
    for side in (0, 1):
        same = nxt = 0.0
        for md, v in NSE_NOV.items():
            if md == "11-08" or md not in NSDL_NOV:    # the Diwali session (a Sunday) is in NSDL's 9 Nov report with 6 Nov's trades
                continue
            same += abs(NSDL_NOV[md][side] - v[side])
            nxt += abs(NSDL_NOV[next(x for x in days if x > md)][side] - v[side])
        assert nxt < 0.35 * same, (side, nxt, same)


def test_november_is_filed_by_trade_date_and_matches_nse_within_the_two_nsdl_sessions():
    nov, awaited, _ = november(kept=True)
    by = {r.d: r for r in nov}
    assert len(nov) == 20 and awaited == [D(2026, 12, 1)]             # 1 Dec is NSDL-only so far: awaited, not a session without a figure
    assert (by[D(2026, 11, 25)].fn, by[D(2026, 11, 25)].fsrc, by[D(2026, 11, 25)].frep) == (2866.91, "nsdl", D(2026, 11, 26))   # 25 Nov's trades, from 26 Nov's report
    assert (by[D(2026, 11, 26)].fn, by[D(2026, 11, 26)].frep) == (7483.12, D(2026, 11, 27))       # 26 Nov's trades were missing before
    assert by[D(2026, 11, 23)].fn == 5672.99 and by[D(2026, 11, 23)].fsrc == "nse"                # counted once
    assert by[D(2026, 11, 6)].fn == 13749.82 and by[D(2026, 11, 8)].fn == -0.25                 # the Sunday session stays NSE's; NSDL's 9 Nov report is not filed under it
    m = flows.grouped(nov, "%Y-%m", "m")[0]
    assert (m["fii"], m["dii"], m["days"]) == (135911.86, -61084.83, 20)
    assert abs(m["fii"] - 135884) < 30                                     # NSE's published November: the FII difference is now 27.86 crore (it was 567.24)
    assert m["mix"]["fii"] == {"nse": 18, "nsdl": 2} and m["mix"]["missing"] == {"fii": [], "dii": []}
    assert m["basis"] == ("Sum of the daily net figures over 20 sessions, 2 Nov 2026 to 30 Nov 2026 (trade dates; cash market, secondary (exchange) trades only; "
                          "IPO and QIP allotments are not included). FII and DII: 18 from NSE, 2 from NSDL.")


def test_a_session_whose_nsdl_figure_was_lost_gives_no_total_and_says_why():
    """Until the nightly job has read NSDL's figures again: 26 Nov's trades were only in NSDL's 27 Nov report, which NSE's 27 Nov figure replaced."""
    nov, _, _ = november(kept=False)
    gap = next(r for r in nov if r.d == D(2026, 11, 26))
    assert gap.fn is None and gap.dn is None and "next refresh" in gap.gap
    m = flows.grouped(nov, "%Y-%m", "m")[0]
    assert m["fii"] is None and m["dii"] is None and m["days"] == 20 and m["mix"]["missing"]["fii"] == ["2026-11-26"]     # never a part-sum
    assert "FII has no figure for 1 of them, so no FII total is given" in m["basis"]


def test_monthly_reconciliation_against_nse():
    nov, _, issues = november(kept=True)
    (rc,) = flows.reconcile(nov, issues)
    assert rc["m"] == "2026-11" and rc["sessions"] == 20 and rc["matchesNse"] is False and [o["d"] for o in rc["other"]] == ["2026-11-25", "2026-11-26"]
    assert rc["other"][0]["fiiRep"] == "2026-11-26" and rc["note"].startswith("18 of 20 sessions are NSE's own figures. 25 Nov 2026: FII NSDL, DII NSDL; 26 Nov 2026: FII NSDL, DII NSDL.")
    only_nse = [r for r in nov if r.fsrc == "nse"]
    (ok,) = flows.reconcile(only_nse, [])
    assert ok["matchesNse"] is True and ok["other"] == [] and ok["note"] == "All 18 sessions are NSE's own provisional figures, so this total is NSE's published month."


def test_a_streak_says_what_it_sums_and_stops_at_a_session_without_a_figure():
    nov, _, _ = november(kept=True)
    want = flows.streak([(r.d, r.fn) for r in nov])
    s = flows.side_streak(nov, "f")
    assert {k: s[k] for k in want} == want and s["basis"].startswith(f"Sum of the FII daily net figures over {s['days']} session")
    assert "FII: " in s["basis"] and "DII" not in s["basis"].split(". ")[-1]
    lost, _, _ = november(kept=False)                       # 26 Nov has no figure yet: the streak cannot run back across it
    g = flows.side_streak(lost, "f")
    assert g["since"] > "2026-11-26" and g["days"] <= len([r for r in lost if r.d > D(2026, 11, 26)])


def test_last30_and_periods_name_what_they_sum():
    nov, _, _ = november(kept=True)
    l30 = flows.last30(nov)
    assert l30["days"] == 20 and l30["fii"] is None and l30["from"] == "2026-11-02" and "20 sessions" in l30["basis"]     # fewer than 30: counted, not summed
    p = {x["key"]: x for x in flows.periods(nov, D(2026, 11, 30))}
    assert p["month"]["fii"] == 135911.86 and p["month"]["basis"].startswith("Sum of the daily net figures over 20 sessions") and p["month"]["mix"]["dii"] == {"nse": 18, "nsdl": 2}


@pytest.mark.integration
async def test_the_page_payload_labels_every_figure_and_total(fstore):  # noqa: F811
    res = await flows.refresh(fstore, transport=fake_sites()[0], today=D(2026, 10, 23), nifty=nifty)
    assert res["status"] == "ok", res
    async with fstore.pool.acquire() as conn:
        kept = await conn.fetchrow("SELECT fii_source, nsdl_fii_net, dii_source, nsdl_dii_net FROM flows_daily WHERE d = '2026-10-23'")
    assert kept["fii_source"] == "nse" and kept["nsdl_fii_net"] == -2262.17 and kept["dii_source"] == "nse" and kept["nsdl_dii_net"] is not None   # NSDL's own figure kept beside NSE's
    assert await flows.needs_refill(fstore) is False                     # the one catch-up run has happened: the probe says no from now on
    app = client(fstore)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            body = (await api.get("/api/flows")).json()
            await fstore.redis.hset(flows.KEY, mapping={"body": b'{"format":3,"days":[]}', "etag": b'"old"'})     # a copy published by older code (format 3 of PR #1295)
            again = (await api.get("/api/flows")).json()
    assert again["format"] == flows.FORMAT and again["days"] == body["days"]                                   # rebuilt, never served as it was
    assert set(body["bases"]) == {"nse", "nsdl", "manual"} and "the working day after the trades" in body["bases"]["nsdl"]["basis"] and "trade day" in body["bases"]["nse"]["basis"]
    assert all(d["fii"]["net"] is None or d["fii"]["src"] in ("nse", "nsdl", "manual") for d in body["days"])
    assert any(d["fii"].get("rep") for d in body["days"] if d["fii"].get("src") == "nsdl")          # an NSDL figure says when NSDL reported it
    assert body["latest"]["fii"]["src"] == "nse" and "trade dates" in body["last30"]["basis"]
    assert all(p["basis"] and "mix" in p for p in body["periods"] + body["monthly"] + body["yearly"])
    assert body["reconcile"][0]["m"] == "2026-10" and "sessions are NSE's own figures" in body["reconcile"][0]["note"] and body["method"].startswith("Each day is a trade session")


@pytest.mark.integration
async def test_the_ai_tool_hands_over_ready_labelled_totals(fstore):  # noqa: F811
    await flows.refresh(fstore, transport=fake_sites()[0], today=D(2026, 10, 23), nifty=nifty)
    app = client(fstore)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            page = (await api.get("/api/flows")).json()

            class GW:
                async def json(self, path, subject=""):
                    return (await api.get(path)).json()
            out = await mcp_tools.get_fii_dii_flows(GW(), {"days": 5, "month": "2026-10"})
            none = await mcp_tools.get_fii_dii_flows(GW(), {"days": 5, "month": "2019-01"})
    oct_ = next(m for m in page["monthly"] if m["m"] == "2026-10")
    assert out.data["monthly"] == [{k: oct_[k] for k in ("m", "fii", "dii", "days", "from", "to", "basis")}]
    assert all(d["d"].startswith("2026-10") for d in out.data["days"]) and len(out.data["days"]) == oct_["days"]
    assert any("Never add up the daily figures yourself" in n for n in out.notes) and "NSE's provisional" in out.source
    assert out.data["periods"] and all(p["basis"] for p in out.data["periods"]) and out.data["bases"]["nsdl"]
    assert none.data["monthly"] == [] and any("No session of 2019-01" in n for n in none.notes)
