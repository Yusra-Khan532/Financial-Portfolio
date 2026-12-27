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
REIT = "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?"
ALL = ("free", "paid")


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("levels", [("free",), ALL])
@pytest.mark.parametrize("q", [CRUDE, WHO, SIMPLY, SMALL, REIT])
def test_every_topic_is_sound_and_each_figure_stands_on_a_page_open_to_the_member(q, levels):
    doc = T.topic(q, levels)
    assert D.validate(doc) == [] and doc["private"] is False
    src = {s["id"]: s for s in block(doc, "sources")["items"]}
    assert all(s["date"] and s["link"].startswith("/learn/") for s in src.values())
    held = {}
    for i, _ in T.pack.keys():
        d = T.pack.doc(i, "quick")
        if d and d["path"] in {s["link"] for s in src.values()}:
            held[d["path"]] = T._text(" ".join(s["body_html"] for s in d["sections"] if s["access"] in levels))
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
