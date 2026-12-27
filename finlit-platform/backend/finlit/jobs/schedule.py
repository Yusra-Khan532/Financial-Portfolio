"""Time rules of the job supervisor: the quiet windows, the market hours and the data-ready times, all in IST (no daylight saving, so no DST edge cases).

Everything takes `now` as an argument and returns plain values: the supervisor's clock (real or a test's fake) is the only source of time.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


@dataclass(frozen=True)
class Window:
    name: str
    start: time
    end: time          # end <= start means the window runs past midnight (NIGHT)

    @property
    def wraps(self) -> bool:
        return self.end <= self.start


WINDOWS: Dict[str, Window] = {
    "MORNING": Window("MORNING", time(5, 0), time(8, 0)),           # fewest visitors; full catch-up chain before the open
    "AFTER_CLOSE": Window("AFTER_CLOSE", time(18, 30), time(21, 30)),   # the day's candles are final; NSE/NSDL/MoSPI/RBI have posted
    "NIGHT": Window("NIGHT", time(23, 0), time(5, 0)),              # the heavy loads
}
# NIGHT and MORNING together are one unbroken night shift, 23:00 to 08:00 IST (the founder's rule of 6 Nov 2026): the jobs run back to back all night, a
# failed or held job is tried again within NIGHT_RETRY_MIN / NIGHT_HELD_RETRY_MIN instead of waiting hours, and a long job continues where it stopped.
NIGHT_SHIFT = ("NIGHT", "MORNING")
READY_AFTER_CLOSE = time(18, 30)   # a trading day's data counts as final from here (the exchange closes 15:30; the reports' own rule is 16:00)


def ist(now: datetime) -> datetime:
    return now.astimezone(IST)


def window_open(name: str, now: datetime) -> bool:
    w, t = WINDOWS[name], ist(now).time()
    return (t >= w.start or t < w.end) if w.wraps else (w.start <= t < w.end)


def night_shift(now: datetime) -> bool:
    """True from 23:00 to 08:00 IST."""
    return any(window_open(n, now) for n in NIGHT_SHIFT)


def shift_start(now: datetime) -> Optional[datetime]:
    """The 23:00 IST that began the night shift open at `now`, or None outside the shift (08:00 to 23:00 IST)."""
    if not night_shift(now):
        return None
    i = ist(now)
    day = i.date() if i.time() >= WINDOWS["NIGHT"].start else i.date() - timedelta(days=1)
    return datetime.combine(day, WINDOWS["NIGHT"].start, IST)


def open_windows(now: datetime) -> List[str]:
    return [n for n in WINDOWS if window_open(n, now)]


def window_instance(name: str, now: datetime) -> Optional[Tuple[datetime, datetime]]:
    """(start, end) of the instance of the window that is open at `now`, or None."""
    if not window_open(name, now):
        return None
    w, i = WINDOWS[name], ist(now)
    start_day = i.date() - timedelta(days=1) if (w.wraps and i.time() < w.end) else i.date()
    start = datetime.combine(start_day, w.start, IST)
    end = datetime.combine(start_day + timedelta(days=1) if w.wraps else start_day, w.end, IST)
    return start, end


def next_window_start(name: str, after: datetime) -> datetime:
    w, i = WINDOWS[name], ist(after)
    cand = datetime.combine(i.date(), w.start, IST)
    if cand <= i:
        cand += timedelta(days=1)
    return cand


def is_weekday(d: date) -> bool:
    return d.weekday() < 5


def market_open(now: datetime) -> bool:
    """Weekday 09:15 to 15:30 IST (holidays are not guessed: a holiday only means quotes do not move)."""
    i = ist(now)
    return is_weekday(i.date()) and time(9, 15) <= i.time() < time(15, 30)


def market_hours(now: datetime) -> bool:
    """The span in which price jobs run: a little wider than the session (09:00 to 15:45 IST on weekdays)."""
    i = ist(now)
    return is_weekday(i.date()) and time(9, 0) <= i.time() < time(15, 45)


def in_active_hours(now: datetime, span: Optional[Tuple[int, int]]) -> bool:
    """span = (first hour, last hour) inclusive, IST; None = always."""
    if span is None:
        return True
    return span[0] <= ist(now).hour <= span[1]


def active_elapsed(start: datetime, end: datetime, span: Optional[Tuple[int, int]] = (8, 23)) -> float:
    """Hours between start and end that fall inside the daily active hours (IST, first hour to the end of the last hour). A job that only runs by day is not late for the
    night it is meant to be off: the clock for "how long since it last ran" counts only the hours it was due to be running. span None = every hour counts."""
    if end <= start:
        return 0.0
    if span is None:
        return (end - start).total_seconds() / 3600.0
    a, b = ist(start), ist(end)
    total, day = 0.0, a.date()
    for _ in range(400):
        if day > b.date():
            break
        w0 = datetime.combine(day, time(span[0], 0), IST)
        w1 = datetime.combine(day, time(span[1], 59, 59, 999999), IST)
        lo, hi = max(a, w0), min(b, w1)
        if hi > lo:
            total += (hi - lo).total_seconds()
        day += timedelta(days=1)
    return total / 3600.0


def next_active_start(after: datetime, span: Tuple[int, int]) -> datetime:
    i = ist(after)
    cand = datetime.combine(i.date(), time(span[0], 0), IST)
    return cand if cand >= i else cand + timedelta(days=1)


def is_session(d: date) -> bool:
    """A weekday that is not a listed exchange holiday (finedge_capture.exchange_holidays, the one list). A holiday NOT in the list is still a
    session here, so a day that is really missing keeps warning."""
    from ..finedge_capture import exchange_holidays
    return d.weekday() < 5 and d not in exchange_holidays()


def session_on_or_before(day: date) -> date:
    """`day`, or the nearest earlier session (is_session)."""
    for _ in range(30):
        if is_session(day):
            return day
        day -= timedelta(days=1)
    return day


def previous_session(day: date) -> date:
    """The session before `day` (is_session)."""
    return session_on_or_before(day - timedelta(days=1))


def expected_session(now: datetime) -> date:
    """The latest session that should be complete: today only from 16:00 IST. The one rule for every reader (prism_candles.expected_session is this).
    27 Dec 2026 (for #899): it skipped weekends only, so after Christmas (Friday 25 Dec 2026, an NSE holiday) the candles job waited all weekend for
    "the exchange's 2026-12-25 candles" that would never come; a listed holiday is now no session (is_session)."""
    i = ist(now)
    return session_on_or_before(i.date() if (i.hour, i.minute) >= (16, 0) else i.date() - timedelta(days=1))


def session_ready_at(day: date) -> datetime:
    return datetime.combine(day, READY_AFTER_CLOSE, IST)


def latest_ready(now: datetime) -> Tuple[date, datetime]:
    """The newest trading weekday whose data is final by `now` (18:30 IST of that day), with that moment."""
    d = ist(now).date()
    for _ in range(10):
        if is_weekday(d) and session_ready_at(d) <= now:
            return d, session_ready_at(d)
        d -= timedelta(days=1)
    return d, session_ready_at(d)


def next_ready(after_day: date) -> datetime:
    d = after_day + timedelta(days=1)
    while not is_weekday(d):
        d += timedelta(days=1)
    return session_ready_at(d)


def fmt_ist(t: Optional[datetime]) -> Optional[str]:
    return ist(t).strftime("%d %b %H:%M IST") if t else None


def utc(t: datetime) -> datetime:
    return t.astimezone(timezone.utc)
