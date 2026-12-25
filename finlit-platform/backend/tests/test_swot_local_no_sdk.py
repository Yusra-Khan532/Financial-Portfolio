"""The portfolio summary with outside AI off loads no AI SDK (23 Dec 2026, memory headroom, workspace task #912).

The website's hourly snapshot (webmem heavyBy) named GET /api/me/portfolio-summary (via finlit.ask.api) as what loaded the Anthropic SDK into
the website (23 Dec 03:35 UTC). Outside AI has been off by default since 22 Dec (migration 334): the wording call was only ever refused at the
network (ai_modes), and the summary kept the rules' sentences. swot.api.model_call now reads the switch first and builds no client.

What must hold: with the switch off, or swot_wording in local mode, model_call gives None and neither the SDK nor FinLit AI's modules are
imported; with it on, it still gives the call, still without loading the SDK until a call is really made; and the member sees exactly the summary
the refused call gave before (same headline, points, review and wording)."""
from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from finlit import ai_modes
from finlit.ask import api as ask_api
from finlit.swot import api as swot_api
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfportfolio_api import BASE, schemes  # noqa: F401  (the funds fixture, autouse)
from test_swot_api import URL, add_fund, feedback_table  # noqa: F401  (the feedback table and prices, autouse)

BACKEND = Path(__file__).resolve().parents[1]


def run(code: str) -> dict:
    env = {**os.environ, "PYTHONPATH": str(BACKEND)}
    env.pop("ENVIRONMENT", None)
    out = subprocess.run([sys.executable, "-c", textwrap.dedent(code)], capture_output=True, text=True, env=env, cwd=str(BACKEND), timeout=120)
    assert out.returncode == 0, out.stderr[-3000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


CALL = """
import asyncio, json, sys
from types import SimpleNamespace as NS
from finlit import ai_modes
from finlit.swot import api as swot_api

class Pool:
    def acquire(self):
        raise RuntimeError("no database in this test: the model setting falls back to settings.ask_model")

app = NS(state=NS(settings=NS(anthropic_api_key="sk-test", ask_model="test-model"), store=NS(pool=Pool())))
def sdk_loaded():
    m = sys.modules.get("anthropic")
    return m is not None and type(m).__name__ != "_LazyModule"
ai_modes.reset()
"""


def test_with_outside_ai_off_no_client_and_no_sdk_is_loaded():
    got = run(CALL + """
call = asyncio.run(swot_api.model_call(app))
print(json.dumps({"call": call is None, "sdk": sdk_loaded(), "ask_api": "finlit.ask.api" in sys.modules, "outside": ai_modes.outside("swot_wording")}))
""")
    assert got == {"call": True, "sdk": False, "ask_api": False, "outside": False}


def test_with_the_switch_on_but_swot_wording_local_there_is_no_call_either():
    got = run(CALL + """
ai_modes._state.update(outside=True, modes={"swot_wording": "local"}, loaded=True)
call = asyncio.run(swot_api.model_call(app))
print(json.dumps({"call": call is None, "sdk": sdk_loaded(), "ask_api": "finlit.ask.api" in sys.modules}))
""")
    assert got == {"call": True, "sdk": False, "ask_api": False}


def test_with_outside_ai_on_the_call_is_given_and_the_sdk_waits_for_a_real_call():
    got = run(CALL + """
ai_modes._state.update(outside=True, modes={}, loaded=True)
call = asyncio.run(swot_api.model_call(app))
print(json.dumps({"callable": callable(call), "model": getattr(call, "model", None), "sdk": sdk_loaded()}))
""")
    assert got == {"callable": True, "model": "test-model", "sdk": False}


class Refused:
    """What the client met with outside AI off before this change: every request refused at the network (ai_modes), no connection made."""

    def __init__(self):
        self.calls = 0
        self.messages = self

    async def create(self, **params):
        self.calls += 1
        raise ai_modes.OutsideAIBlocked("Outside AI is switched off for swot_wording (api.anthropic.com not called)")


async def settled(c, kind="mf"):
    s = (await c.get(URL, params={"kind": kind})).json()
    for _ in range(60):
        if s.get("wording") != "pending":
            return s
        await asyncio.sleep(0.05)
        s = (await c.get(URL, params={"kind": kind})).json()
    return s


def shown(s):
    return {k: s.get(k) for k in ("headline", "points", "review", "wording", "status", "model")}


@pytest.mark.integration
async def test_the_member_sees_exactly_what_the_refused_call_gave_before(app, monkeypatch):  # noqa: F811
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-swot-local")
    refused = Refused()
    ask_api._clients["sk-swot-local"] = refused
    try:
        # before: the client was built and its call refused at the network (the switch is read as on by model_call only)
        before_member = await signed_in(app, "before@example.com", plan="silver")
        await add_fund(before_member, BASE + 2)
        await add_fund(before_member, BASE + 5)
        ai_modes._state.update(outside=False, modes={}, loaded=True)
        monkeypatch.setattr(ai_modes, "outside", lambda feature: True)
        before = await settled(before_member)
        monkeypatch.undo()
        assert refused.calls >= 1 and before["wording"] == "rules"

        # now: the switch is read first, no client is built and no call is attempted
        calls_before = refused.calls
        now_member = await signed_in(app, "now@example.com", plan="silver")
        await add_fund(now_member, BASE + 2)
        await add_fund(now_member, BASE + 5)
        ai_modes._state.update(outside=False, modes={}, loaded=True)
        now = await settled(now_member)
        assert refused.calls == calls_before, "no wording call is attempted with outside AI off"
        assert shown(now) == shown(before)
        assert now["wording"] == "rules" and now["points"]
    finally:
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
        ask_api._clients.pop("sk-swot-local", None)


@pytest.mark.integration
async def test_with_outside_ai_on_the_model_still_words_the_summary(app):  # noqa: F811
    class Words:
        def __init__(self):
            self.calls = 0
            self.messages = self

        async def create(self, **params):
            self.calls += 1
            ids = json.loads(params["messages"][0]["content"].split("show: ", 1)[1].split("\n", 1)[0])
            first = next(i for q in "SWOT" for i in ids[q])
            return NS(content=[NS(text=json.dumps({"headline": "Two equity funds, one of them in a Regular plan.", "points": {first: "Two funds hold most of the money."}}))],
                      stop_reason="end_turn")

    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-swot-on")
    fake = Words()
    ask_api._clients["sk-swot-on"] = fake
    try:
        ai_modes._state.update(outside=True, modes={}, loaded=True)
        m = await signed_in(app, "on@example.com", plan="silver")
        await add_fund(m, BASE + 2)
        await add_fund(m, BASE + 5)
        s = await settled(m)
        assert fake.calls >= 1
        assert s["wording"] == "model" and s["headline"] == "Two equity funds, one of them in a Regular plan."
    finally:
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
        ask_api._clients.pop("sk-swot-on", None)
