"""22 Dec 2026 (for #899, the coordinator): ai-h2h-check run 6 (22:05-22:32 UTC) ran while the host swapped (1.1 to 1.45 GB swap, 174 to 432 MB
free), and a prompt whose call to /api/ask timed out (75 s) or met a busy server was kept as a FAIL with score 0, inside the run's average: the box's
load set the grade, not the answer. Now such a prompt is NOT MEASURED: verdict "unmeasured", score NULL, out of the average and out of pass /
partial / fail, shown as its own count, and the job asks it again at the end of the run (only those, after the memory settles, at most
REASK_PASSES times). An answer that completed is graded exactly as before; an empty answer the server did send is still a fail."""
from __future__ import annotations

import json

import pytest

from finlit.ask import api as ask_api, bankcheck, check, irischeck, irisjob
from test_ask import FakeClient, store_prism  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_h2h_own_path import clean, quick  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration


# ------------------------------------------------------------------------------------------------ which answers are not measured (pure)

def test_only_a_call_that_did_not_complete_is_unmeasured():
    for err in ("ReadTimeout", "ConnectTimeout", "PoolTimeout", "ConnectError", "RemoteProtocolError", "ReadError", "HTTP 503", "HTTP 502",
                "HTTP 500", "HTTP 429"):
        assert check.unmeasured({"text": "", "error": err}), err
    assert check.unmeasured({"text": "half an answ", "error": "ReadTimeout"})               # cut off mid-stream by the time limit: not a measure
    for got in ({"text": "", "error": None}, {"text": "", "error": ""}, {"text": "An answer.", "error": None},
                {"text": "", "error": "HTTP 401"}, {"text": "", "error": "HTTP 403"}, {"text": "", "error": "HTTP 400"},
                {"text": "", "error": "quota"}, {"text": "", "error": "ValueError"}):          # the server's own refusal, a bad request, a bug: graded as before
        assert not check.unmeasured(got), got


def test_an_unmeasured_prompt_is_counted_apart_never_as_a_fail():
    rows = [r for r in irischeck.rows() if r["group"] != "bank" and r.get("set") != "M6"][:3]
    m6 = [r for r in irischeck.rows() if r.get("set") == "M6"][:1]
    answers = [{"qid": rows[0]["id"], "question": rows[0]["question"], "answer": "x", "score": 90, "checks": {"verdict": "pass"}},
               {"qid": rows[1]["id"], "question": rows[1]["question"], "answer": "", "score": None, "error": "ReadTimeout",
                "checks": {"verdict": "unmeasured", "unmeasured": "ReadTimeout"}},
               {"qid": rows[2]["id"], "question": rows[2]["question"], "answer": "", "score": 0, "error": None, "checks": {"verdict": "fail"}},
               {"qid": m6[0]["id"], "question": m6[0]["question"], "answer": "", "score": None, "error": "HTTP 503",
                "checks": {"verdict": "unmeasured", "unmeasured": "HTTP 503"}}]
    b = irischeck.breakdown(answers)
    assert b["now"] == {"pass": 1, "partial": 0, "fail": 1}                                 # the timeout is in neither column
    assert b["m6"]["now"] == {"pass": 0, "partial": 0, "fail": 0}
    assert b["unmeasured"] == {"now": 1, "bank": 0, "m6": 1, "qids": [rows[1]["id"], m6[0]["id"]]}
    by = {p["qid"]: p for p in b["prompts"]}
    assert by[rows[1]["id"]]["verdict"] == "unmeasured" and by[rows[1]["id"]]["change"] is None   # no "worse" for a prompt not measured
    assert rows[1]["id"] not in b["handRead"]["sample"]                                     # never in the hand-read sample (no answer)
    assert bankcheck.breakdown(answers)["unmeasured"] == 2


# ------------------------------------------------------------------------------------------------ the job, end to end

def _script(monkeypatch, plan):
    """check.ask_one answers by prompt: plan[qid] is a list of outcomes used in turn ("timeout", "503", "empty"; anything else: the real call)."""
    real = check.ask_one
    used = {}

    async def fake(http, payload):
        qid = next(r["id"] for r in irischeck._rows() if r["question"] == payload["question"])
        steps = plan.get(qid) or []
        n = used.get(qid, 0)
        used[qid] = n + 1
        what = steps[n] if n < len(steps) else "real"
        if what == "timeout":
            return {"text": "", "done": None, "error": "ReadTimeout"}
        if what == "503":
            return {"text": "", "done": None, "error": "HTTP 503"}
        if what == "empty":
            return {"text": "", "done": None, "error": None}
        return await real(http, payload)
    monkeypatch.setattr(check, "ask_one", fake)
    return used


async def _rows(app, run_id):
    async with app.state.store.pool.acquire() as conn:
        out = {r["qid"]: dict(r) for r in await conn.fetch("SELECT qid, answer, score, checks, error FROM ask_check_answers WHERE run_id = $1", run_id)}
        run = dict(await conn.fetchrow("SELECT done, questions, score, status FROM ask_check_runs WHERE id = $1", run_id))
    for r in out.values():
        r["checks"] = json.loads(r["checks"]) if isinstance(r["checks"], str) else r["checks"]
    return out, run


async def _setup(app, email, monkeypatch, settle_calls=None):
    await clean(app)
    await admin_with_mfa(app, email)
    await store_prism(app)
    ask_api._clients[""] = FakeClient([], fail=AssertionError("the own path called a model"))

    async def no_wait():
        if settle_calls is not None:
            settle_calls.append(1)
    monkeypatch.setattr(irisjob, "settle", no_wait)
    return make_settings(anthropic_api_key="", openai_api_key="")


@pg
async def test_a_timeout_is_unmeasured_and_out_of_the_score_then_asked_again_once_the_memory_settles(app, quick, monkeypatch):  # noqa: F811
    settles = []
    st = await _setup(app, "h2h-unm1@example.com", monkeypatch, settles)
    a, b = quick[0]["id"], quick[1]["id"]
    used = _script(monkeypatch, {a: ["timeout"], b: ["503"]})                    # each fails once, then answers
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert res["runStatus"] == "done" and res["askedAgain"] == 2 and "unmeasured" not in res, res
    assert used[a] == 2 and used[b] == 2 and all(used[r["id"]] == 1 for r in quick[2:])   # only the two asked again, once each
    assert settles == [1]                                                                  # after the memory settled
    got, run = await _rows(app, res["run"])
    assert got[a]["checks"]["verdict"] != "unmeasured" and got[a]["score"] is not None and not got[a]["error"]   # the re-ask replaced it
    assert run["done"] == run["questions"] == len(quick)                                   # counted once each, never twice
    async with app.state.store.pool.acquire() as conn:
        avg = await conn.fetchval("SELECT round(avg(score)::numeric, 1) FROM ask_check_answers WHERE run_id = $1", res["run"])
    assert float(run["score"]) == float(avg)                                               # the score over every answer kept
    await clean(app)


@pg
async def test_a_prompt_still_not_measured_after_the_passes_stays_unmeasured_never_a_fail(app, quick, monkeypatch):  # noqa: F811
    st = await _setup(app, "h2h-unm2@example.com", monkeypatch)
    a = quick[0]["id"]
    used = _script(monkeypatch, {a: ["timeout"] * 10})
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert used[a] == 1 + irisjob.REASK_PASSES and res["unmeasured"] == 1 and res["runStatus"] == "done", res
    got, run = await _rows(app, res["run"])
    assert got[a]["score"] is None and got[a]["checks"]["verdict"] == "unmeasured" and got[a]["error"] == "ReadTimeout"
    async with app.state.store.pool.acquire() as conn:
        others = await conn.fetchval("SELECT round(avg(score)::numeric, 1) FROM ask_check_answers WHERE run_id = $1 AND qid <> $2", res["run"], a)
    assert float(run["score"]) == float(others)                                            # the run's score is the measured answers' only
    body = await irisjob.public(app.state.store.pool)
    p = next(x for x in body["prompts"] if x["qid"] == a)
    assert p["verdict"] == "unmeasured" and p["score"] is None
    measured = sum(body["totals"]["now"].values()) + sum(body["totals"]["bank"]["now"].values()) + sum(body["totals"]["m6"]["now"].values())
    assert sum(body["totals"]["unmeasured"].values()) == 1 and measured + body["totals"]["gaps"]["now"] + body["totals"]["gaps"]["bank"] \
        + body["totals"]["gaps"]["m6"] == len(quick) - 1                                   # counted apart, in no pass / partial / fail column
    # a later run cut short (resumed) asks it again with the prompts it had not asked
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE ask_check_runs SET status = 'running', finished_at = NULL, started_at = now() - interval '40 minutes' WHERE id = $1",
                           res["run"])
        await conn.execute("UPDATE ask_check_answers SET at = now() - interval '40 minutes' WHERE run_id = $1", res["run"])
    back = await irisjob.resumable(app.state.store.pool, irisjob.note_of(irisjob.set_hash()))
    assert back is not None and a not in back["kept"] and len(back["kept"]) == len(quick) - 1
    await clean(app)


@pg
async def test_an_empty_answer_the_server_did_send_is_still_a_fail(app, quick, monkeypatch):  # noqa: F811
    st = await _setup(app, "h2h-unm3@example.com", monkeypatch)
    a = quick[0]["id"]
    used = _script(monkeypatch, {a: ["empty"]})
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert used[a] == 1 and "askedAgain" not in res and "unmeasured" not in res, res      # graded at once, never asked again
    got, _run = await _rows(app, res["run"])
    assert got[a]["checks"]["verdict"] == "fail" and float(got[a]["score"]) == 0.0         # exactly as before
    await clean(app)


async def test_the_re_ask_waits_for_the_memory_but_never_longer_than_its_bound(monkeypatch):
    slept = []

    async def sleep(s):
        slept.append(s)
    monkeypatch.setattr(irisjob.asyncio, "sleep", sleep)
    frees = iter([100, 200, 350])
    monkeypatch.setattr(irisjob, "free_mb", lambda: next(frees))
    await irisjob.settle()
    assert slept == [irisjob.REASK_PAUSE_S, irisjob.REASK_POLL_S, irisjob.REASK_POLL_S]     # the pause, then until 300 MB are free
    slept.clear()
    monkeypatch.setattr(irisjob, "free_mb", lambda: 50)                                      # never frees: it asks anyway at the bound
    await irisjob.settle()
    assert slept[0] == irisjob.REASK_PAUSE_S and sum(slept[1:]) == irisjob.REASK_WAIT_MAX_S


def test_the_own_to_own_comparison_never_regrades_an_unmeasured_answer_as_a_fail():
    """#2314's comparison grades both own-path runs again by today's code (irischeck.regrade): a not-measured row (no text, a timeout) would come
    out a fail there. It stays not measured, in this run and in the earlier one, and makes no better / worse."""
    rows = [r for r in irischeck.rows() if r["group"] != "bank" and r.get("set") != "M6"][:3]
    t = {"verdict": "unmeasured", "unmeasured": "ReadTimeout", "engine": "finlit-own", "fixed": {"score": None, "notes": ["not measured: ReadTimeout"]}}
    ok = {"verdict": "pass", "engine": "finlit-own"}
    r0 = irischeck.regrade({"qid": rows[0]["id"], "answer": "", "error": "ReadTimeout", "checks": t}, rows[0])
    assert r0 == {"verdict": "unmeasured", "score": None, "notes": ["not measured: ReadTimeout"]}
    now = [{"qid": rows[0]["id"], "question": rows[0]["question"], "answer": "", "score": None, "error": "ReadTimeout", "checks": t},
           {"qid": rows[1]["id"], "question": rows[1]["question"], "answer": "An answer.", "score": 50, "error": None, "checks": ok}]
    prior = [{"qid": rows[0]["id"], "question": rows[0]["question"], "answer": "An answer.", "score": 50, "error": None, "checks": ok},
             {"qid": rows[1]["id"], "question": rows[1]["question"], "answer": "", "score": None, "error": "HTTP 503",
              "checks": {**t, "unmeasured": "HTTP 503"}}]
    b = irischeck.breakdown(now, engine=irischeck.OWN_ENGINE, prior=prior, prior_run=5)
    by = {p["qid"]: p for p in b["prompts"]}
    assert by[rows[0]["id"]]["verdict"] == "unmeasured" and by[rows[0]["id"]]["score"] is None and by[rows[0]["id"]]["change"] is None
    assert by[rows[1]["id"]]["baseline"] == "unmeasured" and by[rows[1]["id"]]["change"] is None      # not measured in the earlier run: no change
    assert sum(b["now"].values()) == 1 and sum(b["baselineSame"].values()) == 1                         # neither counted as a fail on either side
    assert b["now"]["fail"] + b["baselineSame"]["fail"] == sum(1 for p in b["prompts"] if p["verdict"] == "fail") + \
        sum(1 for p in b["prompts"] if p["baseline"] == "fail")
    assert b["unmeasured"]["now"] == 1 and b["comparison"]["kind"] == "own"


@pg
async def test_a_re_ask_never_replaces_an_answer_that_was_measured(app, quick, monkeypatch):  # noqa: F811
    """The INSERT ... ON CONFLICT ... DO UPDATE replaces a row only WHERE its verdict is "unmeasured" (a bound parameter): a prompt asked again by
    mistake, or twice, keeps its measured answer, and is not counted twice."""
    st = await _setup(app, "h2h-unm4@example.com", monkeypatch)
    a = quick[0]["id"]
    real = irisjob.unmeasured_qids
    calls = {"n": 0}

    async def once(pool, run_id):                              # the first pass names a MEASURED prompt as if it were not measured
        calls["n"] += 1
        return [a] if calls["n"] == 1 else await real(pool, run_id)
    monkeypatch.setattr(irisjob, "unmeasured_qids", once)
    used = _script(monkeypatch, {a: ["real", "timeout"]})       # answered the first time; the stray re-ask would time out
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert used[a] == 2 and res["runStatus"] == "done", res      # it was asked again ...
    got, run = await _rows(app, res["run"])
    assert got[a]["checks"]["verdict"] != "unmeasured" and got[a]["score"] is not None and not got[a]["error"]   # ... and its answer was kept
    assert run["done"] == run["questions"] == len(quick)                                                          # counted once
    await clean(app)
