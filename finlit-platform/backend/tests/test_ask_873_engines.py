"""Task #873 (D9): the head-to-head compares like with like.

Run 6 of ai-h2h-check (22 Dec 2026) was asked on FinLit's own no-model path ("finlit-own") and graded by code, but its "better / worse" was read
against the 20 Dec baseline: answers a model wrote on the live site, graded by a person. That is two changes at once (the engine and the grader),
so its "28 worse" measured neither. Now:
  * an own-path run with an earlier own-path run of the set is compared with that run, both graded again by today's code (a grader fix such as
    #2314's, citations, applies to both sides), the question bank included;
  * the first own-path run is still shown against the 20 Dec grades, labelled a cross-engine comparison (it becomes the own path's baseline);
  * a model's run is compared with the 20 Dec grades as before, labelled as the model-written, hand-graded baseline.
Made-up answers only.
"""
from __future__ import annotations

import json

import pytest

from finlit.ask import irischeck, irisjob
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration

M6 = next(r for r in irischeck.rows() if r["set"] == "M6")
BANK = next(r for r in irischeck.rows() if r["group"] == "bank")
CITED = ("The five largest cement makers hold 54.2% of capacity at 31 Mar 2026 (FinLit Learn: Cement & Cement Products › Key highlights · "
         "22 Dec 2026, finlitventures.com/learn/sectors/construction-materials/cement-cement-products).")


def _answer(row, text, verdict, score):
    """A kept answer as ask_check_answers holds it: its verdict as graded when it was asked."""
    return {"qid": row["id"], "question": row["question"], "answer": text, "score": score, "error": None,
            "checks": {"verdict": verdict, "engine": "data", "fixed": {"score": score, "notes": ["no source named"]}}}


def test_the_first_own_path_run_is_labelled_a_cross_engine_comparison():
    b = irischeck.breakdown([_answer(M6, CITED, "fail", 40.0)], engine="finlit-own")
    c = b["comparison"]
    assert c["kind"] == "cross-engine" and c["against"] == "the 20 Dec 2026 grades"
    assert "not like for like" in c["label"] and "first" in c["label"]
    assert b["prompts"][0]["baseline"] == M6["baseline"]          # the numbers stay, the label says what they compare


def test_a_models_run_is_compared_with_the_hand_graded_baseline():
    c = irischeck.breakdown([_answer(M6, CITED, "pass", 80.0)], engine="claude")["comparison"]
    assert c["kind"] == "model" and "hand-graded" in c["label"]


def test_an_own_path_run_is_compared_with_the_earlier_own_path_run_both_graded_by_todays_code():
    # the earlier run kept "fail" for the same cited answer (graded before #2314 knew its citations); graded again today, both sides agree
    prior = [_answer(M6, CITED, "fail", 40.0), _answer(BANK, CITED, "fail", 40.0)]
    now = [_answer(M6, CITED, "fail", 40.0), _answer(BANK, CITED, "fail", 40.0)]
    b = irischeck.breakdown(now, engine="finlit-own", prior=prior, prior_run=6)
    c = b["comparison"]
    assert c["kind"] == "own" and c["againstRun"] == 6 and "graded again by today's code" in c["label"]
    by = {p["qid"]: p for p in b["prompts"]}
    for qid in (M6["id"], BANK["id"]):
        p = by[qid]
        assert p["baseline"] == p["verdict"] and p["change"] == "same"      # same answer, same grader: no change
        assert "no source named" not in p["notes"]                         # today's grader sees the citation
    assert b["better"] == 0 and b["worse"] == 0
    assert b["bank"]["baseline"] == b["bank"]["now"]                       # the question bank gets a baseline too: the earlier own run


def test_an_own_path_prompt_the_earlier_run_did_not_ask_has_no_baseline():
    b = irischeck.breakdown([_answer(M6, CITED, "fail", 40.0)], engine="finlit-own", prior=[_answer(BANK, CITED, "fail", 40.0)], prior_run=6)
    p = b["prompts"][0]
    assert p["baseline"] is None and p["change"] is None


async def _run(conn, engine, status="done"):
    return await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset, status, done, score, finished_at) "
                               "VALUES ('v1', $1, 1, $2, '', 'iris', $3, 1, 40, now()) RETURNING id", irisjob.STARTED_BY, engine, status)


async def _kept(conn, run_id, row, text, verdict):
    await conn.execute("INSERT INTO ask_check_answers (run_id, qid, question, answer, score, checks) VALUES ($1, $2, $3, $4, 40, $5::jsonb)",
                       run_id, row["id"], row["question"], text, json.dumps({"verdict": verdict, "engine": "data", "fixed": {"score": 40.0, "notes": []}}))


@pg
async def test_the_job_page_compares_an_own_path_run_with_the_earlier_one_on_the_same_engine(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_check_answers")
        await conn.execute("DELETE FROM ask_check_runs")
        model = await _run(conn, "claude")
        await _kept(conn, model, M6, CITED, "pass")
        first = await _run(conn, irisjob.OWN_ENGINE)
        await _kept(conn, first, M6, CITED, "fail")
    async with new_client(app) as c:
        body = (await c.get("/api/jobs/ai-h2h-check")).json()
    assert body["run"]["id"] == first and body["totals"]["comparison"]["kind"] == "cross-engine"   # the model's run is not the own path's baseline
    async with app.state.store.pool.acquire() as conn:
        second = await _run(conn, irisjob.OWN_ENGINE)
        await _kept(conn, second, M6, CITED, "fail")
    async with new_client(app) as c:
        body = (await c.get("/api/jobs/ai-h2h-check")).json()
    comp = body["totals"]["comparison"]
    assert body["run"]["id"] == second and comp["kind"] == "own" and comp["againstRun"] == first
    p = body["prompts"][0]
    assert p["change"] == "same" and p["baseline"] == p["verdict"] and "answer" not in p      # never an answer's text
