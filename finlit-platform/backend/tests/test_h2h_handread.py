"""The coordinator's decision (22 Dec 2026, 04:10Z): every head-to-head report carries a 20-answer hand-read sample and its agreement with the
grader, so a drifting grader shows. The sample is fixed by prompt (the same 20 prompts each run), a person's verdict is kept on the answer it was
given for (checks.hand), and the report gives how many were read, how many agree and which do not. Nothing read: "not measured", never a rate."""
import asyncio

import pytest

from finlit.ask import bankcheck, check, irischeck, scorecard as SC
from test_ask import enable
from test_ask_566 import ByQuestion, pg
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401


def _answers(n=30):
    rows = irischeck.rows()[:n]
    return [{"qid": r["id"], "question": r["question"], "answer": f"answer {r['id']}", "score": 50, "checks": {"verdict": "partial"}} for r in rows]


def test_the_sample_is_twenty_answered_prompts_the_same_each_run():
    a = _answers()
    h = irischeck.handread(a)
    assert len(h["sample"]) == irischeck.HAND_SAMPLE == 20 and len(set(h["sample"])) == 20
    assert irischeck.handread(list(reversed(a)))["sample"] == h["sample"]                         # fixed by prompt, not by order
    a[0]["answer"], a[1]["error"] = "", "timeout"
    assert a[0]["qid"] not in irischeck.handread(a)["sample"] and a[1]["qid"] not in irischeck.handread(a)["sample"]   # only answered prompts


def test_nothing_read_is_not_measured_and_reads_give_the_agreement():
    a = _answers()
    h = irischeck.handread(a)
    assert (h["read"], h["agree"], h["rate"]) == (0, 0, None)
    s = h["sample"]
    by = {x["qid"]: x for x in a}
    for q in s[:4]:
        by[q]["checks"]["hand"] = {"verdict": "partial"}
    by[s[4]]["checks"]["hand"] = {"verdict": "fail"}
    h = irischeck.handread(a)
    assert (h["read"], h["agree"], h["rate"], h["local"]) == (5, 4, 80.0, 0) and h["disagree"] == [{"qid": s[4], "grader": "partial", "hand": "fail"}]
    by[s[0]]["checks"]["hand"]["source"] = "local"
    assert irischeck.handread(a)["local"] == 1
    h = irischeck.handread(a)
    assert irischeck.breakdown(a)["handRead"] == h
    out = next(x for x in a if x["qid"] not in s)
    out["checks"]["hand"] = {"verdict": "fail"}
    assert irischeck.handread(a)["read"] == 5                                                        # a read outside the sample is not counted


def test_the_scorecard_says_how_far_the_grader_agrees_or_that_it_is_not_measured():
    base = irischeck.data()["baseline"]
    pub = {"run": {"id": 9, "asked": 26, "finishedAt": "2026-12-22T05:00:00"}, "set": {"prompts": 26},
           "totals": {"now": {"pass": 1, "partial": 1, "fail": 0}, "bank": {}, "m6": {}, "handRead": {"size": 20, "sample": ["Q1"] * 20, "read": 0,
                                                                                                         "agree": 0, "rate": None, "disagree": []}}}
    lines = SC.h2h_row(pub, base)["lines"]
    assert "Hand-read check: none of the 20 sampled answers read yet, so the grader's agreement is not measured for this run." in lines
    pub["totals"]["handRead"].update(read=20, agree=17, rate=85.0)
    assert "Hand-read check: the grader agrees with a person on 17 of 20 sampled answers (85.0%)." in SC.h2h_row(pub, base)["lines"]
    pub["totals"]["handRead"]["local"] = 20
    assert ("Hand-read check: the grader agrees with a person on 17 of 20 sampled answers (85.0%); 20 of the reads are local (a test database "
            "before the live run)." in SC.h2h_row(pub, base)["lines"])
    pub["totals"]["handRead"]["local"] = 0
    assert not any("answer card" in l for l in SC.h2h_row(pub, base)["lines"])                    # no card answers: no line
    pub["totals"]["cards"] = {"now": 1, "bank": 2, "m6": 0}
    assert ("3 of the answers were given by an answer card (FinLit's documents and data, no model), as a member gets them."
            in SC.h2h_row(pub, base)["lines"])


@pg
async def test_an_administrator_keeps_a_hand_verdict_on_the_answer(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)

    async def fake_grade(st, grader, model, row, answer):
        return {"rules": 5, "dated": 5, "direct": 5, "clear": 5, "why": "fine", "grader": grader, "model": model}
    monkeypatch.setattr(bankcheck, "grade", fake_grade)
    enable(app, ByQuestion({"Reliance": "Reliance's EPS CAGR from FY21 to FY26 is 9.4% [annual reports].", "Bajaj": "Not disclosed."}))
    a = await admin_with_mfa(app, "hand-admin@example.com")
    run_id = (await a.post("/api/admin/ask-check", json={"style": "v1", "qset": "iris", "only": ["Q5", "S10"]})).json()["id"]
    for _ in range(100):
        got = (await a.get(f"/api/admin/ask-check/{run_id}")).json()
        if got["run"]["status"] != "running":
            break
        await asyncio.sleep(0.1)
    r = await a.post(f"/api/admin/ask-check/{run_id}/hand", json={"qid": "Q5", "verdict": "fail"})
    assert r.status_code == 200 and r.json() == {"id": run_id, "qid": "Q5", "hand": "fail", "source": "console"}
    r = await a.post(f"/api/admin/ask-check/{run_id}/hand", json={"qid": "S10", "verdict": "partial", "source": "local"})
    assert r.json()["source"] == "local"
    assert (await a.post(f"/api/admin/ask-check/{run_id}/hand", json={"qid": "Q5", "verdict": "great"})).status_code == 422
    assert (await a.post(f"/api/admin/ask-check/{run_id}/hand", json={"qid": "NOPE", "verdict": "pass"})).status_code == 404
    got = (await a.get(f"/api/admin/ask-check/{run_id}")).json()
    by = {x["qid"]: x for x in got["answers"]}
    assert by["Q5"]["checks"]["hand"]["verdict"] == "fail" and by["Q5"]["checks"]["verdict"] == "pass"       # the grader's own verdict is kept
    assert got["iris"]["handRead"]["read"] == 2 and got["iris"]["handRead"]["local"] == 1
