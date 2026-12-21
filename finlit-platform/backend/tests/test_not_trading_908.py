"""Task #908 (21 Dec 2026): a listing still in the provider's whole-market list but not trading for weeks is not trading too.

Found through Wim Plast (WIMPLAST): last close Rs 334.15 on 8 Jun 2026, still in the list on 21 Dec with an empty quote time, so #789's rule
(missing from the list for more than GRACE_DAYS) never caught it and the universe, the screener and every live median kept its Rs 401 Cr.
These tests fail if a listing with no close for more than GRACE_DAYS behind the market counts again, if a new listing (no closes yet, or only a
few recent ones) is flagged, or if a price store that falls behind as a whole flags everybody."""
from datetime import date, timedelta

import pytest

from finlit.screener import trading
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
MARKET = date(2026, 12, 18)          # the market's newest stored close


def test_a_listing_with_no_close_for_more_than_the_grace_behind_the_market_is_stale():
    closes = [("LIVE", MARKET), ("WIMPLAST", date(2026, 6, 8)), ("EDGE", MARKET - timedelta(days=trading.GRACE_DAYS)),
              ("PAST", MARKET - timedelta(days=trading.GRACE_DAYS + 1))]
    assert trading.stale_closes(closes) == [("PAST", MARKET - timedelta(days=15)), ("WIMPLAST", date(2026, 6, 8))]


def test_a_new_listing_is_never_flagged():
    # no stored close yet (listed today, not priced): never flagged; three closes in its first week: recent by definition
    closes = [("LIVE", MARKET), ("NEWIPO", None), ("NEWER", MARKET - timedelta(days=2))]
    assert trading.stale_closes(closes) == []


def test_a_price_store_that_falls_behind_flags_nobody():
    # every close stopped on 1 Dec (the candle job broke): measured against the market's newest close, nobody is stale, whatever today is
    closes = [(s, date(2026, 12, 1)) for s in ("A", "B", "C")] + [("D", date(2026, 11, 28))]
    assert trading.stale_closes(closes) == []
    assert trading.stale_closes([]) == [] and trading.stale_closes([("X", None)]) == []


def test_the_reason_names_which_rule_caught_it():
    stale = {"last_seen": date(2026, 12, 21), "missing_since": date(2026, 6, 9)}            # still in the list on 21 Dec
    gone = {"last_seen": date(2025, 3, 21), "missing_since": date(2025, 3, 22)}             # out of the list since March 2025
    assert trading._source(stale) == trading.STALE_SOURCE and trading._source(gone) == trading.SOURCE


@pg
async def test_the_nightly_refresh_marks_a_listed_company_that_stopped_trading(app):  # noqa: F811
    pool = app.state.store.pool
    syms = ("ZZLIVE", "ZZSTALE", "ZZNEW")
    async with pool.acquire() as conn:
        kept = [tuple(r) for r in await conn.fetch("SELECT symbol, last_seen, missing_since, last_close FROM listing_seen")]
        try:
            await _nights(pool, conn, syms)
        finally:       # every other company of the test database was "missing" on those nights: the table goes back as it was
            await conn.execute("DELETE FROM listing_seen")
            if kept:
                await conn.executemany("INSERT INTO listing_seen (symbol, last_seen, missing_since, last_close) VALUES ($1, $2, $3, $4)", kept)
            await conn.execute("DELETE FROM price_daily WHERE symbol = ANY($1::text[])", list(syms))
            await conn.execute("DELETE FROM companies WHERE symbol = ANY($1::text[])", list(syms))


async def _nights(pool, conn, syms):
    for sym in syms:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
    for d in (date(2026, 6, 5), date(2026, 6, 8)):
        await conn.execute("INSERT INTO price_daily (symbol, day, close) VALUES ('ZZSTALE', $1, 334.15) ON CONFLICT DO NOTHING", d)

    async def night(day, held):
        await conn.execute("INSERT INTO price_daily (symbol, day, close) VALUES ('ZZLIVE', $1, 100) ON CONFLICT DO NOTHING", day)
        async with conn.transaction():
            await conn.execute("CREATE TEMP TABLE _lq (LIKE listing_quotes INCLUDING DEFAULTS) ON COMMIT DROP")
            for s in held:
                await conn.execute("INSERT INTO _lq (symbol) VALUES ($1)", s)
            return await trading.record(conn, day)

    await night(date(2026, 6, 15), list(syms))                                    # a week without a close: not stale yet
    assert "ZZSTALE" not in await trading.not_trading(pool, date(2026, 6, 15))
    new = await night(date(2026, 12, 18), list(syms))                             # still in the list, no close since 8 Jun
    assert [n["symbol"] for n in new if n["symbol"].startswith("ZZ")] == ["ZZSTALE"]
    gone = await trading.not_trading(pool, date(2026, 12, 18))
    assert "ZZLIVE" not in gone and "ZZNEW" not in gone                           # trading, and a listing with no close yet
    assert gone["ZZSTALE"]["since"] == "2026-06-08" and gone["ZZSTALE"]["source"] == trading.STALE_SOURCE
    assert (await trading.status(pool, "ZZSTALE", date(2026, 12, 18)))["since"] == "2026-06-08"
    again = await night(date(2026, 12, 19), list(syms))                           # named once, the night it crosses
    assert not [n for n in again if n["symbol"] == "ZZSTALE"] and "ZZSTALE" in await trading.not_trading(pool, date(2026, 12, 19))
    await night(date(2026, 12, 20), ["ZZLIVE", "ZZNEW"])                          # then it leaves the list too: still since 8 Jun
    assert (await trading.not_trading(pool, date(2026, 12, 20)))["ZZSTALE"]["since"] == "2026-06-08"
    await conn.execute("INSERT INTO price_daily (symbol, day, close) VALUES ('ZZSTALE', '2026-12-21', 340) ON CONFLICT DO NOTHING")
    await night(date(2026, 12, 21), list(syms))                                   # trading again: back in every list
    assert "ZZSTALE" not in await trading.not_trading(pool, date(2026, 12, 21))
