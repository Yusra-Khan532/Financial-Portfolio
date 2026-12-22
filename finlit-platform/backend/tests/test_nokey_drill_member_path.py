"""OWN-AI (docs/finlit-ai/NO-KEY-READINESS.md, PR1): the no-model drill measures what a member gets, and how good it is.

  1. With no model key (or local mode), a test question gets the answer card a member gets: the daily drill asked with the Answer check flag,
     which skipped cards, so the drill never saw the 26 card answers a Gold member gets on the bank (measured 22 Dec 2026). With a key and
     outside mode, the Answer check still tests the written answer (no card), as before.
  2. A card answer is its own rung ("card") and counts as useful.
  3. A piece list none of whose pieces carries at least half of the question's own words is a weak answer, counted (target 0): measured
     22 Dec 2026, 400 of the 549 piece lists a Gold member got had none.
  4. The drill keeps its latency (p50, p95, the slowest, how many took 10 s or more: the plan's figure target) and the scorecard shows both.
"""
from __future__ import annotations

import dataclasses

from fastapi import Request

from finlit.ask import drill
from finlit.auth.service import current
from finlit.ask import api as ask_api
from finlit.ask import scorecard as SC
from test_ask import FakeClient, pg
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401

async def _who(request: Request):
    c = await current(request)
    return {"id": c.user_id, "role": c.role}


RECESSION = "Is the world heading into a recession?"
OFF = ("Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n\n"
       "From FinLit Learn:\n"
       "- Official and unlisted figures. India's carbon black capacity, production and trade are from DCPC's statistics. (FinLit Learn: Carbon "
       "Black › Method and sources · 22 Dec 2026)\n"
       "- The largest companies, grouped by business. (FinLit Learn: Other Consumer Services › By business · 22 Dec 2026)")
ON = OFF + ("\n- The IMF expects world growth of 3.1% in 2026; no recession is in its forecast for the world. (FinLit Learn: Global growth and "
            "China › At a glance · 22 Dec 2026)")


def test_a_piece_list_with_no_piece_on_the_questions_words_is_weak():
    assert drill.on_topic(RECESSION, OFF) is False
    assert drill.on_topic(RECESSION, ON) is True
    assert drill.on_topic(RECESSION, "The repo rate is 6.0%.") is None, "not a piece list: not judged here"
    assert drill.on_topic("What is it?", OFF) is None, "a question with no words of its own is not judged"


def test_a_card_is_its_own_rung_and_useful():
    assert drill.rung_of({"text": "Return on equity (ROE): ...", "done": {"engine": "card", "card": "define"}}) == "card"
    assert "card" in drill.USEFUL
    s = drill.summarise(["card", "data", "none"], 10.0, 100.0, "2026-12-22")
    assert s["useful"] == 2 and s["byRung"]["card"] == 1


def test_latency_and_weak_lists_are_kept_in_the_record():
    lat = drill.latency([0.05, 0.07, 0.1, 9.1, 15.1])
    assert lat == {"p50": 0.1, "p95": 15.1, "max": 15.1, "over10": 1}
    assert drill.latency([]) == {"p50": None, "p95": None, "max": None, "over10": 0}
    s = drill.quality([0.1, 12.0], weak=1, judged=2)
    assert s["latency"]["over10"] == 1 and s["weakLists"] == 1 and s["judgedLists"] == 2


def test_the_scorecard_shows_weak_lists_and_latency():
    rec = {**drill.summarise(["data", "data", "card"], 3.0, 200.0, "2026-12-22"), **drill.quality([0.07, 0.1, 9.1], weak=1, judged=2)}
    row = SC.unanswered_row({}, 0, rec)
    assert row["numbers"]["drill"]["weakLists"] == 1 and row["numbers"]["drill"]["latency"]["p95"] == 9.1
    assert any("1 of the 2 piece lists had no piece on the question's own words" in x for x in row["lines"]), row["lines"]
    assert any("p50 0.1 s, p95 9.1 s" in x for x in row["lines"]), row["lines"]


@pg
async def test_with_no_key_the_drill_gets_the_card_a_member_gets(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    from test_auth import make_admin
    await make_admin(app, "drill-own@example.com")
    monkeypatch.setattr(drill, "sample", lambda day, n=drill.SAMPLE: [{"id": "T-1", "question": "What is ROE?"},
                                                                       {"id": "T-2", "question": RECESSION}])
    st = dataclasses.replace(app.state.settings, anthropic_api_key="sk-must-not-be-used")
    ask_api._clients["sk-must-not-be-used"] = FakeClient([], fail=AssertionError("the drill called a model"))
    res = await drill.run(st, app.state.store, n=2, gap=0.0)
    assert res["byRung"].get("card") == 1 and res["byRung"].get("none", 0) == 0, res
    assert res["latency"]["p50"] is not None and "weakLists" in res


@pg
async def test_with_a_key_the_answer_check_still_tests_the_written_answer(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    from test_auth import make_admin
    from finlit.ask import irisjob
    await make_admin(app, "check-own@example.com")
    client = FakeClient([{"text": ["A written answer."]}] * 2)
    st = dataclasses.replace(app.state.settings, anthropic_api_key="sk-own-check")
    ask_api._clients["sk-own-check"] = client
    ctx = await irisjob.admin_ctx(app.state.store.pool)
    import httpx
    from finlit.auth.service import cookie_name
    from finlit.ask.check import read_stream
    priv = irisjob.private_app(st, app.state.store, ctx)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=priv), base_url=f"http://{irisjob._host(st)}",
                                 cookies={cookie_name(st): "x"}, headers={"origin": st.public_site_url, "x-csrf-token": ctx.csrf}) as http:
        async with http.stream("POST", "/api/ask", json={"question": "What is ROE?", "check": True}) as resp:
            got = await read_stream(resp)
    assert got["done"]["engine"] != "card" and len(client.calls) == 1, "outside mode: the Answer check tests the written answer"


@pg
async def test_the_private_apps_reads_are_the_askers_not_a_visitors(app):  # noqa: F811
    # FinLit Learn's pieces route reads its caller with auth.service.current, which the dependency overrides did not reach: the drill's
    # reads were a visitor's (free sections only). Now every route in the private app reads the asker.
    import httpx
    from finlit.ask import irisjob
    from test_auth import make_admin
    await make_admin(app, "reads-own@example.com")
    ctx = await irisjob.admin_ctx(app.state.store.pool)
    priv = irisjob.private_app(app.state.settings, app.state.store, ctx)
    priv.add_api_route("/api/test-who", _who, methods=["GET"])
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=priv), base_url=f"http://{irisjob._host(app.state.settings)}") as http:
        got = (await http.get("/api/test-who")).json()
    assert got == {"id": ctx.user_id, "role": "admin"}
