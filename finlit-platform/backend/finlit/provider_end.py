"""Task #923: FinEdge's feed ends on 26 Dec 2026 at 23:59 IST (docs/finlit-ai/RESULTS-READER.md). What the site shows after that, honestly.

A series FinLit has no other source for yet keeps serving the copy it holds. Once a period is due under SEBI's rules and the copy does not have
it, the answer says so in words ("provider figures as of 26 Dec 2026") and names the periods missing: never a blank, never an error, never a
frozen figure passed off as current.

Shareholding (Reg 31(1)(b) of the SEBI LODR Regulations): the pattern of each quarter is filed within 21 days of the quarter's end, so the
Dec 2026 quarter is due by 21 Jan 2027, the first one the copy will not have.

Results (Reg 33(3)): a quarter's results within 45 days of its end; the year's audited results, which take the place of the last quarter's,
within 60 days of the year's end. The Dec 2026 quarter is due by 14 Feb 2027; the year to Mar 2027 by 30 May 2027.

Pure functions only; the serving code calls them with today's date in IST.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

IST = timezone(timedelta(hours=5, minutes=30))
PROVIDER_ENDED = date(2026, 12, 26)
NOTE = "provider figures as of 26 Dec 2026"
SHAREHOLDING_DAYS = 21
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_LABEL = re.compile(r"^\s*([A-Za-z]{3})[a-z]*\.?\s*[-' ]?\s*(\d{2}|\d{4})\s*$")
_QUARTER_END = {3: 31, 6: 30, 9: 30, 12: 31}


def today_ist(now: Optional[datetime] = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(IST).date()


def ended(today: date) -> bool:
    return today > PROVIDER_ENDED


def quarter_end(label: Any) -> Optional[date]:
    """The quarter end a label such as "Sep 2026" or "Dec-25" names, or None. Pure."""
    m = _LABEL.match(str(label or ""))
    if not m or m.group(1).lower()[:3] not in _MONTHS:
        return None
    month, year = _MONTHS[m.group(1).lower()[:3]], int(m.group(2))
    year += 2000 if year < 100 else 0
    return date(year, month, _QUARTER_END[month]) if month in _QUARTER_END else None


def _next_quarter_end(d: date) -> date:
    month, year = (d.month + 3, d.year) if d.month < 12 else (3, d.year + 1)
    return date(year, month, _QUARTER_END[month])


def label(d: date) -> str:
    return d.strftime("%b %Y")


def shareholding_due_missing(last_label: Any, today: date) -> List[str]:
    """The quarters after the last one held whose shareholding was due (21 days after the quarter's end) before today. Pure."""
    last = quarter_end(last_label)
    if last is None:
        return []
    out: List[str] = []
    q = _next_quarter_end(last)
    while q + timedelta(days=SHAREHOLDING_DAYS) < today:
        out.append(label(q))
        q = _next_quarter_end(q)
    return out


def shareholding_mark(last_label: Any, today: date) -> Optional[Dict[str, Any]]:
    """The mark a shareholding answer carries once the feed has ended and a quarter is due and missing, else None. Pure."""
    if not ended(today):
        return None
    missing = shareholding_due_missing(last_label, today)
    if not missing:
        return None
    return {"asOf": PROVIDER_ENDED.isoformat(), "note": NOTE, "lastQuarter": str(last_label), "missingQuarters": missing,
            "text": f"Shareholding to {last_label}: {NOTE}. The {', '.join(missing)} filing{'s are' if len(missing) > 1 else ' is'} due and "
                    "not in FinLit's data yet."}


RESULTS_DAYS = 45
RESULTS_YEAR_END_DAYS = 60


def _iso_day(value: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _month_end(year: int, month: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def _plus_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    return _month_end(d.year + m // 12, m % 12 + 1)


def results_due_missing(last_quarter_end: Optional[date], last_year_end: Optional[date], today: date) -> Dict[str, List[str]]:
    """The quarters and years after the last ones held whose results were due before today (Reg 33(3): 45 days after a quarter's end, 60 after
    the year's end, the year's audited results standing for its last quarter). The year ends in the month the last year held ends (March
    for most). Pure."""
    year_month = last_year_end.month if last_year_end else 3
    quarters: List[str] = []
    if last_quarter_end:
        q = _plus_months(last_quarter_end, 3)
        while q + timedelta(days=RESULTS_YEAR_END_DAYS if q.month == year_month else RESULTS_DAYS) < today:
            quarters.append(label(q))
            q = _plus_months(q, 3)
    years: List[str] = []
    if last_year_end:
        y = _plus_months(last_year_end, 12)
        while y + timedelta(days=RESULTS_YEAR_END_DAYS) < today:
            years.append(label(y))
            y = _plus_months(y, 12)
    return {"quarters": quarters, "years": years}


def results_mark(last_quarter_end: Optional[date], last_year_end: Optional[date], today: date) -> Optional[Dict[str, Any]]:
    """The mark a company's results carry once the feed has ended and results are due and missing, else None. Pure."""
    if not ended(today):
        return None
    missing = results_due_missing(last_quarter_end, last_year_end, today)
    if not missing["quarters"] and not missing["years"]:
        return None
    held = label(last_quarter_end) if last_quarter_end else (label(last_year_end) if last_year_end else "")
    parts = [f"the {q} quarter" for q in missing["quarters"]] + [f"the year to {y}" for y in missing["years"]]
    named = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return {"asOf": PROVIDER_ENDED.isoformat(), "note": NOTE, "lastPeriod": held, "missingQuarters": missing["quarters"],
            "missingYears": missing["years"],
            "text": f"Results to {held}: {NOTE}. The results for {named} are due and not in FinLit's data yet."}


def mark_financials(body: Dict[str, Any], today: date) -> Dict[str, Any]:
    """The stored financials section with its mark when one is due (a new dict; the stored one is left as it is). Pure."""
    if not isinstance(body, dict):
        return body

    def last_end(view: str) -> Optional[date]:
        ends = (((body.get(view) or {}).get("pl") or {}).get("periodEnds")) or []
        return _iso_day(ends[-1]) if ends else None
    mark = results_mark(last_end("quarterly"), last_end("yearly"), today)
    return {**body, "provider": mark} if mark else body


def mark_ownership(body: Dict[str, Any], today: date) -> Dict[str, Any]:
    """The stored ownership section with its mark when one is due (a new dict; the stored one is left as it is). Pure."""
    if not isinstance(body, dict):
        return body
    mark = shareholding_mark(body.get("asOf") or ((body.get("periods") or [None])[-1]), today)
    return {**body, "provider": mark} if mark else body


MARKERS = {"ownership": mark_ownership, "financials": mark_financials}


def mark_hit(name: str, hit: Tuple[Any, str], today: date) -> Tuple[Any, str]:
    """A stored section as served (body, etag), with its mark when one is due (api.py serve_hit): the ownership section (shareholding, Reg 31)
    and the financials section (results, Reg 33). The stored section is left as it is; the mark is the same for every visitor on a given day,
    so the answer stays shareable, and its validator carries the day. Anything unexpected: the hit as it was. Pure."""
    marker = MARKERS.get(name)
    if marker is None:
        return hit
    try:
        from . import jsonx
        body = jsonx.loads(hit[0])
        marked = marker(body, today)
        if marked is body:
            return hit
        return jsonx.dumps(marked), '"' + hashlib.sha1(f"{hit[1]}|provider|{today}".encode()).hexdigest()[:20] + '"'  # nosec B324 - cache validator
    except Exception:
        return hit
