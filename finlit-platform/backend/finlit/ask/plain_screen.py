"""Calculations as tools, part 3: a screen in plain words (FinLit AI plan D2, task #835).

"Debt-free large caps with ROE above 20% and sales growth over 15%" becomes the free screener's own filters by rules (no model), then runs through
the same screener FinLit AI already uses (screen_stocks, POST /api/screener/query): no new screener, nothing in the Advanced screener changed.

Each phrase read is listed with the filter it became, so the member sees exactly what was screened ("debt-free -> debt to equity at most 0.05").
A word with a number takes the number ("ROE above 25"); a word without one takes the screen's stated default ("high ROE" = ROE at least 20%),
said in the answer. Judgement words (best, undervalued, cheap, multibagger, safe, buy ...) are never turned into a filter: they are listed as not
screened, because FinLit describes companies and does not judge them. Pure parsing, tested in tests/test_plain_screen_835.py."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway
from ..mcp.tools import Out, Tool

NUM = r"(-?\d[\d,]*(?:\.\d+)?)"     # 5,000 and 1,00,000 read whole
ABOVE = r"(?:above|over|more than|greater than|at least|>=?|of at least|min(?:imum)?)"
BELOW = r"(?:below|under|less than|at most|<=?|max(?:imum)?)"
CR = r"\s*(?:crore|cr)?"

# (pattern, metric, side, default when no number, how it is said). side "min" or "max"; a pattern's group 1 is the number when it has one.
RULES: List[Tuple[str, str, str, Optional[float], str]] = [
    (r"\b(?:debt[- ]free|zero debt|no debt|without debt)\b", "debt_to_equity", "max", 0.05, "debt to equity at most {v}"),
    (r"\blow debt\b", "debt_to_equity", "max", 0.5, "debt to equity at most {v}"),
    (rf"\bdebt[- ]to[- ]equity\s*{BELOW}\s*{NUM}", "debt_to_equity", "max", None, "debt to equity at most {v}"),
    (rf"\broe\s*{ABOVE}\s*{NUM}\s*%?", "roe", "min", None, "ROE at least {v}%"),
    (r"\bhigh roe\b", "roe", "min", 20, "ROE at least {v}%"),
    (rf"\broce\s*{ABOVE}\s*{NUM}\s*%?", "roce", "min", None, "ROCE at least {v}%"),
    (r"\bhigh roce\b", "roce", "min", 20, "ROCE at least {v}%"),
    (rf"\b(?:p/?e|pe ratio|price to earnings)\s*{BELOW}\s*{NUM}", "pe", "max", None, "P/E at most {v}"),
    (rf"\b(?:p/?e|pe ratio|price to earnings)\s*{ABOVE}\s*{NUM}", "pe", "min", None, "P/E at least {v}"),
    (r"\blow (?:p/?e|pe ratio)\b", "pe", "max", 15, "P/E at most {v}"),
    (rf"\bdividend yield\s*{ABOVE}\s*{NUM}\s*%?", "dividend_yield", "min", None, "dividend yield at least {v}%"),
    (r"\bhigh dividend(?: yield)?\b", "dividend_yield", "min", 3, "dividend yield at least {v}%"),
    (rf"\b(?:sales|revenue) growth\s*{ABOVE}\s*{NUM}\s*%?", "sales_cagr_5y", "min", None, "5-year sales growth (CAGR) at least {v}%"),
    (r"\b(?:growing sales|sales growth|revenue growth)\b", "sales_cagr_5y", "min", 15, "5-year sales growth (CAGR) at least {v}%"),
    (rf"\b(?:profit|earnings) growth\s*{ABOVE}\s*{NUM}\s*%?", "profit_cagr_5y", "min", None, "5-year profit growth (CAGR) at least {v}%"),
    (r"\b(?:growing profits?|profit growth|earnings growth)\b", "profit_cagr_5y", "min", 15, "5-year profit growth (CAGR) at least {v}%"),
    (rf"\b(?:operating )?margins?\s*{ABOVE}\s*{NUM}\s*%?", "operating_margin", "min", None, "operating margin at least {v}%"),
    (r"\bhigh (?:operating )?margins?\b", "operating_margin", "min", 20, "operating margin at least {v}%"),
    (rf"\binterest coverage\s*{ABOVE}\s*{NUM}", "interest_coverage", "min", None, "interest coverage at least {v}x"),
    (rf"\bmarket cap(?:italisation|italization)?\s*{ABOVE}\s*(?:₹|rs\.?)?\s*{NUM}{CR}", "market_cap", "min", None, "market cap at least ₹{v} crore"),
    (rf"\bmarket cap(?:italisation|italization)?\s*{BELOW}\s*(?:₹|rs\.?)?\s*{NUM}{CR}", "market_cap", "max", None, "market cap at most ₹{v} crore"),
    (rf"\b(?:up|rose|gained|returned)\s*(?:more than|over|at least)?\s*{NUM}\s*%\s*(?:in|over)\s*(?:a|one|the last|1)\s*year\b", "ret_1y", "min", None, "1-year return at least {v}%"),
    (rf"\b(?:down|fell|lost)\s*(?:more than|over|at least)?\s*{NUM}\s*%\s*(?:in|over)\s*(?:a|one|the last|1)\s*year\b", "ret_1y", "max", None, "1-year return at most -{v}%"),
    (r"\b(?:f&o|fno|futures and options)\b", "fno", "min", 1, "in the F&O segment"),
]
CAPS = {"large": "Large", "mid": "Mid", "small": "Small", "micro": "Micro"}
CAP = re.compile(r"\b(large|mid|small|micro)[- ]?caps?\b")
SORTS = {"roe": "roe", "roce": "roce", "p/e": "pe", "pe": "pe", "market cap": "market_cap", "dividend yield": "dividend_yield", "margin": "operating_margin",
         "sales growth": "sales_cagr_5y", "profit growth": "profit_cagr_5y", "return": "ret_1y", "price": "price"}
SORT = re.compile(r"\b(?:sorted by|by|highest|lowest|largest|smallest)\s+(roe|roce|p/e|pe|market cap|dividend yield|margin|sales growth|profit growth|return|price)\b")
JUDGE = re.compile(r"\b(best|top picks?|undervalued|overvalued|cheap|expensive|multibaggers?|safe|safest|good|great|strong buys?|buy|sell|hold|"
                   r"winners?|quality)\b")


@lru_cache(maxsize=1)
def sectors() -> Dict[str, str]:
    """The NSE sectors and industries by their lower-case name (finlit/data/nse_classification.json, the screener's own names)."""
    d = json.loads((Path(__file__).resolve().parents[1] / "data" / "nse_classification.json").read_text())["basic_industries"]
    out: Dict[str, str] = {}
    for b in d:
        out.setdefault(b["sector"].lower(), b["sector"])
    return out


def _fmt(v: float) -> str:
    return f"{v:,.0f}" if v == int(v) and abs(v) >= 1000 else f"{v:g}"


def parse(text: str) -> Dict[str, Any]:
    """The screener arguments a plain-words screen means, each phrase with what it became, and the words not screened. Pure: tested."""
    t = " " + re.sub(r"\s+", " ", (text or "").lower().replace("–", "-")) + " "
    filters: Dict[str, Dict[str, float]] = {}
    read: List[Dict[str, str]] = []
    taken: List[Tuple[int, int]] = []
    for pat, metric, side, default, say in RULES:
        for m in re.finditer(pat, t):
            if any(a < m.end() and m.start() < b for a, b in taken):      # a longer phrase already read these words
                continue
            num = next((g for g in m.groups() if g is not None), None) if m.groups() else None
            v = float(num.replace(",", "")) if num is not None else default
            if v is None:
                continue
            if metric == "ret_1y" and side == "max":
                v = -abs(v)
            filters.setdefault(metric, {})[side] = v
            read.append({"words": m.group(0).strip(), "filter": say.format(v=_fmt(abs(v) if metric == "ret_1y" and side == "max" else v)),
                         "default": "yes" if num is None else "no"})
            taken.append((m.start(), m.end()))
    args: Dict[str, Any] = {"filters": filters}
    cap = CAP.search(t)
    if cap:
        args["cap"] = CAPS[cap.group(1)]
        read.append({"words": cap.group(0), "filter": f"company size {args['cap']}", "default": "no"})
    for low, name in sorted(sectors().items(), key=lambda kv: -len(kv[0])):
        if re.search(r"\b" + re.escape(low) + r"\b", t):
            args["sector"] = name
            read.append({"words": low, "filter": f"sector {name}", "default": "no"})
            break
    s = SORT.search(t)
    if s:
        args["sort_by"] = SORTS[s.group(1)]
        args["order"] = "asc" if s.group(0).split()[0] in ("lowest", "smallest") or (s.group(1) in ("p/e", "pe") and "highest" not in s.group(0)) else "desc"
        read.append({"words": s.group(0), "filter": f"sorted by {args['sort_by']} ({'lowest' if args['order'] == 'asc' else 'highest'} first)", "default": "no"})
    judged = sorted({m.group(1) for m in JUDGE.finditer(t)})
    return {"args": args, "read": read, "notScreened": judged}


async def screen_in_words(gw: Gateway, a: Dict[str, Any]) -> Out:
    from ..mcp.tools import screen_stocks
    p = parse(str(a.get("text") or ""))
    args = {"sort_by": "market_cap", "order": "desc", "limit": int(a.get("limit") or 15), **p["args"]}
    notes = ["Each phrase read is listed with the filter it became; a default (no number in the question) is the screen's own stated threshold."]
    if p["notScreened"]:
        notes.append("Not screened: " + ", ".join(p["notScreened"]) + ". These are judgements, not measures; FinLit describes companies and does not "
                     "judge them. Say so in the answer.")
    if not p["args"]["filters"] and "cap" not in p["args"] and "sector" not in p["args"]:
        return Out({"read": p["read"], "notScreened": p["notScreened"], "rows": [], "matched": None},
                   notes=notes + ["No measure was recognised in the words, so nothing was screened. The free screener's measures: market cap, price, "
                                  "P/E, dividend yield, ROE, ROCE, operating margin, 5-year sales and profit growth, debt to equity, interest coverage, "
                                  "1-day, 1-month and 1-year return, F&O."], routes=["/api/screener/query"])
    res = await screen_stocks(gw, args)
    data = {"read": p["read"], "notScreened": p["notScreened"], "screen": args, **res.data}
    return Out(data, as_of=res.as_of, source=res.source, routes=res.routes, notes=notes + list(res.notes))


TOOL = Tool(
    "screen_in_words", "A screen in plain words",
    "Runs a screen written in plain words through the free FinLit screener, for example 'debt-free large caps with ROE above 20% and sales growth "
    "over 15%, sorted by ROCE': each phrase is read by fixed rules into the screener's filters (listed with what it became, and the default used "
    "when no number is given), then the matching companies come back as a table. Judgement words (best, undervalued, multibagger, buy ...) are "
    "never screened and are listed as such. Use screen_stocks instead when you already know the exact filters.",
    {"text": {"type": "string", "maxLength": 300, "description": "The screen in plain words"},
     "limit": {"type": "integer", "minimum": 1, "maximum": 25, "default": 15, "description": "How many rows (the free screener shows at most 25)"}},
    screen_in_words, ["text"])
DOING = {"screen_in_words": "Running the screen"}
