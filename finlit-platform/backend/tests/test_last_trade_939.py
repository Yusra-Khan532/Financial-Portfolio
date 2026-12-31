"""Task #939: a company in neither exchange's list, whose last price is 90 days old or more, is not called listed and its price is not offered as today's.
The page says one thing: the day of the last trade in FinLit's price records. Companies here are made up."""
import html
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from finlit import lasttrade, seo, seofacts
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401
from test_seo import BASE
from test_seo_company import ADVICE, GROUP, sections, visible

NOW = date(2026, 12, 27)
SAYS = "The last trade in FinLit's price records is of 21 Mar 2025."
FACTS = {**seo.company_facts(sections()), "priceDay": "2025-03-21"}
OLD = {**FACTS, "lastTrade": "2025-03-21"}
REASONS = re.compile(r"\b(delist\w*|suspend\w*|closed down|bankrupt\w*|failed|merged|was listed)\b", re.I)


def page(facts, name="Example Industries Ltd"):
    return seo.render_company(BASE, "EXAMPLE", name, "Tools", facts, GROUP)


def desc_of(r):
    return html.unescape(re.search(r'name="description" content="([^"]+)"', r.head).group(1))


def corp_of(r):
    for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head, re.S):
        d = json.loads(html.unescape(x))
        if isinstance(d, dict) and d.get("about"):
            return d["about"]
    raise AssertionError("no company data")


def test_every_part_says_the_day_and_none_says_listed():
    r = page(OLD)
    text = html.unescape(visible(r.body.split('<nav aria-label="Main pages">')[0]))
    assert SAYS in text and SAYS[0].lower() + SAYS[1:] in desc_of(r) and corp_of(r)["description"] == SAYS and "tickerSymbol" not in corp_of(r)
    assert "Last Trade 21 Mar 2025" in r.title and "Share Price" not in r.title and len(html.unescape(r.title)) <= 65 and len(desc_of(r)) <= 155
    assert "is an Indian company" in text and not re.search(r"\blisted\b", text + r.title + desc_of(r), re.I)
    assert "Last share price" in text and "52-week range" not in text and "last twelve months" not in text.lower() and "Sector Pulse" not in text
    assert not REASONS.search(text + r.title + desc_of(r)) and not ADVICE.search(text)
    assert r.robots == "index" and r.status == 200 and f'<link rel="canonical" href="{BASE}/stocks/EXAMPLE">' in r.head      # the page, its address and figures stay
    assert "Indian company" in str(r.card) and "Listed company" not in str(r.card)


def test_every_other_company_reads_as_before():
    r = page(FACTS)
    text = html.unescape(visible(r.body))
    assert "is a listed Indian company" in text and "price records is of" not in text + desc_of(r) and "Share Price" in r.title and corp_of(r)["tickerSymbol"].startswith("NSE:")
    assert "Listed company" in str(r.card) and "over the last twelve months" in text.lower()


def test_long_names_fit_and_a_company_without_figures_says_it_too():
    r = page({**OLD, "legal": None}, "A Very Long Example Name Of Industries And Infrastructure Holdings India Ltd")
    assert len(html.unescape(r.title)) <= 65 and "21 Mar 2025" in r.title and "21 Mar 2025" in desc_of(r)
    m = page({"missing": "its statements have not been loaded yet.", "lastTrade": "2025-03-21"})
    assert SAYS in html.unescape(visible(m.body)) and "listed Indian" not in m.body and "No figures are shown" in m.body


def test_the_answers_on_the_page_use_the_same_words():
    a = seo.company_answers("Example Industries Ltd", OLD)
    said = " ".join(a["answer"]) + " ".join(q["a"] for q in a["questions"])
    assert "n the twelve months of its latest figures" in said and "last twelve months" not in said


def test_ninety_days_is_the_line():
    assert lasttrade.DAYS == 90 and not lasttrade.long_ago(None, NOW)
    assert lasttrade.long_ago(NOW - timedelta(days=90), NOW) and not lasttrade.long_ago(NOW - timedelta(days=89), NOW)


async def test_a_company_with_a_recent_quote_costs_no_read_and_a_failed_read_says_nothing():
    class Broken:
        async def fetchrow(self, *a):
            raise OSError("the database is busy")
    now = lasttrade.today()
    assert await lasttrade.day_of(None, "ZZA", now - timedelta(days=3), []) is None
    assert await lasttrade.day_of(Broken(), "ZZA", date(2025, 3, 21), []) is None


def test_the_page_on_screen_says_the_same_sentence_once():
    hero = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "stock" / "Hero.tsx").read_text(encoding="utf-8")
    assert "The last trade in FinLit&apos;s price records is of {fmtDate(last)}." in hero and "last && !gone" in hero


# ------------------------------------------------------------------------------------------------------------ the rule on the real tables
pg = pytest.mark.integration
SYMS = ("ZZOLD", "ZZLISTED", "ZZBSE", "ZZISIN", "ZZNEW", "ZZCLOSE", "ZZEDGE", "ZZHALTED")


@pytest.fixture
async def market(app):  # noqa: F811
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        had = await conn.fetch("SELECT * FROM dhan_instruments")
        await conn.execute("DELETE FROM dhan_instruments")
        await conn.executemany("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ($1, $1 || ' Example Ltd', $2, $3) ON CONFLICT (symbol) DO UPDATE SET nse_code = $2, bse_code = $3",
                               [("ZZOLD", "ZZOLD", "999001"), ("ZZLISTED", "ZZLISTED", ""), ("ZZBSE", "", "999003"), ("ZZISIN", "ZZISIN", None), ("ZZNEW", "ZZNEW", None), ("ZZCLOSE", "ZZCLOSE", None),
                                ("ZZEDGE", "ZZEDGE", None), ("ZZHALTED", "ZZHALTED", None)])
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin) VALUES ($1, $2, $3, $4)",
                               [("NSE", "1", "ZZLISTED", "INE000A01011"), ("BSE", "999003", "ZZBSE", "INE000B01019"), ("NSE", "2", "ZZNEWNAME", "INE000C01017"),
                                ("NSE", "3", "ZZHALTED", "INE000D01015")])
        day = lasttrade.today()         # the Indian day, as the code reads it (the database's own day is UTC: one behind until 05:30 IST)
        await conn.executemany("INSERT INTO price_daily (symbol, day, close) VALUES ($1, $2, 10)", [(s, day - timedelta(days=n)) for s, n in (("ZZCLOSE", 5), ("ZZOLD", 200), ("ZZHALTED", 300))])
    try:
        yield app
    finally:
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM dhan_instruments")
            if had:
                await conn.executemany(f"INSERT INTO dhan_instruments ({', '.join(had[0].keys())}) VALUES ({', '.join(f'${i + 1}' for i in range(len(had[0])))})", [tuple(r) for r in had])   # nosec B608
            for t in ("price_daily", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(SYMS))   # nosec B608


@pg
async def test_both_signs_are_needed(market):
    old, now = date(2025, 3, 21), lasttrade.today()
    async with market.state.store.pool.acquire() as conn:
        async def day(sym, quote=old, isins=()):
            return await lasttrade.day_of(conn, sym, quote, list(isins))
        assert await day("ZZOLD") == (now - timedelta(days=200)).isoformat()            # the newer of the quote's day and the stored closes
        assert await day("ZZEDGE") == "2025-03-21" and await day("ZZEDGE", now - timedelta(days=89)) is None
        assert await day("ZZLISTED") is None and await day("ZZBSE") is None              # in one exchange's list, by its symbol or its BSE code: only thinly traded
        assert await day("ZZHALTED") is None                                             # suspended for long, its code still in the exchange's list: today's words stay
        assert await day("ZZISIN", isins=["INE000C01017"]) is None                       # its share trades under another symbol
        assert await day("ZZISIN") == "2025-03-21"
        assert await day("ZZNEW", None) is None                                          # no trade yet: nothing to say
        assert await day("ZZCLOSE") is None                                              # an old quote beside a fresh close
        await conn.execute("DELETE FROM dhan_instruments WHERE exch = 'BSE'")
        assert await day("ZZEDGE") is None                                               # a list that is not loaded proves nothing


@pg
async def test_the_page_and_the_trading_route_say_it(market, monkeypatch):
    async def facts(conn, sym, consolidated):
        return ({**FACTS, "isin": None} if sym in ("ZZEDGE", "ZZLISTED") else None), None
    monkeypatch.setattr(seofacts, "company_facts", facts)
    for s in SYMS:
        seo._cache.pop(s, None)
    assert (await seofacts.page(market, "ZZEDGE"))[2]["lastTrade"] == "2025-03-21"
    assert "lastTrade" not in (await seofacts.page(market, "ZZLISTED"))[2] and "lastTrade" not in (await seofacts.page(market, "ZZNEW"))[2]
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=market), base_url="http://test") as c:
        await market.state.store.redis.delete("trading:ZZEDGE", "trading:ZZLISTED")
        assert (await c.get("/api/stocks/ZZEDGE/trading")).json()["lastTrade"] == "2025-03-21"
        assert "lastTrade" not in (await c.get("/api/stocks/ZZLISTED/trading")).json()
        await market.state.store.redis.delete("trading:ZZEDGE", "trading:ZZLISTED")
