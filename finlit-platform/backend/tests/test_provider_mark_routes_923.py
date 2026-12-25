"""Task #923 (22 Dec 2026): after FinEdge's feed ended (22 Jan 2027), the results mark reaches the routes that read the stored financials
without serve_hit, and the results tracker stops saying the provider will publish figures it never will. Pure: no database."""
from datetime import date

from finlit import portfolio_overview as po
from finlit import provider_end
from finlit import results as R

BEFORE, AFTER = date(2026, 12, 23), date(2027, 3, 1)


def _parts(q_end="2026-09-30", y_end="2026-03-31"):
    pl = {"revenue": [100.0], "net_profit": [10.0]}
    return {"summary": {"profile": {"name": "X"}, "quote": {"price": 10.0}, "generatedAt": "2027-01-15T10:00:00+00:00"},
            "financials": {"yearly": {"periods": ["FY26"], "ends": [y_end], "rows": pl},
                           "quarterly": {"periods": ["Q2 FY27"], "ends": [q_end], "rows": pl}}}


def test_the_portfolio_carries_the_results_mark_once_results_are_due_after_the_feed_ended():
    assert "provider" not in po.holding("X", _parts(), None, False, today=BEFORE)
    row = po.holding("X", _parts(), None, False, today=AFTER)
    expected = provider_end.results_mark(date(2026, 9, 30), date(2026, 3, 31), AFTER, date(2027, 1, 15))
    assert expected and row["provider"] == expected and row["provider"]["note"] == "provider figures as of 15 Jan 2027"
    assert row["provider"]["missingQuarters"] == ["Dec 2026"] and row["provider"]["lastPeriod"] == "Sep 2026"
    assert row["financials"]["quarter"]["period"] == "Q2 FY27"                  # the figures themselves are unchanged


def test_a_portfolio_company_with_no_stored_statement_gets_no_mark():
    parts = {"summary": {"profile": {"name": "X"}}, "financials": {}}
    assert "provider" not in po.holding("X", parts, None, False, today=AFTER)


def _row(today, asked):
    decl = R.Decl(date(2027, 1, 20), True, "X")
    return R.build_row("X", decl, {"name": "X"}, {}, date(2026, 12, 31), today, None, [], None, {"asked": True} if asked else None)


def test_the_results_tracker_says_ended_not_provider_after_the_feed_ended():
    assert _row(date(2027, 1, 23), asked=True)["awaitingWhy"] == "ended"
    assert _row(date(2027, 1, 23), asked=False)["awaitingWhy"] == "ended"       # nothing will come from the provider either way
    before = R.build_row("X", R.Decl(date(2026, 11, 10), True, "X"), {"name": "X"}, {}, date(2026, 9, 30), date(2026, 11, 12), None, [], None, {"asked": True})
    assert before["awaitingWhy"] == "provider"                                   # before the end: as it was
    before_ours = R.build_row("X", R.Decl(date(2026, 11, 10), True, "X"), {"name": "X"}, {}, date(2026, 9, 30), date(2026, 11, 12), None, [], None, None)
    assert before_ours["awaitingWhy"] == "ours"
