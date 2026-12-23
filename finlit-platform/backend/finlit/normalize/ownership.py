"""Shareholding pattern -> promoter / FII / DII / public / government series by quarter."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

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
            value = data.get(col)
            if value is None:
                continue
            series[bucket][i] = round((series[bucket][i] or 0) + float(value), 2)
    # A filing with zero (or nothing) in every category is a missing filing, not 0% for everyone (Venky's June 2026, #899):
    # its values become None, and one at the end is dropped so the latest is the newest real filing.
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
    keep, offset = columns, 0
    return {
        "periods": keep,
        "asOf": columns[-1] if columns else None,
        "comparedWith": columns[year_ago_index] if year_ago_index is not None else None,
        "series": {k: v[offset:] for k, v in series.items()},
        "latest": latest,
    }
