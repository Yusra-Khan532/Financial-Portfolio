"""The rules engine of the portfolio summary (task #551): every row of the spec's SWOT tables is one check in `swot_rules.json`, run here against the
metrics of `swot/metrics.py`. The engine fires checks, ranks them (share of the portfolio affected x severity; ties go to the point with a rupee figure),
keeps at most 3 points a quadrant (2 in the combined view), picks the 2 "worth reviewing first" items and writes a plain sentence for each point from
the rule's template, so a summary is complete without the model. The model (swot/writer.py) may only reword these points.

Information only, not investment advice.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from . import words as w
from .metrics import horizon_band, band_words

QUADS = ("S", "W", "O", "T")
QUAD_NAMES = {"S": "Strengths", "W": "Weaknesses", "O": "Opportunities", "T": "Threats"}
# Two decimals for cost and yield figures; one elsewhere.
DP2 = {"weighted_ter", "weighted_ter_direct_equity", "yield_on_cost", "combined_cost", "debt_to_equity", "interest_cover", "weighted_beta", "etf_cost", "etf_ter", "etf_gap", "etf_gap_widest"}
# Ground rule 3: data older than this is flagged as stale (days).
STALE_DAYS = {"nav": 7, "price": 7, "returns": 10, "ter": 70, "holdings": 75, "results": 150, "ownership": 150, "screen": 10}
PAGES = {"fund": "Mutual fund page", "stock": "Stock page", "compare": "Compare", "overlap": "Overlap", "mfportfolio": "Mutual fund portfolio",
         "holdings": "Equity portfolio", "myinvestments": "All my investments", "funds": "Mutual funds", "sectors": "Sector Pulse", "results": "Results", "etf": "ETF page", "etfportfolio": "ETF portfolio"}


@lru_cache(maxsize=1)
def load_rules() -> Dict[str, Any]:
    with open(os.path.join(os.path.dirname(__file__), "swot_rules.json"), encoding="utf-8") as fh:
        return json.load(fh)


# ============================================================================================== values

def fmt(metric_id: str, unit: str, v: Optional[float]) -> str:
    if v is None:
        return "–"
    if unit == "%":
        return w.pct(v, 2 if metric_id in DP2 else 1)
    if unit == "pp":
        return f"{w.num(abs(v))} points"
    if unit == "rs":
        return w.rupees(v)
    if unit == "x":
        return w.times(v) if metric_id not in DP2 else f"{v:.2f}×".replace(".00×", "×")
    if unit == "months":
        return w.months(v)
    if unit == "cr":
        return w.crore(v)
    if unit == "count":
        return w.num(v, 0) if float(v).is_integer() else w.num(v, 1)
    return w.num(v)


def threshold_of(rule: Dict[str, Any], band: Dict[str, Any]) -> Any:
    t = rule["threshold"]
    if isinstance(t, str) and t.startswith("horizon."):
        k = t.split(".", 1)[1]
        if k == "equity":
            return (band["equity_min"], band["equity_max"])
        return band[k]
    return tuple(t) if isinstance(t, list) else t


def compare(v: Optional[float], comp: str, t: Any) -> bool:
    if v is None:
        return False
    if comp == ">":
        return v > t
    if comp == ">=":
        return v >= t
    if comp == "<":
        return v < t
    if comp == "<=":
        return v <= t
    if comp == "==":
        return abs(v - t) < 1e-9
    if comp == "within":
        return t[0] <= v <= t[1]
    if comp == "outside":
        return v < t[0] or v > t[1]
    raise ValueError(f"unknown comparator {comp}")


def yard_words(rule: Dict[str, Any], metric: Dict[str, Any], t: Any) -> str:
    if isinstance(t, tuple):
        return f"the {t[0]}-{t[1]}% band"
    sym = {">": "over", ">=": "at least", "<": "under", "<=": "at most", "==": "", "within": "within", "outside": "outside"}[rule["comparator"]]
    if metric["unit"] == "flag":
        return rule.get("spec") or ""
    return f"{sym} {fmt(metric['id'], metric['unit'], float(t))}".strip()


# ============================================================================================== sentences

_FIELD = re.compile(r"\{(name|value|yard|e\.[a-zA-Z0-9_]+)\}")


def render(template: str, name: Optional[str], value_text: str, yard: str, extra: Dict[str, str]) -> Optional[str]:
    """Fill a rule's template. None when a field it needs is missing (then the point is not written: no gaps, no guessing)."""
    ok = True

    def sub(m: re.Match) -> str:
        nonlocal ok
        k = m.group(1)
        if k == "name":
            if not name:
                ok = False
                return ""
            return w.bold(name)
        if k == "value":
            return value_text
        if k == "yard":
            return yard
        v = extra.get(k[2:])
        if v in (None, "", "–"):
            ok = False
            return ""
        return str(v)

    out = _FIELD.sub(sub, template)
    if not ok:
        return None
    out = out[0].upper() + out[1:] if out and not out.startswith("**") else out
    return out


def _headline_of(rule: Dict[str, Any], value_text: str, yard: str, extra: Dict[str, str]) -> str:
    """The rule's headline phrase, its fields filled (Overall: "your funds running ahead of your stocks"); lower-case, as the headline puts it mid-sentence."""
    h = rule["headline"]
    if "{" not in h:
        return h
    out = (render(h, None, value_text, yard, extra) or "").replace("**", "")
    return out[0].lower() + out[1:] if out else re.sub(r"\s*\{[^}]*\}", "", h)


def with_tax(text: str, note: str) -> str:
    return text.rstrip(". ") + f" ({note})."


def word_count(text: str) -> int:
    """Words of a sentence, counting each bold holding name as one word (names are the evidence, not padding)."""
    t = re.sub(r"\*\*[^*]+\*\*", "X", text)
    return len(t.split())


# ============================================================================================== the run

def run(kind: str, metrics: Dict[str, Any], goal: Optional[Dict[str, Any]] = None, holdings_count: int = 0) -> Dict[str, Any]:
    """Fire every check of `kind` (mf | eq | combined) against `metrics` and return the ranked summary skeleton:
    {kind, few, note, points: {S,W,O,T: [Point]}, fired: [Point], review: [..], skipped: [{id, focus, why}], headline, goalNote}.
    A Point = {id, quadrant, focus, severity, holding, ref, value, valueText, yard, share, rupees, score, text, headline, page, tax, metric, source, asOf,
               how: {metric, value, yardstick, source, date}, also: [names]}."""
    cfg = load_rules()
    goal = goal or {}
    band = horizon_band(cfg, goal)
    bw = band_words(band)
    limits = cfg["limits"]
    few_n = limits["few_funds"] if kind == "mf" else limits["few_stocks"] if kind == "eq" else limits["few_etfs"] if kind == "etf" else 0
    few = kind in ("mf", "eq", "etf") and 0 < holdings_count < few_n
    per_quad = limits["points_per_quadrant_combined"] if kind == "combined" else limits["points_per_quadrant"]
    fired: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for order, rule in enumerate(cfg["rules"]):
        if rule["portfolio_type"] != kind:
            continue
        if few and rule["quadrant"] in ("O", "T"):
            continue
        if rule.get("needs_goal") and goal.get("years") is None:
            skipped.append({"id": rule["id"], "focus": rule["focus"], "why": "Only checked when you give a goal."})
            continue
        m = metrics.get(rule["metric"])
        if m is None:
            skipped.append({"id": rule["id"], "focus": rule["focus"], "why": "Not computed."})
            continue
        t = threshold_of(rule, band)
        yard = yard_words(rule, m, t)
        if m["scope"] == "portfolio":
            if m.get("value") is None:
                skipped.append({"id": rule["id"], "focus": rule["focus"], "why": m.get("why") or "The data is not available."})
                continue
            cands = [{"key": None, "name": m.get("name"), "ref": m.get("ref"), "value": m["value"], "share": m.get("share"), "rupees": m.get("rupees"),
                      "extra": m.get("extra") or {}, "yard": "", "asOf": m.get("asOf")}]
        else:
            cands = [i for i in m.get("items") or [] if i.get("value") is not None]
            if not cands and m.get("why") and not (m.get("items") or []):
                skipped.append({"id": rule["id"], "focus": rule["focus"], "why": m["why"]})
                continue
        hits = []
        for c in cands:
            if not compare(c["value"], rule["comparator"], t):
                continue
            good, missing_why = True, None
            for cond in rule.get("and") or []:
                cm = metrics.get(cond["metric"])
                ct = threshold_of(cond, band)
                if cm is None:
                    good, missing_why = False, "Not computed."
                    break
                if cm["scope"] == "portfolio":
                    cv = cm.get("value")
                    if cv is None:
                        missing_why = cm.get("why")
                else:
                    cv = next((i["value"] for i in cm.get("items") or [] if i["key"] == c["key"]), None)
                if not compare(cv, cond["comparator"], ct):
                    good = False
                    break
            if missing_why and not good and m["scope"] == "portfolio":
                skipped.append({"id": rule["id"], "focus": rule["focus"], "why": missing_why})
            if good:
                hits.append(c)
        for c in hits:
            share = c.get("share")
            share = 100.0 if share is None else max(0.0, min(100.0, float(share)))
            value_text = fmt(m["id"], m["unit"], c["value"])
            cond_extra: Dict[str, str] = {}
            for cond in rule.get("and") or []:
                cm = metrics.get(cond["metric"]) or {}
                if cm.get("scope") == "portfolio":
                    cond_extra.update(cm.get("extra") or {})
            extra = {**bw, **cond_extra, **(m.get("extra") or {}), **(c.get("extra") or {})}
            text = render(rule["say"], c.get("name"), value_text, c.get("yard") or yard, extra)
            if text is None:
                skipped.append({"id": rule["id"], "focus": rule["focus"], "why": "A figure the sentence needs is missing."})
                continue
            if rule.get("tax"):
                text = with_tax(text, cfg["tax"]["note"])
            fired.append({
                "id": rule["id"], "quadrant": rule["quadrant"], "focus": rule["focus"], "severity": rule["severity"], "order": order,
                "holding": c.get("name"), "ref": c.get("ref"), "value": c["value"], "valueText": value_text, "yard": c.get("yard") or yard,
                "share": round(share, 1), "rupees": c.get("rupees"), "score": round(share * rule["severity"], 2), "text": text,
                "headline": _headline_of(rule, value_text, c.get("yard") or yard, extra), "page": rule["page"], "tax": bool(rule.get("tax")), "metric": m["id"], "source": m.get("source"),
                "asOf": c.get("asOf") or m.get("asOf"),
                "how": {"metric": m["label"], "value": value_text, "yardstick": f"{rule['spec']} ({yard})" if yard and yard not in rule["spec"] else rule["spec"],
                        "source": m.get("source"), "date": c.get("asOf") or m.get("asOf"),
                        "dateWhy": None if (c.get("asOf") or m.get("asOf")) else "The source gives no date for this figure."},
            })
    # one point per (quadrant, focus): the first rule of the focus that fired (the spec's lead check for that row), its highest-scoring holding;
    # the group ranks by the best score in it, and the other holdings it found are named under "also".
    groups: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for p in fired:
        groups.setdefault((p["quadrant"], p["focus"]), []).append(p)
    points: List[Dict[str, Any]] = []
    for (q, focus), ps in groups.items():
        first_rule = min(p["order"] for p in ps)
        lead_rule = [p for p in ps if p["order"] == first_rule]
        lead = max(lead_rule, key=_rank_key)
        best = max(ps, key=_rank_key)
        point = dict(lead)
        point["score"] = best["score"]
        point["share"] = max(lead["share"], best["share"]) if best is not lead else lead["share"]
        point["also"] = sorted({p["holding"] for p in lead_rule if p is not lead and p.get("holding")})
        point["alsoChecks"] = sorted({p["id"] for p in ps if p["order"] != first_rule})
        points.append(point)
    points.sort(key=_rank_key, reverse=True)
    by_quad: Dict[str, List[Dict[str, Any]]] = {q: [] for q in QUADS}
    for p in points:
        if len(by_quad[p["quadrant"]]) < per_quad:
            by_quad[p["quadrant"]].append(p)
    if few:
        by_quad["O"], by_quad["T"] = [], []
    review = [p for p in points if p["quadrant"] in ("W", "T") and p in by_quad[p["quadrant"]]][: limits["review_items"]]
    note = None
    if few:
        note = ("With fewer than 2 funds, overlap, spread and other portfolio checks do not apply, so only Strengths and Weaknesses are shown."
                if kind == "mf" else "With one ETF, spread and portfolio checks do not apply, so only Strengths and Weaknesses are shown."
                if kind == "etf" else "With fewer than 3 stocks, spread and portfolio checks do not apply, so only Strengths and Weaknesses are shown.")
    return {"kind": kind, "few": few, "note": note, "points": by_quad, "fired": fired, "review": [_review(p) for p in review],
            "skipped": _dedupe(skipped), "headline": headline(by_quad), "goalNote": None if goal.get("years") is not None or kind == "etf" else w.NO_GOAL, "band": band}


def _rank_key(p: Dict[str, Any]) -> Tuple:
    return (p["score"], 1 if p.get("rupees") else 0, p["severity"], p["share"], -p["order"])


def _dedupe(xs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen, out = set(), []
    for x in xs:
        if x["id"] in seen:
            continue
        seen.add(x["id"])
        out.append(x)
    return out


def _review(p: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": p["id"], "quadrant": p["quadrant"], "holding": p.get("holding"), "ref": p.get("ref"), "page": p["page"], "pageName": PAGES.get(p["page"], p["page"]),
            "text": p["text"], "headline": p["headline"]}


def headline(by_quad: Dict[str, List[Dict[str, Any]]]) -> str:
    """One sentence: the portfolio's main trait (its top Strength) and its biggest issue (its top Weakness or Threat)."""
    top = by_quad["S"][0] if by_quad["S"] else None
    s = top["headline"] if top else None
    # the biggest issue that is not the same fact seen from the other side (Overall: "stocks ahead" and "funds behind" are one comparison)
    issues = sorted([p for p in by_quad["W"] + by_quad["T"] if not top or p.get("focus") != top.get("focus")], key=_rank_key, reverse=True)
    i = issues[0]["headline"] if issues else None
    if s and i:
        return f"{_cap(s)}, but {i}."
    if s:
        return f"{_cap(s)}." if by_quad["W"] or by_quad["T"] else f"{_cap(s)}, and no weakness or threat met a check."
    if i:
        return f"No strength met a check; the biggest issue is {i}."
    return "No check met its threshold: nothing notable stands out."


def _cap(s: str) -> str:
    return s[0].upper() + s[1:] if s else s


# ============================================================================================== the frame around the points

def data_dates(kind: str, as_of: Dict[str, Any], today: date) -> List[Dict[str, Any]]:
    labels = {"nav": "NAV", "returns": "Returns", "holdings": "Fund holdings", "ter": "Expense ratios", "screen": "Category ranks", "price": "Prices",
              "results": "Results", "ownership": "Shareholding"}
    out = []
    for k, label in labels.items():
        d = as_of.get(k)
        if not d:
            continue
        try:
            dd = date.fromisoformat(str(d)[:10])
        except ValueError:
            continue
        stale = (today - dd).days > STALE_DAYS.get(k, 60)
        out.append({"key": k, "label": label, "date": dd.isoformat(), "text": f"{label} {w.day(dd)}", "stale": stale})
    return out


def data_notes(metrics: Dict[str, Any], limit: int = 6) -> List[Dict[str, Any]]:
    """Per holding, the checks left out because its data is short or missing (ground rule 5 and T8: say so; never estimate)."""
    per: Dict[str, Dict[str, Any]] = {}
    for m in metrics.values():
        if not isinstance(m, dict) or "missing" not in m:
            continue
        for x in m.get("missing") or []:
            r = per.setdefault(x["name"], {"name": x["name"], "checks": [], "why": x["why"]})
            if m["label"] not in r["checks"]:
                r["checks"].append(m["label"])
    out = sorted(per.values(), key=lambda r: -len(r["checks"]))[:limit]
    for r in out:
        r["text"] = f"{w.bold(r['name'])}: {len(r['checks'])} {'check' if len(r['checks']) == 1 else 'checks'} left out because the data is short or missing ({r['why'].rstrip('.')})."
    return out


def snapshot(kind: str, metrics: Dict[str, Any], count: int) -> Dict[str, Any]:
    """The snapshot line: value, XIRR, number of holdings, equity share, weighted cost (each only when known)."""
    parts = []
    v = metrics.get("portfolio_value", {}).get("value")
    noun = {"mf": ("fund", "funds"), "eq": ("stock", "stocks"), "combined": ("holding", "holdings"), "etf": ("ETF", "ETFs")}[kind]
    if v is not None:
        parts.append(f"{w.rupees(v)} in {count} {noun[0] if count == 1 else noun[1]}")
    x = metrics.get("portfolio_xirr", {}).get("value")
    if x is not None:
        parts.append(f"XIRR {w.pct(x)} a year")
    eqs = (metrics.get("equity_share") or metrics.get("combined_equity_share") or {}).get("value")
    if eqs is not None:
        parts.append(f"{w.pct(eqs, 0)} equity")
    elif kind == "eq" and v is not None:
        parts.append("100% equity")
    ter = (metrics.get("weighted_ter") or {}).get("value")
    if ter is not None:
        parts.append(f"weighted cost {w.pct(ter, 2)}")
    if kind == "etf":
        ter = (metrics.get("etf_cost") or {}).get("value")
        if ter is not None:
            parts.append(f"cost {w.pct(ter, 2)} a year")
    return {"text": " · ".join(parts), "value": v, "xirr": x, "equityShare": eqs, "cost": ter, "count": count}
