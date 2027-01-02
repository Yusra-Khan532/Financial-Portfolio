"""Task #804 (FinLit AI plan D5): research on demand. A company report, a comparison and an industry report built from FinLit's own data with no
outside model, every figure traced to what was read (B4), every line through the advice check; kept per member, served again the same day."""
import json

import pytest

from finlit import research as R
from test_ask import FakeClient, enable  # noqa: F401
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration

CARD = {"symbol": "TCS", "profile": {"name": "Tata Consultancy Services"}, "classification": {"sector": "Information Technology", "industry": "IT - Software"},
        "quote": {"price": 4123.5, "asOf": "2026-12-17"}, "keyMetrics": [{"key": "pe", "label": "P/E", "value": 29.4, "unit": "x", "period": "TTM"},
                                                                          {"key": "roe", "label": "ROE", "value": 51.2, "unit": "%", "period": "FY2026"}],
        "returns": [{"period": "1Y", "price": 8.31}], "finlitPrism": {"score": 81.0, "label": "Strong"},
        "strengths": [{"text": "Return on equity above 20% for five years"}], "watchouts": ["Revenue growth slowed"]}


def test_the_writing_copies_figures_with_their_periods():
    lines = R.overview(CARD, "2026-12-17T10:00:00")
    assert lines[0] == "**Tata Consultancy Services** (TCS): Information Technology · IT - Software."
    assert "- Price ₹4,124 on 2026-12-17" in lines and "- P/E: 29.4x (TTM)" in lines and "- ROE: 51.2% (FY2026)" in lines
    assert "- Prism Fundamental (FinLit Prism): 81 of 100 (Strong)" in lines
    assert R.notes_of(CARD) == (["Return on equity above 20% for five years"], ["Revenue growth slowed"])
    t = R.results_table({"profitAndLoss": {"periods": ["Q1 FY27", "Q2 FY27"], "rows": {"revenue": [63000, 64500.5], "net_profit": [12000, None]}}}, 5)
    assert t[0] == "| Period | Q1 FY27 | Q2 FY27 |" and t[2] == "| Revenue (₹ Cr) | 63,000 | 64,500 |" and t[3] == "| Net profit (₹ Cr) | 12,000 | – |"
    c = R.compare_table([CARD, {**CARD, "symbol": "INFY", "keyMetrics": [{"key": "pe", "label": "P/E", "value": 24.0, "unit": "x", "period": "TTM"}]}])
    assert c[0] == "| Measure | TCS | INFY |" and c[2] == "| P/E | 29.4x (TTM) | 24x (TTM) |" and c[3] == "| ROE | 51.2% (FY2026) | – |"


def test_the_audit_leaves_out_advice_and_figures_not_read():
    reads = [("get_company_card", {"symbol": "TCS"}, json.dumps({"tool": "get_company_card", "data": CARD}))]
    text = "## Overview\n- P/E: 29.4x (TTM)\n- Revenue grew 71.3% last year\n- You should buy TCS now."
    out, a = R.audit(text, reads)
    assert "29.4x" in out and "71.3%" not in out and "buy" not in out
    assert a["advice"] == 1 and a["cut"] == 1 and a["figures"] == a["found"] == 1


def test_the_request_shapes():
    with pytest.raises(ValueError):
        R.ResearchIn(kind="company", symbols=["TCS", "INFY"])
    with pytest.raises(ValueError):
        R.ResearchIn(kind="compare", symbols=["TCS"])
    with pytest.raises(ValueError):
        R.ResearchIn(kind="industry", industry="space")
    assert R.ResearchIn(kind="compare", symbols=["tcs", "INFY", "tcs"]).symbols == ["TCS", "INFY"]


@pg
async def test_a_company_report_is_built_from_finlits_data_audited_kept_and_served_again(app):
    client = FakeClient([])
    enable(app, client)
    m = await signed_in(app, "r804@example.com", plan="gold")
    r = await m.post("/api/research", json={"kind": "company", "symbols": ["RELIANCE"]})
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["again"] is False and rep["kind"] == "company" and rep["text"].startswith("1. Overview\n") and "## " not in rep["text"] and "(RELIANCE)" in rep["text"]
    assert rep["audit"]["figures"] >= 1 and rep["audit"]["found"] == rep["audit"]["figures"] and rep["audit"]["advice"] == 0
    assert "get_company_card" in rep["sources"] and rep["builtWith"] == "FinLit's data, no outside model" and client.calls == []
    assert "not investment advice" in rep["disclaimer"]
    again = (await m.post("/api/research", json={"kind": "company", "symbols": ["RELIANCE"]})).json()
    assert again["again"] is True and again["id"] == rep["id"] and again["text"] == rep["text"]
    listed = (await m.get("/api/research")).json()["reports"]
    assert [x["id"] for x in listed] == [rep["id"]] and listed[0]["title"].endswith("research report")
    assert (await m.get(f"/api/research/{rep['id']}")).json()["text"] == rep["text"]
    other = await signed_in(app, "r804b@example.com", plan="gold")
    assert (await other.get(f"/api/research/{rep['id']}")).status_code == 404                     # a member sees only their own


@pg
async def test_a_comparison_and_an_industry_report(app):
    m = await signed_in(app, "r804c@example.com", plan="gold")
    rep = (await m.post("/api/research", json={"kind": "compare", "symbols": ["RELIANCE", "TCS"]})).json()
    # the fixtures hold RELIANCE only: TCS is said to be not available, never filled in
    assert rep["text"].startswith("1. Key figures side by side\n") and "| Measure | RELIANCE |" in rep["text"]
    assert "- TCS: the company page: FinLit could not read it just now" in rep["text"] and rep["missing"]
    assert rep["audit"]["found"] == rep["audit"]["figures"]
    ind = await m.post("/api/research", json={"kind": "industry", "industry": "banks"})
    assert ind.status_code == 200 and ind.json()["title"] == "Banks: industry research report" and ind.json()["text"]
    assert (await m.post("/api/research", json={"kind": "industry", "industry": "space"})).status_code == 422


@pg
async def test_visitors_cannot_and_a_free_member_gets_what_their_own_page_shows(app, anon):  # noqa: F811
    assert (await anon.post("/api/research", json={"kind": "company", "symbols": ["RELIANCE"]})).status_code == 401
    f = await signed_in(app, "r804f@example.com")
    rep = (await f.post("/api/research", json={"kind": "company", "symbols": ["RELIANCE"]})).json()
    assert "(RELIANCE)" in rep["text"] and rep["audit"]["found"] == rep["audit"]["figures"]       # read as the member: their plan's page
    g = await signed_in(app, "r804g@example.com", plan="gold")
    gold = (await g.post("/api/research", json={"kind": "company", "symbols": ["RELIANCE"]})).json()
    assert gold["id"] != rep["id"]                                                                   # each member and plan: its own report


def test_the_figure_check_reads_hostile_text_in_linear_time():
    # CodeQL (polynomial regex on uncontrolled data): a report is built from a member's request, and its text goes through the figure check.
    # Text full of "](" or of spaces once took time growing with its square; now each is read once.
    import time as _t
    from finlit.ask import figcheck
    for bad in ["](" * 100_000, " " * 200_000 + "x", "- " + " " * 200_000 + "5%", "#" * 200_000 + "x", "|" + " " * 200_000 + "x",
                " " * 200_000 + "|" + " " * 200_000 + ":x", "1" * 200_000 + ". 5%"]:
        # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
        t0 = _t.thread_time()
        figcheck.figures_in(bad)
        assert _t.thread_time() - t0 < 0.5
    got = figcheck.figures_in("1. Revenue rose 12.5% to ₹4,200 Cr [link](https://x.com/a/2025/99) on 17 Dec\n   - Margin 21.1%\n## Profit 7,364 crore")
    assert [f["text"] for f in got] == ["12.5%", "₹4,200 Cr", "21.1%", "7,364 crore"]


def test_the_line_marks_come_off_as_the_old_pattern_took_them():
    # the plain-code mark reader (CodeQL fix) gives the same body as the old r"^\s*(?:\d{1,2}\.|[-*]|#+)\s+" on every kind of line
    import re as _re
    from finlit.ask import figcheck
    old = _re.compile(r"^\s*(?:\d{1,2}\.|[-*]|#+)\s+")
    lines = ["1. Sales 12%", "12. Sales", "123. Sales", "  - Margin 21.1%", "-5% fall", "* star", "*bold*", "## Profit", "#1 rank", "###",
             "#  ", "1.5 times", "  3.  spaced", "plain 4%", "", "   ", "-", "- ", "9.", "9. ", "\t- tab", "a. letter", "１. wide digit"]
    for ln in lines:
        assert figcheck._after_mark(ln) == old.sub("", ln, count=1), ln
    for ln in ["|---|---|", "| :--- | ---: |", "---", "  |  --", ":--", "| a | b |", "|-", "- item", "  "]:
        assert bool(figcheck.TABLE_RULE.match(ln)) == bool(_re.match(r"^\s*\|?\s*:?-{2,}", ln)), ln


# ---------------------------------------------------------------- the owner's signed-in check of 21 Dec 2026: what a member reads
def test_figures_read_in_the_indian_way_with_their_units():
    assert R.fmt(192113.4) == "1,92,113" and R.fmt(918994) == "9,18,994" and R.fmt(12345678) == "1,23,45,678" and R.fmt(999.5) == "999.5"
    assert R.fmt(-150000) == "-1,50,000" and R.fmt(1000) == "1,000" and R.fmt(None) == "–"
    v = {"value": 192113, "unit": "cr", "period": "FY26", "source": "statements"}
    assert R.shown(v) == "₹1,92,113 Cr (FY26) [FinLit, the yearly statements]"
    assert R.shown({"value": 38.2, "unit": "%", "period": "Q2 FY27", "source": "filing",
                    "document": {"kind": "Investor presentation", "filed": "2026-10-20", "page": 12}}) == "38.2% (Q2 FY27) [Investor presentation, 2026-10-20, p.12]"
    assert "| Market cap | ₹9,18,994 Cr (Today) |" in R.compare_table([{"symbol": "TCS", "keyMetrics": [{"key": "mcap", "label": "Market cap", "value": 918994, "unit": "Cr", "period": "Today"}]}])


def test_sections_are_numbered_headings_and_no_raw_markdown_is_left():
    text = R.assemble([("Overview", ["- Price ₹1,200"]), ("Empty", []), ("What the newest filings say", R.article_lines([
        {"document": "Call transcript", "filed": "2026-11-21", "sections": {"Demand": [{"point": "Volumes rose 8%.", "page": 4}]}}]))])
    assert text.startswith("1. Overview\n") and "\n\n2. What the newest filings say\n" in text and "Empty" not in text
    assert "##" not in text and "*Call" not in text and "From the Call transcript, filed 2026-11-21:" in text


def test_learn_questions_keep_their_question_and_the_intro_is_left_out():
    pieces = [{"heading": "Questions people ask", "section": "Questions people ask", "text": "Short answers to what investors ask most about the Nifty Bank. 14, a fixed number since 2016.", "cite": "/learn/indices/nifty-bank"},
              {"heading": "How many banks are in the Nifty Bank?", "section": "Questions people ask", "text": "14, a fixed number since 2016.", "cite": "/learn/indices/nifty-bank"},
              {"heading": "Market size", "section": "Market size", "text": "Deposits grew 11% in FY26 &amp; loans 12%.", "cite": "/learn/sectors/banks"}]
    kept = R.learn_pieces(pieces)
    assert len(kept) == 2 and kept[0]["heading"].startswith("How many banks")
    lines = R.learn_lines(kept)
    assert lines[0] == "- **How many banks are in the Nifty Bank?:** 14, a fixed number since 2016. [FinLit Learn, /learn/indices/nifty-bank]"
    assert lines[1].startswith("- **Market size:** Deposits grew 11% in FY26 & loans 12%.")


def test_an_industry_with_no_measures_says_so_plainly():
    assert R.industry_table({"measures": []}) == []
    t = R.industry_table({"measures": [{"label": "CASA ratio", "companies": [{"symbol": "HDFCBANK", "latest": {"value": 38.2, "unit": "%", "period": "Q2 FY27", "source": "filing",
                                                                                             "document": {"kind": "Investor presentation", "filed": "2026-10-20", "page": 12}}}]}]})
    assert t[1:] == ["| Company | CASA ratio |", "|---|---|", "| HDFCBANK | 38.2% (Q2 FY27) [Investor presentation, 2026-10-20, p.12] |"]


def test_a_filing_source_is_a_link_to_its_page_and_anything_else_stays_plain():
    assert R.cited("Investor presentation, 2026-10-20, p.12", "https://nsearchives.nseindia.com/corporate/HDFCBANK_IP.pdf", 12) == \
        "[Investor presentation, 2026-10-20, p.12](https://nsearchives.nseindia.com/corporate/HDFCBANK_IP.pdf#page=12)"
    assert R.cited("x", "http://example.com/a.pdf", 3) == "[x]" and R.cited("x", None) == "[x]" and R.cited("x", "https://a.in/b c") == "[x]"
    assert R.cited("x", "https://a.in/b.pdf#page=2", 5) == "[x](https://a.in/b.pdf#page=2)"
    v = {"value": 38.2, "unit": "%", "period": "Q2 FY27", "source": "filing",
         "document": {"kind": "Investor presentation", "filed": "2026-10-20", "page": 12, "link": "https://nsearchives.nseindia.com/c/IP.pdf"}}
    assert R.shown(v).endswith("[Investor presentation, 2026-10-20, p.12](https://nsearchives.nseindia.com/c/IP.pdf#page=12)")
    lines = R.article_lines([{"document": "Call transcript", "filed": "2026-11-21", "link": "https://nsearchives.nseindia.com/c.pdf",
                              "sections": {"Demand": [{"point": "Volumes rose 8%.", "page": 4}]}}])
    assert lines[1] == "- Demand: Volumes rose 8%. [Call transcript, 2026-11-21, p.4](https://nsearchives.nseindia.com/c.pdf#page=4)"
