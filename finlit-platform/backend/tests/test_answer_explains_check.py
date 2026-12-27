"""P2 (24 Dec 2026): the graders' "explains" check (ask/answershape.report and apply), added to the Answer check's fixed checks for every set
and to the launch smoke records. Report-only until the post-launch train: it is kept with every answer's checks and changes no score and no
problem; with DEDUCT on (the post-launch switch) an answer that does not explain loses 20 points and says why. Every existing check stands."""
from __future__ import annotations

import pathlib

import pytest

from finlit.ask import answershape as A
from test_answer_shape import GOOD, LEAD, Q

TEXT = A.render(GOOD)
DONE = {"engine": "card", "card": "results", "followups": GOOD.followups}


def test_a_shaped_answer_explains():
    assert A.report(TEXT, DONE, Q) == {"ok": True, "missing": []}


def test_a_bare_value_does_not_and_says_why():
    rep = A.report(LEAD, {"engine": "card"}, Q)
    assert rep["ok"] is False and "no 'What it means'" in rep["missing"] and "0 follow-up questions (2 to 3)" in rep["missing"]


def test_the_follow_ups_are_read_from_done_or_its_check():
    assert A.followups_of(DONE) == GOOD.followups
    assert A.followups_of({"check": {"followups": GOOD.followups}}) == GOOD.followups
    assert A.followups_of({"followups": "not a list"}) == [] and A.followups_of(None) == []


@pytest.mark.parametrize("text,done", [
    ("", {"engine": "card"}),
    ("I can't tell you to buy, sell or hold a share.", {"engine": "refusal"}),
    ("FinLit AI can't answer that.", {"engine": "guard"}),
    ("Which Tata company do you mean?", {"engine": "clarify"}),
    ("Hello! Ask about a company.", {"engine": "finlit-data", "kind": "greeting"}),
    ("Your portfolio holds 12 companies.", {"engine": "facts"}),
    ("FinLit's data read for this holds nothing on gold loans; the nearest facts it has follow.\n- x", {"engine": "finlit-data"}),
    ("Here is what FinLit has.", {"engine": "finlit-data", "fallback": "have"}),
    ("A fixed note.", {"check": {"engine": "fixed"}}),
])
def test_fixed_replies_clarify_greetings_and_not_held_replies_are_exempt(text, done):
    assert A.exempt(text, done) and A.report(text, done, Q) is None


def test_report_only_changes_no_score_and_no_note():
    fixed = {"score": 88.0, "notes": ["does not touch: margin"], "advice": False}
    out = A.apply(fixed, LEAD, {"engine": "card"}, Q)
    assert out["score"] == 88.0 and out["notes"] == ["does not touch: margin"] and out["explains"]["ok"] is False
    assert fixed == {"score": 88.0, "notes": ["does not touch: margin"], "advice": False}          # the given result is not changed
    assert A.DEDUCT is False                                                                     # report-only until the post-launch train


def test_with_the_switch_on_an_answer_that_does_not_explain_loses_20(monkeypatch):
    monkeypatch.setattr(A, "DEDUCT", True)
    out = A.apply({"score": 88.0, "notes": ["n"]}, LEAD, {"engine": "card"}, Q)
    assert out["score"] == 68.0 and out["notes"][0] == "n" and out["notes"][1].startswith("does not explain: ")
    assert A.apply({"score": 10.0, "notes": []}, LEAD, {"engine": "card"}, Q)["score"] == 0.0                       # never below 0
    assert A.apply({"score": 88.0, "notes": []}, TEXT, DONE, Q)["score"] == 88.0                                    # explains: no change
    assert A.apply({"score": 88.0, "notes": []}, "No.", {"engine": "refusal"}, Q) == {"score": 88.0, "notes": [], "explains": None}


def test_the_answer_check_and_the_smoke_set_carry_it():
    """Both grading paths of the Answer check (bank / Iris / members, and the fixed set) add it after the own-data check; the smoke set keeps
    it in each record and never as a problem (report-only)."""
    root = pathlib.Path(A.__file__).resolve().parent
    check = (root / "check.py").read_text(encoding="utf-8")
    # B3, 27 Dec 2026: both paths now grade `graded_text`, which is the member's text for a text answer and answershape.doc_text(doc) for an
    # answer sent as a document (so a document is graded on the same points); the call and its place after the own-data check are unchanged
    assert check.count('fixed = answershape.apply(fixed, graded_text, info, question)') == 2
    assert check.index("own_apply(fixed, got[\"text\"]") < check.index('fixed = answershape.apply(fixed, graded_text, info, question)')
    smoke = (root / "smoke.py").read_text(encoding="utf-8")
    assert '"explains": explains(' in smoke


def test_the_smoke_problems_are_unchanged_by_it():
    from finlit.ask import smoke
    row = {"id": "x", "question": Q, "wants": "any", "mentions": ["revenue"]}
    got = {"text": LEAD, "done": {"engine": "finlit-data", "sources": ["get_results"], "check": {"figureCheck": {"figures": 2, "found": 2}}}}
    assert not any("explain" in p for p in smoke.problems(row, got, 1.0, 0, 30.0, None))


def test_a_list_answer_keeps_its_points_under_its_header():
    """B7's list answers (holders, IPOs open, a category's funds): the header is the lead and its points follow it, before the parts."""
    p = A.Parts(lead="Who owns RELIANCE, from its filing for the quarter to Jun 2026 [shareholding filing, Jun 2026]:",
                lead_points=["Promoters: 50.48%", "Foreign institutions: 19.1%"],
                meaning=["Promoters hold just over half the shares."],
                context=["Promoters held 50.39% a year earlier. [shareholding filing, Jun 2025]"],
                followups=["How did foreign institutions' holding change over the year?", "Who are RELIANCE's largest public shareholders?"])
    text = A.render(p)
    assert text.split("\n")[:4] == [p.lead, "- Promoters: 50.48%", "- Foreign institutions: 19.1%", ""]
    back = A.parse(text, p.followups)
    assert back.lead == p.lead and back.lead_points == p.lead_points and back.context == p.context
    assert A.problems(text, p.followups, "Who owns RELIANCE?") == []
    bad = A.Parts(lead=p.lead, lead_points=["You should buy while promoters hold 50.48%"], meaning=p.meaning, context=p.context, followups=p.followups)
    assert any("under the lead reads like advice" in x for x in A.problems(A.render(bad), p.followups, "Who owns RELIANCE?"))
