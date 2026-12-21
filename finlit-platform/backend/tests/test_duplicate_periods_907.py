"""Task #907 (launch-critical; found by the data-even session, 21 Dec 2026): a later period carrying exactly an earlier period's figures.

Fixtures: tests/fixtures/duplicate_periods_907/*.json are the live /api/stocks/<symbol>/financials answers of the eight companies named in the task,
read on 21 Dec 2026 (one request each): TIMKEN Mar 2026 = Mar 2025 (1,089.83 / 158.31); DALMIASUG, DHANUKA, SGIL FY26 = FY25 and Mar 2026 = Mar 2025;
AARTIDRUGS, MMTC, SURAJEST Jun 2025 = Jun 2024; KRISHNAGVK Sep 2026 = Sep 2025. Every one is flagged, the LATER period is the one shown blank with its
reason, and nothing (YoY, QoQ, TTM, CAGR, ratio) is worked out from it, on every path that serves these figures (normalize/duplicates.py)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from finlit.analytics import derived
from finlit.normalize import duplicates, statements
from finlit.normalize.common import parse_date
from finlit.screener import compute

FIX = Path(__file__).parent / "fixtures" / "duplicate_periods_907"
SYMS = ("AARTIDRUGS", "DALMIASUG", "DHANUKA", "KRISHNAGVK", "MMTC", "SGIL", "SURAJEST", "TIMKEN")
# (symbol, table, the copy, the period it copies): the 11 profit-and-loss pairs of the task's examples
PL_PAIRS = {("TIMKEN", "quarterly pl", "Mar 2026", "Mar 2025"),
            ("DALMIASUG", "yearly pl", "FY26", "FY25"), ("DALMIASUG", "quarterly pl", "Mar 2026", "Mar 2025"),
            ("DHANUKA", "yearly pl", "FY26", "FY25"), ("DHANUKA", "quarterly pl", "Mar 2026", "Mar 2025"),
            ("SGIL", "yearly pl", "FY26", "FY25"), ("SGIL", "quarterly pl", "Mar 2026", "Mar 2025"),
            ("AARTIDRUGS", "quarterly pl", "Jun 2025", "Jun 2024"), ("MMTC", "quarterly pl", "Jun 2025", "Jun 2024"),
            ("SURAJEST", "quarterly pl", "Jun 2025", "Jun 2024"), ("KRISHNAGVK", "quarterly pl", "Sep 2026", "Sep 2025")}
# the same companies' balance sheet and cash flow years that copy FY25 (found while checking the task's examples)
BS_CF_PAIRS = {("TIMKEN", "yearly bs"), ("TIMKEN", "yearly cf"), ("DALMIASUG", "yearly cf"), ("DHANUKA", "yearly bs"), ("DHANUKA", "yearly cf"),
               ("SGIL", "yearly bs"), ("SGIL", "yearly cf")}


def served(sym: str) -> dict:
    return json.loads((FIX / f"{sym}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ the detector and the copy rule
def test_every_example_of_the_task_is_flagged_and_nothing_else():
    found = set()
    for sym in SYMS:
        g, changed = duplicates.guard_financials(served(sym))
        assert changed, sym
        found |= {(sym, b["table"], b["period"], b["sameAs"]) for b in duplicates.blanked_of(g)}
    assert {x for x in found if x[1].endswith("pl")} == PL_PAIRS
    assert {(s, t) for s, t, _p, _o in found if not t.endswith("pl")} == BS_CF_PAIRS
    assert all((p, o) == ("FY26", "FY25") for _s, t, p, o in found if not t.endswith("pl"))


def test_the_later_period_is_the_copy_and_the_earlier_keeps_its_figures():
    g, _ = duplicates.guard_financials(served("TIMKEN"))
    q = g["quarterly"]["pl"]
    i25, i26 = q["periods"].index("Mar 2025"), q["periods"].index("Mar 2026")
    assert q["rows"]["revenue"][i25] == 1089.83 and q["rows"]["net_profit"][i25] == 158.31        # the earlier quarter is untouched
    assert all(v[i26] is None for v in q["rows"].values())                                       # every row of the copy is blank, EPS included
    assert q["blanked"] == [{"period": "Mar 2026", "periodEnd": "2026-03-31", "sameAs": "Mar 2025", "sameAsEnd": "2025-03-31",
                             "rule": "later period", "reason": "Same figures as Mar 2025; being checked"}]
    # three equal periods: every one after the first is a copy of the first
    t = {"periods": ["A", "B", "C"], "periodEnds": ["2024-03-31", "2025-03-31", "2026-03-31"],
         "rows": {k: [5.0, 5.0, 5.0] for k in ("revenue", "expenses", "operating_profit", "profit_before_tax", "net_profit")}}
    out, added = duplicates.guard_table(t, "pl")
    assert [(b["period"], b["sameAs"]) for b in added] == [("B", "A"), ("C", "A")]
    assert out["rows"]["revenue"] == [5.0, None, None] and t["rows"]["revenue"] == [5.0, 5.0, 5.0]   # the input is not changed


def test_eps_is_not_compared_because_the_provider_works_it_out_on_each_periods_shares():
    q = served("AARTIDRUGS")["quarterly"]["pl"]
    a, b = q["periods"].index("Jun 2024"), q["periods"].index("Jun 2025")
    assert q["rows"]["eps"][a] != q["rows"]["eps"][b] and q["rows"]["net_profit"][a] == q["rows"]["net_profit"][b]   # 5.86 vs 5.91, 53.91 both
    assert [x["period"] for x in duplicates.guard_table(q, "pl")[1]] == ["Jun 2025"]


def test_sparse_or_empty_periods_are_never_flagged():
    def t(rows):
        return {"periods": ["A", "B"], "periodEnds": ["2025-06-30", "2026-06-30"], "rows": rows}
    three = {k: [7.0, 7.0] for k in ("revenue", "net_profit", "operating_profit")}               # three equal lines: not enough
    assert duplicates.guard_table(t(three), "pl")[1] == []
    zeros = {k: [0.0, 0.0] for k in duplicates.LINES["pl"]} | {"revenue": [1.0, 1.0], "net_profit": [1.0, 1.0], "tax": [1.0, 1.0]}
    assert duplicates.guard_table(t(zeros), "pl")[1] == []                                     # equal zeros do not count as lines
    empty = {k: [None, None] for k in duplicates.LINES["pl"]}
    assert duplicates.guard_table(t(empty), "pl")[1] == []
    one_off = {k: [7.0, 7.0] for k in ("revenue", "expenses", "operating_profit", "profit_before_tax")} | {"tax": [1.0, 1.01]}
    assert duplicates.guard_table(t(one_off), "pl")[1] == []                                   # one line apart: different periods
    missing_line = {k: [7.0, 7.0] for k in ("revenue", "expenses", "operating_profit", "profit_before_tax")} | {"tax": [1.0, None]}
    assert duplicates.guard_table(t(missing_line), "pl")[1] == []                              # a line one period lacks: not the same figures
    # a section with no copy comes back as the very same object (a clean report keeps its bytes and etag)
    clean = {"yearly": {"pl": t(three)}, "quarterly": {"pl": t(empty)}}
    assert duplicates.guard_financials(clean) == (clean, False) and duplicates.guard_financials(clean)[0] is clean


def test_guarding_twice_changes_nothing_more():
    once, _ = duplicates.guard_financials(served("DHANUKA"))
    twice, changed = duplicates.guard_financials(copy.deepcopy(once))
    assert not changed and twice == once


# ------------------------------------------------------------------------------------------------ where the tables are built
def _raw_quarters(copy_last: bool = True):
    """Provider-shaped quarterly rows (rupees), Sep 2025 to Sep 2026, the last a copy of Sep 2025 when copy_last."""
    ends = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
    rows = []
    for i, e in enumerate(ends):
        k = 0 if (copy_last and i == 4) else i
        rows.append({"period_end": e, "revenueFromOperations": (1000 + 50 * k) * 1e7, "otherIncome": (10 + k) * 1e7, "income": (1010 + 51 * k) * 1e7,
                     "expenses": (800 + 30 * k) * 1e7, "financeCosts": 5e7, "depreciationAndAmortisation": 20e7, "profitBeforeTax": (210 + 21 * k) * 1e7,
                     "taxExpense": (50 + 5 * k) * 1e7, "profitLossForPeriod": (160 + 16 * k) * 1e7, "eps": 16 + 1.6 * k + (0.05 if i == 4 else 0),
                     "dilutedOutstandingShares": 1e8})
    return rows


def test_the_builder_blanks_the_copy_and_keeps_the_raw_rows_as_received():
    raw = _raw_quarters()
    before = copy.deepcopy(raw)
    q = statements.profit_and_loss(raw, "quarterly")
    assert raw == before                                                        # the provider's rows are never changed
    assert q["blanked"][0]["period"] == "Sep 2026" and q["blanked"][0]["sameAs"] == "Sep 2025"
    assert all(v[-1] is None for v in q["rows"].values()) and q["rows"]["revenue"][0] == 1000.0
    # a copy of a period just outside the shown window is still found (detection runs over every period the provider sent)
    short = statements.profit_and_loss(raw, "quarterly", limit=2)
    assert short["periods"] == ["Jun 2026", "Sep 2026"] and short["blanked"][0]["sameAs"] == "Sep 2025"
    assert statements.profit_and_loss(_raw_quarters(False), "quarterly").get("blanked") is None   # no copy: no blank


def test_no_growth_ttm_or_cagr_is_worked_out_from_a_blanked_period():
    q = statements.profit_and_loss(_raw_quarters(), "quarterly")
    fin = {"financials": {"yearly": {}, "quarterly": {"pl": q}}}
    m = compute.compute(fin)
    assert m.get("q_revenue") is None and m.get("q_sales_yoy") is None and m.get("q_profit_yoy") is None and m.get("q_sales_qoq") is None
    assert m.get("ttm_revenue") is None and m.get("ttm_net_profit") is None and m.get("ttm_eps") is None
    # the same table unguarded would have said 0% growth a year on and summed a copied quarter into the TTM
    unguarded = {"financials": {"yearly": {}, "quarterly": {"pl": {**q, "rows": {k: v[:-1] + [v[0]] for k, v in q["rows"].items()}, "blanked": []}}}}
    raw_m = compute.compute(unguarded)
    assert raw_m.get("q_sales_yoy") is None                                         # guarded again on read: the screener never sees the copy
    # yearly: FY26 a copy of FY25 -> no latest growth and no CAGR to FY26 (counted by position, so FY25 is never passed off as FY26)
    years = [{"period_end": f"{y}-03-31", "revenueFromOperations": r * 1e7, "expenses": r * 0.8e7, "otherIncome": 1e7, "income": (r + 1) * 1e7,
              "profitBeforeTax": r * 0.2e7, "taxExpense": r * 0.05e7, "profitLossForPeriod": r * 0.15e7, "eps": r / 100}
             for y, r in ((2022, 800), (2023, 900), (2024, 1000), (2025, 1100), (2026, 1100))]
    pl = statements.profit_and_loss(years, "yearly")
    assert pl["blanked"][0]["period"] == "FY26" and statements.last_filled_period(pl) == "FY25"
    d = derived.compute(pl, {}, {}, {}, None, None, None)
    assert d["sales_growth_latest"] is None and d["profit_growth_latest"] is None and d.get("revenue_cagr_3y") is None and d["sales_cagr"] is None


def test_a_year_ago_is_found_by_date_not_by_counting_columns():
    """Timken's served quarters skip Jun and Sep 2025, so four columns back from Sep 2026 is Mar 2025: no YoY is given rather than a wrong one."""
    q = duplicates.guard_quarterly_pl(served("TIMKEN")["quarterly"]["pl"])
    blk = compute.quarter_block(q)
    assert blk["q_revenue"] == 986.04 and blk["q_sales_yoy"] is None and blk["q_profit_yoy"] is None
    assert blk["q_sales_qoq"] == pytest.approx((986.04 / 943.32 - 1) * 100, abs=0.01)         # Jun 2026 is the quarter before: QoQ stands
    m = compute.compute({"financials": served("TIMKEN")})
    assert m.get("ttm_net_profit") is None and m.get("q_sales_up") is None


def test_the_screener_fields_of_the_examples():
    for sym in SYMS:
        m = compute.compute({"financials": served(sym)})
        q = duplicates.guard_financials(served(sym))[0]["quarterly"]["pl"]
        latest_blank = q["periods"][-1] in {b["period"] for b in q.get("blanked") or []}
        if latest_blank:   # KRISHNAGVK: Sep 2026 copies Sep 2025: no quarter figures at all for it
            assert m.get("q_revenue") is None and m.get("q_sales_yoy") is None and m.get("ttm_revenue") is None, sym
        # never a growth rate equal to 0 between a copy and its original
        assert m.get("q_sales_yoy") != 0 and m.get("q_profit_yoy") != 0, sym
    k = compute.compute({"financials": served("KRISHNAGVK")})
    assert k.get("q_period_end") == 20260930.0 and k.get("q_revenue") is None


# ------------------------------------------------------------------------------------------------ the stored section, as bytes (store.get_section)
def test_a_stored_section_is_served_guarded_with_a_new_etag_and_a_clean_one_unchanged():
    from finlit import jsonx
    body = jsonx.dumps(served("TIMKEN"))
    out, etag = duplicates.guard_body(body, '"abc"')
    assert etag == '"abc-p"' and jsonx.loads(out)["quarterly"]["pl"]["blanked"][0]["period"] == "Mar 2026"
    assert duplicates.guard_body(body, '"abc"') == (out, etag)                  # remembered: the same answer, no second parse
    clean = jsonx.dumps({"yearly": {}, "quarterly": {}})
    assert duplicates.guard_body(clean, '"c1"') == (clean, '"c1"')
    assert duplicates.guard_body(b"not json", '"bad"') == (b"not json", '"bad"')   # never fails a read


# ------------------------------------------------------------------------------------------------ FinLit AI's tool result
async def test_the_financials_tool_says_why_a_period_is_null():
    from finlit.ask import tools as T
    from test_ask import FakeGateway
    route = duplicates.guard_financials(served("DALMIASUG"))[0]   # exactly what the route serves since #907 (proved by the route test below)
    out = await T.run(FakeGateway({"/api/stocks/DALMIASUG/financials": route}), "get_financials", {"symbol": "DALMIASUG", "period": "quarterly"})
    assert not out["error"]
    data = json.loads(out["text"])
    pl = data["data"]["profitAndLoss"]
    i = pl["periods"].index("Mar 2026")
    assert pl["rows"]["revenue"][i] is None and pl["blanked"][0]["sameAs"] == "Mar 2025"
    assert "Mar 2026 (Same figures as Mar 2025; being checked)" in out["text"] and "never work a growth rate" in out["text"]
    annual = await T.run(FakeGateway({"/api/stocks/DALMIASUG/financials": route}), "get_financials", {"symbol": "DALMIASUG", "period": "annual"})
    assert "FY26 (Same figures as FY25; being checked)" in annual["text"]
    plain = await T.run(FakeGateway({"/api/stocks/X/financials": {"yearly": {}, "quarterly": {}}}), "get_financials", {"symbol": "X", "period": "annual"})
    assert "being checked" not in plain["text"]


# ------------------------------------------------------------------------------------------------ the deep-report fact builder and the Learn readers
def test_the_fact_builder_reads_guarded_figures_and_names_the_blanks(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("deep_report_facts", Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py")
    drf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drf)   # type: ignore[union-attr]
    monkeypatch.setattr(drf.time, "sleep", lambda s: None)
    answer = {"items": {"KRISHNAGVK": served("KRISHNAGVK"), "MMTC": served("MMTC")}}
    monkeypatch.setattr(drf, "get", lambda base, path, *a, **k: answer)
    if hasattr(drf, "fetch_json"):                                   # the script's reader since #2018 (A13), which returns three parts
        monkeypatch.setattr(drf, "fetch_json", lambda base, path, *a, **k: answer)
    fin = drf.fetch_financials("http://x", ["KRISHNAGVK", "MMTC"], [])
    fin = fin[0] if isinstance(fin, tuple) else fin                  # (financials, failed, not stored) since #2018
    per, rows = drf.q_rows(fin["KRISHNAGVK"])
    assert per[-1] == "Sep 2026" and rows["revenue"][-1] is None and rows["net_profit"][-1] is None
    assert drf.blanked_periods(fin["MMTC"]) == [{"table": "quarterly pl", "period": "Jun 2025", "sameAs": "Jun 2024", "reason": "Same figures as Jun 2024; being checked"}]
    assert drf.pct(rows["revenue"][-1], rows["revenue"][-5]) is None            # no YoY from the blank
    from finlit.learn import figures
    assert figures.ttm_rows(rows, fin["KRISHNAGVK"]["quarterly"]["pl"]["periodEnds"]) is None


def test_the_learn_readers_guard_the_stored_quarters():
    from finlit.learn import figures, nightfacts
    q = served("KRISHNAGVK")["quarterly"]["pl"]
    assert figures.ttm_stored(json.dumps(q)) is None                           # the copied Sep 2026 is not summed into a year
    # the original columns alone (an older caller) still work as before
    assert figures.ttm_stored(None, [1, 2, 3, 4], ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]) == 10
    r = nightfacts.results_of("KRISHNAGVK", json.dumps(q))
    assert r["quarters"][-1] == "Sep 2026" and r["revenue"][-1] is None and r["net_profit"][-1] is None


# ------------------------------------------------------------------------------------------------ the read-only listing for the server team
def test_the_listing_script_names_every_pair_of_the_fixtures():
    import importlib.util
    spec = importlib.util.spec_from_file_location("duplicate_periods", Path(__file__).resolve().parents[1] / "scripts" / "duplicate_periods.py")
    dp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dp)   # type: ignore[union-attr]
    lines = dp.from_files(str(FIX))
    assert {(x["symbol"], x["table"], x["period"], x["sameAs"]) for x in lines if x["table"].endswith("pl")} == PL_PAIRS
    assert all(x["state"] == "served" and x["basis"] == "consolidated" for x in lines)
    s = dp.summary(lines)
    assert s["companies"] == 8 and s["pairs"] == len(PL_PAIRS) + len(BS_CF_PAIRS)
    # a guarded section lists its blanks as "blanked", not again as "served"
    g = duplicates.guard_financials(served("TIMKEN"))[0]
    assert {x["state"] for x in dp.from_section("TIMKEN", "consolidated", g)} == {"blanked"}
    # the provider's raw answer (finedge_raw), built with the site's own builder: the copy is reported as being in the raw answer
    raw = dp.from_raw("ACME", "c", "financials:pl:quarterly", {"financials": _raw_quarters()})
    assert [(x["table"], x["period"], x["sameAs"], x["state"], x["basis"]) for x in raw] == [("quarterly pl", "Sep 2026", "Sep 2025", "raw", "consolidated")]
    assert dp.from_raw("ACME", "c", "financials:pl:quarterly", {"financials": _raw_quarters(False)}) == []


def test_the_ingest_check_counts_the_refusals():
    from finlit import worker
    sections = {"financials": duplicates.guard_financials(served("SGIL"))[0]}
    got = worker.refused_periods(sections)
    assert got["duplicatePeriods"][0] == "yearly pl FY26: Same figures as FY25; being checked" and len(got["duplicatePeriods"]) == 4
    assert worker.refused_periods({"financials": {"yearly": {}, "quarterly": {}}}) == {}
    c = worker.RefusedCount()
    c.add({"symbol": "SGIL", "refusedPeriods": 4, "errors": got})
    c.add({"symbol": "RELIANCE", "status": "ok", "errors": {}})
    assert c.summary()["refusedPeriods"] == 4 and c.summary()["refusedCompanies"] == 1 and c.summary()["refusedNamed"][0].startswith("SGIL yearly pl FY26")
    assert worker.RefusedCount().summary() == {"refusedPeriods": 0, "refusedCompanies": 0}


# ------------------------------------------------------------------------------------------------ with the database: the ingest refusal and the routes
from test_auth import app, new_client  # noqa: E402,F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: E402,F401  (fixtures)


async def test_a_copied_quarter_is_refused_at_ingest_stored_blank_and_counted(store, monkeypatch):  # noqa: F811
    """The provider's answer for RELIANCE with its newest quarter replaced by a copy of the same quarter a year earlier (the pattern of the task):
    the load stores that quarter blank with its reason, records the refusal in ingest_runs and returns the count; the raw answer is not changed."""
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    seen = {}
    real = FinEdgeClient.fetch_bundle

    async def with_copy(self, symbol, statement="consolidated", **kw):
        bundle = await real(self, symbol, statement, **kw)
        rows = sorted(bundle["pl_quarterly"]["financials"], key=lambda r: r["period_end"])
        last, year_ago = rows[-1], rows[-5]
        last.update({k: v for k, v in year_ago.items() if k not in ("period_end", "year", "quarter", "eps", "dilutedOutstandingShares")})
        seen["raw"] = copy.deepcopy(bundle["pl_quarterly"])
        seen["periods"] = (str(parse_date(year_ago["period_end"])), str(parse_date(last["period_end"])))
        return bundle
    monkeypatch.setattr(FinEdgeClient, "fetch_bundle", with_copy)
    async with FinEdgeClient(make_settings()) as client:
        assert await worker.refresh_universe(client, store) > 5000
        result = await worker.ingest_one(client, store, "RELIANCE")
    assert result["status"] in ("ok", "warnings"), result
    assert result["refusedPeriods"] >= 1
    year_ago_end, last_end = seen["periods"]
    line = next(x for x in result["errors"]["duplicatePeriods"] if x.startswith("quarterly pl"))
    assert "being checked" in line
    body, _etag = await store.get_section("RELIANCE", "consolidated", "financials")
    q = json.loads(body)["quarterly"]["pl"]
    b = next(x for x in q["blanked"] if x["periodEnd"] == last_end)
    assert b["sameAsEnd"] == year_ago_end and all(v[-1] is None for v in q["rows"].values())
    async with store.pool.acquire() as conn:
        errors = await conn.fetchval("SELECT errors FROM ingest_runs WHERE symbol = 'RELIANCE' ORDER BY id DESC LIMIT 1")
        summary = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'RELIANCE' AND statement = 'consolidated' AND section = 'summary'"))
    assert line in json.loads(errors)["duplicatePeriods"]
    assert any(x["periodEnd"] == last_end for x in summary["dataQuality"]["duplicatePeriods"])


async def test_the_routes_serve_a_stored_copy_blank_and_leave_the_stored_row_as_it_is(app):  # noqa: F811
    store = app.state.store
    raw = served("TIMKEN")
    await store.save_sections("TIMKEN", "consolidated", {"financials": raw})
    c = new_client(app)
    r = await c.get("/api/stocks/TIMKEN/financials")
    assert r.status_code == 200 and r.headers["etag"].endswith('-p"')
    q = r.json()["quarterly"]["pl"]
    i = q["periods"].index("Mar 2026")
    assert q["rows"]["revenue"][i] is None and q["blanked"][0]["reason"] == "Same figures as Mar 2025; being checked"
    assert (await c.get("/api/stocks/TIMKEN/financials", headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    batch = await c.get("/api/batch/stocks/financials", params={"symbols": "TIMKEN"})
    assert batch.json()["items"]["TIMKEN"] == r.json()                       # the batch route serves the same guarded figures
    async with store.pool.acquire() as conn:
        stored = json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'TIMKEN' AND section = 'financials'"))
    assert stored == raw                                                        # the stored row is untouched; only what is served is guarded
    # FinLit AI's tool, fed what the route served: the null and its reason
    from finlit.ask import tools as T
    from test_ask import FakeGateway
    out = await T.run(FakeGateway({"/api/stocks/TIMKEN/financials": r.json()}), "get_financials", {"symbol": "TIMKEN", "period": "quarterly"})
    assert "Mar 2026 (Same figures as Mar 2025; being checked)" in out["text"]
    await c.aclose()
