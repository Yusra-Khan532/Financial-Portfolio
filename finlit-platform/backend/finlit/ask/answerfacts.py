"""Answers on a company's facts as its filings give them (ANSWER-PRESENTATION.md, 5.2; the coordinator, 27 Dec 2026): thirteen questions of the
question bank that had a designed answer and no filler. Four kinds, one rule each:

  figures      revenue by segment and by geography (COM-02), what institutions hold (COM-31), insiders' trades (COM-32), the next dates
               (COM-37), the 52-week range and how much the price swings (COM-43): cells from FinLit's own reads, each with its document;
  own words    contingent liabilities (COM-19), who runs it (COM-25), related parties (COM-27), the auditor (COM-28), the main risks (COM-41),
               accounting red flags (COM-44): the filing's own sentences, quoted and checked on their page, never judged;
  not held     market share (COM-05), the chief executive's pay against the median employee's (COM-26): said plainly, with where it is printed.

An answer shows only what the asker's plan shows on the company page. Pure: tested (tests/test_answer_facts.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence

from . import answerdoc as D
from . import answerfill as F

ROWS = 6                                    # rows a table shows on Auto
UNDER = 0.1                                 # a share below this, a tenth of a percent, is said in words, never as "0.0%"
LITTLE = "less than a tenth of a percent"


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _finish(kind: str, sym: str, name: str, doc: Any, verdict: str, scope: str, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
    """The document: verdict, scope, the blocks held, the sources its figures and blocks use, the follow-ups."""
    held = [b for b in blocks if b]
    used = {i for b in held for i in D._cell_ids(b)} | set(D.refs(verdict)) | set(D.refs(scope))
    for i in list(used):                                   # what a figure is worked out from stays with it
        used.update((doc.cells[i].get("derived") or {}).get("inputs", []))
    cells = {k: c for k, c in doc.cells.items() if k in used}
    told = {c["source"] for c in cells.values()} | {b["source"] for b in held if b.get("source")} | {s for b in held for s in b.get("sources") or []} \
        | {x["source"] for b in held for x in b.get("items") or [] if isinstance(x, dict) and isinstance(x.get("source"), str)}
    return D.with_sources({"v": D.VERSION, "type": kind, "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": cells, "blocks": [
        {"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *held, {"kind": "sources", "items": [s for s in doc.sources if s["id"] in told]},
        {"kind": "followups", "items": [{"text": t} for t in follow]}]})


# ------------------------------------------------------------------------------------------------ COM-02: revenue by segment and by geography
SEGMENTS = re.compile(r"\bsegments?\b|\bsegmental\b|\bbusiness(?:es)? (?:split|mix)\b|\brevenue (?:split|mix|break-?up)\b|\b(?:split|mix|break-?up) of (?:its )?revenue\b|"
                      r"\bgeograph\w*\b|\bby (?:region|country|geography)\b|\b(?:domestic|india) (?:and|vs\.?|versus) (?:exports?|overseas|international)\b", re.I)
GEO = re.compile(r"\bgeograph\w*\b|\bregions?\b|\bcountr\w*\b|\bexports?\b|\boverseas\b|\binternational\b|\bdomestic\b", re.I)
BUSINESS = re.compile(r"\bsegments?\b(?! by geograph)|\bbusiness(?:es)?\b", re.I)


def _segment_name(s: str) -> str:
    """A segment as its table names it, without a bracketed short form that holds a digit ("Oil to Chemicals (O2C)"), which would read as a
    figure typed into the words."""
    out = re.sub(r"\s*\([^)]*\d[^)]*\)", "", " ".join(str(s).split())).strip()
    return out if out and not re.search(r"\d", out) else ""


def _newest(segs: Sequence[Dict[str, Any]], key: str, labels: Sequence[str]) -> Optional[str]:
    """The newest period (a full year first, else a quarter) for which at least two segments have a read figure."""
    for i, label in enumerate(labels):
        if sum(1 for s in segs if _num(((s.get(key) or [])[i:i + 1] or [{}])[0].get("revenueCr")) is not None) >= 2:
            return label
    return None


def _kind_table(doc: Any, sym: str, name: str, short: str, part: Dict[str, Any], kind: str) -> Optional[Dict[str, Any]]:
    """One kind's cells and table for its newest full year, else its newest quarter: each segment's revenue, their sum and each one's share of
    that sum, worked from the cells shown. None with fewer than two segments read."""
    segs = part.get("segments") or []
    key = "years"
    period = _newest(segs, "years", part.get("years") or [])
    if period is None:
        key, period = "quarters", _newest(segs, "quarters", part.get("quarters") or [])
    if period is None:
        return None
    labels = part.get(key) or []
    i = labels.index(period)
    tag = "b" if kind == "business" else "g"
    got = []
    basis = None
    for n, s in enumerate(segs):
        c = ((s.get(key) or [])[i:i + 1] or [{}])[0]
        v, nm = _num(c.get("revenueCr")), _segment_name(s.get("segment") or "")
        if v is None or v < 0 or not nm:
            continue
        doc_ = c.get("document") or {}
        src = c.get("src") or {}
        sid = doc.source(str(src.get("doc") or f"{name}, segment information, {period}"), date=str(doc_.get("filed") or "")[:10],
                         page=doc_.get("page") if isinstance(doc_.get("page"), int) else None, link=src.get("url") or doc_.get("link") or f"/stocks/{sym}")
        b = c.get("basis") if c.get("basis") in D.BASES else None
        basis = basis or b
        cid = doc.put(f"{tag}.{n}", D.cell(round(v, 1), "inr_cr", period, sid, b))
        got.append((nm, cid))
    if len(got) < 2:
        return None
    doc.put(f"{tag}.total", D.derive("sum", "the segments' revenue added up", [c for _, c in got], doc.cells, "inr_cr", period))
    rows = []
    for nm, cid in sorted(got, key=lambda g: -doc.cells[g[1]]["value"]):
        share = doc.put(f"{cid}.share", D.derive("share", "the segment's revenue as a part of the segments' total", [cid, f"{tag}.total"], doc.cells, "pct", period))
        rows.append({"good": "none", "cells": {"seg": {"text": nm}, "rev": {"cell": cid},
                                               "share": {"cell": share} if doc.cells[share]["value"] >= UNDER else {"text": LITTLE}}})
    head = "Segment" if kind == "business" else "Region"
    title = f"{F.whose(short)} revenue by {'segment' if kind == 'business' else 'geography'}, {period}"
    return {"kind": "table", "title": title, "columns": [{"key": "seg", "label": head, "type": "text", "priority": 1},
            {"key": "rev", "label": "Revenue", "type": "money", "priority": 1}, {"key": "share", "label": "Share", "type": "percent", "priority": 1}],
            "rows": rows[:ROWS], "period": period, "basis": basis, "top": rows[0]["cells"], "n": len(rows)}


def mix(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """COM-02: the company's revenue by segment and by geography from its own segment tables (FinLit's mix route), each segment's share worked
    from the figures shown; a bar chart of the business segments; a kind not read said plainly, with the route's own reason. None when neither
    kind has two segments read."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    body = who.get("mix") if isinstance(who.get("mix"), dict) else {}
    parts, missing = body.get("mix") or {}, body.get("missing") or {}                                                 # type: ignore[union-attr]
    want_geo, want_biz = bool(GEO.search(question or "")), bool(BUSINESS.search(question or "")) or not GEO.search(question or "")
    doc = F._Doc(sym)
    biz = _kind_table(doc, sym, name, short, parts["business"], "business") if "business" in parts else None
    geo = _kind_table(doc, sym, name, short, parts["geography"], "geography") if "geography" in parts else None
    if not biz and not geo:
        return None
    first = biz if (biz and (want_biz or not geo)) else geo
    kind_word = "segment" if first is biz else "region"
    lead = first["top"]
    verdict = (f"{lead['seg']['text']} was {F.whose(short)} largest {kind_word} in {first['period']}, with {{{lead['share']['cell']}}} of the revenue "
               f"its {kind_word}s added up to ({{{lead['rev']['cell']}}}).") if "cell" in lead["share"] else \
        f"{lead['seg']['text']} was {F.whose(short)} largest {kind_word} in {first['period']}, with {{{lead['rev']['cell']}}} of revenue."
    other = geo if first is biz else biz
    if other and (want_geo if other is geo else want_biz):
        top = other["top"]
        if "cell" in top["share"]:
            verdict += f" By {'region' if other is geo else 'segment'}, {top['seg']['text']} had {{{top['share']['cell']}}} in {other['period']}."
    blocks: List[Optional[Dict[str, Any]]] = []
    nothold: List[str] = []
    for part, kind in ((biz, "business"), (geo, "geography")):
        if part or not (want_geo if kind == "geography" else want_biz):
            continue
        reason = str((missing.get(kind) or {}).get("reason") or "") if isinstance(missing.get(kind), dict) else ""
        if kind == "geography":
            nothold.append(f"FinLit hasn't read a split of {F.whose(short)} revenue by geography. " + (
                "Its quarterly results print its segments by business; companies give revenue by geography in the segment note of the annual report."
                if reason == "not_printed" else "Companies give it in the segment note of the annual report."))
        else:
            nothold.append(f"FinLit hasn't read {F.whose(short)} revenue by business segment" + (": its results print its segments by geography." if reason == "not_printed" else "."))
    if nothold and want_geo and not geo:
        verdict += " FinLit hasn't read its split by geography."
    for part in (biz, geo):
        if part:
            blocks.append({k: v for k, v in part.items() if k not in ("period", "basis", "top", "n")})
    if biz and biz["n"] >= 3:
        rows = [r for r in biz["rows"] if "cell" in r["cells"]["share"]]
        if len(rows) >= 3:
            src = doc.cells[rows[0]["cells"]["rev"]["cell"]]["source"]
            blocks.insert(1, {"kind": "chart", "form": "bar", "title": f"Each segment's share of {F.whose(short)} revenue, {biz['period']}", "unit": "pct",
                              "x": [r["cells"]["seg"]["text"] for r in rows], "series": [{"name": "Share of revenue", "values": [doc.cells[r["cells"]["share"]["cell"]]["value"] for r in rows]}],
                              "source": src})
    basis = (biz or geo or {}).get("basis")
    said = {"consolidated": " Consolidated: the whole group, its subsidiaries included.", "standalone": " Standalone: the company's own business, without its subsidiaries."}
    when = first["period"] + (f" ({'geography' if first is biz else 'segments'}: {other['period']})" if other and other["period"] != first["period"] else "")
    scope = (f"From {F.whose(short)} own segment tables, as printed in its filings, for {when}. Each share is of the segments' revenue added up, "
             "before sales between segments are taken out." + said.get(str(basis), ""))
    if nothold:
        blocks.append({"kind": "nothold", "text": " ".join(nothold)})
    return _finish("measure", sym, name, doc, verdict, scope, blocks,
                   (f"How were {F.whose(short)} latest results?", f"How has {short} changed over the last five years?", f"Who owns {short}?"))


# ------------------------------------------------------------------------------------------------ COM-37: the next results and the record date
DATES = re.compile(r"\bnext (?:quarterly |q[1-4] )?results?\b|\bresults? date\b|\bwhen (?:are|is|will|do|does)\b.*\bresults?\b|\bboard meeting\b|"
                   r"\brecord dates?\b|\bbook closure\b", re.I)
RECORD = re.compile(r"\brecord dates?\b|\bbook closure\b", re.I)
# the company's own notice of a board meeting that will consider results (SEBI LODR Regulation 29): not its outcome, not another purpose
_MEETING = re.compile(r"\bboard meeting\b|\bmeeting of the board\b", re.I)
_FOR_RESULTS = re.compile(r"\b(?:financial |audited |unaudited )?results?\b", re.I)
_NOT_NOTICE = re.compile(r"\boutcome\b|\bheld on\b(?!.*\bto be held\b)|\bconcluded\b|\bpostal ballot\b", re.I)
_PERIOD_END = re.compile(r"\b(?:ended|ending|as (?:on|at))\b[^.;]{0,40}?(?:19|20)\d{2}", re.I)
_CHANGED = re.compile(r"\bre-?scheduled\b|\bpostponed\b|\bpreponed\b|\bcancel\w*\b|\brevised date\b|\bchange in (?:the )?date\b", re.I)


def meeting_notice(category: str, title: str, lead: str, filed: Any) -> Optional[Dict[str, Any]]:
    """{"on", "changed"} when a filing is the company's notice of a board meeting to consider its results, with the first date after the filing
    day its words name; None for any other filing (an outcome, a meeting for another purpose) or a notice that names no later date. Pure: tested."""
    from ..myinvest.week import after
    text = f"{title} {lead[:600]}"
    is_notice = (category or "").lower().startswith("board meeting") or bool(_MEETING.search(text))
    if not is_notice or not _FOR_RESULTS.search(text) or _NOT_NOTICE.search(title or "") or (category or "").lower().startswith("outcome"):
        return None
    on = after(_PERIOD_END.sub(" ", text), filed)      # "results for the quarter ended December 31, 2026" names the quarter, not the meeting
    return {"on": on, "changed": bool(_CHANGED.search(text))} if on else None


def _when(d: Any) -> str:
    return D.day(d.isoformat() if hasattr(d, "isoformat") else d)


def dates(who: Mapping[str, Any], question: str, today: Any) -> Optional[Dict[str, Any]]:
    """COM-37: line one gives the next board meeting for results, or that none is announced; the last results date beside it; and, when asked,
    the record date (the next, else the latest) from the company's exchange filings. The company's own notice is read first and named; the
    results calendar is the second source. Dates as announced, never guessed. `who`: symbol, name, short, `calendar` (the results calendar's
    dates for the company, past and coming), `filings` (its exchange filings of the last months: item_date, title, lead, category, link),
    `calendar_ended` (true once the calendar no longer comes)."""
    from ..myinvest.week import record_event
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    doc = F._Doc(sym)
    filings = sorted([f for f in who.get("filings") or [] if f.get("item_date")], key=lambda f: f["item_date"], reverse=True)
    notices = [(f, n) for f in filings for n in [meeting_notice(f.get("category") or "", f.get("title") or "", f.get("lead") or "", f["item_date"])] if n]
    # the newest notice decides: a later one re-schedules an earlier
    own = next(((f, n) for f, n in notices if n["on"] >= today), None) if notices and notices[0][1]["on"] >= today else None
    cal = sorted(d for d in who.get("calendar") or [] if d >= today)
    past = sorted([d for d in who.get("calendar") or [] if d < today] + [n["on"] for _, n in notices if n["on"] < today], reverse=True)
    rows: List[Dict[str, Any]] = []
    srcs: List[str] = []
    if own:
        f, n = own
        sid = doc.source(f"{name}, notice of a board meeting, filed with the exchange", date=str(f["item_date"])[:10], link=f.get("link") or f"/stocks/{sym}#filings")
        on = n["on"]
        verdict = f"{F.whose(short)} board meets on {_when(on)} to consider its results, by its own notice to the exchange."
        if n["changed"]:
            verdict += " The notice changed an earlier date."
        rows.append({"good": "none", "cells": {"what": {"text": "Board meeting for results"}, "on": {"text": _when(on)}, "from": {"text": f"Its notice of {_when(f['item_date'])}"}}})
        srcs.append(sid)
    elif cal:
        sid = doc.source(f"Results calendar, {name}, board meeting for results", link=f"/results?symbol={sym}")
        verdict = f"{F.whose(short)} board meets for its results on {_when(cal[0])}, by the results calendar."
        rows.append({"good": "none", "cells": {"what": {"text": "Board meeting for results"}, "on": {"text": _when(cal[0])}, "from": {"text": "Results calendar"}}})
        srcs.append(sid)
    else:
        verdict = "No board meeting for results has been announced yet."
        if who.get("calendar_ended"):
            verdict += " FinLit reads this from its notices to the exchange: the results calendar no longer comes."
    if past:
        verdict += f" The last was on {_when(past[0])}."
        rows.append({"good": "none", "cells": {"what": {"text": "Last results meeting"}, "on": {"text": _when(past[0])}, "from": {"text": "Results calendar or its notice"}}})
    if RECORD.search(question or ""):
        want_div = bool(re.search(r"\bdividends?\b", question or "", re.I))
        found = []
        for f in filings:
            ev = record_event(f.get("category") or "", f.get("title") or "", f.get("lead") or "", f["item_date"])
            if ev and ev["on"] and ev["what"].startswith("Record date") and (not want_div or ev["what"] == "Record date · dividend"):
                found.append((ev["on"], f))
        ahead = sorted((x for x in found if x[0] >= today), key=lambda x: x[0])
        gone = sorted((x for x in found if x[0] < today), key=lambda x: x[0], reverse=True)
        what = "Record date for the dividend" if want_div else "Record date"
        if ahead or gone:
            on, f = (ahead or gone)[0]
            sid = doc.source(f"{name}, {what.lower()}, filed with the exchange", date=str(f["item_date"])[:10], link=f.get("link") or f"/stocks/{sym}#filings")
            srcs.append(sid)
            rows.append({"good": "none", "cells": {"what": {"text": what if ahead else f"{what}, most recent"}, "on": {"text": _when(on)},
                                                   "from": {"text": f"Its filing of {_when(f['item_date'])}"}}})
            verdict += f" The {what.lower()} is {_when(on)}." if ahead else f" No {what.lower()} is announced; the last was {_when(on)}."
        else:
            verdict += f" No {what.lower()} is announced in its filings."
    scope = f"Dates as {short} announced them to the exchange, read on {_when(today)}. A date not yet announced is never guessed."
    table = {"kind": "table", "title": f"{F.whose(short)} dates", "columns": [{"key": "what", "label": "Event", "type": "text", "priority": 1},
             {"key": "on", "label": "Date", "type": "date", "priority": 1}, {"key": "from", "label": "Where it is from", "type": "text", "priority": 2}],
             "rows": rows, "sources": srcs} if len(rows) >= 2 and srcs else None
    blocks: List[Optional[Dict[str, Any]]] = [table]
    if not srcs:                                           # nothing announced: what was read, so the answer stands on something
        blocks.append({"kind": "nothold", "text": f"FinLit read {F.whose(short)} notices to the exchange up to {_when(today)} and found no date of these.",
                       "source": doc.source(f"{name}, exchange filings", link=f"/stocks/{sym}#filings")})
    if srcs:
        blocks.append({"kind": "watch", "items": [{"measure": "The board meeting's outcome", "text": "What the board decides, a dividend included, is filed with the exchange that day."}]}
                      if own or cal else None)
    return _finish("figure", sym, name, doc, verdict, scope, blocks,
                   (f"How were {F.whose(short)} latest results?", f"What dividends has {short} paid?", "What is a record date?"))


# ------------------------------------------------------------------------------------------------ the filing's own words: COM-19, 25, 27, 28, 41
# (the article section, what it is about, the exchange filings' own kind for it, the question's words)
ASKS = {
    "contingent": ("contingent", "contingent liabilities, litigation and guarantees", (), re.compile(r"\bcontingent liabilit\w*\b|\blitigation\b|\bguarantees? given\b", re.I)),
    "related_parties": ("related_parties", "related-party transactions", ("Related party",),
                        re.compile(r"\brelated[- ]part(?:y|ies)\b|\brpts?\b", re.I)),
    "auditor": ("auditor", "the auditor's opinion", ("Auditor change",),
                re.compile(r"\bauditors?\b|\baudit (?:opinion|qualification|report)\b|\bqualified (?:opinion|the accounts)\b", re.I)),
    "risks": ("risks", "the risks it names", (), re.compile(r"\b(?:main |key |biggest )?risks?\b(?! free)", re.I)),
    "management": ("governance", "who runs it", ("Management change",),
                   re.compile(r"\bwho (?:runs|manages|leads)\b|\bmanagement\b|\b(?:ceo|cfo|md|managing director|chairman|chairperson|board of directors)\b|\btrack record\b", re.I)),
}
MOST_QUOTES = 3                              # a quote block holds three; a second holds the rest, to six
OPINION_KIND = re.compile(r"\b(unmodified|unqualified|qualified|adverse|disclaimer of opinion)\b", re.I)
_REG = re.compile(r"\s*[,(\-]?\s*(?:(?:under|pursuant to|in terms of|as per)\s+)?(?:the\s+)?(?:regulation|reg\.|section|clause)s?\s*\d.*$", re.I)


def asked_words(question: str) -> Optional[str]:
    """Which of the own-words answers a question asks for, or None. Pure: tested."""
    for key, (_, _, _, rx) in ASKS.items():
        if rx.search(question or ""):
            return key
    return None


def checked_quotes(art: Optional[Mapping[str, Any]], section: str, most: int = 6) -> List[Dict[str, Any]]:
    """The section's quotes from a checked article that stand word for word on their cited page (the same test as the page cards), each with
    its page: {"text", "page"}. A point the page does not hold is dropped, never reworded. Pure: tested."""
    from .articles import _norm
    if not art:
        return []
    normed = [_norm(str(t or "")) for t in art.get("pages") or []]
    out, seen = [], set()
    for p in ((art.get("article") or {}).get("sections") or {}).get(section) or []:
        quote = " ".join(str((p or {}).get("quote") or "").split()).strip(' "“”')
        try:
            page = int((p or {}).get("page") or 0)
        except (TypeError, ValueError):
            page = 0
        if len(quote.split()) < 4 or quote.lower() in seen or not (0 < page <= len(normed) and _norm(quote) in normed[page - 1]):
            continue
        seen.add(quote.lower())
        out.append({"text": quote, "page": page})
        if len(out) >= most:
            break
    return out


def plain_title(title: str) -> str:
    """A filing's title without the rule it is filed under, so it holds no figure ("Appointment of Mr A as CFO under Regulation 30" ->
    "Appointment of Mr A as CFO"); "" when a figure is left in it. Pure: tested."""
    t = " ".join(_REG.sub(" ", str(title or "")).split()).strip(" -:;,")
    return "" if not t or D.typed_figure(t) else t[0].upper() + t[1:]


def words(who: Mapping[str, Any], ask: str, question: str = "") -> Optional[Dict[str, Any]]:
    """COM-19, 25, 27, 28, 41: what the company's own annual report says on the topic, in its words, each quote checked on its page; the
    exchange filings of the kind as dated events; never a judgement ("material", "worth knowing", "clean"). `who`: symbol, name, short,
    `annual` (the newest annual report's checked article: kind, filed, link, article, pages), `results` (the newest results filing's, for the
    auditor), `filings` (its exchange filings of the last two years: item_date, title, line, link), `call` (the newest call's article, for risks)."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    section, about, lines, _ = ASKS[ask]
    doc = F._Doc(sym)
    blocks: List[Optional[Dict[str, Any]]] = []
    ar = who.get("annual") if isinstance(who.get("annual"), dict) else None
    quotes = checked_quotes(ar, section)
    when = _when(ar.get("filed")) if ar else ""
    if ask == "auditor" and not quotes and isinstance(who.get("results"), dict):
        ar, quotes, when = who["results"], checked_quotes(who["results"], section), _when(who["results"].get("filed"))
    kind_word = "results filing" if ar is who.get("results") and ar else "annual report"
    if quotes:
        sid = doc.source(f"{name}, {kind_word}, filed {when}", date=str(ar.get("filed"))[:10], link=ar.get("link") or f"/stocks/{sym}")         # type: ignore[union-attr]
        for i in range(0, len(quotes), MOST_QUOTES):
            blocks.append({"kind": "quote", "items": [{"text": q["text"], "speaker": f"{short}, {kind_word}, page {q['page']}", "source": sid} for q in quotes[i:i + MOST_QUOTES]]})
    events = []
    for f in sorted(who.get("filings") or [], key=lambda f: f.get("item_date") or "", reverse=True):
        if (f.get("line") in lines) or (ask == "auditor" and re.search(r"\bauditor", str(f.get("title") or ""), re.I)) or \
                (ask == "related_parties" and re.search(r"related party", str(f.get("title") or ""), re.I)):
            what = plain_title(f.get("title") or "")
            if what and f.get("item_date"):
                events.append({"date": _when(f["item_date"]), "what": what, "source": doc.source(f"{name}, filed with the exchange", date=str(f["item_date"])[:10],
                                                                                                 link=f.get("link") or f"/stocks/{sym}#filings")})
    if len(events) >= 2:
        blocks.append({"kind": "timeline", "title": f"{F.whose(short)} filings on {about}", "items": events[:6]})
    # line one: what was read and what it says, or that nothing was read; never a judgement
    if ask == "auditor":
        kind = next((m.group(1).lower() for q in quotes for m in [OPINION_KIND.search(q["text"])] if m), None)
        changes = [e for e in events if re.search(r"\bauditor", e["what"], re.I)]
        if quotes:
            verdict = (f"The auditor's report in {F.whose(short)} {kind_word} of {when} gives an {kind} opinion, in the words quoted below." if kind in ("unmodified", "unqualified", "adverse")
                       else f"The auditor's report in {F.whose(short)} {kind_word} of {when} gives a {kind}, in the words quoted below." if kind
                       else f"Here is what the auditor's report in {F.whose(short)} {kind_word} of {when} says; its words don't name the kind of opinion.")
        else:
            verdict = f"FinLit hasn't read the auditor's report in {F.whose(short)} newest annual report."
        verdict += (f" Its exchange filings show an auditor's change, the latest on {changes[0]['date']}." if changes else
                    " No auditor's resignation or change is among its exchange filings of the last two years.")
    elif quotes:
        lead = {"contingent": f"{F.whose(short)} annual report of {when} lists these contingent liabilities, in its own words.",
                "related_parties": f"{F.whose(short)} annual report of {when} describes its related-party transactions in these words.",
                "risks": f"{F.whose(short)} annual report of {when} names these risks to its business; the first is quoted first.",
                "management": f"{F.whose(short)} annual report of {when} says this about its board and management."}[ask]
        verdict = lead
    else:
        verdict = f"FinLit hasn't read what {F.whose(short)} newest annual report says on {about}."
    if ask == "risks" and not quotes and isinstance(who.get("call"), dict):
        cq = checked_quotes(who["call"], "risks", MOST_QUOTES)
        if cq:
            sid = doc.source(f"{name}, earnings call transcript, {_when(who['call'].get('filed'))}", date=str(who["call"].get("filed"))[:10], link=who["call"].get("link") or f"/stocks/{sym}")
            blocks.append({"kind": "quote", "items": [{"text": q["text"], "speaker": f"{short}'s management, earnings call, page {q['page']}", "source": sid} for q in cq]})
            verdict += " On its latest earnings call, management named the risks quoted below."
    if ask == "management" and events and not quotes:
        verdict = f"{F.whose(short)} exchange filings record these changes to its board and management; FinLit holds no list of its directors."
    if not blocks:
        return None
    nothold = {"contingent": "FinLit doesn't judge whether any of these is material; the annual report's notes give each amount and its status.",
               "related_parties": "FinLit doesn't judge whether a transaction is worth knowing; the annual report's note lists each related party and amount.",
               "auditor": "FinLit quotes the auditor's own words and doesn't call the accounts clean or otherwise.",
               "risks": "FinLit doesn't rank these risks or say how likely each is: they are the company's own list.",
               "management": "FinLit doesn't hold a list of directors and managers, or a record of how they did."}[ask]
    blocks.append({"kind": "nothold", "text": nothold})
    scope = f"From {F.whose(short)} own documents: " + (f"its {kind_word} of {when}" if quotes else "its notices to the exchange") + \
        (" and its notices to the exchange of the last two years." if quotes and events else ".")
    return _finish("report", sym, name, doc, verdict, scope, blocks,
                   (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", f"How has {short} changed over the last five years?"))
