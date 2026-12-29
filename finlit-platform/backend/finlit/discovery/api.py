"""GET /api/discovery (task #221): the themes companies' newest investor presentations talk about (finlit/discovery/service.py).
  (no query)      every theme with its counts and first names
  ?theme=<name>   that theme's companies, with keywords, evidence sentences and the presentation (title, date, link)
  ?symbol=<SYM>   one company's themes and its filings of the last 90 days (event, themes, tone)
  ?sector=<name>  only companies of one NSE macro sector (with or without theme=)
Open on every plan: it quotes what companies filed with the exchange. Cached by the browser and Caddy for 10 minutes (the job runs nightly)."""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import re
from typing import Annotated, Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, StringConstraints

from . import keywords as K
from . import service

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/discovery", tags=["discovery"])
# Task #728 (14 Dec 2026): the board is the same for every visitor and was built again for each one (2 to 8.7 s measured from the US, the server's CPU
# each time). It is now kept in the website process (finlit/hotcache.py): 10 minutes, as long as the browser and the page already keep it, then served
# 30 minutes more while ONE rebuild runs. The discovery job bumps the data version when it finishes (service.run), so its new filings and companies show
# on the next visit; the day is in the key too, because the board counts the filings of the last 90 days from today.
BOARD_TTL = 600.0
BOARD_STALE = 1800.0
PUBLIC_10MIN = {"Cache-Control": "public, max-age=600"}


async def _board_key(app: Any, what: str) -> str:
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo
    from ..hotcache import CACHE
    from .board import VERSION
    ver = await CACHE.version(app.state.store.redis, VERSION)
    now = datetime.now(timezone.utc)
    return f"{VERSION}:{ver}:{what}:{now.date().isoformat()}:{now.astimezone(ZoneInfo('Asia/Kolkata')).date().isoformat()}"

SYMBOL = re.compile(r"^[A-Z0-9&\-\.]{1,20}$")
MINE_MAX = 2500                 # task #660 (A1b): holdings (500) and every watchlist together


@router.get("")
async def discovery(request: Request, theme: Optional[str] = Query(default=None, max_length=60), symbol: Optional[str] = Query(default=None, max_length=20),
                    sector: Optional[str] = Query(default=None, max_length=80)):
    if theme is not None and theme not in K.THEMES:
        raise HTTPException(404, "No such theme")
    if symbol is not None:
        symbol = symbol.strip().upper()
        if not SYMBOL.fullmatch(symbol):
            raise HTTPException(400, "bad symbol")
    if sector is not None and not re.fullmatch(r"[A-Za-z0-9 &,\-\.()/]{1,80}", sector):
        raise HTTPException(400, "bad sector")
    data = await service.overview(request.app.state.store, theme=theme, symbol=symbol, sector=sector)
    return JSONResponse(data, headers={"Cache-Control": "public, max-age=600"})


async def _kept_board(app: Any) -> Tuple[bytes, bytes]:
    """The board's answer and its compressed copy, built once per data version and kept (finlit/hotcache.py)."""
    from . import board
    from ..hotcache import CACHE
    store = app.state.store

    async def build():
        body = JSONResponse(await board.board(store)).body       # the same bytes the route sent before
        return body, await asyncio.to_thread(gzip.compress, body, 6)
    return await CACHE.get(await _board_key(app, "board"), BOARD_TTL, build, stale=BOARD_STALE)


Pages = Dict[str, Dict[str, Any]]


async def _page_figures(app: Any, part: str, build: bool = True) -> Optional[Pages]:
    """board.theme_pages, sector_pages or group_pages (`part`) of the kept board, all worked out once per built board. None when the board holds no
    company (its data is not there: a page then has no figure to state). One that cannot be worked out raises when it is asked for, and leaves the
    others as they are. `build` False: never builds a board; the last ones this process worked out, or None."""
    from . import board
    from ..hotcache import CACHE
    last = getattr(app.state, "discover_pages", None)
    kept = (await _kept_board(app)) if build else CACHE.peek(await _board_key(app, "board"), stale=True)
    if kept and (last is None or last[0] is not kept[0]):
        body = kept[0]

        def work() -> Dict[str, Any]:
            b, out = json.loads(body), {}
            for name, cut in (("themes", board.theme_pages), ("sectors", board.sector_pages), ("groups", board.group_pages)):
                try:
                    out[name] = cut(b) if b.get("rows") else None
                except Exception as e:
                    log.warning("discover: the %s pages' figures could not be worked out", name, exc_info=True)
                    out[name] = e
            return out
        last = app.state.discover_pages = (body, await asyncio.to_thread(work))
    got = last[1][part] if last else None
    if isinstance(got, Exception):
        raise LookupError(f"discover: no figures for the {part} pages") from got
    return got


async def theme_pages(app: Any, build: bool = True) -> Optional[Pages]:
    """The theme pages' own figures (/discover/themes/<slug>)."""
    return await _page_figures(app, "themes", build)


async def sector_pages(app: Any, build: bool = True) -> Optional[Pages]:
    """The sector and industry pages' own figures (/discover/sectors/..., /discover/industries/<slug>)."""
    return await _page_figures(app, "sectors", build)


async def group_pages(app: Any) -> Optional[Pages]:
    """The filing groups' own figures (/discover/changes/<key>)."""
    return await _page_figures(app, "groups")


async def topic_pages(app: Any) -> Dict[str, Any]:
    """The Earnings calls view's and its topics' own figures (sources.topic_pages), read once per data version and kept like the board."""
    from . import sources
    from ..hotcache import CACHE
    return await CACHE.get(await _board_key(app, "topics"), BOARD_TTL, lambda: sources.topic_pages(app.state.store), stale=BOARD_STALE)


@router.get("/board")
async def discovery_board(request: Request):
    """Task #251: the Discover page's one read (finlit/discovery/board.py): every placed company as a compact row, the themes as shown, the latest filings
    per theme and per event. Open on every plan, like the route above; the page joins FinLit's own readings per plan from the routes that already gate them."""
    body, gz = await _kept_board(request.app)
    from ..api import accepts_gzip
    if accepts_gzip(request.headers.get("accept-encoding")):    # compressed once per build, not by the GZip middleware for every visitor (~0.6 MB)
        return Response(content=gz, media_type="application/json", headers={**PUBLIC_10MIN, "Content-Encoding": "gzip", "Vary": "Accept-Encoding"})
    return Response(content=body, media_type="application/json", headers={**PUBLIC_10MIN, "Vary": "Accept-Encoding"})


class MineIn(BaseModel):
    symbols: List[Annotated[str, StringConstraints(max_length=20)]] = Field(default_factory=list, max_length=MINE_MAX)


@router.post("/board/mine")
async def discovery_board_mine(request: Request, body: MineIn):
    """Task #660 (A1b): the Equity portfolio's "Your themes" read (finlit/discovery/board.py board_for()): the board cut to the member's companies and
    the companies sharing their main themes, so the page no longer asks for the whole board. Open on every plan like /board. The list is the member's
    own, so it is sent in the body (never in a URL or an access log) and the answer is not stored by any shared cache."""
    from . import board
    syms = [x for x in dict.fromkeys(s.strip().upper() for s in body.symbols) if x]
    if any(not SYMBOL.fullmatch(x) for x in syms):
        raise HTTPException(400, "bad symbols")
    data = await board.board_for(request.app.state.store, syms)
    return JSONResponse(data, headers={"Cache-Control": "no-store"})


@router.get("/feed")
async def discovery_feed(request: Request, event: Optional[str] = Query(default=None, max_length=20), theme: Optional[str] = Query(default=None, max_length=80)):
    """Task #296: the 90 days of filings behind a theme or event page's "Latest …" panel, read when the table below is filtered (finlit/discovery/
    board.py feed()). Public filings, open on every plan like the board; cached by the browser and Caddy for 10 minutes."""
    from . import board
    if (event is None) == (theme is None):
        raise HTTPException(400, "give event or theme")
    if event is not None and event not in board.EVENTS:
        raise HTTPException(404, "No such event")
    if theme is not None and not re.fullmatch(r"[A-Za-z0-9 &,\-\.()/]{1,80}", theme):
        raise HTTPException(400, "bad theme")
    from ..hotcache import CACHE
    store = request.app.state.store
    # task #728: every event and theme page reads one copy of the board with the whole lists (the same for every visitor, kept like the board above),
    # instead of building the whole board again for each request; only the answers are kept, rendered once
    async def build():   # every event's and theme's answer, rendered once (bytes are about a third of the same lists as Python objects)
        lists = board.feed_lists(await board.board(store, per_event=None, per_theme=None))
        return {("e", k): JSONResponse(board.feed_from(lists, event=k)).body for k in lists["efil"]} | \
               {("t", k): JSONResponse(board.feed_from(lists, theme=k)).body for k in lists["thfil"]}
    answers = await CACHE.get(await _board_key(request.app, "feed"), BOARD_TTL, build, stale=BOARD_STALE)
    body = answers.get(("e", event) if event else ("t", theme or ""))
    if body is None:     # an event or theme with no filings in the 90 days: the empty answer, as before
        body = JSONResponse(board.feed_from({"efil": {}, "thfil": {}}, event=event, theme=theme)).body
    return Response(content=body, media_type="application/json", headers=PUBLIC_10MIN)


@router.get("/changes")
async def discovery_changes(request: Request, symbols: str = Query(..., max_length=6000)):
    """Task #272: "What changed at these companies" for a list (finlit/discovery/changes.py). Public filings, open on every plan like the routes above;
    the list in the address is the member's own, so the answer is cached privately by the browser only."""
    from . import changes as C
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
    if not syms or len(syms) > C.MAX_SYMBOLS or not all(SYMBOL.fullmatch(s) for s in syms):
        raise HTTPException(400, "bad symbols")
    data = await C.changes(request.app.state.store, syms)
    return JSONResponse(data, headers={"Cache-Control": "private, max-age=300"})


@router.get("/sources")
async def discovery_sources(request: Request, source: str = Query(..., pattern="^(calls|results)$"), bucket: Optional[str] = Query(default=None, max_length=90),
                            symbol: Optional[str] = Query(default=None, max_length=20)):
    """Task #267: what companies' newest earnings-call transcripts (source=calls) and results filings (source=results) say, in the keyword directory's
    call and results buckets (finlit/discovery/sources.py). No other query: every bucket with its counts; bucket=<name>: that bucket's companies with
    their keywords, evidence sentences, the document's date and link and what to verify; symbol=<SYM>: one company's buckets, or why there are none.
    Open on every plan, like the routes above (it quotes what companies filed); cached by the browser and Caddy for 10 minutes (the job runs nightly)."""
    from . import sources as SRC
    if bucket is not None and bucket not in SRC.LEX[source].buckets:
        raise HTTPException(404, "No such bucket")
    if symbol is not None:
        symbol = symbol.strip().upper()
        if not SYMBOL.fullmatch(symbol):
            raise HTTPException(400, "bad symbol")
        data = await SRC.company(request.app.state.store, source, symbol)
    else:
        data = await SRC.overview(request.app.state.store, source, bucket=bucket)
    return JSONResponse(data, headers={"Cache-Control": "public, max-age=600"})


@router.get("/company")
async def discovery_company(request: Request, symbol: str = Query(..., max_length=20)):
    """Task #260: the company panel's read (finlit/discovery/board.py company()): passages with their page, the presentation and filing PDFs."""
    from . import board
    symbol = symbol.strip().upper()
    if not SYMBOL.fullmatch(symbol):
        raise HTTPException(400, "bad symbol")
    data = await board.company(request.app.state.store, symbol)
    if data is None:
        raise HTTPException(404, "Not placed on Discover")
    return JSONResponse(data, headers={"Cache-Control": "public, max-age=600"})
