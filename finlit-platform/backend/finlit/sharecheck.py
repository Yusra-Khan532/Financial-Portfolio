"""Task #935, part A (26 Dec 2026): every company's market value against the share count FinLit holds, once a night. It only reports.

Why: the market value on the site is the provider's (price x the provider's own share count) and nothing compared that count with a dated one. Found
by hand on 26 Dec 2026: Evonile Pharma at 4.32 crore shares against 2.47 crore in its accounts. The nightly check of task #675 draws 20 companies.

What is compared: market value / price (listing_quotes: what the screener, the lists and the size class use) with the newest count held:
  filing    paid-up capital / face value read from the company's own results filing (filing_statement_rows, resultsread/pl.py), with its date and
            link. It wins over an equally dated one: the only count that does not come from the provider;
  accounts  the diluted shares of the newest quarter or year in the stored financials (the provider's).
More than TOL apart is ONE amber finding for the company. Never red: on 26 Dec 2026 the count HELD was the old one in most cases (a QIP, a preferential
issue, a bonus after the quarter's end). For the same reason no figure is ever changed from here. Each finding says:
  - both counts, the held one with its date, source and link;
  - what was announced after that date and may explain it (the stored announcements): "adds up" when a number of shares in an announcement's
    own words, added to the held count, gives the count behind the market value. Such a company is listed apart, not as a difference;
  - which figures of the company's page come from the same count, and which are the provider's own;
  - since when it stands: the same finding stays one row, with its first date, until one of its counts changes.
Step C4: a market value on an OLD share count (listing_quotes.shares_day more than OLD_COUNT_DAYS back: a company no daily file covers) agrees with the
accounts' equally old count, so new shares would never show as a difference. For these an allotment in the kept filings since that day, of MIN_ISSUE of the
count or more, is a finding of its own: a person reads the filing and adds the company to settled_shares.ROWS.
Held back too long: a value "being checked" over a bonus or split (capmove) ends with a provider's count, and a company no daily file covers never gets one.
Every company held back on its page or in the lists for more than WAIT_DAYS, and every row of settled_shares.ROWS that has turned into "checking", is a
finding of its own, listed first, until a person settles the count (the search coordinator, 27 Dec 2026).
Reads stored data only, a few companies at a time with a pause, the largest first, inside the job's own time limit. A run that ends at its limit is
continued the next night from the company it stopped at, so the smaller ones get their turn; a company not reached keeps its last finding. Limit: a wrong count that the provider also puts in its quarterly figures shows only where a filing count is held.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

KEY = "shares"
LABEL = "Market value against the share count held, every company"
TOL = 0.10            # as datachecks.MCAP_TOL: small issues and stock options move a count a little between two filings
OLD_COUNT_DAYS = 14   # as capmove: a daily file gives a new count every day
MIN_ISSUE = 0.01      # new shares under 1% of the count (stock options) are not worth a line
FIT = 0.01            # an announced number of shares "adds up" within 1%
SAME = 0.01           # a count that moved less than this since last night is the same finding
BATCH, PAUSE_S = 100, 0.2
SHOWN = 60            # findings kept for the Console, the largest companies first
KEEP = ("heldAt", "ours", "second", "since")     # what tells tomorrow's run that a finding is the same one (every finding, also those not shown)
CR = 1e7
_clock = time.monotonic

ISSUE = (("bonus", re.compile(r"\bbonus\b", re.I)), ("split", re.compile(r"\b(?:stock split|sub-?\s?division|split of)\b", re.I)),
         ("QIP", re.compile(r"\bqip\b|qualified institution", re.I)), ("rights issue", re.compile(r"\brights (?:issue|entitlement|equity)", re.I)),
         ("preferential issue", re.compile(r"\bpreferential\b", re.I)), ("warrants", re.compile(r"\bwarrants?\b", re.I)),
         ("merger", re.compile(r"\b(?:amalgamation|merger|scheme of arrangement)\b", re.I)),
         ("allotment", re.compile(r"\ballot(?:ment|ted)\b", re.I)))
ALLOT = re.compile(r"\ballot(?:ment|ted)\b", re.I)
NUMBER = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{2,3})+|\d{5,12})(?![\d,]*\.?\d)")
UNITS = re.compile(r"^\s*(?:fully[- ]paid(?:[- ]up)?\s+|partly[- ]paid(?:[- ]up)?\s+)?(?:equity\s+shares?|securities|shares?)\b", re.I)
# the ratios of a company's page that are worked out from the market value or the share price, by their name there
FROM_VALUE = {"pe": "P/E", "pb": "P/B", "ps": "P/S", "pfcf": "price to free cash flow", "ev_ebitda": "EV/EBITDA"}


def _f(v: Any) -> Optional[float]:
    try:
        x = None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None
    return x if x is not None and x == x and abs(x) != float("inf") else None


def _day(v: Any) -> Optional[date]:
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def _json(v: Any) -> Any:
    if isinstance(v, (str, bytes)):
        try:
            return json.loads(v)
        except ValueError:
            return None
    return v


def newest_of(shares: Any, ends: Any) -> Optional[Tuple[float, date]]:
    """The newest (crore shares, period end) of a stored row and its period ends. Pure."""
    s, e = _json(shares) or [], _json(ends) or []
    for i in range(min(len(s), len(e)) - 1, -1, -1):
        n, d = _f(s[i]), _day(e[i])
        if n and n > 0 and d:
            return n, d
    return None


def held_count(filing: Optional[Dict[str, Any]], quarter: Optional[Tuple[float, date]], year: Optional[Tuple[float, date]]) -> Optional[Dict[str, Any]]:
    """The newest count held: {"cr", "day", "source": filing | accounts, "link"}; a filing's wins over an equally dated one. Pure."""
    out: List[Dict[str, Any]] = []
    n, d = _f((filing or {}).get("shares")), _day((filing or {}).get("period_end"))
    if n and n > 0 and d:
        out.append({"cr": n / CR, "day": d, "source": "filing", "link": (filing or {}).get("source_link")})
    out += [{"cr": x[0], "day": x[1], "source": "accounts", "link": None} for x in (quarter, year) if x]
    return max(out, key=lambda x: (x["day"], x["source"] == "filing"), default=None)


def allotted(text: str) -> List[int]:
    """The numbers of shares an allotment announcement names in its own words ("allotment of 27341993 securities"). Pure."""
    if not ALLOT.search(text or ""):
        return []
    return [int(m.group(1).replace(",", "")) for m in NUMBER.finditer(text) if UNITS.match(text[m.end():])]


def explain(held: Dict[str, Any], implied_cr: float, announcements: Iterable[Any]) -> Dict[str, Any]:
    """What was announced after the held count's day: {"addsUp": bool, "text", "link"}, or {} when nothing fits. Pure."""
    later = []
    for a in announcements or []:
        d = _day(a.get("date")) if isinstance(a, dict) else None
        text = str((a or {}).get("description") or "") if isinstance(a, dict) else ""
        kind = next((k for k, rx in ISSUE if rx.search(text)), None)
        if d and d > held["day"] and kind:
            later.append({"day": d, "kind": kind, "link": a.get("link"), "n": allotted(text)})
    if not later:
        return {}
    later.sort(key=lambda x: x["day"], reverse=True)
    fits = lambda n: abs((held["cr"] + n / CR) / implied_cr - 1) <= FIT      # noqa: E731
    numbers = {n: x for x in later for n in x["n"]}                           # one allotment is often filed twice: each number once
    for n, x in numbers.items():
        if fits(n):
            return {"addsUp": True, "text": f"{x['kind']} of {n:,} shares announced on {x['day']} adds up", "link": x["link"]}
    if len(numbers) > 1 and fits(sum(numbers)):
        return {"addsUp": True, "text": f"{len(numbers)} allotments since {held['day']} ({sum(numbers):,} shares) add up", "link": later[0]["link"]}
    x = next((y for y in later if y["kind"] != "allotment"), later[0])
    return {"addsUp": False, "text": f"{x['kind']} announced on {x['day']} may explain it; the number of shares is not confirmed", "link": x["link"]}


def page_figures(latest: Any) -> str:
    """Which figures of the page come from the same share count, from the stored ratios' own rule. Pure."""
    ours, theirs = [], []
    for k, name in FROM_VALUE.items():
        e = (latest or {}).get(k) if isinstance(latest, dict) else None
        if isinstance(e, dict) and _f(e.get("value")) is not None:
            (theirs if e.get("rule") == "finedge" else ours).append(name)
    text = "From this market value: size class, enterprise value" + "".join(f", {n}" for n in ours)
    return text + (f". The provider's own, perhaps on the same count: {', '.join(theirs)}" if theirs else "")


def judge(symbol: str, price: Any, market_cap: Any, held: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The difference as figures, or None when there is none or nothing to compare. Pure."""
    p, m = _f(price), _f(market_cap)
    if not p or p <= 0 or not m or m <= 0 or not held:
        return None
    implied = m / p
    gap = implied / held["cr"] - 1
    if abs(gap) <= TOL:
        return None
    return {"symbol": symbol, "marketCap": m, "price": p, "implied": implied, "held": held, "gap": gap}


def row(d: Dict[str, Any], why: Dict[str, Any], latest: Any, today: date, before: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One finding in the shape Console > Data health lists (datachecks.finding), with its links and its first day. Pure."""
    h = d["held"]
    same = bool(before) and before.get("heldAt") == h["day"].isoformat() and all(
        _f(before.get(k)) and abs(_f(before.get(k)) / v - 1) <= SAME for k, v in (("ours", d["implied"]), ("second", h["cr"])))
    since = before["since"] if same and before.get("since") else today.isoformat()
    src = "its results filing" if h["source"] == "filing" else "the stored accounts (the provider's figure)"
    msg = (f"{d['symbol']} market value ₹{d['marketCap']:,.0f} Cr at ₹{d['price']:,.2f} needs {d['implied']:,.3f} crore shares; {src} to {h['day']} "
           f"{'says' if h['source'] == 'filing' else 'say'} {h['cr']:,.3f} crore ({d['gap'] * 100:+.1f}%). "
           f"{(why.get('text') or 'No announcement held explains it') + '.'} {page_figures(latest)}. Since {since}")
    links = [{"label": n, "url": u} for n, u in (("results filing", h.get("link")), ("announcement", why.get("link"))) if u and str(u).startswith("https://")]
    return {"check": KEY, "symbol": d["symbol"], "field": "marketCap", "level": "green" if why.get("addsUp") else "amber", "message": msg,
            "ours": round(d["implied"], 4), "second": round(h["cr"], 4), "diffPercent": round(d["gap"] * 100, 2), "heldAt": h["day"].isoformat(),
            "source": h["source"], "since": since, "links": links, "size": round(d["marketCap"])}


# ---------------------------------------------------------------- reading the database (read-only)

ISSUES_SQL = ("SELECT f.symbol, f.item_date, concat_ws(' ', f.title, f.summary) AS text, f.link FROM feed_items f JOIN listing_quotes q ON q.symbol = f.symbol "
              "WHERE q.shares_day < $1 AND q.price > 0 AND q.market_cap > 0 AND f.item_date > q.shares_day AND concat_ws(' ', f.title, f.summary) ~* '\\mallot(ment|ted)\\M' "
              "ORDER BY f.symbol, f.item_date")
# listing rows and stored reports that carry a hold; the LIKE keeps the parsing to the few reports that have one
HOLDS_SQL = ("SELECT symbol, price::float8 AS price, cap_hold AS hold, 'lists' AS place FROM listing_quotes WHERE cap_hold IS NOT NULL "
             "UNION ALL SELECT s.symbol, (j #>> '{quote,price}')::float8, j #> '{quote,capHold}', 'page' FROM snapshots s CROSS JOIN LATERAL (SELECT s.body::jsonb AS j) x "
             "WHERE s.section = 'summary' AND s.body LIKE '%\"capHold\"%'")
LIST_SQL = "SELECT symbol, price::float8 AS price, market_cap::float8 AS market_cap, shares_day FROM listing_quotes WHERE price > 0 AND market_cap > 0 ORDER BY market_cap DESC, symbol"
COUNT_SQL = ("WITH pick AS (SELECT DISTINCT ON (symbol) symbol, statement FROM snapshots WHERE symbol = ANY($1::text[]) AND section = 'financials' "
             "ORDER BY symbol, (statement = 'consolidated') DESC) "
             "SELECT p.symbol, j #> '{quarterly,pl,rows,diluted_shares_cr}' AS q, j #> '{quarterly,pl,periodEnds}' AS qe, "
             "j #> '{yearly,pl,rows,diluted_shares_cr}' AS y, j #> '{yearly,pl,periodEnds}' AS ye "
             "FROM pick p JOIN snapshots s ON s.symbol = p.symbol AND s.statement = p.statement AND s.section = 'financials' "
             "CROSS JOIN LATERAL (SELECT s.body::jsonb AS j) x")
FILING_SQL = ("SELECT DISTINCT ON (symbol) symbol, period_end, row->>'shares' AS shares, source_link FROM filing_statement_rows "
              "WHERE symbol = ANY($1::text[]) AND statement = 'pl_quarterly' AND superseded_at IS NULL AND row ? 'shares' "
              "ORDER BY symbol, period_end DESC, (role = 'current') DESC, id DESC")
PART_SQL = ("SELECT body::jsonb #> $3::text[] FROM snapshots WHERE symbol = $1 AND section = $2 ORDER BY (statement = 'consolidated') DESC LIMIT 1")


def missing_issue(r: Dict[str, Any], issues: List[Dict[str, Any]], today: date, before: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The finding for a company whose old count lacks shares allotted since, or None. Each number of shares counts once (filed at both exchanges). Pure."""
    count = r["market_cap"] / r["price"]
    seen: Dict[int, Dict[str, Any]] = {n: i for i in issues for n in allotted(i["text"])}
    new = sum(seen) / CR
    if not new or new / count < MIN_ISSUE:
        return None
    last = max(seen.values(), key=lambda i: i["item_date"])
    d = {"symbol": r["symbol"], "marketCap": r["market_cap"], "price": r["price"], "implied": count, "gap": count / (count + new) - 1,
         "held": {"cr": count + new, "day": last["item_date"], "source": "filing", "link": None}}
    f = row(d, {"text": "", "link": last["link"]}, None, today, before)
    f["message"] = (f"{r['symbol']} market value ₹{r['market_cap']:,.0f} Cr rests on the share count of {r['shares_day']} ({count:,.3f} crore); {sum(seen):,} shares were allotted "
                    f"since, the last on {last['item_date']}, and are not in it ({d['gap'] * 100:+.1f}%). Read the filing and settle the count. Since {f['since']}")
    return f


WHY = {"jump": "its price moved by 30% or more in a day", "action": "a bonus or split was announced for that day"}


def _waiting(symbol: str, message: str, link: Optional[str], size: Any, held_at: str, today: date, before: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    since = before["since"] if before and before.get("heldAt") == held_at and before.get("since") else today.isoformat()
    return {"check": KEY, "symbol": symbol, "field": "marketCap", "level": "amber", "message": f"{message} Listed since {since}", "ours": None, "second": None, "diffPercent": None,
            "heldAt": held_at, "source": "held", "since": since, "links": [{"label": "filing", "url": link}] if link else [], "size": round(_f(size) or 0), "first": True}


def stuck(rows: Iterable[Dict[str, Any]], prices: Dict[str, Any], today: date, known: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One finding for each company whose value has been held back longer than capmove.WAIT_DAYS (`rows`: HOLDS_SQL's; the page and the lists of one company
    together), and for each settled row that no longer gives a value. Pure apart from the settled rows."""
    from . import capmove, settled_shares
    out: List[Dict[str, Any]] = []
    by: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        hold = _json(r["hold"])
        since = _day(hold.get("since")) if isinstance(hold, dict) else None
        if since is None or (today - since).days <= capmove.WAIT_DAYS or settled_shares.covers(r["symbol"]):
            continue
        c = by.setdefault(r["symbol"], {"since": since, "hold": hold, "places": set()})
        c["places"].add(r["place"])
        if since < c["since"]:
            c.update(since=since, hold=hold)
    for sym, c in by.items():
        h, where = c["hold"], " and ".join(p for p, k in (("on its page", "page"), ("in the lists", "lists")) if k in c["places"])
        out.append(_waiting(sym, f"{sym} has shown no market value {where} since {c['since']} ({(today - c['since']).days} days): {WHY.get(str(h.get('why')), WHY['jump'])}, and no share "
                                 f"count of that day or later has settled it. The last count was {_f(h.get('shares')) or 0:,.3f} crore shares (₹{_f(h.get('cap')) or 0:,.0f} Cr). "
                                 "Read the company's filing and add the count to settled_shares.ROWS.", None, h.get("cap"), c["since"].isoformat(), today, known.get(sym)))
    for sym, r in settled_shares.ROWS.items():
        if sym not in prices:                 # no listing row at all: it no longer trades, or this is a database without it
            continue
        got = settled_shares.value(sym, prices.get(sym), today)
        if got and got[1] == "checking":
            why = ("no count was settled" if r.full is None else f"its last day was {r.until}" if today > r.until else "its price is missing" if not _f(prices.get(sym))
                   else "its price is far from the one it was settled at (a bonus or split?)")
            out.append(_waiting(sym, f"{sym} shows no market value: its row in settled_shares.ROWS (filing of {r.day}) no longer gives one, {why}. Read the newest filing and "
                                     "renew the row, or delete it.", r.link if r.link.startswith("https://") else None, (r.full or 0) * (r.price or 0) / CR, r.day.isoformat(), today, known.get(sym)))
    return out


async def run(conn: Any, today: date, previous: Optional[Dict[str, Any]] = None, budget_s: float = 180.0, pause_s: float = PAUSE_S) -> Dict[str, Any]:
    """The check over every company with a price and a market value, as one entry of datachecks' `checks`. Reads only."""
    t0 = _clock()
    listed = [dict(r) for r in await conn.fetch(LIST_SQL)]
    start = next((i for i, r in enumerate(listed) if r["symbol"] == (previous or {}).get("resumeAt")), 0)      # where the last run stopped
    listed = listed[start:] + listed[:start]
    shown = {f["symbol"]: f for f in (previous or {}).get("findings") or [] if isinstance(f, dict) and f.get("symbol")}
    known = {**{s: {k: f.get(k) for k in KEEP} for s, f in shown.items()}, **((previous or {}).get("known") or {})}
    issues: Dict[str, List[Dict[str, Any]]] = {}
    for i in await conn.fetch(ISSUES_SQL, today - timedelta(days=OLD_COUNT_DAYS)):
        issues.setdefault(i["symbol"], []).append(dict(i))
    from . import settled_shares
    prices = {r["symbol"]: r["price"] for r in await conn.fetch("SELECT symbol, price::float8 AS price FROM listing_quotes WHERE symbol = ANY($1::text[])", sorted(settled_shares.ROWS))}
    held_back = stuck([dict(r) for r in await conn.fetch(HOLDS_SQL)], prices, today, known)
    rows: List[Dict[str, Any]] = list(held_back)
    compared = from_filing = no_count = reached = 0
    for i in range(0, len(listed), BATCH):
        if _clock() - t0 > budget_s:
            break
        part = listed[i:i + BATCH]
        syms = [r["symbol"] for r in part]
        counts = {r["symbol"]: r for r in await conn.fetch(COUNT_SQL, syms)}
        filings = {r["symbol"]: dict(r) for r in await conn.fetch(FILING_SQL, syms)}
        for r in part:
            sym, c = r["symbol"], counts.get(r["symbol"])
            lacks = missing_issue(r, issues[sym], today, known.get(sym)) if sym in issues else None
            if lacks:
                rows.append(lacks)
                compared += 1
                continue
            held = held_count(filings.get(sym), newest_of(c["q"], c["qe"]) if c else None, newest_of(c["y"], c["ye"]) if c else None)
            if held is None:
                no_count += 1
                continue
            compared += 1
            from_filing += held["source"] == "filing"
            d = judge(sym, r["price"], r["market_cap"], held)
            if d is None:
                continue
            why = explain(held, d["implied"], _json(await conn.fetchval(PART_SQL, sym, "events", ["announcements"])) or [])
            rows.append(row(d, why, _json(await conn.fetchval(PART_SQL, sym, "ratios", ["latest"])), today, known.get(sym)))
        reached += len(part)
        await asyncio.sleep(pause_s)
    left = {r["symbol"] for r in listed[reached:]}
    waiting = {f["symbol"] for f in held_back}
    rows = held_back + [f for f in rows[len(held_back):] if f["symbol"] not in waiting]      # one finding a company: this one says what to do
    left -= waiting
    keep = {**{s: k for s, k in known.items() if s in left}, **{f["symbol"]: {k: f.get(k) for k in KEEP} for f in rows}}
    rows += [f for s, f in shown.items() if s in left and not f.get("first")]           # not reached tonight: last night's finding stands
    rows.sort(key=lambda f: (not f.get("first"), f["level"] != "amber", -(f.get("size") or 0), f["symbol"]))
    open_ = [f for f in rows if f["level"] == "amber"]
    explained = len(rows) - len(open_)
    not_checked = ([f"{no_count} companies: no share count held (no stored accounts, or none states one)"] if no_count else []) + (
        [f"{len(left)} companies: not reached inside the time limit; their last findings stand and the next run starts with them"] if left else [])
    msg = (f"{compared} companies compared ({from_filing} with a filing's own count), {len(open_) - len(held_back)} more than {TOL * 100:.0f}% apart"
           + (f", {len(held_back)} without a market value for too long" if held_back else "")
           + (f", {explained} more explained by an announced number of shares" if explained else ""))
    return {"key": KEY, "label": LABEL, "level": "amber" if open_ or not compared else "green", "checked": compared, "bad": len(open_), "message": msg,
            "findings": rows[:SHOWN], "known": keep, "resumeAt": listed[reached]["symbol"] if left else None, "notChecked": not_checked, "examples": [f["message"] for f in open_[:3]], "seconds": round(_clock() - t0, 1)}
