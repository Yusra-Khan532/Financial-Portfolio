"""Task #958, step 4: the market run with 1,000 members and 20,000 alerts ends within a minute (the developer pack's prompt 3)."""
import json
import time
from datetime import timedelta

import pytest


from test_alerts_v2_runs_958 import World, at
from test_integration import store  # noqa: F401  (fixture)


@pytest.mark.integration
async def test_twenty_thousand_alerts_in_a_minute(store):  # noqa: F811
    await store.redis.flushdb()
    w = World(store)
    await w.sql("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
    await w.sql("INSERT INTO companies (symbol, name) SELECT 'S' || n, 'Share ' || n FROM generate_series(1, 1000) n")
    await w.sql("INSERT INTO daily_candles (symbol, exch, day, open, high, low, close, volume) SELECT 'S' || n, 'NSE', d::date, 100, 101, 99, 100, 1000 FROM generate_series(1, 1000) n, "
                "generate_series('2026-11-20'::date, '2026-12-22'::date, '1 day') d WHERE extract(isodow FROM d) < 6")
    await w.sql("INSERT INTO users (email, password_hash, plan, email_verified_at) SELECT 'm' || n || '@example.com', 'x', 'platinum', now() FROM generate_series(1, 1000) n")
    rows = json.dumps({"lists": [{"id": "a", "name": "A", "symbols": [f"S{i}" for i in range(1, 31)]}]})
    await w.sql("INSERT INTO user_state (user_id, watchlist) SELECT id, $1::jsonb FROM users", rows)
    # each member: 19 alerts on one share each, and one on all 30 shares of the list
    await w.sql("INSERT INTO alert_rules (user_id, target, kind, code, alert, value, frequency, channel, created_at) SELECT u.id, 'one', 'stock', 'S' || (1 + (u.n * 7 + k * 53) % 1000), a.alert, a.v, 'every', 'dashboard', $1 "
                "FROM (SELECT id, row_number() OVER () AS n FROM users) u, generate_series(1, 19) k, LATERAL (SELECT CASE WHEN k % 2 = 0 THEN 'price_move_day' ELSE 'price_above' END AS alert, CASE WHEN k % 2 = 0 THEN 5 ELSE 104 END AS v) a",
                at(8) - timedelta(days=30))
    await w.sql("INSERT INTO alert_rules (user_id, target, alert, value, frequency, channel, created_at) SELECT id, 'all_stocks', 'price_move_day', 5, 'day', 'whatsapp', $1 FROM users", at(8) - timedelta(days=30))
    assert await store.pool.fetchval("SELECT count(*) FROM alert_rules") == 20000
    w.prev = {f"S{i}": 100.0 for i in range(1, 1001)}
    took = []
    for m, move in ((0, 0.0), (5, 6.0), (10, 6.0)):                # a quiet round that learns the levels, one where every tenth share moves 6%, and the same again
        w.price = {s: 100.0 + (move if i % 10 == 0 else 0.0) for i, s in enumerate(w.prev)}
        t = time.perf_counter()
        out = await w.market(at(10, m))
        took.append(time.perf_counter() - t)
        assert out["status"] == "ok" and out["alerts"] == 20000 and (out["fired"] > 1000) == (m == 5), out
    print("seconds", [round(x, 1) for x in took], out)
    assert max(took) < 60, took
    assert await store.pool.fetchval("SELECT max(n) FROM (SELECT count(*) AS n FROM alert_messages GROUP BY user_id) x") == 1
