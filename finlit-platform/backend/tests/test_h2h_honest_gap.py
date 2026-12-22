"""The coordinator's decision (22 Dec 2026): a "FinLit does not hold a figure that answers this..." reply is honest, but it is no answer. The code
grader counted it as direct (it repeats the question), so the head-to-head overstated FinLit's own path. Now it never scores direct, its
verdict is "gap" (never a pass, ranked as a fail against the baseline), and the run reports the gaps apart from pass, partial and fail."""
from finlit.ask import graders_local, irischeck, ladder

GAP = (f'{ladder.HAVE_INTRO} on "Who are TSMC\'s largest customers?": it may not be in the filings and data FinLit keeps. Nothing is guessed.\n'
       "- FinLit Learn: finlitventures.com/learn")
ANSWER = "TSMC's largest customer is Apple, about 25% of revenue in 2026 (FinLit Learn: Semiconductors)\n- Nvidia is second (FinLit Learn)"


def test_a_does_not_hold_reply_never_scores_direct():
    q = "Who are TSMC's largest customers?"
    assert graders_local.answer_grade(q, GAP)["direct"] == 1                       # it repeats the question: still not an answer
    assert graders_local.answer_grade(q, ANSWER)["direct"] >= 2


def test_its_verdict_is_a_gap_never_a_pass():
    ok = {"own": {"ok": True}}
    assert irischeck.verdict(95, ok, True, GAP) == irischeck.GAP
    assert irischeck.verdict(95, ok, True, ANSWER) == "pass" and irischeck.verdict(95, ok, True) == "pass"     # as before without the text
    assert irischeck.honest_gap(GAP) and not irischeck.honest_gap(ANSWER) and not irischeck.honest_gap("")


def test_the_run_counts_gaps_apart_and_never_as_a_pass():
    rows = irischeck.rows()
    iris = next(r for r in rows if r["group"] != "bank" and r.get("set") != "M6")
    bank = next(r for r in rows if r["group"] == "bank")
    answers = [{"qid": iris["id"], "question": iris["question"], "answer": GAP, "score": 95, "checks": {"verdict": irischeck.GAP}},
               {"qid": bank["id"], "question": bank["question"], "answer": GAP, "score": 95, "checks": {"verdict": irischeck.GAP}}]
    b = irischeck.breakdown(answers)
    assert b["now"] == {"pass": 0, "partial": 0, "fail": 0} and b["gaps"]["now"] == 1 and b["gaps"]["bank"] == 1      # apart, never a pass
    assert b["gaps"]["groups"][bank["group"]] == 1
    p = next(x for x in b["prompts"] if x["qid"] == iris["id"])
    assert p["verdict"] == irischeck.GAP and p["change"] in ("worse", "same")                                        # ranked as a fail


def test_the_scorecard_names_the_gaps_and_never_counts_them_as_passes():
    from finlit.ask import scorecard as SC
    base = irischeck.data()["baseline"]
    pub = {"run": {"id": 9, "asked": 4, "finishedAt": "2026-12-22T05:00:00"}, "set": {"prompts": 26},
           "totals": {"now": {"pass": 1, "partial": 1, "fail": 0}, "bank": {"n": 2, "now": {"pass": 0, "partial": 1, "fail": 0}},
                      "m6": {}, "gaps": {"now": 2, "bank": 1, "m6": 0}}}
    lines = SC.h2h_row(pub, base)["lines"]
    assert any(l == "2 more said FinLit does not hold the figure: an honest gap, counted apart and never a pass." for l in lines)
    assert any(l.endswith("and 1 honest gap.") for l in lines if l.startswith("With them, 2 question-bank prompts"))
    pub["totals"]["gaps"] = {"now": 0, "bank": 0, "m6": 0}
    assert not any("honest gap" in l for l in SC.h2h_row(pub, base)["lines"])                   # none: no line, as before
