"""Task #932: which symbol is a company's current one, when it is stored under an old one too.

Company rows are kept by symbol. When NSE changes a company's symbol, or a company listed only on BSE (its row is the BSE code) comes to NSE, the
listing refresh adds a row for the new symbol and the old row stays, with its own report, prices and page. On 26 Dec 2026 that was so for 17 companies
(NOVARTIND, now EVONILE; 543931, now VEEFIN). This module says which rows are old and where their company is now. It only reads: no row, report, price or
saved entry is ever changed or removed because of it.

What it goes by, all stored already:
  * NSE's own lists of symbol changes and of name changes (world_meta `nse_symbol_changes` and `nse_name_changes`, every night, world/entities_job.py);
  * the exchanges' instrument lists (dhan_instruments, every night): which symbols trade today, and their ISINs;
  * the company row: its NSE code, BSE code and name; and the ISINs mutual fund files gave for the old symbol (disclosure_isin).

An old symbol leads to a new one only when nothing speaks against it:
  * a symbol that trades on NSE today is never old (GATECHDVR beside GATECH: two shares, two ISINs);
  * an old NSE symbol: NSE's list names the new one AND the two rows are the same company by one more sign (the NSE code, the BSE code, the name,
    the old name in NSE's list of name changes, or the issuer in the ISIN); without NSE's list only the same issuer in the ISIN will do. So a merger into another company is never taken for a rename;
  * a BSE code: BSE gives it the very ISIN that NSE gives one symbol (it goes on trading on BSE: it is the same share), and no other row carries the code;
  * the new symbol trades on NSE and has a report. A chain (A to B to C) ends at the last one.
Two candidates, a circle, a symbol another company took over later, ISINs of two issuers, missing lists: no move, and the reason in the log."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, Iterable, List, Mapping, NamedTuple, Optional, Set, Tuple

log = logging.getLogger("finlit.renames")

FRESH_S = 3600.0          # the lists behind it change once a night
RETRY_S = 300.0           # after a read that failed
WAIT_S = 3.0              # the longest a page waits for the first read; then the old page is served as before
_DROP = re.compile(r"\b(limited|ltd|the|co|company|corporation|corp|inc|pvt|private)\b\.?")


class Move(NamedTuple):
    now: str                      # the current symbol
    how: str                      # "nse" (NSE's list of changes), "isin" (one ISIN on both exchanges, or the same issuer)
    since: Optional[str]          # the day the change took effect, when NSE's list says it


SQL = """
SELECT c.symbol, c.name, c.nse_code, c.bse_code,
       EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') AS reported,
       (SELECT array_agg(DISTINCT n.isin) FROM dhan_instruments n WHERE n.exch = 'NSE' AND n.symbol = c.symbol) AS nse,
       (SELECT array_agg(DISTINCT b.isin) FROM dhan_instruments b WHERE b.exch = 'BSE' AND b.security_id = c.symbol) AS bse,
       (SELECT array_agg(d.isin) FROM disclosure_isin d WHERE d.symbol = c.symbol) AS known
FROM companies c
"""


def _name(s: Optional[str]) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", _DROP.sub(" ", (s or "").lower().replace("&", " and "))).split())


def _isins(v: Any) -> Set[str]:
    return {x for x in (v or ()) if x}


def _issuers(v: Iterable[str]) -> Set[str]:
    return {x[:7] for x in v}         # INE234A01025: the first seven characters are the issuer; a split changes only the rest


def _next(changes: Mapping[str, List[Tuple[str, str]]], taken: Mapping[str, str], old: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """(the symbol NSE's list gives next for `old`, since when, or None and what is unclear)."""
    rows = changes.get(old)
    if not rows:
        return None, None, None
    day = max(d for d, _ in rows)
    news = {n for d, n in rows if d == day}
    if len(news) > 1:
        return None, None, f"NSE's list gives two new symbols on {day}: {', '.join(sorted(news))}"
    if taken.get(old, "") > day:
        return None, None, "another company took this symbol later"
    return news.pop(), day or None, None


def settle(rows: Iterable[Mapping[str, Any]], changes: Iterable[Mapping[str, Any]], names: Iterable[Mapping[str, Any]] = ()) -> Tuple[Dict[str, Move], Dict[str, str]]:
    """({old symbol: Move}, {symbol: why it was left alone although something pointed to a new one}). Pure: `rows` are SQL's, `changes` and
    `names` NSE's two lists."""
    by = {str(r["symbol"]).upper(): r for r in rows}
    if not any(_isins(r["nse"]) for r in by.values()):
        return {}, {"*": "the exchanges' instrument list is empty: nothing can be told"} if by else {}
    trades = {s for s, r in by.items() if _isins(r["nse"])}
    out_of: Dict[str, List[Tuple[str, str]]] = {}
    into: Dict[str, str] = {}
    for c in changes:
        old, new, day = str(c.get("old") or "").upper(), str(c.get("new") or "").upper(), str(c.get("date") or "")
        if old and new and old != new:
            out_of.setdefault(old, []).append((day, new))
            into[new] = max(into.get(new, ""), day)
    was: Dict[str, Set[str]] = {}                       # a symbol's former company names
    for c in names:
        was.setdefault(str(c.get("symbol") or "").upper(), set()).add(_name(c.get("old")))
    moves: Dict[str, Move] = {}
    doubts: Dict[str, str] = {}

    def same(a: Mapping[str, Any], b: Mapping[str, Any], path: Set[str]) -> bool:
        return (str(a["nse_code"] or "").upper() in path or (bool(a["bse_code"]) and a["bse_code"] == b["bse_code"])
                or (bool(_name(a["name"])) and _name(a["name"]) in {_name(b["name"])}.union(*(was.get(x, ()) for x in path)))
                or bool(_issuers(_isins(a["known"])) & _issuers(_isins(b["nse"]))))

    for s, r in by.items():                             # 1. an NSE symbol that no longer trades
        if s.isdigit() or s in trades:
            continue
        at, seen, since, why = s, {s}, None, None
        while True:
            new, day, why = _next(out_of, into, at)
            if why or new is None:
                break
            if new in seen:
                why = f"NSE's list goes round in a circle at {new}"
                break
            at, since = new, day
            seen.add(new)
            if new in trades:
                break
        code = str(r["nse_code"] or "").upper()
        how = "nse"
        if not why and at == s:                         # not in NSE's list: the row's own NSE code points somewhere, and the issuer must agree
            if not code or code == s or code not in by:
                continue
            at, how = code, "isin"
            if not _issuers(_isins(r["known"])) & _issuers(_isins(by[at]["nse"])):
                why = f"its NSE code is {code}, but it is not in NSE's list and no ISIN shows it is the same company"
        end = by.get(at)
        if not why and end is None:                     # an old change of a company FinLit does not hold: nothing to lead to, nothing to say
            continue
        if not why:
            known, theirs = _issuers(_isins(r["known"])), _issuers(_isins(end["nse"]))
            if at not in trades:
                why = f"{at}, its newest symbol, does not trade on NSE"
            elif code and code != s and code in by and code not in seen | {at}:
                why = f"NSE's list says {at}, its NSE code says {code}"
            elif known and theirs and not known & theirs:
                why = f"the ISINs of {s} and {at} belong to two issuers"
            elif not same(r, end, seen - {s}):
                why = f"NSE's list says {at}, but nothing else shows it is the same company"
            elif not end["reported"]:
                why = f"{at} has no report yet"
        if why:
            doubts[s] = why
        else:
            moves[s] = Move(at, how, since if how == "nse" else None)

    by_isin: Dict[str, Set[str]] = {}
    carry: Dict[str, Set[str]] = {}
    for s, r in by.items():
        if not s.isdigit():
            for i in _isins(r["nse"]):
                by_isin.setdefault(i, set()).add(s)
            if r["bse_code"]:
                carry.setdefault(str(r["bse_code"]), set()).add(moves[s].now if s in moves else s)
    for s, r in by.items():                             # 2. a BSE code whose company is on NSE too
        if not s.isdigit():
            continue
        fits = set().union(*(by_isin.get(i, set()) for i in _isins(r["bse"])))
        others = carry.get(s, set()) - fits
        if not fits:
            if others:
                doubts[s] = f"{min(others)} carries this BSE code, but the exchanges do not give one ISIN for both"
        elif len(fits) > 1 or others:
            doubts[s] = f"more than one company could be meant: {', '.join(sorted(fits | others))}"
        elif not by[min(fits)]["reported"]:
            doubts[s] = f"{min(fits)} has no report yet"
        else:
            moves[s] = Move(min(fits), "isin", None)
    return moves, doubts


async def read(conn: Any) -> Tuple[Dict[str, Move], Dict[str, str]]:
    """The moves of this moment, from the stored lists. Raises when they cannot be read."""
    lists = {x["key"]: json.loads(x["value"]) if isinstance(x["value"], (str, bytes)) else x["value"] or []
             for x in await conn.fetch("SELECT key, value FROM world_meta WHERE key IN ('nse_symbol_changes', 'nse_name_changes')")}
    rows = await conn.fetch(SQL, timeout=20)
    return await asyncio.to_thread(settle, rows, lists.get("nse_symbol_changes", []), lists.get("nse_name_changes", []))


def _note(app: Any, moves: Dict[str, Move], doubts: Dict[str, str]) -> None:
    said = (moves, doubts)
    if getattr(app.state, "renames_said", None) != said:              # once per change, not once an hour
        app.state.renames_said = said
        log.info("old symbols: %d lead to the current one: %s", len(moves), ", ".join(f"{o}->{m.now}" for o, m in sorted(moves.items())) or "none")
        for s, why in sorted(doubts.items()):
            log.info("old symbols: %s is left as it is: %s", s, why)


async def _refresh(app: Any) -> Dict[str, Move]:
    lock = getattr(app.state, "renames_lock", None)
    if lock is None:
        lock = app.state.renames_lock = asyncio.Lock()
    async with lock:
        kept = getattr(app.state, "renames", None)
        if kept and time.monotonic() < kept[0]:
            return kept[1]
        try:
            async with app.state.store.pool.acquire() as conn:
                moves, doubts = await read(conn)
            _note(app, moves, doubts)
            wait = FRESH_S
        except Exception:
            log.warning("old symbols could not be read; the older answer stays", exc_info=True)
            moves, wait = (kept[1] if kept else {}), RETRY_S
        app.state.renames = (time.monotonic() + wait, moves)
        return moves


def at_hand(app: Any) -> Dict[str, Move]:
    """The moves this process holds, without waiting; a stale or missing copy is read again behind it."""
    kept = getattr(app.state, "renames", None)
    if (not kept or time.monotonic() >= kept[0]) and getattr(app.state, "store", None) is not None and not getattr(app.state, "renames_task", None):
        task = app.state.renames_task = asyncio.ensure_future(_refresh(app))
        task.add_done_callback(lambda t: setattr(app.state, "renames_task", None))
    return kept[1] if kept else {}


async def held(app: Any) -> Dict[str, Move]:
    """The moves, waiting at most WAIT_S for the very first read. Never raises: with nothing at hand every page is served as before."""
    moves = at_hand(app)
    task = getattr(app.state, "renames_task", None)
    if getattr(app.state, "renames", None) is None and task is not None:
        try:
            moves = await asyncio.wait_for(asyncio.shield(task), WAIT_S)
        except asyncio.TimeoutError:
            return {}
    return moves


def formerly(moves: Mapping[str, Move], symbol: str) -> List[str]:
    """The old symbols of a company, the newest change first; a BSE code is no former symbol (it goes on being the company's code on BSE)."""
    olds = [(m.since or "", o) for o, m in moves.items() if m.now == symbol and not o.isdigit()]
    return [o for _, o in sorted(olds, reverse=True)]


# Every page of one company, by the part of its address before the symbol.
PAGES = ("stocks", "prism", "timeline", "outlook", "research/stress-lab", "premium/report")


def moved_path(moves: Mapping[str, Move], path: str) -> Optional[str]:
    """`path` (no slash at its ends) with the current symbol in it, or None when it is no page of an old symbol. What follows the symbol stays."""
    for head in PAGES:
        if path.startswith(head + "/"):
            sym, slash, rest = path[len(head) + 1:].partition("/")
            m = moves.get(sym.upper())
            return f"{head}/{m.now}{slash}{rest}" if m else None
    return None
