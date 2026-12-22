"""Task #923: FinEdge's feed ends on 26 Dec 2026 at 23:59 IST (docs/finlit-ai/RESULTS-READER.md). What the site shows after that, honestly.

A series FinLit has no other source for yet keeps serving the copy it holds. Once a period is due under SEBI's rules and the copy does not have
it, the answer says so in words ("provider figures as of 26 Dec 2026") and names the periods missing: never a blank, never an error, never a
frozen figure passed off as current.

Shareholding (Reg 31(1)(b) of the SEBI LODR Regulations): the pattern of each quarter is filed within 21 days of the quarter's end, so the
Dec 2026 quarter is due by 21 Jan 2027, the first one the copy will not have.

Pure functions only; the serving code calls them with today's date in IST.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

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


def mark_ownership(body: Dict[str, Any], today: date) -> Dict[str, Any]:
    """The stored ownership section with its mark when one is due (a new dict; the stored one is left as it is). Pure."""
    if not isinstance(body, dict):
        return body
    mark = shareholding_mark(body.get("asOf") or ((body.get("periods") or [None])[-1]), today)
    return {**body, "provider": mark} if mark else body
