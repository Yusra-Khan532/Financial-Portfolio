"""A company never built ranks by its live size, and the largest unbuilt ones get their share of each run (27 Dec 2026, for #899, the coordinator's
(a1) and (b)).

/api/jobs/status: "top 2,500: 2,350 of 2,500 stored (94.0%, minimum 95%)", and data-even counted 37 companies above Rs 1,000 crore with no stored
report (MAHLIFE Rs 6,187 crore, INDIASHLTR, SENORES, ...). Their page builds the report while the member waits, and after FinEdge ends (22 Jan 2027
in the code) a missing report can no longer be built from it. Causes found in the code:
- Store.RANKED takes the market cap from `scores` only, written only when a report is built: a company never built ranked after every company with a
  size, outside the top set and prune's kept rank, so never in the nightly set, and stored coverage did not count it;
- the unbuilt companies up to prune's kept rank came after every stale report of the top set, which alone is more than a night.
(a1) The nightly order and stored coverage rank a company with no scores row by its live market value (listing_quotes), unless the share-count check
     (sharecheck, #935) holds a finding on it that no announced number of shares explains; prune keeps RANKED, so its kept set does not move.
(b)  The UNBUILT_PER_RUN largest unbuilt companies up to the kept rank, not attempted within the refresh window, go right after the cited companies:
     taken from the stale top-set part of the same run; the run's length is unchanged.
"""
import inspect
import json
from datetime import timedelta

import pytest
from test_integration import make_settings, store  # noqa: F401

from finlit import stored_coverage, worker
from finlit.finedge import FinEdgeClient
from finlit.store import Store

pytestmark = pytest.mark.integration

BIG, SMALL, OTHER = "ZZLIVEBIG", "ZZLIVESMALL", "ZZLIVETWO"
KEEP = 10                                    # a small kept rank: in the test universe nearly no company has a size, so the old order is by symbol


async def _setup(store):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        for sym, cap in ((BIG, 6187.0), (SMALL, 12.0), (OTHER, 5000.0)):     # never built: no snapshot, no scores row; a live market value only
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
            await conn.execute("DELETE FROM scores WHERE symbol = $1", sym)
            await conn.execute("INSERT INTO listing_quotes (symbol, price, market_cap) VALUES ($1, 100, $2) "
                               "ON CONFLICT (symbol) DO UPDATE SET market_cap = EXCLUDED.market_cap", sym, cap)
        await conn.execute("DELETE FROM mf_meta WHERE key = 'datachecks:last'")
        n = await conn.fetchval("SELECT count(*) FROM companies")
    return n


async def _cleanup(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        for t in ("listing_quotes", "ingest_runs", "snapshots", "companies"):
            await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", [BIG, SMALL, OTHER])  # nosec B608 - fixed table names
        await conn.execute("DELETE FROM mf_meta WHERE key IN ('datachecks:last', $1)", stored_coverage.KEY)


async def _ranks(store, live=True, doubted=()):  # noqa: F811
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT symbol, rn, live_size FROM ({store.ranked_live('$1', '$2')}) x", list(doubted), live)  # nosec B608
        old = {r["symbol"]: r["rn"] for r in await conn.fetch(f"SELECT symbol, rn FROM ({store.RANKED}) x")}  # nosec B608
    return {r["symbol"]: r["rn"] for r in rows}, {r["symbol"] for r in rows if r["live_size"]}, old


async def _findings(store, findings, known=None):  # noqa: F811
    value = {"checks": [{"key": "shares", "findings": findings, "known": known or {f["symbol"]: {} for f in findings}}]}
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO mf_meta (key, value) VALUES ('datachecks:last', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                           json.dumps(value))


async def test_a_never_built_company_ranks_by_its_live_size_and_prune_keeps_its_own_order(store):  # noqa: F811
    await _setup(store)
    try:
        live, by_live, old = await _ranks(store)
        assert old[BIG] > KEEP and old[OTHER] > KEEP and old[SMALL] < old[OTHER]   # before: among the companies with no size, by symbol only
        assert live[BIG] < live[OTHER] <= KEEP and BIG in by_live and OTHER in by_live   # now: by Rs 6,187 and 5,000 crore, inside a kept rank of 10
        assert live[SMALL] > live[OTHER] and live["RELIANCE"] < live[BIG]  # the tiny one below them; a built company keeps its scores size
        same, _, _ = await _ranks(store, live=False)
        assert same == old                                                 # switched off: RANKED's order exactly
        assert "listing_quotes" not in Store.RANKED and "self.RANKED" in inspect.getsource(Store.prune)   # prune's kept rank does not move
    finally:
        await _cleanup(store)


async def _stale_top(store):  # noqa: F811
    """RELIANCE, the only company with a size, is the top set (limit 1); its report made 30 hours old, so it is due again."""
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE snapshots SET generated_at = now() - interval '30 hours' WHERE symbol = 'RELIANCE'")
        await conn.execute("DELETE FROM ingest_runs WHERE symbol = 'RELIANCE'")


async def test_the_nightly_set_takes_it_and_its_share_comes_before_the_stale_top_set(store, monkeypatch):  # noqa: F811
    await _setup(store)
    try:
        await _stale_top(store)
        before = await store.pending_symbols(limit=1, keep=KEEP)
        assert BIG in before and OTHER in before                           # inside the kept rank by their live size: in the nightly set
        assert before.index(BIG) < before.index(OTHER) < before.index("RELIANCE")   # the share: largest first, before the stale top set
        monkeypatch.setattr(Store, "UNBUILT_PER_RUN", 0)
        assert (await store.pending_symbols(limit=1, keep=KEEP))[0] == "RELIANCE"   # without the share: the top set first, as before
    finally:
        await _cleanup(store)


async def test_the_share_is_capped_and_a_company_tried_inside_the_window_waits(store, monkeypatch):  # noqa: F811
    await _setup(store)
    try:
        await _stale_top(store)
        monkeypatch.setattr(Store, "UNBUILT_PER_RUN", 1)
        pend = await store.pending_symbols(limit=1, keep=KEEP)
        assert pend[:2] == [BIG, "RELIANCE"]                               # one place a run: the largest; the stale top set right after it
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, errors, started_at, finished_at) VALUES "
                               "($1, 'consolidated', 'failed', '{\"error\": \"TimeoutError\"}'::jsonb, now() - interval '2 hours', now() - interval '2 hours')", BIG)
        pend = await store.pending_symbols(limit=1, keep=KEEP)
        assert pend[:2] == [OTHER, "RELIANCE"] and BIG in pend             # BIG tried tonight: the place goes to the next; BIG stays in the set
    finally:
        await _cleanup(store)


async def test_no_share_without_a_kept_rank(store):  # noqa: F811
    await _setup(store)
    try:
        pend = await store.pending_symbols()                               # no top set (no limit): every company, the order unchanged by the share
        assert BIG in pend
    finally:
        await _cleanup(store)


async def test_a_doubted_market_value_never_lifts_a_company(store):  # noqa: F811
    await _setup(store)
    try:
        await _findings(store, [{"symbol": SMALL, "level": "amber"}, {"symbol": BIG, "level": "amber"}])
        async with store.pool.acquire() as conn:
            doubted, live = await store.doubted_caps(conn)
        assert live and set(doubted) == {SMALL, BIG}
        ranks, by_live, old = await _ranks(store, doubted=doubted)
        assert BIG not in by_live and ranks[BIG] > KEEP                    # doubted: no size, as before
        assert BIG not in await store.pending_symbols(limit=1, keep=KEEP)
        await _findings(store, [{"symbol": BIG, "level": "green"}], known={BIG: {}, SMALL: {}})   # explained by an announced number of shares
        async with store.pool.acquire() as conn:
            doubted, _ = await store.doubted_caps(conn)
        assert doubted == [SMALL]                                          # known but not shown (beyond the 60 largest): still doubted
        assert BIG in await store.pending_symbols(limit=1, keep=KEEP)
    finally:
        await _cleanup(store)


async def test_an_unreadable_check_uses_no_live_value(store):  # noqa: F811
    await _setup(store)
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO mf_meta (key, value) VALUES ('datachecks:last', '\"broken\"'::jsonb) "
                               "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value")
            doubted, live = await store.doubted_caps(conn)
        assert live is False and doubted == []
        assert BIG not in await store.pending_symbols(limit=1, keep=KEEP)     # the order is RANKED's, as before: never a guess
    finally:
        await _cleanup(store)


async def test_coverage_counts_the_never_built_company_in_its_place(store):  # noqa: F811
    await _setup(store)
    try:
        cov = await stored_coverage.measure(store)
        top = cov["tops"][0]
        assert top["byLiveValue"] >= 3 and top["byLiveValueMissing"] >= 3     # counted as missing where it ranks, not left outside unseen
        names = [m["symbol"] for m in cov["missing"]["largest"]]
        assert BIG in names and next(m for m in cov["missing"]["largest"] if m["symbol"] == BIG)["byLiveValue"]
        assert cov["liveValues"] == {"used": True, "doubted": 0}
    finally:
        await _cleanup(store)


def test_the_share_has_a_default_and_takes_no_new_time():
    assert Store.UNBUILT_PER_RUN == 50
    src = inspect.getsource(worker.ingest_all)
    assert "max_minutes" in src and "UNBUILT" not in src                     # the run's own budget decides its length; the share only orders it
