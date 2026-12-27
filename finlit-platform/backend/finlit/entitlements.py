"""Task #948 (27 Dec 2026): what FinLit can say of a rights entitlement (NATCO-RE, ESSEN-RE3), the temporary right to buy a company's new shares in a rights
issue. The exchange lists it under a symbol of its own for a few days, and the provider sends it as if it were a company: 27 such pages were open to search.

The company is found by its NAME, never by the symbol: SHANTI-RE belongs to Shanti Gold International (SHANTIGOLD), while SHANTI is Shanti Overseas."""
from __future__ import annotations

import logging
import re
from datetime import timedelta
from typing import Any, Dict, Iterable, Optional, Tuple

from .screener.trading import is_entitlement

log = logging.getLogger(__name__)
_TAIL = re.compile(r"[\s-]*\bRE\d*\s*$", re.I)
EX_DAYS = 60          # a rights issue's ex-date is at most this long before its entitlement starts to trade


def plain_name(name: Any) -> str:
    """ "Natco Pharma Ltd-re" -> "Natco Pharma Ltd"."""
    return _TAIL.sub("", str(name or "")).strip() or str(name or "")


def _key(name: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(?:ltd|limited)\b", "", str(name or "").lower()))


def company_of(name: Any, companies: Iterable[Tuple[str, str]]) -> Optional[Tuple[str, str]]:
    """(symbol, name) of the company a rights entitlement belongs to: the one of the same name, else the only one whose name begins with it (the exchange
    cuts long names: "Ducon Infratech"). None when no name or more than one fits. Pure."""
    want = _key(plain_name(name))
    if len(want) < 4:
        return None
    others = [(s, n) for s, n in companies if not is_entitlement(s)]
    same = [x for x in others if _key(x[1]) == want]
    near = same or [x for x in others if _key(x[1]).startswith(want)]
    return near[0] if len(near) == 1 else None


async def about(pool: Any, symbol: str, name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """{"symbol", "company", "firstTraded", "lastTraded", "exDate"}, each None when FinLit does not hold it; None for no such listing. Never raises: the page then
    says what an entitlement is and no more."""
    from .seo import short_name
    sym, out = symbol.upper(), {}      # type: str, Dict[str, Any]
    try:
        async with pool.acquire() as conn:
            name = name or await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", sym)
            if not name:
                return None
            first_word = plain_name(name).split(" ")[0]
            rows = await conn.fetch("SELECT symbol, name FROM companies WHERE lower(name) LIKE lower($1) || '%' AND symbol <> $2", first_word.replace("%", "").replace("_", ""), sym)
            found = company_of(name, [(r["symbol"], r["name"]) for r in rows])
            days = await conn.fetchrow("SELECT min(day) AS first, max(day) AS last FROM daily_candles WHERE symbol = $1", sym)
            out = {"symbol": found[0] if found else None, "company": short_name(found[1] if found else plain_name(name)),
                   "firstTraded": days["first"].isoformat() if days and days["first"] else None, "lastTraded": days["last"].isoformat() if days and days["last"] else None, "exDate": None}
            if found and days and days["first"]:
                ex = await conn.fetchval(
                    "SELECT max(a->>'date') FROM snapshots s, jsonb_array_elements(CASE WHEN jsonb_typeof(s.body::jsonb->'actions') = 'array' "
                    "THEN s.body::jsonb->'actions' ELSE '[]'::jsonb END) a WHERE s.symbol = $1 AND s.section = 'events' AND a->>'type' = 'rights' "
                    "AND a->>'date' BETWEEN $2 AND $3", found[0], (days["first"] - timedelta(days=EX_DAYS)).isoformat(), days["first"].isoformat())
                out["exDate"] = ex
    except Exception:
        log.warning("rights entitlement %s: not everything could be read", sym.replace("\r", "").replace("\n", ""), exc_info=True)
    return out or None
