"""Errors today: the website's own errors counted by kind, with nothing personal (task #672, launch pipeline L6 part 2; docs/launch-readiness/PROGRESS.md).

Two sources, counted the same way:
    server    ServerErrors, a pure ASGI middleware: every answer of 500 or more (an unhandled fault, a database or Redis refusal answered 503, a
              deliberate 503), by the route it matched (/api/stocks/{symbol}/report, never the address with its symbol or query), the status and,
              for a fault, the exception's type, its message with the numbers and identifiers taken out, and the FinLit file and line it came from.
              Search Console counted 5xx at 3% of Googlebot's requests (13 Dec 2026); this names the addresses behind them.
              One answer is left out: the readiness check's 503 (/api/ping?ready=1) while a new version warms up or an old one leaves, which is the
              deploy's own signal and hid the real errors (444 of 492 on 23 Dec 2026).
    browser   the reports the website already sends from a visitor's browser (clienterrors.py, POST /api/client-errors, rate-limited): the kind
              (render, chunk, script, promise), the page TYPE, the message the same way, and the top place in the site's own code (file:line:col,
              the build's hash taken out of the file name).

Each error is a fingerprint (source, kind, status, place, cleaned message) whose count for the India day goes up by one. Redis only, three small
hashes a day (errs:day / errs:info / errs:last), kept DAYS_KEPT days, at most MAX_KINDS fingerprints a day (more fold into one "other" row), so an
error storm cannot fill memory. No address with its query, no IP address, no browser string, no member id, no e-mail address is ever kept.

GET /api/admin/errors?day=YYYY-MM-DD    administrators: that day's list, most frequent first, and the last 14 days' totals (Console > Monitoring).
`errors-mail` (finlit/jobs/registry.py, daily from 00:10 IST): the list of the day that just ended, mailed to the team's address (ERRORS_NOTIFY_EMAIL, else the same
mailbox as the page queries, FEEDBACK_NOTIFY_EMAIL), one message a day, through the site's existing mail sender (mailpolicy.py)."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import traceback
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .auth.routes import NO_STORE, Ctx, admin_ctx

log = logging.getLogger("finlit.errortrack")
IST = ZoneInfo("Asia/Kolkata")
DAYS_KEPT = 30
MAX_KINDS = 300             # distinct fingerprints a day; the rest are counted under OTHER
OTHER = "other"
KEY_COUNT, KEY_INFO, KEY_LAST = "errs:day:", "errs:info:", "errs:last:"
PASS_ON = {"__call__", "dispatch", "call_next", "coro", "wrapped_app", "app"}   # middleware and router frames that only pass a request on
SCOPE_PLANNED = "finlit.planned"   # an answer of 500 or more that is the site working as designed (only /api/ping?ready=1 while a process warms up or leaves)
SCOPE_NOTE = "finlit.error"  # an exception handler that answers a fault itself (a 503) names the fault here, so it is counted by its type

# Every pattern is linear in the message's length (bounded parts, no nested repetition), and the message is cut to READ_AT_MOST first, so a long
# or crafted message cannot make the cleaning slow (CodeQL, PR #1801).
READ_AT_MOST = 400
_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,6}")
_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
_WORD = re.compile(r"\w{1,200}")
_HEXCHARS = frozenset("0123456789abcdefABCDEF")
_QUOTED = re.compile(r"'[^']{0,200}'|\"[^\"]{0,200}\"|`[^`]{0,200}`")
_URL = re.compile(r"\bhttps?://\S+")
_NUM = re.compile(r"\d+(?:\.\d+)?")
_CODE = re.compile(r"\b[A-Z][A-Z0-9&.\-]{2,19}\b")     # a company symbol or another upper-case code (TCS, M&M, NIFTY50)
_KEEP = {"HTTP", "HTTPS", "JSON", "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "URL", "API", "SQL", "NULL", "UTF-8", "NAN", "DOM", "CSS", "HTML", "SSL", "TLS", "DNS", "IST", "UTC"}
_SPACE = re.compile(r"\s+")
_ASSET = re.compile(r"/assets/([A-Za-z0-9_.]+?)-[A-Za-z0-9_-]{6,}\.js:(\d+)(?::(\d+))?")
_SEGMENT = re.compile(r"^[a-z][a-z\-_.]{0,40}$")


def _hex_id(m: "re.Match[str]") -> str:
    """A word that is a hex id (letters a-f mixed with digits, optionally 0x...) becomes <id>; any other word stays."""
    w = m.group(0)
    body = w[2:] if w[:2] in ("0x", "0X") else w
    if body and set(body) <= _HEXCHARS and any(c.isdigit() for c in body) and any(c.isalpha() for c in body):
        return "<id>"
    return w


def clean(message: str, limit: int = 160) -> str:
    """The message with what changes from one occurrence to the next (and anything personal) taken out: e-mail addresses, web addresses,
    quoted values, ids, upper-case codes such as company symbols, and numbers. 'Key (email)=(a@b.c) already exists' and 'User 1234 not found' keep their shape and lose their values."""
    s = _EMAIL.sub("<email>", (message or "")[:READ_AT_MOST])
    s = _URL.sub("<url>", s)
    s = _QUOTED.sub("'…'", s)
    s = _UUID.sub("<id>", s)
    s = _WORD.sub(_hex_id, s)
    s = _CODE.sub(lambda m: m.group(0) if m.group(0) in _KEEP else "<code>", s)
    s = _NUM.sub("#", s)
    s = _SPACE.sub(" ", s).strip()
    return s[:limit]


def fingerprint(source: str, kind: str, status: int, where: str, message: str) -> str:
    return hashlib.sha1(f"{source}|{kind}|{status}|{where}|{message}".encode(), usedforsecurity=False).hexdigest()[:12]


def place_of(exc: BaseException) -> str:
    """The deepest frame in FinLit's own code (finlit/...py:line), else the deepest frame's file name and line. Middleware frames (an ASGI
    __call__, dispatch or call_next) only pass the request on, so they are never named as the place."""
    frames = [f for f in (traceback.extract_tb(exc.__traceback__) if exc.__traceback__ else []) if f.name not in PASS_ON]
    own = [f for f in frames if "/finlit/" in f.filename.replace("\\", "/")]
    f = (own or frames or [None])[-1]
    if f is None:
        return ""
    name = f.filename.replace("\\", "/")
    name = "finlit/" + name.split("/finlit/", 1)[1] if "/finlit/" in name else name.rsplit("/", 1)[-1]
    return f"{name}:{f.lineno}"


def browser_place(stack: str) -> str:
    """The first place in the site's own build in a browser stack: 'Company.js:1:2345' (the build hash taken out of the file name)."""
    m = _ASSET.search(stack or "")
    if not m:
        return ""
    return f"{m.group(1)}.js:{m.group(2)}" + (f":{m.group(3)}" if m.group(3) else "")


def route_of(scope: dict) -> str:
    """The route a request matched (method and template); for the website's catch-all page route, its first part and '*' for the rest, so no
    symbol, code or token shows. Never the query."""
    method = str(scope.get("method") or "GET")
    path = getattr(scope.get("route"), "path", None)
    if isinstance(path, str) and path and ":path}" not in path:
        return f"{method} {path}"
    raw = str(scope.get("path") or "/")
    parts = [p if not p or _SEGMENT.match(p) else "*" for p in raw.split("/")]
    return f"{method} {'/'.join(parts)[:120]}"


def page_type(path: str) -> str:
    """A browser page's address reduced to its first part (/stocks/TCS -> /stocks/*), never the rest or the query."""
    p = (path or "/").split("?", 1)[0].split("#", 1)[0]
    parts = [x for x in p.split("/") if x]
    if not parts:
        return "/"
    head = parts[0] if _SEGMENT.match(parts[0]) else "*"
    return "/" + head + ("/*" if len(parts) > 1 else "")


def day_of(now: Optional[datetime] = None) -> str:
    return (now or datetime.now(IST)).astimezone(IST).date().isoformat()


async def record(redis: Any, source: str, kind: str, status: int, where: str, message: str, route: str = "", now: Optional[datetime] = None) -> None:
    """Add one to this error's count for the day. Never raises: counting must not turn into an error of its own."""
    try:
        when = (now or datetime.now(IST)).astimezone(IST)
        day = when.date().isoformat()
        msg = clean(message)
        fp = fingerprint(source, kind, status, where or route, msg)
        kc, ki, kl = KEY_COUNT + day, KEY_INFO + day, KEY_LAST + day
        known, size = await redis.hexists(kc, fp), await redis.hlen(kc)
        if not known and size >= MAX_KINDS:
            fp, info = OTHER, {"source": "mixed", "kind": "other", "status": 0, "route": "", "where": "", "message": f"more than {MAX_KINDS} different errors today"}
        else:
            info = {"source": source, "kind": kind[:20], "status": int(status), "route": route[:140], "where": where[:120], "message": msg}
        info["first"] = when.strftime("%H:%M")
        async with redis.pipeline(transaction=False) as pipe:
            pipe.hincrby(kc, fp, 1)
            pipe.hsetnx(ki, fp, json.dumps(info))
            pipe.hset(kl, fp, when.strftime("%H:%M"))
            for k in (kc, ki, kl):
                pipe.expire(k, DAYS_KEPT * 86400)
            await pipe.execute()
    except Exception:   # nosec B110 - an error counter must never fail or delay an answer
        log.debug("error count skipped", exc_info=True)


class ServerErrors:
    """Pure ASGI middleware: counts every answer of 500 or more, and every fault that escapes the app, by route and fingerprint. It reads only
    the route, the status and the fault; the request and the answer pass through unchanged, and the fault goes on to the site's own handler."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        status = [0]

        async def noting(message: dict) -> None:
            if message.get("type") == "http.response.start":
                status[0] = int(message.get("status") or 0)
            await send(message)

        fault: Optional[BaseException] = None
        try:
            await self.app(scope, receive, noting)
        except Exception as exc:
            fault = exc
            raise
        finally:
            code = status[0] or (500 if fault is not None else 0)
            if code >= 500 and (fault is not None or not scope.get(SCOPE_PLANNED)):
                await self._count(scope, code, fault)

    @staticmethod
    async def _count(scope: dict, code: int, fault: Optional[BaseException]) -> None:
        try:
            app = scope.get("app")
            store = getattr(app.state, "store", None) if app is not None else None
            if store is None:
                return
            route = route_of(scope)
            if fault is not None:
                kind, where, message = type(fault).__name__, place_of(fault), str(fault)
            else:
                kind = str(scope.get(SCOPE_NOTE) or f"HTTP {code}")
                where, message = "", (f"{kind}, answered {code}" if scope.get(SCOPE_NOTE) else f"answered {code}")
            await record(store.redis, "server", kind, code, where or route, message, route)
        except Exception:   # nosec B110 - an error counter must never fail or delay an answer
            log.debug("server error count skipped", exc_info=True)


async def read_day(redis: Any, day: str) -> List[Dict[str, Any]]:
    counts = await redis.hgetall(KEY_COUNT + day)
    if not counts:
        return []
    info, last = await redis.hgetall(KEY_INFO + day), await redis.hgetall(KEY_LAST + day)
    s = lambda v: v.decode() if isinstance(v, bytes) else str(v)   # noqa: E731
    info = {s(k): s(v) for k, v in info.items()}
    last = {s(k): s(v) for k, v in last.items()}
    rows = []
    for k, v in counts.items():
        fp = s(k)
        try:
            meta = json.loads(info.get(fp, "{}"))
        except ValueError:
            meta = {}
        rows.append({"id": fp, "count": int(v), "last": last.get(fp, ""), **{f: meta.get(f, "") for f in ("source", "kind", "status", "route", "where", "message", "first")}})
    return sorted(rows, key=lambda r: (-r["count"], r["source"], r["message"]))


def totals(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    return {"server": sum(r["count"] for r in rows if r["source"] == "server"), "browser": sum(r["count"] for r in rows if r["source"] == "browser"),
            "other": sum(r["count"] for r in rows if r["source"] not in ("server", "browser")), "kinds": len(rows)}


admin = APIRouter(prefix="/api/admin")


@admin.get("/errors")
async def errors_today(request: Request, day: str = Query("", pattern=r"^(\d{4}-\d{2}-\d{2})?$"), ctx: Ctx = Depends(admin_ctx)) -> JSONResponse:
    """One India day's errors (today by default), most frequent first, and the totals of the last 14 days."""
    redis = request.app.state.store.redis
    today = datetime.now(IST).date()
    d = date.fromisoformat(day) if day else today
    rows = await read_day(redis, d.isoformat())
    recent = []
    for i in range(14):
        di = (today - timedelta(days=i)).isoformat()
        recent.append({"day": di, **totals(await read_day(redis, di) if di != d.isoformat() else rows)})
    return JSONResponse({"day": d.isoformat(), "totals": totals(rows), "errors": rows, "recent": recent, "keptDays": DAYS_KEPT,
                         "note": "Counted as they happen: server answers of 500 or more by route, and the errors visitors' browsers report, by kind. "
                                 "Numbers, ids, codes, addresses and quoted values are taken out of each message; nothing identifies a person."}, headers=NO_STORE)


def mail_text(day: str, rows: List[Dict[str, Any]], site_url: str) -> tuple:
    """(subject, text) of the daily mail."""
    t = totals(rows)
    n = t["server"] + t["browser"] + t["other"]
    subject = f"FinLit errors on {day}: {n}" + (f" (server {t['server']}, browsers {t['browser']})" if n else "")
    if not n:
        return subject, f"No errors were counted on {day} (server answers of 500 or more, and errors reported by visitors' browsers).\n\n{site_url}/console?tab=monitoring"
    lines = [f"Errors counted on {day} (India time), most frequent first. {t['kinds']} different errors.", ""]
    for r in rows[:30]:
        place = r["route"] if r["source"] == "server" else r["route"] or "a page"
        lines.append(f"{r['count']:>5} x  {r['source']} {r['kind']}{' ' + str(r['status']) if r['source'] == 'server' else ''}  {place}")
        lines.append(f"        {r['message']}" + (f"  ({r['where']})" if r["where"] and r["where"] != r["route"] else "") + f"  first {r['first']}, last {r['last']}")
    if len(rows) > 30:
        lines.append(f"... and {len(rows) - 30} more in the Console.")
    lines += ["", f"The full list: {site_url}/console?tab=monitoring", "Nothing in this mail identifies a visitor: numbers, ids, codes, addresses and quoted values are taken out."]
    return subject, "\n".join(lines)


def mail_to(settings: Any) -> str:
    """ERRORS_NOTIFY_EMAIL, else the team mailbox of the page queries (FEEDBACK_NOTIFY_EMAIL); "-" switches the mail off. No address is written in code."""
    own = (getattr(settings, "errors_notify_email", "") or "").strip()
    if own == "-":
        return ""
    return own or (getattr(settings, "feedback_notify_email", "") or "").strip()


async def send_daily(redis: Any, mailer: Any, to: str, site_url: str, today: Optional[date] = None) -> Dict[str, Any]:
    """The `errors-mail` job: yesterday's whole list (India day) to the team's address. One message; an empty address sends nothing. It runs just after
    midnight, so the job has the whole next day to find a free moment: from 23:45 it had 15 minutes, and its first mail (22 Dec 2026) was never sent
    because one long job held the queue from 23:27 to 00:18."""
    day = ((today or datetime.now(IST).date()) - timedelta(days=1)).isoformat()
    rows = await read_day(redis, day)
    if not to:
        return {"day": day, "sent": False, "why": "no address set (ERRORS_NOTIFY_EMAIL / FEEDBACK_NOTIFY_EMAIL)", **totals(rows)}
    subject, text = mail_text(day, rows, site_url)
    await mailer.send(to, subject, text)
    return {"day": day, "sent": True, **totals(rows)}
