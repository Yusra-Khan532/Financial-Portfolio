"""Task #789 (18 Dec 2026): a listing that no longer trades is not a company of FinLit's lists.

Measured live: 118 of 5,887 universe rows had no day change because the provider's whole-market list no longer held them, yet they kept their
last price and market value in every count and sum (J.B. Chemicals Rs 38,731 Cr, last close 16 Jul 2026; ICICI Securities Rs 29,116 Cr,
21 Mar 2025; Piramal Enterprises Rs 25,492 Cr; Gujarat State Petronet Rs 15,674 Cr; Inox Wind Energy Rs 12,411 Cr) and a rights entitlement
(SMLMAH-RE, Rs 8,066 Cr) was counted as a company. These tests fail if any of that returns."""
from datetime import date, timedelta

import pytest

from finlit.screener import trading
from finlit.screener.data import Table
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration
TODAY = date(2026, 12, 18)


def test_a_rights_entitlement_is_never_a_company():
    assert trading.is_entitlement("SMLMAH-RE") and trading.is_entitlement("ABC-RE1") and not trading.is_entitlement("RELIANCE")
    assert not trading.is_entitlement("PREMIER")          # "RE" inside a symbol is not an entitlement


def test_a_listing_missing_for_more_than_the_grace_days_is_left_out_of_counts_and_marked_in_the_universe():
    gone = {"ISEC": {"since": "2025-03-21", "missingSince": "2025-03-24", "source": trading.SOURCE}}
    rows = [{"symbol": "ANGELONE", "market_cap": 20000}, {"symbol": "ISEC", "market_cap": 29116}, {"symbol": "SMLMAH-RE", "market_cap": 8066}]
    assert [r["symbol"] for r in trading.leave_out(rows, gone)] == ["ANGELONE"]
    out, off = trading.mark(rows, gone)
    assert [r["symbol"] for r in out] == ["ANGELONE", "ISEC"] and off == 2          # ISEC stays for code look-ups, off the count
    assert out[1]["not_trading"] == "2025-03-21" and "not_trading" not in out[0]
    assert sum(r["market_cap"] for r in out if not r.get("not_trading")) == 20000     # a page adding the list up counts it nowhere


def test_the_screener_table_never_holds_a_listing_that_no_longer_trades():
    rows = [{"symbol": "ANGELONE", "name": "Angel One", "market_cap": 20000}, {"symbol": "ISEC", "name": "ICICI Securities", "market_cap": 29116},
            {"symbol": "SMLMAH-RE", "name": "SML Mahindra Ltd-re", "market_cap": 8066}]
    t = Table(trading.leave_out(rows, {"ISEC": {"since": "2025-03-21"}}), {}, {})
    assert t.n == 1 and "ISEC" not in t.pos and "SMLMAH-RE" not in t.pos


def test_the_grace_is_about_ten_trading_days():
    assert trading.GRACE_DAYS == 14 and trading.cutoff(TODAY) == TODAY - timedelta(days=14)


@pg
async def test_the_nightly_refresh_records_who_stopped_trading_with_the_last_close(app):  # noqa: F811
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        kept = [tuple(r) for r in await conn.fetch("SELECT symbol, last_seen, missing_since, last_close FROM listing_seen")]
        try:
            await _nights(pool, conn)
        finally:       # every other company of the test database was "missing" on those nights: the table goes back as it was
            await conn.execute("DELETE FROM listing_seen")
            if kept:
                await conn.executemany("INSERT INTO listing_seen (symbol, last_seen, missing_since, last_close) VALUES ($1, $2, $3, $4)", kept)
            await conn.execute("DELETE FROM price_daily WHERE symbol = 'ZZGONE'")
            await conn.execute("DELETE FROM companies WHERE symbol IN ('ZZLIVE', 'ZZGONE')")


async def _nights(pool, conn):
    for sym in ("ZZLIVE", "ZZGONE"):
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
    await conn.execute("INSERT INTO price_daily (symbol, day, close) VALUES ('ZZGONE', '2026-07-16', 100) ON CONFLICT DO NOTHING")

    async def night(day, held):
        async with conn.transaction():
            await conn.execute("CREATE TEMP TABLE _lq (LIKE listing_quotes INCLUDING DEFAULTS) ON COMMIT DROP")
            for s in held:
                await conn.execute("INSERT INTO _lq (symbol) VALUES ($1)", s)
            return await trading.record(conn, day)

    await night(date(2026, 7, 16), ["ZZLIVE", "ZZGONE"])
    await night(date(2026, 7, 17), ["ZZLIVE"])                                        # missing one night: not yet "not trading"
    assert "ZZGONE" not in await trading.not_trading(pool, date(2026, 7, 20))       # a holiday week never trips it
    new = await night(date(2026, 8, 1), ["ZZLIVE"])
    assert [n["symbol"] for n in new if n["symbol"].startswith("ZZ")] == ["ZZGONE"]   # the daily check names it the night it crosses
    gone = await trading.not_trading(pool, date(2026, 8, 1))
    assert "ZZLIVE" not in gone and gone["ZZGONE"]["since"] == "2026-07-16"           # since its last close, not the night it was noticed
    assert (await trading.status(pool, "ZZGONE", date(2026, 8, 1)))["since"] == "2026-07-16"
    await night(date(2026, 8, 2), ["ZZLIVE", "ZZGONE"])                               # trading again: back in every list
    assert "ZZGONE" not in await trading.not_trading(pool, date(2026, 8, 2))
