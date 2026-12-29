"""OWN-AI B16 (the coordinator's queue, 23 Dec 2026): with no model, where one world market stands now (BND-01 India's 10-year yield, BND-03 the US
yield curve, CMD-01 Brent, CMD-11 the gold-silver ratio, ALT-07 Bitcoin) is read from the Global Desk's public market screen, with each figure's
source, delay, as-of and moves; never where it goes next, and what moved it is said as not held."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from finlit.ask import cards, ladder
from finlit.world import register, screen_api
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_world_screen import NOW, _clean


@pytest.mark.parametrize("q, keys, kind, why", [
    ("What is India's 10-year government bond yield today?", ["in10y"], "level", False),
    ("Is the US yield curve inverted now? What is the 2- year vs 10-year spread?", ["us2y", "us10y"], "spread", False),
    ("What is the Brent crude price today, and why did it move?", ["brent"], "level", True),
    ("What drives the gold-silver ratio, and where is it now?", ["gold", "silver"], "ratio", True),
    ("What is the price of Bitcoin now, and why did it move?", ["btc"], "level", True),
    ("Where is the US VIX now?", ["usvix"], "level", False),
    ("What is the US 10-year Treasury yield, and why has it moved this week?", ["us10y"], "level", True),     # BND-02: the week's move
])
def test_where_one_world_market_stands_now_reads_the_market_screen(q, keys, kind, why):
    assert ladder.market_ask(q) == {"keys": keys, "kind": kind, "why": why}


@pytest.mark.parametrize("q", ["What is India VIX now, and what does a high reading mean?",          # India VIX is not the US one
                               "What is the gold price in rupees per 10 grams today?",                 # CMD-08: a rupee price is not a tile
                               "Will Bitcoin rise next year?", "Should I buy gold now?",
                               "What are gold and Bitcoin trading at now?",                            # two levels at once
                               "What is the EU carbon price now, and what drives it?",                 # ESG-11: no tile
                               "What is the Brent crude price?",                                       # no "now": the India economy card's
                               "Is gold a good hedge against inflation?"])
def test_a_forecast_advice_a_rupee_price_two_markets_no_tile_or_no_now_does_not(q):
    assert ladder.market_ask(q) is None


def test_the_india_economy_card_keeps_the_rupee_and_a_plain_brent_price():
    assert cards.economy_ask("What is the dollar-rupee rate today?") == ["usdinr"] and ladder.market_ask("What is the dollar-rupee rate today?") is None


def tile(key, label, value, unit, **kw):
    return {"key": key, "label": label, "value": value, "unit": unit, "source": kw.get("source", "ICE"), "asOf": kw.get("asOf", "2026-12-22"),
            "asOfKind": kw.get("asOfKind", "day"), "delay": kw.get("delay", "End of day"), "state": kw.get("state", "closed"),
            "d1": kw.get("d1"), "w1": kw.get("w1"), "m1": kw.get("m1"), "why": kw.get("why")}


def test_a_level_says_source_delay_as_of_and_moves_and_the_cause_is_not_held():
    data = {"tiles": [tile("brent", "Brent crude", 84.2, "US$/bbl", asOf="2026-12-23T08:35:00+00:00", asOfKind="time", delay="Delayed",
                           state="open", d1=-1.21, w1=2.3, m1=-4.05)]}
    got = ladder.market_lines(ladder.market_ask("What is the Brent crude price today, and why did it move?"), data)
    assert got[0].startswith("- Where it stands, from FinLit's world market screen (finlitventures.com/world/markets)") and "not where they go next" in got[0]
    assert got[1] == "- Brent crude: US$84.20 a barrel (ICE, as of 23 Dec 2026, 14:05 IST, delayed); moves: 1 day -1.21%, 1 week +2.30%, 1 month -4.05%."
    assert got[2].startswith("- What drives or moved it: FinLit's market screen gives the figures and their moves, not their causes")


def test_yields_move_in_points_the_curve_is_the_10_year_minus_the_2_year_and_the_ratio_is_gold_over_silver():
    curve = {"tiles": [tile("us2y", "US 2-year yield", 4.31, "%", source="US Treasury", d1=0.02),
                       tile("us10y", "US 10-year yield", 4.12, "%", source="US Treasury", d1=-0.01)]}
    got = ladder.market_lines(ladder.market_ask("Is the US yield curve inverted now?"), curve)
    assert got[1] == "- US 2-year yield: 4.31% (US Treasury, as of 22 Dec 2026, end of day, market closed); moves: 1 day +0.02 percentage points."
    assert got[3] == ("- The US 10-year yield minus the 2-year: -0.19 percentage points. A negative gap is what an inverted curve means; on these "
                      "figures the curve is inverted.")
    ratio = {"tiles": [tile("gold", "Gold", 2650.0, "US$/oz", source="COMEX"), tile("silver", "Silver", 31.0, "US$/oz", source="COMEX")]}
    got = ladder.market_lines(ladder.market_ask("Where is the gold-silver ratio now?"), ratio)
    assert got[1].startswith("- Gold: US$2,650.00 a troy ounce (COMEX") and got[3].startswith("- The gold-silver ratio: 85.5, the ounces of silver")


def test_a_dash_says_why_and_a_failed_read_is_the_uncounted_reply():
    a = ladder.market_ask("What is the price of Bitcoin now?")
    dash = ladder.market_lines(a, {"tiles": [tile("btc", "Bitcoin", None, "US$", why="Coinbase did not answer")]})
    failed = ladder.market_lines(a, None)
    assert dash[1] == "- FinLit's market screen holds no current Bitcoin figure: Coinbase did not answer; nothing is guessed (finlitventures.com/world/markets)."
    assert ladder._NOT_HELD_LINE.match(dash[1]) and all(ladder._NOT_HELD_LINE.match(x) for x in failed)
    assert len(ladder.market_lines({"keys": ["us2y", "us10y"], "kind": "spread", "why": False},
                                   {"tiles": [tile("us2y", "US 2-year yield", None, "%")]})) == 3          # no gap from a missing figure


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_asking_indias_10_year_yield_today_gets_the_screens_ccil_figure(app, ingested, monkeypatch):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    monkeypatch.setattr(screen_api, "_now", lambda: NOW)
    async with st.pool.acquire() as conn:
        await _clean(conn)
        for d, v in ((date(2026, 12, 4), 7.3319), (date(2026, 12, 3), 7.3519), (date(2026, 11, 27), 7.2819)):
            await conn.execute("INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class) VALUES ('in10y', $1, $2, NULL, 'ccil-yields', "
                               "'rate') ON CONFLICT (symbol, date, source) DO UPDATE SET close = EXCLUDED.close", d, v)
    await screen_api.forget(st)
    try:
        m = await signed_in(app, "market-gold@example.com", plan="gold")
        r, ev = await ask(m, "What is India's 10-year government bond yield today?")
        text = "".join(d["text"] for e, d in ev if e == "text")
        assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
        assert "- India 10-year yield: 7.33% (CCIL, as of 4 Dec 2026" in text and "1 day -0.02 percentage points" in text, text[:2000]
        assert "1 week +0.05 percentage points" in text and "not where they go next" in text, text[:2000]
    finally:
        async with st.pool.acquire() as conn:
            await _clean(conn)
        await screen_api.forget(st)


def test_the_weeks_move_of_a_yield_is_in_points_and_its_cause_is_not_held():
    """BND-02 (train 25): "this week" reads the screen like "now"; the 1-week move answers how it moved, the cause is said as not held."""
    data = {"tiles": [tile("us10y", "US 10-year Treasury", 4.21, "%", source="US Treasury", d1=0.02, w1=-0.11, m1=0.18)]}
    got = ladder.market_lines(ladder.market_ask("What is the US 10-year Treasury yield, and why has it moved this week?"), data)
    assert "1 week -0.11 percentage points" in got[1] and got[1].startswith("- US 10-year Treasury: 4.21%"), got
    assert got[-1].startswith("- What drives or moved it: FinLit's market screen gives the figures and their moves, not their causes")
