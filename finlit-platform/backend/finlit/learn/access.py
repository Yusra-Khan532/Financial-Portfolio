"""What the server sends for one doc to one member (spec section 9; the pack's reference/access.py, ported with the same rules).

Paid text never leaves the server for a plan that cannot open it; a blur in the browser is not enough. A locked section is sent as a stub: its
number, title, one-line answer and the plan that opens it. Platinum blocks inside a Gold section are stubbed for Gold the same way.

Plans come only from the landing page's plan list (frontend/src/landing/goliveData.js, PLANS; the server's twin is auth/entitlements.py
PLAN_KEYS). The spec's Free / Gold / Platinum map onto them like this (decision of 11 Dec open item 1: Gold and up opens the detail):
    signed out                                         -> 'out'   the free sections; "For you" asks to sign in
    Free, Mutual Fund + ETF, Equity Portfolio, Combined -> 'free'  the free sections (the one-area plans do not include the docs' detail)
    Gold                                               -> 'gold'  every section; Platinum blocks stubbed
    Platinum (and an administrator, unless previewing a plan) -> 'plat'  everything
FinLit AI (the Ask buttons, "comes with paid plans" on the others) follows goliveData's FinLit AI row: Combined, Gold and Platinum have it
(60, 500 and 1000 questions a month); Free, Mutual Fund + ETF and Equity Portfolio do not. It may read only the sections the plan opens.
"""
from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Optional

from ..auth.entitlements import sees_all

RANK = {"out": 0, "free": 1, "gold": 2, "plat": 3}
NEED = {"free": 0, "paid": 2, "gold": 2, "plat": 3}
PLAN_NAME = {2: "Gold", 3: "Platinum"}
NO_AI_SECTIONS = {"faq", "src", "gloss", "meth"}
DOC_PLAN = {"free": "free", "mfetf": "free", "equity": "free", "combined": "free", "gold": "gold", "platinum": "plat"}
AI_PLANS = ("combined", "gold", "platinum")       # goliveData PLANS: the FinLit AI row's paid cells


def doc_plan(ctx: Any) -> str:
    """The doc access level of a request's member ('out', 'free', 'gold', 'plat')."""
    if ctx is None or not getattr(ctx, "user_id", None):
        return "out"
    if sees_all(ctx):
        return "plat"
    return DOC_PLAN.get(str(getattr(ctx, "plan_key", "") or "free"), "free")


def is_admin(ctx: Any) -> bool:
    """An administrator (not previewing a plan with "view as"): the only reader who receives a held section, tagged "Held" (rework point 2)."""
    return bool(ctx is not None and getattr(ctx, "user_id", None) and sees_all(ctx))


def ai_on(ctx: Any) -> bool:
    if ctx is None or not getattr(ctx, "user_id", None):
        return False
    return sees_all(ctx) or str(getattr(ctx, "plan_key", "") or "") in AI_PLANS


def signin_lead(doc: Dict[str, Any]) -> str:
    level = "sub-industry" if "Sub-industry" in (doc.get("eb") or "") else "industry"
    return f"Sign in to see your holdings, watchlist and funds in this {level}, with alerts when it changes."


def payload(doc: Dict[str, Any], plan: str, last_visit: Optional[str] = None, ai: Optional[bool] = None, admin: bool = False) -> Dict[str, Any]:
    """The JSON the page (and FinLit AI for this member) may receive. `ai`: whether this member has FinLit AI (default: Gold and up).

    A held section (an error-level check holds it, spec 11) is not sent to a member at all: no title, no place in the section bar, no number, nothing
    FinLit AI can read (rework point 2). An administrator (`admin`) receives it in full, marked held, so the page can tag it "Held" for review; a held
    Platinum block likewise. Sections are numbered among those sent."""
    r = RANK[plan]
    ai = (r >= 2) if ai is None else ai
    out = {k: doc.get(k) for k in ("doc_id", "title", "eb", "sub", "meta", "bc", "type")}
    out.update({"plan": plan, "ai_on": bool(ai), "last_visit": last_visit, "sections": []})
    i = 0
    for s in doc["sections"]:
        if s.get("held") and not admin:
            continue
        i += 1
        need = NEED[s["access"]]
        lead = signin_lead(doc) if (s["key"] == "you" and plan == "out") else s.get("lead") or ""
        base = {"no": i, "key": s["key"], "title": s["title"], "short": s.get("short"), "access": s["access"], "lead": lead,
                "lenses": list(s.get("lenses") or [])}       # the Full report's "Read as" readers (T1-D): tags only, no text
        if s.get("writing"):
            out["sections"].append(dict(base, lead="", locked=r < need, writing=True, **({"opens_on": PLAN_NAME[need]} if r < need else {})))
            continue
        if s.get("held"):
            # only an administrator gets here: the whole section, for review, never offered to FinLit AI
            sec = dict(base, locked=False, held=True, body_html=s.get("body_html", ""), ask=False, blocks=copy.deepcopy(s.get("blocks") or []))
            for k in ("live", "rows"):
                if k in s:
                    sec[k] = copy.deepcopy(s[k])
            out["sections"].append(sec)
            continue
        if r >= need:
            sec = dict(base, locked=False, body_html=s.get("body_html", ""), ask=bool(ai) and s["key"] not in NO_AI_SECTIONS)
            blocks = []
            for b in s.get("blocks", []) or []:
                if b.get("held"):
                    if admin:
                        blocks.append(dict(copy.deepcopy(b), held=True))
                elif r >= NEED[b["access"]]:
                    blocks.append(copy.deepcopy(b))
                else:
                    blocks.append({"id": b["id"], "title": b["title"], "access": b["access"], "locked": True, "opens_on": PLAN_NAME[NEED[b["access"]]]})
            sec["blocks"] = blocks
            for k in ("live", "rows"):
                if k in s:
                    sec[k] = copy.deepcopy(s[k])
            out["sections"].append(sec)
        else:
            out["sections"].append(dict(base, locked=True, opens_on=PLAN_NAME[need]))
    return out


def _strings(x: Any):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def _plain(h: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", h or "").split())


def leaked(doc: Dict[str, Any], sent: Dict[str, Any], probe: int = 48) -> List[tuple]:
    """Text that reached a payload it should not: a paid body for a plan below Gold, Platinum block content for Gold, or the body of a held
    section for anyone. Returns the list of leaks (empty = good). The reference's rule, plus held sections."""
    text = " ".join(_plain(t) for t in _strings(sent))
    r = RANK[sent["plan"]]
    # words this plan may receive anyway: a sentence a paid section shares with an open section (the pack's Method repeats the Quarter in numbers'
    # coverage line, task #723) is not a leak
    opened = " ".join([_plain(s.get("body_html") or "") for s in doc["sections"] if r >= NEED[s["access"]] and not s.get("held")]
                      + [_plain(s.get("lead") or "") + " " + (s.get("title") or "") for s in doc["sections"] if not s.get("held")])   # stubs carry these
    leaks: List[tuple] = []
    for s in doc["sections"]:
        if r < NEED[s["access"]] or s.get("held"):
            plain = _plain(s.get("body_html") or "")
            for j in range(0, max(0, len(plain) - probe), 400):
                frag = plain[j:j + probe]
                if len(frag) == probe and frag in text and frag not in (s.get("lead") or "") and frag not in opened:
                    leaks.append((s["key"], frag))
                    break
        for b in s.get("blocks", []) or []:
            bp = _plain(re.sub(r'<div class="kd-bh">[\s\S]*?</div>', "", b.get("html") or ""))
            if (r < NEED[b["access"]] or s.get("held") or b.get("held")) and len(bp) >= probe and bp[:probe] in text:
                leaks.append((s["key"] + "/" + b["id"], bp[:probe]))
    return leaks
