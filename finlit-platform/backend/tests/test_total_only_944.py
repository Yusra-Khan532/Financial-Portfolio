"""Task #944: the second source's "revenue" is total income. The answer below is built from its documented form and its public pages (figures of
Lenskart, FY23 to FY25, as both print them); the LIVE answer of the income statement had not been seen when this was written."""
from datetime import date

import pytest

from finlit import upstox
from finlit.normalize import sanity, statements

CR = 1e7
WHY = "not worked out, because revenue from operations is not known"
YEARS = ("Mar 2023", "Mar 2024", "Mar 2025")


def pts(vals, periods=YEARS):
    return [{"period": p, "value": v} for p, v in zip(periods, vals)]


def answer(full=True, total=(3927.98, 5609.87, 7009.28), **lines):
    a = {"type": "consolidated", "time_period": "yearly", "units_in": "crore", "income_statement": [
        {"category": "revenue", "history": pts(total)}, {"category": "net_profit", "history": pts((-63.76, -10.15, 297.34))}]}
    if full:
        rows = {"Revenue": (3788.03, 5427.70, 6652.52), "Other Income": (139.95, 182.17, 356.76), "Total Revenue": (3927.98, 5609.87, 7009.28),
                "Total Expenses": (4025.0, 5550.0, 6600.0), "Profit Before Tax": (-97.02, 59.0, 409.28), "Tax": (3.0, 70.0, 88.0),
                "Profit After Tax": (-59.68, -10.15, 297.34), "EPS - Diluted": (-0.4, -0.1, 1.8), **lines}
        a["full_statement"] = [{"particular": k, "history": pts(v)} for k, v in rows.items() if v is not None]
    return a


def provider(y, revenue, other, profit, **more):
    return {"period_end": f"20{y}-03-31", "year": 2000 + y, "revenueFromOperations": revenue * CR, "otherIncome": other * CR, "income": (revenue + other) * CR,
            "expenses": (revenue - 10) * CR, "financeCosts": 0, "depreciationAndAmortisation": CR, "profitLossForPeriod": profit * CR, **more}


# ---------------------------------------------------------------------------------------------- reading the source's answer
def test_a_year_takes_its_true_revenue_from_the_full_statement_of_the_same_answer():
    r = upstox.income_rows(answer(), yearly=True)[-1]
    assert [r[k] / CR for k in ("revenueFromOperations", "otherIncome", "income", "expenses", "taxExpense", "profitBeforeTax")] == pytest.approx(
        [6652.52, 356.76, 7009.28, 6600.0, 88.0, 409.28])
    assert r["profitLossForPeriod"] == 297.34 * CR and "eps" not in r and upstox.TOTAL_ONLY not in r
    t = statements.profit_and_loss(upstox.income_rows(answer(), yearly=True), "yearly")
    assert t["rows"]["revenue"] == [3788.03, 5427.70, 6652.52] and "flagged" not in t
    assert "operating_profit" not in t["rows"], "interest and depreciation are not sent, so no operating profit is claimed"
    assert upstox.income_rows(answer(), yearly=True)[1].get("profitBeforeTax") is None, "59.00 is not 5,609.87 less 5,550.00: not taken"


@pytest.mark.parametrize("name,payload,yearly", [
    ("no full statement", answer(full=False), True),
    ("its lines do not add up", answer(Revenue=(3000.0, 5000.0, 6000.0)), True),
    ("it is not the total the summary holds", answer(total=(3930.0, 5612.0, 7012.0)), True),
    ("other income is missing", answer(**{"Other Income": None}), True),
    ("a quarterly request: the full statement is yearly whatever is asked", answer(), False),
])
def test_without_proof_only_total_income_is_taken_never_a_revenue(name, payload, yearly):
    rows = upstox.income_rows(payload, yearly=yearly)
    assert all("revenueFromOperations" not in r and r[upstox.TOTAL_ONLY] and r["income"] for r in rows), name
    t = statements.profit_and_loss(rows, "yearly")
    assert not any(t["rows"].get("revenue") or []) and t["rows"]["total_income"] == [round(r["income"] / CR, 2) for r in rows]
    assert {e["rule"] for e in t["flagged"]} == {"total_only"} and t["flagged"][-1]["ratios"] == WHY


@pytest.mark.parametrize("payload", [None, [], {}, "x", {"income_statement": None}, {"income_statement": [{"category": "revenue", "history": [None, {"period": "?"}]}],
                                     "full_statement": [None, {"particular": None}, {"particular": "Revenue", "history": [None, {"period": "Mar 2025", "value": "--"}]}]}])
def test_an_unreadable_answer_gives_nothing(payload):
    assert upstox.income_rows(payload, yearly=True) == []


def test_the_marks_are_the_same_in_both_modules():
    assert (upstox.TOTAL_ONLY, upstox.NO_COSTS) == (statements.TOTAL_ONLY, statements.NO_COSTS)


async def test_the_nightly_check_and_the_reader_agree_on_what_the_figure_is():
    """Fails when only one side changes: the check must compare the source's figure as total income, from the very rows the reader makes."""
    from finlit import datachecks as DC

    class Up:
        async def resolve(self, *a):
            return {"isin": "X"}

        async def statement(self, *a):
            return {"income_statement": [{"category": "revenue", "history": pts((110.0,), ("Sep 2026",))}, {"category": "net_profit", "history": pts((12.0,), ("Sep 2026",))}]}
    got = await DC.upstox_quarter(Up(), "ZZA", "A", None)
    assert got == {"periodEnd": "2026-09-30", "totalIncome": 110.0, "netProfit": 12.0}
    fin = {"quarterly": {"pl": {"periodEnds": ["2026-09-30"], "rows": {"revenue": [80.0], "total_income": [110.0], "net_profit": [12.0]}}}}
    assert DC.check_sources("ZZA", {"quarter": DC.latest_quarter(fin)}, got)[0] == []


# ---------------------------------------------------------------------------------------------- beside the main provider's years
def test_older_years_are_judged_on_total_income_and_net_profit():
    fe = [provider(25, 6652.52, 356.76, 297.34), provider(26, 8814.04, 174.29, 500.0)]
    longer = upstox.extend_history(fe, upstox.income_rows(answer(), yearly=True))
    t = statements.profit_and_loss(longer, "yearly")
    assert t["periods"] == ["FY23", "FY24", "FY25", "FY26"] and t["rows"]["revenue"] == [3788.03, 5427.70, 6652.52, 8814.04]
    far = [provider(25, 6652.52, 1356.76, 297.34)]
    assert upstox.extend_history(far, upstox.income_rows(answer(), yearly=True)) is None, "its total income is another company's"


def test_an_insurer_keeps_total_income_as_revenue_and_a_bank_stays_unknown():
    ins = {"period_end": "2025-03-31", "year": 2025, "operatingIncome": 7009.28 * CR, "premiumEarned": 6000 * CR, "income": 7009.28 * CR, "profitLossForPeriod": 297.34 * CR}
    t = statements.profit_and_loss(upstox.extend_history([ins], upstox.income_rows(answer(), yearly=True)), "yearly")
    assert t["rows"]["revenue"] == [3927.98, 5609.87, 7009.28] and "flagged" not in t
    bank = {"period_end": "2025-03-31", "year": 2025, "interestEarned": 6000 * CR, "expenditureExcludingProvisions": 5000 * CR, "income": 7009.28 * CR, "profitLossForPeriod": 297.34 * CR}
    t = statements.profit_and_loss(upstox.extend_history([bank], upstox.income_rows(answer(), yearly=True)), "yearly")
    assert t["rows"]["revenue"] == [None, None, 6000.0] and [e["period"] for e in t["flagged"]] == ["FY23", "FY24"]


# ---------------------------------------------------------------------------------------------- a quarter proved by the company's own filing
def _quarter(**kw):
    return {"period_end": date(2026, 9, 30), "overrides": [], "link": "https://example.test/filing.pdf",
            "row": {"revenueFromOperations": 80 * CR, "otherIncome": 30 * CR, "income": 110 * CR, "expenses": 95 * CR, "profitLossForPeriod": 12 * CR, **kw}}


def test_a_quarter_is_taken_whole_from_the_filing_only_when_both_figures_are_equal():
    from finlit.resultsread import store as ST
    second = [{"period_end": "2026-09-30", "year": 2027, "income": 110 * CR, "profitLossForPeriod": 12 * CR, upstox.TOTAL_ONLY: True}]
    rows, done = ST.merge(second, [_quarter()])
    assert rows[0]["revenueFromOperations"] == 80 * CR and upstox.TOTAL_ONLY not in rows[0] and "filing.pdf" in done["changed"][0]
    for other in (_quarter(income=111 * CR), _quarter(profitLossForPeriod=13 * CR), _quarter(revenueFromOperations=None)):
        rows, done = ST.merge(second, [other])
        assert rows == second and not done["changed"]


# ---------------------------------------------------------------------------------------------- a report stored before
def _stored():
    n = None
    return {"period": "yearly", "periods": ["FY23", "FY24", "FY25", "FY26"], "periodEnds": [f"202{y}-03-31" for y in (3, 4, 5, 6)],
            "rows": {"revenue": [3927.98, 5609.87, 7009.28, 8814.04], "other_income": [n, n, n, 174.29], "total_income": [n, n, n, 8988.33], "expenses": [n, n, n, 8287.9],
                     "operating_profit": [n, n, n, 1752.98], "profit_before_tax": [n, n, n, 684.73], "net_profit": [-63.76, -10.15, 297.34, 500.0], "eps": [n, n, n, 2.84]}}


def test_a_stored_year_moves_to_total_income_on_reading_and_nothing_else_changes():
    t = _stored()
    out, added = sanity.guard_pl(t)
    assert out["rows"]["revenue"] == [None, None, None, 8814.04] and out["rows"]["total_income"] == [3927.98, 5609.87, 7009.28, 8988.33]
    assert {k: v for k, v in out["rows"].items() if k not in ("revenue", "total_income")} == {k: v for k, v in t["rows"].items() if k not in ("revenue", "total_income")}
    assert sanity.guard_pl(out) == (out, []) and len(added) == 3 and t["rows"]["revenue"][0] == 3927.98
    insurer = {**t, "rows": {"revenue": [81598.48, 132631.41, 117118.67, 112965.88], "total_income": [None, None, 117118.67, 112965.88],
                             "expenses": [None, None, 114124.21, 109676.51], "net_profit": [1.0, 2.0, 3.0, 4.0]}}
    assert sanity.guard_pl(insurer) == (insurer, []), "an insurer's revenue is its total income"


def test_no_growth_across_the_seam_and_no_margin_from_an_earlier_year():
    from finlit.analytics import derived
    from finlit.screener import compute as sc
    run = lambda t: sc.compute({"financials": {"yearly": {"pl": t}}, "ratios": {"latest": {"sales_growth_latest": {"value": 25.7}}}})  # noqa: E731
    m = run(_stored())
    assert m["revenue"] == 8814.04 and m.get("sales_growth") is None and m.get("sales_cagr_3y") is None
    assert run(sanity.guard_pl(_stored())[0]) == m, "stored before the rule or read after it: the same"
    old = {**_stored(), "periods": ["FY24", "FY25", "FY26", "FY27"], "rows": {k: [v[3], *v[:3]] for k, v in _stored()["rows"].items()}}
    pl = sanity.guard_pl(old)[0]
    d = derived.compute(pl, {}, {}, {}, {}, None, None)
    assert d.get("opm") is None and d.get("npm") is None, "the latest year has no revenue: never the margin of FY24"
    view = {"latest": {"ps": {"value": 5.0, "period": "FY27"}, "sales_growth_latest": {"value": 3.0, "period": "FY27"}},
            "history": {"periods": ["FY24", "FY27"], "rows": {"net_margin": [5.0, 4.2]}}, "blanks": {}}
    sanity.blank_ratio_view(view, pl)
    assert view["latest"] == {} and view["blanks"]["ps"] == f"P/S is {WHY}." and view["history"]["rows"]["net_margin"] == [5.0, 4.2]


def test_every_text_gives_the_total_income_and_never_says_no_revenue():
    from finlit import results, seo
    from finlit.advanced import derive
    from finlit.ask import companyexplain, resultscard
    from finlit.mcp.tools import sanity_notes
    from finlit.screener.compute import quarter_block
    q = {"period": "quarterly", "periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
         "periodEnds": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"], "rows": {"revenue": [90.0, 95.0, 99.0, 104.0, 110.0], "net_profit": [9.0, 9.5, 10.0, 11.0, 12.0]}}
    y = {**_stored(), "periods": ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"], "periodEnds": [f"202{i}-03-31" for i in range(1, 7)],
         "rows": {"revenue": [50.0, 55.0, 60.0, 65.0, 70.0, 75.0], "net_profit": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]}}
    fin = {"yearly": {"pl": sanity.guard_pl(y)[0]}, "quarterly": {"pl": sanity.guard_pl(q)[0]}, "meta": {"statement": "standalone"}}
    html = seo._company_lead("Example Limited", "EXAMPLE", seo.company_facts({"financials": fin, "summary": {}}), None)[0]
    card = "\n".join(resultscard.figure_lines(fin, False))
    said = companyexplain.verdict("Example", companyexplain.quarter_rows(fin, False))
    (note,) = sanity_notes(fin["quarterly"]["pl"], 4)
    assert "a total income of ₹110.00 crore" in html and "In FY26 it had a total income of ₹75.00 crore" in html
    for text in (html, card, said, note):
        assert "110.00 crore" in text and "revenue from operations is not known" in text and "no revenue from operations" not in text
    from test_report_pdf import _text
    from datetime import datetime, timezone
    from finlit import report_pdf
    rep = {"symbol": "EXAMPLE", "statement": "standalone", "sections": {"summary": {"profile": {"name": "Example Limited"}, "meta": {"symbol": "EXAMPLE"}}, "financials": fin}}
    pdf = " ".join(" ".join(_text(report_pdf.render_report_pdf(rep, generated_at=datetime(2026, 12, 27, tzinfo=timezone.utc)))).split())
    assert "Total income" in pdf and "revenue from operations is not known" in pdf and "no revenue from operations" not in pdf
    m = quarter_block(fin["quarterly"]["pl"])
    row = results.build_row("X", results.Decl(date=date(2026, 11, 1), confirmed=True, company="X"), {"name": "X"}, m, date(2026, 9, 30), date(2026, 11, 2), None, [])
    assert row["revenue"] is None and row["totalIncome"] == 110.0 and row["ratiosWhy"] == WHY and results.not_judged_why({**row, "verdict": None}) == "Only total income is known"
    miss = derive.latest({"financials": fin}, {}, date(2026, 12, 27))["ax_miss"]
    assert miss["revenue"] == miss["g_rev"] == "total_only"


# ---------------------------------------------------------------------------------------------- the two look-only commands
def test_the_proof_names_what_the_live_answer_holds_and_the_queue_takes_these_reports():
    from finlit import nosales_queue, second_income_proof as P
    lines = P.lines_for("LENSKART", answer(), {"yearly": {"pl": sanity.guard_pl(_stored())[0]}})
    assert "full_statement" in lines[0] and "Other Income" in lines[0]
    assert lines[-1] == "  2025-03: total income 7,009.28, revenue 6,652.52 | stored: total income 7,009.28, revenue none"
    assert "neither part" in P.lines_for("X", {}, None)[0] and len(P.DEFAULT) * 4 <= P.LINES
    assert nosales_queue.shows_other_income({"yearly": {"pl": _stored()}}) and not nosales_queue.latest_wrong({"yearly": {"pl": _stored()}})
    assert not nosales_queue.shows_other_income({"yearly": {"pl": sanity.guard_pl(_stored())[0]}}), "once corrected in the store it is not queued again"


async def test_the_queue_command_never_queues_from_half_a_list(monkeypatch):
    import contextlib
    import json
    from finlit import nosales_queue as Q
    names = [f"ZZ{i:03d}" for i in range(250)]
    given = []

    class Conn:
        async def fetch(self, sql, *args):
            assert "OFFSET" not in sql
            if not args:
                return [{"symbol": s, "statement": "consolidated"} for s in names]
            given.extend(args[0])
            return [{"symbol": s, "statement": t, "body": json.dumps({"yearly": {"pl": _stored()}})} for s, t in zip(*args)]

        async def fetchrow(self, sql):
            return {"n": 0, "mid": None, "slow": None, "calls": None}

    class Store:
        low = []

        class pool:
            @staticmethod
            @contextlib.asynccontextmanager
            async def acquire():
                yield Conn()

        async def enqueue_low(self, sym, statement):
            self.low.append(sym)
            return True
    monkeypatch.setattr(Q, "PAUSE_S", 0)
    st = Store()
    got = await Q.run(st, go=True)
    assert given == names and len(st.low) == 250 and "stoppedEarly" not in got, "each report read once"
    now = iter([0.0, 1.0, 2.0, Q.LIMIT_S + 1])
    monkeypatch.setattr(Q, "clock", lambda: next(now))
    st.low.clear()
    got = await Q.run(st, go=True)
    assert got["stoppedEarly"] == "stopped early, 200 of 250 read, nothing queued" and not st.low


def _seam(rows, bs, ends=("2024-03-31", "2025-03-31", "2026-03-31")):
    t = lambda r: {"unit": "Cr", "period": "yearly", "periods": ["FY24", "FY25", "FY26"], "periodEnds": list(ends), "rows": r}  # noqa: E731
    return {"yearly": {"pl": t(rows), "bs": t(bs)}, "quarterly": {}}


def test_a_year_in_the_wrong_unit_is_still_withheld_when_only_its_total_income_is_known():
    """The size checks read Revenue; with it blank the 1,681.87 below would have been shown, as total income. The figures of East Coast Steel, FY24 to FY26."""
    bs = {"equity_capital": [5.4, 5.4, 539.65], "total_equity": [19.38, 19.23, 1975.15], "total_assets": [28.83, 22.23, 2504.98]}
    out = sanity.guard_financials(_seam({"revenue": [19.76, 15.52, 1681.87], "net_profit": [-0.03, -0.15, 57.67]}, bs), date(2026, 12, 27))[0]
    pl = out["yearly"]["pl"]
    assert [(e["period"], e["rule"]) for e in pl["withheld"]] == [("FY26", "unit_slip")]
    assert pl["rows"]["total_income"] == [19.76, 15.52, None] and pl["rows"]["net_profit"][2] is None
    assert [e["period"] for e in pl["flagged"]] == ["FY24", "FY25"], "no note states the total income of a withheld year"
    assert sanity.guard_financials(out, date(2026, 12, 27))[1] is False, "a second reading changes nothing"


def test_the_size_line_is_the_total_income_only_where_the_note_says_so():
    t = {"periods": ["FY24", "FY25"], "rows": {"revenue": [None, None], "total_income": [5.0, 6.0]}, "flagged": [{"period": "FY24", "rule": "total_only"}]}
    assert sanity.size_line(t) == [5.0, None]


def test_the_profit_and_loss_flags_never_call_a_lenders_total_income_revenue():
    from finlit import plflags
    t = {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"], "rows": {"revenue": [None, None], "total_income": [100.0, 150.0], "net_profit": [10.0, 5.0]}}
    assert plflags.prepare(t, True)["rows"]["revenue"] == [100.0, 150.0]
    known = {**t, "flagged": [{"period": p, "rule": "total_only"} for p in t["periods"]]}
    assert plflags.prepare(known, True)["rows"]["revenue"] == [None, None]


# ---------------------------------------------------------------------------------------------- the readers that take the stored bytes themselves
Q5 = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
E5 = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def _late():
    """Four full quarters and a newest one of the second source, stored before rule 2c: 150 of total income stands as revenue."""
    return {"period": "quarterly", "periods": Q5, "periodEnds": E5, "rows": {
        "revenue": [100.0, 101.0, 102.0, 103.0, 150.0], "other_income": [1.0, 1.0, 1.0, 1.0, None], "total_income": [101.0, 102.0, 103.0, 104.0, None],
        "expenses": [80.0, 80.0, 80.0, 80.0, None], "tax": [5.0, 5.0, 5.0, 5.0, None], "eps": [1.0, 1.0, 1.0, 1.0, None], "net_profit": [10.0, 10.0, 10.0, 10.0, 12.0]}}


class _Rows:
    def __init__(self, *answers):
        self.answers = list(answers)

    async def fetch(self, *_a):
        return self.answers.pop(0)


async def test_an_alert_never_fires_on_a_total_income_nor_on_an_older_quarters_revenue():
    import json
    from finlit import alertengine
    row = {"symbol": "X", "section": "financials", "body": json.dumps({"quarterly": {"pl": _late()}})}
    got = (await alertengine.load_values(_Rows([row]), ["X"], {"q_revenue", "q_net_profit", "rev_profit_gap"}))["X"]
    assert got["q_revenue"] is None and got["rev_profit_gap"] is None and got["q_net_profit"] == 12.0


async def test_the_members_question_on_sales_is_told_what_is_known():
    from finlit.ask import myexposure
    rep = [{"symbol": "X", "statement": "consolidated", "generated_at": None, "qpl": _late(), "unit": "Cr"}]
    got = (await myexposure.quarter_facts(_Rows(rep, []), ["X"], "revenue"))["X"]
    assert got["status"] == "no_data" and got["why"].startswith("Sep 2026: total income was ₹150") and "latest" not in got
    assert (await myexposure.quarter_facts(_Rows(rep, []), ["X"], "net_profit"))["X"]["quarterEnd"] == "2026-09-30"


def test_the_portfolio_page_gives_the_reason_and_the_total_income():
    from finlit import portfolio_overview as po
    t = _late()
    sliced = {"periods": t["periods"], "ends": t["periodEnds"], "flagged": None, "rows": {k: t["rows"].get(k) for k in po.PL_ROWS}}
    got = po._statement(sliced, False)
    assert got["revenue"]["value"] is None and "total income was ₹150" in got["revenue"]["why"] and got["net_profit"]["value"] == 12.0


def test_the_crawler_page_the_glossary_and_the_quality_check_read_the_rule_too():
    from finlit import glossary_examples, quality, seo
    fin = {"quarterly": {"pl": _late()}, "yearly": {}}
    q = seo.company_facts({"summary": {"profile": {"name": "X Ltd"}}, "financials": fin})["quarter"]
    assert q["revenue"][0] is None and q["noSales"] == {"income": 150.0, "only": True}
    y = {"periods": ["FY26"], "periodEnds": ["2026-03-31"], "rows": {"revenue": [9.0], "net_profit": [1.0]}}
    assert glossary_examples.Co("X", "X", "S", "consolidated", {}, {"yearly": {"pl": y}}).row("pl", "revenue") is None
    assert quality.total_only_of(sanity.with_no_sales(y))


READS_STORED_BYTES = {     # file -> how it applies rules 2b and 2c, or why it needs none
    "alertengine.py": "with_no_sales", "plalerts.py": "no_sales_section", "portfolio_overview.py": "with_no_sales", "glossary_examples.py": "no_sales_section",
    "forecast/job.py": "no_sales_section", "ask/promises.py": "no_sales_section", "ask/myexposure.py": "with_no_sales", "results.py": "guard_quarterly_pl",
    "learn/nightfacts.py": "guard_quarterly_pl", "learn/figures.py": "guard_quarterly_pl",
    "store.py": "guard_body",                                    # get_section
    "nosales_queue.py": "total_only_columns", "second_income_proof.py": None,   # they look for these very rows
    "bank_exceptional.py": None,   # a bank's exceptional items only, never its revenue (task #941)
    "integrity.py": None,          # the sums inside one year: a year without expenses is "not checked"
    "sharecheck.py": None, "jobs/canary.py": None, "repeps/service.py": None,     # share counts and EPS only
    "worker.py": None, "ask/kpis.py": None, "ingest_status.py": None, "stored_coverage.py": None}     # which reports are there, not their figures


def test_every_reader_of_the_stored_financials_is_known_and_applies_the_rule():
    """A new file that reads the stored financials itself must be added here with what it does, so none calls a total income revenue."""
    import re
    from pathlib import Path
    root = Path(sanity.__file__).resolve().parents[1]
    found = {str(p.relative_to(root)): p.read_text(encoding="utf-8") for p in root.rglob("*.py")}
    readers = {k for k, s in found.items() if "FROM snapshots" in s and "'financials'" in s}
    assert readers == set(READS_STORED_BYTES)
    for k, how in READS_STORED_BYTES.items():
        assert how is None or re.search(rf"\b{how}\b", found[k]), k


def test_a_revenue_the_row_states_is_kept_even_when_it_states_little_else():
    """The shape is a guess for reports stored before; a build knows what its rows say, and the stored table says so to later readings."""
    t = statements.profit_and_loss([{"period_end": f"20{y}-03-31", "revenueFromOperations": 100 * CR, "profitLossForPeriod": 10 * CR} for y in (25, 26)], "yearly")
    assert t["rows"]["revenue"] == [100.0, 100.0] and sanity.with_no_sales(t) is t and "flagged" not in t
    assert "revenueStated" not in statements.profit_and_loss([provider(26, 100, 5, 10)], "yearly")
    assert "revenueStated" not in statements.profit_and_loss(upstox.income_rows(answer(full=False), yearly=True), "yearly")
