"""22 Dec 2026 (for #899, B3 through the coordinator): RELIANCE's ratios gave the latest dividend payout FY26 = 18.52% (FinLit's own figure,
rule "override") while the history row gave FY26 = 16.98% (FinEdge's). One year, two values.

The two used different dividends. FinLit's figure is the dividend declared FOR the year (including the final dividend recommended after the
year end) over the same year's EPS: FY26 ₹6.00 ÷ ₹32.40 = 18.52%, the definition the glossary states and the companies' own reports use.
FinEdge's history figure is the dividend PAID in the year: ₹5.50 (FY25's final, paid in FY26) ÷ ₹32.40 = 16.98%, a year behind. Live on
22 Dec, with the consolidated EPS of ₹59.69: 10.05% (₹6.00) against 9.21% (₹5.50), the same split.

Now every year of the history row is FinLit's own, by the one definition, and a year FinLit has no declared dividend for is blank, never
FinEdge's paid-in-year figure beside it."""
from finlit.normalize import events
from finlit.snapshot import _payout, payout_history


def _pl(periods, eps):
    return {"periods": periods, "rows": {"eps": eps}}


def test_the_latest_and_the_history_give_one_value_for_a_year(reliance_sections, reliance_bundle):
    r = reliance_sections["ratios"]
    latest = r["latest"]["dividend_payout"]
    hist = dict(zip(r["history"]["periods"], r["history"]["rows"]["dividend_payout"]))
    assert latest["value"] == 18.52 and latest["period"] == "FY26"
    assert hist["FY26"] == latest["value"]                                              # was 16.98 (FinEdge, paid in the year)
    assert reliance_sections["events"]["dividendsByFY"]["dps"][-1] == 6.0
    actions = events.corporate_actions(reliance_bundle.get("dividends"), reliance_bundle.get("corporate_actions"))
    dps = events.dividends_by_fiscal_year(actions, years=12)                            # the declared dividends the history row reads
    eps = dict(zip(reliance_sections["financials"]["yearly"]["pl"]["periods"], reliance_sections["financials"]["yearly"]["pl"]["rows"]["eps"]))
    for p, v in hist.items():                                                            # every year by the one definition, or blank
        if p in dps["periods"] and eps.get(p) and eps[p] > 0 and dps["dps"][dps["periods"].index(p)]:
            assert v == round(dps["dps"][dps["periods"].index(p)] / eps[p] * 100, 2), p
        else:
            assert v is None, p
    assert "declared for the year" in r["glossary"]["dividend_payout"]["formula"].lower()
    assert any("payout" in n.lower() and "declared for" in n.lower() for n in r["notes"])


def test_payout_history_never_keeps_the_providers_paid_in_year_figure():
    view = {"history": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"dividend_payout": [7.8, 8.1, 8.75, 16.98], "roe": [1, 2, 3, 4]}},
            "notes": []}
    divs = {"periods": ["FY25", "FY26"], "dps": [5.5, 6.0]}
    payout_history(view, divs, _pl(["FY23", "FY24", "FY25", "FY26"], [30.0, 31.0, 32.0, 32.4]))
    assert view["history"]["rows"]["dividend_payout"] == [None, None, round(5.5 / 32.0 * 100, 2), 18.52]
    assert view["history"]["rows"]["roe"] == [1, 2, 3, 4]                                # other rows untouched
    assert len(view["notes"]) == 1 and "declared for" in view["notes"][0]
    empty = {"history": {"periods": ["FY26"], "rows": {"roe": [4]}}, "notes": []}
    payout_history(empty, {"periods": [], "dps": []}, _pl(["FY26"], [32.4]))
    assert "dividend_payout" not in empty["history"]["rows"] and empty["notes"] == []   # nothing to show: no row added


def test_the_latest_uses_the_same_function():
    divs = {"periods": ["FY26"], "dps": [6.0]}
    assert _payout(divs, _pl(["FY26"], [32.4]), "FY26") == 18.52
    assert events.dividends_by_fiscal_year([], years=10)["periods"] == []
