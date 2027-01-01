"""What a reader found wrong or missing in the company answers (the coordinator's 31 points, 28 Dec 2026), each with its near misses."""
import re

import pytest
from test_answer_about import first
from test_answer_compare import FIVE
from test_answer_fill import block
from test_answer_peers import books
from test_answer_send import GW

from finlit.ask import answerdoc as D
from finlit.ask import answerfacts as AF
from finlit.ask import answerfill as F
from finlit.ask import answergate as G
from finlit.ask import answerholders as H
from finlit.ask import answermeasure as M
from finlit.ask import answermix as X
from finlit.ask import answernone as N
from finlit.ask import answersend as S
from finlit.ask import answersplit, companies
from finlit.ask import answervalue as V
from finlit.ask import companywords as W

ALL = ("free", "paid")


def results(sym, name, question, levels=ALL):
    return F.results(sym, name, FIVE[sym], question=question, lender="bank" if sym == "HDFCBANK" else False, words=W.company_words(sym, levels))


# ---------------------------------------------------------------------------------- 1. a reason stands only beside the line it can move
@pytest.mark.parametrize("text, margin, sales", [
    ("commodity costs linked to the West Asia conflict and losses on its investments", "commodity costs linked to the West Asia conflict", ""),
    ("higher fuel, freight and packaging costs", "higher fuel, freight and packaging costs", ""),                       # nothing dropped: the words as they stand
    ("weak demand and higher finance costs", "weak demand", "weak demand"),
    ("higher finance costs", "", ""), ("soda ash oversupply", "soda ash oversupply", "soda ash oversupply"),
    ("fewer orders, raw material costs and a one-time charge", "fewer orders and raw material costs", "fewer orders")])
def test_a_reason_is_told_only_for_what_it_can_move(text, margin, sales):
    assert (W.touching(text, "margin"), W.touching(text, "sales"), W.touching(text, "profit")) == (margin, sales, text)


def test_why_a_margin_fell_names_the_costs_and_never_the_investments():
    line = first(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's margins fall this quarter?"))
    assert "operating margin fell to" in line and line.endswith("For the quarter, the company named commodity costs linked to the West Asia conflict.") and "investments" not in line


def test_why_profit_fell_keeps_both_reasons():
    assert "named commodity costs linked to the West Asia conflict and losses on its investments" in first(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's profit fall this quarter?"))


def test_why_sales_moved_starts_with_the_sales_and_borrows_no_reason_from_the_profit():
    line = first(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's sales rise this quarter?"))
    assert re.match(r"Maruti Suzuki India's revenue rose [\d.]+% to ₹[\d,]+ crore in the Sep 2026 quarter, from ₹[\d,]+ crore a year earlier\. FinLit's figures don't show why\.", line)
    assert "named" not in line and "Its net profit fell" in line


def test_a_report_that_mixes_the_two_is_told_with_them_apart():
    said = W.aside("Its operating margin fell from 12.0%; the company named commodity costs linked to the West Asia conflict and losses on its investments.")
    assert said.endswith("the company named commodity costs linked to the West Asia conflict, and losses on its investments, which are not part of that margin.")
    for same in ("Its operating margin fell; the company named commodity costs.", "Its profit fell; the company named commodity costs and losses on its investments.", "The company named lower demand."):
        assert W.aside(same) == same
    assert "which are not part of that margin" in D.to_text(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's margins fall this quarter?"))


# ---------------------------------------------------------------------------------- 2. what lies behind: only what tells of the company
@pytest.mark.parametrize("text, key, told", [
    ("Money policy matters through the rupee and borrowing: heavy borrowers such as Adani Enterprises and Vedanta are exposed to the cost of debt.", "debt", False),
    ("Adani Enterprises' borrowings rose after it built an airport.", "debt", True), ("Vedanta carries the most debt; Adani Enterprises runs airports.", "debt", False),
    ("Vedanta's debt fell, while Adani Enterprises' borrowings rose.", "debt", True), ("Makers such as Adani Enterprises, whose margin narrowed, sit closest to prices.", "margin", True)])
def test_a_sentence_must_tell_of_the_company_itself(text, key, told):
    assert M._acts({"text": text, "section": "risk"}, ["Adani Enterprises"], key) is told


def test_the_borrowings_of_a_company_carry_no_general_sentence():
    behind = M._behind([{"symbol": "ADANIENT", "name": "Adani Enterprises", "words": W.company_words("ADANIENT", ALL)}], "debt", ["2026-09-30"], False)
    assert not any("dollar-priced" in s["text"] for s in behind)


# ---------------------------------------------------------------------------------- 4. words of a report have the report among the sources
def test_treasury_income_names_the_report_it_was_read_in():
    doc = D.with_sources(results("HDFCBANK", "HDFC Bank", "Explain HDFC Bank's latest results"))
    verdict = doc["blocks"][0]
    names = {s["id"]: s["name"] for s in block(doc, "sources")["items"]}
    assert "treasury income fell" in verdict["text"] and any("FinLit Learn" in names[i] for i in verdict["sources"])


# ---------------------------------------------------------------------------------- 5. one rule for "large": before tax against before tax
@pytest.mark.parametrize("exc, disc, want", [(218.0, 0, []), (300.0, 0, ["exceptional_items"]), (0, 190.0, ["discontinued_profit"]), (0, 180.0, []), (-1643.0, 0, ["exceptional_items"])])
def test_a_one_off_is_measured_against_the_profit_it_sits_in(exc, disc, want):
    rows = {"exceptional_items": [exc], "discontinued_profit": [disc], "profit_before_tax": [1955.0], "net_profit": [1257.0]}
    assert [k for k, _ in F.large(rows, 0)] == want


# ---------------------------------------------------------------------------------- 3. a year with a large one-off is marked
def _gone(gain):
    """Alpha Paints' books, with a business sold in the second-newest year (every figure invented)."""
    fin = books()
    rows = fin["yearly"]["pl"]["rows"]
    n = len(rows["net_profit"])
    rows["discontinued_profit"] = [0.0] * n
    rows["discontinued_profit"][-2] = gain
    rows["net_profit_continuing"] = list(rows["net_profit"])
    rows["net_profit"][-2] = round(rows["net_profit"][-2] + gain, 2)
    return fin


def _alpha(gain, question):
    return M.measure([{"symbol": "ALPHAPNT", "name": "Alpha Paints", "short": "Alpha Paints", "lender": False, "words": None, "fin": _gone(gain), "ratios": None}], question)


def test_a_net_margin_of_a_year_with_a_business_sold_says_so_and_gives_the_margin_without_it():
    doc = _alpha(500.0, "What is Alpha Paints' net profit margin?")
    note = D.said(block(doc, "table").get("note") or "", doc["cells"])
    assert D.validate(doc) == [] and re.search(r"FY25's net profit held a one-off gain of ₹500 crore from a business sold or separated; without it, the net profit margin was [\d.]+%\.", note)
    assert "note" not in block(_alpha(1.0, "What is Alpha Paints' net profit margin?"), "table")               # a small one is no note


def _paid(gain, question=""):
    years = ["FY22", "FY23", "FY24", "FY25"]
    rows = {"eps": [20.0, 20.0, 20.0 + gain / 10, 20.0], "net_profit": [200.0, 200.0, 200.0 + gain, 200.0], "profit_before_tax": [260.0] * 4, "discontinued_profit": [0.0, 0.0, gain, 0.0]}
    return H.dividends({"symbol": "ACME", "name": "Acme", "events": {"dividendsByFY": {"periods": years, "dps": [10.0, 12.0, 9.0, 15.0]}},
                        "ratios": {"meta": {"statement": "consolidated"}, "latest": {"dividend_yield": {"value": 4.91, "period": "TTM"}}, "history": {"periods": years, "rows": {"dividend_payout": [50.0, 60.0, round(900 / (20.0 + gain / 10), 1), 75.0]}}},
                        "fin": {"meta": {"statement": "consolidated"}, "yearly": {"pl": {"periods": years, "rows": rows}}}}, question)


def test_a_payout_of_such_a_year_is_marked():
    doc = _paid(200.0)
    assert D.validate(doc) == [] and D.said(block(doc, "table")["note"], doc["cells"]) == \
        "FY24's profit held a one-off gain of ₹200 crore from a business sold or separated, so the part paid out looks smaller than usual."
    assert "note" not in block(_paid(10.0), "table")


def test_a_peer_that_split_stands_beside_the_others_only_in_a_year_of_its_own():
    assert answersplit.one_year("HINDUNILVR", "FY26") and not answersplit.one_year("HINDUNILVR", "FY25") and not answersplit.one_year("SIEMENS", "FY26") and answersplit.one_year("TITAN", "FY25")


# ---------------------------------------------------------------------------------- 13. the history was asked: it comes first
def test_a_dividend_history_starts_with_the_history():
    q = "Is Acme a good dividend stock? Show its dividend history"
    assert first(_paid(0.0, q)) == ("Acme declared a dividend for every year from FY22 to FY25: ₹15.00 a share for FY25, up from ₹10.00 for FY22, cut once, for FY24. "
                                    "FY25's took 75.0% of the year's profit, and the last 12 months' come to 4.91% of the price.")
    assert "This is not advice" in D.to_text(_paid(0.0, q)) and first(_paid(0.0, "Is Acme a good dividend stock?")).startswith("What decides it for Acme's dividend")


# ---------------------------------------------------------------------------------- 4 and 31. an old name, and growth from a very small base
def _eternal(line, scope="Its figures."):
    return {"blocks": [{"kind": "verdict", "text": line}, {"kind": "scope", "text": scope}], "cells": {}}


@pytest.mark.parametrize("line, want", [
    ("Eternal trades at a high P/E.", "Eternal, the former Zomato, trades at a high P/E."),
    ("Eternal's sales rose.", "Zomato is now called Eternal. Eternal's sales rose.")])
def test_an_old_name_asked_about_stands_in_line_one_once(line, want):
    assert S._renamed(_eternal(line), "What are Zomato's P/E and price-to-sales ratios now?")["blocks"][0]["text"] == want


def test_an_old_name_that_still_names_its_app_goes_to_the_scope_and_a_new_name_is_left_alone():
    doc = S._renamed(_eternal("Eternal is the company behind Zomato and Blinkit."), "Tell me about Zomato.")
    assert doc["blocks"][0]["text"] == "Eternal is the company behind Zomato and Blinkit." and doc["blocks"][1]["text"].startswith("Eternal is the company that was called Zomato.")
    same = _eternal("Eternal trades at a high P/E.")
    assert S._renamed(same, "Is Eternal expensive?") is same and S._renamed(None, "Zomato") is None and companies.former("Compare zomatoes") == {}


def test_growth_from_a_very_small_base_is_not_comparable_and_not_in_the_middle():
    fig = lambda g: {"pe": 20.0, "sales_cagr": g, "roe": 10.0, "as_of": "2026-12-27"}                                   # noqa: E731
    who = {"symbol": "AA", "name": "Aa", "names": {"B": "Bb", "C": "Cc", "E": "Ee", "Z": "Zed"},
           "peers": {"figures": {"AA": fig(12.0), "B": fig(10.0), "C": fig(14.0), "E": fig(60.0), "Z": fig(844.9)}}}
    text = D.to_text(V.value(who, "Is Aa expensive compared with its peers?"))
    assert "844.9" not in text and "| Zed | 20.0 times | not comparable |" in text and "| Middle of the peers | 20.0 times | 14.0% |" in text
    assert "Zed's sales grew from a very small base" in text and "Growth as fast as Ee's often starts from a small base" in text
    who["peers"]["figures"].update(Z=fig(8.0), E=fig(9.0))
    assert "small base" not in D.to_text(V.value(who, "Is Aa expensive compared with its peers?"))


# ---------------------------------------------------------------------------------- 14. what a change in bad loans means
def test_the_change_in_bad_loans_is_said_in_plain_words():
    ends = ["2026-09-30", "2026-06-30", "2025-09-30"]
    plain, items = AF._bad_loans_said({"gnpa.0": {"value": 1.2}, "gnpa.1": {"value": 1.3}, "gnpa.2": {"value": 1.0}}, ends, 2)
    assert "larger part" in plain and "though less than in Jun 2026" in plain and any("{gnpa.1}" in i["meaning"] for i in items if i.get("meaning"))


# ---------------------------------------------------------------------------------- 15. who runs it, from its own call
CALL = {"filed": "2026-10-30", "link": "https://example.invalid/c.pdf", "article": {}, "pages": [
    "Mr. Ajay Rao - Managing Director and Chief Executive Officer, Mr. Vijay Sen - Chief Financial Officer. Ms. Rita Shah - Alpha Securities"]}
CHANGE = {"item_date": "2026-12-01", "title": "Appointment of Mr A Kumar as Head of Retail", "line": "Management change", "link": "https://example.invalid/x.pdf"}


def test_who_runs_it_names_the_two_from_the_call_and_the_newest_change():
    who = {"symbol": "TITAN", "name": "Titan Company", "short": "Titan", "call": CALL, "filings": [CHANGE]}
    doc = AF.words(who, "management", "Who runs the company?")
    assert D.validate(doc) == [] and first(doc) == ("Ajay Rao is Titan's managing director and chief executive, and Vijay Sen its chief financial officer, by its results call filed on "
                                                    "30 Oct 2026. The newest change in its filings, on 1 Dec 2026: appointment of Mr A Kumar as Head of Retail.")
    assert "Rita Shah" not in D.to_text(doc) and "holds no list" not in first(doc) and "earnings call transcript" in D.to_text(doc)
    alone = AF.words({**who, "filings": []}, "management", "Who runs the company?")
    assert D.validate(alone) == [] and "newest change" not in D.to_text(alone)
    none = AF.words({**who, "call": {**CALL, "pages": ["Good morning."]}, "filings": [CHANGE, CHANGE]}, "management", "Who runs the company?")
    assert "holds no list of its directors" in first(none)


# ---------------------------------------------------------------------------------- 16. a move with no reason held
def test_the_card_for_a_move_says_first_that_no_reason_is_held():
    card = "Here is what FinLit's own data shows on this, each with its source."
    assert N.unexplained(card, "Why did the stock fall 8% today?") == "FinLit doesn't hold a reason for this move in the share price. " + card
    for q in ("Why did Titan's margin fall?", "What is the stock's P/E?", ""):
        assert N.unexplained(card, q) == card
    assert N.unexplained("The stock fell.", "Why did the stock fall today?") == "The stock fell."


# ---------------------------------------------------------------------------------- 19. a note not read: what it is, what to look for
@pytest.mark.parametrize("ask, word", [("contingent", "net worth"), ("related_parties", "promoter")])
def test_a_note_not_read_says_what_to_look_for(ask, word):
    doc = AF.words({"symbol": "TITAN", "name": "Titan Company", "short": "Titan", "filings": []}, ask, "x")
    assert D.validate(doc) == [] and "hasn't read" in first(doc) and word in block(doc, "howtoread")["text"]


# ---------------------------------------------------------------------------------- 17. estimates: not held, by name, then what is
def test_estimates_are_named_as_not_held_and_ratings_too():
    assert N.asks_estimates("How many analysts rate HDFC Bank a buy, hold or sell?") and N.asks_estimates("Did Reliance beat or miss estimates this quarter?")
    assert not N.asks_estimates("How were HDFC Bank's results?")
    doc = N.estimates({"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "fin": FIVE["HDFCBANK"], "lender": "bank"}, "How many analysts rate HDFC Bank a buy?")
    assert D.validate(doc) == [] and first(doc).startswith("FinLit doesn't hold analysts' estimates or ratings for HDFC Bank") and "| Net profit |" in D.to_text(doc)


@pytest.mark.parametrize("claims,said", [([{"point": "x"}], True), ([], False), (None, False)])
def test_the_promises_are_named_only_where_the_tracker_holds_them(claims, said):
    doc = N.estimates({"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "fin": FIVE["HDFCBANK"], "lender": "bank", "claims": claims}, "How many analysts rate HDFC Bank a buy?")
    text = D.to_text(doc)
    assert D.validate(doc) == [] and ("promise" in text) is said and ("Estimates come from brokers" if said else "Brokers and data firms make them") in text


async def test_the_promises_are_read_from_the_tracker_s_own_route():
    class GW:
        def __init__(self, got):
            self.got, self.asked = got, []

        async def json(self, path, params=None, **k):
            self.asked.append(path)
            if isinstance(self.got, Exception):
                raise self.got
            return self.got
    for got, claims in (({"claims": [{"point": "x"}]}, [{"point": "x"}]), ({"claims": []}, []), (RuntimeError("late"), [])):
        gw = GW(got)
        assert await S._claims(gw, "TITAN") == claims and gw.asked == ["/api/stocks/TITAN/promises"]


# ---------------------------------------------------------------------------------- 28. "don't show why" where another plan's report says why
def test_the_words_go_only_for_the_company_whose_reason_is_held():
    doc = {"blocks": [{"kind": "points", "items": [{"claim": "Aa: profit fell; FinLit's figures don't show why."}, {"claim": "Bb: profit fell. FinLit's figures don't show why."}]},
                      {"kind": "twosides", "left": {"points": ["Aa sales rose; FinLit's figures don't show why."]}, "right": {"points": []}}]}
    got = G.unsaid(doc, [{"name": "Aa", "reasoned": True}, {"name": "Bb"}])
    assert [i["claim"] for i in got["blocks"][0]["items"]] == ["Aa: profit fell.", "Bb: profit fell. FinLit's figures don't show why."]
    assert got["blocks"][1]["left"]["points"] == ["Aa sales rose."] and G.unsaid(doc, [{"name": "Aa"}]) is doc


async def test_free_never_says_the_figures_show_no_reason_where_gold_s_report_gives_it(monkeypatch):
    q = "What went well and what did not in ITC's latest results?"

    async def named(gw, question, limit=2):
        return ["ITC"]
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "QUOTES_ON", False)
    doc = await S.build(GW(), q, levels=("free",), tier="basic")
    assert "don't show why" not in D.to_text(doc) and "excise" not in D.to_text(doc) and "27%" not in D.to_text(doc)          # and the reason itself is never told
    assert [b["text"] for b in doc["blocks"] if b["kind"] == "plan"] == ["More on ITC from FinLit's industry reports is part of the Gold and Platinum plans."]
    monkeypatch.setattr(S, "_words", lambda sym, levels: {"does": None, "said": [], "beside": []})          # no reason on any plan: the words stand
    for levels, tier in ((("free",), "basic"), (ALL, "gold")):
        doc = await S.build(GW(), q, levels=levels, tier=tier)
        assert "don't show why" in D.to_text(doc) and not [b for b in doc["blocks"] if b["kind"] == "plan"]


# ---------------------------------------------------------------------------------- 30. what a company does, from the open parts
@pytest.mark.parametrize("sym, says", [("TITAN", "Titan owns the Tanishq, Mia, Zoya and CaratLane jewellery brands"), ("ETERNAL", "Eternal is the company behind Zomato and Blinkit."),
                                       ("ITC", "ITC earns most of its profit on cigarettes")])
def test_what_it_does_is_read_from_the_open_parts(sym, says):
    assert W.company_words(sym, ("free",))["makes"]["text"].startswith(says)


# ---------------------------------------------------------------------------------- 18. a share not held, and its growth beside its peers'
def test_a_market_share_not_held_comes_with_its_growth_beside_its_peers():
    fig = lambda g: {"pe": 20.0, "sales_cagr": g, "roe": 10.0, "as_of": "2026-12-27"}                                   # noqa: E731
    who = {"symbol": "AA", "name": "Aa", "names": {"B": "Bb", "C": "Cc", "E": "Ee"}, "peers": {"figures": {"AA": fig(12.0), "B": fig(10.0), "C": fig(14.0), "E": fig(9.0)}}}
    doc = AF.market_share(who, "What is Aa's market share, and how has it changed?")
    assert D.validate(doc) == [] and first(doc).startswith("FinLit doesn't hold Aa's market share") and "Its sales grew 12.0% a year" in first(doc) and "| Cc | 14.0% |" in D.to_text(doc)
    assert "it is not a market share" in D.to_text(doc)
    assert "grew" not in D.to_text(AF.market_share({**who, "peers": None}, "What is Aa's market share?"))


# ---------------------------------------------------------------------------------- 27 on Free: what is said of several by name, told of each
def test_what_a_report_says_of_several_companies_is_told_of_one():
    assert W.one_of_several("HDFCBANK")["text"] == "HDFC Bank lends across homes, cars, cards, businesses and companies."
    assert W.one_of_several("INFY")["text"] == "Infosys earns from multi-year contracts, mostly with US and European clients."
    assert W.one_of_several("AVANTIFEED") is None and W.one_of_several("GRWRHITECH") is None          # "some export ...", "make up most of the value": not said of each


def _held(sym, name, sector, industry, does):
    return {"symbol": sym, "name": name, "sector": sector, "industry": industry, "basic_industry": industry, "does": does, "market_cap": 400000.0, "roe": 10.0, "debt_to_equity": 0.0, "report": "2026-12-26"}


def test_a_mix_on_free_says_what_each_company_does_when_all_are_known():
    does = [W.one_of_several("HDFCBANK"), W.one_of_several("INFY"), W.company_words("ITC", ("free",))["makes"]]
    held = [_held(*a, d) for a, d in zip((("HDFCBANK", "HDFC Bank", "Financial Services", "Banks"), ("INFY", "Infosys", "Information Technology", "IT - Software"),
                                          ("ITC", "ITC", "Fast Moving Consumer Goods", "Diversified FMCG")), does)]
    q = "I hold HDFC Bank, Infosys and ITC. What are the main risks in this mix?"
    text = D.to_text(X.mix(q, held, ("free",)))
    assert "What Infosys does. Infosys earns from multi-year contracts" in text and "What ITC does. ITC earns most of its profit on cigarettes" in text and "HDFC Bank: Banks." not in text
    assert "What it leans on" not in text                  # no box that says only that it is empty
    held[1]["does"] = None                                 # one not known: the industries, as before
    assert "HDFC Bank: Banks." in D.to_text(X.mix(q, held, ("free",)))
