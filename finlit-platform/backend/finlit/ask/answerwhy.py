"""Why a share moved, as FinLit can answer it (the coordinator, 29 Dec 2026, COM-42): line one gives the move FinLit itself holds, with its time,
and says that FinLit holds no reason for it; then what the company filed in the last days, with links, named as filings and never as the cause.
The size of the move in the question is the reader's and is never repeated. Lines from Learn on what a business is exposed to are no reason for one
day's move, so none stands here. It answers while the longer answer (answermove) waits for its index line. Pure: tests/test_answer_why.py."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import answerplan
from .answerabout import _ROUTINE, filing
from .answerfacts import _finish
from .answermove import _FELL, _MATTERS, _REWRITES, _ROSE, STALE_DAYS, _closes, _start, asked_span

IST = timezone(timedelta(hours=5, minutes=30))
_WHY = re.compile(r"\bwhy\b|\breasons?\b|\bkyu(?:n|on)?\b|\bwhat(?:'s| is| was)? (?:caused|causing|made|making|drove|driving|behind|led to)\b", re.I)
_SHARE = re.compile(r"\b(?:the|this|its|that) (?:company's )?(?:stock|share|scrip|company)(?: price|'s price)?\b(?! market| exchange)|\bis it\b|\bdid it\b|\bhas it\b", re.I)
_MARKET = re.compile(r"\b(?:nifty|sensex|(?:stock|share) markets?|markets|indices|index|sectors?|stocks|crude|gold price|rupee)\b", re.I)
_NOUN = re.compile(r"\b(?:share|stock) ?price\b|\bshares?\b(?! of\b)|\bstock\b|\bscrip\b", re.I)
# what else of a company can rise or fall: a question about one of these is not about its share price
_THING = re.compile(r"\b(?:margins?|profits?|sales|revenues?|incomes?|earnings|costs?|loss(?:es)?|npas?|debts?|borrowings?|p/?e|p/?b|roe|roce|order ?book|orders?|volumes?|deposits|loans?|"
                    r"cash ?flows?|market (?:share|cap)|capex|inventor(?:y|ies)|receivables|ratios?)\b", re.I)
_NEVER = re.compile(r"\b(?:dividends?|promoters?|holdings?|stakes?|pledg\w+|fiis?|diis?|funds?|market share|per share)\b|\bwhy (?:do|does|can|could|would|should|might|will)\b", re.I)
_OF_IT = re.compile(r"(?:'s|\u2019s|s'|s\u2019) (?!(?:share|stock|scrip|price|fall|drop|rise|jump|crash)s?\b)\w", re.I)
_TIMED = re.compile(r"\b(?:today|aaj|yesterday|kal|week|months?|quarter|years?)\b", re.I)
_ACTIONS = {"final_dividend": "a dividend", "interim_dividend": "a dividend", "special_dividend": "a special dividend", "split": "a share split", "bonus": "a bonus issue",
            "rights": "a rights issue"}
RECENT, MOST = 7, 6


def asked(question: str, named: bool = True) -> bool:
    """Whether a question asks why one company's share moved. `named`: it names the company; else only words that point at the page's share ."""
    q = " ".join((question or "").split())
    if not _WHY.search(q) or not (_FELL.search(q) or _ROSE.search(q) or re.search(r"\bmov(?:ed?|ing)\b", q, re.I)):
        return False
    if _MARKET.search(q) or _NEVER.search(q) or not (named or _SHARE.search(q)):
        return False
    if not _NOUN.search(q) and (_THING.search(q) or _OF_IT.search(q)):
        return False
    p = answerplan.plan(q, ["company"], named=1 if named else 0)
    return bool(p and p["type"] == "move") or (bool(_NOUN.search(q)) and (p is None or p["type"] in ("overview", "figure", "results", "concept", "lately")))


def moment(v: Any) -> Tuple[Optional[date], str]:
    """(the day in India, the time there or "") of a quote."""
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None, ""
    if len(str(v)) <= 10:
        return t.date(), ""
    t = t.astimezone(IST) if t.tzinfo else t
    return t.date(), t.strftime("%H:%M")


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _filed(doc: Any, events: Mapping[str, Any], since: date, upto: date, name: str, sym: str) -> List[Dict[str, Any]]:
    """The filings of those days that are not routine, and the ex-dates in them, newest first."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for f in events.get("announcements") or []:
        day, link = str((f or {}).get("date") or "")[:10], str((f or {}).get("link") or "")
        if not (since.isoformat() <= day <= upto.isoformat()) or not link.startswith("https://"):
            continue
        what, cat, _ = filing(f)
        if _ROUTINE.search(f"{cat} {what or f.get('description') or ''}"):
            continue
        if not what or D.typed_figure(what) or "{" in what:          # its heading stands for it: a figure in a title is not checked here
            what = "" if re.fullmatch(r"(?:general )?updates?|others?", cat, re.I) else cat
        said = f"\u201c{what}\u201d" if what and what != cat else f"Notice headed \u201c{cat or 'General updates'}\u201d"
        if (day, said.lower()) in seen or len(said.split()) > 40:
            continue
        seen.add((day, said.lower()))
        out.append({"date": day, "what": said, "good": bool(_MATTERS.search(f"{cat} {what}")), "at": str(f.get("time") or ""), "src": (f"{cat or 'Filing'}, filed with the exchange", link)})
    for a in events.get("actions") or []:
        day, kind = str((a or {}).get("date") or "")[:10], _ACTIONS.get(str((a or {}).get("type") or ""))
        if kind and since.isoformat() <= day <= upto.isoformat():
            out.append({"date": day, "what": f"The shares went ex-date for {kind}", "good": True, "at": "", "src": (f"FinLit company page, corporate actions, {name}", f"/stocks/{sym}#events")})
    kept = sorted(sorted(out, key=lambda x: (x["good"], x["date"], x["at"]), reverse=True)[:MOST], key=lambda x: (x["date"], x["at"]), reverse=True)
    return [{"date": x["date"], "what": x["what"], "source": doc.source(x["src"][0], date=x["date"], link=x["src"][1])} for x in kept]


def why(sym: str, name: str, stock: Any, prices: Any, events: Any, question: str, today: date) -> Dict[str, Any]:
    """The document. `stock`: the company report with its quote; `prices`: a year of closes; `events`: its filings and actions; None where not read."""
    xs, doc = F.whose(name), F._Doc(sym)
    q = " ".join((question or "").split())
    kind, n = asked_span(q)
    timed = bool(_TIMED.search(q))
    past = bool(re.search(r"\b(?:yesterday|kal)\b", q, re.I)) or (timed and not (kind == "sessions" and n == 1))
    fell, rose = bool(_FELL.search(q)), bool(_ROSE.search(q))
    page = doc.source(f"FinLit company page, {name}", link=f"/stocks/{sym}")
    rows: List[Dict[str, Any]] = []

    def step(key: str, label: str, chg: float, px: float, period: str, src: str) -> str:
        """The move as cells and a row; its size's reference."""
        doc.put(f"{key}.chg", D.cell(round(chg, 2), "pct", period, src, signed=True))
        doc.put(f"{key}.by", D.derive("size", "the size of the change", [f"{key}.chg"], doc.cells, "pct", period))
        doc.put(f"{key}.px", D.cell(round(px, 2), "inr", period, src))
        rows.append({"good": "none", "cells": {"t": {"text": label}, "c": {"cell": f"{key}.chg"}, "p": {"cell": f"{key}.px"}}})
        return f"{{{key}.by}}"

    def told(chg: float) -> bool:                          # the question has the direction wrong
        return (chg > 0 and fell and not rose) or (chg < 0 and rose and not fell)
    # ---- the day, from the quote
    quote = (stock or {}).get("quote") or {} if isinstance(stock, dict) else {}
    px, chg, (on, at) = _num(quote.get("price")), _num(quote.get("changePct")), moment(quote.get("asOf"))
    verdict, scope = "", ""
    if not past and px is not None and px > 0 and on:
        src = doc.source(f"FinLit quote, {name}", date=on.isoformat(), link=f"/stocks/{sym}")
        stamp = doc.put("at", D.cell(f"{at}, {D.day(on.isoformat())}" if at else str(D.day(on.isoformat())), "text", str(D.day(on.isoformat())), src))
        fresh = on == today
        scope = f"From FinLit's quote of {D.day(on.isoformat())}"
        if chg is None:
            doc.put("day.px", D.cell(round(px, 2), "inr", str(D.day(on.isoformat())), src))
            verdict = f"{xs} share price is {{day.px}}, as of {{{stamp}}}. FinLit doesn't hold its change for the day, or a reason for one."
        else:
            by = step("day", "Today" if fresh else str(D.day(on.isoformat())), chg, px, str(D.day(on.isoformat())), src)
            shown = bool(round(abs(chg), 1))
            moved = (f"is {'up' if chg > 0 else 'down'} {by}" if fresh else f"{'rose' if chg > 0 else 'fell'} {by}") if shown else "is unchanged" if fresh else "did not change"
            wrong = (", not down," if chg > 0 else ", not up,") if fresh and shown and told(chg) else ","
            verdict = (f"{xs} share price {moved} today{wrong} at {{day.px}}, as of {{{stamp}}}." if fresh else
                       f"{xs} share price {moved} on {D.day(on.isoformat())}, the newest trading day FinLit holds, and stood at {{day.px}}.") + " FinLit holds no reason for " + ("the move." if shown else "a move in it.")
    # ---- a longer time, from the closes
    closes = _closes(prices)
    if isinstance(prices, dict) and prices.get("provisionalLastBar"):
        closes = closes[:-1]
    if closes and (today - date.fromisoformat(closes[-1][0])).days > STALE_DAYS:
        closes = []
    span = (kind, n) if past else ("months", 1)
    a = _start(closes, *span) if len(closes) > 2 else None
    ev: Mapping[str, Any] = events if isinstance(events, dict) else {}
    cut = a is not None and any(_REWRITES.search(str(x.get("type") or "")) and closes[a][0] <= str(x.get("date") or "")[:10] <= closes[-1][0] for x in ev.get("actions") or [] if isinstance(x, dict))
    if a is not None and not cut and (past or (verdict and not timed)):
        d0, d1 = str(D.day(closes[a][0])), str(D.day(closes[-1][0]))
        src = doc.source(f"FinLit daily closing prices, {name}", link=f"/stocks/{sym}", date=closes[-1][0])
        move = 100 * (closes[-1][1] / closes[a][1] - 1)
        length = "day" if span == ("sessions", 1) else "week" if span[0] == "sessions" else {1: "month", 12: "year"}.get(span[1], f"{(*F.NUMBERS, 'nine', 'ten', 'eleven')[span[1]]} months")
        by = step("span", f"{d0} to {d1}", move, closes[-1][1], f"{d0} to {d1}", src)
        if past:
            shown = bool(round(abs(move), 1))
            when = f"on {d1}" if length == "day" else f"in the {length} to {d1}"
            lead = f"did not {'fall' if move > 0 else 'rise'} {when}: it {'rose' if move > 0 else 'fell'} {by}" if shown and told(move) else f"{'rose' if move > 0 else 'fell'} {by} {when}" if shown else f"did not change {when}"
            verdict = f"{xs} share price {lead}, to {{span.px}}. FinLit holds no reason for {'the move' if shown else 'a move in it'}."
            scope = f"Closing prices, {d0} to {d1}"
    elif past and cut:
        verdict = f"{xs} shares were split, or a bonus or rights issue came, in that time, so one figure for the move would mislead. FinLit holds no reason for a move beyond that."
        scope = "From the company's corporate actions"
    if not verdict:
        verdict = f"FinLit couldn't read {xs} share price{' for that time' if past else ''} just now, and it holds no reason for a move in it. Please ask again in a few minutes."
    # ---- what was filed: beside the move, never its cause
    first = date.fromisoformat(closes[a][0]) if past and a is not None and span != ("sessions", 1) else (on or today) - timedelta(days=RECENT)
    last = min(date.fromisoformat(closes[-1][0]), today) if past and a is not None else today
    blocks: List[Optional[Dict[str, Any]]] = []
    if len(rows) >= 2:
        blocks.append({"kind": "table", "title": f"How far {xs} share price has moved", "columns": [{"key": "t", "label": "Time", "type": "text", "priority": 1}, {"key": "c", "label": "Change", "type": "percent", "priority": 1},
                                                                                                   {"key": "p", "label": "Price at the end", "type": "money", "priority": 1}], "rows": rows})
    if not isinstance(events, dict):
        blocks.append({"kind": "nothold", "text": f"FinLit couldn't read {xs} exchange filings just now.", "source": page})
        window = ""
    else:
        made, _ = moment((ev.get("meta") or {}).get("generatedAt"))          # the filings are known up to the day the report was made
        known = min(last, made) if made else last
        window = f"{D.day(first.isoformat())} to {D.day(max(first, known).isoformat())}"
        items = _filed(doc, ev, first, last, name, sym)
        if len(items) >= 2:
            blocks.append({"kind": "timeline", "title": "What the company filed in these days", "items": items})
        elif items:
            blocks.append({"kind": "howtoread", "title": "What the company filed in these days", "text": f"{D.day(items[0]['date'])}: {items[0]['what']}.", "source": items[0]["source"]})
        else:
            blocks.append({"kind": "nothold", "text": f"FinLit found no filing of note by {name} from {window}.", "source": doc.source(f"{name}, exchange filings", link=f"/stocks/{sym}#filings")})
    blocks.append({"kind": "nothold", "text": "A filing close to a move is not shown to be its cause. FinLit doesn't hold the reasons given in the press or by brokers.", "source": page})
    scope = (scope or f"From FinLit's page on {name}") + (f"; its filings from {window}." if window else ".")
    return _finish("move", sym, name, doc, verdict, scope, blocks,
                   (f"What went well and what did not in {F.whose(name)} latest results?", f"What did {name} announce in the last month?", f"When are {F.whose(name)} next results?"))
