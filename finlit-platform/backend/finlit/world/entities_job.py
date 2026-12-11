"""The `world-entities` job (worker refresh-world-entities; docs/JOBS.md): keeps the Global Desk's entity dictionary current (Part 2,
docs/WORLD.md). Every night, in this order, each step on its own (one failing never stops the next):

  1. NSE's name-change and symbol-change files, through the relay (NSE refuses some cloud addresses): stored in world_meta, so old names and
     symbols become aliases (a story that still says "Zomato" links ETERNAL). Health on the `nse-name-changes` source row. When NSE does not
     answer, the files stored last time are used.
  2. The tables refresh (world/entities.py refresh): companies, NSE sectors, MCX commodities, indices and the curated file, rebuilt.
  3. Wikidata (world/wikidata.py): the qid of every entity not yet found, then the names in 16 languages of entities not read in 30 days.
     Health on the `wikidata` source row.
  4. GDELT's organisation names in India stories: the whole last IST day of them as the world-gdelt job counted them from every 15-minute
     file (Part 5, world/coverage.py), or, when that job has none to give, GDELT's newest English GKG file through the shared reader
     (world/gdelt.py). A name the dictionary knows is skipped; one that is a near spelling of a known company or body becomes an alias candidate
     (source 'gdelt'); the rest go to the unresolved log.

It stops starting steps 3 and 4 after --max-minutes (the Wikidata step also stops between batches); what was not reached goes first next night.
The result is "ok" when the refresh (2) worked, whatever the outside sources did: their failures are recorded on their own rows.
"""
from __future__ import annotations

import logging
import time
import zipfile
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import entities as E
from . import gdelt as G
from . import matcher as M
from . import wikidata as W
from .adapters.base import SourceError
from .adapters.http import Http
from .resolver import _failed, _succeeded

log = logging.getLogger("finlit.world.entities_job")

NSE_NAMES = "https://nsearchives.nseindia.com/content/equities/namechange.csv"
NSE_SYMBOLS = "https://nsearchives.nseindia.com/content/equities/symbolchange.csv"
HTTP_PER_RUN = 300
GAP_S = 5.0                 # Wikidata answered 429 and 502 to a client that asked every 1-2 s for a minute (seen 6 Dec 2026)


async def _health(store, sid: str, ok: bool, n: int = 0, why: str = "") -> None:
    now = datetime.now(timezone.utc)
    try:
        async with store.pool.acquire() as conn:
            if ok:
                await _succeeded(conn, sid, now, now, n)
            else:
                await _failed(conn, sid, now, why)
    except Exception:
        log.exception("world entities: could not record %s's health", sid)


async def nse_changes(store, http: Http) -> Dict[str, Any]:
    try:
        names = E.parse_name_changes((await http.get(NSE_NAMES, relay=True)).text)
        symbols = E.parse_symbol_changes((await http.get(NSE_SYMBOLS, relay=True)).text)
    except (SourceError, ValueError) as e:
        await _health(store, "nse-name-changes", False, why=str(e))
        return {"status": "failed", "error": str(e)[:200]}
    await E.store_changes(store.pool, names, symbols)
    await _health(store, "nse-name-changes", True, len(names) + len(symbols))
    return {"status": "ok", "names": len(names), "symbols": len(symbols)}


async def wikidata(store, http: Http, deadline: float, clock: Callable[[], float]) -> Dict[str, Any]:
    try:
        q = await W.resolve_qids(store.pool, http, deadline, clock)
        lab = await W.read_labels(store.pool, http, deadline, clock)
    except (SourceError, ValueError) as e:
        await _health(store, "wikidata", False, why=str(e))
        return {"status": "failed", "error": str(e)[:200]}
    await _health(store, "wikidata", True, lab["active"] + lab["candidate"])
    return {"status": "ok", "qids": q, "labels": lab}


async def gdelt_mentions(store, http: Http) -> Tuple[List[E.Mention], str]:
    """The organisation names in India stories: a whole day of them when the world-gdelt job (Part 5, world/coverage.py) kept the last complete
    IST day's counts and they have not been read yet, so no file is fetched twice; otherwise the newest English GKG file, streamed through the
    shared reader (world/gdelt.py)."""
    from . import coverage as C
    kept = await C.take_day_orgs(getattr(store, "redis", None))
    if kept is not None:
        return E.org_mentions_from_counts(kept["counts"]), f"the world-gdelt job's counts for {kept['day']} ({kept.get('files', 0)} files)"
    newest = await G.latest(http, "en")
    if newest is None:
        raise ValueError("the GDELT manifest names no GKG file")
    sink, _n = await G.download(http, "en", newest.at)
    try:
        return E.gdelt_org_mentions(G.lines(sink)), f"the newest file ({G.stamp(newest.at)})"
    finally:
        sink.close()


async def gdelt_names(store, mentions: List[E.Mention]) -> Dict[str, Any]:
    """Sort GDELT's organisation names: known (skipped), near a known name (alias candidate), unknown (the unresolved log)."""
    d = await M.load(store.pool, force=True)
    unknown, cands = [], []
    for m in mentions:
        found = d.lookup(m.text)
        if found is None:
            unknown.append(m)
        elif found.method == "fuzzy":
            cands.append((found.entity_id, m.text))
    if cands:
        async with store.pool.acquire() as conn:
            await conn.executemany(
                "INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, confidence, status) VALUES ($1, $2, $3, 'en', 'gdelt', 0.7, 'candidate') "
                "ON CONFLICT (entity_id, norm, lang) DO NOTHING", [(eid, t.title(), E.norm(t)) for eid, t in cands])
    logged = await E.log_mentions(store.pool, unknown, "gdelt")
    return {"status": "ok", "names": len(mentions), "known": len(mentions) - len(unknown) - len(cands), "candidates": len(cands), "logged": logged}


async def run(store, max_minutes: float = 15.0, http: Optional[Http] = None, clock: Callable[[], float] = time.monotonic) -> Dict[str, Any]:
    started = clock()
    deadline = started + max_minutes * 60
    own = http is None
    http = http or Http(redis=getattr(store, "redis", None), per_run=HTTP_PER_RUN, gap_s=GAP_S)
    out: Dict[str, Any] = {}
    try:
        out["nse"] = await nse_changes(store, http)
        try:
            out["refresh"] = await E.refresh(store.pool)
        except Exception as e:          # the database itself
            log.exception("world entities: refresh failed")
            out["refresh"] = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
        M.forget()
        if clock() < deadline:
            out["wikidata"] = await wikidata(store, http, deadline, clock)
        else:
            out["wikidata"] = {"status": "not reached"}
        if clock() < deadline:
            try:
                mentions, read_from = await gdelt_mentions(store, http)
                out["gdelt"] = {**await gdelt_names(store, mentions), "from": read_from}
            except (SourceError, ValueError, zipfile.BadZipFile) as e:
                out["gdelt"] = {"status": "failed", "error": str(e)[:200]}
        else:
            out["gdelt"] = {"status": "not reached"}
        M.forget()
    finally:
        if own:
            await http.close()
    failed = out["refresh"].get("status") == "failed"
    outside = [k for k in ("nse", "wikidata", "gdelt") if out.get(k, {}).get("status") != "ok"]
    status = "failed" if failed else ("partial" if outside else "ok")
    return {"status": status, "minutes": round((clock() - started) / 60, 2), **out,
            **({"error": out["refresh"]["error"]} if failed else {}), **({"note": f"not ok: {', '.join(outside)}"} if outside else {})}
