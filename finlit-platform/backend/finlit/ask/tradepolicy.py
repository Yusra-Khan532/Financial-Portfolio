"""Task #884 (FinLit AI plan A8 gap): FinLit AI reads the official trade-policy notices (finlit/tradepolicy/) through the public route
/api/trade-policy, as every other tool reads the website's routes (ask/gateway.py).

One tool, `get_trade_policy`: DGFT's notifications, public notices and trade notices, newest first, each with its number, date of issue, title as
published and official link; filtered by a Learn industry, a family or a date. The rule, said in the tool and in its result: describe only what
was notified and when; never what it means for a stock.
"""

from __future__ import annotations

from typing import Any, Dict

from ..mcp.gateway import Gateway
from ..mcp.tools import Out, Tool

SOURCE = "The Directorate General of Foreign Trade's own lists (notifications, public notices, trade notices), as FinLit stores them with each official link"
RULE = "Describe only: what was notified and when, in the notice's own words, with its number, date and link; never what it means for a stock."
FAMILIES = ("dgft_notification", "dgft_public_notice", "dgft_trade_notice")
KEEP = ("family", "kind", "number", "issued", "title", "link", "hsChapters", "hsCodes", "industries", "corrects")


async def get_trade_policy(gw: Gateway, a: Dict[str, Any]) -> Out:
    params = {"limit": str(a.get("limit") or 15)}
    for k in ("family", "industry", "since"):
        if a.get(k):
            params[k] = str(a[k])
    data = await gw.json("/api/trade-policy", params, subject="FinLit's trade-policy notices") or {}
    items = [{k: it.get(k) for k in KEEP} for it in data.get("items") or []]
    notes = [RULE]
    for r in data.get("refused") or []:
        notes.append(f"Not read: {r.get('name') or r.get('family')}: {r.get('why')}")
    if not items:
        notes.append("No stored notice matches; say so, and do not describe any notice from memory.")
    newest = items[0]["issued"] if items else None
    return Out({"notices": items, "count": len(items), "total": data.get("total"), "filters": data.get("filters")}, as_of=newest, source=SOURCE,
               routes=["/api/trade-policy"], notes=notes)


def tool() -> Tool:
    return Tool("get_trade_policy", "Trade policy notices",
                "Official trade-policy notices from the Directorate General of Foreign Trade (DGFT): its notifications (import and export policy "
                "of ITC (HS) items, Foreign Trade Policy changes, minimum import prices, export bans and quotas), public notices and trade notices, "
                "newest first, each with its number, date of issue, title as published, the link to the official document, and the HS chapters "
                "and Learn industries its title names. Filters: industry (a Learn industry doc id such as "
                "A-B-consumer-durables--consumer-durables--gems-jewellery-and-watches), family, since (yyyy-mm-dd). " + RULE,
                {"industry": {"type": "string", "pattern": r"^A-[IB]-[a-z0-9\-]{3,160}$", "description": "A Learn industry or sub-industry doc id"},
                 "family": {"type": "string", "enum": list(FAMILIES), "description": "Which DGFT list"},
                 "since": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "Only notices issued on or after this date"},
                 "limit": {"type": "integer", "minimum": 1, "maximum": 50, "description": "How many notices (default 15)"}},
                get_trade_policy)
