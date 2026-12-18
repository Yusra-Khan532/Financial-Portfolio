"""FinLit AI plan D8 part 2: Hindi from the same facts, by code; every figure matches the English; describe only."""
from datetime import date

from finlit import filingday as F
from finlit import hindi as H

FILINGS = [{"kind": "Results filing", "filed": date(2026, 10, 18), "link": "https://nsearchives.nseindia.com/corporate/HDFCBANK_18102026_r.pdf"},
           {"kind": "Investor presentation", "filed": date(2026, 10, 18), "link": "https://nsearchives.nseindia.com/corporate/HDFCBANK_p.pdf"}]
FIGS = {"revenue": 87460.4, "revenue_yoy": 12.34, "profit": 18641.0, "profit_yoy": -3.2}


def test_the_hindi_line_has_exactly_the_english_figures_links_and_dates():
    en = F.line_html("HDFCBANK", "HDFC Bank", "Q2 FY27", FILINGS, FIGS)
    hi = H.filing_line_hi("HDFCBANK", "HDFC Bank", "Q2 FY27", FILINGS, FIGS)
    assert H.figures_match(en, hi) and H.checked(en, hi) == hi
    assert "₹87,460 करोड़" in hi and "पिछले वर्ष से 12.3% अधिक" in hi and "18 अक्टूबर" in hi and "शुद्ध लाभ (net profit)" in hi
    assert 'href="/stocks/HDFCBANK"' in hi and FILINGS[0]["link"] in hi and FILINGS[1]["link"] in hi and hi.endswith("।")


def test_a_loss_no_figures_and_bse_are_said_in_hindi_too():
    loss = H.filing_line_hi("X", "X Ltd", "Q2 FY27", FILINGS[:1], {"profit": -12.5})
    assert "शुद्ध घाटा (net loss) ₹12.5 करोड़" in loss and H.figures_match(F.line_html("X", "X Ltd", "Q2 FY27", FILINGS[:1], {"profit": -12.5}), loss)
    none = H.filing_line_hi("X", "X Ltd", "Q2 FY27", FILINGS[:1], None)
    assert "अभी उसके नतीजों के डेटा में नहीं हैं" in none
    bse = [{"kind": "Call transcript", "filed": None, "link": "https://www.bseindia.com/x.pdf"}]
    b = H.filing_line_hi("X", "X Ltd", "Q2 FY27", bse, None)
    assert "BSE में दाखिल: " in b and "कॉल ट्रांसक्रिप्ट (call transcript)</a>।" in b


def test_a_figure_that_differs_or_a_call_word_keeps_the_english():
    en = "revenue ₹4,820 Cr (up 9.1% on the year)"
    assert H.checked(en, "राजस्व (revenue) ₹4,820 करोड़ (पिछले वर्ष से 9.1% अधिक)")
    assert H.checked(en, "राजस्व ₹4,802 करोड़ (9.1%)") is None           # a figure changed
    assert H.checked(en, "राजस्व ₹4,820 करोड़ (9.1%), 2027 तक") is None     # a figure added
    assert H.checked(en, "राजस्व ₹4,820 करोड़ (9.1%), यह शेयर खरीदें") is None   # a call word
    assert H.checked(en, "") is None


def test_formatting_keeps_every_figure_as_written():
    assert H.money_hi("₹1,23,456 Cr") == "₹1,23,456 करोड़" and H.money_hi("₹5 lakh") == "₹5 लाख"
    assert H.day_hi("1 Jan") == "1 जनवरी" and H.change_hi(0.04) == "पिछले वर्ष के बराबर" and H.change_hi(None) == ""
    assert H.figures("<a href='/x'>Q2 FY27</a> ₹1,23,456.5 −3.2%") == H.figures("Q2 FY27 ₹1,23,456.5 -3.2%")
    assert H.term("net profit") == "शुद्ध लाभ (net profit)" and H.term("not in glossary") == "not in glossary"
