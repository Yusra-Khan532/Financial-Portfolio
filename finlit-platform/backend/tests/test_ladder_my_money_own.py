"""OWN-AI (the coordinator, 24 Dec 2026, from B7's 623 run): PFT-01 "How big should my emergency fund be, and where should I keep it?" led with
the Emergency Services sector (112 and 108 ambulances). The open search ranked that page first on "emergency", and the relevance gate kept it
(its "funded under the National Health Mission" carries "fund"). A question about the member's own money (my, I, should I) that names no
company, industry or sector is not answered by an industry report's pieces; the same question about the industry still is. The bank's other
cases of the pattern, from the hand-read answers: TRD-21, BNK-16, PFT-10, PRT-10."""
from __future__ import annotations

import pytest

from finlit.ask import ladder
from test_ladder_sections_own import GW

PFT01 = "How big should my emergency fund be, and where should I keep it?"
SECTOR = {"doc": "Emergency Services", "heading": "What this business is",
          "text": "Ambulance, fire, police response and disaster services that answer emergency calls. States run emergency response, often "
                  "through the 112 emergency number and 108 ambulances funded under the National Health Mission.",
          "cite": "FinLit Learn: Emergency Services › What this business is · 22 Dec 2026",
          "link": "/learn/sectors/utilities/other-utilities/emergency-services#what"}
FUND = {"doc": "Emergency fund", "heading": "How big should it be?",
        "text": "An emergency fund is commonly sized at three to six months of essential spending, kept where it can be reached quickly.",
        "cite": "FinLit Learn: Emergency fund › How big should it be? · 24 Dec 2026", "link": "/learn/concepts/emergency-fund#size"}


@pytest.mark.parametrize("q", [PFT01, "How much of my capital should I risk on one trade?", "Is my bank deposit insured, and up to how much?",
                               "How much term life cover do I need?", "What is my portfolio's XIRR, given these dated cash flows?"])
def test_a_question_about_the_members_own_money_is_not_answered_by_an_industry_report(q):
    assert ladder.my_money(q)
    assert ladder.relevant([SECTOR], q) == [] or q != PFT01        # PFT-01: the sector piece passes the word gate without the rule


@pytest.mark.parametrize("q", ["Which emergency services companies are listed in India?", "How big is India's life insurance industry?",
                               "Which banks have the most deposits?", "What is the emergency services sector?",
                               "Should I compare the listed paint makers by their revenue?"])
def test_a_question_about_an_industry_or_its_companies_still_reads_its_report(q):
    assert not ladder.my_money(q)


def test_the_sector_piece_still_answers_the_sector_question_and_a_written_for_one_is_kept():
    assert ladder.relevant([SECTOR], "Which emergency services companies are listed in India?") == [SECTOR]
    mine = dict(SECTOR, heading=PFT01)
    assert ladder.relevant([mine], PFT01) == [mine]                 # a FAQ written for the very question is never dropped


async def test_pft01_does_not_lead_with_the_emergency_services_sector():
    got = await ladder.no_model(GW({}, [SECTOR]), PFT01, intro=ladder.DATA_INTRO_NO_MODEL)
    assert "Ambulance" not in got["text"] and "112" not in got["text"], got["text"][:600]
    got = await ladder.no_model(GW({}, [SECTOR, FUND]), PFT01, intro=ladder.DATA_INTRO_NO_MODEL)
    text = got["text"]
    assert "three to six months of essential spending" in text and "Ambulance" not in text, text[:600]


async def test_the_sector_question_still_gets_the_sector():
    got = await ladder.no_model(GW({}, [SECTOR]), "Which emergency services companies are listed in India?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert "Ambulance, fire, police response" in got["text"], got["text"][:600]
