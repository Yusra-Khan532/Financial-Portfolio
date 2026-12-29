"""An order book and US sales (ask/answerparts.py): the facts are read from FinLit's reports, and two reports that differ give neither."""
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answerparts as P
from finlit.ask import companywords as W

BOTH = ("free", "paid")
SUN = "How did Sun Pharma's US business do in the latest year, and why does it matter?"


def who(sym, name, levels=BOTH, **more):
    return {"symbol": sym, "name": name, "words": W.company_words(sym, levels), **more}


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def test_an_order_book_is_set_against_a_year_s_sales_with_margin_as_the_weaker_side():
    doc = P.orders(who("LT", "Larsen & Toubro"))
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc).startswith("Larsen & Toubro's order book of \u20b98,53,514 crore is 3.0 times its FY26 sales")
    assert "8.7% in Jul\u2013Sep 2026, against 10.0% a year earlier" in first(doc)
    assert "The company itself expects 10\u201312% growth" in text and "its own guidance, not FinLit's forecast" in text and "L&T" not in text
    assert "Share of the book from abroad: 54%" in text and "28.0%" not in text                  # as printed, no decimal the source does not give


def test_two_reports_that_differ_on_one_fact_give_neither():
    text = D.to_text(P.orders(who("LT", "Larsen & Toubro")))
    assert "60%" not in text and "63%" not in text                                        # the quarter's orders from abroad: two reports, two values
    s = {"section": "cos", "title": "", "report": "R", "date": "2026-12-18", "link": "/learn/x", "quarters": []}
    said = [{**s, "text": f"Acme's order book was \u20b9{v} Cr."} for v in ("5,000", "5,010")]
    f = P._Facts({"said": said}, None, ("Acme",))
    assert f.one(rf"order book was ({P.AMOUNT})")[0] == ["\u20b95,000 Cr"]                      # within a hundredth: one figure
    f = P._Facts({"said": [*said, {**s, "text": "Acme's order book was \u20b96,000 Cr."}]}, None, ("Acme",))
    assert f.one(rf"order book was ({P.AMOUNT})") is None


def test_another_company_s_order_book_is_never_given_to_this_one():
    assert P.orders(who("RVNL", "Rail Vikas Nigam")) is None                              # named beside Larsen & Toubro's book, holds none of its own
    s = {"section": "key", "title": "", "report": "R", "date": "2026-12-18", "link": "/learn/x", "quarters": []}
    f = P._Facts({"facts": [{**s, "text": "Acme won work, and Other's order book stood at \u20b99,000 Cr."}]}, None, ("Acme",))
    assert f.one(rf"order book stood at ({P.AMOUNT})") is None


def filed(value, end):
    return {"quarter": "", "periodEnd": end, "value": value, "valueText": f"\u20b9{value} crore", "status": "filed",
            "document": {"kind": "Investor presentation", "filed": "2026-11-26", "page": 54, "link": "https://example.test/deck.pdf"}}


REG = {"symbol": "SUNPHARMA", "company": {"symbol": "SUNPHARMA", "kpis": {"us_revenue": [filed(4347, "2026-09-30"), filed(4329, "2025-09-30")]}}}


def rates(now, then):
    return [{"d": f"{y}-{m:02d}-{d:02d}", "c": c} for y, c in ((2025, then), (2026, now)) for m in (7, 8, 9) for d in range(1, 21)]


def test_us_sales_in_dollars_and_rupees_and_what_the_two_show():
    doc = P.us(who("SUNPHARMA", "Sun Pharmaceutical Industries", registry=REG, fx=rates(95.4, 87.3)), SUN)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc) == ("FinLit doesn't hold Sun Pharma's US sales for the full year. In Jul\u2013Sep 2026 they fell 8.2% in dollars, to $455 million, but were flat in rupees, at \u20b94,347 crore against \u20b94,329 crore. "
                                                    "Each dollar brought more rupees than a year earlier.")
    # the coordinator, 28 Dec 2026, point 10: the year is asked, so line one says it is not held, once, and gives the quarter
    assert "The US brought in 26.8% of all sales" in text and text.count("for the full year") == 1 and "Organon" not in text


def test_the_rupee_is_named_only_when_the_published_rate_agrees():
    for fx in (rates(80.0, 87.3), [], None):
        doc = P.us(who("SUNPHARMA", "Sun Pharmaceutical Industries", registry=REG, fx=fx), SUN)
        assert D.validate(doc) == [] and "Each dollar" not in first(doc) and "\u20b94,347 crore" in first(doc) and "fx" not in doc["cells"]
    old = {**REG, "company": {**REG["company"], "kpis": {"us_revenue": [filed(4000, "2026-06-30")]}}}
    doc = P.us(who("SUNPHARMA", "Sun Pharmaceutical Industries", registry=old), SUN)          # another quarter's rupees never sit beside this one's dollars
    assert D.validate(doc) == [] and "rupees" not in first(doc) and "4,000" not in D.to_text(doc)


def test_every_block_names_all_the_sources_its_figures_rest_on():
    doc = D.with_sources(P.us(who("SUNPHARMA", "Sun Pharmaceutical Industries", registry=REG, fx=rates(95.4, 87.3)), SUN))
    assert D.validate(doc) == [] and len(block(doc, "table")["sources"]) >= 2
    block(doc, "table")["sources"] = block(doc, "table")["sources"][:1]
    assert any("without its own source" in f for f in D.validate(doc))


def test_line_one_says_the_orders_rose_and_what_decides_the_profit():
    from test_answer_report import LT, of
    doc = of("LT", "Larsen & Toubro", LT)
    assert D.validate(doc) == [] and first(doc) == ("Larsen & Toubro's order book of \u20b98,53,514 crore is 3.0 times its FY26 sales and new orders rose 28%, so much of the next two years' work is won. "
                                                    "Margin decides the profit, and it fell: 8.7% in Jul\u2013Sep 2026, against 10.0% a year earlier.")
