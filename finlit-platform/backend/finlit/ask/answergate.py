"""What a member's plan leaves out of an answer, said in one line that names the plan (the coordinator, 27 Dec 2026).

Every figure of a document comes through the website's own routes AS THE MEMBER (ask/gateway.py), so the page's gate (auth/entitlements.redact_section,
learn/access) has already taken out what the plan does not open: a document cannot show it. But a part taken out looks like a part nobody holds,
and "FinLit doesn't hold it" would then be untrue. This module says which parts a type of answer loses, and closes the document with one line.
The line never gives the figure and never says that FinLit has none, and it names a part only where FinLit holds it for that company (held(); the
coordinator, 29 Dec 2026). Pure: tests/test_answer_gate.py.

What is bound to the Gold and Platinum plans and used by an answer (everything else an answer reads is open to all):
  * the P/E at each past year's end (ratios.valuationHistory): valuation, advice;
  * the part of the profit paid out, year by year (ratios.history.dividend_payout): the dividend answer;
  * what the paid sections of FinLit's own industry reports say of a company (learn/access): every answer about a company, as `more`;
  * the paid sections of the reports a sector or market answer is written from."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence

PLANS = "the Gold and Platinum plans"          # auth/entitlements.part_of("gold")
PAST = "past year ends"


def shut(who: Mapping[str, Any]) -> bool:
    """Whether the company page's Gold parts are closed to this member for this company (the showcase company is open to all)."""
    return bool(who.get("shut"))


def held(who: Mapping[str, Any], part: str) -> bool:
    """Whether a part closed by the plan may be promised: the server looked in the stored report and it is there for this company (answersend._kept, in
    who["kept"]). False where it is not, and where that could not be found out. A `who` without that word is taken as the page names it."""
    kept = who.get("kept")
    return kept.get(part) is True if isinstance(kept, dict) else True


def _pe(who: Mapping[str, Any]) -> float:
    r = who.get("ratios")
    v = (((r if isinstance(r, dict) else {}).get("latest") or {}).get("pe") or {}).get("value")
    return float(v) if isinstance(v, (int, float)) else 0.0


def _and(names: Sequence[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def parts(kind: str, who: Sequence[Mapping[str, Any]], dividends: bool = False) -> List[str]:
    """The parts this answer leaves out for the member's plan, as they are named in the line."""
    from . import answerfill as F
    out: List[str] = []
    if len(who) == 1 and shut(who[0]):
        name = F.whose(str(who[0].get("short") or who[0].get("name")))
        if kind in ("valuation", "advice") and _pe(who[0]) > 0 and held(who[0], "pe"):
            out.append(f"{name} P/E at its {PAST}")
        if dividends and held(who[0], "payout"):
            out.append(f"the part of {name} profit paid out in each past year")
    more = list(dict.fromkeys(str(w.get("short") or w.get("name")) for w in who if w.get("more")))          # a company read twice is named once
    if more:
        out.append(f"more on {_and(more)} from FinLit's industry reports")
    return out


_NO_REASON = re.compile(r"(?:;| and| but)? ?FinLit's figures don't show why(?=[.;])|(?<=\.) FinLit's figures don't show why\.")


def unsaid(doc: Optional[Dict[str, Any]], who: Sequence[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """The document without "FinLit's figures don't show why" where another plan's report gives the reason: the line on the plan covers it, and the
    words would be untrue. Among several companies, only in what is told of the one whose reason is held."""
    names = [str(w.get("short") or w.get("name")) for w in who if w.get("reasoned")]
    if not doc or not names:
        return doc
    whole = len(who) == 1

    def cut(text: Any) -> Any:
        return _NO_REASON.sub("", text).replace("..", ".") if isinstance(text, str) else text

    def one(b: Dict[str, Any]) -> Dict[str, Any]:
        b = {**b, **({"text": cut(b["text"])} if "text" in b and (whole or any(n in str(b["text"]) for n in names)) else {})}
        if isinstance(b.get("items"), list):
            b["items"] = [{**i, **{k: cut(i[k]) for k in ("claim", "meaning", "text") if k in i}} if isinstance(i, dict) and (whole or any(n in f"{i.get('claim')} {i.get('meaning')}" for n in names)) else i for i in b["items"]]
        for side in ("left", "right"):
            if isinstance(b.get(side), dict) and isinstance(b[side].get("points"), list):
                b[side] = {**b[side], "points": [cut(p) if whole or any(n in str(p) for n in names) else p for p in b[side]["points"]]}
        return b
    return {**doc, "blocks": [one(b) if isinstance(b, dict) else b for b in doc.get("blocks") or []]}


def payout_shown(doc: Optional[Mapping[str, Any]]) -> bool:
    """Whether the dividend table already gives the part of the profit paid out for every year in it: the line must not name as another plan's what
    stands above it (COM-38, OWN-13, 28 Dec 2026)."""
    rows = [r.get("cells") or {} for b in (doc or {}).get("blocks") or [] if b.get("kind") == "table" and any(c.get("key") == "payout" for c in b.get("columns") or [])
            for r in b.get("rows") or []]
    return bool(rows) and not any("plan" in str((r.get("payout") or {}).get("blank") or "") for r in rows)


def line(named: Sequence[str]) -> Optional[Dict[str, Any]]:
    if not named:
        return None
    text = _and(named)
    return {"kind": "plan", "plan": "gold", "text": f"{text[0].upper()}{text[1:]} {'is' if len(named) == 1 else 'are'} part of {PLANS}."}


def beside(doc: Dict[str, Any], full: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """A market or sector answer beside the one a Gold member gets: the line stands only where theirs says more."""
    from . import answerdoc as D
    if not full or D.to_text(full) == D.to_text(doc):
        return doc
    return closed(doc, ["more from the FinLit reports behind this answer"]) or doc


def closed(doc: Optional[Dict[str, Any]], named: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The document with its line on the plan, before its sources; as it was when nothing is left out."""
    add = line(named)
    if not doc or not add or any(b.get("kind") == "plan" for b in doc.get("blocks") or []):
        return doc
    at = next((n for n, b in enumerate(doc["blocks"]) if b.get("kind") in ("sources", "followups")), len(doc["blocks"]))
    return {**doc, "blocks": [*doc["blocks"][:at], add, *doc["blocks"][at:]]}
