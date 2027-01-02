"""Task #497: the mutual fund AUM watch. A red dot when a fund's AUM moved far more than its own history and its similar funds explain.

Data: AMFI's fund-performance list gives every scheme's "Daily AUM" (rupees crore) for any day asked, back to 2024 and beyond; the aum-history step of the
portfolios job reads it for the last working day of each month (newest months first, a few a night, then the latest month every night) into
mf_aum_month, one row per scheme family and month, with AMFI's sub-category as the group of similar funds.

The rule (the team's brief of 1 Dec 2026, "How an alert is decided"):
  * each month's change in AUM is compared with the median change of the other funds in the same sub-category, which takes out market movement;
  * each fund is held to its own history: its usual gap to similar funds (the median) is its normal, and the spread around it sets the yardstick (the
    median absolute deviation x 1.4826), never tighter than +/-1.5% a month; a fund that has always grown faster than its peers is not unusual for it;
  * a fund is flagged when one month is far outside that yardstick (4 yardsticks or more), or when smaller moves in the same direction keep adding
    up (a one-sided cumulative sum of the gaps in yardsticks, less half a yardstick a month, reaching 5);
  * "since when" is the month that run began; "how much" is the change in AUM from the month before it began to the latest month;
  * an alert stays on for six months after the last unusual month: "still moving" if the latest two months together are still out of line (their
    gaps add up to 2 yardsticks or more in the same direction, scaled by the square root of 2), "moved, then held" when AUM has settled near its new
    level, and "moved, then reversed" when it has since given most of the move back (task #497 check, 11 Dec 2026: the run's gaps, from its first month
    to the latest, add up to less than half the CUSUM limit, so "held" would be untrue);
  * the sentence says the fund's usual pace against similar funds when it is 0.5% a month or more (task #497 check, 11 Dec 2026): a fund that usually
    outgrows similar funds by 1.8% a month is flagged when it only keeps pace with them, and "+25.3% while similar funds moved +27.7%" alone read as
    in line.
A fund is not judged (and the reason is stored) with fewer than 12 judged months, fewer than 4 similar funds in a month, or under Rs 100 crore (one
investor can move a fund that small). AUM alone cannot separate money flowing in or out from performance, a merger, a new offer or a reclassification;
the words say so. Describes; never advice.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple

log = logging.getLogger(__name__)

START = date(2024, 1, 1)          # the first month kept (the brief's sample runs from May 2024)
BACKFILL_PER_RUN = 6              # months fetched per run while the history fills (newest first); a month is about 100 requests, a few minutes
FLOOR = 0.015                     # no fund is judged tighter than +/-1.5% a month
SPIKE = 4.0                       # one month this many yardsticks out is unusual
CUSUM_K, CUSUM_H = 0.5, 5.0       # smaller same-direction moves that add up
STILL = 2.0                       # the latest two months together, in yardsticks (/ sqrt 2), to read "still moving"
HOLD_MONTHS = 6                   # an alert stays on this long after the last unusual month
USUAL_SHOWN = 0.005               # a usual pace against similar funds of 0.5% a month or more is said in the sentence
MIN_MONTHS, MIN_PEERS, MIN_CRORE = 12, 4, 100.0
MIN_MONTH_FUNDS = 500             # a month with fewer funds matched is refused, never stored (AMFI lists about 1,500 families)
SOURCE = "AMFI fund performance (Daily AUM, month end)"
SOURCE_URL = "https://www.amfiindia.com/otherdata/fund-performance"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def month_label(m: date) -> str:
    return f"{MONTHS[m.month - 1]} {m.year}"


def add_months(m: date, k: int) -> date:
    y, mo = divmod(m.year * 12 + (m.month - 1) + k, 12)
    return date(y, mo + 1, 1)


def month_end(m: date) -> date:
    return add_months(m, 1) - timedelta(days=1)


def last_complete_month(today: date) -> date:
    """The latest month whose last day has passed (AMFI's month-end figure is out the same evening)."""
    first = date(today.year, today.month, 1)
    return add_months(first, -1)


def months_between(a: date, b: date) -> List[date]:
    out, m = [], a
    while m <= b:
        out.append(m)
        m = add_months(m, 1)
    return out


def capfirst(s: str) -> str:
    return s[:1].upper() + s[1:]


def crore(x: float) -> str:
    """Indian grouping, whole crore: 8903 -> "8,903", 147064 -> "1,47,064"."""
    s = str(int(round(abs(x))))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return s


def pct(x: float, d: int = 1) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x) * 100:.{d}f}%"


# ------------------------------------------------------------------------------------------------------------------ detection (pure)

@dataclass
class Verdict:
    fkey: str
    asof: date
    flag: Optional[dict] = None
    why: Optional[str] = None


@dataclass
class _Fund:
    fkey: str
    grp: str
    grp_name: str
    aum: Dict[date, float] = field(default_factory=dict)


def sentence(w: dict) -> str:
    """The flag in one sentence. Task #961, fix 8: one start month, the month end the change is measured from (it also said the month after)."""
    usual, band = w.get("usual") or 0.0, w["band"]
    pace = (f"its usual month runs {abs(usual):.1f}% {'ahead of' if usual > 0 else 'behind'} similar funds, give or take {band:.1f}%"
            if abs(usual) >= USUAL_SHOWN * 100 else f"its usual month is within ±{band:.1f}%")
    return (f"AUM {'rose' if w['changeCrore'] >= 0 else 'fell'} ₹{crore(w['changeCrore'])} Cr ({pct(w['changePct'] / 100)}) since {w['sinceLabel']}"
            + (f" while similar funds ({w['group']}) moved {pct(w['peerPct'] / 100)}" if w.get("peerPct") is not None else "") + f"; {pace}. {capfirst(w['status'])}.")


def one_start(flag: Optional[dict]) -> Optional[dict]:
    """A stored flag with one start month in its label and its sentence, whichever run stored it."""
    if not flag or not flag.get("fromMonth"):
        return flag
    out = {**flag, "sinceLabel": month_label(date.fromisoformat(flag["fromMonth"]))}
    return {**out, "text": sentence(out)}


def _ret(f: _Fund, m: date) -> Optional[float]:
    a, b = f.aum.get(add_months(m, -1)), f.aum.get(m)
    if a is None or b is None or a <= 0:
        return None
    return b / a - 1


def detect(rows: Sequence[Tuple[str, date, float, str, str]], asof: Optional[date] = None) -> List[Verdict]:
    """rows: (fkey, month, aum_crore, grp, grp_name). Returns one verdict per family present in the latest month."""
    funds: Dict[str, _Fund] = {}
    latest: Dict[str, date] = {}
    for fkey, m, a, grp, gname in rows:
        f = funds.get(fkey)
        if f is None:
            f = funds[fkey] = _Fund(fkey, grp, gname)
        f.aum[m] = float(a)
        if fkey not in latest or m >= latest[fkey]:           # the group a fund belongs to now: its latest month's
            latest[fkey] = m
            f.grp, f.grp_name = grp, gname
    if not funds:
        return []
    months = sorted({m for f in funds.values() for m in f.aum})
    asof = asof or months[-1]
    by_grp: Dict[str, List[_Fund]] = {}
    for f in funds.values():
        by_grp.setdefault(f.grp, []).append(f)
    rets: Dict[str, Dict[date, float]] = {f.fkey: {m: r for m in months if (r := _ret(f, m)) is not None} for f in funds.values()}
    out: List[Verdict] = []
    for f in funds.values():
        if asof not in f.aum:
            continue
        v = Verdict(f.fkey, asof)
        out.append(v)
        if f.aum[asof] < MIN_CRORE:
            v.why = f"Not judged: under ₹{int(MIN_CRORE)} Cr, where one investor can move the fund."
            continue
        peers = [p for p in by_grp[f.grp] if p.fkey != f.fkey]
        gaps: Dict[date, float] = {}
        for m, r in sorted(rets[f.fkey].items()):
            pr = [rets[p.fkey][m] for p in peers if m in rets[p.fkey]]
            if len(pr) >= MIN_PEERS:
                gaps[m] = r - median(pr)
        if len(gaps) < MIN_MONTHS:
            few_peers = len(peers) < MIN_PEERS
            v.why = (f"Not judged: fewer than {MIN_PEERS} similar funds in {f.grp_name}." if few_peers
                     else f"Not judged yet: {len(gaps)} of the {MIN_MONTHS} monthly changes it needs are on file; more months load each night.")
            continue
        g = list(gaps.values())
        mid = median(g)
        sigma = max(FLOOR, 1.4826 * median([abs(x - mid) for x in g]))
        ms = sorted(gaps)
        z = {m: (gaps[m] - mid) / sigma for m in ms}          # against its own usual gap: a fund that always outgrows similar funds by 3% is normal at 3%
        # unusual months and the start of their run, per direction
        unusual: Dict[date, Tuple[int, date]] = {}
        for d in (1, -1):
            s, start = 0.0, None
            for m in ms:
                zm = d * z[m]
                prev = s
                s = max(0.0, s + zm - CUSUM_K)
                if s > 0 and prev == 0:
                    start = m
                if s == 0:
                    start = None
                if zm >= SPIKE:
                    unusual[m] = (d, start or m)
                elif s >= CUSUM_H and start is not None and zm > CUSUM_K:
                    unusual.setdefault(m, (d, start))      # only a month that itself moved that way: one big month must not keep the next ones "unusual"
        if not unusual:
            v.why = f"In line: its AUM moved with similar funds ({f.grp_name}); its usual month is within ±{sigma * 100:.1f}%."
            continue
        last = max(unusual)
        if (asof.year * 12 + asof.month) - (last.year * 12 + last.month) >= HOLD_MONTHS:
            v.why = f"In line now: its last unusual month was {month_label(last)}, more than {HOLD_MONTHS} months ago."
            continue
        d, since = unusual[last]
        # the run that began at `since`: walk back over unusual months of the same direction joined to it
        base_m = add_months(since, -1)
        a0, a1 = f.aum.get(base_m), f.aum[asof]
        if a0 is None or a0 <= 0:
            base_m = since
            a0 = f.aum.get(since)
        if a0 is None or a0 <= 0:
            v.why = "Not judged: the month before the move has no AUM figure."
            continue
        chg = a1 / a0 - 1
        pe = [p.aum[asof] / p.aum[base_m] - 1 for p in peers if asof in p.aum and base_m in p.aum and p.aum[base_m] > 0]
        peer = median(pe) if pe else None
        t1, t0 = ms[-1], ms[-2] if len(ms) > 1 else None
        two = (z[t1] + (z[t0] if t0 else 0.0)) / math.sqrt(2 if t0 else 1)
        still = t1 == asof and d * two >= STILL
        # what is left of the move: the run's gaps against its usual pace, from its first month to the latest; under half the CUSUM limit it was given back
        held = d * sum(z[m] for m in ms if since <= m <= asof) >= CUSUM_H / 2
        status = "still moving" if still else ("moved, then held" if held else "moved, then reversed")
        n = (asof.year * 12 + asof.month) - (since.year * 12 + since.month) + 1
        v.flag = {"dir": "up" if d > 0 else "down", "since": since.isoformat(), "sinceLabel": month_label(base_m), "months": n,
                  "fromMonth": base_m.isoformat(), "aumFrom": round(a0, 2), "aumNow": round(a1, 2), "changeCrore": round(a1 - a0, 2), "changePct": round(chg * 100, 2),
                  "peerPct": None if peer is None else round(peer * 100, 2), "peers": len(peers), "group": f.grp_name, "band": round(sigma * 100, 2),
                  "usual": round(mid * 100, 2), "status": status, "lastUnusual": last.isoformat(), "asOf": asof.isoformat(),
                  "asOfLabel": month_label(asof)}
        v.flag["text"] = sentence(v.flag)
    return out


# ------------------------------------------------------------------------------------------------------------------ fetching and storing

PROBE_MIN = 10   # the probe (large-cap funds) must list at least this many with an AUM: a weekend or holiday answers with part of the list

async def _probe(client, get_json, url_perf, parse, day: date) -> bool:
    j = await get_json(client, url_perf, method="POST", json={"maturityType": 1, "category": 1, "subCategory": 1, "mfid": 0, "reportDate": day.strftime("%d-%b-%Y")})
    return sum(1 for r in parse(j) if r.aum_crore is not None) >= PROBE_MIN


async def fetch_month(client, idx, m: date, *, get_json, url_perf, url_sub, parse, pause: float = 0.15) -> Tuple[Optional[date], List[Tuple[str, float, str, str, str]], int]:
    """(the day used, [(family, aum crore, grp, grp name, scheme name)], schemes read). The day is the month's last weekday AMFI answers for in full.
    Seen live: for Saturday 31 Oct 2026 AMFI answered with 58 equity funds against 551 for Friday 30 Oct, so weekend days are never used."""
    day = None
    for back in range(0, 10):
        d = month_end(m) - timedelta(days=back)
        if d.weekday() >= 5:
            continue
        if await _probe(client, get_json, url_perf, parse, d):
            day = d
            break
    if day is None:
        return None, [], 0
    out: List[Tuple[str, float, str, str, str]] = []
    seen, n = set(), 0
    for mt in (1, 2):
        for cat in range(1, 7):
            subs = (await get_json(client, url_sub, method="POST", json={"category": cat})).get("data") or []
            for s in subs:
                j = await get_json(client, url_perf, method="POST",
                                   json={"maturityType": mt, "category": cat, "subCategory": s["id"], "mfid": 0, "reportDate": day.strftime("%d-%b-%Y")})
                for r in parse(j):
                    n += 1
                    if r.aum_crore is None or r.aum_crore < 0:
                        continue
                    fam, _why = idx.resolve([r.name])
                    if not fam or fam in seen:
                        continue
                    seen.add(fam)
                    out.append((fam, float(r.aum_crore), f"{mt}:{cat}:{s['id']}", str(s.get("name") or s.get("subCategoryName") or "Similar funds").strip(), r.name))
                if pause:
                    await asyncio.sleep(pause)
    return day, out, n


async def store_month(pool, m: date, day: date, rows: List[Tuple[str, float, str, str, str]], schemes: int) -> None:
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM mf_aum_month WHERE month = $1", m)
            await conn.executemany("INSERT INTO mf_aum_month (fkey, month, day, aum_crore, grp, grp_name, name) VALUES ($1,$2,$3,$4,$5,$6,$7)",
                                   [(f, m, day, a, g, gn, nm) for f, a, g, gn, nm in rows])
            await conn.execute("INSERT INTO mf_aum_months (month, day, schemes, families, fetched_at) VALUES ($1,$2,$3,$4,now()) ON CONFLICT (month) DO UPDATE "
                               "SET day = EXCLUDED.day, schemes = EXCLUDED.schemes, families = EXCLUDED.families, fetched_at = now()", m, day, schemes, len(rows))


async def recompute(pool) -> dict:
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT fkey, month, aum_crore, grp, grp_name FROM mf_aum_month ORDER BY month")
    verdicts = detect([(r["fkey"], r["month"], r["aum_crore"], r["grp"], r["grp_name"]) for r in rows])
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM mf_aum_watch")
            await conn.executemany("INSERT INTO mf_aum_watch (fkey, asof_month, flag, why, computed_at) VALUES ($1,$2,$3::jsonb,$4,now())",
                                   [(v.fkey, v.asof, json.dumps(v.flag) if v.flag else None, v.why) for v in verdicts])
    return {"families": len(verdicts), "flagged": sum(1 for v in verdicts if v.flag)}


async def step_aum_history(pool, client, idx, today: date, *, get_json, url_perf, url_sub, parse, per_run: int = BACKFILL_PER_RUN) -> dict:
    """The portfolios job's aum-history step: the latest complete month every run (AMFI's figure can be revised in the first days), then up to
    `per_run` missing months, newest first, back to START; then the verdicts are worked out again. Each month is written whole or not at all."""
    last = last_complete_month(today)
    async with pool.acquire() as conn:
        have = {r["month"] for r in await conn.fetch("SELECT month FROM mf_aum_months WHERE families > 0")}
    todo = [last] + [m for m in reversed(months_between(START, add_months(last, -1))) if m not in have][:per_run]
    done, failed = [], []
    for m in todo:
        try:
            day, rows, n = await fetch_month(client, idx, m, get_json=get_json, url_perf=url_perf, url_sub=url_sub, parse=parse)
        except Exception as exc:                                    # one month failing never stops the others, or the job
            log.warning("aum-history %s failed", m, exc_info=True)
            failed.append(f"{month_label(m)}: {type(exc).__name__}")
            continue
        if day is None or len(rows) < MIN_MONTH_FUNDS:
            failed.append(f"{month_label(m)}: AMFI gave {len(rows)} funds")
            continue
        await store_month(pool, m, day, rows, n)
        done.append(month_label(m))
    res = await recompute(pool)
    status = "ok" if not failed else ("partial" if done else "refused")
    return {"status": status, "months": done, "failed": failed, **res}


# ------------------------------------------------------------------------------------------------------------------ reading (API)

def figures(rows: Sequence, flag: Optional[dict]) -> dict:
    """The brief's "All funds" row for one fund: its latest month-end AUM and the plain change in AUM over 1, 3 and 12 months (market moves included;
    the red dot is judged after taking out what similar funds did), and the month an unusual run began. A change needs both months on file, else None."""
    by = {r["month"]: float(r["aum_crore"]) for r in rows if r["aum_crore"] is not None}
    last = max(by) if by else None

    def chg(k: int) -> Optional[float]:
        a = by.get(add_months(last, -k)) if last else None
        return round((by[last] / a - 1) * 100, 2) if last and a and a > 0 else None
    return {"month": last.isoformat() if last else None, "monthLabel": month_label(last) if last else None, "aumCrore": round(by[last], 2) if last else None,
            "chg1": chg(1), "chg3": chg(3), "chg12": chg(12), "unusualSince": (flag or {}).get("sinceLabel")}


async def watch_for_codes(conn, codes: Sequence[int]) -> Dict[int, dict]:
    """{scheme code: flag} for the codes whose family carries an alert."""
    if not codes:
        return {}
    rows = await conn.fetch("SELECT s.code, w.flag FROM mf_schemes s JOIN mf_aum_watch w ON w.fkey = s.family WHERE s.code = ANY($1::int[]) AND w.flag IS NOT NULL",
                            list(codes))
    return {r["code"]: one_start(json.loads(r["flag"]) if isinstance(r["flag"], str) else r["flag"]) for r in rows}


async def watch_for_code(conn, code: int) -> dict:
    """The fund report's AUM watch: the verdict (alert or why none), the month-end AUM series and the similar funds' median, indexed, with source and date."""
    fam = await conn.fetchval("SELECT family FROM mf_schemes WHERE code = $1", code)
    if not fam:
        return {"status": "none", "why": "This scheme is not matched to a fund in AMFI's fund-performance list, so its AUM is not watched."}
    w = await conn.fetchrow("SELECT asof_month, flag, why FROM mf_aum_watch WHERE fkey = $1", fam)
    rows = await conn.fetch("SELECT month, aum_crore, grp, grp_name FROM mf_aum_month WHERE fkey = $1 ORDER BY month", fam)
    if not w or not rows:
        return {"status": "none", "why": "AUM history for this fund is still being loaded from AMFI (a few months a night)."}
    grp = rows[-1]["grp"]
    peers = await conn.fetch("SELECT fkey, month, aum_crore FROM mf_aum_month WHERE grp = $1 AND fkey <> $2", grp, fam)
    by: Dict[str, Dict[date, float]] = {}
    for p in peers:
        by.setdefault(p["fkey"], {})[p["month"]] = p["aum_crore"]
    ms = [r["month"] for r in rows]
    peer_idx: List[Optional[float]] = []
    level = 100.0
    for i, m in enumerate(ms):
        if i == 0:
            peer_idx.append(level)
            continue
        ch = [v[m] / v[ms[i - 1]] - 1 for v in by.values() if m in v and ms[i - 1] in v and v[ms[i - 1]] > 0]
        level = level * (1 + median(ch)) if len(ch) >= MIN_PEERS else level
        peer_idx.append(round(level, 2) if len(ch) >= MIN_PEERS else None)
    first = rows[0]["aum_crore"] or None
    flag = w["flag"]
    flag = one_start(json.loads(flag) if isinstance(flag, str) else flag)
    why = w["why"] or ""
    # 6 Dec 2026 (the team's rework of #497): a fund that is not judged yet is "pending", never "clear" (which read as "checked, nothing unusual"), and every
    # report shows the brief's row of figures for the fund (AUM, 1, 3 and 12 month change, unusual since), so the watch is visible before any alert
    status = "flag" if flag else ("pending" if why.startswith("Not judged") else "clear")
    return {"status": status, "flag": flag, "why": why or None, "asOf": w["asof_month"].isoformat(), "asOfLabel": month_label(w["asof_month"]),
            "group": rows[-1]["grp_name"], "source": SOURCE, "sourceUrl": SOURCE_URL, "figures": figures(rows, flag),
            "monthsLoaded": len(rows), "monthsNeeded": MIN_MONTHS + 1,
            "series": [{"month": r["month"].isoformat(), "crore": round(r["aum_crore"], 2), "index": round(r["aum_crore"] / first * 100, 2) if first else None,
                        "peerIndex": peer_idx[i]} for i, r in enumerate(rows)]}
