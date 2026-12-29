

def test_a_score_row_written_on_saturday_is_labelled_with_fridays_close():
    from datetime import datetime, timezone, timedelta
    from finlit.search import session_of
    ist = timezone(timedelta(hours=5, minutes=30))
    assert session_of(datetime(2026, 10, 24, 2, 13, tzinfo=ist)).isoformat() == "2026-10-23"     # Saturday 02:13
    assert session_of(datetime(2026, 10, 23, 10, 0, tzinfo=ist)).isoformat() == "2026-10-22"     # Friday before the close
    assert session_of(datetime(2026, 10, 23, 16, 0, tzinfo=ist)).isoformat() == "2026-10-23"     # Friday after the close
    assert session_of(datetime(2026, 10, 26, 9, 0, tzinfo=ist)).isoformat() == "2026-10-23"      # Monday morning


def test_a_price_is_never_dated_on_a_day_the_exchange_was_shut():
    """27 Dec 2026: search said "Close 25 Dec", Christmas, for companies whose report was written on or after that day (task #720)."""
    from datetime import date, datetime, timedelta, timezone
    from finlit.search import closed_days, quote_rows, session_of
    ist = timezone(timedelta(hours=5, minutes=30))
    for written in (datetime(2026, 12, 25, 21, 0, tzinfo=ist), datetime(2026, 12, 27, 3, 0, tzinfo=ist), datetime(2026, 12, 28, 9, 0, tzinfo=ist)):
        assert session_of(written) == date(2026, 12, 24), written
    assert session_of(datetime(2026, 12, 28, 16, 0, tzinfo=ist)) == date(2026, 12, 28)
    base = {"symbol": "TCS", "sp": 2472.0, "sc": -0.4, "qp": 2470.0, "qc": -0.5, "sha8": None}
    held = {**base, "su": datetime(2026, 12, 25, 22, 0, tzinfo=ist), "qt": datetime(2026, 12, 24, 15, 57, tzinfo=ist), "qw": datetime(2026, 12, 25, 21, 15, tzinfo=ist)}
    assert quote_rows([held], "gold", set())[0][:4] == ["TCS", 2470.0, -0.5, "2026-12-24"]          # the same day's trade, from the listing
    old = {**held, "qt": datetime(2026, 12, 23, 9, 46, tzinfo=ist)}
    assert quote_rows([old], "gold", set())[0][:4] == ["TCS", 2472.0, -0.4, "2026-12-24"]           # a report of a later session
    # a listing price without a trade time: the price stays, no day is claimed (it was the day of writing: Sunday 27 Dec for 80 companies)
    unknown = {**base, "su": datetime(2026, 12, 20, 9, 0, tzinfo=ist), "qt": None, "qw": datetime(2026, 12, 27, 2, 0, tzinfo=ist)}
    assert quote_rows([unknown], "gold", set())[0][:4] == ["TCS", 2470.0, -0.5, None]

    # a holiday nobody listed (26 Jan 2027, a Tuesday): the listing was refreshed after that day's close and not one share had traded on it
    def rows(n, traded, written):
        return [{"symbol": f"S{i}", "qt": traded, "qw": written} for i in range(n)]
    mon = datetime(2027, 1, 25, 15, 50, tzinfo=ist)
    assert closed_days(rows(1000, mon, datetime(2027, 1, 26, 16, 45, tzinfo=ist))) == {date(2027, 1, 26)}
    assert closed_days(rows(999, mon, datetime(2027, 1, 26, 16, 45, tzinfo=ist))) == frozenset()       # too few to say so
    assert closed_days(rows(1000, mon, datetime(2027, 1, 26, 11, 0, tzinfo=ist))) == frozenset()       # before that day's close: not known yet
    tue = datetime(2027, 1, 26, 15, 40, tzinfo=ist)
    assert closed_days(rows(1000, mon, datetime(2027, 1, 26, 16, 45, tzinfo=ist)) + rows(1, tue, tue)) == frozenset()     # one trade: a trading day
    assert session_of(datetime(2027, 1, 26, 18, 0, tzinfo=ist), frozenset({date(2027, 1, 26)})) == date(2027, 1, 25)


def test_the_symbols_filter_keeps_only_the_asked_for_rows():
    from finlit.search import MAX_SYMBOLS, _only, wanted_symbols
    assert wanted_symbols(None) is None                                   # no parameter: the whole list
    assert wanted_symbols("") == set()                                    # an empty value is no company, not every company
    assert wanted_symbols(" wheels, SSWL ,,wheels") == {"WHEELS", "SSWL"}
    assert len(wanted_symbols(",".join(f"S{i}" for i in range(500)))) == MAX_SYMBOLS
    doc = {"fields": ["symbol"], "rows": [["WHEELS", 1], ["TCS", 2], ["SSWL", 3]], "amcLogos": {"a": "b"}, "level": "basic"}
    out = _only(doc, {"WHEELS", "SSWL", "NOPE"})
    assert [r[0] for r in out["rows"]] == ["WHEELS", "SSWL"] and out["amcLogos"] == {"a": "b"} and out["level"] == "basic"


async def test_quotes_endpoint_serves_only_the_symbols_asked_for():
    import json
    import os
    import httpx
    import pytest
    from finlit.api import create_app
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    from finlit.store import dumps, etag_for
    body = dumps({"fields": ["symbol", "price"], "rows": [["WHEELS", 2322.6], ["TCS", 3000.0], ["SSWL", 519.75]], "amcLogos": {}, "level": "basic", "builtAt": 1})
    await st.redis.hset("search-quotes:basic", mapping={"body": body, "gzip": __import__("gzip").compress(body), "etag": etag_for(body).encode()})
    app = create_app(s, store=st)
    try:
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
                every = await api.get("/api/search/quotes")
                some = await api.get("/api/search/quotes?symbols=wheels,SSWL", headers={"Accept-Encoding": "identity"})
                none = await api.get("/api/search/quotes?symbols=", headers={"Accept-Encoding": "identity"})
                assert len(json.loads(every.content)["rows"]) == 3
                assert [r[0] for r in some.json()["rows"]] == ["WHEELS", "SSWL"] and some.headers["etag"] != every.headers["etag"]
                assert none.json()["rows"] == []
    finally:
        await st.redis.delete("search-quotes:basic")
        await st.close()
