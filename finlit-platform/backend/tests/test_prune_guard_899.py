"""For #899 (21 Dec 2026, the coordinator's decision, launch 25 Dec): prune's run of 20 Dec dropped the stored reports of 240 companies outside the
top set, 206 of them of ₹100 Cr or more, whose pages then had scores but no financials. Prune now never drops a company (i) of ₹1,000 Cr or more
(PRUNE_KEEP_MCAP_CR), (ii) with results in its feed in the last 30 days, or (iii) inside the group of a Learn doc with a Full report; each kept
company is counted by its reason (kept_by_guard). A small company nobody opened, with no results and in no deep report, still goes."""
import json
from datetime import date, timedelta

from finlit.learn import groups, nightfacts

from test_integration import store  # noqa: F401


async def _company(conn, sym, mcap, cls=None):
    await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
    await conn.execute("INSERT INTO scores (symbol, statement, model, name, market_cap, metrics, updated_at) VALUES ($1, 'consolidated', 'v1', $1, $2, '{}'::jsonb, now()) "
                       "ON CONFLICT (symbol, statement, model) DO UPDATE SET market_cap = EXCLUDED.market_cap", sym, mcap)
    await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'summary', $2, 'p899', now()) "
                       "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", sym, json.dumps({"meta": {}}))
    await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)
    c = cls or {"macro_sector": "ZZ Macro", "sector": "ZZ Sector", "industry": "ZZ Industry", "basic_industry": "ZZ Basic"}
    await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                       "VALUES ($1, $2, $3, $4, $5, 'test', 1)", sym, c["macro_sector"], c["sector"], c["industry"], c["basic_industry"])


async def test_prune_keeps_each_guarded_company_by_its_reason_and_still_drops_a_small_unopened_one(store):  # noqa: F811
    g = groups.of(nightfacts.full_report_docs()[0])                       # a real deep report's group
    in_report = {"macro_sector": "ZZ Macro", "sector": "ZZ Sector", "industry": "ZZ Industry", "basic_industry": "ZZ Basic"}
    if g["level"] == "sub":
        in_report.update(industry=g["industry"], basic_industry=g["value"])
    else:
        in_report[g["column"]] = g["value"]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZPG%'")
        await _company(conn, "ZZPG_BIG", 12372.59)                         # (i) Bikaji's size
        await _company(conn, "ZZPG_RES", 400.0)                            # (ii) results filed 10 days ago
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, item_date, auto, dedupe) "
                           "VALUES ('result', 'ZZ results', 'ZZPG_RES', 'ZZ', 'Exchange filing', $1, true, 'zzpg-res')", date.today() - timedelta(days=10))
        await _company(conn, "ZZPG_DOC", 300.0, in_report)                 # (iii) inside a deep report's group
        await _company(conn, "ZZPG_SMALL", 150.0)                          # none of them: still dropped
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, item_date, auto, dedupe) "
                           "VALUES ('result', 'ZZ old results', 'ZZPG_SMALL', 'ZZ', 'Exchange filing', $1, true, 'zzpg-old')", date.today() - timedelta(days=45))
    await store.redis.delete("viewed")
    try:
        out = await store.prune(keep_top=0)
        async with store.pool.acquire() as conn:
            left = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE symbol LIKE 'ZZPG%'")}
        assert left == {"ZZPG_BIG", "ZZPG_RES", "ZZPG_DOC"}, left
        assert out["kept_by_guard"]["mcap"] >= 1 and out["kept_by_guard"]["results"] >= 1 and out["kept_by_guard"]["report"] >= 1
        async with store.pool.acquire() as conn:
            assert await store.prune_guard(conn, ["ZZPG_BIG", "ZZPG_RES", "ZZPG_DOC", "ZZPG_SMALL"]) == {"ZZPG_BIG": "mcap", "ZZPG_RES": "results",
                                                                                                        "ZZPG_DOC": "report"}
            assert await store.prune_guard(conn, ["ZZPG_BIG"], keep_mcap_cr=20000) == {}           # the threshold is a setting
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZPG%'")
            await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'ZZPG%'")
            await conn.execute("DELETE FROM scores WHERE symbol LIKE 'ZZPG%'")
            await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZPG%'")
            await conn.execute("DELETE FROM companies WHERE symbol LIKE 'ZZPG%'")


def test_prunes_keep_is_its_own_setting_2500_by_default_and_never_below_the_ingest_set():
    """The server had INGEST_LIMIT=500, so prune kept 500 and 484 of the top 2,500 had no stored report."""
    from finlit.worker import PRUNE_KEEP_DEFAULT, prune_keep
    assert PRUNE_KEEP_DEFAULT == 2500
    assert prune_keep({"INGEST_LIMIT": "500"}) == 2500                     # the live server: the ingest set stays 500, prune keeps 2,500
    assert prune_keep({"PRUNE_KEEP": "3000", "INGEST_LIMIT": "500"}) == 3000
    assert prune_keep({"PRUNE_KEEP": "300", "INGEST_LIMIT": "500"}) == 500   # never below the nightly ingest's set
    assert prune_keep({}) == 2500 and prune_keep({"PRUNE_KEEP": "x"}) == 2500
