"""Task #621 part F (pack 02, "Basket change log and alerts"): what changed in each saved Query builder basket after every close.

The `basket-changes` job (worker command `log-baskets`, docs/JOBS.md) runs once a market day after the `presets` job has built the day's lists. For each
saved basket (query_baskets) it runs the basket's query on the screener table with its owner's plan, as the Query builder does, and compares the run with
the basket's previous run: a company that meets every rule now "joined"; one that no longer does "left", with every rule (clause) whose truth flipped and
today's value ("P/E rose to 15.4 (rule: P/E < 15)"). The log starts with the first run after the basket is saved and is never back-filled; a run after the
member changed the query starts the log again (nothing is compared across two different queries). Runs and changes are kept 12 months.

Alerts: a member can ask to be told when companies join or leave (basket_alerts.on_change), or, per the pack's data contract, when the basket's size moves
by at least `size_delta` companies or a member's share of an equal-weight basket drifts more than `drift_pts` points from 1/N. At most one alert a day a
basket. It reaches the bell; the e-mail follows the site's mail policy (mailpolicy.ALERT_EMAILS: alert e-mails are off since 19 Nov 2026). An alert that is
on counts as one of the plan's alerts (alertengine.ALERT_LIMITS), checked when it is switched on (qapi.py). Alerts go out while the page's switch
p1_baskets_log is on (or to an administrator, who sees the tabs while it is off); the log itself is written every day whatever the switch says, so
switching the page off and on again loses no day (RELEASE.md of pack 00).

Describes, never advises: "joined" and "left" say whether a company meets the member's own rules.
"""
from __future__ import annotations

import hashlib
import json
import logging
import zlib
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .catalog import BY_KEY
from .data import Table
from .ql import SIZE_WORD, Cmp, Met, Neg, Num, analyze, canonical, expand_sizes, fmt_in, walk
from .qeval import FLIP, Evaluator

log = logging.getLogger(__name__)

KEEP_DAYS = 366                 # the log is kept 12 months
FLAG = "p1_baskets_log"
IST = timezone(timedelta(hours=5, minutes=30))
MINUS = "−"                # a true minus sign in every figure the member reads
ALERT_NAMES = 5                 # companies named in one alert; the rest are counted
# figures that come from a company's results: a change in them at a new quarter is said as "in its new results"
RESULT_GROUPS = {"profitability", "growth", "quarterly", "health", "liquidity", "solvency", "efficiency", "banks"}
UP_WORD = {">": "rose to", ">=": "rose to", "<": "fell to", "<=": "fell to", "=": "is now", "!=": "moved to"}   # joined: the rule now holds
DOWN_WORD = {">": "fell to", ">=": "fell to", "<": "rose to", "<=": "rose to", "=": "moved to", "!=": "is now"}  # left: the rule no longer holds


# ------------------------------------------------------------------------------------------------------------------------------ figures and words
def fmt_value(key: Optional[str], v: float) -> str:
    """A figure in the member's units, rounded as the table shows it, with a true minus sign."""
    if v != v:
        return "not available"
    m = BY_KEY.get(key) if key else None
    unit, digits = (m.unit, m.digits) if m else ("", 2)
    if unit == "flag":
        return "yes" if v else "no"
    r = round(abs(v), digits)
    body = fmt_in(r) if r >= 1000 else f"{r:.{digits}f}"
    sign = MINUS if v < 0 and r != 0 else ""
    if unit == "%":
        return f"{sign}{body}%"
    if unit == "Cr":
        return f"{sign}₹{body} Cr"
    if unit == "Rs":
        return f"{sign}₹{body}"
    if unit == "d":
        return f"{sign}{body} days"
    return f"{sign}{body}"


def _plain(text: str) -> str:
    """The member's own words for a part of the query, on one line, with a true minus sign."""
    return " ".join(text.split()).replace(" - ", f" {MINUS} ").replace("(-", f"({MINUS}")


def clauses(root) -> List[Cmp]:
    return [n for n in walk(root) if isinstance(n, Cmp)]


def _side(c: Cmp) -> Tuple[Any, Any, str]:
    """(figure side, limit side, operator as read with the figure on the left)."""
    if isinstance(c.l, Num) and not isinstance(c.r, Num):
        return c.r, c.l, FLIP[c.op]
    return c.l, c.r, c.op


def rule_dict(c: Cmp, src: str, ev: Evaluator, i: int, now: int, joined: bool, new_results: bool) -> Dict[str, Any]:
    """One flipped clause for one company: the field, operator, limit, today's value and the sentence the page shows."""
    rule = _plain(src[c.start:c.end]) or canonical(c)
    fig, lim, op = _side(c)
    key = fig.key if isinstance(fig, Met) else None
    label = _plain(src[fig.start:fig.end]) or (BY_KEY[key].label if key else "the figure")
    fv = ev.expr(fig)
    value = fv if isinstance(fv, float) else fv[i]
    lv = ev.expr(lim)
    limit = lv if isinstance(lv, float) else lv[i]
    out: Dict[str, Any] = {"field": key or canonical(fig), "op": op, "limit": None if limit != limit else round(limit, 6),
                           "value": None if value != value else round(value, 6)}
    if now == 2:
        out["text"] = f"{label} is not available now (rule: {rule})"
        return out
    if key and BY_KEY[key].unit == "flag":
        out["text"] = f"{label} is now {fmt_value(key, value)} (rule: {rule})"
        return out
    if isinstance(lim, (Num, Neg)) or isinstance(lv, float):
        word = (UP_WORD if joined else DOWN_WORD)[op]
        where = " in its new results" if new_results and key and BY_KEY[key].group in RESULT_GROUPS else ""
        out["text"] = f"{label} {word} {fmt_value(key, value)}{where} (rule: {rule})"
        return out
    # two figures compared with each other ("ROE > ROCE")
    lkey = lim.key if isinstance(lim, Met) else None
    llabel = _plain(src[lim.start:lim.end])
    out["text"] = f"{rule} {'now holds' if joined else 'no longer holds'}: {label} {fmt_value(key, value)}, {llabel} {fmt_value(lkey, limit)}"
    return out


def chip_text(joined: int, left: int, day: date) -> str:
    """The change chip on the basket row: "+1 joined · 2 left after the 7 Dec close"."""
    d = f"{day.day} {day.strftime('%b')}"
    if not joined and not left:
        return f"No change after the {d} close"
    parts = ([f"+{joined} joined"] if joined else []) + ([f"{left} left"] if left else [])
    return " · ".join(parts) + f" after the {d} close"


# ------------------------------------------------------------------------------------------------------------------------------ one basket
# Task #930: two ratios got new names. The mark of a saved basket is made from names, so it keeps their old ones: a new name on the page is not a change of
# the member's rules, and that night's "joined" and "left" are not lost.
SIG_NAMES = (("Prism Fundamental", "Fundamental Prism score"), ("Safety index", "Prism Risk"))


def qsig(query: str, recent: bool, root) -> str:
    text = canonical(root)
    for new, old in SIG_NAMES:
        text = text.replace(new, old)
    return hashlib.sha1((text + ("|recent" if recent else "")).encode(), usedforsecurity=False).hexdigest()[:16]


def pack_states(t: Table, cl: List[List[int]], q_end: List[float]) -> bytes:
    """Every company's clause states (a string of 0 / 1 / 2, one a clause) and its quarter-end, for the next run to name the rule that flipped."""
    body = {t.symbols[i]: ["".join(str(s[i]) for s in cl), None if q_end[i] != q_end[i] else int(q_end[i])] for i in range(t.n)}
    return zlib.compress(json.dumps(body, separators=(",", ":")).encode(), 6)


def unpack_states(blob: Optional[bytes]) -> Dict[str, List[Any]]:
    if not blob:
        return {}
    try:
        return json.loads(zlib.decompress(bytes(blob)).decode())
    except (zlib.error, ValueError):
        return {}


def evaluate(t: Table, query: str, recent: bool, plan: str) -> Dict[str, Any]:
    """Run one basket's query on the table: {"status": ok|locked|invalid, "members": set, "states": blob, "sig", ...}."""
    a = analyze(query, plan)
    if not a.ok:
        return {"status": "locked" if any(p.code == "plan_locked" for p in a.problems) else "invalid"}
    src = expand_sizes(query)[0] if SIZE_WORD.search(query) else query
    ev = Evaluator(t)
    root = a.root
    try:
        overall = ev.state(root)
        cl = [ev.compare(c) for c in clauses(root)]
    except ValueError:
        return {"status": "invalid"}
    keep = [i for i, s in enumerate(overall) if s == 1]
    latest = t.latest_quarter() if recent else None
    if recent:
        if latest is None:
            return {"status": "invalid"}
        keep = [i for i in keep if t.q_end[i] == latest]
    return {"status": "ok", "members": {t.symbols[i] for i in keep}, "ev": ev, "root": root, "src": src, "clauses": cl, "latest": latest,
            "sig": qsig(query, recent, root), "states": pack_states(t, cl, t.q_end)}


def diff(t: Table, run: Dict[str, Any], prev_members: set, prev_states: Dict[str, List[Any]]) -> Tuple[List[dict], List[dict]]:
    """Companies that joined and left since the previous run, each with every clause whose truth flipped and today's value."""
    now = run["members"]
    cs = clauses(run["root"])
    out_j: List[dict] = []
    out_l: List[dict] = []
    for sym in sorted(now - prev_members):
        i = t.pos[sym]
        was = (prev_states.get(sym) or ["", None])
        rules = [rule_dict(c, run["src"], run["ev"], i, 1, True, _new_q(was, t, i))
                 for k, c in enumerate(cs) if run["clauses"][k][i] == 1 and (len(was[0]) != len(cs) or was[0][k] != "1")]
        out_j.append({"symbol": sym, "name": t.name[i], "rules": rules})
    for sym in sorted(prev_members - now):
        i = t.pos.get(sym)
        if i is None:
            out_l.append({"symbol": sym, "name": sym, "rules": [{"field": None, "op": None, "limit": None, "value": None,
                                                                   "text": "is no longer in FinLit's company list"}]})
            continue
        was = (prev_states.get(sym) or ["", None])
        rules = [rule_dict(c, run["src"], run["ev"], i, run["clauses"][k][i], False, _new_q(was, t, i))
                 for k, c in enumerate(cs) if run["clauses"][k][i] != 1 and (len(was[0]) != len(cs) or was[0][k] == "1")]
        if not rules and run["latest"] is not None and t.q_end[i] != run["latest"]:
            rules = [{"field": "recent", "op": None, "limit": None, "value": None, "text": "has not reported the latest quarter yet (rule: Only recent results)"}]
        if not rules:   # an OR group: no single clause flipped from true, but the whole query no longer holds
            rules = [rule_dict(c, run["src"], run["ev"], i, run["clauses"][k][i], False, _new_q(was, t, i)) for k, c in enumerate(cs) if run["clauses"][k][i] != 1]
        out_l.append({"symbol": sym, "name": t.name[i], "rules": rules})
    return out_j, out_l


def _new_q(was: List[Any], t: Table, i: int) -> bool:
    q = t.q_end[i]
    return was[1] is not None and q == q and int(q) != int(was[1])


# ------------------------------------------------------------------------------------------------------------------------------ the job
def owner_tier(row: Any) -> str:
    """The owner's access tier as the site computes it for a request (auth.service): an expired plan reads as Free; an administrator sees Gold."""
    from ..auth.entitlements import plan_key, tier_of
    if row["role"] == "admin":
        return "gold"
    plan = row["plan"]
    if row["plan_until"] is not None and row["plan_until"] < datetime.now(timezone.utc):
        plan = "basic"
    return tier_of(plan_key(plan))


async def trade_day(conn) -> Optional[date]:
    """The market day the presets job built its lists for (preset_meta last_run asOf): the close the screener table now reflects."""
    from ..scores_export import DAY, last_presets_run
    run = await last_presets_run(conn)
    if run and run.get("asOf") and DAY.match(str(run["asOf"])):
        return date.fromisoformat(str(run["asOf"]))
    return None


WAITING = "FROM query_baskets b WHERE NOT EXISTS (SELECT 1 FROM basket_runs r WHERE r.basket_id = b.id AND r.trade_date >= $1)"
TODO = ("SELECT b.id, b.user_id, b.name, b.query, b.recent, u.plan, u.plan_until, u.role, u.status, u.email, s.prefs "
        "FROM query_baskets b JOIN users u ON u.id = b.user_id LEFT JOIN user_state s ON s.user_id = b.user_id "
        "WHERE NOT EXISTS (SELECT 1 FROM basket_runs r WHERE r.basket_id = b.id AND r.trade_date >= $1) ORDER BY b.created_at")


async def has_work(store) -> bool:
    """The job's probe: the presets job has finished a day that some saved basket has no run for yet."""
    async with store.pool.acquire() as conn:
        day = await trade_day(conn)
        if day is None:
            return False
        return bool(await conn.fetchval(f"SELECT EXISTS(SELECT 1 {WAITING})", day))  # nosec B608 - a fixed query; the day is a bound parameter


async def flag_on(conn) -> bool:
    return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))


async def run(store, table: Optional[Table] = None, mailer: Any = None, site_url: str = "", day: Optional[date] = None) -> Dict[str, Any]:
    """The job: log every basket that has no run for the newest finished day, send the day's alerts, prune past 12 months. Returns a summary."""
    from .data import get_table
    out: Dict[str, Any] = {"day": None, "baskets": 0, "start": 0, "compared": 0, "rules": 0, "notRun": 0, "joined": 0, "left": 0, "alerts": 0, "pruned": 0}
    async with store.pool.acquire() as conn:
        day = day or await trade_day(conn)
        if day is None:
            out["note"] = "the presets job has not finished a day yet"
            return out
        out["day"] = day.isoformat()
        todo = await conn.fetch(TODO, day)
        if not todo:
            out["pruned"] = await prune(conn, day)
            return out
        t = table or await get_table(store, force=True)
        alerts_on = await flag_on(conn)
        isin = {r["symbol"]: r["isin"] for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, isin FROM disclosure_isin ORDER BY symbol, isin")}
        for b in todo:
            out["baskets"] += 1
            try:
                res = await log_one(conn, t, b, day, isin)
            except Exception:       # one basket's trouble never stops the others; it is tried again at the next run
                log.exception("basket %s not logged", b["id"])
                out["failed"] = out.get("failed", 0) + 1
                continue
            out[res["kind"] if res["kind"] in ("start", "rules") else ("compared" if res["kind"] == "run" else "notRun")] += 1
            out["joined"] += len(res.get("joined", []))
            out["left"] += len(res.get("left", []))
            if b["status"] == "active" and (alerts_on or b["role"] == "admin"):
                try:
                    out["alerts"] += await alert_one(conn, t, b, day, res, mailer, site_url)
                except Exception:
                    log.exception("basket alert %s not sent", b["id"])
        out["pruned"] = await prune(conn, day)
    return out


async def log_one(conn, t: Table, b: Any, day: date, isin: Dict[str, str]) -> Dict[str, Any]:
    """Run one basket for `day`, compare it with its previous run and store the run, today's members and the changes, in one transaction."""
    tier = owner_tier(b)
    ev = evaluate(t, b["query"], b["recent"], tier)
    async with conn.transaction():
        if ev["status"] != "ok":
            await conn.execute("INSERT INTO basket_runs (basket_id, trade_date, kind) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING", b["id"], day, ev["status"])
            return {"kind": ev["status"]}
        prev = await conn.fetchrow("SELECT trade_date, qsig, states FROM basket_runs WHERE basket_id = $1 AND trade_date < $2 AND kind IN ('start', 'run', 'rules') "
                                   "ORDER BY trade_date DESC LIMIT 1", b["id"], day)
        prev_members = {r["symbol"] for r in await conn.fetch("SELECT symbol FROM basket_members WHERE basket_id = $1", b["id"])}
        joined: List[dict] = []
        left: List[dict] = []
        if prev is None:
            kind = "start"
        elif prev["qsig"] != ev["sig"]:
            kind = "rules"
        else:
            kind = "run"
            joined, left = diff(t, ev, prev_members, unpack_states(prev["states"]))
        await conn.execute("INSERT INTO basket_runs (basket_id, trade_date, kind, count, joined, left_n, qsig, states) VALUES ($1, $2, $3, $4, $5, $6, $7, $8) "
                           "ON CONFLICT (basket_id, trade_date) DO NOTHING", b["id"], day, kind, len(ev["members"]), len(joined), len(left), ev["sig"], ev["states"])
        await conn.execute("UPDATE basket_runs SET states = NULL WHERE basket_id = $1 AND trade_date < $2 AND states IS NOT NULL", b["id"], day)   # only the newest run's states are needed
        await conn.execute("DELETE FROM basket_members WHERE basket_id = $1", b["id"])
        if ev["members"]:
            syms = sorted(ev["members"])
            await conn.executemany("INSERT INTO basket_members (basket_id, trade_date, symbol, isin) VALUES ($1, $2, $3, $4)",
                                   [(b["id"], day, s, isin.get(s)) for s in syms])
        rows = [(b["id"], day, c["symbol"], isin.get(c["symbol"]), c["name"], k, json.dumps(c["rules"])) for k, lst in (("joined", joined), ("left", left)) for c in lst]
        if rows:
            await conn.executemany("INSERT INTO basket_changes (basket_id, trade_date, symbol, isin, name, kind, rules) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb) "
                                   "ON CONFLICT (basket_id, trade_date, symbol) DO NOTHING", rows)
        await conn.execute("UPDATE query_baskets SET last_count = $2, counted_at = now() WHERE id = $1", b["id"], len(ev["members"]))
    return {"kind": kind, "joined": joined, "left": left, "count": len(ev["members"]), "prevCount": len(prev_members), "members": ev["members"]}


# ------------------------------------------------------------------------------------------------------------------------------ alerts
def drift_moves(t: Table, base: Dict[str, float], pts: float) -> List[Tuple[str, float]]:
    """Members of the equal-weight basket started at `base` (symbol -> close) whose share now differs from 1/N by more than `pts` percentage points."""
    col = t.cols.get("price") or []
    vals = {}
    for sym, c0 in base.items():
        i = t.pos.get(sym)
        if i is None or not c0 or i >= len(col) or col[i] != col[i]:
            continue
        vals[sym] = col[i] / c0
    if len(vals) < 2:
        return []
    total, n = sum(vals.values()), len(vals)
    return [(s, round(100 * v / total - 100 / n, 1)) for s, v in vals.items() if abs(100 * v / total - 100 / n) > pts]


def drift_start(t: Table, members: set) -> Dict[str, float]:
    col = t.cols.get("price") or []
    return {s: col[t.pos[s]] for s in sorted(members) if s in t.pos and t.pos[s] < len(col) and col[t.pos[s]] == col[t.pos[s]] and col[t.pos[s]] > 0}


def _names(lst: List[dict]) -> str:
    names = [c["name"] for c in lst[:ALERT_NAMES]]
    more = len(lst) - len(names)
    return ", ".join(names) + (f" and {more} more" if more > 0 else "")


def alert_text(name: str, day: date, res: Dict[str, Any], size_hit: bool, drift: List[Tuple[str, float]], t: Table) -> Tuple[str, str]:
    j, l = res.get("joined", []), res.get("left", [])
    title = f"Basket “{name}”: {chip_text(len(j), len(l), day)}"
    lines = []
    if j:
        lines.append(f"Joined: {_names(j)} (meets every rule now).")
    if l:
        first = l[:ALERT_NAMES]
        lines.append("Left: " + "; ".join(f"{c['name']} ({c['rules'][0]['text']})" if c["rules"] else c["name"] for c in first)
                     + (f"; and {len(l) - len(first)} more" if len(l) > len(first) else "") + ".")
    if size_hit:
        lines.append(f"The basket has {res['count']} companies now, {res['prevCount']} after the run before.")
    if drift:
        def nm(s: str) -> str:
            return t.name[t.pos[s]] if s in t.pos else s
        lines.append("In the equal-weight basket: " + "; ".join(f"{nm(s)} is {('+' if d > 0 else MINUS)}{abs(d):.1f} points from an equal share" for s, d in drift[:ALERT_NAMES]) + ".")
    lines.append("A basket lists the companies that meet your rules; it is not advice to buy or sell.")
    return title, " ".join(lines)


async def alert_one(conn, t: Table, b: Any, day: date, res: Dict[str, Any], mailer: Any, site_url: str) -> int:
    """At most one alert a day for one basket, on the bell (and by e-mail when the member chose it and alert e-mails are on)."""
    a = await conn.fetchrow("SELECT * FROM basket_alerts WHERE basket_id = $1", b["id"])
    if a is None or res["kind"] != "run":
        return 0
    if a["last_sent"] is not None and a["last_sent"] >= day:
        return 0
    change = bool(a["on_change"]) and bool(res["joined"] or res["left"])
    size_hit = a["size_delta"] is not None and abs(res["count"] - res["prevCount"]) >= int(a["size_delta"])
    drift: List[Tuple[str, float]] = []
    if a["drift_pts"] is not None:
        base = a["drift_base"]
        base = json.loads(base) if isinstance(base, str) else base
        if not base:        # the equal-weight basket starts the first run after the drift alert was set
            await conn.execute("UPDATE basket_alerts SET drift_from = $2, drift_base = $3::jsonb WHERE basket_id = $1", b["id"], day, json.dumps(drift_start(t, res["members"])))
        else:
            drift = drift_moves(t, base, float(a["drift_pts"]))
    if not (change or size_hit or drift):
        return 0
    title, body = alert_text(b["name"], day, res, size_hit, drift, t)
    await conn.execute("INSERT INTO notifications (user_id, kind, title, body, link) VALUES ($1, 'basket', $2, $3, '/query-builder#qb-baskets')", b["user_id"], title, body)
    await conn.execute("UPDATE basket_alerts SET last_sent = $2 WHERE basket_id = $1", b["id"], day)
    from .. import mailpolicy
    prefs = b["prefs"]
    prefs = json.loads(prefs) if isinstance(prefs, str) else (prefs or {})
    if mailpolicy.ALERT_EMAILS and a["where_to"] == "bell_email" and mailer is not None and prefs.get("alerts") is not False:
        try:
            from .. import member_mail      # task #668: unsubscribe link and headers; never to an address that unsubscribed
            await member_mail.send(conn, mailer, b["email"], f"FinLit alert: {title}", f"{title}\n\n{body}\n\nOpen it: {site_url}/query-builder#qb-baskets\n\nFinLit Ventures",
                                   "You get this because you set an alert on a basket on FinLit with email on.")
        except Exception:   # mail trouble never stops the other members' alerts
            log.exception("basket alert e-mail failed")
    return 1


async def prune(conn, day: date) -> int:
    """Keep 12 months of runs and changes."""
    cut = day - timedelta(days=KEEP_DAYS)
    n1 = await conn.execute("DELETE FROM basket_changes WHERE trade_date < $1", cut)
    n2 = await conn.execute("DELETE FROM basket_runs WHERE trade_date < $1", cut)
    return int(n1.split()[-1]) + int(n2.split()[-1])


# ------------------------------------------------------------------------------------------------------------------------------ for the API
async def alert_slots_used(conn, user_id: Any, but: Any = None) -> int:
    """Basket alerts that are on, each one of the plan's alerts (alertapi counts them with the member's other alerts)."""
    return int(await conn.fetchval("SELECT count(*) FROM basket_alerts WHERE user_id = $1 AND basket_id IS DISTINCT FROM $2::uuid "
                                   "AND (on_change OR size_delta IS NOT NULL OR drift_pts IS NOT NULL)", user_id, but))


def today_ist() -> date:
    return datetime.now(IST).date()

