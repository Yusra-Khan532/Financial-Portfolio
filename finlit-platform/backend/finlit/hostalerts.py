"""Task #674 (launch pipeline L8, 22 Dec 2026): one mail to the administrators when the server runs short of memory or disk, and one when it is
all right again.

It adds no measuring of its own: memory comes from the one-minute samples the website already keeps (hostwatch.py), the disk from one statvfs
call (storage.disk), and the disk line is the ladder's own (jobs/resources.py DISK_ALERT_PCT). Every CHECK_S one website process looks (a short
lock in Redis, because two website containers run side by side during a deploy). It changes nothing on the server.

Memory. The 2 GB server swaps all day: on 22 Dec 2026, 51 of 60 minutes were over hostwatch.LIMITS while pages were served normally, so those
limits would mail every day. A minute is short here only when less than MEM_SHORT_MB is available or every task waited for memory MEM_FULL_PCT
of the time; the mail goes when MEM_BAD of the last MEM_WINDOW minutes were short. It is over when at most CLEAR_BAD of the last CLEAR_WINDOW
minutes were even near that (MEM_CLEAR_MB, MEM_CLEAR_FULL_PCT): the gap between the two lines stops a mail for every wobble.
Disk. At DISK_ALERT_PCT on DISK_CHECKS checks in a row (a deploy fills the disk for a few minutes); over below DISK_CLEAR_PCT.

Mails. At most one alert a day (Indian date) for each cause, however often it comes and goes; a problem still open a day after its mail is
mailed again. The all-right mail goes once, and only for a problem that was mailed. A mail the provider refuses is tried again at the next checks,
TRIES times a day. The mail holds figures only: no names, addresses or paths.

Settings: HOST_ALERT_EMAIL, one address or several with commas; empty = every active administrator (at most MAX_TO); "-" = no mail. The checks need
HOST_WATCH on. If the whole server is down this cannot mail: that is the outside monitor's work (docs/MONITORING.md)."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from . import hostwatch, storage
from .jobs.resources import DISK_ALERT_PCT, DISK_STOP_WRITES_PCT

log = logging.getLogger("finlit.hostalerts")
IST = ZoneInfo("Asia/Kolkata")

CHECK_S = 300.0
LOCK_KEY, LOCK_S = "hostalerts:lock", 240      # shorter than CHECK_S, so the next check is never skipped
STATE_KEY = "hostalerts:state:"
MEM_SHORT_MB, MEM_FULL_PCT = 100, 20.0
MEM_CLEAR_MB, MEM_CLEAR_FULL_PCT = 130, 10.0
MEM_WINDOW, MEM_BAD = 15, 10
CLEAR_WINDOW, CLEAR_BAD = 30, 3
SPARE_MIN = 10                                 # a window may reach this many minutes further back, for minutes lost to a restart
DISK_CHECKS = 3
DISK_CLEAR_PCT = DISK_ALERT_PCT - 2.0
REPEAT = timedelta(hours=24)
TRIES = 3
MAX_TO = 10
CAUSES = ("memory", "disk")


def _window(samples: List[Dict[str, Any]], n: int, now: datetime) -> List[Dict[str, Any]]:
    """The newest n samples that carry a memory figure and are recent enough to speak for the last n minutes (newest first in)."""
    out = []
    for s in samples:
        try:
            age = now - datetime.fromisoformat(s["t"])
        except (KeyError, TypeError, ValueError):
            continue
        if age <= timedelta(minutes=n + SPARE_MIN) and isinstance(s.get("memAvailMb"), (int, float)):
            out.append(s)
    return out[:n]


def _short(s: Dict[str, Any], mb: float, full: float) -> bool:
    return s["memAvailMb"] < mb or (s.get("memFull") or 0) >= full


def memory(samples: List[Dict[str, Any]], now: datetime) -> Tuple[Optional[str], str]:
    """("over" | "clear" | None, the figures in words). None: between the two lines, or too few samples to say; nothing changes then."""
    w = _window(samples, MEM_WINDOW, now)
    bad = [s for s in w if _short(s, MEM_SHORT_MB, MEM_FULL_PCT)]
    if len(bad) >= MEM_BAD:
        low = min(s["memAvailMb"] for s in w)
        wait = max((s.get("memFull") or 0) for s in w)
        swap = max((s.get("swapUsedMb") or 0) for s in w)
        return "over", (f"In {len(bad)} of the last {len(w)} minutes the server was short of memory. Lowest free memory: {low:.0f} MB "
                        f"(the line is {MEM_SHORT_MB} MB). Longest wait for memory: {wait:.0f}% of the time (the line is {MEM_FULL_PCT:.0f}%). "
                        f"Swap in use: up to {swap:.0f} MB.")
    c = _window(samples, CLEAR_WINDOW, now)
    if len(c) == CLEAR_WINDOW and sum(_short(s, MEM_CLEAR_MB, MEM_CLEAR_FULL_PCT) for s in c) <= CLEAR_BAD:
        mid = sorted(s["memAvailMb"] for s in c)[len(c) // 2]
        return "clear", f"Over the last {CLEAR_WINDOW} minutes the server had about {mid:.0f} MB of memory free."
    return None, ""


def disk(d: Optional[Dict[str, int]]) -> Tuple[Optional[str], str]:
    if not d or not d.get("total"):
        return None, ""
    pct, free = 100.0 * d["used"] / d["total"], d["free"] / 1e9
    text = f"The server disk is {pct:.1f}% full, with {free:.1f} GB free (the line is {DISK_ALERT_PCT:.0f}%)."
    return ("over" if pct >= DISK_ALERT_PCT else "clear" if pct < DISK_CLEAR_PCT else None), text


def step(st: Dict[str, Any], seen: Optional[str], now: datetime, checks: int = 1) -> Tuple[Dict[str, Any], Optional[str]]:
    """(the next state, the mail to send: "alert", "ok" or None). State: open, since, count (checks over in a row), mailed (this problem was
    mailed), last (the last alert mail), day and tries (alert mails tried on that Indian day)."""
    st = dict(st)
    if seen == "clear":
        mail = "ok" if st.get("open") and st.get("mailed") else None
        st.update(open=False, mailed=False, count=0, since=None, okTries=0)
        return st, mail
    if seen == "over":
        st["count"] = min(int(st.get("count") or 0) + 1, checks)
        if not st.get("open") and st["count"] >= checks:
            st.update(open=True, mailed=False, since=now.isoformat(timespec="seconds"))
    elif not st.get("open"):
        st["count"] = 0
    if not st.get("open") or seen != "over":
        return st, None
    today, last = now.astimezone(IST).date().isoformat(), st.get("last")
    if last:
        at = datetime.fromisoformat(last)
        if at.astimezone(IST).date().isoformat() == today or (st.get("mailed") and now - at < REPEAT):
            return st, None
    return st, ("alert" if st.get("day") != today or int(st.get("tries") or 0) < TRIES else None)


def mail_text(cause: str, kind: str, figures: str, since: Optional[str], now: datetime, site_url: str) -> Tuple[str, str]:
    def when(t: datetime) -> str:
        return t.astimezone(IST).strftime("%d %b %Y, %H:%M IST")
    began = when(datetime.fromisoformat(since)) if since else ""
    where = f"See it: {site_url.rstrip('/')}/console (Monitoring)\n" if site_url else "See it: Console, Monitoring\n"
    if kind == "ok":
        name = "memory" if cause == "memory" else "disk space"
        return (f"FinLit server: {name} is all right again",
                f"{figures}\n\nThe problem noted at {began} is over. Nothing needs to be done.\n\nChecked: {when(now)}\n{where}")
    if cause == "memory":
        subject = "FinLit server is short of memory"
        means = ("What it means: pages can be slow or fail while this lasts.\n"
                 "What to do: look in the Console for a long job running now and let it finish or pause it. If the site does not answer, "
                 "follow the first steps in docs/MONITORING.md.")
    else:
        subject = "FinLit server disk is almost full"
        means = (f"What it means: at {DISK_STOP_WRITES_PCT:.0f}% the jobs that store files stop by themselves; a full disk stops the database.\n"
                 "What to do: open Storage in the Console to see what grew. Delete nothing without a checked copy somewhere else.")
    return subject, (f"{figures}\n\n{means}\n\nNoted: {began}\n{where}\n"
                     "There is at most one such mail a day for each cause, and one more when it is all right again.")


async def recipients(pool: Any, settings: Any) -> List[str]:
    own = (getattr(settings, "host_alert_email", "") or "").strip()
    if own == "-":
        return []
    if own:
        return [a.strip() for a in own.split(",") if a.strip()][:MAX_TO]
    async with pool.acquire() as conn:
        return [r["email"] for r in await conn.fetch(
            "SELECT email FROM users WHERE role = 'admin' AND status = 'active' ORDER BY id LIMIT $1", MAX_TO)]


async def _send(mailer: Any, to: List[str], subject: str, body: str) -> int:
    sent = 0
    for a in to:             # one by one: no administrator sees another's address
        try:
            await mailer.send(a, subject, body)
            sent += 1
        except Exception as exc:   # noqa: BLE001
            log.error("host alert mail not sent: %s", type(exc).__name__)      # never the address
    return sent


async def state(redis: Any, cause: str) -> Dict[str, Any]:
    raw = await redis.get(STATE_KEY + cause)
    try:
        st = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        st = {}
    return st if isinstance(st, dict) else {}


async def check(redis: Any, pool: Any, mailer: Any, settings: Any, now: Optional[datetime] = None,
                disk_now: Any = storage.disk) -> Dict[str, Optional[str]]:
    """One look at both causes. {cause: the mail sent, or None}; {} when another website process looked just now or the mail is off."""
    if (getattr(settings, "host_alert_email", "") or "").strip() == "-":
        return {}
    if not await redis.set(LOCK_KEY, "1", nx=True, ex=LOCK_S):
        return {}
    now = now or datetime.now(timezone.utc)
    seen = {"memory": memory(await hostwatch.recent(redis, CLEAR_WINDOW + SPARE_MIN), now), "disk": disk(disk_now())}
    out: Dict[str, Optional[str]] = {}
    for cause in CAUSES:
        what, figures = seen[cause]
        before = await state(redis, cause)
        st, kind = step(before, what, now, DISK_CHECKS if cause == "disk" else 1)
        out[cause] = None
        if kind:
            today = now.astimezone(IST).date().isoformat()
            if kind == "alert":        # written before the mail goes: a process stopped half-way never mails twice
                st.update(day=today, tries=(int(before.get("tries") or 0) if before.get("day") == today else 0) + 1,
                          last=now.isoformat(timespec="seconds"), mailed=True)
            await redis.set(STATE_KEY + cause, json.dumps(st))
            subject, body = mail_text(cause, kind, figures, st.get("since") or before.get("since"), now, getattr(settings, "public_site_url", ""))
            to = await recipients(pool, settings)
            sent = await _send(mailer, to, subject, body)
            log.warning("HOST ALERT %s %s: mailed to %d of %d", cause, kind, sent, len(to))
            if sent:
                out[cause] = kind
            elif kind == "alert":      # nobody got it: put the mail back, for the next check
                st.update(last=before.get("last"), mailed=bool(before.get("mailed")))
            elif int(before.get("okTries") or 0) + 1 < TRIES:      # the all-right mail too: the problem stays open until somebody is told
                st = {**before, "okTries": int(before.get("okTries") or 0) + 1}
        if st != before:
            await redis.set(STATE_KEY + cause, json.dumps(st))
    return out


async def public_state(redis: Any) -> Dict[str, Any]:
    """For Console > Monitoring's data: whether each cause is open and when it was last mailed. No addresses."""
    out = {}
    for cause in CAUSES:
        try:
            st = await state(redis, cause)
        except Exception:   # noqa: BLE001
            st = {}
        out[cause] = {"open": bool(st.get("open")), "since": st.get("since"), "lastMail": st.get("last")}
    return out


async def run(app: Any, interval: float = CHECK_S) -> None:
    """The website's background task. An error skips that check and never ends the watch."""
    while True:
        await asyncio.sleep(interval)
        try:
            store = app.state.store
            await check(store.redis, store.pool, app.state.mailer, app.state.settings)
        except asyncio.CancelledError:
            raise
        except Exception as exc:   # noqa: BLE001
            log.warning("host alerts: check skipped: %s", type(exc).__name__)
