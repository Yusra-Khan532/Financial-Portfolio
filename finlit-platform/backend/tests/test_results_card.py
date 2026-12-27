"""The latest quarterly results card (B3, 22 Dec 2026, item 8 of B3's no-card list: COM-07 "What were the highlights of Tata Motors' latest
quarterly results?"): the quarter's revenue, operating profit, net profit and EPS beside a year earlier and the quarter before (a change only
when both figures are positive), a lender's operating profit labelled as struck after interest, and up to three quotes of that quarter's results
filing, each checked again on its cited page. Figures and checked quotes only, never a verdict."""
from __future__ import annotations

import pytest

from finlit.ask import cards, resultscard as RC
from test_ask import FakeGateway


@pytest.fixture(autouse=True)
def _explain_off(monkeypatch):
    """These tests pin today's unshaped card text: the explain switch is held off here, whatever the environment says (B7's finding, 24 Dec
    2026: with ASK_EXPLAIN=on set, 11 of them read the shaped text). The shaped forms are pinned in tests/test_shaped_cards.py."""
    monkeypatch.setenv("ASK_EXPLAIN", "off")


@pytest.fixture(autouse=True)
def _own_company_list(monkeypatch):
    """WRITER #2724 (27 Dec 2026): these tests load their fake gateway's three companies into the company list kept in memory for an hour; each
    test gets its own copy, put back after it, so no later test reads a fresh-looking list without the rest of the market (the CI failure of
    test_writer_safety on shard 3 read this list)."""
    from finlit.ask import companies
    monkeypatch.setattr(companies, "_cache", dict(companies._cache))


@pytest.mark.parametrize("q", ["What were the highlights of Tata Motors' latest quarterly results?", "How were its latest results?",
                               "Show me Reliance's Q2 results", "What were the company's quarterly results?"])
def test_latest_results_questions_are_read(q):
    assert RC.asks_results(q)


@pytest.mark.parametrize("q", ["When are the next results?", "Did Reliance beat estimates this quarter?", "Why did Maruti's results disappoint this quarter?",
                               "What did management say about the latest results on the call?", "Which companies reported results today?",
                               "Compare TCS and Infosys latest results", "Will the next quarterly results be good?", "What is a results filing?",
                               "How did the stock react to the latest results?"])
def test_views_dates_comparisons_and_the_call_are_not_this_card(q):
    assert not RC.asks_results(q)


PER = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
ENDS = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
FIN = {"meta": {"statement": "consolidated"},
       "quarterly": {"pl": {"periods": PER, "periodEnds": ENDS,
                            "rows": {"revenue": [100000.0, 110000.0, 120000.0, 104000.0, 108000.0],
                                     "operating_profit": [12000.0, 13000.0, 14500.0, 11000.0, 11500.0],
                                     "net_profit": [-500.0, 3000.0, 4000.0, 2600.0, 2800.0], "eps": [-1.5, 8.2, 10.9, 7.1, 7.6]}}}}
SRC = "[FinLit company report, quarterly results · consolidated]"


def test_the_quarter_beside_a_year_earlier_and_the_quarter_before():
    lines = RC.figure_lines(FIN, lender=False)
    assert lines[0] == f"- Quarter: Sep 2026 (ended 30 Sep 2026) {SRC}"
    assert lines[1] == (f"- Revenue: ₹1.08 L Cr; ₹1.00 L Cr a year earlier (Sep 2025), up 8.0%; ₹1.04 L Cr the quarter before (Jun 2026), up 3.8% {SRC}")
    assert lines[2].startswith("- Operating profit: ₹11,500 Cr; ₹12,000 Cr a year earlier (Sep 2025), down 4.2%; ₹11,000 Cr the quarter before")
    # a loss a year earlier: both figures shown, no percentage
    assert lines[3] == f"- Net profit: ₹2,800 Cr; ₹−500 Cr a year earlier (Sep 2025); ₹2,600 Cr the quarter before (Jun 2026), up 7.7% {SRC}"
    assert lines[4].startswith("- EPS: ₹7.60; ₹−1.50 a year earlier (Sep 2025); ₹7.10 the quarter before (Jun 2026), up 7.0%")
    assert not any(w in " ".join(lines).lower() for w in ("strong", "weak", "good", "bad", "beat", "miss"))


def test_a_lender_operating_profit_is_labelled_as_after_interest_and_no_quarters_gives_nothing():
    assert RC.figure_lines(FIN, lender=True)[2].startswith("- Operating profit (after interest, as FinLit's company report works it out for a lender): ₹11,500 Cr")
    assert RC.figure_lines({"quarterly": {"pl": {"periods": [], "rows": {}}}}, False) == []
    blank_latest = {"quarterly": {"pl": {"periods": PER[:2] + ["Mar 2026"], "periodEnds": ENDS[:3],
                                         "rows": {"revenue": [1.0, 2.0, None], "net_profit": [1.0, 2.0, None]}}}}
    assert RC.figure_lines(blank_latest, False)[0].startswith("- Quarter: Dec 2025")       # a blank (copied) quarter is never the latest


ART = {"link": "https://example.com/r.pdf", "filed": "2026-11-07",
       "article": {"sections": {"overview": [{"point": "Strong quarter", "page": 1, "quote": "revenue from operations grew 8 per cent year on year"}],
                                "figures": [{"point": "x", "page": 2, "quote": "profit after tax of Rs 2,800 crore for the quarter"},
                                            {"point": "y", "page": 2, "quote": "a figure that is printed on no page at all"}]}},
       "pages": ["Revenue from operations grew 8 per cent year on year.", "Profit after tax of Rs 2,800 crore for the quarter."]}


def test_the_filing_quotes_checked_on_their_page_never_the_summary_line():
    assert RC.quote_lines(ART) == ["- “revenue from operations grew 8 per cent year on year” (page 1) [Results filing filed 7 Nov 2026]",
                                   "- “profit after tax of Rs 2,800 crore for the quarter” (page 2) [Results filing filed 7 Nov 2026]"]
    assert RC.quote_lines(None) == ["- The results filing's own words: FinLit has no checked article of this quarter's results filing yet "
                                    "[FinLit's checked article of the results filing]"]
    none_on_page = dict(ART, pages=["x", "y"])
    assert RC.quote_lines(none_on_page) == ["- The results filing's own words: none of the points of FinLit's article of it is found on its cited "
                                            "page [FinLit's checked article of the results filing]"]


class Conn:
    def __init__(self, row):
        self.row, self.calls = row, []

    async def fetchrow(self, sql, *a):
        self.calls.append((sql, a))
        return self.row


class Store:
    def __init__(self, conn):
        self.conn, self.pool = conn, self

    def acquire(self):
        return self

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


def gw(industry="Automobiles"):
    return FakeGateway({"/api/stocks/search-index": {"rows": [["TMCV", "Tata Motors Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]},
                        "/api/stocks/TMCV": {"profile": {"name": "Tata Motors Ltd"}}, "/api/stocks/TMCV/financials": FIN,
                        "/api/taxonomy/company/TMCV": {"industry": industry, "basic_industry": industry}})


async def test_the_card_for_a_named_company_and_for_the_page_company():
    from datetime import date
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())
    conn = Conn({"link": ART["link"], "filed": date(2026, 11, 7), "article": ART["article"], "pages": ART["pages"]})
    c = await RC.results_card(gw(), Store(conn), "What were the highlights of Tata Motors' latest quarterly results?")
    lines = c["text"].splitlines()
    assert lines[0] == "Tata Motors Ltd (TMCV): its latest quarterly results, from its FinLit company report and its results filing:"
    assert lines[1] == f"- Quarter: Sep 2026 (ended 30 Sep 2026) {SRC}" and lines[-1].startswith("- “profit after tax of Rs 2,800 crore")
    assert conn.calls[0][1] == ("TMCV", date(2026, 9, 30), date(2027, 1, 28))      # that quarter's filing: after it ended, within 120 days
    assert c["kind"] == "results" and c["subject"] == {"kind": "company", "id": "TMCV"} and c["shared"] is False
    companies._cache.update(at=0.0, names=[], symbols=set())
    p = await RC.results_card(gw(), Store(Conn(None)), "How were its latest results?", page_symbol="TMCV")
    assert p["text"].splitlines()[-1].startswith("- The results filing's own words: FinLit has no checked article")
    companies._cache.update(at=0.0, names=[], symbols=set())
    assert await RC.results_card(gw(), Store(Conn(None)), "How were the latest results?") is None             # no company at all
    assert await RC.results_card(gw(), None, "How were its latest results?", page_symbol="TMCV") is None       # no store


async def test_card_for_gives_the_results_card(monkeypatch):
    from datetime import date
    from finlit.ask import companies
    monkeypatch.setenv("ASK_CARDS", "on")
    companies._cache.update(at=0.0, names=[], symbols=set())

    class R:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True
    s = Store(Conn({"link": ART["link"], "filed": date(2026, 11, 7), "article": ART["article"], "pages": ART["pages"]}))
    s.redis = R()
    c = await cards.card_for(s, gw(), "What were the highlights of Tata Motors' latest quarterly results?", ["free"])
    assert c["kind"] == "results" and "₹1.08 L Cr" in c["text"]


@pytest.mark.parametrize("q", ["What were the latest quarterly GDP results?", "How were the latest results of the stress test?",
                               "What are the latest results of the RBI survey?", "What were the latest election results?",
                               "What were the latest exam results?"])
def test_results_that_are_not_a_company_quarter_are_not_this_card(q):
    # B3's check layer (22 Dec): the economy's, a survey's or an election's "results" are not a company's quarter
    assert not RC.asks_results(q)
