"""Global Desk Part 11 (docs/WORLD.md D89-D92, task #641): the India pre-open brief and the evening wrap (world/brief.py, world/brief_api.py, table
world_briefs, migration 211).

Fixtures for a weekday (GIFT Nifty trading, every source there), a weekend (GIFT Nifty shut: the overnight India signal in its place), a US holiday
(Thanksgiving: the US close is a day older, said so), an NSE holiday, the evening wrap (the Nifty close, breadth and sector medians from FinLit's own
stores) and missing data (each source absent: every figure a dash with its reason, never a guess; a store that cannot be read: a partial run that says
so). The wording check over every line FinLit writes and over the AI's text (an opening call or a forecast is refused, the template stays); the AI's
prose through the router with the template as its floor; the route's gate (world_desk, sign-in) and plans (headlines for every member, the full
edition for Gold and Platinum); the job's declaration, probe and freshness. Every clock is fixed."""
from urllib.parse import urlparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import wording
from finlit.ai.router import Result
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import api as wapi
from finlit.world import brief as B
from finlit.world import brief_api, channels, desk, impact_api, register, screen, stories_view
from finlit.world import gauges as G
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

UTC = timezone.utc
THU_MORNING = datetime(2026, 12, 10, 2, 25, tzinfo=UTC)        # Thursday 10 Dec 2026, 07:55 IST
THU_EVENING = datetime(2026, 12, 10, 15, 5, tzinfo=UTC)        # Thursday 10 Dec 2026, 20:35 IST
SAT_MORNING = datetime(2026, 12, 12, 2, 25, tzinfo=UTC)        # Saturday 12 Dec 2026, 07:55 IST
THANKSGIVING_NEXT = datetime(2026, 11, 27, 2, 25, tzinfo=UTC)  # Friday 27 Nov 2026, 07:55 IST: New York was shut on Thursday 26 Nov
MY_SYMS = [f"BRF{i:02d}" for i in range(12)]


# ------------------------------------------------------------------------------------------------ the wording check
@pytest.mark.parametrize("line", [
    "Nifty set to open higher", "Markets are likely to open lower today", "GIFT Nifty points to a gap-up start", "A positive opening is seen",
    "The Nifty will rise after the Fed", "Brent could fall further", "Our forecast for the day", "Indian shares are expected to open flat",
    "Signals a weak start for Dalal Street", "Buy the dip in banks", "outlook for today: cautious"])
def test_an_opening_call_a_forecast_or_advice_is_refused(line):
    assert B.problems(line), line


@pytest.mark.parametrize("line", [
    B.DISCLAIMER, B.GIFT_LINE, B.PROXY_LINE, B.CARRY, B.LABEL_NOTE, B.FED_ODDS_WHY, brief_api.LOCKED, brief_api.WHAT,
    "GIFT Nifty 25,881.50 at 07:52 IST, 10 Dec: a market-implied level, not a forecast of the open.",
    "S&P 500 7,297.07 (−1.47%), Nasdaq Composite 23,510.00 (−1.10%) (9 Dec).",
    "Net flows in the cash market for 9 Dec: FPI −₹1,234.56 crore, DII +₹2,345.67 crore.",
    "Nifty 50 closed at 25,950.00 (+0.58%) on 10 Dec. 7 NSE shares rose, 5 fell and 0 were unchanged on 10 Dec (shares with both closes stored).",
    "GIFT Nifty has no current trade; FinLit's overnight India signal stands in: +0.42% for the US session of 9 Dec."])
def test_finlits_own_lines_pass(line):
    assert B.problems(line) == [], (line, B.problems(line))


def test_the_check_is_part_0s_plus_the_briefs_own():
    assert wording.problems("buy banks now") and B.problems("buy banks now")
    assert not wording.problems("Nifty set to open higher") and B.problems("Nifty set to open higher")   # the brief adds what Part 0 does not


# ------------------------------------------------------------------------------------------------ the day and the editions
def test_which_edition_is_owed():
    d = date(2026, 12, 10)
    ist = lambda h, m: datetime(2026, 12, 10, h, m, tzinfo=B.IST)   # noqa: E731
    assert B.due_edition(ist(7, 49)) is None and B.due_edition(ist(7, 50)) == (d, "morning")
    assert B.due_edition(ist(15, 29)) == (d, "morning") and B.due_edition(ist(15, 30)) is None     # a missed morning brief waits for tomorrow after the close
    assert B.due_edition(ist(20, 29)) is None and B.due_edition(ist(20, 30)) == (d, "evening") and B.due_edition(ist(23, 59)) == (d, "evening")
    assert B.due_edition(ist(3, 0)) is None
    assert B.next_trading_day(date(2026, 12, 11)) == date(2026, 12, 14) and B.next_trading_day(d) == date(2026, 12, 11)
    assert B.expected_us_session(THU_MORNING) == date(2026, 12, 9) and B.expected_us_session(SAT_MORNING) == date(2026, 12, 11)
    assert B.expected_us_session(datetime(2026, 12, 14, 2, 25, tzinfo=UTC)) == date(2026, 12, 11)   # Monday morning: Friday's close


def test_numbers_are_written_with_their_units_and_signs():
    assert B.value_text(7297.07, "pts") == "7,297.07" and B.value_text(-1.5, "%") == "−1.50%" and B.value_text(63.4, "US$/bbl") == "US$63.40/bbl"
    assert B.value_text(88.1234, "₹") == "₹88.12" and B.value_text(None, "pts") == "—" and B.value_text(54.2, "US$") == "US$54.20"
    assert B.change_text(-1.47, "pts") == "−1.47%" and B.change_text(0.031, "%") == "+0.03 pts" and B.change_text(0, "pts") == "±0.00%"
    assert B.crore_text(-1234.5) == "−₹1,234.50 crore" and B.crore_text(None) == "—"
    assert B.when_text("2026-12-10T02:22:00+00:00", "time") == "07:52 IST, 10 Dec" and B.when_text("2026-12-09", "day") == "9 Dec"


# ------------------------------------------------------------------------------------------------ fixtures
async def _clean(conn):
    await conn.execute("DELETE FROM world_briefs")
    await conn.execute("DELETE FROM world_quotes_live")
    await conn.execute("DELETE FROM world_quotes_daily WHERE date >= '2026-11-01'")
    await conn.execute("DELETE FROM world_gauges WHERE date >= '2026-11-01'")
    await conn.execute("DELETE FROM macro_meta WHERE key = ANY($1::text[])", [screen.META, G.META])
    await conn.execute("DELETE FROM macro_points WHERE series = 'usdinr_fbil' AND d >= '2026-11-01'")
    await conn.execute("DELETE FROM flows_daily WHERE d >= '2026-11-01'")
    await conn.execute("DELETE FROM flows_index WHERE code = 'NIF50' AND d >= '2026-11-01'")
    await conn.execute("DELETE FROM econ_events")
    await conn.execute("DELETE FROM daily_candles WHERE day >= '2026-11-20'")
    await conn.execute("DELETE FROM company_classification WHERE symbol = ANY($1::text[])", MY_SYMS)


async def _reset(st):
    await register.sync(st.pool)
    async with st.pool.acquire() as conn:
        await _clean(conn)
    await st.redis.delete(B.GEN_KEY)


def _live(sym, price, prev, at, state, fetched, src="yahoo-chart", extra=None):
    return (sym, src, price, prev, None, at, state, json.dumps(extra or {}), fetched)


async def _seed_markets(conn, now, us_day, gift_fresh=True):
    """The overnight figures as the world-screen and world-markets jobs store them."""
    us_close = datetime(us_day.year, us_day.month, us_day.day, 21, 0, tzinfo=UTC)
    rows = [_live("sp500", 7297.07, 7405.98, us_close, "closed", now), _live("nasdaq", 23510.0, 23771.5, us_close, "closed", now),
            _live("dow", 47120.4, 47480.1, us_close, "closed", now), _live("inda", 54.2, 54.61, us_close, "closed", now),
            _live("adr_infy", 18.21, 18.02, us_close, "closed", now), _live("adr_hdb", 66.4, 66.9, us_close, "closed", now),
            _live("esf", 7310.25, 7305.0, now - timedelta(minutes=3), "open", now),
            _live("nikkei", 50120.3, 49900.0, now - timedelta(minutes=10), "open", now),
            _live("kospi", 4010.2, 4050.9, now - timedelta(minutes=10), "open", now),
            _live("asx200", 8620.4, 8600.0, now - timedelta(minutes=10), "open", now),
            _live("ftse", 9710.0, 9680.0, now - timedelta(minutes=5), "open", now)]
    if gift_fresh:
        rows.append(_live("giftnifty", 25881.5, 25886.5, now - timedelta(minutes=3), "open", now, "nseix-live",
                          {"tz": "Asia/Kolkata", "contract": "NIFTY 29-Dec-2026 futures"}))
    await conn.executemany(screen._LIVE, rows)
    await conn.executemany("INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class) VALUES ($1, $2, $3, NULL, $4, $5) "
                           "ON CONFLICT (symbol, date, source) DO UPDATE SET close = EXCLUDED.close",
                           [("brent_f", us_day - timedelta(days=1), 63.0, "yahoo-chart", "commodity"), ("brent_f", us_day, 63.4, "yahoo-chart", "commodity"),
                            ("us10y", us_day - timedelta(days=1), 4.12, "fed-h15", "rate"), ("us10y", us_day, 4.15, "fed-h15", "rate")])
    await conn.executemany("INSERT INTO macro_points (series, d, v) VALUES ('usdinr_fbil', $1, $2) ON CONFLICT (series, d) DO UPDATE SET v = EXCLUDED.v",
                           [(us_day - timedelta(days=1), 88.05), (us_day, 88.1234)])
    await conn.execute("INSERT INTO world_gauges (gauge, date, version, value, inputs, sources, computed_at) VALUES ('overnight_india', $1, 1, 0.42, '{}'::jsonb, "
                       "ARRAY['yahoo-chart'], $2)", us_day, now)
    await conn.execute("INSERT INTO world_gauges (gauge, date, version, value, inputs, sources, computed_at) VALUES ('shipping_stress', $1, 1, 12.5, '{}'::jsonb, "
                       "ARRAY['imf-portwatch'], $2)", us_day, now)
    await conn.execute("INSERT INTO flows_index (code, d, close) VALUES ('NIF50', $1, 25800) ON CONFLICT (code, d) DO UPDATE SET close = EXCLUDED.close", us_day)
    await conn.execute("INSERT INTO flows_daily (d, fii_net, fii_source, dii_net, dii_source) VALUES ($1, -1234.56, 'nsdl', 2345.67, 'nse') "
                       "ON CONFLICT (d) DO UPDATE SET fii_net = EXCLUDED.fii_net, dii_net = EXCLUDED.dii_net", us_day)


async def _event(conn, key, country, cname, title, at, importance=3, angle="Sets the tone for rates in India.", category="inflation", status="scheduled"):
    await conn.execute("INSERT INTO econ_events (key, country, country_name, title, scheduled_at, importance, category, india_angle, source_id, status) "
                       "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'nasdaq-econ-calendar', $9)", key, country, cname, title, at, importance, category, angle, status)


def _stories(monkeypatch, n=3, link=True):
    """The desk's stories (Part 6) and their impact cards (Part 10) as those modules give them."""
    now_iso = THU_MORNING.isoformat()
    base = [{"id": 900 + i, "title": f"Story {i}: OPEC+ agrees to extend output cuts" if i == 0 else f"Story {i}: Fed minutes published",
             "lead": {"url": f"https://example.com/{i}", "outlet": "Reuters"}, "summary": {"text": "OPEC+ members agreed to keep cuts in place.", "label": "x"},
             "outlets": 7 - i, "official": i == 0, "officialSource": "OPEC" if i == 0 else None, "lastSeen": now_iso, "lastSeenFull": "07:40 IST, 10 Dec",
             "facts": "7 outlets", "importance": {"score": 80 - i, "level": "high"}} for i in range(n)]

    async def build_base(store, now):
        return {"stories": base}

    async def library(pool, now=None):
        return {"drivers": []}

    async def card(store, sid, lib, signed_in=False):
        if not link:
            return {"state": "none", "drivers": [], "noLink": {"title": "No link", "why": "No driver matched this story."}}
        return {"state": "linked", "title": "How this reaches India", "drivers": [{"code": "crude", "name": "Crude oil", "matchLabel": "Strong match",
                "moveLine": "Brent +0.6% on the day", "href": "/world/drivers/crude",
                "channels": [{"name": "Input costs", "rules": [{"name": "Paints", "sector": "Chemicals", "levelLabel": "Industry", "effectLabel": "Costs",
                                                                 "line": "Crude derivatives are a large share of paint makers' raw materials."}]}]}]}
    monkeypatch.setattr(stories_view, "build_base", build_base)
    monkeypatch.setattr(desk, "select", lambda stories, f, now, bands: list(stories))
    monkeypatch.setattr(channels, "library", library)
    monkeypatch.setattr(impact_api, "card", card)


def _walk_figures(x):
    if isinstance(x, dict):
        if "label" in x and "value" in x and "key" in x:
            yield x
        for v in x.values():
            yield from _walk_figures(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk_figures(v)


def _assert_every_figure_has_its_source_or_reason(body):
    n = 0
    for f in _walk_figures(body):
        n += 1
        if f["value"] is None:
            assert f["why"], f
        else:
            assert f["source"] and f["valueText"] and (f.get("when") or f["key"] in ("fpi", "dii")), f
    return n


async def _row(st, day, edition):
    async with st.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM world_briefs WHERE day = $1 AND edition = $2", day, edition)
    d = dict(r)
    for k in ("headlines", "body", "ai", "problems", "sources", "run"):
        if isinstance(d[k], str):
            d[k] = json.loads(d[k])
    return d


def _all_text(x):
    if isinstance(x, dict):
        return " ".join(_all_text(v) for v in x.values())
    if isinstance(x, list):
        return " ".join(_all_text(v) for v in x)
    return x if isinstance(x, str) else ""


# ------------------------------------------------------------------------------------------------ a weekday morning
@pytest.mark.integration
async def test_a_weekday_morning_brief_with_gift_nifty_trading(store, monkeypatch):  # noqa: F811
    await _reset(store)
    _stories(monkeypatch)
    async with store.pool.acquire() as conn:
        await _seed_markets(conn, THU_MORNING, date(2026, 12, 9))
        await _event(conn, "t:us-cpi", "US", "United States", "CPI (Nov)", datetime(2026, 12, 10, 13, 30, tzinfo=UTC))
        await _event(conn, "t:in-wpi", "IN", "India", "WPI inflation (Nov)", datetime(2026, 12, 10, 6, 30, tzinfo=UTC), importance=2)
        await _event(conn, "t:low", "JP", "Japan", "Machine tool orders", datetime(2026, 12, 10, 6, 0, tzinfo=UTC), importance=1)
        await _event(conn, "t:tomorrow", "US", "United States", "PPI (Nov)", datetime(2026, 12, 11, 13, 30, tzinfo=UTC))
    assert await B.has_work(store, THU_MORNING)
    out = await B.refresh(store, now=THU_MORNING, ai=False)
    assert out["status"] == "ok" and out["edition"] == "morning" and out["day"] == "2026-12-10" and out["dayKind"] == "trading" and out["reserveReleased"]
    assert not await B.has_work(store, THU_MORNING)
    r = await _row(store, date(2026, 12, 10), "morning")
    body, heads = r["body"], r["headlines"]
    assert r["day_kind"] == "trading" and r["template_version"] == B.TEMPLATE and r["problems"] == [] and r["ai"] is None
    io = body["india_open"]
    assert io["kind"] == "gift" and io["gift"]["value"] == 25881.5 and io["gift"]["source"] == "NSE IX" and io["gift"]["when"] == "07:52 IST, 10 Dec"
    assert io["gap"]["niftyClose"] == 25800 and io["gap"]["gap"] == 81.5 and "above the Nifty 50's close of 9 Dec" in io["gap"]["line"]
    ov = body["overnight"]
    assert ov["usNote"] is None and ov["signal"]["value"] == 0.42 and ov["signal"]["valueText"] == "+0.42%"
    sp = ov["us"][0]
    assert sp["value"] == 7297.07 and sp["changeText"] == "−1.47%" and sp["source"] == "Yahoo Finance" and sp["delay"] and sp["when"]
    mk = {f["key"]: f for f in body["markets"]["items"]}
    assert mk["usdinr"]["value"] == 88.1234 and mk["usdinr"]["source"] == "FBIL reference rate" and mk["usdinr"]["when"] == "9 Dec"
    assert mk["brent"]["value"] == 63.4 and mk["us10y"]["value"] == 4.15 and mk["us10y"]["changeText"] == "+0.03 pts"
    fl = body["flows"]
    assert fl["fpi"]["value"] == -1234.56 and fl["fpi"]["source"] == "NSDL" and fl["dii"]["source"] == "NSE (same-day report)" and fl["session"] == "2026-12-09"
    assert [e["title"] for e in body["calendar"]["items"]] == ["WPI inflation (Nov)", "CPI (Nov)"]      # today's, medium and high only, in time order
    assert body["calendar"]["items"][1]["angle"] and body["calendar"]["title"] == "Today's calendar"
    st = body["stories"]
    assert len(st["items"]) == 3 and st["why"] is None and st["items"][0]["how"]["drivers"][0]["lines"][0]["name"] == "Paints"
    assert st["items"][0]["how"]["drivers"][0]["lines"][0]["sector"] == "Chemicals" and st["items"][0]["summary"]
    gauges = {g["key"]: g for g in body["gauges"]["items"]}
    assert gauges["fed_odds"]["value"] is None and "Atlanta Fed" in gauges["fed_odds"]["why"] and urlparse(gauges["fed_odds"]["link"]).hostname == "www.atlantafed.org"
    assert gauges["shipping_stress"]["value"] == 12.5
    ids = [h["id"] for h in heads]
    assert ids == ["gift", "us", "india-ny", "asia", "markets", "flows", "stories", "calendar"]
    assert heads[0]["text"].startswith("GIFT Nifty 25,881.50 at 07:52 IST, 10 Dec: a market-implied level, not a forecast of the open.")
    assert all(h["source"] for h in heads if h["id"] in ("gift", "us", "markets", "flows")) and "NSDL" in heads[5]["source"]
    assert _assert_every_figure_has_its_source_or_reason(body) > 25
    for line in B.own_lines(body) + [h["text"] for h in heads]:
        assert B.problems(line) == [], line
    assert "Yahoo Finance" in r["sources"] and "FBIL reference rate" in r["sources"] and "NSDL" in r["sources"]
    # an edition already stored is kept; --force builds it again
    again = await B.refresh(store, now=THU_MORNING + timedelta(minutes=20), ai=False)
    assert again["status"] == "ok" and again["note"].startswith("Already built")
    forced = await B.refresh(store, now=THU_MORNING + timedelta(minutes=20), edition="morning", force=True, ai=False)
    assert forced["status"] == "ok" and (await _row(store, date(2026, 12, 10), "morning"))["built_at"] == THU_MORNING + timedelta(minutes=20)


# ------------------------------------------------------------------------------------------------ a weekend
@pytest.mark.integration
async def test_a_weekend_brief_says_so_and_shows_the_overnight_signal_in_place_of_gift_nifty(store, monkeypatch):  # noqa: F811
    await _reset(store)
    _stories(monkeypatch, n=1, link=False)
    async with store.pool.acquire() as conn:
        await _seed_markets(conn, SAT_MORNING, date(2026, 12, 11), gift_fresh=False)
    out = await B.refresh(store, now=SAT_MORNING, ai=False)
    assert out["status"] == "ok" and out["dayKind"] == "weekend"
    r = await _row(store, date(2026, 12, 12), "morning")
    body, heads = r["body"], r["headlines"]
    assert body["day"]["kind"] == "weekend" and body["day"]["line"] == "Saturday: India's market is closed."
    io = body["india_open"]
    assert io["kind"] == "proxy" and io["line"] == B.PROXY_LINE and io["signal"]["value"] == 0.42 and io["gift"]["value"] is None and io["gift"]["why"]
    assert heads[0] == {"id": "day", "title": "Today", "text": "Saturday: India's market is closed.", "source": None, "href": None}
    assert heads[1]["text"] == "GIFT Nifty has no current trade; FinLit's overnight India signal stands in: +0.42% for the US session of 11 Dec."
    st = body["stories"]
    assert st["why"] == "Only 1 market-moving story was seen on the Global Desk in the last 12 hours." and st["items"][0]["how"]["state"] == "none"
    assert st["items"][0]["how"]["why"] == "No driver matched this story."
    assert body["calendar"]["items"] == [] and body["calendar"]["why"] == "No medium- or high-importance release or decision is in the calendar for 12 Dec."
    _assert_every_figure_has_its_source_or_reason(body)


# ------------------------------------------------------------------------------------------------ a US holiday
@pytest.mark.integration
async def test_after_a_us_holiday_the_brief_says_the_us_figures_are_a_day_older(store, monkeypatch):  # noqa: F811
    await _reset(store)
    _stories(monkeypatch, n=0)
    async with store.pool.acquire() as conn:
        await _seed_markets(conn, THANKSGIVING_NEXT, date(2026, 11, 25))
    out = await B.refresh(store, now=THANKSGIVING_NEXT, ai=False)
    r = await _row(store, date(2026, 11, 27), "morning")
    note = r["body"]["overnight"]["usNote"]
    assert out["status"] == "ok" and note == ("No US close is stored for Thursday 26 Nov: a US market holiday, or the close is not stored yet. "
                                               "The US figures are from 25 Nov.")
    async with store.pool.acquire() as conn:     # with the holiday in the calendar, the brief names it
        await _event(conn, "t:us-thanks", "US", "United States", "Thanksgiving Day - market holiday", datetime(2026, 11, 26, 5, 0, tzinfo=UTC),
                     importance=1, category="other", angle=None)
    await B.refresh(store, now=THANKSGIVING_NEXT, edition="morning", force=True, ai=False)
    r = await _row(store, date(2026, 11, 27), "morning")
    assert r["body"]["overnight"]["usNote"].startswith("US markets were shut on Thursday 26 Nov (Thanksgiving Day - market holiday, from the economic calendar)")
    assert "the US figures are from 25 Nov." in [h for h in r["headlines"] if h["id"] == "us"][0]["text"]
    assert r["body"]["stories"]["why"] == "No market-moving story was seen on the Global Desk in the last 12 hours."


# ------------------------------------------------------------------------------------------------ the evening wrap, and an NSE holiday
async def _seed_session(conn):
    rows = []
    for i, s in enumerate(MY_SYMS):
        prev = 100.0 + i
        today = prev * (1.02 if i < 6 else 0.99) if i != 11 else prev      # 6 rose 2%, 5 fell 1%, 1 unchanged
        rows += [(s, date(2026, 12, 9), prev, "NSE"), (s, date(2026, 12, 10), today, "NSE")]
    await conn.executemany("INSERT INTO daily_candles (symbol, day, close, exch) VALUES ($1, $2, $3, $4) ON CONFLICT (symbol, day) DO UPDATE SET close = EXCLUDED.close",
                           rows)
    await conn.executemany("INSERT INTO company_classification (symbol, sector, rule_version) VALUES ($1, $2, 1) ON CONFLICT (symbol) DO UPDATE SET sector = EXCLUDED.sector",
                           [(s, "Brief Metals" if i < 6 else "Brief Pharma") for i, s in enumerate(MY_SYMS)])
    await conn.execute("INSERT INTO flows_index (code, d, close) VALUES ('NIF50', '2026-12-10', 25950) ON CONFLICT (code, d) DO UPDATE SET close = EXCLUDED.close")
    await conn.execute("INSERT INTO flows_daily (d, fii_net, fii_source, dii_net, dii_source) VALUES ('2026-12-10', 512.3, 'nse', -98.7, 'nse') "
                       "ON CONFLICT (d) DO UPDATE SET fii_net = EXCLUDED.fii_net")


@pytest.mark.integration
async def test_the_evening_wrap_reads_indias_day_from_finlits_own_stores(store, monkeypatch):  # noqa: F811
    await _reset(store)
    _stories(monkeypatch)
    async with store.pool.acquire() as conn:
        await _seed_markets(conn, THU_EVENING, date(2026, 12, 9))
        await _seed_session(conn)
        await _event(conn, "t:tomorrow", "US", "United States", "PPI (Nov)", datetime(2026, 12, 11, 13, 30, tzinfo=UTC))
        await _event(conn, "t:today", "US", "United States", "CPI (Nov)", datetime(2026, 12, 10, 13, 30, tzinfo=UTC))
    assert await B.has_work(store, THU_EVENING)
    out = await B.refresh(store, now=THU_EVENING, ai=False)
    assert out["status"] == "ok" and out["edition"] == "evening" and "reserveReleased" not in out
    r = await _row(store, date(2026, 12, 10), "evening")
    it = r["body"]["india_today"]
    assert it["nifty"]["value"] == 25950 and it["nifty"]["changeText"] == "+0.58%" and it["nifty"]["source"] == "FinLit's index store"
    b = it["breadth"]
    assert (b["up"], b["down"], b["flat"]) >= (6, 5, 1) and b["when"] == "10 Dec"
    secs = {s["sector"]: s for s in it["sectors"]}
    assert secs["Brief Metals"]["median"] == 2.0 and secs["Brief Pharma"]["n"] == 6 and secs["Brief Pharma"]["changeText"] == "−1.00%"
    assert "why" not in it and r["body"]["flows"]["session"] == "2026-12-10" and r["body"]["flows"]["fpi"]["source"] == "NSE (same-day report)"
    assert [e["title"] for e in r["body"]["calendar"]["items"]] == ["PPI (Nov)"] and r["body"]["calendar"]["title"] == "Tomorrow's calendar"
    assert [f["key"] for f in r["body"]["world_today"]["europe"]][:1] == ["ftse"] and r["body"]["world_today"]["europe"][0]["value"] == 9710.0
    heads = {h["id"]: h for h in r["headlines"]}
    assert heads["india"]["text"].startswith("Nifty 50 closed at 25,950.00 (+0.58%) on 10 Dec.")
    assert "Widest rise: Brief Metals (+2.00% median, 6 companies)" in heads["sectors"]["text"] or "Brief Metals" in heads["sectors"]["text"]
    for line in B.own_lines(r["body"]) + [h["text"] for h in r["headlines"]]:
        assert B.problems(line) == [], line
    # an NSE holiday: the calendar's India row names it; the evening wrap says India was shut and gives no sector moves for the day
    async with store.pool.acquire() as conn:
        await _event(conn, "t:in-hol", "IN", "India", "Guru Nanak Jayanti - NSE holiday", datetime(2026, 12, 10, 3, 0, tzinfo=UTC), importance=1,
                     category="other", angle=None)
    await B.refresh(store, now=THU_EVENING, edition="evening", force=True, ai=False)
    r = await _row(store, date(2026, 12, 10), "evening")
    assert r["day_kind"] == "holiday" and r["body"]["india_today"]["closed"].startswith("NSE holiday: India's market is closed today (Guru Nanak Jayanti")
    assert [h["id"] for h in r["headlines"]][:2] == ["day", "india"] and "sectors" not in [h["id"] for h in r["headlines"]]


# ------------------------------------------------------------------------------------------------ missing data
@pytest.mark.integration
async def test_with_every_source_absent_each_figure_is_a_dash_with_its_reason(store, monkeypatch):  # noqa: F811
    await _reset(store)
    _stories(monkeypatch, n=0)
    out = await B.refresh(store, now=THU_MORNING, ai=False)
    assert out["status"] == "ok" and out["blanks"] >= 20
    r = await _row(store, date(2026, 12, 10), "morning")
    body = r["body"]
    figs = list(_walk_figures(body))
    assert figs and all(f["value"] is None and f["why"] for f in figs)
    mk = {f["key"]: f for f in body["markets"]["items"]}
    assert mk["usdinr"]["why"] == "No FBIL reference rate is stored yet; the macro job reads it after 19:10 IST."
    fpi_why = body["flows"]["fpi"]["why"]        # none stored, or (beside other tests' older rows) none recent enough: never shown as current
    assert fpi_why.startswith("No FII/FPI figure is stored yet") or fpi_why.endswith("more than 5 days old.")
    assert body["india_open"]["kind"] == "proxy" and body["india_open"]["signal"]["why"]
    heads = {h["id"]: h for h in r["headlines"]}
    assert heads["us"]["text"].startswith("No US index figure: ") and heads["flows"]["text"].startswith("No flows figure: ")
    assert heads["gift"]["text"].startswith("GIFT Nifty has no current trade, and the overnight India signal has no figure: ")
    assert r["sources"] == []
    # figures too old are not shown as current: the rupee of 20 days ago, the flows of 9 days ago
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO macro_points (series, d, v) VALUES ('usdinr_fbil', '2026-11-20', 88.0)")
        await conn.execute("INSERT INTO flows_daily (d, fii_net, fii_source) VALUES ('2026-12-01', 10, 'nsdl')")
    await B.refresh(store, now=THU_MORNING, edition="morning", force=True, ai=False)
    body = (await _row(store, date(2026, 12, 10), "morning"))["body"]
    assert {f["key"]: f for f in body["markets"]["items"]}["usdinr"]["why"] == "FBIL's newest stored rate is from 20 Nov, more than 7 days old."
    assert body["flows"]["fpi"]["why"] == "The newest stored figure is for 1 Dec, more than 5 days old."


@pytest.mark.integration
async def test_a_store_that_cannot_be_read_makes_a_partial_run_whose_reason_is_on_the_page(store, monkeypatch):  # noqa: F811
    await _reset(store)

    async def broken(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(screen, "board", broken)
    monkeypatch.setattr(stories_view, "build_base", broken)
    out = await B.refresh(store, now=THU_MORNING, ai=False)
    assert out["status"] == "partial" and out["errors"] == ["world markets screen: RuntimeError", "stories: RuntimeError"]
    body = (await _row(store, date(2026, 12, 10), "morning"))["body"]
    assert body["overnight"]["us"][0]["why"] == "The world markets screen could not be read for this edition."
    assert body["stories"]["why"] == "The Global Desk's stories could not be read for this edition."


# ------------------------------------------------------------------------------------------------ the AI prose: checked, the template its floor
class FakeRouter:
    def __init__(self, text, ok=True):
        self.text, self.ok, self.asked = text, ok, []

    async def call(self, task, prompt, spec=None, member_data=False, facts=None):
        self.asked.append((task, prompt, spec, facts))
        return Result(task=task, ok=self.ok, facts_only=not self.ok, label="AI-assisted · Not reviewed", data={"summary": self.text} if self.ok else None,
                      provider="fake" if self.ok else None, tried=[{"provider": "fake", "outcome": "ok" if self.ok else "failed"}])

    async def close(self):
        pass


@pytest.mark.integration
async def test_the_ai_summary_is_checked_and_the_template_is_its_floor(store, monkeypatch):  # noqa: F811
    await _reset(store)
    _stories(monkeypatch)
    async with store.pool.acquire() as conn:
        await _seed_markets(conn, THU_MORNING, date(2026, 12, 9))
    good = FakeRouter("Overnight the S&P 500 closed at 7,297.07, down 1.47%, while FPIs sold a net ₹1,234.56 crore in the cash market on 9 Dec.")
    out = await B.refresh(store, now=THU_MORNING, router=good)
    task, prompt, spec, facts = good.asked[0]
    assert task == "brief" and spec.facts == facts and "7,297.07" in facts["lines"] and "never say how any market will open" in prompt.system
    r = await _row(store, date(2026, 12, 10), "morning")
    assert out["ai"] and r["ai"]["label"] == "AI-assisted · not reviewed"   # Part 16: D5's label as fixed and r["ai"]["text"].startswith("Overnight the S&P 500")
    assert r["run"]["ai"]["provider"] == "fake"
    bad = FakeRouter("With GIFT Nifty up, the Nifty is set to open higher and banks will rise through the session today.")
    out = await B.refresh(store, now=THU_MORNING, edition="morning", force=True, router=bad)
    r = await _row(store, date(2026, 12, 10), "morning")
    assert not out["ai"] and r["ai"] is None and "refused by the brief's wording check" in r["ai_note"] and r["run"]["ai"]["refused"]
    assert r["headlines"] and r["body"]["india_open"]["kind"] == "gift"           # the template edition is complete without it
    none = FakeRouter(None, ok=False)
    await B.refresh(store, now=THU_MORNING, edition="morning", force=True, router=none)
    r = await _row(store, date(2026, 12, 10), "morning")
    assert r["ai"] is None and r["ai_note"].startswith("No AI provider gave a text")
    # no provider set up (the server today): the router is not even asked
    await B.refresh(store, now=THU_MORNING, edition="morning", force=True)
    assert (await _row(store, date(2026, 12, 10), "morning"))["ai_note"] == "No AI provider is set up, so the brief is FinLit's template only."


def test_a_refused_line_of_finlits_own_is_left_out_never_shown():
    body = {"day": {"line": "A trading day."}, "x": {"note": "Nifty set to open higher", "why": "fine"}}
    heads = [{"id": "a", "text": "Banks will rise today", "source": None}, {"id": "b", "text": "S&P 500 7,297.07.", "source": None}]
    b2, h2, found = B.checked(body, heads)
    assert b2["x"]["note"] is None and b2["x"]["why"] == "fine" and [h["id"] for h in h2] == ["b"] and len(found) == 2


# ------------------------------------------------------------------------------------------------ the route
async def _desk(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


@pytest.mark.integration
async def test_the_route_follows_the_desk_switch_and_gives_gold_and_platinum_the_full_edition(app, anon, monkeypatch):  # noqa: F811
    st = app.state.store
    await _reset(st)
    _stories(monkeypatch)
    await _desk(app, False)
    try:
        r = await anon.get("/api/world/brief")
        assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        free = await signed_in(app, "brief-free@example.com")
        assert (await free.get("/api/world/brief")).status_code == 403
        await _desk(app, True)
        assert (await anon.get("/api/world/brief")).status_code == 401
        empty = (await free.get("/api/world/brief")).json()
        assert empty["empty"] is True and empty["why"].startswith("No brief is stored yet") and empty["disclaimer"] == B.DISCLAIMER
        async with st.pool.acquire() as conn:
            await _seed_markets(conn, THU_MORNING, date(2026, 12, 9))
        await B.refresh(st, now=THU_MORNING, ai=False)
        await B.refresh(st, now=THU_EVENING, ai=False)
        r = await free.get("/api/world/brief")
        assert r.status_code == 200 and "private" in r.headers["cache-control"] and "Cookie" in r.headers["vary"]
        b = r.json()
        assert b["edition"] == "evening" and b["full"] is False and "body" not in b and "ai" not in b and b["locked"]["plans"] == ["gold", "platinum"]
        assert b["headlines"] and b["label"] == "Automated brief" and [p["edition"] for p in b["past"]] == ["evening", "morning"]
        gold = await signed_in(app, "brief-gold@example.com", plan="gold")
        plat = await signed_in(app, "brief-plat@example.com", plan="platinum")
        combined = await signed_in(app, "brief-comb@example.com", plan="combined")
        for c in (gold, plat):
            g = (await c.get("/api/world/brief?date=2026-12-10&edition=morning")).json()
            assert g["full"] is True and g["edition"] == "morning" and g["body"]["india_open"]["kind"] == "gift" and "locked" not in g
        assert (await combined.get("/api/world/brief")).json()["full"] is False
        assert (await free.get("/api/world/brief?edition=noon")).status_code == 400
        assert (await free.get("/api/world/brief?date=10-12-2026")).status_code == 400
        assert (await free.get("/api/world/brief?date=2026-01-01&edition=morning")).status_code == 404
        # a new edition is served at once (the cache follows the job's version)
        await B.refresh(st, now=THU_EVENING + timedelta(minutes=5), edition="evening", force=True, ai=False)
        assert (await free.get("/api/world/brief")).json()["builtAt"].startswith("2026-12-10T15:10")
    finally:
        await _desk(app, False)
        async with st.pool.acquire() as conn:
            await _clean(conn)


def test_full_edition_is_for_gold_platinum_and_administrators():
    class Ctx:
        def __init__(self, plan, role="member", extra=None):
            self.plan, self.role, self.extra = plan, role, extra or {}
    assert brief_api.full_for(Ctx("gold")) and not brief_api.full_for(Ctx("silver")) and not brief_api.full_for(Ctx("basic"))
    assert brief_api.full_for(Ctx("basic", "admin")) and not brief_api.full_for(Ctx("basic", "admin", {"view_as": "free"}))


# ------------------------------------------------------------------------------------------------ the job
def test_the_world_brief_job_is_declared_light_and_after_the_sector_jobs_last_start():
    job = next(j for j in build_jobs({}) if j.name == "world-brief")
    assert job.args == ("refresh-world-brief", "--max-minutes", "3") and job.max_runtime_min == 8 and job.weight_mb == 220   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert [(w.window, w.not_before) for w in job.windows] == [("MORNING", (7, 50)), ("AFTER_CLOSE", (20, 30))]
    assert job.probe == "world-brief" and job.owns == ("world_brief",) and job.sla.hours == 14
    assert LIMIT_POLICY["world-brief"].startswith("deadline:")
    assert B.MORNING_AT > (7, 30) and B.MORNING_AT < (9, 0)              # after the sector job's last start, before NSE's pre-open
    from finlit.jobs import freshness, probes
    assert '"world_brief"' in Path(freshness.__file__).read_text(encoding="utf-8")
    assert '"world-brief": world_brief' in Path(probes.__file__).read_text(encoding="utf-8")


def test_the_page_is_private_and_the_ask_tool_knows_it():
    from finlit import seo
    from finlit.ask import site_pages
    assert "world/brief" in seo.PRIVATE
    page = next(p for p in site_pages.PAGES if p.key == "world_brief")
    assert page.link == "/world/brief" and page.reads[0].route == "/api/world/brief"


def test_the_migration_is_211_and_grants_the_api_role():
    sql = (Path(B.__file__).parent.parent / "migrations" / "211_world_briefs.sql").read_text()
    assert "CREATE TABLE IF NOT EXISTS world_briefs" in sql and "UNIQUE (day, edition)" in sql and "finlit_api" in sql
