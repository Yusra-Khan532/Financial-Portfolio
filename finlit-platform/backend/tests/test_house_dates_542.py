"""Task #542: company sections stored before the house date was fixed say "As of 04 Dec 2026" (P/E and P/B dates). They are read as
"As of 4 Dec 2026" wherever a stored section is read, with a new validator so no browser keeps the old copy."""
import httpx
from finlit import jsonx
from finlit import snapshot
from finlit.store import house_dates, stock_key
from test_integration import make_settings, store  # noqa: F401  (fixtures)

OLD = {"latest": {"pe": {"label": "P/E", "value": 22.1, "unit": "x", "period": "As of 04 Dec 2026"},
                  "pb": {"label": "P/B", "value": 1.92, "unit": "x", "period": "As of 04 Dec 2026"},
                  "roe": {"label": "ROE", "value": 8.69, "unit": "%", "period": "TTM"}}}


def test_an_old_as_of_date_reads_as_the_house_date_with_a_new_validator():
    body, etag = house_dates(jsonx.dumps(OLD), '"abc"')
    assert b"As of 04 Dec 2026" not in body and body.count(b"As of 4 Dec 2026") == 2
    assert etag == '"abc-d"'


def test_a_section_with_no_old_date_is_the_same_bytes_and_validator():
    raw = jsonx.dumps({"latest": {"pe": {"period": "As of 4 Dec 2026"}, "x": {"period": "10 Dec 2026"}, "y": {"note": "As of 10 Dec 2026"}}})
    assert house_dates(raw, '"abc"') == (raw, '"abc"')


def test_only_the_as_of_text_changes():
    raw = b'{"d":"2026-12-04","n":"04 Dec 2026","p":"As of 04 Dec 2026","q":"As of 09 Sep 2026"}'
    assert house_dates(raw, "e")[0] == b'{"d":"2026-12-04","n":"04 Dec 2026","p":"As of 4 Dec 2026","q":"As of 9 Sep 2026"}'


async def _seed_old(store, symbol):
    """Write the section as it was stored before the fix: the old text straight into Postgres and Redis."""
    meta = {"symbol": symbol, "statement": "consolidated", "generatedAt": "2026-12-04T14:50:00+00:00", "version": snapshot.SNAPSHOT_VERSION, "scoreModel": "v1"}
    await store.save_snapshot(symbol, "consolidated", {"summary": {"meta": meta, "quote": {"price": 1.0}, "profile": {"name": symbol}},
                                                       "ratios": {**OLD, "meta": meta}})
    async with store.pool.acquire() as conn:
        etag = await conn.fetchval("SELECT etag FROM snapshots WHERE symbol = $1 AND section = 'ratios'", symbol)
    return etag


async def _clean(store, symbol):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol = $1", symbol)
    await store.redis.delete(stock_key(symbol, "consolidated"))


async def test_a_stored_old_date_reads_as_the_house_date_from_the_cache_and_from_postgres(store):  # noqa: F811
    """The fault seen live: the company page's P/E and P/B tiles read "As of 04 Dec 2026" from a section stored before the fix."""
    sym = "ZZDATE"
    stored_etag = await _seed_old(store, sym)
    try:
        body, etag = await store.get_section(sym, "consolidated", "ratios")          # from Redis
        assert b"As of 4 Dec 2026" in body and b"As of 04" not in body and etag != stored_etag
        await store.redis.delete(stock_key(sym, "consolidated"))
        body2, etag2 = await store.get_section(sym, "consolidated", "ratios")        # from Postgres
        assert (body2, etag2) == (body, etag)
        from finlit.api import create_app
        app = create_app(make_settings(), store=store)
        async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            r = await api.get(f"/api/stocks/{sym}/ratios")
            assert r.status_code == 200 and "As of 04" not in r.text and "As of 4 Dec 2026" in r.text
            # a browser holding the old copy under the old validator is sent the new text, not "not modified"
            again = await api.get(f"/api/stocks/{sym}/ratios", headers={"if-none-match": stored_etag})
            assert again.status_code == 200 and "As of 4 Dec 2026" in again.text
    finally:
        await _clean(store, sym)
