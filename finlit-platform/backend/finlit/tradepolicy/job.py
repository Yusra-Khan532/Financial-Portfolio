"""The nightly `trade-policy` job (task #884): each family's list read once, the new notices kept; anything refused recorded with its reason.

Polite: FinLit's own agent (world/adapters/http.py, the one the alt-data job uses; never disguised), robots.txt asked before any page
(dgft.gov.in has none: a 404 means every address may be read), one request at a time with GAP_S seconds between two requests to a host, at
most PER_HOST requests a host a run. A family stops at its first refusal (403, 429, robots.txt saying no, a captcha page); a refusal by DGFT's
host also stops the other DGFT lists for the rest of the run (they are recorded as not asked, with the reason). A family failing never stops
another and never fails the run: the run is "partial" with the reason. CBIC is a known refusal (readers/cbic.py): it is recorded each run and
does not make the run partial."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, Sequence
from urllib.parse import urlsplit

from . import store
from .families import DGFT, FAMILIES, KNOWN_REFUSED
from .readers import Reading, cbic, dgft

log = logging.getLogger("finlit.tradepolicy")

GAP_S = 4.0            # seconds between two requests to one host
PER_HOST = 8           # robots.txt and three lists need 4; the cap is a guard
REFUSING = (401, 403, 429)


async def _allowed(http, url: str) -> Optional[str]:
    """None when robots.txt lets FinLit read the address, else the reason."""
    from ..world.adapters import robots
    try:
        await robots.check(http, url)
        return None
    except Exception as e:
        return str(e) or type(e).__name__


def _status(e: Exception) -> Optional[int]:
    return getattr(e, "status", None)


async def read_dgft(http, family: str) -> Reading:
    page = FAMILIES[family]["page"] or ""
    why = await _allowed(http, page)
    if why:
        return Reading(family, "refused", f"{page}: {why}")
    try:
        ans = await http.get(page, conditional=False)
    except Exception as e:
        st = _status(e)
        if st in REFUSING:
            return Reading(family, "refused", f"{page}: DGFT answered HTTP {st}; not asked again this run")
        return Reading(family, "not_reachable", f"{page}: {e}"[:600])
    text = ans.text or ""
    notices, refused_rows = dgft.parse(text, family)
    if notices is None:
        if dgft.captcha(text):
            return Reading(family, "refused", f"{page}: DGFT answered with a captcha page, not the list; FinLit does not get round it")
        return Reading(family, "failed", f"{page}: the page does not have the notifications list's layout (no table 'metaTable'); nothing read")
    r = Reading(family, "ok", None, notices, refused_rows, [page], len(notices) + len(refused_rows))
    if not notices and not refused_rows:
        r.state, r.why = "waiting", f"{page}: the list is empty"
    elif refused_rows:
        r.why = f"{len(refused_rows)} row(s) refused: " + "; ".join(refused_rows[:5])
    return r


async def read_cbic(http) -> Reading:
    try:
        await http.get(cbic.ROBOTS, conditional=False)
    except Exception as e:
        st = _status(e)
        if st is None or st >= 500:              # no TLS handshake that verifies (or no answer): the known refusal stands
            return Reading(cbic.FAMILY, "refused", f"{cbic.REFUSAL}; this run: {str(e)[:200] or type(e).__name__}")
    return Reading(cbic.FAMILY, "waiting", cbic.NOW_VERIFIES)


async def run(st, families: Optional[Sequence[str]] = None, http=None, clock=time.monotonic) -> Dict[str, Any]:
    """Reads every family (or the ones named) once; returns the counts by family for the job's record."""
    from ..world.adapters.http import Http

    t0 = clock()
    want = [f for f in (families or FAMILIES) if f in FAMILIES]
    own = http is None
    http = http or Http(gap_s=GAP_S, per_run=PER_HOST)
    out: Dict[str, Any] = {"families": {}}
    host_refused: Dict[str, str] = {}
    try:
        for fam in want:
            try:
                if fam in DGFT:
                    host = urlsplit(FAMILIES[fam]["page"] or "").hostname or ""
                    if host in host_refused:
                        r = Reading(fam, "refused", f"not asked: {host} refused FinLit earlier this run ({host_refused[host][:200]})")
                    else:
                        r = await read_dgft(http, fam)
                        if r.state == "refused":
                            host_refused[host] = r.why or "refused"
                elif fam == cbic.FAMILY:
                    r = await read_cbic(http)
                else:
                    continue
            except Exception as e:                 # one family failing never stops the others
                log.warning("trade-policy %s: %s", fam, e)
                r = Reading(fam, "failed", f"{type(e).__name__}: {str(e)[:300]}")
            async with st.pool.acquire() as conn:
                async with conn.transaction():
                    put = await store.put_notices(conn, r.notices) if r.notices else {"added": 0, "held": 0, "refused": 0, "refusedWhy": []}
                    why = r.why
                    if put["refused"]:
                        why = "; ".join(x for x in (why, f"the store refused {put['refused']}: " + "; ".join(put["refusedWhy"][:3])) if x)
                    await store.record_family(conn, fam, r.state, why, r.links, r.listed, put["added"], len(r.refused_rows) + put["refused"])
            out["families"][fam] = {"state": r.state, "why": why, "listed": r.listed, "added": put["added"], "held": put["held"],
                                    "refusedRows": len(r.refused_rows) + put["refused"]}
    finally:
        if own:
            await http.close()
    out["minutes"] = round((clock() - t0) / 60, 2)
    out["added"] = sum(v["added"] for v in out["families"].values())
    bad = [f for f, v in out["families"].items() if f not in KNOWN_REFUSED and v["state"] in ("refused", "not_reachable", "failed")]
    out["status"] = "partial" if bad else "ok"
    if bad:
        out["why"] = "not read this run: " + "; ".join(f"{f} ({out['families'][f]['state']}: {(out['families'][f]['why'] or '')[:160]})" for f in bad)
    return out
