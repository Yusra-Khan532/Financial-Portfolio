"""Task #657: company names cut at 35 characters ("Sri Lakshmi Saraswathi Textiles (Ar"). The provider's symbol list holds 35 characters; the import
completes a cut name from the depository's ISIN list (finlit/company_names.py), keeps the provider's name, and the data audit lists what is left.
Unit tests on the real names of the live list (12 Dec 2026) and their real depository names, then the import, the one-off pass and the stock answer
against Postgres."""
import os

import pytest

from finlit import company_names as C
from finlit.normalize import market

# (provider's name, the depository's issuer name, what the company list shows now): real rows of 12 Dec 2026
REAL = [
    ("Sri Lakshmi Saraswathi Textiles (Ar", "SRI LAKSHMI SARASWATHI TEXTILES(ARNI) LIMITED", "Sri Lakshmi Saraswathi Textiles (Arni) Limited"),
    ("Shree Krishna Paper Mills & Industr", "SHREE KRISHNA PAPER MILLS & INDUSTRIES LTD", "Shree Krishna Paper Mills & Industries Ltd"),
    ("International Combustion (India) Lt", "INTERNATIONAL COMBUSTION (INDIA) LIMITED", "International Combustion (India) Limited"),
    ("Stanrose Mafatlal Investments & Fin", "STANROSE MAFATLAL INVESTMENTS AND FINANCE LIMITED", "Stanrose Mafatlal Investments And Finance Limited"),
    ("Mathew Easow Research Securities Lt", "MATHEW EASOW RESEARCH SECURITIES LIMITED", "Mathew Easow Research Securities Limited"),
    ("Chambal Breweries & Distilleries Li", "CHAMBAL BREWERIES & DISTILLERIES LIMITED", "Chambal Breweries & Distilleries Limited"),
    ("Narmada Macplast Drip Irrigation Sy", "NARMADA MACPLAST DRIP IRRIGATION SYSTEMS LIMITED", "Narmada Macplast Drip Irrigation Systems Limited"),
    ("Bharat Immunologicals & Biologicals", "BHARAT IMMUNOLOGICALS AND BIOLOGICALS CORPORATION LIMITED", "Bharat Immunologicals And Biologicals Corporation Limited"),
    ("Elegant Floriculture & Agrotech (In", "ELEGANT FLORICULTURE & AGROTECH (INDIA) LIMITED", "Elegant Floriculture & Agrotech (India) Limited"),
    ("Alpine Housing Development Corporat", "ALPINE HOUSING DEVELOPMENT CORPORATION LIMITED", "Alpine Housing Development Corporation Limited"),
    ("Royale Manor Hotels & Industries Lt", "ROYALE MANOR HOTELS AND INDUSTRIES LIMITED", "Royale Manor Hotels & Industries Limited"),
    ("Triumph International Finance India", "TRIUMPH INTERNATIONAL FINANCE INDIA LIMITED", "Triumph International Finance India Limited"),
    ("Olympic Management & Financial Serv", "OLYMPIC MANAGEMENT & FINANCIAL SERVICES LIMITED", "Olympic Management & Financial Services Limited"),
    ("Hindusthan National Glass & Industr", "HINDUSTHAN NATIONAL GLASS & INDUSTRIES LIMITED", "Hindusthan National Glass & Industries Limited"),
]


def test_every_real_cut_name_is_completed_from_its_depository_name():
    for given, issuer, full in REAL:
        assert len(given) == C.CUT and C.looks_cut(given), given
        assert C.complete(given, issuer) == full, given


def test_never_a_guess():
    # the depository's own record is misspelt ("INVESTSMENT"): the provider's last word is not its start, so the name stays and the audit lists it
    assert C.complete("Premium Capital Market & Investment", "PREMIUM CAPITAL MARKET AND INVESTSMENT LIMITED") is None
    # the provider's name is misspelt ("Protfolio"): the words differ, so nothing is taken from the depository
    assert C.complete("Dynamic Protfolio Management & Serv", "DYNAMIC PORTFOLIO MANAGEMENT & SERVICES LTD") is None
    # a whole name of 35 characters: nothing to add, and a name that ends in Ltd is never touched
    assert C.complete("Life Insurance Corporation Of India", "LIFE INSURANCE CORPORATION OF INDIA") is None
    assert C.complete("Hindustan Petroleum Corporation Ltd", "HINDUSTAN PETROLEUM CORPORATION LIMITED") is None
    # another company's name, a shorter name, no issuer
    assert C.complete("Sri Lakshmi Saraswathi Textiles (Ar", "SRI LAKSHMI SARASWATHI MILLS LIMITED") is None
    assert C.complete("Short Name Ltd", "SHORT NAME LIMITED") is None
    assert C.complete("Sri Lakshmi Saraswathi Textiles (Ar", None) is None
    # the match ends at a word boundary: "SARASWATHIPURAM" is not "Saraswathi"
    assert C.complete("Sri Lakshmi Saraswathi Textiles (Ar", "SRI LAKSHMI SARASWATHIPURAM TEXTILES (ARNI) LIMITED") is None


def test_the_check_flags_35_character_names_that_do_not_end_in_ltd_or_limited():
    assert C.looks_cut("Sri Lakshmi Saraswathi Textiles (Ar") and C.looks_cut("Life Insurance Corporation Of India")
    assert not C.looks_cut("Hindustan Petroleum Corporation Ltd") and not C.looks_cut("Zz" + "x" * 26 + " Limited")
    assert not C.looks_cut("Sri Lakshmi Saraswathi Textiles (Arni) Limited") and not C.looks_cut("Short")


def test_the_report_profile_takes_the_completed_name():
    p = market.profile({"name": "Sri Lakshmi Saraswathi Textiles (Ar"}, {"name": "Sri Lakshmi Saraswathi Textiles (Arni) Limited"})
    assert p["name"] == "Sri Lakshmi Saraswathi Textiles (Arni) Limited"
    assert market.profile({"name": "Reliance Industries Ltd"}, {"name": "Reliance Industries Limited (old list)"})["name"] == "Reliance Industries Ltd"
    assert market.profile({}, {"name": "Zz Ltd"})["name"] == "Zz Ltd"
    body = {"profile": {"name": "Sri Lakshmi Saraswathi Textiles (Ar"}}
    assert C.with_full_name(body, "Sri Lakshmi Saraswathi Textiles (Arni) Limited") and body["profile"]["name"].endswith("(Arni) Limited")
    assert not C.with_full_name({"profile": {"name": "Zz Ltd"}}, "Zz Something Longer Limited And More Words")


# ---------------------------------------------------------------------------------------------------------- against Postgres
SYMS = ["ZZ657A", "ZZ657B", "ZZ657C", "ZZ657D", "ZZ657E"]
ISA, ISB = "INE9Z7A01015", "INE9Z7B01013"                     # valid check digits (finlit.isin.valid)
ISC, ISD, ISE = "INE9Z7C01011", "INE9Z7D01019", "INE9Z7E01017"


@pytest.fixture
async def db():
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s, migrate=True)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")

    async def clean(conn):
        await conn.execute("DELETE FROM scores WHERE symbol = ANY($1)", SYMS)
        await conn.execute("DELETE FROM companies WHERE symbol = ANY($1)", SYMS)
        await conn.execute("DELETE FROM dhan_instruments WHERE isin = ANY($1)", [ISA, ISB, ISC, ISD, ISE])
        await conn.execute("DELETE FROM isin_master WHERE isin = ANY($1)", [ISA, ISB, ISC, ISD, ISE])

    async with st.pool.acquire() as conn:
        await clean(conn)
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, name, series) VALUES ($1, $2, $3, $4, $5, $6)", [
            ("BSE", "999657", "ZZ657A", ISA, "Zz", "B"), ("NSE", "z657b", "ZZ657B", ISB, "Zz", "EQ")])
        await conn.executemany("INSERT INTO isin_master (isin, issuer, description, cfi) VALUES ($1, $2, $3, $4)", [
            (ISA, "ZZQ LAKSHMI SARASWATHI TEXTILES(ARNI) LIMITED", "ZZQ EQ", "ESVUFN"),
            (ISB, "ZZB INTERNATIONALS COMBUSTION ENGINES LIMITED", "ZZB EQ", "ESVUFN"),
            (ISC, "ZZC OLYMPIC MANAGEMENT & FINANCE SERVICES LIMITED", "ZZC EQ", "ESVUFN"),       # no exchange ISIN: found by its name, the only one
            (ISD, "ZZD TWIN HOTELS & INDUSTRIES LIMITED", "ZZD EQ", "ESVUFN"),
            (ISE, "ZZD TWIN HOTELS & INDUSTRIES (INDIA) LIMITED", "ZZD EQ", "ESVUFN")])          # two issuers start alike: no guess
    st.test_settings = s
    try:
        yield st
    finally:
        async with st.pool.acquire() as conn:
            await clean(conn)
        await st.invalidate_search()
        await st.close()


ROWS = [
    {"symbol": "ZZ657A", "name": "Zzq Lakshmi Saraswathi Textiles (Ar", "bse_code": "999657"},
    {"symbol": "ZZ657B", "name": "Zzb Internationals Combustion Engin", "nse_code": "ZZ657B"},
    {"symbol": "ZZ657C", "name": "Zzc Olympic Management & Finance Se", "bse_code": "999658"},
    {"symbol": "ZZ657D", "name": "Zzd Twin Hotels & Industries (India", "bse_code": "999659"},
    {"symbol": "ZZ657E", "name": "Zz Whole Name Of Thirty Five Co Ltd", "nse_code": "ZZ657E"},
]


async def names(db):
    async with db.pool.acquire() as conn:
        return {r["symbol"]: (r["name"], r["provider_name"]) for r in await conn.fetch("SELECT symbol, name, provider_name FROM companies WHERE symbol = ANY($1)", SYMS)}


async def test_the_import_completes_cut_names_and_keeps_the_providers(db):
    assert all(len(r["name"]) == 35 for r in ROWS)
    await db.upsert_companies(ROWS)
    got = await names(db)
    assert got["ZZ657A"] == ("Zzq Lakshmi Saraswathi Textiles (Arni) Limited", "Zzq Lakshmi Saraswathi Textiles (Ar")      # by its BSE ISIN
    assert got["ZZ657B"] == ("Zzb Internationals Combustion Engines Limited", "Zzb Internationals Combustion Engin")      # by its NSE ISIN
    assert got["ZZ657C"][0] == "Zzc Olympic Management & Finance Services Limited"                                          # by its name, the only issuer
    assert got["ZZ657D"] == ("Zzd Twin Hotels & Industries (India", None)        # two issuers start alike: left as sent, never a guess
    assert got["ZZ657E"] == ("Zz Whole Name Of Thirty Five Co Ltd", None)        # a whole name: nothing changed, nothing kept
    await db.upsert_companies(ROWS)                                               # the nightly import again: the same result, nothing lost
    assert await names(db) == got


async def test_the_one_off_pass_at_migrate_completes_what_is_stored_and_can_be_undone(db):
    async with db.pool.acquire() as conn:
        await conn.executemany("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ($1, $2, $3, $4)",
                               [(r["symbol"], r["name"], r.get("nse_code"), r.get("bse_code")) for r in ROWS])
        await conn.executemany("INSERT INTO scores (symbol, statement, model, name, changed_at) VALUES ($1, 'consolidated', 'v1', $2, now() - interval '2 days')",
                               [(r["symbol"], r["name"]) for r in ROWS[:2] + ROWS[4:]])
    out = await C.complete_stored(db.pool)
    assert out["completed"] >= 3 and out["long35"] >= 5 and out["scores"] >= 2
    got = await names(db)
    assert got["ZZ657A"][0].endswith("(Arni) Limited") and got["ZZ657A"][1] == ROWS[0]["name"]
    async with db.pool.acquire() as conn:      # the screener's rows take the full name and are stamped, so its next reload picks them up
        sc = {r["symbol"]: (r["name"], r["fresh"]) for r in await conn.fetch(
            "SELECT symbol, name, changed_at > now() - interval '1 hour' AS fresh FROM scores WHERE symbol = ANY($1)", SYMS)}
    assert sc["ZZ657A"] == (got["ZZ657A"][0], True) and sc["ZZ657B"] == (got["ZZ657B"][0], True)
    assert sc["ZZ657E"] == (ROWS[4]["name"], False)                                                # a whole name: not touched
    assert (await C.complete_stored(db.pool))["completed"] >= 0 and await names(db) == got      # again: nothing changes
    async with db.pool.acquire() as conn:                                                          # the undo the migration names
        await conn.execute("UPDATE scores s SET name = c.provider_name, changed_at = now() FROM companies c WHERE c.symbol = s.symbol "
                           "AND c.provider_name IS NOT NULL AND s.name = c.name AND s.symbol = ANY($1)", SYMS)
        await conn.execute("UPDATE companies SET name = provider_name, provider_name = NULL WHERE provider_name IS NOT NULL AND symbol = ANY($1)", SYMS)
        back = await conn.fetchval("SELECT name FROM scores WHERE symbol = 'ZZ657A'")
    assert (await names(db))["ZZ657A"] == (ROWS[0]["name"], None) and back == ROWS[0]["name"]


async def test_the_stock_answer_shows_the_full_name_even_from_a_report_built_before(db):
    import httpx
    from finlit import jsonx
    from finlit.api import create_app
    from finlit.snapshot import SNAPSHOT_VERSION
    from finlit.store import stock_key
    await db.upsert_companies(ROWS)
    body = jsonx.dumps({"meta": {"symbol": "ZZ657A", "statement": "consolidated", "version": SNAPSHOT_VERSION}, "quote": {"price": 10.0},
                        "profile": {"name": "Zzq Lakshmi Saraswathi Textiles (Ar"}})
    await db.redis.hset(stock_key("ZZ657A", "consolidated"), mapping={"summary": body, "summary:etag": '"zz657"'})
    app = create_app(db.test_settings, store=db)
    try:
        async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            r = await api.get("/api/stocks/ZZ657A")
            assert r.status_code == 200, r.text
            assert r.json()["profile"]["name"] == "Zzq Lakshmi Saraswathi Textiles (Arni) Limited" and r.json()["meta"]["isin"] == ISA
            assert r.headers["etag"] != '"zz657"'
    finally:
        await db.redis.delete(stock_key("ZZ657A", "consolidated"))


async def test_the_data_audit_lists_what_is_still_cut(db):
    from finlit import dataaudit
    await db.upsert_companies(ROWS)
    async with db.pool.acquire() as conn:
        ctx = dataaudit.Ctx(conn, db.redis, db.test_settings, quick=True)
        await dataaudit.check_company_names(ctx)
    f = [x for x in ctx.findings if x.feature.startswith("Company names")]
    # of the test's own rows only ZZ657D stays cut (A to C are completed, E is a whole name); other rows in a shared test database may add to it
    assert len(f) == 1 and f[0].severity == "MISSING" and f[0].count >= 1
    assert any("ZZ657D" in e for e in f[0].examples) or f[0].count > 6
