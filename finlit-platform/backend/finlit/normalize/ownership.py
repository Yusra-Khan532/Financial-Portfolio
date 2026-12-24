"""Shareholding pattern -> promoter / FII / DII / public / government series by quarter."""

from __future__ import annotations

import math

from typing import Any, Dict, List, Optional, Tuple

from .common import parse_date, rnd

# FinEdge category -> our bucket. 'Indian' and 'Foreign' are promoter sub-groups.
CATEGORY_BUCKET = {
    "indian": "promoters", "foreign": "promoters", "promoters": "promoters", "promoter": "promoters",
    "institutionsforeign": "fii", "fii": "fii", "fpi": "fii",
    "institutionsdomestic": "dii", "dii": "dii", "mutualfunds": "dii",
    "noninstitutions": "public", "public": "public", "retail": "public",
    "goverments": "government", "governments": "government", "government": "government",
    "sharesheldbynonpromoternonpublicshareholders": "others",
}
BUCKETS = ["promoters", "fii", "dii", "public", "government", "others"]
LABELS = {"promoters": "Promoters", "fii": "Foreign institutions (FII)", "dii": "Domestic institutions (DII)",
          "public": "Retail & others", "government": "Government", "others": "Non-promoter non-public"}


def _figure(value: Any) -> Optional[float]:
    """A holding as a number, or None when it is not one (24 Dec 2026, for #899, hardening: a provider answer read with Python's
    json can carry NaN, as the capture stores it, and float() kept it as NaN and raised on "-"). NaN, infinity, text such as "-" and booleans are missing figures.
    Pure: tested."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _quarter_key(label: str):
    parsed = parse_date(f"01-{label[:3]}-{label[-4:]}") if label and len(label) >= 8 else None
    return parsed


def _year_ago_index(columns: List[str]) -> Optional[int]:
    """The filing a year before the latest, found by date: the newest column on or before the same month a year earlier,
    and less than a quarter before it. "Four columns back" was wrong when FinEdge sends an off-quarter pattern (PTC
    Industries' "Oct 2026", filed after an allotment) or skips a quarter (#899)."""
    if len(columns) < 2:
        return None
    last = _quarter_key(columns[-1])
    target = last.year * 12 + last.month - 12
    best = None
    for i, col in enumerate(columns[:-1]):
        d = _quarter_key(col)
        months = d.year * 12 + d.month
        if target - 3 < months <= target:
            best = i
    return best


def shareholding(payload: Any, limit: Optional[int] = None) -> dict:
    """Every quarter the provider reports (FinEdge sends Jun 2016 onwards, about 41 quarters: roughly 5 small series of
    numbers, ~2 KB, so nothing is dropped). Pass `limit` to keep only the last N quarters."""
    p = payload if isinstance(payload, dict) else {}
    columns = [c for c in (p.get("columns") or []) if _quarter_key(c)]
    columns = sorted(set(columns), key=_quarter_key)
    if limit:
        columns = columns[-max(limit, 5):]
    series: Dict[str, List[Optional[float]]] = {b: [None] * len(columns) for b in BUCKETS}
    for row in p.get("rows") or []:
        bucket = CATEGORY_BUCKET.get(str(row.get("catagory") or row.get("category") or "").replace(" ", "").lower())
        if not bucket:
            continue
        data = row.get("data") or {}
        for i, col in enumerate(columns):
            value = _figure(data.get(col))
            if value is None:
                continue
            series[bucket][i] = round((series[bucket][i] or 0) + value, 2)
    return finish(columns, series)


def finish(columns: List[str], series: Dict[str, List[Optional[float]]]) -> dict:
    """The rules a shareholding history follows, from its quarters and series (any subset of BUCKETS): the ONE function both the build
    (shareholding) and a stored section's read (guard_stored) use, so the two never drift apart (23 Dec 2026, for #899). Pure: tested.
    - A filing with zero (or nothing) in every category is a missing filing, not 0% for everyone (Venky's June 2026): its values become None,
      and one at the end is dropped so the latest is the newest real filing.
    - The year-ago filing is found by date (_year_ago_index: PTC Industries' off-quarter Oct 2026)."""
    columns = list(columns)
    series = {b: list(series.get(b) or [None] * len(columns))[:len(columns)] for b in BUCKETS}
    for b in BUCKETS:
        series[b] += [None] * (len(columns) - len(series[b]))
    for i in range(len(columns)):
        if all(not series[b][i] for b in BUCKETS):
            for b in BUCKETS:
                series[b][i] = None
    while columns and all(series[b][-1] is None for b in BUCKETS):
        columns = columns[:-1]
        for b in BUCKETS:
            series[b] = series[b][:-1]
    series = {k: v for k, v in series.items() if any(x not in (None, 0) for x in v)}

    latest_index = len(columns) - 1
    year_ago_index = _year_ago_index(columns)
    latest = []
    for bucket, values in series.items():
        now = values[latest_index] if columns else None
        before = values[year_ago_index] if year_ago_index is not None else None
        latest.append({
            "key": bucket, "label": LABELS[bucket], "value": now,
            "change1yPts": rnd(now - before) if now is not None and before is not None else None,
        })
    latest.sort(key=lambda item: BUCKETS.index(item["key"]))
    return {
        "periods": columns,
        "asOf": columns[-1] if columns else None,
        "comparedWith": columns[year_ago_index] if year_ago_index is not None else None,
        "series": series,
        "latest": latest,
    }


RULED = ("periods", "asOf", "comparedWith", "series", "latest")


def guard_stored(body: Any) -> Tuple[Any, bool]:
    """A stored ownership section with finish()'s rules applied (a section built before them, such as Venky's of 23 Dec 2026 06:24 UTC):
    (section, changed). The same object comes back when nothing changes; the stored dict is never changed; every other key stays. Pure: tested."""
    if not isinstance(body, dict) or not body.get("periods") or not isinstance(body.get("series"), dict):
        return body, False
    cols = [c for c in body["periods"] if _quarter_key(c)]
    if len(cols) != len(body["periods"]):
        return body, False                      # not a quarter list this module wrote: served as stored
    ruled = finish(cols, body["series"])
    if all(body.get(k) == ruled[k] for k in RULED if k != "latest") and _same_latest(body.get("latest"), ruled["latest"]):
        return body, False
    return {**body, **ruled}, True


def _same_latest(a: Any, b: List[dict]) -> bool:
    return isinstance(a, list) and [(x.get("key"), x.get("value"), x.get("change1yPts")) for x in a if isinstance(x, dict)] == \
        [(x["key"], x["value"], x["change1yPts"]) for x in b]


def guard_body(body: bytes, etag: str) -> Tuple[bytes, str]:
    """A stored ownership section's bytes through guard_stored, with a new etag ("-o" and a short digest) when anything changed; the same bytes
    and etag otherwise. Never fails a read: anything unreadable is served as stored."""
    import hashlib
    from .. import jsonx
    try:
        new, changed = guard_stored(jsonx.loads(body))
        if not changed:
            return body, etag
        fresh = jsonx.dumps(new)
        tag = hashlib.sha1(fresh).hexdigest()[:8]  # nosec B324 - cache validator, not security
        return fresh, ((etag[:-1] + f'-o{tag}"') if etag.endswith('"') else f"{etag}-o{tag}")
    except Exception:   # nosec B110 - a read never fails over this check; the stored bytes are served as before
        return body, etag
