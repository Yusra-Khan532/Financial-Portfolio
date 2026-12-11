"""Global Desk Part 20 (task #649, docs/WORLD.md D122): pre-answered story questions, for every plan.

D4: "pre-answered story questions for every plan, free-text questions within the FinLit AI allowances". Each story on the desk gets up to five
questions whose answers are put together here, by rules, from what the desk already holds for that story: its outlets and times, the drivers it
was matched to and why, the channel rules that reach Indian sectors (Part 9/10's card), and Part 15's evidenced card where one was made (as the
reader's plan shows it). No AI writes them and nothing is counted: they answer at once in the FinLit AI panel, the same for a visitor and a
Platinum member, each with the desk page it came from. Every line passes the desk's wording checker (profile "desk") when it is built; a line
that does not is left out (never shown), so a stored headline or rule can never carry advice into an answer.

The route is GET /api/world/stories/{id}/questions (world/questions_api.py)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import wording as W

TITLE = "Questions about this story"
NOTE = "Answered at once from the desk's own data for this story (no AI, not counted in your FinLit AI questions)."
Q_REACH = "How does this story reach India?"
Q_SECTORS = "Which Indian sectors does it touch, and through which channel?"
Q_WHO = "Who reported it, and when?"
Q_EVIDENCE = "What is the evidence behind the impact card?"
Q_DRIVER = "What is the world driver behind it?"
MAX_LINES = 6


def _ok(line: Optional[str]) -> Optional[str]:
    """A line that only describes, or None (left out)."""
    if not line or not isinstance(line, str):
        return None
    line = " ".join(line.split())
    return line if not W.check(line, "desk") and not W.label_problems(line) else None


def _join(lines: List[Optional[str]]) -> str:
    kept = [x for x in (_ok(x) for x in lines) if x]
    return "\n".join(kept[:MAX_LINES])


def _story_link(sid: Any) -> Dict[str, str]:
    return {"to": f"/world/story/{sid}", "label": "Open the story on the Global Desk"}


def reach(impact: Dict[str, Any], sid: Any) -> Optional[Dict[str, Any]]:
    state = (impact or {}).get("state")
    if state == "pending":
        a = "FinLit has not matched this story to a world driver yet; the card fills in once the tagger has read it."
    elif state != "linked" or not impact.get("drivers"):
        nl = impact.get("noLink") or {}
        a = _join([nl.get("title") or "FinLit found no world driver for this story.", nl.get("why")]) or "FinLit found no world driver for this story."
    else:
        lines: List[Optional[str]] = []
        for d in impact["drivers"][:3]:
            chans = [c.get("name") for c in d.get("channels") or [] if c.get("name")]
            lines.append(f"{d.get('name')}: {d.get('matchLabel') or 'matched'}" + (f", through {', '.join(chans[:3])}." if chans else "."))
            lines.append(d.get("moveLine") and f"{d['moveLine']}, the channel rules below describe what tends to follow; a fall tends to work the other way.")
        lines.append("Exposure, not a forecast: it says how the event reaches India, not which way any price goes.")
        a = _join(lines)
    return {"id": "reach", "q": Q_REACH, "a": a, "cite": _story_link(sid)} if a else None


def sectors(impact: Dict[str, Any], sid: Any) -> Optional[Dict[str, Any]]:
    lines: List[Optional[str]] = []
    for d in (impact or {}).get("drivers") or []:
        for ch in d.get("channels") or []:
            for r in ch.get("rules") or []:
                lines.append(r.get("line") or f"{r.get('name')}: {r.get('effectLabel')} through {ch.get('name')} ({r.get('strengthLabel')}).")
    if not lines:
        return None
    a = _join(lines)
    if not a:
        return None
    return {"id": "sectors", "q": Q_SECTORS, "a": a + "\nIn the order of FinLit's driver library, not by any figure.",
            "cite": {"to": "/world/sectors", "label": "Sector heat from world events"} if lines else _story_link(sid)}


def who(story: Dict[str, Any], sid: Any) -> Optional[Dict[str, Any]]:
    lead = story.get("lead") or {}
    lines = [story.get("outletsText") and f"{story['outletsText']}.",
             lead.get("outlet") and f"Led by {lead['outlet']}" + (f" ({lead.get('kindLabel')})" if lead.get("kindLabel") else "") + ".",
             story.get("official") and story.get("officialSource") and f"Official release from {story['officialSource']}.",
             story.get("hiddenText")]
    a = _join(lines)
    return {"id": "who", "q": Q_WHO, "a": a, "cite": _story_link(sid)} if a else None


def evidence(impact: Dict[str, Any], sid: Any) -> Optional[Dict[str, Any]]:
    v2 = (impact or {}).get("v2")
    if isinstance(v2, dict) and v2.get("state") == "card":
        ev = v2.get("event") or {}
        lines: List[Optional[str]] = [ev.get("name") and f"Event type: {ev['name']}.",
                                      v2.get("tierLabel") and f"Confidence: {v2['tierLabel']}."]
        lines += [c for c in (v2.get("criteria") or [])[:2]]
        lines += [e.get("line") for e in (v2.get("evidence") or [])[:3]]
        lock = (v2.get("locked") or {}).get("evidence")
        if lock and lock.get("plans"):
            lines.append(f"The full evidence list is part of {lock['plans']}.")
        a = _join(lines)
        label = W.fixed_label(v2.get("label")) or W.LABEL_AI_NOT_REVIEWED
        return {"id": "evidence", "q": Q_EVIDENCE, "a": a, "label": label, "cite": _story_link(sid)} if a else None
    because = [b.get("line") for d in (impact or {}).get("drivers") or [] for b in d.get("because") or []]
    if not because:
        return None
    a = _join(["The card is rule-based: FinLit's channel rules, applied to how the story was matched.", *because])
    return {"id": "evidence", "q": Q_EVIDENCE, "a": a, "cite": _story_link(sid)} if a else None


def driver(impact: Dict[str, Any], sid: Any) -> Optional[Dict[str, Any]]:
    ds = (impact or {}).get("drivers") or []
    if not ds:
        return None
    d = ds[0]
    a = _join([f"{d.get('name')} ({d.get('familyLabel')})." if d.get("familyLabel") else f"{d.get('name')}.", d.get("moveLine") and f"{d['moveLine']}: "
               "the driver library lists every channel rule for it, with its sources."])
    code = d.get("code")
    return {"id": "driver", "q": Q_DRIVER, "a": a,
            "cite": {"to": d.get("href") or f"/world/drivers/{code}", "label": f"Open {d.get('name')} in the driver library"}} if a and code else None


def build(story: Dict[str, Any], impact: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The story's pre-answered questions: [{id, q, a, cite, label?}], in a fixed order (how it reaches India first)."""
    sid = story.get("id")
    impact = impact or {}
    qs = [x for x in (reach(impact, sid), sectors(impact, sid), driver(impact, sid), evidence(impact, sid), who(story, sid)) if x]
    return {"storyId": sid, "title": TITLE, "story": story.get("title"), "note": NOTE, "questions": qs, "disclaimer": W.DISCLAIMER}
