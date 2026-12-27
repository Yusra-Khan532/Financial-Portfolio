"""WRITER PR 1 (the coordinator, 26 Dec 2026): the company block (ask/companyblock.py) and what the writer is given before it starts
(ask/evidence.py, the Learn-doc routing fixes in ask/ownreports.py). The measured gap: on set 5 FinLit held every answering fact and the
writer's evidence held none of them."""
import asyncio
import json
import time

import pytest

from finlit.ask import companyblock as B
from finlit.ask import evidence as E
from finlit.ask import ownreports as O

BANK_REG = {
    "symbol": "SAHYBANK", "industry": "Banks", "basicIndustry": "Private Sector Bank",
    "kpis": [{"id": "casa", "name": "CASA ratio", "definition": "Current and savings account deposits as a share of total deposits.", "unit": "pct"},
             {"id": "nim", "name": "Net interest margin", "definition": "Net interest income as a share of average interest-earning assets.", "unit": "pct"},
             {"id": "gnpa", "name": "Gross NPA", "definition": "Gross non-performing assets as a % of gross advances.", "unit": "pct"},
             {"id": "car", "name": "Capital adequacy ratio (CRAR)", "definition": "Capital as a % of risk-weighted assets.", "unit": "pct"}],
    "company": {"name": "Sahyadri Bank Ltd", "symbol": "SAHYBANK", "kpis": {
        "nim": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": 3.1, "valueText": "3.10%", "status": "filed",
                 "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}},
                {"quarter": "Q1 FY27", "periodEnd": "2026-06-30", "value": 3.2, "valueText": "3.20%", "status": "filed",
                 "document": {"kind": "Investor presentation", "filed": "2026-07-20", "page": 9}},
                {"quarter": "Q2 FY26", "periodEnd": "2025-09-30", "value": 3.42, "valueText": "3.42%", "status": "filed",
                 "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}}],
        "casa": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": 38.0, "valueText": "38.00%", "status": "filed",
                  "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}}],
        "gnpa": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": None, "status": "not_filed", "reason": "not_printed",
                  "document": {"kind": "Results filing", "filed": "2026-10-24"}}]}}}
FIN = {"meta": {"statement": "consolidated"},
       "quarterly": {"pl": {"periods": ["Sep 2025", "Jun 2026", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-06-30", "2026-09-30"],
                            "rows": {"revenue": [1000, 1050, 970], "operating_profit": [360, 330, 300.7], "net_profit": [365.85, 320, 300]}}}}
BRIEF = {"symbol": "MADHUBAN", "name": "Madhuban Foods Ltd", "state": "published",
         "brief": {"about": [{"text": "Madhuban Foods makes packaged flour, edible oils and spices, sold in 14 states.", "cites": [{"doc": "AR", "page": 3}]}],
                   "docs": {"AR": {"title": "Annual report 2025-26", "kind": "Annual report", "date": "2026-06-15"}}}}
EVENTS = {"actions": [{"date": "2026-06-05", "type": "final_dividend", "title": "Final dividend \u00b7 \u20b96 per share", "forFY": "FY26"},
                      {"date": "2025-08-14", "type": "final_dividend", "title": "Final dividend \u00b7 \u20b95.5 per share", "forFY": "FY25"},
                      {"date": "2026-09-01", "type": "bonus", "title": "Bonus 1:1"}]}
SUMMARY = {"profile": {"name": "Sahyadri Bank Ltd", "sector": "Financial Services", "industry": "Banks"}}


# ------------------------------------------------------------------------------------------------ the registry measures
def test_measures_carry_both_periods_their_filing_and_page_and_a_meaning():
    ms, empty = B.measures_of(BANK_REG, "Is Sahyadri Bank earning enough on its loans these days?")
    nim = next(m for m in ms if m["id"] == "nim")
    assert nim["latest"] == {"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "valueText": "3.10%", "source": "Investor presentation, filed 22 Oct 2026, p.8"}
    assert nim["prior"]["quarter"] == "Q2 FY26" and nim["prior"]["valueText"] == "3.42%"     # the same quarter a year earlier, not Q1 FY27
    assert nim["definition"].startswith("Net interest income")
    assert "Gross NPA" in empty and "Capital adequacy ratio (CRAR)" in empty                   # not filed, or no row: named, never zero


def test_a_measure_the_question_names_comes_first():
    ms, _ = B.measures_of(BANK_REG, "What is Sahyadri Bank's net interest margin?")
    assert ms[0]["id"] == "nim"
    ms, _ = B.measures_of(BANK_REG, "What is Sahyadri Bank's CASA?")
    assert ms[0]["id"] == "casa"


def test_a_withdrawn_or_withheld_figure_never_reaches_the_writer(monkeypatch):
    from finlit.kpireg import service as KS
    gone = {("SAHYBANK", "nim", "2026-09-30", 3.1)}
    monkeypatch.setattr(KS, "_figure_withdrawn", lambda r: (r["symbol"], r["kpi"], str(r["period_end"]), r["value"]) in gone, raising=False)
    block = B.build("SAHYBANK", SUMMARY, FIN, BANK_REG, None, None, "Is Sahyadri Bank earning enough on its loans?")
    text = B.render(block)
    assert "3.10%" not in text
    nim = next(m for m in block["measures"] if m["id"] == "nim")
    assert nim["latest"]["valueText"] == "3.20%"                 # the next filed figure stands; the withdrawn one is never shown


def test_a_measure_with_every_figure_withdrawn_reads_not_read_yet(monkeypatch):
    from finlit.kpireg import service as KS
    monkeypatch.setattr(KS, "_figure_withdrawn", lambda r: r["kpi"] == "casa", raising=False)
    ms, empty = B.measures_of(BANK_REG, "")
    assert "casa" not in [m["id"] for m in ms] and "CASA ratio" in empty


def test_at_most_six_measures_and_six_names_not_read():
    kpis = [{"id": f"k{i}", "name": f"Measure {i}", "definition": "d", "unit": "pct"} for i in range(10)]
    cells = {f"k{i}": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": i, "valueText": f"{i}%", "status": "filed", "document": {}}]
             for i in range(8)}
    ms, empty = B.measures_of({"symbol": "X", "kpis": kpis, "company": {"kpis": cells}}, "")
    assert len(ms) == B.MAX_MEASURES and empty == ["Measure 8", "Measure 9"]


def test_a_measure_for_another_kind_of_company_is_not_named_as_not_read():
    reg = {"symbol": "VEGAMOT", "basicIndustry": "Passenger Cars & Utility Vehicles",
           "kpis": [{"id": "vol_2w", "name": "Two-wheelers sold", "appliesTo": ["2/3 Wheelers"]},
                    {"id": "vol_total", "name": "Vehicles sold", "appliesTo": []},
                    {"id": "vol_pv", "name": "Passenger vehicles sold", "appliesTo": ["Passenger Cars & Utility Vehicles"]}], "company": {"kpis": {}}}
    assert B.measures_of(reg, "")[1] == ["Vehicles sold", "Passenger vehicles sold"]


# ------------------------------------------------------------------------------------------------ results, About, dividend, terms
def test_results_are_the_quarter_against_the_same_quarter_a_year_earlier_with_the_basis():
    r = B.results_of(FIN)
    assert (r["latest"], r["prior"], r["sameQuarter"], r["basis"]) == ("Sep 2026", "Sep 2025", True, "consolidated")
    rows = {x["key"]: x for x in r["rows"]}
    assert rows["revenue"]["latest"] == 970 and rows["revenue"]["prior"] == 1000 and rows["revenue"]["changePct"] == -3.0
    assert rows["net_profit"]["changePct"] == -18.0


def test_results_say_when_only_the_quarter_before_is_held():
    fin = {"meta": {"statement": "standalone"}, "quarterly": {"pl": {"periods": ["Jun 2026", "Sep 2026"], "periodEnds": ["2026-06-30", "2026-09-30"],
                                                                     "rows": {"revenue": [100, 110]}}}}
    r = B.results_of(fin)
    assert r["prior"] == "Jun 2026" and r["sameQuarter"] is False
    text = B.render(B.build("X", {"profile": {"name": "X Ltd"}}, fin, None, None, None))
    assert "the quarter before" in text and "standalone" in text


def test_the_about_line_is_the_brief_s_with_its_document_never_the_classification():
    a = B.about_of(BRIEF)
    assert a == {"text": "Madhuban Foods makes packaged flour, edible oils and spices, sold in 14 states.", "source": "Annual report 2025-26, 15 Jun 2026, p.3"}
    assert B.about_of({**BRIEF, "state": "empty"}) is None
    block = B.build("MADHUBAN", {"profile": {"name": "Madhuban Foods Ltd", "industry": "Packaged Foods"}}, FIN, None, {**BRIEF, "state": "empty"}, None)
    assert block["about"] is None and "Packaged Foods" not in B.render(block)


def test_the_last_dividend_is_one_dated_line():
    d = B.dividend_of(EVENTS)
    assert d["date"] == "2026-06-05" and "\u20b96 per share" in d["text"] and "5 Jun 2026" in d["text"] and "FY26" in d["text"]
    assert B.dividend_of({"actions": [{"date": "2026-09-01", "type": "bonus"}]}) is None


def test_a_dividend_asked_with_none_held_is_said_so():
    block = B.build("TARANG", {"profile": {"name": "Tarang Telecom Ltd"}}, FIN, None, None, {"actions": []}, "Tarang Telecom dividend date")
    assert "FinLit holds no dividend or record date for Tarang Telecom Ltd" in B.render(block)
    block = B.build("TARANG", {"profile": {"name": "Tarang Telecom Ltd"}}, FIN, None, None, {"actions": []}, "how did Tarang do")
    assert "dividend" not in B.render(block).lower()


def test_glossary_terms_named_in_the_question_at_most_three():
    got = [t["term"] for t in B.terms_of("tell me what EBITDA means, Setu Infotech talks about it a lot")]
    assert got and got[0].upper().startswith("EBITDA")
    assert len(B.terms_of("EBITDA, P/E ratio, ROE, ROCE and free cash flow explained")) == 3
    assert B.terms_of("how did the company's profit and revenue do this quarter") == []    # plain words are no term


def test_plain_words_are_never_taken_for_a_term():
    for q in ("What did FMCG companies say about rural demand in their latest earnings calls?",     # never "Option (call and put)"
              "What GST changes in the last year affected car and two-wheeler makers, and how?",    # never "Capital adequacy ratio (CAR)"
              "What are the biggest risks for Indian small-cap investors right now?",
              "What would make it more diversified, in general terms?",
              "Explain the aerospace and defence sector in India and the companies in it"):
        assert B.terms_of(q) == [], q
    assert [t["term"] for t in B.terms_of("What is a P/E ratio, and how should I read it?")] == ["Price-to-earnings ratio (P/E)"]
    assert "Real estate investment trust (REIT)" in [t["term"] for t in B.terms_of("What is a REIT in India?")]


def test_nothing_held_is_no_block():
    assert B.build("ZZZ", {}, {}, {}, {}, {}) is None
    assert B.build("TITAN", {"profile": {"name": "Titan Company Ltd"}}, {}, {"kpis": []}, {"state": "empty"}, {"actions": []}) is None


# ------------------------------------------------------------------------------------------------ the rendered block
def test_every_figure_in_the_block_carries_its_period_and_source_and_not_read_never_opens():
    block = B.build("SAHYBANK", SUMMARY, FIN, BANK_REG, None, EVENTS, "Is Sahyadri Bank earning enough on its loans these days?")
    text = B.render(block)
    assert text.startswith('<finlit_figures company="Sahyadri Bank Ltd (SAHYBANK)">')
    assert "Net interest margin: 3.10% (Q2 FY27) [Investor presentation, filed 22 Oct 2026, p.8] against 3.42% (Q2 FY26)" in text
    assert "revenue 970 against 1,000 (-3.0%)" in text and "Sep 2026 quarter against Sep 2025" in text
    nr = next(ln for ln in text.splitlines() if ln.startswith("Not read"))
    assert "never a zero" in nr and "never the opening of the answer" in nr and "Gross NPA" in nr
    assert text.splitlines()[2] != nr


def test_the_block_stays_small():
    kpis = [{"id": f"k{i}", "name": f"A long measure name number {i}", "definition": "x" * 160, "unit": "pct"} for i in range(12)]
    cells = {f"k{i}": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": i, "valueText": f"{i}.00%", "status": "filed",
                        "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}},
                       {"quarter": "Q2 FY26", "periodEnd": "2025-09-30", "value": i, "valueText": f"{i}.00%", "status": "filed",
                        "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}}] for i in range(12)}
    block = B.build("X", {"profile": {"name": "X Ltd"}}, FIN, {"symbol": "X", "kpis": kpis, "company": {"kpis": cells}}, BRIEF, EVENTS,
                    "what is EBITDA and P/E and ROE for X")
    assert len(B.render(block)) < 3600                    # about 800 tokens at most for one company


def test_a_second_company_not_held_is_named():
    assert B.unheld_names("how does Sahyadri Bank stack up against Indus Coastal Bank", ["Sahyadri Bank Ltd"]) == ["Indus Coastal Bank"]
    assert B.unheld_names("Compare Sahyadri Bank vs Indus Coastal Bank on NIM", ["Sahyadri Bank Ltd"]) == ["Indus Coastal Bank"]
    assert B.unheld_names("How does HDFC Bank compare with the Nifty?", ["HDFC Bank Ltd"]) == []
    assert B.unheld_names("Compare TCS and Infosys", ["Tata Consultancy Services Ltd", "Infosys Ltd"]) == []
    assert B.unheld_names("Compare Tata Motors and Vega Motors", ["Tata Motors Ltd"]) == ["Vega Motors"]   # api.py checks the search index too
    line = B.not_held("Indus Coastal Bank")
    assert "FinLit's data has no listed company under the name Indus Coastal Bank" in line and "does not hold" not in line


INDEX_ROWS = [["ETERNAL", "Eternal Ltd"], ["HINDUNILVR", "Hindustan Unilever Ltd"], ["LT", "Larsen & Toubro Ltd"],
              ["SBILIFE", "SBI Life Insurance Company Ltd"], ["TMPV", "Tata Motors Passenger Vehicles Ltd"],
              ["TMCV", "Tata Motors Commercial Vehicles Ltd"], ["NESTLEIND", "Nestle India Ltd"], ["MRF", "MRF Ltd"], ["APOLLOTYRE", "Apollo Tyres Ltd"],
              ["APOLLOHOSP", "Apollo Hospitals Enterprise Ltd"], ["JIOFIN", "Jio Financial Services Ltd"], ["RELIANCE", "Reliance Industries Ltd"]]


def test_a_name_the_index_knows_in_any_form_is_never_said_to_be_missing():
    from finlit.ask import companies
    names, symbols = companies.index_from(INDEX_ROWS)
    for near in ("Jio", "Zomato", "HUL", "L&T", "SBI Life", "Tata Motors", "Nestle", "MRF", "Apollo", "Eternal", "Larsen"):
        assert B.known_name(near, names, symbols), near
    for unknown in ("Indus Coastal Bank", "Vega Motors"):
        assert not B.known_name(unknown, names, symbols), unknown
    # "MRF or Apollo" on MRF's page: Apollo is a candidate, and the index knows it, so no line is written for it
    assert B.unheld_names("Is MRF better or Apollo?", ["MRF Ltd"]) == ["Apollo"] and B.known_name("Apollo", names, symbols)


def test_a_previous_measure_that_is_not_a_year_earlier_says_the_quarter_before():
    reg = json.loads(json.dumps(BANK_REG))
    reg["company"]["kpis"]["nim"] = reg["company"]["kpis"]["nim"][:2]          # Q2 FY27 and Q1 FY27 only
    measures, _ = B.measures_of(reg, "NIM")
    assert measures[0]["sameQuarter"] is False
    text = B.render(B.build("SAHYBANK", SUMMARY, None, reg, None, None, "NIM"))
    assert "against 3.20% (Q1 FY27, the quarter before)" in text
    measures, _ = B.measures_of(BANK_REG, "NIM")
    assert measures[0]["sameQuarter"] is True and "the quarter before" not in B.render(B.build("SAHYBANK", SUMMARY, None, BANK_REG, None, None, "NIM"))


def _gw(fail: str = "", slow: str = "", missing: str = ""):
    data = {"/api/stocks/SAHYBANK": SUMMARY, "/api/stocks/SAHYBANK/financials": FIN, "/api/kpi-registry/company/SAHYBANK": BANK_REG,
            "/api/stocks/SAHYBANK/brief": BRIEF, "/api/stocks/SAHYBANK/events": EVENTS}

    class Gw:
        async def json(self, path, subject=None):
            if fail and path.endswith(fail):
                raise RuntimeError("The data service is not available right now. Please try again shortly.")
            if missing and path.endswith(missing):
                raise RuntimeError("The company report was not found in FinLit's data.")
            if slow and path.endswith(slow):
                await asyncio.sleep(30)
            return data[path]
    return Gw()


@pytest.mark.parametrize("route,part,word", [("/events", "events", "corporate-actions"), ("/financials", "results", "quarterly results"),
                                             ("/company/SAHYBANK", "registry", "KPI registry")])
async def test_a_failed_read_is_never_not_held(route, part, word):
    block = await B.read(_gw(fail=route), "SAHYBANK", "Does it pay a dividend? Its NIM and results?")
    text = B.render(block)
    assert block["unread"] == [part] and f"{word}" in text and "could not be read just now" in text
    assert "holds no" not in text.lower()
    if part == "registry":
        assert "Not read from the filings yet" not in text and not block["measures"]
    if part == "events":
        assert not block["dividendAsked"] and "Dividends: FinLit holds no" not in text
    if part == "results":
        assert block["results"] is None and "Results," not in text


async def test_a_route_that_answers_with_nothing_is_not_held():
    block = await B.read(_gw(missing="/events"), "SAHYBANK", "Does it pay a dividend?")
    text = B.render(block)
    assert block["unread"] == [] and "FinLit holds no dividend or record date" in text and "could not be read" not in text


async def test_a_slow_read_goes_out_without_that_part_in_time():
    started = time.monotonic()
    block = await B.read(_gw(slow="/events"), "SAHYBANK", "Does it pay a dividend? NIM?", until=started + 3.0)
    took = time.monotonic() - started
    assert took < 3.0                                                      # back before the cards' own limit (the read stalls 30 s), never later
    assert block["unread"] == ["events"] and block["measures"] and block["results"] and "holds no" not in B.render(block).lower()


async def test_the_reader_reads_as_the_member_and_never_raises():
    seen = []

    class Gw:
        async def json(self, path, subject=None):
            seen.append(path)
            if path.endswith("/brief"):
                raise RuntimeError("down")
            return {"/api/stocks/SAHYBANK": SUMMARY, "/api/stocks/SAHYBANK/financials": FIN, "/api/kpi-registry/company/SAHYBANK": BANK_REG,
                    "/api/stocks/SAHYBANK/events": EVENTS}[path]
    block = await B.read(Gw(), "SAHYBANK", "net interest margin")
    assert sorted(seen) == sorted(p.format(s="SAHYBANK") for p in B.ROUTES)
    assert block["about"] is None and block["measures"][0]["id"] == "nim" and block["dividend"]


# ------------------------------------------------------------------------------------------------ evidence: cards, theme reads, documents
def test_with_the_writer_on_a_card_stands_in_only_when_it_answers():
    price = {"kind": "figures", "text": "Reliance (RELIANCE): Rs 1,412 on 24 Dec 2026.", "sources": ["get_stock_quote"]}
    assert E.answers(price, "What is Reliance's share price?") is True
    assert E.answers(price, "Is Reliance in good shape?") is False
    assert E.answers({"kind": "company", "text": "FinLit didn't find a figure that answers this for Setu Infotech.", "sources": ["get_company_card"]},
                     "how is Setu doing") is False
    assert E.answers({"kind": "figures", "text": "Not shown: ROCE (FinLit's report has no figure for X).", "sources": ["get_ratios"]}, "X's ROCE?") is False
    assert E.answers({"kind": "company", "text": "Setu Infotech: ...", "parts": {"meaning": [], "context": [], "missing": {"meaning": "x"}}}, "Setu?") is False
    assert E.answers({"kind": "define", "text": "P/E ratio: the share price divided by earnings per share.", "sources": ["lookup_glossary"]},
                     "What is a P/E ratio?") is True
    assert E.answers(None, "x") is False and E.answers({"text": " "}, "x") is False


def test_a_theme_question_with_no_learn_doc_reads_the_search_s_best_pages():
    q = "What did FMCG companies say about rural demand in their latest earnings calls?"
    assert E.theme_search(q, ["financials", "sector:rural_agri"], [], False) == ("search_documents", {"query": q, "limit": E.THEME_PAGES})
    assert E.theme_search(q, ["financials"], ["HINDUNILVR"], False) is None           # a company named: its own reads
    assert E.theme_search(q, ["financials"], [], False, page="ITC") is None
    assert E.theme_search("What is EBITDA?", ["concept"], [], False) is None
    assert E.theme_search(q, ["financials"], [], True) is None                         # the member's own data never goes out
    assert E.theme_search("Why has its profit margin been so low over the years?", ["financials"], [], False, followup=True) is None


def test_the_second_and_third_companies_get_documents_inside_the_same_total():
    kinds, shares = ["investor_presentation", "results_filing", "call_transcript"], [4500, 4500, 4500]
    one = E.doc_plan(["A"], kinds, shares)
    three = E.doc_plan(["A", "B", "C", "D"], kinds, shares)
    assert sum(c for _, _, c in one) == 13500 and sum(c for _, _, c in three) == 13500
    assert {s for s, _, _ in three} == {"A", "B", "C"}
    assert all(c >= 1500 for _, _, c in E.doc_plan(["A", "B", "C"], ["results_filing"], [3000]))


# ------------------------------------------------------------------------------------------------ the Learn doc routes
def test_a_bank_fixed_deposit_is_not_the_banks_report():
    assert O.wants_report("What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?") is None
    assert O.wants_report("Compare bank FD rates with debt funds") is None
    assert O.wants_report("Why did bank profits jump last quarter?")[1] == "Banks"
    assert O.wants_report("How are mutual funds and foreign investors positioned in Indian banks this year?")[1] == "Banks"


def test_two_wordings_of_one_sector_ask_read_the_same_doc():
    o2 = O.wants_report("Explain the aerospace and defence sector in India and the companies in it")
    q7 = O.wants_report("Explain India's defence and aerospace sector: the listed companies, what drives their orders, and the main risks.")
    assert o2 is not None and o2 == q7


# ------------------------------------------------------------------------------------------------ end to end: the writer's first message
@pytest.mark.integration
async def test_the_writer_s_first_message_holds_the_company_block(app, ingested):  # noqa: F811
    from test_ask import FakeClient, FakeStream, ask, enable
    from finlit.ask import companies
    companies._cache.update(at=None, names=[], symbols=set(), codes={})   # not another test's company list (tests/test_results_card.py's
    #                                                                       fake three-company list stayed for its hour: #2723 shard 1)

    class Recorder(FakeClient):
        def __init__(self):
            super().__init__([])

        def stream(self, **params):
            self.calls.append({**params, "messages": list(params["messages"])})
            return FakeStream({"text": ["Reliance's last dividend was Rs 6 a share."]})

    rec = Recorder()
    enable(app, rec)
    m = await signed_in(app, "block-member@example.com", plan="gold")
    r, ev = await ask(m, "When did Reliance Industries last pay a dividend, and how did its latest quarter go?")
    assert r.status_code == 200 and rec.calls, ev[-1:]
    first = json.dumps(rec.calls[0]["messages"][0], ensure_ascii=False)
    assert '<finlit_figures company=\\"Reliance Industries Ltd (RELIANCE)\\">' in first
    assert "Last dividend: Final dividend" in first and "Results, " in first
    assert "block-member" not in json.dumps(rec.calls[0], ensure_ascii=False, default=str)


from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


# ------------------------------------------------------------------------------------------------ B7's five, for FinLit's own fallback
def test_each_measure_carries_its_plain_meaning_and_its_definition():
    measures, _ = B.measures_of(BANK_REG, "", plain=lambda ind, mid: "How much the bank earns on its loans, after what it pays." if mid == "nim" else None)
    nim = next(m for m in measures if m["id"] == "nim")
    casa = next(m for m in measures if m["id"] == "casa")
    assert nim["meaning"].startswith("How much the bank earns") and nim["definition"].startswith("Net interest income as a share")
    assert casa["meaning"] == casa["definition"]                                   # no plain meaning: the registry definition
    assert "Meaning: How much the bank earns" in B.render(B.build("SAHYBANK", SUMMARY, None, BANK_REG, None, None,
                                                                   plain=lambda ind, mid: "How much the bank earns on its loans." if mid == "nim" else None))


def test_the_measure_the_question_seems_to_mean_comes_first_marked_and_limit_widens_the_list():
    measures, _ = B.measures_of(BANK_REG, "how is it doing", meant="casa")
    assert measures[0]["id"] == "casa" and measures[0]["meant"] is True and not measures[1].get("meant")
    assert "(the measure the question seems to mean)" in B.render(B.build("SAHYBANK", SUMMARY, None, BANK_REG, None, None, meant="casa"))
    assert len(B.measures_of(BANK_REG, "", limit=1)[0]) == 1 and len(B.measures_of(BANK_REG, "", limit=10)[0]) == 2   # two are filed


def test_results_carry_the_operating_margin_for_a_non_lender_and_never_for_a_bank():
    r = B.results_of(FIN)
    om = next(x for x in r["rows"] if x["key"] == "operating_margin")
    assert om == {"key": "operating_margin", "label": "Operating margin", "unit": "%", "latest": 31.0, "prior": 36.0, "changePts": -5.0}
    assert "changePct" not in om and r["lender"] is False
    assert not any(x["key"] == "operating_margin" for x in B.results_of(FIN, lender=True)["rows"])
    bank = B.build("SAHYBANK", SUMMARY, FIN, BANK_REG, None, None)
    assert bank["lender"] is True and not any(x["key"] == "operating_margin" for x in bank["results"]["rows"])
    shop = B.build("MADHUBAN", {"profile": {"name": "Madhuban Foods Ltd", "industry": "Packaged Foods"}}, FIN, None, None, None)
    assert shop["lender"] is False and "operating margin 31.0% against 36.0% (-5.0 percentage points)" in B.render(shop)


def test_an_insurer_gets_no_operating_margin_and_a_rating_or_data_company_keeps_its_own():
    # the coordinator (27 Dec 2026, #2726): matched on the lender and insurer industries themselves, never on a word such as "credit"
    def margin(industry, basic=""):
        b = B.build("X", {"profile": {"name": "X Ltd", "industry": industry, "basicIndustry": basic}}, FIN, None, None, None)
        return any(x["key"] == "operating_margin" for x in b["results"]["rows"]), b
    for ind, basic in (("Insurance", "Life Insurance"), ("Insurance", "General Insurance"), ("Insurance", "Reinsurance"), ("", "Life Insurance")):
        has, b = margin(ind, basic)
        assert not has and b["insurer"] is True and b["lender"] is False, (ind, basic)
    for ind, basic in (("Capital Markets", "Ratings"), ("Financial Technology (Fintech)", "Financial Technology (Fintech)"),
                       ("Capital Markets", "Credit Rating Agencies"), ("IT - Services", "Financial data and analytics")):
        has, b = margin(ind, basic)
        assert has and b["lender"] is False and b["insurer"] is False, (ind, basic)
    for ind, basic in (("Finance", "Non Banking Financial Company (NBFC)"), ("Finance", "Housing Finance Company"), ("Banks", "Public Sector Bank")):
        has, b = margin(ind, basic)
        assert not has and b["lender"] is True, (ind, basic)
    assert B.no_margin_kind(["Capital Markets", "Credit Rating Agencies"]) == "" and B.no_margin_kind(["finance"]) == "lender"


def test_no_operating_margin_when_revenue_is_zero_or_below():
    for rev in (0, -50):
        fin = {"quarterly": {"pl": {"periods": ["Sep 2025", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-09-30"],
                                    "rows": {"revenue": [1000, rev], "operating_profit": [360, -20], "net_profit": [300, -40]}}}}
        assert not any(x["key"] == "operating_margin" for x in B.results_of(fin)["rows"]), rev
    fin = {"quarterly": {"pl": {"periods": ["Sep 2025", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-09-30"],
                                "rows": {"revenue": [0, 1000], "operating_profit": [-5, 300], "net_profit": [-5, 250]}}}}
    om = next(x for x in B.results_of(fin)["rows"] if x["key"] == "operating_margin")
    assert om["latest"] == 30.0 and om["prior"] is None and om["changePts"] is None      # the earlier quarter had no revenue: no earlier margin


def test_results_say_their_periods_and_which_comparison_it_is():
    r = B.results_of(FIN)
    assert r["latestLabel"] == "Sep 2026 quarter" and r["priorLabel"] == "Sep 2025 quarter" and r["against"] == "year"
    fin = json.loads(json.dumps(FIN))
    pl = fin["quarterly"]["pl"]
    pl["periods"], pl["periodEnds"] = pl["periods"][1:], pl["periodEnds"][1:]
    pl["rows"] = {k: v[1:] for k, v in pl["rows"].items()}
    r = B.results_of(fin)
    assert r["priorLabel"] == "Jun 2026 quarter" and r["against"] == "quarter"


def test_no_brief_line_is_no_about_never_the_classification():
    block = B.build("SAHYBANK", SUMMARY, FIN, BANK_REG, None, None)
    assert block["about"] is None and "What it does" not in B.render(block)


# ------------------------------------------------------------------------------------------------ the coordinator's six points on #2723
def _fin(periods, ends, rows):
    return {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {"periods": periods, "periodEnds": ends, "rows": rows}}}


def test_a_loss_keeps_its_sign_and_gets_no_percent():
    fin = _fin(["Sep 2025", "Sep 2026"], ["2025-09-30", "2026-09-30"], {"revenue": [500, 480], "net_profit": [40, -30]})
    r = B.results_of(fin)
    assert next(x for x in r["rows"] if x["key"] == "net_profit")["changePct"] is None
    text = B.render(B.build("X", {"profile": {"name": "X Ltd"}}, fin, None, None, None))
    assert "net profit: a loss of 30 against a profit of 40" in text and "%)" not in text.split("revenue")[1].split(";")[1]
    back = _fin(["Sep 2025", "Sep 2026"], ["2025-09-30", "2026-09-30"], {"revenue": [500, 480], "net_profit": [-30, 40]})
    assert "net profit: a profit of 40 against a loss of 30" in B.render(B.build("X", {"profile": {"name": "X Ltd"}}, back, None, None, None))
    assert B._pct(-30, 40) is None and B._pct(40, -30) is None and B._pct(-30, -40) is None and B._pct(50, 40) == 25.0


def test_a_coming_dividend_is_the_next_one_and_the_last_past_one_stays():
    from datetime import date
    ev = {"actions": [{"date": "2027-02-05", "type": "interim_dividend", "title": "Interim dividend \u00b7 \u20b94 per share", "forFY": "FY27"},
                      {"date": "2026-06-05", "type": "final_dividend", "title": "Final dividend \u00b7 \u20b96 per share", "forFY": "FY26"}]}
    d = B.dividend_of(ev, today=date(2026, 12, 27))
    assert d["next"]["date"] == "2027-02-05" and d["date"] == "2026-06-05"
    text = B.render(B.build("X", {"profile": {"name": "X Ltd"}}, None, None, None, ev))
    assert "Next dividend: Interim dividend - \u20b94 per share (for FY27), ex-date" in text
    assert "Last dividend: Final dividend - \u20b96 per share (for FY26), ex-date" in text and "dated" not in text
    only_next = B.dividend_of({"actions": ev["actions"][:1]}, today=date(2026, 12, 27))
    assert only_next["next"] and "text" not in only_next


def test_the_quarter_before_is_said_only_when_it_is():
    fin = _fin(["Dec 2025", "Sep 2026"], ["2025-12-31", "2026-09-30"], {"revenue": [500, 480]})
    r = B.results_of(fin)
    assert r["priorKind"] == "earlier" and "(an earlier quarter)" in B.render(B.build("X", {"profile": {"name": "X Ltd"}}, fin, None, None, None))
    fin = _fin(["Jun 2026", "Sep 2026"], ["2026-06-30", "2026-09-30"], {"revenue": [500, 480]})
    assert B.results_of(fin)["priorKind"] == "quarter"
    reg = json.loads(json.dumps(BANK_REG))
    reg["company"]["kpis"]["nim"] = [reg["company"]["kpis"]["nim"][0],
                                     {"quarter": "Q3 FY26", "periodEnd": "2025-12-31", "value": 3.3, "valueText": "3.30%", "status": "filed",
                                      "document": {"kind": "Investor presentation", "filed": "2026-01-20", "page": 8}}]
    assert B._year_before(B._filed(reg["company"]["kpis"]["nim"]), reg["company"]["kpis"]["nim"][0])[1] == "earlier"
    assert "(Q3 FY26, an earlier quarter)" in B.render(B.build("SAHYBANK", SUMMARY, None, reg, None, None, "NIM"))


def test_lower_case_acronyms_find_their_meaning_but_everyday_words_stay_capitals_only():
    assert B.terms_of("what is ebitda")[0]["term"] == "EBITDA"
    assert B.terms_of("roe kya hai")[0]["term"].startswith("Return on equity")
    assert B.terms_of("pe ratio")[0]["term"].startswith("Price-to-earnings ratio")
    for t in ("car loan", "pat on the back", "small cap", "mat finish", "which is better"):
        assert not [x for x in B.terms_of(t) if x["term"].split()[0].isupper()], t
    # the acronyms kept capitals-only, because in lower case they are everyday words
    assert {"car", "pat", "cap", "mat", "net", "tax", "gap", "low", "sip", "ipo", "nav", "hai", "kya"} <= B.CAPS_ONLY
    assert B.terms_of("What is CAR for a bank?")[0]["term"].startswith("Capital adequacy")


def test_only_company_names_in_a_comparison_are_said_to_be_missing():
    for q, held in (("Does Reliance have growth and Growth plans?", ["Reliance Industries Ltd"]),
                    ("Reliance or Fixed Deposit for safety?", ["Reliance Industries Ltd"]),
                    ("How do Global Steel Prices affect Tata Steel?", ["Tata Steel Ltd"]),
                    ("What did the Union Budget and Reliance results show?", ["Reliance Industries Ltd"]),
                    ("Is Reliance better now that Mukesh Ambani raised his stake?", ["Reliance Industries Ltd"])):
        assert B.unheld_names(q, held) == [], q
    assert B.unheld_names("Compare Maruti with Ather Energy", ["Maruti Suzuki India Ltd"]) == ["Ather Energy"]
    assert B.unheld_names("Infosys vs Accenture", ["Infosys Ltd"]) == ["Accenture"]
    assert B.unheld_names("Infosys and Accenture results", ["Infosys Ltd"]) == []        # "and" with no comparison


def test_kitna_and_price_to_are_not_price_asks():
    assert not E.price_ask("TCS ka profit kitna hai") and not E.price_ask("What is the price to earnings of TCS?")
    assert not E.price_ask("TCS price-to-book?")
    assert E.price_ask("TCS kitna hai") and E.price_ask("TCS share price?") and E.price_ask("What price is TCS trading at?")


# ------------------------------------------------------------------------------------------------ a block not read in time
# The coordinator (27 Dec 2026): a block that runs out of the pre-read's time is never left out in silence: the writer is told by name that
# FinLit's figures for the company were not read in time and must be read with the tools, with no figure from memory; and it is counted.
def test_the_late_line_names_the_company_and_sends_the_writer_to_the_tools():
    t = B.late("reliance")
    assert t.startswith('<finlit_figures company="RELIANCE">') and t.endswith("</finlit_figures>")
    assert "were not read in time" in t and "Read them with the tools" in t and "no figure for RELIANCE from memory" in t
    assert "has no listed company" not in t      # never "FinLit holds nothing"


@pytest.mark.integration
async def test_a_block_read_that_runs_out_of_time_is_said_to_the_writer_and_counted(app, ingested, monkeypatch):  # noqa: F811
    from datetime import datetime

    from finlit.ask import api, service
    from test_ask import FakeClient, FakeStream, ask, enable
    from finlit.ask import companies
    companies._cache.update(at=None, names=[], symbols=set(), codes={})   # not another test's company list

    class Recorder(FakeClient):
        def __init__(self):
            super().__init__([])

        def stream(self, **params):
            self.calls.append({**params, "messages": list(params["messages"])})
            return FakeStream({"text": ["Reliance's last dividend was Rs 6 a share."]})

    async def slow_read(gw, sym, question="", terms=True, until=None):
        await asyncio.sleep(30)                  # far past the pre-read's time
        return None

    monkeypatch.setattr(api, "PREREAD_SECONDS", 1.5)
    monkeypatch.setattr(B, "read", slow_read)
    rec = Recorder()
    enable(app, rec)
    day = datetime.now(service.IST).date().isoformat()
    before = int((await app.state.store.redis.hget(f"ask:served:{day}", "block_late")) or 0)
    m = await signed_in(app, "late-block-member@example.com", plan="gold")
    t0 = time.monotonic()
    r, ev = await ask(m, "When did Reliance Industries last pay a dividend, and how did its latest quarter go?")
    assert r.status_code == 200 and rec.calls, ev[-1:]
    assert time.monotonic() - t0 < 25            # the answer never waits for the slow read
    first = json.dumps(rec.calls[0]["messages"][0], ensure_ascii=False)
    assert "FinLit's own figures for RELIANCE were not read in time" in first and "no figure for RELIANCE from memory" in first
    assert "Last dividend: Final dividend" not in first
    assert int(await app.state.store.redis.hget(f"ask:served:{day}", "block_late")) == before + 1
