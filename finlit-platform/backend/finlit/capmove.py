"""Task #935, step C3 (26 Dec 2026): the market value on the day of a bonus or a split.

The market value is price x share count. Between two counts it moves with the price, which is right on every day but one: after a 1:1 bonus the price
halves and the shares double, and a value moved with the price halves too. The new count is not there that day: Utssav CZ Gold's record date was
16 Dec 2026, its new shares were allotted on the 17th, so even a file dated the ex-day can hold the new price with the old count.

THE RULE. The value is held back ("not available, being checked") from the first price that
  - is 30% or more below, or 43% or more above, the price held before it (JUMP: a 1:1 bonus, a split, a consolidation; a normal share cannot move
    that far in a day, a price band stops most at 20%; two prices more than GAP_DAYS apart are not judged), or
  - is of a record date for a bonus or split that the company announced (`actionDays`, read from its notices at each build): a 1:10 bonus moves the
    price by 9% only and would pass unseen;
and until a provider's count of that day or later
  - has changed, and makes the value continuous with the last good one (within the same 30%): the new shares are in; or
  - is still what it was: after WAIT_DAYS when the company has a notice of a bonus, a split or a scheme around that day (its new shares can take a
    week), after WAIT_SESSIONS trading days when it has none (a real fall is exactly when people look at a company; the coordinator, 26 Dec 2026). Each
    build reads the notices (`noticed`); until one has, the longer wait holds.
Nothing is worked out from the size of the jump or from the announced ratio: a person or the provider gives the count.

What a quote carries: `sharesDay` (normalize/market.newest_count), `actionDays`, and while held back `capHold` {since, cap, shares, why, notice} with no market value.
The words on the page are neutral: that it is being checked and since when, never a reason.
Pure functions; every place that moves a market value with a price uses `moved`.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))
JUMP = 0.7               # price / the price before it: at or under this, or at or over 1 / this
CHANGED = 0.03           # a count this far from the old one has changed (a 1:20 bonus adds 5%)
WAIT_DAYS = 10
WAIT_SESSIONS = 3
NOTICE_BEFORE, NOTICE_AFTER = 60, 10      # days around the first price in which a notice counts
GAP_DAYS = 7             # two prices further apart than this (a report nobody refreshed, a halt) may differ this much with no action at all
CAP_KEYS = ("marketCapCr", "sharesDay", "capHold", "actionDays")
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_ACTION = re.compile(r"\bbonus\b|\bstock split\b|\bsub-?\s?division\b|\bsplit\b", re.I)
_NOTICE = re.compile(_ACTION.pattern + r"|\bconsolidation of (?:equity )?shares\b|\bscheme of (?:arrangement|amalgamation)\b|\bamalgamation\b|\b(?:de)?-?merger\b", re.I)
_RECORD = re.compile(r"\brecord date\b.{0,160}?\b(\d{1,2})(?:st|nd|rd|th)?[-\s]+([A-Za-z]{3})[a-z]*[-,\s]+(20\d\d)\b", re.I | re.S)


def _day(v: Any) -> Optional[date]:
    try:
        t = datetime.fromisoformat(str(v or ""))
    except ValueError:
        return None
    return (t.astimezone(IST) if t.tzinfo else t).date()


def _iso(d: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(d or "")[:10])
    except ValueError:
        return None


def jumped(before: Any, now: Any) -> bool:
    return bool(before and now and not JUMP < now / before < 1 / JUMP)


def action_days(announcements: Iterable[Any], today: date) -> List[str]:
    """The record dates of a bonus or split in the company's own notices, from WAIT_DAYS ago on. Only a notice that names both is read. Pure."""
    out = set()
    for a in announcements or []:
        text = str(a.get("description") or "") if isinstance(a, dict) else ""
        m = _RECORD.search(text) if _ACTION.search(text) else None
        mon = MONTHS.get(m.group(2).lower()) if m else None
        if not m or not mon:
            continue
        try:
            d = date(int(m.group(3)), mon, int(m.group(1)))
        except ValueError:
            continue
        if d >= today - timedelta(days=WAIT_DAYS):
            out.add(d.isoformat())
    return sorted(out)


def noticed(announcements: Any, since: Any) -> Optional[bool]:
    """Has the company a notice of a bonus, split, consolidation or scheme around the day `since`? None when its notices could not be read. Pure."""
    d0 = _iso(since)
    if d0 is None or not isinstance(announcements, list) or not announcements:
        return None
    for a in announcements:
        d = _iso(a.get("date")) if isinstance(a, dict) else None
        if d and d0 - timedelta(days=NOTICE_BEFORE) <= d <= d0 + timedelta(days=NOTICE_AFTER) and _NOTICE.search(str(a.get("description") or "")):
            return True
    return False


def with_notice(quote: Optional[Dict[str, Any]], announcements: Any) -> Optional[Dict[str, Any]]:
    """The quote with its hold marked by what the notices say; a notice once seen stays seen. Pure."""
    hold = (quote or {}).get("capHold")
    if not hold or hold.get("notice") or hold.get("why") == "action":
        return quote
    got = noticed(announcements, hold.get("since"))
    return quote if got is None else {**quote, "capHold": {**hold, "notice": got}}      # type: ignore[dict-item]


def sessions_after(since: date, day: date) -> int:
    """Trading days after `since` up to and with `day`: weekdays that are not a listed exchange holiday. Pure apart from the list."""
    from .finedge_capture import exchange_holidays
    closed = exchange_holidays()
    n, d = 0, since
    while d < day and n < WAIT_SESSIONS:
        d += timedelta(days=1)
        n += d.weekday() < 5 and d not in closed
    return n


def crossed(held: Dict[str, Any], at: Any) -> bool:
    """Is a new price the first one on or after an announced record date? Pure."""
    a, b = _day(held.get("asOf")), _day(at)
    return bool(a and b and any(d and a < d <= b for d in map(_iso, held.get("actionDays") or [])))


def begin(held: Optional[Dict[str, Any]], price: Any, at: Any) -> Optional[Dict[str, Any]]:
    """The hold in force when `price` (of the time `at`) follows the quote `held`: the one it carries, a new one, or None. Pure."""
    if not held:
        return None
    if held.get("capHold"):
        return held["capHold"]
    p, cap = held.get("price"), held.get("marketCapCr")
    if not p or not cap or not price:
        return None
    since, before = _day(at), _day(held.get("asOf"))
    near = bool(since and before and (since - before).days <= GAP_DAYS)
    why = "jump" if near and jumped(p, price) else "action" if crossed(held, at) else None
    return {"since": since.isoformat(), "cap": cap, "shares": round(cap / p, 6), "why": why} if why and since else None


def ends(hold: Dict[str, Any], count: float, day: Any, price: float) -> bool:
    """Does a provider's count (crore shares, of `day`) end the hold, at the price now shown? Pure."""
    since, d = _iso(hold.get("since")), _iso(day)
    if not since or not d or d < since:
        return False
    if d >= since + timedelta(days=WAIT_DAYS) or (hold.get("notice") is False and abs(count / hold["shares"] - 1) < CHANGED and sessions_after(since, d) >= WAIT_SESSIONS):
        return True
    return abs(count / hold["shares"] - 1) >= CHANGED and not jumped(hold["cap"], count * price)


def moved(held: Dict[str, Any], price: Any, at: Any) -> Dict[str, Any]:
    """The market value fields of `held` at a newer price with no newer count: moved with the price, or held back. Pure."""
    out = {k: held[k] for k in CAP_KEYS if held.get(k) is not None}
    hold = begin(held, price, at)
    if hold:
        out.pop("marketCapCr", None)
        return {**out, "capHold": hold}
    if out.get("marketCapCr") and held.get("price") and price:
        out["marketCapCr"] = round(out["marketCapCr"] * price / held["price"], 2)
    return out


def lay(quote: Dict[str, Any], fields: Dict[str, Any]) -> Dict[str, Any]:
    """Puts the market value fields on a quote exactly as they are: one that is not there is taken off, never left from before (the
    market value stays as None, so every reader sees that there is none)."""
    for k in CAP_KEYS:
        quote.pop(k, None)
    quote.update({"marketCapCr": None, **fields})
    return quote


def note(hold: Dict[str, Any]) -> str:
    since = _iso(hold.get("since"))
    return "Not available, being checked" + (f" since {since.day} {since.strftime('%b %Y')}." if since else ".")


OLD_COUNT_DAYS = 14       # a daily file gives a new count every day; older than this, the page says of which day the count is


def count_note(quote: Dict[str, Any]) -> Optional[str]:
    """Step C2: the words beside a market value whose share count is old (a company no daily file covers), or None. Pure."""
    d, at = _iso(quote.get("sharesDay")), _day(quote.get("asOf"))
    if not quote.get("marketCapCr") or not d or not at or (at - d).days <= OLD_COUNT_DAYS:
        return None
    return f"On the share count of {d.day} {d.strftime('%b %Y')}; shares issued since are not in it."


def on_profile(profile: Dict[str, Any], hold: Dict[str, Any]) -> None:
    profile.update(marketCapCr=None, marketCapSource="checking", marketCapNote=note(hold))
