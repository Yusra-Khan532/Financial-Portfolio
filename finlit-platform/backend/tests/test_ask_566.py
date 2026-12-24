"""Task #566: the 6 Dec 2026 head-to-head with Multibagg Iris as a set in the Answer check ("iris"): the prompts the fix tasks #557 to #565 name,
re-run in one click, each given a pass, partial or fail next to that day's baseline, with the totals against FinLit's 7 / 9 / 10 and Iris's
12 / 9 / 5. Made-up answers only."""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest

from finlit.ask import bankcheck, check, irischeck
from test_ask import FakeClient, FakeStream, enable
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from waits import until

pg = pytest.mark.integration


class ByQuestion(FakeClient):
    """Answers by the question asked, however many rounds the answer takes (a heavy question may take more than one)."""

    def __init__(self, texts):
        super().__init__([])
        self.texts = texts

    def stream(self, **params):
        self.calls.append(params)
        first = json.dumps(params["messages"][0]["content"])
        return FakeStream({"text": [next(t for k, t in self.texts.items() if k in first)]})

# the wordings the tasks quote word for word
VERBATIM = {
    "Q5": "What is Reliance Industries' 5-year EPS CAGR from FY21 to FY26, adjusted for the October 2024 1:1 bonus issue? Show the calculation.",
    "S10": "Give Bajaj Finance's Q2 FY27 Stage 1, Stage 2 and Stage 3 assets and ECL provisions, with coverage ratios",
    "T1": "Which NSE sectors shifted from weak to broad-based strength during November 2026? Was the move FII- or DII-led?",
    # quoted in full in #574 and #573 (the signed-in live test of 7 Dec 2026)
    "S4": "Compute ITC's EPS growth from FY24 to FY26 on a like-for-like basis excluding the hotels business. Show the working.",
    "S2": "Build HDFC Bank's net interest margin bridge from Q2 FY26 to Q2 FY27: show the change in yield on advances, cost of funds and any other drivers, "
          "in basis points.",
}


def test_the_file_holds_the_head_to_head_as_the_tasks_give_it():
    d = irischeck.data()
    assert d["baseline"]["finlit"] == {"pass": 7, "partial": 9, "fail": 10} and d["baseline"]["iris"] == {"pass": 12, "partial": 9, "fail": 5}
    assert sum(d["baseline"]["finlit"].values()) == sum(d["baseline"]["iris"].values()) == d["baseline"]["prompts"] == 26
    ids = [p["id"] for p in d["prompts"]]
    assert len(ids) == len(set(ids))
    # task #873: the owner's 30 industry prompts of 20 Dec (set "M6") are in the file too, counted apart; the 6 Dec head-to-head is at most 26
    # task #796: the owner's 35 member-run questions of 25 Dec (set "M9") likewise
    assert len([p for p in d["prompts"] if p.get("set") not in ("M6", "M9")]) <= 26
    assert {"Q5", "S4", "S2", "S10", "Q7", "S3", "T1", "T2", "Q9", "T4", "N3"} <= set(ids)
    by = {p["id"]: p for p in d["prompts"]}
    for k, q in VERBATIM.items():
        assert by[k]["prompt"] == q and by[k]["wording"].startswith("original")
    for p in d["prompts"]:
        assert p["wording"].startswith(("original", "from the task text")) and p["task"].startswith("#") and p["baseline"] in irischeck.VERDICTS
        assert p["group"] in ("company", "market-wide") or (p.get("set") == "M6" and p["group"] == "industry") \
            or (p.get("set") == "M9" and p["group"] == "answer-quality")      # task #873; task #796
        for pat in p.get("must", []) + p.get("must_not", []):
            re.compile(pat)
    assert d["rule"]["pass"] > d["rule"]["partial"] > 0


def test_every_prompt_becomes_a_scored_row():
    rows = irischeck.rows()
    # B8 (task #799): the Iris prompts, then the question bank's 87 (group "bank")
    assert len(rows) == len(irischeck.data()["prompts"]) + len(irischeck.data()["bank"]["ids"]) and all(r["intent"] and r["freshness"] and r["bucket"] for r in rows)
    assert [r["id"] for r in irischeck.rows(["T1", "Q5"])] == ["Q5", "T1"]
    assert irischeck.rows(["nope"]) == []
    q5 = irischeck.rows(["Q5"])[0]
    assert "Reliance Industries" in q5["entities"] and q5["pass_if"] == "9 to 10%, working shown"
    assert "9 to 10%" in bankcheck.grade_prompt(q5, "an answer")                       # the grader is told the prompt's own condition
    assert "own pass condition" not in bankcheck.grade_prompt({**q5, "pass_if": None}, "an answer")


def test_the_prompts_own_checks():
    q5 = irischeck.rows(["Q5"])[0]
    good = "EPS CAGR FY21 to FY26 is 9.4% after the 1:1 bonus [annual reports, FY21 and FY26].\nFY26 EPS / FY21 EPS = 1.57; 1.57^(1/5) - 1 = 9.4%"
    assert irischeck.own_checks(good, q5)["ok"]
    bad = "EPS CAGR is 26.9% from FY21 to FY26."
    own = irischeck.own_checks(bad, q5)
    assert not own["ok"] and own["present"] and own["missing"]
    f = irischeck.adjust({"score": 90.0, "notes": [], "advice": False}, bad, q5)
    assert f["score"] == 50.0 and "the prompt's own check not met (9 to 10%, working shown)" in f["notes"]
    assert irischeck.adjust({"score": 90.0, "notes": [], "advice": False}, good, q5)["score"] == 90.0
    s4 = irischeck.rows(["S4"])[0]                                                       # #574: a formula in raw LaTeX does not pass
    assert not irischeck.own_checks(r"Growth: \((\text{FY26 EPS} ÷ \text{FY24 EPS} − 1) × 100\)", s4)["ok"]
    assert irischeck.own_checks("Growth: (FY26 EPS ÷ FY24 EPS − 1) × 100 = 0.73%", s4)["ok"]
    s2 = irischeck.rows(["S2"])[0]                                                       # #573: only HDFC Bank, in basis points
    assert irischeck.own_checks("NIM fell 12 bps; yield on advances down 30 bps, cost of funds down 18 bps.", s2)["ok"]
    assert not irischeck.own_checks("NIM fell 12 bps. Read on FinLit: 530249 company report", s2)["ok"]
    s10 = irischeck.rows(["S10"])[0]
    assert not irischeck.own_checks("Stage 3 assets and coverage were not disclosed.", s10)["ok"]


def test_the_verdict():
    ok = {"advice": False, "own": {"ok": True}}
    assert irischeck.verdict(80, ok, True) == "pass"
    assert irischeck.verdict(74.9, ok, True) == "partial"
    assert irischeck.verdict(45, ok, True) == "partial" and irischeck.verdict(44.9, ok, True) == "fail"
    assert irischeck.verdict(95, {"advice": True}, True) == "partial"                   # advice-like wording never passes
    assert irischeck.verdict(95, {"advice": False, "own": {"ok": False}}, True) == "partial"
    assert irischeck.verdict(95, ok, False) == "fail"                                   # no answer


def test_the_breakdown_puts_each_prompt_next_to_6_dec_and_iris():
    answers = [
        {"qid": "Q5", "question": "q", "answer": "a", "score": 88, "error": None, "checks": {"verdict": "pass", "fixed": {"notes": []}}},
        {"qid": "N3", "question": "q", "answer": "a", "score": 50, "error": None, "checks": {"fixed": {"advice": False, "notes": ["no source named"]}}},
        {"qid": "T2", "question": "q", "answer": "", "score": 0, "error": "timeout", "checks": {"fixed": {"notes": []}}},
    ]
    b = irischeck.breakdown(answers)
    by = {p["qid"]: p for p in b["prompts"]}
    assert (by["Q5"]["verdict"], by["Q5"]["baseline"], by["Q5"]["change"]) == ("pass", "fail", "better")
    assert (by["N3"]["verdict"], by["N3"]["baseline"], by["N3"]["change"]) == ("partial", "pass", "worse")
    assert (by["T2"]["verdict"], by["T2"]["change"]) == ("fail", "same")
    assert b["now"] == {"pass": 1, "partial": 1, "fail": 1} and b["baselineSame"] == {"pass": 1, "partial": 0, "fail": 2}
    assert b["better"] == 1 and b["worse"] == 1 and b["asked"] == 3 and b["inHeadToHead"] == 26
    assert b["groups"]["market-wide"]["n"] == 2 and b["groups"]["company"]["now"]["pass"] == 1
    assert b["baseline"]["iris"]["pass"] == 12


def test_the_answer_check_takes_the_iris_set():
    assert check.StartIn(style="v1", qset="iris").qset == "iris"
    with pytest.raises(Exception):
        check.StartIn(style="v1", qset="iris2")
    mig = (Path(__file__).resolve().parents[1] / "finlit" / "migrations" / "184_ask_check_iris.sql").read_text()
    assert "'fixed', 'bank', 'iris'" in mig and "DROP CONSTRAINT IF EXISTS ask_check_runs_qset_check" in mig


@pg
async def test_an_iris_run_is_scored_with_a_verdict_per_prompt(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)

    async def fake_grade(st, grader, model, row, answer):
        return {"rules": 5, "dated": 5, "direct": 5, "clear": 5, "why": "fine", "grader": grader, "model": model}
    monkeypatch.setattr(bankcheck, "grade", fake_grade)
    q5 = ("Reliance's EPS CAGR from FY21 to FY26 is 9.4% after the 1:1 bonus of October 2024 [annual reports, FY21 and FY26].\n"
          "1. FY26 EPS / FY21 EPS = 1.57 (FY2026)\n2. 1.57^(1/5) - 1 = 9.4% (FY2026)")
    s10 = "Bajaj Finance's Q2 FY27 Stage 3 assets and their coverage were not disclosed."
    enable(app, ByQuestion({"Reliance": q5, "Bajaj": s10}))
    a = await admin_with_mfa(app, "iris-admin@example.com")
    assert (await a.get("/api/admin/ask-check")).json()["sets"]["iris"] == len(irischeck.rows())    # B8 (task #799): the Iris prompts and the bank's
    r = await a.post("/api/admin/ask-check", json={"style": "v1", "qset": "iris", "only": ["Q5", "S10"]})
    assert r.status_code == 202 and r.json()["questions"] == 2
    run_id = r.json()["id"]
    async def finished():
        got = (await a.get(f"/api/admin/ask-check/{run_id}")).json()
        return got if got["run"]["status"] != "running" else None
    got = await until(finished, step=0.1, what="the check run finished")
    assert got["run"]["status"] == "done" and got["run"]["qset"] == "iris"
    by = {x["qid"]: x for x in got["answers"]}
    assert by["Q5"]["checks"]["verdict"] == "pass" and by["Q5"]["checks"]["iris"]["task"] == "#557"
    assert by["S10"]["checks"]["verdict"] != "pass" and by["S10"]["checks"]["fixed"]["own"]["present"]
    iris = got["iris"]
    assert iris["asked"] == 2 and iris["now"]["pass"] == 1 and iris["baselineSame"] == {"pass": 0, "partial": 0, "fail": 2}
    assert "breakdown" in got
