"""12 Dec 2026: the background AI features keep what each call cost (ai_cost_log, finlit/ai/costlog.py). Before, the concall AI summary, the portfolio
AI summary and the document search threw away the token counts their replies carry, so their cost could not be reported. Made-up data only."""
from __future__ import annotations

import dataclasses
import json
from datetime import date
from types import SimpleNamespace as NS

import httpx
import pytest

from finlit.ai import costlog
from finlit.ask import api as ask_api
from finlit.ask import passages
from finlit.concall import api as concall_api
from finlit.swot import api as swot_api
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


def usage(i=1000, o=200, cr=0, cw=0):
    return NS(input_tokens=i, output_tokens=o, cache_read_input_tokens=cr, cache_creation_input_tokens=cw)


class FakeCreate:
    """A model client whose reply carries token counts, as the real one does."""

    def __init__(self, text, u=None):
        self.text, self.u, self.calls = text, u, []
        self.messages = self

    async def create(self, **params):
        self.calls.append(params)
        return NS(content=[NS(text=self.text)], stop_reason="end_turn", usage=self.u or usage())


async def rows(app, feature):
    async with app.state.store.pool.acquire() as conn:
        return [dict(r) for r in await conn.fetch("SELECT * FROM ai_cost_log WHERE feature = $1 ORDER BY id", feature)]


async def clean(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_cost_log")


# ------------------------------------------------------------------------------------------------------------------ pure

def test_the_token_counts_are_read_from_each_providers_reply():
    assert costlog.anthropic_usage(NS(usage=usage(1200, 300, 50, 10))) == {"input": 1200, "output": 300, "cache_read": 50, "cache_write": 10}
    assert costlog.anthropic_usage(NS(content=[])) == {}                                         # a reply without counts writes nothing
    assert costlog.perplexity_usage({"usage": {"prompt_tokens": 5000, "total_tokens": 5000}}) == {"input": 5000, "output": 0}
    got = costlog.perplexity_usage({"usage": {"prompt_tokens": 5000, "total_tokens": 5000, "cost": {"total_cost": 0.0001}}})
    assert got["cost_micro"] == 100                                                             # Perplexity's own price, kept as exact
    assert costlog.perplexity_usage({}) == {} and costlog.perplexity_usage(None) == {}


def test_the_price_is_the_providers_own_or_the_price_list():
    assert costlog.price("pplx-embed-v2-context-0.6b", {"input": 1_000_000}) == 0.02
    assert costlog.price("pplx-embed-v2-context-0.6b", {"input": 1_000_000, "cost_micro": 25_000}) == 0.025
    # Claude: the same price list as FinLit AI's own answers (ask/engine.py)
    from finlit.ask import engine
    u = {"input": 1000, "output": 200}
    assert costlog.price("claude-haiku-5-5", u) == engine.cost("claude-haiku-5-5", u) > 0


def test_every_feature_has_a_name_for_the_console():
    # task #751 A1 added "mf-swot" (the fund page's AI summary); task #780 (plan F0) every other outside call, measured through ai/ledger.py
    assert set(costlog.FEATURES) == {"concall-summary", "portfolio-summary", "doc-embed", "doc-query", "doc-search-test", "mf-swot",
                                     "doc-articles", "doc-kpis", "answer-check", "bank-check", "fact-check", "rerank", "earnings-call",
                                     "company-brief", "router"}


# ------------------------------------------------------------------------------------------------------------------ each feature writes its row

@pg
async def test_the_concall_summary_keeps_its_cost(app, monkeypatch):  # noqa: F811
    await clean(app)
    fake = FakeCreate("## Revenue\n- Revenue grew 12% in the quarter (p. 1)", usage(4000, 600))
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-cost-cc")
    ask_api._clients["sk-cost-cc"] = fake
    try:
        row = {"kind": "transcript", "symbol": "TESTCC", "filed": date(2026, 11, 30)}
        text = await concall_api._write_summary(NS(app=app), row, ["Revenue grew 12% in the quarter."], "Test Co")
    finally:
        ask_api._clients.pop("sk-cost-cc", None)
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
    assert text and fake.calls
    got = await rows(app, "concall-summary")
    assert len(got) == len(fake.calls) and got[0]["provider"] == "claude" and got[0]["model"] == fake.calls[0]["model"]
    assert got[0]["input"] == 4000 and got[0]["output"] == 600 and float(got[0]["cost_usd"]) > 0 and got[0]["exact"] is False


@pg
async def test_the_portfolio_summary_keeps_its_cost_and_names_its_model(app):  # noqa: F811
    await clean(app)
    fake = FakeCreate(json.dumps({"headline": "x", "points": {}}), usage(2500, 400))
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-cost-pf")
    ask_api._clients["sk-cost-pf"] = fake
    try:
        call = await swot_api.model_call(app)
        await call("system", "user")
    finally:
        ask_api._clients.pop("sk-cost-pf", None)
        app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
    got = await rows(app, "portfolio-summary")
    assert len(got) == 1 and got[0]["input"] == 2500 and got[0]["output"] == 400 and float(got[0]["cost_usd"]) > 0
    assert call.model == fake.calls[0]["model"] == got[0]["model"]           # the summary can now say which model wrote it


@pg
async def test_document_search_keeps_the_cost_of_each_embedding_request(app):  # noqa: F811
    await clean(app)

    def reply(request):
        n = len(json.loads(request.content)["input"]) if isinstance(json.loads(request.content)["input"], list) else 1
        return httpx.Response(200, json={"data": [{"embedding": ""}] * n, "usage": {"prompt_tokens": 3000, "total_tokens": 3000, "cost": {"total_cost": 0.00006}}})
    async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as c:
        await passages._embed(c, "pplx-test", [["one passage"]], "document")
        await passages._embed(c, "pplx-test", "what did the company say", "query")
    doc, query = await rows(app, "doc-embed"), await rows(app, "doc-query")
    assert len(doc) == 1 and len(query) == 1 and doc[0]["provider"] == "perplexity" and doc[0]["model"] == passages.EMBED_MODEL
    assert doc[0]["input"] == 3000 and float(doc[0]["cost_usd"]) == 0.00006 and doc[0]["exact"] is True


@pg
async def test_the_weekly_search_test_keeps_the_cost_of_its_questions(app):  # noqa: F811
    await clean(app)
    fake = FakeCreate("What revenue growth did the company report?", usage(900, 30))
    q = await passages._write_question(fake, "claude-haiku-5-5", {"symbol": "TESTCC", "text": "Revenue grew.", "link": "x", "page": 1})
    assert q
    got = await rows(app, "doc-search-test")
    assert len(got) == 1 and got[0]["input"] == 900 and got[0]["model"] == "claude-haiku-5-5"


@pg
async def test_a_reply_without_counts_or_a_broken_table_never_breaks_the_feature(app):  # noqa: F811
    await clean(app)
    await costlog.log_call("concall-summary", "claude", "claude-haiku-5-5", {})
    assert await rows(app, "concall-summary") == []

    class Broken:
        def acquire(self):
            raise RuntimeError("database down")
    await costlog.log_call("concall-summary", "claude", "claude-haiku-5-5", {"input": 10}, pool=Broken())      # no exception


# ------------------------------------------------------------------------------------------------------------------ the administrators' read

@pg
async def test_administrators_read_the_cost_per_feature_and_others_cannot(app):  # noqa: F811
    await clean(app)
    for _ in range(3):
        await costlog.log_call("concall-summary", "claude", "claude-haiku-5-5", {"input": 4000, "output": 600})
    await costlog.log_call("doc-embed", "perplexity", passages.EMBED_MODEL, {"input": 3000, "cost_micro": 60})
    async with new_client(app) as anon:
        assert (await anon.get("/api/admin/ai-costs")).status_code in (401, 403)
    a = await admin_with_mfa(app, "costs-admin@example.com")
    r = await a.get("/api/admin/ai-costs", params={"days": 7})
    assert r.status_code == 200 and r.headers["cache-control"].startswith("no-store")
    body = r.json()
    by = {f["feature"]: f for f in body["features"]}
    assert by["concall-summary"]["calls"] == 3 and by["concall-summary"]["label"] == "Concall AI summary"
    assert by["concall-summary"]["perCall"] == round(by["concall-summary"]["cost"] / 3, 6) > 0
    assert by["doc-embed"]["cost"] == 0.00006 and body["total"] == round(by["concall-summary"]["cost"] + 0.00006, 6)
    assert "@" not in json.dumps(body)                                                         # no member is named
    await clean(app)
