"""Live check of 29 Dec 2026 (#940): "a year earlier" is the quarter that ended twelve months before, never the fifth column back. State Trading's stored
quarters skip Sep 2025, so its page said net profit rose 78.1% "from 10 crore a year earlier (Jun 2025)" for Sep 2026. Its figures here are the live ones."""
import copy
import json
from pathlib import Path

import pytest

from finlit import alertengine, report_pdf, seo
from finlit.ask import factcheck
from finlit.normalize.common import parse_date, quarter_back
from test_corrected_alerts_944 import Conn, alert, check, sent, table  # noqa: F401  (sent is a fixture)
from test_seo import BASE
from test_seo_company import sections

PERIODS = ["Sep 2023", "Dec 2023", "Mar 2024", "Jun 2024", "Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
ENDS = ["2023-09-30", "2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
PROFIT = [18.28, 14.31, 14.54, 27.65, -7.24, 1.83, 3.49, 9.83, 16.58, 9.93, 2.84, 17.51]
INCOME = [25.2, 24.9, 27.33, 39.65, 30.39, 27.24, 27.79, 23.02, 24.63, 25.6, 16.92, 46.53]


def state_trading():
    return {"period": "quarterly", "periods": PERIODS, "periodEnds": ENDS, "rows": {
        "revenue": [0.0] * 12, "other_income": INCOME, "total_income": INCOME, "net_profit": PROFIT,
        "eps": [3.05, 2.39, 2.42, 4.61, -1.21, 0.31, 0.58, 1.64, 2.76, 1.65, 0.47, 2.92]}}


def report(q):
    s = copy.deepcopy(sections())
    s["financials"]["quarterly"] = {"pl": q}
    return s


def test_the_quarter_is_found_by_its_end():
    assert quarter_back(ENDS, PERIODS, 11) is None and quarter_back(None, PERIODS, 11) is None, "Sep 2025 is not there"
    assert quarter_back(ENDS, PERIODS, 11, 3) == 10 and quarter_back(ENDS, PERIODS, 8, 3) is None, "the quarter before Dec 2025 is not there either"
    assert quarter_back(ENDS, PERIODS, 10) == 7, "Jun 2025 is three columns back from Jun 2026, not four"
    assert quarter_back(ENDS[::-1], PERIODS[::-1], 1) == 4, "newest first alike"
    assert quarter_back(["2025-09-30", None, None, None, "2026-09-30"], list("abcde"), 4) == 0
    assert quarter_back(["a", "b", "c", "d", "2026-09-30"], list("abcde"), 4) == 0, "nothing says when the fifth column ended"
    assert quarter_back([], list("abcde"), 4) == 0 and quarter_back(None, list("abcd"), 3) is None, "an undated older table is counted by columns, as before"
    assert parse_date("05-Jun-2026") is not None, "the module's own month names stay as they were"
    assert quarter_back(ENDS, PERIODS, 12) is None and quarter_back([], [], 0) is None


def test_the_page_text_makes_no_comparison_without_that_quarter():
    f = seo.company_facts(report(state_trading()))
    assert f["quarter"]["before"] is None and f["quarter"]["profit"] == [17.51, None]
    body = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, None).body
    assert "net profit was ₹18 crore. These are" in body and "a year earlier" not in body and "Jun 2025" not in body


def test_a_kept_record_from_before_the_rule_makes_none_either():
    f = seo.company_facts(sections())
    whole = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, None).body
    assert "a year earlier (Sep 2025)" in whole
    f["quarter"].update(before="Jun 2025")
    body = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, None).body
    assert "a year earlier" not in body and f["quarter"]["before"] == "Jun 2025", "the record itself is not changed"


def test_a_year_ago_quarter_nearer_than_four_columns_is_used():
    q = state_trading()
    q = {**q, "periods": PERIODS[:11], "periodEnds": ENDS[:11], "rows": {k: v[:11] for k, v in q["rows"].items()}}
    assert seo.company_facts(report(q))["quarter"]["before"] == "Jun 2025"


def test_the_question_set_asks_no_growth_over_fifteen_months():
    q = state_trading()
    q["rows"]["revenue"] = INCOME
    ids = lambda t: {r["id"]: r for r in factcheck.gold_rows("X", {"quarterly": {"pl": t}}, {}, {})}  # noqa: E731
    assert "X-revenue-yoy" not in ids(q)
    q = {**q, "periods": PERIODS[:11], "periodEnds": ENDS[:11], "rows": {"revenue": INCOME[:11]}}
    assert ids(q)["X-revenue-yoy"]["goldText"] == "-26.5% year on year (Jun 2026 against Jun 2025)"


GAP = {"ends": ["2025-06-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"], "periods": ["Jun 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]}


async def test_the_alert_on_revenue_against_profit_is_quiet_without_that_quarter(sent):  # noqa: F811
    t = table([100.0, 101.0, 102.0, 103.0, 150.0], [100.0, 101.0, 102.0, 103.0, 150.0], **GAP)
    old = alertengine.quarter_gap(t["rows"])["gap"]
    assert old == 40.0 and alertengine.quarter_gap(t["rows"], t) is None
    for last, kept in ((5.0, 5.0), (old, None)):         # a value from an older quarter stays; the fifth column's own is forgotten
        c = Conn(t, alert("rev_profit_gap", "above", 30.0, False, last))
        await check(c)
        assert sent == [] and c.alert["last_value"] == kept


async def test_the_correction_itself_alerts_nobody(sent):  # noqa: F811
    """The year-ago quarter stands three columns back here, so the figure changes: the value kept from the last check was the fifth column's."""
    ends = ["2025-03-31", "2025-06-30", "2025-09-30", "2026-03-31", "2026-06-30", "2026-09-30"]
    t = table([100.0, 100.0, 140.0, 102.0, 103.0, 150.0], [100.0, 100.0, 140.0, 102.0, 103.0, 150.0], np_=(10.0, 10.0, 10.0, 10.0, 10.0, 11.0), ends=ends,
              periods=["Mar 2025", "Jun 2025", "Sep 2025", "Mar 2026", "Jun 2026", "Sep 2026"])
    old, new = alertengine.quarter_gap(t["rows"])["gap"], alertengine.quarter_gap(t["rows"], t)["gap"]
    assert (old, new) == (40.0, 2.86)
    c = Conn(t, alert("rev_profit_gap", "below", 15.0, False, old))
    await check(c)
    assert sent == [] and c.alert["met"] is True and c.alert["last_value"] == new


def test_the_stress_page_checks_no_quarter_against_a_wrong_one():
    from finlit.stress import page
    fx = Path(__file__).resolve().parent.parent / "finlit_technicals" / "tests" / "fixtures"
    pack, macro = json.loads((fx / "ASIANPAINT.json").read_text()), json.loads((fx / "macro_2026-11-04.json").read_text())
    co = page.S.company_from_pack(pack)
    args = (co, macro["series"], macro["brent_quarterly"], macro["usdinr_monthly"])
    assert page.latest_quarter_check(pack, *args)["from"] == "Jul to Sep 2025"
    q = pack["quarterly"]
    drop = [i for i in range(len(q["periods"])) if i != 4]
    less = {**pack, "quarterly": {k: [v[i] for i in drop] if isinstance(v, list) and len(v) == len(q["periods"]) else {r: [x[i] for i in drop] for r, x in v.items()}
                                  if isinstance(v, dict) else v for k, v in q.items()}}
    assert len(less["quarterly"]["periods"]) >= 5 and page.latest_quarter_check(less, *args) is None


def test_a_learn_page_says_no_change_on_the_year_over_a_skipped_quarter():
    from finlit.learn import highlights
    out = []
    qs = {"net_interest_income": [100.0, 1, 1, 1, 120.0], "nii_companies": 3}
    for first in ("Sep 2025", "Jun 2025"):
        highlights.nii_line(qs, [first, "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], 3, lambda _k, _l, value, *_r: out.append(value))
    assert "on a year earlier" in out[0] and out[1] == "₹120 Cr", out


@pytest.mark.parametrize("gap", [True, False])
def test_the_pdf_names_the_quarters_it_compares(gap, monkeypatch):
    from finlit import dataplatform
    monkeypatch.setattr(dataplatform, "_KNOWN_KEYS", set())      # as test_report_pdf.py: the test settings' key "test" would hide part of "Latest"
    q = state_trading()
    q["rows"].update(revenue=INCOME, operating_profit=INCOME)
    if not gap:
        q = {**q, "periods": ["Sep 2025", *PERIODS[8:]], "periodEnds": ["2025-09-30", *ENDS[8:]], "rows": {k: v[7:] for k, v in q["rows"].items()}}
    r = report_pdf._Report({"sections": {"financials": {"quarterly": {"pl": q}}}})
    r.quarter()
    said = " ".join(_texts(r.story))
    assert "Sep 2026 (latest)" in said and "Jun 2026 (last quarter)" in said and ("Jun 2025" not in said)
    assert ("compared with the same quarter last year" in said) is (not gap) and ("(year ago)" in said) is (not gap)


def _texts(flow):
    for x in flow if isinstance(flow, (list, tuple)) else [flow]:
        if isinstance(x, (list, tuple)):
            yield from _texts(x)
        elif isinstance(x, str):
            yield x
        elif hasattr(x, "_cellvalues"):
            yield from _texts(x._cellvalues)
        elif hasattr(x, "text"):
            yield str(x.text)
