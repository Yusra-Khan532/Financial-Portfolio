"""23 Dec 2026 (for #899; the coordinator: "date value out of range" still fails ingest runs on BSE-code companies today: 543651 at 08:29Z, 503671,
532105, 526301, 531337 at 05:56-06:16Z). The message is Python's OverflowError from date arithmetic past year 1 or year 9999. parse_date took any
four-digit year, so a provider's placeholder for a missing date (0001-01-01T00:00:00, the minimum date of many back ends; 9999-12-31 for "no
end") was read as a real date, and the arithmetic later failed the whole load: a price series whose days all carry the placeholder made the chart
range start (snapshot.range_start: last day minus the range) fall before year 1. Now a date outside DATE_MIN_YEAR..DATE_MAX_YEAR, or not a
calendar date, or a timestamp that is not one, is read as missing, and the load records which values it read so (errors.badDates) instead of
failing."""
import asyncio
import copy
import dataclasses
from datetime import date, datetime

import pytest

from finlit import snapshot, worker
from finlit.config import get_settings
from finlit.finedge import FinEdgeClient
from finlit.normalize import common
from test_integration import make_settings, store  # noqa: F401

PLACEHOLDERS = ["0001-01-01T00:00:00", "0001-01-01", "01/01/0001", "01-Jan-0001", "9999-12-31", "31/12/9999", "9999-12-31T23:59:59"]


def test_placeholder_and_impossible_dates_are_missing_and_named():
    with common.bad_dates() as seen:
        for v in PLACEHOLDERS + ["31/02/2026", "2026-02-30", 1766448000000]:   # not a calendar date; a timestamp in milliseconds
            assert common.parse_date(v) is None, v
        assert common.parse_date(date(1, 1, 1)) is None and common.parse_date(datetime(9999, 12, 31)) is None
    assert len(seen) == len(PLACEHOLDERS) + 5 and "0001-01-01T00:00:00" in seen and "31/02/2026" in seen
    assert common.parse_date("2026-03-31") == date(2026, 3, 31) and common.parse_date("31-Mar-2026") == date(2026, 3, 31)
    assert common.parse_date("05/06/2026") == date(2026, 6, 5) and common.parse_date(20260331) == date(2026, 3, 31)
    assert common.parse_date("1868-05-01") == date(1868, 5, 1)                 # an old company's founding year is a real date
    assert common.parse_date(1766448000) == date(2025, 12, 23)                 # Unix seconds still read
    assert common.parse_date("") is None and common.parse_date(None) is None and common.parse_date("TTM") is None
    common.parse_date("0001-01-01")                                             # outside a load nothing is collected, nothing fails


def _fixture_bundle():
    st = dataclasses.replace(get_settings(), finedge_mode="fixtures")

    async def run():
        async with FinEdgeClient(st) as c:
            return await c.fetch_bundle("RELIANCE", "consolidated")
    return asyncio.run(run())


def test_a_price_series_dated_with_the_placeholder_builds_without_an_overflow():
    b = copy.deepcopy(_fixture_bundle())
    for r in b["daily_quotes"]["price"]:
        r["quote_date"] = "0001-01-01T00:00:00"                                 # every day missing: the shape that failed the load
    sections = snapshot.build(b)                                                # was OverflowError: date value out of range
    assert sections["price"]["daily"]["t"] == [] or all(t >= "1800" for t in sections["price"]["daily"]["t"])


@pytest.mark.integration
async def test_the_load_goes_on_and_records_the_dates_it_read_as_missing(store, monkeypatch):  # noqa: F811
    async with FinEdgeClient(make_settings()) as client:
        assert await worker.refresh_universe(client, store) > 5000
        real = client.fetch_bundle

        async def poisoned(symbol, statement="consolidated", **kw):
            b = await real(symbol, statement, **kw)
            for r in (b.get("daily_quotes") or {}).get("price") or []:
                r["quote_date"] = "0001-01-01T00:00:00"
            return b
        monkeypatch.setattr(client, "fetch_bundle", poisoned)
        res = await worker.ingest_one(client, store, "RELIANCE")
    assert res["status"] in ("ok", "warnings"), res                             # was "failed": date value out of range
    bad = res["errors"]["badDates"]
    assert bad["count"] >= 1 and bad["values"] == ["0001-01-01T00:00:00"] and bad["reason"] == worker.BAD_DATES_REASON
    async with store.pool.acquire() as conn:
        errors = await conn.fetchval("SELECT errors FROM ingest_runs WHERE symbol = 'RELIANCE' ORDER BY started_at DESC LIMIT 1")
    assert "badDates" in (errors if isinstance(errors, dict) else __import__("json").loads(errors))


# The owner's traceback of 23 Dec (job-ingest.log; MIDHANI and GPPL failed whole): worker.ingest_one -> _build_sections -> snapshot.build ->
# market.newest_quote, `at.astimezone(_IST).date()`: the quote's time (FinEdge's `tradetime`, quote()['asOf'] through ist_timestamp) was the
# placeholder 0001-01-01T00:00:00, which ist_timestamp labelled +05:30; astimezone converts through UTC and steps before year 1.
from finlit.normalize import market  # noqa: E402


def test_a_placeholder_quote_time_is_no_time_and_the_candle_or_held_quote_is_used():
    with common.bad_dates() as seen:
        q = market.quote({"MIDHANI": {"current_price": 400.0, "change": 1.0, "tradetime": "0001-01-01T00:00:00Z"}}, "MIDHANI")
        assert q["price"] == 400.0 and q["asOf"] is None                                  # no time, the price kept
        assert market.ist_timestamp("9999-12-31T23:59:59") is None
        assert market.ist_timestamp("2026-09-29T15:59:02Z") == "2026-09-29T15:59:02+05:30"
    assert "0001-01-01T00:00:00Z" in seen and "9999-12-31T23:59:59" in seen
    history = {"t": ["2026-12-21", "2026-12-22"], "c": [398.0, 401.5]}
    live = {"price": 400.0, "asOf": "0001-01-01T00:00:00+05:30", "marketCapCr": 7500.0}     # a stored report's quote, before this fix
    out, why = market.newest_quote(live, None, history)                                   # was OverflowError: date value out of range
    assert why == "candle" and out["price"] == 401.5 and out["asOf"] == "2026-12-22"
    held = {"price": 402.0, "asOf": "2026-12-22T15:30:00+05:30"}
    out, why = market.newest_quote(live, held, history)                                    # the held quote with a real time wins
    assert why == "held" and out["price"] == 402.0
    assert market.not_older("0001-01-01T00:00:00+05:30", None) is False and market.not_older("2026-12-22T10:00:00+05:30", "9999-12-31T00:00:00-12:00")


def test_a_bundle_with_a_placeholder_quote_time_builds():
    b = copy.deepcopy(_fixture_bundle())
    b["quote"]["RELIANCE"]["tradetime"] = "0001-01-01T00:00:00"
    sections = snapshot.build(b)                                                            # was OverflowError at market.newest_quote
    assert sections["summary"]["quote"]["price"]
