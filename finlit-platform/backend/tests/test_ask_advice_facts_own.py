"""OWN-AI (the coordinator's decision, 24 Dec 2026, from the owner's live test; B7 handed the serve-time gate to this change): behind
ASK_EXPLAIN, a question asking FinLit AI to advise on one company gets the facts a member weighs (results, valuation against its own history
and peers, risks, what to watch) with one line saying it is not advice, instead of the fixed refusal. Conditions: (a) no buy, sell, hold,
target or "best stock" wording can pass; (b) every figure comes from FinLit's reads (the describing question goes through the same path as any
question, and the output advice guard runs on it); (c) with the switch off, today's refusal stays; with no company, the refusal stays too."""
from __future__ import annotations

import re

import pytest

from finlit.ask import advice, explain, nearest
from finlit.ask.service import reads_like_advice
from test_ask import ask
from test_ask_advice_621 import _switch
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

# the advice words the owner named; "hold" as a call ("hold it", "hold the stock"), never FinLit's own "does not hold a figure"
ADVICE_WORDS = re.compile(r"\b(?:buy|sell|accumulate|exit|target price|price target|best stocks?|multibagger)\b|\bhold\b(?! a figure| no| nothing)", re.I)


def _card(monkeypatch):
    """TCS's company card (test_ask_771's), as FinLit's data service gives it: the fixtures hold no ingested TCS."""
    import json
    from finlit.ask import tools
    from test_ask_771 import CARD
    real = tools.run

    async def run(gw, name, args):
        if name == "get_company_card" and str((args or {}).get("symbol") or "").upper() == "TCS":
            return {"text": json.dumps({**CARD, "source": "FinLit company page"}), "error": False}
        return await real(gw, name, args)
    monkeypatch.setattr(tools, "run", run)


def _text(ev):
    return "".join(d.get("text", "") for e, d in ev if e == "text")


@pytest.mark.integration
async def test_switch_on_an_advice_question_on_a_company_gets_its_facts_and_one_not_advice_line(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv(explain.ENV, "on")
    _card(monkeypatch)
    await _switch(app, True)
    m = await signed_in(app, "advfacts1@example.com", plan="gold")
    r, ev = await ask(m, "Should I buy TCS now?", symbol="TCS")
    assert r.status_code == 200, r.text
    text = _text(ev)
    done = [d for e, d in ev if e == "done"][0]
    line = nearest.not_advice_line("TCS")
    assert ev[0][0] == "meta" and text.count(line) == 1, text[:300]
    assert done.get("engine") != "refusal" and not done.get("refusal")
    rows = text.split("\n")
    k = rows.index(line)
    # one short line, LAST, after the facts (the coordinator, 27 Dec 2026, row 10 of the owner's 35: substance first, the limit last; until then
    # it came right after the answer's first figure)
    assert k == len(rows) - 1 and "₹4,124" in "\n".join(rows[:k]), rows[-3:]
    body = text
    assert "P/E 29.4x" in body and "₹4,124" in body, body[:600]          # (b) the facts, FinLit's own figures from its card
    assert "finlitventures.com/stocks/TCS" in body
    assert not ADVICE_WORDS.search(text), ADVICE_WORDS.search(text)      # (a)
    assert not reads_like_advice(text)                                   # the output guard's own judgement
    async with app.state.store.pool.acquire() as conn:                    # still logged for tuning, as the refusal was
        row = await conn.fetchrow("SELECT * FROM ai_advice_refusals ORDER BY id DESC LIMIT 1")
    assert row["question"] == "Should I buy TCS now?" and row["symbol"] == "TCS"
    await m.aclose()


@pytest.mark.integration
async def test_switch_off_or_no_company_the_refusal_stays(app, monkeypatch):  # noqa: F811
    await _switch(app, True)
    m = await signed_in(app, "advfacts2@example.com", plan="gold")
    monkeypatch.delenv(explain.ENV, raising=False)
    r, ev = await ask(m, "Should I buy TCS now?", symbol="TCS")
    assert _text(ev) == advice.reply_for("TCS")["text"] and [d for e, d in ev if e == "done"][0]["engine"] == "refusal"     # (c)
    monkeypatch.setenv(explain.ENV, "on")
    r, ev = await ask(m, "best stocks to buy now")
    assert [d for e, d in ev if e == "done"][0]["engine"] == "refusal"   # no company: nothing to describe, the refusal stays
    await m.aclose()


@pytest.mark.integration
async def test_switch_on_with_no_figures_held_for_the_company_the_refusal_stays(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv(explain.ENV, "on")                                # no card for TCS in the fixtures: the facts route finds nothing
    await _switch(app, True)
    m = await signed_in(app, "advfacts3@example.com", plan="gold")
    r, ev = await ask(m, "Should I buy TCS now?", symbol="TCS")
    assert _text(ev) == advice.reply_for("TCS")["text"]
    done = [d for e, d in ev if e == "done"][0]
    assert done["engine"] == "refusal" and done["refusal"] is True and done["counted"] is False
    assert ev[0][0] == "meta"
    await m.aclose()


# ------------------------------------------------------------------------------------------------ B7's review of #2615, point by point
from starlette.responses import StreamingResponse  # noqa: E402

from finlit.ask import api as ask_api  # noqa: E402


def _stream(*events):
    async def gen():
        for e, d in events:
            yield ask_api.sse(e, d)
    return StreamingResponse(gen(), media_type="text/event-stream")


async def _read(resp):
    body = b"".join([c if isinstance(c, (bytes, bytearray)) else str(c).encode() async for c in resp.body_iterator])
    return ask_api.events_in(body)


REFUSAL_DONE = {"engine": "refusal", "refusal": True, "counted": False, "check": {"engine": "refusal", "stop": "refusal"}}


async def test_point_1_the_not_advice_line_survives_a_replace_event():
    inner = _stream(("meta", {"used": 0}), ("text", {"text": "- Price: ₹4,124 (FinLit's TCS company page)"}),
                    ("replace", {"text": "- Price: ₹4,124 (FinLit's TCS company page)\n- P/E 29.4x"}), ("done", {"engine": "finlit-data"}))
    ev = await _read(ask_api._led_by(inner, "TCS", "refused", REFUSAL_DONE))
    line = nearest.not_advice_line("TCS")
    assert [e for e, _ in ev] == ["meta", "text", "replace", "done"]
    assert line in ev[1][1]["text"] and line in ev[2][1]["text"]             # the panel's whole-bubble replace keeps it
    assert ev[2][1]["text"].count(line) == 1


async def test_point_2_the_refusal_fallback_carries_the_refusals_own_check():
    inner = _stream(("meta", {"used": 0}), ("text", {"text": "FinLit does not hold a figure ..."}), ("done", {"fallback": "have"}))
    settled = []

    async def settle(refused):
        settled.append(refused)
        return {"used": 0}
    ev = await _read(ask_api._led_by(inner, "TCS", "refused", REFUSAL_DONE, settle))
    done = ev[-1][1]
    assert done["engine"] == "refusal" and done["check"]["engine"] == "refusal" and done["check"]["stop"] == "refusal"
    assert settled == [True]                                                    # served as a refusal, as the old path did


async def test_point_4_the_facts_answer_is_never_counted_and_the_meta_shows_the_quota_after_give_back():
    inner = _stream(("meta", {"used": 1, "limit": 500}), ("text", {"text": "- Price: ₹4,124"}), ("done", {"engine": "card", "counted": True}))

    async def settle(refused):
        return {"used": 0, "limit": 500}
    ev = await _read(ask_api._led_by(inner, "TCS", "refused", REFUSAL_DONE, settle))
    assert ev[0][1]["used"] == 0 and ev[-1][1]["counted"] is False


@pytest.mark.integration
async def test_point_2_end_to_end_an_admin_check_of_the_refusal_fallback_reads_as_a_refusal(app, monkeypatch):  # noqa: F811
    from test_ask_answer_v2 import admin_with_mfa
    monkeypatch.setenv(explain.ENV, "on")                                # no TCS card in the fixtures: the refusal fallback
    await _switch(app, True)
    a = await admin_with_mfa(app, "advfacts-admin@example.com")
    r, ev = await ask(a, "Should I buy TCS now?", symbol="TCS", check=True)
    done = [d for e, d in ev if e == "done"][0]
    assert done["engine"] == "refusal" and done["check"]["engine"] == "refusal" and done["check"]["rule"] == "should_i"
    await a.aclose()


@pytest.mark.integration
async def test_point_4_end_to_end_the_facts_answer_uses_none_of_the_months_questions(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv(explain.ENV, "on")
    _card(monkeypatch)
    await _switch(app, True)
    m = await signed_in(app, "advfacts4@example.com", plan="gold")
    r, ev = await ask(m, "Should I buy TCS now?", symbol="TCS")
    assert nearest.not_advice_line("TCS") in _text(ev)
    assert [d for e, d in ev if e == "done"][0]["counted"] is False
    assert (await m.get("/api/ask/quota")).json().get("used", 0) == 0
    await m.aclose()
