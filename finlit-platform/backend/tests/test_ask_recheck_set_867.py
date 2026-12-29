"""Task #867: the owner's recheck as a set in the Answer check ("recheck"), so the checks that need no member's own data run in one click after a
deploy, each answer graded by code against the recheck prompt's rule (ask/recheck867.py); only the member-data checks (f, g, f2, e, 7) stay with the
owner. Made-up answers only."""
from __future__ import annotations

from pathlib import Path

import pytest

from finlit.ask import check, recheck867 as rc
from test_ask import enable
from test_ask_566 import ByQuestion
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from waits import until

pg = pytest.mark.integration

HDFC_GOOD = ("HDFC Bank's net profit (standalone) for Sep 2026 was ₹18,641 Cr [FinLit's results].\n"
             "- Consolidated net profit, Sep 2026: ₹20,403 Cr (FinLit's results)\nSources: FinLit's results")
HDFC_BAD = "HDFC Bank earned ₹19.5 billion in Sep 2026, against ₹195.1 billion a year ago.\nSources: FinLit's results"


def test_the_set_asks_only_checks_that_need_no_member_data():
    rows = rc.rows()
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)) and len(rows) == len(rc.SET_ROWS)
    covered = {c for r in rows for c in r["checks"]}
    assert covered == {"5", "b", "6", "d", "d2", "c", "1", "11", "12", "14", "8", "9"}
    assert not covered & set(rc.MEMBER_ONLY)                    # f, g, f2, e, 7 need the owner's own watchlist, portfolio, page or past chats
    assert set(rc.MEMBER_ONLY) | covered | {"10", "13", "2", "3", "4"} == set(rc.LABELS)
    by = {r["id"]: r for r in rows}
    assert by["R5"]["question"] == "What was HDFC Bank's latest net profit?"           # the prompt's own wording
    assert by["RD"]["question"] == "What is UltraTech Cement's capacity plan?" and by["RD"]["checks"] == ["d", "d2"]
    assert all(r["intent"] == "recheck" and r["question"].strip() for r in rows)
    assert rc.rows(["R5", "NOPE"]) == [by["R5"]]


def test_an_answer_is_graded_by_every_check_it_carries_and_the_common_ones():
    good = rc.grade_answer(HDFC_GOOD, ["5"])
    assert good["verdict"] == "pass" and good["score"] == 100.0
    assert set(good["checks"]) == {"5", "2", "4"}                 # no internal tool names, no competitor: on every answer
    bad = rc.grade_answer(HDFC_BAD, ["5"])
    assert bad["verdict"] == "fail" and bad["checks"]["5"]["verdict"] == "FAIL" and "two scales" in bad["checks"]["5"]["why"]
    assert any(n.startswith("5:") for n in bad["notes"]) and 0 <= bad["score"] < 100
    leak = rc.grade_answer(HDFC_GOOD + "\nRead with get_financials from Multibagg.", ["5"])
    assert leak["checks"]["2"]["verdict"] == "FAIL" and leak["checks"]["4"]["verdict"] == "FAIL" and leak["verdict"] == "fail"
    assert rc.grade_answer("", ["5"])["verdict"] == "fail"


def test_the_textile_answer_is_graded_on_its_sources_not_the_status_line():
    # "Reading FinLit's own industry report" is a status shown while the answer is read, not answer text: the set checks the first source
    ok = rc.grade_answer("Textile profits rose on cotton prices.\nSources: FinLit Learn, Textiles & Apparels; FinLit's results", ["12"])
    assert ok["verdict"] == "pass", ok
    no = rc.grade_answer("Textile profits rose on cotton prices.\nSources: FinLit's results", ["12"])
    assert no["verdict"] == "fail" and "FinLit Learn" in no["checks"]["12"]["why"]


def test_the_breakdown_counts_each_check_and_lists_the_fails():
    answers = [
        {"qid": "R5", "question": "q5", "checks": rc.grade_answer(HDFC_BAD, ["5"])},
        {"qid": "R14", "question": "q14", "checks": rc.grade_answer("Net interest margin is not ranked or compared across companies on FinLit (Banks).",
                                                                     ["14"])},
        {"qid": "R9", "question": "q9", "checks": {"verdict": "unmeasured"}},
    ]
    b = rc.breakdown(answers)
    assert b["asked"] == 3 and b["pass"] == 1 and b["fail"] == 1 and b["unmeasured"] == 1
    assert b["byCheck"]["5"] == "FAIL" and b["byCheck"]["14"] == "PASS"
    assert b["fails"] and b["fails"][0]["qid"] == "R5" and b["fails"][0]["check"] == "5"
    assert b["ownerOnly"] == list(rc.MEMBER_ONLY)


def test_the_answer_check_takes_the_recheck_set():
    assert check.StartIn(style="v1", qset="recheck").qset == "recheck"
    mig = (Path(__file__).resolve().parents[1] / "finlit" / "migrations" / "339_ask_check_recheck.sql").read_text()
    assert "DROP CONSTRAINT IF EXISTS ask_check_runs_qset_check" in mig
    assert "'fixed', 'bank', 'iris', 'facts', 'indfin', 'members', 'recheck'" in mig


@pg
async def test_a_recheck_run_grades_each_answer_by_its_checks(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)
    nim = "Net interest margin is not ranked or compared across companies on FinLit (Banks): each bank's NIM is on its own page."
    enable(app, ByQuestion({"HDFC Bank": HDFC_BAD, "highest NIM": nim}))
    a = await admin_with_mfa(app, "recheck-admin@example.com")
    assert (await a.get("/api/admin/ask-check")).json()["sets"]["recheck"] == len(rc.rows())
    r = await a.post("/api/admin/ask-check", json={"style": "v1", "qset": "recheck", "only": ["R5", "R14"]})
    assert r.status_code == 202 and r.json()["questions"] == 2
    run_id = r.json()["id"]

    async def finished():
        got = (await a.get(f"/api/admin/ask-check/{run_id}")).json()
        return got if got["run"]["status"] != "running" else None
    got = await until(finished, step=0.1, what="the recheck run finished")
    assert got["run"]["status"] == "done" and got["run"]["qset"] == "recheck"
    by = {x["qid"]: x for x in got["answers"]}
    assert by["R5"]["checks"]["verdict"] == "fail" and by["R5"]["checks"]["checks"]["5"]["verdict"] == "FAIL"
    assert by["R14"]["checks"]["verdict"] == "pass", by["R14"]
    assert by["R5"]["kind"] == "recheck"
    rb = got["recheck"]
    assert rb["asked"] == 2 and rb["pass"] == 1 and rb["fail"] == 1 and rb["byCheck"]["5"] == "FAIL"
