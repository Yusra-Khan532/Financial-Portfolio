"""OWN-AI PR0 (the owner, 22 Dec 2026: no outside API key; FinLit relies on its own AI). With no key, /api/ask/quota said enabled: false, so the
page never sent a member's typed question (Assistant.tsx) and the Prism summary said "unavailable", although the server has answered such a
question from FinLit's own data since task #771. /quota now also says answers: true and mode "local" | "written"; "enabled" keeps its meaning
(a model writes). A member whose plan has written answers is never told by an answer card that written answers are a paid feature."""
from __future__ import annotations

import dataclasses

from test_ask import pg
from test_ask_opencards_827 import cards_on  # noqa: F401  (fixture)
from test_auth import ORIGIN, anon, app, signed_in  # noqa: F401,F811
from test_integration import ingested, store  # noqa: F401,F811


@pg
async def test_with_no_key_quota_says_finlit_answers_in_local_mode(app, anon):  # noqa: F811
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="", openai_api_key="", perplexity_api_key="")
    assert (await anon.get("/api/ask/quota")).json() == {"enabled": False, "signedIn": False}      # a visitor's reply is unchanged
    for plan in ("gold", "platinum"):
        m = await signed_in(app, f"pr0-{plan}@example.com", plan=plan)
        q = (await m.get("/api/ask/quota")).json()
        assert q["answers"] is True and q["mode"] == "local" and q["enabled"] is False and q["signedIn"] is True
        # the plan's own monthly allowance (one source: quota.allowance; B3's #2121 sets 500 and 1,000), shown in local mode too
        assert q["limit"] > 0 and q["left"] == q["limit"] - q["used"], (plan, q)


@pg
async def test_with_a_key_quota_says_written(app, anon):  # noqa: F811
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-pr0")
    try:
        m = await signed_in(app, "pr0-key@example.com", plan="gold")
        v = (await m.get("/api/ask/quota")).json()
        assert v["answers"] is True and v["mode"] == "written" and v["enabled"] is True
    finally:
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")


@pg
async def test_a_paying_member_is_never_told_written_answers_are_a_paid_feature(app, cards_on):  # noqa: F811
    m = await signed_in(app, "pr0-card@example.com", plan="gold")
    r = await m.post("/api/ask/card", json={"question": "Why did TCS fall today?"})
    b = r.json()
    assert r.status_code == 200 and b["code"] == "no_card"
    assert "are part of Gold and Platinum" not in b["note"] and "FinLit AI answers it" in b["note"]
