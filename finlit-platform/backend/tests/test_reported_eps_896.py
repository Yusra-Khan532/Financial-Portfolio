"""Task #896 (seen 20 Dec 2026, M5 Q5): "FinLit's bonus-adjusted FY21 base EPS was Rs 36.33, not half of the EPS Reliance reported for FY21, giving
10.4% instead of a 9-10% CAGR. Verify which basis the stored annual EPS is on (reported, restated, rights-adjusted), fix it at the source, and state
the basis wherever an EPS series is used."

1. The reader (rules, no model): the EPS a results filing or annual report prints, its columns, basis, page and the check that keeps it.
2. The checks: a value that does not check out is not kept, and the reason is counted ("not read").
3. The adjustment for later bonuses and splits, each named; never guessed.
4. The provider's basis, said only where FinLit can show it (never a blanket label).
5. The store (never updated in place; a revision supersedes), the job (database only, no outside host) and its registration.
6. The route: epsReported and epsBasis added beside the provider's eps, old fields unchanged, the batches serve the same bytes.
7. FinLit AI: the financials tool's result names the reported figures first and the basis; the growth check uses them; descriptions unchanged.

Reliance FY21: the faithful fixture tests/fixtures/reported_eps/reliance_ar2021-22_highlights_FAITHFUL.txt lays out the 10-Year Financial
Highlights (Consolidated) of Reliance's Annual Report 2021-22 with the EPS figures cited in task #896 (FY2020-21 76.4); its profit and share capital
rows are a reconstruction for the check (ril.com refused FinLit's polite request on 21 Dec 2026, so the page was not fetched).
"""
from __future__ import annotations

import json
import socket
from datetime import date
from pathlib import Path

import pytest

from finlit.ask import growth
from finlit.ask import tools as T
from finlit.jobs.probes import build as build_probes
from finlit.jobs.registry import by_name
from finlit.repeps import adjust as A
from finlit.repeps import reader as RD
from finlit.repeps import service as S
from test_ask import FakeGateway
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

FIX = Path(__file__).parent / "fixtures" / "reported_eps"
RELIANCE_AR = (FIX / "reliance_ar2021-22_highlights_FAITHFUL.txt").read_text()
ABC_Q4 = (FIX / "abc_q4fy21_results_SYNTHETIC.txt").read_text()
BONUS = {"date": "2024-10-28", "type": "bonus", "ratio": "1:1", "title": "Bonus issue · 1:1"}
RIGHTS = {"date": "2020-05-14", "type": "rights", "ratio": "1:15", "title": "Rights issue · 1:15"}


def pg(f):
    return pytest.mark.integration(pytest.mark.usefixtures("clean896")(f))


# ---------------------------------------------------------------------------------------------------- 1. the reader
def test_reliance_fy21_is_read_as_76_4_from_the_annual_report_highlights():
    vals, checks = RD.read([RELIANCE_AR], date(2022, 8, 1))
    by = {v["fiscal_year"]: v for v in vals}
    assert checks == {} and set(by) == {"FY20", "FY21", "FY22"}
    fy21 = by["FY21"]
    assert fy21["eps_basic"] == 76.4 and fy21["basis"] == "consolidated" and fy21["period_kind"] == "year" and fy21["page"] == 1
    assert fy21["role"] == "comparative" and by["FY22"]["role"] == "current" and by["FY22"]["eps_basic"] == 92.0 and by["FY20"]["eps_basic"] == 63.1
    assert "share capital ÷ face value" in fy21["checked"] and "kept as basic" in fy21["checked"]      # how it checked out, and the label said
    assert "Earnings per share" in fy21["quote"]


def test_a_fourth_quarter_results_filing_gives_the_year_the_year_before_and_three_quarters():
    vals, checks = RD.read(["cover letter, nothing to read", ABC_Q4], date(2021, 4, 30))
    got = {(v["period"], v["basis"]): (v["eps_basic"], v["eps_diluted"], v["role"], v["page"]) for v in vals}
    assert checks == {}
    assert got == {("Q4 FY21", "consolidated"): (12.12, 12.05, "current", 2), ("Q3 FY21", "consolidated"): (11.62, 11.55, "comparative", 2),
                   ("Q4 FY20", "consolidated"): (9.09, 9.05, "comparative", 2), ("FY21", "consolidated"): (44.44, 44.2, "current", 2),
                   ("FY20", "consolidated"): (36.36, 36.2, "comparative", 2)}
    fy21 = next(v for v in vals if v["period"] == "FY21")
    assert fy21["fiscal_year"] == "FY21" and fy21["period_end"] == date(2021, 3, 31) and "(a) Basic" not in fy21["quote"][:2]


Q2 = """XYZ LIMITED
STATEMENT OF STANDALONE UNAUDITED RESULTS FOR THE QUARTER AND HALF YEAR ENDED 30 SEPTEMBER 2026
(Rs in lakh)
Particulars Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
Net Profit for the period 500.00 400.00 300.00 900.00 600.00 1,500.00
Earnings per share (Rs) - Basic and Diluted 5.00 4.00 3.00 9.00 6.00 15.00
"""


def test_a_second_quarter_filing_skips_the_half_year_and_keeps_the_last_full_year_as_comparative():
    vals, checks = RD.read([Q2], date(2026, 10, 20))
    got = {v["period"]: (v["eps_basic"], v["eps_diluted"], v["role"], v["basis"]) for v in vals}
    # no capital line: the share count is the same (100 lakh shares) in all six columns, so the table checks itself
    assert got == {"Q2 FY27": (5.0, 5.0, "current", "standalone"), "Q1 FY27": (4.0, 4.0, "comparative", "standalone"),
                   "Q2 FY26": (3.0, 3.0, "comparative", "standalone"), "FY26": (15.0, 15.0, "comparative", "standalone")}
    assert all("same share count" in v["checked"] for v in vals) and checks == {}


NOTE = """Notes to the Consolidated Financial Statements
Year ended 31st March, 2021 Year ended 31st March, 2020
32 Earnings per share
Net profit attributable to equity holders of the parent (₹ in crore) 49,128 39,354
Weighted average number of equity shares used as denominator for calculating EPS 643,03,66,000 623,68,00,000
Basic earnings per share (₹) 76.40 63.10
Diluted earnings per share (₹) 76.33 63.05
"""


def test_an_annual_report_eps_note_checks_out_against_the_weighted_shares_it_states():
    vals, checks = RD.read([NOTE], date(2021, 6, 30))
    by = {v["fiscal_year"]: v for v in vals}
    assert by["FY21"]["eps_basic"] == 76.4 and by["FY21"]["eps_diluted"] == 76.33 and by["FY21"]["basis"] == "consolidated"
    assert "weighted average shares" in by["FY21"]["checked"] and by["FY20"]["eps_basic"] == 63.1 and checks == {}


# ---------------------------------------------------------------------------------------------------- 2. the checks ("not read", with the reason)
def test_a_value_that_does_not_check_out_is_not_kept_and_the_reason_is_counted():
    wrong_capital = ABC_Q4.replace("1,000.00 1,000.00 1,000.00 1,000.00 1,000.00", "2,000.00 2,000.00 2,000.00 2,000.00 2,000.00")
    vals, checks = RD.read([wrong_capital], date(2021, 4, 30))
    assert vals == [] and checks == {"profit ÷ EPS is not within 80% to 110% of the share count from capital ÷ face value": 5}
    no_profit = "\n".join(ln for ln in ABC_Q4.splitlines() if "Profit" not in ln and "Owners" not in ln)
    vals, checks = RD.read([no_profit], date(2021, 4, 30))
    assert vals == [] and checks == {"no profit line in the same table to check it against": 5}
    bad_weighted = NOTE.replace("643,03,66,000", "600,00,00,000")
    vals, checks = RD.read([bad_weighted], date(2021, 6, 30))
    assert [v["fiscal_year"] for v in vals] == ["FY20"] and checks == {"profit ÷ the weighted average shares stated does not give this EPS": 1}


def test_lines_that_cannot_be_read_for_certain_are_left_alone():
    # a figure missing from the EPS line: not one per column
    short = ABC_Q4.replace("(a) Basic (₹) 12.12 11.62 9.09 44.44 36.36", "(a) Basic (₹) 12.12 11.62 44.44 36.36")
    vals, checks = RD.read([short], date(2021, 4, 30))
    assert vals == [] and any("one figure for each of the 5 columns" in k for k in checks)
    # continuing operations only
    cont = ABC_Q4.replace("14 Earnings per equity share", "14 Earnings per equity share from continuing operations")
    assert RD.read([cont], date(2021, 4, 30)) == ([], {"EPS printed for continuing or discontinued operations only": 1})
    # diluted above basic: basic kept, diluted dropped
    dil = ABC_Q4.replace("(b) Diluted (₹) 12.05", "(b) Diluted (₹) 13.05")
    vals, checks = RD.read([dil], date(2021, 4, 30))
    q4 = next(v for v in vals if v["period"] == "Q4 FY21")
    assert q4["eps_basic"] == 12.12 and q4["eps_diluted"] is None and checks == {"diluted EPS above basic EPS: diluted not kept": 1}
    # the basis not said on the page while the filing has consolidated results elsewhere
    plain = ABC_Q4.replace("CONSOLIDATED ", "")
    vals, checks = RD.read([plain, "Consolidated segment information"], date(2021, 4, 30))
    assert vals == [] and checks == {"the page does not say consolidated or standalone": 1}
    # a column dated after the filing: the wrong document
    assert RD.read([ABC_Q4], date(2021, 3, 1)) == ([], {"a column dated after the filing": 1})
    # a page with no table head
    assert RD.read(["Earnings per share rose in the year."], None) == ([], {"no column dates for the EPS table": 1})
    # sign disagreement
    neg = ABC_Q4.replace("(a) Basic (₹) 12.12", "(a) Basic (₹) (12.12)")
    vals, checks = RD.read([neg], date(2021, 4, 30))
    assert "Q4 FY21" not in {v["period"] for v in vals} and checks.get("the EPS and the profit it is earned on do not have the same sign") == 1


def test_figures_drop_a_statement_note_number_and_bracketed_words():
    assert RD.figures("(in ₹) 30 76.40 63.49", 2) == [76.4, 63.49]
    assert RD.figures("(Face value of ₹ 10 each) 1,000.00 (8.00)", 2) == [1000.0, -8.0]
    assert RD.figures("(7+8) 1,320.00 1,250.00", 2) == [1320.0, 1250.0]
    assert RD.figures("12.1 11.6 9.0", 2) is None
    assert RD.face_value("Equity shares of face value of ₹ 10 each") == 10 and RD.face_value("of Re 1 each") == 1


# ---------------------------------------------------------------------------------------------------- 3. the adjustment
def test_reliance_fy21_after_the_bonus_is_38_20_and_the_cagr_on_the_companys_basis_is_9_3_percent():
    a = A.adjust(76.4, date(2022, 8, 1), [BONUS, RIGHTS])
    assert a["eps"] == 38.2 and a["factor"] == 2 and a["status"] == "adjusted"
    assert a["actions"] == ["÷2 for the 1:1 bonus, ex-date 28 Oct 2024"]
    assert round(((59.69 / a["eps"]) ** (1 / 5) - 1) * 100, 1) == 9.3                    # not 10.4 (from the provider's 36.33)
    assert round(((59.69 / 36.33) ** (1 / 5) - 1) * 100, 1) == 10.4


def test_only_actions_after_the_filing_are_applied_each_named_and_never_guessed():
    assert A.adjust(92.0, date(2025, 5, 1), [BONUS])["status"] == "none_needed"               # filed after the bonus: already restated
    assert A.adjust(92.0, date(2025, 5, 1), [BONUS])["eps"] == 92.0
    split = {"date": "2023-09-01", "type": "split", "ratio": "10:2"}
    a = A.adjust(50.0, date(2022, 5, 1), [split, BONUS])
    assert a["eps"] == 5.0 and a["actions"] == ["÷5 for the 10:2 split, ex-date 1 Sep 2023", "÷2 for the 1:1 bonus, ex-date 28 Oct 2024"]
    no_ratio = A.adjust(50.0, date(2022, 5, 1), [{"date": "2023-09-01", "type": "split", "ratio": None}])
    assert no_ratio["eps"] is None and no_ratio["status"] == "not_possible" and "is not stored, so the adjustment can't be made" in no_ratio["note"]
    two_ways = A.adjust(50.0, date(2022, 5, 1), [{"date": "2023-09-01", "type": "bonus", "ratio": "1:2"}])
    assert two_ways["eps"] is None and "can be read two ways" in two_ways["note"]
    later_rights = A.adjust(50.0, date(2019, 5, 1), [RIGHTS])
    assert later_rights["eps"] == 50.0 and "not adjusted for the 1:15 rights issue, ex-date 14 May 2020" in later_rights["note"]
    assert A.adjust(50.0, date(2022, 5, 1), None)["status"] == "not_checked"
    assert A.adjust(50.0, None, [BONUS])["status"] == "not_possible"


# ---------------------------------------------------------------------------------------------------- 4. the provider's basis
RELIANCE_PL = {"periods": ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
               "rows": {"eps": [29.28, 29.1, 36.33, 44.86, 49.29, 51.45, 51.47, 59.69],
                        "net_profit": [39588.0, 39343.0, 49117.0, 60648.0, 66639.0, 69559.0, 69585.0, 80698.0]}}


def test_the_providers_basis_is_said_only_where_finlit_can_show_it():
    b = A.provider_basis(RELIANCE_PL, [BONUS, RIGHTS])
    assert b["kind"] == "later_share_count" and "about 1,352 crore in every year from FY19 to FY26" in b["text"]
    assert "a later share count, not each year's weighted average" in b["text"] and "the 1:1 bonus of 28 Oct 2024" in b["text"]
    same = A.provider_basis(RELIANCE_PL, [])
    assert same["kind"] == "same_count" and "may simply not have changed" in same["text"] and "later share count" not in same["text"]
    hdfc = {"periods": ["FY22", "FY23", "FY24"], "rows": {"eps": [66.8, 79.05, 80.0], "net_profit": [36961.0, 44109.0, 60812.0]}}
    y = A.provider_basis(hdfc, [])
    assert y["kind"] == "year_specific" and "different share count in each year" in y["text"]
    assert A.provider_basis({"periods": ["FY26"], "rows": {"eps": [1.0], "net_profit": [10.0]}}, [])["kind"] == "unknown"


def test_one_reading_per_year_own_basis_first_then_the_years_own_filing():
    rows = [
        {"fiscal_year": "FY21", "period_kind": "year", "basis": "standalone", "role": "current", "filed": date(2021, 5, 1)},
        {"fiscal_year": "FY21", "period_kind": "year", "basis": "consolidated", "role": "comparative", "filed": date(2022, 5, 1)},
        {"fiscal_year": "FY21", "period_kind": "year", "basis": "consolidated", "role": "current", "filed": date(2021, 5, 1)},
        {"fiscal_year": "FY21", "period_kind": "quarter", "basis": "consolidated", "role": "current", "filed": date(2021, 5, 2)},
    ]
    assert A.pick(rows, "consolidated")["FY21"] is rows[2] and A.pick(rows, "standalone")["FY21"] is rows[0]


# ---------------------------------------------------------------------------------------------------- 5. store, job, registration
@pytest.fixture
async def clean896(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        await c.execute("DELETE FROM reported_eps WHERE symbol LIKE 'ZZ896%'")
        await c.execute("DELETE FROM reported_eps_reads WHERE symbol LIKE 'ZZ896%'")
        await c.execute("DELETE FROM document_pages WHERE symbol LIKE 'ZZ896%'")
        await c.execute("DELETE FROM snapshots WHERE symbol LIKE 'ZZ896%'")


def test_the_job_is_registered_light_resumable_and_probed():
    j = by_name({"FUND_LOADS_ENABLED": "1"})["reported-eps"]
    assert j.cls == "light" and j.resumable and j.probe == "reported-eps" and j.weight_mb <= 200 and j.max_runtime_min > 8
    assert j.args[0] == "reported-eps" and "--max-minutes" in j.args and "--batch" in j.args
    assert "reported-eps" in build_probes(None)
    from finlit import worker
    src = Path(worker.__file__).read_text()
    assert 'sub.add_parser("reported-eps"' in src and 'args.cmd == "reported-eps"' in src


@pg
async def test_rows_are_never_updated_in_place_and_a_revision_supersedes(store):  # noqa: F811
    v = RD.read([RELIANCE_AR], date(2022, 8, 1))[0]
    async with store.pool.acquire() as c:
        assert await S.keep(c, "ZZ896REL", "https://x/ril-ar-2122.pdf", "Annual report", "AR 2021-22", date(2022, 8, 1), v) == 3
        assert await S.keep(c, "ZZ896REL", "https://x/ril-ar-2122.pdf", "Annual report", "AR 2021-22", date(2022, 8, 1), v) == 0   # unchanged
        changed = [dict(x, eps_basic=76.5) if x["fiscal_year"] == "FY21" else x for x in v]
        assert await S.keep(c, "ZZ896REL", "https://x/ril-ar-2122.pdf", "Annual report", "AR 2021-22", date(2022, 8, 1), changed) == 1
        rows = await c.fetch("SELECT eps_basic, superseded_at FROM reported_eps WHERE symbol = 'ZZ896REL' AND fiscal_year = 'FY21' ORDER BY id")
        assert [float(r["eps_basic"]) for r in rows] == [76.4, 76.5] and rows[0]["superseded_at"] and rows[1]["superseded_at"] is None
        with pytest.raises(Exception, match="never updated in place"):
            await c.execute("UPDATE reported_eps SET eps_basic = 1 WHERE symbol = 'ZZ896REL'")
        with pytest.raises(Exception, match="never updated in place"):
            await c.execute("UPDATE reported_eps SET superseded_at = now() WHERE symbol = 'ZZ896REL' AND superseded_at IS NOT NULL")


def _fin_section(symbol: str):
    return {"meta": {"symbol": symbol, "statement": "consolidated", "generatedAt": "2026-12-20T10:00:00+00:00"}, "unit": "Cr",
            "yearly": {"pl": {"periods": RELIANCE_PL["periods"], "periodEnds": [f"20{p[2:]}-03-31" for p in RELIANCE_PL["periods"]],
                              "rows": RELIANCE_PL["rows"]}, "bs": {}, "cf": {}}, "quarterly": {"pl": {}}}


async def _seed(st):
    async with st.pool.acquire() as c:
        await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, $4, $5, $6::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", [
                                ("https://x/zz896rel-ar2122.pdf", "ZZ896REL", "Annual report", "Annual Report 2021-22", date(2022, 8, 1),
                                 json.dumps(["Integrated Annual Report 2021-22", RELIANCE_AR])),
                                ("https://x/zz896abc-q4.pdf", "ZZ896ABC", "Results filing", "Q4 FY21 results", date(2021, 4, 30), json.dumps([ABC_Q4])),
                                ("https://x/zz896abc-scan.pdf", "ZZ896ABC", "Results filing", "scan", date(2021, 4, 29), json.dumps(["scanned"])),
                                ("https://x/zz896abc-call.pdf", "ZZ896ABC", "Call transcript", "call", date(2021, 5, 1), json.dumps([ABC_Q4])),
                            ])
    await st.save_sections("ZZ896REL", "consolidated", {"financials": _fin_section("ZZ896REL"),
                                                        "events": {"meta": {"symbol": "ZZ896REL"}, "actions": [BONUS, RIGHTS]}})


@pg
async def test_the_job_reads_the_held_filings_by_rules_never_calls_out_and_refreshes_the_stored_section(store, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    async with store.pool.acquire() as c:          # only these documents: the test database's other kept filings would be read too
        await c.execute("INSERT INTO reported_eps_reads (link, symbol, kind, reader, status) SELECT link, symbol, kind, $1, 'none' FROM document_pages "
                        "WHERE kind = ANY($2::text[]) ON CONFLICT (link) DO NOTHING", RD.READER, list(S.KINDS))
    await _seed(store)
    assert await S.has_work(store) is True
    res = await S.run(store, batch=2)
    assert res["read"] == 3 and res["withValues"] == 2 and res["values"] == 8 and res["companies"] == 2 and res["sectionsRefreshed"] == 1
    assert res["byKind"] == {"Annual report": {"read": 1, "withValues": 1}, "Results filing": {"read": 2, "withValues": 1}}
    async with store.pool.acquire() as c:
        st = dict(await c.fetch("SELECT link, status FROM reported_eps_reads WHERE symbol LIKE 'ZZ896%'"))
        n = await c.fetchval("SELECT count(*) FROM reported_eps WHERE symbol = 'ZZ896ABC' AND superseded_at IS NULL")
        fy21 = await c.fetchrow("SELECT eps_basic, page, source_kind, checked FROM reported_eps WHERE symbol = 'ZZ896REL' AND fiscal_year = 'FY21'")
    assert st == {"https://x/zz896rel-ar2122.pdf": "ok", "https://x/zz896abc-q4.pdf": "ok", "https://x/zz896abc-scan.pdf": "none"} and n == 5
    assert float(fy21["eps_basic"]) == 76.4 and fy21["page"] == 2 and fy21["source_kind"] == "Annual report"
    assert await S.has_work(store) is False and (await S.run(store))["read"] == 0                     # nothing read twice
    hit = await store.get_section("ZZ896REL", "consolidated", "financials")
    body = json.loads(hit[0])
    fy = {y["fiscalYear"]: y for y in body["epsReported"]["years"]}
    assert fy["FY21"]["epsBasic"] == 76.4 and fy["FY21"]["adjusted"]["epsBasic"] == 38.2 and fy["FY21"]["provider"] == 36.33
    assert fy["FY21"]["adjusted"]["actions"] == ["÷2 for the 1:1 bonus, ex-date 28 Oct 2024"]
    assert fy["FY21"]["source"] == {"link": "https://x/zz896rel-ar2122.pdf", "kind": "Annual report", "title": "Annual Report 2021-22",
                                    "filed": "2022-08-01", "page": 2}
    gaps = {m["fiscalYear"]: m["reason"] for m in body["epsReported"]["missing"]}
    assert set(gaps) == {"FY19", "FY23", "FY24", "FY25", "FY26"} and all(gaps.values())                 # every blank says why
    assert body["epsBasis"]["providerKind"] == "later_share_count" and "1,352 crore" in body["epsBasis"]["provider"]
    cov = await S.coverage(store)
    assert cov["companiesWithReportedEps"] >= 2


# ---------------------------------------------------------------------------------------------------- 6. the route
@pg
async def test_the_financials_route_adds_eps_reported_and_basis_beside_the_providers_eps(app):  # noqa: F811
    st = app.state.store
    await _seed(st)
    async with st.pool.acquire() as c:
        await S.keep(c, "ZZ896REL", "https://x/zz896rel-ar2122.pdf", "Annual report", "Annual Report 2021-22", date(2022, 8, 1),
                     RD.read([RELIANCE_AR], date(2022, 8, 1))[0])
    assert await S.refresh_section(st, "ZZ896REL") == 1
    c = new_client(app)
    r = await c.get("/api/stocks/ZZ896REL/financials")
    assert r.status_code == 200
    body = r.json()
    assert body["yearly"]["pl"]["rows"]["eps"] == RELIANCE_PL["rows"]["eps"]                           # the provider's figure, unchanged
    fy21 = next(y for y in body["epsReported"]["years"] if y["fiscalYear"] == "FY21")
    assert (fy21["epsBasic"], fy21["adjusted"]["epsBasic"], fy21["basis"], fy21["source"]["page"]) == (76.4, 38.2, "consolidated", 1)
    assert set(body["epsBasis"]) >= {"provider", "providerKind", "reported", "use"}
    batch = (await c.get("/api/batch/stocks/financials", params={"symbols": "ZZ896REL"})).json()["items"]["ZZ896REL"]
    assert batch == body                                                                            # the Dashboard's batch: the same bytes
    sec = (await c.get("/api/batch/stocks/ZZ896REL/sections", params={"names": "financials,events"})).json()["sections"]["financials"]
    assert sec["body"] == body
    rel = (await c.get("/api/stocks/RELIANCE/financials")).json()                                     # a report built by the worker carries them
    assert "epsReported" in rel and "epsBasis" in rel and rel["epsReported"]["basisAsked"] == "consolidated"
    await c.aclose()


# ---------------------------------------------------------------------------------------------------- 7. FinLit AI
def _route_with_blocks():
    fin = _fin_section("RELIANCE")
    rows = [dict(v, source_link="https://x/ril.pdf", source_kind="Annual report", title="AR 2021-22", filed=date(2022, 8, 1),
                 read_at="2026-12-21T00:00:00+00:00") for v in RD.read([RELIANCE_AR], date(2022, 8, 1))[0]]
    rows.append({"fiscal_year": "FY26", "period_kind": "year", "period": "FY26", "period_end": date(2026, 3, 31), "basis": "consolidated",
                 "eps_basic": 59.69, "eps_diluted": None, "source_link": "https://x/ril-q4fy26.pdf", "source_kind": "Results filing",
                 "title": "Q4 FY26 results", "filed": date(2026, 4, 25), "page": 3, "quote": "Basic 59.69", "role": "current", "checked": "test",
                 "read_at": "2026-12-21T00:00:00+00:00"})
    fin["epsReported"], fin["epsBasis"] = A.block(fin["yearly"]["pl"], rows, [BONUS, RIGHTS], "consolidated", {})
    return json.loads(json.dumps(fin, default=str))


async def test_the_financials_tool_names_the_reported_figures_first_and_the_basis():
    out = await T.run(FakeGateway({"/api/stocks/RELIANCE/financials": _route_with_blocks()}), "get_financials", {"symbol": "RELIANCE", "period": "annual"})
    assert not out["error"]
    text = out["text"]
    assert "use epsReported first" in text and "Name the basis of every EPS figure you give" in text and "Never mix the two" in text
    assert "FY21 Rs 76.4 as reported (consolidated; Rs 38.2 after ÷2 for the 1:1 bonus, ex-date 28 Oct 2024)" in text
    assert "Basis of the eps row: The provider's figure; profit ÷ EPS gives a share count of about 1,352 crore" in text
    assert '"epsReported"' in text and '"epsBasis"' in text
    # the #557 note stays (the per-share figures it describes are still never adjusted again)
    assert "Per-share figures (eps) are already adjusted for every later split, bonus and rights issue" in text
    quarterly = await T.run(FakeGateway({"/api/stocks/RELIANCE/financials": _route_with_blocks()}), "get_financials",
                            {"symbol": "RELIANCE", "period": "quarterly"})
    assert "epsReported" not in quarterly["text"]


async def test_without_reported_figures_the_tool_says_the_eps_row_is_the_providers():
    fin = _fin_section("RELIANCE")
    fin["epsReported"], fin["epsBasis"] = A.block(fin["yearly"]["pl"], [], [BONUS], "consolidated", {"FY26": "the year's filings were not read yet"})
    out = await T.run(FakeGateway({"/api/stocks/RELIANCE/financials": json.loads(json.dumps(fin, default=str))}), "get_financials",
                      {"symbol": "RELIANCE", "period": "annual"})
    assert "No EPS reported in the company's own filings is held" in out["text"] and "the eps row is the provider's figure" in out["text"]
    assert "FY26: the year's filings were not read yet" in out["text"]


def test_the_growth_check_uses_the_companys_own_figures_when_both_years_are_there():
    fin = _route_with_blocks()
    tool = {"profitAndLoss": {"periods": fin["yearly"]["pl"]["periods"], "rows": fin["yearly"]["pl"]["rows"]}, "epsReported": fin["epsReported"]}
    s = {"RELIANCE": growth.series(tool)}
    assert s["RELIANCE"]["eps_reported"] == {20: 31.55, 21: 38.2, 22: 46.0, 26: 59.69}
    assert growth.problems(growth.claims("Reliance's EPS CAGR FY21 to FY26 was 9.3%.", ""), s) == []        # the company's basis
    wrong = growth.problems(growth.claims("Reliance's EPS CAGR FY21 to FY26 was 10.4%.", ""), s)
    assert len(wrong) == 1 and wrong[0].basis == "reported" and round(wrong[0].right, 1) == 9.3 and wrong[0].first == 38.2
    assert "as the company reported it in its own filings, adjusted for later bonuses and splits" in growth.working(wrong[0])
    assert "epsReported" in growth.retry_note(wrong)
    # a year with no reported figure: the provider's row, as before (never mixed)
    old = growth.problems(growth.claims("EPS CAGR FY23 to FY26: 30%", ""), s)
    assert len(old) == 1 and old[0].basis == "" and old[0].first == 49.29
    # revenue is never checked against the EPS series
    assert growth.problems(growth.claims("Revenue CAGR FY21 to FY26: 50%", ""), {"RELIANCE": {"eps_reported": {21: 1.0, 26: 2.0}}}) == []
