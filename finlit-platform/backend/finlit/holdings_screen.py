"""Shareholding screen (task #561): which companies of an index changed their promoter, FII/FPI, DII, public, government, pledge or lock-in holding
between two quarters, from the quarterly shareholding FinLit already stores. Read by FinLit AI's `screen_shareholding` tool (ask/holdings.py).

    GET /api/ownership/screen?index=NIFTY50&from=Jun 2026&to=Sep 2026&where=fii<-1,dii>1&limit=50

What it reads (nothing is fetched from a provider, no job is added):
  * index members: `index_members`, NSE Indices' published constituent lists, refreshed nightly by the `indices` job. FinLit keeps today's list only,
    so the screen runs on today's members, and says so (membership at the quarter end is not stored);
  * holdings by quarter: each company's stored `ownership` section (snapshots), the same series the company page's Ownership section draws:
    promoters, foreign institutions (FII/FPI), domestic institutions (DII), retail & others (public), government, in % of shares;
  * promoter pledge and lock-in: `ownership_insights.extra.structure` (the nightly `ownership-insights` job keeps the provider's ownership structure):
    `promoter_pledged_percent` (% of promoter shares pledged) and `locked_in_percent` (% of all shares under lock-in), two separate figures, so a
    lock-in is never counted as a pledge. Non-disposal undertakings and other encumbrances are not in FinLit's data and are never counted.

Mutual funds alone are not stored: FinLit keeps the filings' domestic institutions (DII) total, which holds mutual funds, insurers, banks and
pension funds. A condition on `mf` is therefore not applied, and the answer says so (it never puts the DII figure under a mutual fund label).

Blanks always say why, never 0: a company with no filing for a quarter is listed under `noData` with the reason ("new listing: first filing Dec
2025", "no Sep 2026 filing in FinLit's data yet (latest Jun 2026)", "pledge figures not fetched yet"). A category a company's filings never show
(no promoter group, for example) is 0% of the filing, which is a real figure. Describes; never advises.
"""
from __future__ import annotations

import hashlib
import logging
import re
import statistics
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import jsonx, provider_end
from fastapi import APIRouter, Query, Request, Response

from .screener.catalog import INDEX_LISTS

log = logging.getLogger("finlit.holdings_screen")
router = APIRouter()

CACHE = "public, max-age=300, stale-while-revalidate=1800"
MAX_LIMIT = 200
MAX_CONDITIONS = 6
NO_DATA_NAMED = 40
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
QUARTER_ENDS = (3, 6, 9, 12)

# holder key -> (label, where it is read: ("series", key of the stored ownership section) | ("structure", key) | (None, why not stored))
HOLDERS: Dict[str, Tuple[str, Tuple[Optional[str], str]]] = {
    "promoter": ("Promoters", ("series", "promoters")),
    "fii": ("Foreign institutions (FII/FPI)", ("series", "fii")),
    "dii": ("Domestic institutions (DII: mutual funds, insurers, banks, pension funds)", ("series", "dii")),
    "public": ("Retail & others", ("series", "public")),
    "government": ("Government", ("series", "government")),
    "pledge": ("Promoter shares pledged (% of promoter shares)", ("structure", "promoter_pledged_percent")),
    "lock_in": ("Shares under lock-in (% of all shares)", ("structure", "locked_in_percent")),
    "mf": ("Mutual funds", (None, "")),
}
ALIASES = {"promoters": "promoter", "fpi": "fii", "fiis": "fii", "foreign": "fii", "diis": "dii", "domestic": "dii", "retail": "public",
           "govt": "government", "pledged": "pledge", "pledges": "pledge", "lockin": "lock_in", "locked_in": "lock_in", "mutual_funds": "mf",
           "mutual_fund": "mf", "mfs": "mf"}
MF_WHY = ("FinLit stores the filings' domestic institutions (DII) total, which holds mutual funds, insurers, banks and pension funds together; "
          "mutual funds alone are not in FinLit's data yet, so this condition was not applied. The DII figure is shown instead, under its own name.")
SOURCE = ("Each company's quarterly shareholding pattern filed with the exchanges, as stored by FinLit (the same figures as the Ownership section of "
          "finlitventures.com/stocks/<symbol>); promoter pledge and lock-in from the provider's ownership structure kept by FinLit's nightly "
          "ownership job; index members from NSE Indices' published constituent lists")
ENCUMBRANCE_NOTE = ("Pledge and lock-in are two separate figures of the filing: shares under lock-in (after a share issue or a listing) are never "
                    "counted as pledged. Non-disposal undertakings and other encumbrances are not in FinLit's data and are not counted as pledges.")
ZERO_NOTE = ("A category a company's filings do not show at all (for example no promoter group) is 0% of the filing, a real figure; a quarter with no "
             "filing is never read as 0 and is listed under noData with its reason.")
DESCRIBE_NOTE = "Describes what the filings show; not a recommendation. Information only, not investment advice."
_COND = re.compile(r"^\s*([a-z_]+)(?:\.(change|now))?\s*(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)\s*$")
_NORM = re.compile(r"[^A-Z0-9]+")


class ScreenError(ValueError):
    """A request the screen cannot run (an unknown index, a quarter that is not a quarter end ...): said to the caller in plain words."""


# ---------------------------------------------------------------------------------------------- quarters
def quarter_key(label: Any) -> Optional[Tuple[int, int]]:
    """"Sep 2026", "September 2026", "2026-09", "Q2 FY27" (the quarter to September 2026), "Q2FY2027" -> (2026, 9). None when not a quarter end."""
    s = str(label or "").strip()
    if not s or len(s) > 30:
        return None
    m = re.fullmatch(r"(?i)q([1-4])\s?(?:-\s?)?fy\s?'?(\d{2}|\d{4})", s)
    if m:
        q, fy = int(m[1]), int(m[2])
        fy = fy + 2000 if fy < 100 else fy
        month = (6, 9, 12, 3)[q - 1]
        return (fy - 1 if q < 4 else fy, month)
    m = re.fullmatch(r"(\d{4})-(\d{1,2})(?:-\d{1,2})?", s)
    if m:
        y, mo = int(m[1]), int(m[2])
    else:
        m = re.fullmatch(r"(?i)([a-z]{3})[a-z]*\.?\s*'?(\d{2}|\d{4})", s)
        if not m or m[1].title() not in MONTHS:
            return None
        y, mo = int(m[2]), MONTHS.index(m[1].title()) + 1
        y = y + 2000 if y < 100 else y
    return (y, mo) if mo in QUARTER_ENDS and 1990 <= y <= 2100 else None


def quarter_label(k: Tuple[int, int]) -> str:
    return f"{MONTHS[k[1] - 1]} {k[0]}"


def previous_quarter(k: Tuple[int, int]) -> Tuple[int, int]:
    return (k[0] - 1, 12) if k[1] == 3 else (k[0], k[1] - 3)


# ---------------------------------------------------------------------------------------------- index and conditions
def index_codes() -> Dict[str, str]:
    """Every name an index may be asked by (its code, its label, a few common spellings) -> its code."""
    out: Dict[str, str] = {}
    for code, (label, _) in INDEX_LISTS.items():
        out[code] = code
        out[_NORM.sub("", label.upper())] = code
    out.update({"NIFTY": "NIFTY50", "NIFTYFIFTY": "NIFTY50", "NIFTYFINANCIALSERVICES": "NIFTYFINSERVICE", "NIFTYFINANCE": "NIFTYFINSERVICE",
                "NIFTYPRIVATEBANK": "NIFTYPVTBANK", "NIFTYPSUBANKS": "NIFTYPSUBANK", "NIFTYBANKS": "NIFTYBANK", "BANKNIFTY": "NIFTYBANK",
                "NIFTYINFRASTRUCTURE": "NIFTYINFRA", "NIFTYMANUFACTURING": "NIFTYMANUFACTURING", "NIFTYPHARMACEUTICALS": "NIFTYPHARMA",
                "NIFTYINFORMATIONTECHNOLOGY": "NIFTYIT", "NIFTYAUTOMOBILE": "NIFTYAUTO", "NIFTYMETALS": "NIFTYMETAL"})
    return out


def index_of(name: str) -> str:
    code = index_codes().get(_NORM.sub("", str(name or "").upper()))
    if not code:
        raise ScreenError(f"FinLit does not keep the members of an index called {str(name)[:40]!r}. Indices it keeps: "
                          + ", ".join(label for label, _ in INDEX_LISTS.values()) + ".")
    return code


def holder_of(name: str) -> str:
    h = str(name or "").strip().lower().replace(" ", "_").replace("-", "_")
    h = ALIASES.get(h, h)
    if h not in HOLDERS:
        raise ScreenError(f"Unknown holder {str(name)[:30]!r}: use one of {', '.join(HOLDERS)}.")
    return h


def parse_where(where: str) -> List[Dict[str, Any]]:
    """"fii<-1,dii.change>1,promoter.now>=50" -> [{holder, on: change|now, op, value}]. `change` (the default) is the newer quarter minus the
    older, in percentage points; `now` is the newer quarter's figure."""
    out: List[Dict[str, Any]] = []
    for part in [p for p in re.split(r"[,;]", where or "") if p.strip()]:
        m = _COND.match(part.lower())
        if not m:
            raise ScreenError(f"Could not read the condition {part.strip()[:40]!r}: write it as holder>number or holder<number, for example fii<-1 "
                              f"(a fall of more than 1 point) or promoter.now>=50.")
        out.append({"holder": holder_of(m[1]), "on": m[2] or "change", "op": m[3], "value": float(m[4])})
    if len(out) > MAX_CONDITIONS:
        raise ScreenError(f"At most {MAX_CONDITIONS} conditions.")
    return out


def words(c: Dict[str, Any]) -> str:
    """A condition in plain words: "FII/FPI fell more than 1 pt", "Promoters at or above 50%"."""
    label = HOLDERS[c["holder"]][0].split(" (")[0]
    label = {"Foreign institutions": "FII/FPI", "Domestic institutions": "DII"}.get(label, label)
    v, op = c["value"], c["op"]
    if c["on"] == "now":
        return f"{label} {({'>': 'above', '>=': 'at or above', '<': 'below', '<=': 'at or below'})[op]} {v:g}% in the newer quarter"
    pts = lambda x: f"{x:g} pt" + ("" if x == 1 else "s")   # noqa: E731
    if op in (">", ">=") and v >= 0:
        return f"{label} rose {'more than' if op == '>' else 'at least'} {pts(v)}"
    if op in ("<", "<=") and v <= 0:
        return f"{label} fell {'more than' if op == '<' else 'at least'} {pts(abs(v))}"
    return f"{label} change {op} {pts(v)}"


def _passes(x: float, op: str, v: float) -> bool:
    return {">": x > v, ">=": x >= v, "<": x < v, "<=": x <= v}[op]


# ---------------------------------------------------------------------------------------------- the pure screen
def _at(periods: Sequence[Any], k: Tuple[int, int]) -> Optional[int]:
    for i, p in enumerate(periods or []):
        if quarter_key(p) == k:
            return i
    return None


def _num(v: Any) -> Optional[float]:
    try:
        return None if v is None or isinstance(v, bool) else round(float(v), 2)
    except (TypeError, ValueError):
        return None


def series_pair(own: Optional[dict], key: str, a: Tuple[int, int], b: Tuple[int, int]) -> Tuple[Optional[Tuple[float, float]], Optional[str]]:
    """(the holding at quarter a and quarter b, None) or (None, why there is no pair): the stored ownership section."""
    if not own or not own.get("periods"):
        return None, "no shareholding filing in FinLit's data yet"
    periods = own["periods"]
    keys = [quarter_key(p) for p in periods]
    known = [k for k in keys if k]
    first, last = (min(known), max(known)) if known else (None, None)
    ia, ib = _at(periods, a), _at(periods, b)
    if ib is None:
        if last and last < b:
            return None, f"no {quarter_label(b)} filing in FinLit's data yet (latest {quarter_label(last)})"
        return None, f"no {quarter_label(b)} filing in FinLit's data"
    if ia is None:
        if first and first > a:
            return None, f"no filing / new listing: first filing {quarter_label(first)}"
        return None, f"no {quarter_label(a)} filing in FinLit's data"
    series = own.get("series") or {}
    if key not in series:
        return (0.0, 0.0), None           # the filings never show this category (the stored section drops an all-zero series): 0% of the filing
    vals = series[key]
    va = _num(vals[ia]) if ia < len(vals) else None
    vb = _num(vals[ib]) if ib < len(vals) else None
    if va is None or vb is None:
        miss = quarter_label(a) if va is None else quarter_label(b)
        return None, f"no {key.rstrip('s')} figure in the {miss} filing"
    return (va, vb), None


def structure_pair(st: Optional[dict], why_missing: Optional[str], key: str, a: Tuple[int, int], b: Tuple[int, int]) -> Tuple[Optional[Tuple[float, float]], Optional[str]]:
    """The same from the kept ownership structure (pledge, lock-in): periods newest first, one list per figure."""
    if not st or not st.get("periods"):
        return None, why_missing or "pledge and lock-in figures not fetched for this company yet (FinLit fetches them overnight)"
    periods = st["periods"]
    ia, ib = _at(periods, a), _at(periods, b)
    what = "pledge" if key == "promoter_pledged_percent" else "lock-in"
    if ia is None or ib is None:
        have = sorted(k for k in (quarter_key(p) for p in periods) if k)
        span = f" (on file: {quarter_label(have[0])} to {quarter_label(have[-1])})" if have else ""
        return None, f"no {what} figure for {quarter_label(a if ia is None else b)}{span}"
    vals = st.get(key) or []
    va = _num(vals[ia]) if ia < len(vals) else None
    vb = _num(vals[ib]) if ib < len(vals) else None
    if va is None or vb is None:
        return None, f"no {what} figure for {quarter_label(a if va is None else b)}"
    return (va, vb), None


def pair_of(holder: str, own: Optional[dict], st: Optional[dict], st_why: Optional[str], a, b):
    where, key = HOLDERS[holder][1]
    if where == "series":
        return series_pair(own, key, a, b)
    if where == "structure":
        return structure_pair(st, st_why, key, a, b)
    return None, MF_WHY


def default_quarters(owns: Dict[str, dict]) -> Optional[Tuple[int, int]]:
    """The newest quarter most of the universe has filed (so a few early filers do not set the quarter for everyone)."""
    latest: Dict[Tuple[int, int], int] = {}
    for own in owns.values():
        ks = [k for k in (quarter_key(p) for p in (own or {}).get("periods") or []) if k]
        if ks:
            latest[max(ks)] = latest.get(max(ks), 0) + 1
    if not latest:
        return None
    total = sum(latest.values())
    best = max(latest)
    while True:   # the newest quarter at least half the companies have reached
        have = sum(n for k, n in latest.items() if k >= best)
        if have * 2 >= total or best == min(latest):
            return best
        best = max(k for k in latest if k < best)


def _median(xs: List[float]) -> Optional[float]:
    return round(statistics.median(xs), 2) if xs else None


def screen(universe: Sequence[str], names: Dict[str, str], owns: Dict[str, dict], structs: Dict[str, Tuple[Optional[dict], Optional[str]]],
           conditions: List[Dict[str, Any]], a: Tuple[int, int], b: Tuple[int, int], *, show: Sequence[str] = (), limit: int = 50) -> Dict[str, Any]:
    """The screen itself (pure): every company of `universe` against every applied condition, between quarter a (older) and b (newer)."""
    applied = [c for c in conditions if HOLDERS[c["holder"]][1][0]]
    skipped = [c for c in conditions if not HOLDERS[c["holder"]][1][0]]
    shown: List[str] = []
    for h in [*(c["holder"] for c in applied), *(["dii"] if skipped else []), *show]:
        if h not in shown and HOLDERS[h][1][0]:
            shown.append(h)
    if not shown:
        shown = ["promoter", "fii", "dii"]
    matches, no_data, missed = [], {}, 0
    moves: Dict[str, List[float]] = {h: [] for h in shown}
    for sym in universe:
        own = owns.get(sym)
        st, st_why = structs.get(sym, (None, None))
        figs: Dict[str, Any] = {}
        why = None
        for h in shown:
            pair, reason = pair_of(h, own, st, st_why, a, b)
            if pair is None:
                figs[h] = None
                if h in (c["holder"] for c in applied) and why is None:
                    why = reason
                continue
            figs[h] = [pair[0], pair[1], round(pair[1] - pair[0], 2)]
            moves[h].append(figs[h][2])
        if why is not None:
            no_data.setdefault(why, []).append(sym)
            continue
        ok = all(_passes(figs[c["holder"]][2] if c["on"] == "change" else figs[c["holder"]][1], c["op"], c["value"]) for c in applied)
        if not ok:
            missed += 1
            continue
        row: Dict[str, Any] = {"symbol": sym, "name": names.get(sym) or sym}
        for h in shown:
            row[h] = figs[h] if figs[h] is not None else "no figure: " + (pair_of(h, own, st, st_why, a, b)[1] or "not on file")
        matches.append(row)
    if applied:
        lead = applied[0]
        sign = -1 if lead["op"] in ("<", "<=") else 1
        idx = 2 if lead["on"] == "change" else 1
        matches.sort(key=lambda r: (-sign * r[lead["holder"]][idx], r["symbol"]))
    else:            # no condition: every company with figures, the largest move of the first column first
        matches.sort(key=lambda r: (-abs(r[shown[0]][2]) if isinstance(r[shown[0]], list) else 0, r["symbol"]))
    checked = len(universe) - sum(len(v) for v in no_data.values())
    breadth = {h: {"companies": len(xs), "rose": sum(1 for x in xs if x > 0), "fell": sum(1 for x in xs if x < 0),
                   "unchanged": sum(1 for x in xs if x == 0), "medianChangePts": _median(xs)} for h, xs in moves.items()}
    return {
        "quarters": {"from": quarter_label(a), "to": quarter_label(b), "compared": f"{quarter_label(a)} to {quarter_label(b)}"},
        "conditions": [words(c) for c in applied] or ["none: every company with figures is listed, the largest move first"],
        "notApplied": [{"condition": words(c), "why": MF_WHY} for c in skipped],
        "columns": {h: HOLDERS[h][0] for h in shown},
        "columnFormat": "[older quarter %, newer quarter %, change in percentage points]",
        "universe": len(universe), "checked": checked, "matched": len(matches), "notMatched": missed,
        "matches": matches[:limit], "matchesShown": min(len(matches), limit),
        # every reason with its count; the first NO_DATA_NAMED companies of each are named (a Nifty 500 answer stays readable)
        "noData": [{"reason": r, "count": len(s), "symbols": s[:NO_DATA_NAMED], **({"notNamed": len(s) - NO_DATA_NAMED} if len(s) > NO_DATA_NAMED else {})}
                   for r, s in sorted(no_data.items(), key=lambda kv: (-len(kv[1]), kv[0]))],
        "acrossTheIndex": breadth,
    }


# ---------------------------------------------------------------------------------------------- the data
def guard_own(body: dict) -> dict:
    """A stored ownership section with #2457's rules applied when it was built before them (23 Dec 2026, for #899: Venky's all-zero June 2026
    filing read as missing, not 0 -> 56.11; the year-ago filing by date): normalize/ownership.guard_stored, the function the build uses too."""
    from .normalize.ownership import guard_stored
    return guard_stored(body)[0]


# 24 Dec 2026 (for #899, the coordinator): the answered patterns this website process could not use since it started, so the true number shows itself
# in GET /api/jobs/status (`ownershipCapture`) rather than only in the log. One process serves the site (deploy/start.sh: --workers 1).
_UNREADABLE: Dict[str, Any] = {"since": time.time(), "skipped": 0, "symbols": {}}


def _note_unreadable(symbol: str, why: str) -> None:
    _UNREADABLE["skipped"] += 1
    _UNREADABLE["symbols"][symbol] = why[:120]


def capture_unreadable() -> Dict[str, Any]:
    """What the status page shows: how many captured shareholding answers were skipped as unreadable since this process started, by how many
    companies, and up to 50 of them with the reason. Pure read of the process's counter."""
    names = sorted(_UNREADABLE["symbols"])
    return {"since": datetime.fromtimestamp(_UNREADABLE["since"], tz=timezone.utc).isoformat(timespec="seconds"), "skipped": _UNREADABLE["skipped"],
            "companies": len(names), "examples": [{"symbol": n, "why": _UNREADABLE["symbols"][n]} for n in names[:50]],
            "note": "captured shareholding-pattern answers the batch read (index screen, industry facts) could not use, since the website started"}


async def captured_shareholding(conn, syms: Sequence[str]) -> Dict[str, Tuple[dict, Any]]:
    """23 Dec 2026 (A3-auto's report 235: JWL and TITAGARH read as "no shareholding filing" while both file every quarter): a company whose report
    was pruned (21 Dec) or never built has no stored ownership section, but the FinEdge capture keeps its shareholding-pattern answer
    (finedge_raw, the same answer a report is built from). symbol -> (that answer normalised exactly as the report's section, with `capturedAt`;
    the time it was fetched) for each of `syms` with an answered pattern that has filings. Never raises: the screen goes on without them."""
    if not syms:
        return {}
    import gzip
    import json
    from .normalize import ownership
    out: Dict[str, Tuple[dict, Any]] = {}
    try:
        rows = await conn.fetch("SELECT DISTINCT ON (symbol) symbol, body_gz, fetched_at FROM finedge_raw WHERE endpoint = 'shareholdings:pattern' "
                                "AND http_status = 200 AND (rows IS NULL OR rows > 0) AND symbol = ANY($1::text[]) ORDER BY symbol, fetched_at DESC",
                                [s.upper() for s in syms])
    except Exception as exc:
        log.warning("captured shareholding not read: %s", type(exc).__name__)
        return out
    for r in rows:
        # 24 Dec 2026 (for #899, the coordinator): an answered pattern the read cannot use is logged with the company and the error, never dropped
        # in silence; one such answer still never stops the others, and it is still not used
        try:
            # parsed as the capture stored and summarised it (Python's json, as every other reader of finedge_raw): FinEdge's answers can carry
            # NaN, which jsonx refuses (24 Dec 2026, for #899, hardening: the capture stores with json); the parser treats a NaN as a missing figure
            body = ownership.shareholding(json.loads(gzip.decompress(bytes(r["body_gz"]))))
        except Exception as exc:
            log.warning("captured shareholding of %s unreadable (fetched %s): %s: %s", r["symbol"], r["fetched_at"], type(exc).__name__, str(exc)[:200])
            _note_unreadable(r["symbol"], f"{type(exc).__name__}: {str(exc)[:100]}")
            continue
        if body.get("periods"):
            body["capturedAt"] = r["fetched_at"].isoformat(timespec="seconds")
            out[r["symbol"]] = (body, r["fetched_at"])
        else:
            log.warning("captured shareholding of %s unreadable (fetched %s): answered with rows but no quarter could be read", r["symbol"], r["fetched_at"])
            _note_unreadable(r["symbol"], "answered with rows but no quarter could be read")
    return out


async def load_symbols(conn, syms: Sequence[str]) -> Tuple[Dict[str, dict], Dict[str, Tuple[Optional[dict], Optional[str]]], Optional[Any]]:
    """(stored ownership by symbol, (pledge/lock-in structure, why missing) by symbol, the newest shareholding read time) for any list of
    companies: the index screen's reads, shared with the industry facts (task #888, finlit/industry_facts.py)."""
    owns: Dict[str, dict] = {}
    newest = None
    for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, body, generated_at FROM snapshots WHERE section = 'ownership' "
                              "AND symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC", list(syms)):
        try:
            body = jsonx.loads(r["body"])
        except jsonx.JSONDecodeError:
            continue
        if isinstance(body, dict) and body.get("periods"):
            owns[r["symbol"]] = guard_own(body)
            if newest is None or r["generated_at"] > newest:
                newest = r["generated_at"]
    for sym, (body, at) in (await captured_shareholding(conn, [s for s in syms if s not in owns])).items():
        owns[sym] = body
        if newest is None or at > newest:
            newest = at
    structs: Dict[str, Tuple[Optional[dict], Optional[str]]] = {}
    try:
        for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, extra->'structure' AS st, premium_state, premium_reason FROM ownership_insights "
                                  "WHERE symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC", list(syms)):
            st = jsonx.loads(r["st"]) if r["st"] else None
            why = None if st else (r["premium_reason"] or None)
            structs[r["symbol"]] = (st if isinstance(st, dict) else None, why)
    except Exception as exc:   # the pledge part is optional: every other holder still screens
        log.warning("ownership structures not read: %s", type(exc).__name__)
    return owns, structs, newest


async def load(pool, code: str) -> Tuple[List[str], Dict[str, str], Dict[str, dict], Dict[str, Tuple[Optional[dict], Optional[str]]], Optional[str], Optional[str]]:
    """(members, names, stored ownership by symbol, (pledge/lock-in structure, why missing) by symbol, the index list's refresh date, the newest
    shareholding read date). Three reads: the members with their names, their ownership sections, their kept ownership structures."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT m.symbol, c.name FROM index_members m LEFT JOIN companies c ON c.symbol = m.symbol "
                                "WHERE m.index_code = $1 ORDER BY m.symbol", code)
        syms = [r["symbol"] for r in rows]
        names = {r["symbol"]: r["name"] for r in rows if r["name"]}
        owns, structs, newest = await load_symbols(conn, syms)
        listed = None
        try:
            got = await conn.fetchval("SELECT last_success_at FROM job_state WHERE job = 'indices'")
            listed = got.date().isoformat() if got else None
        except Exception:   # nosec B110 - the date is a note; the screen does not depend on it
            pass
    return syms, names, owns, structs, listed, newest.date().isoformat() if newest else None


def _reply(request: Request, payload: Dict[str, Any], started: float, status: int = 200) -> Response:
    body = jsonx.dumps(payload)
    etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
    headers = {"Cache-Control": CACHE if status == 200 else "no-store", "ETag": etag,
               "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    return Response(content=body, media_type="application/json", status_code=status, headers=headers)


@router.get("/api/ownership/screen")
async def ownership_screen(request: Request, index: str = Query(..., max_length=60), from_: Optional[str] = Query(None, alias="from", max_length=20),
                           to: Optional[str] = Query(None, max_length=20), where: str = Query("", max_length=300),
                           show: str = Query("", max_length=120), limit: int = Query(50, ge=1, le=MAX_LIMIT)) -> Response:
    started = time.perf_counter()
    try:
        code = index_of(index)
        conds = parse_where(where)
        extra = [holder_of(h) for h in show.split(",") if h.strip()]
        b = quarter_key(to) if to else None
        a = quarter_key(from_) if from_ else None
        if to and b is None:
            raise ScreenError(f"{to!r} is not a quarter end: give one such as Sep 2026 or 2026-09 (March, June, September or December).")
        if from_ and a is None:
            raise ScreenError(f"{from_!r} is not a quarter end: give one such as Jun 2026 or 2026-06 (March, June, September or December).")
    except ScreenError as e:
        return _reply(request, {"detail": str(e)}, started, 400)
    store = request.app.state.store
    syms, names, owns, structs, listed, read = await load(store.pool, code)
    label = INDEX_LISTS[code][0]
    if not syms:
        return _reply(request, {"detail": f"The members of the {label} have not been loaded on this server yet (the nightly index job loads them)."}, started, 503)
    if b is None:
        b = default_quarters(owns)
        if b is None:
            return _reply(request, {"detail": f"No shareholding filings of {label} companies are in FinLit's data yet."}, started, 503)
    if a is None:
        a = previous_quarter(b)
    if a >= b:
        return _reply(request, {"detail": f"The first quarter ({quarter_label(a)}) must be before the second ({quarter_label(b)})."}, started, 400)
    out = screen(syms, names, owns, structs, conds, a, b, show=extra, limit=limit)
    notes = [f"Index members: the {label} as NSE Indices lists it today" + (f" (list refreshed {listed})" if listed else "")
             + "; FinLit keeps today's list only, so a company that joined or left the index since the quarter end is screened by today's list.",
             ZERO_NOTE, DESCRIBE_NOTE]
    if any(h in ("pledge", "lock_in") for h in [*(c["holder"] for c in conds), *extra]):
        notes.insert(1, ENCUMBRANCE_NOTE)
    mark = provider_end.shareholding_mark(quarter_label(b), provider_end.today_ist())
    if mark and not to:   # task #923: the newest quarter held is older than one now due (FinEdge's feed has ended, finedge_end.py)
        notes.insert(0, mark["text"])
    payload = {"index": {"code": code, "name": label, "members": len(syms), "listRefreshed": listed}, **out,
               **({"provider": mark} if mark and not to else {}),
               "asOf": f"shareholding filings for the quarter ended {out['quarters']['to']}" + (f", as stored by FinLit on {read}" if read else ""),
               "source": SOURCE, "notes": notes}
    return _reply(request, payload, started)
