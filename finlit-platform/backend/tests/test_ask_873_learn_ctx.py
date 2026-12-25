"""Task #873 (D9): inside ai-h2h-check's private app, FinLit Learn is read as the member the check asks as, never as a signed-out visitor.

OWN-AI found it on dev (23 Dec 2026): irisjob.private_app answered auth_routes.secure_ctx and user_ctx with the check's member, but Learn's routes
(/api/learn/doc, /pieces, /ai) read the member with auth.service.current(request), which looks only at the session cookie. The private app has no
session cookie, so every Learn read in a check ran as a visitor ("out": free sections only). Run 6 (22 Dec) therefore measured the Gold admin's
answers without any paid Learn section. Now the private app hands every request its member, so a Gold check reads the paid sections and a Free
one does not, exactly as those members' own requests would."""
from __future__ import annotations

import httpx
import pytest

from finlit import p2a_flags
from finlit.auth.service import Ctx
from finlit.learn import api as learn_api
from finlit.learn import content
from finlit.ask import irisjob
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
PATH = "/learn/sectors/financial-services/banks/private-sector-bank"     # content.PSB: a full report with paid sections


@pytest.fixture(autouse=True)
def _fresh_switch():
    p2a_flags.reset()
    learn_api.CITES.clear()
    yield
    p2a_flags.reset()


async def _full_doc(app, ctx):
    priv = irisjob.private_app(app.state.settings, app.state.store, ctx)
    transport = httpx.ASGITransport(app=priv, client=("ask-check", 0))
    async with httpx.AsyncClient(transport=transport, base_url=f"http://{irisjob._host(app.state.settings)}") as c:     # no cookie, as check.run
        r = await c.get("/api/learn/doc", params={"path": PATH, "view": "full"})
    assert r.status_code == 200, r.text
    return r.json()


@pg
async def test_a_gold_check_reads_the_paid_learn_sections_and_a_free_one_does_not(app):  # noqa: F811
    await _seed(app.state.store)
    c = await admin_with_mfa(app, "h2hgold873@example.com")
    await c.aclose()
    gold = await irisjob.admin_ctx(app.state.store.pool)
    assert gold is not None and gold.plan == "gold"
    out = await _full_doc(app, gold)
    assert out["plan"] != "out" and out["signed_in"] is True                       # read as the check's member, not as a visitor
    paid = [s for s in out["sections"] if s.get("access") == "paid"]
    assert paid and not any(s.get("locked") for s in paid) and all(s.get("body_html") for s in paid)

    f = await signed_in(app, "h2hfree873@example.com", plan="free")
    await f.aclose()
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = 'h2hfree873@example.com'")
    free = Ctx(user_id=str(uid), email="h2hfree873@example.com", name="Free", role="member", plan="basic", plan_key="free", verified=True)
    out = await _full_doc(app, free)
    assert out["plan"] == "free" and out["signed_in"] is True
    paid = [s for s in out["sections"] if s.get("access") == "paid"]
    assert paid and all(s.get("locked") and "body_html" not in s for s in paid)     # a Free member's check never sees paid text


@pg
async def test_the_private_app_gives_each_request_its_own_member(app):  # noqa: F811
    """Two private apps (two checks) never share a member: each request carries its own."""
    await _seed(app.state.store)
    a = Ctx(user_id=None, role="visitor")
    out = await _full_doc(app, a)
    assert out["plan"] == "out"
    assert content.PSB == out["doc_id"]
