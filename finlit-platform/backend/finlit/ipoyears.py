"""Task #921 (internal links, PR C): one page per year of IPOs, /ipo/year/<year>, listing every issue whose bidding opened that year, each a link.

Measured 22 Dec 2026: none of the 1,639 IPO pages in the sitemap was linked from a page a crawler could reach; the largest year had 375 issues, so a year
is one page. The year of an issue is the one the page's own Year filter uses (frontend lib/ipoHistory.ts yearOf): the day bidding opened, else the listing
day. The rows are the copy the IPO pages already hold in memory (ipoapi.held_rows): no statement of its own. Names, boards and dates only, newest first;
no price, premium or gain is in it, so nothing ranks an issue.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from . import ipoapi

NO_DAY = ""               # the key of the issues with neither day yet: listed on /ipo itself, so they are linked too


def years_of(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """year -> its issues, newest first, from the table rows (ipoapi.row); years newest first, then NO_DAY when an issue has no day."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in sorted(rows, key=lambda r: (r["openDate"] or r["listingDate"] or "", r["id"]), reverse=True):
        day = r["openDate"] or r["listingDate"] or ""
        out.setdefault(day[:4], []).append({"id": int(r["id"]), "name": " ".join(str(r["name"] or f"IPO {r['id']}").split()), "sme": str(r["board"] or "").lower() == "sme",
                                            "day": day, "status": r["status"], "open": r["openDate"], "close": r["closeDate"], "listing": r["listingDate"]})
    return out


async def held(app: Any, wait: bool = True) -> Optional[Dict[str, List[Dict[str, Any]]]]:
    """The issues by year, worked out once for each copy of the records and each day (an issue's status moves with the day). None: no copy at hand."""
    rows = await ipoapi.held_rows(app.state.store, wait)
    if rows is None:
        return None
    today: date = ipoapi._today()
    kept = getattr(app.state, "ipo_years", None)
    if kept and kept["rows"] is rows and kept["day"] == today:
        return kept["years"]
    years = years_of([ipoapi.row(dict(r), today) for r in rows.values()])
    app.state.ipo_years = {"rows": rows, "day": today, "years": years}
    return years
