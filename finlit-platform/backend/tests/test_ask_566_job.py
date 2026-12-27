"""Task #566: the head-to-head set re-run by the server (job `ai-h2h-check`, finlit/ask/irisjob.py): due only when the set changed or its last run is
7 days old, asked through the site's own question path as the Console's run is, and shown prompt by prompt at GET /api/jobs/ai-h2h-check without
an answer's text or anyone's e-mail. Made-up answers only."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import security
from finlit.ask import bankcheck, check, irischeck, irisjob
from finlit.jobs.registry import build_jobs
from test_ask import FakeClient, FakeStream, enable
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
DOCS = Path(__file__).resolve().parents[2] / "docs"
ANSWER = "A made-up answer for the check, with no figure in it [FinLit data]."


class AnyQuestion(FakeClient):
    """The same made-up answer to every prompt, however many rounds an answer takes."""

    def __init__(self):
        super().__init__([])

    def stream(self, **params):
        self.calls.append(params)
        return FakeStream({"text": [ANSWER]})


async def clean(app):
    """Each test starts with no Answer check run (the test database keeps other tests' runs)."""
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ask_check_answers")
        await conn.execute("DELETE FROM ask_check_runs")


def test_the_job_is_registered_daily_and_named_in_the_docs():
    job = {j.name: j for j in build_jobs()}["ai-h2h-check"]
    assert job.probe == "ai-h2h-check" and job.min_gap_min == 30
    from finlit.jobs.probes import build
    assert "ai-h2h-check" in build(None)
    assert job.args == ("run-h2h-check", "--own-when-no-key") and job.module == "finlit.worker"   # the no-key launch (22 Dec 2026): asked on FinLit's own path without a key and job.catchup and job.max_runtime_min >= 40
    assert job.stall_min and job.stall_min * 60 > 180            # the progress line comes every 3 minutes, inside the stall limit
    assert "Iris" not in job.what and "Multibagg" not in job.what
    assert "ai-h2h-check" in (DOCS / "JOBS.md").read_text() and "ai-h2h-check" in (DOCS / "ASK-AI.md").read_text()
    from finlit import worker
    assert "run-h2h-check" in Path(worker.__file__).read_text()


def test_the_set_hash_follows_the_file():
    assert irisjob.set_hash() == irisjob.set_hash() and len(irisjob.set_hash()) == 12
    assert irisjob.note_of("abc") == "set abc"


@pg
async def test_with_no_run_it_is_due_and_the_page_says_so(app):  # noqa: F811
    await clean(app)
    async with new_client(app) as c:
        r = await c.get("/api/jobs/ai-h2h-check")
    body = r.json()
    assert r.status_code == 200 and r.headers["cache-control"].startswith("no-store")
    assert body["run"] is None and body["due"] is True and body["set"]["prompts"] == len(irischeck.rows()) and body["set"]["inHeadToHead"] == 26


@pg
async def test_without_an_administrator_it_fails_plainly(app):  # noqa: F811
    await clean(app)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET role = 'investor' WHERE role = 'admin'")
    enable(app, AnyQuestion())
    res = await irisjob.run(app.state.settings, app.state.store)
    assert res["status"] == "failed" and res["ran"] is False and "administrator" in res["reason"]


@pg
async def test_the_job_asks_every_prompt_scores_it_and_then_waits(app, monkeypatch):  # noqa: F811
    await clean(app)
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)

    async def fake_grade(st, grader, model, row, answer):
        return {"rules": 3, "dated": 3, "direct": 3, "clear": 3, "why": "made up", "grader": grader, "model": model}
    monkeypatch.setattr(bankcheck, "grade", fake_grade)

    async def allow(self, *a, **k):     # the real run waits GAP_SECONDS (12.5 s) between prompts, under /api/ask's six a minute; this one does not wait
        return True, 0
    monkeypatch.setattr(security.RateLimiter, "hit", allow)
    fake = AnyQuestion()
    enable(app, fake)
    await admin_with_mfa(app, "h2h-admin@example.com")
    st, store_ = app.state.settings, app.state.store

    res = await irisjob.run(st, store_)
    # B8 (task #799): the head-to-head totals are the 6 Dec Iris prompts' (task #873: not the 20 Dec industry prompts, set "M6", counted apart)
    # task #796: nor the 25 Dec member-run questions, set "M9", counted apart on the ten points
    n = len([r for r in irischeck.rows() if r["group"] != "bank" and r["set"] not in ("M6", "M9")])
    assert res["status"] == "ok" and res["ran"] is True and res["runStatus"] == "done" and sum(res["now"].values()) == n
    assert fake.calls                                    # the answers came through /api/ask and its model client
    async with store_.pool.acquire() as conn:
        run = await conn.fetchrow("SELECT * FROM ask_check_runs WHERE id = $1", res["run"])
        kept = await conn.fetchval("SELECT count(*) FROM ask_check_answers WHERE run_id = $1", res["run"])
        errors = await conn.fetch("SELECT qid, error FROM ask_check_answers WHERE run_id = $1 AND error IS NOT NULL AND error <> ''", res["run"])
        used = await conn.fetchval("SELECT count(*) FROM ask_usage") if await conn.fetchval("SELECT to_regclass('ask_usage')") else 0
    assert run["qset"] == "iris" and run["started_by"] == irisjob.STARTED_BY and run["note"] == irisjob.note_of(irisjob.set_hash()) and kept == len(irischeck.rows())   # every prompt kept, the bank's too
    assert not errors, [dict(e) for e in errors]           # every prompt was asked and answered (none refused at sign-in, CSRF or the host check)
    assert used == 0                                     # a check never spends a member's allowance

    async with new_client(app) as c:
        body = (await c.get("/api/jobs/ai-h2h-check")).json()
    text = json.dumps(body)
    assert body["run"]["id"] == res["run"] and body["run"]["by"] == "job" and body["run"]["asked"] == len(irischeck.rows())
    assert len(body["prompts"]) == len(irischeck.rows()) and body["totals"]["bank"]["n"] == len(irischeck.rows()) - n - 30 - 35 and body["due"] is False
    assert body["totals"]["m6"]["n"] == 30                        # task #873: the 20 Dec industry prompts, counted apart
    assert body["totals"]["m9"]["n"] == 35 and body["totals"]["m9"]["explains"]["answers"] == 35   # task #796: on the ten points, apart
    assert ANSWER not in text and "@" not in text and "answer" not in {k for p in body["prompts"] for k in p}
    p = body["prompts"][0]
    assert p["verdict"] in irischeck.VERDICTS and p["baseline"] in irischeck.VERDICTS and p["change"] in ("better", "same", "worse")
    assert set(body["totals"]) == {"now", "baselineSame", "better", "worse", "groups", "rule", "bank", "m6", "m9", "gaps", "cards", "handRead",
                                   "unmeasured", "comparison"}   # B8: the bank prompts apart; #873: M6; 22 Dec: honest gaps, cards, the hand-read check; #899: not measured; 23 Dec: what it compares
    assert body["totals"]["unmeasured"] == {"now": 0, "bank": 0, "m6": 0}   # every prompt answered here: none not measured
    assert body["totals"]["comparison"]["kind"] == "model" and body["totals"]["comparison"]["againstRun"] is None    # task #873: a model's run, against 20 Dec
    assert body["totals"]["cards"] == {"now": 0, "bank": 0, "m6": 0}                       # a model's run never takes a card
    assert len(body["totals"]["handRead"]["sample"]) == 20 and body["totals"]["handRead"]["rate"] is None         # nothing read: not measured
    assert body["totals"]["gaps"]["now"] + body["totals"]["gaps"]["bank"] + body["totals"]["gaps"]["m6"] == sum(p["verdict"] == irischeck.GAP for p in body["prompts"])

    # current: nothing is asked again
    calls = len(fake.calls)
    again = await irisjob.run(st, store_)
    assert again["ran"] is False and "current" in again["reason"] and len(fake.calls) == calls

    # the set changed: due at once
    monkeypatch.setattr(irisjob, "set_hash", lambda: "0123456789ab")
    ok, why = await irisjob.due(store_.pool)
    assert ok and "changed" in why
    monkeypatch.undo()

    # 7 days on: due again
    ok, _ = await irisjob.due(store_.pool, datetime.now(timezone.utc) + timedelta(days=8))
    assert ok

    # another check running: the job waits for its next try
    async with store_.pool.acquire() as conn:
        await conn.execute("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset) VALUES ('v1', 'x', 1, 'claude', 'm', 'fixed')")
    busy = await irisjob.run(st, store_, force=True)
    assert busy["ran"] is False and "running" in busy["reason"]
    await clean(app)                                     # no "running" row is left for the next test


@pg
async def test_a_run_cut_short_does_not_block_and_the_probe_says_when_to_ask(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(irisjob, "quiet_hours", lambda now=None: True)       # B8 (task #799): runs start in the quiet hours only (tested apart)
    await clean(app)
    store_ = app.state.store
    assert await irisjob.has_work(store_) is True                    # never asked by the job: due, nothing else asking
    async with store_.pool.acquire() as conn:
        live = await conn.fetchval("INSERT INTO ask_check_runs (style, started_by, questions, engine, model, qset) "
                                   "VALUES ('v1', 'x', 5, 'claude', 'm', 'bank') RETURNING id")
    assert await irisjob.busy(store_.pool) is True and await irisjob.has_work(store_) is False
    async with store_.pool.acquire() as conn:                        # cut short by a deploy: marked running, nothing for 30 minutes
        await conn.execute("UPDATE ask_check_runs SET started_at = now() - interval '30 minutes' WHERE id = $1", live)
    assert await irisjob.busy(store_.pool) is False and await irisjob.has_work(store_) is True
    async with store_.pool.acquire() as conn:                        # ... unless an answer came in the last minutes
        await conn.execute("INSERT INTO ask_check_answers (run_id, qid, question, answer, score) VALUES ($1, 'Q1', 'q', 'a', 50)", live)
    assert await irisjob.busy(store_.pool) is True
    await clean(app)
