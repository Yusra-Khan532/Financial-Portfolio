"""The FinLit Prism AI summary without an outside model (FinLit AI plan F3, docs/finlit-ai/NO-API.md row 2: "template over the computed scores and
their reasons"). The summary at the top of the Prism card (task #228, the stance of task #404) is written by a model from the card's own figures;
this writes the same 3-4 sentence stance from the same card by rules, with the phrases the method already uses for each part
(ask/prism_meaning.PARTS: what a high, middling or low Fundamental, Quality, Valuation and Risk score means) and the two price trends:

  1. the business (Growth & Profitability, Quality), 2. the share price against earnings (Valuation), 3. how the share has traded (Safety index, and
  whether the recent and the longer trends agree), 4. what the parts mean together, said plainly where they pull apart.

No score, no band word, no list, no advice: the text passes service.stance_problems, the same rule the model's summary must pass, or it is not
given. A card with no overall rating says so in one sentence and describes only the parts that exist.

summary(card) -> str | None. Used by POST /api/ask (kind "summary") when no model can write it (no key at all), and by FinLit AI's fallback ladder
(task #771, B7)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from .prism_meaning import PARTS, _num, _tone, band

LABEL = "Written from the FinLit Prism card by FinLit's rules, no AI model"
ENGINE = "local"


def _part(card: Dict[str, Any], key: str) -> Optional[str]:
    """'high', 'mid' or 'low' for a part with a score; None without one."""
    parts = card.get("parts") if isinstance(card.get("parts"), dict) else {}
    w = band(_num(parts.get(key)))
    return _tone(w) if w else None


def _trend(card: Dict[str, Any], key: str) -> Optional[str]:
    tech = card.get("technical") if isinstance(card.get("technical"), dict) else {}
    h = tech.get(key) if isinstance(tech.get(key), dict) else None
    v = _num((h or {}).get("score"))
    if v is None:
        return None
    return "up" if v >= 20 else "down" if v <= -20 else "flat"


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def summary(card: Any) -> Optional[str]:
    """The 3-4 sentence stance the card leads to, or None when there is no card or the text would not pass the stance rule. Pure: tested."""
    from .service import stance_problems
    if not isinstance(card, dict) or card.get("unavailable"):
        return None
    rated = str(card.get("status") or "").upper() != "NOT RATED" and _num(card.get("score")) is not None and str(card.get("label") or "")
    f, q, v, r = (_part(card, k) for k in ("fundamental", "quality", "valuation", "risk"))
    out = [] if rated else ["Too little data is available for an overall reading, so this describes only the parts FinLit Prism could measure."]
    if f and q:
        joint = "and" if f == q else "while"
        out.append(f"On the business side, {PARTS['fundamental'][f]}, {joint} {PARTS['quality'][q]}.")
    elif f or q:
        key, tone = ("fundamental", f) if f else ("quality", q)
        out.append(f"On the business side, {PARTS[key][tone]}.")
    if v:
        out.append(f"On price, {PARTS['valuation'][v]}.")
    st, lt = _trend(card, "shortTerm"), _trend(card, "longTerm")
    trading = f"In the market, {PARTS['risk'][r]}" if r else ""
    if st and lt:
        agree = ("the recent and the longer price trends both point up" if st == lt == "up" else
                 "the recent and the longer price trends both point down" if st == lt == "down" else
                 "the recent and the longer price trends are both flat" if st == lt == "flat" else
                 "the recent and the longer price trends point different ways")
        trading = f"{trading}, and {agree}" if trading else _cap(agree)
    if trading:
        out.append(trading + ".")
    biz = {f, q} - {None}
    if rated and biz and v and len(out) < 4:
        good_biz, low_biz = biz == {"high"}, biz <= {"low", "mid"} and "low" in biz
        if good_biz and v == "low":
            out.append("Taken together, it is a sound business on a share price that already asks a lot of it.")
        elif low_biz and v == "high":
            out.append("Taken together, the share price asks little of a business whose results have been uneven.")
        elif good_biz and v == "high":
            out.append("Taken together, both the business and its price against earnings read well on Prism Fundamental's measures.")
        elif low_biz and v == "low":
            out.append("Taken together, neither the business nor its price against earnings reads well on Prism Fundamental's measures.")
        else:
            out.append("Taken together, the parts pull in different directions, so no single part tells the whole story.")
    if len(out) < 2:
        return None
    text = " ".join(out[:4])
    return None if stance_problems(text) else text
