"""Task #923 step 5: the balance sheet and cash flow rows read from filings, kept and merged into the yearly tables, with one basis per
series for borrowings (finlit/resultsread/statements.py)."""
import asyncio
import json
from datetime import date, timedelta
from pathlib import Path

from finlit import finedge_end as FE
from finlit.normalize import statements as ST
from finlit.resultsread import bs, cf
from finlit.resultsread import statements as YS

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"
CR = 1e7


def _pages(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))["pages"]


def _techm_rows():
    return YS.plan(bs.read(_pages("techm_sep2026_cons_bs_page.json")), cf.read(_pages("techm_sep2026_cons_cf_page.json")))


def _provider_year(end, borrowings_crore, **extra):
    return dict({"period_end": end, "borrowingsCurrent": 0.0, "borrowingsNoncurrent": borrowings_crore * CR, "assets": 1.0}, **extra)


def test_plan_keeps_every_column_with_its_role_and_the_providers_basis_beside():
    rows = _techm_rows()
    got = {(r["statement"], r["period_end"].isoformat(), r["role"]) for r in rows}
    assert got == {("bs", "2026-09-30", "current"), ("bs", "2026-03-31", "comparative"),
                   ("cf", "2026-09-30", "current"), ("cf", "2025-09-30", "comparative")}
    mar = next(r for r in rows if r["statement"] == "bs" and r["period_end"] == date(2026, 3, 31))
    assert round(mar["row"]["borrowingsInclLeases"] / CR, 2) == 2186.2


def test_the_basis_is_settled_on_a_year_both_hold():
    rows = _techm_rows()
    # the store's FY26 for Tech Mahindra: 2,186.2 crore of borrowings, which is the filing's borrowings plus its leases
    assert YS.borrowings_basis([_provider_year(20260331, 2186.2)], rows) == "inclLeases"
    assert YS.borrowings_basis([_provider_year(20260331, 69.6)], rows) == "filing"
    assert YS.borrowings_basis([_provider_year(20250331, 2000.0)], rows) == "unknown"        # no year both hold
    assert YS.borrowings_basis([_provider_year(20260331, 1500.0)], rows) == "unknown"        # neither definition matches


def test_a_filled_year_keeps_the_series_basis_so_net_debt_never_falls_by_definition():
    rows = _techm_rows()
    # a provider copy whose FY26 is blank as a copy of FY25 (#907): the filing's March 2026 column replaces it, on the series' basis
    provider = [_provider_year(20250331, 2100.0), _provider_year(20260331, 2186.2)]
    merged, done = YS.merge("bs", provider, rows, blanked_ends=["2026-03-31"])
    fy26 = next(r for r in merged if r["period_end"] == 20260331)
    assert done["replaced"] == ["2026-03-31"] and done["borrowingsBasis"] == "inclLeases"
    assert done["definition"].startswith("borrowings with lease liabilities added, the basis of the earlier years")
    assert round(ST._debt(fy26) / CR, 2) == 2186.2               # not 69.6: the definition alone never reads as a fall
    assert round(fy26["borrowingsFiling"] / CR, 2) == 69.6        # the filing's own figure, shown beside
    table = ST.balance_sheet(merged, "yearly")
    assert table["rows"]["borrowings"][-1] == 2186.2 and table["rows"]["borrowings"][-2] == 2100.0
    # the half-year column (30 Sep) is kept but never merged into the yearly table
    assert all(r["period_end"] != 20260930 for r in merged)


def test_a_held_year_is_never_changed_and_an_unknown_basis_leaves_borrowings_blank():
    rows = _techm_rows()
    held = [_provider_year(20260331, 2186.2, equityCapital=1.0)]
    merged, done = YS.merge("bs", held, rows)
    assert merged == held and done == {"filled": [], "replaced": []}
    # the provider lacks FY26 and no year settles the basis: the year is filled, its borrowings left blank with the reason
    merged, done = YS.merge("bs", [_provider_year(20250331, 2100.0)], rows)
    fy26 = next(r for r in merged if r["period_end"] == 20260331)
    assert done["filled"] == ["2026-03-31"] and done["borrowingsBasis"] == "unknown"
    assert "borrowingsCurrent" not in fy26 and "borrowingsNoncurrent" not in fy26
    assert ST.balance_sheet(merged, "yearly")["rows"]["borrowings"][-1] is None
    assert round(fy26["assets"] / CR, 1) == 49369.4


def test_a_restated_column_never_fills_a_year():
    rows = YS.plan(bs.read(_pages("adanient_sep2026_cons_bs_notes.json")), [])
    assert {r["role"] for r in rows if r["period_end"] == date(2026, 3, 31)} == {"restated"}
    merged, done = YS.merge("bs", [], rows)
    assert merged == [] and done["filled"] == []


def test_half_year_cash_flows_are_kept_and_never_merged_as_a_year():
    rows = _techm_rows()
    merged, done = YS.merge("cf", [], rows)
    assert merged == [] and done["filled"] == []
    fy = [{"statement": "cf", "period_end": date(2026, 3, 31), "role": "current", "kind": "FY", "row": {"netCashFlow": 5.0}}]
    merged, done = YS.merge("cf", [], fy)
    assert merged == [{"netCashFlow": 5.0, "period_end": 20260331}] and done["filled"] == ["2026-03-31"] and "borrowingsBasis" not in done


# ------------------------------------------------------------------------------------------------ the store (a fake connection)
class _Conn:
    def __init__(self):
        self.rows = []

    async def fetchrow(self, sql, symbol, basis, statement, end):
        for r in self.rows:
            if (r["symbol"], r["basis"], r["statement"], r["period_end"]) == (symbol, basis, statement, end) and r["superseded_at"] is None:
                return r
        return None

    async def fetch(self, sql, symbol, basis, statement):
        return [r for r in sorted(self.rows, key=lambda x: x["period_end"]) if (r["symbol"], r["basis"], r["statement"]) == (symbol, basis, statement)
                and r["superseded_at"] is None]

    async def execute(self, sql, *a):
        if sql.startswith("UPDATE filing_statement_rows SET superseded_at"):
            next(r for r in self.rows if r["id"] == a[0])["superseded_at"] = "now"
        elif sql.startswith("INSERT INTO filing_statement_rows"):
            self.rows.append({"id": len(self.rows) + 1, "symbol": a[0], "basis": a[1], "statement": a[2], "period_end": a[3], "row": a[4],
                              "role": a[6], "filed": a[8], "superseded_at": None})
        else:
            raise AssertionError(sql)


class _Acq:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Store:
    def __init__(self, conn):
        self.pool = type("P", (), {"acquire": lambda _s: _Acq(conn)})()


def test_keep_never_updates_in_place_and_a_current_outranks_a_comparative_and_a_restated():
    c = _Conn()
    rows = _techm_rows()
    assert asyncio.run(YS.keep(c, "TECHM", "l1", date(2026, 10, 20), rows)) == 4
    assert asyncio.run(YS.keep(c, "TECHM", "l1", date(2026, 10, 20), rows)) == 0            # unchanged
    later = [dict(r, role="restated", row={"assets": 1.0}) for r in rows if r["role"] == "comparative"]
    assert asyncio.run(YS.keep(c, "TECHM", "l2", date(2027, 1, 20), later)) == 0             # a restated never displaces a comparative
    assert len(c.rows) == 4 and {r["statement"] for r in c.rows} == {"bs", "cf"}


def test_supplement_fills_the_bundle_and_marks_the_provider_years_after_the_end():
    c = _Conn()
    asyncio.run(YS.keep(c, "TECHM", "l1", date(2026, 10, 20), _techm_rows()))
    bundle = {"statement": "consolidated", "bs_annual": {"financials": [_provider_year(20250331, 2100.0)]}, "cf_annual": {"financials": []}}
    asyncio.run(YS.supplement(_Store(c), "TECHM", bundle, today=date(2026, 12, 20)))
    assert [r["period_end"] for r in bundle["bs_annual"]["financials"]] == [20250331, 20260331]
    assert bundle["_filingYears"]["bs"]["filled"] == ["2026-03-31"] and "providerYears" not in bundle["_filingYears"]["bs"]
    after = {"statement": "consolidated", "bs_annual": {"financials": [_provider_year(20250331, 2100.0)]}, "cf_annual": {"financials": []}}
    asyncio.run(YS.supplement(_Store(c), "TECHM", after, today=FE.LAST_DAY + timedelta(days=1)))
    assert after["_filingYears"]["bs"]["providerYears"] == ["2025-03-31"]
    assert after["_filingYears"]["bs"]["providerNote"] == f"provider figures as of {FE.LAST_DAY_TEXT}"
    broken = {"statement": "consolidated"}
    asyncio.run(YS.supplement(object(), "TECHM", broken))                                    # no pool: logged, the bundle as it was
    assert broken == {"statement": "consolidated"}


def test_every_report_build_merges_the_filed_years_and_the_summary_names_them():
    root = Path(__file__).resolve().parents[1] / "finlit"
    src = (root / "worker.py").read_text(encoding="utf-8")
    body = src[src.index("async def _build_sections"):src.index("def refused_periods")]
    assert body.index("filing_rows.supplement(") < body.index("filing_years.supplement(") < body.index("snapshot.build(")
    assert '"filingYears": bundle.get("_filingYears")' in (root / "snapshot.py").read_text(encoding="utf-8")
    sql = (root / "migrations" / "333_filing_statements.sql").read_text(encoding="utf-8")
    assert "statement IN ('pl_quarterly', 'bs', 'cf')" in sql and "role IN ('current', 'comparative', 'restated')" in sql
