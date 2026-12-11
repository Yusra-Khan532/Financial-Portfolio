"""Every metric of the SWOT framework, computed in code (task #551, spec "Mutual fund portfolio: inputs and metrics", "Equity portfolio: inputs and
metrics" and "When a user holds both"). The model never calculates: it only words what is computed here.

Pure Python, no I/O: `swot/data.py` reads the member's holdings and FinLit's data into the plain dicts documented on mf_metrics / eq_metrics, and the
functions below return {metric_id: Metric}. A Metric is

    {"id", "label", "unit", "scope": "portfolio" | "holding" | "pair", "source", "asOf",
     "value": float | None              (portfolio scope)
     "items": [Item]                    (holding and pair scope)
     "why": str | None                  why the value is missing (ground rule 5: missing data is None with its reason, never 0, never estimated)
     "missing": [{"name", "why"}]       holdings left out of a holding metric, each with its reason
     "share", "rupees", "extra"}        (portfolio scope: the share of the portfolio it is about, a rupee figure, pre-formatted words)
    Item = {"key", "name", "ref": {"kind": "fund" | "stock" | "pair" | "sector" | "amc", "code" | "symbol" | "codes"}, "value", "yard", "share", "rupees", "extra", "asOf"}

Units: % (a share or a return in percent), pp (percentage points), rs (rupees), x (times), months, count, cr (rupees crore), flag (1 or 0).
Information only, not investment advice.
"""

from __future__ import annotations

import bisect
import math
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import words as w

EQUITY_TABS = {"equity"}
EQUITY_TAXED = {"aggressive-hybrid", "arbitrage", "equity-savings", "balanced-advantage", "index-funds", "fof-domestic", "retirement", "childrens"}
CASHLIKE = {"overnight", "liquid", "money-market"}
THEMATIC = {"sectoral-thematic"}
LARGE_LIKE = {"large-cap"}
SMALL_SIZES = {"Small", "Micro"}
MIDSMALL_SIZES = {"Mid", "Small", "Micro"}
REG_GROWTH = 0.12          # the spec's "roughly Rs 1.6 lakh over 10 years at 12%"
SIP_LIVE_DAYS = 45         # a monthly run counts as running when its last buy is this close to the NAV date
MIN_XIRR_DAYS = 365

Metric = Dict[str, Any]


# ============================================================================================== helpers

def _d(s: Any) -> Optional[date]:
    if s is None or s == "":
        return None
    if isinstance(s, date):
        return s
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def r1(v: Optional[float], dp: int = 1) -> Optional[float]:
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), dp)


def P(mid: str, label: str, unit: str, value: Optional[float], source: str, as_of: Any, why: Optional[str] = None, share: Optional[float] = 100.0,
      rupees: Optional[float] = None, extra: Optional[Dict[str, str]] = None, ref: Optional[Dict[str, Any]] = None, name: Optional[str] = None) -> Metric:
    return {"id": mid, "label": label, "unit": unit, "scope": "portfolio", "value": value, "source": source, "asOf": _iso(as_of),
            "why": None if value is not None else (why or "The data for this figure is not available."), "share": share, "rupees": rupees,
            "extra": extra or {}, "ref": ref, "name": name}


def H(mid: str, label: str, unit: str, source: str, as_of: Any, items: List[Dict[str, Any]], missing: Optional[List[Dict[str, str]]] = None,
      why: Optional[str] = None, scope: str = "holding") -> Metric:
    return {"id": mid, "label": label, "unit": unit, "scope": scope, "items": items, "source": source, "asOf": _iso(as_of), "missing": missing or [],
            "why": why if not items else None}


def item(key: str, name: str, ref: Dict[str, Any], value: Optional[float], share: Optional[float], yard: str = "", rupees: Optional[float] = None,
         extra: Optional[Dict[str, str]] = None, as_of: Any = None) -> Dict[str, Any]:
    return {"key": key, "name": name, "ref": ref, "value": value, "share": share, "yard": yard, "rupees": rupees, "extra": extra or {}, "asOf": _iso(as_of)}


def _iso(d: Any) -> Optional[str]:
    if d is None:
        return None
    if isinstance(d, date):
        return d.isoformat()
    return str(d)[:10] or None


def xirr(flows: Sequence[Tuple[int, float]]) -> Optional[float]:
    from ..mf import xirr as mf_xirr
    r = mf_xirr(list(flows))
    return None if r is None or r <= -1 else r * 100


def close_at(series: Optional[Dict[str, List[Any]]], when: date) -> Optional[float]:
    """The index close on `when`, or the last close before it (within 7 days); None outside the series."""
    if not series or not series.get("d"):
        return None
    days: List[int] = series["d"]
    i = bisect.bisect_right(days, when.toordinal()) - 1
    if i < 0 or when.toordinal() - days[i] > 7:
        return None
    return float(series["c"][i])


def cagr_at(series: Optional[Dict[str, List[Any]]], end: date, years: int) -> Optional[float]:
    a, b = close_at(series, end), close_at(series, end - timedelta(days=round(365.25 * years)))
    if a is None or b is None or b <= 0:
        return None
    return ((a / b) ** (1 / years) - 1) * 100


def horizon_band(cfg: Dict[str, Any], goal: Dict[str, Any]) -> Dict[str, Any]:
    """The horizon guide's row for the member's goal, or the no-goal band (ground rule 9: a long horizon, 5+ years, is assumed and said)."""
    yrs = goal.get("years") if goal else None
    if yrs is None:
        b = dict(cfg["no_goal_band"])
        b["given"] = False
        return b
    for row in cfg["horizon_guide"]:
        if yrs < row["max_years"]:
            return {**row, "given": True}
    return {**cfg["horizon_guide"][-1], "given": True}


def band_words(b: Dict[str, Any]) -> Dict[str, str]:
    return {"band": f"{b['equity_min']}-{b['equity_max']}%", "horizon": b["label"] if not b.get("given") else f"a goal {b['label']} away",
            "limit": f"{b['smallmid_max']}%"}


# ============================================================================================== mutual funds

def fund_lots(f: Dict[str, Any]) -> List[Tuple[float, Optional[float], Optional[date]]]:
    return [(float(l["units"]), None if l.get("invested") is None else float(l["invested"]), _d(l.get("date"))) for l in f.get("lots") or [] if l.get("units")]


def equity_taxed(f: Dict[str, Any]) -> bool:
    return f.get("tab") in EQUITY_TABS or f.get("ckey") in EQUITY_TAXED


def equity_fraction(f: Dict[str, Any]) -> Optional[float]:
    s = f.get("split")
    if not s:
        return None
    tot = sum((s.get(k) or 0) for k in ("equity", "debt", "cash", "other"))
    return (s.get("equity") or 0) / tot if tot else None


def sip_run(dates: List[date], end: date) -> int:
    """Months in the latest run of monthly buys (at least one buy in every calendar month, none missed) that is still running at `end`."""
    if not dates:
        return 0
    ds = sorted(dates)
    if (end - ds[-1]).days > SIP_LIVE_DAYS:
        return 0
    months = sorted({d.year * 12 + d.month for d in ds})
    run = 1
    for i in range(len(months) - 1, 0, -1):
        if months[i] - months[i - 1] == 1:
            run += 1
        else:
            break
    return run if run >= 2 else 0


def mf_metrics(inp: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Metric]:
    """inp = {"today", "goal": {"years", "risk"}, "asOf": {"nav", "returns", "holdings", "ter", "screen"}, "n500": {sector: %}, "n500AsOf",
    "funds": [{code, name, amc, plan, option, ckey, tab, category, value, invested, nav, navDate, lots: [{units, invested, date}], r3y, r5y, retDate,
               rank3: {rank, of}, rank5, winRate, ter, terMedian, terPctile, directTer, fall3y, fallMedian, ageMonths, launch, aumCr, aumAsOf, exitPct,
               exitDays, split: {equity, debt, cash, other}, holdingsAsOf, look: [{key, name, symbol, pct, assetClass, macro, size}],
               bench: {index, series: {d, c}} | None, benchWhy, scoreDrop: {from, to, since} | None, tracks}]}"""
    today = _d(inp.get("today")) or date.today()
    asof = inp.get("asOf") or {}
    nav_d, ret_d, hold_d, ter_d = asof.get("nav"), asof.get("returns"), asof.get("holdings"), asof.get("ter")
    goal = inp.get("goal") or {}
    band = horizon_band(cfg, goal)
    bw = band_words(band)
    tax = cfg["tax"]
    funds = [f for f in inp.get("funds") or []]
    valued = [f for f in funds if f.get("value") is not None and f["value"] > 0]
    total = sum(f["value"] for f in valued)
    for f in funds:
        f["w"] = (f["value"] / total * 100) if total and f.get("value") else None
    out: Dict[str, Metric] = {}
    SRC_RANK = "FinLit fund screener: rank among funds of the same category and plan (AMFI NAVs)"
    ref = lambda f: {"kind": "fund", "code": f["code"]}   # noqa: E731

    # ---- return vs category (rank and quartile), consistency
    for yrs, key in ((3, "rank3"), (5, "rank5")):
        items, missing = [], []
        for f in funds:
            rk = f.get(key)
            if not rk or not rk.get("of"):
                missing.append({"name": f["name"], "why": f"No {yrs}-year rank: " + ("the fund is under " + str(yrs) + " years old." if (f.get("ageMonths") or 999) < yrs * 12 else "fewer than three funds of its category have the figure.")})
                continue
            p = rk["rank"] / rk["of"] * 100
            ret = f.get("r3y" if yrs == 3 else "r5y")
            items.append(item(str(f["code"]), f["name"], ref(f), r1(p), f["w"], yard=f"rank {rk['rank']} of {rk['of']} {f.get('category') or ''} funds ({f.get('plan') or ''} plans)".replace("  ", " "),
                              extra={"r3y": w.pct(f.get("r3y")), "r5y": w.pct(f.get("r5y")), "rank": str(rk["rank"]), "of": str(rk["of"]), "ret": w.pct(ret)}, as_of=f.get("retDate") or ret_d))
        out[f"fund_rank{yrs}_pct"] = H(f"fund_rank{yrs}_pct", f"{yrs}-year return rank in category (percentile, 0 = first)", "%", SRC_RANK, ret_d, items, missing,
                                      why="No fund has a ranked return for this period.")
    items, missing = [], []
    for f in funds:
        if f.get("winRate") is None:
            missing.append({"name": f["name"], "why": "Fewer than 30 month-ends of NAVs, so the share of months it beat its category is not known."})
            continue
        items.append(item(str(f["code"]), f["name"], ref(f), r1(f["winRate"], 0), f["w"], yard="share of the last 36 month-ends it beat its category median", as_of=asof.get("screen")))
    out["fund_win_rate"] = H("fund_win_rate", "Months beating the category median (last 36)", "%", "FinLit fund screener, month-end NAVs", asof.get("screen"), items, missing,
                             why="No fund has 30 months of NAVs to compare.")

    # ---- return vs benchmark (3 years), from the benchmark index's own closes
    items, missing = [], []
    for f in funds:
        b = f.get("bench")
        if not b or not b.get("series"):
            missing.append({"name": f["name"], "why": f.get("benchWhy") or "Its benchmark index closes are not available."})
            continue
        end = _d(f.get("retDate") or ret_d)
        br = cagr_at(b["series"], end, 3) if end else None
        if br is None or f.get("r3y") is None:
            missing.append({"name": f["name"], "why": "No 3-year return for the fund or its index on the same date."})
            continue
        items.append(item(str(f["code"]), f["name"], ref(f), r1(f["r3y"] - br), f["w"], yard=f"{b['index']} {w.pct(br)} a year",
                          extra={"r3y": w.pct(f["r3y"]), "bench": w.pct(br), "index": b["index"]}, as_of=end))
    out["fund_vs_bench3"] = H("fund_vs_bench3", "3-year return minus its benchmark index", "pp", "AMFI NAVs and the index's daily closes", ret_d, items, missing,
                              why="No fund could be set against its own benchmark index.")

    # ---- cost
    direct = [f for f in valued if f.get("plan") == "Direct"]
    with_ter = [f for f in valued if f.get("ter") is not None]
    dshare = sum(f["value"] for f in direct) / total * 100 if total else None
    out["direct_share"] = P("direct_share", "Share of value in Direct plans", "%", r1(dshare), "Your holdings, valued at the latest NAV", nav_d, why="No fund has a value yet.",
                            share=r1(dshare))
    wter = sum(f["value"] * f["ter"] for f in with_ter) / sum(f["value"] for f in with_ter) if with_ter and len(with_ter) == len(valued) else None
    med_ok = [f for f in valued if f.get("terMedianDirect") is not None and f.get("ter") is not None]
    wmed = sum(f["value"] * f["terMedianDirect"] for f in med_ok) / sum(f["value"] for f in med_ok) if med_ok and len(med_ok) == len(valued) else None
    out["weighted_ter"] = P("weighted_ter", "Weighted expense ratio", "%", r1(wter, 2), "AMFI expense ratios (TER)", ter_d,
                            why="An expense ratio is missing for at least one fund, so the weighted cost is not shown.",
                            rupees=r1(total * wter / 100, 0) if wter is not None else None)
    out["ter_vs_direct_median"] = P("ter_vs_direct_median", "Weighted cost minus the category Direct median", "pp", r1(wter - wmed, 2) if wter is not None and wmed is not None else None,
                                    "AMFI expense ratios; medians over Direct plans of each category", ter_d, why="A category Direct median is missing for at least one fund.",
                                    extra={"ter": w.pct(wter, 2), "median": w.pct(wmed, 2), "rupees": w.rupees(total * wter / 100) if wter is not None else "–"})
    eq_direct = [f for f in valued if f.get("tab") == "equity"]
    if eq_direct and all(f.get("plan") == "Direct" for f in valued) and len(eq_direct) == len(valued) and all(f.get("ter") is not None for f in eq_direct):
        out["weighted_ter_direct_equity"] = P("weighted_ter_direct_equity", "Weighted cost of an all-Direct equity portfolio", "%", r1(wter, 2), "AMFI expense ratios (TER)", ter_d)
    else:
        out["weighted_ter_direct_equity"] = P("weighted_ter_direct_equity", "Weighted cost of an all-Direct equity portfolio", "%", None, "AMFI expense ratios (TER)", ter_d,
                                              why="This check is for a portfolio of Direct equity funds only.")
    items, missing = [], []
    for f in funds:
        if f.get("terPctile") is None:
            missing.append({"name": f["name"], "why": "Its expense ratio or its category's is not published."})
            continue
        items.append(item(str(f["code"]), f["name"], ref(f), r1(f["terPctile"], 0), f["w"], yard=f"category median {w.pct(f.get('terMedian'), 2)}",
                          extra={"ter": w.pct(f.get("ter"), 2), "median": w.pct(f.get("terMedian"), 2), "plan": f.get("plan") or ""}, as_of=f.get("terDate") or ter_d))
    out["fund_ter_pctile"] = H("fund_ter_pctile", "Expense ratio's place in its category (percentile, 100 = costliest)", "%", "AMFI expense ratios (TER)", ter_d, items, missing)

    # Regular plans: the extra cost a year and over 10 years at 12%
    reg = [f for f in valued if f.get("plan") == "Regular" and f.get("ter") is not None and f.get("directTer") is not None and f["ter"] > f["directTer"]]
    reg_missing = [{"name": f["name"], "why": "The Direct plan's expense ratio is not published."} for f in valued if f.get("plan") == "Regular" and f not in reg]
    year = sum(f["value"] * (f["ter"] - f["directTer"]) / 100 for f in reg)
    ten = sum(f["value"] * ((1 + REG_GROWTH - f["directTer"] / 100) ** 10 - (1 + REG_GROWTH - f["ter"] / 100) ** 10) for f in reg)
    rshare = sum(f["value"] for f in reg) / total * 100 if total else None
    m = P("regular_cost_year", "Extra cost of Regular plans a year", "rs", r1(year, 0) if reg else None, "AMFI expense ratios of both plans", ter_d,
          why="No Regular plan with a Direct version is held." if not reg_missing else "A Direct plan's expense ratio is missing.", share=r1(rshare), rupees=r1(year, 0) if reg else None,
          extra={"ten": w.rupees(ten), "funds": w.names([f["name"] for f in reg])})
    m["missing"] = reg_missing
    out["regular_cost_year"] = m

    # ---- count and size of funds
    eq_funds = [f for f in funds if f.get("tab") == "equity"]
    out["equity_fund_count"] = P("equity_fund_count", "Equity funds held", "count", float(len(eq_funds)), "Your holdings", nav_d, share=r1(sum(f["w"] or 0 for f in eq_funds)))
    out["fund_weight"] = H("fund_weight", "Share of the portfolio", "%", "Your holdings, valued at the latest NAV", nav_d,
                           [item(str(f["code"]), f["name"], ref(f), r1(f["w"]), f["w"], rupees=f["value"]) for f in valued if len(valued) > 1],
                           why="One fund only." if len(valued) == 1 else "No fund has a value yet.")

    # ---- look-through: stocks, sectors, sizes, overlap
    disclosed = [f for f in valued if f.get("look")]
    stocks: Dict[str, Dict[str, Any]] = {}
    sectors: Dict[str, Dict[str, Any]] = {}
    size_w = {"Large": 0.0, "Mid": 0.0, "Small": 0.0, "Micro": 0.0}
    eq_known = 0.0
    eq_sized = 0.0
    for f in disclosed:
        for h in f["look"]:
            if h.get("assetClass") != "equity" or not h.get("pct"):
                continue
            x = f["w"] * h["pct"] / 100          # % of the whole portfolio
            eq_known += x
            k = h.get("key") or h.get("name")
            s = stocks.setdefault(k, {"name": h.get("name"), "symbol": h.get("symbol"), "w": 0.0, "funds": []})
            s["w"] += x
            if f["name"] not in s["funds"]:
                s["funds"].append(f["name"])
            sec = h.get("macro") or None
            if sec:
                t = sectors.setdefault(sec, {"w": 0.0, "funds": []})
                t["w"] += x
                if f["name"] not in t["funds"]:
                    t["funds"].append(f["name"])
            if h.get("size") in size_w:
                size_w[h["size"]] += x
                eq_sized += x
    cover = sum(f["w"] for f in disclosed) if disclosed else 0.0
    look_note = f"Fund holdings as of {w.day(hold_d)}" if hold_d else "Fund holdings"
    no_look = "The fund houses' monthly holdings files are not loaded for your funds yet." if not disclosed else None
    stock_items = [item(k, s["name"], {"kind": "stock", "symbol": s["symbol"]} if s.get("symbol") else {"kind": "stock"}, r1(s["w"]), r1(s["w"]),
                        yard=f"through {len(s['funds'])} {'fund' if len(s['funds']) == 1 else 'funds'}", extra={"funds": w.names(s["funds"], 2) if len(s["funds"]) < 3 else f"{len(s['funds'])} funds"}, as_of=hold_d)
                   for k, s in sorted(stocks.items(), key=lambda kv: -kv[1]["w"])[:15]]
    out["stock_share"] = H("stock_share", "A stock's share of the portfolio, looking through the funds", "%", look_note, hold_d, stock_items, why=no_look)
    out["max_stock_share"] = P("max_stock_share", "Largest stock, looking through the funds", "%", stock_items[0]["value"] if stock_items else None, look_note, hold_d, why=no_look)
    eq_sec_total = sum(t["w"] for t in sectors.values())
    n500 = inp.get("n500") or {}
    sec_items, ratio_items = [], []
    for name, t in sorted(sectors.items(), key=lambda kv: -kv[1]["w"]):
        share = t["w"] / eq_sec_total * 100 if eq_sec_total else None
        sec_items.append(item(name, name, {"kind": "sector"}, r1(share), r1(share), yard=f"Nifty 500 {w.pct(n500.get(name))}" if n500.get(name) else "",
                              extra={"funds": f"{len(t['funds'])} {'fund' if len(t['funds']) == 1 else 'funds'}", "n500": w.pct(n500.get(name))}, as_of=hold_d))
        if n500.get(name) and share is not None:
            ratio_items.append(item(name, name, {"kind": "sector"}, r1(share / n500[name], 2), r1(share), yard=f"Nifty 500 {w.pct(n500[name])}"))
    out["sector_share"] = H("sector_share", "A sector's share of your equity, looking through the funds", "%", look_note, hold_d, sec_items, why=no_look)
    out["max_sector_ratio"] = P("max_sector_ratio", "Largest sector against its Nifty 500 weight", "x", max((i["value"] for i in ratio_items), default=None), look_note + "; Nifty 500 by market value",
                                hold_d, why=no_look or "The Nifty 500's sector weights are not available.")
    # overlap of each pair of equity funds: common weight (the smaller weight of each stock both hold, added up)
    maps = []
    for f in disclosed:
        mm: Dict[str, float] = {}
        for h in f["look"]:
            if h.get("assetClass") == "equity" and h.get("pct"):
                k = h.get("key") or h.get("name")
                mm[k] = mm.get(k, 0.0) + h["pct"]
        if mm:
            maps.append((f, mm))
    pairs = []
    for i in range(len(maps)):
        for j in range(i + 1, len(maps)):
            (fa, a), (fb, b) = maps[i], maps[j]
            common = sum(min(v, b[k]) for k, v in a.items() if k in b)
            pairs.append(item(f"{fa['code']}|{fb['code']}", f"{fa['name']} and {fb['name']}", {"kind": "pair", "codes": [fa["code"], fb["code"]]}, r1(common),
                              r1((fa["w"] or 0) + (fb["w"] or 0)), yard="common weight of the stocks both funds own", as_of=hold_d))
    pairs.sort(key=lambda p: -(p["value"] or 0))
    out["pair_overlap"] = H("pair_overlap", "Overlap: the same stocks held by two funds (common weight)", "%", look_note, hold_d, pairs, scope="pair",
                            why=no_look or "Fewer than two equity funds have a holdings file.")
    out["max_pair_overlap"] = P("max_pair_overlap", "Highest overlap between two equity funds", "%", pairs[0]["value"] if pairs else (0.0 if len(maps) == 1 else None), look_note, hold_d,
                                why=no_look or "Fewer than two equity funds have a holdings file.",
                                extra={"stock": w.pct(stock_items[0]["value"]) if stock_items else "–"})
    # same category: index funds count by the index they track (two index funds on different indices are not duplicates)
    cats: Dict[str, List[Dict[str, Any]]] = {}
    for f in funds:
        if f.get("tab") == "equity" or f.get("ckey") == "index-funds":
            k = f"index:{f['tracks']}" if f.get("ckey") == "index-funds" and f.get("tracks") else f.get("ckey") or ""
            if f.get("ckey") == "index-funds" and not f.get("tracks"):
                continue
            cats.setdefault(k, []).append(f)
    items = [item(k, w.names([f["name"] for f in fs]), {"kind": "fund", "code": fs[0]["code"]}, float(len(fs)), r1(sum(f["w"] or 0 for f in fs)),
                  extra={"category": (fs[0].get("tracks") + " index") if k.startswith("index:") else (fs[0].get("category") or k), "names": w.names([f["name"] for f in fs])})
             for k, fs in cats.items() if len(fs) >= 2]
    out["same_category_count"] = H("same_category_count", "Equity funds in the same category", "count", "AMFI categories", nav_d, items, why="No two equity funds share a category.")
    # asset mix (looking through hybrid and multi-asset funds by their latest split)
    known = [(f, equity_fraction(f)) for f in valued]
    have = [(f, e) for f, e in known if e is not None]
    cov = sum(f["w"] for f, _ in have) if have else 0.0
    eq_share = sum(f["w"] * e for f, e in have) / cov * 100 if have and cov >= 80 else None
    no_split = [f["name"] for f, e in known if e is None]
    out["equity_share"] = P("equity_share", "Share in shares (equity), looking through hybrid funds", "%", r1(eq_share), look_note, hold_d,
                            why=("The asset split is not known for " + w.names(no_split)) if no_split else "No fund has a value yet.",
                            extra=dict(bw))
    debt_share = sum(f["w"] * (1 - e) for f, e in have) / cov * 100 if have and cov >= 80 else None
    out["smallmid_share"] = P("smallmid_share", "Small and mid caps as a share of equity", "%",
                              r1((size_w["Mid"] + size_w["Small"] + size_w["Micro"]) / eq_sized * 100) if eq_sized and eq_known and eq_sized / eq_known >= 0.6 else None,
                              look_note + "; sizes by FinLit's market-value rule", hold_d, why=no_look or "Too few of the stocks inside your funds have a known size.",
                              extra=dict(bw), share=r1(eq_known))
    out["smallcap_share"] = P("smallcap_share", "Small caps as a share of equity", "%",
                              r1((size_w["Small"] + size_w["Micro"]) / eq_sized * 100) if eq_sized and eq_known and eq_sized / eq_known >= 0.6 else None,
                              look_note + "; sizes by FinLit's market-value rule", hold_d, why=no_look or "Too few of the stocks inside your funds have a known size.", share=r1(eq_known))
    houses: Dict[str, float] = {}
    for f in valued:
        houses[f.get("amc") or "Unknown"] = houses.get(f.get("amc") or "Unknown", 0.0) + f["w"]
    out["amc_share"] = H("amc_share", "A fund house's share of the portfolio", "%", "Your holdings", nav_d,
                         [item(k, k, {"kind": "amc"}, r1(v), r1(v)) for k, v in sorted(houses.items(), key=lambda kv: -kv[1]) if len(valued) > 1])

    # ---- downside: largest fall against the category
    items, missing = [], []
    for f in funds:
        if f.get("fall3y") is None or f.get("fallMedian") is None:
            missing.append({"name": f["name"], "why": "No 3-year largest fall for the fund or its category."})
            continue
        fall, med = abs(f["fall3y"]), abs(f["fallMedian"])
        items.append(item(str(f["code"]), f["name"], ref(f), r1(med - fall), f["w"], yard=f"category median fall {w.pct(med)}", extra={"fall": w.pct(fall), "median": w.pct(med)}, as_of=ret_d))
    out["fund_fall_vs_cat"] = H("fund_fall_vs_cat", "Largest fall smaller than the category's (points)", "pp", "Month-end NAVs, last 3 years", ret_d, items, missing)

    # ---- SIP discipline, read from monthly purchase dates
    items = []
    end = _d(nav_d) or today
    for f in funds:
        dates = [d for _, _, d in fund_lots(f) if d]
        run = sip_run(dates, end)
        if run:
            items.append(item(str(f["code"]), f["name"], ref(f), float(run), f["w"], yard="months in a row with a purchase", extra={}, as_of=max(dates)))
    for it in items:
        it["extra"]["run"] = w.months(it["value"])
    out["sip_run_months"] = H("sip_run_months", "Months of monthly purchases without a gap (a SIP read from your purchase dates)", "months", "Your purchase dates", nav_d, items,
                              why="No fund has monthly purchases that are still running.")
    out["sip_stepup"] = P("sip_stepup", "SIP step-up", "flag", None, "Your goal amount", None,
                          why="Needs your SIP amount and goal amount, which FinLit does not ask for yet.")

    # ---- portfolio XIRR against the same money in each fund's own benchmark index
    flows, bflows, used, skipped = [], [], [], []
    for f in valued:
        lots = fund_lots(f)
        b = (f.get("bench") or {}).get("series")
        nd = _d(f.get("navDate"))
        if not lots or any(l[1] is None or l[2] is None for l in lots) or not b or not nd:
            skipped.append(f["name"])
            continue
        units = 0.0
        ok = True
        for _, paid, d in lots:
            c = close_at(b, d)
            if c is None:
                ok = False
                break
            units += paid / c
        cn = close_at(b, nd)
        if not ok or cn is None:
            skipped.append(f["name"])
            continue
        used.append(f)
        for _, paid, d in lots:
            flows.append((d.toordinal(), -paid))
            bflows.append((d.toordinal(), -paid))
        flows.append((nd.toordinal(), f["value"]))
        bflows.append((nd.toordinal(), units * cn))
    first = min((d for d, _ in flows), default=None)
    long_enough = first is not None and (end.toordinal() - first) >= MIN_XIRR_DAYS
    px, bx = (xirr(flows), xirr(bflows)) if used and long_enough else (None, None)
    out["xirr_vs_blend"] = P("xirr_vs_blend", "Your XIRR minus the same money in each fund's own index", "pp", r1(px - bx) if px is not None and bx is not None else None,
                             "Your purchases; AMFI NAVs; the indices' daily closes", nav_d,
                             why=("Under a year since the first purchase, so no yearly rate." if used and not long_enough else
                                  "Needs every purchase dated and costed, and each fund's own index; left out: " + w.names(skipped) if skipped else "No purchases with dates and amounts."),
                             share=r1(sum(f["w"] for f in used)) if used else None,
                             extra={"xirr": w.pct(px), "blend": w.pct(bx), "funds": f"{len(used)} of {len(valued)} funds"})
    # portfolio XIRR over every fund that can have one (the snapshot line)
    allf = []
    for f in valued:
        lots = fund_lots(f)
        nd = _d(f.get("navDate"))
        if lots and nd and all(l[1] is not None and l[2] is not None for l in lots):
            allf += [(l[2].toordinal(), -l[1]) for l in lots] + [(nd.toordinal(), f["value"])]
    fx = xirr(allf) if allf and (end.toordinal() - min(d for d, _ in allf)) >= MIN_XIRR_DAYS else None
    out["portfolio_xirr"] = P("portfolio_xirr", "Portfolio XIRR", "%", r1(fx), "Your purchases and the latest NAV", nav_d,
                              why="Needs purchase dates and amounts held for over a year.")
    out["portfolio_value"] = P("portfolio_value", "Value", "rs", r1(total, 0) if valued else None, "Your units at the latest NAV", nav_d, why="No fund has a value yet.")

    # ---- option, age, size
    out["idcw_holding"] = H("idcw_holding", "IDCW option in a portfolio built for growth", "flag", "AMFI scheme details", nav_d,
                            [item(str(f["code"]), f["name"], ref(f), 1.0, f["w"]) for f in funds if (f.get("option") or "").upper().startswith("IDCW")])
    items, missing = [], []
    for f in funds:
        if f.get("ageMonths") is None:
            missing.append({"name": f["name"], "why": "Its launch date is not published."})
        else:
            items.append(item(str(f["code"]), f["name"], ref(f), float(int(f["ageMonths"])), f["w"], yard=f"launched {w.day(f.get('launch'))}" if f.get("launch") else ""))
    out["fund_age_months"] = H("fund_age_months", "Age since launch", "months", "AMFI scheme master", nav_d, items, missing)
    items, missing = [], []
    for f in funds:
        if f.get("aumCr") is None:
            missing.append({"name": f["name"], "why": "Its fund size is not published."})
        else:
            items.append(item(str(f["code"]), f["name"], ref(f), r1(f["aumCr"], 0), f["w"], yard=f"fund size, {w.day(f.get('aumAsOf'))}" if f.get("aumAsOf") else "fund size", as_of=f.get("aumAsOf")))
    out["fund_aum_cr"] = H("fund_aum_cr", "Fund size (all plans)", "cr", "AMFI fund size", nav_d, items, missing)

    # ---- tax position, exit loads, direct-plan comparison (current rules; confirm with a tax adviser)
    lt_days, st_rate, lt_rate, limit = tax["equity_lt_days"], tax["equity_stcg_rate"], tax["equity_ltcg_rate"], tax["equity_ltcg_exemption"]
    lt_gain = 0.0
    mat_items, sw_items, sw_missing = [], [], []
    locked_val, locked_until = 0.0, None
    for f in valued:
        lots = fund_lots(f)
        nav = f.get("nav")
        if not lots or nav is None:
            continue
        lt_f = st_f = load = 0.0
        soon_val, soon_date, soon_what = 0.0, None, ""
        known = all(l[1] is not None and l[2] is not None for l in lots)
        for units, paid, d in lots:
            val = units * nav
            if d is None or paid is None:
                continue
            age = (end - d).days
            gain = val - paid
            if equity_taxed(f):
                if age > lt_days:
                    lt_f += gain
                else:
                    st_f += gain
                    turn = d + timedelta(days=lt_days + 1)
                    if 0 <= (turn - today).days <= 60 and gain > 0:
                        soon_val += val
                        soon_date = min(soon_date, turn) if soon_date else turn
                        soon_what = "turn long-term"
            if f.get("exitDays") and f.get("exitPct") and age < f["exitDays"]:
                load += val * f["exitPct"] / 100
                locked_val += val
                free = d + timedelta(days=f["exitDays"])
                locked_until = max(locked_until, free) if locked_until else free
                if 0 <= (free - today).days <= 60 and not soon_what:
                    soon_val += val
                    soon_date = min(soon_date, free) if soon_date else free
                    soon_what = "leave the exit-load window"
            if f.get("ckey") == "elss" and age < tax["elss_lock_days"]:
                locked_val += val
                free = d + timedelta(days=tax["elss_lock_days"])
                locked_until = max(locked_until, free) if locked_until else free
        if equity_taxed(f) and known:
            lt_gain += max(lt_f, 0.0)
        if soon_val > 0 and soon_date:
            mat_items.append(item(str(f["code"]), f["name"], ref(f), r1(soon_val, 0), f["w"], rupees=r1(soon_val, 0),
                                  extra={"amount": w.rupees(soon_val), "date": w.day(soon_date), "what": soon_what}, as_of=soon_date))
        if f.get("plan") == "Regular" and f.get("ter") is not None and f.get("directTer") is not None and f["ter"] > f["directTer"]:
            save10 = f["value"] * ((1 + REG_GROWTH - f["directTer"] / 100) ** 10 - (1 + REG_GROWTH - f["ter"] / 100) ** 10)
            if not equity_taxed(f):
                sw_missing.append({"name": f["name"], "why": "Tax on a debt fund's gains depends on your income-tax slab, so the comparison is not worked out."})
            elif not known:
                sw_missing.append({"name": f["name"], "why": "Needs the date and amount of every purchase to work out the tax."})
            else:
                taxes = max(st_f, 0) * st_rate / 100 + max(lt_f, 0) * lt_rate / 100
                costs = taxes + load
                sw_items.append(item(str(f["code"]), f["name"], ref(f), r1(save10 - costs, 0), f["w"], rupees=r1(save10, 0),
                                     yard="10-year saving at 12% minus tax and exit load now",
                                     extra={"save": w.rupees(save10), "costs": w.rupees(costs), "tax": w.rupees(taxes), "load": w.rupees(load)}))
    eq_known_lots = [f for f in valued if equity_taxed(f)]
    out["ltcg_harvestable"] = P("ltcg_harvestable", "Long-term gains within the yearly tax-free limit", "rs", r1(min(lt_gain, limit), 0) if eq_known_lots and lt_gain > 0 else (0.0 if eq_known_lots else None),
                                "Your purchase dates and amounts; " + tax["rules_from"], nav_d, why="No equity fund with dated, costed purchases.",
                                extra={"limit": w.rupees(limit), "gain": w.rupees(lt_gain)}, rupees=r1(min(lt_gain, limit), 0) if lt_gain > 0 else None)
    out["units_maturing_60d"] = H("units_maturing_60d", "Units turning long-term or leaving the exit load within 60 days", "rs", "Your purchase dates; exit loads from scheme documents", nav_d, mat_items)
    out["direct_switch_net"] = H("direct_switch_net", "Direct plan: 10-year saving minus tax and exit load now", "rs", "AMFI expense ratios; your purchases; " + tax["rules_from"], nav_d, sw_items, sw_missing)
    out["locked_share"] = P("locked_share", "Value in ELSS lock-in or an exit-load window", "%", r1(locked_val / total * 100) if total else None, "Your purchase dates; ELSS 3-year lock-in; exit loads",
                            nav_d, share=r1(locked_val / total * 100) if total else None, rupees=r1(locked_val, 0),
                            extra={"amount": w.rupees(locked_val), "until": w.day(locked_until)})

    # ---- opportunities and threats by category
    out["largecap_ter_rel"] = H("largecap_ter_rel", "A large-cap fund's cost against its category median", "x", "AMFI expense ratios", ter_d,
                                [item(str(f["code"]), f["name"], ref(f), r1(f["ter"] / f["terMedian"], 2), f["w"], yard=f"category median {w.pct(f['terMedian'], 2)}",
                                      extra={"ter": w.pct(f["ter"], 2), "median": w.pct(f["terMedian"], 2)})
                                 for f in funds if f.get("ckey") in LARGE_LIKE and f.get("ter") is not None and f.get("terMedian")],
                                why="No large-cap fund with published costs is held.")
    goal_years = goal.get("years") if goal else None
    out["debt_gap"] = P("debt_gap", "No debt although the goal is near", "flag", (1.0 if (debt_share is not None and debt_share < 1) else 0.0) if goal_years is not None and goal_years < 5 and debt_share is not None else None,
                        "Your holdings' asset split", hold_d, why="Only checked for a goal under 5 years away." if goal_years is None or goal_years >= 5 else "The asset split is not known for every fund.",
                        extra=dict(bw))
    them = [f for f in valued if f.get("ckey") in THEMATIC]
    tshare = sum(f["w"] for f in them) if valued else None
    worst = max(them, key=lambda f: abs(f.get("fall3y") or 0), default=None)
    out["thematic_share"] = P("thematic_share", "Sector and theme funds' share", "%", r1(tshare) if valued else None, "AMFI categories", nav_d, share=r1(tshare),
                              extra={"worst": (f"{worst['name']} fell {w.pct(abs(worst['fall3y']))} at its worst in 3 years" if worst and worst.get("fall3y") is not None else "their falls are not on file")})
    out["theme_fall"] = H("theme_fall", "A theme fund's largest fall in 3 years", "%", "Month-end NAVs, last 3 years", ret_d,
                          [item(str(f["code"]), f["name"], ref(f), r1(abs(f["fall3y"])), f["w"]) for f in them if f.get("fall3y") is not None],
                          why="No sector or theme fund is held.")
    out["score_drop"] = H("score_drop", "Mutual Fund Score fall in the last 6 months", "count", "FinLit Mutual Fund Score history", nav_d,
                          [item(str(f["code"]), f["name"], ref(f), r1(f["scoreDrop"]["from"] - f["scoreDrop"]["to"]), f["w"],
                                extra={"from": w.num(f["scoreDrop"]["from"]), "to": w.num(f["scoreDrop"]["to"]), "since": w.day(f["scoreDrop"]["since"])}, as_of=f["scoreDrop"].get("at"))
                           for f in funds if f.get("scoreDrop")],
                          why="Manager changes, mergers and inflow limits are not on FinLit's files yet; only a fall in the Mutual Fund Score is checked.")
    out["long_duration_share"] = H("long_duration_share", "Long Duration debt fund (SEBI: duration over 7 years)", "flag", "SEBI categories", nav_d,
                                   [item(str(f["code"]), f["name"], ref(f), 1.0, f["w"]) for f in funds if f.get("ckey") == "long-duration"],
                                   why="Funds' own durations are not on FinLit's files; only SEBI's Long Duration category is checked.")
    out["credit_risk_share"] = H("credit_risk_share", "Credit Risk fund (SEBI: 65%+ in bonds rated AA or lower)", "flag", "SEBI categories", nav_d,
                                 [item(str(f["code"]), f["name"], ref(f), 1.0, f["w"]) for f in funds if f.get("ckey") == "credit-risk"],
                                 why="Bond ratings inside funds are not on FinLit's files; only SEBI's Credit Risk category is checked.")
    rc_items = []
    window = cfg.get("rule_change_window_months", 30)
    for ch in cfg.get("rule_changes") or []:
        cd = _d(ch["date"])
        if not cd or (today - cd).days > window * 30.44:
            continue
        hit = [f for f in funds if ("equity" in ch["applies_to"] and equity_taxed(f)) or ("debt" in ch["applies_to"] and f.get("tab") == "debt")]
        if hit:
            rc_items.append(item(ch["date"], w.names([f["name"] for f in hit], 2), {"kind": "fund", "code": hit[0]["code"]}, 1.0, r1(sum(f["w"] or 0 for f in hit)),
                                 extra={"text": ch["text"], "date": w.day(cd)}, as_of=cd))
    out["rule_change"] = H("rule_change", "A recent rule or tax change that touches a held category", "flag", "FinLit's list of dated tax and rule changes", today, rc_items,
                           why="No change on FinLit's list touches your funds.")
    out["overseas_paused"] = H("overseas_paused", "Overseas fund closed to new money", "flag", "Fund house notices", None, [],
                               why="Which overseas funds have paused new money is not on FinLit's files yet.")
    cash = [f for f in valued if f.get("ckey") in CASHLIKE]
    out["cashlike_share"] = P("cashlike_share", "Liquid, overnight and money market funds' share", "%", r1(sum(f["w"] for f in cash)) if valued else None, "AMFI categories", nav_d,
                              share=r1(sum(f["w"] for f in cash)) if valued else None, extra=dict(bw))
    out["long_goal"] = P("long_goal", "Goal 5+ years away (assumed when not given)", "flag", 1.0 if goal_years is None or goal_years >= 5 else 0.0, "Your goal", None)
    out["_meta"] = {"equityKnown": eq_known, "sizeKnown": eq_sized, "coverage": cover, "count": len(funds), "valued": len(valued), "total": total,
                    "debtShare": debt_share, "band": band, "stocks": stocks, "sectors": {k: v["w"] for k, v in sectors.items()},
                    "flows": allf}
    return out


# ============================================================================================== stocks

def stock_lots(s: Dict[str, Any]) -> List[Tuple[float, Optional[float], Optional[date]]]:
    return [(float(l["qty"]), None if l.get("price") is None else float(l["price"]), _d(l.get("date"))) for l in s.get("lots") or [] if l.get("qty")]


def eq_metrics(inp: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Metric]:
    """inp = {"today", "goal", "asOf": {"price", "results", "ownership", "ratios"}, "n500": {sector: %}, "niftyProfitGrowth": %, "n500Series": {d, c},
    "stocks": [{symbol, name, sector, size, qty, price, priceAsOf, value, invested, lots: [{qty, price, date}], sells: [{qty, price, date}], roe3, roce3,
                sectorRoe, sectorRoce, de, ic, isBank, cfoPat, qUp, qPeriod, qProfitYoy, ttmProfit, pe, peMedian, ret1y, sectorRet1y, divTtm, beta, pledge,
                pledgeRise, pledgeAsOf, promoterChg, avgTraded, resultsDate}]}"""
    today = _d(inp.get("today")) or date.today()
    asof = inp.get("asOf") or {}
    px_d, res_d, own_d = asof.get("price"), asof.get("results"), asof.get("ownership")
    tax = cfg["tax"]
    stocks = [s for s in inp.get("stocks") or []]
    valued = [s for s in stocks if s.get("value") is not None and s["value"] > 0]
    total = sum(s["value"] for s in valued)
    for s in stocks:
        s["w"] = s["value"] / total * 100 if total and s.get("value") else None
    out: Dict[str, Metric] = {}
    ref = lambda s: {"kind": "stock", "symbol": s["symbol"]}   # noqa: E731
    SRC_RATIOS = "Company filings (FinLit's stored results and ratios)"
    order = sorted(valued, key=lambda s: -s["value"])
    out["portfolio_value"] = P("portfolio_value", "Value", "rs", r1(total, 0) if valued else None, "Your quantities at the latest price", px_d, why="No stock has a quantity and a price yet.",
                               extra={"value": w.rupees(total)})
    out["stock_count"] = P("stock_count", "Stocks held", "count", float(len(valued)), "Your holdings", px_d, extra={"value": w.rupees(total)})
    out["position_weight"] = H("position_weight", "A stock's share of the portfolio", "%", "Your quantities at the latest price", px_d,
                               [item(s["symbol"], s["name"], ref(s), r1(s["w"]), r1(s["w"]), rupees=s["value"], extra={"fall20": w.pct(s["w"] * 0.2)}) for s in order])
    out["max_position"] = P("max_position", "Largest stock's share", "%", r1(order[0]["w"]) if order else None, "Your quantities at the latest price", px_d,
                            extra={"top5": w.pct(sum(s["w"] for s in order[:5])), "sectors": str(len({s.get("sector") for s in order if s.get("sector")}))})
    out["top3_share"] = P("top3_share", "Top 3 stocks' share", "%", r1(sum(s["w"] for s in order[:3])) if len(order) > 3 else None, "Your quantities at the latest price", px_d,
                          why="Three stocks or fewer.", share=r1(sum(s["w"] for s in order[:3])) if order else None, extra={"names": w.names([s["name"] for s in order[:3]])})
    out["top5_share"] = P("top5_share", "Top 5 stocks' share", "%", r1(sum(s["w"] for s in order[:5])) if order else None, "Your quantities at the latest price", px_d)
    out["sector_count"] = P("sector_count", "Sectors held", "count", float(len({s.get("sector") for s in order if s.get("sector")})) if order else None, "NSE's macro sectors", px_d)
    secs: Dict[str, float] = {}
    for s in valued:
        if s.get("sector"):
            secs[s["sector"]] = secs.get(s["sector"], 0.0) + s["w"]
    n500 = inp.get("n500") or {}
    sec_items = [item(k, k, {"kind": "sector"}, r1(v), r1(v), yard=f"Nifty 500 {w.pct(n500.get(k))}" if n500.get(k) else "", extra={"n500": w.pct(n500.get(k)), "share": w.pct(v)})
                 for k, v in sorted(secs.items(), key=lambda kv: -kv[1])]
    out["sector_weight"] = H("sector_weight", "A sector's share of your stocks", "%", "NSE's macro sectors", px_d, sec_items)
    out["sector_vs_n500"] = H("sector_vs_n500", "A sector's share against its Nifty 500 weight", "x", "NSE's macro sectors; Nifty 500 by market value", px_d,
                              [{**i, "value": r1(i["value"] / n500[i["key"]], 2)} for i in sec_items if n500.get(i["key"])],
                              why="The Nifty 500's sector weights are not available.")
    out["sector_gap"] = H("sector_gap", "A large Nifty 500 sector you do not own", "%", "Nifty 500 by market value", px_d,
                          [item(k, k, {"kind": "sector"}, r1(v), r1(v)) for k, v in sorted(n500.items(), key=lambda kv: -kv[1]) if k not in secs and v > 0] if n500 and valued else [],
                          why="The Nifty 500's sector weights are not available." if not n500 else None)

    # ---- business quality, balance sheet, earnings
    def known_share(pred, need) -> Tuple[Optional[float], int, int, List[str]]:
        base = [s for s in valued if need(s)]
        miss = [s["name"] for s in valued if not need(s)]
        if not base or sum(s["w"] for s in base) < 50:
            return None, 0, len(base), miss
        hit = [s for s in base if pred(s)]
        return sum(s["w"] for s in hit) / sum(s["w"] for s in base) * 100, len(hit), len(base), miss

    q, qn, qb, qmiss = known_share(lambda s: s["roe3"] > s["sectorRoe"] and s["roce3"] > s["sectorRoce"],
                                   lambda s: None not in (s.get("roe3"), s.get("roce3"), s.get("sectorRoe"), s.get("sectorRoce")))
    out["quality_share"] = P("quality_share", "Value in companies above their sector median on 3-year ROE and ROCE", "%", r1(q), SRC_RATIOS, res_d,
                             why="ROE and ROCE are on file for under half of your money" + (f" (missing: {w.names(qmiss)})" if qmiss else "") + ".", share=r1(q))
    nonfin = lambda s: not s.get("isBank") and s.get("de") is not None and s.get("ic") is not None   # noqa: E731
    b, bn, bb, bmiss = known_share(lambda s: s["de"] < 0.5 and s["ic"] > 5, nonfin)
    out["strong_bs_share"] = P("strong_bs_share", "Non-financial value with debt to equity under 0.5 and interest cover over 5x", "%", r1(b), SRC_RATIOS, res_d,
                               why="Debt and interest cover are on file for under half of your non-financial companies.", share=r1(b), extra={"count": f"{bn} of {bb}"})
    gs = [s for s in valued if s.get("qProfitYoy") is not None]
    mine = sum(s["w"] * s["qProfitYoy"] for s in gs) / sum(s["w"] for s in gs) if gs and sum(s["w"] for s in gs) >= 50 else None
    nifty = inp.get("niftyProfitGrowth")
    out["profit_growth_vs_nifty"] = P("profit_growth_vs_nifty", "Weighted profit growth minus Nifty 50 companies'", "pp", r1(mine - nifty) if mine is not None and nifty is not None else None,
                                      "Latest quarterly results vs the same quarter a year ago", res_d,
                                      why="Profit growth is on file for under half of your money, or for too few Nifty 50 companies.",
                                      extra={"mine": w.pct(mine), "nifty": w.pct(nifty)})
    for mid, key, label, unit, need_nonfin in (("roe_3y", "roe3", "3-year average ROE", "%", False), ("cfo_to_profit", "cfoPat", "Operating cash flow as a share of profit", "%", True),
                                               ("debt_to_equity", "de", "Debt to equity", "x", True), ("interest_cover", "ic", "Interest cover", "x", True)):
        items, missing = [], []
        for s in valued:
            if need_nonfin and s.get("isBank"):
                continue
            v = s.get(key)
            if v is None:
                missing.append({"name": s["name"], "why": "Not in the company's filings on file."})
                continue
            if key == "cfoPat" and (s.get("ttmProfit") or 0) <= 0:
                continue
            items.append(item(s["symbol"], s["name"], ref(s), r1(v, 2 if unit == "x" else 1), r1(s["w"]), yard=f"sector median {w.pct(s.get('sectorRoe'))}" if key == "roe3" else "",
                              extra={"median": w.pct(s.get("sectorRoe"))}, as_of=res_d))
        out[mid] = H(mid, label, unit, SRC_RATIOS, res_d, items, missing)
    items, missing = [], []
    for s in valued:
        if s.get("qUp") is None:
            missing.append({"name": s["name"], "why": "Fewer than 8 quarters of results on file."})
            continue
        items.append(item(s["symbol"], s["name"], ref(s), float(4 - int(s["qUp"])), r1(s["w"]), extra={"quarter": w.day(s.get("qPeriod"))}, as_of=s.get("qPeriod")))
    out["profit_down_quarters"] = H("profit_down_quarters", "Quarters of the last 4 with profit below a year earlier", "count", "Quarterly results", res_d, items, missing)

    # ---- valuation
    items, exp_w, exp_names, pe_known = [], 0.0, [], 0.0
    for s in valued:
        if s.get("pe") is None or not s.get("peMedian") or s["pe"] <= 0 or s["peMedian"] <= 0:
            continue
        pe_known += s["w"]
        rel = (s["pe"] / s["peMedian"] - 1) * 100
        quality = None not in (s.get("roe3"), s.get("roce3"), s.get("sectorRoe"), s.get("sectorRoce")) and s["roe3"] > s["sectorRoe"] and s["roce3"] > s["sectorRoce"]
        if quality:
            items.append(item(s["symbol"], s["name"], ref(s), r1(rel), r1(s["w"]), yard=f"5-year median P/E {w.times(s['peMedian'])}",
                              extra={"pe": w.times(s["pe"]), "median": w.times(s["peMedian"])}))
        if s["pe"] > 1.5 * s["peMedian"]:
            exp_w += s["w"]
            exp_names.append(s["name"])
    out["pe_vs_own_median"] = H("pe_vs_own_median", "A quality company's P/E against its own 5-year median", "%", "Daily price ratios", px_d, items,
                                why="No above-median business has a P/E history on file.")
    out["expensive_share"] = P("expensive_share", "Value in stocks priced over 1.5x their 5-year median P/E", "%", r1(exp_w) if pe_known >= 50 else None, "Daily price ratios", px_d,
                               why="P/E history is on file for under half of your money.", share=r1(exp_w), extra={"names": w.names(exp_names)})

    # ---- buy prices, losers, tax lots, XIRR
    lim, lt_days = tax["equity_ltcg_exemption"], tax["equity_lt_days"]
    lt_gain, loss, loss_names = 0.0, 0.0, []
    lot_items, loser_items, held_items, behind_items = [], [], [], []
    flows, iflows = [], []
    n500s = inp.get("n500Series")
    idx_ok, first_buy = True, None
    for s in valued:
        lots = stock_lots(s)
        px = s.get("price")
        if not lots or px is None:
            idx_ok = False
            continue
        cost = sum(q * p for q, p, _ in lots if p) if all(p for _, p, _ in lots) else None
        dated = all(d for _, _, d in lots)
        soon_v, soon_d = 0.0, None
        for qn_, p, d in lots:
            if not p or not d:
                continue
            g = qn_ * (px - p)
            age = (today - d).days
            if age > lt_days:
                lt_gain += max(g, 0)
            else:
                turn = d + timedelta(days=lt_days + 1)
                if 0 <= (turn - today).days <= 60 and g > 0:
                    soon_v += qn_ * px
                    soon_d = min(soon_d, turn) if soon_d else turn
            if g < 0:
                loss += -g
                if s["name"] not in loss_names:
                    loss_names.append(s["name"])
        if soon_v:
            lot_items.append(item(s["symbol"], s["name"], ref(s), r1(soon_v, 0), r1(s["w"]), rupees=r1(soon_v, 0), extra={"date": w.day(soon_d)}, as_of=soon_d))
        if cost and dated:
            down = (s["value"] / cost - 1) * 100
            held = (today - min(d for _, _, d in lots)).days / 365.25
            loser_items.append(item(s["symbol"], s["name"], ref(s), r1(down), r1(s["w"]), extra={"down": w.pct(abs(down)), "held": f"{w.num(held, 1)} years",
                                                                                                 "sector": w.pct(s.get("sectorRet1y"))}))
            held_items.append(item(s["symbol"], s["name"], ref(s), r1(held, 2), r1(s["w"])))
            if s.get("ret1y") is not None and s.get("sectorRet1y") is not None:
                behind_items.append(item(s["symbol"], s["name"], ref(s), 1.0 if s["ret1y"] < s["sectorRet1y"] else 0.0, r1(s["w"])))
            for q, p, d in lots:
                flows.append((d.toordinal(), -q * p))
                first_buy = min(first_buy, d) if first_buy else d
                c = close_at(n500s, d)
                if c is None:
                    idx_ok = False
                else:
                    iflows.append((d.toordinal(), -q * p, q * p / c))
            flows.append((today.toordinal(), s["value"]))
        else:
            idx_ok = False
    out["loss_from_buy"] = H("loss_from_buy", "Change from your average buy price", "%", "Your buy prices and the latest price", px_d, loser_items,
                             why="Buy prices and dates are needed for this check.")
    out["held_years"] = H("held_years", "Years since the first buy", "count", "Your buy dates", px_d, held_items)
    out["behind_sector"] = H("behind_sector", "1-year return below its sector median", "flag", "Prices; sector medians over FinLit's companies", px_d, behind_items)
    out["lots_turning_lt"] = H("lots_turning_lt", "Lots turning long-term within 60 days", "rs", "Your buy dates; " + tax["rules_from"], px_d, lot_items)
    out["tax_loss_available"] = P("tax_loss_available", "Unrealised losses", "rs", r1(loss, 0) if valued else None, "Your buy prices and the latest price", px_d,
                                  rupees=r1(loss, 0), share=None, extra={"count": w.names(loss_names)})
    out["ltcg_harvestable"] = P("ltcg_harvestable", "Long-term gains within the yearly tax-free limit", "rs", r1(min(lt_gain, lim), 0) if valued else None, "Your buy dates and prices; " + tax["rules_from"],
                                px_d, rupees=r1(min(lt_gain, lim), 0), extra={"limit": w.rupees(lim)})
    years = (today - first_buy).days / 365.25 if first_buy else None
    sx = xirr(flows) if flows and years and years >= 1 else None
    ix = None
    if idx_ok and iflows and years and years >= 1:
        cn = close_at(n500s, today) or (n500s["c"][-1] if n500s and n500s.get("c") else None)
        units = sum(u for _, _, u in iflows)
        ix = xirr([(d, a) for d, a, _ in iflows] + [(today.toordinal(), units * cn)]) if cn else None
    out["portfolio_xirr"] = P("portfolio_xirr", "Portfolio XIRR", "%", r1(sx), "Your buys and the latest price", px_d, why="Needs buy dates and prices, held for over a year.")
    out["xirr_vs_nifty500"] = P("xirr_vs_nifty500", "Your XIRR minus the same money in the Nifty 500", "pp", r1(sx - ix) if sx is not None and ix is not None else None,
                                "Your buys; the Nifty 500's daily closes", px_d, why="Needs every buy dated and priced within the Nifty 500 history on file (5 years).",
                                extra={"xirr": w.pct(sx), "index": w.pct(ix)})
    out["years_held"] = P("years_held", "Years since the first buy", "count", r1(years, 2), "Your buy dates", px_d, why="No buy dates.")

    # ---- weights over time, dividends, beta, liquidity, ownership
    then = []
    for s in valued:
        lots = stock_lots(s)
        if s.get("ret1y") is None or not lots or any(d is None or (today - d).days < 365 for _, _, d in lots):
            continue
        then.append((s, s["value"] / (1 + s["ret1y"] / 100)))
    tot_then = sum(v for _, v in then)
    items = []
    if then and len(then) == len(valued) and tot_then:
        for s, v in then:
            wt = v / tot_then * 100
            if wt > 0:
                items.append(item(s["symbol"], s["name"], ref(s), r1(s["w"] / wt, 2), r1(s["w"]), extra={"then": w.pct(wt), "now": w.pct(s["w"])}))
    out["weight_growth"] = H("weight_growth", "A stock's weight now against 12 months ago", "x", "Prices; your quantities", px_d, items,
                             why="Needs every stock held for over a year with a 1-year price change on file.")
    divs = [(s, s["divTtm"] * s["qty"]) for s in valued if s.get("divTtm") is not None and s.get("qty")]
    cost_all = sum(sum(q * p for q, p, _ in stock_lots(s) if p) for s, _ in divs)
    dv = sum(v for _, v in divs)
    out["yield_on_cost"] = P("yield_on_cost", "Dividends of the last 12 months on what you paid", "%", r1(dv / cost_all * 100, 2) if divs and cost_all and len(divs) == len(valued) else None,
                             "Dividends declared, last 12 months; your buy prices", px_d, why="Needs dividends on file and buy prices for every stock.", rupees=r1(dv, 0),
                             extra={"amount": w.rupees(dv)})
    bs = [s for s in valued if s.get("beta") is not None]
    wb = sum(s["w"] * s["beta"] for s in bs) / sum(s["w"] for s in bs) if bs and sum(s["w"] for s in bs) >= 80 else None
    out["weighted_beta"] = P("weighted_beta", "Weighted beta against the Nifty 50 (2 years of weekly closes)", "x", r1(wb, 2), "Weekly closes, last 2 years", px_d,
                             why="Weekly prices are on file for under 80% of your money.", extra={"fall": w.pct(wb * 10) if wb is not None else "–"})
    items = []
    for s in valued:
        if s.get("avgTraded"):
            items.append(item(s["symbol"], s["name"], ref(s), r1(s["value"] / s["avgTraded"] * 100, 2), r1(s["w"]), yard=f"usual day's trading {w.rupees(s['avgTraded'])}"))
    out["position_vs_traded"] = H("position_vs_traded", "Your position as a share of a usual day's trading", "%", "Daily volumes, median of 20 days", px_d, items)
    ow = [s for s in valued if s.get("pledge") is not None]
    pc = [abs(s["promoterChg"]) for s in valued if s.get("promoterChg") is not None]
    out["pledged_count"] = P("pledged_count", "Companies with pledged promoter shares", "count", float(sum(1 for s in ow if s["pledge"] > 0)) if ow and len(ow) == len(valued) else None,
                             "Shareholding filings", own_d, why="Pledge figures are not on file for every company.",
                             extra={"count": str(len(ow)), "move": w.num(max(pc)) if pc else "–"})
    out["promoter_move_max"] = P("promoter_move_max", "Largest promoter stake change over 4 quarters", "pp", r1(max(pc)) if pc and len(pc) == len(valued) else None, "Shareholding filings", own_d,
                                 why="Promoter stake changes are not on file for every company.")
    out["pledge_flag"] = H("pledge_flag", "Promoter shares pledged (high or rising)", "%", "Shareholding filings", own_d,
                           [item(s["symbol"], s["name"], ref(s), r1(s["pledge"]), r1(s["w"]), extra={"asof": w.day(s.get("pledgeAsOf")), "rise": ", up over the last year" if s.get("pledgeRise") else ""},
                                 as_of=s.get("pledgeAsOf")) for s in valued if s.get("pledge") and (s["pledge"] >= 10 or s.get("pledgeRise"))])
    out["promoter_cut"] = H("promoter_cut", "Promoter stake change over 4 quarters", "pp", "Shareholding filings", own_d,
                            [item(s["symbol"], s["name"], ref(s), r1(s["promoterChg"], 2), r1(s["w"]), extra={"points": w.num(abs(s["promoterChg"]))}) for s in valued if s.get("promoterChg") is not None])
    spec_w = [s for s in valued if s.get("size") == "Micro" or (s.get("ttmProfit") is not None and s["ttmProfit"] < 0)]
    out["speculative_share"] = P("speculative_share", "Value in micro caps or loss-making companies", "%", r1(sum(s["w"] for s in spec_w)) if valued else None, "Market value and the last 4 quarters' profit",
                                 res_d, share=r1(sum(s["w"] for s in spec_w)), extra={"names": w.names([s["name"] for s in spec_w])})
    out["tiny_positions"] = P("tiny_positions", "Positions under 1% each", "count", float(sum(1 for s in valued if s["w"] < 1)) if valued else None, "Your quantities at the latest price", px_d,
                              share=r1(sum(s["w"] for s in valued if s["w"] < 1)))
    soon = [s for s in valued if s.get("resultsDate") and 0 <= (_d(s["resultsDate"]) - today).days <= 30]
    out["results_soon"] = H("results_soon", "Results due in the next 30 days", "flag", "Exchange board-meeting notices", today,
                            [item(s["symbol"], s["name"], ref(s), 1.0, r1(s["w"]), extra={"date": w.day(s["resultsDate"])}) for s in soon],
                            why="No results date in the next 30 days is on file for your companies.")
    out["open_action"] = H("open_action", "An open corporate action", "flag", "Exchange corporate actions", None, [],
                           why="Open buyback, rights and demerger windows are not on FinLit's files yet.")
    out["driver_share"] = H("driver_share", "Value tied to one outside driver", "%", "A driver map", None, [],
                            why="A map of the outside drivers (rates, crude, government orders) behind each company is not on FinLit's files yet; sector weights are checked instead.")
    out["sector_event"] = H("sector_event", "A dated rule change in a held sector", "flag", "FinLit's list of dated rule changes", None, [],
                            why="No dated sector rule change is on FinLit's list yet.")
    out["_meta"] = {"count": len(stocks), "valued": len(valued), "total": total, "sectors": secs,
                    "stocks": {s["symbol"]: s["w"] for s in valued}, "names": {s["symbol"]: s["name"] for s in valued}, "years": years, "xirr": sx, "flows": flows}
    return out


# ============================================================================================== both

def combined_metrics(mf_in: Dict[str, Any], eq_in: Dict[str, Any], mfm: Dict[str, Metric], eqm: Dict[str, Metric], cfg: Dict[str, Any]) -> Dict[str, Metric]:
    """Look-through: each fund's holdings spread back into stocks and sectors and added to the direct stocks (spec "When a user holds both")."""
    mm, em = mfm["_meta"], eqm["_meta"]
    mt, et = mm["total"] or 0.0, em["total"] or 0.0
    total = mt + et
    out: Dict[str, Metric] = {}
    asof = (eq_in.get("asOf") or {}).get("price")
    hold_d = (mf_in.get("asOf") or {}).get("holdings")
    band = horizon_band(cfg, eq_in.get("goal") or mf_in.get("goal") or {})
    if not total or not mt or not et:
        why = "Needs both funds and stocks with values."
        for k in ("combined_stock", "combined_sector"):
            out[k] = H(k, k, "%", "", None, [], why=why)
        for k in ("combined_equity_share", "combined_cost", "xirr_gap", "both_years", "direct_share_of_equity", "stock_count", "portfolio_value"):
            out[k] = P(k, k, "%", None, "", None, why=why)
        return out
    # stocks: direct % of everything + through funds % of everything
    by_sym: Dict[str, Dict[str, Any]] = {}
    for sym, wt in em["stocks"].items():
        by_sym[sym] = {"name": em["names"][sym], "direct": wt * et / total, "funds": 0.0}
    for k, s in mm["stocks"].items():
        sym = s.get("symbol")
        if not sym:
            continue
        r = by_sym.setdefault(sym, {"name": s["name"], "direct": 0.0, "funds": 0.0})
        r["funds"] += s["w"] * mt / total
    items = [item(sym, r["name"], {"kind": "stock", "symbol": sym}, r1(r["direct"] + r["funds"]), r1(r["direct"] + r["funds"]),
                  extra={"direct": w.pct(r["direct"]), "funds": w.pct(r["funds"])}, as_of=hold_d)
             for sym, r in sorted(by_sym.items(), key=lambda kv: -(kv[1]["direct"] + kv[1]["funds"])) if r["direct"] > 0 and r["funds"] > 0]
    out["combined_stock"] = H("combined_stock", "A stock held directly and through funds, share of everything", "%", f"Your stocks; fund holdings as of {w.day(hold_d)}", hold_d, items,
                              why="No stock is held both directly and through your funds.")
    eq_fund = mfm["equity_share"]["value"]
    fund_eq_val = mt * eq_fund / 100 if eq_fund is not None else None
    secs: Dict[str, float] = {}
    fsec_total = sum(mm["sectors"].values())
    if fund_eq_val is not None and fsec_total:
        for k, v in mm["sectors"].items():
            secs[k] = secs.get(k, 0.0) + v / fsec_total * fund_eq_val
    for k, v in em["sectors"].items():
        secs[k] = secs.get(k, 0.0) + v / 100 * et
    eq_val = (fund_eq_val or 0) + et
    out["combined_sector"] = H("combined_sector", "A sector's share of all your shares, looking through funds", "%", "Your stocks; fund holdings", hold_d,
                               [item(k, k, {"kind": "sector"}, r1(v / eq_val * 100), r1(v / eq_val * 100)) for k, v in sorted(secs.items(), key=lambda kv: -kv[1])] if eq_val and fund_eq_val is not None else [],
                               why="The funds' asset split or sectors are not known.")
    ce = eq_val / total * 100 if fund_eq_val is not None else None
    out["combined_equity_share"] = P("combined_equity_share", "Share of everything in shares", "%", r1(ce), "Your stocks; funds' asset split", hold_d, why="The funds' asset split is not known.",
                                     extra=band_words(band))
    wt = mfm["weighted_ter"]["value"]
    out["combined_cost"] = P("combined_cost", "Fund costs as a share of everything (stock trading costs are not known)", "%", r1(mt * wt / 100 / total * 100, 2) if wt is not None else None,
                             "AMFI expense ratios", (mf_in.get("asOf") or {}).get("ter"), why="An expense ratio is missing.", rupees=r1(mt * wt / 100, 0) if wt is not None else None,
                             extra={"rupees": w.rupees(mt * wt / 100) if wt is not None else "–"})
    sx, fx = eqm["portfolio_xirr"]["value"], mfm["portfolio_xirr"]["value"]
    if sx is not None and fx is not None:
        lead_is_stocks = sx >= fx
        out["xirr_gap"] = P("xirr_gap", "Gap between the stocks' XIRR and the funds' XIRR", "pp", r1(abs(sx - fx)), "Your purchases", asof,
                            extra={"leader": "stocks" if lead_is_stocks else "funds", "trailer": "funds" if lead_is_stocks else "stocks", "lead": w.pct(max(sx, fx)), "trail": w.pct(min(sx, fx))})
    else:
        out["xirr_gap"] = P("xirr_gap", "Gap between the stocks' XIRR and the funds' XIRR", "pp", None, "Your purchases", asof, why="Needs an XIRR for both the stocks and the funds.")
    fy = None
    dates = [_d(l.get("date")) for f in mf_in.get("funds") or [] for l in f.get("lots") or [] if l.get("date")]
    if dates:
        fy = (date.today() - min(dates)).days / 365.25
    sy = em.get("years")
    out["both_years"] = P("both_years", "Years both sides have been held", "count", r1(min(fy, sy), 2) if fy and sy else None, "Your purchase dates", asof, why="Needs purchase dates on both sides.")
    out["direct_share_of_equity"] = P("direct_share_of_equity", "Direct stocks as a share of all your shares", "%", r1(et / eq_val * 100) if eq_val and fund_eq_val is not None else None,
                                      "Your stocks; funds' asset split", asof, why="The funds' asset split is not known.", extra={"count": str(em["valued"])})
    out["stock_count"] = P("stock_count", "Stocks held", "count", float(em["valued"]), "Your holdings", asof)
    out["portfolio_value"] = P("portfolio_value", "Value", "rs", r1(total, 0), "Your holdings", asof)
    # the snapshot's XIRR over both sides: every dated, costed purchase of funds and stocks, and today's value of each
    cf = (mm.get("flows") or []) + (em.get("flows") or [])
    first = min((d for d, _ in cf), default=None)
    cx = xirr(cf) if mm.get("flows") and em.get("flows") and first is not None and date.today().toordinal() - first >= MIN_XIRR_DAYS else None
    out["portfolio_xirr"] = P("portfolio_xirr", "Portfolio XIRR", "%", r1(cx), "Your purchases, the latest NAVs and prices", asof,
                              why="Needs dated, costed purchases on both sides, the first over a year ago.")
    out["_meta"] = {"total": total, "equityShare": ce}
    return out
