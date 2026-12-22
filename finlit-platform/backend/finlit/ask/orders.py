"""FinLit AI: a company's recent order wins, or an industry's (task #885, plan A8: the "Order books and order wins" family had Learn sections only).

Reads GET /api/orders/{symbol} or GET /api/orders?industry= as the member (ask/gateway.py), so FinLit AI sees exactly what the website serves:
the order wins read by rules from the filings FinLit stores (finlit/orders/), every figure with its filing's date, its exchange link and the quote
it came from, and every blank with its reason. The route is public and the same for every plan (the exchanges publish these filings), so the tool
gives every plan the same answer; nothing here applies a plan of its own."""

from __future__ import annotations

from typing import Any, Dict

from ..mcp.gateway import Gateway
from ..mcp.schema import SYMBOL_SCHEMA, clean_symbol
from ..mcp.tools import Out, Tool

SOURCE = ("FinLit's News & filings (finlitventures.com/news): the order-win filings companies made with the exchange (NSE, BSE), read by FinLit's "
          "rules from each filing's own subject and opening text; each figure is quoted from the filing, with its date and exchange link")
NAME = "get_order_wins"
DOING = "Reading the order wins"
NOTES = ["Each order win is as the company filed it: quote a figure only with its filing date and link, and say it is the company's own "
         "statement. value is null when the filing states no amount (valueWhy says why); inRupeesCrore is given only for a rupee amount, by "
         "the arithmetic of the stated unit; a foreign-currency amount is never converted. A sizeClass (such as \"significant\") is the "
         "company's own word, not a figure. Never add order values that the filings do not add up themselves."]


async def get_order_wins(gw: Gateway, a: Dict[str, Any]) -> Out:
    limit = int(a.get("limit") or 10)
    if a.get("symbol"):
        sym = clean_symbol(a["symbol"])
        path = f"/api/orders/{sym}"
        data = await gw.json(path, {"limit": limit}, subject=f"The order wins of {sym}")
        notes = list(NOTES)
        if not (data or {}).get("rows"):
            notes.append(f"FinLit holds no order-win filing of {sym} yet: either the company has filed none since FinLit's filing feed and the "
                         "order reader started, or its filings are still being read (GET /api/jobs/status, job order-wins). Say so plainly.")
    else:
        path = "/api/orders"
        params: Dict[str, Any] = {"limit": limit}
        if a.get("industry"):
            params["industry"] = str(a["industry"])[:80]
        data = await gw.json(path, params, subject="The latest order wins")
        notes = list(NOTES) + ([data["why"]] if isinstance(data, dict) and data.get("why") else [])
    rows = (data or {}).get("rows") or []
    return Out(data, as_of=rows[0].get("filed") if rows else None, source=SOURCE, routes=[path], notes=notes)


TOOL = Tool(
    NAME, "Order wins",
    "Orders a company has announced it won, from its exchange filings, newest first: the order's value with its currency and unit (only where "
    "the filing states it), who placed it, what it is for and the execution period, the order book when the same filing states it, each with "
    "the filing's own words, its filing date and exchange link; a blank says why. With industry instead of a symbol, the latest order wins of "
    "the companies in that FinLit industry or sector; with neither, the latest across the market.",
    {"symbol": dict(SYMBOL_SCHEMA),
     "industry": {"type": "string", "maxLength": 80, "description": "Optional, instead of a symbol: words of a FinLit industry or sector, e.g. Capital Goods, Railway Wagons, Defence"},
     "limit": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10, "description": "How many order wins, newest first"}},
    get_order_wins)
