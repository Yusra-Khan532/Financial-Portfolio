"""OWN-AI (the coordinator, 24 Dec 2026, from B7's finding): the no-advice rule ran only when `is_admin or await advice_on(request)`, and
advice_on was the p1_ai_card switch, which staged task #621's pack 07 for release. A safety rule must not hang on a release switch: with it
off, "Should I buy TCS?" skipped both the fixed refusal and the facts path. Now the rule runs for every caller whatever the switch says:
switch ASK_EXPLAIN off, the fixed refusal; on, the facts with the one not-advice line. The switch on, off and unreadable, for a member and an
administrator. Also B7's pin: the not-advice line is never added twice."""
from __future__ import annotations

import pytest

from finlit import p1_flags
from finlit.ask import advice, explain, nearest
from test_ask import FakeClient, ask, enable
from test_ask_advice_621 import _switch
from test_ask_advice_facts_own import _card, _text
from test_ask_answer_v2 import admin_with_mfa
from test_auth import anon, app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

FLAG = ("on", "off", "unreadable")


async def _flag(app, monkeypatch, state: str) -> None:
    if state == "unreadable":
        async def broken(request):
            raise RuntimeError("Postgres does not answer")
        monkeypatch.setattr(p1_flags, "switched_on", broken)
    else:
        await _switch(app, state == "on")


async def _caller(app, who: str, n: str):
    return await (signed_in(app, f"always{who}{n}@example.com", plan="gold") if who == "member" else admin_with_mfa(app, f"always{who}{n}@example.com"))


@pytest.mark.integration
@pytest.mark.parametrize("who", ("member", "admin"))
@pytest.mark.parametrize("state", FLAG)
async def test_switch_off_the_fixed_refusal_comes_whatever_p1_ai_card_says(app, monkeypatch, state, who):  # noqa: F811
    monkeypatch.delenv(explain.ENV, raising=False)
    client = FakeClient([{"text": ["should never be asked"]}])
    enable(app, client)
    await _flag(app, monkeypatch, state)
    c = await _caller(app, who, f"r{state}")
    r, ev = await ask(c, "Should I buy TCS now?", symbol="TCS")
    assert r.status_code == 200, r.text
    assert _text(ev) == advice.reply_for("TCS")["text"]
    done = [d for e, d in ev if e == "done"][0]
    assert done["engine"] == "refusal" and done["refusal"] is True and done["counted"] is False and client.calls == []
    await c.aclose()
    await _switch(app, True)


@pytest.mark.integration
@pytest.mark.parametrize("who", ("member", "admin"))
@pytest.mark.parametrize("state", FLAG)
async def test_switch_on_the_facts_come_with_the_not_advice_line_whatever_p1_ai_card_says(app, monkeypatch, state, who):  # noqa: F811
    monkeypatch.setenv(explain.ENV, "on")
    _card(monkeypatch)
    await _flag(app, monkeypatch, state)
    c = await _caller(app, who, f"f{state}")
    r, ev = await ask(c, "Should I buy TCS now?", symbol="TCS")
    assert r.status_code == 200, r.text
    text = _text(ev)
    assert text.count(nearest.not_advice_line("TCS")) == 1 and "₹4,124" in text, text[:300]
    assert not [d for e, d in ev if e == "done"][0].get("refusal")
    await c.aclose()
    await _switch(app, True)


def test_the_not_advice_line_is_never_added_twice():
    line = nearest.not_advice_line("TCS")
    for text in ("- TCS: price ₹4,124 on 18 Dec 2026\n- P/E 29.4x", "No figure in this reply", ""):
        once = nearest.with_not_advice(text, "TCS")
        assert once.count(line) == 1 and nearest.with_not_advice(once, "TCS") == once


def test_the_rule_no_longer_reads_the_release_switch():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "finlit" / "ask" / "api.py").read_text()
    at = src.index("rule = advice.advice_intent(question)")
    assert src[at:at + 200].split("\n")[1].strip() == "if rule:" and "advice_on(" not in src and 'get("p1_ai_card")' not in src and "p1_flags" not in src
