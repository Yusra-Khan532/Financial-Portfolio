"""23 Dec 2026 (for #899; A3-auto, through the coordinator: /api/taxonomy/companies lost the basic industry of many companies after 18 Dec, e.g.
TITAGARH, JWL and ORIRAIL were "Railway Wagons" on 18 Dec and null today, so the Railway Wagons sub-industry had no company live). The cause:
taxonomy.VERSION 2 (#2191, 22 Dec) made the next start place every company again (classify_all), which takes the sub-industry only from a stored
report; a company whose report had been pruned (21 Dec) or never built was placed from its screener row, and the upsert wrote its industry-level
placement over the basic industry it had. Now a placement never replaces known deeper levels with a shallower one that agrees with them above:
the stored levels stay, with their source, note and date, until a source names a different basic industry (or a different industry)."""
from test_integration import store  # noqa: F401


async def _row(store, sym):  # noqa: F811
    async with store.pool.acquire() as conn:
        return dict(await conn.fetchrow("SELECT macro_sector, sector, industry, basic_industry, source, note, rule_version, updated_at "
                                        "FROM company_classification WHERE symbol = $1", sym))


async def _place(store, item):  # noqa: F811
    async with store.pool.acquire() as conn:
        await store._classify(conn, [item])


async def test_a_shallower_placement_never_overwrites_a_known_basic_industry(store):  # noqa: F811
    sym = "ZZWAGON"
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)
    try:
        await _place(store, (sym, "Railway Wagons", None, None, None))                       # 18 Dec: from a stored report's sub-industry
        first = await _row(store, sym)
        assert (first["basic_industry"], first["source"]) == ("Railway Wagons", "basic_industry") and first["industry"]
        await _place(store, (sym, None, first["industry"], None, None))                       # 22 Dec: the report gone, industry level only
        kept = await _row(store, sym)
        assert kept["basic_industry"] == "Railway Wagons" and kept["source"] == first["source"] and kept["note"] == first["note"]
        assert kept["updated_at"] == first["updated_at"]                                    # the value keeps its date
        await _place(store, (sym, None, None, first["sector"], None))                         # sector only: still shallower, still kept
        assert (await _row(store, sym))["basic_industry"] == "Railway Wagons"
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)


async def test_a_source_naming_another_basic_industry_or_industry_still_replaces_it(store):  # noqa: F811
    sym = "ZZMOVE"
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)
    try:
        await _place(store, (sym, "Railway Wagons", None, None, None))
        await _place(store, (sym, "Pharmaceuticals", None, None, None))                       # a different basic industry: replaced
        assert (await _row(store, sym))["basic_industry"] == "Pharmaceuticals"
        await _place(store, (sym, None, "Realty", None, None))                                # a different industry, even shallower: replaced
        r = await _row(store, sym)
        assert r["industry"] == "Realty" and r["basic_industry"] is None
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)


async def _captured_profile(store, sym, profile):  # noqa: F811
    import gzip
    import hashlib
    import json
    body = json.dumps(profile).encode()
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                           "VALUES ($1, 'company-profile', $2, '{}'::jsonb, $3, 200, $4, $5, $6, 1)",
                           f"zz|{sym}|profile", f"/company-profile/{sym}", sym, len(body), hashlib.sha256(body).hexdigest(), gzip.compress(body))


async def test_a_company_without_a_stored_report_takes_its_sub_industry_from_the_captured_profile(store):  # noqa: F811
    """ORIRAIL's sector field says only "Capital Goods"; its sub-industry came from its stored report, pruned on 21 Dec. The FinEdge capture keeps
    every company's profile answer (5,862 of 5,887 captured on 23 Dec): classify_all reads the sub-industry from it when no report is stored."""
    sym = "ZZRAIL"
    async with store.pool.acquire() as conn:
        for t in ("company_classification", "snapshots", "finedge_raw", "scores", "companies"):
            await conn.execute(f"DELETE FROM {t} WHERE symbol = $1", sym)  # nosec B608 - fixed table names
        await conn.execute("INSERT INTO companies (symbol, name, sector) VALUES ($1, 'ZZ Rail', 'Capital Goods')", sym)
    await _captured_profile(store, sym, {"symbol": sym, "name": "ZZ Rail", "sector": "Capital Goods", "industry": "Industrial Manufacturing",
                                         "sub_industry": "Railway Wagons", "macro_sector": "Industrials"})
    try:
        await store.classify_all()
        r = await _row(store, sym)
        assert (r["industry"], r["basic_industry"], r["source"]) == ("Industrial Manufacturing", "Railway Wagons", "basic_industry")
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE finedge_raw SET http_status = 500 WHERE symbol = $1", sym)   # only an answered profile is read
            await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)
        await store.classify_all()
        assert (await _row(store, sym))["basic_industry"] is None
    finally:
        async with store.pool.acquire() as conn:
            for t in ("company_classification", "finedge_raw", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = $1", sym)  # nosec B608 - fixed table names


async def test_the_version_3_re_place_changes_no_level_and_empties_nothing(store):  # noqa: F811
    """The coordinator's check before train 21: the next start places every company again (rule_version < VERSION). With the guard on, no company
    already placed loses a level or goes to NULL, even one whose stored report is gone (as on 22 Dec); a level only moves deeper (the field rule,
    the captured profile) or to what a source names."""
    from finlit import taxonomy
    from finlit.finedge import FinEdgeClient
    from finlit import worker
    from test_integration import make_settings
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
        await worker.ingest_one(client, store, "TCS")
    async with store.pool.acquire() as conn:
        saved = await conn.fetch("SELECT * FROM company_classification")
        await conn.execute("DELETE FROM company_classification")
    try:
        await store.classify_all(force=True)                                              # placed by the rules, reports stored
        async with store.pool.acquire() as conn:
            before = {r["symbol"]: dict(r) for r in await conn.fetch("SELECT symbol, macro_sector, sector, industry, basic_industry FROM company_classification")}
            assert before["RELIANCE"]["basic_industry"] and len(before) > 100
            await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", ["RELIANCE", "TCS"])   # their reports gone, as on 22 Dec
            # and no basic industry in their screener rows or the company list either (ORIRAIL's "Capital Goods"): placed from the rest, one level up
            await conn.execute("UPDATE scores SET sector = NULL, industry = NULL WHERE symbol = ANY($1::text[])", ["RELIANCE", "TCS"])
            await conn.execute("UPDATE companies SET sector = NULL, industry = NULL WHERE symbol = ANY($1::text[])", ["RELIANCE", "TCS"])
            await conn.execute("UPDATE company_classification SET rule_version = $1", taxonomy.VERSION - 1)
        await store.classify_all()                                                        # the next start
        async with store.pool.acquire() as conn:
            after = {r["symbol"]: dict(r) for r in await conn.fetch("SELECT symbol, macro_sector, sector, industry, basic_industry, rule_version FROM company_classification")}
        levels = ("macro_sector", "sector", "industry", "basic_industry")
        emptied = [(s, k) for s, b in before.items() for k in levels if b[k] is not None and after[s][k] is None]
        shallower = [s for s, b in before.items() if sum(after[s][k] is not None for k in levels) < sum(b[k] is not None for k in levels)]
        assert emptied == [] and shallower == []
        assert after["RELIANCE"]["basic_industry"] == before["RELIANCE"]["basic_industry"]   # kept, though its report is gone
        assert all(r["rule_version"] == taxonomy.VERSION for r in after.values()) and set(after) == set(before)
    finally:
        async with store.pool.acquire() as conn, conn.transaction():
            await conn.execute("DELETE FROM company_classification")
            if saved:
                await conn.copy_records_to_table("company_classification", records=[tuple(r.values()) for r in saved], columns=list(saved[0].keys()))
