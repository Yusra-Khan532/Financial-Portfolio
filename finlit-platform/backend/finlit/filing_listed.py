"""Is a company's results filing LISTED by FinLit even when its text was never read? (task #899, the coordinator, 27 Dec 2026)

FinLit lists every exchange filing it stores (feed_items, the Documents and News & filings pages) but keeps the text of only some of them
(document_pages: doc-history's companies and what FinLit AI downloaded). Texts that looked only at the kept text said "FinLit holds no results
filing" for a quarter whose filing is listed (D.B. Corp, 15 Oct 2026). The rule: when the filing is listed but its text is not read, say
"FinLit hasn't read the results filing of <date> yet" with its link; say FinLit holds none only when none is listed.

One helper answers it for every reader (reported EPS here; the KPI registry's and FinLit AI's cards use the same):
  listed_results(conn, symbol, since)   the company's listed results filings filed on or after `since`, newest first (one read)
  first_listed(listed, after, until)    the newest of them filed after `after` and on or before `until` (pure)
  not_read_text(item)                   the words to say for one of them
A results filing is the Documents page's own rule (ask/docstore.KIND_RULES "Results filing": kind 'result', an https link, "financial results",
"outcome of board meeting" or "results for the quarter/period/year", never an intimation, call, recording, transcript, press release or newspaper)."""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from .ask.docstore import KIND_RULES

_KIND, _WANT, _AVOID = KIND_RULES["Results filing"]
LISTED_SQL = """
SELECT f.item_date AS filed, f.link, f.title FROM feed_items f
WHERE f.symbol = $1 AND f.kind = $2 AND f.link LIKE 'https://%' AND f.item_date >= $3
  AND (coalesce(f.category, '') || ' ' || f.title) ~* $4
  AND (coalesce(f.category, '') || ' ' || f.title) !~* $5
ORDER BY f.item_date DESC, f.id DESC LIMIT 200
"""


async def listed_results(conn: Any, symbol: str, since: date) -> List[Dict[str, Any]]:
    """The results filings FinLit lists for `symbol` filed on or after `since`, newest first: {"filed", "link", "title"}."""
    return [dict(r) for r in await conn.fetch(LISTED_SQL, symbol, _KIND, since, _WANT, _AVOID)]


def first_listed(listed: Sequence[Dict[str, Any]], after: date, until: date) -> Optional[Dict[str, Any]]:
    """The newest listed filing filed after `after` and on or before `until`, or None. Pure."""
    got = [x for x in listed if x.get("filed") and after < x["filed"] <= until]
    return max(got, key=lambda x: x["filed"]) if got else None


def not_read_text(item: Dict[str, Any]) -> str:
    """What to say for a listed filing whose text FinLit has not read."""
    return f"FinLit hasn't read the results filing of {item['filed']:%d %b %Y} yet"
