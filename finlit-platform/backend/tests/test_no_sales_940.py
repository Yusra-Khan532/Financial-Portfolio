"""Task #940: a company whose results hold no revenue from operations was shown its other income as Revenue. The revenue is 0 when the results
state it as zero and blank when they state none; nothing is worked out from it, and every reader says so. Figures of STCINDIA are its own
(FY26 results filing: revenue from operations 0.00, other income 9,622.81 lakh); every other company here is made up."""
import pytest

from finlit.normalize import sanity, statements

CR = 1e7
RATIO = "not meaningful without revenue from operations"
TINY = "not meaningful on a revenue below ₹0.01 crore"


def raw(year, revenue, other, expenses=50.0, **more):
    income = (revenue or 0) + other
    r = {"period_end": f"20{year}-03-31", "year": 2000 + year, "otherIncome": other * CR, "income": income * CR, "expenses": expenses * CR,
         "profitBeforeTax": (income - expenses) * CR, "profitLossForPeriod": (income - expenses) * CR, "financeCosts": 0, "depreciationAndAmortisation": 1 * CR}
    if revenue is not None:
        r["revenueFromOperations"] = revenue * CR
    return {**r, **more}


def stored(revenue, other, total, op, exp, fin=0.0, dep=0.0, period="yearly"):
    n = len(revenue)
    return {"period": period, "periods": [f"FY{26 - n + 1 + i}" for i in range(n)], "periodEnds": [f"20{26 - n + 1 + i}-03-31" for i in range(n)],
            "rows": {"revenue": revenue, "other_income": other, "total_income": total, "operating_profit": op, "expenses": exp,
                     "finance_costs": [fin] * n, "depreciation": [dep] * n, "net_profit": [1.0] * n}}


# ---------------------------------------------------------------------------------------------- where the table is built
def test_other_income_is_never_revenue_when_the_results_state_zero():
    t = statements.profit_and_loss([raw(25, 0, 125.08), raw(26, 0, 96.22)], "yearly")
    assert t["rows"]["revenue"] == [0.0, 0.0], "0 is shown, and the row is kept though every year of it is zero"
    assert t["rows"]["other_income"] == t["rows"]["total_income"] == [125.08, 96.22], "total and other income as they were"
    assert t["rows"]["operating_profit"] == [-49.0, -49.0]
    assert t["flagged"][-1] == {"period": "FY26", "periodEnd": "2026-03-31", "rule": "no_sales", "ratios": RATIO, "totalIncome": 96.22,
                                "note": "no revenue from operations in the company's results"}


def test_revenue_is_blank_with_its_reason_when_the_results_state_none():
    t = statements.profit_and_loss([raw(25, 40.0, 1.0), raw(26, None, 0.6)], "yearly")
    assert t["rows"]["revenue"] == [40.0, None] and t["flagged"][0]["note"] == "the filing states no revenue from operations"


def test_a_missing_revenue_line_beside_a_larger_income_is_left_as_it_was():
    t = statements.profit_and_loss([raw(26, None, 2.0, income=100 * CR)], "yearly")
    assert t["rows"]["revenue"] == [100.0] and "flagged" not in t, "the income is not the other income: not this fault"


@pytest.mark.parametrize("row,revenue", [
    ({"income": 131 * CR, "otherIncome": 16 * CR, "interestEarned": 115 * CR, "expenditureExcludingProvisions": 103 * CR}, 115.0),      # a bank
    ({"income": 16 * CR, "otherIncome": 16 * CR, "expenditureExcludingProvisions": 3 * CR}, 16.0),                                        # a bank's odd quarter
    ({"revenueFromOperations": 0, "interestEarned": 80 * CR, "income": 82 * CR, "otherIncome": 2 * CR, "expenses": 60 * CR}, 80.0),       # an NBFC
    ({"premiumEarned": 5200 * CR, "operatingProfitOrLoss": 502 * CR, "income": 5900 * CR, "otherIncome": 5900 * CR}, 5900.0),             # an insurer
    ({"netPremiumIncome": 215 * CR, "income": 238 * CR}, 238.0),                                                                          # a life insurer
])
def test_lenders_and_insurers_keep_their_revenue(row, revenue):
    t = statements.profit_and_loss([{"period_end": "2026-03-31", "year": 2026, "profitLossForPeriod": CR, **row}], "yearly")
    assert t["rows"]["revenue"] == [revenue] and "flagged" not in t


def test_an_ordinary_company_and_an_empty_period_are_unchanged():
    t = statements.profit_and_loss([raw(24, 38.0, 2.0), raw(25, 40.0, 2.0)], "yearly")
    assert t["rows"]["revenue"] == [38.0, 40.0] and "flagged" not in t
    empty = {"period_end": "2026-03-31", "year": 2026, "revenueFromOperations": 0, "income": 0, "otherIncome": 0, "expenses": 0}
    assert "flagged" not in statements.profit_and_loss([raw(25, 40.0, 2.0), empty], "yearly")


# ---------------------------------------------------------------------------------------------- a report stored before the rule
def test_a_stored_table_is_corrected_on_read_once():
    t = stored([10.0, 95.81, 125.08, 96.22], [1.0, 95.81, 125.08, 96.22], [11.0, 95.81, 125.08, 96.22], [4.0, -45.0, -50.0, -44.18], [7.0, 46.0, 51.0, 45.18], dep=1.0)
    out, added = sanity.guard_pl(t)
    assert out["rows"]["revenue"] == [10.0, 0.0, 0.0, 0.0] and [e["period"] for e in added] == ["FY24", "FY25", "FY26"]
    assert {k: v for k, v in out["rows"].items() if k != "revenue"} == {k: v for k, v in t["rows"].items() if k != "revenue"}
    assert t["rows"]["revenue"][-1] == 96.22, "the stored table itself is not touched"
    assert sanity.guard_pl(out) == (out, []), "a second read changes nothing"


@pytest.mark.parametrize("name,t", [
    ("revenue earned beside an equal other income", stored([50.0], [50.0], [100.0], [10.0], [40.0])),
    ("an insurer: its own operating result", stored([5900.0], [5900.0], [5900.0], [502.0], [5000.0])),
    ("a bank: income less costs", stored([16.0], [16.0], [16.0], [13.0], [3.0])),
    ("0.01 crore: rounding alone makes the three equal", stored([0.01], [0.01], [0.01], [-0.04], [0.04])),
    ("nothing at all", stored([None], [0.0], [0.0], [0.0], [0.0])),
])
def test_what_the_reading_of_a_stored_table_leaves_alone(name, t):
    assert sanity.guard_pl(t) == (t, []), name


def test_stored_built_and_quarterly_tables_agree():
    built = statements.profit_and_loss([raw(25, 40.0, 2.0), raw(26, 0, 9.0)], "yearly")
    old = {**{k: v for k, v in built.items() if k != "flagged"}, "rows": {**built["rows"], "revenue": [40.0, 9.0]}}
    assert sanity.guard_pl(old)[0] == built
    q = statements.profit_and_loss([raw(26, 0, 9.0)], "quarterly")
    assert q["rows"]["revenue"] == [0.0] and q["flagged"][0]["rule"] == "no_sales"


# ---------------------------------------------------------------------------------------------- nothing is worked out from it
def _tables():
    pl = statements.profit_and_loss([raw(y, r, 9.0, expenses=float(y)) for y, r in ((21, 30.0), (22, 32.0), (23, 35.0), (24, 38.0), (25, 40.0), (26, 0))], "yearly")
    ends = ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"]
    q = statements.profit_and_loss([{**raw(26, r, 2.0, expenses=1.5 + i), "period_end": e} for i, (r, e) in enumerate(zip((11.0, 0, 0, 0, 0), ends))], "quarterly")
    return pl, q


def test_no_margin_growth_or_price_to_sales_in_the_ratio_view():
    pl, q = _tables()
    cell = lambda v, p: {"value": v, "period": p, "label": "x"}  # noqa: E731
    view = {"latest": {"opm": cell(48.6, "FY26"), "net_margin": cell(20.0, "FY26"), "sales_growth_latest": cell(102.1, "FY26"), "sales_cagr": cell(9.0, "5Y"),
                       "ps": cell(6.0, "TTM"), "roe": cell(3.0, "FY26")},
            "history": {"periods": ["FY25", "FY26"], "rows": {"net_margin": [4.0, 20.0], "ps": [3.0, 6.0], "roe": [2.0, 3.0]}}, "blanks": {}}
    sanity.blank_ratio_view(view, pl, q)
    assert set(view["latest"]) == {"roe"} and view["history"]["rows"] == {"net_margin": [4.0, None], "ps": [3.0, None], "roe": [2.0, 3.0]}
    assert view["blanks"]["opm"] == view["blanks"]["sales_cagr"] == RATIO and view["blanks"]["ps"] == f"P/S is {RATIO}."


def test_the_screener_and_the_quarter_block_give_none():
    from finlit.screener import compute as sc
    pl, q = _tables()
    latest = {"operating_margin": 48.6, "net_margin": 20.0, "sales_growth_latest": 102.1, "revenue_cagr_3y": 40.0, "revenue_cagr_5y": 9.0, "ps": 6.0, "roe": 3.0}
    m = sc.compute({"financials": {"yearly": {"pl": pl}, "quarterly": {"pl": q}}, "ratios": {"latest": {k: {"value": v} for k, v in latest.items()}}})
    assert m["revenue"] == 0.0 and m["q_revenue"] == 0.0 and m["roe"] == 3.0
    for k in ("operating_margin", "net_margin", "sales_growth", "sales_cagr_3y", "sales_cagr_5y", "ps", "asset_turnover", "sales_ps", "q_sales_yoy", "q_sales_qoq", "q_opm", "q_npm"):
        assert m.get(k) is None, k


def test_a_report_stored_before_the_rule_reads_the_same_in_the_screener():
    from finlit.screener import compute as sc
    pl, q = _tables()
    old = lambda t: {**{k: v for k, v in t.items() if k != "flagged"}, "rows": {**t["rows"], "revenue": [r or i for r, i in zip(t["rows"]["revenue"], t["rows"]["total_income"])]}}  # noqa: E731
    run = lambda a, b: sc.compute({"financials": {"yearly": {"pl": a}, "quarterly": {"pl": b}}, "ratios": {}})  # noqa: E731
    assert run(old(pl), old(q)) == run(pl, q)


def test_growth_measures_elsewhere_give_none_to_or_from_a_zero_revenue():
    from finlit import alertengine, plflags
    from finlit.analytics import derived
    from finlit.ask import promises
    from finlit.outlook.model import Hist, revenue_growth
    assert alertengine.quarter_gap({"revenue": [10, 1, 1, 1, 0.0], "net_profit": [1, 1, 1, 1, 2]}) is None
    assert plflags._rev_move(0.0, 10.0) is None and plflags._rev_move(5.0, 0.0) is None and plflags._rev_move(5.0, 10.0).pct == -50
    pl, q = _tables()
    d = derived.compute(pl, {}, {}, {}, {}, None, None, pl_q=q)
    assert all(d.get(k) is None for k in ("opm", "npm", "sales_growth_latest", "revenue_cagr_3y", "revenue_cagr_5y", "sales_cagr"))
    qs = {(26, 1): {"revenue": 0.0}, (25, 1): {"revenue": 10.0}}
    assert promises.measure("revenue_growth", qs, [(26, 1)]) is None
    h = Hist.__new__(Hist)
    object.__setattr__(h, "fy", ["FY26", "FY25"])
    object.__setattr__(h, "revenue", [40.0, 0.0])
    assert revenue_growth(h, 1)[0] is None


def test_the_results_page_names_the_reason():
    from datetime import date
    from finlit import results
    decl = results.Decl(date=date(2026, 7, 30), confirmed=True, company="Example Ltd")
    row = results.build_row("X", decl, {"name": "Example Ltd"}, {"q_revenue": 0.0, "q_net_profit": 1.0, "q_sales_yoy": -100.0, "q_opm": 5.0, "q_no_sales": 1.0}, date(2026, 6, 30), date(2026, 8, 1), None, [])
    assert row["revenue"] == 0 and row["revenueYoY"] is None and row["opm"] is None and row["ratiosWhy"] == RATIO
    assert results.not_judged_why({**row, "verdict": None}) == "No revenue from operations"
    # a real revenue under about 50,000 rupees is stored as 0.00 without the flag: never called "no revenue"
    row = results.build_row("X", decl, {"name": "Example Ltd"}, {"q_revenue": 0.0, "q_net_profit": 1.0, "q_sales_yoy": -100.0}, date(2026, 6, 30), date(2026, 8, 1), None, [])
    assert row["revenueYoY"] is None and row["revenueNote"] == "revenue below ₹0.01 crore" and row["ratiosWhy"] == TINY
    assert results.not_judged_why({**row, "verdict": None}) == "Revenue below ₹0.01 crore"


def test_the_quarter_block_carries_the_flag_and_the_screener_does_not_store_it():
    from finlit.screener import compute as sc
    _, q = _tables()
    rounded = {**{k: v for k, v in q.items() if k != "flagged"}, "rows": {**q["rows"], "revenue": [11.0, 0.0, 0.0, 0.0, 0.0], "operating_profit": [None] * 5}}
    assert sc.quarter_block(q)["q_no_sales"] == 1.0 and "q_no_sales" not in sc.quarter_block(rounded)
    assert sc.quarter_block(rounded)["q_sales_yoy"] is None
    assert "q_no_sales" not in sc.compute({"financials": {"yearly": {}, "quarterly": {"pl": q}}, "ratios": {}})


def test_the_advanced_charts_name_the_right_reason():
    from datetime import date
    from finlit.advanced import catalog, derive
    pl, _ = _tables()
    why = lambda t: derive.latest({"financials": {"yearly": {"pl": t}}}, {}, date(2026, 12, 27))["ax_miss"]  # noqa: E731
    m = why(pl)
    assert m["opm"] == m["g_rev"] == "no_sales"
    m = why({k: v for k, v in pl.items() if k != "flagged"})
    assert m["opm"] == m["g_rev"] == "tiny_revenue" and catalog.REASONS["tiny_revenue"] == "Not meaningful on a revenue below ₹0.01 crore."


# ---------------------------------------------------------------------------------------------- said in plain words
def _sections():
    pl, q = _tables()
    return {"yearly": {"pl": pl}, "quarterly": {"pl": q}, "meta": {"statement": "standalone"}}


def test_the_server_text_says_it_plainly():
    from finlit import seo
    f = seo.company_facts({"financials": _sections(), "summary": {"meta": {"statement": "standalone"}}})
    html = seo._company_lead("Example Limited", "EXAMPLE", f, None)[0]
    assert "it had no revenue from operations; its total income was ₹2.00 crore and net profit was" in html
    assert "Revenue was ₹30 crore in FY21. In FY26 it had no revenue from operations; its total income was ₹9.00 crore." in html
    assert "revenue was ₹" not in html and "Revenue went from" not in html


def test_finlit_ai_says_it_plainly():
    from finlit.ask import companyexplain, resultscard
    from finlit.mcp.tools import sanity_notes
    fin = _sections()
    said = "no revenue from operations in the company's results; total income was ₹2.00 crore"
    (line,) = [x for x in resultscard.figure_lines(fin, False) if x.startswith("- Revenue")]
    assert said in line and "%" not in line
    rows = companyexplain.quarter_rows(fin, False)
    assert f". It had {said}" in companyexplain.verdict("Example", rows)
    (note,) = sanity_notes(fin["quarterly"]["pl"], 4)
    assert f"Jun 2026 ({said})" in note and "never call other income or total income revenue" in note


def test_the_report_pdf_says_it_plainly():
    import re
    from datetime import datetime, timezone
    from finlit import report_pdf
    from test_report_pdf import _text
    rep = {"symbol": "EXAMPLE", "statement": "standalone", "sections": {"summary": {"profile": {"name": "Example Limited"}, "meta": {"symbol": "EXAMPLE"}}, "financials": _sections()}}
    text = re.sub(r"\s+", " ", " ".join(_text(report_pdf.render_report_pdf(rep, generated_at=datetime(2026, 12, 27, tzinfo=timezone.utc)))))
    assert "FY26: no revenue from operations in the company's results; total income was ₹9.00 crore." in text
    assert "Jun 2026: no revenue from operations" in text and "100.0%" not in text


def test_amounts_are_grouped_the_indian_way():
    assert [sanity.indian(v) for v in (2.0, 9622.81, 1234567.8, -100.0)] == ["2.00", "9,622.81", "12,34,567.80", "-100.00"]


# ---------------------------------------------------------------------------------------------- the one-time queue of the reports concerned
def _old(t):
    return {**{k: v for k, v in t.items() if k != "flagged"},
            "rows": {**t["rows"], "revenue": [r or i for r, i in zip(t["rows"]["revenue"], t["rows"]["total_income"])]}}


async def test_only_the_reports_that_showed_other_income_are_queued(monkeypatch):
    import contextlib
    import json
    from finlit import nosales_queue
    pl, q = _tables()
    fixed = {"yearly": {"pl": pl}, "quarterly": {"pl": q}}
    bodies = {"OLDYEAR": {"yearly": {"pl": _old(pl)}, "quarterly": {"pl": q}}, "OLDQUARTER": {"yearly": {"pl": pl}, "quarterly": {"pl": _old(q)}}, "REBUILT": fixed,
              "ORDINARY": {"yearly": {"pl": statements.profit_and_loss([raw(25, 40.0, 2.0)], "yearly")}, "quarterly": {}}}

    class Conn:
        async def fetch(self, sql, *args):
            if args:
                return [{"symbol": s, "statement": st, "body": json.dumps(bodies[s])} for s, st in zip(*args)]
            return [{"symbol": s, "statement": "consolidated"} for s in bodies]

        async def fetchrow(self, sql):
            return {"n": 3, "mid": 4200.0, "slow": 9000.0, "calls": 16}

    class Store:
        low = []

        class pool:
            @staticmethod
            @contextlib.asynccontextmanager
            async def acquire():
                yield Conn()

        async def enqueue_low(self, sym, statement):
            self.low.append((sym, statement))
            return True
    st = Store()
    got = await nosales_queue.run(st)
    assert not st.low and got.pop("pastBuilds") == {"builds": 3, "secondsMiddle": 4.2, "secondsSlowTenth": 9.0, "requestsMiddle": 16}, "without --go it only counts"
    assert got == {"reports": 2, "newestPeriodWrong": 2, "queued": 0, "left": 2, "reportList": ["OLDYEAR|consolidated", "OLDQUARTER|consolidated"]}
    assert (await nosales_queue.run(st, go=True, most=1))["left"] == 1 and st.low == [("OLDYEAR", "consolidated")]
