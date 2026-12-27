"""How spread a member's mutual funds are: the readings behind the Diversification section of /mf-portfolio.

Pure Python (no numpy or pandas: the website process never imports them). Inputs are data the platform already holds: each fund's category, house and
latest monthly holdings, its asset split, and the weekly NAV changes of its Growth option over a year.

The rule that turns the six readings into the overall word (the levels and the bands) stays here: `public_view` removes the levels, so the page gets words and
plain figures only. Information only, not investment advice.
"""

from __future__ import annotations

import math
import re
from datetime import date, timedelta
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

LIQUID = re.compile(r"liquid|overnight|money market", re.I)
SECTORAL = re.compile(r"sectoral|thematic", re.I)
SKIP_WORDS = re.compile(r"^(direct|regular|growth|idcw|option|plan|mutual)$", re.I)


def mean(a: Sequence[float]) -> float:
    return sum(a) / len(a)


def corr(a: Sequence[float], b: Sequence[float]) -> float:
    if not a:
        return 0.0
    ma, mb = mean(a), mean(b)
    s = sa = sb = 0.0
    for x, y in zip(a, b):
        s += (x - ma) * (y - mb)
        sa += (x - ma) ** 2
        sb += (y - mb) ** 2
    return s / math.sqrt(sa * sb) if sa and sb else 0.0


def weekly(series: Dict[str, List[Any]]) -> Dict[str, float]:
    """The last NAV of each week (weeks start on Monday), keyed by the Monday."""
    out: Dict[str, float] = {}
    for t, v in zip(series["t"], series["v"]):
        d = date.fromisoformat(t)
        out[(d - timedelta(days=d.weekday())).isoformat()] = v
    return out


def by_isin(holdings: Optional[List[Dict[str, Any]]]) -> Tuple[Optional[List[Dict[str, Any]]], int]:
    """Task #183 (COMMON-RULES 9): a holding line is read by its ISIN. A line filed as a share whose Indian ISIN is a company's bond or paper
    (INE040A08…: characters 8-9 are not 01) counts as debt; foreign ISINs stay shares (listed abroad). Returns the lines and how many share ISINs are
    not matched to a listed company (no NSE symbol), for the data note."""
    if not holdings:
        return holdings, 0
    from ..isin import kind_of
    out, unmatched = [], 0
    for h in holdings:
        isin = (h.get("isin") or "").upper()
        if h.get("assetClass") == "equity" and len(isin) == 12 and isin.startswith("IN") and kind_of(isin) not in ("share", "preference"):
            h = {**h, "assetClass": "debt", "readAs": "debt by its ISIN"}
        elif h.get("assetClass") == "equity" and isin.startswith("IN") and not h.get("stockSymbol"):
            unmatched += 1
        out.append(h)
    return out, unmatched


def stock_key(h: Dict[str, Any], fund_code: Any) -> Optional[str]:
    """27 Dec 2026 (the coordinator): one matching rule for overlap on both pages, the compare page's (frontend/src/lib/fundOverlap.ts stockKey; both
    are tested on tests/fixtures/overlap_keys.json). A share line is matched by its issuer: an Indian ordinary or partly paid share (IN + E or 9 +
    4-character issuer + 01) is keyed "IN:<issuer>", so Bharti Airtel's fully paid INE397D01024 and partly paid IN9397D01014 are one stock; a share
    listed abroad by its own ISIN. A line with no usable ISIN is never matched by name: it stays the fund's own. A derivative line, a non-equity line
    and an Indian ISIN that is not a share (bond, paper, preference, fund unit) are not stocks (None). Pure: tested."""
    from ..disclosure_parsers.model import DERIVATIVE
    if h.get("assetClass") != "equity" or DERIVATIVE.search(h.get("name") or ""):
        return None
    isin = (h.get("isin") or "").strip().upper()
    if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", isin):
        if isin.startswith("IN"):
            return "IN:" + isin[3:7] if isin[2] in "E9" and isin[7:9] == "01" else None
        return isin
    return f"noisin:{fund_code}:{(h.get('name') or '').strip().lower()}"


NO_ISIN_MAX = 0.05     # above this share of a fund's share part without a usable ISIN, the fund is left out of the overlap (the compare page: the same)


def no_isin_weight(holdings: Optional[List[Dict[str, Any]]], fund_code: Any) -> float:
    """The share (0 to 1) of a fund's share part whose lines carry no usable ISIN, by weight. Share lines are those stock_key keeps (a foreign ISIN is
    usable; derivatives, debt and lines that are not shares do not enter the weight). 0.0 when the fund has no share line. Pure: tested."""
    total = without = 0.0
    for h in holdings or []:
        k = stock_key(h, fund_code)
        if k is None or not isinstance(h.get("pct"), (int, float)) or h["pct"] <= 0:
            continue
        total += h["pct"]
        if k.startswith("noisin:"):
            without += h["pct"]
    return without / total if total > 0 else 0.0


def shares_of(holdings: Optional[List[Dict[str, Any]]], fund_code: Any) -> Dict[str, float]:
    """A fund's share lines by stock (stock_key), their weights added: one stock filed on two lines is one holding. A short leg or a negative line
    is not a holding. Pure: tested."""
    m: Dict[str, float] = {}
    for h in holdings or []:
        k = stock_key(h, fund_code)
        if k is not None and isinstance(h.get("pct"), (int, float)) and h["pct"] > 0:
            m[k] = m.get(k, 0.0) + h["pct"]
    return m


def pair_overlap(a: Dict[str, float], b: Dict[str, float]) -> Tuple[float, int]:
    """The overlap of two funds (shares_of each): the sum, over the stocks both hold, of the smaller of the two weights, and how many stocks they
    share. The one rule for the portfolio page, the compare page and the fund answer (ask/answerfund.py). Pure: tested."""
    pct, n = 0.0, 0
    for k, v in a.items():
        if k in b:
            pct += min(v, b[k])
            n += 1
    return pct, n


def overall_word(levels: Sequence[Optional[int]]) -> str:
    """The overall word from the six readings' levels. A reading that is not known (level None) does not count; when none is known the word is
    "Not known" (27 Dec 2026, the coordinator). Pure: tested."""
    known = [x for x in levels if x is not None]
    if not known:
        return "Not known"
    avg = mean(known)
    return "Widely spread" if avg >= 1.5 else "Spread" if avg >= 1.0 else "Partly spread" if avg >= 0.5 else "Concentrated"


def master_names(funds: List[Dict[str, Any]], names: Dict[str, str]) -> int:
    """Task #389 (fault 10): every holding line with an ISIN the listed-company master knows (disclosure_isin -> companies) takes the master's name
    ("EQ - BHARTI AIRTEL LTD." and "ITC LTD" arrive as the fund files wrote them, some cut short: "EQ - ADANI PORTS AND SPECIAL ECONO"); the fund file's
    own text stays beside it as `fileName`. A line with no match keeps the file's name. `names`: ISIN (upper case) -> master name. Returns how many
    lines were renamed. Changes the lines in place, before spread() reads them, so every stock list, grid cell and top-stocks row carries the same name."""
    n = 0
    for f in funds:
        hs = f.get("holdings")
        if not hs:
            continue
        out = []
        for h in hs:
            m = names.get((h.get("isin") or "").upper())
            if m and m != h.get("name"):
                h = {**h, "name": m, "fileName": h.get("name")}
                n += 1
            out.append(h)
        f["holdings"] = out
    return n


def has_units(f: Dict[str, Any]) -> bool:
    return (f.get("units") or 0) > 0


def plan_words(f: Dict[str, Any]) -> str:
    """'Direct · IDCW': the plan and option of one scheme code, for a name where the plans of one scheme stay apart."""
    return " · ".join(x for x in (f.get("plan"), f.get("option")) if x)


def distinct_names(funds: List[Dict[str, Any]]) -> Dict[int, str]:
    """Task #493 (C4): code -> the fund's short name, with its plan and option added ('HDFC Flexi Cap · Direct · IDCW') when another code in `funds` has
    the same short name, so two plans of one scheme never read as the same name twice."""
    from .risk import short_name
    short = {f["code"]: short_name(f.get("name") or "") for f in funds}
    seen: Dict[str, int] = {}
    for s in short.values():
        seen[s] = seen.get(s, 0) + 1
    return {f["code"]: (f"{short[f['code']]} · {plan_words(f)}" if seen[short[f["code"]]] > 1 and plan_words(f) else short[f["code"]]) for f in funds}


def counted(funds: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], str, Optional[str]]:
    """Task #493 (C3): the funds every reading counts, and how. A fund with no units (only followed, or every line removed) is left out of every reading
    (mix, overlap, moves together, the overall word) as soon as one fund has units. The funds with units count by their value when each has a NAV; when one
    has none they count the same, and the reason says which. Only when NO fund has units does every fund count, the same, and the reason says so.
    Returns (counted, left out, basis 'value' | 'equal', why the basis is equal or None)."""
    held = [f for f in funds if has_units(f)]
    if not held:
        return list(funds), [], "equal", ("No fund has units yet, so each fund counts the same." if funds else None)
    left = [f for f in funds if not has_units(f)]
    no_nav = [f for f in held if not (f.get("nav") or 0) > 0]
    if no_nav:
        names = distinct_names(funds)
        who = ", ".join(names[f["code"]] for f in no_nav)
        return held, left, "equal", f"{who} {'has' if len(no_nav) == 1 else 'have'} no NAV yet, so each fund with units counts the same."
    return held, left, "value", None


def left_out_view(left: List[Dict[str, Any]], every: List[Dict[str, Any]]) -> Dict[str, Any]:
    """{count, names, codes}: the funds left out of the readings (C3), each named apart from the funds that are counted."""
    names = distinct_names(every)
    return {"count": len(left), "names": [names[f["code"]] for f in left], "codes": [f["code"] for f in left]}


def value_of(f: Dict[str, Any]) -> Optional[float]:
    if f.get("value") is not None:
        return f["value"]
    return f["units"] * f["nav"] if has_units(f) and (f.get("nav") or 0) > 0 else None


def by_scheme(funds: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Task #493 (C4): one row per scheme. The plans and options of one scheme (mf_schemes.family: Regular Growth, Direct Growth, Direct IDCW) and its
    folios share one portfolio, so they are one fund here: units and value added up, labelled 'HDFC Flexi Cap (3 holdings)', and counted once in every
    reading. The row keeps the code of its largest member (its portfolio, NAV line and category stand for the scheme) and lists every member code."""
    from .risk import short_name
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for f in funds:
        groups.setdefault(f.get("family") or f"code:{f['code']}", []).append(f)
    out: List[Dict[str, Any]] = []
    for members in groups.values():
        members = sorted(members, key=lambda f: (-(value_of(f) or 0.0), f["code"]))
        n = sum(f.get("holdingCount") or 1 for f in members)
        values = [value_of(f) for f in members]
        units = sum(f["units"] for f in members if has_units(f))
        out.append({**members[0], "codes": [f["code"] for f in members], "holdingCount": n, "plans": [plan_words(f) for f in members],
                    "units": units or None, "value": sum(v for v in values if v is not None) if all(v is not None for v in values) else None,
                    "label": short_name(members[0].get("name") or "") + (f" ({n} holdings)" if n > 1 else "")})
    return out


def spread(funds: List[Dict[str, Any]], size_of: Callable[[Optional[str], Optional[str]], Optional[str]]) -> Dict[str, Any]:
    """funds: [{code, name, amc, category, family?, plan?, option?, holdingCount?, units?, nav?, holdings: [...] | None, assetSplit: {...} | None,
    series: {t, v} | None}], one per scheme code. size_of(isin, symbol) -> 'Large' | 'Mid' | 'Small' | 'Micro' | None.
    Task #493: the funds with no units are left out first (counted), then the plans and folios of one scheme become one row (by_scheme); every reading
    below counts those rows. The rows come back as `_funds` for the route (public_view drops it)."""
    every = list(funds)
    kept, left, basis, basis_why = counted(every)
    funds = by_scheme(kept)
    not_matched = 0
    for f in funds:
        f["holdings"], n = by_isin(f.get("holdings"))
        not_matched += n
    valued = basis == "value" and all(f["value"] for f in funds)
    tot = sum(f["value"] for f in funds) if valued else len(funds)
    for f in funds:
        f["w"] = f["value"] / tot if valued else 1 / len(funds)

    disclosed = [f for f in funds if f.get("holdings")]
    stocks: Dict[str, Dict[str, Any]] = {}
    industries: Dict[str, Dict[str, Any]] = {}
    size = {"Large": 0.0, "Mid": 0.0, "Small": 0.0, "Micro": 0.0, "Other": 0.0}   # task #262: four sizes
    grid: Dict[str, Dict[str, Dict[str, Any]]] = {"macro": {}, "sector": {}}
    sec_macro: Dict[str, str] = {}
    per_fund: Dict[int, Dict[str, Dict[str, float]]] = {}
    known = 0.0
    for f in disclosed:
        for h in f["holdings"]:
            if h.get("assetClass") != "equity":
                continue
            w = (h["pct"] / 100) * f["w"]
            known += w
            k = h.get("isin") or h.get("name")
            s = stocks.setdefault(k, {"name": h.get("name"), "symbol": h.get("stockSymbol"), "industry": h.get("industry"), "w": 0.0, "funds": []})
            s["w"] += w
            if f["code"] not in s["funds"]:
                s["funds"].append(f["code"])
            ind = h.get("industry") or "Not classified"                # NSE's industry, already in one spelling (taxonomy.holding_level)
            sec = industries.setdefault(ind, {"name": ind, "w": 0.0})
            sec["w"] += w
            sz = size_of(h.get("isin"), h.get("stockSymbol"))
            size[sz or "Other"] += w
            # task #183: the look-through grid (macro sector or NSE sector x size) with every company per cell, and each fund's own split
            isin = (h.get("isin") or "").upper()
            macro = h.get("macroSector") or ("Listed abroad" if isin and not isin.startswith("IN") else "Not classified")
            sector = h.get("sector") or macro
            sec_macro.setdefault(sector, macro)
            for lvl, name in (("macro", macro), ("sector", sector)):
                cell = grid[lvl].setdefault(f"{name}|{sz or 'Unsized'}", {"w": 0.0, "stocks": {}})
                cell["w"] += w
                st = cell["stocks"].setdefault(k, {"name": h.get("name"), "symbol": h.get("stockSymbol"), "w": 0.0})
                st["w"] += w
                fs = per_fund.setdefault(f["code"], {"macro": {}, "sector": {}, "size": {}})
                fs[lvl][name] = fs[lvl].get(name, 0.0) + h["pct"] / 100
            fs = per_fund.setdefault(f["code"], {"macro": {}, "sector": {}, "size": {}})
            fs["size"][sz or "Unsized"] = fs["size"].get(sz or "Unsized", 0.0) + h["pct"] / 100
    stock_list = sorted(stocks.values(), key=lambda s: -s["w"])
    multi = [s for s in stock_list if len(s["funds"]) >= 2]

    mix = {"shares": 0.0, "sharesUnknown": 0.0, "debt": 0.0, "other": 0.0}
    for f in funds:
        a = f.get("assetSplit")
        if not a:
            mix["sharesUnknown"] += f["w"]
            continue
        t = (a.get("equity") or 0) + (a.get("debt") or 0) + (a.get("cash") or 0) + (a.get("other") or 0)
        if not t:
            mix["sharesUnknown"] += f["w"]
            continue
        mix["shares"] += f["w"] * (a.get("equity") or 0) / t
        mix["debt"] += f["w"] * ((a.get("debt") or 0) + (a.get("cash") or 0)) / t
        mix["other"] += f["w"] * (a.get("other") or 0) / t

    overlap: List[Dict[str, Any]] = []
    with_shares = [f for f in disclosed if any(h.get("assetClass") == "equity" for h in f["holdings"])]
    # 27 Dec 2026 (the coordinator): a fund whose share lines carry no ISIN (HDFC's factsheet gives none) cannot be matched by the shared rule; it is
    # left out of the pairs and every overlap figure and named, never paired as a 0% overlap
    # By weight (the coordinator, 27 Dec 2026): where the share lines without a usable ISIN weigh more than 5% of the fund's share part, the fund is left
    # out and named with that weight; at 5% or less they stay the fund's own lines
    no_isin_share = {f["code"]: no_isin_weight(f["holdings"], f["code"]) for f in with_shares}
    no_isin = [c for c, w in no_isin_share.items() if w > NO_ISIN_MAX]
    no_isin_pct = {str(c): round(no_isin_share[c] * 100) for c in no_isin}
    with_shares = [f for f in with_shares if f["code"] not in no_isin]
    for i in range(len(with_shares)):
        for j in range(i + 1, len(with_shares)):
            pct, n = pair_overlap(shares_of(with_shares[i]["holdings"], with_shares[i]["code"]), shares_of(with_shares[j]["holdings"], with_shares[j]["code"]))
            overlap.append({"a": with_shares[i]["code"], "b": with_shares[j]["code"], "pct": pct, "n": n})

    # co-movement of the equity-holding funds (a liquid fund's weekly NAV change is noise; leave it out)
    moving = [f for f in funds if f.get("series") and not LIQUID.search(f.get("category") or "")]
    wk = [weekly(f["series"]) for f in moving]
    weeks = sorted(set.intersection(*(set(m) for m in wk))) if wk else []
    R = [[m[weeks[i + 1]] / m[weeks[i]] - 1 for i in range(len(weeks) - 1)] for m in wk]
    C = [[corr(a, b) for b in R] for a in R]
    fro = sum(x * x for r in C for x in r)
    independent = (len(moving) ** 2) / fro if moving and fro else 0.0     # participation ratio of the correlation matrix
    pairs = [C[i][j] for i in range(len(C)) for j in range(i + 1, len(C))]

    # theme repeats: sectoral / thematic funds sharing a theme word in their names
    words: Dict[str, List[int]] = {}
    for f in funds:
        if SECTORAL.search(f.get("category") or ""):
            for w in set(re.sub("fund", "", f["name"], count=1, flags=re.I).split()):
                if len(w) >= 3 and not SKIP_WORDS.match(w):
                    words.setdefault(w, []).append(f["code"])
    amc_words = {w for f in funds for w in (f.get("amc") or "").split()}
    themes = sorted(((w, c) for w, c in words.items() if len(c) >= 2 and w not in amc_words), key=lambda x: -len(x[1]))
    theme = themes[0] if themes else None

    houses: Dict[str, int] = {}
    for f in funds:
        houses[f.get("amc") or ""] = houses.get(f.get("amc") or "", 0) + 1
    top_house = sorted(houses.items(), key=lambda x: -x[1])[0]
    top_overlap = max(overlap, key=lambda o: o["pct"]) if overlap else None
    # 27 Dec 2026 (the coordinator): a fund whose asset split is not loaded is not counted as shares; the share is of the funds whose split is known,
    # those left out are counted, and with none known the reading is "Not known"
    split_known = 1.0 - mix["sharesUnknown"]
    equity_share = mix["shares"] / split_known if split_known > 1e-9 else None
    split_missing = sum(1 for f in funds if not f.get("assetSplit") or not sum((f["assetSplit"].get(c) or 0) for c in ("equity", "debt", "cash", "other")))

    # readings -> words (kept on the server)
    r = independent / len(moving) if moving else 1.0
    wide = bool(stock_list) and stock_list[0]["w"] < 0.03
    # 27 Dec 2026 (the coordinator): a fund whose holdings are not loaded is left out of every overlap figure and named, never read as 0. With no
    # known pair the overlap is "Not known" and has no level, so it does not count in the overall word (it used to read "Low" at the best level)
    not_loaded = sum(1 for f in funds if not f.get("holdings"))
    low_ov = top_overlap is not None and top_overlap["pct"] < 15
    lean = top_house[1] / len(funds) >= 0.4
    readings = {
        # 27 Dec 2026 (the coordinator, as for the overlap): with no pair of funds that has NAVs to compare, or no stock known, the reading is
        # "Not known" without a level, never a default word (it read "Move on their own" and "Concentrated")
        "together": {"word": "Not known" if not pairs else "Move as one" if r < 0.35 else "Move partly together" if r < 0.6 else "Move on their own",
                     "level": None if not pairs else 0 if r < 0.35 else 1 if r < 0.6 else 2,
                     "independent": independent, "of": len(moving), "range": [min(pairs), max(pairs)] if pairs else None},
        "underneath": {"word": "Not known" if not stock_list else "Widely spread" if wide else "Concentrated", "level": None if not stock_list else 2 if wide else 0,
                       "stocks": len(stock_list), "inTwoOrMore": len(multi),
                       "inTwoOrMoreShare": sum(s["w"] for s in multi)},
        "overlap": ({"word": "Not known", "level": None, "top": None, "notLoaded": not_loaded, "noIsin": no_isin, "noIsinPct": no_isin_pct} if top_overlap is None else
                    {"word": "Low" if low_ov else "Moderate" if top_overlap["pct"] < 30 else "High", "level": 2 if low_ov else 1 if top_overlap["pct"] < 30 else 0,
                     "top": top_overlap, "notLoaded": not_loaded, "noIsin": no_isin, "noIsinPct": no_isin_pct}),
        "theme": {"word": "Repeated" if theme else "None", "level": 0 if theme else 2, "theme": theme[0] if theme else None, "funds": theme[1] if theme else []},
        "houses": {"word": "Leans on one" if lean else "Spread", "level": 1 if lean else 2, "top": top_house[0], "count": top_house[1]},
        "assets": ({"word": "Not known", "level": None, "equityShare": None, "notLoaded": split_missing} if equity_share is None else
                   {"word": "Mostly equity" if equity_share >= 0.65 else "Balanced", "level": 1 if equity_share >= 0.65 else 2, "equityShare": equity_share,
                    "notLoaded": split_missing}),
    }
    overall = overall_word([x["level"] for x in readings.values()])

    return {
        "basis": "value" if valued else "equal", "basisWhy": None if valued else basis_why,
        "leftOut": left_out_view(left, every), "holdings": sum(f["holdingCount"] for f in funds), "_funds": funds,
        "coverage": {"funds": len(funds), "disclosed": len(disclosed), "missing": [f["code"] for f in funds if not f.get("holdings")], "notMatched": not_matched,
                     "noIsin": no_isin, "noIsinPct": no_isin_pct},
        "overall": overall, "readings": readings, "mix": mix, "knownShares": known,
        "size": {k: (v / known if known else 0.0) for k, v in size.items()},
        "industries": [{"name": s["name"], "share": s["w"] / known if known else 0.0} for s in sorted(industries.values(), key=lambda s: -s["w"])],
        "topStocks": stock_list[:10], "overlap": overlap,
        "lookThrough": {lvl: {key: {"w": c["w"], "n": len(c["stocks"]), "stocks": sorted(c["stocks"].values(), key=lambda x: -x["w"])} for key, c in cells.items()}
                        for lvl, cells in grid.items()},
        "sectorMacro": sec_macro,
        "perFund": {str(code): {lvl: dict(sorted(v.items(), key=lambda kv: -kv[1])) for lvl, v in parts.items()} for code, parts in per_fund.items()},
        "together": {"codes": [f["code"] for f in moving], "C": C, "weeks": max(len(weeks) - 1, 0), "from": weeks[0] if weeks else None, "to": weeks[-1] if weeks else None},
    }


def public_view(out: Dict[str, Any]) -> Dict[str, Any]:
    """What the page gets: words and plain figures, no levels and no rule."""
    r = {k: {a: b for a, b in v.items() if a != "level"} for k, v in out["readings"].items()}
    return {**{k: v for k, v in out.items() if not k.startswith("_")}, "readings": r}
