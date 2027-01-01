"""Task #659, points 1, 3 and 4 of 29 Dec 2026. Saved prices are read on today's footing: a bonus or a split is never shown as a fall ("Since added", Changes, the
Track record, Top gainers), a fall nobody has explained is held back with its reason, and a list built again for the same close leaves no false "left" entries.
Invented companies: BONUSCO (1:1 bonus, candles on the new footing), FALLCO (a one-day fall of 60% still in the candles), SLOWCO (really down 45%, over weeks)."""
import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from finlit.presets import history, record, savedlists
from test_integration import ingested, store  # noqa: F401  (fixtures)

PID, CHIPS = "momentum-leaders", "none"
DAYS = [date(2026, 12, d) for d in (1, 2, 3, 4, 7, 8)]
SAVED = {"BONUSCO": [200, 204, 208, 212, 108, 110], "FALLCO": [100, 101, 102, 103, 41, 42], "SLOWCO": [100, 90, 80, 70, 62, 55], "STEADY": [50, 51, 52, 53, 54, 55]}
CANDLES = {**SAVED, "BONUSCO": [100, 102, 104, 106, 108, 110]}          # the exchange candles were loaded again after the bonus
pytestmark = pytest.mark.integration


async def seed(st):
    async with st.pool.acquire() as conn:
        await conn.execute("TRUNCATE screen_spells, screen_runs, screen_snapshots, gainers, preset_meta")
        await conn.execute("DELETE FROM daily_candles WHERE symbol = ANY($1::text[])", list(SAVED))
        for k, d in enumerate(DAYS):
            await conn.execute("INSERT INTO screen_runs (preset_id, chips, session, registry, n, list_hash) VALUES ($1,$2,$3,1,4,'x')", PID, CHIPS, d)
            for n, s in enumerate(SAVED, 1):
                await conn.execute("INSERT INTO screen_snapshots (preset_id, chips, session, symbol, rank, close, row) VALUES ($1,$2,$3,$4,$5,$6,$7::jsonb)",
                                   PID, CHIPS, d, s, n, float(SAVED[s][k]), json.dumps({"symbol": s, "name": s.title()}))
                await conn.execute("INSERT INTO daily_candles (symbol, day, open, high, low, close, volume, exch) VALUES ($1,$2,$3,$3,$3,$3,1000,'NSE')", s, d, float(CANDLES[s][k]))


async def test_since_added_is_measured_on_todays_footing_and_an_unchecked_fall_is_held_back(store):  # noqa: F811
    await seed(store)
    sl = await savedlists.load(store, PID, CHIPS)
    got = {s: savedlists.row_figures(sl, s, DAYS[-1], None, {}) for s in SAVED}
    assert got["BONUSCO"]["since_added_pct"] == 10.0 and got["BONUSCO"]["price_added"] == 100 and got["BONUSCO"].get("since_added_note") is None          # was -45.0%
    assert got["SLOWCO"]["since_added_pct"] == -45.0 and got["SLOWCO"].get("since_added_note") is None                                                    # a real fall is shown
    assert got["STEADY"]["since_added_pct"] == 10.0
    assert got["FALLCO"]["since_added_pct"] is None and "more than 40% in one day (7 Dec)" in got["FALLCO"]["since_added_note"]
    before = savedlists.row_figures(sl, "FALLCO", DAYS[3], 42.0, {})
    assert before["since_added_pct"] == 3.0 and before["since_then_pct"] is None and "7 Dec" in before["since_then_note"]          # up to the day before it is a plain figure
    async with store.pool.acquire() as conn:          # a stored list is never edited
        assert await conn.fetchval("SELECT close FROM screen_snapshots WHERE symbol='BONUSCO' AND session=$1", DAYS[0]) == 200


async def test_a_recorded_split_the_candles_still_hold_is_shown_on_the_new_footing(store, monkeypatch):  # noqa: F811
    from finlit import candles
    await seed(store)
    monkeypatch.setitem(candles.ACTIONS, "FALLCO", [("2026-12-07", 2.5, "split, invented")])
    sl = await savedlists.load(store, PID, CHIPS)
    got = savedlists.row_figures(sl, "FALLCO", DAYS[-1], None, {})
    assert got["since_added_pct"] == 5.0 and got["price_added"] == 40 and got.get("since_added_note") is None


async def test_the_track_record_and_changes_count_no_bonus_as_a_fall(store):  # noqa: F811
    await seed(store)
    async with store.pool.acquire() as conn:          # BONUSCO and FALLCO leave on the last close
        await conn.execute("DELETE FROM screen_snapshots WHERE symbol IN ('BONUSCO', 'FALLCO') AND session = $1", DAYS[-1])
        for s in ("BONUSCO", "FALLCO"):
            await conn.execute("INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, left_on, close_left, sessions_on, registry_added) VALUES ($1,$2,$3,$4,$5,$6,$7,5,1)",
                               PID, CHIPS, s, DAYS[0], float(SAVED[s][0]), DAYS[-1], float(SAVED[s][-1]))
    body = record.build_record(await record.load(store, PID, CHIPS), {})
    step = {p["date"]: p for p in body["points"]}["2026-12-07"]
    assert step["held"] == 4 and step["priced"] == 3                                                     # FALLCO is left out of that step, never guessed
    k = [p["list_index"] for p in body["points"]]
    assert round(k[4] / k[3] - 1, 4) == round(((108 / 106 - 1) + (62 / 70 - 1) + (54 / 53 - 1)) / 3, 4)          # was about -27% for the day
    left = {x["symbol"]: x for x in body["changes"][-1]["left"]}
    assert left["BONUSCO"]["change_pct"] == 10.0 and left["FALLCO"]["change_pct"] is None and "7 Dec" in left["FALLCO"]["change_note"]


async def test_top_gainers_measure_the_highest_close_on_the_same_footing(store):  # noqa: F811
    await seed(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM screen_runs WHERE session = $1", DAYS[-1])
        for s, c in (("BONUSCO", 102.0), ("FALLCO", 101.0)):
            await conn.execute("INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, registry_added) VALUES ($1,$2,$3,$4,$5,1)", PID, CHIPS, s, DAYS[1], c)
    fr = SimpleNamespace(as_of=DAYS[-1], symbols=["BONUSCO", "FALLCO"], get=lambda i, k: [110.0, 42.0][i] if k == "price" else None, market=None,
                         t=SimpleNamespace(pos={"BONUSCO": 0, "FALLCO": 1}, name=["Bonus Co", "Fall Co"], sector_label=[None, None]))
    await history.gainers(store, fr, {})
    got = (await history.gainers_for(store, "advanced", "month", None))["rows"]
    assert [(r["symbol"], r["since"], r["highest"]) for r in got] == [("BONUSCO", 7.84, 7.84)]          # "Highest since" was +107.8%, from the old share
    async with store.pool.acquire() as conn:          # a night saved before the repair reads right too, and its stored row stays as it was
        await conn.execute("UPDATE gainers SET row = row || '{\"highest\": 107.84}'::jsonb")
        assert (await history.gainers_for(store, "advanced", "month", DAYS[-1]))["rows"][0]["highest"] == 7.84
        assert await conn.fetchval("SELECT (row->>'highest')::float8 FROM gainers WHERE win='month'") == 107.84


def frame(day):
    return SimpleNamespace(as_of=day, symbols=[], get=lambda i, k: None, market=None, t=SimpleNamespace(pos={}))


def body(day, syms):
    return {"asOf": day.isoformat(), "version": 1, "exportRows": [{"symbol": s, "price_on": 10.0} for s in syms]}


async def spells(conn):
    return [(r["symbol"], r["added_on"], r["left_on"]) for r in await conn.fetch("SELECT symbol, added_on, left_on FROM screen_spells ORDER BY symbol, added_on, id")]


async def test_a_list_built_again_for_the_same_close_leaves_no_false_left_entries(store):  # noqa: F811
    from finlit.presets.registry import BY_ID
    p, d1, d2 = BY_ID[PID], DAYS[0], DAYS[1]
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE screen_spells, screen_runs, screen_snapshots, gainers, preset_meta")
    await history.record(store, frame(d1), [(p, [], body(d1, ["AAA", "BBB"]))])
    await history.record(store, frame(d2), [(p, [], body(d2, []))])                       # the night that failed: everybody "left"
    await history.record(store, frame(d2), [(p, [], body(d2, ["AAA", "CCC"]))])           # built again with its prices
    async with store.pool.acquire() as conn:
        assert await spells(conn) == [("AAA", d1, None), ("BBB", d1, d2), ("CCC", d2, None)]
    await history.record(store, frame(d2), [(p, [], body(d2, ["AAA", "CCC"]))])           # and once more: nothing moves
    async with store.pool.acquire() as conn:
        assert await spells(conn) == [("AAA", d1, None), ("BBB", d1, d2), ("CCC", d2, None)]


async def test_the_entries_of_28_december_are_joined_again_and_the_old_rows_are_kept(store):  # noqa: F811
    await seed(store)
    ins = "INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, left_on, left_reason, close_left, sessions_on, registry_added) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,1)"
    async with store.pool.acquire() as conn:
        await conn.execute(ins, PID, CHIPS, "STEADY", DAYS[0], 50.0, DAYS[2], "it no longer meets the screen's rules", 52.0, 2)
        await conn.execute(ins, PID, CHIPS, "STEADY", DAYS[2], 52.0, DAYS[4], "its trend weakened", 54.0, 2)
        await conn.execute(ins, PID, CHIPS, "STEADY", DAYS[4], 54.0, None, None, None, None)
        await conn.execute(ins, PID, CHIPS, "SLOWCO", DAYS[0], 100.0, DAYS[1], "its trend weakened", 90.0, 1)          # left, and joined two closes later: two real entries
        await conn.execute(ins, PID, CHIPS, "SLOWCO", DAYS[3], 70.0, None, None, None, None)
        old = [json.loads(r["r"]) for r in await conn.fetch("SELECT to_jsonb(s)::text AS r FROM screen_spells s WHERE symbol='STEADY' ORDER BY id")]
    assert await history.join_split_spells(store) == {"spellsJoined": 2}
    async with store.pool.acquire() as conn:
        assert await spells(conn) == [("SLOWCO", DAYS[0], DAYS[1]), ("SLOWCO", DAYS[3], None), ("STEADY", DAYS[0], None)]
        kept = json.loads(await conn.fetchval("SELECT value::text FROM preset_meta WHERE key='spells_joined'"))
        assert kept[0]["rows"] == old
    assert await history.join_split_spells(store) == {"spellsJoined": 0}


async def test_an_entry_that_ended_later_keeps_its_end_and_its_count(store):  # noqa: F811
    await seed(store)
    ins = "INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, left_on, left_reason, close_left, sessions_on, registry_added) VALUES ($1,$2,'STEADY',$3,50,$4,$5,$6,$7,1)"
    async with store.pool.acquire() as conn:
        await conn.execute(ins, PID, CHIPS, DAYS[0], DAYS[2], "x", 52.0, 2)
        await conn.execute(ins, PID, CHIPS, DAYS[2], DAYS[5], "its trend weakened", 55.0, 3)
    await history.join_split_spells(store)
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT added_on, left_on, left_reason, close_left, sessions_on FROM screen_spells")
    assert tuple(r) == (DAYS[0], DAYS[5], "its trend weakened", 55.0, 5)
