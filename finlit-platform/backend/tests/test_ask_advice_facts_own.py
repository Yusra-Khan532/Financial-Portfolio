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
    assert k > 0 and "₹4,124" in rows[k - 1], rows[:k + 1]             # one short line, right after the answer's first figure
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
