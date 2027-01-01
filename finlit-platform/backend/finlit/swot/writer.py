"""The writer of the portfolio summary (task #551): the model words the points the rules engine picked, and nothing else.

The spec's prompt template is sent word for word (PROMPT below), with its INPUT filled from the computed metrics and the checks that fired. The model
returns JSON: a headline and one sentence per point id. Every sentence then passes the guardrail before it is shown:
  - no advice word (words.ADVICE: buy, sell, exit, switch, hold, add, book profit, recommend, target, best, ...),
  - no number that is not in the metrics or the checks that fired (words.invented),
  - one sentence under 25 words (a bold holding name counts as one word), the holding in bold when the point is about one,
  - a tax point keeps "current rules; confirm with a tax adviser".
A reply with a failing sentence is regenerated once with the problems listed; whatever still fails keeps the engine's own sentence. The ranking and the
choice of points stay the engine's (share affected x severity, at most 3 a quadrant), so the order never depends on the model. Without a model key
(or on any error) the engine's sentences are the summary.

Information only, not investment advice.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from . import words as w

log = logging.getLogger(__name__)

# The spec's "Prompt template" (page 17), word for word; {kind} is MF, equity or combined.
PROMPT = """You are FinLit AI. Write a SWOT summary of the user's {kind} portfolio.

INPUT
- holdings: {holdings}
- metrics: {metrics}
- checks_fired: {checks}
- user_goal: {goal}, risk: {risk}

RULES
1. Use only checks_fired and metrics. Never invent or estimate a number; skip a check whose data is missing.
2. Rank by share_affected x severity; at most 3 points per quadrant; write "Nothing notable" if a quadrant is empty.
3. One sentence per point, under 25 words: holding in bold, the number, the yardstick, the date if not in the footer.
4. Opportunities are things to look into. Never write buy, sell, exit, switch, hold, add, book profit or recommend.
5. Tax points say "current rules; confirm with a tax adviser".
6. If user_goal is not given, say the view assumes a 5+ year horizon.

OUTPUT
Headline (1 sentence) / Snapshot line / Strengths / Weaknesses / Opportunities / Threats / Worth reviewing first (2 items, each with its FinLit page) / Data dates / "General information, not investment advice."
"""

# FinLit's own frame around the template: the app already ranked the points and writes the snapshot, dates and disclaimer, so the model returns only
# the wording, as JSON the app can check line by line.
FORMAT = """
FORMAT FOR THIS APP
The app has already ranked checks_fired and chosen the points to show (the "show" list, in order, per quadrant), and it writes the snapshot line, the
data dates and the disclaimer itself. Return only JSON, no other text:
{{"headline": "<one sentence: the portfolio's main trait and its biggest issue>", "points": {{"<id>": "<one sentence>", ...}}}}
with one sentence for every id in "show". Write each holding name exactly as given, in **bold**. Write numbers exactly as they appear in the input
(the same rounding, rupees as written, e.g. "₹1.6 lakh"). Avoid the words should, best, target, reduce, avoid and add. Plain words; explain a term
the first time (for example overlap, XIRR, expense ratio).
"""

KIND_WORD = {"mf": "MF", "eq": "equity", "combined": "combined", "etf": "ETF"}
MAX_WORDS = 25
TAX_NOTE = "current rules; confirm with a tax adviser"

Call = Callable[[str, str], Awaitable[str]]


def _slim_metric(m: Dict[str, Any]) -> Dict[str, Any]:
    out = {"label": m["label"], "unit": m["unit"], "asOf": m.get("asOf")}
    if m["scope"] == "portfolio":
        out["value"] = m.get("value")
        if m.get("extra"):
            out["words"] = m["extra"]
    else:
        out["items"] = [{"name": i["name"], "value": i["value"], **({"words": i["extra"]} if i.get("extra") else {})} for i in (m.get("items") or [])[:8]]
    if m.get("value") is None and m["scope"] == "portfolio":
        out["missing"] = m.get("why")
    return out


def payload(kind: str, summary: Dict[str, Any], metrics: Dict[str, Any], holdings: List[Dict[str, Any]], goal: Dict[str, Any]) -> Dict[str, Any]:
    """What the model sees, and also the numbers a sentence may use (the invented-number guard reads the same payload)."""
    fired = [{"id": p["id"], "quadrant": p["quadrant"], "focus": p["focus"], "holding": p.get("holding"), "value": p["valueText"], "yardstick": p["yard"],
              "share_affected": p["share"], "severity": p["severity"], "tax": p["tax"], "date": p.get("asOf"), "app_sentence": p["text"]}
             for q in "SWOT" for p in summary["points"][q]]
    show = {q: [p["id"] for p in summary["points"][q]] for q in "SWOT"}
    return {"holdings": holdings, "metrics": {k: _slim_metric(v) for k, v in metrics.items() if not k.startswith("_") and isinstance(v, dict) and "scope" in v},
            "checks_fired": fired, "show": show, "goal": goal}


def prompt(kind: str, pl: Dict[str, Any]) -> Tuple[str, str]:
    g = pl["goal"] or {}
    system = PROMPT.format(kind=KIND_WORD[kind], holdings=json.dumps(pl["holdings"], ensure_ascii=False, default=str),
                           metrics=json.dumps(pl["metrics"], ensure_ascii=False, default=str),
                           checks=json.dumps(pl["checks_fired"], ensure_ascii=False, default=str),
                           goal=f"{g['years']} years" if g.get("years") is not None else "not given", risk=g.get("risk") or "not given") + FORMAT
    user = "show: " + json.dumps(pl["show"]) + "\nWrite the JSON now."
    return system, user


def check_sentence(text: str, point: Optional[Dict[str, Any]], ok: set) -> List[str]:
    """The problems of one sentence; an empty list means it may be shown."""
    probs = []
    if not text or not isinstance(text, str):
        return ["empty"]
    bad = w.advice_words(text)
    if bad:
        probs.append("advice words: " + ", ".join(bad))
    inv = w.invented(text, ok)
    if inv:
        probs.append("numbers not in the input: " + ", ".join(inv))
    if point is not None:
        n = _words(text)
        if n >= MAX_WORDS + (3 if point.get("tax") else 0):
            probs.append(f"{n} words (limit {MAX_WORDS})")
        if point.get("holding") and "**" not in text:
            probs.append("holding not in bold")
        if point.get("tax") and TAX_NOTE not in text:
            probs.append("tax caveat missing")
    if re.sub(r"\*\*[^*]+\*\*", "X", text).count(". ") > 0:
        probs.append("more than one sentence")
    return probs


def _words(text: str) -> int:
    t = re.sub(r"\*\*[^*]+\*\*", "X", text)
    t = t.replace(f"({TAX_NOTE})", "")
    return len(t.split())


def _parse(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("points"), dict) else None


async def reword(call: Optional[Call], kind: str, summary: Dict[str, Any], metrics: Dict[str, Any], holdings: List[Dict[str, Any]],
                 goal: Dict[str, Any]) -> Dict[str, Any]:
    """Returns {"wording": "model" | "rules", "headline": str, "texts": {id: text}, "rejected": [{id, problems}]}. Never raises."""
    base = {"wording": "rules", "headline": summary["headline"], "texts": {p["id"]: p["text"] for q in "SWOT" for p in summary["points"][q]}, "rejected": []}
    if call is None or not base["texts"]:
        return base
    pl = payload(kind, summary, metrics, holdings, goal)
    ok = w.allowed_numbers(pl)
    points = {p["id"]: p for q in "SWOT" for p in summary["points"][q]}
    system, user = prompt(kind, pl)
    best: Dict[str, str] = {}
    head: Optional[str] = None
    rejected: Dict[str, List[str]] = {}
    for attempt in range(2):
        try:
            raw = await call(system, user)
        except Exception as e:   # the summary is complete without the model
            log.warning("swot writer: model call failed: %s", e)
            break
        d = _parse(raw)
        if not d:
            rejected["_reply"] = ["the reply was not the JSON asked for"]
            user = user + "\nYour last reply was not valid JSON. Return only the JSON object."
            continue
        rejected = {}
        for pid, p in points.items():
            if pid in best:
                continue
            t = (d["points"].get(pid) or "").strip()
            probs = check_sentence(t, p, ok)
            if probs:
                rejected[pid] = probs
            else:
                best[pid] = t
        h = (d.get("headline") or "").strip()
        hp = check_sentence(h, None, ok) if h else ["empty"]
        if h and not hp and _words(h) <= 35:
            head = head or h
        elif head is None:
            rejected["_headline"] = hp or ["too long"]
        if not rejected:
            break
        user = (user + "\nThese sentences broke the rules; write them again, keeping every other rule: "
                + json.dumps({k: v for k, v in rejected.items()}, ensure_ascii=False))
    if not best and head is None:
        return {**base, "rejected": [{"id": k, "problems": v} for k, v in rejected.items()]}
    texts = {pid: best.get(pid, base["texts"][pid]) for pid in base["texts"]}
    return {"wording": "model", "headline": head or base["headline"], "texts": texts, "rejected": [{"id": k, "problems": v} for k, v in rejected.items()]}


def apply(summary: Dict[str, Any], worded: Dict[str, Any]) -> Dict[str, Any]:
    """Put the checked sentences into the summary (review items reuse their point's sentence)."""
    out = dict(summary)
    out["points"] = {q: [{**p, "text": worded["texts"].get(p["id"], p["text"])} for p in summary["points"][q]] for q in "SWOT"}
    out["review"] = [{**r, "text": worded["texts"].get(r["id"], r["text"])} for r in summary["review"]]
    out["headline"] = worded["headline"]
    out["wording"] = worded["wording"]
    return out
