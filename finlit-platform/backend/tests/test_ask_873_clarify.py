"""Task #873 (the coordinator's decision, 23 Dec 2026): in the head-to-head, a served "which company do you mean?" is the right answer to a prompt
that points at a company, fund or IPO ("this stock") but names none, so it scores pass; to a prompt that is anchored (it names a company, or does
not point at one at all), a clarify is a non-answer and scores fail.

"No anchor" is decided from the prompt by the serve path's own rule, ask/clarify.unanchored (B7, #2348), with no page and no history (the
head-to-head has neither), and with the prompt's own named entities (qbank.entities_of, kept on each row) standing in for the companies the serve
path finds in it. A clarify is recognised by its engine ("clarify" in the answer's done event), never by its wording."""
from __future__ import annotations

from finlit.ask import irischeck, qbank

ROWS = {r["id"]: r for r in irischeck.rows()}
CLARIFY = ("Which company do you mean? The question says \"this stock\" but names none, and it was not asked from the company's page. Name the "
           "company in the question, or ask it from the company's page on FinLit, and FinLit AI will answer from its data.")
FIXED = {"score": 100.0, "notes": [], "advice": False}


def _v(question, engine, named=None, score=40.0):
    return irischeck.verdict(score, FIXED, True, CLARIFY, question, engine=engine, named=named)


def test_a_clarify_to_an_unanchored_prompt_passes():
    for qid in ("COM-31", "MFD-10", "NEW-17"):            # the three the serve path asks back (B7, #2348)
        row = ROWS[qid]
        assert row["entities"] == [] and irischeck.clarify_is_right(row["question"], row["entities"]), qid
        assert _v(row["question"], "clarify", row["entities"]) == "pass", qid


def test_a_clarify_to_an_anchored_prompt_fails():
    named = "Have FIIs or mutual funds been buying or selling this stock, Infosys?"         # names its company: answered, never asked back
    assert qbank.entities_of(named) and not irischeck.clarify_is_right(named, qbank.entities_of(named))
    assert _v(named, "clarify", qbank.entities_of(named)) == "fail"
    # COM-10 and BNK-10 left this list on the coordinator's ruling (27 Dec 2026, A1): a question about one unnamed company must ask which
    # one ("the company's", "the bank's"); that was always the rule for "this company"
    for qid in ("M6-01",):                                  # no company pointed at at all: nothing to ask back
        row = ROWS[qid]
        assert not irischeck.clarify_is_right(row["question"], row["entities"]), qid
        assert _v(row["question"], "clarify", row["entities"]) == "fail", qid


def test_the_rule_is_the_serve_paths_on_the_whole_set():
    flagged = sorted(qid for qid, r in ROWS.items() if irischeck.clarify_is_right(r["question"], r["entities"]))
    # B7's count on iris_h2h.json; MFD-17 ("Is there an exit load, and when does it end?") joins by the coordinator's ruling of 27 Dec 2026;
    # BNK-10, COM-10, COM-17 and DEA-10 ("the bank's", "the company's", "this merger") join by the coordinator's A1 ruling the same day
    assert flagged == ["BNK-10", "COM-10", "COM-17", "COM-31", "DEA-10", "EST-03", "EST-10", "MFD-10", "MFD-17", "NEW-17"]


def test_only_the_clarify_engine_is_judged_this_way():
    q = ROWS["COM-31"]["question"]
    assert _v(q, "data", []) != "pass"                     # the same text from another rung is graded as before (40 is a fail)
    assert irischeck.verdict(40.0, FIXED, True, CLARIFY, q) == _v(q, None, [])          # no engine given: unchanged


def test_a_kept_clarify_is_graded_again_the_same_way():
    for qid, want in (("COM-31", "pass"), ("M6-01", "fail")):
        row = ROWS[qid]
        a = {"qid": qid, "question": row["question"], "answer": CLARIFY, "score": 40.0, "error": None,
             "checks": {"verdict": "fail", "engine": "clarify", "fixed": {"score": 40.0, "notes": []}}}
        assert irischeck.regrade(a, row)["verdict"] == want, qid
