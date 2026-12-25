"""Task #867: the owner's recheck set ("recheck", ask/recheck867.py) asked by the server itself after each deploy (job `ai-recheck`,
finlit/ask/recheckjob.py), so the scorecard's "Owner recheck" row never waits for an administrator's click. The coordinator's conditions (23 Dec
2026): through the job supervisor, a light job with declared memory, waiting behind long jobs; no outside key (FinLit's own path, every outside
engine off); at most five questions a minute; only in the quiet hours outside market time; a docs/JOBS.md row; a freshness promise that cannot
fire falsely on a day with no deploy. Made-up data only."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import security, worker
from finlit.ask import api as ask_api, check, recheck867, recheckjob
from finlit.jobs.registry import QUIET_NIGHTS, build_jobs
from test_ask import FakeClient, store_prism  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration
DOCS = Path(__file__).resolve().parents[2] / "docs"
IST_NIGHT = datetime(2026, 12, 24, 17, 0, tzinfo=timezone.utc)      # 22:30 IST: quiet
IST_DAY = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)         # 11:30 IST: market hours


def test_the_job_is_a_light_quiet_hours_job_through_the_supervisor():
    jobs = {j.name: j for j in build_jobs({})}
    job, h2h = jobs["ai-recheck"], jobs["ai-h2h-check"]
    assert job.args == ("run-recheck",) and job.module == "finlit.worker" and job.cls == "light"
    assert job.probe == "ai-recheck" and job.time_rule is QUIET_NIGHTS and job.min_gap_min >= 30
    assert job.priority > h2h.priority                     # a lower rank than the head-to-head: it waits behind it
    assert job.weight_mb and job.weight_mb <= h2h.weight_mb and job.max_runtime_min <= 30 and job.stall_min
    # the promise: a run at most 8 days old. With no deploy the run is due only after 7 days, so a quiet week never reads as late
    assert job.sla.kind == "hours" and job.sla.hours >= 24 * recheckjob.EVERY_DAYS + 24
    assert worker.build_parser().parse_args(list(job.args)).cmd == "run-recheck"
    from finlit.jobs.probes import build
    assert "ai-recheck" in build(None)
    from finlit.jobs.registry import LIMIT_POLICY
    assert LIMIT_POLICY["ai-recheck"].startswith("fixed:")
    jobs_md = (DOCS / "JOBS.md").read_text()
    assert "**ai-recheck**" in jobs_md and "recheckjob.py" in jobs_md
    assert "ai-recheck" in (DOCS / "ASK-AI.md").read_text()


def test_at_most_five_questions_a_minute():
    assert 60.0 / check.GAP_SECONDS <= 5.0


def test_only_in_the_quiet_hours_outside_market_time():
    assert recheckjob.quiet_hours(IST_NIGHT) and not recheckjob.quiet_hours(IST_DAY)
    assert not recheckjob.quiet_hours(datetime(2026, 12, 24, 3, 45, tzinfo=timezone.utc))      # 09:15 IST, the market opens


def test_the_note_is_the_code_version(monkeypatch):
    monkeypatch.setenv("APP_VERSION", "abc1234")
    assert recheckjob.version() == "abc1234" and recheckjob.note_of("abc1234") == "version abc1234"
    monkeypatch.delenv("APP_VERSION")
    assert recheckjob.version() == "unknown"


@pg
async def test_due_after_a_deploy_or_a_week_and_not_otherwise(app, monkeypatch):  # noqa: F811
    await _clean(app)
    pool = app.state.store.pool
    monkeypatch.setenv("APP_VERSION", "v1")
    ok, why = await recheckjob.due(pool, IST_NIGHT)
    assert ok and "no finished run" in why
    await _run_row(pool, "version v1", IST_NIGHT - timedelta(hours=2))
    ok, why = await recheckjob.due(pool, IST_NIGHT)
    assert not ok and "current" in why                      # the same code, asked 2 hours ago: nothing to do
    monkeypatch.setenv("APP_VERSION", "v2")                 # a deploy
    ok, why = await recheckjob.due(pool, IST_NIGHT)
    assert ok and "v2" in why
    monkeypatch.setenv("APP_VERSION", "v1")
    ok, _ = await recheckjob.due(pool, IST_NIGHT + timedelta(days=recheckjob.EVERY_DAYS, hours=1))
    assert ok                                               # no deploy for a week: asked again, inside the promise
    # the probe: due, quiet and no other check asking
    monkeypatch.setattr(recheckjob, "quiet_hours", lambda now=None: False)
    monkeypatch.setenv("APP_VERSION", "v3")
    assert await recheckjob.has_work(app.state.store) is False
    monkeypatch.setattr(recheckjob, "quiet_hours", lambda now=None: True)
    assert await recheckjob.has_work(app.state.store) is True
    await _clean(app)


@pg
async def test_a_run_asks_the_set_on_finlits_own_path_and_feeds_the_scorecard(app, monkeypatch):  # noqa: F811
    await _clean(app)
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)

    async def allow(self, *a, **k):
        return True, 0
    monkeypatch.setattr(security.RateLimiter, "hit", allow)
    few = recheck867.rows()[:2]
    monkeypatch.setattr(recheck867, "rows", lambda only=None: [r for r in few if not only or r["id"] in only])
    monkeypatch.setenv("APP_VERSION", "v9")
    await admin_with_mfa(app, "recheck-job@example.com")
    await store_prism(app)
    st = make_settings(anthropic_api_key="sk-test-not-used", openai_api_key="")      # a key on the server is still never used
    ask_api._clients[""] = FakeClient([], fail=AssertionError("the recheck job called a model"))
    ask_api._clients["sk-test-not-used"] = FakeClient([], fail=AssertionError("the recheck job called a model"))
    res = await recheckjob.run(st, app.state.store, force=True)
    assert res["ran"] is True and res["runStatus"] == "done" and res["engine"] == "finlit-own", res
    async with app.state.store.pool.acquire() as conn:
        run = await conn.fetchrow("SELECT qset, engine, done, questions, note, started_by FROM ask_check_runs WHERE id = $1", res["run"])
    assert (run["qset"], run["engine"], run["done"], run["questions"]) == ("recheck", "finlit-own", 2, 2)
    assert run["note"] == "version v9" and run["started_by"] == recheckjob.STARTED_BY
    again = await recheckjob.run(st, app.state.store)
    assert again["ran"] is False and "current" in again["reason"]
    async with app.state.store.pool.acquire() as conn:          # what the scorecard row (#2479) and the run page read: a graded answer per question
        kinds = [r["kind"] for r in await conn.fetch("SELECT kind FROM ask_check_answers WHERE run_id = $1", res["run"])]
    assert kinds == ["recheck", "recheck"]
    await _clean(app)


async def _clean(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_check_answers WHERE run_id IN (SELECT id FROM ask_check_runs WHERE qset = 'recheck')")
        await conn.execute("DELETE FROM ask_check_runs WHERE qset = 'recheck'")


async def _run_row(pool, note, finished):
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset, note, status, done, started_at, finished_at) "
                           "VALUES ('v1', $1, 9, 'finlit-own', '', 'recheck', $2, 'done', 9, $3, $3)", recheckjob.STARTED_BY, note, finished)
