"""Task #954 (prepared, writes only after the owner's yes): GATECH's candles that are GATECHDVR's (finlit/share_rows.py). The rows are NSE's own."""
from datetime import date

import pytest

from finlit import candles, share_rows as sr
from test_integration import store  # noqa: F401

F = sr._file("gatech_nse_2023_24.json")
OWN, DVR = F["days"]["GATECH"], F["days"]["GATECHDVR"]
K = 0.9725


def _row(day, r, k=K):
    return {"day": date.fromisoformat(day), **{p: round(r[i] * k + 1e-9, 2) for i, p in enumerate(sr.PRICES)}, "volume": r[4]}


def as_served(k=K):
    """GATECH as the source serves it: its own rows, and GATECHDVR's from 29 Dec 2023 to 12 Feb 2024."""
    return [_row(d, DVR[d] if "2023-12-29" <= d <= "2024-02-12" else OWN[d], k) for d in sorted(DVR) if d in OWN or "2023-12-29" <= d <= "2024-02-12"]


def test_nse_s_file_is_whole():
    assert len(OWN) == 66 and len(DVR) == 104 and set(OWN) <= set(DVR)
    for rows in (OWN, DVR):
        assert all(0 < r[2] <= min(r[0], r[3]) and max(r[0], r[3]) <= r[1] and isinstance(r[4], int) and F["from"] <= d <= F["to"] for d, r in rows.items())
    assert not [d for d in OWN if OWN[d][4] == DVR[d][4]]                  # the volume tells the two apart on every day


def test_only_the_other_share_s_rows_change_and_the_jump_is_gone():
    p = sr.plan("GATECH", as_served())
    assert (len(p["rows"]), sum(r["now"] is None for r in p["rows"]), p["k"], p["unknown"], p["why"]) == (31, 1, K, [], None)
    first = p["rows"][0]                                                      # what the live chart showed on 28 Dec 2026, and NSE's 1.70 on today's shares
    assert first == {"day": "2023-12-29", "was": {"open": 8.9, "high": 9.09, "low": 8.41, "close": 8.56, "volume": 139204},
                     "now": {"open": 1.65, "high": 1.65, "low": 1.65, "close": 1.65, "volume": 109282}}
    assert [r["day"] for r in p["rows"] if r["now"] is None] == ["2024-01-15"] and "2024-01-15" not in OWN
    fixed = sr.right("GATECH", as_served())
    c = [r["close"] for r in fixed]
    assert all(0.85 < b / a < 1.17 for a, b in zip(c, c[1:])) and sr.plan("GATECH", fixed)["rows"] == [] and sr.right("GATECH", fixed) == fixed
    assert {r["day"].isoformat(): r["volume"] for r in fixed} == {d: r[4] for d, r in OWN.items()}


def test_the_factor_follows_the_source_after_a_later_split():
    fixed = {r["day"].isoformat(): r for r in sr.right("GATECH", as_served(9.725))}
    assert fixed["2023-12-29"]["close"] == 16.53 and fixed["2024-02-13"]["close"] == 19.94


def test_any_doubt_changes_nothing(caplog):
    odd = as_served()
    odd[30] = {**odd[30], "high": odd[30]["high"] + 0.05}                     # one row does not fit the factor
    assert sr.plan("GATECH", odd)["rows"] == [] and "do not fit" in sr.plan("GATECH", odd)["why"] and sr.right("GATECH", odd) == odd
    few = [r for r in as_served() if "2023-12-27" <= r["day"].isoformat() <= "2024-01-04"]
    assert "to work the factor out" in sr.plan("GATECH", few)["why"] and sr.right("GATECH", few) == few
    new = [{**r, "volume": 7} for r in as_served()]                           # neither share's volume: named, never changed
    assert sr.plan("GATECH", new)["rows"] == [] and len(sr.plan("GATECH", new)["unknown"]) == len(new)
    caplog.clear()
    assert sr.right("GATECH", new) == new and "match neither share" in caplog.text and len(caplog.records) == 1
    assert sr.right("GATECH", [{"day": date(2024, 1, 2)}]) == [{"day": date(2024, 1, 2)}] and sr.right("GATECH", []) == []


def test_every_other_company_comes_back_as_it_is():
    rows = [_row(d, r) for d, r in DVR.items()]
    assert sr.right("GATECHDVR", rows) is rows and sr.right("TCS", rows) is rows


PUT = "INSERT INTO daily_candles (symbol, day, open, high, low, close, volume, exch, loaded_at) VALUES ($1, $2, $3, $4, $5, $6, $7, 'NSE', '2026-12-28T12:00:00Z')"


async def _seed(conn):
    for sym, rows in (("GATECH", as_served()), ("GATECHDVR", [_row(d, r, 0.689) for d, r in DVR.items()]), ("TCS", [_row("2024-01-02", [1, 1, 1, 1, 704066])])):
        await conn.executemany(PUT, [(sym, r["day"], *(r[p] for p in sr.PRICES), r["volume"]) for r in rows])


async def _all(conn):
    return [tuple(r) for r in await conn.fetch("SELECT * FROM daily_candles ORDER BY symbol, day")]


@pytest.mark.integration
async def test_dry_run_repair_and_the_way_back(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn)
        before = await _all(conn)
        seen = await sr.dry_run(conn)
        assert (seen["changes"], seen["removed"]) == (31, 1) and await _all(conn) == before
        assert await conn.fetchval("SELECT to_regclass('share_row_copies')") is None                       # looking makes nothing
        with pytest.raises(SystemExit):
            await sr.apply(conn, "somethingelse")
        assert await _all(conn) == before
        done = await sr.apply(conn, seen["plan"])
        assert [(s["symbol"], s["copied"], s["changed"], s["removed"]) for s in done["shares"]] == [("GATECH", 31, 30, 1)]
        after = await _all(conn)
        assert [r for r in after if r[0] != "GATECH"] == [r for r in before if r[0] != "GATECH"] and len(after) == len(before) - 1
        assert {r[1].isoformat(): r[6] for r in after if r[0] == "GATECH"} == {d: r[4] for d, r in OWN.items()}
        assert (await sr.dry_run(conn))["changes"] == 0
        with pytest.raises(SystemExit):                                                                          # a second run finds nothing to do
            await sr.apply(conn, seen["plan"])
        assert await sr.undo(conn, done["run"]) == {"back": 31, "changedSince": 0} and await _all(conn) == before    # to the last field, loaded_at too
        assert await sr.undo(conn, done["run"]) == {"back": 0, "changedSince": 0}
        again = await sr.apply(conn, (await sr.dry_run(conn))["plan"])                                          # and it can be done again
        await conn.execute("UPDATE daily_candles SET close = 1.66 WHERE symbol = 'GATECH' AND day = '2023-12-29'")
        assert await sr.undo(conn, again["run"]) == {"back": 30, "changedSince": 1}                              # a row changed since is left as it is
        assert await conn.fetchval("SELECT close FROM daily_candles WHERE symbol = 'GATECH' AND day = '2023-12-29'") == 1.66
        await conn.execute("DROP TABLE share_row_copies")


@pytest.mark.integration
async def test_a_failed_proof_keeps_nothing(store, monkeypatch):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn)
        before, code = await _all(conn), (await sr.dry_run(conn))["plan"]
        real, calls = sr._plans, []

        async def then_wrong(c, lock=False):
            calls.append(lock)
            out = await real(c, lock)
            return out if lock else [{**p, "own": p["own"] - 1} for p in out]
        monkeypatch.setattr(sr, "_plans", then_wrong)
        with pytest.raises(RuntimeError):
            await sr.apply(conn, code)
        assert calls == [True, False] and await _all(conn) == before and await conn.fetchval("SELECT to_regclass('share_row_copies')") is None


@pytest.mark.integration
async def test_the_nightly_loader_never_brings_them_back_once_repaired(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(candles, "CALL_GAP", 0)

    async def ids(_store, syms):
        return {s: ("NSE_EQ", s) for s in syms}
    monkeypatch.setattr("finlit.dhan.security_map", ids)

    class Source:
        async def daily(self, sid, seg, start, end):
            return as_served() if sid == "GATECH" else [_row(d, r, 0.689) for d, r in DVR.items()]
    await store.upsert_companies([{"symbol": s, "name": "GACM Technologies Ltd", "nse_code": s} for s in ("GATECH", "GATECHDVR")])
    served = {r["day"].isoformat(): r["volume"] for r in as_served()}
    own = {d: r[4] for d, r in OWN.items()}

    async def held():
        await candles.refresh(store, Source(), symbols=["GATECH", "GATECHDVR"])
        async with store.pool.acquire() as conn:
            got = {s: {r["day"].isoformat(): r["volume"] for r in await conn.fetch("SELECT day, volume FROM daily_candles WHERE symbol = $1", s)} for s in ("GATECH", "GATECHDVR")}
        assert got["GATECHDVR"] == {d: r[4] for d, r in DVR.items()}
        return got["GATECH"]
    assert await held() == served                                       # before the repair: as the source sends them, so no wrong row goes without a copy
    async with store.pool.acquire() as conn:
        done = await sr.apply(conn, (await sr.dry_run(conn))["plan"])
        assert await held() == own                                      # after it: a full reload brings none back
        await sr.undo(conn, done["run"])
        assert await held() == served                                   # undone: quiet again
        await conn.execute("DROP TABLE share_row_copies")


@pytest.mark.integration
async def test_the_scan_names_pairs_that_come_back_and_not_a_chance_day(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn)
        before = await _all(conn)
        days = (date.today() - date(2023, 10, 1)).days
        assert await sr.scan(conn, days=days, pause=0) == [{"symbols": ["GATECH", "GATECHDVR"], "days": 30, "first": "2023-12-29", "last": "2024-02-12"}]
        assert await _all(conn) == before


def test_nothing_in_the_product_runs_the_repair():
    import pathlib
    root = pathlib.Path(sr.__file__).parents[2]
    here = {p.name for ext in ("*.py", "*.sh", "*.yml", "*.yaml") for p in root.rglob(ext) if "node_modules" not in p.parts and "share_rows" in p.read_text(errors="ignore")}
    assert here == {"share_rows.py", "candles.py", "test_share_rows_954.py"}
