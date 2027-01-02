"""Task #621, pack 01 (Screen track record and Changes): the record maths on fixed saved lists, GET /presets/{id}/record (plan gate, switch, top 10,
cache per close) and "Tell me when this list changes" (allowance, the alert run, dedupe)."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit import alertengine, p1_flags
from finlit.presets import engine, listalerts, record
from finlit.presets.registry import BY_ID

MIGRATIONS = Path(__file__).resolve().parents[1] / "finlit" / "migrations"
T = date.today()
D1, D12, D2, D3, D4 = T - timedelta(days=8), T - timedelta(days=7), T - timedelta(days=6), T - timedelta(days=5), T - timedelta(days=4)
RUNS = [(D1, 3, 1), (D2, 3, 1), (D3, 2, 2), (D4, 3, 2)]          # the rules change on D3 (registry 1 -> 2); no list saved on D12
SNAPS = [(D1, "AAA", 1, 100.0, "Aaa Ltd"), (D1, "BBB", 2, 200.0, "Bbb Ltd"), (D1, "CCC", 3, 50.0, "Ccc Ltd"),
         (D2, "AAA", 1, 110.0, "Aaa Ltd"), (D2, "BBB", 2, 190.0, "Bbb Ltd"), (D2, "DDD", 3, 30.0, "Ddd Ltd"),
         (D3, "AAA", 1, 121.0, "Aaa Ltd"), (D3, "DDD", 2, 33.0, "Ddd Ltd"),
         (D4, "AAA", 1, 121.0, "Aaa Ltd"), (D4, "DDD", 2, 33.0, "Ddd Ltd"), (D4, "EEE", 3, 10.0, "Eee Ltd")]
SPELLS = [("CCC", D2, 55.0, "its trend weakened"), ("BBB", D3, None, "screen rules updated")]
BENCH = {D1.isoformat(): 1000.0, D12.isoformat(): 1005.0, D2.isoformat(): 1010.0, D3.isoformat(): 1030.3}     # NIFTY 500's D4 close is not in yet


def saved():
    return record.make(RUNS, SNAPS, SPELLS, {"AAA": {"prism_final": 81, "prism_label": "Strong", "prism_st_score": 40}})


def test_the_list_moves_by_the_plain_average_of_the_last_lists_members_a_leaver_at_its_close_that_day():
    idx, held, priced = record.index_series(saved())
    # D1 -> D2: AAA +10%, BBB -5%, CCC (left on D2, its close that day 55) +10% => +5%; D2 -> D3: AAA +10%, DDD +10%, BBB left with no close => left out
    assert [round(x, 4) for x in idx] == [100.0, 105.0, 115.5, 115.5] and held == [0, 3, 3, 2] and priced == [0, 3, 2, 2]


def test_top_10_cuts_each_saved_list_to_its_positions_before_the_average():
    sv = saved()
    assert list(record.members(sv, D2, 1)) == ["AAA"]
    assert [round(x, 4) for x in record.index_series(sv, 1)[0]] == [100.0, 110.0, 121.0, 121.0]


def test_nifty_500_is_on_the_same_scale_and_null_when_its_close_is_not_in_never_carried():
    assert [None if x is None else round(x, 4) for x in record.bench_series([D1, D2, D3, D4], BENCH)] == [100.0, 101.0, 103.03, None]
    assert record.bench_series([D4], BENCH) == [None]


def test_the_verdict_and_tiles_compare_like_for_like_up_to_nifty_500s_last_close():
    body = record.build_record(saved(), BENCH, "all", True)
    s = body["summary"]
    assert body["bench_last"] == D3.isoformat() and body["latest"] == D4.isoformat() and body["first"] == D1.isoformat()
    assert s["list_pct"] == 15.5 and s["bench_pct"] == 3.03 and s["gap"] == 12.47 and s["to"] == D3.isoformat()
    assert s["beat"] == 2 and s["compared"] == 2 and s["sessions"] == 3 and s["joins"] == 2 and s["leaves"] == 2 and s["per_close"] == 1.33 and s["rule_changes"] == 1
    assert s["dip_list"] == 0.0 and s["dip_bench"] == 0.0
    assert [p["rules"] for p in body["points"]] == [1, 1, 2, 2] and body["points"][-1]["bench_index"] is None and body["points"][0]["list_index"] == 100.0


def test_periods_split_on_every_rules_day_and_never_show_nifty_500_as_zero_when_it_is_not_in():
    segs = record.build_record(saved(), BENCH)["segments"]
    assert segs[0] == {"from": D1.isoformat(), "to": D3.isoformat(), "lists": 2, "list_pct": 15.5, "bench_pct": 3.03, "bench_to": D3.isoformat()}
    assert segs[1] == {"from": D3.isoformat(), "to": D4.isoformat(), "lists": 1, "list_pct": 0.0, "bench_pct": None, "bench_to": None}
    # the chained figure equals the periods chained together
    assert round((1 + segs[0]["list_pct"] / 100) * (1 + segs[1]["list_pct"] / 100) * 100 - 100, 3) == record.build_record(saved(), BENCH)["summary"]["list_pct_latest"]


def test_the_running_period_stops_where_nifty_500_stops_so_both_columns_cover_the_same_days():
    """Task #659 (fault 45): "17 Dec to 28 Dec" stood beside a NIFTY 500 that ended on 24 Dec, and the gap compared two stretches of days."""
    bench = {d: v for d, v in BENCH.items() if d <= D2.isoformat()}
    seg = record.build_record(saved(), bench)["segments"][0]
    whole = record.segments(record.make([(d, n, 1) for d, n, _ in RUNS[:3]], SNAPS, SPELLS, {}), [100.0, 105.0, 115.5], [100.0, 101.0, None])[-1]
    assert (whole["to"], whole["bench_to"], whole["lists"], whole["list_pct"], whole["bench_pct"]) == (D2.isoformat(), D2.isoformat(), 1, 5.0, 1.0)
    assert seg["to"] == D3.isoformat() and seg["bench_to"] == D2.isoformat()      # a finished period keeps its own last day


def test_dip_is_the_biggest_fall_from_a_running_high():
    assert record.dip([100, 110, 99, 120], 3) == -10.0 and record.dip([None, None], 1) is None


def test_changes_list_every_close_with_joins_leaves_reasons_and_the_night_not_saved():
    ch = record.build_record(saved(), BENCH)["changes"]
    assert [c["date"] for c in ch] == [D1.isoformat(), D12.isoformat(), D2.isoformat(), D3.isoformat(), D4.isoformat()]
    assert ch[0]["first"] and not ch[1]["saved"] and ch[1]["count"] is None
    assert ch[2]["joined"] == ["DDD"] and ch[2]["left"] == [{"symbol": "CCC", "added_on": D1.isoformat(), "lists_on": 1, "change_pct": 10.0, "reason": "its trend weakened"}]   # task #660 (09-s27): to its close the day it left (55), was 0.0
    assert ch[3]["rulesUpdated"] and ch[3]["left"][0]["symbol"] == "BBB" and ch[3]["left"][0]["reason"] == "screen rules updated"
    assert ch[4]["joined"] == ["EEE"] and ch[4]["left"] == []
    assert sum(len(c["left"]) for c in ch) == record.build_record(saved(), BENCH)["summary"]["leaves"]


def test_todays_members_carry_their_move_since_joining_and_nifty_500_to_its_last_close():
    m = {x["symbol"]: x for x in record.build_record(saved(), BENCH)["members"]}
    assert list(m) == ["AAA", "DDD", "EEE"]
    assert m["AAA"]["since_added_pct"] == 21.0 and m["AAA"]["first"] and m["AAA"]["bench_since_added_pct"] == 3.03 and m["AAA"]["prism_final"] == 81
    assert m["DDD"]["added_on"] == D2.isoformat() and m["DDD"]["since_added_pct"] == 10.0 and m["DDD"]["bench_since_added_pct"] == 2.01 and m["DDD"]["bench_to"] == D3.isoformat()
    assert m["EEE"]["since_added_pct"] == 0.0 and m["EEE"]["bench_since_added_pct"] is None and m["EEE"]["name"] == "Eee Ltd"


def test_an_empty_record_and_a_one_day_record_have_no_figures():
    one = record.build_record(record.make(RUNS[:1], SNAPS[:3]), BENCH)
    assert one["summary"]["list_pct"] is None and one["summary"]["per_close"] is None and one["segments"][0]["list_pct"] is None
    assert record.build_record(record.make([], []), BENCH)["points"] == []


def test_the_alert_message_describes_the_list_and_never_advises():
    title, body = listalerts.message("Highest-rated large caps", date(2026, 12, 7), ["AAA", "BBB"], [("CCC", "its trend weakened")])
    assert title == "Highest-rated large caps: 2 joined, 1 left"
    assert body.startswith("After the 7 Dec close") and "CCC (its trend weakened)" in body and body.endswith("it is not advice.")
    low = body.lower()
    assert not any(w in low.split() for w in ("buy", "sell", "hold", "entry", "breakout", "setup"))


def test_the_migration_adds_the_alert_table_and_turns_the_switch_on_unless_an_administrator_set_it():
    sql = (MIGRATIONS / "212_p1_track.sql").read_text()
    assert "CREATE TABLE IF NOT EXISTS screen_list_alerts" in sql and "name = 'p1_track'" in sql and "updated_by IS NULL" in sql and "enabled = true" in sql


# ------------------------------------------------------------------------------------------------------------------------------- over HTTP
from test_auth import app, signed_in  # noqa: F401,E402  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401,E402  (fixtures)

PID = "highest-rated-large"


async def seed(st, pid=PID):
    key = engine.chip_key(engine.resolve_chips(BY_ID[pid], None))
    async with st.pool.acquire() as conn:
        await conn.execute("TRUNCATE screen_runs, screen_snapshots, screen_spells, screen_list_alerts")
        await conn.execute("DELETE FROM auto_alert_sent WHERE kind = $1", listalerts.KIND)
        await conn.executemany("INSERT INTO screen_runs (preset_id, chips, session, registry, n, list_hash) VALUES ($1,$2,$3,$4,$5,'x')", [(pid, key, d, reg, n) for d, n, reg in RUNS])
        await conn.executemany("INSERT INTO screen_snapshots (preset_id, chips, session, symbol, rank, close, row) VALUES ($1,$2,$3,$4,$5,$6,$7::jsonb)",
                               [(pid, key, d, s, k, c, json.dumps({"symbol": s, "name": nm, "prism_final": 70})) for d, s, k, c, nm in SNAPS])
        await conn.executemany("INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, left_on, close_left, left_reason, registry_added) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,1)",
                               [(pid, key, s, D1, 1.0, d, c, r) for s, d, c, r in SPELLS])
        await conn.execute("INSERT INTO preset_meta (key, value) VALUES ('bench', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value = $1::jsonb", json.dumps(BENCH))
    return key


@pytest.fixture
def fresh_cache(monkeypatch):
    monkeypatch.setattr(record, "CACHE_KEY", f"p1:rec:test:{datetime.now().timestamp()}:")


@pytest.mark.integration
async def test_record_over_http_gold_only_with_top_10_and_cached_per_close(app, store, fresh_cache, monkeypatch):  # noqa: F811
    await seed(store)
    gold = await signed_in(app, "rec-g@example.com", plan="gold")
    r = await gold.get(f"/api/screener/presets/{PID}/record")
    b = r.json()
    assert r.status_code == 200 and b["summary"]["list_pct"] == 15.5 and b["summary"]["bench_pct"] == 3.03 and len(b["points"]) == 4 and b["top10"] is True
    assert b["name"] and b["changes"][1]["saved"] is False and b["members"][0]["symbol"] == "AAA"
    t = (await gold.get(f"/api/screener/presets/{PID}/record?scope=top10")).json()
    assert t["scope"] == "top10" and t["summary"]["whole_pct"] == 15.5 and "whole_index" in t["points"][0]
    assert (await gold.get(f"/api/screener/presets/{PID}/record?scope=bogus")).status_code == 422
    assert (await gold.get("/api/screener/presets/momentum-leaders/record?scope=top10")).status_code == 409
    assert (await gold.get("/api/screener/presets/gainers-day/record")).status_code == 409
    monkeypatch.setattr(record, "build_record", lambda *a, **k: (_ for _ in ()).throw(AssertionError("recomputed")))   # the same close is served from the cache
    assert (await gold.get(f"/api/screener/presets/{PID}/record")).json()["summary"]["gap"] == 12.47
    silver = await signed_in(app, "rec-s@example.com", plan="silver")
    assert (await silver.get(f"/api/screener/presets/{PID}/record")).status_code == 403
    await gold.aclose()
    await silver.aclose()


@pytest.mark.integration
async def test_switched_off_the_record_and_the_alert_are_not_there(app, store, fresh_cache):  # noqa: F811
    await seed(store)
    gold = await signed_in(app, "rec-off@example.com", plan="gold")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('p1_track', false) ON CONFLICT (name) DO UPDATE SET enabled = false")
    p1_flags.reset()
    try:
        assert (await gold.get(f"/api/screener/presets/{PID}/record")).status_code == 404
        assert (await gold.put(f"/api/screener/presets/{PID}/alert")).status_code == 404
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'p1_track'")
        p1_flags.reset()
    assert (await gold.get(f"/api/screener/presets/{PID}/record")).status_code == 200
    await gold.aclose()


class Mail:
    def __init__(self):
        self.sent = []

    async def send(self, to, subject, text, headers=None):      # the mailer's interface (task #668 added the headers)
        self.sent.append((to, subject, text))


@pytest.mark.integration
async def test_tell_me_when_this_list_changes_counts_once_and_the_alert_run_tells_once(app, store, monkeypatch):  # noqa: F811
    key = await seed(store)
    gold = await signed_in(app, "rec-alert@example.com", plan="gold")
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'p1_track'")
    p1_flags.reset()
    assert (await gold.get(f"/api/screener/presets/{PID}/alert")).json()["on"] is False
    on = await gold.put(f"/api/screener/presets/{PID}/alert")
    assert on.status_code == 200 and on.json()["on"] is True and on.json()["used"] == 1
    assert (await gold.put(f"/api/screener/presets/{PID}/alert")).json()["used"] == 1        # turning it on twice is still one alert
    async with store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'rec-alert@example.com'")
        await conn.execute("UPDATE users SET email_verified_at = now() WHERE id = $1", uid)
        await conn.execute("UPDATE screen_list_alerts SET created_at = $2 WHERE user_id = $1", uid, datetime.combine(D3, datetime.min.time(), tzinfo=timezone.utc))
    assert await listalerts.auto_list_alerts(store.pool, Mail(), "https://example.test") == 1
    assert await listalerts.auto_list_alerts(store.pool, Mail(), "https://example.test") == 0             # the same close is never told twice
    async with store.pool.acquire() as conn:
        n = await conn.fetchrow("SELECT title, body, link FROM notifications WHERE user_id = $1 ORDER BY id DESC LIMIT 1", uid)
        assert await listalerts.count(conn, uid) == 1
    assert n["title"].endswith(": 1 joined, 0 left") and "EEE" in n["body"] and n["link"] == f"/advanced-score-screener?preset={PID}"
    # a change saved before the member turned it on is not told
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM auto_alert_sent WHERE kind = $1", listalerts.KIND)
        await conn.execute("UPDATE screen_list_alerts SET created_at = now() + interval '2 days' WHERE user_id = $1", uid)
    assert await listalerts.auto_list_alerts(store.pool, Mail(), "https://example.test") == 0
    off = await gold.delete(f"/api/screener/presets/{PID}/alert")
    assert off.json()["on"] is False and off.json()["used"] == 0
    monkeypatch.setitem(alertengine.ALERT_LIMITS, "gold", 0)
    full = await gold.put(f"/api/screener/presets/{PID}/alert")
    assert full.status_code == 403 and full.json()["detail"]["status"] == "plan_limit"
    assert key
    await gold.aclose()
