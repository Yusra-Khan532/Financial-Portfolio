"""FinLit AI plan F3 (docs/finlit-ai/NO-API.md row 2): the FinLit Prism summary without an outside model (finlit/ask/prism_local.py).

  1. Every card the method can produce gets a stance that passes the same rule as the model's (service.stance_problems: no score, no band word,
     no list, 3-4 sentences, no advice word), or no text at all.
  2. It reads the card: the business, the price against earnings, how the share traded and whether the trends agree, and where the parts pull apart.
  3. A card with no overall rating says so; no card (or a part-less one) gives no text.
  4. Through POST /api/ask with no model key: the summary comes from the card by rules, labelled, not counted; without a card it stays "not switched on".
"""
from __future__ import annotations

import dataclasses
import itertools

import pytest

from finlit.ask import prism_local as P, service, tools
from test_ask import ask, events_of, pg  # noqa: F401
from test_auth import app, signed_in  # noqa: F401,F811
from test_integration import ingested, store  # noqa: F401,F811

CARD = {"score": 71, "label": "HEALTHY", "status": "RATED", "parts": {"fundamental": 82, "quality": 76, "valuation": 38, "risk": 67},
        "technical": {"shortTerm": {"score": 35}, "longTerm": {"score": 12}}, "topPros": ["Sales grew in 8 of 8 quarters"], "topCons": ["P/E above its 5-year median"]}


def test_every_card_gets_a_stance_that_passes_the_models_rule_or_none():
    vals = [None, 90, 70, 55, 40, 20]
    given = 0
    for f, q, v, r in itertools.product(vals, repeat=4):
        for st, lt in [(None, None), (60, 40), (-60, -30), (0, 5), (30, -30)]:
            for rated in (True, False):
                card = {"score": 62 if rated else None, "label": "AVERAGE" if rated else None, "status": "RATED" if rated else "NOT RATED",
                        "parts": {"fundamental": f, "quality": q, "valuation": v, "risk": r},
                        "technical": {"shortTerm": {"score": st} if st is not None else None, "longTerm": {"score": lt} if lt is not None else None}}
                t = P.summary(card)
                if t is None:
                    continue
                given += 1
                assert service.stance_problems(t) == [], t
                assert not service.reads_like_advice(t)
    assert given > 12000


def test_it_reads_the_card_and_says_where_the_parts_pull_apart():
    t = P.summary(CARD)
    assert t.startswith("On the business side, sales and profit have grown steadily, with sound margins, and borrowing is under control")
    assert "On price, the share price looks high against its earnings and its own history." in t
    assert "the recent and the longer price trends point different ways" in t
    assert t.endswith("Taken together, it is a sound business on a share price that already asks a lot of it.")
    assert "71" not in t and "82" not in t


def test_no_rating_says_so_and_no_card_gives_no_text():
    t = P.summary({"score": None, "status": "NOT RATED", "parts": {"fundamental": 70, "valuation": 55}})
    assert t.startswith("Too little data is available for an overall reading") and "Taken together" not in t
    assert P.summary({"unavailable": "No FinLit Prism report is stored for this company yet."}) is None
    assert P.summary(None) is None
    assert P.summary({"score": 60, "label": "AVERAGE", "status": "RATED", "parts": {"risk": 60}}) is None     # one part: too little to say


@pg
async def test_with_no_model_key_the_summary_is_written_from_the_card(app, monkeypatch):  # noqa: F811
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="", openai_api_key="", perplexity_api_key="")
    m = await signed_in(app, "prism-f3@example.com", plan="gold")

    async def card(gw, sym):
        return dict(CARD) if sym == "TCS" else {"unavailable": "No FinLit Prism report is stored for this company yet."}
    monkeypatch.setattr(tools, "_prism", card)
    r = await m.post("/api/ask", json={"kind": "summary", "symbol": "TCS"})
    ev = events_of(r.text)
    done = next(d for e, d in ev if e == "done")
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and text == P.summary(CARD) and done["engine"] == "local" and done["label"] == P.LABEL and done["counted"] is False
    assert done["pages"] == [{"to": "/prism/TCS", "label": "FinLit Prism report: TCS"}]
    assert (await m.get("/api/ask/quota")).json()["summary"]["used"] == 0, "not taken from the month's summaries"
    r = await m.post("/api/ask", json={"kind": "summary", "symbol": "INFY"})      # no card: task #771, never a dead end (it was a 503)
    done = next(d for e, d in events_of(r.text) if e == "done")
    assert r.status_code == 200 and done["engine"] == "finlit-data" and done["reason"] == "no_key"


@pg
async def test_in_local_mode_with_a_key_the_summary_is_written_from_the_card_too(app, monkeypatch):  # noqa: F811
    """OWN-AI (NO-API.md F3, row 2): local mode (the Prism summary's mode, or ai_outside off) with a key set answered from FinLit's data list, not
    the card's own summary written by rules; now it is the card's summary, as with no key. No card: the data answer, reason local_mode."""
    from finlit import ai_modes
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key=app.state.settings.anthropic_api_key or "test-key")
    m = await signed_in(app, "prism-f3-local@example.com", plan="gold")

    async def card(gw, sym):
        return dict(CARD) if sym == "TCS" else {"unavailable": "No FinLit Prism report is stored for this company yet."}
    monkeypatch.setattr(tools, "_prism", card)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_feature_modes (feature, mode) VALUES ('prism_summary', 'local') "
                           "ON CONFLICT (feature) DO UPDATE SET mode = EXCLUDED.mode")
    try:
        await ai_modes.load(app.state.store.pool, force=True)
        r = await m.post("/api/ask", json={"kind": "summary", "symbol": "TCS"})
        ev = events_of(r.text)
        done = next(d for e, d in ev if e == "done")
        assert r.status_code == 200 and "".join(d["text"] for e, d in ev if e == "text") == P.summary(CARD)
        assert done["engine"] == "local" and done["counted"] is False
        r = await m.post("/api/ask", json={"kind": "summary", "symbol": "INFY"})
        done = next(d for e, d in events_of(r.text) if e == "done")
        assert r.status_code == 200 and done["engine"] == "finlit-data" and done["reason"] == "local_mode"
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ai_feature_modes WHERE feature = 'prism_summary'")
        await ai_modes.load(app.state.store.pool, force=True)
