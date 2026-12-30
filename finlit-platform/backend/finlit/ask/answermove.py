"""Fills the answer document for "why did this share move" (ANSWER-PRESENTATION.md, section 4): how far it moved and over which closes, what the
Nifty 50 did over the same sessions, its largest day, and what the company filed in that time, each beside the move of its own session.

Nobody files why people bought or sold, so no line here gives a cause: a filing and a move on one day are set side by side and the answer says
that is all it is. A question that has the direction wrong is told so.

Pure: tested (tests/test_answer_move.py)."""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from .answerplan import BLOCKS

_NUM = {"one": 1, "two": 2, "three": 3, "six": 6, "nine": 9, "twelve": 12}
_MONTHS = re.compile(r"\b(?:last|past|previous) (?:(\d{1,2}|one|two|three|six|nine|twelve) )?(month|quarter|year)s?\b|\b(1|one) year\b", re.I)
_FELL = re.compile(r"\b(?:fall\w*|fell|drop\w*|down|crash\w*|declin\w*|slid\w*|los(?:e|t|ing)|gira|neeche)\b", re.I)
_ROSE = re.compile(r"\b(?:rise|rose|rising|up|jump\w*|rall\w*|surg\w*|gain\w*|badha|upar)\b", re.I)
# filings that can bear on a price; the routine ones (trading window, newspaper copy, certificates, meetings with analysts) are left out
_MATTERS = re.compile(r"\b(?:results?|financial|dividend|acqui\w+|credit rating|orders?|contracts?|resignation|appointment|change in (?:director|management|auditor)\w*|"
                      r"press release|fund rais\w+|buy ?back|bonus|split|scheme|amalgamation|merger|demerger|litigation|penalty|action|outcome of board|default)\b", re.I)
_REWRITES = re.compile(r"split|bonus|demerger|rights|consolidation", re.I)
CLOSE_OF_DAY = "15:30"                     # a filing after the close bears on the next session
MOST_POINTS_DRAWN = 60
STALE_DAYS = 7                             # longer than any run of market holidays: an older last close is a store that stopped, not the newest price


def asked_span(question: str) -> Tuple[str, int]:
    """("sessions", n) or ("months", n): the time a question names; a month when it names none. Pure."""
    q = question or ""
    if re.search(r"\b(?:today|aaj|yesterday|kal)\b", q, re.I):
        return "sessions", 1
    if re.search(r"\bweek\b", q, re.I):
        return "sessions", 5
    m = _MONTHS.search(q)
    if not m:
        return "months", 1
    n = _NUM.get((m.group(1) or m.group(3) or "1").lower()) or int(m.group(1) or 1)
    return "months", min(12, n * {"month": 1, "quarter": 3, "year": 12}[(m.group(2) or "year").lower()])


def _closes(series: Any) -> List[Tuple[str, float]]:
    s = (series or {}).get("series") or {} if isinstance(series, dict) else {}
    return [(str(t)[:10], float(c)) for t, c in zip(s.get("t") or [], s.get("c") or []) if isinstance(c, (int, float)) and c > 0 and D.day(t)]


def _levels(hist: Any) -> Dict[str, float]:
    return {str(r["d"])[:10]: float(r["c"]) for r in ((hist or {}).get("rows") or [] if isinstance(hist, dict) else [])
            if isinstance(r, dict) and r.get("d") and isinstance(r.get("c"), (int, float)) and r["c"] > 0}


def _start(rows: Sequence[Tuple[str, float]], kind: str, n: int) -> Optional[int]:
    """The position of the close the move is measured from; None when the prices held do not reach back that far."""
    if kind == "sessions":
        return len(rows) - 1 - n if len(rows) > n else None
    end = date.fromisoformat(rows[-1][0])
    back = end.year * 12 + end.month - 1 - n
    day = min(end.day, 28)
    cut = date(back // 12, back % 12 + 1, day).isoformat()
    at = [i for i, (d, _) in enumerate(rows) if d <= cut]
    return at[-1] if at else 0 if date.fromisoformat(rows[0][0]) - date.fromisoformat(cut) <= timedelta(days=7) and len(rows) > 2 else None


def _filed(events: Any, rows: Sequence[Tuple[str, float]], a: int) -> List[Dict[str, Any]]:
    """What was filed that can bear on a price, each with the session it could first be traded on, inside the period."""
    out, seen = [], set()
    for f in (events or {}).get("announcements") or [] if isinstance(events, dict) else []:
        cat, day = " ".join(str(f.get("category") or "").split()), str(f.get("date") or "")[:10]
        if not D.day(day) or not _MATTERS.search(cat) or not str(f.get("link") or "").startswith("https://") or (day, cat) in seen:
            continue
        late = str(f.get("time") or "") > CLOSE_OF_DAY
        i = next((k for k, (d, _) in enumerate(rows) if (d > day if late else d >= day)), None)
        if i is not None and i > a:
            seen.add((day, cat))
            out.append({"day": day, "what": cat, "link": f["link"], "at": i})
    return out


@D.finished
def move(sym: str, name: str, prices: Any, index: Any = None, events: Any = None, question: str = "", today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The document for one share's move, or None when its prices do not cover the time asked or, with `today` given, ended more than a week before it, or when a split, bonus or demerger falls inside it
    (the closes on its two sides are not like for like)."""
    kind, n = asked_span(question)
    rows = _closes(prices)
    if isinstance(prices, dict) and prices.get("provisionalLastBar") and not (kind == "sessions" and n == 1):
        rows = rows[:-1]                     # the day's trading is not final
    if re.search(r"\b(?:yesterday|kal)\b", question or "", re.I) and isinstance(prices, dict) and prices.get("provisionalLastBar"):
        rows = rows[:-1]
    if today and rows and (today - date.fromisoformat(rows[-1][0])).days > STALE_DAYS:
        return None
    a = _start(rows, kind, n) if len(rows) > 2 else None
    if a is None:
        return None
    b = len(rows) - 1
    acts = (events or {}).get("actions") or [] if isinstance(events, dict) else []
    if any(_REWRITES.search(str(x.get("type") or "")) and rows[a][0] <= str(x.get("date") or "")[:10] <= rows[b][0] for x in acts if isinstance(x, dict)):
        return None
    level = _levels(index)
    both = rows[a][0] in level and rows[b][0] in level
    d = F._Doc(sym)
    src = d.source(f"FinLit daily closing prices, {name}", link=f"/stocks/{sym}")
    nsrc = d.source("FinLit index history, Nifty 50", link="/indices") if both else ""
    span = f"{D.day(rows[a][0])} to {D.day(rows[b][0])}"

    def pair(key: str, was: float, now: float, d0: str, d1: str, unit: str, s: str) -> float:
        """Two closes, their change and its size as cells; the change in percent."""
        d.put(f"{key}.then", D.cell(was, unit, D.day(d0), s))
        d.put(f"{key}.now", D.cell(now, unit, D.day(d1), s))
        chg = D.derive("growth", "the change in percent", [f"{key}.now", f"{key}.then"], d.cells, "pct", f"{D.day(d0)} to {D.day(d1)}", signed=True)
        d.put(f"{key}.chg", chg)
        d.put(f"{key}.by", D.derive("size", "the size of the change", [f"{key}.chg"], d.cells, "pct", chg["period"]))
        return chg["value"]

    def said(key: str, v: float) -> str:
        return f"{F._moved(v)} {{{key}.by}}" if v else "did not change"
    p = pair("px", rows[a][1], rows[b][1], rows[a][0], rows[b][0], "inr", src)
    m = pair("nx", level[rows[a][0]], level[rows[b][0]], rows[a][0], rows[b][0], "count", nsrc) if both else None
    # ---- the verdict
    when = (f"on {D.day(rows[b][0])}" if kind == "sessions" and n == 1 else f"in the week to {D.day(rows[b][0])}" if kind == "sessions" else
            f"in the {'month' if n == 1 else 'year' if n == 12 else F.NUMBERS[n] + ' months'} to {D.day(rows[b][0])}")
    fell, rose = bool(_FELL.search(question)), bool(_ROSE.search(question))
    wrong = (p > 0 and fell and not rose) or (p < 0 and rose and not fell)
    lead = f"{F.whose(name)} share price did not {'fall' if p > 0 else 'rise'} {when}: it {said('px', p)}" if wrong else f"{F.whose(name)} share price {said('px', p)} {when}"
    verdict = lead + (f", while the Nifty 50 {said('nx', m)}" if m is not None else "") + ". No filing says why people bought or sold; what FinLit holds from that time is below."
    # ---- the largest day
    steps = [(rows[i][1] / rows[i - 1][1] - 1, i) for i in range(a + 1, b + 1)]
    points: List[Dict[str, Any]] = []
    if len(steps) > 1:
        same = [s for s in steps if (s[0] < 0) == (p < 0)] or steps
        _, i = max(same, key=lambda s: abs(s[0]))
        v = pair("day", rows[i - 1][1], rows[i][1], rows[i - 1][0], rows[i][0], "inr", src)
        mean = ""
        if both and rows[i][0] in level and rows[i - 1][0] in level:
            w = pair("nday", level[rows[i - 1][0]], level[rows[i][0]], rows[i - 1][0], rows[i][0], "count", nsrc)
            mean = f"The Nifty 50 {said('nday', w)} that day."
        points.append({"claim": f"The largest one-day {'fall' if v < 0 else 'rise'} was {{day.by}}, on {D.day(rows[i][0])}.", **({"meaning": mean} if mean else {})})
    if m is not None and p != m:
        gap = D.derive("difference", "the share's change less the Nifty 50's", ["px.chg", "nx.chg"], d.cells, "pp", span, signed=True)
        d.put("gap.chg", gap)
        d.put("gap.by", D.derive("size", "the size of the difference", ["gap.chg"], d.cells, "pp", span))
        alike = (p < 0) == (m < 0)
        claim = (f"It {'fell' if p < 0 else 'rose'} {'more' if abs(p) > abs(m) else 'less'} than the market." if alike else "It moved against the market.")
        points.insert(0, {"claim": claim, "meaning": "The difference over the same sessions was {gap.by}."})
    if len(steps) >= 5:
        down = sum(s < 0 for s, _ in steps)
        k = down if p < 0 else sum(s > 0 for s, _ in steps)
        d.put("n.days", D.cell(k, "count", span, src))
        d.put("n.all", D.cell(len(steps), "count", span, src))
        points.append({"claim": f"It {'fell' if p < 0 else 'rose'} on {{n.days}} of the {{n.all}} trading days."})
    year = rows[max(0, b - 250):]
    top = max(year, key=lambda r: r[1])
    held_year = date.fromisoformat(rows[b][0]) - date.fromisoformat(rows[0][0]) >= timedelta(days=350)
    if held_year and top[1] > rows[b][1]:
        pair("top", top[1], rows[b][1], top[0], rows[b][0], "inr", src)
        points.append({"claim": "It is {top.by} below its highest close of the past year.", "meaning": f"That close was {{top.then}}, on {D.day(top[0])}."})
    # ---- what was filed
    filed = _filed(events, rows, a)
    filed = sorted(sorted(filed, key=lambda f: -abs(rows[f["at"]][1] / rows[f["at"] - 1][1] - 1))[:6], key=lambda f: f["day"])
    items = []
    for j, f in enumerate(filed):
        i = f["at"]
        v = pair(f"f{j + 1}", rows[i - 1][1], rows[i][1], rows[i - 1][0], rows[i][0], "inr", src)
        items.append({"date": f["day"], "what": f["what"], "why": f"The share {said(f'f{j + 1}', v)} on {D.day(rows[i][0])}, the first session after it was filed." if rows[i][0] != f["day"] else
                      f"The share {said(f'f{j + 1}', v)} that day.", "source": d.source(f"{f['what']}, filed with the exchange", date=f["day"], link=f["link"])})
    blocks: Dict[str, Any] = {}
    if len(items) >= 2:
        blocks["timeline"] = {"kind": "timeline", "title": "What the company filed in that time", "items": items}
    elif items:
        points.append({"claim": f"One filing that can bear on a price came in that time: {items[0]['what'].lower()}, on {D.day(items[0]['date'])}.", "meaning": items[0]["why"], "source": items[0]["source"]})
    if len(points) >= 2:
        blocks["points"] = {"kind": "points", "title": "What the prices show", "items": points[:5]}
    tiles = [{"name": f"Share price, {D.day(rows[b][0])}", "cell": "px.now", "change": "px.chg", "good": "up"}]
    if m is not None:
        tiles.append({"name": f"Nifty 50, {D.day(rows[b][0])}", "cell": "nx.now", "change": "nx.chg", "good": "up"})
    if "top.then" in d.cells:
        tiles.append({"name": "Highest close of the past year", "cell": "top.then", "says": f"on {D.day(top[0])}", "good": "none"})
    if len(tiles) >= 2:
        blocks["keyfigures"] = {"kind": "keyfigures", "items": tiles}
    # ---- the picture: at least a month, so one day is seen in its place
    a2 = min(a, _start(rows, "months", 1) or a) if len(rows) > 25 else a
    drawn = list(range(b, a2 - 1, -max(1, (b - a2) // MOST_POINTS_DRAWN + 1)))[::-1]
    if len(drawn) >= 3:
        line = both and all(rows[i][0] in level for i in drawn)
        first = rows[drawn[0]]
        end = rows[drawn[-1]]
        if line:
            title = F.both_ran(name, (end[1] / first[1] - 1) * 100, "the Nifty 50", (level[end[0]] / level[first[0]] - 1) * 100, f"between {D.day(first[0])} and {D.day(end[0])}")
        else:
            for cid, r in (("ch.first", first), ("ch.last", end)):
                d.put(cid, D.cell(r[1], "inr", D.day(r[0]), src))
            title = F.ran(f"{F.whose(name)} share price", first[1], end[1], "{ch.first}", "{ch.last}", f", {D.day(first[0])} to {D.day(end[0])}")
        blocks["chart"] = {"kind": "chart", "form": "line", "unit": "count" if line else "inr", "x": [D.day(rows[i][0]) for i in drawn], "source": src,
                           "title": title,
                           "series": [{"name": name, "values": [round(rows[i][1] / first[1] * 100, 1) if line else rows[i][1] for i in drawn]}] +
                           ([{"name": "Nifty 50", "values": [round(level[rows[i][0]] / level[first[0]] * 100, 1) for i in drawn]}] if line else []),
                           **({"note": "Both start at a hundred, so the lines show how far each moved."} if line else {})}
    blocks["nothold"] = {"kind": "nothold", "text": ("FinLit holds no filing from that time that can bear on the price. " if not items else "") +
                         "A filing and a move on one day are shown side by side; that does not make one the cause of the other. Reasons given in the press or by brokers are not held."}
    scope = f"Closing prices, {span}" + (", with the Nifty 50 over the same sessions" if both else "; the Nifty 50 for these sessions is not held") + "; dividends are not included."
    follow = [f"What went well and what did not in {F.whose(name)} latest results?", f"How is {name} valued against its own history?", f"What is {F.whose(name)} next results date?"]
    return {"v": D.VERSION, "type": "move", "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": d.cells,
            "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *[blocks[k] for k in BLOCKS["move"] if k in blocks],
                       {"kind": "sources", "items": d.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}
