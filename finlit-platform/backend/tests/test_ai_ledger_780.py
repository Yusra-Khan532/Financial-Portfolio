"""FinLit AI plan F0 (task #780): every outside AI call measured at one choke point, batched, rolled up per feature."""
import asyncio
from types import SimpleNamespace

import httpx
import pytest

from finlit.ai import ledger as L
from test_integration import store  # noqa: F401  (fixture)


def test_outcomes_and_the_row_hold_counts_only():
    assert L.outcome_of(asyncio.TimeoutError()) == L.outcome_of(asyncio.CancelledError()) == "timeout"
    assert L.outcome_of(type("RateLimitError", (Exception,), {})()) == "quota"
    assert L.outcome_of(ValueError("x")) == "error"
    r = L.row("doc-articles", "Claude", "claude-haiku-4-5", {"input": 1000, "output": 200}, 1.234, "ok", "job:doc-articles")
    assert r[1:6] == ("doc-articles", "claude", "claude-haiku-4-5", 1000, 200) and r[10] == 1.23 and r[11:] == ("job:doc-articles", "ok")
    assert r[8] > 0                                                   # priced from FinLit's list
    bad = L.row("router:impact", "Workers AI!", "m", None, 0.5, "weird", "")
    assert bad[2] == "workers-ai" and bad[4] == 0 and bad[8] == 0.0 and bad[12] == "error"
    assert len(r) == 13 and not any(isinstance(x, str) and len(x) > 80 for x in r)


class Msg:
    usage = SimpleNamespace(input_tokens=500, output_tokens=50, cache_read_input_tokens=0, cache_creation_input_tokens=0)


class Client:
    def __init__(self, fail=None):
        self.fail = fail
        self.messages = self

    async def create(self, **k):
        if self.fail:
            raise self.fail
        return Msg()


@pytest.mark.integration
async def test_calls_are_written_in_one_batch_rolled_up_and_read_by_feature(store):  # noqa: F811
    L.use_pool(store.pool)
    L._buf[:] = []                     # rows other tests' calls left in this process are not this test's
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_cost_log WHERE route LIKE 'test780:%'")
        await conn.execute("DELETE FROM ai_cost_daily WHERE feature LIKE 't780-%'")
    try:
        await L.anthropic(Client(), "t780-articles", route="test780:a", model="claude-haiku-4-5", max_tokens=10, messages=[])
        with pytest.raises(ValueError):
            await L.anthropic(Client(ValueError("down")), "t780-articles", route="test780:a", model="claude-haiku-4-5")

        def handler(req):
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": "STOP"}],
                                             "usageMetadata": {"promptTokenCount": 800, "candidatesTokenCount": 40}})
        from finlit.earnings.provider import GeminiProvider
        g = GeminiProvider("k", "gemini-2.5-flash", transport=httpx.MockTransport(handler), feature="t780-brief")
        assert await g.generate("s", "u") == "{}"
        L._buf[:] = [(*r[:11], "test780:" + r[11], r[12]) for r in L._buf]       # mark the test's rows
        assert len(L._buf) == 3
        assert await L.flush() == 3 and L._buf == []
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT feature, provider, outcome, input, output FROM ai_cost_log WHERE route LIKE 'test780:%' ORDER BY id")
        assert [tuple(r) for r in rows] == [("t780-articles", "claude", "ok", 500, 50), ("t780-articles", "claude", "error", 0, 0),
                                            ("t780-brief", "gemini", "ok", 800, 40)]
        got = await L.rollup(store.pool)
        assert got["status"] == "ok" and got["rows"] >= 2
        again = await L.rollup(store.pool)               # rewritten, never added twice
        by = {f["feature"]: f for f in (await L.by_feature(store.pool))["features"]}
        assert by["t780-articles"]["today"]["calls"] == 2 and by["t780-articles"]["week"]["failed"] == 1 and again["rows"] == got["rows"]
        assert by["t780-brief"]["providers"] == ["gemini"] and by["t780-brief"]["month"]["inputTokens"] == 800
    finally:
        L._buf[:] = []
        L.use_pool(None)
        async with store.pool.acquire() as conn:      # the test database only
            await conn.execute("DELETE FROM ai_cost_log WHERE route LIKE 'test780:%'")
            await conn.execute("DELETE FROM ai_cost_daily WHERE feature LIKE 't780-%'")


async def test_a_database_that_does_not_answer_keeps_the_rows_for_the_next_batch():
    class Broken:
        def acquire(self):
            raise ConnectionError("down")
    L.use_pool(Broken())
    try:
        L._buf[:] = [L.row("x", "claude", "m", {"input": 1}, 1.0, "ok", "r")]
        assert await L.flush() == 0 and len(L._buf) == 1
    finally:
        L._buf[:] = []
        L.use_pool(None)
