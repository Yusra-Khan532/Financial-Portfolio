"""The nightly `alt-data` job (task #826, A9): each family read by its routes, in order; anything refused or unreachable recorded with its reason.

Polite: robots.txt is asked before any page or file (world/adapters/robots.py), one request at a time per host with a pause, a per-host cap,
FinLit's own agent (never disguised), at most MAX_FILES release files a family a run, and a release already read is not fetched again
(alt_source.seen_links). A family that fails never stops another."""

from __future__ import annotations

import io
import json
import logging
import re
import time
from pathlib import Path
from datetime import date
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import urlsplit

from . import store
from .readers import Reading, amfi, cea, gst, upi, vehicles

log = logging.getLogger("finlit.altdata")

MAX_FILES = 3
VEH_PAGES = 30             # task #893: FADA's maker-wise tables are on the release's last pages (13 pages in November 2026); the snapshot on page 1
FAMILY_ORDER = ("gst", "vehicles", "amfi", "upi", "cea")
FILE_CAP = 8 * 1024 * 1024
LINKS = Path(__file__).with_name("links.json")


def editor_links(family: str) -> List[str]:
    try:
        return [u for u in json.loads(LINKS.read_text()).get(family, []) if isinstance(u, str)]
    except Exception as exc:                       # a broken list never stops the job; the reason is logged
        log.warning("altdata links.json: %s", type(exc).__name__)
        return []


def pdf_pages(data: bytes, pages: int = 4) -> List[str]:
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(data), strict=False)
    out = []
    for i, p in enumerate(rd.pages):
        if i >= pages:
            break
        try:
            out.append(p.extract_text() or "")
        except Exception:
            out.append("")
    return out


async def _allowed(http, url: str) -> Optional[str]:
    """None when robots.txt lets FinLit read the address, else the reason."""
    from ..world.adapters import robots
    try:
        await robots.check(http, url)
        return None
    except Exception as e:
        return str(e) or type(e).__name__


async def _file(http, url: str) -> bytes:
    buf = io.BytesIO()
    await http.download(url, buf, FILE_CAP)
    return buf.getvalue()


async def _read_files(http, family: str, links: Sequence[str], seen: Sequence[str], parse, published_of=None, pages: int = 4) -> Reading:
    """Fetches the release files not read yet (newest first, at most MAX_FILES) and keeps the checked points of each. `parse` gives (points,
    None) or ([], the reason), or (points, None, notes): notes (task #893: a maker table refused, a maker not given) go into the reason
    without failing the release."""
    todo = [u for u in links if u not in seen][:MAX_FILES]
    r = Reading(family, "ok")
    if not todo:
        r.why = "no new release since the last one read"
        return r
    reasons: List[str] = []
    notes: List[str] = []
    for u in todo:
        why = await _allowed(http, u)
        if why:
            reasons.append(f"{u}: {why}")
            continue
        try:
            data = await _file(http, u)
        except Exception as e:
            reasons.append(f"{u}: {e}")
            continue
        extra = None
        try:
            got = parse(pdf_pages(data, pages), u)
            pts, bad = got[0], got[1]
            extra = got[2] if len(got) > 2 else None
        except Exception as e:                     # a file the PDF reader cannot open: recorded, read again never (it is seen)
            pts, bad = [], f"the file could not be read ({type(e).__name__})"
        r.seen.append(u)
        if bad:
            reasons.append(f"{u}: {bad}")
            continue
        if extra:
            notes.append(f"{u}: {extra}")
        r.points.extend(pts)
        m = max(p.month for p in pts)
        if r.month is None or m > r.month:
            r.month, r.link = m, u
    if not r.points and reasons:
        r.state, r.why = "failed", "; ".join(reasons + notes)[:900]
    elif reasons or notes:
        r.why = "; ".join(reasons + notes)[:900]
    return r


def expected_month(today: date) -> date:
    """The newest month whose GST release should be out: the GST Network publishes on the first days of the next month."""
    y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    if today.day < 3:
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return date(y, m, 1)


def _month_in_link(u: str) -> Optional[date]:
    import re
    m = re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[_\-\s]*(20\d\d)", u.lower())
    return date(int(m.group(2)), ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec").index(m.group(1)) + 1, 1) if m else None


async def read_gst(http, seen: Sequence[str], today: Optional[date] = None) -> Reading:
    """Route 1: the GST portal's own news list (JSON), which links each month's release; route 2: the editor's links.json, a fallback the job
    flags as stale when route 1 fails and the newest listed release is older than the month that should be out."""
    links: List[str] = []
    route1 = None
    why = await _allowed(http, gst.NEWS_API)
    if why:
        route1 = f"route 1 (the GST portal's news list): {why}"
    else:
        try:
            ans = await http.get(gst.NEWS_API, conditional=False)
            links = [u for _, u in gst.releases_in_news(ans.text)]
            if not links:
                route1 = "route 1 (the GST portal's news list): no GST revenue release in the list"
        except Exception as e:
            route1 = f"route 1 (the GST portal's news list): {e}"
    listed = [u for u in editor_links("gst") if urlsplit(u).hostname == gst.FILE_HOST]
    for u in listed:                               # route 2: the release files the editor lists (fallback)
        if u not in links:
            links.append(u)
    r = await _read_files(http, gst.FAMILY, links, seen, gst.parse)
    notes = [x for x in (r.why, route1) if x]
    if route1:
        r.detail["route1"] = route1
        newest = max((m for m in (_month_in_link(u) for u in listed) if m), default=None)
        want = expected_month(today or date.today())
        if newest is None or newest < want:
            r.detail["stale"] = True
            notes.append(f"links.json is stale: its newest release is for {newest.strftime('%b %Y') if newest else 'no month'}, "
                         f"while {want.strftime('%b %Y')} should be out; route 1 is failing, so add the new release's link")
            if r.state == "ok" and not r.points:
                r.state = "waiting"
    r.why = "; ".join(notes) or None
    return r


def _unlisted_fada_names() -> List[str]:
    """Task #893: the FADA names the unlisted register reads (A12b), so the vehicles reader reports only names in no list as new."""
    try:
        from ..unlisted import store as unlisted_store
        return list(unlisted_store.source_names(unlisted_store.load_register(), "fada"))
    except Exception as exc:                       # a register that cannot be read never stops the job; the names are then all reported
        log.warning("altdata unlisted register: %s", type(exc).__name__)
        return []


async def read_vehicles(http, seen: Sequence[str]) -> Reading:
    vahan = await _allowed(http, vehicles.VAHAN)
    if vahan is None:
        try:
            await http.get(vehicles.VAHAN, conditional=False)
            vahan = "the dashboard is an interactive application with no file to read; FADA's release, compiled from it, is read instead"
        except Exception as e:
            vahan = f"no answer ({e})"
    route1 = f"route 1 (VAHAN's dashboard): {vahan}"
    why = await _allowed(http, vehicles.LIST)
    if why:
        return Reading(vehicles.FAMILY, "refused", f"{route1}; route 2 (FADA's list): {why}")
    try:
        ans = await http.get(vehicles.LIST, conditional=False)
    except Exception as e:
        return Reading(vehicles.FAMILY, "not_reachable", f"{route1}; route 2 (FADA's list): {e}")
    known = _unlisted_fada_names()
    r = await _read_files(http, vehicles.FAMILY, vehicles.links_in(ans.text, vehicles.LIST), seen,
                          lambda pages, u: vehicles.read_release(pages, u, known), pages=VEH_PAGES)
    r.detail["route1"] = route1
    r.why = "; ".join(x for x in (r.why, route1) if x)
    return r


REFUSED = (401, 403, 418, 429, 451)
CEA_PAUSE_S = 3.0          # task #894: a few seconds between two requests to the same CEA host, on top of Http's own gap


async def _fetch(http, url: str, html: bool) -> tuple:
    """("ok", the bytes or text) | ("absent", why) for a 404 (not out yet) | ("refused", why) | ("unreachable", why). A PDF is streamed into a
    temporary file that stays in memory only while small (CEA's reports are about 35 KB), never a whole large file in memory."""
    import tempfile
    try:
        if html:
            ans = await http.get(url, conditional=False)
            text = ans.text or ""
            if re.search(r"captcha|access\s+denied|unauthori[sz]ed\s+access", text[:20000], re.I):
                return "refused", "the site answered with a captcha or an access-denied page"
            return "ok", text
        with tempfile.SpooledTemporaryFile(max_size=512 * 1024) as tmp:
            await http.download(url, tmp, FILE_CAP)
            tmp.seek(0)
            return "ok", tmp.read()
    except Exception as e:
        status = getattr(e, "status", None)
        if status == 404:
            return "absent", "not out yet (404)"
        if status in REFUSED:
            return "refused", f"answered HTTP {status}"
        return "unreachable", str(e) or type(e).__name__


async def read_cea(http, seen: Sequence[str], today: Optional[date] = None, pause=None) -> Reading:
    """Task #894. For each CEA report (generation, installed capacity, peak demand): the newest complete month first, at most cea.LOOKBACK
    months back; a 404 means not out yet and the month before is tried; the first report that exists is read and checked by its own sums, or
    refused with the reason; a report already read (alt_source.seen_links) is not fetched again. A host that refuses (robots.txt, 401/403/418/
    429/451, a captcha) is not asked again this run, and the refusal is recorded. Route 2, links.json ("cea"), is read only when route 1 finds
    no report in the months tried (CEA moved an address): its links not read yet, newest first."""
    import asyncio
    pause = CEA_PAUSE_S if pause is None else pause
    months = cea.candidates(today or date.today())
    r = Reading(cea.FAMILY, "ok")
    notes: List[str] = []
    refused: Dict[str, str] = {}
    last: Dict[str, float] = {}
    outcomes: List[str] = []
    files = 0
    editor = [u for u in editor_links("cea") if cea.kind_of(u)]

    async def one(part: str, url: str) -> str:
        """"absent" (not out yet: try the month before) or "stop" (read, refused with its reason, or the host refused or did not answer)."""
        nonlocal files
        host = urlsplit(url).hostname or ""
        if host in refused:
            notes.append(f"{part}: not asked, {host} refused this run ({refused[host]})")
            outcomes.append("refused")
            return "stop"
        why = await _allowed(http, url)
        if why:
            if "could not be read" in why:         # robots.txt did not answer: not a refusal, asked again next run
                notes.append(f"{part}: {why}")
                outcomes.append("unreachable")
                return "stop"
            refused[host] = why
            notes.append(f"{part}: {why}")
            outcomes.append("refused")
            return "stop"
        if files >= MAX_FILES:
            notes.append(f"{part}: not read, {MAX_FILES} files this run already")
            return "stop"
        wait = pause - (time.monotonic() - last.get(host, -1e9))
        if wait > 0:
            await asyncio.sleep(wait)
        kind, got = await _fetch(http, url, part == "peak")
        last[host] = time.monotonic()
        if kind == "refused":
            refused[host] = got
            notes.append(f"{part}: {host} {got}; not asked again this run")
            outcomes.append("refused")
            return "stop"
        if kind == "unreachable":
            notes.append(f"{part}: {url}: {got}")
            outcomes.append("unreachable")
            return "stop"
        if kind == "absent" or (part == "peak" and cea.not_out(got)):
            return "absent"                        # CEA's peak page for a month not published carries no all India row
        files += 1
        try:
            pts, bad = cea.parse_peak(got, url) if part == "peak" else (cea.parse_generation if part == "generation" else cea.parse_capacity)(
                cea.pdf_text(got), url)
        except Exception as e:                     # a file the PDF reader cannot open: recorded, read again never (it is seen)
            pts, bad = [], f"the file could not be read ({type(e).__name__})"
        r.seen.append(url)
        if bad:
            notes.append(f"{part}: {url}: {bad}")
            outcomes.append("bad")
            return "stop"
        r.points.extend(pts)
        m = max(p.month for p in pts)
        if r.month is None or m > r.month:
            r.month, r.link = m, url
        outcomes.append("read")
        return "stop"

    for part, link_of in cea.PARTS:
        found = False
        for m in months:
            url = link_of(m)
            if url in seen:
                notes.append(f"{part}: no new report since {m.strftime('%b %Y')}")
                outcomes.append("same")
                found = True
                break
            res = await one(part, url)
            if res == "stop":
                found = True
                break
        if found:
            continue
        newest = months[0].strftime("%b %Y")
        todo = sorted((u for u in editor if cea.kind_of(u) == part and u not in seen),
                      key=lambda u: cea.month_in_link(u) or date.min, reverse=True)
        if todo:
            await one(part, todo[0])
        else:
            notes.append(f"{part}: no report out for {', '.join(m.strftime('%b %Y') for m in months)} (404); "
                         f"if CEA has moved the address, add the new report's link to links.json")
            outcomes.append("waiting")
            r.detail.setdefault("waiting", []).append(part)
            r.detail["expected"] = newest
    r.detail["outcomes"] = outcomes
    if not r.points:                               # nothing new this run: say why, in this order
        if "bad" in outcomes:
            r.state = "failed"
        elif "same" in outcomes:
            r.state = "ok"
        elif "refused" in outcomes:
            r.state = "refused"
        elif "unreachable" in outcomes:
            r.state = "not_reachable"
        elif "waiting" in outcomes:
            r.state = "waiting"
    r.why = "; ".join(notes)[:900] or None
    return r


async def read_upi(http) -> Reading:
    """NPCI's robots.txt is asked each run (the polite check, nothing more). PIB, the Department of Financial Services and RBI refused or did not
    answer FinLit's reader on 18 Dec 2026 and are not asked again: a refusal is recorded, never worked around."""
    a = await _allowed(http, upi.NPCI)
    if a is None:
        return Reading(upi.FAMILY, "waiting", f"NPCI ({upi.NPCI}) now lets automated readers in (robots.txt); its reader is the next step")
    return Reading(upi.FAMILY, "refused", f"route 1, NPCI: {a}; route 2, {upi.PRESS_REFUSAL}; route 3, RBI: {upi.RBI_REFUSAL}")


async def run(st, families: Optional[Sequence[str]] = None, http=None, clock=time.monotonic) -> Dict[str, Any]:
    """Reads every family (or the ones named) once; returns the counts by family for the job's record."""
    from ..world.adapters.http import Http

    t0 = clock()
    want = list(families or FAMILY_ORDER)
    own = http is None
    http = http or Http()
    out: Dict[str, Any] = {"families": {}}
    try:
        for fam in want:
            try:
                async with st.pool.acquire() as conn:
                    seen = await store.seen_links(conn, fam)
                if fam == "gst":
                    r = await read_gst(http, seen)
                elif fam == "vehicles":
                    r = await read_vehicles(http, seen)
                elif fam == "upi":
                    r = await read_upi(http)
                elif fam == "cea":
                    r = await read_cea(http, seen)
                elif fam == "amfi":
                    async with st.pool.acquire() as conn:
                        pts = await amfi.read(conn)
                    r = Reading("amfi", "ok" if pts else "waiting", None if pts else "FinLit's copy of AMFI's monthly report holds no month yet",
                                pts, pts[0].link if pts else None, max((p.month for p in pts), default=None))
                else:
                    continue
            except Exception as e:                 # one family failing never stops the others
                log.warning("alt-data %s: %s", fam, e)
                r = Reading(fam, "failed", f"{type(e).__name__}: {str(e)[:300]}")
            async with st.pool.acquire() as conn:
                async with conn.transaction():
                    put = await store.put_points(conn, r.points) if r.points else {"added": 0, "revised": 0, "same": 0}
                    await store.record_family(conn, fam, r.state, r.why, r.link, r.month, r.seen, put["added"] + put["revised"])
            out["families"][fam] = {"state": r.state, "why": r.why, "month": r.month.isoformat()[:7] if r.month else None, **put}
    finally:
        if own:
            await http.close()
    out["minutes"] = round((clock() - t0) / 60, 2)
    bad = [f for f, v in out["families"].items() if v["state"] in ("failed", "not_reachable")]
    out["status"] = "partial" if bad and len(bad) == len(out["families"]) else "ok"
    if out["status"] == "partial":
        out["why"] = "no family could be read this run: " + ", ".join(bad)
    return out


