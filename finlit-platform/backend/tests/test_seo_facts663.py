"""Task #663 (search pipeline S3): every company page carries the company's own figures, not only the companies whose full report is stored.

The facts record the page reads is kept on its own (table seo_facts): written whenever a report is built, full or slim, and just before the prune drops a
report; read only when the company has no stored report. The company figures here are made up (test_seo_company.sections), except the
integration tests, which load the recorded provider fixtures of a listed company exactly as the other integration tests do."""
import copy
import json
import re

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo, seofacts
from finlit.web import mount_frontend
from test_seo import BASE, INDEX
from test_seo_company import GROUP, sections


def test_the_kept_record_is_the_page_s_own_facts_and_the_report_is_not_changed():
    snap = sections()
    before = copy.deepcopy(snap)
    facts = seofacts.build(snap)
    assert snap == before                                                     # the report that is saved next to it keeps every part
    assert facts == seo.company_facts(sections())                             # the same record the page built from the stored report
    text = json.dumps(facts)
    for gated in ("GOLD-ONLY-STRENGTH", "SILVER-ONLY-WATCHOUT", "GOLD-ONLY-RETURN"):
        assert gated not in text, gated
    assert facts["metrics"]["pe"] == {"v": 25.4, "p": "As of 26 Nov 2026"} and facts["priceDay"] == "2026-11-26"   # each figure keeps its own date
    assert len(text.encode()) < 3000                                          # small: about 2 KB a company
    assert seofacts.build({"financials": snap["financials"]}) is None        # no summary, no record


def test_the_basis_shown_is_the_company_s_own_else_whichever_is_kept():
    assert seofacts.pick({"consolidated", "standalone"}, True) == "consolidated"
    assert seofacts.pick({"consolidated", "standalone"}, False) == "standalone"
    assert seofacts.pick({"standalone"}, True) == "standalone" and seofacts.pick(set(), True) is None


class Conn:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    async def execute(self, q, *a, **k):
        if self.fail:
            raise RuntimeError("database is gone")
        self.calls.append((q, a))


class Acq:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class FakeStore:
    def __init__(self, fail=False):
        self.conn, self.asked = Conn(fail), []
        self.pool = type("P", (), {"acquire": lambda _s: Acq(self.conn)})()

    async def peer_rows(self, symbols):
        self.asked.append(symbols)
        return [{"symbol": s, "name": f"{s.title()} Ltd"} for s in symbols]


async def test_a_slim_build_keeps_its_record_with_the_peers_names():
    snap = sections()
    snap["peers"] = {"symbols": ["PEERA", "PEERB"]}                           # a slim build: the peers' symbols, not their names
    st = FakeStore()
    assert await seofacts.keep(st, "exind", "consolidated", snap) is True
    assert st.asked == [["PEERA", "PEERB"]] and "items" not in snap["peers"]
    (q, (sym, statement, body, digest)), = st.conn.calls
    assert "INSERT INTO seo_facts" in q and "ON CONFLICT (symbol, statement) DO UPDATE" in q and (sym, statement) == ("EXIND", "consolidated")
    assert json.loads(body)["peers"] == [{"symbol": "PEERA", "name": "Peera Ltd"}, {"symbol": "PEERB", "name": "Peerb Ltd"}]
    assert digest == seofacts.digest(json.loads(body))                       # task #664: what tells a changed company from a new price


async def test_keeping_the_record_never_fails_the_load():
    assert await seofacts.keep(FakeStore(fail=True), "EXIND", "consolidated", sections()) is False
    assert await seofacts.keep(FakeStore(), "EXIND", "consolidated", {"summary": "not a report"}) is False


@pytest.fixture
def kept_only(tmp_path):
    """A company with no stored report (scored in bulk, or its report pruned) and a kept facts record."""
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()
    asked = []

    class C:
        async def fetchrow(self, q, sym):
            return {"name": "Example Industries Ltd", "sector": "Industrials", "has_consolidated": True} if sym in ("EXIND", "NOFACTS") else None

        async def fetch(self, q, *a):
            asked.append(q)
            if "FROM snapshots" in q:
                return []
            assert "FROM seo_facts" in q
            if a[0] != "EXIND":
                return []
            return [{"statement": "consolidated", "facts": json.dumps(seofacts.build(sections()))},
                    {"statement": "standalone", "facts": json.dumps({"metrics": {"pe": {"v": 999.0, "p": "x"}}})}]

    class S:
        public_site_url = BASE

    class Redis:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    app.state.settings = S()
    app.state.store = type("St", (), {"pool": type("P", (), {"acquire": lambda _s: Acq(C())})(), "redis": Redis()})()
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test"), asked


def no_identity(monkeypatch, isins=None, names=None):
    from finlit import company_names, isin as isin_mod

    async def isins_of(app):
        return isins or {}

    async def names_of(app):
        return names or {}
    monkeypatch.setattr(isin_mod, "symbol_isins", isins_of)
    monkeypatch.setattr(company_names, "completed", names_of)


async def test_a_company_without_a_stored_report_shows_its_kept_figures(kept_only, monkeypatch):
    from finlit import sector_api
    monkeypatch.setattr(sector_api, "group_of", lambda sym: GROUP)
    no_identity(monkeypatch)
    client, asked = kept_only
    seo._cache.clear()
    r = await client.get("/stocks/EXIND")
    assert r.status_code == 200 and "How healthy is Example Industries financially?" in r.text
    assert "25.40" in r.text and "999" not in r.text                         # the company's own basis (consolidated)
    assert '<a href="/sectors/industrial-machinery">' in r.text and '<a href="/stocks/PEERA">' in r.text
    assert [("snapshots" in q, "seo_facts" in q) for q in asked] == [(True, False), (False, True)]   # the stored report is looked for first
    seo._cache.clear()
    r = await client.get("/stocks/NOFACTS")                                  # neither: the plain page, as before
    assert r.status_code == 200 and "How healthy" not in r.text and "Example Industries Ltd (NOFACTS) share analysis" in r.text


async def test_the_structured_data_carries_the_isin_and_the_full_name_as_the_api_sends_them(kept_only, monkeypatch):
    """Stored reports and kept records carry neither the ISIN nor a name the provider cut at 35 characters: both are added the way the API adds
    them to the summary it serves (api.with_isin, task #657), so every company page's Corporation JSON-LD has its ISIN."""
    from finlit import sector_api
    monkeypatch.setattr(sector_api, "group_of", lambda sym: GROUP)
    real = seofacts.build

    def cut(sections):
        f = real(sections)
        return {**f, "isin": None, "legal": "Example Industries Machinery Tools"[:35].ljust(35, "s")}
    monkeypatch.setattr(seofacts, "build", cut)
    no_identity(monkeypatch, isins={"EXIND": "INE000X01028"}, names={"EXIND": "Example Industries Machinery Tools and Parts Ltd"})
    client, _ = kept_only
    seo._cache.clear()
    r = await client.get("/stocks/EXIND")
    ld = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.text, re.S)]
    corp = next(x["about"] for x in ld if x.get("@type") == "WebPage")
    assert corp["identifier"] == {"@type": "PropertyValue", "propertyID": "ISIN", "value": "INE000X01028"}
    assert corp["legalName"] == "Example Industries Machinery Tools and Parts Ltd"
    seo._cache.clear()
    no_identity(monkeypatch)                                                  # no list at hand: the page is served as before, without them
    r = await client.get("/stocks/EXIND")
    assert r.status_code == 200 and "INE000X01028" not in r.text and "How healthy is Example Industries financially?" in r.text


# ---------------------------------------------------------------- real Postgres and Redis (TEST_DATABASE_URL / TEST_REDIS_URL), as the other prune tests
from test_integration import make_settings, store  # noqa: E402,F401

pg = pytest.mark.integration


async def _kept(st, symbol):
    async with st.pool.acquire() as conn:
        return await conn.fetchrow("SELECT statement, facts, built_at FROM seo_facts WHERE symbol = $1", symbol)


@pg
async def test_the_prune_keeps_each_record_before_it_drops_the_report(store):  # noqa: F811
    snap = sections()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM seo_facts WHERE symbol LIKE 'ZZF%'")
        await conn.executemany("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', $2, $3, 'e', now())",
                               [("ZZFONE", k, json.dumps(v)) for k, v in snap.items()] + [("ZZFONE", "ratios", "{}")]
                               + [("ZZFBAD", "summary", "{not json"), ("ZZFNOSUM", "financials", json.dumps(snap["financials"]))])
    out = await store.prune(keep_top=0, keep_viewed_days=0)
    assert "failed" not in out and out["companies"] >= 3 and out["facts_kept"] >= 1
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM snapshots WHERE symbol LIKE 'ZZF%'") == 0     # every report went, the unreadable one too
        got = await seofacts.stored(conn, "ZZFONE", True)
        assert got == seofacts.build(sections())                               # the page's figures stay
        assert await seofacts.stored(conn, "ZZFBAD", True) is None and await seofacts.stored(conn, "ZZFNOSUM", True) is None
        await conn.execute("DELETE FROM seo_facts WHERE symbol LIKE 'ZZF%'")


@pg
async def test_a_slim_load_keeps_the_record_and_a_full_load_refreshes_it(store):  # noqa: F811
    from finlit import worker
    from finlit.finedge import FinEdgeClient
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM seo_facts WHERE symbol = 'RELIANCE'")
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        r = await worker.ingest_one(client, store, "RELIANCE", slim=True)
        assert r["status"] in ("ok", "warnings"), r
    row = await _kept(store, "RELIANCE")
    facts = json.loads(row["facts"])
    assert row["statement"] == "consolidated" and facts["nse"] == "RELIANCE" and facts["metrics"] and facts.get("price")
    assert all(p.get("name") for p in facts["peers"])                       # the peers' names, though a slim build stores none
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM snapshots WHERE symbol = 'RELIANCE'") == 0
    async with FinEdgeClient(make_settings()) as client:
        await worker.ingest_one(client, store, "RELIANCE")
    again = await _kept(store, "RELIANCE")
    assert again["built_at"] > row["built_at"]
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM seo_facts WHERE symbol = 'RELIANCE'")
