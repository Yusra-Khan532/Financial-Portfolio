"""Task #934 (prepared, never run before the owner's yes): moving members' saved old symbols (finlit/saved_symbols.py). Members and companies are made up."""
import json
import pathlib

import pytest

from finlit import saved_symbols as sv
from test_integration import store  # noqa: F401

MOVES = {"OLDCO": "NEWCO", "599999": "BSENEW"}


def test_a_watchlist_keeps_its_order_and_gets_no_doubles():
    wl = {"lists": [{"id": "a", "symbols": ["TCS", "OLDCO", "599999"]}, {"id": "b", "symbols": ["OLDCO", "TCS", "NEWCO"]}, {"id": "c", "symbols": ["TCS"]}],
          "meta": {"OLDCO": {"note": "mine", "target": 5.0, "added": 1}, "TCS": {"added": 2}}, "funds": [1]}
    kept = json.dumps(wl)
    out, n = sv.watchlist(wl, MOVES)
    assert [x["symbols"] for x in out["lists"]] == [["TCS", "NEWCO", "BSENEW"], ["TCS", "NEWCO"], ["TCS"]]
    assert out["meta"] == {"NEWCO": {"note": "mine", "target": 5.0, "added": 1}, "TCS": {"added": 2}} and out["funds"] == [1] and n == 4
    assert json.dumps(wl) == kept and sv.watchlist(out, MOVES) == (out, 0)                         # the input is not touched; a second run finds nothing


def test_what_a_member_wrote_on_both_symbols_is_never_chosen_between():
    both = lambda a, b: {"lists": [{"symbols": ["OLDCO", "NEWCO"]}], "meta": {"OLDCO": a, "NEWCO": b}}   # noqa: E731
    out, _ = sv.watchlist(both({"note": "mine", "added": 1}, {"target": 9.0, "added": 1}), MOVES)
    assert out["meta"] == {"NEWCO": {"note": "mine", "target": 9.0, "added": 1}}
    for a, b in (({"note": "one"}, {"note": "two"}), ({"added": 1}, {"added": 2})):
        with pytest.raises(sv.Conflict):
            sv.watchlist(both(a, b), MOVES)


def test_portfolio_rows_stay_separate_lots():
    rows = [{"id": "1", "symbol": "OLDCO", "qty": 10, "price": 100.5, "date": "2025-01-02", "isin": "INE111A01011"}, {"id": "2", "symbol": "NEWCO", "qty": 5, "price": 120.0},
            {"id": "3", "symbol": "OLDCO", "qty": 3, "price": 130.0, "side": "sell"}]
    out, n = sv.portfolio({"holdings": rows, "portfolios": [{"id": "p", "name": "Mine"}]}, MOVES)
    assert out["holdings"] == [{**r, "symbol": "NEWCO"} for r in rows] and out["portfolios"] == [{"id": "p", "name": "Mine"}] and n == 2
    assert sv.portfolio(None, MOVES) == ({}, 0)


def test_nothing_in_the_product_calls_it():
    root = pathlib.Path(sv.__file__).parents[2]
    here = [p for ext in ("*.py", "*.sh", "*.yml", "*.yaml") for p in root.rglob(ext) if "saved_symbols" in p.read_text(errors="ignore") and "node_modules" not in p.parts]
    assert {p.name for p in here} <= {"saved_symbols.py", "test_saved_symbols_934.py"}


async def _seed(conn):
    await conn.executemany("INSERT INTO companies (symbol, name, bse_code) VALUES ($1, 'Made Up Ltd', $2)", [("OLDCO", "500001"), ("NEWCO", "500001"), ("OTHER", None)])
    await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ('NSE', $1, $2, $3, 'EQ')",
                           [("1", "NEWCO", "INE111A01011"), ("2", "OTHER", "INE222B01022")])
    await conn.execute("INSERT INTO scores (symbol, statement, model, price) VALUES ('NEWCO', 'standalone', 'v1', 120), ('OLDCO', 'standalone', 'v1', 90)")
    await conn.execute("INSERT INTO world_meta (key, value) VALUES ('nse_symbol_changes', $1) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                       json.dumps([{"old": "OLDCO", "new": "NEWCO", "date": "2026-11-02"}]))
    a, b, c = [await conn.fetchval("INSERT INTO users (email, password_hash) VALUES ($1, 'x') RETURNING id", f"m{i}@example.com") for i in range(3)]
    st = [(a, {"lists": [{"id": "w", "name": "W", "symbols": ["OLDCO", "OTHER"]}]}, {"holdings": [{"id": "1", "symbol": "OLDCO", "qty": 10, "price": 100.0}, {"id": "2", "symbol": "NEWCO", "qty": 5, "price": 110.0}]}),
          (b, {"lists": [{"id": "w", "name": "W", "symbols": ["OLDCO", "NEWCO"]}], "meta": {"OLDCO": {"note": "one"}, "NEWCO": {"note": "two"}}}, {}),
          (c, {"lists": [{"id": "w", "name": "W", "symbols": ["OTHER"]}]}, {"holdings": [{"id": "1", "symbol": "OTHER", "qty": 1, "price": 1.0}]})]
    for u, w, p in st:
        await conn.execute("INSERT INTO user_state (user_id, watchlist, portfolio) VALUES ($1, $2::jsonb, $3::jsonb)", u, json.dumps(w), json.dumps(p))
    await conn.execute("INSERT INTO feed_items (kind, title, symbol, item_date) VALUES ('document', 'A filing', 'NEWCO', current_date)")
    for u, sym, metric, op, value in ((a, "OLDCO", "price", "above", 100), (a, "OLDCO", "price", "below", 50), (a, "OLDCO", "new_filing", "event", None), (b, "OLDCO", "price", "above", 200),
                                      (b, "NEWCO", "price", "above", 200), (c, "OTHER", "price", "above", 5)):
        await conn.execute("INSERT INTO alerts (user_id, symbol, metric, op, value, met, last_value) VALUES ($1, $2, $3, $4, $5, false, 1)", u, sym, metric, op, value)
    await conn.execute("INSERT INTO deal_follows (user_id, what, key) VALUES ($1, 'symbol', 'OLDCO'), ($2, 'symbol', 'OLDCO'), ($2, 'symbol', 'NEWCO'), ($1, 'client', 'OLDCO')", a, b)
    await conn.execute("INSERT INTO learn_watch (member_id, kind, value, label) VALUES ($1, 'company', 'OLDCO', 'Made Up'), ($1, 'topic', 'OLDCO', 'x')", a)
    await conn.execute("INSERT INTO dcf_scenarios (user_id, name, symbol, inputs) VALUES ($1, 'Base', 'OLDCO', '{}')", a)
    return a, b, c


TABLES = ("SELECT user_id, watchlist, portfolio FROM user_state ORDER BY 1", "SELECT id, user_id, symbol, metric, op, value, met, last_value, status, paused_reason FROM alerts ORDER BY 1",
          "SELECT * FROM deal_follows ORDER BY 1, 2, 3", "SELECT * FROM learn_watch ORDER BY id", "SELECT id, user_id, name, symbol, inputs FROM dcf_scenarios ORDER BY 1")


async def _all(conn):
    return [[dict(r) for r in await conn.fetch(q)] for q in TABLES]


@pytest.mark.integration
async def test_the_dry_run_changes_nothing_and_names_no_member(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        users = await _seed(conn)
        before = await _all(conn)
        out = await sv.dry_run(conn)
        assert await _all(conn) == before and await conn.fetchval("SELECT to_regclass('saved_symbol_copies')") is None
    assert out["moves"] == {"OLDCO": "NEWCO"} and out["members"] == 2 and out["watchlistsLeftForALook"] == 1
    assert out["parts"] == {"alerts": {"places": 4, "members": 2}, "dcf_scenarios": {"places": 1, "members": 1}, "deal_follows": {"places": 2, "members": 2},
                            "learn_watch": {"places": 1, "members": 1}, "portfolio": {"places": 1, "members": 1}, "watchlist": {"places": 1, "members": 1}}
    text = json.dumps(out)
    assert "@" not in text and not any(str(u) in text for u in users)


@pytest.mark.integration
async def test_the_move_and_the_way_back(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        a, b, c = await _seed(conn)
        before = await _all(conn)
        with pytest.raises(SystemExit):
            await sv.apply(conn, "another plan")
        assert await _all(conn) == before
        code = (await sv.dry_run(conn))["plan"]
        out = await sv.apply(conn, code)
        assert out["done"] == {"watchlist": 1, "portfolio": 1, "watchlistsLeftForALook": 1, "alerts": 3, "alertsPaused": 1, "deal_follows": 1, "deal_followsAlreadyThere": 1,
                               "learn_watch": 1, "dcf_scenarios": 1} and out["portfolios"] == [a]
        st = {r["user_id"]: (json.loads(r["watchlist"]), json.loads(r["portfolio"])) for r in await conn.fetch(TABLES[0])}
        assert st[a][0]["lists"][0]["symbols"] == ["NEWCO", "OTHER"] and [(h["symbol"], h["qty"], h["price"]) for h in st[a][1]["holdings"]] == [("NEWCO", 10, 100.0), ("NEWCO", 5, 110.0)]
        assert st[b][0]["lists"][0]["symbols"] == ["OLDCO", "NEWCO"]                               # its two notes differ: left as it is
        al = [dict(r) for r in await conn.fetch("SELECT * FROM alerts WHERE user_id = $1 ORDER BY op, value", a)]
        assert [(x["symbol"], x["op"], x["met"]) for x in al] == [("NEWCO", "above", True), ("NEWCO", "below", False), ("NEWCO", "event", False)]    # 120 is above 100 already: no alert at once
        assert al[2]["last_value"] == await conn.fetchval("SELECT max(id) FROM feed_items WHERE symbol = 'NEWCO'")
        two = [(r["symbol"], r["status"]) for r in await conn.fetch("SELECT symbol, status FROM alerts WHERE user_id = $1 ORDER BY symbol", b)]
        assert two == [("NEWCO", "active"), ("OLDCO", "paused")]
        assert [r["key"] for r in await conn.fetch("SELECT key FROM deal_follows WHERE user_id = $1 AND what = 'symbol'", b)] == ["NEWCO"]
        assert await conn.fetchval("SELECT count(*) FROM deal_follows WHERE what = 'client' AND key = 'OLDCO'") == 1      # an investor's name is no symbol
        again = await sv.apply(conn, code)
        assert set(again["done"]) <= {"watchlistsLeftForALook"} and not again["portfolios"]
        back = await sv.undo(conn, out["run"])
        assert back["changedSince"] == 0 and back["back"] == 10 and back["portfolios"] == [a]
        assert await _all(conn) == before                                                           # every row as it was
        assert (await sv.undo(conn, out["run"]))["back"] == 0


@pytest.mark.integration
async def test_undo_leaves_what_the_member_changed_afterwards_and_the_copies_go_with_the_account(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        a, b, c = await _seed(conn)
        out = await sv.apply(conn, (await sv.dry_run(conn))["plan"])
        mine = json.dumps({"holdings": [{"id": "9", "symbol": "NEWCO", "qty": 1, "price": 2.0}]})
        await conn.execute("UPDATE user_state SET portfolio = $2::jsonb WHERE user_id = $1", a, mine)
        assert (await sv.undo(conn, out["run"]))["changedSince"] == 1
        assert json.loads(await conn.fetchval("SELECT portfolio FROM user_state WHERE user_id = $1", a)) == json.loads(mine)
        assert await conn.fetchval("SELECT count(*) FROM saved_symbol_copies WHERE user_id = $1", a) > 0
        await conn.execute("DELETE FROM users WHERE id = $1", a)
        assert await conn.fetchval("SELECT count(*) FROM saved_symbol_copies WHERE user_id = $1", a) == 0
