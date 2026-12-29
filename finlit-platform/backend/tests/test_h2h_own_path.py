"""The no-key launch (the owner, 22 Dec 2026: FinLit AI answers from its own path only): the head-to-head set (job ai-h2h-check) skipped itself
without a model key, so the upgrade plan's "head-to-head pass 90%" had no measure. With --own-when-no-key (the job's own argument) the set is
asked through the site's own app with every outside engine off (as the nightly drill does), graded by code, and kept as an "finlit-own" run, never
mixed with a model's run. A run cut short (a deploy moving the jobs container, 21 Dec 2026 08:40) continues with the prompts it had not asked
instead of starting all of them again."""
from __future__ import annotations

import dataclasses

import pytest

from finlit import security
from finlit.ask import api as ask_api, check, irischeck, irisjob
from finlit.jobs.registry import build_jobs
from finlit import worker
from test_ask import FakeClient, store_prism  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration


async def clean(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_check_answers")
        await conn.execute("DELETE FROM ask_check_runs")


@pytest.fixture
def quick(monkeypatch):
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)

    async def allow(self, *a, **k):
        return True, 0
    monkeypatch.setattr(security.RateLimiter, "hit", allow)
    few = irischeck.rows()[:4]
    monkeypatch.setattr(irischeck, "rows", lambda only=None: [r for r in few if not only or r["id"] in only])
    return few


def test_the_job_asks_on_its_own_path_when_there_is_no_key():
    job = next(j for j in build_jobs({}) if j.name == "ai-h2h-check")
    assert "--own-when-no-key" in job.args
    assert worker.build_parser().parse_args(list(job.args)).own_when_no_key is True


@pg
async def test_without_a_key_the_set_is_asked_on_finlits_own_path_and_graded_by_code(app, quick):  # noqa: F811
    await clean(app)
    await admin_with_mfa(app, "h2h-own@example.com")
    await store_prism(app)
    st = make_settings(anthropic_api_key="", openai_api_key="")
    ask_api._clients[""] = FakeClient([], fail=AssertionError("the own path called a model"))
    skipped = await irisjob.run(st, app.state.store, force=True)                  # without the option: skipped, as before (task #794)
    assert skipped["status"] == "skipped" and "no Claude or ChatGPT key" in skipped["reason"]
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert res["ran"] is True and res["runStatus"] == "done" and res["engine"] == "finlit-own", res
    async with app.state.store.pool.acquire() as conn:
        run = await conn.fetchrow("SELECT engine, done, questions, score FROM ask_check_runs WHERE id = $1", res["run"])
        errors = await conn.fetchval("SELECT count(*) FROM ask_check_answers WHERE run_id = $1 AND coalesce(error, '') <> ''", res["run"])
    assert run["engine"] == "finlit-own" and run["done"] == run["questions"] == len(quick) and errors == 0 and run["score"] is not None
    body = await irisjob.public(app.state.store.pool)
    assert body["run"]["engine"] == "finlit-own" and len(body["prompts"]) == len(quick)
    await clean(app)


@pg
async def test_a_run_cut_short_continues_with_the_prompts_it_had_not_asked(app, quick):  # noqa: F811
    await clean(app)
    await admin_with_mfa(app, "h2h-own2@example.com")
    st = make_settings(anthropic_api_key="", openai_api_key="")
    async with app.state.store.pool.acquire() as conn:      # a job run killed after two prompts: still "running", nothing new for 30 minutes
        rid = await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset, note, started_at) "
                                  "VALUES ('v1', $1, $2, 'finlit-own', '', 'iris', $3, now() - interval '30 minutes') RETURNING id",
                                  irisjob.STARTED_BY, len(quick), irisjob.note_of(irisjob.set_hash()))
        for r in quick[:2]:
            await conn.execute("INSERT INTO ask_check_answers (run_id, qid, question, answer, score, at) VALUES ($1, $2, $3, 'kept', 80, "
                               "now() - interval '30 minutes')", rid, r["id"], r["question"])
        await conn.execute("UPDATE ask_check_runs SET done = 2 WHERE id = $1", rid)
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert res["run"] == rid and res["resumed"] == 2 and res["runStatus"] == "done"          # the same run, the two left asked
    async with app.state.store.pool.acquire() as conn:
        n = await conn.fetchval("SELECT count(*) FROM ask_check_answers WHERE run_id = $1", rid)
        kept = await conn.fetchval("SELECT answer FROM ask_check_answers WHERE run_id = $1 AND qid = $2", rid, quick[0]["id"])
        score = await conn.fetchval("SELECT score FROM ask_check_runs WHERE id = $1", rid)
        avg = await conn.fetchval("SELECT round(avg(score)::numeric, 1) FROM ask_check_answers WHERE run_id = $1", rid)
    assert n == len(quick) and kept == "kept" and float(score) == float(avg)        # nothing asked twice; the score is over every answer
    await clean(app)
