"""The one-company default (B7; the coordinator's ruling, 25 Dec 2026): a question about exactly one named company that no more specific answer
fits gets the company explainer where the ladder would give the bare price card, which the owner's run saw 34 times of 35. No phrase list opens
it; the must-not rules keep the price card (or the ladder's other answer) for the price, one figure, advice, a comparison, two companies, the
member's own holding, a definition or a general topic. The question's shape decides the lead only. Off, the ladder is byte-identical.
Every figure below is synthetic (the coordinator's fixture guard)."""
import json

import pytest

from finlit.ask import api, companies, explainswitch, ladder
from finlit.ask import companyexplain as X
from test_ask_771 import CARD

MUST_OPEN = [
    "Tell me about Titan Company.",
    "How is Titan Company doing?",
    "Titan Company",
    "Why did Titan Company's profit fall?",
    "Titan Company ke latest numbers samjhao",
    "Walk me through Titan Company's last quarter.",
    "I'm new to investing. Break down Titan Company's recent performance for me.",
    "What's going on at Titan Company?",
    "Any update on Titan Company?",
    "Titan Company kaisa chal raha hai?",
    "Explain Titan Company's business.",
    "How has Titan Company grown?",
    "Summarise Titan Company for me.",
    "What does Titan Company's latest quarter tell us?",
    "Titan Company results",
    "Why is Titan Company's revenue up?",
    "Titan Company ka business kya hai?",
    "Give me the story of Titan Company.",
    "How did Titan Company perform this year?",
    "Titan Company swung back to profit, I read. Why does it matter?",
    "Why did Titan Company's operating margin fall?",
]
MUST_NOT = [
    "What is Titan Company's share price?",
    "Titan Company price today",
    "Why did Titan Company shares fall today?",
    "What is Titan Company's P/E?",
    "Titan Company market cap?",
    "What dividend does Titan Company pay?",
    "Should I buy Titan Company?",
    "Is Titan Company a good buy now?",
    "Titan Company vs Kalyan Jewellers",
    "Compare Titan Company with Trent.",
    "I hold 100 shares of Titan Company, what now?",
    "How are my Titan Company shares doing?",
    "What is EPS, for example for Titan Company?",
    "What does P/E mean? Take Titan Company as an example.",
    "What is Titan Company's 52-week high?",
    "What is Titan Company's target price?",
    "What is Titan Company's debt?",
    "Titan Company's promoter holding?",
    "What is ROE?",
    "Titan Company stock kitne ka hai?",
    "Should I sell my Titan Company stake?",
    "Titan Company's operating margin?",
    "Mere paas Titan Company ke shares hain, kya karun?",
]


def test_there_are_as_many_must_not_cases_as_must_open_and_at_least_twenty():
    assert len(MUST_NOT) >= 20 and len(MUST_OPEN) >= 20 and len(MUST_NOT) >= len(MUST_OPEN)


@pytest.mark.parametrize("question", MUST_OPEN)
def test_a_one_company_question_with_no_narrower_answer_opens_the_explainer(question):
    assert X.default_opens(question)


@pytest.mark.parametrize("question", MUST_NOT)
def test_the_price_a_figure_advice_a_comparison_a_holding_or_a_definition_keep_their_answer(question):
    assert not X.default_opens(question)


@pytest.mark.parametrize("question,lead", [
    ("Why did Titan Company's profit fall?", "why"), ("Freshfield Power ke latest numbers samjhao, profit kyun gira?", "why"),
    ("Walk me through Titan Company's last quarter.", "quarter"), ("How is Titan Company doing?", "quarter"),
    ("Break down Titan Company's recent performance for me.", "quarter"), ("Tell me about Titan Company.", "business"),
    ("Titan Company", "business"), ("Explain Titan Company's business.", "business")])
def test_the_question_shape_decides_the_lead_only(question, lead):
    assert X.lead_of(question) == lead


def _q(rev, op, np_):
    return {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {
        "periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
        "periodEnds": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
        "rows": {"revenue": rev, "operating_profit": op, "net_profit": np_, "eps": [5.0, 5.0, 5.0, 5.0, 4.0]}}}}


FELL = _q([2400, 2300, 2500, 2700, 2500], [700, 640, 720, 800, 610], [260, 230, 280, 320, 210])      # revenue up, profits down
ROSE_YOY_FELL_QOQ = _q([2400, 2300, 2500, 2700, 2600], [700, 640, 720, 800, 750], [200, 230, 280, 320, 250])


def test_a_why_answer_states_the_held_change_and_says_plainly_no_reason_is_held():
    head, shows = X.why_lines("Freshfield Power Ltd", X.quarter_rows(FELL, False), "Why did Freshfield Power's profit fall?")
    assert head.startswith("In the Sep 2026 quarter, Freshfield Power Ltd's net profit fell 19.2% on the Sep 2025 quarter, to ₹210 Cr.")
    assert "The figures read here don't give a reason; the results press release and the call for the Sep 2026 quarter may." in head
    assert head.endswith("quarter ended 30 Sep 2026]") and "FinLit holds no reason" not in head
    assert shows[0].startswith("What the figures show: Revenue rose 4.2% on a year earlier while net profit fell 19.2% on a year earlier: the difference lies below the revenue line")
    assert all(x.endswith("quarter ended 30 Sep 2026]") for x in shows)
    assert not any(w in " ".join([head, *shows]).lower() for w in ("because", "due to", "driven by"))       # no cause is supplied


def test_a_premise_the_figures_do_not_bear_out_is_corrected_from_them():
    head, _ = X.why_lines("Freshfield Power Ltd", X.quarter_rows(ROSE_YOY_FELL_QOQ, False), "Why did Freshfield Power's profit fall?")
    assert head.startswith("In the Sep 2026 quarter, Freshfield Power Ltd's net profit fell 21.9% on the quarter before (Jun 2026), to ₹250 Cr, "
                           "though it rose 25.0% on a year earlier.")
    head, _ = X.why_lines("Freshfield Power Ltd", X.quarter_rows(ROSE_YOY_FELL_QOQ, False), "Why did Freshfield Power's revenue fall?")
    assert head.startswith("In the Sep 2026 quarter, Freshfield Power Ltd's revenue fell 3.7% on the quarter before (Jun 2026)")
    assert X.why_lines("X", [], "Why did profit fall?") is None


class GW:
    def __init__(self, routes):
        self.routes, self.asked = routes, []

    async def json(self, path, subject=""):
        self.asked.append(path)
        return self.routes.get(path, {})


SUMMARY = {"profile": {"name": "Freshfield Power Ltd"}, "quote": {"asOf": "2026-12-24T15:30:00"},
           "keyMetrics": [{"label": "Profit CAGR", "value": 4.0, "unit": "%", "period": "5Y"}]}
ROUTES = {"/api/stocks/FRPOWER": SUMMARY, "/api/stocks/FRPOWER/financials": FELL}


@pytest.fixture
def three(monkeypatch):
    names, symbols = companies.index_from([["FRPOWER", "Freshfield Power Ltd"], ["FRLOGI", "Freshfield Logistics Ltd"],
                                           ["TCS", "Tata Consultancy Services Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)          # the per-question switch alone decides here (the env override would pin it on)
    explainswitch._request.set(True)
    yield
    explainswitch._request.set(None)


async def test_the_default_leads_as_asked_and_reports_its_reads(three):
    gw = GW(ROUTES)
    card = await X.default_card(gw, "Freshfield Power ke latest numbers samjhao, profit kyun gira?", "FRPOWER")
    assert card["text"].startswith("In the Sep 2026 quarter, Freshfield Power Ltd's net profit fell 19.2%")
    assert "- What the figures show: Revenue rose 4.2% on a year earlier while net profit fell 19.2%" in card["text"]
    assert "| Net profit | ₹210 Cr | ₹260 Cr | -19.2% |" in card["text"] and card["level"] == "standard"
    assert [n for n, _ in card["calls"]] == ["get_company_card", "get_financials", "get_company_brief"]
    business = await X.default_card(GW(ROUTES), "Tell me about Freshfield Power.", "FRPOWER")
    assert business is not None and "What the figures show" not in business["text"]


async def test_the_default_never_guesses_and_reads_nothing_when_it_does_not_open(three):
    gw = GW(ROUTES)
    assert await X.default_card(gw, "Tell me about Freshfield Power and Freshfield Logistics.", "FRPOWER") is None    # two companies
    assert await X.default_card(gw, "Tell me about Freshfield Logistics.", "FRPOWER") is None                         # not this company
    assert await X.default_card(gw, "What is Freshfield Power's share price?", "FRPOWER") is None                     # the price
    assert gw.asked == []
    explainswitch._request.set(False)
    assert await X.default_card(gw, "Tell me about Freshfield Power.", "FRPOWER") is None and gw.asked == []          # off: no read at all


def test_the_bare_price_card_is_judged_on_what_is_shown_with_one_company_named():
    lines = ladder.card_lines(CARD["data"], CARD["asOf"])
    read = ("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))
    assert ladder._bare_card(lines, [read, ("search_documents", {"query": "q"}, "{}")], ["TCS"]) == "TCS"     # a dropped search stays in used
    assert ladder._bare_card(lines + ["- A Learn line that survived (FinLit Learn: X)"], [read], ["TCS"]) is None
    assert ladder._bare_card(lines, [read], ["TCS", "INFY"]) is None                                         # two companies named
    assert ladder._bare_card(lines, [], ["TCS"]) is None and ladder._bare_card([], [read], ["TCS"]) is None


TCS_READ = ("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))


async def test_the_ladder_gives_the_explainer_for_the_bare_price_card_when_on(three, monkeypatch):
    async def explained(gw, question, sym):
        assert sym == "TCS"
        return {"text": "In the Sep 2026 quarter, TCS ...", "calls": [("get_company_card", {"symbol": "TCS"}), ("get_financials", {"symbol": "TCS"})],
                "pages": [{"to": "/stocks/TCS", "label": "TCS company report"}], "level": "standard", "parts": {"meaning": ["m"]}, "followups": ["f?"]}
    monkeypatch.setattr(X, "default_card", explained)
    got = await ladder.no_model(None, "How is TCS doing?", named=["TCS"], reads=[TCS_READ], read_more=False)
    assert got == {"rung": "data", "text": "In the Sep 2026 quarter, TCS ...", "calls": [("get_company_card", {"symbol": "TCS"}), ("get_financials", {"symbol": "TCS"})],
                   "tools": ["get_company_card", "get_financials"], "pages": [{"to": "/stocks/TCS", "label": "TCS company report"}], "level": "standard",
                   "parts": {"meaning": ["m"]}, "followups": ["f?"]}
    assert api.shaped_done(got) == {"followups": ["f?"], "parts": {"meaning": ["m"]}, "level": "standard"}
    assert api.shaped_check(got) == {"followups": ["f?"], "level": "standard"}


async def test_off_or_not_opened_or_faulty_the_ladder_answer_is_byte_identical(three, monkeypatch):
    explainswitch._request.set(False)
    before = await ladder.no_model(None, "How is TCS doing?", named=["TCS"], reads=[TCS_READ], read_more=False)
    monkeypatch.setattr(ladder, "_bare_card", lambda lines, reads, who: None)          # the ladder as it was before the hook
    assert await ladder.no_model(None, "How is TCS doing?", named=["TCS"], reads=[TCS_READ], read_more=False) == before
    assert "level" not in before and before["text"].startswith(ladder.DATA_INTRO)
    monkeypatch.undo()
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    explainswitch._request.set(True)
    q = "What is TCS's share price?"            # on, but the price asked: the hook changes nothing (the composer's own shaping, #2578, stays)
    with_hook = await ladder.no_model(None, q, named=["TCS"], reads=[TCS_READ], read_more=False)
    monkeypatch.setattr(ladder, "_bare_card", lambda lines, reads, who: None)
    assert await ladder.no_model(None, q, named=["TCS"], reads=[TCS_READ], read_more=False) == with_hook
    monkeypatch.undo()
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)

    async def broken(gw, question, sym):
        raise RuntimeError("explainer fault")
    monkeypatch.setattr(X, "default_card", broken)                                 # a fault: the card follows, never an empty answer
    assert (await ladder.no_model(None, "How is TCS doing?", named=["TCS"], reads=[TCS_READ], read_more=False))["rung"] == "data"


def test_whether_the_question_itself_asks_about_a_company_is_one_function_for_the_carry_over():
    names, symbols = companies.index_from([["FRPOWER", "Freshfield Power Ltd"], ["FRLOGI", "Freshfield Logistics Ltd"]])
    assert X.asks_about_company("How is Freshfield Power doing?", names, symbols) == "FRPOWER"
    assert X.asks_about_company("And its margin?", names, symbols) is None                                   # a borrowed subject: not its own
    assert X.asks_about_company("Compare Freshfield Power with Freshfield Logistics.", names, symbols) is None
    assert X.asks_about_company("What is Freshfield Power's share price?", names, symbols) is None           # a must-not rule holds
    # the carry-over's completed follow-up (#2640: "<question> (about <company>)"): the borrowed subject is not the question's own
    assert X.asks_about_company("Why is its margin so low? (about Freshfield Power Ltd)", names, symbols) is None
    assert X.own_part("Why is its margin so low? (about Freshfield Power Ltd)") == "Why is its margin so low?"
    assert X.asks_about_company("Tell me about Freshfield Power (the generator).", names, symbols) == "FRPOWER"   # its own brackets stay


# ------------------------------------------------------------------ the sealed set's findings (the coordinator, 26 Dec 2026): (a), (b), (c), (e)
@pytest.mark.parametrize("question", [
    "What does operating leverage mean? I saw it in Freshfield Power's report",
    "What does zibble ratio mean? Freshfield Power's annual report uses it",          # a term in no glossary: still a concept question
    "What is meant by working capital? I read it in Freshfield Power's results",
    "Define free cash flow, as Freshfield Power's results use it.",
    "What is EBITDA? Freshfield Power mentions it a lot."])
def test_a_concept_question_that_cites_a_company_never_opens_for_any_term(question):
    names, symbols = companies.index_from([["FRPOWER", "Freshfield Power Ltd"]])
    assert X.asks_about_company(question, names, symbols) is None


@pytest.mark.parametrize("question", ["What is Freshfield Power?", "What is going on at Freshfield Power?",
                                      "What does Freshfield Power's latest quarter mean for the business?"])
def test_a_definition_shape_about_the_company_itself_still_opens(question):
    names, symbols = companies.index_from([["FRPOWER", "Freshfield Power Ltd"]])
    assert X.asks_about_company(question, names, symbols) == "FRPOWER"


def _cell(q, v, filed, page):
    return {"quarter": q, "value": v, "valueText": f"{v:.2f}%", "status": "filed",
            "document": {"kind": "Investor presentation", "filed": filed, "page": page}}


BANK_BLOCK = {"symbol": "SBANK", "industry": "Banks", "kpis": [{"id": "gnpa", "name": "Gross NPA", "definition": "Bad loans as a share of all loans, before provisions."},
                                                               {"id": "nnpa", "name": "Net NPA", "definition": "Bad loans after provisions, as a share of loans."},
                                                               {"id": "casa", "name": "CASA ratio", "definition": "Low-cost deposits as a share of all deposits."}],
              "company": {"name": "Sahyog Bank Ltd", "symbol": "SBANK", "kpis": {
                  "gnpa": [_cell("Q2 FY27", 2.1, "2026-10-18", 12), _cell("Q1 FY27", 2.3, "2026-07-19", 11), _cell("Q4 FY26", 2.5, "2026-04-20", 12)],
                  "nnpa": [_cell("Q2 FY27", 0.6, "2026-10-18", 12)],
                  "casa": [{"quarter": "Q2 FY27", "status": "blank", "reason": "not_printed", "why": "The bank did not print its CASA ratio this quarter."}]}}}


def test_a_measure_asked_is_answered_from_the_registry_with_its_direction_quarters_and_filing():
    items = X.measure_items("Sahyog Bank Ltd", BANK_BLOCK, "Sahyog Bank bad loans going up or down, and does it matter?", False)
    lead = items[0]["text"]
    assert lead.startswith("Sahyog Bank Ltd's Gross NPA fell from 2.30% in Q1 FY27 to 2.10% in Q2 FY27, down in each of the last 2 quarters "
                           "[Investor presentation, filed 18 Oct 2026, p.12].")
    assert "Sahyog Bank Ltd's Net NPA was 0.60% in Q2 FY27; FinLit's KPI registry holds no earlier filed quarter to compare" in lead
    assert "Gross NPA, Q4 FY26: 2.50% [Investor presentation, filed 20 Apr 2026, p.12]" in [x["text"] for x in items if x["part"] == "points"]
    assert [x["text"] for x in items if x["part"] == "define"][0].startswith("Gross NPA: Bad loans as a share of all loans, before provisions.")


def test_a_blank_measure_says_so_in_the_first_line_and_names_where_it_is():
    items = X.measure_items("Sahyog Bank Ltd", BANK_BLOCK, "What is Sahyog Bank's CASA ratio doing?", False)
    assert items[0]["text"].startswith("FinLit's KPI registry holds no filed CASA ratio for Sahyog Bank Ltd (CASA ratio, Q2 FY27: no filed value. "
                                       "The bank did not print its CASA ratio this quarter).")
    empty = dict(BANK_BLOCK, company={"name": "Sahyog Bank Ltd", "symbol": "SBANK", "kpis": {}})
    # no cell at all: where it is printed only in the registry's own words (filedIn, whenNotFiled), else nothing claimed (set 4 audit)
    assert X.measure_items("Sahyog Bank Ltd", empty, "Sahyog Bank bad loans?", True)[0]["text"] == (
        "FinLit's KPI registry holds no filed Gross NPA for Sahyog Bank Ltd yet. [FinLit KPI registry] FinLit's KPI registry holds no filed Net NPA "
        "for Sahyog Bank Ltd yet. [FinLit KPI registry] The figures read here don't give a reason; the results press release and the call may.")
    worded = dict(empty, kpis=[dict(k, filedIn=["Investor presentation"]) if k["id"] == "casa" else k for k in BANK_BLOCK["kpis"]])
    assert X.measure_items("Sahyog Bank Ltd", worded, "Sahyog Bank CASA ratio?", False)[0]["text"] == (
        "FinLit's KPI registry holds no filed CASA ratio for Sahyog Bank Ltd yet; it is printed in the investor presentation. [FinLit KPI registry]")
    assert X.measure_items("Sahyog Bank Ltd", BANK_BLOCK, "How is Sahyog Bank doing?", False) == []      # no registry measure asked
    assert X.measure_items("Sahyog Bank Ltd", {}, "Sahyog Bank bad loans going up?", False)[0]["text"].startswith(
        "FinLit's KPI registry holds no bad-loan figures (gross and net NPA) for Sahyog Bank Ltd; the company prints them")    # no row at all
    assert X.measure_items("Sahyog Bank Ltd", {}, "Sahyog Bank CASA?", False) == []
    assert X.measure_items("Freshfield Power Ltd", {}, "Freshfield Power bad loans?", False, lender=False) == []    # lenders only


async def test_the_default_reads_the_registry_served_row_for_a_measure_and_leads_with_it(three, monkeypatch):
    names, symbols = companies.index_from([["SBANK", "Sahyog Bank Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    gw = GW({"/api/stocks/SBANK": {"profile": {"name": "Sahyog Bank Ltd"}}, "/api/stocks/SBANK/financials": FELL,
             "/api/kpi-registry/company/SBANK": BANK_BLOCK})
    card = await X.default_card(gw, "Sahyog Bank bad loans going up or down, and does it matter?", "SBANK")
    assert card["text"].startswith("Sahyog Bank Ltd's Gross NPA fell from 2.30% in Q1 FY27 to 2.10% in Q2 FY27")
    assert "- Gross NPA, Q1 FY27: 2.30% [Investor presentation, filed 19 Jul 2026, p.11]" in card["text"]
    assert "1. What it means\n- Gross NPA: Bad loans as a share of all loans, before provisions." in card["text"]
    assert "/api/kpi-registry/company/SBANK" in gw.asked and ("get_kpis", {"symbol": "SBANK"}) in card["calls"]


async def test_before_the_annual_report_gives_the_reading_points_of_the_companys_own_learn_docs(three, monkeypatch):
    piece = {"text": "Read the loan book's growth, its gross and net stage 3 assets, and the cost of borrowing first.", "doc": "NBFCs",
             "heading": "Reading an NBFC's report", "cite": "FinLit Learn: NBFCs › Reading an NBFC's report · 20 Dec 2026"}
    nbfc = {"sector": "Financial Services", "industry": "Finance", "basic_industry": "Non Banking Financial Company (NBFC)"}
    docs = X.learn_docs_for(nbfc)
    assert docs and docs[0].endswith("/non-banking-financial-company") and docs[1].endswith("/finance")    # the sub-industry's first
    routes = dict(ROUTES)
    routes["/api/taxonomy/company/FRPOWER"] = nbfc

    class LearnGW(GW):
        async def json(self, path, subject=""):
            self.asked.append(path)
            if path == "/api/learn/pieces":
                return {"pieces": [piece]} if subject.get("id") == docs[0] else {}
            return self.routes.get(path, {})
    q = "What should I understand about Freshfield Power before reading its annual report?"
    card = await X.default_card(LearnGW(routes), q, "FRPOWER")
    assert card["text"].startswith("Before Freshfield Power Ltd's annual report: what FinLit Learn's Non Banking Financial Company (NBFC) guide says")
    assert "- Read the loan book's growth, its gross and net stage 3 assets, and the cost of borrowing first. (FinLit Learn: NBFCs" in card["text"]

    class Slow(LearnGW):
        async def json(self, path, subject=""):
            return {} if path == "/api/learn/pieces" else await super().json(path, subject)
    held = await X.default_card(Slow(routes), q, "FRPOWER")                       # a guide is held but sent nothing back: never "no guide"
    assert "holds no reading guide" not in held["text"] and docs[0] in held["text"].split("\n")[0]
    routes["/api/taxonomy/company/FRPOWER"] = {"sector": "Nowhere", "industry": "Nothing", "basic_industry": "None at all"}
    none = await X.default_card(LearnGW(routes), q, "FRPOWER")
    assert none["text"].startswith("FinLit Learn holds no reading guide for None at all yet.")


def test_every_published_learn_doc_is_found_from_a_company_of_its_classification():
    # the coordinator's point 1: "no guide" is said for no classification that has one. Every sub-industry of the tree, as a company's
    # classification row: its published sub-industry doc and its published industry doc are found, sub-industry first
    from finlit.learn import tree
    by = tree.by_id()
    subs = [d for d in tree.doc_list() if d.get("level") == "sub"]
    assert len(subs) > 50
    for d in subs:
        row = {"sector": d["sector"], "industry": d["industry"], "basic_industry": d["sub"]}
        got = X.learn_docs_for(row)
        chain = [x for x in tree.chain(d["doc_id"]) if x.get("level") in ("sub", "industry") and x.get("phase") == 1 and x.get("slug")]
        assert got == [x["slug"] for x in sorted(chain, key=lambda x: x["level"] != "sub")], (d["doc_id"], got)
    live = [d for d in tree.doc_list() if d.get("level") in ("sub", "industry") and d.get("phase") == 1 and d.get("slug")]
    found = {slug for d in subs for slug in X.learn_docs_for({"sector": d["sector"], "industry": d["industry"], "basic_industry": d["sub"]})}
    assert {d["slug"] for d in live} <= found
    for words in (("Financial Services", "Finance", "Non Banking Financial Company (NBFC)"), ("Information Technology", "IT - Software",
                  "Computers - Software & Consulting"), ("Consumer Services", "Leisure Services", "Hotels & Resorts"),
                  ("Consumer Services", "Retailing", "E-Retail/ E-Commerce")):
        assert X.learn_docs_for(dict(zip(("sector", "industry", "basic_industry"), words))), words


LOSS = _q([400, 380, 350, 330, 320], [10, -5, -20, -25, -30], [-15, -30, -45, -50, -60])


def test_a_loss_on_both_sides_is_worded_as_the_loss_widening_with_the_no_reason_line():
    rows = X.quarter_rows(LOSS, False)
    np_ = next(r for r in rows if r["key"] == "net_profit")
    assert X.loss_change(np_) == "net loss widened from ₹15 Cr in the Sep 2025 quarter to ₹60 Cr"
    assert X.verdict("Orion Chemicals Ltd", rows).startswith("In the Sep 2026 quarter, Orion Chemicals Ltd's net loss widened from ₹15 Cr in the "
                                                             "Sep 2025 quarter to ₹60 Cr, on revenue down 20.0%.")
    head, shows = X.why_lines("Orion Chemicals Ltd", rows, "why is everyone worried about Orion Chemicals")
    assert head.startswith("In the Sep 2026 quarter, Orion Chemicals Ltd's net loss widened from ₹15 Cr in the Sep 2025 quarter to ₹60 Cr. "
                           "The figures read here don't give a reason; the results press release and the call for the Sep 2026 quarter may.")
    assert shows[1] == ("What the figures show: Operating profit swung to a loss of ₹30 Cr, from a profit of ₹10 Cr in the Sep 2025 quarter. "
                        "[FinLit company report, quarterly results · consolidated, quarter ended 30 Sep 2026]")
    assert "%" not in X.loss_change(np_) and X._shown("eps", -6.0) == "−₹6.00" and "| EPS | −₹4.00 |" not in X.table(rows)
    narrowed = dict(np_, now=-10.0)
    assert X.loss_change(narrowed) == "net loss narrowed from ₹15 Cr in the Sep 2025 quarter to ₹10 Cr"


def test_the_eps_sign_goes_before_the_rupee_in_the_table():
    neg = _q([400, 380, 350, 330, 320], [10, -5, -20, -25, -30], [-15, -30, -45, -50, -60])
    neg["quarterly"]["pl"]["rows"]["eps"] = [-1.5, -3.0, -4.5, -5.0, -6.0]
    t = "\n".join(X.table(X.quarter_rows(neg, False)))
    assert "| EPS | −₹6.00 | −₹1.50 | — |" in t and "₹−" not in t


@pytest.mark.parametrize("question,short", [("Summarise Freshfield Power for a beginner in a few lines", True),
                                            ("Tell me about Freshfield Power briefly.", True), ("Freshfield Power in short?", True),
                                            ("Tell me about Freshfield Power.", False), ("Summarise Freshfield Power's last quarter.", False)])
def test_a_few_lines_asks_the_short_level(question, short):
    assert X.asks_short(question) is short


async def test_a_few_lines_gives_a_short_answer_with_the_sector_line_when_no_brief_is_published(three):
    routes = dict(ROUTES)
    routes["/api/stocks/FRPOWER"] = dict(SUMMARY, profile={"name": "Freshfield Power Ltd", "subIndustry": "Power Generation", "sector": "Utilities"})
    card = await X.default_card(GW(routes), "Summarise Freshfield Power for a beginner in a few lines", "FRPOWER")
    assert card["level"] == "brief" and "|" not in card["text"] and "1. What it means" not in card["text"]
    assert "Freshfield Power Ltd is in Power Generation (Utilities). [FinLit's FRPOWER company page, 24 Dec 2026]" in card["text"]
    assert len(card["text"].split("\n")) <= 4
    assert X.sector_line("X Ltd", "X", {}, None) is None


def test_a_measure_in_a_filing_not_yet_read_names_that_filing_as_the_live_registry_serves_it():
    # the live shape (HDFC Bank's served row, 26 Dec 2026, synthetic name): every quarter "not_filed", the figure in the results filing
    cell = {"quarter": "Q2 FY27", "kpi": "gnpa", "label": "Gross NPA", "value": None, "status": "not_filed", "reason": "not_printed",
            "why": "Not read from the results filing of 17 Oct 2026; the figure is in the filing.",
            "document": {"kind": "Results filing", "filed": "2026-10-17"}}
    block = dict(BANK_BLOCK, company={"name": "Sahyog Bank Ltd", "symbol": "SBANK", "kpis": {"gnpa": [cell], "nnpa": []}})
    lead = X.measure_items("Sahyog Bank Ltd", block, "Is Sahyog Bank's gross NPA going up?", False)[0]["text"]
    assert lead == ("FinLit's KPI registry holds no filed Gross NPA for Sahyog Bank Ltd: the results filing for Q2 FY27 prints it, and FinLit has "
                    "not read the line from it yet [Results filing, filed 17 Oct 2026].")


# ------------------------------------------------------------------ a measure or part of the business named leads (the coordinator, 26 Dec 2026)
# Not tuned to the owner's four (valuation against peers, asset quality, the US business, the order book): ten other measures.
FULL = dict(FELL, yearly={
    "pl": {"periods": ["FY24", "FY25", "FY26"], "rows": {"revenue": [8000, 9000, 9600], "operating_profit": [2400, 2520, 2496]}},
    "bs": {"periods": ["FY24", "FY25", "FY26"], "rows": {"borrowings": [3000, 3600, 4200], "cash": [500, 450, 400],
                                                        "inventories": [900, 1000, 1150], "receivables": [700, 820, 990]}},
    "cf": {"periods": ["FY24", "FY25", "FY26"], "rows": {"operating": [1800, 1900, 1700], "free_cash_flow": [600, 500, 200],
                                                        "capex": [1200, 1400, 1500]}}})
RATIOS = {"latest": {"pe": {"value": 18.0, "period": "TTM"}, "debt_to_equity": {"value": 0.8, "period": "FY26"}},
          "valuationHistory": {"periods": ["FY24", "FY25", "FY26"], "rows": {"pe": [14.0, 16.0, 15.0]}}}
MROUTES = {"/api/stocks/FRPOWER": SUMMARY, "/api/stocks/FRPOWER/financials": FULL, "/api/stocks/FRPOWER/ratios": RATIOS}


@pytest.mark.parametrize("question,starts", [
    ("How have Freshfield Power's margins moved?", "Freshfield Power Ltd's operating margin was 24.4% in the Sep 2026 quarter (operating profit ₹610 Cr on revenue ₹2,500 Cr), against 29.2% in the Sep 2025 quarter"),
    ("Is Freshfield Power's debt going up?", "Freshfield Power Ltd's debt, from FinLit's company report: Borrowings: ₹4,200 Cr (FY26 balance sheet); ₹3,600 Cr a year earlier (FY25)"),
    ("How is Freshfield Power's cash flow?", "Freshfield Power Ltd's cash from operations: ₹1,700 Cr in FY26, against ₹1,900 Cr in FY25 [FinLit company report, cash flow statement · consolidated]."),
    ("What is Freshfield Power spending on capex?", "Freshfield Power Ltd's capital expenditure: ₹1,500 Cr in FY26, against ₹1,400 Cr in FY25"),
    ("How has Freshfield Power's working capital changed?", "Freshfield Power Ltd's inventories: ₹1,150 Cr in FY26, against ₹1,000 Cr in FY25 [FinLit company report, balance sheet · consolidated]."),
    ("Tell me about Freshfield Power's segments.", "FinLit's company report holds no segment figures for Freshfield Power Ltd; its annual report's segment note and its investor presentation print them."),
    ("How are Freshfield Power's exports doing?", "FinLit's company report holds no segment figures for Freshfield Power Ltd; its annual report's segment note"),
    ("Why did Freshfield Power's profitability fall?", "Freshfield Power Ltd's operating margin was 24.4% in the Sep 2026 quarter"),
    ("How is Freshfield Power valued against its history?", "Freshfield Power Ltd's valuation, from FinLit's company report: P/E now: 18.00× (TTM)"),
    ("Has Freshfield Power's free cash flow improved?", "Freshfield Power Ltd's cash from operations: ₹1,700 Cr in FY26"),
])
async def test_a_measure_named_leads_with_that_measure_from_held_data_or_says_first_where_it_is(three, question, starts):
    card = await X.default_card(GW(MROUTES), question, "FRPOWER")
    assert card is not None and card["text"].startswith(starts), card and card["text"][:300]
    if question.startswith("Why"):
        assert "The figures read here don't give a reason; the results press release and the call may." in card["text"].split("\n")[0]


async def test_a_lenders_margin_is_its_registry_nim_or_a_first_line_naming_the_filing(three, monkeypatch):
    names, symbols = companies.index_from([["SBANK", "Sahyog Bank Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    gw = GW({"/api/stocks/SBANK": {"profile": {"name": "Sahyog Bank Ltd"}}, "/api/stocks/SBANK/financials": FELL,
             "/api/kpi-registry/company/SBANK": BANK_BLOCK, "/api/taxonomy/company/SBANK": {"industry": "Banks"}})
    card = await X.default_card(gw, "How has Sahyog Bank's profitability moved?", "SBANK")
    assert card["text"].startswith("FinLit's KPI registry holds no filed net interest margin for Sahyog Bank Ltd; its quarterly results filing and "
                                   "investor presentation print it.")


async def test_a_measure_word_with_nothing_held_and_no_place_named_does_not_open(three):
    gw = GW(MROUTES)
    assert await X.default_card(gw, "How has Freshfield Power's attrition moved?", "FRPOWER") is None     # an IT measure, not this company's
    assert X.measure_parts("Is Titan Company expensive?") == ["valuation"] and X.measure_parts("Tell me about Titan Company.") == []


@pytest.mark.parametrize("question", ["How has Titan Company's margin moved over the years?", "Is Titan Company's debt rising?",
                                      "How is Titan Company valued against its history?"])
def test_a_measure_over_time_is_not_a_one_figure_lookup(question):
    assert X.default_opens(question)



def test_a_run_of_quarters_is_said_only_when_the_filed_quarters_follow_each_other():
    gap = dict(BANK_BLOCK, company={"name": "Sahyog Bank Ltd", "symbol": "SBANK", "kpis": {
        "gnpa": [_cell("Q2 FY27", 2.1, "2026-10-18", 12), _cell("Q4 FY26", 2.3, "2026-04-20", 11), _cell("Q2 FY26", 2.5, "2025-10-18", 12)]}})
    lead = X.measure_items("Sahyog Bank Ltd", gap, "Is Sahyog Bank's gross NPA going down?", False)[0]["text"]
    assert lead.startswith("Sahyog Bank Ltd's Gross NPA fell from 2.30% in Q4 FY26 to 2.10% in Q2 FY27 [") and "in each of the last" not in lead
    assert X.consecutive([{"quarter": "Q2 FY27"}, {"quarter": "Q1 FY27"}, {"quarter": "Q4 FY26"}])
    assert not X.consecutive([{"quarter": "Q2 FY27"}, {"quarter": "Q4 FY26"}]) and not X.consecutive([{"quarter": "Sep 2026"}, {"quarter": "x"}])
    assert X.consecutive([{"periodEnd": "2026-09-30"}, {"periodEnd": "2026-06-30"}])


def test_a_measure_wins_over_a_reading_question_unless_the_annual_report_is_named():
    assert X.lead_of("What should I check in Freshfield Power's order book?") == "measure"
    assert X.lead_of("What should I check before reading Freshfield Power's annual report?") == "reading"
    assert X.lead_of("What should I understand about Freshfield Power?") == "reading"


def test_valuation_with_no_pe_history_says_so_plainly():
    items = X.part_items("Freshfield Power Ltd", "FRPOWER", "valuation", FULL, {}, False, "How is Freshfield Power valued?")
    assert items[0]["text"] == "FinLit holds no P/E history for Freshfield Power Ltd yet. FinLit's own figures for Freshfield Power Ltd follow."


async def test_the_default_goes_through_the_cards_advice_guard(three, monkeypatch):
    import finlit.ask.cards as cards
    monkeypatch.setattr(cards, "passes_guard", lambda card: None)                  # a text the guard refuses is never returned
    assert await X.default_card(GW(ROUTES), "Tell me about Freshfield Power.", "FRPOWER") is None


def test_the_carried_suffix_match_stays_linear_on_a_long_run_of_spaces():
    # CodeQL's polynomial-regex alert on #2681: 20,000 tabs (with and without a bracket) finish at once, and the output is as before
    import time
    t0 = time.monotonic()
    for q in ("x" + "\t" * 20000 + "y", "x" + "\t" * 20000, "(about " + "\t" * 20000, "Why? " + "\t" * 20000 + "(about Freshfield Power Ltd)"):
        X.own_part(q)
    assert time.monotonic() - t0 < 0.5
    assert X.own_part("Why is its margin so low? (about Freshfield Power Ltd)  ") == "Why is its margin so low?"
    assert X.own_part("Tell me about Freshfield Power (the generator).") == "Tell me about Freshfield Power (the generator)."


def test_the_definition_and_cite_matches_stay_linear_on_long_runs_of_spaces():
    import time
    t0 = time.monotonic()
    for q in ("What does " + " " * 20000 + "x", "What is " + "a " * 10000 + "?", "What does x" + "\t" * 20000 + "mean"):
        X.concept_term(q)
    X._fit("A meaning." + " " * 20000 + "(FinLit Glossary: X)")
    X._fit("A meaning. (FinLit Glossary:" + " " * 20000)
    assert time.monotonic() - t0 < 0.5
    assert X.concept_term("What   does   operating leverage mean?  I saw it") == "operating leverage"
    assert X._fit("A meaning. (FinLit Glossary: Net income, finlitventures.com/glossary#net-income)  ").endswith("(FinLit Glossary: Net income, finlitventures.com/glossary#net-income)")


@pytest.mark.parametrize("question", ["Sahyog Bank profit q2", "sahyog bank net profit q2 fy27"])
async def test_a_terse_bank_profit_question_leads_with_its_net_profit_on_the_full_path(three, monkeypatch, question):
    # the coordinator (27 Dec 2026): terse forms must still answer with net profit end to end; "total earnings" may not get a ratio
    names, symbols = companies.index_from([["SBANK", "Sahyog Bank Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    gw = GW({"/api/stocks/SBANK": {"profile": {"name": "Sahyog Bank Ltd"}}, "/api/stocks/SBANK/financials": FELL,
             "/api/kpi-registry/company/SBANK": BANK_BLOCK, "/api/taxonomy/company/SBANK": {"industry": "Banks"}})
    card = await X.default_card(gw, question, "SBANK", own=True)
    first = card["text"].split("\n")[0]
    assert "net profit" in first.lower() and "return on assets" not in first.lower(), first


async def test_a_total_asked_of_a_bank_never_opens_with_a_ratio(three, monkeypatch):
    names, symbols = companies.index_from([["SBANK", "Sahyog Bank Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    gw = GW({"/api/stocks/SBANK": {"profile": {"name": "Sahyog Bank Ltd"}}, "/api/stocks/SBANK/financials": FELL,
             "/api/kpi-registry/company/SBANK": BANK_BLOCK, "/api/taxonomy/company/SBANK": {"industry": "Banks"}})
    card = await X.default_card(gw, "Sahyog Bank total earnings q2", "SBANK", own=True)
    first = card["text"].split("\n")[0].lower()
    assert not any(r in first for r in ("return on assets", "net interest margin", "casa", "gross npa")), first
