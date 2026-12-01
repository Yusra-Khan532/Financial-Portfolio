"""Part 13R: each figure of the Console's compare view (data_source.compare_company) put in one category, with the reason where one is known.

Categories: same (within FinLit's 0.5% rule), differs, missing_ours (FinEdge has it, the platform does not), only_ours (the platform only) and lagging
(a FinEdge period newer than the platform's newest). The known reasons are the ones the platform's Reliance check found (Parts 5, 10 and 11): FinEdge
fills zeros where the filing has no figure; per-share figures are adjusted for later bonuses, splits and rights issues, FinEdge's way;
dilutedOutstandingShares comes from the shareholding filing; NSE's results files have no balance sheet before Sep 2022 (those years are the FinEdge
copy); only some periods are loaded so far. Pure functions: rows in, categories out (tests/test_compare_classify.py)."""
from __future__ import annotations

import re
from calendar import monthrange
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from .dataplatform_compare import _num, diff_pct, flatten
from .normalize.common import parse_date
from .provider_compare import TOLERANCE_PCT

CATEGORIES = ("same", "differs", "missing_ours", "only_ours", "lagging")
CATEGORY_LABEL = {"same": "Same", "differs": "Differs", "missing_ours": "Missing on our side", "only_ours": "Only on our side", "lagging": "Lagging"}

# each compare part's section of the company report (snapshot.SECTIONS)
PART_SECTION = {
    "profile": "summary", "quote": "summary",
    "pl_annual": "financials", "bs_annual": "financials", "cf_annual": "financials", "pl_quarterly": "financials",
    "ratios_pr": "ratios", "ratios_le": "ratios", "basic": "ratios", "annual_price_ratios": "ratios",
    "shareholding": "ownership",
    "dividends": "events", "corporate_actions": "events",
    "segments": "segments", "peers": "peers",
}
SECTION_LABEL = {"summary": "Summary", "financials": "Financials", "ratios": "Ratios", "ownership": "Shareholding", "events": "Dividends & actions",
                 "segments": "Segments", "peers": "Peers"}

REASONS = {
    "zero_fill": "FinEdge fills 0 where the filing has no figure",
    "zero_fill_figure": "FinEdge shows 0; the platform has the filing's figure",
    "eps_adjusted": "Per-share figure adjusted for a later bonus, split or rights issue, FinEdge's way",
    "eps_adjusted_rights": "Per-share figure adjusted for a later bonus or split and a rights issue, FinEdge's way",
    "eps_adjusted_probable": "Per-share figure: the ratio looks like a bonus or split factor, but no later action on record gives it (check)",
    "diluted_shares": "dilutedOutstandingShares comes from the shareholding filing",
    "bs_finedge_copy": "NSE results files have no balance sheet before Sep 2022; FinEdge copy",
    "not_loaded": "Only some periods are loaded on the platform so far",
    "no_answer": "The platform had no answer for this request",
    "platform_behind": "Newer than the platform's newest period",
    "platform_ahead": "Newer than FinEdge's newest period",
}
# eps_adjusted_probable is a hint, not an explanation: a ratio that merely looks like a bonus or split factor stays among the top differences
EXPLAINED = {"zero_fill", "eps_adjusted", "eps_adjusted_rights", "diluted_shares", "bs_finedge_copy", "not_loaded", "platform_behind", "platform_ahead"}

PER_SHARE = re.compile(r"(?i)(eps$|pershare$|^adj_amount$)")
DILUTED = ("dilutedOutstandingShares", "dilutedSharesOutstanding")
NSE_BS_FROM = "2022-09-30"                       # NSE's results files carry a balance sheet from the half year to Sep 2022
_BRACKET = re.compile(r"\[([^\]]*)\]")
_MON_YEAR = re.compile(r"^([A-Za-z]{3})[a-z]* (\d{4})$")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1)}
_DATE_IDS = ("period_end", "date", "ex_date", "record_date", "announcement_date")


def _month_end(text: str) -> Optional[str]:
    m = _MON_YEAR.match(text.strip())
    if not m or m.group(1).lower() not in _MONTHS:
        return None
    y, mo = int(m.group(2)), _MONTHS[m.group(1).lower()]
    return date(y, mo, monthrange(y, mo)[1]).isoformat()


def period_of(key: str) -> Optional[str]:
    """The period a flattened field belongs to: an ISO date, "TTM", or None when it has none. Read from the row ids flatten() wrote
    (period_end, date, ex_date, record_date, header "Mar 2026", year as 31 March), else a last path part like "Jun 2026" (shareholding columns)."""
    ids: Dict[str, str] = {}
    for grp in _BRACKET.findall(key or ""):
        for part in grp.split(","):
            k, sep, v = part.partition("=")
            if sep and k not in ids:
                ids[k.strip()] = v.strip()
    for k in _DATE_IDS:
        if k in ids:
            d = parse_date(ids[k])
            if d:
                return d.isoformat()
    if "header" in ids:
        h = ids["header"]
        if h.upper() == "TTM":
            return "TTM"
        me = _month_end(h)
        if me:
            return me
    if "year" in ids and re.fullmatch(r"(19|20)\d\d", ids["year"]):
        return f"{ids['year']}-03-31"
    last = re.sub(r"\[[^\]]*\]", "", (key or "").rsplit(".", 1)[-1])
    return _month_end(last)


def _dated(p: Optional[str]) -> bool:
    return bool(p) and p != "TTM"


def periods(payload: Any) -> Set[str]:
    if payload is None:
        return set()
    return {p for p in (period_of(k) for k in flatten(payload)) if _dated(p)}


def period_span(payload: Any) -> Tuple[Optional[str], Optional[str]]:
    ps = periods(payload)
    return (min(ps), max(ps)) if ps else (None, None)


def _empty(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


# ------------------------------------------------------------------------------------------------ per-share adjustments
def _two(ratio: Any) -> Optional[Tuple[float, float]]:
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(ratio or ""))][:2]
    return (nums[0], nums[1]) if len(nums) == 2 and min(nums) > 0 else None


def bonus_factors(ratio: Any) -> List[float]:
    """A bonus "a:b" (a new shares for every b held) makes b shares a+b: factor (a+b)/b. FinEdge writes the ratio either way round, so both readings."""
    ab = _two(ratio)
    if not ab:
        return []
    a, b = ab
    return sorted({(a + b) / b, (a + b) / a})


def split_factors(ratio: Any) -> List[float]:
    ab = _two(ratio)
    return [max(ab) / min(ab)] if ab else []


def action_factors(actions: Iterable[dict], after: str) -> List[float]:
    """The products of the bonus and split factors dated after `after` (one per reading of each ratio), each action also left out (a ratio read
    wrongly, or an action FinEdge did not adjust for), so a subset matches too; only products above 1. [] when there is no such action.
    A rights issue is not a share-count factor (its adjustment depends on the issue price, usually a few per cent): see later_rights()."""
    prods = [1.0]
    for a in actions or []:
        if not isinstance(a, dict) or str(a.get("date") or "") <= after:
            continue
        kind = a.get("type")
        fs = bonus_factors(a.get("ratio")) if kind == "bonus" else split_factors(a.get("ratio")) if kind == "split" else []
        if fs:
            prods = sorted({p * f for p in prods for f in [1.0, *fs]})[:256]
    return [p for p in prods if p > 1]


def later_rights(actions: Iterable[dict], after: str) -> bool:
    return any(isinstance(a, dict) and a.get("type") == "rights" and str(a.get("date") or "") > after for a in actions or [])


RIGHTS_MAX = 1.12      # the most a rights issue's adjustment factor usually reaches (Reliance's 1:15 of May 2020 at a discount: about 1.03)


def _usual_factors() -> List[float]:
    """A single factor a bonus or split usually gives: n-for-1 (2, 3, 4, 5, 10) and the common bonuses 1:1, 1:2, 2:1, 3:2, 1:3, 1:4. Not
    products: with them nearly any ratio found a match."""
    return sorted({2.0, 3.0, 4.0, 5.0, 10.0, 1.5, 4 / 3, 1.25, 2.5})


USUAL = _usual_factors()


def _per_share_reason(field: str, a: float, b: float, period: Optional[str], actions: Iterable[dict]) -> Optional[Tuple[str, str]]:
    leaf = field.rsplit(".", 1)[-1]
    if not PER_SHARE.search(leaf) or a == 0 or b == 0 or (a > 0) != (b > 0):
        return None
    lo, hi = min(abs(a), abs(b)), max(abs(a), abs(b))
    r = hi / lo
    slack = 0.01 / lo
    if _dated(period):
        prods = action_factors(actions, period)
        for p in prods:
            if abs(r / p - 1) <= 0.01 + slack:
                return "eps_adjusted", f"{REASONS['eps_adjusted']} (×{p:g})"
        if later_rights(actions, period):
            for p in [1.0, *prods]:
                if 1 - 0.01 - slack <= r / p <= RIGHTS_MAX + slack and r > 1.005:
                    return "eps_adjusted_rights", f"{REASONS['eps_adjusted_rights']} (×{r:.3f})"
    for p in USUAL:
        if abs(r / p - 1) <= 0.005 + slack:
            return "eps_adjusted_probable", f"{REASONS['eps_adjusted_probable']} (×{r:.2f})"
    return None


# ------------------------------------------------------------------------------------------------ the rules
def classify(row: Dict[str, Any], ctx: Dict[str, Any]) -> Tuple[str, Optional[str], Optional[str], bool]:
    """(category, reasonCode, reason, explained) for one side_by_side row. ctx: part, fdp (X-FDP-Source), pf_answered, pf_oldest, pf_newest,
    pf_periods, fe_newest, actions."""
    field, a, b = row.get("field") or "", row.get("finedge"), row.get("platform")
    part = ctx.get("part")
    period = period_of(field)
    ea, eb = _empty(a), _empty(b)

    def reason(code: str, text: Optional[str] = None) -> Tuple[str, str, bool]:
        return code, text or REASONS[code], code in EXPLAINED

    if ea and eb:                                                           # blank on both sides: not a figure (left out of the counts)
        return "blank", None, None, True
    na, nb = _num(a), _num(b)
    if eb:                                                                  # FinEdge has it, the platform does not
        if not ctx.get("pf_answered", True):                                # no answer at all: never "the same", zeros included
            return ("missing_ours",) + reason("no_answer")
        if na == 0:                                                         # FinEdge's 0 where the filing has no figure: not "the same"
            return ("missing_ours",) + reason("zero_fill")
        pf_newest = ctx.get("pf_newest")
        if _dated(period) and pf_newest and period > pf_newest:
            return ("lagging",) + reason("platform_behind", f"{REASONS['platform_behind']} ({pf_newest})")
        leaf = field.rsplit(".", 1)[-1]
        if leaf in DILUTED:
            return ("missing_ours",) + reason("diluted_shares")
        if part == "bs_annual" and _dated(period) and period < NSE_BS_FROM and ctx.get("fdp") in ("finedge-copy", "mixed"):
            return ("missing_ours",) + reason("bs_finedge_copy")
        if _dated(period) and ((ctx.get("pf_oldest") and period < ctx["pf_oldest"]) or period not in (ctx.get("pf_periods") or set())):
            return ("missing_ours",) + reason("not_loaded")
        return "missing_ours", None, None, False
    if ea:                                                                  # the platform only
        fe_newest = ctx.get("fe_newest")
        if _dated(period) and fe_newest and period > fe_newest:
            return ("only_ours",) + reason("platform_ahead", f"{REASONS['platform_ahead']} ({fe_newest})")
        return "only_ours", None, None, False
    if na is not None and nb is not None:
        if diff_pct(na, nb) <= TOLERANCE_PCT:
            return "same", None, None, True
        if na == 0:
            return ("differs",) + reason("zero_fill_figure")
        if field.rsplit(".", 1)[-1] in DILUTED:
            return ("differs",) + reason("diluted_shares")
        ps = _per_share_reason(field, na, nb, period, ctx.get("actions") or [])
        if ps:
            return ("differs",) + reason(*ps)
        if part == "bs_annual" and _dated(period) and period < NSE_BS_FROM and ctx.get("fdp") in ("finedge-copy", "mixed"):
            return ("differs",) + reason("bs_finedge_copy")
        return "differs", None, None, False
    if str(a).strip() == str(b).strip():
        return "same", None, None, True
    return "differs", None, None, False


def part_context(part: str, fe_payload: Any, pf_payload: Any, fdp: Optional[str], actions: List[dict], pf_answered: bool) -> Dict[str, Any]:
    fe_old, fe_new = period_span(fe_payload)
    pf_ps = periods(pf_payload)
    return {"part": part, "fdp": fdp, "pf_answered": pf_answered, "actions": actions, "fe_oldest": fe_old, "fe_newest": fe_new,
            "fe_periods": periods(fe_payload), "pf_periods": pf_ps, "pf_oldest": min(pf_ps) if pf_ps else None, "pf_newest": max(pf_ps) if pf_ps else None}


def _age(newest: Optional[str], today: date) -> Optional[int]:
    if not _dated(newest):
        return None
    try:
        return (today - date.fromisoformat(newest)).days
    except ValueError:
        return None


def part_lagging(ctx: Dict[str, Any], today: date) -> Dict[str, Any]:
    """Each source's newest period and its age in days; lagging when the platform's newest is missing or older than FinEdge's."""
    fe_new, pf_new = ctx.get("fe_newest"), ctx.get("pf_newest")
    lag = bool(fe_new) and (not pf_new or pf_new < fe_new)
    behind = sum(1 for p in ctx.get("fe_periods") or () if not pf_new or p > pf_new) if lag else 0
    return {"finedgeNewest": fe_new, "platformNewest": pf_new, "finedgeAgeDays": _age(fe_new, today), "platformAgeDays": _age(pf_new, today),
            "lagging": lag, "behindPeriods": behind, "hasPeriods": bool(fe_new or pf_new)}


def summarize(rows: List[Dict[str, Any]], parts: List[Dict[str, Any]], n: int = 10) -> Dict[str, Any]:
    """Page 1 of the comparison: counts per category and per section, the top unexplained differences, a count per reason with one example,
    and the parts where the platform lags."""
    cats = {c: 0 for c in CATEGORIES}
    sections: Dict[str, Dict[str, int]] = {}
    reasons: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        c = r.get("category") or "differs"
        cats[c] = cats.get(c, 0) + 1
        s = sections.setdefault(r.get("section") or "other", {"same": 0, "differs": 0, "differsUnexplained": 0, "missing_ours": 0, "missingExplained": 0,
                                                              "only_ours": 0, "lagging": 0, "explained": 0, "fields": 0})
        s["fields"] += 1
        s[c] = s.get(c, 0) + 1
        if c == "differs" and not r.get("explained"):
            s["differsUnexplained"] += 1
        if c == "missing_ours" and r.get("explained"):
            s["missingExplained"] += 1
        if r.get("reasonCode"):
            if r.get("explained") and c != "same":
                s["explained"] += 1
            e = reasons.setdefault(r["reasonCode"], {"code": r["reasonCode"], "reason": REASONS.get(r["reasonCode"], r.get("reason")), "count": 0,
                                                     "explained": bool(r.get("explained")), "example": None})
            e["count"] += 1
            if e["example"] is None:
                e["example"] = {k: r.get(k) for k in ("part", "field", "finedge", "platform", "diffPct", "period")}
    top = [r for r in rows if not r.get("explained") and r.get("category") in ("differs", "missing_ours")]
    top.sort(key=lambda r: (r.get("diffPct") is not None, r.get("diffPct") or 0), reverse=True)
    return {
        "categories": cats,
        "same": cats["same"], "fields": len(rows),
        "sections": sections,
        "reasons": sorted(reasons.values(), key=lambda e: -e["count"]),
        "top": [{k: r.get(k) for k in ("section", "part", "field", "period", "finedge", "platform", "diffPct", "category", "reason")} for r in top[:n]],
        "lagging": [{"part": p["part"], **{k: p.get(k) for k in ("finedgeNewest", "platformNewest", "finedgeAgeDays", "platformAgeDays", "behindPeriods")}}
                    for p in parts if p.get("lagging")],
    }
