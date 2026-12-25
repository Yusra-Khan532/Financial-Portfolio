"""Task #867: the scorecard's 13th row, "Owner recheck": the newest run of the Answer check's set "recheck" (ask/recheck867.py), so a check that
fails after a deploy shows on Console > FinLit AI without opening the run. Met when every check of a whole run passes; the checks only the owner can
run (their watchlists, portfolio, pages and past chats) are named on the row."""
import json

import pytest

from finlit.ask import recheck867 as rc, scorecard as SC
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa

pg = pytest.mark.integration

ALL = len(rc.SET_ROWS)


def _run(asked=ALL, fail=(), unmeasured=0, day="2026-12-24", rid=31):
    by = {c: "PASS" for _, _, cs in rc.SET_ROWS for c in cs}
    by.update({"2": "PASS", "4": "PASS"})
    fails = []
    for cid, why in fail:
        by[cid] = "FAIL"
        fails.append({"qid": "R" + cid.upper(), "question": "q", "check": cid, "why": why})
    return {"id": rid, "day": day, "asked": asked, "pass": asked - len(fail) - unmeasured, "fail": len(fail), "unmeasured": unmeasured,
            "byCheck": by, "fails": fails, "ownerOnly": list(rc.MEMBER_ONLY)}


def test_the_row_is_the_thirteenth_after_the_actions():
    assert list(SC.TARGETS)[-2:] == ["actions", "recheck"] and list(SC.NAMES) == list(SC.TARGETS) and len(SC.TARGETS) == 13
    assert SC.NAMES["recheck"] == "Owner recheck"


def test_no_recheck_run_yet_is_not_measured_and_says_how_to_start_one():
    r = SC.recheck_row(None)
    assert r["key"] == "recheck" and r["status"] == "not_measured" and r["target"] == SC.TARGETS["recheck"]
    assert any("Owner recheck (#867)" in l for l in r["lines"])
    assert any("f, g, f2, e, 7" in l for l in r["lines"])


def test_a_whole_run_with_every_check_passing_is_met():
    r = SC.recheck_row(_run())
    assert r["status"] == "met" and r["asOf"] == "2026-12-24"
    assert r["value"] == "14 of 14 checks pass (run 31, 9 questions)"
    assert r["numbers"]["checks"] == 14 and r["numbers"]["failed"] == [] and r["numbers"]["run"] == 31
    assert any("f, g, f2, e, 7" in l for l in r["lines"])


def test_a_failing_check_is_short_and_named_with_its_reason():
    r = SC.recheck_row(_run(fail=[("5", "one amount at two scales: ₹19.5 billion and ₹195.1 billion")]))
    assert r["status"] == "short" and r["value"].startswith("13 of 14 checks pass")
    assert r["numbers"]["failed"] == ["5"]
    assert any(l.startswith("Fails: 5 (HDFC profit") and "₹195.1 billion" in l for l in r["lines"])


def test_a_run_cut_short_or_not_measured_is_partial():
    assert SC.recheck_row(_run(asked=4))["status"] == "partial"
    r = SC.recheck_row(_run(unmeasured=2))
    assert r["status"] == "partial" and any("not measured" in l for l in r["lines"])


@pg
async def test_the_scorecard_reads_the_newest_recheck_run(app):  # noqa: F811
    a = await admin_with_mfa(app, "sc867-admin@example.com")
    bad = rc.grade_answer("HDFC Bank earned ₹19.5 billion, against ₹195.1 billion.\nSources: FinLit's results", ["5"])
    good = rc.grade_answer("Net interest margin is not ranked or compared across companies on FinLit (Banks).", ["14"])
    async with app.state.store.pool.acquire() as conn:
        rid = await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset, status, done, finished_at) "
                                  "VALUES ('v1', 'sc867-admin@example.com', 2, 'claude', 'm', 'recheck', 'done', 2, now()) RETURNING id")
        for qid, q, checks in (("R5", "What was HDFC Bank's latest net profit?", bad), ("R14", "Which bank has the highest NIM?", good)):
            await conn.execute("INSERT INTO ask_check_answers (run_id, qid, question, kind, answer, score, checks, seconds) "
                               "VALUES ($1, $2, $3, 'recheck', 'x', $4, $5::jsonb, 1)", rid, qid, q, checks["score"],
                               json.dumps({"verdict": checks["verdict"], "checks": checks["checks"]}))
    try:
        body = (await a.get("/api/admin/ai-scorecard")).json()
        assert [x["key"] for x in body["rows"]] == list(SC.TARGETS)
        r = next(x for x in body["rows"] if x["key"] == "recheck")
        assert r["numbers"]["run"] == rid and r["status"] == "short"             # a failing check outranks a run cut short (2 of 9 asked)
        assert r["numbers"]["asked"] == 2
        assert "5" in r["numbers"]["failed"] and any("₹195.1 billion" in l for l in r["lines"])
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ask_check_answers WHERE run_id = $1", rid)
            await conn.execute("DELETE FROM ask_check_runs WHERE id = $1", rid)
