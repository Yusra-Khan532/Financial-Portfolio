"""A source that refuses FinLit's reader is not asked again (21 Dec 2026).

PIB (pib.gov.in) answered the weekly drift check with HTTP 403 on 21 Dec 2026 and the alt-data reader with 403 on 18 Dec; the server's own reads
never succeeded. Its register entry is retired, so neither the world-wire job nor the weekly drift check (which runs with --all) sends it a
request. The other official sources and world-wire's schedule are unchanged. No test reaches the network."""
import pytest

from finlit.world import drift, register, wire
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import mock_http
from test_world_wire import NOW, SEED, _reset, all_hosts

PIB_HOSTS = {"pib.gov.in", "www.pib.gov.in"}


def test_pib_is_retired_with_its_refusal_written_down():
    pib = SEED["pib-rss"]
    assert pib["status"] == "retired" and "403" in pib["note"] and "21 Dec 2026" in pib["note"]
    assert not register.validate(register.seed())
    # only PIB left: every other official wire source keeps its status and its pace
    wired = {sid: s for sid, s in SEED.items() if register.is_wire(s)}
    assert sum(1 for s in wired.values() if s["status"] == "active") == 19
    assert SEED["rbi-press"]["status"] == "active" and SEED["rbi-press"]["refresh_s"] == 300


@pytest.mark.asyncio
async def test_the_wire_job_does_not_ask_a_retired_source(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT status FROM world_sources WHERE id = 'pib-rss'") == "retired"
    assert "pib-rss" not in {r["id"] for r in await wire.wire_rows(store)}
    seen = []
    async with mock_http(all_hosts(), seen) as http:           # PIB would answer here: it is still not asked
        out = await wire.run(store, http=http, now=NOW, summaries=False)
    assert out["read"] == 19 and not out["failed"]
    assert not [r for r in seen if r.url.host in PIB_HOSTS]
    # nor at any later run
    seen = []
    async with mock_http(all_hosts(), seen) as http:
        await wire.run(store, http=http, now=NOW.replace(hour=NOW.hour + 1), summaries=False)
    assert not [r for r in seen if r.url.host in PIB_HOSTS]


@pytest.mark.asyncio
async def test_the_weekly_drift_check_does_not_ask_a_retired_source(monkeypatch):
    seen = []
    monkeypatch.setattr(drift, "Http", lambda **kw: mock_http(all_hosts(), seen))
    rows = await drift.check(include_planned=True)              # the workflow's --all
    assert "pib-rss" not in {r["id"] for r in rows}
    assert {"rbi-press", "sebi-rss"} <= {r["id"] for r in rows}
    assert not [r for r in seen if r.url.host in PIB_HOSTS]
