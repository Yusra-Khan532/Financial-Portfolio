"""23 Dec 2026 (the coordinator, from A3-auto's report 235, Railway Wagons): FinLit held no shareholding pattern for JWL (Jupiter Wagons) or
TITAGARH; only ORIRAIL had one. Both are listed and file every quarter. The cause: the batch reads (the industry facts, the index screen) took a
company's shareholding only from its stored report (snapshots, section 'ownership'), and the reports of companies nobody had opened were pruned on
21 Dec (or never built), so the two read as "no shareholding filing in FinLit's data yet" while the FinEdge capture held their answers. Now a
company with no stored ownership section is read from the capture's newest answered shareholding pattern (finedge_raw, the same provider answer
the report is built from, normalised the same way); a stored section still wins, and a failed or empty answer is never used."""
import gzip
import hashlib
import json

import pytest

from finlit import holdings_screen as H
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

PATTERN = {"stock_symbol": "ZZWAG", "company_name": "Zz Wagons Ltd", "status": "Success", "columns": ["Mar 2026", "Jun 2026", "Sep 2026"],
           "rows": [{"catagory": "Indian", "name": "Indian", "data": {"Mar 2026": 50.0, "Jun 2026": 50.0, "Sep 2026": 49.5}},
                    {"catagory": "InstitutionsForeign", "name": "Foreign institutions", "data": {"Mar 2026": 10.0, "Jun 2026": 11.0, "Sep 2026": 12.0}},
                    {"catagory": "InstitutionsDomestic", "name": "Domestic institutions", "data": {"Mar 2026": 8.0, "Jun 2026": 8.5, "Sep 2026": 9.0}},
                    {"catagory": "NonInstitutions", "name": "Non-institutions", "data": {"Mar 2026": 32.0, "Jun 2026": 30.5, "Sep 2026": 29.5}}]}
SYMS = ("ZZWAG", "ZZWAGB", "ZZWAGC")


async def _captured(conn, sym, body, status=200, key="a"):
    raw = json.dumps(body).encode()
    await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                       "VALUES ($1, 'shareholdings:pattern', $2, '{\"period\": \"quarterly\"}'::jsonb, $3, $4, $5, $6, $7, 1)",
                       f"zz|{sym}|pattern|{key}", f"/shareholdings/pattern/{sym}", sym, status, len(raw), hashlib.sha256(raw).hexdigest(),
                       gzip.compress(raw))


async def _clean(conn):
    for t in ("snapshots", "finedge_raw", "company_classification", "companies"):
        await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(SYMS))  # nosec B608 - fixed table names


@pytest.mark.integration
async def test_a_company_with_no_stored_report_is_read_from_the_captured_shareholding(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _captured(conn, "ZZWAG", PATTERN)
        stored = {"periods": ["Jun 2026", "Sep 2026"], "series": {"promoters": [70.0, 70.0], "fii": [1.0, 2.0]}}   # B has a stored report: it wins
        await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('ZZWAGB', 'consolidated', 'ownership', $1, 'e', now())",
                           json.dumps(stored))
        await _captured(conn, "ZZWAGB", PATTERN)
        await _captured(conn, "ZZWAGC", PATTERN, status=500)                          # only an answered pattern is read
        await _captured(conn, "ZZWAGC", {"status": "Success", "columns": [], "rows": []}, key="b")   # and never an empty one
        try:
            owns, _structs, newest = await H.load_symbols(conn, list(SYMS))
            assert owns["ZZWAG"]["periods"] == ["Mar 2026", "Jun 2026", "Sep 2026"]
            assert owns["ZZWAG"]["series"]["promoters"] == [50.0, 50.0, 49.5] and owns["ZZWAG"]["series"]["fii"] == [10.0, 11.0, 12.0]
            assert owns["ZZWAG"]["capturedAt"]                                         # says where it came from
            assert owns["ZZWAGB"]["series"]["promoters"] == [70.0, 70.0] and "capturedAt" not in owns["ZZWAGB"]
            assert "ZZWAGC" not in owns
            assert newest is not None
            pair, why = H.series_pair(owns["ZZWAG"], "fii", H.quarter_key("Jun 2026"), H.quarter_key("Sep 2026"))
            assert pair == (11.0, 12.0) and why is None
        finally:
            await _clean(conn)


@pytest.mark.integration
async def test_the_industry_facts_route_counts_the_captured_company(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await _clean(conn)
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('ZZWAG', 'Zz Wagons Ltd')")
        await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                           "VALUES ('ZZWAG', 'Zz Macro', 'Zz Sector', 'Zz Industry', 'Zz Wagons Basic', 'test', 1)")
        await _captured(conn, "ZZWAG", PATTERN)
    try:
        async with new_client(app) as out:
            r = await out.get("/api/industry-facts/ownership", params={"level": "basic_industry", "name": "Zz Wagons Basic"})
            assert r.status_code == 200
            body = r.json()
            assert body["to"] == "Sep 2026" and body["from"] == "Jun 2026"
            assert body["companies"][0]["holders"]["promoter"] == {"from": 50.0, "to": 49.5, "change": -0.5}
    finally:
        async with app.state.store.pool.acquire() as conn:
            await _clean(conn)
