"""Quota tracking for the AI router (Part 23, docs/WORLD.md): one Redis counter per provider per provider-day, the per-minute cap, the 20% morning
reserve, rests after a 429, and the limits a provider reports in its response headers.

Reset clocks (providers.CLOCKS). A provider's day is the calendar day in its own clock's zone:
  * pacific-midnight: Gemini. Midnight in Los Angeles: 13:30 IST while the US is on standard time (Nov to Mar), 12:30 IST on daylight time.
  * utc-midnight: Workers AI (and OpenRouter's daily free allowance). 00:00 UTC is 05:30 IST.
  * ist-midnight: FinLit's own day.
  * headers: Groq and SambaNova say how many calls are left and when that resets in every answer; FinLit counts them per UTC day as well, and a
    header that says none are left stops calls until the reset it names.

The morning reserve. The 06:30-08:00 IST brief window falls late in Gemini's quota day, so 20% of each provider's daily cap (rounded up) is held
back from every task but the brief until the morning brief has run inside the provider's current day (Part 11 calls `mark_brief`). If no brief has
run by 09:00 IST, the window is over and the reserve is released for the rest of that provider day (D27 in docs/WORLD.md): holding it longer helps
no brief and leaves calls unused.

Counters are taken BEFORE the call (so two calls at once cannot both take the last one) and are not given back once the provider ran the
request (an answer, a timeout, a 5xx or a quota error: it may have counted it). One exception (task #798): a request the provider turned down
before any model ran, HTTP 400, 401, 403 or 404 that is not a quota error (a retired model id, a bad key), gives its call back to the day and
the minute (`give_back`), so a wrong setting cannot spend a provider's whole day without one answer (gemini-card, 18 Dec 2026: 20 of 20 on 404s). If Redis cannot be reached the router still calls (the provider's own 429 then moves the call on) and says so in the log.
"""
from __future__ import annotations

import logging
import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Mapping, Optional, Tuple
from zoneinfo import ZoneInfo

from .. import jsonx
log = logging.getLogger("finlit.ai.quota")

PACIFIC = ZoneInfo("America/Los_Angeles")
IST = ZoneInfo("Asia/Kolkata")
RESERVE_SHARE = 0.20
RELEASE_AT_IST = (9, 0)            # the brief window is 06:30-08:00 IST; a reserve not used by 09:00 IST is released for that provider day
BRIEF_KEY = "ai:brief:last"
OUTCOMES = ("ok", "quota", "error", "invalid")
DAY_TTL = 3 * 86400


def _zone(clock: str):
    return PACIFIC if clock == "pacific-midnight" else IST if clock == "ist-midnight" else timezone.utc


def provider_day(clock: str, now: datetime) -> date:
    """The provider's current quota day, in its own clock."""
    return now.astimezone(_zone(clock)).date()


def day_start(clock: str, now: datetime) -> datetime:
    d = provider_day(clock, now)
    return datetime(d.year, d.month, d.day, tzinfo=_zone(clock)).astimezone(timezone.utc)


def next_reset(clock: str, now: datetime) -> datetime:
    d = provider_day(clock, now) + timedelta(days=1)
    return datetime(d.year, d.month, d.day, tzinfo=_zone(clock)).astimezone(timezone.utc)


def reserve_of(cap: int) -> int:
    return int(math.ceil(cap * RESERVE_SHARE)) if cap and cap > 0 else 0


def reserve_held(clock: str, now: datetime, brief_last: Optional[datetime]) -> bool:
    """Whether the morning reserve is still held in the provider's current day: until a brief has run inside it, or 09:00 IST has passed inside it."""
    start = day_start(clock, now)
    if brief_last is not None and brief_last >= start:
        return False
    ist = now.astimezone(IST)
    release = ist.replace(hour=RELEASE_AT_IST[0], minute=RELEASE_AT_IST[1], second=0, microsecond=0)
    if release > ist:
        release -= timedelta(days=1)
    return release.astimezone(timezone.utc) < start


# ------------------------------------------------------------------------------------------------ what providers say in their headers
_DUR = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")


def _reset_at(value: Optional[str], now: datetime) -> Optional[datetime]:
    """A reset given as a duration ("2m59.56s", "7.66s", "1h2m", "500ms"), seconds from now, or an epoch in seconds or milliseconds."""
    if value is None:
        return None
    v = str(value).strip()
    try:
        n = float(v)
    except ValueError:
        parts = _DUR.findall(v)
        if not parts or "".join(a + b for a, b in parts) != v.replace(" ", ""):
            return None
        secs = sum(float(a) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[b] for a, b in parts)
        return now + timedelta(seconds=secs)
    if n > 1e12:
        return datetime.fromtimestamp(n / 1000, tz=timezone.utc)
    if n > 1e9:
        return datetime.fromtimestamp(n, tz=timezone.utc)
    return now + timedelta(seconds=n)


def header_state(headers: Mapping[str, str], now: datetime) -> Optional[Dict[str, Any]]:
    """The calls left and when they reset, from the usual rate-limit headers (the daily form first)."""
    h = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    for suffix in ("-requests-day", "-requests", ""):
        rem = h.get(f"x-ratelimit-remaining{suffix}")
        if rem is None:
            continue
        try:
            remaining = int(float(rem))
        except ValueError:
            continue
        lim = h.get(f"x-ratelimit-limit{suffix}")
        try:
            limit = int(float(lim)) if lim is not None else None
        except ValueError:
            limit = None
        at = _reset_at(h.get(f"x-ratelimit-reset{suffix}"), now)
        return {"remaining": remaining, "limit": limit, "resetAt": at.isoformat() if at else None, "seenAt": now.isoformat()}
    return None


def _s(v: Any) -> Optional[str]:
    if v is None:
        return None
    return v.decode() if isinstance(v, bytes) else str(v)


class Quota:
    def __init__(self, redis: Any):
        self.redis = redis

    @staticmethod
    def _day_key(row: Mapping[str, Any], now: datetime) -> str:
        return f"ai:q:{row['id']}:{provider_day(row.get('reset_clock') or 'utc-midnight', now).isoformat()}"

    @staticmethod
    def _min_key(row: Mapping[str, Any], now: datetime) -> str:
        return f"ai:m:{row['id']}:{now.astimezone(timezone.utc).strftime('%Y%m%d%H%M')}"

    @staticmethod
    def _out_key(row: Mapping[str, Any], now: datetime) -> str:
        return f"ai:o:{row['id']}:{provider_day(row.get('reset_clock') or 'utc-midnight', now).isoformat()}"

    @staticmethod
    def _x_key(row: Mapping[str, Any], now: datetime) -> str:
        return f"ai:x:{row['id']}:{provider_day(row.get('reset_clock') or 'utc-midnight', now).isoformat()}"

    # ------------------------------------------------------------------------------------------ the morning brief
    async def brief_last(self) -> Optional[datetime]:
        try:
            v = _s(await self.redis.get(BRIEF_KEY))
        except Exception:
            return None
        try:
            return datetime.fromisoformat(v) if v else None
        except ValueError:
            return None

    async def mark_brief(self, now: datetime) -> None:
        await self.redis.set(BRIEF_KEY, now.astimezone(timezone.utc).isoformat(), ex=7 * 86400)

    # ------------------------------------------------------------------------------------------ before a call
    async def blocked(self, row: Mapping[str, Any], now: datetime) -> Optional[Tuple[str, str]]:
        """(outcome, detail) when the provider said to wait (a 429) or its day is spent, else None. Takes nothing."""
        r = self.redis
        rest = _s(await r.get(f"ai:rest:{row['id']}"))
        if rest:
            return "resting", f"Rate-limited; asked again after {rest[11:16]} UTC"
        x = _s(await r.get(self._x_key(row, now)))
        if x:
            return "exhausted", x
        hs = _s(await r.get(f"ai:h:{row['id']}"))
        if hs:
            st = jsonx.loads(hs)
            at = datetime.fromisoformat(st["resetAt"]) if st.get("resetAt") else None
            if st.get("remaining") is not None and st["remaining"] <= 0 and at and at > now:
                return "exhausted", f"The provider reports no calls left until {at.astimezone(IST).strftime('%H:%M')} IST"
        return None

    async def take(self, row: Mapping[str, Any], task: str, now: datetime, brief_last: Optional[datetime] = None) -> Tuple[bool, str, str]:
        """Take one call from the provider's day and minute. (True, "ok", "") or (False, outcome, detail) with nothing taken."""
        try:
            b = await self.blocked(row, now)
            if b:
                return False, b[0], b[1]
            cap = int(row.get("daily_cap") or 0)
            clock = row.get("reset_clock") or "utc-midnight"
            limit = cap
            if cap and task != "brief":
                if brief_last is None:
                    brief_last = await self.brief_last()
                if reserve_held(clock, now, brief_last):
                    limit = cap - reserve_of(cap)
            dk = self._day_key(row, now)
            used = int(await self.redis.incr(dk))
            if used == 1:
                await self.redis.expire(dk, DAY_TTL)
            if cap and used > limit:
                await self.redis.decr(dk)
                if limit < cap:
                    return False, "reserve", f"{limit} of {cap} used; the last {cap - limit} are held for the morning brief"
                return False, "exhausted", f"All {cap} calls of the day used; resets {next_reset(clock, now).astimezone(IST).strftime('%d %b %H:%M')} IST"
            mcap = int(row.get("minute_cap") or 0)
            if mcap:
                mk = self._min_key(row, now)
                m = int(await self.redis.incr(mk))
                if m == 1:
                    await self.redis.expire(mk, 120)
                if m > mcap:
                    await self.redis.decr(mk)
                    await self.redis.decr(dk)
                    return False, "minute", f"{mcap} calls this minute already"
            return True, "ok", ""
        except Exception as e:      # Redis down: call anyway; the provider's own 429 moves the call on
            log.warning("ai quota: counters unavailable (%s); calling %s without them", type(e).__name__, row.get("id"))
            return True, "ok", "counters unavailable"

    async def give_back(self, row: Mapping[str, Any], now: datetime) -> None:
        """Return the call `take` counted, to the day and the minute: the provider turned the request down unread (see the module note)."""
        try:
            dk = self._day_key(row, now)
            if int(_s(await self.redis.get(dk)) or 0) > 0:
                await self.redis.decr(dk)
            if int(row.get("minute_cap") or 0):
                mk = self._min_key(row, now)
                if int(_s(await self.redis.get(mk)) or 0) > 0:
                    await self.redis.decr(mk)
        except Exception:   # nosec B110 - a counter only; the provider's own limits still hold
            pass

    # ------------------------------------------------------------------------------------------ after a call
    async def outcome(self, row: Mapping[str, Any], now: datetime, what: str) -> None:
        try:
            k = self._out_key(row, now)
            await self.redis.hincrby(k, what, 1)
            await self.redis.expire(k, DAY_TTL)
        except Exception:
            pass

    async def quota_hit(self, row: Mapping[str, Any], now: datetime, daily: bool, retry_after: Optional[float], detail: str) -> None:
        """A 429 or quota error: the provider's day is marked spent until its reset (daily), or it rests for retry_after (default 60 s)."""
        try:
            if daily:
                clock = row.get("reset_clock") or "utc-midnight"
                until = next_reset(clock, now)
                ttl = max(60, int((until - now).total_seconds()))
                await self.redis.set(self._x_key(row, now), (detail or "Quota spent")[:200], ex=ttl)
            else:
                secs = max(1, int(retry_after or 60))
                await self.redis.set(f"ai:rest:{row['id']}", (now + timedelta(seconds=secs)).astimezone(timezone.utc).isoformat(), ex=secs)
        except Exception:
            pass
        await self.outcome(row, now, "quota")

    async def note_headers(self, row: Mapping[str, Any], headers: Mapping[str, str], now: datetime) -> None:
        st = header_state(headers, now)
        if not st:
            return
        try:
            await self.redis.set(f"ai:h:{row['id']}", jsonx.dumps(st), ex=2 * 86400)
        except Exception:
            pass

    # ------------------------------------------------------------------------------------------ the facts-only floor (Part 12's usage panel)
    @staticmethod
    def _fo_key(now: datetime) -> str:
        return f"ai:fo:{now.astimezone(IST).date().isoformat()}"

    async def facts_only(self, task: str, now: datetime) -> None:
        """A call that ended on the facts-only result (every provider tried or skipped), counted per task for FinLit's own IST day."""
        try:
            k = self._fo_key(now)
            await self.redis.hincrby(k, task, 1)
            await self.redis.expire(k, DAY_TTL)
        except Exception:   # nosec B110 - a counter for the Console only
            pass

    async def facts_only_today(self, now: datetime) -> Optional[Dict[str, int]]:
        try:
            raw = await self.redis.hgetall(self._fo_key(now)) or {}
        except Exception:
            return None
        return {_s(k): int(_s(v) or 0) for k, v in raw.items()}

    # ------------------------------------------------------------------------------------------ the Console's view
    async def usage(self, row: Mapping[str, Any], now: datetime, brief_last: Optional[datetime]) -> Dict[str, Any]:
        clock = row.get("reset_clock") or "utc-midnight"
        cap = int(row.get("daily_cap") or 0)
        out: Dict[str, Any] = {"day": provider_day(clock, now).isoformat(), "nextReset": next_reset(clock, now).isoformat(), "cap": cap,
                               "minuteCap": int(row.get("minute_cap") or 0), "reserve": reserve_of(cap),
                               "reserveHeld": bool(cap) and reserve_held(clock, now, brief_last)}
        try:
            r = self.redis
            used = int(_s(await r.get(self._day_key(row, now))) or 0)
            minute = int(_s(await r.get(self._min_key(row, now))) or 0)
            raw = await r.hgetall(self._out_key(row, now)) or {}
            outcomes = {_s(k): int(_s(v) or 0) for k, v in raw.items()}
            hs = _s(await r.get(f"ai:h:{row['id']}"))
            blocked = await self.blocked(row, now)
        except Exception:
            return {**out, "used": None, "left": None, "counters": False}
        left = None if not cap else max(0, cap - used)
        left_now = None if not cap else max(0, cap - (out["reserve"] if out["reserveHeld"] else 0) - used)
        return {**out, "used": used, "left": left, "leftNow": left_now, "minuteUsed": minute, "outcomes": {k: outcomes.get(k, 0) for k in OUTCOMES},
                "headers": jsonx.loads(hs) if hs else None, "blocked": {"outcome": blocked[0], "detail": blocked[1]} if blocked else None, "counters": True}
