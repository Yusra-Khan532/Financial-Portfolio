"""GET /api/stocks/{symbol}/documents: the company report's News and filings section (25 Dec 2026, the founder with a Screener picture).

The section shows four boxes: Announcements, Annual reports, Credit ratings and Concalls. The feed (/api/feed) and the earnings-call list
(/api/concalls) already fill the first, the third and the newest calls. What was missing is what FinLit keeps beyond the feed's months: the annual
reports and the older calls' transcripts and presentations. Both are in doc_history (finlit/dochistory.py). Links only, to the exchange's own file or
the company's: no text, no request to anyone. Public like the feed. Registered before the generic /api/stocks/{symbol}/{section} route.

    {"annual": [{"fy": 2026, "link": "https://…", "filed": "2026-05-15", "pages": 312}], "calls": [{"fy": 2027, "quarter": 1, "date": "2026-08-11",
     "transcript": null, "ppt": "https://…"}]}
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from . import jsonx
from .aliases import canonical
from .auth.routes import SYMBOL, fail

router = APIRouter()
HEADERS = {"Cache-Control": "public, max-age=900, stale-while-revalidate=3600"}
YEARS, CALLS = 12, 24                    # more than the store holds today; a bound, not a cut
# a covering letter is not the report, a file outside the kept companies was never looked at, and a file the exchange no longer gives is no link
ROWS = """
SELECT kind, fy, quarter, link, filed, pages FROM doc_history
WHERE symbol = $1 AND kind IN ('Annual report', 'Call transcript', 'Investor presentation') AND state IN ('kept', 'scan', 'pending') AND link ~* '^https?://'
ORDER BY fy DESC, quarter DESC, (state = 'kept') DESC, coalesce(pages, 0) DESC, filed DESC, link
"""


def shape(rows) -> dict:
    """The newest first; one report a year (the longest file: an annual report and its notice can be filed on one day), one row a call."""
    annual, calls = {}, {}
    for r in rows:
        fy, q = int(r["fy"]), int(r["quarter"] or 0)
        filed = r["filed"].isoformat() if r["filed"] else None
        if r["kind"] == "Annual report":
            annual.setdefault(fy, {"fy": fy, "link": r["link"], "filed": filed, "pages": r["pages"]})
        elif q:
            call = calls.setdefault((fy, q), {"fy": fy, "quarter": q, "date": None, "transcript": None, "ppt": None})
            key = "transcript" if r["kind"] == "Call transcript" else "ppt"
            if call[key] is None:
                call[key] = r["link"]
                call["date"] = min(filter(None, (call["date"], filed)), default=None)      # the first of the two is the nearest to the call
    return {"annual": [annual[k] for k in sorted(annual, reverse=True)][:YEARS], "calls": [calls[k] for k in sorted(calls, reverse=True)][:CALLS]}


@router.get("/api/stocks/{symbol}/documents")
async def documents(request: Request, symbol: str) -> Response:
    sym = canonical(symbol)
    if not SYMBOL.match(sym):
        raise fail(400, "invalid_symbol", "That is not a stock symbol.")
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(ROWS, sym)
    return Response(jsonx.dumps(shape(rows)), media_type="application/json", headers=HEADERS)
