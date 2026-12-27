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
    assert "FinLit holds no reason stated by Freshfield Power Ltd for the change" in head and head.endswith("quarter ended 30 Sep 2026]")
    assert shows[0].startswith("Revenue rose 4.2% on a year earlier while net profit fell 19.2% on a year earlier: the difference lies below the revenue line")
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


def test_only_a_lone_company_card_is_the_bare_price_card():
    assert ladder._only_company_card([("get_company_card", {"symbol": "TCS"})]) == "TCS"
    assert ladder._only_company_card([("get_company_card", {"symbol": "TCS"}), ("get_kpis", {})]) is None
    assert ladder._only_company_card([("search_documents", {})]) is None and ladder._only_company_card([]) is None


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
    monkeypatch.setattr(ladder, "_only_company_card", lambda used: None)          # the ladder as it was before the hook
    assert await ladder.no_model(None, "How is TCS doing?", named=["TCS"], reads=[TCS_READ], read_more=False) == before
    assert "level" not in before and before["text"].startswith(ladder.DATA_INTRO)
    monkeypatch.undo()
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    explainswitch._request.set(True)
    q = "What is TCS's share price?"            # on, but the price asked: the hook changes nothing (the composer's own shaping, #2578, stays)
    with_hook = await ladder.no_model(None, q, named=["TCS"], reads=[TCS_READ], read_more=False)
    monkeypatch.setattr(ladder, "_only_company_card", lambda used: None)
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


def test_the_carried_suffix_match_stays_linear_on_a_long_run_of_spaces():
    # CodeQL's polynomial-regex alert on #2681: 20,000 tabs (with and without a bracket) finish at once, and the output is as before
    import time
    t0 = time.monotonic()
    for q in ("x" + "\t" * 20000 + "y", "x" + "\t" * 20000, "(about " + "\t" * 20000, "Why? " + "\t" * 20000 + "(about Freshfield Power Ltd)"):
        X.own_part(q)
    assert time.monotonic() - t0 < 0.5
    assert X.own_part("Why is its margin so low? (about Freshfield Power Ltd)  ") == "Why is its margin so low?"
    assert X.own_part("Tell me about Freshfield Power (the generator).") == "Tell me about Freshfield Power (the generator)."
