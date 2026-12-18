"""The nightly `alt-data` job (task #826, A9): each family read by its routes, in order; anything refused or unreachable recorded with its reason.

Polite: robots.txt is asked before any page or file (world/adapters/robots.py), one request at a time per host with a pause, a per-host cap,
FinLit's own agent (never disguised), at most MAX_FILES release files a family a run, and a release already read is not fetched again
(alt_source.seen_links). A family that fails never stops another."""

from __future__ import annotations

import io
import json
import logging
import time
from pathlib import Path
from datetime import date
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import urlsplit

from . import store
from .readers import Reading, amfi, gst, upi, vehicles

log = logging.getLogger("finlit.altdata")

MAX_FILES = 3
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


async def _read_files(http, family: str, links: Sequence[str], seen: Sequence[str], parse, published_of=None) -> Reading:
    """Fetches the release files not read yet (newest first, at most MAX_FILES) and keeps the checked points of each."""
    todo = [u for u in links if u not in seen][:MAX_FILES]
    r = Reading(family, "ok")
    if not todo:
        r.why = "no new release since the last one read"
        return r
    reasons = []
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
        try:
            pts, bad = parse(pdf_pages(data), u)
        except Exception as e:                     # a file the PDF reader cannot open: recorded, read again never (it is seen)
            pts, bad = [], f"the file could not be read ({type(e).__name__})"
        r.seen.append(u)
        if bad:
            reasons.append(f"{u}: {bad}")
            continue
        r.points.extend(pts)
        m = max(p.month for p in pts)
        if r.month is None or m > r.month:
            r.month, r.link = m, u
    if not r.points and reasons:
        r.state, r.why = "failed", "; ".join(reasons)[:900]
    elif reasons:
        r.why = "; ".join(reasons)[:900]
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
    r = await _read_files(http, vehicles.FAMILY, vehicles.links_in(ans.text, vehicles.LIST), seen, vehicles.parse)
    r.detail["route1"] = route1
    r.why = "; ".join(x for x in (r.why, route1) if x)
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
    want = list(families or ("gst", "vehicles", "amfi", "upi"))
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


