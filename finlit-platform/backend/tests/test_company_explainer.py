"""The written company answer's pieces (B7, 25 Dec 2026; the owner's member run M9/M10, Q2: "HDFC Bank's Sep 2026 quarter is on its page and was
never used"): the latest quarter against a year earlier as a verdict and a table, what went well and what did not when asked, and the
five-year growth from the company card. Every figure is the company report's own; nothing judges the company."""
from finlit.ask import companyexplain as X
from finlit.ask.figcheck import figures_in

HDFC = {"meta": {"statement": "standalone"},
        "quarterly": {"pl": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
                             "periodEnds": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
                             "rows": {"revenue": [85000, 86500, 88000, 90000, 92000], "operating_profit": [20000, 20400, 20800, 21000, 20500],
                                      "net_profit": [18630, 18900, 19100, 18155, 19510], "eps": [24.3, 24.6, 24.9, 23.7, 25.4]}}}}
Q2 = "Explain HDFC Bank's latest quarterly results in simple words. What went well and what did not?"


def test_the_latest_quarter_is_read_against_a_year_earlier_and_the_quarter_before():
    rows = X.quarter_rows(HDFC, lender=True)
    np_ = next(r for r in rows if r["key"] == "net_profit")
    assert np_["period"] == "Sep 2026" and np_["year_period"] == "Sep 2025" and np_["before_period"] == "Jun 2026"
    assert round(np_["yoy"], 1) == 4.7 and round(np_["qoq"], 1) == 7.5
    assert next(r for r in rows if r["key"] == "operating_profit")["label"].startswith("Operating profit (after interest")


def test_the_verdict_restates_the_held_figures_only_and_cites_them():
    v = X.verdict("HDFC Bank", X.quarter_rows(HDFC, lender=True))
    assert v == ("In the Sep 2026 quarter, HDFC Bank's net profit was ₹19,510 Cr, up 4.7% on the Sep 2025 quarter, on revenue up 8.2%. "
                 "[FinLit company report, quarterly results · standalone]")


def test_the_quarter_is_a_small_table_the_panel_draws():
    t = X.table(X.quarter_rows(HDFC, lender=True))
    assert t[0] == "| Sep 2026 quarter | Sep 2026 | Sep 2025 | Change |" and t[1] == "|---|---|---|---|"
    assert "| Net profit | ₹19,510 Cr | ₹18,630 Cr | +4.7% |" in t
    assert len(t) == 6


def test_what_went_well_and_what_did_not_are_the_signs_of_held_changes():
    assert X.asks_well_and_not(Q2) and not X.asks_well_and_not("What were HDFC Bank's latest results?")
    w = X.well_and_not(X.quarter_rows(HDFC, lender=True))
    assert "Net profit rose 4.7% on a year earlier, to ₹19,510 Cr." in w["well"]
    assert "Operating profit fell 2.4% on the quarter before (Jun 2026)." in w["not"]
    for line in w["well"] + w["not"]:                          # describes only: no judgement words
        assert not any(x in line.lower() for x in ("good", "bad", "strong", "weak", "disappoint", "impressive"))


def test_a_loss_gives_no_percentage_and_no_quarter_gives_nothing():
    loss = {"quarterly": {"pl": {"periods": ["Sep 2025", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-09-30"],
                                 "rows": {"net_profit": [-120, 35], "revenue": [400, 520]}}}}
    rows = X.quarter_rows(loss, lender=False)
    np_ = next(r for r in rows if r["key"] == "net_profit")
    assert np_["yoy"] is None
    assert X.verdict("Eternal", rows) == ("In the Sep 2026 quarter, Eternal's net profit was ₹35 Cr, against a loss of ₹120 Cr in the Sep 2025 quarter, "
                                          "on revenue up 30.0%. [FinLit company report, quarterly results]")
    assert X.quarter_rows({}, lender=False) == [] and X.verdict("X", []) is None and X.table([]) == []


def test_five_year_growth_from_the_company_card_is_said_with_its_span_and_cited():
    metrics = [{"label": "Sales CAGR", "value": 32.26, "unit": "%", "period": "5Y"}, {"label": "Profit CAGR", "value": 19.02, "unit": "%",
               "period": "5Y"}, {"label": "P/E", "value": 60.56, "unit": "x", "period": "TTM"}]
    lines = X.growth_lines(metrics, "TITAN")
    assert lines == ["Sales grew 32.3% a year, compounded, over the last 5 years. (FinLit's TITAN company page, finlitventures.com/stocks/TITAN)",
                     "Profit grew 19.0% a year, compounded, over the last 5 years. (FinLit's TITAN company page, finlitventures.com/stocks/TITAN)"]
    assert [f["text"] for f in figures_in(lines[0])][:1] == ["32.3%"]
