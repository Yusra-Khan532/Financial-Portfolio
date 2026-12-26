"""Task #935, step C1 (26 Dec 2026): price and share count each keep their own day; the newest count wins. Run on 26 Dec with the old code, a provider's
figure with 20% more shares was dropped whenever the price held was a little newer. Round, made-up figures; the page from the recorded bundle."""
import copy
import json

import pytest

from finlit import livequote, worker
from finlit.normalize import market
from finlit.snapshot import build

NO_CANDLES = {"t": [], "c": []}


def q(price, shares, at, **more):
    return {"price": price, "previousClose": price, "marketCapCr": None if shares is None else round(price * shares, 2), "asOf": at, **more}


HELD = q(1000.0, 100, "2027-03-01T15:59:00+05:30", sharesDay="2027-02-25")


@pytest.mark.parametrize("live,cap,day,why", [
    (q(990.0, 120, "2027-02-26"), 120000.0, "2027-02-26", "held"),                               # the file of the day before: the held price, the new count
    (q(1000.0, 120, "2027-03-01"), 120000.0, "2027-03-01", "held"),                              # the same day, stamped at the close
    (q(1010.0, 120, "2027-03-01T16:10:00+05:30"), 121200.0, "2027-03-01", None),                 # newer in both: as sent
    (q(800.0, 80, "2027-01-22T15:30:00+05:30"), 100000.0, "2027-02-25", "held"),                 # an old stored copy never brings its count back
    (q(1010.0, None, "2027-03-01T16:10:00+05:30"), 101000.0, "2027-02-25", None),                # a newer price with no market value: the count held
    (q(1010.0, 120, None), 100000.0, "2027-02-25", "held"),                                      # no time: neither its price nor its count
])
def test_the_newest_count_wins_whatever_the_newer_price_is(live, cap, day, why):
    out, got = market.newest_quote(live, HELD, NO_CANDLES)
    assert (out["marketCapCr"], out["sharesDay"], got) == (cap, day, why)


def test_the_last_candle_takes_the_newest_count_too():
    candles = {"t": ["2027-03-01", "2027-03-02"], "c": [1000.0, 1100.0]}
    out, why = market.newest_quote(q(990.0, 120, "2027-02-26"), HELD, candles)
    assert (out["price"], out["marketCapCr"], out["sharesDay"], why) == (1100.0, 132000.0, "2027-02-26", "candle")


def test_a_report_stored_before_the_field_and_one_without_any_count():
    old = {k: v for k, v in HELD.items() if k != "sharesDay"}
    assert market.newest_quote(q(990.0, 120, "2027-02-26"), old, NO_CANDLES)[0]["marketCapCr"] == 120000.0      # a dated count before an undated one
    out, _ = market.newest_quote(q(1010.0, None, "2027-03-02"), old, NO_CANDLES)
    assert out["marketCapCr"] == 101000.0 and "sharesDay" not in out                                            # nothing is claimed about its day
    none = q(1010.0, None, "2027-03-02")
    assert market.newest_quote(none, None, NO_CANDLES) == (none, None) and market.newest_quote({}, None, NO_CANDLES) == ({}, None)
    zero = {**q(990.0, 120, "2027-02-26"), "marketCapCr": 0}
    assert market.newest_quote(zero, HELD, NO_CANDLES)[0]["marketCapCr"] == 100000.0


def test_an_ordinary_quote_keeps_the_providers_figure_to_the_paisa():
    live = {"price": 1473.8, "marketCapCr": 6371.53, "asOf": "2026-12-24T15:30:00+05:30"}
    out, why = market.newest_quote(live, {**live, "price": 1465.3, "marketCapCr": 6334.8, "asOf": "2026-12-23T15:30:00+05:30", "sharesDay": "2026-12-23"}, NO_CANDLES)
    assert why is None and out == {**live, "sharesDay": "2026-12-24"} and "sharesDay" not in live


class Store:
    def __init__(self, quote):
        self.s = {"quote": quote, "profile": {"symbol": "ZZN", "marketCapCr": quote["marketCapCr"]}, "keyMetrics": []}

        class R:
            async def get(self, k):
                return None

            async def set(self, *a, **k):
                return True
        self.redis = R()

    async def get_section(self, *a):
        return json.dumps(self.s).encode(), "e"

    async def save_snapshot(self, _s, _b, sections):
        self.s = json.loads(json.dumps(sections["summary"]))


@pytest.mark.asyncio
@pytest.mark.parametrize("cap,want,day", [(None, 110000.0, "2027-02-25"), (132000.0, 132000.0, "2027-03-02")])
async def test_the_quote_jobs_fallback_never_leaves_an_old_value_beside_a_new_price(monkeypatch, cap, want, day):
    from finlit import scorelive
    from finlit.screener import jobs

    async def nothing(*a, **k):
        return None
    monkeypatch.setattr(scorelive, "apply_live_price", nothing)
    monkeypatch.setattr(jobs, "refresh_metrics_for", nothing)

    class Provider:
        async def get(self, *a, **k):
            return {"ZZN": {"current_price": 1100.0, "change": 1.0, "market_cap": cap, "tradetime": "2027-03-02T15:30:00Z"}}
    st = Store(dict(HELD))
    assert await worker.refresh_quotes(Provider(), st, [("ZZN", "consolidated")]) == 1
    got = st.s["quote"]
    assert (got["price"], got["marketCapCr"], got["sharesDay"], st.s["profile"]["marketCapCr"]) == (1100.0, want, day, want)


def test_a_price_move_keeps_the_counts_day():
    live = livequote.overlay(HELD, {"price": 1050.0, "previousClose": 1000.0, "asOf": "2027-03-02T10:00:00+05:30"})
    assert live["marketCapCr"] == 105000.0 and live["sharesDay"] == "2027-02-25"


def test_the_page_takes_the_new_count_with_the_newer_price(reliance_bundle):
    b = copy.deepcopy(reliance_bundle)
    first = build(b)["summary"]["quote"]
    day = first["sharesDay"]
    assert day == first["asOf"][:10] and first["marketCapCr"] == round(b["quote"]["RELIANCE"]["market_cap"], 2)
    held = {**first, "asOf": first["asOf"][:10] + "T23:00:00+05:30", "price": round(first["price"] * 1.01, 2), "marketCapCr": round(first["marketCapCr"] * 1.01, 2), "sharesDay": "2020-01-01"}
    b["heldQuote"] = held
    b["quote"]["RELIANCE"]["market_cap"] *= 1.2
    s = build(b)["summary"]
    assert s["quote"]["price"] == held["price"] and s["quote"]["sharesDay"] == day
    assert s["profile"]["marketCapCr"] == s["quote"]["marketCapCr"] == pytest.approx(first["marketCapCr"] * 1.2 * held["price"] / first["price"], rel=1e-6)
