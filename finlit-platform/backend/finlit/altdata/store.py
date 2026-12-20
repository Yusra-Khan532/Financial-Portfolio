"""alt_point and alt_source (migration 308): store a family's monthly figures, record its state, read them back by series or industry."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .series import BY_KEY, FAMILIES, SERIES, for_doc


@dataclass
class Point:
    series: str
    month: date                 # the first day of the month the figure is for
    value: float
    link: str
    published: Optional[date] = None
    checked: Optional[str] = None


def month_start(d: date) -> date:
    return date(d.year, d.month, 1)


async def put_points(conn, points: Iterable[Point]) -> Dict[str, int]:
    """Adds each point unless the same value is already current for its series and month; a different value supersedes the current one."""
    added = revised = same = 0
    for p in points:
        s = BY_KEY[p.series]
        m = month_start(p.month)
        cur = await conn.fetchrow("SELECT id, value FROM alt_point WHERE series = $1 AND month = $2 AND superseded_at IS NULL", p.series, m)
        if cur is not None and abs(float(cur["value"]) - float(p.value)) < 1e-9:
            same += 1
            continue
        if cur is not None:
            await conn.execute("UPDATE alt_point SET superseded_at = now() WHERE id = $1", cur["id"])
            revised += 1
        else:
            added += 1
        await conn.execute("INSERT INTO alt_point (series, month, value, unit, family, link, published, checked) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
                           p.series, m, p.value, s.unit, s.family, p.link, p.published, p.checked)
    return {"added": added, "revised": revised, "same": same}


async def record_family(conn, family: str, state: str, why: Optional[str], link: Optional[str] = None, month: Optional[date] = None,
                        seen: Sequence[str] = (), points: int = 0) -> None:
    ok = state == "ok"
    await conn.execute(
        "INSERT INTO alt_source (family, state, why, last_try, last_ok, last_month, last_link, seen_links, points) "
        "VALUES ($1, $2, $3, now(), CASE WHEN $4 THEN now() END, $5, $6, $7::text[], $8) "
        "ON CONFLICT (family) DO UPDATE SET state = EXCLUDED.state, why = EXCLUDED.why, last_try = now(), "
        "last_ok = CASE WHEN $4 THEN now() ELSE alt_source.last_ok END, "
        "last_month = coalesce(greatest(EXCLUDED.last_month, alt_source.last_month), alt_source.last_month), "
        "last_link = coalesce(EXCLUDED.last_link, alt_source.last_link), "
        "seen_links = (SELECT coalesce(array_agg(DISTINCT x), '{}') FROM unnest(alt_source.seen_links || EXCLUDED.seen_links) AS x), "
        "points = alt_source.points + EXCLUDED.points",
        family, state, why, ok, month, link, list(seen), points)


async def seen_links(conn, family: str) -> List[str]:
    v = await conn.fetchval("SELECT seen_links FROM alt_source WHERE family = $1", family)
    return list(v or [])


def _point(r) -> Dict[str, Any]:
    return {"month": r["month"].isoformat()[:7], "value": float(r["value"]), "link": r["link"],
            "published": r["published"].isoformat() if r["published"] else None, "checked": r["checked"]}


async def series_points(conn, key: str, months: int = 24) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT month, value, link, published, checked FROM alt_point WHERE series = $1 AND superseded_at IS NULL "
                            "ORDER BY month DESC LIMIT $2", key, months)
    return [_point(r) for r in rows]


def _change(points: List[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """Month on month and year on year, in per cent, from the stored months (None when the earlier month is not held)."""
    if not points:
        return {"mom": None, "yoy": None}
    by = {p["month"]: p["value"] for p in points}
    y, m = (int(x) for x in points[0]["month"].split("-"))
    prev = f"{y if m > 1 else y - 1}-{(m - 1 if m > 1 else 12):02d}"
    last_year = f"{y - 1}-{m:02d}"
    v = points[0]["value"]

    def pct(b):
        return round((v / b - 1) * 100, 2) if b not in (None, 0) and b > 0 and v >= 0 else None
    return {"mom": pct(by.get(prev)), "yoy": pct(by.get(last_year))}


async def view(conn, keys: Sequence[str], months: int = 24) -> List[Dict[str, Any]]:
    out = []
    for k in keys:
        s = BY_KEY[k]
        pts = await series_points(conn, k, months)
        out.append({"key": k, "label": s.label, "unit": s.unit, "family": s.family, "what": s.what, "industries": list(s.industries),
                    "latest": pts[0] if pts else None, **_change(pts), "points": pts})
    return out


async def families(conn) -> Dict[str, Dict[str, Any]]:
    rows = {r["family"]: r for r in await conn.fetch("SELECT * FROM alt_source")}
    out = {}
    for fam, meta in FAMILIES.items():
        r = rows.get(fam)
        out[fam] = {**meta, "state": r["state"] if r else "waiting", "why": r["why"] if r else "not read yet",
                    "lastTry": r["last_try"].isoformat() if r and r["last_try"] else None,
                    "lastOk": r["last_ok"].isoformat() if r and r["last_ok"] else None,
                    "lastMonth": r["last_month"].isoformat()[:7] if r and r["last_month"] else None, "lastLink": r["last_link"] if r else None}
    return out


async def for_industry(conn, doc_id: str, months: int = 13) -> List[Dict[str, Any]]:
    return await view(conn, [s.key for s in for_doc(doc_id)], months)


def all_keys() -> List[str]:
    return [s.key for s in SERIES]
