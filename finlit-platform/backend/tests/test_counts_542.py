"""Task #542 (M70), counts and small labels.
1. The screener said 5,852 companies and Company report 5,857: the screener's table drops a BSE-code row of a company also listed on NSE (dedupe), the
   universe the Company report counts did not. The universe now carries `listed`, the screener's own count, and Prism's "rated X of Y" uses it too.
2. SWARAJ had market_cap 0 in the universe, so no size class could show: the provider's profile sends 0.0 when it has no figure, and the 0 was stored.
   A 0 is a missing figure now: the listing's market cap is used where there is one, and None (never 0) where there is none."""
import copy

import pytest

from finlit import snapshot
from finlit.api import create_app
from finlit.screener import data as screener_data
from test_auth import new_client
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)


@pytest.fixture
async def app(ingested):  # noqa: F811
    screener_data.reset()
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        yield app
    screener_data.reset()


def test_a_providers_market_cap_of_zero_is_stored_as_no_figure(reliance_bundle, monkeypatch):
    prof, quote = snapshot.market.profile, snapshot.market.quote
    monkeypatch.setattr(snapshot.market, "profile", lambda *a, **k: {**prof(*a, **k), "marketCapCr": 0.0})   # SWARAJ: profile 0.0, quote none
    monkeypatch.setattr(snapshot.market, "quote", lambda *a, **k: {**quote(*a, **k), "marketCapCr": None})
    row = snapshot.score_row(snapshot.build(copy.deepcopy(reliance_bundle)))
    assert row["market_cap"] is None


@pytest.mark.integration
async def test_zero_market_caps_take_the_listings_figure_or_none(app):
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("UPDATE scores SET market_cap = 0, metrics = jsonb_set(metrics, '{market_cap}', '0') WHERE symbol = 'RELIANCE'")
        await conn.execute("INSERT INTO listing_quotes (symbol, price, market_cap) VALUES ('RELIANCE', 1500, 2000000) "
                           "ON CONFLICT (symbol) DO UPDATE SET market_cap = EXCLUDED.market_cap")
        light = await conn.fetchval("SELECT c.symbol FROM companies c WHERE NOT EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol) ORDER BY c.symbol LIMIT 1")
        await conn.execute("INSERT INTO listing_quotes (symbol, price, market_cap) VALUES ($1, 10, 0) ON CONFLICT (symbol) DO UPDATE SET market_cap = 0", light)
    assert next(r for r in await st.screener_rows() if r["symbol"] == "RELIANCE")["market_cap"] == 2000000
    assert next(r for r in await st.light_rows() if r["symbol"] == light)["market_cap"] is None
    t = await screener_data.get_table(st, force=True)
    assert t.cap[t.symbols.index("RELIANCE")] == "Large"                     # the screener's own table: the 0 in the stored report is filled too
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM listing_quotes WHERE symbol = 'RELIANCE'")
    assert next(r for r in await st.screener_rows() if r["symbol"] == "RELIANCE")["market_cap"] is None   # neither: no figure, never 0
    screener_data.reset()
    t = await screener_data.get_table(st, force=True)
    i = t.symbols.index("RELIANCE")
    assert t.cap[i] is None and not t.cols["market_cap"][i] == 0


@pytest.mark.integration
async def test_the_universe_and_the_screener_count_the_same_companies(app):
    st = app.state.store
    async with st.pool.acquire() as conn:   # a company listed under its NSE symbol and its BSE code: one company
        nse = await conn.fetchrow("SELECT symbol, name, sector FROM companies WHERE symbol !~ '^[0-9]+$' AND name IS NOT NULL ORDER BY symbol LIMIT 1")
        await conn.execute("INSERT INTO companies (symbol, name, sector) VALUES ('599999', $1, $2) ON CONFLICT (symbol) DO NOTHING", nse["name"], nse["sector"])
    async with new_client(app) as c:
        body = (await c.get("/api/screener/universe")).json()
    t = await screener_data.get_table(st, force=True)
    assert len(body["rows"]) == t.n + 1                    # the twin row is still there for pages that look a code up
    assert body["listed"] == t.n and body["prism"]["total"] == t.n
