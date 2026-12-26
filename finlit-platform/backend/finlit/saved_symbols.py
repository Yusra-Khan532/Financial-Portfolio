"""Task #934: move members' saved OLD symbols to the company's current one. PREPARED ONLY: nothing calls this module; it waits for the owner's yes.

    python -m finlit.saved_symbols dry-run              counts only, in a read-only transaction; prints the plan's code
    python -m finlit.saved_symbols apply --plan CODE    the move, only while the plan is still the one the dry run printed
    python -m finlit.saved_symbols undo --run RUN       the way back

Which symbols: only finlit/renames.py's moves (task #932), so a symbol with any doubt is not touched.

What moves: watchlists (with their notes, targets and "since added"), portfolio rows, alerts, deal follows, Learn's "tell me" companies and saved DCF
valuations. What stays: records of what happened (notifications, the trading journal, what was opened, discussions, logs), and saved charts and
comparisons (counted in the dry run; they open the current company through the API). `invest_list` is worked out anew from the portfolio.

The rules:
  * Before a row changes, the row as it was goes to `saved_symbol_copies` in the same transaction: both happen or neither.
  * No doubles: a list that already has the current symbol only loses the old one; an alert, follow or watch that already exists for the current symbol
    is kept as it is (the old alert is paused with the reason, the old follow or watch goes, with its copy kept).
  * Portfolio rows are lots. Only their symbol changes; quantities, prices, dates and ISINs are never added together or touched.
  * Both symbols carry a note, target or added date of their own and they differ: that member's watchlist is left as it is and counted.
  * An alert starts afresh on the current symbol, as a new one does: it fires on what happens from now on, not at once.
  * Undo puts back only what is still as the move left it; a row the member changed afterwards is left and counted.
A browser with an old copy open can save the old symbol again; a second run then moves it."""
from __future__ import annotations

import argparse
import asyncio
import copy
import hashlib
import json
import logging
import re
import uuid
from typing import Any, Dict, List, Mapping, Optional, Tuple

log = logging.getLogger("finlit.saved_symbols")

# The copies hold what members saved, so they go with the member's account. Made by the first `apply`, not by a migration: until then nothing exists.
COPIES = """CREATE TABLE IF NOT EXISTS saved_symbol_copies (
    id bigserial PRIMARY KEY, run uuid NOT NULL, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tbl text NOT NULL, row_id text NOT NULL, before jsonb NOT NULL, after jsonb, made_at timestamptz NOT NULL DEFAULT now(), undone_at timestamptz)"""
SAME = "You already have this alert on {now}, the company's current symbol, so this one is paused. You can delete it."
ALERT_COLS = ("symbol", "met", "last_value", "status", "paused_reason")      # all that the move may change of an alert


class Conflict(Exception):
    """Both symbols carry something the member wrote, and it differs."""


def _json(v: Any, empty: Any) -> Any:
    return (json.loads(v) if isinstance(v, str) else copy.deepcopy(v)) if v else empty


def watchlist(wl: Any, moves: Mapping[str, str]) -> Tuple[Any, int]:
    """(the watchlist with current symbols, how many saved places changed). Raises Conflict. Pure."""
    wl, n = _json(wl, {}), 0
    if not isinstance(wl, dict):
        return wl, 0
    for lst in wl.get("lists") or []:
        if isinstance(lst, dict) and isinstance(lst.get("symbols"), list):
            had = lst["symbols"]
            hit = sum(1 for s in had if s in moves)
            if hit:
                present = {s for s in had if s not in moves}
                out: List[Any] = []
                for s in had:
                    to = moves.get(s, s)
                    if to not in out and not (s in moves and to in present):      # the entry already there keeps its place
                        out.append(to)
                lst["symbols"], n = out, n + hit
    meta = wl.get("meta")
    if isinstance(meta, dict):
        for old in [s for s in meta if s in moves]:
            mine, theirs = meta[old], meta.get(moves[old])
            if theirs is not None and mine != theirs:
                if not isinstance(mine, dict) or not isinstance(theirs, dict) or any(k in theirs and theirs[k] != v for k, v in mine.items()):
                    raise Conflict(old)
                mine = {**mine, **theirs}
            del meta[old]
            meta[moves[old]] = mine
            n += 1
    return wl, n


def portfolio(pf: Any, moves: Mapping[str, str]) -> Tuple[Any, int]:
    """(the portfolio with current symbols, how many rows changed): the symbol of a row, and nothing else of it. Pure."""
    pf, n = _json(pf, {}), 0
    for h in (pf.get("holdings") or []) if isinstance(pf, dict) else []:
        if isinstance(h, dict) and h.get("symbol") in moves:
            h["symbol"], n = moves[h["symbol"]], n + 1
    return pf, n


def quoted(olds: List[str]) -> str:
    """A pattern for a JSON text that names one of the old symbols, so only those members' rows are read and locked."""
    return '"(' + "|".join(map(re.escape, olds)) + ')"' if olds else "(?!)"


def plan_code(moves: Mapping[str, str]) -> str:
    """The code of a set of moves: what was approved is what runs."""
    return hashlib.sha256(json.dumps(sorted(moves.items())).encode()).hexdigest()[:12]


async def sure_moves(conn: Any) -> Dict[str, str]:
    from . import renames
    return {old: m.now for old, m in (await renames.read(conn))[0].items()}


SAME_ALERT = ("SELECT 1 FROM alerts b WHERE b.user_id = $1 AND b.symbol = $2 AND b.status = 'active' AND b.metric = $3 AND b.op = $4 "
              "AND b.value IS NOT DISTINCT FROM $5 AND b.keyword IS NOT DISTINCT FROM $6 AND b.list_ref IS NOT DISTINCT FROM $7 "
              "AND b.kinds IS NOT DISTINCT FROM $8 AND b.digest = $9")


async def dry_run(conn: Any) -> Dict[str, Any]:
    """Counts only, no member and no value: how many places and members each part has, and per old symbol how many places."""
    async with conn.transaction(readonly=True):
        await conn.execute("SET LOCAL statement_timeout = '30s'")
        moves = await sure_moves(conn)
        olds, parts, members, per = list(moves), {}, set(), {o: 0 for o in moves}

        def count(name: str, who: Any, sym: Optional[str], n: int = 1) -> None:
            p = parts.setdefault(name, [0, set()])
            p[0] += n
            p[1].add(who)
            members.add(who)
            if sym:
                per[sym] += n
        left = 0
        for r in await conn.fetch("SELECT user_id, watchlist, portfolio FROM user_state WHERE watchlist::text ~ $1 OR portfolio::text ~ $1", quoted(olds)):
            try:
                _, n = watchlist(r["watchlist"], moves)
                if n:
                    count("watchlist", r["user_id"], None, n)
                    wl = _json(r["watchlist"], {})
                    for lst in wl.get("lists") or []:
                        for s in set(lst.get("symbols") or []) & set(moves):
                            per[s] += 1
            except Conflict:
                left += 1
            for h in (_json(r["portfolio"], {}).get("holdings") or []):
                if h.get("symbol") in moves:
                    count("portfolio", r["user_id"], h["symbol"])
        for name, sql in (("alerts", "SELECT user_id, symbol AS s FROM alerts WHERE symbol = ANY($1::text[]) AND status <> 'done'"),
                          ("dcf_scenarios", "SELECT user_id, symbol AS s FROM dcf_scenarios WHERE symbol = ANY($1::text[])"),
                          ("deal_follows", "SELECT user_id, key AS s FROM deal_follows WHERE what = 'symbol' AND key = ANY($1::text[])"),
                          ("learn_watch", "SELECT member_id AS user_id, value AS s FROM learn_watch WHERE kind = 'company' AND value = ANY($1::text[])")):
            for r in await conn.fetch(sql, olds):
                count(name, r["user_id"], r["s"])
        stay = {name: await conn.fetchval(f"SELECT count(*) FROM {name} WHERE {col}::text ~ $1", quoted(olds))   # nosec B608 - fixed names
                for name, col in (("graph_views", "config"), ("compare_sets", "sets"))}
    return {"plan": plan_code(moves), "moves": moves, "members": len(members), "parts": {k: {"places": v[0], "members": len(v[1])} for k, v in sorted(parts.items())},
            "perSymbol": per, "watchlistsLeftForALook": left, "notMoved": stay}


async def _copy(conn: Any, run: uuid.UUID, user: Any, tbl: str, row_id: str, before: Any, after: Any) -> None:
    await conn.execute("INSERT INTO saved_symbol_copies (run, user_id, tbl, row_id, before, after) VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb)",
                       run, user, tbl, row_id, json.dumps(before, default=str), None if after is None else json.dumps(after, default=str))


async def _state(conn: Any, run: uuid.UUID, moves: Mapping[str, str], done: Dict[str, int]) -> List[Any]:
    touched = []
    for r in await conn.fetch("SELECT user_id, watchlist, portfolio FROM user_state WHERE watchlist::text ~ $1 OR portfolio::text ~ $1 ORDER BY user_id FOR UPDATE",
                              quoted(list(moves))):
        for col, fn in (("watchlist", watchlist), ("portfolio", portfolio)):
            before = _json(r[col], {})
            try:
                after, n = fn(r[col], moves)
            except Conflict:
                done["watchlistsLeftForALook"] = done.get("watchlistsLeftForALook", 0) + 1
                continue
            if n:
                await _copy(conn, run, r["user_id"], f"user_state.{col}", str(r["user_id"]), before, after)
                await conn.execute(f"UPDATE user_state SET {col} = $2::jsonb, updated_at = now() WHERE user_id = $1", r["user_id"], json.dumps(after))   # nosec B608 - fixed names
                done[col] = done.get(col, 0) + n
                if col == "portfolio":
                    touched.append(r["user_id"])
    return touched


async def _alerts(conn: Any, run: uuid.UUID, moves: Mapping[str, str], done: Dict[str, int]) -> None:
    from . import alertengine as eng
    for a in await conn.fetch("SELECT * FROM alerts WHERE symbol = ANY($1::text[]) AND status <> 'done' ORDER BY id FOR UPDATE", list(moves)):
        now = moves[a["symbol"]]
        before = {k: a[k] for k in ALERT_COLS}
        after = dict(before)
        if await conn.fetchval(SAME_ALERT, a["user_id"], now, a["metric"], a["op"], a["value"], a["keyword"], a["list_ref"], a["kinds"], a["digest"]):
            if a["status"] == "paused":
                continue                                              # it does nothing already, and the current one stands
            after.update(status="paused", paused_reason=SAME.format(now=now))
            part = "alertsPaused"
        else:
            part = "alerts"
            after["symbol"] = now
            if a["op"] != "event":                                    # as for a new alert (alertapi.py): today's side is recorded, a later crossing fires
                v = await eng.current_value(conn, now, a["metric"])
                after.update(last_value=v, met=False if v is None or a["value"] is None else v >= float(a["value"]) if a["op"] == "above" else v <= float(a["value"]))
            elif a["metric"] in ("news_keyword", "new_filing"):       # only what is published from now on; results due soon still count
                after["last_value"] = await eng.newest_feed_id(conn, now)
        got = await conn.fetchrow("UPDATE alerts SET symbol = $2, met = $3, last_value = $4, status = $5, paused_reason = $6 WHERE id = $1 "
                                  "RETURNING symbol, met, last_value, status, paused_reason", a["id"], *(after[k] for k in ALERT_COLS))
        await _copy(conn, run, a["user_id"], "alerts", str(a["id"]), before, dict(got))
        done[part] = done.get(part, 0) + 1


async def _keyed(conn: Any, run: uuid.UUID, moves: Mapping[str, str], done: Dict[str, int]) -> None:
    """Deal follows and Learn watches: one per member and company, so an old one beside a current one goes (its copy stays)."""
    for tbl, who, kind, col in (("deal_follows", "user_id", "what = 'symbol'", "key"), ("learn_watch", "member_id", "kind = 'company'", "value")):
        for r in await conn.fetch(f"SELECT * FROM {tbl} WHERE {kind} AND {col} = ANY($1::text[]) FOR UPDATE", list(moves)):   # nosec B608 - fixed names
            now, before = moves[r[col]], dict(r)
            if await conn.fetchval(f"SELECT 1 FROM {tbl} WHERE {who} = $1 AND {kind} AND {col} = $2", r[who], now):   # nosec B608
                await conn.execute(f"DELETE FROM {tbl} WHERE {who} = $1 AND {kind} AND {col} = $2", r[who], r[col])   # nosec B608
                await _copy(conn, run, r[who], tbl, r[col], before, None)
                done[tbl + "AlreadyThere"] = done.get(tbl + "AlreadyThere", 0) + 1
            else:
                await conn.execute(f"UPDATE {tbl} SET {col} = $3 WHERE {who} = $1 AND {kind} AND {col} = $2", r[who], r[col], now)   # nosec B608
                await _copy(conn, run, r[who], tbl, r[col], before, {**before, col: now})
                done[tbl] = done.get(tbl, 0) + 1


async def apply(conn: Any, code: str) -> Dict[str, Any]:
    """The whole move in one transaction, with a copy of every row first. Refuses when the moves are no longer the ones the dry run showed."""
    run, done = uuid.uuid4(), {}  # type: uuid.UUID, Dict[str, int]
    async with conn.transaction():
        await conn.execute("SET LOCAL lock_timeout = '5s'")
        await conn.execute("SET LOCAL statement_timeout = '60s'")
        moves = await sure_moves(conn)
        if not moves or plan_code(moves) != code:
            raise SystemExit("The moves are not the ones that were approved. Nothing was changed; run dry-run again.")
        await conn.execute(COPIES)
        touched = await _state(conn, run, moves, done)
        await _alerts(conn, run, moves, done)
        await _keyed(conn, run, moves, done)
        for r in await conn.fetch("SELECT id, user_id, symbol FROM dcf_scenarios WHERE symbol = ANY($1::text[]) FOR UPDATE", list(moves)):
            await conn.execute("UPDATE dcf_scenarios SET symbol = $2 WHERE id = $1", r["id"], moves[r["symbol"]])
            await _copy(conn, run, r["user_id"], "dcf_scenarios", str(r["id"]), {"symbol": r["symbol"]}, {"symbol": moves[r["symbol"]]})
            done["dcf_scenarios"] = done.get("dcf_scenarios", 0) + 1
    return {"run": str(run), "done": done, "portfolios": touched}


async def undo(conn: Any, run: str) -> Dict[str, Any]:
    """Every row of a run back to its copy, where it is still as the move left it. In one transaction; safe to run again."""
    back, changed, touched = 0, 0, []
    async with conn.transaction():
        for c in await conn.fetch("SELECT * FROM saved_symbol_copies WHERE run = $1 AND undone_at IS NULL ORDER BY id DESC FOR UPDATE", uuid.UUID(run)):
            tbl, before, after = c["tbl"], _json(c["before"], {}), _json(c["after"], None)
            if tbl.startswith("user_state."):
                col = {"user_state.watchlist": "watchlist", "user_state.portfolio": "portfolio"}[tbl]
                ok = await conn.fetchval(f"UPDATE user_state SET {col} = $2::jsonb, updated_at = now() WHERE user_id = $1 AND {col} = $3::jsonb RETURNING 1",   # nosec B608
                                         c["user_id"], json.dumps(before), json.dumps(after))
                if ok and col == "portfolio":
                    touched.append(c["user_id"])
            elif tbl == "alerts":
                ok = await conn.fetchval(
                    "UPDATE alerts SET symbol = $2, met = $3, last_value = $4::numeric, status = $5, paused_reason = $6 WHERE id = $1::uuid AND symbol = $7 AND status = $8 RETURNING 1",
                    c["row_id"], before["symbol"], before["met"], _num(before["last_value"]), before["status"], before["paused_reason"], after["symbol"], after["status"])
            elif tbl == "dcf_scenarios":
                ok = await conn.fetchval("UPDATE dcf_scenarios SET symbol = $2 WHERE id = $1::uuid AND symbol = $3 RETURNING 1", c["row_id"], before["symbol"], after["symbol"])
            else:
                who, kind, col = {"deal_follows": ("user_id", "what = 'symbol'", "key"), "learn_watch": ("member_id", "kind = 'company'", "value")}[tbl]
                if after is None:                                     # the old one had gone beside a current one: it comes back whole
                    ok = await conn.fetchval(f"INSERT INTO {tbl} SELECT * FROM jsonb_populate_record(NULL::{tbl}, $1::jsonb) ON CONFLICT DO NOTHING RETURNING 1",   # nosec B608
                                             json.dumps(before))
                else:
                    ok = await conn.fetchval(f"UPDATE {tbl} SET {col} = $3 WHERE {who} = $1 AND {kind} AND {col} = $2 RETURNING 1", c["user_id"], after[col], before[col])   # nosec B608
            if ok:
                back += 1
                await conn.execute("UPDATE saved_symbol_copies SET undone_at = now() WHERE id = $1", c["id"])
            else:
                changed += 1
    return {"back": back, "changedSince": changed, "portfolios": touched}


def _num(v: Any) -> Any:
    from decimal import Decimal
    return None if v is None else Decimal(str(v))


async def main(argv: Optional[List[str]] = None) -> None:
    p = argparse.ArgumentParser(description="Members' saved old symbols (task #934). Waits for the owner's yes.")
    sub = p.add_subparsers(dest="do", required=True)
    sub.add_parser("dry-run")
    sub.add_parser("apply").add_argument("--plan", required=True)
    sub.add_parser("undo").add_argument("--run", required=True)
    a = p.parse_args(argv)
    from .config import Settings
    from .portfolio_page import member_cache
    from .store import Store
    store = await Store.connect(Settings())
    try:
        async with store.pool.acquire() as conn:
            out = await (dry_run(conn) if a.do == "dry-run" else apply(conn, a.plan) if a.do == "apply" else undo(conn, a.run))
        touched = out.pop("portfolios", [])
        for user in touched:                                          # the answers kept for the old holdings are not read any more
            await member_cache.holdings_changed(store.redis, str(user))
        print(json.dumps(out, indent=1, sort_keys=True))
    finally:
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
