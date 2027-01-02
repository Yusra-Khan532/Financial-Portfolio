"""The 16 automatic alerts (the pack's alert-rules.md, section 2), apart from company news (news.py) and the three Community posts (community.py).

Each function reads what it needs once for all members and gives the alerts to save; fire.save keeps each only once (its dedupe_key), so every run can look
again at the whole day. A figure FinLit does not have is never made up: that alert, or that part of a message, is left out.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Tuple

from ..auth.entitlements import has, plan_key
from ..capmove import jumped
from ..myreport.build import whole
from . import catalog, facts as figures, instruments, words
from .fire import Event, at_time, either, save
from .flag import MEMBER_SQL
from .instruments import Key, Mine
from .service import automatic, member_tier
from .text import IST, clock, crore, day, long_day, number, pct, updown

RESULT_SHOWN_DAYS = 5          # results filed longer ago than this are not news
LATE_FILING_DAYS = 60          # a shareholding filed after the day's message goes in the next weekly message
BIG_DEAL_LINES = 12
PLAN_NAME = {"mfetf": "Mutual Fund + ETF", "gold": "Gold", "platinum": "Platinum"}          # task #959: a plan no longer offered is not named, "your paid plan"


class Member(NamedTuple):
    id: Any
    tier: str
    key: str
    until: Optional[datetime]
    admin: bool
    auto: Dict[str, Dict[str, Any]]
    mine: Mine
    weekly_at: str

    def has(self, alert: str) -> Optional[Dict[str, Any]]:
        """The member's choices for this alert, when it is on and part of the plan."""
        a = self.auto[alert]
        return a if a["on"] and has(self.tier, catalog.tier(alert)) else None


async def members(conn: Any, now: datetime) -> List[Member]:
    rows = await conn.fetch("SELECT u.id, u.plan, u.plan_until, u.role, s.weekly_at FROM users u LEFT JOIN alert_settings s ON s.user_id = u.id "
                            f"WHERE u.status = 'active' AND u.email_verified_at IS NOT NULL AND {MEMBER_SQL} ORDER BY u.id")   # nosec B608 - a constant
    ids = [r["id"] for r in rows]
    auto, mine = await automatic(conn, ids), await instruments.mine(conn, ids)
    out = []
    for r in rows:
        key, tier = member_tier(r["plan"], r["plan_until"], r["role"], now)
        out.append(Member(r["id"], tier, key, r["plan_until"], r["role"] == "admin", auto[str(r["id"])], mine[str(r["id"])], r["weekly_at"] or "sat_0900"))
    return out


def wants(ms: Iterable[Member], alert: str) -> List[Tuple[Member, Dict[str, Any]]]:
    return [(m, c) for m in ms for c in [m.has(alert)] if c]


def followers(ms: Iterable[Member], alert: str, held_only: bool = False) -> Dict[str, List[Tuple[Member, Dict[str, Any]]]]:
    """{share: the members who get this alert about it}: one company in several lists is one alert."""
    out: Dict[str, List[Tuple[Member, Dict[str, Any]]]] = defaultdict(list)
    for m, c in wants(ms, alert):
        for s in (m.mine.held if held_only else m.mine.stocks):
            out[s].append((m, c))
    return out


async def names(conn: Any, keys: Iterable[Key]) -> Dict[Key, str]:
    return {k: v["name"] for k, v in (await instruments.find(conn, keys)).items()}


def _event(m: Member, c: Dict[str, Any], alert: str, title: str, body: str, dedupe: str, tpl: Optional[Tuple[str, List[str]]], **more: Any) -> Event:
    f = {**more.pop("facts", {}), **({"tpl": [tpl[0], tpl[1]]} if tpl else {})}
    return Event(m.id, alert, title, body, f"auto:{dedupe}", f, c["channel"], **more)


def _stock(sym: str) -> Dict[str, Any]:
    return {"kind": "stock", "code": sym, "link": f"/stocks/{sym}"}


# ------------------------------------------------------------------------------------------------------------------ every few minutes

def quarter_before(d: date) -> date:
    """The last day of the quarter that ended before a day."""
    first = date(d.year, (d.month - 1) // 3 * 3 + 1, 1)
    return first - timedelta(days=1)


def notice_days(frequency: str) -> int:
    return {"q1": 1, "q3": 3}[frequency]


async def results_dates(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> List[Event]:
    who = followers(ms, "results_date_concall")
    if not who:
        return []
    today = now.astimezone(IST).date()
    rows = await conn.fetch("SELECT symbol, min(item_date) AS d FROM feed_items WHERE kind = 'result' AND symbol = ANY($1::text[]) AND item_date > $2::date AND item_date <= $2::date + 3 GROUP BY symbol", list(who), today)
    calls = await conn.fetch("SELECT symbol, min(call_time) AS t, bool_or(call_time IS NULL) AS untimed FROM concall_docs WHERE symbol = ANY($1::text[]) AND call_date = $2 AND kind IN ('schedule', 'recording') GROUP BY symbol", list(who), today)
    name = await names(conn, [("stock", r["symbol"]) for r in either(rows, calls)])
    out = []
    for r in rows:
        s, d = r["symbol"], r["d"]
        n, q = name.get(("stock", s), s), words.quarter(quarter_before(d))
        for m, c in who[s]:
            if (d - today).days <= notice_days(c["frequency"]):
                out.append(_event(m, c, "results_date_concall", f"{n}: results on {long_day(d)}", f"The company has filed this date for its {q} results. FinLit shows the numbers once they are out.",
                                  f"results_date:{s}:{d}", ("finlit_results_reminder", [n, q, long_day(d)]), **_stock(s)))
    for r in calls:
        s, t = r["symbol"], r["t"]
        if t and at_time(today, t) <= now:                 # the call has begun
            continue
        n, when = name.get(("stock", s), s), clock(at_time(today, t)) if t else None
        for m, c in who[s]:
            out.append(_event(m, c, "results_date_concall", f"{n} concall today" + (f" at {when}" if when else ""), "The investor call. " + ("" if when else "Its time is in the company's notice. ")
                              + "The link is on the company's page in FinLit.", f"concall:{s}:{today}", ("finlit_concall_today", [n, when or "the time in the company's notice"]), **_stock(s)))
    return out


def _sum(v: Optional[float]) -> str:
    return crore(v) if v is not None else "not given"


def _growth(g: Optional[float], base_loss: bool) -> str:
    return updown(g) if g is not None else "after a loss" if base_loss else "with no figure to compare"


async def results_read(conn: Any, syms: List[str], now: datetime) -> Dict[str, Dict[str, Any]]:
    """{share: its newest quarter that has been read}: from the quick read of a results filing when that is ahead of the company's report."""
    out: Dict[Key, Dict[str, Any]] = {("stock", s): {} for s in syms}
    await figures._scores(conn, syms, out, now)
    got = {s: f for (_, s), f in out.items() if f.get("quarter") and (f.get("sales") is not None or f.get("profit") is not None)}
    for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, period_end, revenue, net_profit, sales_yoy, profit_yoy FROM quarter_light WHERE symbol = ANY($1::text[]) AND filled AND period_end IS NOT NULL "
                              "AND (revenue IS NOT NULL OR net_profit IS NOT NULL) ORDER BY symbol, period_end DESC, (statement = 'consolidated') DESC", syms):
        if r["symbol"] not in got or r["period_end"] > got[r["symbol"]]["quarter"]:
            got[r["symbol"]] = {"quarter": r["period_end"], "sales": r["revenue"], "profit": r["net_profit"], "sales_yoy": r["sales_yoy"], "profit_yoy": r["profit_yoy"]}
    return got


def results_deadline(q: date) -> date:
    """Results are due 45 days after a quarter's end, 60 after the year's last one."""
    return q + timedelta(days=60 if q.month == 3 else 45)


def _result_line(n: str, f: Dict[str, Any]) -> str:
    return f"{n}: sales {_growth(f.get('sales_yoy'), False)}, profit {_growth(f.get('profit_yoy'), True)}"


async def results_out(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> List[Event]:
    who = followers(ms, "results_out")
    if not who:
        return []
    today = now.astimezone(IST).date()
    filed = {r["symbol"]: r["d"] for r in await conn.fetch("SELECT symbol, max(item_date) AS d FROM feed_items WHERE kind = 'result' AND symbol = ANY($1::text[]) AND item_date <= $2::date AND item_date > $2::date - 75 GROUP BY symbol",
                                                           list(who), today)}
    if not filed:
        return []
    read = await results_read(conn, list(filed), now)
    done = {s: f for s, f in read.items() if f["quarter"] == quarter_before(filed[s])}              # the numbers of this filing, not of the one before it
    name = await names(conn, [("stock", s) for s in done])
    out: List[Event] = []
    for s, f in done.items():
        if (today - filed[s]).days > RESULT_SHOWN_DAYS:
            continue
        n, q = name.get(("stock", s), s), words.quarter(f["quarter"])
        sg, pg = _growth(f.get("sales_yoy"), False), _growth(f.get("profit_yoy"), True)
        for m, c in who[s]:
            if c["frequency"] == "q":
                out.append(_event(m, c, "results_out", f"{n}: {q} results are out", f"Sales {_sum(f.get('sales'))}, {sg} from last year. Profit {_sum(f.get('profit'))}, {pg} from last year.", f"results_out:{s}:{f['quarter']}",
                                  ("finlit_results_out", [n, q, _sum(f.get("sales")), sg, _sum(f.get("profit")), pg]), **_stock(s)))
    # one summary: when all the member's companies have reported, or the day after the last day to file, whichever is first
    q = quarter_before(today)
    end = results_deadline(q)
    for m, c in wants(ms, "results_out"):
        mine = m.mine.stocks
        got = [s for s in mine if s in done and done[s]["quarter"] == q]
        if c["frequency"] != "qs" or not got:
            continue
        last = max(filed[s] for s in got)
        if (len(got) == len(mine) and (today - last).days <= RESULT_SHOWN_DAYS) or 0 < (today - end).days <= RESULT_SHOWN_DAYS:
            lines = [_result_line(name.get(("stock", s), s), done[s]) for s in got]
            rest = len(mine) - len(got)
            title = f"{words.quarter(q)} results: {len(got)} of your {len(mine)} companies"
            out.append(_event(m, c, "results_out", title, f"{words.listed(lines)}." + (f" {rest} not filed or not read yet." if rest else ""), f"results_summary:{q}",
                              ("finlit_ready_alert", [f"{len(got)} of your companies", f"{words.quarter(q)} results are out", words.listed(lines), day(today)]), facts={"lines": lines}, link="/results"))
    return out


def action_words(a: Dict[str, Any]) -> Optional[str]:
    """"final dividend of ₹5 per share", "bonus of 1 free share for every 2 held": what the company gives, or None when it cannot be said for certain."""
    k, amount, ratio = a.get("type"), a.get("amount"), str(a.get("ratio") or "")
    if k and k.endswith("dividend"):
        return f"{k.replace('_', ' ')} of ₹{number(amount)} per share" if amount else k.replace("_", " ")
    n = [x for x in ratio.replace("/", ":").split(":") if x.strip().replace(".", "", 1).isdigit()]
    if k == "bonus":
        return f"bonus issue ({n[0].strip()}:{n[1].strip()})" if len(n) == 2 else "bonus issue"
    return {"split": "share split", "buyback": "buyback"}.get(k or "")


async def corporate_actions(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> List[Event]:
    who = followers(ms, "corporate_actions")
    if not who:
        return []
    today = now.astimezone(IST).date()
    syms = list(who)
    rows = await conn.fetch("SELECT DISTINCT ON (symbol) symbol, jsonb_path_query_array(body::jsonb, '$.actions[*] ? (@.date >= $a && @.date <= $b)', jsonb_build_object('a', $2::text, 'b', $3::text)) AS acts "
                            "FROM snapshots WHERE section = 'events' AND symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC", syms, today.isoformat(), (today + timedelta(days=60)).isoformat())
    filed = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM discovery_signals WHERE event = 'payout' AND symbol = ANY($1::text[]) AND item_date >= $2::date - 1", syms, today)}
    acts = [(r["symbol"], a) for r in rows for a in json.loads(r["acts"]) if a.get("type") in ("bonus", "split", "buyback") or str(a.get("type")).endswith("dividend")]
    name = await names(conn, [("stock", s) for s, _ in acts])
    out = []
    for s, a in acts:
        ex, n, what = date.fromisoformat(a["date"]), name.get(("stock", s), s), action_words(a)
        if not what or ex <= today:
            continue
        for m, c in who[s]:
            early = c["frequency"] == "ann"
            if (early and s in filed) or (not early and (ex - today).days == 1):
                out.append(_event(m, c, "corporate_actions", f"{n}: ex-date of its {what} is {long_day(ex)}", "From that day a buyer no longer gets it.", f"action:{s}:{a['type']}:{ex}:{c['frequency']}",
                                  ("finlit_corporate_action", [n, what, long_day(ex)]), **_stock(s)))
    return out


async def plan_expiring(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> List[Event]:
    """7 days and 1 day before the plan ends. It is always on and does not count towards the month's messages."""
    out = []
    for m in ms:
        if not m.until or m.admin or m.key == "free" or m.until <= now:
            continue
        end = m.until.astimezone(IST).date()
        left = (end - now.astimezone(IST).date()).days
        step = 7 if 5 <= left <= 7 else 1 if 0 <= left <= 1 else None
        if step is None:
            continue
        plan = PLAN_NAME.get(plan_key(m.key), "paid")
        when = {0: "today", 1: "tomorrow"}.get(left, f"in {left} days")
        out.append(_event(m, m.auto["plan_expiring"], "plan_expiring", f"Your {plan} plan ends {when}", f"It ends on {long_day(end)}. After that, alerts above the Free limit will be paused. Nothing is deleted.", f"plan:{end}:{step}",
                          ("finlit_plan_expiring", [plan, long_day(end)]), link="/plans", counts=False))
    return out


OWNER_WORDS = {"promoters": "promoter share", "fii": "FII share", "dii": "DII share", "pledge": "pledged promoter shares"}


def owner_changes(f: Dict[str, Any], q: date) -> List[Tuple[float, str]]:
    """[(size in points, "FII share up from 14.2% to 15.6%")] of one filing, the largest first."""
    out = []
    for k, w in OWNER_WORDS.items():
        b, a = f.get(k), f.get(k + "_was")
        of = f.get("pledge_of") if k == "pledge" else f.get("holders_of")
        if a is not None and b is not None and of == q and round(abs(b - a), 2) >= 0.01:
            out.append((abs(b - a), f"{w} {'up' if b > a else 'down'} from {pct(a, 2)} to {pct(b, 2)}"))
    return sorted(out, reverse=True)


async def owners_of(conn: Any, syms: List[str], q: date) -> Dict[str, List[Tuple[float, str]]]:
    out: Dict[Key, Dict[str, Any]] = {("stock", s): {} for s in syms}
    for i in range(0, len(syms), figures.CHUNK):
        part = syms[i:i + figures.CHUNK]
        await figures._owners(conn, part, out)
        await figures._filings(conn, part, out, False)
    got = {s: owner_changes(f, q) for (_, s), f in out.items()}
    return {s: c for s, c in got.items() if c}


async def shareholding(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> Tuple[List[Event], List[Dict[str, Any]]]:
    """(the quarter's one message, on the days in the settings; late filings, for the weekly message)."""
    today = now.astimezone(IST).date()
    sent = [d for x in opts["shareholding_days"] for y in (today.year - 1, today.year) for d in [_month_day(y, x)] if d and 0 <= (today - d).days <= LATE_FILING_DAYS]
    who = followers(ms, "shareholding_change")
    if not sent or not who or now.astimezone(IST).hour < 9:
        return [], []
    on = max(sent)
    q = quarter_before(on)
    found = await owners_of(conn, list(who), q)
    name = await names(conn, [("stock", s) for s in found])
    told = {str(r["user_id"]): set(json.loads(r["facts"]).get("syms") or []) for r in await conn.fetch("SELECT user_id, facts FROM alert_events WHERE dedupe_key = $1", f"auto:shareholding:{q}")}
    out: List[Event] = []
    late: List[Dict[str, Any]] = []
    for m, c in wants(ms, "shareholding_change"):
        got = sorted((s for s in m.mine.stocks if s in found), key=lambda s: -found[s][0][0])
        lines = {s: f"{name.get(('stock', s), s)}: {', '.join(t for _, t in found[s])}" for s in got}
        if str(m.id) in told:
            late += [{"user": m.id, "alert": "shareholding_change", "kind": "stock", "code": s, "line": lines[s], "channel": c["channel"], "dedupe": f"auto:shareholding:{q}:{s}"} for s in got if s not in told[str(m.id)]]
        elif got and (today - on).days <= 3:
            quarter = f"the {words.MONTHS[q.month - 1]} quarter"
            main = [f"{name.get(('stock', s), s)}: {found[s][0][1]}" for s in got]
            out.append(_event(m, c, "shareholding_change", f"Shareholding for {quarter}: {len(got)} of your companies changed", f"{words.listed(main)}.", f"shareholding:{q}",
                              ("finlit_shareholding", [quarter, str(len(got)), words.listed(main)]), facts={"lines": list(lines.values()), "syms": got}, link="/holdings"))
    return out, late


def _month_day(year: int, mmdd: str) -> Optional[date]:
    try:
        return date(year, int(mmdd[:2]), int(mmdd[3:]))
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------------------------ every evening

def fundamental_band(v: float) -> str:
    from ..myreport.build import band
    return band(v)


def prism_lines(now: Any, was: Any) -> List[str]:
    """What changed its band, in the words of the company page."""
    from ..technical_wording import rating_word
    out = []
    a, b = was["p_fundamental"], now["p_fundamental"]
    if a is not None and b is not None and was["model_version"] == now["model_version"] and fundamental_band(a) != fundamental_band(b):
        out.append(f"Fundamental score {whole(a)} to {whole(b)}, from {fundamental_band(a)} to {fundamental_band(b)}")
    for k, w in (("st_score", "Short-term trend score"), ("lt_score", "Long-term trend score")):
        a, b = was[k], now[k]
        if a is not None and b is not None and rating_word(None, a) != rating_word(None, b):
            out.append(f"{w} {a:+.0f} to {b:+.0f}, from {rating_word(None, a)} to {rating_word(None, b)}")
    return out


async def prism_changes(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> List[Event]:
    who = followers(ms, "prism_score_change")
    if not who:
        return []
    today = now.astimezone(IST).date()
    days: Dict[str, List[Any]] = defaultdict(list)
    for r in await conn.fetch("""SELECT * FROM (SELECT h.symbol, h.day, h.model_version, h.p_fundamental, h.st_score, h.lt_score, row_number() OVER (PARTITION BY h.symbol ORDER BY h.day DESC) AS n FROM prism_history h
            JOIN (SELECT symbol, CASE WHEN bool_or(statement = 'consolidated') THEN 'consolidated' ELSE 'standalone' END AS s FROM prism_reports WHERE symbol = ANY($1::text[]) GROUP BY symbol) b
              ON b.symbol = h.symbol AND b.s = h.statement WHERE h.day > $2::date - 15) x WHERE n <= 2 ORDER BY symbol, day DESC""", list(who), today):
        days[r["symbol"]].append(r)
    changed = {s: (r[0]["day"], prism_lines(r[0], r[1])) for s, r in days.items() if len(r) == 2 and (today - r[0]["day"]).days <= 1}
    changed = {s: v for s, v in changed.items() if v[1]}
    name = await names(conn, [("stock", s) for s in changed])
    return [_event(m, c, "prism_score_change", f"{name.get(('stock', s), s)}: Prism score changed", ". ".join(lines) + ".", f"prism:{s}:{d}", None, **_stock(s)) for s, (d, lines) in changed.items() for m, c in who[s]]


# ------------------------------------------------------------------------------------------------------------------ the weekly and the monthly message

SLOTS = {"fri_1900": (4, 19), "sat_0900": (5, 9), "sun_1800": (6, 18)}
SLOT_OPEN_HOURS = 12          # a run that is late (a restart) still sends; the message of a slot that is longer ago is not sent


def slot_of(weekly_at: str, now: datetime) -> Optional[datetime]:
    """The moment of this week's message, when it has come and is not long past."""
    t, (wd, hour) = now.astimezone(IST), SLOTS[weekly_at]
    at = at_time(t.date() - timedelta(days=(t.weekday() - wd) % 7), f"{hour:02d}:00")
    return at if timedelta(0) <= t - at < timedelta(hours=SLOT_OPEN_HOURS) else None


async def big_deals(conn: Any, syms: List[str], frm: datetime, to: datetime) -> Dict[str, List[str]]:
    """{share: ["Block deal in Sahyadri Power: 12,00,000 shares, 0.6% of the company, on 21 December"]} of the deals that came in between two moments. A deal is
    published as what was bought and what was sold: the larger of the two is the day's figure, and a block that is also in the bulk list is one deal."""
    rows = await conn.fetch("SELECT d.symbol, d.kind, d.day, greatest(sum(d.qty) FILTER (WHERE d.side = 'buy'), sum(d.qty) FILTER (WHERE d.side = 'sell')) AS qty, max(s.shares) AS shares "
                            "FROM market_deals d LEFT JOIN (SELECT DISTINCT ON (symbol) symbol, market_cap * 1e7 / nullif(price, 0) AS shares FROM scores WHERE symbol = ANY($1::text[]) AND market_cap > 0 "
                            "ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC) s USING (symbol) WHERE d.symbol = ANY($1::text[]) AND d.kind IN ('bulk', 'block') AND NOT (d.kind = 'bulk' AND d.also_block) "
                            "AND d.fetched_at > $2 AND d.fetched_at <= $3 AND d.day >= $2::date - 7 GROUP BY d.symbol, d.kind, d.day ORDER BY d.day DESC, d.symbol", syms, frm, to)
    name = await names(conn, [("stock", r["symbol"]) for r in rows])
    out: Dict[str, List[str]] = defaultdict(list)
    for r in rows:
        share = float(r["qty"]) / float(r["shares"]) * 100 if r["shares"] and r["qty"] else None
        of = f", {pct(share, 2 if share < 0.1 else 1)} of the company" if share and 0.005 <= share <= 100 else ""
        out[r["symbol"]].append(f"{r['kind'].capitalize()} deal in {name.get(('stock', r['symbol']), r['symbol'])}: {number(r['qty'], 0)} shares{of}, on {day(r['day'])}")
    return dict(out)


async def fund_score_changes(conn: Any, codes: List[str], frm: date, to: date, span: int) -> Dict[str, str]:
    """{fund: "Deccan Midcap Fund score 71 to 62"}: the newest whole-number score against the one at the start of the time."""
    rows = await conn.fetch("SELECT code, array_agg(final ORDER BY week DESC) AS f, array_agg(run_date ORDER BY week DESC) AS d FROM mf_score_history WHERE code = ANY($1::int[]) AND final IS NOT NULL "
                            "AND run_date > $2::date - $4::int AND run_date <= $3::date GROUP BY code", [int(c) for c in codes if c.isdigit()], frm, to, span)
    got = {}
    for r in rows:
        old = [f for f, d in zip(r["f"], r["d"]) if d <= frm]
        if old and r["d"][0] > frm and whole(r["f"][0]) != whole(old[0]):
            got[str(r["code"])] = (whole(old[0]), whole(r["f"][0]))
    name = await names(conn, [("fund", c) for c in got])
    return {c: f"{name.get(('fund', c), c)} score {a} to {b}" for c, (a, b) in got.items()}


class Moves(NamedTuple):
    """What the names did from one day to another: {name: closing price at the start, at the end}."""
    at: Dict[Key, Tuple[float, float]]
    start: date


async def moves(conn: Any, keys: Iterable[Key], start: date, end: date) -> Moves:
    """A name that was split in between, or has no price near one of the two days, is left out."""
    from ..mf import unpack_series
    keys, at = set(keys), {}
    of = lambda kind: sorted(c for k, c in keys if k == kind)   # noqa: E731
    syms = of("stock")

    def put(key: Key, days: List[date], prices: List[float]) -> None:
        rows = [(d, p) for d, p in zip(days, prices) if p and start - timedelta(days=10) <= d <= end]
        before = [p for d, p in rows if d <= start]
        if before and rows[-1][0] > start and (end - rows[-1][0]).days <= 7 and not any(jumped(a[1], b[1]) for a, b in zip(rows, rows[1:])):
            at[key] = (before[-1], rows[-1][1])

    for i in range(0, len(syms), figures.CHUNK):
        for r in await conn.fetch("SELECT symbol, array_agg(day ORDER BY day) AS d, array_agg(close ORDER BY day) AS c FROM daily_candles WHERE symbol = ANY($1::text[]) AND day >= $2::date - 10 AND day <= $3::date GROUP BY symbol",
                                  syms[i:i + figures.CHUNK], start, end):
            put(("stock", r["symbol"]), r["d"], r["c"])
    for r in await conn.fetch("SELECT symbol, dates[greatest(1, cardinality(dates) - 59):] AS d, closes[greatest(1, cardinality(closes) - 59):] AS c FROM etf_history WHERE symbol = ANY($1::text[])", of("etf")):
        put(("etf", r["symbol"]), r["d"], r["c"])
    codes = [int(c) for c in of("fund") if c.isdigit()]
    for i in range(0, len(codes), figures.CHUNK):
        for r in await conn.fetch("SELECT code, d0, blob FROM mf_history WHERE code = ANY($1::int[])", codes[i:i + figures.CHUNK]):
            days, navs = unpack_series(bytes(r["blob"]), r["d0"].toordinal())
            put(("fund", str(r["code"])), [date.fromordinal(x) for x in days[-60:]], list(navs[-60:]))
    return Moves(at, start)


async def held_units(conn: Any, users: List[Any], start: date) -> Dict[str, Dict[Key, float]]:
    """{member: {name: units held from the start of the time until now}}: what was bought later is not in the figure."""
    from ..myreport.against import day_of, walk
    out: Dict[str, Dict[Key, float]] = {str(u): {} for u in users}
    for r in await conn.fetch("SELECT user_id, portfolio FROM user_state WHERE user_id = ANY($1::uuid[])", users):
        lots, _ = walk(instruments.portfolio_rows(r["portfolio"]))
        for sym, ls in lots.items():
            n = sum(x["qty"] for x in ls if (day_of(x["date"]) or start) <= start)
            if n > 0:
                out[str(r["user_id"])][("stock", sym)] = n
    for r in await conn.fetch("SELECT user_id, symbol, qty FROM etf_holdings WHERE user_id = ANY($1::uuid[]) AND qty > 0 AND created_at::date <= $2", users, start):
        k = ("etf", r["symbol"])
        out[str(r["user_id"])][k] = out[str(r["user_id"])].get(k, 0.0) + float(r["qty"])
    for r in await conn.fetch("SELECT h.user_id, h.code, sum(CASE WHEN l.side = 'sell' THEN -l.units WHEN l.bought_on IS NULL OR l.bought_on <= $2 THEN l.units ELSE 0 END) AS n FROM mf_holdings h "
                              "JOIN mf_holding_lots l ON l.holding_id = h.id WHERE h.user_id = ANY($1::uuid[]) GROUP BY h.user_id, h.code", users, start):
        if r["n"] and r["n"] > 0:
            out[str(r["user_id"])][("fund", str(r["code"]))] = float(r["n"])
    return out


def change_of(units: Dict[Key, float], mv: Moves, kinds: Tuple[str, ...]) -> Optional[float]:
    a = sum(n * mv.at[k][0] for k, n in units.items() if k[0] in kinds and k in mv.at)
    b = sum(n * mv.at[k][1] for k, n in units.items() if k[0] in kinds and k in mv.at)
    return (b / a - 1) * 100 if a else None


def digest_words(m: Member, units: Dict[Key, float], mv: Moves) -> Tuple[str, str, str]:
    """(text, stocks, funds): "Stocks up 1.2%, funds up 0.8%." """
    def one(kinds: Tuple[str, ...], held: bool) -> str:
        if not held:
            return "none held"
        c = change_of(units, mv, kinds)
        return f"{'up' if c >= 0 else 'down'} {pct(c)}" if c is not None else "no figure yet"
    s, f = one(("stock",), bool(m.mine.held)), one(("fund", "etf"), bool(m.mine.funds or m.mine.etfs))
    return f"Stocks {s}, funds {f}", s, f


async def falling_behind(conn: Any, codes: List[str], today: date) -> Dict[str, str]:
    """Funds whose 1-year return is below their category's average, from the last run of the funds' figures."""
    rows = await conn.fetch("SELECT x_code, x_ex1y FROM mf_screen WHERE x_code = ANY($1::int[]) AND x_ex1y < 0 AND x_run > $2::date - 10", [int(c) for c in codes if c.isdigit()], today)
    name = await names(conn, [("fund", str(r["x_code"])) for r in rows])
    return {str(r["x_code"]): f"{name.get(('fund', str(r['x_code'])), r['x_code'])}: 1-year return {words._pp(r['x_ex1y'])} below its category's average" for r in rows if round(r["x_ex1y"], 2) < 0}


async def overlaps(conn: Any, ms: List[Member], least: float) -> Dict[str, List[str]]:
    """{member: ["A and B: 46% the same"]}: two plans of one fund are not a pair."""
    from ..mfflags.calc import overlap
    codes = sorted({int(c) for m in ms for c in m.mine.funds if c.isdigit()})
    fam = {str(r["code"]): r["family"] for r in await conn.fetch("SELECT code, family FROM mf_schemes WHERE code = ANY($1::int[]) AND family IS NOT NULL", codes)}
    weights: Dict[str, Dict[str, float]] = defaultdict(dict)
    for r in await conn.fetch("SELECT fkey, isin, pct FROM mf_screen_hold WHERE fkey = ANY($1::text[])", sorted(set(fam.values()))):
        weights[r["fkey"]][r["isin"]] = r["pct"]
    name = await names(conn, [("fund", c) for c in fam])
    known: Dict[Tuple[str, str], float] = {}
    out: Dict[str, List[str]] = {}
    for m in ms:
        by = {fam[c]: c for c in m.mine.funds if c in fam and weights.get(fam[c])}
        fs, got = sorted(by), []
        for i, a in enumerate(fs):
            for b in fs[i + 1:]:
                if (a, b) not in known:
                    known[(a, b)] = overlap(weights[a], weights[b])
                if known[(a, b)] >= least:
                    got.append((known[(a, b)], f"{name.get(('fund', by[a]), by[a])} and {name.get(('fund', by[b]), by[b])} hold {pct(known[(a, b)], 0)} the same by weight"))
        if got:
            out[str(m.id)] = [t for _, t in sorted(got, reverse=True)]
    return out


def _n(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


class Part(NamedTuple):
    what: str                 # "deals", "scores", "digest", "behind", "overlap", "ready"
    channel: str
    lines: List[str]


# the alert that a joined message is shown under (its sign, and what "Edit" opens): that of its first part
SHOWN_AS = {"deals": "big_deals", "scores": "fund_score_change", "digest": "portfolio_digest", "behind": "fund_falling_behind", "overlap": "fund_overlap"}


def joined(title: str, parts: List[Part], dedupe: str, m: Member, tpl: Any, link: str) -> Optional[Event]:
    """One message: everything is on the dashboard, and WhatsApp names only what the member asked for on WhatsApp."""
    parts = [p for p in parts if p.lines]
    if not parts:
        return None
    lines = [x for p in parts for x in p.lines]
    wa = [p for p in parts if p.channel == "whatsapp"]
    f: Dict[str, Any] = {"lines": lines if len(lines) > 1 else []}
    if wa:
        f["tpl"] = tpl(wa)
    return Event(m.id, SHOWN_AS.get(parts[0].what, "weekly_message"), title, words.listed([x.rstrip(".") + "." for x in lines]).replace(".,", "."), f"auto:{dedupe}", f, "whatsapp" if wa else "dashboard", link=link)


def _lines(parts: List[Part], what: str) -> List[str]:
    return [x for p in parts if p.what == what for x in p.lines]


def _short(lines: List[str]) -> str:
    """Lines inside one sentence of a template: no full stops, commas of a line stay."""
    return words.listed([x.rstrip(".") for x in lines])


async def weekly_messages(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> int:
    """The weekly message of every member whose time has come. No change, no message."""
    sent = 0
    for at in SLOTS:
        slot = slot_of(at, now)
        who = [m for m in ms if m.weekly_at == at] if slot else []
        if not who:
            continue
        key = f"auto:weekly:{slot.date()}"
        had = {r["user_id"] for r in await conn.fetch("SELECT user_id FROM alert_events WHERE dedupe_key = $1", key)}
        who = [m for m in who if m.id not in had]
        frm = slot - timedelta(days=7)
        want = {a: [(m, c) for m, c in wants(who, a) if c["frequency"] == "w"] for a in ("big_deals", "fund_score_change", "portfolio_digest")}
        deals = await big_deals(conn, sorted({s for m, _ in want["big_deals"] for s in m.mine.held}), frm, slot) if want["big_deals"] else {}
        scores = await fund_score_changes(conn, sorted({f for m, _ in want["fund_score_change"] for f in m.mine.funds}), frm.date(), slot.date(), 15) if want["fund_score_change"] else {}
        dig = {str(m.id) for m, _ in want["portfolio_digest"] if m.mine.any_held}
        units = await held_units(conn, [m.id for m in who if str(m.id) in dig], frm.date()) if dig else {}
        mv = await moves(conn, {k for u in units.values() for k in u}, frm.date(), slot.date()) if units else Moves({}, frm.date())
        waiting: Dict[Any, List[Any]] = defaultdict(list)
        for r in await conn.fetch("SELECT id, user_id, line, channel FROM alert_weekly WHERE sent_at IS NULL AND created_at <= $1 AND user_id = ANY($2::uuid[]) ORDER BY id", slot, [m.id for m in who]):
            waiting[r["user_id"]].append(r)
        out: List[Event] = []
        for m in who:
            d, s, g = (m.auto[a] for a in ("big_deals", "fund_score_change", "portfolio_digest"))
            on = {a: m.has(a) is not None and m.auto[a]["frequency"] == "w" for a in want}
            parts = [Part("deals", d["channel"], [x for h in m.mine.held for x in deals.get(h, [])] if on["big_deals"] else []),
                     Part("scores", s["channel"], [scores[f] for f in m.mine.funds if f in scores] if on["fund_score_change"] else []),
                     Part("digest", g["channel"], [digest_words(m, units.get(str(m.id), {}), mv)[0]] if str(m.id) in dig else [])]
            for ch in ("whatsapp", "dashboard"):
                parts.append(Part("ready", ch, [r["line"] for r in waiting[m.id] if r["channel"] == ch]))
            nd, ns, nr = (len(_lines(parts, w)) for w in ("deals", "scores", "ready"))
            bits = [t for n, t in ((nd, _n(nd, "big deal", "big deals")), (ns, _n(ns, "fund score changed", "fund scores changed")), (nr, _n(nr, "other alert", "other alerts"))) if n]
            e = joined("Your week: " + (", ".join(bits) if bits else "how your portfolio moved"), parts, key[5:], m,
                       lambda wa: ["finlit_weekly", [str(len(_lines(wa, "deals"))), str(len(_lines(wa, "scores"))), _short([x for p in wa for x in p.lines])]], "/alerts/sent")
            if e:
                out.append(e)
        async with conn.transaction():
            sent += len(await save(conn, out, now, opts))
            done = [r["id"] for m in who for r in waiting[m.id]]
            if done:
                await conn.execute("UPDATE alert_weekly w SET sent_at = $2, event_id = e.id FROM alert_events e WHERE w.id = ANY($1::bigint[]) AND e.user_id = w.user_id AND e.dedupe_key = $3", done, now, key)
    return sent


def month_before(today: date) -> Tuple[date, date]:
    """The last day of the month before last, and of last month: the start and the end of the digest's month."""
    end = today.replace(day=1) - timedelta(days=1)
    return end.replace(day=1) - timedelta(days=1), end


async def monthly_messages(conn: Any, ms: List[Member], now: datetime, opts: Dict[str, Any]) -> int:
    """The monthly message, on the 1st from 9 am."""
    t = now.astimezone(IST)
    if t.day != 1 or t.hour < 9:
        return 0
    start, end = month_before(t.date())
    key = f"auto:monthly:{end:%Y-%m}"
    had = {r["user_id"] for r in await conn.fetch("SELECT user_id FROM alert_events WHERE dedupe_key = $1", key)}
    who = [m for m in ms if m.id not in had]
    of = {a: [m for m, c in wants(who, a) if c["frequency"] == "m"] for a in ("big_deals", "fund_score_change", "portfolio_digest", "fund_falling_behind", "fund_overlap")}
    first, last = at_time(start + timedelta(days=1), "00:00"), at_time(end + timedelta(days=1), "00:00")
    deals = await big_deals(conn, sorted({s for m in of["big_deals"] for s in m.mine.held}), first, last) if of["big_deals"] else {}
    scores = await fund_score_changes(conn, sorted({f for m in of["fund_score_change"] for f in m.mine.funds}), start, end, 15) if of["fund_score_change"] else {}
    behind = await falling_behind(conn, sorted({f for m in of["fund_falling_behind"] for f in m.mine.funds}), t.date()) if of["fund_falling_behind"] else {}
    same = await overlaps(conn, of["fund_overlap"], opts["fund_overlap_pct"]) if of["fund_overlap"] else {}
    dig = [m for m in of["portfolio_digest"] if m.mine.any_held]
    units = await held_units(conn, [m.id for m in dig], start) if dig else {}
    mv = await moves(conn, {k for u in units.values() for k in u}, start, end) if units else Moves({}, start)
    name = words.MONTHS[end.month - 1]
    inside = {a: {m.id for m in xs} for a, xs in of.items()}
    out: List[Event] = []
    for m in who:
        a = m.auto
        text, s, f = digest_words(m, units.get(str(m.id), {}), mv) if m.id in inside["portfolio_digest"] and m.mine.any_held else ("", "not asked for", "not asked for")
        parts = [Part("digest", a["portfolio_digest"]["channel"], [text] if text else []),
                 Part("behind", a["fund_falling_behind"]["channel"], [behind[x] for x in m.mine.funds if x in behind] if m.id in inside["fund_falling_behind"] else []),
                 Part("overlap", a["fund_overlap"]["channel"], same.get(str(m.id), [])),
                 Part("deals", a["big_deals"]["channel"], [x for h in m.mine.held for x in deals.get(h, [])] if m.id in inside["big_deals"] else []),
                 Part("scores", a["fund_score_change"]["channel"], [scores[x] for x in m.mine.funds if x in scores] if m.id in inside["fund_score_change"] else [])]

        def tpl(wa: List[Part], s: str = s, f: str = f) -> List[Any]:
            has_digest = any(p.what == "digest" for p in wa)
            late = [x.split(": 1-year return")[0] for x in _lines(wa, "behind")]
            return ["finlit_monthly", [name, s if has_digest else "see FinLit", f if has_digest else "see FinLit", words.listed(late) if late else "none", str(len(_lines(wa, "overlap")))]]
        e = joined(f"Your {name} digest", parts, key[5:], m, tpl, "/portfolio")
        if e:
            out.append(e)
    return len(await save(conn, out, now, opts))
