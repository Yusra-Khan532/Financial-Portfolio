"""FinLit AI's tool for insider and SAST trades (FinLit AI plan A10 part 2, task #842): get_insider_trades.

It reads the public route /api/insider/{symbol} (finlit/insider/api.py) through the gateway like every other tool: each trade as filed with the
exchange (SEBI Form C by a promoter, director, key managerial person or other insider, or a Regulation 29 disclosure of a large holding), with
who, what, how many shares, the holding before and after, the dates and the filing's link. Each row was kept only when the form's own sum agreed.
Describes what was disclosed; never reads a trade as a signal.
"""
from __future__ import annotations

from typing import Any, Dict

from ..mcp.gateway import Gateway, ToolError
from ..mcp.tools import Out, Tool

SOURCE = ("Insider trading (SEBI Form C) and substantial acquisition (Regulation 29) disclosures filed with the exchange, read by FinLit from "
          "the filings' PDFs; each row checked by the form's own sum (held before plus or minus traded equals held after)")
RULE = ("Describe each trade as disclosed: who (name and category as filed), acquired or disposed, how (purchase, sale, gift, ESOP, pledge, ...), "
        "the number of shares, the holding before and after, the dates and the filing. Never call a trade a buy or sell signal, never say what it "
        "means for the price, and never judge the person. If none is held, say FinLit has read no such disclosure for the company yet.")
LIMIT = 15


async def get_insider_trades(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = str(a.get("symbol") or "").strip().upper()
    data = await gw.json(f"/api/insider/{sym}", {"limit": str(LIMIT)}, subject="The insider trades")
    if not isinstance(data, dict):
        raise ToolError("The insider trades could not be read just now.")
    rows = data.get("rows") or []
    keep = ("formName", "person", "category", "promoter", "direction", "how", "mode", "shares", "valueRs", "beforeShares", "beforePct",
            "afterShares", "afterPct", "changePct", "tradeFrom", "tradeTo", "filed", "link")
    out = {"symbol": sym, "held": data.get("total") or 0, "since": data.get("since"),
           "trades": [{k: r.get(k) for k in keep if r.get(k) not in (None, "")} for r in rows]}
    if not rows:
        out["meaning"] = "FinLit has read no insider-trading or substantial-acquisition disclosure for this company yet."
    return Out(out, as_of=rows[0].get("filed") if rows else None, source=SOURCE, routes=[f"/api/insider/{sym}"], notes=[RULE])


TOOL = Tool("get_insider_trades", "Insider and SAST trades",
            "A listed Indian company's insider trades and large-holding changes as filed with the exchange: SEBI Form C trades by its promoters, "
            "directors, key managerial persons and other insiders, and Regulation 29 disclosures by holders of 5% or more. Each with who (name and "
            "category as filed), acquired or disposed, how (purchase, sale, gift, ESOP, pledge, ...), the shares, the holding before and after, the "
            "dates and the filing's link, newest first.",
            {"symbol": {"type": "string", "description": "The company's NSE symbol (e.g. 'DABUR').", "minLength": 1, "maxLength": 30}},
            get_insider_trades, required=["symbol"])
DOING = {"get_insider_trades": "Reading the insider trades"}
