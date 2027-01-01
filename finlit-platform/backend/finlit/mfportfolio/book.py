"""Task #235 phase 3b (the 18 Nov portfolios pack, C1, C5, C6): the MF portfolio by platform, with each buy and sale.

    GET  /api/me/mf-portfolio/book   the member's platforms (an app, a broker or the fund house)
    PUT  /api/me/mf-portfolio/book   the platforms: at most 10, each name its own. It saves the list only: it never deletes or moves a buy or sale
                                     (task #493, developer file 42 A1); a platform that still holds lines is removed with POST /book/remove
    POST /api/me/mf-portfolio/book/remove   remove one platform, moving its lines to another platform or deleting them, and say how many (A1)

Each purchase line names its platform and whether it is a buy or a sale (PUT /{id} and POST ""). Sales are matched to buys first in, first out within each
fund and platform, exactly as the page does (lib/ledger.ts): lines in date order, buys first on the same date; a buy without a date counts as held before
every sale and is used last, a sale without a date comes last (task #929); a sale larger than what was held then is left out. The figures of the page (value, weights, mix, risk) use what is left of each buy, its cost
cut in the same proportion. Pure sums; charges, taxes and dividends are not included. Information only, not investment advice.
"""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi import Depends, Request
from pydantic import BaseModel, Field

from ..auth.routes import Ctx, fail, limit

DEFAULT_PF = "main"
EPS = Decimal("0.00000001")


class Platform(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]{1,16}$")
    name: str = Field(min_length=1, max_length=40)
    broker: Optional[str] = Field(default=None, max_length=40)
    created: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class BookIn(BaseModel):
    portfolios: List[Platform] = Field(default_factory=list, max_length=10)


class RemoveIn(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]{1,16}$")
    then: Literal["move", "delete"]
    to: Optional[str] = Field(default=None, pattern=r"^[a-z0-9]{1,16}$")


def pf_set(pf: Optional[str]) -> Optional[frozenset]:
    """Task #248: `pf` is one platform id, several joined by commas (the dashboard's Showing picker), or None / "all" for every platform."""
    return None if not pf or pf == "all" else frozenset(pf.split(","))


def open_lots(lots: List[Dict[str, Any]], pf: Optional[str] = None) -> List[Dict[str, Any]]:
    """What is left of each buy, first in, first out within each platform; pf None keeps every platform. A buy's cost is cut in proportion to what is left."""
    return _fifo(lots, pf)[0]


def cash_lines(lots: List[Dict[str, Any]], pf: Optional[str] = None) -> List[Dict[str, Any]]:
    """Task #629 (the XIRR): every buy as stored (its full amount paid) and every sale the first-in, first-out walk applies (its amount received), in the
    platform(s) `pf` names (None: every platform). A sale larger than what was held then is left out here too, as it is from every other figure."""
    pfs = pf_set(pf)
    buys = [l for l in lots if (l.get("side") or "buy") == "buy" and (pfs is None or (l.get("pf") or DEFAULT_PF) in pfs)]
    return buys + _fifo(lots, pf)[1]


def _fifo(lots: List[Dict[str, Any]], pf: Optional[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(what is left of each buy, the sales applied), first in, first out within each platform."""
    groups: Dict[str, List[Any]] = {}
    sales: List[Dict[str, Any]] = []
    pfs = pf_set(pf)
    for i, l in enumerate(lots):
        p = l.get("pf") or DEFAULT_PF
        if pfs is not None and p not in pfs:
            continue
        groups.setdefault(p, []).append((i, l))
    out: List[Dict[str, Any]] = []
    for _p, rows in groups.items():
        key = lambda t: (0 if (t[1].get("side") or "buy") == "buy" and not t[1].get("bought_on") else 1,   # noqa: E731   a buy with no date: held before every sale
                         t[1].get("bought_on") or dt.date.max, 0 if (t[1].get("side") or "buy") == "buy" else 1, t[1].get("pos") or 0, t[0])
        live: List[Dict[str, Any]] = []
        for _i, l in sorted(rows, key=key):
            u = Decimal(str(l["units"]))
            if (l.get("side") or "buy") == "buy":
                at = len(live) if not l.get("bought_on") else next((i for i, b in enumerate(live) if not b.get("bought_on")), len(live))
                live.insert(at, {**l, "units": u, "_u0": u})      # dated buys are used first, those without a date last
                continue
            if u > sum((b["units"] for b in live), Decimal(0)) + EPS:
                continue                                          # larger than what was held then: left out
            sales.append(l)
            while u > EPS and live:
                b = live[0]
                take = min(b["units"], u)
                b["units"] -= take
                u -= take
                if b["units"] <= EPS:
                    live.pop(0)
        for b in live:
            u0 = b.pop("_u0")
            if b["invested"] is not None and u0 > 0:
                b["invested"] = (Decimal(str(b["invested"])) * b["units"] / u0).quantize(Decimal("0.01"))
            out.append(b)
    return out, sales


async def platforms_of(conn, user_id: str) -> List[Dict[str, Any]]:
    v = await conn.fetchval("SELECT portfolios FROM mf_books WHERE user_id = $1", user_id)
    return json.loads(v) if isinstance(v, str) else list(v or [])


async def allowed_pfs(conn, user_id: str) -> List[str]:
    """The platforms a line may be filed under: the member's list, or "main" (the page's "My funds") while the list is empty (task #493, A2)."""
    return [a["id"] for a in await platforms_of(conn, user_id)] or [DEFAULT_PF]


async def check_pf(conn, user_id: str, pf: Optional[str]) -> str:
    """Refuses a missing platform, or one that is not in the member's list (task #493, A2: imports once filed every line under "main", outside the list)."""
    ok = await allowed_pfs(conn, user_id)
    if not pf:
        raise fail(422, "missing_portfolio", "Pick the platform these funds go to.")
    if pf not in ok:
        raise fail(422, "unknown_portfolio", "That platform is not in your list. Reload the page and pick it again.")
    return pf


async def lines_by_pf(conn, user_id: str) -> Dict[str, int]:
    return {r["pf"]: r["n"] for r in await conn.fetch("SELECT l.pf, count(*) AS n FROM mf_holding_lots l JOIN mf_holdings h ON h.id = l.holding_id "
                                                       "WHERE h.user_id = $1 GROUP BY l.pf", user_id)}


def register(router, member_ctx, lock_member, reply) -> None:
    """Adds the two routes to the MF portfolio's router (called from api.py)."""

    @router.get("/book")
    async def get_book(request: Request, ctx: Ctx = Depends(member_ctx)):
        async with request.app.state.store.pool.acquire() as conn:
            return reply({"portfolios": await platforms_of(conn, ctx.user_id)})

    @router.put("/book")
    async def put_book(request: Request, body: BookIn, ctx: Ctx = Depends(member_ctx)):
        """Saves the list of platforms, and only the list (task #493, A1: this call once deleted every line outside the new list, so creating a platform wiped
        the funds an import had filed under "main"). A platform left out of the list that still holds lines is refused: POST /book/remove asks what to do."""
        await limit(request, "mfpw", ctx.user_id, 120, 600)
        names = [a.name.strip().lower() for a in body.portfolios]
        if len(set(names)) != len(names) or len({a.id for a in body.portfolios}) != len(body.portfolios):
            raise fail(422, "duplicate_portfolio", "Two platforms have the same name. Give each its own name.")
        keep = {a.id for a in body.portfolios} or {DEFAULT_PF}
        async with request.app.state.store.pool.acquire() as conn:
            async with conn.transaction():
                await lock_member(conn, ctx.user_id)
                held = await lines_by_pf(conn, ctx.user_id)
                left = {p: n for p, n in held.items() if p not in keep and p in set(await allowed_pfs(conn, ctx.user_id))}
                if left:
                    p, n = next(iter(left.items()))
                    raise fail(409, "portfolio_not_empty", f"That platform still holds {n} {'line' if n == 1 else 'lines'}. Remove it from the platform's menu, "
                               "which asks whether to move its funds to another platform or delete them.")
                await conn.execute("INSERT INTO mf_books (user_id, portfolios, updated_at) VALUES ($1, $2::jsonb, now()) "
                                   "ON CONFLICT (user_id) DO UPDATE SET portfolios = EXCLUDED.portfolios, updated_at = now()",
                                   ctx.user_id, json.dumps([a.model_dump(exclude_none=True) for a in body.portfolios]))
        return reply({"status": "saved", "removedLines": 0})

    @router.post("/book/remove")
    async def remove_platform(request: Request, body: RemoveIn, ctx: Ctx = Depends(member_ctx)):
        """Removes one platform. Its buys and sales move to `to` (then="move") or are deleted (then="delete"); a fund left with no line anywhere is removed
        with them. Answers how many lines and which funds, so the page can say so (task #493, A1 and A3)."""
        await limit(request, "mfpw", ctx.user_id, 120, 600)
        async with request.app.state.store.pool.acquire() as conn:
            async with conn.transaction():
                await lock_member(conn, ctx.user_id)
                accs = await platforms_of(conn, ctx.user_id)
                ids = [a["id"] for a in accs]
                if body.id not in ids:
                    raise fail(404, "unknown_portfolio", "That platform is not in your list.")
                if body.then == "move" and (body.to is None or body.to == body.id or body.to not in ids):
                    raise fail(422, "unknown_portfolio", "Pick the platform to move the funds to.")
                rows = await conn.fetch("SELECT DISTINCT h.id, h.code, COALESCE(s.name, 'Scheme ' || h.code) AS name FROM mf_holding_lots l JOIN mf_holdings h ON h.id = l.holding_id "
                                        "LEFT JOIN mf_schemes s ON s.code = h.code WHERE h.user_id = $1 AND l.pf = $2 ORDER BY 3", ctx.user_id, body.id)
                funds = [r["name"] for r in rows]
                if body.then == "move":
                    n = int((await conn.execute("UPDATE mf_holding_lots l SET pf = $3 FROM mf_holdings h WHERE l.holding_id = h.id AND h.user_id = $1 AND l.pf = $2",
                                                ctx.user_id, body.id, body.to)).split()[-1])
                    moved, deleted, gone = n, 0, 0
                else:
                    n = int((await conn.execute("DELETE FROM mf_holding_lots l USING mf_holdings h WHERE l.holding_id = h.id AND h.user_id = $1 AND l.pf = $2",
                                                ctx.user_id, body.id)).split()[-1])
                    gone = int((await conn.execute("DELETE FROM mf_holdings h WHERE h.user_id = $1 AND h.id = ANY($2::uuid[]) AND NOT EXISTS "
                                                   "(SELECT 1 FROM mf_holding_lots l WHERE l.holding_id = h.id)", ctx.user_id, [r["id"] for r in rows])).split()[-1])
                    moved, deleted = 0, n
                rest = [a for a in accs if a["id"] != body.id]
                await conn.execute("UPDATE mf_books SET portfolios = $2::jsonb, updated_at = now() WHERE user_id = $1", ctx.user_id, json.dumps(rest))
        return reply({"status": "removed", "movedLines": moved, "deletedLines": deleted, "removedFunds": gone, "funds": funds, "to": body.to if body.then == "move" else None})
