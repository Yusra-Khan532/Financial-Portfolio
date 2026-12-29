"""When FinEdge's access ends: the one place that says it. Everything tied to that day (the capture and its export, the jobs' due_by, the website's
marks, the calendars' and corporate actions' notes) reads it from here, so moving the end is a change of this file and of FEED_LAST_DAY in
frontend/src/lib/providerMark.ts (tests/test_finedge_end_899.py compares the two).

22 Jan 2027, 23:59 IST: the renewal of about a month (the owner, 23 Dec 2026; provisional). Earlier dates: 20 Dec 2026, then 26 Dec 2026.
Pure constants, no import from the rest of FinLit."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
ENDS = "2027-01-22T23:59:00+05:30"
ENDS_AT = datetime.fromisoformat(ENDS)
LAST_DAY = ENDS_AT.astimezone(IST).date()


def day_text(d: date) -> str:
    """"22 Jan 2027". Pure."""
    return f"{d.day} {d.strftime('%b %Y')}"


LAST_DAY_TEXT = day_text(LAST_DAY)
# The capture sends its last request before this instant (the owner, 23 Dec 2026: 23:30 IST at the latest), whether or not FinEdge still answers:
# the rest of the evening is for the final export. finedge_capture.run ends its time box here; finedge_capture.has_work is quiet from here on.
CAPTURE_STOPS_AT = ENDS_AT.replace(hour=23, minute=30, second=0)
