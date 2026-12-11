"""Task #616 (pack 06, Your funds this week): which of the member's funds slipped a quarter in its category this week.

POST /api/me/funds-week {codes} reads the weekly Mutual Fund Score history (mf_score_history: one row per scheme per ISO week, with the fund's rank and the
number of funds ranked in its category and plan) and returns, per fund, its latest two weeks: rank, of, and the quarter of its category it sat in
(1 = the top quarter). A fund "slipped" when its quarter this week is lower than last week's. The rank is the Mutual Fund Score's, so the answer follows
the Score's plan rule (Gold; mfscore.api.may_see). SIP debits are worked out on the page from the member's own dated buys; fund manager changes are not
stored with dates (disclosure_facts keeps the current names only), so the answer says so instead of guessing. Describes; never advice.
"""
from __future__ import annotations

import logging
import math
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from fastapi import Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .. import jsonx
from ..auth.routes import Ctx, ip_of, secure_ctx
from .periods import NO_STORE, today_ist

log = logging.getLogger(__name__)
FRESH = 28           # days: a latest week older than this is not "this week"
MANAGERS_WHY = "Fund manager history is not stored yet: FinLit keeps each fund's current managers, without the day they changed."


class FundsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    codes: List[int] = Field(default_factory=list, max_length=300)


def quarter(rank: Optional[int], of: Optional[int]) -> Optional[int]:
    """1 for the top quarter of the category (rank 1 is the highest score) to 4 for the bottom one."""
    if not rank or not of or of < 4 or rank < 1 or rank > of:
        return None
    return min(4, max(1, math.ceil(4 * rank / of)))


def weeks(rows: List[Dict[str, Any]], today: date) -> Dict[int, Dict[str, Any]]:
    """Each fund's latest week and the one before it (rows newest first per code), with the quarter of each, and whether it slipped."""
    by: Dict[int, List[Dict[str, Any]]] = {}
    for r in rows:
        by.setdefault(int(r["code"]), []).append(r)
    out: Dict[int, Dict[str, Any]] = {}
    for code, rs in by.items():
        rs = sorted(rs, key=lambda r: r["week"], reverse=True)[:2]
        now = rs[0]
        if now["run_date"] < today - timedelta(days=FRESH):
            continue
        cur = {"rank": now["rank"], "of": now["rank_of"], "q": quarter(now["rank"], now["rank_of"]), "asOf": now["run_date"].isoformat()}
        was = None
        if len(rs) > 1:
            p = rs[1]
            was = {"rank": p["rank"], "of": p["rank_of"], "q": quarter(p["rank"], p["rank_of"]), "asOf": p["run_date"].isoformat()}
        slipped = bool(was and cur["q"] and was["q"] and cur["q"] > was["q"])
        out[code] = {"now": cur, "was": was, "slipped": slipped}
    return out


async def score_weeks(app, codes: List[int], today: date) -> List[Dict[str, Any]]:
    async with app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT code, week, run_date, rank, rank_of FROM ("
            " SELECT code, week, run_date, rank, rank_of, row_number() OVER (PARTITION BY code ORDER BY week DESC) AS n"
            " FROM mf_score_history WHERE code = ANY($1::int[]) AND week >= $2) t WHERE n <= 2",
            codes, today - timedelta(days=FRESH + 14))
    return [dict(r) for r in rows]


async def funds_week(request: Request, body: FundsIn, ctx: Ctx = Depends(secure_ctx)) -> Response:
    from ..mfscore.api import may_see
    app = request.app
    allowed, retry = await app.state.limiter.hit("me_funds_week", ip_of(request), 30, 60, fail_open=False)
    if not allowed:
        return Response(jsonx.dumps({"status": "rate_limited", "detail": "Too many requests. Please wait and try again.", "retryAfter": retry}), status_code=429,
                        media_type="application/json", headers={"Retry-After": str(retry), "Cache-Control": "no-store"})
    today = today_ist()
    codes = [c for c in dict.fromkeys(body.codes) if 0 < c < 10 ** 7]
    out: Dict[str, Any] = {"today": today.isoformat(), "locked": False, "plan": "gold", "funds": {}, "asOf": None,
                           "managers": {"available": False, "why": MANAGERS_WHY}}
    if not await may_see(request):
        out["locked"] = True
    elif codes:
        got = weeks(await score_weeks(app, codes, today), today)
        out["funds"] = {str(c): v for c, v in got.items()}
        out["asOf"] = max((v["now"]["asOf"] for v in got.values()), default=None)
    return Response(jsonx.dumps(out), media_type="application/json", headers=NO_STORE)
