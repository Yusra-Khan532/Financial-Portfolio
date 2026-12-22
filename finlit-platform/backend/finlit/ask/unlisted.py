"""FinLit AI's tool for unlisted companies (FinLit AI plan A12b part 4, task #806): get_unlisted_company.

It reads the public routes /api/unlisted/search and /api/unlisted/company/<key> (finlit/unlisted/api.py) through the gateway like every other tool,
so an answer about a private, government-owned, foreign-owned or cooperative company, a listed group's unlisted subsidiary or a company that has
filed to list can name it as unlisted and give each figure with its source and period. The result carries the rule the answer keeps: an unlisted
company has no share price, so the answer gives no market value, P/E, P/B or return for it, and every figure is a reported one, never estimated.
"""
from __future__ import annotations

from typing import Any, Dict, List

from ..mcp.gateway import Gateway, ToolError
from ..mcp.tools import Out, Tool

SOURCE = ("FinLit's table of unlisted companies: figures as reported by regulators, industry bodies (AMFI, the General Insurance Council, FADA), "
          "TRAI and the companies' own offer documents filed with SEBI, each with its link and period")
RULE = ("Say the company is unlisted (its ownership as given). Give each figure with its period and source exactly as given; never estimate one, "
        "never give a market value, P/E, P/B, share price or return for it (it has no share price), and never compare it with a listed company's "
        "valuation. If no figure is held, say which sources FinLit reads and that none has reported one yet.")


async def get_unlisted_company(gw: Gateway, a: Dict[str, Any]) -> Out:
    q = str(a.get("name") or "").strip()
    found = await gw.json("/api/unlisted/search", {"q": q}, subject="The unlisted companies")
    hits: List[Dict[str, Any]] = (found or {}).get("companies") or []
    if not hits:
        return Out({"query": q, "found": False,
                    "meaning": "FinLit holds no unlisted company of that name. It may be listed (search the listed companies), or not yet in "
                               "FinLit's table of unlisted companies."},
                   source=SOURCE, routes=["/api/unlisted/search"], notes=[RULE])
    top = hits[0]
    detail = await gw.json(f"/api/unlisted/company/{top['key']}", subject="The unlisted company")
    if not isinstance(detail, dict):
        raise ToolError("The unlisted company could not be read just now.")
    figs = detail.get("figures") or []
    as_of = max((f.get("fetched_at") or "" for f in figs), default=None) or None
    data = {"name": detail.get("name"), "unlisted": True, "ownership": detail.get("ownershipWords"), "parent": detail.get("parent"),
            "what": detail.get("what"), "industry": detail.get("industry"), "subIndustry": detail.get("subIndustry"), "cin": detail.get("cin"),
            "figures": [{k: f.get(k) for k in ("label", "period", "value", "unit", "source", "link", "page")} for f in figs],
            "otherMatches": [h["name"] for h in hits[1:5]], "note": detail.get("note")}
    return Out({k: v for k, v in data.items() if v not in (None, [], "")}, as_of=as_of, source=SOURCE,
               routes=["/api/unlisted/search", f"/api/unlisted/company/{top['key']}"], notes=[RULE])


TOOL = Tool("get_unlisted_company", "Unlisted company",
            "An Indian company whose shares are not listed on an exchange (private, government-owned, foreign-owned, a cooperative, a listed group's "
            "unlisted subsidiary, or one that has filed to list): what it does, its ownership and industry, and the figures its regulator, industry "
            "body or its own offer document reported (fund-house assets, insurers' premiums, vehicle makers' retail sales, telecom subscribers, "
            "restated revenue and profit), each with its period and source. Use it when a question names a company the listed-company search does "
            "not find, or asks about the unlisted players of an industry. It never gives a market value, P/E, P/B or return: an unlisted company "
            "has no share price.",
            {"name": {"type": "string", "description": "The company's name or a short name it is known by (e.g. 'Kia India', 'BSNL', 'Tata AIG').",
                      "minLength": 2, "maxLength": 80}},
            get_unlisted_company, required=["name"])
DOING = {"get_unlisted_company": "Reading the unlisted company"}
