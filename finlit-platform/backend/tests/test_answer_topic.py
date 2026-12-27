"""Questions about the market that name no company (ask/answertopic.py): answered from FinLit's own Learn pages, at the member's level, or not at all."""
import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answersend as S
from finlit.ask import answertopic as T

CRUDE = "What is happening with crude oil prices, and which Indian sectors does it affect?"
WHO = "Which listed companies are most exposed to crude oil prices?"
SIMPLY = "Explain crude oil prices to me as a beginner."
SMALL = "What are the biggest risks for Indian small-cap investors right now?"
IT = "Why have Indian IT stocks moved the way they have over the last three months?"
REIT = "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?"
ALL = ("free", "paid")


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("levels", [("free",), ALL])
@pytest.mark.parametrize("q", [CRUDE, WHO, SIMPLY, SMALL, REIT, IT])
def test_every_topic_is_sound_and_each_figure_stands_on_a_page_open_to_the_member(q, levels):
    doc = T.topic(q, levels)
    assert D.validate(doc) == [] and doc["private"] is False
    src = {s["id"]: s for s in block(doc, "sources")["items"]}
    assert all(s["date"] and s["link"].startswith("/learn/") for s in src.values())
    held = {}
    for i, view in [*T.pack.keys(), *((i, "full") for i in T.pack.deep_ids())]:
        d = T.pack.doc(i, view)
        if d and d["path"] in {s["link"] for s in src.values()}:
            held[d["path"]] = held.get(d["path"], "") + " " + T._text(" ".join(s["body_html"] for s in d["sections"] if s["access"] in levels)).replace(" %", "%")
    for cid, c in doc["cells"].items():
        printed = c["display"].replace(" crore", " Cr").removeprefix("loss of ").removesuffix(" times")
        assert printed in held[src[c["source"]]["link"]], (cid, printed)


def test_line_one_gives_the_price_against_a_year_ago_and_who_it_helps_and_hurts():
    assert first(T.topic(CRUDE)) == ("Crude oil is much dearer than a year ago: the crude India buys averaged $119.91 a barrel in Oct 2026, against $65.08 in Oct 2025. "
                                     "Oil producers gain; refiners, airlines and makers of paints and tyres face higher costs.")


def test_the_companies_are_a_list_and_never_a_ranking_of_exposure():
    doc = T.topic(WHO)
    assert "not a ranking" in first(doc)
    text = D.to_text(doc)
    assert "Oil & Natural Gas Corporation, Oil India" in text and "InterGlobe Aviation" in text and "loss of \u20b91,879 crore" in text


def test_a_beginner_gets_no_unexplained_term():
    text = D.to_text(T.topic(SIMPLY)).split("Sources")[0]
    assert not any(w in text for w in ("basket", "Brent", "margin", "upstream", "Hormuz")) and "Example (made-up figures)" in text


def test_why_shares_moved_is_never_answered_with_a_cause_that_is_not_held():
    doc = T.topic(IT)
    assert first(doc).startswith("FinLit's reports don't give a reason for the move. Most Indian IT shares fell over the year to 20 Dec 2026: 41 of 62")
    text = D.to_text(doc)
    assert "no move for the last three months" in text and "not causes" in text and not D.CAUSAL.search(text)


def test_what_is_not_held_is_said():
    assert "FinLit holds no payout figures for the Embassy Office Parks REIT" in first(T.topic(REIT))
    assert "holds no payout" not in first(T.topic("What is a REIT?"))
    assert "not measured here" in D.to_text(T.topic(SMALL))


def test_paid_figures_stay_out_of_a_free_answer():
    assert "15.16%" in D.to_text(T.topic(SMALL, ALL)) and "15.16%" not in D.to_text(T.topic(SMALL))


def test_a_page_that_lost_its_figure_gives_no_document(monkeypatch):
    whole = T.pack.doc

    def cut(i, view="quick"):
        d = whole(i, view)
        return {**d, "sections": [s for s in d["sections"] if s["key"] != "glance"]} if d else d
    monkeypatch.setattr(T.pack, "doc", cut)
    assert T.topic(CRUDE) is None and T.topic(SMALL) is None


def test_the_words_turn_round_when_the_price_falls(monkeypatch):
    whole = T.pack.doc

    def fell(i, view="quick"):
        d = whole(i, view)
        return {**d, "sections": [{**s, "body_html": s["body_html"].replace("<b>$119.91</b>", "<b>$59.10</b>")} for s in d["sections"]]} if d else d
    monkeypatch.setattr(T.pack, "doc", fell)
    text = D.to_text(T.topic(CRUDE))
    assert "Crude oil is cheaper than a year ago" in text and "Oil producers earn less a barrel" in text and "high price" not in text
    assert "The price came down" in D.to_text(T.topic(SIMPLY))


@pytest.mark.parametrize("q", ["How does crude oil affect this company?", "Should I buy a REIT?", "What was Brent on 8 Dec?", "What is a P/E ratio?", "Which small-cap stocks grew fastest?", "What are the risks for my small-cap shares?", ""])
def test_other_questions_are_left_alone(q):
    assert T.asked(q) is None and T.topic(q) is None


def test_a_follow_up_keeps_the_topic_of_the_chat():
    who, simply = "Which listed companies are most exposed?", "Explain that to me like I am a beginner."
    assert T.carried(who, [CRUDE]) == WHO and T.carried(simply, [who, CRUDE]) == SIMPLY and T.carried(simply, [WHO, CRUDE]) == SIMPLY
    assert T.carried(simply, ["Tell me about Titan", CRUDE]) == simply and T.carried(simply, []) == simply and T.carried(CRUDE, [SMALL]) == CRUDE
    assert T.carried("Which listed companies are most exposed to GST changes?", [CRUDE]) != WHO


async def test_the_one_door_sends_it_without_reading_a_company(monkeypatch):
    async def none(gw, q, limit=2):
        return []
    monkeypatch.setattr(S.companies, "named_in", none)
    assert await S.build(None, CRUDE, "TITAN") == T.topic(CRUDE) and await S.build(None, REIT, levels=ALL) == T.topic(REIT, ALL)


PAID = ("free", "paid")
GST = "What GST changes in the last year affected car and two-wheeler makers, and how?"
OWNERS = "How are mutual funds and foreign investors positioned in Indian banks this year?"
RURAL = "What did FMCG companies say about rural demand in their latest earnings calls?"
SAID = "Rural demand grew ahead of urban for the seventh quarter in a row"


def call(sections, filed="2026-10-30", page_text=SAID + "."):
    return {"filed": filed, "link": "https://example.test/call.pdf", "pages": [page_text], "article": {"sections": sections}}


def test_a_tax_change_is_told_with_its_date_and_the_cut_is_not_named_as_the_cause():
    doc = T.topic(GST, PAID)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "22 Sep 2025" in first(doc) and "fell to 18%" in first(doc)
    assert "How much of this is the tax cut is not held" in text and not D.CAUSAL.search(text)
    assert T.asked("What GST rates apply to cement, cars and two-wheelers today, and what changed in the last year?") != "gst"          # cement's rate is not in it


def test_who_owns_the_banks_stands_on_paid_pages_and_is_never_shown_to_a_free_member():
    doc = T.topic(OWNERS, PAID)
    assert D.validate(doc) == [] and "29.0%" in first(doc) and T.topic(OWNERS, ("free",)) is None


def test_rural_demand_is_the_calls_own_words_only_when_they_stand_on_their_page():
    good = {"demand": [{"page": 1, "quote": SAID}]}
    doc = T.rural({"HINDUNILVR": call(good), "ITC": call({}), "DABUR": call(good, page_text="Something else.")}, ("free",))
    quotes = next(b for b in doc["blocks"] if b["kind"] == "quote")["items"]
    assert D.validate(doc) == [] and [x["text"] for x in quotes] == [SAID] and "Hindustan Unilever spoke of rural demand" in first(doc)
    assert "ITC, Dabur India say nothing" in D.to_text(doc)
    none = T.rural({"ITC": call({})}, ("free",))
    assert D.validate(none) == [] and "nothing to quote" in first(none)
    old = T.rural({"HINDUNILVR": call(good, filed="2025-01-30"), "ITC": call({})}, ("free",))
    assert "Hindustan Unilever" not in D.to_text(old).split("Calls read")[1].split("\n")[0]
    assert T.rural({}, ("free",)) is None and T.topic(RURAL) is None
