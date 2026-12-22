"""The coordinator's decision (22 Dec 2026, 04:26Z): the finlit-own head-to-head measures what a member actually receives, so it tries the answer
card first, in the same order api.ask uses for a member, and counts and labels a card answer as "card" in the breakdown. The written-answer mode
(a model's run, the outside-engine baseline) is left as it was: a test question there never gets a card."""
from __future__ import annotations

import pytest

from finlit.ask import api as ask_api, check, irischeck, irisjob
from test_ask import FakeClient, store_prism  # noqa: F401
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_h2h_own_path import clean, quick  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration
CALC = "EDU-17"          # "How much do I need to earn after a 50% loss to get back to where I started?": the calculator card answers it


def test_a_card_answer_is_counted_and_labelled_apart():
    rows = {r["id"]: r for r in irischeck.rows()}
    other = next(r for r in rows.values() if r["group"] != "bank" and r.get("set") != "M6")
    answers = [{"qid": CALC, "question": rows[CALC]["question"], "answer": "You need a 100% gain.", "score": 90,
                "checks": {"verdict": "pass", "engine": "card", "cardKind": "calc"}},
               {"qid": other["id"], "question": other["question"], "answer": "x", "score": 40, "checks": {"verdict": "fail", "engine": "claude"}}]
    b = irischeck.breakdown(answers)
    assert b["cards"] == {"now": 0, "bank": 1, "m6": 0}
    by = {p["qid"]: p for p in b["prompts"]}
    assert by[CALC]["card"] == "calc" and by[other["id"]]["card"] is None


@pg
async def test_the_own_run_tries_the_card_first_and_the_written_mode_never_does(app, quick, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    few = quick + [r for r in irischeck._rows() if r["id"] == CALC]
    monkeypatch.setattr(irischeck, "rows", lambda only=None: [dict(r) for r in few if not only or r["id"] in only])
    await clean(app)
    await admin_with_mfa(app, "h2h-card@example.com")
    await store_prism(app)
    st = make_settings(anthropic_api_key="", openai_api_key="")
    ask_api._clients[""] = FakeClient([], fail=AssertionError("the own path called a model"))
    res = await irisjob.run(st, app.state.store, force=True, own_fallback=True)
    assert res["runStatus"] == "done" and res["engine"] == irisjob.OWN_ENGINE, res
    async with app.state.store.pool.acquire() as conn:
        got = {r["qid"]: r for r in await conn.fetch("SELECT qid, answer, checks FROM ask_check_answers WHERE run_id = $1", res["run"])}
    import json
    ck = json.loads(got[CALC]["checks"]) if isinstance(got[CALC]["checks"], str) else got[CALC]["checks"]
    assert ck["engine"] == "card" and ck["cardKind"] == "calc" and "100" in got[CALC]["answer"]           # a member gets the calculator card
    body = await irisjob.public(app.state.store.pool)
    assert body["totals"]["cards"]["bank"] == 1 and next(p for p in body["prompts"] if p["qid"] == CALC)["card"] == "calc"

    # the written-answer mode (a model's run): a test question never gets a card, as before
    await clean(app)
    seen = []

    class Written(FakeClient):
        def stream(self, **params):
            seen.append(params)
            return super().stream(**params)
    ask_api._clients["sk-test"] = Written(["A written answer, 2026."] * 10)
    st2 = make_settings(anthropic_api_key="sk-test", openai_api_key="")
    app.state.settings = st2
    res2 = await irisjob.run(st2, app.state.store, force=True)
    async with app.state.store.pool.acquire() as conn:
        ck2 = await conn.fetchval("SELECT checks FROM ask_check_answers WHERE run_id = $1 AND qid = $2", res2["run"], CALC)
    ck2 = json.loads(ck2) if isinstance(ck2, str) else ck2
    assert ck2["engine"] != "card"
    await clean(app)
