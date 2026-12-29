"""The launch pass of the member Ask path on the owner's 15 questions (B3, 23 Dec 2026, the coordinator's list): four of them got no card, or the
wrong one, on a company page or for an NSE group. Each is a case here, with the cases next to it that must stay as they were.

- "What is the bank's debt to equity?" on a bank's page: the lender line (the report leaves the ratio out for a lender, and why), as the same
  question naming the bank gets; a measure the report shows, its figure.
- "What are the contingent liabilities?" on a company page: what the company's own annual report says (or that FinLit has not read one), with
  the Glossary's meaning as one line; "What is a contingent liability?" stays the Glossary card.
- "What does the company do and where does it sell?" on a company page: the page's company's brief and its revenue by geography.
- "Rank private banks by gross NPA": the industry table, ordered by the newest filed figure.
"""
from __future__ import annotations

import pytest

from finlit.ask import cards, kpitable as KT, pagecards as PG, profilecards as PC
from test_ask import FakeGateway
from test_company_brief_tool_883 import _published
from test_figures_lenders import WHY, _ratios, _stock
from test_kpi_table_m6 import ENDS, PRIVATE, _block, _v
from test_page_doc_cards import ART, PAGES, Conn, Store
from test_profile_cards_com import _mix

INDEX = {"rows": [["HDFCBANK", "HDFC Bank Ltd"], ["TCS", "Tata Consultancy Services Ltd"], ["ZZCO", "ZZ Co Ltd"], ["XYZ", "XYZ Ltd"]]}


@pytest.fixture
def cards_on(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())
    yield
    companies._cache.update(at=0.0, names=[], symbols=set())


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


def _store(docs=None):
    s = Store(Conn(docs or {}))
    s.redis = _Redis()
    return s


def _gw(extra):
    return FakeGateway({"/api/stocks/search-index": INDEX, **extra})


def _bank():
    return {"/api/stocks/HDFCBANK": _stock("HDFC Bank Ltd"), "/api/stocks/HDFCBANK/ratios": _ratios(roe=(16.2, "%", "ROE")),
            "/api/taxonomy/company/HDFCBANK": {"industry": "Banks", "basic_industry": "Private Sector Bank"}}


# ---------------------------------------------------------------------------------------------------- Q3: a figure asked of the page's company
async def test_the_bank_debt_to_equity_on_its_page_is_the_lender_line(cards_on):
    c = await cards.card_for(_store(), _gw(_bank()), "What is the bank's debt to equity?", ["gold"], page_symbol="HDFCBANK")
    assert c is not None and c["kind"] == "figures"
    lines = c["text"].splitlines()
    assert "HDFC Bank Ltd" in lines[0] and lines[1] == f"- Debt to equity: {WHY}"
    assert c["subject"] == {"kind": "company", "id": "HDFCBANK"}


@pytest.mark.parametrize("q", ["What is its ROE?", "What is the bank's ROE?", "What's this bank's ROE?"])
async def test_a_figure_the_report_shows_is_shown_for_the_page_company(cards_on, q):
    c = await cards.card_for(_store(), _gw(_bank()), q, ["gold"], page_symbol="HDFCBANK")
    assert c is not None and c["kind"] == "figures" and "ROE: 16.20% (FY26)" in c["text"], q


@pytest.mark.parametrize("q", ["What is my debt to equity?", "What is Mahindra's debt to equity?", "What is TCS's debt to equity?",
                               "What was the bank's debt to equity in FY20?", "What is debt to equity?"])
async def test_never_the_page_company_figure_for_another_subject(cards_on, q):
    gw = _gw({**_bank(), "/api/stocks/TCS": _stock("Tata Consultancy Services Ltd"),
              "/api/stocks/TCS/ratios": _ratios(debt_to_equity=(0.09, "x", "Debt / equity")),
              "/api/taxonomy/company/TCS": {"industry": "IT - Software", "basic_industry": "Computers - Software & Consulting"}})
    c = await cards.card_for(_store(), gw, q, ["gold"], page_symbol="HDFCBANK")
    assert not (c and c["kind"] == "figures" and "HDFC Bank" in c["text"]), (q, c and c["text"])
    if q.startswith("What is TCS"):
        assert c["kind"] == "figures" and "Debt / equity: 0.09× (FY26)" in c["text"]               # the company named, never the page's


async def test_no_page_no_page_figure(cards_on):
    assert await cards.card_for(_store(), _gw(_bank()), "What is the bank's debt to equity?", ["gold"]) is None


# ---------------------------------------------------------------------------------------------------- Q11: the company's own items before the Glossary
async def test_the_contingent_liabilities_on_a_page_are_the_annual_report_card_with_the_meaning(cards_on):
    ar = {"link": "l1", "filed": __import__("datetime").date(2026, 8, 20), "article": __import__("json").dumps(ART),
          "pages": __import__("json").dumps(PAGES)}
    gw = _gw({"/api/stocks/ZZCO": {"profile": {"name": "ZZ Co Ltd"}}})
    c = await cards.card_for(_store({"Annual report": ar}), gw, "What are the contingent liabilities?", ["gold"], page_symbol="ZZCO")
    assert c["kind"] == "page" and c["subject"] == {"kind": "company", "id": "ZZCO"}
    lines = c["text"].splitlines()
    assert lines[0].startswith("ZZ Co Ltd (ZZCO), the company of this page: what its latest ")
    assert "“claims against the company not acknowledged as debts of Rs 1,204 crore” (page 2) [Annual report filed 20 Aug 2026]" in c["text"]
    assert lines[-1].startswith("- What a contingent liability is: A possible obligation") and lines[-1].endswith("[FinLit Glossary: Contingent liability]")
    # nothing read: the plain line, and the meaning still
    c2 = await cards.card_for(_store(), gw, "What are its contingent liabilities?", ["gold"], page_symbol="ZZCO")
    assert c2["kind"] == "page" and "FinLit has not read an annual report of this company yet" in c2["text"]
    assert c2["text"].splitlines()[-1].startswith("- What a contingent liability is: ")


@pytest.mark.parametrize("q", ["What is a contingent liability?", "What are contingent liabilities?", "What does contingent liability mean?"])
async def test_a_definition_stays_the_glossary_card_on_a_page(cards_on, q):
    gw = _gw({"/api/stocks/ZZCO": {"profile": {"name": "ZZ Co Ltd"}}})
    c = await cards.card_for(_store(), gw, q, ["gold"], page_symbol="ZZCO")
    assert c is not None and c["kind"] == "define", q


def test_the_company_items_are_asked_only_when_the_question_points_at_the_company():
    assert PG.doc_first("What are the contingent liabilities?") and PG.doc_first("What are its contingent liabilities?")
    assert PG.doc_first("What are the company's contingent liabilities?")
    assert not PG.doc_first("What are contingent liabilities?") and not PG.doc_first("What is a contingent liability?")
    assert not PG.doc_first("What is the meaning of contingent liabilities?") and not PG.doc_first("What is the ROE?")


# ---------------------------------------------------------------------------------------------------- Q13: what the page's company does
@pytest.mark.parametrize("q, kind", [("What does the company do and where does it sell?", "about+geography"),
                                     ("Where does it sell?", "geography"), ("Where does Wipro sell its products?", "geography"),
                                     ("What does it do?", "about")])
def test_where_it_sells_is_read_as_its_geography(q, kind):
    assert PC.asks_profile(q) == kind


async def test_what_the_page_company_does_and_where_it_sells(cards_on):
    mix = dict(_mix(), symbol="XYZ")
    gw = _gw({"/api/stocks/XYZ/brief": dict(_published(), symbol="XYZ"), "/api/company-mix/XYZ": mix,
              "/api/taxonomy/company/XYZ": {"symbol": "XYZ", "macro_sector": "Industrials", "sector": "Capital Goods", "industry": "Electrical Equipment",
                                            "basic_industry": "Heavy Electrical Equipment", "updated_at": None}})
    c = await cards.card_for(_store(), gw, "What does the company do and where does it sell?", ["gold"], page_symbol="XYZ")
    assert c is not None and c["kind"] == "profile" and "/api/stocks/XYZ/brief" in gw.paths and "/api/company-mix/XYZ" in gw.paths
    assert "print its segments by business, not by geography" in c["text"]          # the half not printed says why, never a blank
    c1 = await cards.card_for(_store(), gw, "What does the company do?", ["gold"], page_symbol="XYZ")
    assert c1["kind"] == "profile" and c1["subject"]["id"] == "XYZ"


async def test_no_page_or_another_company_never_the_page_profile(cards_on):
    gw = _gw({"/api/stocks/XYZ/brief": _published(), "/api/company-mix/XYZ": _mix()})
    assert await cards.card_for(_store(), gw, "What does the company do?", ["gold"]) is None
    c = await cards.card_for(_store(), gw, "What does Mahindra's company do?", ["gold"], page_symbol="XYZ")
    assert c is None or c.get("subject", {}).get("id") != "XYZ"


# ---------------------------------------------------------------------------------------------------- Q14: a ranking of an NSE group
GNPA = {"HDFCBANK": [1.24, 1.33, 1.17, 1.42], "ICICIBANK": [1.58, 1.67, 1.67, 1.97], "AXISBANK": [1.46, 1.57, 1.28, 1.46],
        "KOTAKBANK": [1.39, 1.48, 1.42, 1.50], "IDFCFIRSTB": [1.86, 1.97, 1.87, 1.94], "YESBANK": [1.6, 1.6, 1.7, 1.7]}


@pytest.mark.parametrize("q, order", [("Rank private banks by gross NPA", ("high", None)), ("Rank private banks by gross NPA, lowest first", ("low", None)),
                                      ("Private banks ranked by CASA ratio", ("high", None)), ("Order private banks by gross NPA", ("high", None))])
def test_rank_by_a_kpi_is_a_table_ordered_by_it(q, order):
    assert KT.asks_table(q) and KT.order_asked(q) == order
    kpis = ["gnpa"] if "npa" in q.lower() else ["casa"]
    assert KT.leftover(q, kpis, KT.norm(q)) == [], q


def test_rank_private_banks_by_gross_npa_highest_first_each_with_its_filing():
    vals = [_v(s, "gnpa", e, x) for s, xs in GNPA.items() for e, x in zip(ENDS, xs)]
    q = "Rank private banks by gross NPA"
    c = KT.table_card(_block(PRIVATE, vals), ["gnpa"], KT.quarters_asked(q), KT.order_asked(q), "private sector banks")
    lines = c["text"].splitlines()
    assert ", highest first by Gross NPA" in lines[0] and "(Q2 FY27)" in lines[0]
    assert [l.split(" | ")[0][2:] for l in lines[3:8]] == ["IDFC First Bank Ltd", "Yes Bank Ltd", "ICICI Bank Ltd", "Axis Bank Ltd", "Kotak Mahindra Bank Ltd"]
    assert all(l.endswith(" | Results filing, filed 18 Oct 2026, p.6 |") for l in lines[3:8])       # M9 task 2: a table, each row's filing


@pytest.mark.parametrize("q", ["Rank private banks by how good they are", "Rank the best private banks", "Should I rank private banks by gross NPA?"])
def test_a_rank_beyond_the_figures_is_not_a_table(q):
    assert not KT.asks_table(q)


# ---------------------------------------------------------------------------------------------------- "What's" is a question word, never a company
@pytest.mark.parametrize("q", ["What's its 52-week range?", "What’s its 52-week range?", "Who's the auditor of this company?", "Here's my question: its ROE?"])
def test_a_question_word_with_s_is_not_another_company(q):
    assert not PG.OTHER_NAME.search(q)
    assert PG.OTHER_NAME.search("What's Mahindra's 52-week range?") and PG.OTHER_NAME.search("What is Mahindra’s ROE?")


async def test_whats_its_range_on_a_page_is_the_page_card(cards_on):
    c = await cards.card_for(_store(), _gw(_bank()), "What's its 52-week range?", ["gold"], page_symbol="HDFCBANK")
    assert c is not None and c["kind"] == "page" and c["subject"] == {"kind": "company", "id": "HDFCBANK"} and "1,800" in c["text"]


def test_the_meaning_line_keeps_an_acronym_and_names_its_article():
    card = {"kind": "page", "text": "X (X), the company of this page: ...:\n- a line", "pages": [{"to": "/stocks/X", "label": "X company report"}]}
    g = {"text": "CASA ratio: Current and savings deposits as a share of all deposits. [FinLit Glossary: CASA ratio]\n- Why it matters: ...",
         "pages": [{"to": "/glossary#casa", "label": "Glossary: CASA ratio"}]}
    c = cards.with_meaning(card, g)
    assert c["text"].splitlines()[-1] == "- What a CASA ratio is: Current and savings deposits as a share of all deposits. [FinLit Glossary: CASA ratio]"
    assert c["pages"][-1] == {"to": "/glossary#casa", "label": "Glossary: CASA ratio"} and len(c["pages"]) == 2
    a = cards.with_meaning(card, {"text": "Auditor: An independent professional. [FinLit Glossary: Auditor]"})
    assert a["text"].endswith("\n- What an auditor is: An independent professional. [FinLit Glossary: Auditor]")
    assert cards.with_meaning(card, None) is card and cards.with_meaning(card, {"text": "no colon here"}) is card
