"""The coordinator's seven points on 40 questions of the evening tree (30 Dec 2026), with the explained answers on (ladder.branch_rules):
the opposite direction refused on every path that takes a row; the nearest held questions offered after "FinLit doesn't hold an answer to
this question."; two rows of one page that both fit; the second part of "What is X and ...?"; investing in general asked as a decision;
and "What is a company's order book?" asking the meaning."""
import pytest

from finlit.ask import advice, answerdoc, answergeneral, askedas, cards, faqlead, ladder


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)


# 1. the opposite direction, on every path ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q, text, want", [
    ("why do ipos list below their issue price", "Why do some IPOs open far above their issue price?", False),
    ("why do ipos open above their issue price", "Why do some IPOs open far above their issue price?", None),
    ("why are bond yields low", "Why are bond yields high?", False),
    ("when do FIIs sell", "Why do FIIs buy Indian shares?", False),
    ("why did the market go down", "Why does the market go up?", False),
    ("ipo listing above vs below issue price", "Why do some IPOs open far above their issue price?", None),   # both asked: neutral
    ("why do ipos list below their issue price", "How is an IPO's price band decided?", None),                 # no direction said
])
def test_the_new_direction_pairs(q, text, want):
    assert ladder._asked_direction(q, text) is want


def test_word_matching_never_takes_the_opposite_row(on):
    assert askedas.find("why do ipos list below their issue price") is None
    assert askedas.find("why do some ipos open above issue price") == ("B93", "Why do some IPOs open far above their issue price?")


def test_a_closest_pair_of_the_opposite_way_is_never_chosen(on):
    pair = {"q": "Why do some IPOs open far above their issue price?",
            "a": "Some IPOs open far above their issue price when demand is large. An issue priced below what buyers pay adds to the jump."}
    assert faqlead._opposite_way("why do ipos list below their issue price", pair)          # the later "below" is no answer to "below"
    assert not faqlead._opposite_way("why do ipos open above their issue price", pair)


def test_a_row_line_is_judged_by_its_question_and_first_sentence(on):
    cite = (" (FinLit Learn: Shareholder events › Questions people ask › Why do some IPOs open far above their issue price? · 30 Dec 2026,"
            " finlitventures.com/learn/economy/ipo#faq)")
    lines = ["From FinLit Learn:", "- Some IPOs open far above their issue price when demand is large. An issue priced below what buyers"
             " pay adds to the jump." + cite]
    assert ladder.direction_agrees(lines, "why do ipos list below their issue price") == []
    assert ladder.direction_agrees(lines, "why do ipos open above their issue price") == lines


def test_off_the_rule_stands(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    pair = {"q": "Why do some IPOs open far above their issue price?", "a": "Some IPOs open far above their issue price."}
    assert not faqlead._opposite_way("why do ipos list below their issue price", pair)


# 2. the honest reply offers the nearest held questions ---------------------------------------------------------------------------------------

def _rows(*xs):
    return [("asked_as", "B1", q, s) for q, s in xs]


def test_the_nearest_held_questions_are_offered(on):
    rows = _rows(("How long should money stay in shares?", 0.863), ("What are the risks of small caps?", 0.806),
                 ("Is an index fund better than an active large-cap fund over 10 years?", 0.801), ("What is a SIP?", 0.79))
    got = askedas.near_offered("how long should i stay invested in small cap funds", rows)
    assert got == ["How long should money stay in shares?", "What are the risks of small caps?",
                   "Is an index fund better than an active large-cap fund over 10 years?"]


@pytest.mark.parametrize("q, rows", [
    ("why do ipos list below their issue price", _rows(("Why do some IPOs open far above their issue price?", 0.98),
                                                       ("How is an IPO's price band decided?", 0.82))),          # the opposite goes: one left
    ("what happens to gold in a war", _rows(("Why does silver rise in a scare?", 0.85), ("What is a gold ETF?", 0.81))),   # another kind
    ("what is the GDP growth rate", _rows(("What is Japan's GDP growth rate?", 0.88), ("What is India's GDP?", 0.84))),   # a country unasked
    ("why do banks fail", _rows(("Why did Yes Bank fail?", 0.86), ("Why do banks need capital?", 0.83))),       # a company unasked
    ("what is a sip", _rows(("What is a SIP?", 0.79), ("Can I stop my SIP anytime?", 0.78))),                   # under 0.80
])
def test_never_offered(on, q, rows):
    assert askedas.near_offered(q, rows) == []


def test_only_rows_the_pack_serves(on):
    rows = _rows(("What happens if I miss a SIP instalment?", 0.86), ("Why does my SIP show a loss?", 0.83), ("Can I stop my SIP anytime?", 0.81))
    got = askedas.near_offered("what happens if i miss my sip payment one month", rows, served=lambda r: "loss" not in r)
    assert got == ["What happens if I miss a SIP instalment?", "Can I stop my SIP anytime?"]


def test_the_honest_document_carries_them_and_line_one_is_unchanged():
    doc = {"v": answerdoc.VERSION, "type": "concept", "subject": {"kind": "concept", "id": "not-held", "name": "x"}, "private": False,
           "cells": {}, "blocks": [{"kind": "verdict", "text": "FinLit doesn't hold an answer to this question."}]}
    out = answergeneral.offered(doc, ["What happens if I miss a SIP instalment?", "Can I stop my SIP anytime?"])
    assert out["blocks"][0] == doc["blocks"][0]
    assert [i["text"] for i in out["blocks"][-1]["items"]] == ["What happens if I miss a SIP instalment?", "Can I stop my SIP anytime?"]
    assert answergeneral.offered(doc, ["What happens if I miss a SIP instalment?"]) is doc     # one is too few


# 3. two rows of one page that both fit --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rows, want", [
    ([("asked_as", "B58", "Why does gold rise during wars and scares?", 0.952), ("asked_as", "B58", "Why do gold and shares often move differently?", 0.939),
      ("asked_as", "B58", "Is gold a good hedge against inflation?", 0.818)], True),
    ([("asked_as", "B58", "Why does gold rise during wars and scares?", 0.952), ("asked_as", "B60", "Why do gold and shares often move differently?", 0.939),
      ("asked_as", "B58", "Is gold a good hedge against inflation?", 0.818)], False),                       # two pages
    ([("asked_as", "B58", "Why does gold rise during wars and scares?", 0.952), ("asked_as", "B58", "Why do gold and shares often move differently?", 0.925),
      ("asked_as", "B58", "Is gold a good hedge against inflation?", 0.818)], False),                       # the second under 0.93
    ([("asked_as", "B58", "Why does gold rise during wars and scares?", 0.952), ("asked_as", "B58", "Why do gold and shares often move differently?", 0.939),
      ("asked_as", "B58", "Why is gold priced in dollars?", 0.90)], False),                                 # the third too near
    ([("asked_as", "B58", "How does gold rise during wars and scares?", 0.952), ("asked_as", "B58", "Why do gold and shares often move differently?", 0.939),
      ("asked_as", "B58", "Is gold a good hedge against inflation?", 0.818)], False),                       # the nearer asks another way
])
def test_both_fit(on, rows, want):
    assert askedas._both_fit("why does gold go up when the market falls", rows[0], rows[1], rows) is want


# 5. the second part of "What is X and ...?" ---------------------------------------------------------------------------------------------------

EXIT = "A fee a fund charges, as a percentage of the amount, if you sell units within a stated period after buying them."


def test_a_second_part_the_meaning_answers_says_nothing_more():
    assert answergeneral.rest_line("when do i pay it", "Exit load", EXIT) == ""


@pytest.mark.parametrize("rest, subject, meaning", [
    ("who can buy it", "Treasury bill (T-bill)", "A short-term Government of India security issued at a discount and repaid at face value."),
    ("how is it taxed", "Exit load", EXIT),
    ("", "Exit load", EXIT),
])
def test_else_the_second_part_is_named_plainly(rest, subject, meaning):
    assert answergeneral.rest_line(rest, subject, meaning) == answergeneral.SECOND_PART


# 6. investing in general, asked as a decision -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", ["is it good to invest when market is at all time high", "is now a good time to invest", "should i invest now"])
def test_nothing_named_to_buy_is_general(q):
    assert advice.advice_intent(q)                                     # the advice rule still matches: unchanged
    assert advice.general_moment(q, advice.advice_intent(q))


@pytest.mark.parametrize("q", ["Should I buy Infosys?", "is now a good time to buy TCS", "is it a good time to buy gold",
                               "should I invest in small cap funds now", "is this a good time to sell my shares",
                               "Is it a good time to invest in Nifty?", "What is the target price of TCS?"])
def test_a_share_fund_or_holding_named_keeps_the_fixed_reply(q):
    assert not advice.general_moment(q, advice.advice_intent(q))


def test_the_no_advice_line_closes_the_honest_document():
    doc = {"v": answerdoc.VERSION, "type": "concept", "subject": {"kind": "concept", "id": "not-held", "name": "x"}, "private": False,
           "cells": {}, "blocks": [{"kind": "verdict", "text": "FinLit doesn't hold an answer to this question."},
                                   {"kind": "followups", "items": [{"text": "Is there a better time of day to purchase shares?"},
                                                                   {"text": "SIP or lump sum: which works better when markets are high?"}]}]}
    out = answergeneral.not_advice_last(doc, "is now a good time to invest")
    assert [b["kind"] for b in out["blocks"]] == ["verdict", "nothold", "followups"]
    assert out["blocks"][1]["text"] == answergeneral.NOT_ADVICE
    assert answergeneral.not_advice_last(doc, "what is a sip") is doc


# 7. "What is a company's order book?" asks the meaning --------------------------------------------------------------------------------------

@pytest.mark.parametrize("q, term", [
    ("what is a company's order book", "Order book"),
    ("What is a company's order book?", "Order book"),
    ("what is a fund's expense ratio?", "Expense ratio"),
])
def test_an_owner_the_meaning_names_asks_the_meaning(on, q, term):
    assert (cards.define_term(q) or {}).get("term") == term


@pytest.mark.parametrize("q", ["What is India's GDP?", "what is a bank's NPA ratio?", "what is TCS's order book?",
                               "What is India's unemployment rate?", "what is india's unemployment rate"])   # a place asks its level
def test_an_owner_the_meaning_does_not_name_is_no_meaning(on, q):
    assert cards.define_term(q) is None


def test_off_no_owner_rule(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    assert cards.define_term("what is a company's order book") is None


# from C2: a bull call spread with the asker's own strikes and premiums ------------------------------------------------------------------------

def test_the_numbers_given_are_the_ones_used():
    from finlit.ask import answercalc
    q = "what is the payoff of a bull call spread with a 24000 call bought at 300 and a 24500 call sold at 100"
    assert answercalc.spread_given(q) == (24000.0, 300.0, 24500.0, 100.0)
    kind, s, made_up = answercalc.worked(q)
    assert kind == "spread" and not made_up
    steps = {cid: v for cid, _, v, _ in s.steps}
    assert (steps["lose"], steps["gain"], steps["be"]) == (200.0, 300.0, 24200.0)      # net premium 200, most 300, break-even 24,200 a unit
    doc = answercalc.document(q)
    said = answerdoc.to_text(doc)
    assert "made-up" not in said.split("\n")[0] and "\u20b9180" not in said and "Worked out from the figures in your question." in said
    assert not answerdoc.validate(doc)


@pytest.mark.parametrize("q, made_up", [
    ("calculate the payoff of a bull call spread", True),                                 # no numbers: the row's own example
    ("payoff of a bull call spread: buy 22,000 call at 250, sell 22,500 call at 90", False),
])
def test_a_spread_with_or_without_figures(q, made_up):
    from finlit.ask import answercalc
    assert answercalc.worked(q)[2] is made_up


def test_figures_the_sum_cannot_read_get_no_example_as_theirs():
    from finlit.ask import answercalc
    assert answercalc.worked("bull call spread payoff with 24000 and 24500 strikes") is None
    assert answercalc.spread_given("a 24500 call bought at 100 and a 24000 call sold at 300") is None       # no bull call spread


# ---- the coordinator's corrections A-C (30 Dec 2026, 10:14 IST)

@pytest.mark.parametrize("q", ["is defence sector a good buy", "should i invest in it sector", "should i invest in nifty now",
                               "is it a good time to buy a house", "should i sell everything now", "should i exit the market now",
                               "should i buy the dip", "Should I buy Infosys?", "is it a good time to buy gold"])
def test_a_moment_naming_something_or_asking_to_act_keeps_the_fixed_reply(q):
    from finlit.ask import advice
    assert advice.general_moment(q, advice.advice_intent(q)) is False


@pytest.mark.parametrize("q", ["is now a good time to invest", "should i invest now", "is it good to invest when market is at all time high",
                               "should i invest 5 lakh now", "should i invest lumpsum now", "is it a good time to enter the market"])
def test_only_a_moment_to_invest_passes(q):
    from finlit.ask import advice
    assert advice.general_moment(q, advice.advice_intent(q)) is True


def test_how_it_is_calculated_is_answered_only_by_a_formula_or_a_worked_figure(monkeypatch):
    from finlit.ask import answergeneral as G
    monkeypatch.setattr("finlit.ask.ladder.branch_rules", lambda: True)
    nav = "The value of one unit of a mutual fund, calculated at the end of each business day."
    assert G.rest_line("how is it calculated", "Net asset value (NAV)", nav) == G.SECOND_PART
    assert G.rest_line("how is it calculated", "NAV", "The fund's net assets divided by the units outstanding.") == ""
    assert G.rest_line("how much does it cost", "Trading charges", "The costs of a trade on top of the price: brokerage, STT.") == G.SECOND_PART
    assert G.rest_line("how much does it cost", "Brokerage", "Most discount brokers charge \u20b920 an order.") == ""
    demat = "An electronic account that holds your shares. It is opened through a broker or bank with a depository (NSDL or CDSL)."
    assert G.rest_line("how do I open one", "Demat account", demat) == ""


def test_the_second_part_comes_from_the_learn_row_that_holds_it(monkeypatch):
    from finlit.ask import answerconcept as C, answerdoc as D
    monkeypatch.setattr("finlit.ask.ladder.branch_rules", lambda: True)
    doc = C.about("What is NAV and how is it calculated?")
    assert doc and not D.validate(doc)
    kinds = [b["kind"] for b in doc["blocks"]]
    assert "howtoread" in kinds and not any(b["kind"] == "scope" and "doesn't hold" in b["text"] for b in doc["blocks"])
    read = next(b for b in doc["blocks"] if b["kind"] == "howtoread")
    assert read["title"] == "How it is calculated" and "divided by the units outstanding" in read["text"]
    assert any("What is NAV" in s["name"] for s in next(b for b in doc["blocks"] if b["kind"] == "sources")["items"])


def test_a_word_listed_inside_a_bigger_entry_is_not_its_meaning(monkeypatch):
    from finlit.ask import askedas, cards, explain
    monkeypatch.setattr("finlit.ask.ladder.branch_rules", lambda: True)
    assert cards.define_term("What is STT?") is None
    assert askedas.asked_as("What is STT?") == "What is STT, and how much is it when I sell shares?"
    assert explain.glossary_meaning("What is STT and who pays it?", "") is None
    assert (cards.define_term("What is trading charges?") or {}).get("term", "").startswith("Trading charges")
    assert (cards.define_term("What is brokerage?") or {}).get("term", "").startswith("Trading charges")   # no Learn row asks it: the entry stays


def test_how_it_is_worked_out_finds_the_row_on_how_it_is_calculated(monkeypatch):
    from finlit.ask import answerconcept as C
    monkeypatch.setattr("finlit.ask.ladder.branch_rules", lambda: True)
    doc = C.about("What is NAV and how is it worked out?")
    assert any(b.get("title") == "How it is worked out" for b in doc["blocks"])
