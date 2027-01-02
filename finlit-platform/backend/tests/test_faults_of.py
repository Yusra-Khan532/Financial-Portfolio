"""finlit/normalize/faults.py (22 Dec 2026, for #899): every listed fault of one stored report from the same functions that serve it blank, for
A3-odd-2's audit of the deep reports. Shapes as stored on the live site, read on 22 Dec 2026 (Timken, Welspun, Tamilnadu Telecommunication,
Nk Industries, Tega, NDTV)."""
from finlit import snapshot
from finlit.normalize import faults, ratios


def _t(period, periods, rows, ends=None):
    return {"unit": "Cr", "period": period, "periods": periods, "periodEnds": ends or [None] * len(periods), "rows": rows}


def test_timken_copied_quarter_and_welspun_near_copy_and_tntele_unit_years_are_listed():
    q = ["Jun 2024", "Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026"]
    rev = [780.0, 790.0, 800.0, 1089.83, 820.0, 830.0, 840.0, 1089.83]
    timken_q = _t("quarterly", q, {"revenue": rev, "expenses": [r * 0.8 for r in rev], "operating_profit": [r * 0.2 for r in rev],
                                   "net_profit": [r * 0.14 for r in rev], "tax": [r * 0.05 for r in rev],
                                   "profit_before_tax": [r * 0.19 for r in rev]},   # six lines: the copy rule's least (duplicates.COPY_MIN_EQUAL)
                  ["2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31"])
    welent_bs = _t("yearly", ["FY21", "FY22", "FY23", "FY24"], {
        "equity_capital": [148.86, 149.78, 149.78, 136.51], "reserves": [1535.62, 1641.3, 1641.3, 2186.86],
        "total_equity": [1684.48, 1791.08, 1791.08, 2323.37], "minority_interest": [1.28, 2.68, 2.68, 166.81],
        "borrowings": [2141.15, 2514.97, 2514.97, 752.47], "other_liabilities": [961.57, 1585.87, 1585.86, 1706.08],
        "total_liabilities": [3102.72, 4100.84, 4100.83, 2458.55], "total_assets": [4788.48, 5894.6, 5894.59, 4948.73],
        "fixed_assets": [45.66, 38.56, 38.56, 150.44], "cwip": [63.81, 63.81, 63.81, 6.72], "investments": [158.43, 111.1, 111.1, 484.11],
        "inventories": [4.89, 48.07, 48.07, 156.64], "receivables": [134.52, 1779.41, 137.68, 1476.61], "cash": [198.58, 234.24, 234.24, 252.3],
        "current_assets": [1307.35, 1616.97, 1616.96, 2985.36], "current_liabilities": [1014.04, 1449.36, 1449.35, 1585.42]})
    got = faults.faults_of({"quarterly": {"pl": timken_q}, "yearly": {"bs": welent_bs}})
    kinds = {(g["fault"], g["table"], g["period"]) for g in got}
    assert ("copy", "quarterly pl", "Mar 2026") in kinds and ("near_copy", "yearly bs", "FY23") in kinds
    tntele = _t("yearly", [f"FY{19 + i}" for i in range(7)], {"total_assets": [20.63, 18768.35, 18669.02, 18775.21, 17982.11, 16681.85, 16.71]})
    got = faults.faults_of({"yearly": {"bs": tntele}})
    assert [g["period"] for g in got if g["fault"] == "unit_slip_bs"] == ["FY20", "FY21", "FY22", "FY23", "FY24"]


def test_nk_industries_days_from_the_statements_and_the_ratio_blanks_are_listed():
    nk = {"yearly": {"pl": _t("yearly", ["FY25", "FY26"], {"revenue": [16.13, 12.45]}),
                     "bs": _t("yearly", ["FY25", "FY26"], {"receivables": [1620.2, 1620.56], "total_assets": [1700.0, 1701.0]})}}
    got = faults.faults_of(nk)
    days = [g for g in got if g["fault"] == "days_over_bound"]
    assert [g["period"] for g in days] == ["FY25", "FY26"] and days[1]["reason"].startswith("Receivable days 47,510")
    v = {"latest": {"debtor_days": {"value": 47512.0, "label": "Debtor days"}}, "history": {"periods": ["FY26"], "rows": {"debtor_days": [47512.0]}},
         "blanks": {}}
    snapshot._days_bound(v)
    got = faults.faults_of(None, v)
    assert {g["period"] for g in got} == {"debtor_days", "debtor_days FY26"}


def test_tega_and_ndtv_debt_to_equity_handling_is_listed():
    bs = {"periods": ["FY26"], "periodEnds": ["2026-03-31"], "rows": {"borrowings": [317.61], "total_equity": [3407.18]}}
    tega = {"latest": {"debt_to_equity": {"value": 3.59, "period": "TTM", "rule": ratios.RULE_PROVIDER}}, "history": {"rows": {}}, "groups": [],
            "blanks": {}}
    snapshot._de_checks(tega, bs, "TEGA")
    assert [g["fault"] for g in faults.faults_of(None, tega)] == ["de_two_periods"]
    ndtv = {"latest": {"debt_to_equity": {"value": -19.27, "period": "TTM", "rule": ratios.RULE_PROVIDER}}, "history": {"rows": {}}, "groups": [],
            "blanks": {}}
    snapshot._de_checks(ndtv, {"periods": ["FY26"], "periodEnds": ["2026-03-31"], "rows": {"borrowings": [186.02], "total_equity": [128.26]}}, "NDTV")
    assert [g["fault"] for g in faults.faults_of(None, ndtv)] == ["de_not_shown"]


def test_a_clean_report_lists_nothing_and_nothing_is_changed():
    pl = _t("yearly", ["FY24", "FY25", "FY26"], {"revenue": [100.0, 110.0, 121.0], "net_profit": [10.0, 11.0, 12.0], "tax": [3.0, 3.3, 3.6]}, ["2024-03-31", "2025-03-31", "2026-03-31"])
    section = {"yearly": {"pl": pl}}
    before = repr(section)
    assert faults.faults_of(section, {"latest": {}, "blanks": {}}) == [] and repr(section) == before


async def test_faults_for_reads_one_company_as_stored():
    from finlit import jsonx
    from finlit.normalize.faults import faults_for
    tntele = {"yearly": {"bs": _t("yearly", [f"FY{19 + i}" for i in range(7)],
                                  {"total_assets": [20.63, 18768.35, 18669.02, 18775.21, 17982.11, 16681.85, 16.71]},
                                  [f"20{19 + i}-03-31" for i in range(7)])}, "quarterly": {}}

    class Store:                      # Store.get_section's contract: (bytes, etag) or None
        asked = []

        async def get_section(self, symbol, statement, section):
            self.asked.append((symbol, statement, section))
            return (jsonx.dumps(tntele), '"e"') if symbol == "ZZFAULT" and section == "financials" else None
    st = Store()
    got = await faults_for(st, "zzfault")
    assert got["stored"] and got["classes"] == {"unit_slip_bs": ["FY20", "FY21", "FY22", "FY23", "FY24"]}
    assert st.asked == [("ZZFAULT", "consolidated", "financials"), ("ZZFAULT", "consolidated", "ratios")]
    none = await faults_for(st, "ZZNOTHING", "standalone")
    assert none == {"symbol": "ZZNOTHING", "statement": "standalone", "stored": False, "faults": [], "classes": {}}
