"""The depth gate (B3's A1 finding, the coordinator's decision (B), 26 Dec 2026). The owner's M9/M10 run had the panel on "Detailed" (depth "deep"),
and card_lookup was skipped for depth "deep", so no answer card ran for any question: with no written answer able to run, every reply was the
bare data rung. Now, under Detailed, a card answers whenever the written answer cannot run (no model key, outside AI off for answers, the daily
cap reached, or a plan with no written answers); while the writer can answer, Detailed gets the writer, as before. A follow-up (and so "Go
deeper", which always carries the chat) still never gets a card."""
from __future__ import annotations

import dataclasses

from finlit.ask import engine as engines
from test_ask import ask, pg
from test_ask_cards_767 import model_said
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401


def _done(ev):
    return next(d for e, d in ev if e == "done")


@pg
async def test_detailed_with_no_writer_gets_the_same_card_as_standard(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="", openai_api_key="", perplexity_api_key="")
    m = await signed_in(app, "deepnokey@example.com", plan="gold")
    _, std = await ask(m, "What is ROE?")
    _, deep = await ask(m, "What is ROE?", depth="deep")
    assert _done(std)["engine"] == "card" and _done(deep)["engine"] == "card" and _done(deep)["card"] == _done(std)["card"]
    text = lambda ev: "".join(d["text"] for e, d in ev if e == "text")       # noqa: E731
    assert text(deep).endswith(text(std).split("\n")[-1])
    _, fu = await ask(m, "What is ROE?", depth="deep", history=[{"role": "user", "content": "What is P/E?"}, {"role": "assistant", "content": "P/E is ..."}])
    assert _done(fu)["engine"] == "finlit-data"                                 # Go deeper (with the chat) never gets a card


@pg
async def test_detailed_with_the_writer_able_gets_the_written_answer(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    client = model_said(app)
    m = await signed_in(app, "deepwriter@example.com", plan="gold")
    _, ev = await ask(m, "What is ROE?", depth="deep")
    assert _done(ev)["engine"] != "card" and len(client.calls) == 1


@pg
async def test_detailed_with_the_daily_cap_reached_gets_the_card(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    client = model_said(app)
    monkeypatch.setattr(engines, "capped", lambda st, cfg, spent: True)
    m = await signed_in(app, "deepcap@example.com", plan="gold")
    _, ev = await ask(m, "What is ROE?", depth="deep")
    assert _done(ev)["engine"] == "card" and client.calls == []


@pg
async def test_detailed_with_outside_ai_off_for_answers_gets_the_card(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    client = model_said(app)
    from finlit import ai_modes
    monkeypatch.setattr(ai_modes, "outside", lambda feature: False)
    m = await signed_in(app, "deeplocal@example.com", plan="gold")
    _, ev = await ask(m, "What is ROE?", depth="deep")
    assert _done(ev)["engine"] == "card" and client.calls == []
