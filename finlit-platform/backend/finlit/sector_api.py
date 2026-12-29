"""Sector Pulse over HTTP (docs/SECTORS.md).

    GET /api/sectors                          the board: every industry and sector group with a reading
    GET /api/sectors/status                   public, read-only: the date of the data, stocks counted, how the last nightly run ended (and why not)
    GET /api/sectors/pages                    Sector Pulse and Sector Rotation as one data model (task #753, finlit/sector_pages.py; Gold)
    GET /api/sectors/pages/holdings           the member's shares on those pages: company name, sector index, peer code (task #753; Gold)
    GET /api/sectors/{slug}                   one industry page
    GET /api/technicals/{symbol}/sector       a stock inside its industry (Gold)
    GET /api/rotation                         Sector Rotation: corners, ranking, paths, rank history, study (every plan)
    GET /api/rotation/{slug}                  one group's rotation card (industry page)

Every board, page, history, map, membership and rotation route takes ?show=sectors for the Sectors view (task #192): the same readings with one group per
NSE sector (22), from the release's by-sector/ folder, measured against the same average industry. Without it (or ?show=industries) nothing changes.

All four read the static JSON the nightly job wrote (finlit/sector_data.py): no database, no pandas. What a plan may see is decided HERE, on the server
(auth/entitlements.py: redact_sector_*): a locked field is present and null, and `locked` names the plan that opens it. Basic sees the state and breadth of
every group; Silver adds the ranked stock tables and the leader flags; Gold adds the stock page's "Sector & peers" cards and the peer label. Administrators see all.

When there is nothing to show the answer is 503 with a sentence that starts "Sector data is not loaded yet:" and says why, never a bare error.
The slug is checked against the board (a fixed list), the symbol against NSE's character set, and the file is always inside the live release folder.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from typing import Any, Dict, Optional, Tuple

from . import jsonx
from fastapi import APIRouter, Request, Response

from . import sector_data as sd
from . import sector_extra, sector_history, sector_next
from .rotation_insights import rotation_insights
from .auth.entitlements import has, redact_rotation_map, redact_sector_board, redact_sector_industry, redact_sector_stock, sector_plan, sees_all
from .auth.service import current
from .background import etag_matches

def _load_public():
    """finlit_technicals/public.py is plain Python; it is loaded by path because importing the package would pull in numpy and pandas, which the website process never loads."""
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "finlit_technicals" / "public.py"
    spec = importlib.util.spec_from_file_location("finlit_sector_public", path)
    mod = importlib.util.module_from_spec(spec)         # type: ignore[arg-type]
    __import__("sys").modules[spec.name] = mod           # type: ignore[union-attr]
    spec.loader.exec_module(mod)                         # type: ignore[union-attr]
    return mod


_pub = _load_public()
public_board, public_industry, public_rotation = _pub.public_board, _pub.public_industry, _pub.public_rotation
public_rotation_group, public_stock_sector = _pub.public_rotation_group, _pub.public_stock_sector

router = APIRouter()
log = logging.getLogger("finlit.sector_api")
PRIVATE_CACHE = "private, max-age=300, must-revalidate"      # the answer depends on the plan (Cookie), so no shared cache may keep it
NO_STORE = "no-store"


def _reply(request: Request, payload: Any, started: float, status: int = 200, cache: str = PRIVATE_CACHE) -> Response:
    body = jsonx.dumps(payload)
    headers = {"Cache-Control": cache, "Vary": "Cookie", "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}"}
    if status == 200:
        etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
        headers["ETag"] = etag
        if etag_matches(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", status_code=status, headers=headers)


def _not_loaded(request: Request, started: float) -> Response:
    reason = sd.not_loaded_reason()
    return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)


def _not_found(request: Request, started: float, reason: str) -> Response:
    return _reply(request, {"available": False, "status": "not_found", "reason": reason, "detail": reason}, started, status=404, cache=NO_STORE)


SECTORS_VIEW_MISSING = ("The Sectors view is not loaded yet: the current data set was built before NSE's 22 sectors were read as groups. "
                        "The sector job adds them on its next weekend night (it takes a few minutes); the Industries view keeps serving meanwhile.")


def _base(rel: Optional[Any], show: Optional[str]) -> Optional[Any]:
    """The folder a view reads: the release itself (Industries, the default) or its by-sector/ folder (Sectors: one group per NSE sector, task #192).
    `show` is checked against two fixed words, so it never becomes part of a path."""
    if rel is None:
        return None
    return rel / sd.LEVELS_DIR if show == "sectors" else rel


def _sectors_missing(request: Request, started: float) -> Response:
    if sd.live_release() is None:
        return _not_loaded(request, started)
    return _reply(request, {"available": False, "status": "not_loaded", "reason": SECTORS_VIEW_MISSING, "detail": SECTORS_VIEW_MISSING, "show": "sectors"},
                  started, status=503, cache=NO_STORE)


def _no_board(request: Request, started: float, show: Optional[str]) -> Response:
    return _sectors_missing(request, started) if show == "sectors" else _not_loaded(request, started)


# 5 Dec 2026 (owner: "the sector feature should only be accessed through Gold and Platinum users"): every Sector Pulse and Sector Rotation reading
# (the boards, the industry pages, the history, the map, the playback, a stock's place in its industry) answers only the Gold tier, which is the Gold
# and Platinum plans (auth/entitlements.py TIER_OF), and administrators. Everyone else, visitors included, gets 403 plan_required. Two answers stay
# open: /api/sectors/status (how the data stands, for the console and the jobs status) and /api/sectors/membership (only which named group a share
# belongs to, the same names the screener's taxonomy gives every plan).
PLAN_REQUIRED = {"status": "plan_required", "plan": "gold", "detail": "Sector Pulse and Sector Rotation are part of the Gold and Platinum plans."}


def opens_sectors(ctx: Any) -> bool:
    """Whether this reader may see the sector readings (Gold, Platinum, administrators): the one rule of the routes below and of FinLit AI's
    market-breadth card (B3, 23 Dec 2026). Pure: tested."""
    return bool(sees_all(ctx) or (getattr(ctx, "authed", False) and has(getattr(ctx, "plan", "basic"), "gold")))


async def _locked(request: Request, started: float) -> Optional[Response]:
    """None when this reader may see the sector readings, else the 403 answer that says which plans open them."""
    ctx = await current(request)
    if opens_sectors(ctx):
        return None
    return _reply(request, PLAN_REQUIRED, started, status=403, cache=NO_STORE)


async def _plan(request: Request) -> str:
    ctx = await current(request)
    return "gold" if sees_all(ctx) else sector_plan(ctx.plan)


# status first: /api/sectors/{slug} would otherwise claim it
@router.get("/api/sectors/status")
async def status(request: Request) -> Response:
    started = time.perf_counter()
    out = sd.out_dir()
    rel = sd.live_release(out)
    meta = sd.sector_meta(rel)
    last = sd.read_last_run(out)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    body: Dict[str, Any] = {
        "enabled": sd.enabled(), "loaded": bool(board),
        "dataDate": board.get("date") if board else None,
        "stocksCounted": board.get("stocks_counted") if board else None, "groups": board.get("groups") if board else None,
        "industries": board.get("industries") if board else None,
        "stockFiles": meta.get("stocks"), "stockErrors": meta.get("errors"), "builtAt": meta.get("built_at"), "seconds": meta.get("seconds"),
        "lastRun": ({k: last.get(k) for k in ("status", "at", "reason", "dataDate", "fetch", "seconds", "stocks", "errors")} if last else None),
        "rotationLoaded": bool(rel and (rel / "rotation" / "_map.json").is_file()),
        "sectorsViewLoaded": bool(rel and (rel / sd.LEVELS_DIR / "sectors" / "_board.json").is_file()),
        "reason": None if board else sd.not_loaded_reason(out),
    }
    return _reply(request, body, started, cache="public, max-age=60")


# ------------------------------------------------------------------------------------------------ the two pages as one model (task #753)
# Both routes come before /api/sectors/{slug}, which would otherwise claim "pages" as a slug.
PAGES_NOT_LOADED = ("Sector Pulse and Sector Rotation are not loaded yet: the current data set has no Sectors view. "
                    "The sector job adds it on its next run.")
PAGES_REBUILD_S = 3600        # the model is built once per release, and again at most hourly for the database parts (results, scores, peer labels)
PAGES_RETRY_S = 60            # send-back of 18 Dec 2026: a model with a part that was not read is read again a minute later, never kept for the hour
PAGES_RETRY_STEPS = (1, 2, 5)  # ...and if it is missed again, after 2 then 5 minutes (60, 120, 300 s): a slow database is not asked every minute
PAGES_KEEP_S = 300            # the keeper looks every 5 minutes: a new release (the sector job ran) or a part to read again is built before a visitor asks
PAGES_KEEP_FIRST_S = 90       # first look after the process starts: after its start-up warm-up and the deploy's handover, not during them
DB_PART_TIMEOUT_S = 30.0      # one database part that is slow is left out (null) rather than holding the page
HOLDINGS_MAX = 500
_pages_memo: Dict[str, Any] = {}
_pages_bg: Dict[str, Any] = {}     # the one background rebuild of this process ("task"), so a stale or partial model is served while it runs
_NOT_READ = object()               # a part that failed or was slow (never None: None is a part that legitimately has nothing, as peer() before a record)


async def _part(name: str, coro: Any, failed: Any = None) -> Any:
    """One database part of the model, or `failed` (logged) when it fails or is slow: the rest of the page still shows, with that part's blanks."""
    try:
        return await asyncio.wait_for(coro, DB_PART_TIMEOUT_S)
    except Exception:  # noqa: BLE001
        log.warning("sector pages: %s not read; shown as not available", name, exc_info=True)
        return failed


async def _pages_extra(store: Any, rel: Any) -> Dict[str, Any]:
    """What only the database knows, for sector_pages.build: market breadth, the latest results by industry, stored Prism scores, the weekly peer
    labels, each stock's NSE sub-industry, market values, the company list's names, and the listed stocks of the sectors too small for a reading.
    Each read reuses the function its own page uses."""
    from . import sector_pages
    syms = await asyncio.to_thread(sector_pages.symbols, rel)

    async def breadth() -> Any:
        # The pages' header and Today card read breadth whatever the old page's p2_breadth switch says: it is part of the approved design (pack 04 §8)
        from .breadth import payload
        return await payload(store)

    async def results() -> Any:
        from .result_verdicts import industries
        from .results import default_quarter, get_declarations, get_entry, list_quarters, parse_quarter, quarter_info, today_ist
        today = today_ist()
        qkey = default_quarter(list_quarters(await get_declarations(store), today), today)       # the quarter /api/results/quarter opens on
        if not qkey:
            return None
        entry = await get_entry(store, qkey)
        return {"quarter": quarter_info(parse_quarter(qkey)), "industries": industries(entry.rows)}

    async def prism() -> Any:
        from .prism import _SCORES_SQL
        rows = await store.pool.fetch(_SCORES_SQL, syms)
        return {r["symbol"]: {"final": r["final"] if r["status"] != "NOT RATED" else None, "st": r["shortterm_score"], "lt": r["longterm_score"]} for r in rows}

    async def peer() -> Any:
        from . import peerlabels
        async with store.pool.acquire() as conn:
            if not await peerlabels.has_rows(conn):
                return None                       # no weekly record yet: the release's own labels
            return await peerlabels.label_words(conn, syms)

    async def basic() -> Any:
        return {s: (r.get("basic_industry") or None) for s, r in (await store.classifications(syms)).items()}

    async def mcap() -> Any:
        from .breadth_job import MCAP_SQL
        rows = await store.pool.fetch(MCAP_SQL + " AND upper(c.nse_code) = ANY($1::text[])", syms)
        return {r["sym"]: float(r["mcap"]) for r in rows if r["mcap"]}

    async def names() -> Any:
        rows = await store.pool.fetch("SELECT upper(nse_code) AS sym, name FROM companies WHERE nse_code <> '' AND upper(nse_code) = ANY($1::text[])", syms)
        return {r["sym"]: r["name"] for r in rows if r["name"]}

    async def listed() -> Any:
        from .screener.data import get_table
        board = await sd.aread_json(rel / sd.LEVELS_DIR / "sectors" / "_board.json") or {}
        small = [g.get("name") for g in board.get("too_few_stocks") or [] if isinstance(g, dict) and g.get("name")]
        t = await get_table(store)
        nsec = getattr(t, "nsector", None)
        if nsec is None:
            return None
        return {n: sum(1 for x in nsec if _same_name(x, n)) for n in small}       # as /api/sectors/small/{slug} counts them

    keys = ("breadth", "results", "prism", "peer", "basic", "mcap", "names", "listed")
    got = await asyncio.gather(*(_part(k, f(), _NOT_READ) for k, f in zip(keys, (breadth, results, prism, peer, basic, mcap, names, listed))))
    out = {k: (None if v is _NOT_READ else v) for k, v in zip(keys, got)}
    out["notRead"] = [k for k, v in zip(keys, got) if v is _NOT_READ]     # the page says "Prism not loaded" for these, not "Not rated"; read again soon
    return out


def _pages_key(rel: Any) -> str:
    return f"{rel}:{(rel / 'sectors' / '_board.json').stat().st_mtime_ns}:{(rel / sd.LEVELS_DIR / 'sectors' / '_board.json').stat().st_mtime_ns}:{int(time.time() // PAGES_REBUILD_S)}"


def _pages_rel() -> Any:
    rel = sd.live_release()
    if rel is None or not (rel / sd.LEVELS_DIR / "sectors" / "_board.json").is_file():
        return None
    return rel


async def _pages_build(store: Any, rel: Any, key: str) -> None:
    """Read the database parts, build the model off the event loop and keep its bytes, ETag and holdings lookup. Only the bytes are kept, not the
    model's Python objects (they were kept beside them before and only ever read for META.last)."""
    from . import sector_pages
    extra = await _pages_extra(store, rel)

    def render() -> Tuple[Any, Any, Any, Any]:
        from .looplag import off_loop
        off_loop("sector_api pages model")
        value = sector_pages.build(rel, extra)
        if not value:
            return None, None, None, None
        body = jsonx.dumps(value)
        return value["META"]["last"], body, '"' + hashlib.sha1(body).hexdigest()[:20] + '"', sector_pages.lookup(rel, value)  # nosec B324 - cache validator
    last, body, etag, look = await asyncio.to_thread(render)
    if body is None:
        if _pages_memo.get("body") is None:
            _pages_memo.clear()
        return
    not_read = list(extra.get("notRead") or [])
    _pages_bg["misses"] = (_pages_bg.get("misses") or 0) + 1 if not_read else 0
    wait = _pages_retry_wait()
    _pages_memo.clear()
    _pages_memo.update(key=key, last=last, body=body, etag=etag, look=look, peer=extra.get("peer"), names=extra.get("names") or {},
                       notRead=not_read, retryAt=(time.time() + wait) if not_read else None)
    if not_read:
        log.warning("sector pages: built without %s; read again in %d s", ", ".join(not_read), wait)


def _pages_retry_wait() -> float:
    """60 s after the first miss in a row, 120 s after the second, 300 s from the third on (the RAM session's advice of 18 Dec 2026)."""
    n = max(1, _pages_bg.get("misses") or 1)
    return PAGES_RETRY_S * PAGES_RETRY_STEPS[min(n, len(PAGES_RETRY_STEPS)) - 1]


def _pages_due(key: str) -> bool:
    """The kept model is out of date (a new release, the hour's database read) or has a part that was not read and is due again."""
    if _pages_memo.get("key") != key:
        return True
    return bool(_pages_memo.get("notRead")) and time.time() >= (_pages_memo.get("retryAt") or 0)


def _pages_refresh(store: Any, rel: Any, key: str) -> None:
    """Rebuild in the background (one at a time per process) while the kept model is served."""
    t = _pages_bg.get("task")
    if t is not None and not t.done():
        return

    async def run() -> None:
        lock = _memo_locks.setdefault("_pages_memo", asyncio.Lock())
        try:
            async with lock:
                if _pages_due(key):
                    await _pages_build(store, rel, key)
        except Exception:  # noqa: BLE001
            log.warning("sector pages: background rebuild failed; the kept model is still served", exc_info=True)
            if _pages_memo.get("notRead") is not None:
                _pages_bg["misses"] = (_pages_bg.get("misses") or 0) + 1
                _pages_memo["retryAt"] = time.time() + _pages_retry_wait()
    _pages_bg["task"] = asyncio.create_task(run())


async def _pages_model(request: Request) -> Optional[Dict[str, Any]]:
    """The memo: the model's bytes and ETag and the holdings lookup, built once per release (and at most hourly), one build at a time.
    Send-back of 18 Dec 2026: a model with a part that was not read (the Prism scores at 01:15 IST: every company said "Not rated") is never kept
    for the hour: it is read again PAGES_RETRY_S later. Once a model is kept, a newer one is built in the background and the kept one is served
    meanwhile, so no visitor waits for a rebuild (the first load took 10 to 14 s); only a process with no model at all builds while the visitor waits,
    and pages_keeper() builds that one ahead of the first visitor."""
    rel = _pages_rel()
    if rel is None:
        return None
    key = _pages_key(rel)
    store = request.app.state.store
    if _pages_memo.get("body") is not None:
        if _pages_due(key):
            _pages_refresh(store, rel, key)
        return _pages_memo
    async with _memo_locks.setdefault("_pages_memo", asyncio.Lock()):
        if _pages_memo.get("body") is None or _pages_due(key):
            await _pages_build(store, rel, key)
    return _pages_memo if _pages_memo.get("body") is not None else None


async def pages_keeper(app: Any, first: float = PAGES_KEEP_FIRST_S, every: float = PAGES_KEEP_S, active: Any = None) -> None:
    """Send-back of 18 Dec 2026 (small 3): the model is kept ready, so the first Gold visitor after a sector job (a new release) or after a new version
    (a new process) does not wait 10 to 14 s. This process looks every PAGES_KEEP_S and builds only when the release changed, the hour's read is due
    or a part is to be read again, and only while visitors are on the site (as the start-up warm-up: a quiet night never wakes the database).
    Memory: the kept model is the same bytes a first visitor would have made this process keep (about 0.1 to 1 MB of JSON); the Python objects of
    the model are no longer kept beside them, so a process keeps less than before."""
    from . import wake
    await asyncio.sleep(first)
    while True:
        try:
            rel = _pages_rel() if sd.enabled() else None
            if rel is not None and await (active or wake.visitor_active)(app.state.store.redis):
                key = _pages_key(rel)
                if _pages_memo.get("body") is None or _pages_due(key):
                    async with _memo_locks.setdefault("_pages_memo", asyncio.Lock()):
                        if _pages_memo.get("body") is None or _pages_due(key):
                            t0 = time.perf_counter()
                            from .webmem import measure   # 27 Dec 2026: a build that raises the website's memory by 20 MB or more is named
                            async with measure("task:sector-pages"):
                                await _pages_build(app.state.store, rel, key)
                            log.info("sector pages: model kept ready in %.1f s%s", time.perf_counter() - t0,
                                     " (without " + ", ".join(_pages_memo.get("notRead") or []) + ")" if _pages_memo.get("notRead") else "")
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.warning("sector pages: keeper could not build the model; a visitor builds it", exc_info=True)
        await asyncio.sleep(every)


@router.get("/api/sectors/pages")
async def sector_pages_model(request: Request) -> Response:
    """Task #753: Sector Pulse and Sector Rotation's whole data model (D1..D7 and META, the approved preview's shapes; finlit/sector_pages.py), the same
    for every Gold reader (the member's own shares come from /api/sectors/pages/holdings). Gold tier, private cache with an ETag."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    if sd.live_release() is None:
        return _not_loaded(request, started)
    memo = await _pages_model(request)
    if not memo or memo.get("body") is None:
        return _reply(request, {"available": False, "status": "not_loaded", "reason": PAGES_NOT_LOADED, "detail": PAGES_NOT_LOADED}, started, status=503, cache=NO_STORE)
    headers = {"Cache-Control": PRIVATE_CACHE, "Vary": "Cookie", "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}", "ETag": memo["etag"]}
    if etag_matches(request.headers.get("if-none-match"), memo["etag"]):
        return Response(status_code=304, headers=headers)
    return Response(content=memo["body"], media_type="application/json", status_code=200, headers=headers)


@router.get("/api/sectors/pages/holdings")
async def sector_pages_holdings(request: Request, symbols: str = "") -> Response:
    """Task #753: the member's shares on the two pages: {"date", "who": {SYMBOL: [company name, secIdx or null, peer code]}}, secIdx in the order of
    /api/sectors/pages (D1.sectors.rows), peer code 'A' Leader, 'I' In line, 'G' Laggard, '-' no label. At most 500 symbols, NSE's character set only
    (others are left out). Gold tier, private cache."""
    from . import sector_pages
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    if sd.live_release() is None:
        return _not_loaded(request, started)
    memo = await _pages_model(request)
    if not memo:
        return _reply(request, {"available": False, "status": "not_loaded", "reason": PAGES_NOT_LOADED, "detail": PAGES_NOT_LOADED}, started, status=503, cache=NO_STORE)
    want = [s for s in dict.fromkeys(s.strip().upper() for s in symbols.split(",") if s.strip())][:HOLDINGS_MAX]
    want = [s for s in want if sd.SYMBOL.match(s)]
    missing = [s for s in want if s not in memo["look"]["names"] and s not in memo["names"]]
    db_names = dict(memo["names"])
    if missing:                                  # a share no sector page lists (not counted anywhere, or BSE-only): the company list's name
        rows = await _part("holdings names", request.app.state.store.pool.fetch(
            "SELECT upper(nse_code) AS sym, name FROM companies WHERE nse_code <> '' AND upper(nse_code) = ANY($1::text[])", missing)) or []
        db_names.update({r["sym"]: r["name"] for r in rows if r["name"]})
    peer = memo.get("peer")
    if peer is not None and any(s not in peer for s in want):      # the weekly record's label of a share the model does not list
        async def more() -> Any:
            from . import peerlabels
            async with request.app.state.store.pool.acquire() as conn:
                return await peerlabels.label_words(conn, [s for s in want if s not in peer])
        peer = {**peer, **(await _part("holdings peer labels", more()) or {})}
    who = sector_pages.who(want, memo["look"], _nse_classes(), db_names, peer)
    return _reply(request, {"date": memo["last"], "who": who}, started)


@router.get("/api/sectors")
async def board(request: Request, show: Optional[str] = None) -> Response:
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    data = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not data:
        return _no_board(request, started, show)
    out = redact_sector_board(public_board(data), await _plan(request))
    if show == "sectors":
        out = with_every_industry(out)
    return _reply(request, {**out, "show": "sectors" if show == "sectors" else "industries", "latest_session": await _latest_session(request)}, started)


async def _latest_session(request: Request) -> Optional[str]:
    """For #898: the newest session the board should already show (sector_job.board_due_session, the market's calendar), so the page can say
    "Not yet updated for ..." while it is a session behind; None when it cannot be read (the page then says nothing extra)."""
    try:
        from .sector_job import board_due_session
        return (await board_due_session(request.app.state.store)).isoformat()
    except Exception:
        return None


def with_every_industry(board: Dict[str, Any]) -> Dict[str, Any]:
    """Sectors view (task #333, file 30): each sector row lists every NSE industry of that sector in NSE's own tree (finlit/data taxonomy, 59 industries), not only
    those with counted stocks, so the 22 sectors account for all 59 industries. An industry already listed (in any spelling: "Agricultural Commercial & Construction
    Vehicles" is NSE's "Agricultural, Commercial & Construction Vehicles") is not added twice. Only the list of names changes; no count or reading does."""
    from . import taxonomy
    by_sector: Dict[str, list] = {}
    for ind in taxonomy.tree()["by"]["industry"].values():
        by_sector.setdefault(taxonomy.key(ind["sector"]), []).append(ind["industry"])
    rows = []
    for r in board.get("rows") or []:
        if isinstance(r, dict) and r.get("kind") == "sector":
            have = list(r.get("industries") or [])
            seen = {taxonomy.key(x) for x in have}
            extra = sorted(x for x in by_sector.get(taxonomy.key(r.get("name")), []) if taxonomy.key(x) not in seen)
            if extra:
                r = {**r, "industries": have + extra}
        rows.append(r)
    return {**board, "rows": rows}


# 11 Dec 2026 (website-wide stalls): the state history, "What happened next" and the map's playback read every group's page (dozens of files, several
# MB) and count over a year of readings. They were built on the website's one event loop, once per release and view, and the whole answer (MB of
# JSON) was written out again for every request. Now each is built in a worker thread (one build at a time per view; other requests wait for it,
# not for the loop), and its answer is rendered once per build. The bytes served are the same as before.
_memo_locks: Dict[str, asyncio.Lock] = {}


def _pages_value(rel: Any, board: Dict[str, Any], build: Any) -> Any:
    from .looplag import off_loop
    off_loop("sector_api pages build")
    pages = [sd.read_json(rel / "sectors" / f"{r['slug']}.json") for r in board.get("rows", []) if isinstance(r, dict) and sd.SLUG.match(str(r.get("slug", "")))]
    value = build([p for p in pages if isinstance(p, dict)])
    if not value:
        return value, None, None
    body = jsonx.dumps({**value, "date": board.get("date")})
    return value, body, '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security


async def _memo_reply(request: Request, started: float, name: str, memo: Dict[str, Any], rel: Any, board: Dict[str, Any], build: Any, reason: str) -> Response:
    key = str(rel) + ":" + str((rel / "sectors" / "_board.json").stat().st_mtime_ns) + ":" + str(board.get("date"))
    if memo.get("key") != key:
        async with _memo_locks.setdefault(name, asyncio.Lock()):
            if memo.get("key") != key:
                value, body, etag = await asyncio.to_thread(_pages_value, rel, board, build)
                memo.clear()
                memo.update(key=key, value=value, body=body, etag=etag)
    if not memo.get("value") or memo.get("body") is None:
        return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)
    headers = {"Cache-Control": PRIVATE_CACHE, "Vary": "Cookie", "Server-Timing": f"app;dur={(time.perf_counter() - started) * 1000:.2f}", "ETag": memo["etag"]}
    if etag_matches(request.headers.get("if-none-match"), memo["etag"]):
        return Response(status_code=304, headers=headers)
    return Response(content=memo["body"], media_type="application/json", status_code=200, headers=headers)


_history_memo: Dict[bool, Dict[str, Any]] = {}


@router.get("/api/sector-history")
async def sector_state_history(request: Request, show: Optional[str] = None) -> Response:
    """Every group's state on each of the last six months of sessions, with the insight cards, for "The market's mood, day by day" and "Six months of every industry". Open to every plan, like the board's states."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    memo = _history_memo.setdefault(show == "sectors", {})         # one memo per view
    return await _memo_reply(request, started, "_history_memo:" + str(show == "sectors"), memo, rel, board, sector_history.build,
                             "The state history is not loaded yet: the current data set has too few sessions of history. It is rebuilt at the next nightly run.")


_next_memo: Dict[bool, Dict[str, Any]] = {}


@router.get("/api/sector-next")
async def sector_next_route(request: Request, show: Optional[str] = None) -> Response:
    """Task #333 (file 30, addition 1): "What happened next", counted once per release and view from each group's year of daily readings (finlit/sector_next.py).
    Open to every plan, like the states it counts."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    memo = _next_memo.setdefault(show == "sectors", {})         # one memo per view
    return await _memo_reply(request, started, "_next_memo:" + str(show == "sectors"), memo, rel, board, sector_next.build,
                             "What happened next is not loaded yet: the current data set has too little history. It is rebuilt at the next weekly run.")


_play_memo: Dict[bool, Dict[str, Any]] = {}


@router.get("/api/sector-playback")
async def sector_playback(request: Request, show: Optional[str] = None) -> Response:
    """Task #333 (file 30, addition 4): every group at each weekly close of the last year, for the Sector map's playback. Open to every plan, like the map."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    memo = _play_memo.setdefault(show == "sectors", {})         # one memo per view
    return await _memo_reply(request, started, "_play_memo:" + str(show == "sectors"), memo, rel, board, sector_next.playback,
                             "The map's playback is not loaded yet: the current data set has too little history. It is rebuilt at the next weekly run.")


_NSE_FULL: Dict[str, Any] = {}


def _nse_classes() -> Dict[str, Any]:
    """symbol -> (NSE industry, NSE sector), from finlit_technicals/data/nse_industries.json (the classification Sector Pulse groups by)."""
    if not _NSE_FULL:
        import json as _json
        from pathlib import Path
        raw = _json.loads((Path(__file__).resolve().parents[1] / "finlit_technicals" / "data" / "nse_industries.json").read_text(encoding="utf-8")).get("stocks") or {}
        _NSE_FULL.update({str(k).upper(): (v[0], v[1] if len(v) > 1 else None) for k, v in raw.items() if isinstance(v, list) and v and v[0]})
    return _NSE_FULL


def _group_maps(board: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]:
    """NSE industry -> its Sector Pulse group, and NSE sector -> its group (a sector-kind row), from the board."""
    by_ind: Dict[str, Dict[str, str]] = {}
    by_sec: Dict[str, Dict[str, str]] = {}
    for r in board.get("rows", []):
        if not isinstance(r, dict) or not r.get("slug"):
            continue
        ref = {"slug": r["slug"], "name": r.get("name") or r["slug"]}
        if r.get("kind") == "sector":
            by_sec[str(r.get("name") or "")] = ref
        for ind in r.get("industries") or []:
            by_ind[str(ind)] = ref
    return by_ind, by_sec


def group_of(symbol: str) -> Optional[Dict[str, str]]:
    """The Sector Pulse industry group one company belongs to ({slug, name}), as /api/sectors/membership answers it for the default view; None when it has none
    or the board is not loaded. Used by the company page's crawler HTML (search growth, Phase 1) to link the company to its group."""
    rel = sd.live_release()
    board = sd.read_json(rel / "sectors" / "_board.json") if rel else None
    sym = symbol.strip().upper()
    if not board or not sd.SYMBOL.match(sym):
        return None
    cls = _nse_classes().get(sym)
    if not cls:
        return None
    by_ind, by_sec = _group_maps(board)
    ind, sec = cls
    return by_ind.get(ind) or (by_sec.get(sec) if sec else None)


@router.get("/api/sectors/membership")
async def sector_membership(request: Request, symbols: str = "", show: Optional[str] = None) -> Response:
    """Which Sector Pulse group each of the given shares belongs to ("How your industries are doing", the final pages pack, 13 Nov 2026): {symbol: {slug, name}} for the ones
    in a group with a reading; the others are left out (no NSE industry, or a group with too few stocks). Names only, open to every plan, at most 200 symbols."""
    started = time.perf_counter()
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    want = [s.strip().upper() for s in symbols.split(",") if s.strip()][:200]
    by_ind, by_sec = _group_maps(board)
    cls = _nse_classes()
    out: Dict[str, Dict[str, str]] = {}
    for sym in want:
        if not sd.SYMBOL.match(sym) or sym not in cls:
            continue
        ind, sec = cls[sym]
        hit = (by_sec.get(sec) if sec else None) if show == "sectors" else (by_ind.get(ind) or (by_sec.get(sec) if sec else None))
        if hit:
            out[sym] = hit
    return _reply(request, {"date": board.get("date"), "groups": out}, started)


@router.get("/api/sector-map")
async def sector_map(request: Request, show: Optional[str] = None) -> Response:
    """"Industry map" on Sector Pulse: every industry with a reading as a point (stocks rising of 100, how far below its 1-year high), with the insight sentences. Open to every plan, like the states."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    data = sector_extra.industry_map(public_board(board))
    if not data:
        reason = "The industry map is not loaded yet: the current data set has too few industries with a reading."
        return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)
    return _reply(request, data, started)


@router.get("/api/sectors/{slug}/year")
async def industry_year(slug: str, request: Request, show: Optional[str] = None) -> Response:
    """"A year of <industry>": how many of every 100 of its stocks were rising each day, its state each day, numbered moments and insights. Open to every plan."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    slug = sd.resolve_slug(slug, sd.board_slugs(board))
    if not sd.SLUG.match(slug) or slug not in sd.board_slugs(board):
        return _not_found(request, started, "There is no industry or sector group with this address. The groups that are read are listed on Sector Pulse.")
    page = await sd.aread_json(rel / "sectors" / f"{slug}.json")
    data = sector_extra.industry_year(page) if isinstance(page, dict) else None
    if not data:
        reason = "A year of this industry is not loaded yet: its page has too little history in the current data set."
        return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)
    return _reply(request, data, started)


SMALL_LIST_MAX = 15          # NSE's catch-all groups (Services) list only their largest by market cap, with a line saying so
_SMALL_NORM = __import__("re").compile(r"[^a-z0-9]+")


def _same_name(a: Optional[str], b: Optional[str]) -> bool:
    n = lambda x: _SMALL_NORM.sub(" ", (x or "").lower().replace("&", " and ")).strip()     # noqa: E731
    return bool(a) and n(a) == n(b)


@router.get("/api/sectors/small/{slug}")
async def small_group(slug: str, request: Request, show: Optional[str] = None) -> Response:
    """A group shown as "Too few stocks for a reading": its listed stocks from the screener table (the group has no page of its own), best 6 months first,
    with size, the 6-month and 1-year returns and how far each is below its 1-year high. Silver, like the ranked stock tables; Basic gets the counts only (counted and listed)."""
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    board = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not board:
        return _no_board(request, started, show)
    g = next((x for x in board.get("too_few_stocks", []) if isinstance(x, dict) and x.get("slug") == slug), None)
    if not g:
        return _not_found(request, started, "There is no small group with this address. The groups are listed on Sector Pulse under \"Too few stocks for a reading\".")
    base = {"slug": slug, "name": g.get("name"), "counted": g.get("stocks_counted")}
    from .screener.data import get_table
    t = await get_table(request.app.state.store)
    if show == "sectors":                                                             # a too-small NSE sector: its companies by their NSE sector (22)
        idx = [i for i in range(len(t.symbols)) if _same_name(getattr(t, "nsector", [None] * len(t.symbols))[i], g.get("name"))]
    else:
        idx = [i for i in range(len(t.symbols)) if _same_name(t.industry[i], g.get("name"))] or [i for i in range(len(t.symbols)) if _same_name(t.sector_label[i], g.get("name"))]
    if await _plan(request) == "basic":                                              # the count of listed stocks is open to all (pack 06: "5 counted · 18 listed"); the names are Silver
        return _reply(request, {**base, "stocks": None, "listed": len(idx), "locked": "silver"}, started)
    num = lambda col, i: (lambda v: None if v != v else round(v, 1))(t.cols[col][i]) if col in t.cols else None     # noqa: E731
    mc = lambda i: t.cols["market_cap"][i] if t.cols["market_cap"][i] == t.cols["market_cap"][i] else -1.0        # noqa: E731
    listed = len(idx)
    capped = listed > SMALL_LIST_MAX and str(g.get("name", "")).strip().lower() == "services"
    if capped:
        idx = sorted(idx, key=lambda i: -mc(i))[:SMALL_LIST_MAX]
    rows = [{"symbol": t.symbols[i], "name": t.name[i], "size": t.cap[i] if hasattr(t, "cap") else None, "market_cap_cr": num("market_cap", i),
             "ret_6m": num("ret_6m", i), "pct_from_high": num("pct_from_high", i), "ret_1y": num("ret_1y", i), "group": t.industry[i] or t.sector_label[i]} for i in idx]
    rows.sort(key=lambda r: (r["ret_6m"] is None, -(r["ret_6m"] or 0)))           # best 6 months first; a stock with no figure goes last
    note = f"Services is NSE's catch-all group, so this lists its {SMALL_LIST_MAX} largest of {listed} by market cap." if capped else None
    return _reply(request, {**base, "listed": listed, "stocks": rows, "note": note}, started)


@router.get("/api/sectors/{slug}")
async def industry(slug: str, request: Request, top: Optional[int] = None, show: Optional[str] = None) -> Response:
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    data = await sd.aread_json(rel / "sectors" / "_board.json") if rel else None
    if not data:
        return _no_board(request, started, show)
    slug = sd.resolve_slug(slug, sd.board_slugs(data))
    if not sd.SLUG.match(slug) or slug not in sd.board_slugs(data):       # only a slug the board lists is ever turned into a file name
        return _not_found(request, started, "There is no industry or sector group with this address. The groups that are read are listed on Sector Pulse.")
    page = await sd.aread_json(rel / "sectors" / f"{slug}.json")
    if not page:
        reason = "Sector data is not loaded yet: this industry's page is missing from the current data set. It is rebuilt at the next nightly run."
        return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)
    return _reply(request, redact_sector_industry(await _record_peer_labels(request, public_industry(page, top_stocks=top)), await _plan(request)), started)


async def _record_peer_labels(request: Request, page: Dict[str, Any]) -> Dict[str, Any]:
    """Task #409: each stock's peer label on an industry page is the weekly record's latest label (the one the company report, the watchlist and the
    screener show), not the sector build's own. Nothing changes while the record has no rows, or when it cannot be read (logged)."""
    stocks = page.get("stocks") if isinstance(page, dict) else None
    if not isinstance(stocks, list) or not stocks:
        return page
    try:
        from . import peerlabels
        async with request.app.state.store.pool.acquire() as conn:
            if not await peerlabels.has_rows(conn):
                return page
            words = await peerlabels.label_words(conn, [str(s.get("symbol") or "").upper() for s in stocks if isinstance(s, dict)])
    except Exception:
        log.warning("industry page: the weekly peer-label record was not read; the sector build's labels are shown", exc_info=True)
        return page
    return {**page, "stocks": [({**s, "peer_label": words.get(str(s.get("symbol") or "").upper())} if isinstance(s, dict) and "peer_label" in s else s) for s in stocks]}


@router.get("/api/technicals/{symbol}/sector")
async def stock_sector(symbol: str, request: Request) -> Response:
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = sd.live_release()
    if rel is None:
        return _not_loaded(request, started)
    sym = symbol.strip().upper()
    if not sd.SYMBOL.match(sym):
        return _not_found(request, started, "This is not an NSE symbol.")
    path = rel / f"{sym}.json"
    if path.parent != rel:      # belt and braces: the file must sit directly in the release folder
        return _not_found(request, started, "This is not an NSE symbol.")
    doc = await sd.aread_json(path)
    if not isinstance(doc, dict):
        return _not_found(request, started, f"No sector reading for {sym}. It did not trade on the last session, or NSE has not classified its industry yet.")
    return _reply(request, redact_sector_stock(public_stock_sector(doc.get("sector")) if isinstance(doc.get("sector"), dict) else doc.get("sector"), sym, await _plan(request)), started)



# ------------------------------------------------------------------------------------------------ Sector Rotation
def _rotation_missing(request: Request, started: float) -> Response:
    """No rotation file in the live release (a set built before rotation existed, or a build where rotation failed): say so in words. The site process never computes it (no pandas here)."""
    if sd.live_release() is None:
        return _not_loaded(request, started)
    reason = "Rotation data is not loaded yet: the current data set has no rotation files. They are written by the next nightly sector run."
    return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)


@router.get("/api/rotation")
async def rotation_map(request: Request, show: Optional[str] = None) -> Response:
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    data = await sd.aread_json(rel / "rotation" / "_map.json") if rel else None
    if not data:
        return _sectors_missing(request, started) if show == "sectors" else _rotation_missing(request, started)
    payload = redact_rotation_map(public_rotation(data), await _plan(request))
    if isinstance(payload, dict) and payload.get("rows"):                    # the insight cards under the Rotation charts, worked out here from the rows this plan may see
        payload = {**payload, "insights": rotation_insights(payload["rows"])}
    if isinstance(payload, dict):
        payload = {**payload, "show": "sectors" if show == "sectors" else "industries"}
    return _reply(request, payload, started)


@router.get("/api/rotation/{slug}")
async def rotation_card(slug: str, request: Request, show: Optional[str] = None) -> Response:
    started = time.perf_counter()
    if (locked := await _locked(request, started)) is not None:
        return locked
    rel = _base(sd.live_release(), show)
    data = await sd.aread_json(rel / "rotation" / "_map.json") if rel else None
    if not data:
        return _sectors_missing(request, started) if show == "sectors" else _rotation_missing(request, started)
    slug = sd.resolve_slug(slug, {r.get("slug") for r in data.get("rows", [])})
    if not sd.SLUG.match(slug) or slug not in {r.get("slug") for r in data.get("rows", [])}:       # only a slug the map lists is ever turned into a file name
        why = "This group has no rotation reading: it has fewer than 8 counted stocks, or there is no group with this address."
        return _not_found(request, started, why)
    card = await sd.aread_json(rel / "rotation" / f"{slug}.json")
    if not card:
        reason = "Rotation data is not loaded yet: this group's rotation card is missing from the current data set. It is rebuilt at the next nightly run."
        return _reply(request, {"available": False, "status": "not_loaded", "reason": reason, "detail": reason}, started, status=503, cache=NO_STORE)
    return _reply(request, public_rotation_group(card), started)
