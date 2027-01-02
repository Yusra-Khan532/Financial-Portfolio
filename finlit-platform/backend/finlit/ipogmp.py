"""IPO grey market premium (GMP) against the actual listing: the record behind "What GMP said vs what actually listed" on the IPO calendar.

The GMP comes from InvestorGain (investorgain.com), the tracker most Indian IPO sites quote, so the figures here match what other platforms show. GMP is an
informal, unofficial price from the grey market: it is not an exchange figure, nobody audits it, and it is shown as InvestorGain recorded it, with their name
and a link. For each listed IPO we keep the last GMP InvestorGain recorded before listing, the issue price, the listing price (the listing-day open the
exchange set, as InvestorGain shows it) and the subscription, and work out:

    GMP said        = last GMP before listing / issue price              (in percent)
    actual listing  = (listing price - issue price) / issue price         (in percent)

Each issue is read from InvestorGain's IPO page (/ipo/<slug>/<id>/). Its GMP page (/gmp/...), read until 17 Dec 2026, has arrived without its data since then
(the figures load later in the browser): nothing was stored for nine days while the job said "ok" (task #931). A run that reads pages and gets nothing now fails.

Pages are read slowly (one at a time, a pause between them) and only once an IPO has listed and its record is complete, plus a nightly look at issues
still in progress. Pure parsing here; the job and the API are below. Describes the past; not a forecast and not a recommendation.
"""

from __future__ import annotations

import html as _html
import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from decimal import Decimal

import asyncio
import logging
import time

log = logging.getLogger("finlit.ipogmp")
UA = "Mozilla/5.0 (compatible; FinLitBot/1.0; +https://finlitventures.com)"

SOURCE_NAME = "InvestorGain"
SOURCE_URL = "https://www.investorgain.com/"
# Two sitemap sections: the GMP pages (a=22) and the IPO pages (a=18). The GMP section leaves out most issues from 2020-21 (MTAR Technologies, Easy Trip,
# Nazara ...); the IPO section has every issue (26 Dec 2026: 1,644 against 1,465, none only in the GMP section), at the same slug and id. So the IPO list must
# answer, and the GMP list only adds an issue the IPO list might leave out.
SITEMAP = "https://www.investorgain.com/google_sitemap_urlredirect.asp?a=18"
SITEMAPS = (SITEMAP, "https://www.investorgain.com/google_sitemap_urlredirect.asp?a=22")
TITLE_TAIL = re.compile(r"\s+(?:SME\s+)?(?:IPO|InvIT|REIT)\s+(?:GMP|Details)\b.*$", re.I | re.S)      # "Oswal Cables IPO Details 2026 Date, Price, ..." -> the name
IST = timezone(timedelta(hours=5, minutes=30))
PAGE_RE = re.compile(r"https://www\.investorgain\.com/(?:gmp|ipo)/([a-z0-9-]+)/(\d+)/")
BAND_PTS = 5.0      # "within the band": the listing gain was within 5 percentage points of what the GMP said


def page_urls(sitemap_xml: str) -> List[Dict[str, Any]]:
    """Every IPO in InvestorGain's sitemap (its GMP pages or its IPO pages): [{id, slug, url}], each once, newest id first; url is always the IPO page."""
    seen: Dict[int, Dict[str, Any]] = {}
    for m in PAGE_RE.finditer(sitemap_xml or ""):
        i, slug = int(m.group(2)), m.group(1)
        seen.setdefault(i, {"id": i, "slug": slug, "url": f"https://www.investorgain.com/ipo/{slug}/{i}/"})
    return sorted(seen.values(), key=lambda x: -x["id"])


def _payload(page: str) -> str:
    """The page's embedded data (the Next.js stream), decoded to plain text."""
    parts = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', page, re.S)
    raw = "".join(parts)
    try:
        return json.loads('"' + raw.replace('\n', '\\n') + '"')
    except Exception:
        return raw.encode("utf-8", "ignore").decode("unicode_escape", "ignore")


def _str(blob: str, key: str) -> Optional[str]:
    m = re.search(r'"%s":"((?:[^"\\]|\\.)*)"' % re.escape(key), blob)
    return _html.unescape(m.group(1)).strip() if m and m.group(1).strip() else None


def _num(s: Optional[str]) -> Optional[float]:
    if s is None:
        return None
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def _array(blob: str, key: str) -> Optional[list]:
    """A JSON array that follows `"key":` in the payload, read by matching brackets."""
    i = blob.find('"%s":[' % key)
    if i < 0:
        return None
    j = blob.index("[", i)
    depth, k, in_str, esc = 0, j, False, False
    while k < len(blob):
        c = blob[k]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(blob[j:k + 1])
                except Exception:
                    return None
        k += 1
    return None


def _ld_props(page: str) -> Dict[str, str]:
    """The page's FinancialProduct properties (GMP, Subscription, Issue Size, Exchange, Sector)."""
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(d, dict) and d.get("@type") == "FinancialProduct":
            return {str(p.get("name")): str(p.get("value")) for p in d.get("additionalProperty") or [] if isinstance(p, dict)}
    return {}


def _daily_gmp(rows: list) -> List[Dict[str, Any]]:
    """The IPO page's GMP table (one row a day) as history points, oldest first, each at the time InvestorGain last updated it ("26-Dec-2026 10:02", India
    time). A row without a readable time or figure is left out: a figure is never kept without its own date."""
    out = []
    for h in rows:
        if not isinstance(h, dict) or h.get("gmp") in (None, ""):
            continue
        v = _num(str(h["gmp"]))
        try:
            t = datetime.strptime(str(h.get("last_updated") or "").strip(), "%d-%b-%Y %H:%M").replace(tzinfo=IST).astimezone(timezone.utc)
        except ValueError:
            continue
        if v is not None:
            out.append({"t": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "gmp": v})
    return sorted(out, key=lambda p: p["t"])


def parse_page(page: str, ig_id: int, url: str) -> Optional[Dict[str, Any]]:
    """One IPO's record from its InvestorGain page, or None when the page is not an IPO page we can read.
    `listed` is False while the issue has not listed yet (no listing price): such a record is not on the chart."""
    blob = _payload(page)
    props = _ld_props(page)
    name = None
    m = re.search(r"<title>(.*?)</title>", page, re.S)
    if m:
        name = TITLE_TAIL.sub("", _html.unescape(m.group(1)).strip()).strip() or None
    issue = _num(_str(blob, "allotment_price")) or _num(_str(blob, "max_price_to_display"))
    if not issue:
        band = _str(blob, "issue_price")
        nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", band or "")]
        issue = max(nums) if nums else None
    lp = _num(_str(blob, "listing_price"))
    ld = _str(blob, "ipo_listing_date")
    listing_date: Optional[date] = None
    if ld:
        try:
            listing_date = datetime.fromisoformat(ld.replace("Z", "+00:00")).date()
        except ValueError:
            listing_date = None
    cat = (_str(blob, "ipo_category_sub") or "").upper()
    board = "sme" if "SME" in cat else "mainboard"
    gd = _array(blob, "gmpData") or []
    last = gd[0] if gd and isinstance(gd[0], dict) else None
    gmp = _num(str(last.get("gmp"))) if last and last.get("gmp") not in (None, "") else None
    hist = []
    for h in _array(blob, "gmpHistoryData") or []:
        if isinstance(h, dict) and h.get("gmp_time") and h.get("gmp") not in (None, ""):
            v = _num(str(h["gmp"]))
            if v is not None:
                hist.append({"t": str(h["gmp_time"]), "gmp": v})
    if not hist:                                     # the IPO page has no reading-by-reading log, only its table of one row a day
        hist = _daily_gmp(gd)
    if not issue or not name:
        return None
    sub = _num(props.get("Subscription"))
    size = _num(props.get("Issue Size")) or _num(_str(blob, "issue_size"))
    listed = lp is not None and lp > 0 and listing_date is not None
    rec = {
        "ig_id": ig_id, "url": url, "name": name[:160], "nse": _str(blob, "nse_cd") or _str(blob, "nse_script_symbol"), "bse": _str(blob, "bse_cd"),
        "isin": _str(blob, "isin"), "board": board, "sector": props.get("Sector") or None, "issue_price": issue, "listing_price": lp if listed else None,
        "listing_date": listing_date, "subscription": sub, "issue_size_cr": size, "gmp": gmp, "gmp_date": (last or {}).get("gmp_date"),
        "history": sorted(hist, key=lambda h: h["t"])[-200:], "listed": listed,
    }
    rec.update(gains(rec))
    return rec


def gains(r: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """GMP said and the actual listing gain, in percent of the issue price, rounded to 0.01."""
    issue, gmp, lp = r.get("issue_price"), r.get("gmp"), r.get("listing_price")
    said = round(gmp / issue * 100, 2) if issue and gmp is not None else None
    actual = round((lp - issue) / issue * 100, 2) if issue and lp else None
    return {"gmp_pct": said, "listing_pct": actual}


def verdict(said: Optional[float], actual: Optional[float]) -> Optional[str]:
    """beat: listed more than BAND_PTS points above what the GMP said; short: more than BAND_PTS below; band: within BAND_PTS either way."""
    if said is None or actual is None:
        return None
    gap = actual - said
    return "beat" if gap > BAND_PTS else "short" if gap < -BAND_PTS else "band"


def fit(points: List[Dict[str, float]]) -> Optional[Dict[str, float]]:
    """Least-squares line of the actual listing gain on what the GMP said: slope and intercept (percentage points)."""
    xs = [p["x"] for p in points]
    ys = [p["y"] for p in points]
    n = len(xs)
    if n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return {"slope": round(slope, 2), "intercept": round(my - slope * mx, 2)}


def summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The figures under the chart: how many, how many beat / fell short / were within the band, how often the direction was right, the typical gap."""
    pts = [r for r in rows if r.get("gmp_pct") is not None and r.get("listing_pct") is not None]
    n = len(pts)
    v = [verdict(r["gmp_pct"], r["listing_pct"]) for r in pts]
    gaps = sorted(abs(r["listing_pct"] - r["gmp_pct"]) for r in pts)
    right = sum(1 for r in pts if (r["gmp_pct"] > 0) == (r["listing_pct"] > 0) or (r["gmp_pct"] == 0 and abs(r["listing_pct"]) <= BAND_PTS))
    return {"count": n, "beat": v.count("beat"), "short": v.count("short"), "band": v.count("band"), "bandPts": BAND_PTS,
            "directionRight": right, "medianGap": round(gaps[n // 2] if n % 2 else (gaps[n // 2 - 1] + gaps[n // 2]) / 2, 1) if n else None,
            "fit": fit([{"x": r["gmp_pct"], "y": r["listing_pct"]} for r in pts])}


# ------------------------------------------------------------------------------------------------ the job: refresh-ipo-gmp
UPSERT = """INSERT INTO ipo_gmp (ig_id, url, name, nse, bse, isin, board, sector, issue_price, listing_price, listing_date, subscription, issue_size_cr,
    gmp, gmp_pct, listing_pct, listed, history, detail, open_date, close_date, fetched_at)
    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18::jsonb,$19::jsonb,$20,$21, now())
    ON CONFLICT (ig_id) DO UPDATE SET url=EXCLUDED.url, name=EXCLUDED.name, nse=EXCLUDED.nse, bse=EXCLUDED.bse, isin=EXCLUDED.isin, board=EXCLUDED.board,
    sector=EXCLUDED.sector, issue_price=EXCLUDED.issue_price, listing_price=EXCLUDED.listing_price, listing_date=EXCLUDED.listing_date,
    subscription=EXCLUDED.subscription, issue_size_cr=EXCLUDED.issue_size_cr, gmp=EXCLUDED.gmp, gmp_pct=EXCLUDED.gmp_pct, listing_pct=EXCLUDED.listing_pct,
    listed=EXCLUDED.listed, history=EXCLUDED.history, detail=COALESCE(EXCLUDED.detail, ipo_gmp.detail), open_date=COALESCE(EXCLUDED.open_date, ipo_gmp.open_date),
    close_date=COALESCE(EXCLUDED.close_date, ipo_gmp.close_date), fetched_at=now()"""


def to_row(r: Dict[str, Any]) -> tuple:
    det = r.get("detail")
    tt = (det or {}).get("timetable") or {}
    d = lambda v: date.fromisoformat(v) if v else None  # noqa: E731
    return (r["ig_id"], r["url"], r["name"], r["nse"], r["bse"], r["isin"], r["board"], r["sector"], r["issue_price"], r["listing_price"], r["listing_date"],
            r["subscription"], r["issue_size_cr"], r["gmp"], r["gmp_pct"], r["listing_pct"], r["listed"], json.dumps(r["history"]),
            json.dumps(det) if det else None, d(tt.get("open")), d(tt.get("close")))


STORED_SQL = "SELECT * FROM ipo_gmp WHERE ig_id = $1"
KEPT = ("nse", "bse", "isin", "sector", "listing_price", "listing_date", "subscription", "issue_size_cr", "gmp")
# Figures that only mean something together (the total is the fresh issue plus the offer for sale): taken as a set, never one new and one old.
SETS = (("totalCr", "freshCr", "ofsCr"), ("totalShares", "freshShares", "ofsShares"))
MIN_READ = 3        # a run that read at least this many pages and could store none has failed


def _json(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


def fill(new: Any, old: Any) -> Any:
    """The newly read value, with whatever the page no longer gives (null, blank, an empty list) kept from the stored one, at every level."""
    if isinstance(new, dict) and isinstance(old, dict):
        out = {k: fill(new.get(k), old.get(k)) for k in {**old, **new}}
        for group in SETS:
            if new.get(group[0]) is not None:
                out.update({k: new.get(k) for k in group if k in out})
        return out
    return old if new is None or new == "" or new == [] or new == {} else new


def join_history(old: List[Dict[str, Any]], new: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The stored GMP log plus the readings newer than its last one. The same figure read again on the same day (India) only moves that day's last time."""
    day = lambda p: datetime.fromisoformat(p["t"].replace("Z", "+00:00")).astimezone(IST).date()  # noqa: E731
    out = sorted((dict(p) for p in old), key=lambda p: p["t"])
    for p in new:
        if out and p["t"] <= out[-1]["t"]:
            continue
        if out and p["gmp"] == out[-1]["gmp"] and day(p) == day(out[-1]):
            out[-1] = dict(p)
        else:
            out.append(dict(p))
    return out[-200:]


def keep(rec: Dict[str, Any], old: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The record to store: what the page gives now, and what we already hold where the page gives nothing. A page never blanks a stored value."""
    if not old:
        return rec
    out = dict(rec)
    for k in KEPT:
        if out.get(k) is None and old.get(k) is not None:
            out[k] = float(old[k]) if isinstance(old[k], Decimal) else old[k]
    out["listed"] = bool(rec["listed"] or old.get("listed"))
    if old.get("listed") and not rec["listed"]:      # listed by the exchange's own file (finlit/ipobhav.py), which InvestorGain has not recorded: its day and price stay
        out.update({k: float(old[k]) if isinstance(old[k], Decimal) else old[k] for k in ("listing_date", "listing_price") if old.get(k) is not None})
    out["history"] = join_history(_json(old.get("history")) or [], rec["history"])
    out["detail"] = fill(rec.get("detail"), _json(old.get("detail")))
    out.update(gains(out))
    return out


def no_price_yet(detail: Optional[Dict[str, Any]], today: date) -> bool:
    """A page that was read well but has nothing to store yet: the issue is announced and its price is not named (not open for bids), or it was withdrawn.
    An issue that has opened must have a price, so a page without one is a page we cannot read."""
    if not detail:
        return False
    opens = (detail.get("timetable") or {}).get("open")
    return bool((detail.get("issue") or {}).get("withdrawn")) or not opens or date.fromisoformat(opens) > today


def no_zero_after_close(rec: Dict[str, Any], today: date) -> Dict[str, Any]:
    """InvestorGain sends 0 for "no figure" (NDR InvIT Trust, task #931). While bidding is open a 0 is real (the first day); after the close it is blank."""
    close = ((rec.get("detail") or {}).get("timetable") or {}).get("close")
    if rec.get("subscription") == 0 and close and date.fromisoformat(close) < today:
        return {**rec, "subscription": None}
    return rec


def outcome(out: Dict[str, Any]) -> Dict[str, Any]:
    """How the run ended, from its counts: failed when it read several pages and could store none, partial when more than half of them gave nothing.
    Issues still without a price (`noPrice`) are read well and count neither way, so a quiet week of announced or withdrawn issues ends ok."""
    empty = out["skipped"] + out["errors"]
    tried = out["stored"] + empty
    if tried >= MIN_READ and out["stored"] == 0:
        return {"status": "failed", "error": f"InvestorGain: {tried} pages read, none could be stored (has the page changed?)"}
    if empty * 2 > tried:
        return {"status": "partial", "pages": {"status": "partial", "why": f"InvestorGain: {empty} of {tried} pages gave nothing that could be stored"}}
    return {"status": "ok"}


# Which stored rows need no new read: listed issues already read with their full record, and issues that closed long ago without listing (withdrawn or
# never listed) read in the last week. Everything else (new pages, issues in progress, rows from before the full record) is read again.
DONE_SQL = """SELECT ig_id FROM ipo_gmp WHERE (listed AND detail IS NOT NULL)
    OR (NOT listed AND close_date < current_date - 45 AND fetched_at > now() - interval '7 days')"""
# Listed mainboard issues NSE has not been asked about, newest first; an issue NSE had no book for is asked again the next day while it is within 30 days
# of listing (the exchange can publish late), then left.
NSE_TODO_SQL = """SELECT ig_id, nse, url FROM ipo_gmp WHERE listed AND board = 'mainboard' AND nse IS NOT NULL AND nse_book IS NULL
    AND (nse_checked_at IS NULL OR (nse_checked_at < now() - interval '1 day' AND listing_date > current_date - 30))
    ORDER BY listing_date DESC NULLS LAST LIMIT $1"""
NSE_SAVE_SQL = "UPDATE ipo_gmp SET nse_book = $2::jsonb, nse_checked_at = now() WHERE ig_id = $1"


async def refresh(store, limit: int = 100, pause_s: float = 2.0, max_minutes: float = 8.0, http=None, nse_limit: int = 40, nse=None) -> Dict[str, Any]:
    """Read InvestorGain's IPO pages we do not have yet, or whose issue had not listed when last read, or that were stored before the full record was
    kept; newest first. One page at a time with a pause, at most `limit` pages and `max_minutes` per run, so the first full history fills over a few runs.
    Then, in the time left, ask NSE for the subscription by category of up to `nse_limit` listed mainboard issues (once each). A page or a symbol that
    cannot be read is skipped and tried again next run; stored records are never removed."""
    import httpx
    from .iporecord import parse_detail
    from .iponse import Nse, ig_subscription_url, parse_ig_subscription
    out = {"seen": 0, "read": 0, "stored": 0, "listed": 0, "withDetail": 0, "noPrice": 0, "skipped": 0, "errors": 0, "nseAsked": 0, "nseBooks": 0, "nseErrors": 0}
    stop = time.monotonic() + max_minutes * 60
    own = http is None
    http = http or httpx.AsyncClient(timeout=40, headers={"User-Agent": UA}, follow_redirects=True)
    try:
        xml = []
        for u in SITEMAPS:                          # the IPO list must answer; the GMP list only adds what it might leave out
            sm = await http.get(u)
            if u == SITEMAP:
                sm.raise_for_status()
            if sm.status_code == 200:
                xml.append(sm.text)
            await asyncio.sleep(pause_s)
        pages = page_urls("\n".join(xml))
        out["seen"] = len(pages)
        async with store.pool.acquire() as conn:
            done = {r["ig_id"] for r in await conn.fetch(DONE_SQL)}
        todo = [p for p in pages if p["id"] not in done][:limit]
        for p in todo:
            if time.monotonic() > stop:
                break
            try:
                res = await http.get(p["url"])
                out["read"] += 1
                if res.status_code != 200:
                    out["errors"] += 1
                    continue
                rec = parse_page(res.text, p["id"], p["url"])
                if rec is None:
                    out["noPrice" if no_price_yet(parse_detail(res.text), datetime.now(IST).date()) else "skipped"] += 1
                else:
                    try:
                        rec["detail"] = parse_detail(res.text)
                    except Exception:
                        log.warning("ipo record of %s not read", p["url"], exc_info=True)
                        rec["detail"] = None
                    async with store.pool.acquire() as conn:
                        old = await conn.fetchrow(STORED_SQL, p["id"])
                        rec = no_zero_after_close(keep(rec, dict(old) if old else None), datetime.now(IST).date())
                        await conn.execute(UPSERT, *to_row(rec))
                    out["stored"] += 1
                    out["listed"] += int(rec["listed"])
                    out["withDetail"] += int(rec["detail"] is not None)
            except Exception:
                log.warning("ipo gmp page %s not read", p["url"], exc_info=True)
                out["errors"] += 1
            await asyncio.sleep(pause_s)
    finally:
        if own:
            await http.aclose()
    if nse_limit > 0 and time.monotonic() < stop:
        async with store.pool.acquire() as conn:
            asks = [dict(r) for r in await conn.fetch(NSE_TODO_SQL, nse_limit)]
        client = nse or Nse(pause_s=pause_s)
        ig = http if not own else httpx.AsyncClient(timeout=40, headers={"User-Agent": UA}, follow_redirects=True)
        nse_down = False
        out.update(igAsked=0, igBooks=0)
        try:
            for a in asks:
                if time.monotonic() > stop:
                    break
                book, nse_answered, ig_answered = None, False, False
                if not nse_down:
                    try:
                        book = await client.ipo(a["nse"])
                        nse_answered = True
                        out["nseAsked"] += 1
                        out["nseBooks"] += int(book is not None)
                    except Exception:
                        log.warning("NSE book of %s not read", a["nse"], exc_info=True)
                        out["nseErrors"] += 1
                        nse_down = out["nseErrors"] >= 3            # NSE is refusing: the rest of this run asks InvestorGain only
                if book is None:
                    # InvestorGain's times subscribed by category (finlit/iponse.parse_ig_subscription), named as its source on the page
                    url = ig_subscription_url(a.get("url"))
                    if url:
                        await asyncio.sleep(pause_s)
                        out["igAsked"] += 1
                        try:
                            res = await ig.get(url)
                            ig_answered = res.status_code in (200, 404)
                            book = parse_ig_subscription(res.text) if res.status_code == 200 else None
                        except Exception:
                            log.warning("InvestorGain subscription of %s not read", a["nse"], exc_info=True)
                        out["igBooks"] += int(book is not None)
                if book is not None or nse_answered or ig_answered:  # neither answered: asked again next run
                    async with store.pool.acquire() as conn:
                        await conn.execute(NSE_SAVE_SQL, a["ig_id"], json.dumps(book) if book else None)
        finally:
            if nse is None:
                await client.aclose()
            if own:
                await ig.aclose()
    out.update(outcome(out))
    return out


# ------------------------------------------------------------------------------------------------ the API: /api/ipos/gmp-record
from fastapi import APIRouter, Query, Request  # noqa: E402
from fastapi.responses import Response  # noqa: E402

router = APIRouter()
RECORD_SQL = """SELECT * FROM ipo_gmp WHERE listed AND gmp_pct IS NOT NULL AND listing_pct IS NOT NULL AND ($1::text IS NULL OR board = $1)
    ORDER BY listing_date DESC"""


@router.get("/api/ipos/gmp-record")
async def gmp_record(request: Request, board: str = Query("all", pattern="^(all|mainboard|sme)$")) -> Response:
    """Public. Every listed IPO with its last GMP before listing and its actual listing gain, and the figures under the chart. GMP is InvestorGain's."""
    async with request.app.state.store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(RECORD_SQL, None if board == "all" else board)]
        newest = await conn.fetchval("SELECT max(fetched_at) FROM ipo_gmp")
    f = lambda v: float(v) if v is not None else None  # noqa: E731
    pc = lambda a, b: round((a - b) / b * 100, 2) if a is not None and b else None  # noqa: E731
    items = []
    for r in rows:
        issue, d1o, d1c = f(r["issue_price"]), f(r.get("day1_open")), f(r.get("day1_close"))
        lp = d1o or f(r["listing_price"])                     # the exchange's own listing-day open when its file has been read; InvestorGain's otherwise
        lpct = pc(d1o, issue) if d1o else f(r["listing_pct"])
        items.append({"id": r["ig_id"], "name": r["name"], "symbol": r["nse"] or r["bse"], "board": r["board"], "issuePrice": issue, "gmp": f(r["gmp"]), "gmpPct": f(r["gmp_pct"]),
                      "listingPrice": lp, "listingPct": lpct, "day1Close": d1c, "day1ClosePct": pc(d1c, issue),
                      "listingDate": r["listing_date"].isoformat() if r["listing_date"] else None, "subscription": f(r["subscription"]), "issueSizeCr": f(r["issue_size_cr"]),
                      "verdict": verdict(f(r["gmp_pct"]), lpct), "url": r["url"]})
    body = {"board": board, "items": items, "summary": summary([{"gmp_pct": i["gmpPct"], "listing_pct": i["listingPct"]} for i in items]),
            "source": {"name": SOURCE_NAME, "url": SOURCE_URL}, "updatedAt": newest.isoformat() if newest else None,
            "note": "GMP (grey market premium) is an informal, unofficial price from the grey market, as InvestorGain recorded it. It is not an exchange figure."}
    return Response(json.dumps(body, default=str), media_type="application/json", headers={"Cache-Control": "public, max-age=600"})
