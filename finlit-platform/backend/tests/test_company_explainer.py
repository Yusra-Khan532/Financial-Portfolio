"""The written company answer's pieces (B7, 25 Dec 2026; the owner's member run M9/M10, Q2: "HDFC Bank's Sep 2026 quarter is on its page and was
never used"): the latest quarter against a year earlier as a verdict and a table, what went well and what did not when asked, and the
five-year growth from the company card. Every figure is the company report's own; nothing judges the company."""
from finlit.ask import companyexplain as X
from finlit.ask.figcheck import figures_in

# synthetic figures, round on purpose: a fixture never carries a figure from another site's answer (the coordinator's guard, 25 Dec 2026)
HDFC = {"meta": {"statement": "standalone"},
        "quarterly": {"pl": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
                             "periodEnds": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
                             "rows": {"revenue": [80000, 82000, 84000, 86000, 88000], "operating_profit": [20000, 20400, 20800, 21000, 20000],
                                      "net_profit": [16000, 16200, 16400, 16000, 17000], "eps": [20.0, 20.2, 20.4, 20.0, 21.0]}}}}
Q2 = "Explain HDFC Bank's latest quarterly results in simple words. What went well and what did not?"


def test_the_latest_quarter_is_read_against_a_year_earlier_and_the_quarter_before():
    rows = X.quarter_rows(HDFC, lender=True)
    np_ = next(r for r in rows if r["key"] == "net_profit")
    assert np_["period"] == "Sep 2026" and np_["year_period"] == "Sep 2025" and np_["before_period"] == "Jun 2026"
    assert round(np_["yoy"], 2) == 6.25 and round(np_["qoq"], 2) == 6.25
    assert next(r for r in rows if r["key"] == "operating_profit")["label"].startswith("Operating profit (after interest")


def test_the_verdict_restates_the_held_figures_only_and_cites_them():
    v = X.verdict("HDFC Bank", X.quarter_rows(HDFC, lender=True))
    assert v == ("In the Sep 2026 quarter, HDFC Bank's net profit was ₹17,000 Cr, up 6.2% on the Sep 2025 quarter, on revenue up 10.0%. "
                 "[FinLit company report, quarterly results · standalone]")


def test_the_quarter_is_a_small_table_the_panel_draws():
    t = X.table(X.quarter_rows(HDFC, lender=True))
    assert t[0] == "| Sep 2026 quarter | Sep 2026 | Sep 2025 | Change |" and t[1] == "|---|---|---|---|"
    assert "| Net profit | ₹17,000 Cr | ₹16,000 Cr | +6.2% |" in t
    assert len(t) == 6


def test_what_went_well_and_what_did_not_are_the_signs_of_held_changes():
    assert X.asks_well_and_not(Q2) and not X.asks_well_and_not("What were HDFC Bank's latest results?")
    w = X.well_and_not(X.quarter_rows(HDFC, lender=True))
    assert "Net profit rose 6.2% on a year earlier, to ₹17,000 Cr." in w["well"]
    assert "Operating profit fell 4.8% on the quarter before (Jun 2026)." in w["not"]
    from finlit.ask.answershape import _JUDGE
    for line in w["well"] + w["not"]:                          # describes only: B3's judgement rule and the coordinator's words find nothing
        assert not _JUDGE.search(line), line
        assert not any(x in line.lower() for x in ("good", "bad", "strong", "weak", "disappoint", "impressive", "healthy", "solid", "poor"))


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


def test_the_evidence_pack_is_one_list_for_the_composer_and_the_writer():
    metrics = [{"label": "Sales CAGR", "value": 22.0, "unit": "%", "period": "5Y"}]
    p = X.pack(Q2, "HDFC Bank", "HDFCBANK", HDFC, lender=True, metrics=metrics, about="HDFC Bank is a private-sector bank. (synthetic)",
               risk="Asset quality is the main risk for a lender. (synthetic)", watch="Next results: 18 Jan 2027. (synthetic)", as_of="2026-12-24")
    parts = [i["part"] for i in p["items"]]
    assert parts[:3] == ["about", "quarter", "table"] and "well" in parts and "not" in parts and parts[-3:] == ["growth", "risk", "watch"]
    assert p["asOf"] == "2026-12-24" and p["symbol"] == "HDFCBANK"
    assert all(set(i) == {"part", "text", "source", "date"} for i in p["items"])
    assert next(i for i in p["items"] if i["part"] == "quarter")["date"] == "2026-09-30"
    plain = X.pack("What were HDFC Bank's latest results?", "HDFC Bank", "HDFCBANK", HDFC, lender=True)
    assert "well" not in [i["part"] for i in plain["items"]] and plain["asOf"] == "2026-09-30"      # asked plainly: no went-well headings
    assert X.pack("Tell me about X", "X", "X", {}, lender=False)["items"] == []                       # nothing held: nothing invented


def test_the_pack_renders_in_the_house_shape_the_graders_read():
    from finlit.ask import answershape
    metrics = [{"label": "Sales CAGR", "value": 22.0, "unit": "%", "period": "5Y"}]
    p = X.pack(Q2, "HDFC Bank", "HDFCBANK", HDFC, lender=True, metrics=metrics, about="HDFC Bank is a private-sector bank. (synthetic)")
    got = X.render(p, Q2)
    text = got["text"]
    assert text.startswith("In the Sep 2026 quarter, HDFC Bank's net profit was ₹17,000 Cr")      # the answer first (D1)
    assert "| Net profit | ₹17,000 Cr | ₹16,000 Cr | +6.2% |" in text                              # the table under it (D8)
    assert "- What went well: Net profit rose 6.2% on a year earlier, to ₹17,000 Cr." in text        # the question's own parts (habit 3)
    assert "- What did not: Operating profit fell 4.8% on the quarter before (Jun 2026)." in text
    parsed = answershape.parse(text, got["followups"])
    assert parsed.lead == text.split("\n")[0]
    assert parsed.meaning == ["HDFC Bank is a private-sector bank. (synthetic)"] and parsed.context and parsed.watch == []
    assert not answershape.followup_problems(Q2, got["followups"]) and len(got["followups"]) == 3
    about = X.render(X.pack("Tell me about HDFC Bank.", "HDFC Bank", "HDFCBANK", HDFC, lender=True,
                            about="HDFC Bank is a private-sector bank. (synthetic)"), "Tell me about HDFC Bank.")
    assert about["text"].startswith("HDFC Bank is a private-sector bank.")                         # a broad ask leads with what it does
    assert "In the Sep 2026 quarter" in "\n".join(about["parts"]["context"])
    assert X.render({"items": []}, Q2) is None
