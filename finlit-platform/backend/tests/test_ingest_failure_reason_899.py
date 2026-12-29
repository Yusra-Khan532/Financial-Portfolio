"""22 Dec 2026 (for #899): /api/jobs/ingest (#2168) live at 16:46Z counted 340 of 502 failed loads in 7 days as "failed: no reason recorded". A failed
load kept str(exc) as its reason, which is empty for an exception raised with no message (a bare TimeoutError, asyncio.TimeoutError, CancelledError
caught as Exception in a library, ...). The reason now falls back to the exception's class, so every failure says at least what kind it was."""
import asyncio

import pytest
from test_integration import store  # noqa: F401

from finlit import worker
from finlit.ingest_status import reason_of


class Silent:
    calls = 0

    async def fetch_bundle(self, symbol, statement, low=False):
        raise asyncio.TimeoutError()


def test_a_reasonless_exception_is_named_by_its_class():
    assert worker.failure_text(asyncio.TimeoutError()) == "TimeoutError"
    assert worker.failure_text(RuntimeError("provider did not answer")) == "provider did not answer"
    assert worker.failure_text(RuntimeError("x" * 900)) == "x" * 500
    assert reason_of("failed", {"error": worker.failure_text(asyncio.TimeoutError())}) == "failed: TimeoutError"


@pytest.mark.integration
async def test_a_failed_load_records_its_kind(store):  # noqa: F811
    res = await worker.ingest_one(Silent(), store, "ZZSILENT")
    assert res["status"] == "failed"
    async with store.pool.acquire() as conn:
        errors = await conn.fetchval("SELECT errors FROM ingest_runs WHERE symbol = 'ZZSILENT' ORDER BY started_at DESC LIMIT 1")
    assert reason_of("failed", errors) == "failed: TimeoutError"                        # was "failed: no reason recorded"
