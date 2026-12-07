"""Task #618: the metadata-first document funnel (ask/funnel.py; passages.funnel_search).

What must hold:
- The question is read for the company (symbol or filed name, never a finance acronym or a plain word), the kind of document and the period
  (Indian fiscal year: Q2 FY27 is July to September 2026, its documents filed from October), or "latest".
- What the model passes wins; what it leaves out is read from the query.
- The search runs only over those documents (the newest of each company and kind on "latest"); when nothing matches it widens the period, then
  the kind of document, never the company, and says what it widened.
- The tool says what it narrowed by; the retrieval test gains a funnel mode."""

from datetime import date

import pytest

from finlit.ask import docstore, funnel as FN, passages as DP, tools as T
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration

KNOWN = {"HDFCBANK": "HDFC Bank Limited", "TCS": "Tata Consultancy Services Limited", "INFY": "Infosys Limited", "LT": "Larsen & Toubro Limited",
         "RELIANCE": "Reliance Industries Limited", "BAJFINANCE": "Bajaj Finance Limited", "EPS": "Some EPS Company Limited", "ITC": "ITC Limited"}


# ------------------------------------------------------------------------------------------------------------------ reading the question
@pytest.mark.parametrize("q,kinds", [
    ("What did management say on the Q2 concall?", ["Call transcript"]),
    ("TCS earnings call commentary on deal wins", ["Call transcript"]),
    ("HDFC Bank investor presentation slide on CASA", ["Investor presentation"]),
    ("Infosys AR FY26 risk factors", ["Annual report"]),
    ("what does the annual report say about related parties", ["Annual report"]),
    ("audited results for the year", ["Results filing"]),
    ("Reliance investor day targets", ["Investor day"]),
    ("the call option premium and a margin call", []),         # not documents
    ("are margins rising", []),                                # 'ar' inside a word or in lower case is never the annual report
])
def test_the_kind_of_document_is_read_from_the_question(q, kinds):
    assert FN.kinds_in(q) == kinds


@pytest.mark.parametrize("q,label,since,until", [
    ("GNPA in Q2 FY27", "Q2 FY27", date(2026, 10, 1), date(2026, 12, 19)),
    ("deal wins 2QFY27", "Q2 FY27", date(2026, 10, 1), date(2026, 12, 19)),
    ("Q2FY27 margin", "Q2 FY27", date(2026, 10, 1), date(2026, 12, 19)),
    ("second quarter of FY 2026-27", "Q2 FY27", date(2026, 10, 1), date(2026, 12, 19)),
    ("Q4 FY26 results", "Q4 FY26", date(2026, 4, 1), date(2026, 7, 4)),
    ("Q1 FY2027", "Q1 FY27", date(2026, 7, 1), date(2026, 9, 18)),
    ("H1 FY27 loan growth", "H1 FY27", date(2026, 10, 1), date(2026, 12, 19)),
    ("FY26 revenue mix", "FY26", date(2025, 7, 1), date(2026, 10, 17)),
    ("revenue in 2025-26", "FY26", date(2025, 7, 1), date(2026, 10, 17)),
])
def test_the_period_is_read_in_the_indian_fiscal_year_as_a_filing_window(q, label, since, until):
    p = FN.period_in(q)
    assert (p["label"], p["since"], p["until"]) == (label, since, until)


@pytest.mark.parametrize("q", ["filed on 2026-10-18", "in 2026", "page 2025-12", "nothing here", "FY 2025-27"])
def test_a_date_a_bare_year_or_a_wrong_span_is_not_a_period(q):
    assert FN.period_in(q) is None


@pytest.mark.parametrize("q", ["latest concall", "the most recent presentation", "what did they say last quarter", "this quarter's margin"])
def test_latest_means_the_newest_document(q):
    assert FN.period_in(q) == {"label": "latest", "latest": True}


def test_an_annual_report_of_a_year_is_the_one_filed_after_it_ends():
    p = FN.plan("Infosys FY26 annual report on attrition", {}, KNOWN)
    assert p["symbols"] == ["INFY"] and p["kinds"] == ["Annual report"] and p["since"] == date(2026, 4, 1) and p["until"] > date(2026, 10, 17)


@pytest.mark.parametrize("q,syms", [
    ("What was HDFC Bank's GNPA?", ["HDFCBANK"]),
    ("Compare TCS and Infosys deal wins", ["TCS", "INFY"]),
    ("Larsen and Toubro order book", ["LT"]),
    ("Larsen & Toubro order book", ["LT"]),
    ("LT order inflow", ["LT"]),
    ("Reliance capex", ["RELIANCE"]),
    ("their reliance on debt", []),                      # the plain word is never the company
    ("EPS and PAT of the quarter", []),                  # a finance acronym is never a symbol
    ("is it a lt debt", []),                             # a short symbol counts only in capitals
    ("ITC dividend", ["ITC"]),
])
def test_the_company_is_read_from_its_symbol_or_filed_name(q, syms):
    assert FN.companies_in(q, KNOWN) == syms


def test_what_the_model_passes_wins_and_the_rest_is_read_from_the_query():
    p = FN.plan("GNPA in Q2 FY27 presentation", {"symbol": "hdfcbank"}, KNOWN)
    assert p["symbols"] == ["HDFCBANK"] and p["kinds"] == ["Investor presentation"] and p["period"] == "Q2 FY27"
    assert p["found"] == {"companies": "given", "document": "question", "period": "question"}
    p = FN.plan("deal wins", {"symbol": "TCS", "document": "Call transcript", "period": "Q1 FY27"}, KNOWN)
    assert p["kinds"] == ["Call transcript"] and p["since"] == date(2026, 7, 1) and p["found"]["period"] == "given"
    p = FN.plan("deal wins", {"symbol": "TCS", "since": "2026-10-01"}, KNOWN)
    assert p["since"] == date(2026, 10, 1) and p["until"] is None


def test_the_search_widens_the_period_then_the_kind_never_the_company():
    p = FN.plan("HDFC Bank Q2 FY27 concall on deposits", {}, KNOWN)
    names = [s for s, _ in FN.steps(p)]
    assert names == ["", "period", "document"]
    assert all(q["symbols"] == ["HDFCBANK"] for _, q in FN.steps(p))
    assert FN.steps(p)[1][1]["since"] is None and FN.steps(p)[2][1]["kinds"] == []
    assert [s for s, _ in FN.steps(FN.plan("deposits", {"symbol": "HDFCBANK"}, KNOWN))] == [""]


def test_the_tool_takes_a_period_and_says_it_narrows_first():
    d = next(x for x in T.definitions() if x["name"] == "search_documents")
    assert "period" in d["input_schema"]["properties"] and "narrows first" in d["description"]


# ------------------------------------------------------------------------------------------------------------------ with the database
async def _clean(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_passages")
        await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://test618/%'")
        await conn.execute("UPDATE document_pages SET passages_at = now()")
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('HDFCBANK', 'HDFC Bank Limited'), ('ICICIBANK', 'ICICI Bank Limited') "
                           "ON CONFLICT (symbol) DO NOTHING")
    FN._known.update(at=0.0, map={})


async def _keep(store, link, sym, kind, filed, pages):
    assert await docstore.put_pages(store, "https://test618/" + link, sym, kind, f"{sym} {kind}", filed, pages)


async def _docs(store):
    await _clean(store)
    await _keep(store, "hdfc-q1-call", "HDFCBANK", "Call transcript", date(2026, 7, 20), ["Deposits grew 16% this quarter and CASA was 35%"])
    await _keep(store, "hdfc-q2-call", "HDFCBANK", "Call transcript", date(2026, 10, 19), ["Deposits grew 15.1% this quarter and CASA was 34%"])
    await _keep(store, "hdfc-q2-deck", "HDFCBANK", "Investor presentation", date(2026, 10, 18), ["Deposits slide: total deposits Rs 27 lakh crore"])
    await _keep(store, "icici-q2-call", "ICICIBANK", "Call transcript", date(2026, 10, 25), ["Deposits grew 14% this quarter, led by term deposits"])


@pg
async def test_the_question_narrows_the_search_to_its_company_kind_and_quarter(store):
    await _docs(store)
    got, how = await DP.funnel_search(store, "HDFC Bank deposits growth in the Q1 FY27 concall", {})
    assert [p["link"] for p in got["pages"]] == ["https://test618/hdfc-q1-call"]
    assert how["companies"] == ["HDFCBANK"] and how["document"] == ["Call transcript"] and how["period"] == "Q1 FY27" and how["widened"] == []
    got, how = await DP.funnel_search(store, "HDFC Bank deposits in the latest concall", {})
    assert [p["link"] for p in got["pages"]] == ["https://test618/hdfc-q2-call"] and how["latestOnly"]


@pg
async def test_when_nothing_matches_the_period_it_widens_and_says_so(store):
    await _docs(store)
    got, how = await DP.funnel_search(store, "HDFC Bank deposits Q3 FY27 concall", {})
    assert got["pages"] and all(p["symbol"] == "HDFCBANK" for p in got["pages"]) and how["widened"] == ["period"] and how["askedPeriod"] == "Q3 FY27"
    got, how = await DP.funnel_search(store, "deposits", {"symbol": "ICICIBANK", "document": "Annual report"})
    assert got["pages"] and got["pages"][0]["symbol"] == "ICICIBANK" and how["widened"] == ["document"]
    got, how = await DP.funnel_search(store, "deposits", {"symbol": "SBIN"})
    assert got["pages"] == []                                                              # never another company's page


@pg
async def test_the_tool_reports_what_it_narrowed_by_and_warns_when_it_widened(store):
    await _docs(store)

    from types import SimpleNamespace
    gw = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=store, settings=None)))
    out = await DP.search_documents(gw, {"query": "HDFC Bank deposits Q3 FY27 concall"})
    assert out.data["narrowedBy"]["askedPeriod"] == "Q3 FY27" and out.data["narrowedBy"]["widened"] == ["period"]
    assert out.data["pages"] and any("never present them as the period asked" in n for n in out.notes)
