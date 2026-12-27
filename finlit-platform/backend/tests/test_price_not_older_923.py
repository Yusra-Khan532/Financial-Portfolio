"""Task #923, B2 (22 Dec 2026): after FinEdge ends the nightly rebuild reads the stored copy's or the platform's quote, the 26 Dec price. A
rebuild must never put it back over the newer price the stored report holds (the quote job keeps that current from Dhan), nor over a newer
official daily candle (normalize/market.newest_quote; worker._hold_quote; the quote job's own rule, fallback_not_older, is the same function)."""
import asyncio
import copy
import json

import pytest

from finlit import snapshot
from finlit import worker as W
from finlit.normalize import market
from tests.conftest import BUNDLE_FILES, load

HISTORY = {"t": ["2026-12-29", "2026-12-30"], "c": [1500.0, 1512.0]}
FROZEN = {"price": 1400.0, "asOf": "2026-12-26T15:59:00+05:30", "marketCapCr": 1_900_000.0, "high52": 1600.0, "low52": 1200.0}
HELD = {"price": 1515.5, "asOf": "2026-12-31T11:05:00+05:30", "marketCapCr": 2_056_000.0, "changePct": 0.2, "refPrice": 1400.0}


def test_the_rule_is_the_quote_jobs_rule_with_any_way_of_writing_the_time():
    assert market.not_older("2026-12-28T11:05:00+05:30", "2026-12-28T11:05:00+05:30")
    assert not market.not_older("2026-12-26T15:59:00+05:30", "2026-12-28T11:05:00+05:30")
    assert market.not_older("2026-12-30", "2026-12-30T11:00:00+05:30")          # a date alone is that day's close (15:30 IST)
    assert not market.not_older("2026-12-30T11:00:00", "2026-12-30")             # no offset is Indian time: before the close
    assert not market.not_older(None, "2026-12-30") and market.not_older("2026-12-30", None) and not market.not_older("soon", None)
    assert W.fallback_not_older("2026-12-30", "2026-12-30T11:00:00+05:30")       # the quote job reads it the same way


def test_a_newer_held_quote_wins_over_the_frozen_26_dec_quote():
    q, why = market.newest_quote(FROZEN, HELD, HISTORY)
    assert why == "held" and q["price"] == 1515.5 and q["asOf"] == HELD["asOf"] and "refPrice" not in q


def test_a_quote_with_no_time_never_replaces_a_held_one_and_a_newer_one_does():
    assert market.newest_quote({"price": 1400.0}, HELD, HISTORY)[0]["price"] == 1515.5
    newer = {"price": 1530.0, "asOf": "2027-01-01T10:00:00+05:30"}
    # task #935: the newer quote sends no market value, so the share count held gives it at the new price
    assert market.newest_quote(newer, HELD, HISTORY) == ({**newer, "marketCapCr": round(2_056_000.0 * 1530 / 1515.5, 2)}, None)


def test_a_quote_older_than_the_last_candle_gives_way_to_its_close():
    q, why = market.newest_quote(FROZEN, None, HISTORY)
    assert why == "candle" and q["price"] == 1512.0 and q["asOf"] == "2026-12-30" and q["previousClose"] == 1500.0
    assert q["change"] == 12.0 and q["changePct"] == 0.8 and q["marketCapCr"] == round(1_900_000.0 * 1512 / 1400, 2) and q["high52"] == 1600.0
    same_day = {"price": 1511.0, "asOf": "2026-12-30T12:00:00+05:30"}
    assert market.newest_quote(same_day, None, HISTORY) == (same_day, None)      # the same day as the candle: the quote stands
    assert market.newest_quote({}, None, HISTORY)[0]["price"] == 1512.0          # no quote at all: the close, as before
    assert market.newest_quote(FROZEN, None, {"t": [], "c": []}) == ({**FROZEN, "sharesDay": "2026-12-26"}, None)      # task #935: with the day of its share count


def _bundle(trade, held=None):
    b = {k: copy.deepcopy(load(n)) for k, n in BUNDLE_FILES.items()}
    b.update(symbol="RELIANCE", statement="standalone")
    b["quote"]["RELIANCE"]["tradetime"] = trade
    if held:
        b["heldQuote"] = held
    return b


def test_a_full_build_shows_the_held_price_everywhere_the_price_goes():
    base = snapshot.build(_bundle("2026-09-30T10:00:00"))
    last = base["price"]["daily"]["t"][-1]
    held = {**base["summary"]["quote"], "price": round(base["summary"]["quote"]["price"] * 1.1, 2), "asOf": f"{last}T15:20:00+05:30"}
    old = _bundle(f"{last}T09:20:00")                                              # the provider's quote: the same day, earlier
    built = snapshot.build({**old, "heldQuote": held})
    q = built["summary"]["quote"]
    assert q["price"] == held["price"] and q["asOf"] == held["asOf"]
    assert built["summary"]["profile"]["marketCapCr"] == q["marketCapCr"]          # one market cap on the page, the held quote's
    plain = snapshot.build(old)
    assert plain["summary"]["quote"]["price"] != held["price"]                    # without the held quote: the provider's price, as before


class Store:
    def __init__(self, summary):
        self.summary = summary

    async def get_section(self, symbol, statement, name):
        assert name == "summary" and statement == "consolidated"
        return (json.dumps(self.summary).encode(), '"e"') if self.summary is not None else None


@pytest.mark.parametrize("summary,held", [({"quote": HELD}, HELD), ({"quote": {"price": None}}, None), (None, None)])
def test_the_build_is_handed_the_quote_the_stored_report_holds(summary, held):
    bundle = {"requestedStatement": "consolidated"}
    asyncio.run(W._hold_quote(Store(summary), "RELIANCE", bundle))
    assert bundle.get("heldQuote") == held


def test_every_build_reads_the_held_quote_before_it_builds():
    import inspect
    src = inspect.getsource(W._build_sections)
    assert src.index("_hold_quote(store, symbol, bundle)") < src.index("snapshot.build(bundle)")
