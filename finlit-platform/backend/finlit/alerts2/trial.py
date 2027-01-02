"""The trial run (the pack's prompt 3): what would have fired on the last trading days, by member and week. `python -m finlit.worker alerts2 trial --days 30`.

It is the real check (fire.check) over the stored daily prices, inside one database transaction that is undone at the end: no alert, no message, no change
stays. With --sample every member with a list gets, for the trial only, the same four alerts on "All my stocks", so the numbers can be looked at before
anybody has set an alert. Only alerts on prices are tried: FinLit does not keep what each score and filing looked like on every past day.

A day is looked at four times: at the open, at the day's low and high (in the order the close suggests), and at the close. The real run looks every 5 minutes,
so it can also see a level crossed twice in one day; the trial cannot.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Dict, List

from ..capmove import jumped
from . import facts as figures, fire, options
from .auto import at_time
from .flag import anyone

SAMPLE = (("price_move_day", 5, "day"), ("high_52w", None, "day"), ("low_52w", None, "day"), ("dma_50_cross", None, "now"))


class _NoRedis:
    """Past days are never written over today's figures."""
    async def hmget(self, *_a: Any) -> Any:
        raise RuntimeError("no cache in a trial")
    hset = expire = hmget


def four_looks(o: float, h: float, low: float, c: float) -> List[float]:
    return [o, low, h, c] if c >= o else [o, h, low, c]


async def run(conn: Any, now: datetime, days: int = 30, sample: bool = False) -> Dict[str, Any]:
    tx = conn.transaction()
    await tx.start()
    try:
        return await _run(conn, now, days, sample)
    finally:
        await tx.rollback()


async def _run(conn: Any, now: datetime, days: int, sample: bool) -> Dict[str, Any]:
    d, sessions = figures.last_session(now), []          # type: date, List[date]
    while len(sessions) < days:
        if figures.trading_day(d):
            sessions.append(d)
        d -= timedelta(days=1)
    sessions.reverse()
    start = at_time(sessions[0], "08:00")
    if sample:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'alerts_v2'")
        await conn.execute("DELETE FROM alert_rules")
        await conn.executemany("INSERT INTO alert_rules (user_id, target, alert, value, frequency, channel, created_at) SELECT user_id, 'all_stocks', $1, $2, $3, 'whatsapp', $4 FROM user_state", [(*s, start) for s in SAMPLE])
    elif not await anyone(conn):
        return {"status": "off"}
    await conn.execute("UPDATE alert_rules SET created_at = least(created_at, $1)", start)
    await conn.execute("DELETE FROM alert_rule_state")
    opts = await options.read(conn)
    seen = await conn.fetchval("SELECT coalesce(max(id), 0) FROM alert_events")
    queued = await conn.fetchval("SELECT coalesce(max(id), 0) FROM alert_messages")
    todo, keys = await fire.prepare(conn, "market_hours", now)
    night, late = await fire.prepare(conn, "evening", now)
    night = [(r, k) for r, k in night if r["alert"] in figures.PRICES]
    syms = sorted({c for k, c in keys if k == "stock"})
    bars: Dict[date, Dict[str, Any]] = defaultdict(dict)
    prev: Dict[str, float] = {}
    for r in await conn.fetch("SELECT symbol, day, coalesce(open, close) AS o, coalesce(high, close) AS h, coalesce(low, close) AS l, close AS c, volume AS v FROM daily_candles WHERE symbol = ANY($1::text[]) "
                              "AND day >= $2::date - 10 AND day <= $3 ORDER BY day", syms, sessions[0], sessions[-1]):
        if r["symbol"] in prev:
            bars[r["day"]][r["symbol"]] = (r["o"], r["h"], r["l"], r["c"], r["v"], prev[r["symbol"]])
        prev[r["symbol"]] = r["c"]
    for day in sessions:
        base = await figures.base(conn, _NoRedis(), [("stock", s) for s in bars[day]], day)
        high: Dict[str, float] = {}
        low: Dict[str, float] = {}
        for look, hm in enumerate(("09:20", "11:00", "13:00", "15:40")):
            at, got = at_time(day, hm), {}
            for s, (o, h, lo, c, v, before) in bars[day].items():
                p = four_looks(o, h, lo, c)[look]
                high[s], low[s] = max(high.get(s, p), p), min(low.get(s, p), p)
                b = base.get(("stock", s)) or {}
                got[("stock", s)] = {"price": p, "prev": before, "high": high[s], "low": low[s], "volume": float(v) if v and look == 3 else None, "upper": None, "lower": None, "at": at, "band": False,
                                     "high52": b.get("high52"), "low52": b.get("low52"), "volume20": b.get("volume20"), "split": bool(b.get("action")) or jumped(before, p)}
            await fire.check(conn, todo, got, at, opts)
        if night:
            at = at_time(day, "20:15")
            await fire.check(conn, night, await figures.evening(conn, late, {r["alert"] for r, _ in night}, at), at, opts)
    week: Dict[str, Counter] = defaultdict(Counter)
    kinds: Counter = Counter()
    for r in await conn.fetch("SELECT user_id, alert, created_at FROM alert_events WHERE id > $1", seen):
        week[f"{r['created_at'].date().isocalendar()[0]}-W{r['created_at'].date().isocalendar()[1]:02d}"][str(r["user_id"])] += 1
        kinds[r["alert"]] += 1
    msgs: Dict[str, Counter] = defaultdict(Counter)
    for r in await conn.fetch("SELECT user_id, created_at FROM alert_messages WHERE id > $1", queued):
        msgs[f"{r['created_at'].date().isocalendar()[0]}-W{r['created_at'].date().isocalendar()[1]:02d}"][str(r["user_id"])] += 1
    users = len({str(r["user_id"]) for r, _ in [*todo, *night]})

    def line(c: Counter) -> Dict[str, Any]:
        v = sorted(c.values())
        return {"all": sum(v), "a_member": round(sum(v) / users, 1) if users else 0, "most": v[-1] if v else 0}
    return {"status": "ok", "from": sessions[0].isoformat(), "to": sessions[-1].isoformat(), "members": users, "names": len(syms), "by_alert": dict(kinds.most_common()),
            "weeks": {w: {"alerts": line(week[w]), "whatsapp_messages": line(msgs[w])} for w in sorted(set(week) | set(msgs))}, "kept": "nothing: the trial was undone"}
