"""Task #776 (FinLit AI plan A3, 18 Dec 2026): which companies a deep report covers, at every level of NSE's classification.

The 227 Learn docs with a Full report are 12 macro sectors, 22 sectors, 57 industries and 136 basic industries ("sub"). A deep report's
companies are the ones FinLit's classification table (`company_classification`, NSE Indices July 2023) places in the doc's group:

    macro     macro_sector = <the doc's name>
    sector    sector       = <the doc's name>
    industry  industry     = <the doc's industry>
    sub       industry     = <the doc's industry> AND basic_industry = <the doc's sub>

One rule, read by the fact builder (scripts/deep_report_facts.py, over /api/screener/universe and /api/taxonomy/companies), the nightly live
figures (learn/figures.py, in SQL) and the A3 ranking (scripts/deep_report_rank.py), so a report, its fact file and the night's figures always
count the same companies. Before task #776 the night read `industry = <name>` for every doc: a sub doc got its whole parent industry's figures
and a macro or sector doc none.

`split_level` is the level a report splits its group by (the next one down), so a split's rows always add up to the group.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

# level -> (classification column, the doc field holding the value)
LEVELS: Dict[str, Tuple[str, str]] = {
    "macro": ("macro_sector", "name"),
    "sector": ("sector", "name"),
    "industry": ("industry", "industry"),
    "sub": ("basic_industry", "sub"),
}
SPLIT = {"macro": "sector", "sector": "industry", "industry": "basic_industry", "sub": None}
WORD = {"macro": "macro sector", "sector": "sector", "industry": "industry", "sub": "sub-industry"}
SPLIT_WORD = {"sector": "sector", "industry": "industry", "basic_industry": "sub-industry"}


def of(d: Dict[str, Any]) -> Dict[str, Any]:
    """The group a Learn doc covers: {level, column, value, industry (sub docs: the parent industry), split, word}. A doc without a level
    (older callers) is read as an industry doc."""
    level = d.get("level") if d.get("level") in LEVELS else "industry"
    col, field = LEVELS[level]
    value = d.get(field) or d.get("name") or ""
    return {"level": level, "column": col, "value": value, "industry": d.get("industry") if level == "sub" else None,
            "split": SPLIT[level], "word": WORD[level], "name": d.get("name") or value}


def splits(g: Dict[str, Any]) -> List[str]:
    """The levels a group's split may use, nearest first: the first that holds two or more labels is used (a macro sector with a single sector,
    such as Financial Services, splits by industry)."""
    order = ["sector", "industry", "basic_industry"]
    return order[order.index(g["split"]):] if g.get("split") else []


def where(g: Dict[str, Any], first: int = 1) -> Tuple[str, List[Any]]:
    """The SQL condition on company_classification `k` and its arguments ($first, $first+1)."""
    if g["level"] == "sub":
        return f"k.industry = ${first} AND k.basic_industry = ${first + 1}", [g["industry"], g["value"]]
    return f"k.{g['column']} = ${first}", [g["value"]]


def member(g: Dict[str, Any], cls: Optional[Dict[str, Any]]) -> bool:
    """Is a company (its classification row: macro_sector, sector, industry, basic_industry) inside the group?"""
    if not cls:
        return False
    if g["level"] == "sub":
        return cls.get("industry") == g["industry"] and cls.get("basic_industry") == g["value"]
    return cls.get(g["column"]) == g["value"]


def members(g: Dict[str, Any], symbols: Iterable[str], cls: Dict[str, Dict[str, Any]]) -> List[str]:
    return [s for s in symbols if member(g, cls.get(s))]


def key(g: Dict[str, Any]) -> str:
    """A short name of the group for logs and the doc_figures row: the industry's own name for an industry doc (as before task #776), else
    "<level>:<name>" ("sub:Banks/Private Sector Bank", "macro:Financial Services")."""
    if g["level"] == "industry":
        return g["value"]
    return f"{g['level']}:{g['industry'] + '/' if g.get('industry') else ''}{g['value']}"
