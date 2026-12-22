"""Task #814 part 2 (FinLit AI plan F6, docs/finlit-ai/NO-API.md: "then a rung in the answer ladder (B7) before any outside model"): our own
writer's kept answers are served as the ladder's "own" rung, and only when all of this holds:

  * the gate is open: 14 straight days scored by the drill, each at least equal to outside mode on at least 20 questions (ownwriter.live_ready);
  * the member asked the answer's own question, word for word once case, spaces and punctuation are set aside: never a near question;
  * the answer was kept within the last night's run (36 hours) and still passes the site's advice check;
  * it comes after the B3 answer cards and before the plain list of figures, in the no-model rung (ladder.no_model), and is named
    "finlit-own" in the answer's done event.

Until the gate opens nothing changes for any member: the data rung answers as before."""
import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from finlit.ask import api as ask_api
from finlit.ask import ladder, ownwriter, service
from finlit.world.offload import writer as W
from test_ask import events_of
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_own_writer_814 import FACTS, GOOD

pg = pytest.mark.integration
Q = "How has Infosys's margin changed?"


def test_a_question_is_compared_word_for_word_apart_from_case_spaces_and_punctuation():
    assert ownwriter.norm_question("  How has Infosys's margin   changed?? ") == ownwriter.norm_question("how has infosys s margin changed")
    assert ownwriter.norm_question(Q) != ownwriter.norm_question("How has TCS's margin changed?")       # another company is another question
    assert ownwriter.norm_question(Q) != ownwriter.norm_question("How has Infosys's margin changed in FY26?")
    assert ownwriter.norm_question(None) == "" and ownwriter.norm_question("?!") == ""


def test_the_rung_is_listed_and_named():
    assert "own" in ladder.RUNGS and ladder.RUNGS.index("own") < ladder.RUNGS.index("data")
    assert ladder.engine_of("own") == "finlit-own" and ladder.engine_of("data") == "finlit-data" and ladder.engine_of("have") == "finlit-data"


@pg
async def test_the_cache_reads_again_after_a_reset_even_just_after_the_machine_started(store, monkeypatch):  # noqa: F811
    # time.monotonic() starts near zero when a machine boots: a reset must still make the next question read the database
    await _clean(store)
    await _open_gate(store)
    await _keep(store)
    import time as _time
    monkeypatch.setattr(_time, "monotonic", lambda: 5.0)
    ownwriter.reset()
    assert (await ownwriter.answer_for(store.pool, Q)) is not None
    await _clean(store)


async def _clean(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        for t in ("own_answers", "own_writer_scores"):
            await conn.execute(f"DELETE FROM {t}")
    ownwriter.reset()


async def _open_gate(store, days=14, own=81.0, outside=80.0):  # noqa: F811
    today = datetime.now(service.IST).date()
    async with store.pool.acquire() as conn:
        for i in range(days):
            await conn.execute("INSERT INTO own_writer_scores (day, answers, overlap, own, outside) VALUES ($1, 30, 30, $2, $3)",
                               today - timedelta(days=i), own, outside)
    ownwriter.reset()


async def _keep(store, question=Q, text=GOOD, hours_ago=2.0, key="COM-07", status="kept", writer="model"):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO own_answers (key, question, run_id, writer, model, text, status, facts_hash, sources, as_of, written_at) "
                           "VALUES ($1, $2, $3, $4, $5, $6, $7, 'h', $8::jsonb, $9, now() - make_interval(hours => $10))",
                           key, question, f"github-{key}-{hours_ago}-{status}", writer, W.MODEL_ID, text, status, json.dumps([FACTS[3]]),
                           date(2026, 12, 17), float(hours_ago))
    ownwriter.reset()


def _gw(store):  # noqa: F811
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=store)))


async def _rung(store, question=Q):  # noqa: F811
    return await ladder.no_model(_gw(store), question, read_more=False)


@pg
async def test_with_the_gate_closed_a_kept_answer_is_never_served(store):  # noqa: F811
    await _clean(store)
    await _keep(store)
    assert (await _rung(store))["rung"] != "own"                   # no scored days at all
    await _open_gate(store, days=13)
    assert (await _rung(store))["rung"] != "own"                   # 13 of 14 days
    await _clean(store)
    await _keep(store)
    await _open_gate(store, own=79.0)                               # 14 days, but below outside mode
    assert (await _rung(store))["rung"] != "own"
    await _clean(store)


@pg
async def test_with_the_gate_open_the_kept_answer_to_this_very_question_is_served_with_its_sources(store):  # noqa: F811
    await _clean(store)
    await _open_gate(store)
    await _keep(store)
    got = await _rung(store, "how has INFOSYS's margin changed")
    assert got["rung"] == "own" and got["text"].startswith(GOOD.strip()) and FACTS[3] in got["text"] and got["asOf"] == "2026-12-17"
    assert not service.reads_like_advice(got["text"])
    assert (await _rung(store, "How has TCS's margin changed?"))["rung"] != "own"            # a near question is not this question
    await _clean(store)


@pg
async def test_an_old_a_dropped_a_facts_only_or_an_advice_reading_answer_is_not_served(store):  # noqa: F811
    for kw in ({"hours_ago": 40.0}, {"status": "dropped"}, {"writer": "facts"},
               {"text": "Infosys looks attractive here; investors should buy the stock before Q3 results."}):
        await _clean(store)
        await _open_gate(store)
        await _keep(store, **kw)
        assert (await _rung(store))["rung"] != "own", kw
    await _clean(store)


@pg
async def test_a_kept_answer_never_ends_on_a_working_note_and_a_note_alone_is_not_served(store):  # noqa: F811
    # task #866 on this rung too: the small model's planning line is cut; an answer that is only a note falls to the data rung
    await _clean(store)
    await _open_gate(store)
    await _keep(store, text=GOOD + " Let me check the latest quarterly filing for more detail.")
    got = await _rung(store)
    assert got["rung"] == "own" and got["text"].startswith(GOOD.strip()) and "Let me check" not in got["text"] and FACTS[3] in got["text"]
    await _clean(store)
    await _open_gate(store)
    await _keep(store, text="Let me search the filings for Infosys's margin.")
    assert (await _rung(store))["rung"] != "own"
    await _clean(store)


@pg
async def test_the_answer_cards_still_come_first(store, monkeypatch):  # noqa: F811
    await _clean(store)
    await _open_gate(store)
    await _keep(store)

    async def card(gw, question, symbol, reads):
        return {"text": "Infosys card answer", "tools": ["get_company_card"]}
    monkeypatch.setattr(ladder, "card_hook", card)
    got = await _rung(store)
    assert got["rung"] == "data" and got["text"] == "Infosys card answer"
    await _clean(store)


@pg
async def test_a_failure_reading_the_kept_answers_falls_through_to_the_data_rung(store, monkeypatch):  # noqa: F811
    await _clean(store)

    async def broken(pool, today=None):
        raise RuntimeError("database gone")
    monkeypatch.setattr(ownwriter, "live_ready", broken)
    assert (await _rung(store))["rung"] in ("data", "have")
    assert (await ladder.no_model(SimpleNamespace(), Q, read_more=False))["rung"] in ("data", "have")   # no store on the gateway at all
    ownwriter.reset()


@pg
async def test_a_member_without_an_engine_gets_the_own_answer_named_finlit_own(app, anon):  # noqa: F811
    store = app.state.store
    await _clean(store)
    await _open_gate(store)
    await _keep(store)
    m = await signed_in(app, "own814@example.com", plan="gold")
    r = await m.post("/api/ask", json={"question": Q})
    ev = events_of(r.text)
    done = ev[-1][1]
    assert r.status_code == 200 and done["engine"] == "finlit-own" and done["fallback"] == "own" and done["counted"] is False
    assert GOOD.strip()[:60] in "".join(d["text"] for e, d in ev if e == "text") and "not investment advice" in done["disclaimer"]
    r2 = await m.post("/api/ask", json={"question": "What is P/E?"})
    assert events_of(r2.text)[-1][1]["engine"] == "finlit-data"                                 # any other question: the data rung, as before
    await _clean(store)
    assert ask_api is not None
