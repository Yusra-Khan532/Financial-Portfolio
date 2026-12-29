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


async def _captured(conn, sym):
    """The FinEdge capture holds this company's annual P&L (finedge_plan state 'ok'): a verified copy its report can be rebuilt from."""
    await conn.execute("INSERT INTO finedge_plan (req_key, tier, endpoint, path, symbol, basis, state) VALUES ($1, 2, 'financials:pl:annual', "
                       "'/financials/' || $2, $2, 'c', 'ok') ON CONFLICT (req_key) DO UPDATE SET state = 'ok'", f"zz|{sym}|pl", sym)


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
        await _captured(conn, "ZZPG_SMALL")                                # (22 Dec 2026: its statements are held in the capture, so it may go)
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
            assert out["droppedCount"] >= 1 and {"symbol": "ZZPG_SMALL", "reason": out["dropped"][0]["reason"]} in out["dropped"]
            # the threshold is a setting: above it the size no longer keeps the company (22 Dec 2026: with no copy in the capture, that rule does)
            assert await store.prune_guard(conn, ["ZZPG_BIG"], keep_mcap_cr=20000) == {"ZZPG_BIG": "no-copy"}
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZPG%'")
            await conn.execute("DELETE FROM finedge_plan WHERE symbol LIKE 'ZZPG%'")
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


async def test_a_company_whose_statements_are_not_in_the_capture_is_never_dropped_and_each_drop_says_why(store):  # noqa: F811
    """22 Dec 2026 (for #899, the owner's rule "no delete without a verified copy"; the coordinator after the 21 Dec prune dropped about 400 reports):
    prune drops a company's stored report only when the FinEdge capture holds its statements (it can be rebuilt with no FinEdge call); otherwise it
    keeps it ("no-copy"). Each drop is named with its reason in the run result (dropped, droppedCount; /api/mf/status run:prune)."""
    async with store.pool.acquire() as conn:
        await _company(conn, "ZZPC_HELD", 150.0)
        await _captured(conn, "ZZPC_HELD")
        await _company(conn, "ZZPC_NOCOPY", 150.0)                         # small, unopened, no results, no report: but no copy anywhere
        await conn.execute("INSERT INTO finedge_plan (req_key, tier, endpoint, path, symbol, basis, state) VALUES ('zz|ZZPC_NOCOPY|pl', 2, "
                           "'financials:pl:annual', '/financials/ZZPC_NOCOPY', 'ZZPC_NOCOPY', 'c', 'pending') ON CONFLICT (req_key) DO NOTHING")   # not yet answered
    await store.redis.delete("viewed")
    try:
        out = await store.prune(keep_top=0)
        async with store.pool.acquire() as conn:
            left = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE symbol LIKE 'ZZPC%'")}
            assert left == {"ZZPC_NOCOPY"}, left
            assert (await store.prune_guard(conn, ["ZZPC_NOCOPY"])) == {"ZZPC_NOCOPY": "no-copy"}
        assert out["kept_by_guard"].get("no-copy", 0) >= 1
        mine = [d for d in out["dropped"] if d["symbol"].startswith("ZZPC")]
        assert mine == [{"symbol": "ZZPC_HELD", "reason": mine[0]["reason"]}] and "held in the FinEdge capture" in mine[0]["reason"]
        assert out["droppedCount"] == out["companies"] >= 1
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM finedge_plan WHERE symbol LIKE 'ZZPC%'")
            await conn.execute("DELETE FROM snapshots WHERE symbol LIKE 'ZZPC%'")
            await conn.execute("DELETE FROM scores WHERE symbol LIKE 'ZZPC%'")
            await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZPC%'")
            await conn.execute("DELETE FROM companies WHERE symbol LIKE 'ZZPC%'")
