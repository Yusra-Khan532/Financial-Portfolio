"""OWN-AI's case (24 Dec 2026, the coordinator's routing of PFT-01): "How big should my emergency fund be, and where should I keep it?" was
answered from the Emergency Services industry report and graded a PASS on its form alone (a figure, a date, a source: about 78). The word
tests cannot tell it from a real answer (real answers in the hand-read set score as low on on_topic, and 24 of them score 0 on direct_of),
but its shape can: a question about the member's own money (I, my, me) answered only from industry-report pages. In the hand-read set that
shape is exactly the five off-subject answers (TRD-21, BNK-16, PFT-01, PFT-10, PRT-10) and no real one; in the 623 bank it turns three false
passes (PFT-01, CUR-14, BNK-16) into fails and leaves the honest gaps as they are. It is graded a fail, as an answer off the question's
subject already is."""
import json
from pathlib import Path

import pytest

from finlit.ask import irischeck

ROWS = json.loads((Path(__file__).parent / "fixtures" / "ontopic_real_answers.json").read_text(encoding="utf-8"))["rows"]
FIXED = {"score": 100.0, "advice": False, "own": {"ok": True}}


def _verdict(r):
    return irischeck.verdict(90.0, FIXED, True, r["answer"], r["question"])


@pytest.mark.parametrize("rid", ["TRD-21", "BNK-16", "PFT-01", "PFT-10", "PRT-10"])
def test_a_my_money_question_answered_only_from_industry_reports_is_not_a_pass(rid):
    r = next(x for x in ROWS if x["id"] == rid)
    assert _verdict(r) == "fail", rid


def test_no_real_answer_in_the_hand_read_set_changes():
    for r in (x for x in ROWS if x["label"] == "show"):
        assert not irischeck.my_money_off_subject(r["question"], r["answer"]), r["id"]


def test_the_shape_needs_both_the_members_own_money_and_only_industry_pages():
    q = "How big should my emergency fund be?"
    industry = "- Emergency services ... (FinLit Learn: Emergency Services › What this business is · 24 Dec 2026, finlitventures.com/learn/sectors/utilities/x#what)"
    personal = "- Keep six months of expenses ... (FinLit Learn: Emergency fund › What it is · 24 Dec 2026, finlitventures.com/learn/personal-finance/emergency-fund#what)"
    assert irischeck.my_money_off_subject(q, industry)
    assert not irischeck.my_money_off_subject(q, industry + "\n" + personal)             # a page on the member's own money is cited
    assert not irischeck.my_money_off_subject("How big is the emergency services industry?", industry)   # not about the member's money
    assert not irischeck.my_money_off_subject(q, "- No link here.")                       # nothing cited: other rules judge it
