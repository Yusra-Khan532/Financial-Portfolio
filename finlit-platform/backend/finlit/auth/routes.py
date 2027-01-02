"""Account endpoints: sign up, sign in, sessions, security settings, saved state and admin tools.

Every protected route re-checks identity and plan on the server. State-changing requests that rely on the session cookie
must also carry the session's CSRF token and come from an allowed origin.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import time
import re
import asyncpg
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator, ConfigDict

from .. import wake
from ..config import Settings
from ..security import client_ip
from . import crypto, mailer as mail
from .entitlements import KEY_RANK, LIMITS, OFF_SALE, PAID_KEYS, PLANS, has, in_area, part_of, plan_key
from .service import ANON, Ctx, audit, cookie_name, create_session, current, forget_cached, renew_admin_session, revoke_all

SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
IST = ZoneInfo("Asia/Kolkata")
router = APIRouter(prefix="/api")
NO_STORE = {"Cache-Control": "no-store"}
SCREEN_KEYS = {"market_cap", "price", "change_pct", "return_1m", "return_1y", "pe", "pb", "dividend_yield", "roe", "roce", "operating_margin",
               "sales_cagr", "profit_cagr", "debt_to_equity", "overall", "pillar_quality", "pillar_growth", "pillar_profitability",
               "pillar_balance", "pillar_technical"}
PALETTES = ("gold", "champagne", "bronze", "graphite", "midnight", "emerald")


def fail(status: int, code: str, detail: str = "", **extra: Any) -> HTTPException:
    return HTTPException(status_code=status, detail={"status": code, "detail": detail, **extra})


def ip_of(request: Request) -> str:
    st: Settings = request.app.state.settings
    return request.scope.get("state", {}).get("client_ip") or client_ip(request.scope, st.client_ip_header)


def origin_allowed(request: Request) -> bool:
    st: Settings = request.app.state.settings
    origin = request.headers.get("origin")
    if origin is None:
        return False
    host = request.headers.get("host", "")
    return origin in set(st.cors_origins) | {st.public_site_url} or origin in (f"https://{host}", f"http://{host}")


def pre_session_guard(request: Request) -> None:
    """Sign-up, sign-in and reset requests: a browser always sends Origin, so a wrong one is a cross-site attempt."""
    origin = request.headers.get("origin")
    if origin is not None and not origin_allowed(request):
        raise fail(403, "bad_origin", "This request did not come from the FinLit website.")


async def limit(request: Request, name: str, key: str, count: int, seconds: int, fail_open: bool = False) -> None:
    allowed, retry = await request.app.state.limiter.hit(name, key, count, seconds, fail_open=fail_open)
    if not allowed:
        raise HTTPException(status_code=429, detail={"status": "rate_limited", "detail": "Too many attempts. Please wait and try again.",
                                                      "retryAfter": retry}, headers={"Retry-After": str(retry)})


async def read_limit(request: Request, ctx: Ctx, name: str, visitor: int, member: int, seconds: int = 60) -> None:
    """Budget for a costly read that anyone may call (screener, compare, charts, CSV downloads): a visitor counted by IP, a signed-in member by
    account with the larger budget. Sized well above what a person using the page sends. Redis down: the read stays up (the site-wide limit still applies)."""
    if ctx.authed and ctx.user_id:
        await limit(request, name + ":member", ctx.user_id, member, seconds, fail_open=True)
    else:
        await limit(request, name + ":visitor", ip_of(request), visitor, seconds, fail_open=True)


async def user_ctx(request: Request) -> Ctx:
    ctx = await current(request)
    if not ctx.authed:
        raise fail(401, "auth_required", "Please sign in.")
    return ctx


async def secure_ctx(request: Request) -> Ctx:
    """Signed-in and, for anything that changes data, proven to come from our own pages (Origin + CSRF token)."""
    ctx = await user_ctx(request)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if not origin_allowed(request):
            raise fail(403, "bad_origin", "This request did not come from the FinLit website.")
        sent = request.headers.get("x-csrf-token", "")
        if not sent or not hmac.compare_digest(sent, ctx.csrf):
            raise fail(403, "bad_csrf", "Your session needs to be refreshed. Reload the page and try again.")
    return ctx


async def admin_ctx(request: Request, ctx: Ctx = Depends(secure_ctx)) -> Ctx:
    if ctx.role != "admin":
        raise fail(403, "forbidden", "Administrators only.")
    if not ctx.mfa_ok:
        raise fail(403, "mfa_required", "Sign in with your authenticator code to use admin tools.")
    return ctx



def need_plan(ctx: Ctx, tier: str) -> None:
    if not has(ctx.plan, tier):
        raise fail(403, "plan_required", f"This is part of {part_of(tier)}.", plan=tier)


def need_area(ctx: Ctx, area: str) -> None:
    """Task #410: the shares you own ("eq": equity portfolio, watchlists) open on Equity Portfolio, the combined plan, Gold and Platinum; the fund and
    ETF tools ("mf") on Mutual Fund + ETF, the combined plan, Gold and Platinum (goliveData)."""
    if not in_area(ctx, area):
        raise fail(403, "plan_required", f"This is part of {part_of('equity' if area == 'eq' else 'mfetf')}.", plan="equity" if area == "eq" else "mfetf")


# ------------------------------------------------------------------ models
class SignUp(BaseModel):
    """Sign-up takes only these fields. Anything else (role, is_admin, plan, verified, ...) is refused with 422: the server alone sets those."""
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=200)
    name: Optional[str] = Field(default=None, max_length=80)
    mobile: str = Field(min_length=1, max_length=20)
    accept_terms: bool = False


class SignIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=200)
    code: Optional[str] = Field(default=None, max_length=12)


class EmailOnly(BaseModel):
    email: str = Field(max_length=254)


class TokenOnly(BaseModel):
    token: str = Field(min_length=20, max_length=100)


class ResetIn(TokenOnly):
    password: str = Field(min_length=1, max_length=200)


class ResetCodeIn(BaseModel):
    email: str = Field(max_length=254)
    code: str = Field(min_length=1, max_length=12)
    password: str = Field(min_length=1, max_length=200)


class ChangePw(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(max_length=200)


class ProfileIn(BaseModel):
    """A member edits only their name and mobile; role, plan, email and status are never taken from the request (extra fields: 422)."""
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = Field(default=None, max_length=80)
    mobile: Optional[str] = Field(default=None, max_length=20)


class CodeIn(BaseModel):
    code: str = Field(max_length=12)


class PasswordIn(BaseModel):
    password: str = Field(max_length=200)


class PlanRequestIn(BaseModel):
    # task #410: a plan of the new list; "silver" (a browser that has not reloaded since) is read as Gold, the smallest full plan that includes it
    plan: Literal["mfetf", "equity", "combined", "gold", "platinum", "silver"]
    note: Optional[str] = Field(default=None, max_length=300)


class WMeta(BaseModel):
    note: Optional[str] = Field(default=None, max_length=200)
    target: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    added: int = Field(default=0, ge=0)
    # task #408: the last traded price when the stock was added ("Since added"); filled once on the server for older entries (finlit/watchprices.py)
    addedPrice: Optional[float] = Field(default=None, gt=0, le=10_000_000)
    # task #408: "Tell me when the price is within 5% of my target" (Details); absent means on (finlit/targetalerts.py)
    nearAlert: Optional[bool] = None


WATCH_FILING_KINDS = ("order", "capacity", "partnership", "mna", "fundraise", "rating", "management", "legal")   # Discover's eight kinds (filingalerts.KINDS)


class WListAlerts(BaseModel):
    """Task #408, "Alerts for this list": the list's three groups. target: Price near your target (finlit/targetalerts.py); peer: Peer label changes
    (finlit/labelalerts.py); filings: the kinds of the list's Discover filing alert (the alert itself is a discover_filing row, finlit/filingalerts.py)."""
    target: bool = True
    peer: Literal["any", "laggard", "leader", "off"] = "any"
    filings: List[Literal["order", "capacity", "partnership", "mna", "fundraise", "rating", "management", "legal"]] = Field(default_factory=list, max_length=8)

    @field_validator("filings")
    @classmethod
    def filings_once(cls, v: List[str]) -> List[str]:
        return [k for k in WATCH_FILING_KINDS if k in v]


class WList(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]{1,16}$")
    name: str = Field(min_length=1, max_length=28)
    symbols: List[str] = Field(max_length=1000)
    labelAlert: Optional[Literal["any", "laggard", "leader"]] = None   # the older "Tell me when a label changes" choice, still read when `alerts` is absent (finlit/labelalerts.py)
    alerts: Optional[WListAlerts] = None   # task #408: Alerts for this list; absent = the page's defaults (target on, any peer-label change)

    @field_validator("symbols")
    @classmethod
    def symbols_ok(cls, v: List[str]) -> List[str]:
        out = []
        for s in v:
            s = s.strip().upper()
            if not SYMBOL.match(s):
                raise ValueError("bad symbol")
            if s not in out:
                out.append(s)
        return out


class Holding(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]{1,16}$")
    symbol: str
    qty: float = Field(gt=0, le=1_000_000_000)
    price: float = Field(ge=0, le=100_000_000)  # average buy price per share
    date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    note: Optional[str] = Field(default=None, max_length=200)
    owned: Optional[bool] = None  # true once the member typed a real quantity (a name added without one is kept with qty 1 and no amount)
    isin: Optional[str] = Field(default=None, pattern=r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")  # task #183: the share's ISIN, the key that survives a rename
    pf: Optional[str] = Field(default=None, pattern=r"^[a-z0-9]{1,16}$")  # task #235: the portfolio (broker account) the row belongs to; none = the first one
    side: Optional[Literal["buy", "sell"]] = None  # task #235: a sale (first in, first out on the page); none or "buy" = a buy
    # task #323: a buy price taken from a statement's Rate column (that day's price, not what was paid), chosen by the member on import, and that day
    priceFrom: Optional[Literal["rate"]] = None
    priceOn: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("symbol")
    @classmethod
    def symbol_ok(cls, v: str) -> str:
        v = v.strip().upper()
        if not SYMBOL.match(v):
            raise ValueError("bad symbol")
        return v


class PortfolioMeta(BaseModel):
    """Task #235 (pack B1): one portfolio, one per broker account; the rows carry its id in `pf`."""
    id: str = Field(pattern=r"^[a-z0-9]{1,16}$")
    name: str = Field(min_length=1, max_length=40)
    broker: Optional[str] = Field(default=None, max_length=40)
    created: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class PortfolioIn(BaseModel):
    holdings: List[Holding] = Field(max_length=500)
    portfolios: Optional[List[PortfolioMeta]] = Field(default=None, max_length=10)   # task #235: up to 10 portfolios


class WatchlistIn(BaseModel):
    lists: List[WList] = Field(max_length=50)
    meta: Dict[str, WMeta] = Field(default_factory=dict, max_length=1000)


class FundWishIn(BaseModel):
    """Task #375: the Mutual Funds page's wishlist, scheme codes (mutual funds and ETFs alike are AMFI schemes), newest first."""
    codes: List[Annotated[int, Field(gt=0, lt=10_000_000)]] = Field(max_length=100)


class Range(BaseModel):
    min: Optional[float] = Field(default=None, ge=-1e12, le=1e12)
    max: Optional[float] = Field(default=None, ge=-1e12, le=1e12)


class ScreenState(BaseModel):
    ranges: Dict[str, Range] = Field(default_factory=dict, max_length=60)
    sectors: List[str] = Field(default_factory=list, max_length=40)
    bands: List[Literal["strong", "healthy", "mixed", "watch", "average", "weak", "poor"]] = Field(default_factory=list, max_length=5)   # FinLit IQ's words or, for Gold, FinLit Prism's (task #142)
    industries: List[str] = Field(default_factory=list, max_length=60)
    indices: List[str] = Field(default_factory=list, max_length=20)
    caps: List[Literal["Large", "Mid", "Small", "Micro"]] = Field(default_factory=list, max_length=4)   # task #262: four sizes
    sort: Optional[str] = Field(default=None, max_length=40)
    dir: Optional[Literal["asc", "desc"]] = None
    cols: List[str] = Field(default_factory=list, max_length=14)
    model: Optional[str] = Field(default=None, max_length=40)   # a ready-made screen on the FinLit model, by id (task #64, file 04): its cut-offs stay on the server
    # task #660 (08-ab3): the rest of what the Stock screener saves, so a screen comes back whole on another device (they were dropped before, and the next
    # sign-in put the cut-down copy over the full one in the browser): NSE macro sectors (12) and sectors (22), the ready-made screens that are on, and the
    # filters the reader took over from one (frontend/src/lib/proscreen.ts PState)
    macros: List[Annotated[str, StringConstraints(max_length=60)]] = Field(default_factory=list, max_length=12)
    nsectors: List[Annotated[str, StringConstraints(max_length=60)]] = Field(default_factory=list, max_length=22)
    on: List[Annotated[str, StringConstraints(max_length=40)]] = Field(default_factory=list, max_length=40)   # 26 ready-made screens today
    mine: List[Annotated[str, StringConstraints(max_length=60)]] = Field(default_factory=list, max_length=60)

    @field_validator("model")
    @classmethod
    def model_ok(cls, v: Optional[str]) -> Optional[str]:
        from ..screener.ready import MODEL, RETIRED_SCREENS
        if v is not None and v not in MODEL and v not in RETIRED_SCREENS:      # task #283: a retired one is kept as saved, never run
            raise ValueError("unknown model screen")
        return v

    @field_validator("on")
    @classmethod
    def on_ok(cls, v: List[str]) -> List[str]:
        from ..screener.ready import BY_ID, RETIRED_SCREENS
        if any(x not in BY_ID and x not in RETIRED_SCREENS for x in v):     # a retired one is kept as saved, never run (as `model` above)
            raise ValueError("unknown ready-made screen")
        return list(dict.fromkeys(v))

    @field_validator("ranges")
    @classmethod
    def keys_ok(cls, v: Dict[str, Range]) -> Dict[str, Range]:
        from ..screener.catalog import BY_KEY
        if any(k not in SCREEN_KEYS and k not in BY_KEY for k in v):
            raise ValueError("unknown filter")
        return v

    @field_validator("sectors")
    @classmethod
    def sectors_ok(cls, v: List[str]) -> List[str]:
        if any(len(s) > 60 for s in v):
            raise ValueError("sector too long")
        return v


class Converted(BaseModel):
    """Task #283 PR D: set by the server on a saved screen it converted from the retired FinLit IQ to FinLit Prism (finlit/iq_retire.py); kept as sent."""
    on: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    was: List[Annotated[str, StringConstraints(max_length=300)]] = Field(default_factory=list, max_length=40)
    text: str = Field(default="", max_length=6000)


class Screen(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    state: ScreenState
    notify: Optional[bool] = None   # "Tell me when a company joins" (file 04): True sends the messages, False keeps the screen quiet; a screen saved before has none and keeps its emails
    sizesMoved: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")   # task #262: the day a saved Small was moved to Micro (migration 116); the page shows a one-time note
    converted: Optional[Converted] = None   # task #283 PR D: what the server changed from the retired FinLit IQ (the page says it was converted)


class ScreensIn(BaseModel):
    screens: List[Screen] = Field(max_length=100)


class Widget(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{1,24}$")
    on: bool = True
    size: Literal["quarter", "third", "half", "full"] = "half"   # quarter: the dashboard's tools row (task #195)


# task #248: which portfolios the dashboard's Step 1 reads, per kind: "all", or up to ten portfolio ids (the Equity, MF and ETF pages' own ids)
PfChoice = Union[Literal["all"], Annotated[List[Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,40}$")]], Field(min_length=1, max_length=10)]]


class DashPortfolios(BaseModel):
    equity: PfChoice = "all"
    mf: PfChoice = "all"
    etf: PfChoice = "all"


# task #316: the dashboard's own choices, saved like the Showing bar: the section shown, the portfolio of "Your portfolios at a glance", the Global
# markets region, how "Your investments today" is sorted, whose results and filings, and the cards hidden from the ⋯ menu
class DashUi(BaseModel):
    sec: Literal["all", "money", "watch", "market", "news", "tools"] = "all"
    glance: Literal["eq", "mf", "etf"] = "eq"
    region: Literal["us", "europe", "asia", "commod", "fx"] = "us"
    invSort: Literal["move", "gain", "fall", "reading", "az"] = "move"
    who: Literal["market", "mine"] = "market"
    hidden: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,24}$")]] = Field(default_factory=list, max_length=30)


# task #616 (dashboard packs of 8 Dec 2026, pack 00): the dashboard's 14 numbered sections in the member's order, which are hidden, which half sections
# are made full width, the "Set up for" persona ("own" once changed by hand), Compact / Detailed, "In plain words", the tab Your money opens on and
# whether the first-visit tour was seen. The frontend uses the same names (lib/fdLayout.ts).
# task #748: "brief" (05 Market brief) joins; "funds", "screens", "learn" and "tools" stay accepted so a layout saved before task #748 still saves
FdId = Literal["money", "alerts", "news", "market", "sectors", "flows", "global", "heat", "week", "funds", "income", "screens", "learn", "tools", "brief"]


class DashLayout(BaseModel):
    model_config = ConfigDict(extra="forbid")
    v: int = Field(default=0, ge=0, le=99)   # task #748: the layout version (2 = the 16 Dec 2026 pack); an older layout is moved once by the page
    person: Literal["start", "long", "daily", "funds", "research", "income", "own", "active"] = "own"   # task #748: "active" = Active trader
    order: List[FdId] = Field(default_factory=list, max_length=15)
    hidden: List[FdId] = Field(default_factory=list, max_length=15)
    collapsed: List[FdId] = Field(default_factory=list, max_length=15)   # task #748: sections folded (the pack's "collapsed2")
    wide: List[FdId] = Field(default_factory=list, max_length=15)
    density: Literal["compact", "detailed"] = "detailed"
    explain: bool = False
    tab: Literal["all", "eq", "mf", "etf", "watch"] = "all"
    tour: bool = False
    alertsOpen: bool = False   # task #616 (pack 03): Alerts left open by the member (it opens by itself on a new alert either way)


class PrefsIn(BaseModel):
    theme: Optional[Literal["light", "dark"]] = None
    palette: Literal["gold", "champagne", "bronze", "graphite", "midnight", "emerald"] = "gold"
    density: Literal["comfortable", "compact"] = "comfortable"
    alerts: bool = True
    screenAlerts: bool = True
    profitGap: bool = True
    rotationCorner: bool = True      # built-in Sector Rotation alerts (finlit/rotation_alerts.py)
    rotationRank: bool = False
    digest: bool = False
    dashboard: List[Widget] = Field(default_factory=list, max_length=30)
    dashV: int = Field(default=0, ge=0, le=99)   # the dashboard layout version the member's layout follows (task #195: 2); the site moves an older layout once
    # industries the member watches from an industry page ("Add to watch", final pages pack 07): their Sector Rotation alerts come too (finlit/rotation_alerts.py)
    sectorWatch: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")]] = Field(default_factory=list, max_length=60)
    # task #333 (file 30): Sector Pulse "Alert me", one entry per alert: "<state|box|top5|flag|bounce|top3|week>:<sectors|industries>:<slug>" (finlit/sector_alerts.py; flag, bounce, top3 and week: task #753)
    sectorAlerts: List[Annotated[str, StringConstraints(pattern=r"^(state|box|top5|flag|bounce|top3|week):(sectors|industries):[a-z0-9][a-z0-9-]{0,79}$")]] = Field(default_factory=list, max_length=180)
    dashPortfolios: Optional[DashPortfolios] = None   # task #248: the dashboard's Showing bar; none means All accounts everywhere
    # task #251: themes the member follows on Discover (their slugs). Stored with the account; no alert reads them yet.
    followThemes: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")]] = Field(default_factory=list, max_length=40)
    # task #277: the views of a page the member has opened once ("mi:equity"), so a view not yet opened carries "Not opened yet" on every device
    viewsSeen: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,12}:[a-z0-9-]{1,24}$")]] = Field(default_factory=list, max_length=60)
    # task #315: Word of the Day bookmarks (glossary term ids, newest first; every id in glossary_data.json matches this pattern) and the India date
    # (YYYY-MM-DD) the member last opened the word, which hides the header's "new today" dot on every device. An empty date means not opened yet.
    wordBookmarks: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")]] = Field(default_factory=list, max_length=200)
    wordSeen: Optional[Annotated[str, StringConstraints(pattern=r"^(?:\d{4}-\d{2}-\d{2})?$")]] = None
    dashUi: Optional[DashUi] = None   # task #316: the dashboard's section, portfolio, region, sort, results-and-filings scope and hidden cards
    aiMemory: bool = True   # task #349 PR 2: FinLit AI keeps the member's questions for 180 days (ask/memory.py); false writes nothing new
    # task #929: when the portfolio pages' New for you is told by a notice (finlit/portfolio_pages/tell.py): c only when something changes, d every trading
    # evening, w Saturday morning, n never. None: the member has not chosen, so nothing is sent.
    portfolioNotes: Optional[Literal["c", "d", "w", "n"]] = None
    reportNotice: bool = True   # task #957: the bell's "Your December report is ready" when a month-end copy was made (finlit/myreport/copies.py)
    reportFull: bool = False    # task #957: the report opens in Full instead of Short
    morningBrief: bool = True   # task #831 (FinLit AI D10): the weekday morning brief and its trend alerts (finlit/brief/); false: none is built
    # task #388 (developer file 36, change 9): blocks of a page the member hid ("eq:grid", the Equity portfolio's Share by share grid), so it stays hidden on every device
    hiddenBlocks: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,12}:[a-z0-9-]{1,24}$")]] = Field(default_factory=list, max_length=40)
    # F&O Academy (Learn, 27 Nov 2026): lessons marked done (lesson ids), quiz scores "<lesson>:<highest score>:<questions>" and the lesson opened
    # last, so progress and "Continue where you left off" follow the member to every device (frontend lib/academy.ts uses the same patterns)
    academyDone: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,47}$")]] = Field(default_factory=list, max_length=120)
    academyQuiz: List[Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{0,47}:[0-9]:[1-9]$")]] = Field(default_factory=list, max_length=120)
    academyLast: Optional[Annotated[str, StringConstraints(pattern=r"^(?:[a-z0-9][a-z0-9-]{0,47})?$")]] = None
    # task #499 (developer file 43, Part G): where the menu sits for this member, the side menu or the top bar, so it follows them to every device.
    # Task #660 (SW-8, the 13 Dec v2 pack: "top-menu-only was agreed"): the top bar is the default; navV 2 marks a choice made since then (the site moves
    # a "side" saved earlier, when it was the default, to the top bar once; frontend lib/prefs.ts NAV_V)
    navPosition: Literal["side", "top"] = "top"
    navV: int = Field(default=0, ge=0, le=99)
    # the menus of 26 Dec 2026: pages the member pinned in the menu, by address, in the order pinned, so the pins follow them to every device (frontend
    # lib/prefs.ts keeps the same pattern and the same eight)
    navPins: List[Annotated[str, StringConstraints(pattern=r"^/[a-z0-9/#-]{1,60}$")]] = Field(default_factory=list, max_length=8)
    dashLayout: Optional[DashLayout] = None   # task #616: the dashboard's sections, persona, width, density, "In plain words" and the tour


# ------------------------------------------------------------------ helpers
def public_user(row: Any) -> Dict[str, Any]:
    return {"id": str(row["id"]), "email": row["email"], "name": row["name"], "role": row["role"], "plan": plan_key(row["plan"]),
            "verified": row["email_verified_at"] is not None, "mfa": row["totp_enabled_at"] is not None}


def email_hash(email: str) -> str:
    return crypto.token_hash("email:" + email)[:32]


# ------------------------------------------------------------------ wrong passwords and the emailed reset code (owner, 17 November 2026)
# Five wrong passwords for one account from one address pause sign-in there for 15 minutes, and the message points to "Forgot password".
# Counted per account AND address: one address alone would let one person lock out an office or a mobile network, and nobody elsewhere can lock
# the owner out. Counted the same way when the account does not exist, so the answer never reveals whether it does.
WRONG_PW_MAX = 5
WRONG_PW_SECONDS = 15 * 60
# "Forgot password" also emails a 6-digit code (15 minutes; 5 wrong tries cancel it). Only a keyed hash of it is kept, in Redis, never the code.
CODE_SECONDS = 15 * 60
CODE_TRIES = 5


def _wrong_key(email: str, ip: str) -> str:
    from ..security import _bucket_ip
    return f"auth:wrongpw:{email_hash(email)}|{_bucket_ip(ip)}"


async def _wrong_state(redis, key: str) -> tuple[int, int]:
    """(wrong passwords so far, seconds until the count clears). (0, 0) when Redis cannot answer: the other limits still apply."""
    try:
        count = int(await redis.get(key) or 0)
        ttl = await redis.ttl(key) if count else 0
        return count, max(int(ttl or 0), 0)
    except Exception:
        return 0, 0


async def _wrong_add(redis, key: str) -> int:
    try:
        async with redis.pipeline(transaction=False) as pipe:
            pipe.set(key, 0, ex=WRONG_PW_SECONDS, nx=True)     # the 15 minutes start at the first wrong password (INCR keeps the expiry)
            pipe.incr(key)
            _, count = await pipe.execute()
        return int(count)
    except Exception:
        return 0


async def clear_wrong_passwords(redis, email: str) -> None:
    """After a password reset the owner signs in at once: every address's count for this account is cleared."""
    try:
        async for key in redis.scan_iter(match=f"auth:wrongpw:{email_hash(email)}|*", count=200):
            await redis.delete(key)
    except Exception:
        pass


def _too_many_wrong(retry: int) -> HTTPException:
    minutes = max(1, -(-retry // 60))
    return HTTPException(status_code=429, detail={
        "status": "too_many_wrong", "retryAfter": retry,
        "detail": f"Too many wrong passwords. Wait {minutes} minute{'s' if minutes != 1 else ''}, or reset your password with Forgot password."},
        headers={"Retry-After": str(retry)})


def _code_hash(secret: str, user_id: str, code: str) -> str:
    return hmac.new(secret.encode(), f"reset-code:{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


async def issue_token(pool, user_id: str, kind: str, ttl: timedelta) -> str:
    raw, th = crypto.new_token()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE email_tokens SET used_at = now() WHERE user_id = $1 AND kind = $2 AND used_at IS NULL", user_id, kind)
        await conn.execute("INSERT INTO email_tokens (user_id, kind, token_hash, expires_at) VALUES ($1, $2, $3, $4)",
                           user_id, kind, th, datetime.now(timezone.utc) + ttl)
    return raw


async def consume_token(pool, raw: str, kind: str) -> Optional[str]:
    """Mark a token used and return its user id, or None when unknown, used or expired."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE email_tokens SET used_at = now() WHERE token_hash = $1 AND kind = $2 AND used_at IS NULL AND expires_at > now() RETURNING user_id",
            crypto.token_hash(raw), kind)
    return str(row["user_id"]) if row else None


def set_session_cookie(request: Request, response: Response, raw: str, role: str) -> None:
    from .service import session_limits
    st: Settings = request.app.state.settings
    absolute, _ = session_limits(st, role)
    response.set_cookie(cookie_name(st), raw, max_age=int(absolute.total_seconds()), httponly=True, secure=st.cookie_secure,
                        samesite=st.cookie_samesite, path="/")


def clear_session_cookie(request: Request, response: Response) -> None:
    st: Settings = request.app.state.settings
    response.delete_cookie(cookie_name(st), path="/", secure=st.cookie_secure, httponly=True, samesite=st.cookie_samesite)


GENERIC_SIGNUP = {"status": "check_email", "detail": "If that address can be used, we have sent a message to confirm it."}
MOBILE_INDEX = "users_mobile_uniq"   # migration 138: one account per mobile
# Changing the mobile answers 409 when another account has the number (one account per mobile), so the changes are counted: per account per day,
# and per address per hour (one person with several accounts). Only a request that would change the stored number counts; name-only saves never do.
MOBILE_CHANGES_PER_DAY = 5
MOBILE_CHANGES_PER_ADDRESS = 20


# ------------------------------------------------------------------ sign up / verify / sign in
@router.post("/auth/register", status_code=202)
async def register(request: Request, body: SignUp):
    pre_session_guard(request)
    st: Settings = request.app.state.settings
    pool = request.app.state.store.pool
    ip = ip_of(request)
    await limit(request, "reg", ip, 8, 3600)
    email = crypto.normalise_email(body.email)
    if not email:
        raise fail(422, "invalid_email", "Enter a valid email address.")
    if not body.accept_terms:
        raise fail(422, "terms_required", "Please accept the Terms and Privacy policy to create an account.")
    problem = crypto.password_problem(body.password, email)
    if problem:
        raise fail(422, "weak_password", problem)
    mobile = crypto.normalise_mobile(body.mobile)
    if not mobile:
        raise fail(422, "invalid_mobile", "Enter a valid 10-digit Indian mobile number.")
    await limit(request, "regmail", email_hash(email), 3, 3600)
    name = (body.name or "").strip()[:80] or None
    async with pool.acquire() as conn:
        exists = await conn.fetchrow("SELECT id, name FROM users WHERE lower(email) = $1", email)
    if exists:
        await crypto.verify_password(crypto.dummy_hash(), body.password)   # timing: spend the same Argon2 cost as the new-account branch, so the response time never reveals whether the email already has an account (as login does for an unknown account)
        subject, text = mail.already_mail(f"{st.public_site_url}/login")
        await request.app.state.mailer.send(email, subject, text)
        return Response(content=json.dumps(GENERIC_SIGNUP), status_code=202, media_type="application/json", headers=NO_STORE)
    pw = await crypto.hash_password(body.password)
    async with pool.acquire() as conn:
        try:
            # the server sets every other column (role 'investor', plan, status) from the table's defaults; nothing else comes from the request
            uid = await conn.fetchval("INSERT INTO users (email, name, password_hash, email_verified_at, mobile) VALUES ($1, $2, $3, CASE WHEN $4 THEN now() END, $5) RETURNING id",
                                      email, name, pw, st.auto_verify_email, mobile)
        except asyncpg.UniqueViolationError as exc:
            # Only the unique indexes are an expected answer here; any other database error goes to the app's normal error handling. Every path
            # ends in exactly one email and the same 202: a missing email would tell whoever signed up that the mobile has an account, and leave
            # a real owner who typed their own number waiting for a confirmation that never comes.
            if getattr(exc, "constraint_name", None) == MOBILE_INDEX:   # one account per mobile (owner, 24 Nov): say so to the address that signed up
                subject, text = mail.mobile_taken_mail(f"{st.public_site_url}/login", f"{st.public_site_url}/contact", name)
            else:   # a parallel sign-up with this email won the email index: the existing-account mail
                subject, text = mail.already_mail(f"{st.public_site_url}/login")
            await request.app.state.mailer.send(email, subject, text)
            return Response(content=json.dumps(GENERIC_SIGNUP), status_code=202, media_type="application/json", headers=NO_STORE)
    await audit(pool, str(uid), "register", email_hash(email), ip, terms=True)
    if st.auto_verify_email:  # staging only (refused in production): the account is already confirmed
        return Response(content=json.dumps({"status": "created", "detail": "Your account is ready. Sign in to continue."}), status_code=201,
                        media_type="application/json", headers=NO_STORE)
    raw = await issue_token(pool, str(uid), "verify", timedelta(hours=24))
    subject, text = mail.verify_mail(f"{st.public_site_url}/verify-email?token={raw}", name)
    await request.app.state.mailer.send(email, subject, text)
    return Response(content=json.dumps(GENERIC_SIGNUP), status_code=202, media_type="application/json", headers=NO_STORE)


@router.post("/auth/verify-email")
async def verify_email(request: Request, body: TokenOnly):
    pre_session_guard(request)
    await limit(request, "verify", ip_of(request), 30, 3600)
    pool = request.app.state.store.pool
    uid = await consume_token(pool, body.token, "verify")
    if not uid:
        raise fail(400, "invalid_token", "This link has expired or was already used. Request a new one from the sign-in page.")
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET email_verified_at = COALESCE(email_verified_at, now()) WHERE id = $1", uid)
    await forget_cached(request.app, uid)
    await audit(pool, uid, "verify_email", None, ip_of(request))
    return Response(content=json.dumps({"status": "verified"}), media_type="application/json", headers=NO_STORE)


@router.post("/auth/resend-verification", status_code=202)
async def resend_verification(request: Request, body: EmailOnly):
    pre_session_guard(request)
    st: Settings = request.app.state.settings
    pool = request.app.state.store.pool
    await limit(request, "resend", ip_of(request), 8, 3600)
    email = crypto.normalise_email(body.email)
    if email:
        await limit(request, "resendmail", email_hash(email), 3, 3600)
        async with pool.acquire() as conn:
            u = await conn.fetchrow("SELECT id, name FROM users WHERE lower(email) = $1 AND email_verified_at IS NULL AND status = 'active'", email)
        if u:
            raw = await issue_token(pool, str(u["id"]), "verify", timedelta(hours=24))
            subject, text = mail.verify_mail(f"{st.public_site_url}/verify-email?token={raw}", u["name"])
            await request.app.state.mailer.send(email, subject, text)
    return Response(content=json.dumps(GENERIC_SIGNUP), status_code=202, media_type="application/json", headers=NO_STORE)


@router.post("/auth/login")
async def login(request: Request, response: Response, body: SignIn):
    pre_session_guard(request)
    pool = request.app.state.store.pool
    ip = ip_of(request)
    await limit(request, "login", ip, 20, 600)
    email = crypto.normalise_email(body.email)
    invalid = fail(401, "invalid_credentials", "Email or password is not correct.")
    if not email:
        await crypto.verify_password(crypto.dummy_hash(), body.password)
        raise invalid
    # Guessing is slowed per account AND per address, the same way whether or not the account exists (so a refusal never reveals an account), and an
    # attacker's attempts from elsewhere cannot lock the owner out: there is no account-wide lock, only these budgets.
    await limit(request, "loginpair", email_hash(email) + "|" + ip, 10, 900)
    await limit(request, "loginmail", email_hash(email), 200, 3600)
    redis = request.app.state.store.redis
    wrong_key = _wrong_key(email, ip)
    wrong, retry = await _wrong_state(redis, wrong_key)
    if wrong >= WRONG_PW_MAX:
        raise _too_many_wrong(retry or WRONG_PW_SECONDS)

    async def wrong_password() -> HTTPException:
        count = await _wrong_add(redis, wrong_key)
        if count >= WRONG_PW_MAX:
            return _too_many_wrong(WRONG_PW_SECONDS)
        left = WRONG_PW_MAX - count if count else None
        detail = "Email or password is not correct." + (f" {left} tr{'ies' if left != 1 else 'y'} left before sign-in pauses for 15 minutes." if left is not None else "")
        return HTTPException(status_code=401, detail={"status": "invalid_credentials", "detail": detail, **({"triesLeft": left} if left is not None else {})})

    try:
        async with pool.acquire() as conn:
            u = await conn.fetchrow("SELECT * FROM users WHERE lower(email) = $1", email)
    except asyncio.TimeoutError:   # the database did not answer in time (waking up, or refusing): other database errors get the same answer from the global handler
        raise fail(503, "db_unavailable", wake.DB_DOWN_MESSAGE)
    if u is None:
        await crypto.verify_password(crypto.dummy_hash(), body.password)
        raise await wrong_password()
    ok = await crypto.verify_password(u["password_hash"], body.password)

    async def count_failure() -> None:   # kept for the audit trail and the admin console; the budgets above do the slowing down
        async with pool.acquire() as conn:
            await conn.execute("UPDATE users SET failed_logins = failed_logins + 1 WHERE id = $1", u["id"])
        await audit(pool, str(u["id"]), "login_failed", None, ip)

    if not ok or u["status"] != "active":
        if ok is False:
            await count_failure()
            raise await wrong_password()
        raise invalid
    if u["email_verified_at"] is None:
        raise fail(403, "email_not_verified", "Confirm your email first. We sent you a link when you signed up.")
    mfa_ok = False
    if u["totp_enabled_at"]:
        if not body.code:
            raise HTTPException(status_code=401, detail={"status": "mfa_required", "detail": "Enter the 6-digit code from your authenticator app."})
        secret = crypto.decrypt_secret(request.app.state.settings.secret_key, u["totp_secret_enc"] or "")
        step = crypto.verify_totp(secret, body.code, u["totp_last_step"]) if secret else None
        if step is None:
            await count_failure()
            raise fail(401, "invalid_code", "That code is not correct or was already used.")
        async with pool.acquire() as conn:
            await conn.execute("UPDATE users SET totp_last_step = $2 WHERE id = $1", u["id"], step)
        mfa_ok = True
    elif u["role"] == "admin" and not request.app.state.settings.admin_require_mfa:
        mfa_ok = True   # the owner chose to run without the authenticator for now (ADMIN_REQUIRE_MFA=0)
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET failed_logins = 0, locked_until = NULL, last_login_at = now() WHERE id = $1", u["id"])
    try:
        await redis.delete(wrong_key)
    except Exception:
        pass
    if crypto.needs_rehash(u["password_hash"]):
        async with pool.acquire() as conn:
            await conn.execute("UPDATE users SET password_hash = $2 WHERE id = $1", u["id"], await crypto.hash_password(body.password))
    raw, csrf = await create_session(request.app, u, ip, request.headers.get("user-agent", ""), mfa_ok)
    set_session_cookie(request, response, raw, u["role"])
    response.headers.update(NO_STORE)
    await audit(pool, str(u["id"]), "login", None, ip, mfa=mfa_ok)
    plan = plan_key(u["plan"]) if not (u["plan_until"] and u["plan_until"] < datetime.now(timezone.utc)) else "free"
    user = {**public_user(u), "plan": plan, "mfaOk": mfa_ok}
    return {"user": user, "csrf": csrf, "mfaSetupRequired": u["role"] == "admin" and not u["totp_enabled_at"] and request.app.state.settings.admin_require_mfa}


@router.post("/auth/logout")
async def logout(request: Request, response: Response):
    st: Settings = request.app.state.settings
    ctx = await current(request)
    if ctx.authed:
        if not origin_allowed(request):
            raise fail(403, "bad_origin")
        token = request.cookies.get(cookie_name(st), "")
        async with request.app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM sessions WHERE token_hash = $1", crypto.token_hash(token))
        await forget_cached(request.app, ctx.user_id, crypto.token_hash(token))
        await audit(request.app.state.store.pool, ctx.user_id, "logout", None, ip_of(request))
    clear_session_cookie(request, response)
    response.headers.update(NO_STORE)
    return {"status": "signed_out"}


@router.post("/auth/forgot", status_code=202)
async def forgot(request: Request, body: EmailOnly):
    pre_session_guard(request)
    st: Settings = request.app.state.settings
    pool = request.app.state.store.pool
    await limit(request, "forgot", ip_of(request), 8, 3600)
    email = crypto.normalise_email(body.email)
    if email:
        await limit(request, "forgotmail", email_hash(email), 3, 3600)
        async with pool.acquire() as conn:
            u = await conn.fetchrow("SELECT id FROM users WHERE lower(email) = $1 AND status = 'active'", email)
        if u:
            raw = await issue_token(pool, str(u["id"]), "reset", timedelta(hours=1))
            code = f"{secrets.randbelow(10 ** 6):06d}"
            redis = request.app.state.store.redis
            try:
                await redis.set(f"auth:resetcode:{u['id']}", _code_hash(st.secret_key, str(u["id"]), code), ex=CODE_SECONDS)
                await redis.delete(f"auth:resetcode:tries:{u['id']}")
            except Exception:
                code = ""        # Redis cannot keep it: the email carries the link only
            subject, text = mail.reset_mail(f"{st.public_site_url}/reset-password?token={raw}", code)
            await request.app.state.mailer.send(email, subject, text)
            await audit(pool, str(u["id"]), "password_reset_requested", None, ip_of(request))
    return Response(content=json.dumps({"status": "check_email", "detail": "If an account exists for that address, we have sent a 6-digit code and a reset link."}),
                    status_code=202, media_type="application/json", headers=NO_STORE)


@router.post("/auth/reset")
async def reset(request: Request, body: ResetIn):
    pre_session_guard(request)
    pool = request.app.state.store.pool
    await limit(request, "reset", ip_of(request), 15, 3600)
    async with pool.acquire() as conn:
        peek = await conn.fetchrow("SELECT u.email FROM email_tokens t JOIN users u ON u.id = t.user_id WHERE t.token_hash = $1 AND t.kind = 'reset' "
                                   "AND t.used_at IS NULL AND t.expires_at > now()", crypto.token_hash(body.token))
    if not peek:
        raise fail(400, "invalid_token", "This link has expired or was already used. Request a new one.")
    problem = crypto.password_problem(body.password, peek["email"])
    if problem:
        raise fail(422, "weak_password", problem)
    uid = await consume_token(pool, body.token, "reset")
    if not uid:
        raise fail(400, "invalid_token", "This link has expired or was already used. Request a new one.")
    pw = await crypto.hash_password(body.password)
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET password_hash = $2, password_changed_at = now(), failed_logins = 0, locked_until = NULL, "
                           "email_verified_at = COALESCE(email_verified_at, now()) WHERE id = $1", uid, pw)
    await revoke_all(request.app, uid)
    try:
        await request.app.state.store.redis.delete(f"auth:resetcode:{uid}")
    except Exception:
        pass
    await clear_wrong_passwords(request.app.state.store.redis, peek["email"])
    await audit(pool, uid, "password_reset", None, ip_of(request))
    return Response(content=json.dumps({"status": "password_changed"}), media_type="application/json", headers=NO_STORE)


@router.post("/auth/reset-code")
async def reset_with_code(request: Request, body: ResetCodeIn):
    """The second page of "Forgot password": the 6-digit code from the email and the new password. Five wrong codes cancel the code. The answer is
    the same whether or not the account exists."""
    pre_session_guard(request)
    st: Settings = request.app.state.settings
    pool, redis = request.app.state.store.pool, request.app.state.store.redis
    ip = ip_of(request)
    await limit(request, "resetcode", ip, 15, 3600)
    email = crypto.normalise_email(body.email)
    wrong = fail(400, "invalid_code", "That code is not correct or has expired. Check the latest email, or request a new code.")
    if not email:
        raise wrong
    await limit(request, "resetcodemail", email_hash(email), 10, 3600)
    code = re.sub(r"\s+", "", body.code)
    async with pool.acquire() as conn:
        u = await conn.fetchrow("SELECT id, email FROM users WHERE lower(email) = $1 AND status = 'active'", email)
    if u is None or not re.fullmatch(r"\d{6}", code):
        raise wrong
    uid = str(u["id"])
    key, tries_key = f"auth:resetcode:{uid}", f"auth:resetcode:tries:{uid}"
    stored = await redis.get(key)
    stored = stored.decode() if isinstance(stored, bytes) else stored
    if not stored:
        raise wrong
    if not hmac.compare_digest(stored, _code_hash(st.secret_key, uid, code)):
        async with redis.pipeline(transaction=False) as pipe:
            pipe.set(tries_key, 0, ex=CODE_SECONDS, nx=True)
            pipe.incr(tries_key)
            _, tries = await pipe.execute()
        if int(tries) >= CODE_TRIES:
            await redis.delete(key, tries_key)
            await audit(pool, uid, "password_reset_code_cancelled", None, ip)
            raise fail(400, "code_cancelled", "Too many wrong codes, so this code no longer works. Request a new code.")
        raise wrong
    problem = crypto.password_problem(body.password, u["email"])
    if problem:
        raise fail(422, "weak_password", problem)          # the code stays valid: the member only picks a stronger password
    if not await redis.delete(key):                        # used once: a second request with the same code finds nothing
        raise wrong
    await redis.delete(tries_key)
    pw = await crypto.hash_password(body.password)
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET password_hash = $2, password_changed_at = now(), failed_logins = 0, locked_until = NULL, "
                           "email_verified_at = COALESCE(email_verified_at, now()) WHERE id = $1", uid, pw)
        await conn.execute("UPDATE email_tokens SET used_at = now() WHERE user_id = $1 AND kind = 'reset' AND used_at IS NULL", uid)   # the link in the same email stops working
    await revoke_all(request.app, uid)
    await clear_wrong_passwords(redis, u["email"])
    await audit(pool, uid, "password_reset", None, ip, how="code")
    return Response(content=json.dumps({"status": "password_changed"}), media_type="application/json", headers=NO_STORE)


# ------------------------------------------------------------------ who am I
def prism_reports_per_day(ctx) -> Optional[int]:
    """Task #311: the FinLit Prism reports this member may open in a day, the number the Prism page shows ("You can open N a day"). The same table
    the report feed enforces (prism.PLAN_REPORTS); None for an administrator (not limited) and for a plan without Prism reports."""
    from ..prism import PLAN_REPORTS          # imported here: prism imports this package
    if getattr(ctx, "role", None) == "admin" and not (getattr(ctx, "extra", None) or {}).get("view_as"):
        return None
    return PLAN_REPORTS.get((ctx.plan or "").lower())


def limits_for(plan: str) -> Dict[str, int]:
    return LIMITS.get(plan, LIMITS["basic"])


@router.get("/auth/me")
async def me(request: Request):
    from ..myreport.api import named as report_named   # here, not at the top: that module imports this one
    from ..alerts2.flag import named as alerts_named   # task #958, the same way
    ctx = await current(request)
    from ..lab.access import features_of   # here, not at the top: lab.access imports this module
    body = {"user": ctx.public() if ctx.authed else None, "plan": ctx.plan_key, "tier": ctx.plan, "limits": limits_for(ctx.plan), "csrf": ctx.csrf if ctx.authed else None,
            "showcase": sorted(request.app.state.settings.showcase_symbols),  # the free example companies: their reports are sent in full to everyone
            "prismReportsPerDay": prism_reports_per_day(ctx),
            "features": await features_of(request.app.state.store.pool, ctx)   # admin-granted features (Trading Lab), whatever the plan
            + await report_named(request.app.state.store.pool, ctx)   # "my_report" while My investments report is open to this member (task #957)
            + await alerts_named(request.app.state.store.pool, ctx)}   # "alerts_v2" while the new Alerts feature is open to this member (task #958)
    if ctx.authed and ctx.role == "admin":
        body["user"]["staySignedIn"] = request.app.state.settings.admin_stay_signed_in   # task #914: the account page says so to the admin
    response = Response(content=json.dumps(body), media_type="application/json", headers={**NO_STORE, "Vary": "Cookie"})
    # Task #914: every page load asks /auth/me, so an administrator's session and cookie are renewed here (at most once a day) and never run out
    # while ADMIN_STAY_SIGNED_IN is on; only signing out ends them.
    if ctx.authed and ctx.role == "admin" and await renew_admin_session(request.app, ctx):
        set_session_cookie(request, response, request.cookies.get(cookie_name(request.app.state.settings), ""), ctx.role)
    return response


@router.get("/me/profile")
async def my_profile(request: Request, ctx: Ctx = Depends(secure_ctx)):
    """The member's own name, email and mobile (the mobile is shown only to its owner)."""
    async with request.app.state.store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT name, email, mobile FROM users WHERE id = $1", ctx.user_id)
    return Response(content=json.dumps({"name": r["name"], "email": r["email"], "mobile": r["mobile"]} if r else {}), media_type="application/json", headers=NO_STORE)


@router.patch("/me")
async def update_profile(request: Request, body: ProfileIn, ctx: Ctx = Depends(secure_ctx)):
    """Name and mobile. A mobile change is limited to MOBILE_CHANGES_PER_DAY per account and MOBILE_CHANGES_PER_ADDRESS an hour per address (429)."""
    name = (body.name or "").strip()[:80] or None
    mobile = None
    if body.mobile is not None:
        mobile = crypto.normalise_mobile(body.mobile)
        if not mobile:
            raise fail(422, "invalid_mobile", "Enter a valid 10-digit Indian mobile number.")
    pool = request.app.state.store.pool
    if mobile:
        async with pool.acquire() as conn:
            stored = await conn.fetchval("SELECT mobile FROM users WHERE id = $1", ctx.user_id)
        if mobile != stored:   # a real change: counted, so the 409 cannot be used to test many numbers for an account
            await limit(request, "mobchg", ctx.user_id, MOBILE_CHANGES_PER_DAY, 86400)
            await limit(request, "mobchgip", ip_of(request), MOBILE_CHANGES_PER_ADDRESS, 3600)
    async with pool.acquire() as conn:
        try:
            if mobile:
                await conn.execute("UPDATE users SET name = $2, mobile = $3 WHERE id = $1", ctx.user_id, name, mobile)
            else:
                await conn.execute("UPDATE users SET name = $2 WHERE id = $1", ctx.user_id, name)
        except asyncpg.UniqueViolationError:
            raise fail(409, "mobile_taken", "That mobile number cannot be used. Try another.") from None
    await forget_cached(request.app, ctx.user_id)
    return {"status": "saved", "name": name, **({"mobile": mobile} if mobile else {})}


@router.post("/me/password")
async def change_password(request: Request, body: ChangePw, ctx: Ctx = Depends(secure_ctx)):
    pool = request.app.state.store.pool
    await limit(request, "chpw", ctx.user_id, 8, 900)
    async with pool.acquire() as conn:
        u = await conn.fetchrow("SELECT password_hash, email FROM users WHERE id = $1", ctx.user_id)
    if not await crypto.verify_password(u["password_hash"], body.current):
        raise fail(403, "wrong_password", "Your current password is not correct.")
    problem = crypto.password_problem(body.new, u["email"])
    if problem:
        raise fail(422, "weak_password", problem)
    pw = await crypto.hash_password(body.new)
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET password_hash = $2, password_changed_at = now() WHERE id = $1", ctx.user_id, pw)
        # security checkup (24 Nov 2026): a reset email still in the inbox stops working too, as it does after a reset by code or link
        await conn.execute("UPDATE email_tokens SET used_at = now() WHERE user_id = $1 AND kind = 'reset' AND used_at IS NULL", ctx.user_id)
    try:
        await request.app.state.store.redis.delete(f"auth:resetcode:{ctx.user_id}", f"auth:resetcode:tries:{ctx.user_id}")
    except Exception:
        pass
    await revoke_all(request.app, ctx.user_id, keep_session=ctx.session_id)
    await audit(pool, ctx.user_id, "password_changed", None, ip_of(request))
    return {"status": "password_changed"}


@router.get("/me/sessions")
async def list_sessions(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, created_at, last_seen_at, ip, user_agent FROM sessions WHERE user_id = $1 AND expires_at > now() ORDER BY last_seen_at DESC", ctx.user_id)
    return {"sessions": [{"id": str(r["id"]), "createdAt": r["created_at"].isoformat(), "lastSeenAt": r["last_seen_at"].isoformat(),
                          "ip": r["ip"], "agent": (r["user_agent"] or "")[:120], "current": str(r["id"]) == ctx.session_id} for r in rows]}


@router.delete("/me/sessions/{sid}")
async def end_session(request: Request, sid: str, ctx: Ctx = Depends(secure_ctx)):
    if not re.fullmatch(r"[0-9a-f-]{36}", sid):
        raise fail(400, "invalid_id")
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM sessions WHERE id = $1 AND user_id = $2", sid, ctx.user_id)
    await forget_cached(request.app, ctx.user_id)
    return {"status": "ended"}


@router.post("/me/sessions/end-others")
async def end_others(request: Request, ctx: Ctx = Depends(secure_ctx)):
    await revoke_all(request.app, ctx.user_id, keep_session=ctx.session_id)
    return {"status": "ended"}


# ------------------------------------------------------------------ authenticator app
@router.post("/me/mfa/setup")
async def mfa_setup(request: Request, ctx: Ctx = Depends(secure_ctx)):
    if ctx.totp:
        raise fail(409, "mfa_enabled", "Two-step sign-in is already on.")
    secret = crypto.new_totp_secret()
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET totp_secret_enc = $2, totp_last_step = 0 WHERE id = $1", ctx.user_id,
                           crypto.encrypt_secret(request.app.state.settings.secret_key, secret))
    return {"secret": secret, "uri": crypto.totp_uri(secret, ctx.email or "")}


@router.post("/me/mfa/enable")
async def mfa_enable(request: Request, body: CodeIn, ctx: Ctx = Depends(secure_ctx)):
    pool = request.app.state.store.pool
    await limit(request, "mfa", ctx.user_id, 10, 900)
    async with pool.acquire() as conn:
        u = await conn.fetchrow("SELECT totp_secret_enc, totp_enabled_at, totp_last_step FROM users WHERE id = $1", ctx.user_id)
    if u["totp_enabled_at"] or not u["totp_secret_enc"]:
        raise fail(409, "mfa_state", "Start set-up again.")
    secret = crypto.decrypt_secret(request.app.state.settings.secret_key, u["totp_secret_enc"])
    step = crypto.verify_totp(secret, body.code, u["totp_last_step"]) if secret else None
    if step is None:
        raise fail(400, "invalid_code", "That code is not correct. Check the time on your phone and try again.")
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET totp_enabled_at = now(), totp_last_step = $2 WHERE id = $1", ctx.user_id, step)
        await conn.execute("UPDATE sessions SET mfa_ok = true WHERE id = $1", ctx.session_id)
    await forget_cached(request.app, ctx.user_id)
    await audit(pool, ctx.user_id, "mfa_enabled", None, ip_of(request))
    return {"status": "enabled"}


@router.post("/me/mfa/disable")
async def mfa_disable(request: Request, body: CodeIn, ctx: Ctx = Depends(secure_ctx)):
    pool = request.app.state.store.pool
    if ctx.role == "admin":
        raise fail(403, "forbidden", "Administrators must keep two-step sign-in on.")
    await limit(request, "mfa", ctx.user_id, 10, 900)
    async with pool.acquire() as conn:
        u = await conn.fetchrow("SELECT totp_secret_enc, totp_last_step FROM users WHERE id = $1", ctx.user_id)
    secret = crypto.decrypt_secret(request.app.state.settings.secret_key, u["totp_secret_enc"] or "") if u["totp_secret_enc"] else None
    if not secret or crypto.verify_totp(secret, body.code, u["totp_last_step"]) is None:
        raise fail(400, "invalid_code", "That code is not correct.")
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET totp_secret_enc = NULL, totp_enabled_at = NULL WHERE id = $1", ctx.user_id)
    await forget_cached(request.app, ctx.user_id)
    await audit(pool, ctx.user_id, "mfa_disabled", None, ip_of(request))
    return {"status": "disabled"}


@router.delete("/me")
async def delete_account(request: Request, response: Response, body: PasswordIn, ctx: Ctx = Depends(secure_ctx)):
    """Erasure on request: the account, sessions and saved state are deleted. Audit rows keep only an opaque id."""
    pool = request.app.state.store.pool
    await limit(request, "delacct", ctx.user_id, 5, 900)
    async with pool.acquire() as conn:
        u = await conn.fetchrow("SELECT password_hash, role FROM users WHERE id = $1", ctx.user_id)
    if u["role"] == "admin":
        raise fail(403, "forbidden", "Administrator accounts are removed by another administrator.")
    if not await crypto.verify_password(u["password_hash"], body.password):
        raise fail(403, "wrong_password", "Your password is not correct.")
    await forget_cached(request.app, ctx.user_id)
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM users WHERE id = $1", ctx.user_id)
    await audit(pool, None, "account_deleted", crypto.token_hash(ctx.user_id)[:16], ip_of(request))
    clear_session_cookie(request, response)
    return {"status": "deleted"}


# ------------------------------------------------------------------ saved state
@router.get("/me/state")
async def get_state(request: Request, ctx: Ctx = Depends(secure_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT watchlist, screens, prefs, portfolio FROM user_state WHERE user_id = $1", ctx.user_id)
    parse = lambda v, d: (json.loads(v) if isinstance(v, str) else v) if v else d  # noqa: E731
    return Response(content=json.dumps({"watchlist": parse(row["watchlist"], {}) if row else {}, "screens": parse(row["screens"], []) if row else [],
                                        "prefs": parse(row["prefs"], {}) if row else {}, "portfolio": parse(row["portfolio"], {}) if row else {}}), media_type="application/json", headers=NO_STORE)


async def save_state(request: Request, ctx: Ctx, column: str, value: Any) -> None:
    sql = {"watchlist": "watchlist", "screens": "screens", "prefs": "prefs", "portfolio": "portfolio"}[column]  # fixed names, never user input
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute(f"INSERT INTO user_state (user_id, {sql}) VALUES ($1, $2::jsonb) "  # nosec B608 - column is from the fixed map above
                           f"ON CONFLICT (user_id) DO UPDATE SET {sql} = EXCLUDED.{sql}, updated_at = now()", ctx.user_id, json.dumps(value))
    if column == "portfolio":   # task #660 A1a: the member's kept portfolio answers belong to the old holdings: stop reading them now
        from ..portfolio_page import member_cache
        await member_cache.holdings_changed(request.app.state.store.redis, str(ctx.user_id))


@router.put("/me/watchlist")
async def put_watchlist(request: Request, body: WatchlistIn, ctx: Ctx = Depends(secure_ctx)):
    need_area(ctx, "eq")
    lim = limits_for(ctx.plan)
    if len(body.lists) > lim["watchlist_lists"]:
        raise fail(403, "plan_limit", f"Your plan includes {lim['watchlist_lists']} lists.", plan="gold")
    total = {s for lst in body.lists for s in lst.symbols}
    if len(total) > lim["watchlist_symbols"]:
        raise fail(403, "plan_limit", f"Your plan includes {lim['watchlist_symbols']} stocks.", plan="gold")
    ids = [lst.id for lst in body.lists]
    if len(set(ids)) != len(ids):
        raise fail(422, "duplicate_list")
    meta = {k: v.model_dump(exclude_none=True) for k, v in body.meta.items() if SYMBOL.match(k)}
    # task #375: the stock lists are saved without touching the fund wishlist kept beside them (watchlist.funds, saved by PUT /me/fund-wishlist)
    async with request.app.state.store.pool.acquire() as conn:
        # task #408: an added price the server filled in (finlit/watchprices.py) is kept when a browser saves an older copy of the same entry without it
        held = await conn.fetchval("SELECT watchlist -> 'meta' FROM user_state WHERE user_id = $1", ctx.user_id)
        held = (json.loads(held) if isinstance(held, str) else held) or {}
        if isinstance(held, dict):
            for k, m in meta.items():
                old = held.get(k)
                if "addedPrice" not in m and isinstance(old, dict) and old.get("addedPrice") and old.get("added") == m.get("added"):
                    m["addedPrice"] = old["addedPrice"]
        await conn.execute("INSERT INTO user_state (user_id, watchlist) VALUES ($1, $2::jsonb) ON CONFLICT (user_id) DO UPDATE SET "
                           "watchlist = EXCLUDED.watchlist || jsonb_build_object('funds', COALESCE(user_state.watchlist -> 'funds', '[]'::jsonb)), updated_at = now()",
                           ctx.user_id, json.dumps({"lists": [lst.model_dump(exclude_none=True) for lst in body.lists], "meta": meta}))
    if any(m.get("target") for m in meta.values()):
        await wake.set_alerts_flag(request.app.state.store.redis, True)   # a price target now exists: the market-hours check must run (the next DB window corrects a false alarm)
    return {"status": "saved"}


@router.put("/me/fund-wishlist")
async def put_fund_wishlist(request: Request, body: FundWishIn, ctx: Ctx = Depends(secure_ctx)):
    """Task #375 ("add a wishlist button here and a person can add in their wishlist a MF or an ETF and they can see it from here"): the schemes a
    member keeps on the Mutual Funds page. Any signed-in member (everything stays free), at most 100. Saved beside the stock lists, never over them."""
    codes = list(dict.fromkeys(body.codes))
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO user_state (user_id, watchlist) VALUES ($1, jsonb_build_object('funds', $2::jsonb)) ON CONFLICT (user_id) DO UPDATE SET "
                           "watchlist = COALESCE(user_state.watchlist, '{}'::jsonb) || jsonb_build_object('funds', $2::jsonb), updated_at = now()",
                           ctx.user_id, json.dumps(codes))
    return {"status": "saved", "count": len(codes)}


@router.put("/me/portfolio")
async def put_portfolio(request: Request, body: PortfolioIn, ctx: Ctx = Depends(secure_ctx)):
    need_area(ctx, "eq")
    cap = limits_for(ctx.plan)["holdings"]
    shares = len({h.symbol for h in body.holdings})          # task #217: the limit counts shares; each buy of a share is its own row (at most 500 rows)
    if shares > cap:
        raise fail(403, "plan_limit", f"Your plan includes {cap} shares.", plan="gold")
    ids = [h.id for h in body.holdings]
    if len(set(ids)) != len(ids):
        raise fail(422, "duplicate_holding")
    pfs = body.portfolios or []
    if len({p.id for p in pfs}) != len(pfs) or len({p.name.strip().lower() for p in pfs}) != len(pfs):
        raise fail(422, "duplicate_portfolio", "Each portfolio needs its own name.")
    state = {"holdings": [h.model_dump(exclude_none=True) for h in body.holdings]}
    if body.portfolios is not None:
        state["portfolios"] = [p.model_dump(exclude_none=True) for p in pfs]
    await save_state(request, ctx, "portfolio", state)
    return {"status": "saved"}


# ---- Task #183: Clear portfolio. The cleared list (rows by ISIN with their quantities) is held on the server for the Undo window, then the clear is final.
CLEAR_UNDO_SECONDS = 10
CLEAR_HOLD_SECONDS = CLEAR_UNDO_SECONDS + 5    # a little longer than the Undo button shows, so a click in its last second still lands


def _clear_key(user_id: str) -> str:
    return f"pfclear:{user_id}"


@router.post("/me/portfolio/clear")
async def clear_portfolio(request: Request, ctx: Ctx = Depends(secure_ctx)):
    """Empty the member's equity portfolio, holding what was there for the Undo window. Watchlists, alerts and the other portfolios are not touched."""
    need_area(ctx, "eq")
    pool, redis = request.app.state.store.pool, request.app.state.store.redis
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT portfolio FROM user_state WHERE user_id = $1", ctx.user_id)
    before = row["portfolio"] if row and row["portfolio"] is not None else {"holdings": []}
    before = json.loads(before) if isinstance(before, str) else before
    await redis.set(_clear_key(ctx.user_id), json.dumps(before), ex=CLEAR_HOLD_SECONDS)
    kept = {"portfolios": before["portfolios"]} if isinstance(before, dict) and before.get("portfolios") else {}   # task #235: the portfolios stay, empty
    await save_state(request, ctx, "portfolio", {"holdings": [], **kept})
    return {"status": "cleared", "removed": len((before or {}).get("holdings") or []), "undoSeconds": CLEAR_UNDO_SECONDS}


@router.post("/me/portfolio/undo-clear")
async def undo_clear_portfolio(request: Request, ctx: Ctx = Depends(secure_ctx)):
    """Put back exactly what Clear portfolio removed, while the Undo window is open; after it the clear is final."""
    need_area(ctx, "eq")
    redis = request.app.state.store.redis
    held = await redis.getdel(_clear_key(ctx.user_id))
    if held is None:
        raise fail(410, "undo_expired", "The clear is final: Undo is only possible for 10 seconds.")
    before = json.loads(held)
    await save_state(request, ctx, "portfolio", before)
    return {"status": "restored", "holdings": before.get("holdings") or []}


@router.put("/me/screens")
async def put_screens(request: Request, body: ScreensIn, ctx: Ctx = Depends(secure_ctx)):
    if len(body.screens) > limits_for(ctx.plan)["screens"]:
        raise fail(403, "plan_limit", "Your plan has reached its saved-screen limit.", plan="silver")
    from ..iq_retire import convert_screens
    # task #283 PR D: a browser that still holds a screen on the retired FinLit IQ saves it on FinLit Prism (marked as converted), never as it was
    saved, _ = convert_screens([s.model_dump() for s in body.screens], drop_retired_model=False)
    await save_state(request, ctx, "screens", saved)
    return {"status": "saved"}


@router.put("/me/prefs")
async def put_prefs(request: Request, body: PrefsIn, ctx: Ctx = Depends(secure_ctx)):
    await save_state(request, ctx, "prefs", body.model_dump(exclude_none=True))
    return {"status": "saved"}


@router.post("/me/plan-request", status_code=201)
async def plan_request(request: Request, body: PlanRequestIn, ctx: Ctx = Depends(secure_ctx)):
    pool = request.app.state.store.pool
    if body.plan in OFF_SALE and ctx.plan_key != body.plan:      # task #959: a page left open from before asks for a plan that is no longer offered
        raise fail(409, "plan_not_offered", "This plan is no longer offered. Gold and Platinum open everything it had.")
    if body.plan == "silver":
        body.plan = "gold"
    if ctx.plan_key == body.plan or KEY_RANK.get(ctx.plan_key, 0) > KEY_RANK[body.plan] or (ctx.plan_key == "combined" and body.plan in ("mfetf", "equity")):
        raise fail(409, "already_included", "Your plan already includes this.")
    await limit(request, "planreq", ctx.user_id, 5, 86400)
    async with pool.acquire() as conn:
        exists = await conn.fetchval("SELECT 1 FROM plan_requests WHERE user_id = $1 AND plan = $2 AND status = 'open'", ctx.user_id, body.plan)
        if not exists:
            await conn.execute("INSERT INTO plan_requests (user_id, plan, note) VALUES ($1, $2, $3)", ctx.user_id, body.plan, (body.note or "").strip() or None)
    await audit(pool, ctx.user_id, "plan_requested", body.plan, ip_of(request))
    return {"status": "requested"}


# ------------------------------------------------------------------ administrators
class AdminUserPatch(BaseModel):
    plan: Optional[Literal["free", "mfetf", "equity", "combined", "gold", "platinum"]] = None      # task #410: the new plans
    plan_days: Optional[int] = Field(default=None, ge=1, le=3650)
    role: Optional[Literal["investor", "admin"]] = None
    status: Optional[Literal["active", "disabled"]] = None
    verify_email: Optional[bool] = None  # true = the administrator confirms this member's email by hand (no mail service needed)


@router.get("/admin/users")
async def admin_users(request: Request, q: str = Query("", max_length=80), page: int = Query(1, ge=1, le=10000), ctx: Ctx = Depends(admin_ctx)):
    like = f"%{q.strip().lower()}%"
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, email, name, role, plan, plan_until, status, email_verified_at, totp_enabled_at, created_at, last_login_at, "
                                "count(*) OVER () AS total FROM users WHERE $1 = '%%' OR lower(email) LIKE $1 OR lower(coalesce(name, '')) LIKE $1 "
                                "ORDER BY created_at DESC LIMIT 25 OFFSET $2", like if q.strip() else "%%", (page - 1) * 25)
    return {"total": rows[0]["total"] if rows else 0, "page": page, "users": [{
        "id": str(r["id"]), "email": r["email"], "name": r["name"], "role": r["role"], "plan": plan_key(r["plan"]),
        "planUntil": r["plan_until"].isoformat() if r["plan_until"] else None, "status": r["status"], "verified": r["email_verified_at"] is not None,
        "mfa": r["totp_enabled_at"] is not None, "createdAt": r["created_at"].isoformat(),
        "lastLoginAt": r["last_login_at"].isoformat() if r["last_login_at"] else None} for r in rows]}


@router.patch("/admin/users/{uid}")
async def admin_patch(request: Request, uid: str, body: AdminUserPatch, ctx: Ctx = Depends(admin_ctx)):
    if not re.fullmatch(r"[0-9a-f-]{36}", uid):
        raise fail(400, "invalid_id")
    if uid == ctx.user_id and (body.role == "investor" or body.status == "disabled"):
        raise fail(409, "self_change", "You cannot remove your own access.")
    pool = request.app.state.store.pool
    sets, args = [], [uid]
    if body.plan is not None:
        args.append(body.plan)
        sets.append(f"plan = ${len(args)}")
        until = datetime.now(timezone.utc) + timedelta(days=body.plan_days) if body.plan_days and body.plan != "free" else None
        args.append(until)
        sets.append(f"plan_until = ${len(args)}")
    if body.role is not None:
        args.append(body.role)
        sets.append(f"role = ${len(args)}")
    if body.status is not None:
        args.append(body.status)
        sets.append(f"status = ${len(args)}")
    if body.verify_email:
        sets.append("email_verified_at = COALESCE(email_verified_at, now())")
    if not sets:
        raise fail(422, "nothing_to_change")
    async with pool.acquire() as conn:
        done = await conn.fetchval(f"UPDATE users SET {', '.join(sets)} WHERE id = $1 RETURNING id", *args)  # nosec B608 - fragments are fixed strings
        if body.plan in PAID_KEYS:
            await conn.execute("UPDATE plan_requests SET status = 'granted', resolved_at = now() WHERE user_id = $1 AND status = 'open' AND plan = $2", uid, body.plan)
    if done is None:
        raise fail(404, "not_found")
    if body.status == "disabled":
        await revoke_all(request.app, uid)
    else:
        await forget_cached(request.app, uid)
    await audit(pool, ctx.user_id, "admin_user_change", uid, ip_of(request), **body.model_dump(exclude_none=True))
    return {"status": "saved"}


@router.get("/admin/plan-requests")
async def admin_plan_requests(request: Request, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT r.id, r.plan, r.note, r.created_at, u.id AS uid, u.email, u.plan AS current FROM plan_requests r "
                                "JOIN users u ON u.id = r.user_id WHERE r.status = 'open' ORDER BY r.created_at LIMIT 100")
    return {"requests": [{"id": r["id"], "plan": r["plan"], "note": r["note"], "createdAt": r["created_at"].isoformat(), "userId": str(r["uid"]),
                          "email": r["email"], "currentPlan": r["current"]} for r in rows]}


@router.post("/admin/plan-requests/{rid}/decline")
async def admin_decline(request: Request, rid: int, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE plan_requests SET status = 'declined', resolved_at = now() WHERE id = $1 AND status = 'open'", rid)
    await audit(request.app.state.store.pool, ctx.user_id, "plan_request_declined", str(rid), ip_of(request))
    return {"status": "declined"}


@router.get("/admin/data-health")
async def admin_data_health(request: Request, ctx: Ctx = Depends(admin_ctx)):
    body = await request.app.state.store.health()
    body["funds"] = await _funds_health(request.app.state.store.pool)
    from .. import dataaudit
    body["fundGaps"] = await dataaudit.fund_gaps(request.app.state.store.pool)   # task #281: every fund data gap, counted each time the panel opens
    from .. import integrity
    body["integrity"] = await integrity.last_result(request.app.state.store.pool)
    from .. import datachecks
    body["dataChecks"] = await datachecks.last_result(request.app.state.store.pool)   # task #675 (L9): the three nightly data checks
    try:
        from .. import results_light
        body["resultsLight"] = await results_light.coverage(request.app.state.store)
    except Exception:   # the quarter-results count is optional for the rest of the panel
        body["resultsLight"] = None
    body["dbWake"] = await wake.stats(request.app.state.store.redis)   # estimated wakes today and compute hours this month, from Redis counters (no Postgres)
    st: Settings = request.app.state.settings
    # How this server tells visitors apart (rate limits, sign-in lockouts): the proxy chain it received from the administrator's own browser,
    # and the address it settled on. That address should be the administrator's own public IP; a Cloudflare or host address means more proxy
    # ranges belong in TRUSTED_PROXIES.
    body["clientIp"] = {"header": st.client_ip_header or None, "chain": request.headers.get(st.client_ip_header) if st.client_ip_header else None,
                        "peer": request.client.host if request.client else None, "resolved": ip_of(request)}
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)


async def _funds_health(pool) -> dict:
    """ETF and mutual fund counts and the last refresh of each, for the admin data-health line. Missing tables read as zero, never an error."""
    out: dict = {}
    async with pool.acquire() as conn:
        for key, sql in (
            ("etf", "SELECT count(*) AS n, count(*) FILTER (WHERE active) AS active, (SELECT max(finished_at) FROM etf_runs WHERE status = 'ok') AS last FROM etf_funds"),
            ("mf", "SELECT count(*) AS n, count(*) FILTER (WHERE active) AS active, count(*) FILTER (WHERE has_hist) AS with_history, (SELECT (value->>'at') FROM mf_meta WHERE key = 'refresh') AS last FROM mf_schemes"),
        ):
            try:
                out[key] = dict(await conn.fetchrow(sql))
            except Exception:   # the table does not exist yet (fresh database): show nothing rather than fail the whole panel
                out[key] = None
    return out


# ------------------------------------------------------------------ news, result dates, documents
class FeedIn(BaseModel):
    kind: Literal["news", "result", "document"]
    title: str = Field(min_length=3, max_length=300)
    symbol: Optional[str] = Field(default=None, max_length=24)
    company: Optional[str] = Field(default=None, max_length=120)
    source: Optional[str] = Field(default=None, max_length=80)
    link: Optional[str] = Field(default=None, max_length=400)
    item_date: _date
    category: Optional[str] = Field(default=None, max_length=80)
    period: Optional[str] = Field(default=None, max_length=24)
    summary: Optional[str] = Field(default=None, max_length=600)

    @field_validator("link")
    @classmethod
    def link_ok(cls, v: Optional[str]) -> Optional[str]:
        if v and not re.match(r"^https://[^\s<>\"']+$", v):
            raise ValueError("link must start with https://")
        return v or None

    @field_validator("symbol")
    @classmethod
    def sym_ok(cls, v: Optional[str]) -> Optional[str]:
        if v and not SYMBOL.match(v.strip().upper()):
            raise ValueError("bad symbol")
        return v.strip().upper() if v else None


FEED_COLS = "kind, title, symbol, company, source, link, item_date, category, period, summary"


def feed_json(r: Any) -> Dict[str, Any]:
    from ..feed import shown_title, topic_of
    return {"id": r["id"], "kind": r["kind"], "title": shown_title(r["title"], r["category"]), "symbol": r["symbol"], "company": r["company"], "source": r["source"], "link": r["link"],
            "date": r["item_date"].isoformat(), "category": r["category"], "period": r["period"], "summary": r["summary"], "auto": r["auto"],
            "topic": r["topic"] or topic_of(r["kind"], r["category"], r["title"]), "sentiment": _sentiment_json(r), "notScored": _not_scored_json(r),
            **_line_json(r)}


def _line_json(r: Any) -> Dict[str, Any]:
    """Task #793 (plan C5): the filing's one-line summary and its kind, made by rules from its own text (finlit/filing_lines.py); a filing the job
    has not reached yet gets the same line made now, so a line is never missing. Only exchange filings get one (news and calendar rows do not)."""
    from ..feed import FILING_SOURCE, shown_title
    keys = set(r.keys()) if hasattr(r, "keys") else set()
    if r["source"] != FILING_SOURCE:
        return {}
    line = r["line"] if "line" in keys else None
    kind = r["line_kind"] if "line_kind" in keys else None
    if not line:
        from ..filing_lines import line_of
        line, kind = line_of(r["category"], r["title"])
    return {"line": shown_title(line), "lineKind": kind}


def _not_scored_json(r: Any) -> Optional[Dict[str, Any]]:
    """Task #736: why the item has no score (sentiment.not_scored), or None when it has one or the row was read without the sentiment columns.
    Additive: `sentiment` keeps its shape; a routine filing has both its routine mark and this reason."""
    from ..sentiment import not_scored
    keys = set(r.keys()) if hasattr(r, "keys") else set()
    if "s_has_row" not in keys:
        return None
    g = (lambda k: r[k] if k in keys else None)
    return not_scored(g("s_state"), has_row=bool(g("s_has_row")), source=g("s_source"), chars=g("s_chars"), read_status=g("r_status"),
                      retry_after=g("r_retry"), has_lead=bool(g("has_lead")), link=g("link"), item_date=g("item_date"), today=datetime.now(IST).date(),
                      kind=g("kind"), category=g("category"), title=g("title"))


def _sentiment_json(r: Any) -> Optional[Dict[str, Any]]:
    """Task #365: the item's sentiment score (-1 .. +1) and band; a routine filing's mark ({"score": None, "band": "routine"}); or None while it is
    not scored yet or had no words to read (sentiment.sentiment_json)."""
    from ..sentiment import sentiment_json
    keys = r.keys() if hasattr(r, "keys") else ()
    if "s_score" not in keys:
        return None
    return sentiment_json(r["s_score"], r["s_state"] if "s_state" in keys else None)


FEED_KINDS = r"^(news|result|document)(,(news|result|document)){0,2}$"


def _feed_topics(topic: str) -> List[str]:
    from ..feed import TOPIC_KEYS
    topics = [x.strip() for x in topic.split(",") if x.strip()]
    if any(x not in TOPIC_KEYS for x in topics):
        raise fail(400, "bad_request", "Unknown topic.")
    return topics


def _feed_filters(kind: str, symbol: str, q: str, filed: bool, topic: str, category: str) -> Tuple[List[str], List[Any]]:
    """The WHERE parts shared by the feed list and its counts: kinds, filings only, companies, search, topic, exchange category."""
    from ..feed import FILING_SOURCE
    syms = list(dict.fromkeys(x.strip().upper() for x in symbol.split(",") if x.strip()))[:60]   # a name given twice counts once
    if any(not SYMBOL.match(x) for x in syms):
        raise fail(400, "invalid_symbol")
    topics = _feed_topics(topic)
    kinds = list(dict.fromkeys(kind.split(",")))
    where, args = ["kind = ANY($1::text[])"], [kinds]
    if filed and "result" in kinds:
        args.append(FILING_SOURCE)
        where.append(f"(kind <> 'result' OR (auto AND source = ${len(args)}))")   # results filings, not the calendar's dates
    if len(syms) == 1:
        # 26 Dec 2026 (OWN-AI's finding, measured by MEM): one company is `symbol = $n`, not `= ANY($n::text[])`. asyncpg prepares each SQL text and,
        # after five runs on a connection, Postgres may keep a generic plan. With ANY over an unknown array it then walks feed_kind_newest_idx
        # newest first for every company and filters, so a small company's page took about 150 ms against about 1 ms; with a single value the
        # generic plan keeps feed_symbol_idx (symbol, item_date DESC). Same rows, same order. A watchlist (several companies) keeps ANY.
        args.append(syms[0])
        where.append(f"symbol = ${len(args)}")
    elif syms:
        args.append(syms)
        where.append(f"symbol = ANY(${len(args)}::text[])")
    if q.strip():
        args.append(f"%{q.strip().lower()}%")
        where.append(f"(lower(title) LIKE ${len(args)} OR lower(coalesce(company, '')) LIKE ${len(args)})")
    if topics:
        args.append(topics)
        where.append(f"topic = ANY(${len(args)}::text[])")
    if category.strip():
        args.append(category.strip())
        where.append(f"category = ${len(args)}")
    return where, args


FEED_LIST_COLS = "id, kind, title, symbol, company, source, link, item_date, category, period, summary, auto, topic, line, line_kind"   # what feed_json reads (never `lead`, the filing text)
FEED_KIND_NAMES = ("news", "result", "document")
# Task #736: whether the item holds its own words now (a lead from the exchange or its PDF), without reading them: an item Not scored for want of
# words whose lead has arrived since is read at the next news-sentiment run (sentiment.not_scored "pending"). A yes or no: the text is never sent.
FEED_HAS_LEAD = "(lead IS NOT NULL AND lead <> '') AS has_lead"


def feed_list_sql(kinds: List[str], where: List[str], limit_arg: int, upcoming: bool) -> str:
    """The feed list's SQL (11 Dec 2026, the status page's "News and filings" check): one ordered index read per kind, merged, then the sentiment of
    only the rows kept.

    It was one `WHERE kind = ANY(...) ORDER BY item_date DESC, id DESC LIMIT n` with feed_sentiment joined first. Postgres could not read
    `kind = ANY` in date order from (kind, item_date DESC) (no id), so every cold read scanned all of feed_items, hash-joined all of
    feed_sentiment and sorted, even for limit=1 (17,394 buffers, 93 ms idle; 5 to 15 s on the busy live server). Now each kind is its own branch
    with the kind written out (the regex FEED_KINDS allows only three names), so each branch walks feed_kind_newest_idx (migration 237) newest
    first and stops after n rows; Merge Append keeps the order; feed_sentiment is looked up by its key for the n rows left (LIMIT 1 keeps that a
    per-row lookup even under a generic plan). `lead` (the filing's text, often kilobytes) is no longer read: the list never sent it."""
    if not kinds or any(k not in FEED_KIND_NAMES for k in kinds):
        raise fail(400, "bad_request", "Unknown kind.")
    order = "item_date ASC, id ASC" if upcoming else "item_date DESC, id DESC"
    cond = " AND ".join(where)
    branches = [f"(SELECT {FEED_LIST_COLS}, {FEED_HAS_LEAD} FROM feed_items WHERE kind = '{k}' AND {cond} ORDER BY {order} LIMIT ${limit_arg})" for k in kinds]  # nosec B608 - kinds from a fixed list; values are bound
    outer = order.replace("item_date", "f.item_date").replace("id ", "f.id ")
    return (f"SELECT f.*, s.score AS s_score, s.state AS s_state, s.feed_id IS NOT NULL AS s_has_row, s.content_source AS s_source, "
            f"s.content_chars AS s_chars, r.status AS r_status, r.retry_after AS r_retry "
            f"FROM (SELECT * FROM ({' UNION ALL '.join(branches)}) u ORDER BY {order} LIMIT ${limit_arg}) f "  # nosec B608
            f"LEFT JOIN LATERAL (SELECT fs.feed_id, fs.score, fs.state, fs.content_source, fs.content_chars FROM feed_sentiment fs WHERE fs.feed_id = f.id LIMIT 1) s ON true "
            f"LEFT JOIN LATERAL (SELECT fr.status, fr.retry_after FROM filing_reads fr WHERE fr.feed_id = f.id AND s.state = 'empty' LIMIT 1) r ON true "
            f"ORDER BY {outer}")


@router.get("/feed")
async def feed(request: Request, kind: str = Query("news", pattern=FEED_KINDS), symbol: str = Query("", max_length=1200), q: str = Query("", max_length=80),
               upcoming: bool = False, manual: bool = False, limit: int = Query(60, ge=1, le=3000), before: Optional[_date] = None,
               before_id: Optional[int] = Query(None, ge=1), filed: bool = False, topic: str = Query("", max_length=200),
               category: str = Query("", max_length=80), from_date: Optional[_date] = None, to_date: Optional[_date] = None):
    """Public. `symbol` may be one symbol or several separated by commas (a watchlist). `upcoming=true` returns dates from today on, soonest first.

    `kind` may name several kinds (`news,result`: the News & filings page). `filed=true` leaves out the results calendar's dates, so only
    filings are returned. `topic` keeps one or more FinLit topics (`orders,deals`); `category` one exchange category. `before` with
    `before_id` continues a list from its last item (date and id), so a busy day cut by `limit` is not skipped."""
    if not manual:   # the same public list for every visitor: one database read per FEED_TTL seconds (finlit/hotcache.py, 9 Dec 2026)
        from ..hotcache import CACHE, FEED_STALE, FEED_TTL, query_key
        body = await CACHE.get(query_key("feed", request.query_params.multi_items()), FEED_TTL,
                               lambda: _feed_body(request, kind, symbol, q, upcoming, manual, limit, before, before_id, filed, topic, category, from_date, to_date),
                               stale=FEED_STALE)
    else:            # the console's own list of what administrators added: always read fresh
        body = await _feed_body(request, kind, symbol, q, upcoming, manual, limit, before, before_id, filed, topic, category, from_date, to_date)
    return Response(content=body, media_type="application/json", headers={"Cache-Control": "public, max-age=60, stale-while-revalidate=300"})


async def _feed_body(request: Request, kind: str, symbol: str, q: str, upcoming: bool, manual: bool, limit: int, before: Optional[_date],
                     before_id: Optional[int], filed: bool, topic: str, category: str, from_date: Optional[_date], to_date: Optional[_date]) -> bytes:
    where, args = _feed_filters(kind, symbol, q, filed, topic, category)
    windowed = from_date is not None and to_date is not None and 0 <= (to_date - from_date).days <= 62
    if limit > 200 and not windowed:
        raise fail(400, "bad_request", "A long list needs a date window of two months or less.")
    if windowed:
        args += [from_date, to_date]
        where.append(f"item_date BETWEEN ${len(args) - 1} AND ${len(args)}")
    if manual:
        where.append("NOT auto")   # only what an administrator added (the console list; automatic exchange items would crowd it out)
    if upcoming:
        args.append(datetime.now(IST).date())
        where.append(f"item_date >= ${len(args)}")
    elif before and before_id:
        args += [before, before_id]
        where.append(f"(item_date, id) < (${len(args) - 1}, ${len(args)})")
    elif before:
        args.append(before)
        where.append(f"item_date < ${len(args)}")
    args.append(limit)
    sql = feed_list_sql(list(dict.fromkeys(kind.split(","))), where, len(args), upcoming)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(sql, *args)
        items = [feed_json(r) for r in rows]
        if any((i.get("notScored") or {}).get("why") == "pending" for i in items):
            last = await _sentiment_last_run(conn)
            for i in items:
                if (i.get("notScored") or {}).get("why") == "pending":
                    i["notScored"]["lastRun"] = last
    return json.dumps({"items": items}).encode()


async def _sentiment_last_run(conn) -> Optional[str]:
    """Task #736: when the news-sentiment job last finished well (job_state, one row by its key), so a filing not read yet can say it arrived after
    that run and is read at the next; None when it cannot be read (the reason is still given, without the time)."""
    try:
        at = await conn.fetchval("SELECT last_success_at FROM job_state WHERE job = 'news-sentiment'")
    except Exception:
        return None
    return at.isoformat() if at else None


@router.get("/feed/sentiment")
async def feed_sentiment(request: Request, symbol: str = Query(..., max_length=20)):
    """Public. Task #365: the sentiment of one company's scored filings and news of the last two years (date, link, title, score, band, state; a routine
    filing has no score and the band "routine"; a Not scored item has status "not_scored" and no score or band), so the
    company report's News and filings section can show each item's score next to its own announcements (matched by link, else date and title)."""
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        raise fail(400, "invalid_symbol")
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT f.item_date, f.link, f.title, s.score AS s_score, s.state AS s_state, s.content_source AS s_source, s.pos AS s_pos, "
                                "s.neu AS s_neu, s.neg AS s_neg, s.facts AS s_facts FROM feed_items f JOIN feed_sentiment s ON s.feed_id = f.id "
                                "WHERE f.symbol = $1 AND f.item_date >= current_date - 730 ORDER BY f.item_date DESC, f.id DESC LIMIT 1500", sym)
    # Task #469 (v1.1 Section 11): every item is a document block with its status and content source; label, probs and confidence are null unless
    # it was Scored; a Not scored item has no score and no band (the page shows no chip). The aggregate counts Scored items only (n_scored, n_total).
    from ..sentiment import aggregate, document_block
    blocks = [document_block(r) for r in rows]
    items = [{"date": r["item_date"].isoformat(), "link": r["link"], "title": r["title"], **b} for r, b in zip(rows, blocks)]
    return Response(content=json.dumps({"items": items, "aggregate": aggregate(blocks)}), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=300, stale-while-revalidate=900"})


@router.get("/feed/counts")
async def feed_counts(request: Request, kind: str = Query("news", pattern=FEED_KINDS), symbol: str = Query("", max_length=1200),
                      q: str = Query("", max_length=80), filed: bool = False, topic: str = Query("", max_length=200),
                      category: str = Query("", max_length=80), from_date: Optional[_date] = None, to_date: Optional[_date] = None):
    """Public. How many items each FinLit topic, exchange category and day holds in a date window (default: the last 7 days), for the
    News & filings page's chips and dropdowns. Topics are counted with every filter but the topic, categories with every filter but the
    category, and days and the total with all of them, so each option says how many items it would show. `day_topics` (task #727, the
    pulse grid of the News & filings pack) is [day, topic, n] counted as the topics are."""
    from ..feed import TOPICS, topic_of
    to_date = to_date or datetime.now(IST).date()
    from_date = from_date or to_date - timedelta(days=7)
    if not 0 <= (to_date - from_date).days <= 62:
        raise fail(400, "bad_request", "The window must be two months or less.")
    topics = _feed_topics(topic)
    where, args = _feed_filters(kind, symbol, q, filed, "", "")   # topic and category are applied below, one facet at a time
    args += [from_date, to_date]
    where.append(f"item_date BETWEEN ${len(args) - 1} AND ${len(args)}")
    sql = ("SELECT topic, category, item_date, count(*) AS n FROM feed_items WHERE " + " AND ".join(where) +  # nosec B608 - fragments are fixed; values are bound
           " AND topic IS NOT NULL GROUP BY topic, category, item_date")
    late = "SELECT kind, category, title, item_date FROM feed_items WHERE " + " AND ".join(where) + " AND topic IS NULL LIMIT 20000"  # nosec B608
    async with request.app.state.store.pool.acquire() as conn:
        groups = [(r["topic"], r["category"], r["item_date"], r["n"]) for r in await conn.fetch(sql, *args)]
        groups += [(topic_of(r["kind"], r["category"], r["title"]), r["category"], r["item_date"], 1) for r in await conn.fetch(late, *args)]   # rows not re-sorted yet
    want_t, want_c = set(topics), category.strip()
    t_n: Dict[str, int] = {}
    c_n: Dict[str, int] = {}
    d_n: Dict[str, int] = {}
    dt_n: Dict[Tuple[str, str], int] = {}   # task #727: each day's topics, for the News & filings pulse grid (counted as the topics are)
    total = 0
    for t, c, d, n in groups:
        t_ok, c_ok = (not want_t or t in want_t), (not want_c or c == want_c)
        if c_ok:
            t_n[t] = t_n.get(t, 0) + n
            dt_n[(d.isoformat(), t)] = dt_n.get((d.isoformat(), t), 0) + n
        if t_ok and c:
            c_n[c] = c_n.get(c, 0) + n
        if t_ok and c_ok:
            d_n[d.isoformat()] = d_n.get(d.isoformat(), 0) + n
            total += n
    body = {"from": from_date.isoformat(), "to": to_date.isoformat(), "total": total,
            "topics": [[k, label, t_n[k]] for k, label in TOPICS if t_n.get(k)],
            "categories": sorted(([c, n] for c, n in c_n.items()), key=lambda x: (-x[1], x[0])),
            "days": sorted(([d, n] for d, n in d_n.items()), reverse=True),
            "day_topics": [[d, t, n] for (d, t), n in sorted(dt_n.items(), key=lambda x: (x[0][0], x[0][1]), reverse=True) if n]}
    return Response(content=json.dumps(body), media_type="application/json", headers={"Cache-Control": "public, max-age=60, stale-while-revalidate=300"})


@router.post("/admin/feed", status_code=201)
async def feed_create(request: Request, body: FeedIn, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        from ..feed import topic_of
        new_id = await conn.fetchval(f"INSERT INTO feed_items ({FEED_COLS}, topic) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11) RETURNING id",  # nosec B608
                                     *[getattr(body, c) for c in FEED_COLS.split(", ")], topic_of(body.kind, body.category, body.title))
    _drop_cached("feed")
    await audit(request.app.state.store.pool, ctx.user_id, "feed_added", str(new_id), ip_of(request), kind=body.kind)
    return {"id": new_id}


@router.delete("/admin/feed/{fid}")
async def feed_delete(request: Request, fid: int, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE id = $1", fid)
    _drop_cached("feed")
    await audit(request.app.state.store.pool, ctx.user_id, "feed_removed", str(fid), ip_of(request))
    return {"status": "deleted"}


# ------------------------------------------------------------------ IPO calendar
from datetime import date as _date  # noqa: E402


class IpoIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    symbol: Optional[str] = Field(default=None, max_length=24)
    kind: Literal["mainboard", "sme"] = "mainboard"
    sector: Optional[str] = Field(default=None, max_length=60)
    open_date: _date
    close_date: _date
    listing_date: Optional[_date] = None
    price_low: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    price_high: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    lot_size: Optional[int] = Field(default=None, ge=1, le=10_000_000)
    issue_size_cr: Optional[float] = Field(default=None, ge=0, le=10_000_000)
    listing_price: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    note: Optional[str] = Field(default=None, max_length=400)
    link: Optional[str] = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def dates_ok(self) -> "IpoIn":
        if self.close_date < self.open_date:
            raise ValueError("the issue cannot close before it opens")
        if self.listing_date and self.listing_date < self.close_date:
            raise ValueError("listing cannot be before the close")
        if self.price_low is not None and self.price_high is not None and self.price_high < self.price_low:
            raise ValueError("price band is the wrong way round")
        return self

    @field_validator("link")
    @classmethod
    def link_ok(cls, v: Optional[str]) -> Optional[str]:
        if v and not re.match(r"^https://[^\s<>\"']+$", v):
            raise ValueError("link must start with https://")
        return v or None

    @field_validator("symbol")
    @classmethod
    def sym_ok(cls, v: Optional[str]) -> Optional[str]:
        if v and not SYMBOL.match(v.strip().upper()):
            raise ValueError("bad symbol")
        return v.strip().upper() if v else None


def ipo_status(row: Any, today: _date) -> str:
    if row["open_date"] > today:
        return "upcoming"
    if row["close_date"] >= today:
        return "open"
    if row["listing_date"] and row["listing_date"] <= today:
        return "listed"
    return "closed"


def ipo_json(row: Any, today: _date) -> Dict[str, Any]:
    det = row["details"] if "details" in row.keys() else None
    det = json.loads(det) if isinstance(det, str) else det
    f = lambda v: float(v) if v is not None else None  # noqa: E731
    return {"id": row["id"], "name": row["name"], "symbol": row["symbol"], "kind": row["kind"], "sector": row["sector"], "status": ipo_status(row, today),
            "openDate": row["open_date"].isoformat(), "closeDate": row["close_date"].isoformat(), "listingDate": row["listing_date"].isoformat() if row["listing_date"] else None,
            "priceLow": f(row["price_low"]), "priceHigh": f(row["price_high"]), "lotSize": row["lot_size"], "issueSizeCr": f(row["issue_size_cr"]),
            "listingPrice": f(row["listing_price"]), "note": row["note"], "link": row["link"],
            "details": det if isinstance(det, dict) else {}, "updatedAt": row["updated_at"].isoformat() if row["updated_at"] else None, "source": row["source"]}


IPO_COLS = "name, symbol, kind, sector, open_date, close_date, listing_date, price_low, price_high, lot_size, issue_size_cr, listing_price, note, link"


@router.get("/ipos")
async def list_ipos(request: Request):
    """Public. Nearest first: open and upcoming issues, then the recent past. One database read per IPOS_TTL seconds for every visitor (finlit/hotcache.py)."""
    from ..hotcache import CACHE, IPOS_STALE, IPOS_TTL
    body = await CACHE.get("ipos", IPOS_TTL, lambda: _ipos_body(request), stale=IPOS_STALE)
    return Response(content=body, media_type="application/json", headers={"Cache-Control": "public, max-age=120, stale-while-revalidate=600"})


async def _ipos_body(request: Request) -> bytes:
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, name, symbol, kind, sector, open_date, close_date, listing_date, price_low, price_high, lot_size, issue_size_cr, listing_price, note, link, details, updated_at, source "
                                "FROM ipos ORDER BY open_date DESC LIMIT 300")   # not `raw`: it is for later features, not for the page
        today = datetime.now(IST).date()   # India's date: an IPO opening today must read "Open" from midnight IST, not 05:30
        items = [ipo_json(r, today) for r in rows]
        try:                               # the provider's rows, completed from the IPO record (lot size, sector, listing, subscription, documents ...)
            from ..ipoapi import complete_calendar
            items = await complete_calendar(conn, items, today)
        except Exception:
            logging.getLogger("finlit.ipos").warning("IPO calendar not completed from the IPO record", exc_info=True)
        from ..ipoapi import settle                # task #329: closed 15 days or more with no listing date -> not listed
        items = settle(items, today)
    return json.dumps({"ipos": items}, default=str).encode()


def _drop_cached(prefix: str) -> None:
    """An administrator changed a public list: its cached answers go at once, so the next visit reads the change (finlit/hotcache.py)."""
    from ..hotcache import CACHE
    CACHE.drop(prefix)


@router.post("/admin/ipos", status_code=201)
async def ipo_create(request: Request, body: IpoIn, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        new_id = await conn.fetchval(f"INSERT INTO ipos ({IPO_COLS}) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14) RETURNING id",  # nosec B608 - fixed column list
                                     *[getattr(body, c) for c in IPO_COLS.split(", ")])
    _drop_cached("ipos")
    await audit(request.app.state.store.pool, ctx.user_id, "ipo_added", str(new_id), ip_of(request), name=body.name)
    return {"id": new_id}


@router.put("/admin/ipos/{iid}")
async def ipo_update(request: Request, iid: int, body: IpoIn, ctx: Ctx = Depends(admin_ctx)):
    cols = IPO_COLS.split(", ")
    sets = ", ".join(f"{c} = ${i + 2}" for i, c in enumerate(cols))
    async with request.app.state.store.pool.acquire() as conn:
        done = await conn.fetchval(f"UPDATE ipos SET {sets}, updated_at = now() WHERE id = $1 RETURNING id", iid, *[getattr(body, c) for c in cols])  # nosec B608 - fixed column list
    if done is None:
        raise fail(404, "not_found")
    _drop_cached("ipos")
    await audit(request.app.state.store.pool, ctx.user_id, "ipo_changed", str(iid), ip_of(request), name=body.name)
    return {"status": "saved"}


@router.delete("/admin/ipos/{iid}")
async def ipo_delete(request: Request, iid: int, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipos WHERE id = $1", iid)
    _drop_cached("ipos")
    await audit(request.app.state.store.pool, ctx.user_id, "ipo_removed", str(iid), ip_of(request))
    return {"status": "deleted"}


@router.get("/admin/audit")
async def admin_audit(request: Request, ctx: Ctx = Depends(admin_ctx)):
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT at, actor_id, action, target, ip, meta FROM audit_events ORDER BY id DESC LIMIT 200")
    return {"events": [{"at": r["at"].isoformat(), "actor": str(r["actor_id"]) if r["actor_id"] else None, "action": r["action"],
                        "target": r["target"], "ip": r["ip"], "meta": json.loads(r["meta"]) if isinstance(r["meta"], str) else r["meta"]} for r in rows]}


__all__ = ["router", "PLANS", "PALETTES", "ANON"]


# ------------------------------------------------------------------ one sign-in for the website's CMS
def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


@router.post("/me/cms-token")
async def cms_token(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """Administrators who signed in (with their authenticator code) get an 8-hour token for the blog/CMS tools, so there is no second login.
    It is the same HS256 token the site backend issues itself; both services share CMS_JWT_SECRET."""
    secret = request.app.state.settings.cms_jwt_secret
    if len(secret.encode()) < 32:
        raise fail(503, "cms_not_configured", "The content tools are not connected yet (CMS_JWT_SECRET is missing).")
    user = await request.app.state.store.pool.fetchrow("SELECT email FROM users WHERE id = $1", ctx.user_id)
    now, ttl = int(time.time()), 8 * 3600
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps({"sub": user["email"], "role": "admin", "iat": now, "exp": now + ttl}, separators=(",", ":")).encode())
    sig = _b64(hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    await audit(request.app.state.store.pool, ctx.user_id, "cms_token", None, ip_of(request))
    return Response(content=json.dumps({"token": f"{head}.{body}.{sig}", "expiresIn": ttl}), media_type="application/json", headers=NO_STORE)
