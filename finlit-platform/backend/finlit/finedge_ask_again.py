"""Chosen FinEdge requests asked once more, by the capture job itself (23 Dec 2026, for #899).

  python -m finlit.worker finedge-ask-again <set ...> --dry-run | --apply [--again]

The command never calls FinEdge. It only marks rows of finedge_plan as pending; the capture job (finedge_capture.py) then asks them at its normal pace,
before everything else (REASK_LANE), one queue, no loop of its own. Nothing in finedge_raw is ever changed or removed: a new answer is stored beside
the old one. --dry-run prints counts only and writes nothing.

The sets
  transcripts            investor-call-transcripts, market-wide, the 100 weeks Monday to Sunday that begin 2024-01-01 to 2025-11-24
  corporate-actions      the one corporate-actions request of BSE code 530977, 1990-01-01 to 2027-12-31
  limits                 every request, of any tier, that failed for a limit (HTTP 429, a daily or rate limit, "too many requests", busy)
  price-gaps             daily-quotes and daily-price-ratios: single years FinEdge refused although it holds an EARLIER year of the same company and
                         basis. The other refused years (before the series starts) are never asked again by this.
  symbols                (24 Dec 2026, for #899: JWL and TITAGARH still had no answered shareholding pattern after #2498) the requests of the companies
                         named with --symbols whose endpoint matches --endpoint (a LIKE pattern such as 'shareholdings:%'): the plan's own requests for
                         them (finedge_capture.company_rows), added when the plan never held one, and any held row of theirs that matches. Never part
                         of "all": it needs its choice.
A request is asked again once: a row this command already put back is left alone by a second --apply, unless --again says otherwise. A request already
waiting keeps its state and only moves to the front."""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from .finedge_capture import (BEYOND_HISTORY, DAILY_ENDPOINTS, FROM_YEAR_TEXT, REASK_LANE, _row, _skip_prefixes, company_rows, insert_rows, install_redaction,
                             platform_skips, week_rows)

SETS = ("transcripts", "corporate-actions", "limits", "price-gaps")   # "all"
NAMED = "symbols"                                                       # the named companies' requests (needs --symbols and --endpoint)
NAMED_MAX = 50
_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9&._-]{0,24}$")
TRANSCRIPTS_FROM, TRANSCRIPTS_TO = date(2024, 1, 1), date(2025, 11, 30)       # a Monday; the Sunday of the week that begins 2025-11-24
ACTIONS_CODE, ACTIONS_FROM, ACTIONS_TO = "530977", "1990-01-01", "2027-12-31"
LIMIT_TEXT = r"(HTTP 429|rate limit|daily limit|per[ -]day|too many requests|quota|\(busy\))"
BEYOND_START = BEYOND_HISTORY.split(":")[0]
BATCH = 2000


def fixed_rows(name: str) -> List[Dict[str, Any]]:
    """The requests of a set that is a fixed list (added to the plan when it does not hold them yet), else []. Pure: tested."""
    if name == "transcripts":
        return week_rows(0, 0, "investor-call-transcripts", "/investor-call-transcripts", TRANSCRIPTS_FROM, TRANSCRIPTS_TO)
    if name == "corporate-actions":
        return [_row(3, 0, "corporate-actions", "/corporate-actions/all", {"symbol": ACTIONS_CODE, "from_date": ACTIONS_FROM, "to_date": ACTIONS_TO}, ACTIONS_CODE,
                     volatile=True, meta={"split": True, "fmt": "date", "from_key": "from_date", "to_key": "to_date", "min_days": 31})]
    return []


def _like(pattern: str) -> "re.Pattern[str]":
    """A SQL LIKE pattern ('%' any run, '_' one character) as a regular expression, so the plan's own rows are chosen exactly as SQL would."""
    return re.compile("^" + "".join(".*" if c == "%" else "." if c == "_" else re.escape(c) for c in pattern) + "$")


def named_rows(symbols: Iterable[str], endpoint: str, today: date) -> List[Dict[str, Any]]:
    """The plan's own requests (finedge_capture.company_rows) of the named companies whose endpoint matches the LIKE pattern `endpoint`. Raises
    ValueError for an unclear choice: no company, more than NAMED_MAX, a name that is not a plain symbol or code, or a pattern that matches no
    request of a company. Pure: tested."""
    names = sorted({str(s).strip().upper() for s in symbols if str(s).strip()})
    if not names or len(names) > NAMED_MAX:
        raise ValueError(f"name 1 to {NAMED_MAX} companies")
    bad = [s for s in names if not _SYMBOL_RE.match(s)]
    if bad:
        raise ValueError(f"not a plain NSE symbol or BSE code: {', '.join(bad)}")
    if not (endpoint or "").strip():
        raise ValueError("give the endpoint pattern, e.g. 'shareholdings:%'")
    like = _like(endpoint.strip())
    rows = [r for s in names for r in company_rows(s, 0, today) if like.match(r["endpoint"])]
    if not rows:
        raise ValueError(f"no request of a company matches {endpoint!r}")
    return rows


async def _limits(conn) -> List[str]:
    return [r["req_key"] for r in await conn.fetch(
        "SELECT req_key FROM finedge_plan WHERE state = 'failed' AND (last_status = 429 OR reason ~* $1) ORDER BY req_key", LIMIT_TEXT)]


async def _price_gaps(conn) -> List[str]:
    """Single refused years with an earlier year held. "Held" is read from the answers themselves (first_period of an answer with rows), never from the
    window asked. Per endpoint, through the plan's (tier, endpoint, ...) index and finedge_raw's request-key index; no answer body is read.
    Only the answers of ok and pending requests are looked up: an answer with rows leaves its request ok (or pending, while it is asked again), and
    the refused ones, about six of every seven in tier 5, hold none (24 Dec 2026: looking those up too passed the statement limit on the live server)."""
    keys: List[str] = []
    for ep in DAILY_ENDPOINTS:
        refused = await conn.fetch(
            "SELECT req_key, symbol, coalesce(basis, '') AS basis, (params ->> 'from')::int AS y FROM finedge_plan WHERE tier = 5 AND endpoint = $1 "
            "AND state IN ('empty', 'failed') AND params ->> 'from' = params ->> 'to' AND params ->> 'from' ~ '^[0-9]{4}$' AND last_status IS NOT NULL "
            "AND ((last_status BETWEEN 400 AND 499 AND last_status NOT IN (401, 402, 403, 404, 429)) OR reason ILIKE '%' || $2 || '%' OR reason LIKE $3 || '%')",
            ep, FROM_YEAR_TEXT, BEYOND_START)
        first: Dict[Any, int] = {}
        symbols = sorted({r["symbol"] for r in refused if r["symbol"]})
        for i in range(0, len(symbols), 500):
            for r in await conn.fetch(
                    "SELECT p.symbol, coalesce(p.basis, '') AS basis, min(left(w.first_period, 4)::int) AS y FROM finedge_plan p JOIN finedge_raw w ON w.req_key = p.req_key "
                    "WHERE p.tier = 5 AND p.endpoint = $1 AND p.state IN ('ok', 'pending') AND p.symbol = ANY($2::text[]) AND w.http_status = 200 AND w.rows > 0 AND w.first_period ~ '^[0-9]{4}' "
                    "GROUP BY 1, 2", ep, symbols[i:i + 500]):
                first[(r["symbol"], r["basis"])] = r["y"]
        keys += [r["req_key"] for r in refused if first.get((r["symbol"], r["basis"]), 9999) < r["y"]]
    return sorted(keys)


async def _named_keys(conn, rows: List[Dict[str, Any]], symbols: List[str], endpoint: str) -> List[str]:
    """The named rows' keys, and any row the plan holds for those companies under the same endpoint pattern (one window split from another, say)."""
    held = [r["req_key"] for r in await conn.fetch("SELECT req_key FROM finedge_plan WHERE symbol = ANY($1::text[]) AND endpoint LIKE $2",
                                                   symbols, endpoint)]
    return sorted({r["req_key"] for r in rows} | set(held))


async def _one(conn, name: str, apply: bool, again: bool, skip: List[str], now: str, named: Optional[List[Dict[str, Any]]] = None,
               symbols: Optional[List[str]] = None, endpoint: Optional[str] = None) -> Dict[str, Any]:
    fixed = named if name == NAMED else fixed_rows(name)
    if name == NAMED:
        keys = await _named_keys(conn, fixed, symbols or [], endpoint or "")
    else:
        keys = [r["req_key"] for r in fixed] if fixed else await (_limits(conn) if name == "limits" else _price_gaps(conn))
    held: Dict[str, Any] = {}
    for i in range(0, len(keys), BATCH):
        for r in await conn.fetch("SELECT req_key, state, meta ? 'reasked' AS before, meta ? 'reask' AS front, path LIKE ANY($2::text[]) AS off FROM finedge_plan "
                                  "WHERE req_key = ANY($1::text[])", keys[i:i + BATCH], skip):
            held[r["req_key"]] = r
    new = [r for r in fixed if r["req_key"] not in held]
    waiting = [k for k, r in held.items() if r["state"] == "pending"]
    front = [k for k in waiting if not held[k]["front"]]
    done = [k for k, r in held.items() if r["state"] != "pending" and r["before"] and not again]
    back = [k for k, r in held.items() if r["state"] != "pending" and (again or not r["before"])]
    off = sum(1 for r in held.values() if r["off"]) + sum(1 for r in new if any(r["path"].startswith(p.rstrip("%")) for p in skip))
    states: Dict[str, int] = {}
    for k in back:
        states[held[k]["state"]] = states.get(held[k]["state"], 0) + 1
    if apply:
        mark = {"reask": 1, "reasked": now, **({"pricegap": 1} if name == "price-gaps" else {})}
        if new:
            await insert_rows(conn, [{**r, "meta": {**r["meta"], **mark}} for r in new])
        for part in (new and [r["req_key"] for r in new], front):          # not asked yet: only moved to the front
            for i in range(0, len(part or []), BATCH):
                await conn.execute("UPDATE finedge_plan SET lane = $2, next_try_at = least(next_try_at, now()), meta = meta || $3::jsonb "
                                   "WHERE req_key = ANY($1::text[]) AND state = 'pending'", part[i:i + BATCH], REASK_LANE, json.dumps(mark))
        for i in range(0, len(back), BATCH):
            # an ok row is a refresh (recheck): it holds its answer, whatever FinEdge says this time; any other row is asked as if new
            await conn.execute("UPDATE finedge_plan SET recheck = (state = 'ok'), state = 'pending', attempts = 0, next_try_at = now(), lane = $2, "
                               "meta = (meta - 'throttles') || $3::jsonb WHERE req_key = ANY($1::text[]) AND state <> 'pending'",
                               back[i:i + BATCH], REASK_LANE, json.dumps(mark))
    return {"requests": len(keys), "newToPlan": len(new), "backToPending": len(back), "fromState": states, "alreadyWaiting": len(waiting),
            "askedAgainBefore": len(done), "platformMode": off}


async def ask_again(store, sets: Iterable[str], apply: bool = False, again: bool = False, symbols: Optional[Iterable[str]] = None,
                    endpoint: Optional[str] = None, today: Optional[date] = None) -> Dict[str, Any]:
    """Counts per set; with `apply` the rows are put back in one transaction per set. Never calls FinEdge, never touches finedge_raw. The named set
    (NAMED) needs `symbols` and `endpoint` (named_rows; ValueError for an unclear choice, before anything is read)."""
    chosen = set(sets)
    named = names = None
    if NAMED in chosen:
        named = named_rows(symbols or [], endpoint or "", today or datetime.now(timezone.utc).date())
        names = sorted({r["symbol"] for r in named})
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out: Dict[str, Any] = {}
    async with store.pool.acquire() as conn:
        skip = _skip_prefixes(await platform_skips(conn))
        for name in [s for s in (*SETS, NAMED) if s in chosen]:
            async with conn.transaction():
                out[name] = await _one(conn, name, apply, again, skip, now, named, names, (endpoint or "").strip())
    return out


def lines(res: Dict[str, Any], apply: bool) -> List[str]:
    """What the command prints: counts only. Pure: tested."""
    out = []
    for name, r in res.items():
        was = ", ".join(f"{n} {s}" for s, n in sorted(r["fromState"].items()))
        out.append(f"{name}: {r['requests']} requests; {r['newToPlan']} new to the plan, {r['backToPending']} {'put' if apply else 'would go'} back to pending"
                   + (f" (now {was})" if was and not apply else f" (were {was})" if was else "")
                   + f", {r['alreadyWaiting']} already waiting ({'moved' if apply else 'would move'} to the front), {r['askedAgainBefore']} asked again before (left alone)"
                   + (f"; {r['platformMode']} belong to a dataset in platform mode, which the capture does not ask" if r["platformMode"] else ""))
    out.append("applied: the capture job asks them first, at its normal pace" if apply else "dry run: nothing was changed")
    return out


async def key_check(client) -> Dict[str, Optional[int]]:
    """ONE request to FinEdge (its company list, the request the capture itself starts with): the HTTP status. The key is never in the result."""
    from .finedge import FinEdgeError
    install_redaction(client.settings.finedge_api_key or "")
    try:
        status, _ = await client.get_raw("/stock-symbols", timeout=60)
    except FinEdgeError:
        status = None
    return {"status": status}


def key_line(status: Optional[int]) -> str:
    """Pure: tested."""
    from .dataplatform import PLAN_ENDED
    if status is None:
        return "finedge key check: no answer (network); one call made, ask again later"
    said = "the key works" if status == 200 else "FinEdge refuses the key or its plan has ended" if status in PLAN_ENDED else "neither accepted nor refused; ask again later"
    return f"finedge key check: HTTP {status}, {said}; one call made"
