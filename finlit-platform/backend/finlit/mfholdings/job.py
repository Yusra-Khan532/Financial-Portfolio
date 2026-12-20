"""Task #892: the nightly `mf-holdings` job, and where its figures are kept.

Mutual funds' share of each company, from the company's own quarterly shareholding pattern filed with the exchanges (Table III, Institutions
(Domestic) > Mutual Funds; reader.py). The data provider's shareholding payload has domestic institutions only as a total (finedge_capture.py
`shareholdings:pattern`), so the figure is read from the filing itself.

Which filings: the shareholding-pattern announcements FinLit's filing feed already holds (feed_items, any listed company, the exchange's own
link), newest first. Nothing is listed at an exchange. Each file is fetched at most once, by a fetcher stricter than the other filing readers:

  * robots.txt of the host is read first, with the agent that fetches the file, and obeyed for the exact path; a robots.txt that is refused or
    forbids the path means nothing more is asked of that host in this run;
  * one request at a time, a pause before each, an honest agent naming FinLit (flows.USER_AGENT), TLS verified, https exchange hosts only;
  * the first 401, 403 or 429, or a bot challenge, stops that host for the run: no retry, no other address, no relay. The filing stays pending and
    is asked again on a later night (once, after robots.txt is read again);
  * a byte cap, a request budget, and a deadline (--max-minutes) after which no new file is started.

Where the figure is kept (no new table): alt_point (migration 308), series `shp_mf:<SYMBOL>`, month = the first day of the quarter-end month,
value = the Mutual Funds % of (A+B+C2), unit "% of shares", family `shp_mf`, link = the filing, published = the filing date, checked = the
reader's checks, read_at = when it was read. A value is never changed in place: a revised filing supersedes the old row (superseded_at), as for
every alt_point series. The alt-data pages list only their own series (altdata/series.py), so these rows never appear there.
The source's state is the alt_source row `shp_mf` (ok, refused with the reason, ...); the filings already handled are kept per filing month in
alt_source rows `shp_mf/YYYY-MM` (seen_links), so a run continues where the last one stopped and never asks for a file twice. A file that
failed for a passing reason (the network, a refusal, the deadline) is not marked and is asked again later.

Light: one file in memory at a time (at most PDF_CAP), only the first PAGES pages read; measured in tests/test_mf_holdings_892.py
(test_the_job_stays_small) and docs/JOBS.md."""

from __future__ import annotations

import asyncio
import gc
import io
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from . import reader

log = logging.getLogger("finlit.mfholdings")

FAMILY = "shp_mf"
SERIES_PREFIX = "shp_mf:"
UNIT = "% of shares"
RULES = "mf-holdings reader v1"
PDF_CAP = 6 * 1024 * 1024        # a shareholding pattern is 5 to 15 pages, well under 1 MB; a scanned one a few MB
PAGES = 12                       # Table I and Table III are on the first pages
PAUSE = 2.0                      # seconds before every request, to any host
MAX_REDIRECTS = 3
HOST_OK = re.compile(r"^(?:[a-z0-9-]+\.)*(?:nseindia\.(?:com|in)|bseindia\.com)$")
CHALLENGE = re.compile(rb"captcha|cf-chl|challenge-platform|access denied|are you a robot|enable javascript", re.I)
REFUSE_STATUS = (401, 403, 429)
GONE_STATUS = (404, 410)

PENDING_SQL = r"""
SELECT f.id, f.symbol, f.link, f.item_date, f.title FROM feed_items f
WHERE f.source = $1 AND f.symbol IS NOT NULL AND f.item_date >= $2 AND f.link ~* '^https://([a-z0-9-]+\.)*(nseindia\.(com|in)|bseindia\.com)/'
  AND (f.title ~* 'share ?holding pattern|shareholding for the (period|quarter)|regulation 31 ?\( ?1 ?\)|reg\. ?31 ?\( ?1 ?\)'
       OR coalesce(f.category, '') ~* 'share ?holding pattern')
  AND f.link NOT IN (SELECT link FROM alt_point WHERE family = 'shp_mf')
  AND f.link NOT IN (SELECT unnest(seen_links) FROM alt_source WHERE family LIKE 'shp\_mf/%')
ORDER BY f.item_date DESC, f.id DESC LIMIT $3"""


# ---------------------------------------------------------------------------------------------- the fetcher
class Refused(Exception):
    """The host refused (robots.txt, 401/403/429, a bot challenge): nothing more is asked of it in this run."""


class Gone(Exception):
    """404 or 410: the file is not there (a settled answer: not asked again)."""


class Spent(Exception):
    """The run's request budget is used."""


@dataclass
class Fetcher:
    budget: int = 80
    pause: float = PAUSE
    transport: Optional[httpx.AsyncBaseTransport] = None
    sleep: Callable[[float], Any] = asyncio.sleep
    agent: str = ""
    log: List[Tuple[str, int]] = field(default_factory=list)       # every request made: (url, status or 0 for a network error)
    refused: Dict[str, str] = field(default_factory=dict)          # host -> why it is not asked again in this run
    _robots: Dict[str, Optional[RobotFileParser]] = field(default_factory=dict)
    _client: Optional[httpx.AsyncClient] = None

    def __post_init__(self):
        if not self.agent:
            from ..flows import USER_AGENT          # FinLit's data agent: "FinLit-data/1.0 (+https://finlitventures.com)"
            self.agent = USER_AGENT
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0), transport=self.transport, follow_redirects=False,
                                         headers={"User-Agent": self.agent, "Accept": "application/pdf,text/html;q=0.8,*/*;q=0.5"})

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()

    @staticmethod
    def host_ok(url: str) -> bool:
        p = urlsplit(url)
        return p.scheme == "https" and bool(HOST_OK.match((p.hostname or "").lower())) and p.port in (None, 443)

    async def _one(self, url: str, cap: int) -> Tuple[int, bytes, httpx.Headers]:
        """One GET, after the pause; the body is read up to `cap` bytes."""
        if len(self.log) >= self.budget:
            raise Spent()
        await self.sleep(self.pause)
        try:
            async with self._client.stream("GET", url) as r:
                body = bytearray()
                async for chunk in r.aiter_bytes():
                    body += chunk
                    if len(body) > cap:
                        self.log.append((url, r.status_code))
                        raise ValueError(f"the file is larger than {cap // (1024 * 1024)} MB")
                self.log.append((url, r.status_code))
                return r.status_code, bytes(body), r.headers
        except httpx.TransportError:
            self.log.append((url, 0))
            raise

    async def _allowed(self, url: str) -> None:
        host = (urlsplit(url).hostname or "").lower()
        if host in self.refused:
            raise Refused(self.refused[host])
        if host not in self._robots:
            try:
                status, body, _ = await self._one(f"https://{host}/robots.txt", 512 * 1024)
            except httpx.TransportError as e:
                self.refused[host] = f"robots.txt not reachable ({type(e).__name__})"
                raise Refused(self.refused[host]) from None
            if status in REFUSE_STATUS or (status == 200 and CHALLENGE.search(body[:4000]) and b"user-agent" not in body[:4000].lower()):
                self.refused[host] = f"robots.txt refused ({status})" if status != 200 else "robots.txt answered with a bot challenge"
                raise Refused(self.refused[host])
            rp: Optional[RobotFileParser] = None
            if status == 200:
                rp = RobotFileParser()
                rp.parse(body.decode("utf-8", "replace").splitlines())
            elif status >= 500:
                self.refused[host] = f"robots.txt not readable ({status})"
                raise Refused(self.refused[host])
            self._robots[host] = rp                     # 404: the host sets no rules
        rp = self._robots[host]
        if rp is not None and not rp.can_fetch(self.agent, url):
            self.refused[host] = f"robots.txt disallows {urlsplit(url).path}"
            raise Refused(self.refused[host])

    async def get(self, url: str, cap: int = PDF_CAP) -> Tuple[bytes, str]:
        """(body, content type) of an exchange file. Raises Refused (the host is left for the run), Gone, Spent, ValueError, httpx errors."""
        for _ in range(MAX_REDIRECTS + 1):
            if not self.host_ok(url):
                raise ValueError("not an https exchange address")
            await self._allowed(url)
            status, body, headers = await self._one(url, cap)
            host = (urlsplit(url).hostname or "").lower()
            if status in (301, 302, 303, 307, 308) and headers.get("location"):
                url = urljoin(url, headers["location"])
                continue
            if status in REFUSE_STATUS:
                self.refused[host] = f"refused the file ({status})"
                raise Refused(self.refused[host])
            if status in GONE_STATUS:
                raise Gone(f"{status}")
            if status != 200:
                raise ValueError(f"answered {status}")
            if not body.startswith(b"%PDF") and CHALLENGE.search(body[:20000]) and b"mutual fund" not in body[:200000].lower():
                self.refused[host] = "answered with a bot challenge"
                raise Refused(self.refused[host])
            return body, headers.get("content-type") or ""
        raise ValueError("too many redirects")


# ---------------------------------------------------------------------------------------------- reading one file
def text_of(body: bytes, ctype: str) -> Tuple[str, str]:
    """(text, kind) of a fetched filing: a PDF's first PAGES pages, or an HTML view as one line per table row. kind: pdf | html | other."""
    if body.startswith(b"%PDF"):
        from pypdf import PdfReader
        rd = None
        try:
            rd = PdfReader(io.BytesIO(body), strict=False)
            if rd.is_encrypted and not rd.decrypt(""):
                return "", "pdf"
            pages = []
            for i, p in enumerate(rd.pages):
                if i >= PAGES:
                    break
                try:
                    pages.append((p.extract_text() or "").replace("\x00", ""))
                except Exception:
                    pages.append("")
            return "\n".join(pages), "pdf"
        except Exception as exc:
            log.info("could not read a shareholding-pattern PDF: %s", type(exc).__name__)
            return "", "pdf"
        finally:
            # pypdf's reader sits in reference cycles holding a copy of the file and its streams: without this, a run of 60 files of 6 MB kept
            # about 90 MB alive until the cycle collector ran (measured 20 Dec 2026); now only the file in hand is ever held
            if rd is not None:
                try:
                    rd.close()
                except Exception:   # nosec B110 - closing an in-memory stream; nothing to report
                    pass
            del rd
            gc.collect()
    head = body[:2000].lower()
    if "html" in (ctype or "").lower() or b"<html" in head or b"<table" in head:
        return reader.html_lines(body.decode("utf-8", "replace")), "html"
    return "", "other"


def read_filing(body: bytes, ctype: str, title: str, filed: Optional[date]) -> reader.Reading:
    """The checked Mutual Funds line of one fetched filing, its quarter settled from the filing (or its announcement's title)."""
    text, kind = text_of(body, ctype)
    if kind == "other":
        return reader.Reading(refused="not a PDF or an HTML page (an XBRL file is not read by this reader)")
    r = reader.read(text)
    if r.refused:
        return r
    said = reader.period_of(title or "")
    if r.period and said and said != r.period:
        r.refused, r.pct = f"the filing says {r.period.isoformat()} but its announcement says {said.isoformat()}", None
        return r
    r.period = r.period or said
    if r.period is None:
        r.refused, r.pct = "the quarter the pattern is for is not stated", None
        return r
    if filed and r.period > filed:
        r.refused, r.pct = f"the quarter end {r.period.isoformat()} is after the filing date {filed.isoformat()}", None
    return r


# ---------------------------------------------------------------------------------------------- the store (alt_point, alt_source)
def series_key(symbol: str) -> str:
    return SERIES_PREFIX + symbol.strip().upper()


def quarter_label(d: date) -> str:
    return d.strftime("%b %Y")


def quarter_end_of(month: date) -> date:
    return date(month.year, month.month, reader.QUARTER_DAY[month.month])


async def put(conn, symbol: str, period: date, pct: float, link: str, published: Optional[date], checked: str) -> str:
    """Keeps one quarter's figure: added, same (already current) or revised (the old row superseded, never overwritten)."""
    key, month = series_key(symbol), date(period.year, period.month, 1)
    cur = await conn.fetchrow("SELECT id, value FROM alt_point WHERE series = $1 AND month = $2 AND superseded_at IS NULL", key, month)
    if cur is not None and abs(float(cur["value"]) - pct) < 1e-9:
        return "same"
    if cur is not None:
        await conn.execute("UPDATE alt_point SET superseded_at = now() WHERE id = $1", cur["id"])
    await conn.execute("INSERT INTO alt_point (series, month, value, unit, family, link, published, checked) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
                       key, month, pct, UNIT, FAMILY, link, published, checked[:900])
    return "revised" if cur is not None else "added"


async def mark_seen(conn, item_date: date, link: str) -> None:
    """A filing handled for good (read, or settled as unreadable): kept in its filing month's row, so no run asks for it again."""
    from ..altdata.store import record_family
    await record_family(conn, f"{FAMILY}/{item_date:%Y-%m}", "ok", None, seen=[link])


async def points(conn, symbol: str, quarters: int = 12) -> List[Dict[str, Any]]:
    """One company's stored quarters, newest first."""
    rows = await conn.fetch("SELECT month, value, link, published, checked, read_at FROM alt_point WHERE series = $1 AND superseded_at IS NULL "
                            "ORDER BY month DESC LIMIT $2", series_key(symbol), quarters)
    return [{"quarter": quarter_label(r["month"]), "periodEnd": quarter_end_of(r["month"]).isoformat(), "value": round(float(r["value"]), 2),
             "link": r["link"], "filed": r["published"].isoformat() if r["published"] else None,
             "readAt": r["read_at"].isoformat(timespec="seconds"), "checked": r["checked"]} for r in rows]


async def series_for(conn, symbols: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    """{symbol: {"periods": ["Jun 2026", ...] oldest first, "values": [...], "links": [...]}} for the screen (one read)."""
    if not symbols:
        return {}
    rows = await conn.fetch("SELECT series, month, value, link FROM alt_point WHERE series = ANY($1::text[]) AND superseded_at IS NULL ORDER BY series, month",
                            [series_key(s) for s in symbols])
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        d = out.setdefault(r["series"][len(SERIES_PREFIX):], {"periods": [], "values": [], "links": []})
        d["periods"].append(quarter_label(r["month"]))
        d["values"].append(round(float(r["value"]), 2))
        d["links"].append(r["link"])
    return out


async def source_state(conn) -> Dict[str, Any]:
    r = await conn.fetchrow("SELECT state, why, last_try, last_ok, last_month, last_link, points FROM alt_source WHERE family = $1", FAMILY)
    if r is None:
        return {"state": "waiting", "why": "the reader has not run yet"}
    return {"state": r["state"], "why": r["why"], "lastTry": r["last_try"].isoformat(timespec="seconds") if r["last_try"] else None,
            "lastOk": r["last_ok"].isoformat(timespec="seconds") if r["last_ok"] else None,
            "lastQuarter": quarter_label(r["last_month"]) if r["last_month"] else None, "figures": r["points"]}


# ---------------------------------------------------------------------------------------------- the run
async def run(store, limit: int = 60, max_minutes: float = 8.0, lookback_days: int = 200, fetcher: Optional[Fetcher] = None,
              clock=time.monotonic) -> Dict[str, Any]:
    """Reads up to `limit` shareholding-pattern filings not handled yet, newest first, until `max_minutes`; the next run continues."""
    from ..altdata.store import record_family
    from ..feed import FILING_SOURCE

    t0 = clock()
    async with store.pool.acquire() as conn:
        todo = await conn.fetch(PENDING_SQL, FILING_SOURCE, date.today() - timedelta(days=lookback_days), limit)
    counts: Dict[str, Any] = {"filings": len(todo), "read": 0, "added": 0, "revised": 0, "same": 0, "unreadable": 0, "gone": 0, "failed": 0,
                              "hostLeft": 0}
    reasons: Dict[str, int] = {}
    own = fetcher is None
    f = fetcher or Fetcher(budget=limit + 10)
    stop: Optional[str] = None
    newest: Optional[date] = None
    last_link: Optional[str] = None
    try:
        for row in todo:
            if (clock() - t0) / 60 >= max_minutes:
                stop = f"time budget of {max_minutes:g} min used"
                break
            host = (urlsplit(row["link"]).hostname or "").lower()
            if host in f.refused:
                counts["hostLeft"] += 1
                continue
            try:
                body, ctype = await f.get(row["link"])
            except Spent:
                stop = "request budget used"
                break
            except Refused as e:
                counts["hostLeft"] += 1
                reasons[str(e)] = reasons.get(str(e), 0) + 1
                continue
            except Gone as e:
                async with store.pool.acquire() as conn:
                    await mark_seen(conn, row["item_date"], row["link"])
                counts["gone"] += 1
                reasons[f"not on the exchange ({e})"] = reasons.get(f"not on the exchange ({e})", 0) + 1
                continue
            except Exception as e:       # the network, a file over the cap: asked again on a later night
                counts["failed"] += 1
                reasons[type(e).__name__] = reasons.get(type(e).__name__, 0) + 1
                continue
            reading = read_filing(body, ctype, row["title"], row["item_date"])
            del body
            async with store.pool.acquire() as conn:
                async with conn.transaction():
                    if reading.pct is not None and not reading.refused:
                        checked = f"{RULES}, {reading.form}: " + reading.checked()
                        res = await put(conn, row["symbol"], reading.period, reading.pct, row["link"], row["item_date"], checked)
                        counts[res] += 1
                        counts["read"] += 1
                        if newest is None or reading.period > newest:
                            newest, last_link = reading.period, row["link"]
                    else:
                        counts["unreadable"] += 1
                        why = reading.refused or "nothing kept"
                        reasons[why] = reasons.get(why, 0) + 1
                    await mark_seen(conn, row["item_date"], row["link"])
    finally:
        if own:
            await f.aclose()
    counts["reasons"] = reasons
    counts["requests"] = len(f.log)
    counts["minutes"] = round((clock() - t0) / 60, 2)
    if f.refused:
        counts["hostsLeft"] = dict(f.refused)
    if stop:
        counts["stopped"] = stop
    if counts["read"]:
        state, why = "ok", None
    elif f.refused and not counts["read"]:
        state, why = "refused", "; ".join(f"{h}: {w}" for h, w in sorted(f.refused.items()))
    elif not todo:
        state, why = "waiting", "no new shareholding-pattern filing in the feed"
    else:
        state, why = "failed", "; ".join(sorted(reasons)) or "nothing read"
    async with store.pool.acquire() as conn:
        await record_family(conn, FAMILY, state, why, link=last_link, month=date(newest.year, newest.month, 1) if newest else None,
                            points=counts["added"] + counts["revised"])
    counts["state"] = state
    partial = state in ("refused", "failed") and bool(todo)
    counts["status"] = "partial" if partial else "ok"
    if partial:
        counts["why"] = f"no shareholding pattern could be read: {why}; the filings stay pending and are asked for on a later night"
    return counts
