"""What a FinLit Prism report lists for its readers, and what only administrators see (the founder, 25 Dec 2026).

The calculation uses more measures and technical signals than a report lists. Members get the list in prism_listed.json, one plain line for the rest
("they count in this score; together they support it"), and never the name, value, reading or number of what is left out. Until now the whole answer
left the server and the page chose what to draw, so anyone could read the rest in the browser's network panel.

  listed_view(page)    the answer every reader gets, administrators included: the page view (prism_view.page_view) cut to the list. It is an
                       ALLOW-LIST: a measure or signal the model adds later is not sent until it is named in prism_listed.json.
  private_view(page)   the rest, for GET /api/prism/private, which answers administrators only (and not while they preview a plan). It is a separate
                       answer on purpose: a member's report has one shape for everyone, so nothing private can reach a member through a cache, the
                       stock-page card, FinLit AI or the browser extension.

Neither carries a weight, a point, a cut-off or a formula: prism_public removes those before this file sees the report.
prism_listed.json is identical to frontend/src/lib/prismListed.json (tests/test_prism_listed.py compares them).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

LISTED: Dict[str, Any] = json.loads(Path(__file__).with_name("prism_listed.json").read_text(encoding="utf-8"))
FACTORS: Dict[str, List[str]] = LISTED["factors"]
SIGNALS: Dict[str, List[str]] = LISTED["signals"]
FIGURES = frozenset(LISTED["figures"])
PLAIN: Dict[str, Dict[str, str]] = LISTED["plain"]
RELATIVE: Dict[str, Dict[str, str]] = LISTED["relativeStrength"]
HORIZONS = ("shortTerm", "longTerm")
BUCKETS = ("pros", "cons", "mixed", "unavailable", "notApplicable")
STEP = {"very_strong": 2, "strong": 1, "middle": 0, "weak": -1, "very_weak": -2}
WAY = {"supporting": 1, "neutral": 0, "adverse": -1}
ESTIMATED = ("F", "L")          # the model used an estimate, or had no figure at all


def listed(part: Any, metric: Any) -> bool:
    """Whether a measure is named to readers. A part this file does not know (one the model adds later) lists nothing until it is added."""
    return metric in FACTORS.get(part, ())


def lean(steps: List[float], edge: float) -> str:
    """What the unlisted ones say together: up, down or mixed (their plain average, never a score)."""
    mean = sum(steps) / len(steps) if steps else 0.0
    return "up" if mean >= edge else "down" if mean <= -edge else "mixed"


# ------------------------------------------------------------------ words
# The calculation's own notes sometimes state a rule of the model. The reader gets what it means, never the rule.
_RULES = (
    (re.compile(r" was set aside: .*?\.(?=\s|$)", re.S), " was set aside because it looks out of line."),
    (re.compile(r"Own (P/[BE]) history unavailable: .*?\.(?=\s|$)(?: The sector comparison stands in, so this row repeats it\.)?", re.S),
     r"Its own \1 record is too short to compare with, so the sector stands in."),
    (re.compile(r"Only \d+ positive historical observations are available; at least \d+ are required\."), "Its own record is too short to compare with."),
    (re.compile(r"Only \d+ positive peer observations are available; at least \d+ are required\."), "Too few similar companies have a usable figure."),
    (re.compile(r" Its \S+ scoring range is provisional[^.]*\."), " How it is read for insurers is still being refined."),
    (re.compile(r", [\d.]+x or more scores [^)]*\)"), ")"),
    (re.compile(r"\s*Group estimate used:\s*[\d.]+\s*/\s*100\.?", re.I), ""),
    (re.compile(r"The Fundamental score is limited to [\d.]+/100 because "), "The Fundamental score is held back because "),
    (re.compile(r"(of daily prices, from [^.]+\.) As on the chart, .*$", re.S), r"\1"),
)
_MISSING = re.compile(r"^Unavailable information: (.*?)\. (Estimates are not presented .*)$", re.S)


def plain_rules(text: Any) -> Any:
    """A note without the model's rules. Safe to run twice."""
    if not isinstance(text, str):
        return text
    for pattern, to in _RULES:
        text = pattern.sub(to, text)
    return text.strip()


def _notes(notes: Any, unlisted_labels: Any) -> List[str]:
    out = []
    for n in notes if isinstance(notes, list) else []:
        if not isinstance(n, str):
            continue
        m = _MISSING.match(n)
        if m:                                    # "Unavailable information: a, b, c." names only the listed ones
            names = [x for x in m[1].split(", ") if x not in unlisted_labels]
            if not names:
                continue
            n = f"Unavailable information: {', '.join(names)}. {m[2]}"
        out.append(plain_rules(n))
    return [n for n in out if n]


def plain_detail(f: Dict[str, Any], horizon: str) -> str:
    """A signal's line in plain words: what it says, without the settings behind it (no average's length, no cut-off, no indicator value)."""
    key, detail, way = f.get("key"), f.get("detail") if isinstance(f.get("detail"), str) else "", f.get("direction")
    if f.get("status") != "available":
        return detail                            # why it could not be worked out stays as it was said
    if key == "price_ema200":
        m = None if detail.startswith("The price is") else re.search(r"([+-]?\d+(?:\.\d+)?)%", detail)
        if not m:
            return detail if detail.startswith("The price is") else ""
        if way == "neutral":
            return "The price is close to its long-term average."
        v = float(m[1])
        return f"The price is {abs(v):.1f}% {'below' if v < 0 else 'above'} its long-term average."
    if key == "rs_rating":
        return RELATIVE[horizon].get(way, "")
    if key == "stage":
        m = re.match(r"Stage \d: [^·;.]+", detail)
        return f"{m[0].strip()}." if m else ""
    return PLAIN.get(key, {}).get(way, "")       # a listed signal without a plain line shows its name and direction only


# ------------------------------------------------------------------ the answer every reader gets
def _horizon(h: Dict[str, Any], name: str) -> Dict[str, Any]:
    rows = [f for f in h.get("factors") or [] if f.get("status") != "disabled"]
    shown = [f for key in SIGNALS[name] for f in rows if f.get("key") == key]
    rest = [WAY[f["direction"]] for f in rows if f.get("key") not in SIGNALS[name] and f.get("status") == "available" and f.get("direction") in WAY]
    out = {k: v for k, v in h.items() if k not in ("availableCount", "requiredCount", "factors")}
    have, need = h.get("availableCount"), h.get("requiredCount")
    if isinstance(have, int) and isinstance(need, int) and need > 0:
        out["signalsComplete"] = have >= need    # whether every signal could be worked out; how many there are is not sent
    if "provisionalNote" in out:
        out["provisionalNote"] = plain_rules(out["provisionalNote"])
    out["factors"] = [{**f, "detail": plain_detail(f, name)} for f in shown]
    out["unlisted"] = lean(rest, 0.2) if rest else h.get("unlisted")
    return out


def listed_view(page: Dict[str, Any]) -> Dict[str, Any]:
    """The page view as every reader gets it (a new object; the argument is not changed)."""
    out = dict(page)
    out["warnings"] = []                         # the loader's record names providers, inputs and rules; administrators read it in private_view
    rating = dict(page.get("rating") or {})
    rows = [m for m in rating.get("metrics") or [] if isinstance(m, dict)]
    hidden = [m for m in rows if not listed(m.get("part"), m.get("metric"))]
    unlisted: Dict[str, Any] = dict(rating.get("unlisted") or {})      # safe to run twice
    for part in FACTORS:
        rest = [m for m in hidden if m.get("part") == part and m.get("status") != "N"]
        if rest:
            unlisted[part] = {"lean": lean([STEP.get(m.get("reading"), 0) for m in rest], 0.5),
                              **({"estimated": True} if any(m.get("status") in ESTIMATED for m in rest) else {})}
    rating["metrics"] = [m for m in rows if listed(m.get("part"), m.get("metric"))]
    rating["unlisted"] = unlisted
    out["rating"] = rating
    review = page.get("review")
    if isinstance(review, dict):
        labels, parts = set(), []
        for p in review.get("parts") or []:
            q = dict(p)
            for b in BUCKETS:
                if isinstance(p.get(b), list):
                    labels |= {str(i.get("label")) for i in p[b] if not listed(p.get("key"), i.get("metric"))}
                    q[b] = [{k: plain_rules(v) for k, v in i.items() if plain_rules(v) not in (None, "")} for i in p[b] if listed(p.get("key"), i.get("metric"))]
            parts.append(q)
        keep = {str(i.get("label")) for p in parts for b in BUCKETS for i in p.get(b) or []}
        for q in parts:
            q["notes"] = _notes(q.get("notes"), labels - keep)
        out["review"] = {**review, "parts": parts, "notes": _notes(review.get("notes"), labels - keep)}
    history = page.get("financialHistory")
    if isinstance(history, dict):
        out["financialHistory"] = {**history, "latest": [x for x in history.get("latest") or [] if x.get("key") in FIGURES]}
    benchmark = page.get("benchmark")
    if isinstance(benchmark, dict) and isinstance(benchmark.get("metrics"), dict):
        out["benchmark"] = {**benchmark, "metrics": {k: ({**m, "setAside": {**m["setAside"], "reason": "out of line"}} if isinstance(m.get("setAside"), dict) else m)
                                                     for k, m in benchmark["metrics"].items()}}
    tech = page.get("technicalAssessment")
    if isinstance(tech, dict):
        out["technicalAssessment"] = {**tech, **{h: _horizon(tech[h], h) for h in HORIZONS if isinstance(tech.get(h), dict)}}
    return out


def listed_review(view: Dict[str, Any], bucket: str) -> List[str]:
    """The review's plain sentences of one bucket, part by part, listed measures only: the stock-page card and FinLit AI quote from here."""
    out: List[str] = []
    for part in (view.get("review") or {}).get("parts") or []:
        out += [str(plain_rules(i["summary"])) for i in part.get(bucket) or []
                if isinstance(i, dict) and i.get("summary") and listed(part.get("key"), i.get("metric"))]
    return out


# ------------------------------------------------------------------ administrators only
READING_WORD = {"very_strong": "Very strong", "strong": "Strong", "middle": "Middle", "weak": "Weak", "very_weak": "Very weak"}
WAY_WORD = {"supporting": "Supporting", "neutral": "Neutral", "adverse": "Adverse"}
STATUS_WORD = {"A": "Company figure", "Z": "Loss or negative figure", "S": "Another figure stands in", "F": "Estimate used", "L": "Not supplied", "N": "Not used for this company"}


def _value(m: Dict[str, Any], item: Optional[Dict[str, Any]]) -> str:
    text = (item or {}).get("valueText")
    if isinstance(text, str) and text:
        return re.sub(r"^1 growth quarters$", "1 growth quarter", re.sub(r"^INR (.*) crore$", r"₹\1 Cr", text))
    v = m.get("value")
    return "Not available" if v is None else f"{v:,g}{' ' if m.get('unit') not in ('%', 'x') else ''}{m.get('unit') or ''}".strip()


def _signal_row(f: Dict[str, Any]) -> Dict[str, Any]:
    ok = f.get("status") == "available"
    return {"label": f.get("label"), "reading": WAY_WORD.get(f.get("direction"), "Not available") if ok else "Not available",
            "way": f.get("direction") if ok else None, "detail": f.get("detail") or ""}


def private_view(page: Dict[str, Any], group: Any = None) -> Dict[str, Any]:
    """What a report leaves out, with the server's own labels (the page's code never names any of it). `page` is the uncut page view."""
    rating, review = page.get("rating") or {}, page.get("review") or {}
    items = {(p.get("key"), i.get("metric")): i for p in review.get("parts") or [] for b in BUCKETS for i in p.get(b) or [] if isinstance(i, dict)}
    parts = []
    for part in FACTORS:
        rows = []
        for m in rating.get("metrics") or []:
            if m.get("part") != part or listed(part, m.get("metric")):
                continue
            item = items.get((part, m.get("metric")))
            d = m.get("details") or {}
            note = " ".join(dict.fromkeys(str(x).rstrip(".") + "." for x in ((item or {}).get("summary"), d.get("streakText"), (item or {}).get("comparisonText"), d.get("growthBasis"), d.get("note")) if x))
            rows.append({"label": (item or {}).get("label") or m.get("label"), "value": _value(m, item), "reading": READING_WORD.get(m.get("reading"), "Not scored"),
                         "readingKey": m.get("reading"), "status": STATUS_WORD.get(m.get("status"), m.get("statusLabel") or ""), "statusKey": m.get("status"), "note": note})
        parts.append({"key": part, "rows": rows})
    out: Dict[str, Any] = {"parts": parts, "group": group if isinstance(group, str) and group else None,
                           "figures": [{"label": x.get("label"), "value": x.get("value"), "unit": x.get("unit")}
                                       for x in (page.get("financialHistory") or {}).get("latest") or [] if x.get("key") not in FIGURES],
                           "warnings": [w for w in page.get("warnings") or [] if isinstance(w, str)]}
    tech = page.get("technicalAssessment")
    if isinstance(tech, dict):
        for h in HORIZONS:
            t = tech.get(h)
            if not isinstance(t, dict):
                continue
            rows = [f for f in t.get("factors") or [] if f.get("status") != "disabled"]
            out[h] = {"available": t.get("availableCount"), "required": t.get("requiredCount"),
                      "rows": [_signal_row(f) for f in rows if f.get("key") not in SIGNALS[h]],
                      "settings": [_signal_row(f) for key in SIGNALS[h] for f in rows if f.get("key") == key],
                      "note": t.get("provisionalNote")}
    return out
