"""Task #923: results-reader-check and results-reader-xbrl-compare read each filing the way the job does (store.tables_for, A13's dispatch by NSE
industry), and say which reader read it (store.reader_for). The industry comes from company_classification; a company with no row reads by pl.read."""
import asyncio
import json
from datetime import date
from pathlib import Path

import httpx

from finlit.resultsread import check, store as ST, xbrlcmp as C
from test_integration import store  # noqa: F401  (fixture)

LT = json.loads((Path(__file__).parent / "fixtures" / "results_reader_923" / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


class _Conn:
    def __init__(self, industry):
        self.industry, self.seen = industry, []

    async def fetch(self, sql, *a):
        self.seen.append(sql)
        return [{"link": "https://x/f.pdf", "filed": date(2026, 10, 30)}]

    async def fetchrow(self, sql, *a):
        self.seen.append(sql)
        if "company_classification" in sql:
            return {"industry": self.industry} if self.industry else None
        return {"link": "https://x/f.pdf", "filed": date(2026, 10, 30)}

    async def fetchval(self, sql, *a):
        self.seen.append(sql)
        return json.dumps(LT)


class _Store:
    def __init__(self, industry):
        self.conn = _Conn(industry)
        conn = self.conn

        class Ctx:
            async def __aenter__(self_):
                return conn

            async def __aexit__(self_, *e):
                return False
        self.pool = type("P", (), {"acquire": lambda _s: Ctx()})()

    async def get_section(self, symbol, statement, section):
        return (json.dumps({"quarterly": []}).encode(), "etag")


def _spy(monkeypatch):
    calls = []
    real = ST.tables_for

    def spy(industry, pages, filed=None):
        calls.append((industry, filed))
        return real(industry, pages, filed)
    monkeypatch.setattr(ST, "tables_for", spy)
    return calls


def test_the_check_reads_a_bank_by_the_banks_reader_and_names_it(monkeypatch):
    calls = _spy(monkeypatch)
    s = _Store("Banks")
    res = asyncio.run(check.check_company(s, "HDFCBANK", filings=1))
    assert calls == [("Banks", date(2026, 10, 30))]
    assert res["filings"][0]["reader"] == ST.reader_for("Banks") != ST.JOB_READER
    assert all(q.lstrip().upper().startswith("SELECT") for q in s.conn.seen)


def test_a_company_with_no_classification_reads_by_pl_read(monkeypatch):
    calls = _spy(monkeypatch)
    res = asyncio.run(check.check_company(_Store(None), "NEWCO", filings=1))
    assert calls == [(None, date(2026, 10, 30))] and res["filings"][0]["reader"] == ST.JOB_READER


async def _nosleep(_):
    return None


def test_the_xbrl_compare_reads_an_nbfc_by_its_reader_and_names_it(monkeypatch):
    calls = _spy(monkeypatch)

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/api/corporates-financial-results":
            return httpx.Response(200, json=[])
        return httpx.Response(200, text="home")
    res = asyncio.run(C.run(_Store("Finance"), ["BAJFINANCE"], budget=10, transport=httpx.MockTransport(handler), relay=None, sleep=_nosleep))
    assert calls == [("Finance", date(2026, 10, 30))]
    assert res["companies"]["BAJFINANCE"]["reader"] == ST.reader_for("Finance")


async def test_the_industry_query_runs_on_the_real_table(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        had = await conn.fetchrow("SELECT industry FROM company_classification WHERE symbol = 'ZZBANK923'")
        await conn.execute("INSERT INTO company_classification (symbol, industry, rule_version) VALUES ('ZZBANK923', 'Banks', 0) ON CONFLICT (symbol) DO NOTHING")
        try:
            assert await check.industry_of(conn, "ZZBANK923") == "Banks"
            assert await check.industry_of(conn, "ZZNONE923") is None
        finally:
            if had is None:
                await conn.execute("DELETE FROM company_classification WHERE symbol = 'ZZBANK923'")


def test_an_empty_read_says_so_without_sending_lenders_elsewhere(monkeypatch):
    """Banks and NBFCs are read here now (#2461): a filing with no table read is said to be that, a scan the likely cause, no other owner named."""
    monkeypatch.setattr(ST, "tables_for", lambda industry, pages, filed=None: [])

    def handler(req):
        return httpx.Response(404) if req.url.path == "/robots.txt" else httpx.Response(200, text="home")
    res = asyncio.run(C.run(_Store("Banks"), ["SCANBANK"], budget=10, transport=httpx.MockTransport(handler), relay=None, sleep=_nosleep))
    assert res["companies"]["SCANBANK"]["status"] == "no results table read (a scan may hold no text)"
