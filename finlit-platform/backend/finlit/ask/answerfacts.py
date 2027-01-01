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
from datetime import date
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F

ROWS = 6
GREW_MIN = 1.0                               # what grew most is said among segments of at least 1% of the total: a tiny one's change is noise                                    # rows a table shows on Auto
UNDER = 0.1                                 # a share below this, a tenth of a percent, is said in words, never as "0.0%"
LITTLE = "less than a tenth of a percent"


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _finish(kind: str, sym: str, name: str, doc: Any, verdict: str, scope: str, blocks: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str]) -> Dict[str, Any]:
    """The document: verdict, scope, the blocks held, the sources its figures and blocks use, the follow-ups."""
    held = [b for b in blocks if b]
    used = {i for b in held for i in D._cell_ids(b)} | set(D.refs(verdict)) | set(D.refs(scope))
    todo = list(used)                                      # what a figure is worked out from stays with it, all the way down
    while todo:
        for j in (doc.cells[todo.pop()].get("derived") or {}).get("inputs", []):
            if j not in used:
                used.add(j)
                todo.append(j)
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


_PARTS = ((95, "nearly all"), (80, "most"), (72, "about three-quarters"), (62, "about two-thirds"), (55, "over half"), (45, "about half"),
          (38, "about two-fifths"), (30, "about a third"), (22, "about a quarter"), (17, "about a fifth"), (0, "the largest part"))


def about_part(pct: float) -> str:
    """A share in words for a chart's title, the finding said plainly ("about half"), the exact figure staying in the table. Pure: tested."""
    return next(w for floor, w in _PARTS if pct >= floor)


def _year_before(label: str, labels: Sequence[str]) -> Optional[str]:
    """The same period a year earlier among the labels ("FY26" -> "FY25", "Sep 2026" -> "Sep 2025", "Q2 FY27" -> "Q2 FY26"), or None."""
    m = re.search(r"(?:(?<=FY)(\d{2})|(\d{4}))(?!.*\d)", label)
    if not m:
        return None
    digits = m.group(1) or m.group(2)
    was = f"{int(digits) - 1:0{len(digits)}d}"
    out = label[:m.start()] + was + label[m.end():]
    return out if out in labels else None


def _pick(segs: Sequence[Dict[str, Any]], key: str, i: int, basis: Optional[str]) -> List[Tuple[str, Dict[str, Any]]]:
    """(name, cell) of each segment with a read figure in the period, of the basis asked (any basis when None)."""
    out = []
    for s in segs:
        c = ((s.get(key) or [])[i:i + 1] or [{}])[0]
        nm = _segment_name(s.get("segment") or "")
        if nm and _num(c.get("revenueCr")) is not None and c["revenueCr"] >= 0 and (basis is None or c.get("basis") == basis):
            out.append((nm, c))
    return out


def _choose(part: Dict[str, Any]) -> Optional[Tuple[str, int, str, Optional[str]]]:
    """(key, index, label, basis) of the table to show: the newest full year, else quarter, with two segments of the group (consolidated);
    only when no period has that, the newest with two of the company alone (standalone, or a basis not said)."""
    for basis in ("consolidated", None):
        for key in ("years", "quarters"):
            for i, label in enumerate(part.get(key) or []):
                got = _pick(part.get("segments") or [], key, i, basis)
                if len(got) >= 2:
                    said = basis or next((c.get("basis") for _, c in got if c.get("basis") in D.BASES), None)
                    return key, i, label, said
    return None


def _kind_table(doc: Any, sym: str, name: str, short: str, part: Dict[str, Any], kind: str) -> Optional[Dict[str, Any]]:
    """One kind's cells and table: the group's (consolidated) segment table of the newest full year, else quarter; the company's alone only
    where FinLit has read no group table. Each segment's revenue, their sum, each one's share of that sum, and its change on the same period a
    year earlier (same basis), all worked from the cells shown. None with fewer than two segments read."""
    chosen = _choose(part)
    if chosen is None:
        return None
    key, i, period, basis = chosen
    labels = part.get(key) or []
    pick_basis = "consolidated" if basis == "consolidated" else None
    tag = "b" if kind == "business" else "g"

    def src_of(c: Dict[str, Any], label: str) -> str:
        doc_, src = c.get("document") or {}, c.get("src") or {}
        return doc.source(str(src.get("doc") or f"{name}, segment information, {label}"), date=str(doc_.get("filed") or "")[:10],
                          page=doc_.get("page") if isinstance(doc_.get("page"), int) else None, link=src.get("url") or doc_.get("link") or f"/stocks/{sym}")

    got = []
    for n, (nm, c) in enumerate(_pick(part.get("segments") or [], key, i, pick_basis)):
        b = c.get("basis") if c.get("basis") in D.BASES else None
        got.append((nm, doc.put(f"{tag}.{n}", D.cell(round(c["revenueCr"], 1), "inr_cr", period, src_of(c, period), b))))
    before = _year_before(period, labels)
    was = {nm: c for nm, c in _pick(part.get("segments") or [], key, labels.index(before), pick_basis)} if before else {}
    # a segment read in the period before but blank in this one: its share would be of a smaller total, so no shares are worked out
    have = {nm for nm, _ in got}
    earlier = [lb for lb in (labels[i + 1] if i + 1 < len(labels) else None, before) if lb]
    unread = sorted({nm for lb in earlier for nm, _c in _pick(part.get("segments") or [], key, labels.index(lb), pick_basis)} - have)
    if not unread:
        doc.put(f"{tag}.total", D.derive("sum", "the segments' revenue added up", [c for _, c in got], doc.cells, "inr_cr", period))
    rows, changed = [], False
    for nm, cid in sorted(got, key=lambda g: -doc.cells[g[1]]["value"]):
        cells: Dict[str, Any] = {"seg": {"text": nm}, "rev": {"cell": cid}}
        if unread:
            cells["share"] = {"blank": "No share: FinLit hasn't read every segment for this period."}
        else:
            share = doc.put(f"{cid}.share", D.derive("share", "the segment's revenue as a part of the segments' total", [cid, f"{tag}.total"], doc.cells, "pct", period))
            cells["share"] = {"cell": share} if doc.cells[share]["value"] >= UNDER else {"text": LITTLE}
        old = was.get(nm)
        if old and old["revenueCr"] > 0 and (old.get("basis") == doc.cells[cid].get("basis")):
            pid = doc.put(f"{cid}.was", D.cell(round(old["revenueCr"], 1), "inr_cr", before, src_of(old, before), doc.cells[cid].get("basis")))
            cells["chg"] = {"cell": doc.put(f"{cid}.chg", D.derive("growth", f"the change on {before}", [cid, pid], doc.cells, "pct", period, signed=True))}
            changed = True
        else:
            cells["chg"] = {"blank": f"FinLit hasn't read {nm} for {before}." if before else "FinLit hasn't read the year before."}
        rows.append({"good": "none", "cells": cells})
    head = "Segment" if kind == "business" else "Region"
    title = f"{F.whose(short)} revenue by {'segment' if kind == 'business' else 'geography'}, {period}"
    cols = [{"key": "seg", "label": head, "type": "text", "priority": 1}, {"key": "rev", "label": "Revenue", "type": "money", "priority": 1}]
    if unread:
        for r in rows:
            r["cells"].pop("share", None)
    else:
        cols.append({"key": "share", "label": "Share", "type": "percent", "priority": 1})
    if changed:
        cols.append({"key": "chg", "label": f"Change on {before}", "type": "percent", "priority": 2})
    else:
        for r in rows:
            r["cells"].pop("chg", None)
    big = [r for r in rows if "cell" in r["cells"].get("chg", {}) and "cell" in r["cells"].get("share", {}) and doc.cells[r["cells"]["share"]["cell"]]["value"] >= GREW_MIN]
    grew = max(big, key=lambda r: doc.cells[r["cells"]["chg"]["cell"]]["value"], default=None)
    moved = None
    if not unread and rows and all("cell" in r["cells"].get("chg", {}) for r in rows):   # every segment read both years: the rupees moved
        was_ids = [f"{r['cells']['rev']['cell']}.was" for r in rows]
        doc.put(f"{tag}.wastotal", D.derive("sum", f"the segments' revenue added up, {before}", was_ids, doc.cells, "inr_cr", before))
        doc.put(f"{tag}.dtotal", D.derive("difference", f"the change in the segments' revenue on {before}", [f"{tag}.total", f"{tag}.wastotal"], doc.cells, "inr_cr", period))
        doc.put(f"{tag}.dsize", D.derive("size", "the size of that change", [f"{tag}.dtotal"], doc.cells, "inr_cr", period))
        for r in rows:
            cid = r["cells"]["rev"]["cell"]
            doc.put(f"{cid}.d", D.derive("difference", f"the segment's change on {before}", [cid, f"{cid}.was"], doc.cells, "inr_cr", period))
        top = max(rows, key=lambda r: abs(doc.cells[f"{r['cells']['rev']['cell']}.d"]["value"]))
        cid = top["cells"]["rev"]["cell"]
        doc.put(f"{cid}.dsize", D.derive("size", "the size of the segment's change", [f"{cid}.d"], doc.cells, "inr_cr", period))
        moved = top["cells"]
    return {"kind": "table", "title": title, "columns": cols, "rows": rows[:ROWS], "period": period, "basis": basis, "top": rows[0]["cells"],
            "n": len(rows), "grew": grew["cells"] if grew else None, "before": before, "unread": unread, "moved": moved, "tag": tag}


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
    if not biz and not geo:                                # nothing read: why, from the route's own reason, and where FinLit looked
        why = missing.get("business") if isinstance(missing.get("business"), dict) else {}
        d = (why.get("document") or {}) if isinstance(why, dict) else {}
        filed = _when(str(d.get("filed") or "")[:10]) if d.get("filed") else ""
        reason = why.get("reason") if isinstance(why, dict) else None
        verdict = (f"FinLit found no segment table it could read in {F.whose(short)} results filing of {filed}. A company with one reportable "
                   "segment prints none." if reason == "not_printed" and filed else
                   f"FinLit keeps {F.whose(short)} results filing of {filed} but hasn't read its segments yet." if reason == "not_read" and filed else
                   f"FinLit hasn't read {F.whose(short)} revenue by segment yet.")
        src = doc.source(f"{name}, results filing", date=str(d.get("filed") or "")[:10] or None,
                         link=d.get("link") or f"/stocks/{sym}#filings")
        return _finish("measure", sym, name, doc, verdict, f"From the results filings FinLit keeps for {short}.",
                       [{"kind": "nothold", "text": "A company prints its revenue by segment in its quarterly results and its annual report.", "source": src}],
                       (f"How were {F.whose(short)} latest results?", f"How has {short} changed over the last five years?", f"Who owns {short}?"))
    first = biz if (biz and (want_biz or not geo)) else geo
    kind_word = "segment" if first is biz else "region"
    lead = first["top"]
    alone = first["basis"] != "consolidated"
    group_unread = alone and who.get("subsidiaries") is True       # a group whose own (consolidated) split FinLit hasn't read
    if group_unread:
        verdict = (f"FinLit hasn't read {F.whose(short)} revenue by {kind_word} for the whole group, its subsidiaries included. The split below is "
                   "of the company alone.")
        for part in (biz, geo):
            if part and part["basis"] != "consolidated":
                part["title"] += ", of the company alone, without its subsidiaries"
    else:
        whose_ = f"{F.whose(short)} largest {kind_word}" + (" of the company alone, without its subsidiaries," if alone and who.get("subsidiaries") is not False else "")
        verdict = (f"{lead['seg']['text']} was {whose_} in {first['period']}, with {{{lead['share']['cell']}}} of the revenue its {kind_word}s added "
                   f"up to ({{{lead['rev']['cell']}}}).") if "cell" in lead.get("share", {}) else \
            f"{lead['seg']['text']} was {whose_} in {first['period']}, with {{{lead['rev']['cell']}}} of revenue."
    if first["unread"]:
        miss = ", ".join(first["unread"][:-1]) + (" and " if len(first["unread"]) > 1 else "") + first["unread"][-1]
        verdict += f" FinLit hasn't read {miss} for {first['period']}, so no shares are worked out."
    other = geo if first is biz else biz
    if other and (want_geo if other is geo else want_biz):
        top = other["top"]
        if "cell" in top.get("share", {}):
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
            blocks.append({k: v for k, v in part.items() if k not in ("period", "basis", "top", "n", "grew", "before", "unread", "moved", "tag")})
    if biz and biz.get("grew") and not group_unread:
        g = biz["grew"]
        blocks.extend(_grew_points(doc, who, biz, g))
    if biz and biz["n"] >= 3 and not (group_unread and biz["basis"] != "consolidated"):
        rows = [r for r in biz["rows"] if "cell" in r["cells"].get("share", {})]
        if len(rows) >= 3:
            src = doc.cells[rows[0]["cells"]["rev"]["cell"]]["source"]
            top_pct = doc.cells[rows[0]["cells"]["share"]["cell"]]["value"]
            blocks.insert(1, {"kind": "chart", "form": "bar", "title": f"{rows[0]['cells']['seg']['text']} brings in {about_part(top_pct)} of {F.whose(short)} segment revenue, {biz['period']}", "unit": "pct",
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


def _grew_points(doc: Any, who: Mapping[str, Any], biz: Dict[str, Any], g: Dict[str, Any]) -> List[Dict[str, Any]]:
    """What grew most on the year before, and what the company's own results filing or call says about that segment (a checked quote naming
    it), never an explanation of FinLit's own. None when no change was worked out."""
    seg = g["seg"]["text"]
    items: List[Dict[str, Any]] = []
    m, tag = biz.get("moved"), biz.get("tag")
    if m and doc.cells[f"{tag}.dtotal"]["value"] != 0:      # first, the rupees: the segment that moved the most, as part of the total's change
        cid = m["rev"]["cell"]
        up, its_up = doc.cells[f"{tag}.dtotal"]["value"] > 0, doc.cells[f"{cid}.d"]["value"] > 0
        mv = m["seg"]["text"]
        if up == its_up:
            claim, meaning = (f"{mv} brought {{{cid}.dsize}} of the {{{tag}.dsize}} {'rise' if up else 'fall'}.",
                              f"Of the change in the segments' revenue on {biz['before']}, added up.")
        else:
            claim, meaning = (f"{mv} {'rose' if its_up else 'fell'} by {{{cid}.dsize}} on {biz['before']}.",
                              f"The segments' revenue added up {'rose' if up else 'fell'} by {{{tag}.dsize}}.")
        items.append({"claim": claim, "meaning": meaning, "source": doc.cells[cid]["source"]})
    items.append({"claim": f"{seg} grew the fastest on {biz['before']}: {{{g['chg']['cell']}}}.", "source": doc.cells[g["chg"]["cell"]]["source"]})
    rows = [r["cells"] for r in biz["rows"] if "cell" in r["cells"].get("chg", {}) and r["cells"] is not g and "cell" in r["cells"].get("share", {})
            and doc.cells[r["cells"]["share"]["cell"]]["value"] >= GREW_MIN]
    if rows:
        low = min(rows, key=lambda c: doc.cells[c["chg"]["cell"]]["value"])
        word = "grew the slowest" if doc.cells[low["chg"]["cell"]]["value"] >= 0 else "fell the most"
        items.append({"claim": f"{low['seg']['text']} {word} on {biz['before']}: {{{low['chg']['cell']}}}.", "source": doc.cells[low["chg"]["cell"]]["source"]})
    said: Optional[Dict[str, Any]] = None
    for what in ("results", "call"):
        art = who.get(what) if isinstance(who.get(what), dict) else None
        if not art:
            continue
        for section in ((art.get("article") or {}).get("sections") or {}):
            q = next((q for q in checked_quotes(art, section, 20) if re.search(rf"\b{re.escape(seg)}\b", q["text"], re.I)), None)
            if q:
                sid = doc.source(f"{who['name']}, {'results filing' if what == 'results' else 'earnings call transcript'}, {_when(art.get('filed'))}",
                                 date=str(art.get("filed") or "")[:10], page=q["page"], link=art.get("link") or f"/stocks/{who['symbol']}")
                said = {"text": q["text"], "speaker": f"{who.get('short') or who['name']}, {'results filing' if what == 'results' else 'earnings call'}, page {q['page']}",
                        "source": sid, "about": seg}
                break
        if said:
            break
    out: List[Dict[str, Any]] = [{"kind": "points", "title": f"What changed on {biz['before']}", "items": items}] if len(items) >= 2 else []
    if said:
        out.append({"kind": "quote", "items": [said]})
    return out


WORD_NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


# ------------------------------------------------------------------------------------------------ COM-37: the next results and the record date
DATES = re.compile(r"\bnext (?:quarterly |q[1-4] )?results?\b|\bresults? date\b|\bwhen (?:are|is|will|do|does)\b.*\bresults?\b|\bboard meeting\b|"
                   r"\brecord dates?\b|\bbook closure\b|\b(?:ex-?)?dividend dates?\b|\bwhen (?:does|do|will) .{1,40}? report\b(?! card)", re.I)
RECORD = re.compile(r"\brecord dates?\b|\bbook closure\b", re.I)
# the company's own notice of a board meeting that will consider results (SEBI LODR Regulation 29): not its outcome, not another purpose
_MEETING = re.compile(r"\bboard meeting\b|\bmeeting of the board\b", re.I)
_FOR_RESULTS = re.compile(r"\b(?:financial |audited |unaudited )?results?\b", re.I)
_NOT_NOTICE = re.compile(r"\boutcome\b|\bheld on\b(?!.*\bto be held\b)|\bconcluded\b|\bpostal ballot\b", re.I)
_CHANGED = re.compile(r"\bre-?scheduled\b|\bpostponed\b|\bpreponed\b|\bcancel\w*\b|\brevised date\b|\bchange in (?:the )?date\b", re.I)


def meeting_notice(category: str, title: str, lead: str, filed: Any) -> Optional[Dict[str, Any]]:
    """{"on", "changed"} when a filing is the company's notice of a board meeting to consider its results, with the first date after the filing
    day its words name; None for any other filing (an outcome, a meeting for another purpose) or a notice that names no later date. Pure: tested."""
    from ..myinvest.week import after
    text = f"{title} {lead[:600]}"
    is_notice = (category or "").lower().startswith("board meeting") or bool(_MEETING.search(text))
    if not is_notice or not _FOR_RESULTS.search(text) or _NOT_NOTICE.search(title or "") or (category or "").lower().startswith("outcome"):
        return None
    on = after(text, filed)                                # after() leaves out the end of the period a notice is about (its one home)
    return {"on": on, "changed": bool(_CHANGED.search(text))} if on else None


def _last_dividend(events: Any, today: Any) -> Optional[Dict[str, Any]]:
    """{"amount" (rupees a share, as announced), "ex"} of the last dividend gone ex, from the company page's corporate actions
    (normalize/events.py: the date is the ex-date); None when none is held. Pure."""
    acts = (events or {}).get("actions") if isinstance(events, dict) else None
    divs = [a for a in acts or [] if isinstance(a, dict) and "dividend" in str(a.get("type") or "").lower() and a.get("date")
            and _num(a.get("amount")) and str(a["date"])[:10] <= today.isoformat()]
    if not divs:
        return None
    a = max(divs, key=lambda x: str(x["date"]))
    return {"amount": round(float(a["amount"]), 2), "ex": str(a["date"])[:10]}


def _rupees(v: float) -> str:
    """The rupee unit that shows paise only when there are any: "₹22", "₹19,100", but "₹1,114.85"."""
    return "inr0" if abs(round(v, 2) - round(v)) < 0.005 else "inr"


def _when(d: Any) -> str:
    return D.day(d.isoformat() if hasattr(d, "isoformat") else d)


def dates(who: Mapping[str, Any], question: str, today: Any) -> Optional[Dict[str, Any]]:
    """COM-37: line one gives the next board meeting for results, or that none is announced; the last results date beside it; and, when asked,
    the record date (the next, else the latest) from the company's exchange filings. The company's own notice is read first and named; the
    results calendar is the second source. Dates as announced, never guessed. `who`: symbol, name, short, `calendar` (the results calendar's
    dates for the company, past and coming), `filings` (its exchange filings of the last months: item_date, title, lead, category, link),
    `filed_to` (the newest filing day FinLit has read for it)."""
    from ..myinvest.week import record_event
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    doc = F._Doc(sym)
    unread, heads = _feed_unread(who), "the headings of " if who.get("headings") else ""          # its page lists the notices by heading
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
        upto = who.get("filed_to") or today
        verdict = (f"FinLit couldn't read {F.whose(short)} notices to the exchange just now, so it has no date for the next results." if unread else
                   f"FinLit has no date for the next results yet: it found none in {heads}{F.whose(short)} notices to the exchange up to {_when(upto)}.")
    if past:
        verdict += f" Its last results came on {_when(past[0])}."
        by_notice = next((f for f, n in notices if n["on"] == past[0]), None)
        rows.append({"good": "none", "cells": {"what": {"text": "Last results meeting"}, "on": {"text": _when(past[0])},
                                               "from": {"text": f"Its notice of {_when(by_notice['item_date'])}" if by_notice else "Results calendar"}}})
    found: List[Tuple[Any, Dict[str, Any]]] = []
    said_rd, rd_row = "", None
    asks_rd = bool(RECORD.search(question or ""))
    if asks_rd:
        want_div = bool(re.search(r"\bdividends?\b", question or "", re.I))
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
            rd_row = {"good": "none", "cells": {"what": {"text": what if ahead else f"{what}, most recent"}, "on": {"text": _when(on)},
                                                "from": {"text": f"Its filing of {_when(f['item_date'])}"}}}
            said_rd = f" The {what.lower()} is {_when(on)}." if ahead else f" No {what.lower()} is announced; the last was {_when(on)}."
        else:
            said_rd = f" No {what.lower()} is announced in its filings." if not unread else " Nor can it say whether a record date is announced."
    div = _last_dividend(who.get("events"), today)
    said_div, rd, looked = "", None, ""
    if div:
        sid = doc.source(f"FinLit company page, corporate actions, {name}", date=div["ex"], link=f"/stocks/{sym}#events")
        doc.put("div", D.cell(div["amount"], _rupees(div["amount"]), f"ex-date {_when(div['ex'])}", sid))
        rd = next((on for on, _f in found if on < today and abs((on - date.fromisoformat(div["ex"])).days) <= 7), None)
        if rd:                                             # the last record date is the dividend's own: said once, with it
            said_rd, rd_row = (said_rd if said_rd.startswith(" The ") else ""), (rd_row if said_rd.startswith(" The ") else None)
        said_div = f" Its last dividend was {{div}} a share, ex-date {_when(div['ex'])}" + (f", record date {_when(rd)}." if rd else ".")
        srcs.append(sid)
    if asks_rd and not re.search(r"\bresults?\b|\bboard meeting\b", question or "", re.I):
        if rd and not said_rd:                             # none to come: say so first, then the last, with its dividend
            said_rd, said_div = (" No record date for a dividend is announced;", said_div.replace(" Its last", " its last")) if not unread else (f" FinLit couldn't read {F.whose(short)} notices to the exchange just now.", said_div)
        if unread and said_rd.startswith(" Nor"):
            said_rd = f" FinLit couldn't read {F.whose(short)} notices to the exchange just now, so it can't say whether a record date is announced."
        verdict = (said_rd + said_div).strip() or verdict  # the question is the record date: line one answers it; the results dates stay in the table
    else:
        verdict += said_rd + said_div
        if not own and not cal and D.words_in(verdict, doc.cells) > F.VERDICT_WORDS:          # both parts asked stay in line one: where it looked goes to the scope
            verdict = f"FinLit has no date for the next results yet.{said_rd}{said_div}" if not unread else f"FinLit couldn't read {F.whose(short)} notices to the exchange just now, so it has no date for its next results or a record date.{said_div}"
            looked = "" if unread else f" It looked in {heads}{F.whose(short)} notices to the exchange up to {_when(who.get('filed_to') or today)}."
    if rd_row:
        rows.append(rd_row)
    if div:
        same = bool(rd and rd.isoformat() == div["ex"])
        rows.append({"good": "none", "cells": {"what": {"text": "Last dividend, ex-date" + (" and record date" if same else "")},
                                               "on": {"text": _when(div["ex"])}, "from": {"text": "Corporate actions" + (" and its record-date filing" if rd else "")}}})
    scope = (f"Dates as {short} announced them to the exchange, read on {_when(today)}." if not unread else "Dates as FinLit's results calendar and company page give them.") + f" A date not yet announced is never guessed.{looked}"
    table = {"kind": "table", "title": f"{F.whose(short)} dates", "columns": [{"key": "what", "label": "Event", "type": "text", "priority": 1},
             {"key": "on", "label": "Date", "type": "date", "priority": 1}, {"key": "from", "label": "Where it is from", "type": "text", "priority": 2}],
             "rows": rows, "sources": srcs} if len(rows) >= 2 and srcs else None
    blocks: List[Optional[Dict[str, Any]]] = [table]
    if not srcs:                                           # nothing announced: line one says so already (the coordinator, 27 Dec); where it will appear, with what was read
        blocks.append({"kind": "nothold", "text": ("Please ask again in a few minutes. " if unread else "") + f"The date appears among {F.whose(short)} exchange filings once the company files it.",
                       "source": doc.source(f"{name}, exchange filings", link=f"/stocks/{sym}#filings")})
    if srcs:
        meets = own[1]["on"] if own else (cal[0] if cal else None)
        blocks.append({"kind": "watch", "items": [{"measure": f"What to watch: the results themselves, on {_when(meets)}",
                                                   "text": "What the board decides, a dividend included, is filed with the exchange that day."}]}
                      if meets else None)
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
    "risks": ("risks", "the risks it names", (), re.compile(r"\b(?:main |key |biggest )risks\b|\b(?:its|the company's|the stock's) (?:main |key |biggest )?risks\b|\brisks? (?:to|facing|for) (?:the |this |its |\w+'s? )?(?:company|business|firm)\b|\brisk factors\b|\bbusiness risks?\b", re.I)),
    "management": ("governance", "who runs it", ("Management change",),
                   re.compile(r"\bwho (?:runs|manages|leads)\b|\bmanagement\b|\b(?:ceo|cfo|md|managing director|chairman|chairperson|board of directors)\b|\btrack record\b", re.I)),
}
SECTION = {"contingent": "contingent liabilities note", "related_parties": "related-party note", "risks": "risks section",
           "management": "corporate governance report", "auditor": "auditor's report"}
LOOK_FOR = {"contingent": ("What this note is, and what to look for", "It lists sums the company may have to pay if a case, a claim or a guarantee goes against it. Set the total "
                           "against its net worth and a year's profit, and see whether it grew over the year."),
            "related_parties": ("What this note is, and what to look for", "It lists dealings with promoters, directors and group companies. See how large they are against sales, whether loans or "
                                "guarantees go to promoter companies, and whether the terms are said to be at market prices.")}
_AR_FILING = re.compile(r"\bannual report\b", re.I)
_NOT_AR = re.compile(r"\bintimation\b|\bnewspaper\b|\bnotice of\b|\bbusiness responsibility\b|\bbrsr\b", re.I)


def listed_report(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """The newest annual report among the company's exchange filings that is newer than the one FinLit has read (or any, when none is read),
    with its link; None when no such filing is listed. Pure: tested."""
    read = str((who.get("annual") or {}).get("filed") or "")[:10] if isinstance(who.get("annual"), dict) else ""
    for f in sorted([f for f in who.get("filings") or [] if f.get("item_date") and f.get("link")], key=lambda f: f["item_date"], reverse=True):
        words = f"{f.get('category') or ''} {f.get('title') or ''}"
        if _AR_FILING.search(words) and not _NOT_AR.search(words) and str(f["item_date"])[:10] > read:
            return f
    return None


WHERE = {"contingent": "the notes to the accounts in its annual report", "related_parties": "the related-party note in its annual report",
         "management": "the corporate governance report in its annual report", "auditor": "its annual report, before the accounts",
         "risks": "the directors' report in its annual report"}
MOST_QUOTES = 3                              # a quote block holds three; a second holds the rest, to six
OPINION_KIND = re.compile(r"\b(unmodified|unqualified|qualified|adverse)\s+(?:audit\s+)?(opinion|conclusion)\b|\b(disclaimer)\s+of\s+(opinion|conclusion)\b", re.I)
_NEGATED = re.compile(r"\b(?:not|no|never|nor|neither|without|any)\b[^.;]{0,40}$", re.I)
_SAME = {"unqualified": "unmodified"}


def opinion_kind(texts: Sequence[str], word: str = "opinion") -> Optional[str]:
    """The kind of the auditor's opinion (or, in a results filing's limited review, its conclusion) as its own words name it: "unmodified",
    "qualified", "adverse" or "disclaimer", only where the word stands as "<kind> opinion" (or "disclaimer of opinion"), not negated ("does not
    contain any qualified opinion"); None when none is named, or two different kinds are. `word`: "opinion" or "conclusion". Pure: tested."""
    kinds = set()
    for t in texts:
        for m in OPINION_KIND.finditer(t or ""):
            kind, what = (m.group(1) or m.group(3)).lower(), (m.group(2) or m.group(4)).lower()
            if what != word or _NEGATED.search(t[:m.start()]):
                continue
            kinds.add(_SAME.get(kind, kind))
    return kinds.pop() if len(kinds) == 1 else None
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


_MODAL = re.compile(r"\b(?:could|may|might|would|can|will|is likely to|are likely to)\b", re.I)
NAME_WORDS = 8


# the words before "could"/"may" are a condition, not a risk: "If the rupee weakens, margins may ..."; "Any delay in approvals may ..." stays a name
_CONDITION = re.compile(r"^(?:if|when|whenever|where|should|unless|in case|in the event|whether|once|as long as)\b|,|\b(?:is|are|was|were|has|have|had|does|do|did)\b", re.I)


def risk_name(quote: str, point: str = "") -> Tuple[str, str]:
    """(the risk's name, what the sentence says it could affect), both in the filing's own words: the words before its first "could", "may"
    ... when they are two to eight words and hold no figure, else the article's own point when that is that short; ("", "") when neither is
    short enough to stand whole. Never cut mid-phrase. Pure: tested."""
    q = " ".join(str(quote or "").split()).strip(" .")
    m = _MODAL.search(q)
    if m:
        name, rest = q[:m.start()].strip(" ,;:-"), q[m.start():].strip(" .")
        if 2 <= len(name.split()) <= NAME_WORDS and not re.search(r"\d", name) and not _CONDITION.search(name):
            return name, (rest if not re.search(r"\d", rest) and len(rest.split()) <= 25 else "")
    pt = " ".join(str(point or "").split()).strip(" .")
    if 2 <= len(pt.split()) <= NAME_WORDS and not re.search(r"\d", pt):
        return pt, ""
    return "", ""


def _lower(s: str) -> str:
    return s if len(s) > 1 and s[1].isupper() else s[:1].lower() + s[1:]


def risks(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """COM-41: the risks the company's own annual report names, as it lists them and never ranked: line one "names {n} risks; the first
    three it lists are ..."; a table of four to six, each named whole in its own words with what it says the risk could affect, and FinLit's
    figure beside a risk where one is held (with its own source); the quotes; the industry report's risks as a second, separate table. `who`:
    as words(), plus `risk_figures` ([{match (a word of the risk), label, value, unit, period, source: {name, link, date}}]) and `industry`
    ({name, link, date, risks: [{risk, says}]})."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    ar = who.get("annual") if isinstance(who.get("annual"), dict) else None
    allq = checked_quotes(ar, "risks", 20)
    if not allq:
        call_said = isinstance(who.get("call"), dict) and checked_quotes(who["call"], "risks", MOST_QUOTES)
        ind = None if call_said else _industry_table(who, F._Doc(sym))
        if ind is None:
            return words(who, "risks", question, plain=True)
        doc = F._Doc(sym)
        ind = _industry_table(who, doc)
        return _finish("report", sym, name, doc, f"FinLit hasn't read the risks section of {F.whose(short)} annual report yet. The risks below are "
                       f"those FinLit's industry report names for {who['industry']['name']}, not the company's own.", f"From FinLit's industry report on {who['industry']['name']}.",
                       [ind, {"kind": "nothold", "text": "FinLit doesn't rank these risks or say how likely each is."}],
                       (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", f"How has {short} changed over the last five years?"))
    doc = F._Doc(sym)
    art = ar or {}
    for p in ((art.get("article") or {}).get("sections") or {}).get("risks") or []:
        for q in allq:
            if " ".join(str((p or {}).get("quote") or "").split()).strip(' "“”') == q["text"]:
                q["point"] = str((p or {}).get("point") or "")
    when = _when(art.get("filed"))
    sid = doc.source(f"{name}, annual report", date=str(art.get("filed"))[:10], page=allq[0]["page"], link=art.get("link") or f"/stocks/{sym}")
    doc.put("n", D.cell(len(allq), "count", f"annual report of {when}", sid))
    n_words = WORD_NUMBERS[len(allq)] if len(allq) < len(WORD_NUMBERS) else "{n}"          # "names four risks": a count in words (the coordinator, 27 Dec)
    named = [(q, *risk_name(q["text"], q.get("point", ""))) for q in allq]
    figs = [f for f in who.get("risk_figures") or [] if isinstance(f, dict) and _num(f.get("value")) is not None and f.get("source")]
    rows, pages = [], []
    for q, nm, affects in named:
        if not nm or len(rows) >= ROWS:
            continue
        cells: Dict[str, Any] = {"risk": {"text": nm}, "says": {"text": affects} if affects else {"blank": "Its words are quoted below."}}
        pages.append(doc.source(f"{name}, annual report", date=str(art.get("filed"))[:10], page=q["page"], link=art.get("link") or f"/stocks/{sym}"))
        f = next((f for f in figs if re.search(rf"\b{re.escape(str(f.get('match') or '~'))}", f"{nm} {affects}", re.I)), None)
        if f:
            fs = doc.source(f["source"]["name"], date=f["source"].get("date"), link=f["source"]["link"])
            cid = doc.put(f"fig.{len(rows)}", D.cell(float(f["value"]), f.get("unit") or "pct", str(f.get("period") or ""), fs))
            cells["fig"] = {"cell": cid}
            cells["what"] = {"text": str(f.get("label") or "")}
        rows.append({"good": "none", "cells": cells})
    first = [nm for _, nm, _ in named if nm][:3]
    if len(first) >= 2:
        first = [_its(x) for x in first]                   # line one speaks of the company; the table keeps its own words
        names = ", ".join(_lower(x) for x in first[:-1]) + f" and {_lower(first[-1])}"
        verdict = (f"{F.whose(short)} annual report of {when} names {n_words} risks: {names}." if len(allq) == len(first) else
                   f"{F.whose(short)} annual report of {when} names {n_words} risks; the first {'three' if len(first) == 3 else 'two'} it lists are {names}.")
        if len(verdict.split()) > 45:
            verdict = f"{F.whose(short)} annual report of {when} names {n_words} risks; the first it lists is {_lower(first[0])}."
    else:
        verdict = f"{F.whose(short)} annual report of {when} names {n_words} risks, in the words quoted below."
    blocks: List[Optional[Dict[str, Any]]] = []
    if len(rows) >= 2:
        cols = [{"key": "risk", "label": "Risk, in its words", "type": "text", "priority": 1},
                {"key": "says", "label": "What it says it could affect", "type": "text", "priority": 2}]
        with_fig = [r for r in rows if "fig" in r["cells"]]
        as_column = bool(with_fig) and len(with_fig) * 2 >= len(rows)      # a column only when at least half the rows have a figure
        notes = [(r["cells"]["risk"]["text"], r["cells"].pop("what")["text"], r["cells"]["fig"]["cell"]) for r in with_fig]
        if as_column:
            cols.insert(2, {"key": "fig", "label": "FinLit's figure", "type": "number", "priority": 2})
            for r in rows:
                r["cells"].setdefault("fig", {"blank": "FinLit holds no figure for this risk."})
        else:
            for r in rows:
                r["cells"].pop("fig", None)
        blocks.append({"kind": "table", "title": f"The risks {short} names, in the order it lists them", "columns": cols, "rows": rows, "sources": list(dict.fromkeys(pages))})
    else:
        notes = []
    quotes = [q for q, nm, affects in named if not (nm and affects)][:MOST_QUOTES]    # what the table can't give whole, in full
    if quotes:
        blocks.append({"kind": "quote", "items": [{"text": q["text"], "speaker": f"{short}, annual report, page {q['page']}",
                                                   "source": doc.source(f"{name}, annual report", date=str(art.get("filed"))[:10], page=q["page"],
                                                                        link=art.get("link") or f"/stocks/{sym}")} for q in quotes]})
    for nm, label, cid in notes[:2]:                       # the held figure, under the table, naming its risk
        blocks.append({"kind": "howtoread", "text": f"For {_lower(_its(nm))}: {_lower(label.rstrip('.'))} was {{{cid}}} in {doc.cells[cid]['period']}, by FinLit's figure. "
                       "It shows where the risk would touch the accounts, not how likely it is.", "source": doc.cells[cid]["source"]})
    blocks.append(_industry_table(who, doc))
    blocks.append({"kind": "nothold", "text": "FinLit doesn't rank these risks or say how likely each is: they are the company's own list."})
    scope = (f"From the risks section of {F.whose(short)} annual report of {when}, as FinLit read it, each risk checked on its page" +
             (", and FinLit's industry report, named apart." if blocks[-2] else "."))
    return _finish("report", sym, name, doc, verdict, scope, blocks,
                   (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", f"How has {short} changed over the last five years?"))


def _its(text: str) -> str:
    """A company's own words told by someone else: "loss of inventory at our stores" -> "at its stores". Pure."""
    return re.sub(r"\b(our|we|us)\b", lambda m: {"our": "its", "we": "it", "us": "it"}[m[0]], text)


def _industry_table(who: Mapping[str, Any], doc: Any) -> Optional[Dict[str, Any]]:
    """The risks FinLit's industry report names for the company's industry, as a separate table named as the industry's; None when not held."""
    ind = who.get("industry") if isinstance(who.get("industry"), dict) else None
    items = [r for r in (ind or {}).get("risks") or [] if r.get("risk") and not D.typed_figure(f"{r['risk']} {r.get('says') or ''}")][:ROWS]
    if not ind or len(items) < 2:
        return None
    sid = doc.source(f"FinLit industry report, {ind['name']}", date=ind.get("date"), link=ind.get("link") or "/learn")
    return {"kind": "table", "title": f"Risks FinLit's industry report names for {ind['name']}", "columns": [
        {"key": "risk", "label": "Risk", "type": "text", "priority": 1}, {"key": "says", "label": "What the report says", "type": "text", "priority": 2}],
        "rows": [{"good": "none", "cells": {"risk": {"text": r["risk"]}, "says": {"text": r.get("says")} if r.get("says") else {"blank": "No more is said."}}} for r in items],
        "sources": [sid]}


def _feed_unread(who: Mapping[str, Any]) -> bool:
    """Whether the company's exchange filings were not read this time (answersend._facts), which is never "FinLit holds none"."""
    return who.get("feed") == "unread" and not who.get("filings") and not who.get("filings_since")


def _no_filings(who: Mapping[str, Any]) -> str:
    """What stands where no filing of the company is there to say whether its auditor changed."""
    return (" FinLit couldn't read its exchange filings just now, so it can't say whether its auditor changed." if _feed_unread(who) else
            " FinLit holds none of its exchange filings yet, so it can't say whether its auditor changed.")


def _looked(who: Mapping[str, Any]) -> str:
    """What was looked through when the page itself was not read: the exchange filings, and up to which day."""
    days = [str(f["item_date"])[:10] for f in who.get("filings") or [] if f.get("item_date")]
    since = _when(who.get("filings_since")) if who.get("filings_since") else ""
    return "FinLit looked in the annual reports it has read" + (f" and in the {'headings of its ' if who.get('headings') else ''}notices to the exchange {f'from {since} ' if since else ''}up to {_when(max(days))}." if days else ".")


def _named_on_call(who: Mapping[str, Any]) -> str:
    """"Priya Nair is Titan's chief executive and managing director and Ashok Rao its chief financial officer", from the management list of its
    newest results call; "" when the call names neither."""
    from .answersaid import roles
    call = who.get("call") if isinstance(who.get("call"), dict) else {}
    named = roles([str(p) for p in (call or {}).get("pages") or []]) if (call or {}).get("filed") else {}
    head = next((n for n, r in named.items() if "chief executive" in r), "") or next((n for n, r in named.items() if "managing director" in r), "")
    money = next((n for n, r in named.items() if "chief financial officer" in r and n != head), "")
    whose = F.whose(str(who.get("short") or who["name"]))
    if head and money:
        return f"{head} is {whose} {named[head]}, and {money} its {named[money]}"
    return f"{head or money} is {whose} {named[head or money]}" if head or money else ""


def words(who: Mapping[str, Any], ask: str, question: str = "", plain: bool = False) -> Optional[Dict[str, Any]]:
    """COM-19, 25, 27, 28, 41: what the company's own annual report says on the topic, in its words, each quote checked on its page; the
    exchange filings of the kind as dated events; never a judgement ("material", "worth knowing", "clean"). `who`: symbol, name, short,
    `annual` (the newest annual report's checked article: kind, filed, link, article, pages), `results` (the newest results filing's, for the
    auditor), `filings` (its exchange filings FinLit holds: item_date, title, line, link), `filings_since` (the first filing day FinLit holds for it), `call` (the newest call's article, for risks)."""
    if ask == "risks" and not plain:
        return risks(who, question)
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
        sid = doc.source(f"{name}, {kind_word}", date=str(ar.get("filed"))[:10], link=ar.get("link") or f"/stocks/{sym}")         # type: ignore[union-attr]
        for i in range(0, len(quotes), MOST_QUOTES):
            blocks.append({"kind": "quote", "items": [{"text": q["text"], "speaker": f"{short}, {kind_word}, page {q['page']}", "source": sid} for q in quotes[i:i + MOST_QUOTES]]})
    events = []
    for f in sorted(who.get("filings") or [], key=lambda f: f.get("item_date") or "", reverse=True):
        if (f.get("line") in lines) or (ask == "auditor" and re.search(r"\bauditor", str(f.get("title") or ""), re.I)) or \
                (ask == "related_parties" and re.search(r"related party", str(f.get("title") or ""), re.I)):
            what = plain_title(f.get("title") or "")
            if what and f.get("item_date"):
                events.append({"date": _when(f["item_date"]), "on": str(f["item_date"])[:10], "what": what, "source": doc.source(f"{name}, filed with the exchange", date=str(f["item_date"])[:10],
                                                                                                 link=f.get("link") or f"/stocks/{sym}#filings")})
    if len(events) >= 2:
        blocks.append({"kind": "timeline", "title": f"{F.whose(short)} filings on {about}", "items": [{k: v for k, v in e.items() if k != "on"} for e in events[:6]]})
    # line one: what was read and what it says, or that nothing was read; never a judgement
    if ask == "auditor":
        review = kind_word == "results filing"            # a results filing's limited review gives a conclusion, never an opinion
        word = "conclusion" if review else "opinion"
        kind = opinion_kind([q["text"] for q in quotes], word)
        changes = [e for e in events if re.search(r"\bauditor", e["what"], re.I)]
        report = f"The auditor's {'limited review report' if review else 'report'} in {F.whose(short)} {kind_word} of {when}"
        if quotes:
            verdict = (f"{report} gives a disclaimer of {word}, in the words quoted below." if kind == "disclaimer" else
                       f"{report} gives an {kind} {word}, in the words quoted below." if kind in ("unmodified", "adverse") else
                       f"{report} gives a {kind} {word}, in the words quoted below." if kind else
                       f"Here is what the auditor's {'limited review report' if review else 'report'} in {F.whose(short)} {kind_word} of {when} says; "
                       f"its words don't name the kind of {word}.")
        else:
            verdict = f"FinLit hasn't read the auditor's report in {F.whose(short)} newest annual report yet."
        since = who.get("filings_since")
        held = f"since {_when(since)}" if since else "that FinLit holds"
        verdict += (f" Its exchange filings show an auditor's change, the latest on {changes[0]['date']}." if changes else
                    f" No auditor's resignation or change is among its exchange filings {held}." if since or who.get("filings") else
                    _no_filings(who))
    elif quotes:
        lead = {"contingent": f"{F.whose(short)} annual report of {when} lists these contingent liabilities, in its own words.",
                "related_parties": f"{F.whose(short)} annual report of {when} describes its related-party transactions in these words.",
                "risks": f"{F.whose(short)} annual report of {when} names these risks to its business, in its own words.",
                "management": f"{F.whose(short)} annual report of {when} says this about its board and management."}[ask]
        verdict = lead
    else:
        verdict = f"FinLit hasn't read the {SECTION[ask]} of {F.whose(short)} newest annual report yet."
    if ask == "risks" and not quotes and isinstance(who.get("call"), dict):
        cq = checked_quotes(who["call"], "risks", MOST_QUOTES)
        if cq:
            sid = doc.source(f"{name}, earnings call transcript, {_when(who['call'].get('filed'))}", date=str(who["call"].get("filed"))[:10], link=who["call"].get("link") or f"/stocks/{sym}")
            blocks.append({"kind": "quote", "items": [{"text": q["text"], "speaker": f"{short}'s management, earnings call, page {q['page']}", "source": sid} for q in cq]})
            verdict += " On its latest earnings call, management named the risks quoted below."
    if ask == "management" and events and not quotes:
        verdict = f"{F.whose(short)} exchange filings record these changes to its board and management; FinLit holds no list of its directors."
    led = _named_on_call(who) if ask == "management" else ""
    if led:                                                # the two people a member means, as the company's own call names them, then the newest change
        call = who["call"]
        sid = doc.source(f"{name}, earnings call transcript", date=str(call.get("filed"))[:10], link=call.get("link") or f"/stocks/{sym}")
        newest = events[0] if events else None
        verdict = f"{led}, by its results call filed on {_when(call.get('filed'))}." + (f" The newest change in its filings, on {newest['date']}: {newest['what'][0].lower() + newest['what'][1:]}." if newest else "")
        if D.words_in(verdict, doc.cells) > F.VERDICT_WORDS:
            verdict = f"{led}, by its results call filed on {_when(call.get('filed'))}." + (f" Its filings record a later change, on {newest['date']}." if newest and str(newest["on"]) > str(call.get("filed"))[:10] else "")
        blocks.append({"kind": "howtoread", "title": "Where the names come from", "text": "The roles are the ones the call's own transcript gives for its management.", "source": sid})
        if len(events) == 1:
            blocks.append({"kind": "howtoread", "title": "The newest change", "text": f"{newest['date']}: {newest['what']}.", "source": newest["source"]})     # type: ignore[index]
        blocks.append({"kind": "howtoread", "title": "Their track record", "text": "FinLit doesn't score people." +
                       (" What management promised on its calls is set beside what the company reported next, on the company's page." if who.get("claims") else "")})
    if not blocks:                                         # nothing read: said plainly, with where the company prints it and where FinLit looked
        one = events[0] if events else None
        verdict = ((f"FinLit hasn't read the auditor's report in {F.whose(short)} newest annual report yet." if ask == "auditor" else
                    f"FinLit hasn't read the {SECTION[ask]} of {F.whose(short)} newest annual report yet.") +
                   (f" Its exchange filing of {one['date']} records: {one['what'][0].lower() + one['what'][1:]}." if one else ""))
        if ask == "auditor":
            verdict += ("" if changes and len(events) == 1 and who.get("headings") else          # the one filing named above is that change
                        f" Its exchange filings show an auditor's change, the latest on {changes[0]['date']}." if changes else
                        f" No auditor's resignation or change is among its exchange filings {held}." if who.get("filings_since") or who.get("filings") else
                        _no_filings(who))
        src = one["source"] if one else doc.source(f"{name}, filings", link=(ar or {}).get("link") or f"/stocks/{sym}#filings")
        listed = listed_report(who)
        return _finish("report", sym, name, doc, verdict, _looked(who),
                       [{"kind": "howtoread", "title": LOOK_FOR[ask][0], "text": LOOK_FOR[ask][1]} if ask in LOOK_FOR else None,
                        {"kind": "nothold", "text": f"A company prints this in {WHERE[ask]}.", "source": src},
                        {"kind": "nothold", "text": f"FinLit hasn't read the filing of {_when(listed['item_date'])} yet.",
                         "source": doc.source(f"{name}, annual report filed with the exchange", date=str(listed["item_date"])[:10], link=listed["link"])}
                        if listed else None],
                       (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", f"How has {short} changed over the last five years?"))
    nothold = {"contingent": "FinLit doesn't judge whether any of these is material; the annual report's notes give each amount and its status.",
               "related_parties": "FinLit doesn't judge whether a transaction is worth knowing; the annual report's note lists each related party and amount.",
               "auditor": "FinLit quotes the auditor's own words and doesn't call the accounts clean or otherwise.",
               "risks": "FinLit doesn't rank these risks or say how likely each is: they are the company's own list.",
               "management": "FinLit doesn't hold a list of directors and managers, or a record of how they did."}[ask]
    blocks.append({"kind": "nothold", "text": nothold})
    scope = f"From {F.whose(short)} own documents: " + (f"its {kind_word} of {when}" if quotes else "its results call and its notices to the exchange" if led else "its notices to the exchange") + \
        ((f" and its notices to the exchange since {_when(who['filings_since'])}." if who.get("filings_since") else " and the notices to the exchange FinLit holds.")
         if quotes and events else ".")
    return _finish("report", sym, name, doc, verdict, scope, blocks,
                   (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", f"How has {short} changed over the last five years?"))


# ------------------------------------------------------------------------------------------------ not held: COM-05 market share, COM-26 pay
SHARE = re.compile(r"\bmarket share\b|\bshare of (?:the )?market\b|\bmarket leader\b", re.I)
PAY = re.compile(r"\b(?:ceo|md|managing director|chief executive|chairman|director)'?s? (?:pay|salary|remuneration|compensation)\b|\bmedian (?:employee|remuneration|pay|salary)\b|"
                 r"\bpay ratio\b|\bremuneration ratio\b|\bhow much (?:is|does) .{0,40}?\b(?:ceo|md|managing director|chief executive|chairman)\b.{0,12}?\b(?:paid|earn|get|make)\b",
                 re.I)
PEERS_MIN = 4                                 # a share of the listed group only among four companies or more (the coordinator, 27 Dec 2026)


MAIN_MIN = 75.0                              # a listed group's share only for a company whose largest segment is three-quarters of its revenue


def main_part(body: Any) -> Dict[str, Any]:
    """What the company's own newest segment table says of how much of it is one business: {"held": False} with no segment table read;
    {"held": True, "share": percent of the segments' revenue in the largest, or None when a segment read before is blank now, "segment",
    "label"}. Pure: tested."""
    part = (((body or {}).get("mix") or {}).get("business") or {}) if isinstance(body, dict) else {}
    ch = _choose(part)
    if not ch:
        return {"held": False}
    key, i, label, basis = ch
    got = _pick(part.get("segments") or [], key, i, basis if basis == "consolidated" else None)
    before = _year_before(label, part.get(key) or [])
    j = (part.get(key) or []).index(before) if before else None
    was = {nm for nm, _ in _pick(part.get("segments") or [], key, j, None)} if j is not None else set()
    if was - {nm for nm, _ in got}:                        # a segment read the year before is blank now: its share can't be told
        return {"held": True, "share": None, "segment": None, "label": label}
    total = sum(float(c["revenueCr"]) for _, c in got)
    top = max(got, key=lambda g: g[1]["revenueCr"])
    return {"held": True, "share": round(100.0 * float(top[1]["revenueCr"]) / total, 1) if total > 0 else None, "segment": top[0], "label": label}


def _beside_peers(doc: Any, who: Mapping[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """The table of its sales growth beside its listed peers' (answerpeers.gaining's own): how it has moved against them is what the figures can
    say where a share over the years is not held; and one sentence of it for line one. (None, "") without the peers."""
    from . import answerpeers
    made = answerpeers.gaining(who)
    table = next((b for b in (made or {}).get("blocks") or [] if b.get("kind") == "table"), None)
    if not made or not table:
        return None, ""
    ids = {s["id"]: doc.source(s["name"], link=s.get("link"), date=s.get("date")) for b in made["blocks"] if b.get("kind") == "sources" for s in b["items"]}
    for cid in D._cell_ids(table):
        cell = made["cells"][cid]
        doc.put(cid, {**cell, "source": ids[cell["source"]]} if cell.get("source") in ids else dict(cell))
    span = m[1] if (m := re.search(r"\bover (\w+ years),", made["blocks"][0]["text"])) else "up to five years"
    return {**table, "note": "Sales growing faster than its peers' means a larger part of their combined sales; it is not a market share."}, \
        f" Its sales grew {{{F.cell_key(who['symbol'])}.g}} a year over {span}; the middle of its listed peers was {{mid}}."


def market_share(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """COM-05: market share is not held, said first; then the company's share of the revenue of the listed companies FinLit covers in its
    industry, named exactly that and worked from the revenue cells shown, the same year for all. Only for a company that is mostly that one
    business: its own newest segment table shows its largest segment at MAIN_MIN or more, or no segment table is held (then said); a company
    of several businesses gets the not-held answer with its segments as the next question. `who["group"]`: {"industry", "rows": [{symbol, name,
    revenue_cr, period, link, basis}]} (the group's accounts where filed, else the company's own); `who["main"]`: main_part() of its mix."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    group = who.get("group") if isinstance(who.get("group"), dict) else {}
    main = who.get("main") if isinstance(who.get("main"), dict) else {"held": False}
    doc = F._Doc(sym)
    industry = str(group.get("industry") or "its industry")                                                             # type: ignore[union-attr]
    every = list(group.get("rows") or [])                                                                                # type: ignore[union-attr]
    rows = [r for r in every if _num(r.get("revenue_cr")) and r["revenue_cr"] > 0 and r.get("period") and r.get("basis") in D.BASES]
    year = max((r["period"] for r in rows), default=None, key=lambda p: (len(str(p)), str(p)))
    rows = [r for r in rows if r["period"] == year]
    if len(rows) != len(every):                            # the whole group on one year, or no group: a part would be a wrong share
        rows = []
    mine = next((r for r in rows if r.get("symbol") == sym), None)
    several = main.get("held") and (main.get("share") is None or main["share"] < MAIN_MIN)
    # looked for in FinLit's reports and the newest call first (answersend._share_said): "doesn't hold" only when both were read and neither gives it
    where = str(who.get("share_said") or "none")
    not_held = ("FinLit doesn't hold" if where == "none" else "This answer doesn't have") + \
        f" {F.whose(short)} market share: that needs the whole market's figures, unlisted companies' included, and the accounts here are only the listed companies'."
    grew, said = _beside_peers(doc, who)
    if not mine or len(rows) < PEERS_MIN or several:
        not_held += said if D.words_in(not_held + said, doc.cells) <= F.VERDICT_WORDS else ""
        src = doc.source(f"FinLit company report, {name}", link=f"/stocks/{sym}")
        follow = ((f"What are {F.whose(short)} business segments and how much does each bring in?",) if several else ()) + \
            (f"How were {F.whose(short)} latest results?", f"Who are {F.whose(short)} peers?", f"How has {short} changed over the last five years?")
        text = (f"{short} has several businesses, so its revenue beside a group's would not be a share of one market; its segments show how much "
                "each brings in." if several else "Some markets have an official count, kept by the body that collects it; this answer doesn't have one.")
        if where == "call":
            follow = (f"What did {F.whose(short)} management say about market share?", *follow)
        return _finish("figure", sym, name, doc, not_held, f"From its own segment figures for {main['label']}." if several and main.get("label") else "From the accounts of the listed companies FinLit covers.", [grew, {"kind": "nothold", "text": text, "source": src}], follow[:3])
    cids = []
    for i, r in enumerate(sorted(rows, key=lambda r: -r["revenue_cr"])):
        sid = doc.source(f"FinLit company report, yearly results, {r.get('name') or r['symbol']}", link=r.get("link") or f"/stocks/{r['symbol']}#financials")
        cids.append((r, doc.put(f"r.{i}", D.cell(round(float(r["revenue_cr"]), 1), "inr_cr", year, sid, r["basis"]))))
    doc.put("r.n", D.cell(len(rows), "count", year, doc.cells[cids[0][1]]["source"]))
    doc.put("r.total", D.derive("sum", "the group's revenue added up", [c for _, c in cids], doc.cells, "inr_cr", year))
    table_rows = []
    for r, c in cids:
        s = doc.put(f"{c}.share", D.derive("share", "the company's revenue as a part of the group's revenue added up", [c, "r.total"], doc.cells, "pct", year))
        table_rows.append({"good": "none", "cells": {"co": {"text": r.get("name") or r["symbol"]}, "rev": {"cell": c},
                                                     "share": {"cell": s} if doc.cells[s]["value"] >= UNDER else {"text": LITTLE}}})
        if r is mine:
            my_share = s
    largest, added = bool(group.get("largest")), bool(group.get("added"))                                               # type: ignore[union-attr]
    who_in = f"the ten largest listed companies FinLit covers in {industry}" if largest else f"the {{r.n}} listed companies FinLit covers in {industry}"
    if added:
        verdict = not_held + f" {short} had {{{my_share}}} of the combined revenue of {who_in} and itself in {year}."
    else:
        verdict = not_held + f" Among {who_in}, {short} had {{{my_share}}} of their combined revenue in {year}."
    verdict += said if D.words_in(verdict + said, doc.cells) <= F.VERDICT_WORDS else ""
    table = {"kind": "table", "title": f"Share of the combined revenue of {who_in}" + (f" and {short}" if added else "") + f", {year}", "columns": [
        {"key": "co", "label": "Company", "type": "text", "priority": 1}, {"key": "rev", "label": "Revenue", "type": "money", "priority": 1},
        {"key": "share", "label": "Share of the group", "type": "percent", "priority": 1}], "rows": table_rows[:ROWS]}
    if mine not in [r for r, _ in cids[:ROWS]]:
        table["rows"] = table_rows[:ROWS - 1] + [next(t for (r, _), t in zip(cids, table_rows) if r is mine)]
    own = [r.get("name") or r["symbol"] for r in rows if r["basis"] == "standalone"]
    scope = (f"A share of the listed companies' revenue, not of the whole market. Each company's whole revenue from operations for {year}, other "
             "businesses included: the group's, subsidiaries included, where it files group accounts" + (", else the company's own." if own else "."))
    notes = ["Unlisted makers and imports are not in it."]
    if largest:
        notes.append("The ten largest by market value, the latest FinLit holds" + (f", and {short} beside them." if added else "."))
    left = [str(x) for x in group.get("left_out") or []]                                                               # type: ignore[union-attr]
    if left:
        notes.append(f"{' and '.join(left)} {'is' if len(left) == 1 else 'are'} left out: FinLit holds no revenue of {'it' if len(left) == 1 else 'theirs'} for {year}.")
    if own:
        notes.append(f"FinLit holds {F.whose(' and '.join(own))} own accounts only, so {'its' if len(own) == 1 else 'their'} revenue here is without any subsidiaries.")
    if not main.get("held"):
        notes.append(f"FinLit holds no segment table for {short}, so its whole revenue is counted; FinLit's industry classification is all it knows of its businesses.")
    else:
        notes.append(f"{main['segment']} brought in {about_part(main['share'])} of {F.whose(short)} segment revenue in {main['label']}.")
    return _finish("measure", sym, name, doc, verdict, scope, [table, grew, {"kind": "howtoread", "text": " ".join(notes)},
                                                               {"kind": "nothold", "text": "How the share moved over the years needs the same "
                   "group each year; a company that listed or merged changes the group, so FinLit sets out only the latest year."}],
                   (f"How were {F.whose(short)} latest results?", f"How has {short} changed over the last five years?", f"Who owns {short}?"))


def pay(who: Mapping[str, Any], question: str = "") -> Dict[str, Any]:
    """COM-26: the ratio of the chief executive's pay to the median employee's is not held; where it is printed (the directors' report of the
    annual report, under Section 197 of the Companies Act and its rules), with the link to the annual report FinLit holds, else the company's
    filings."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    doc = F._Doc(sym)
    ar = who.get("annual") if isinstance(who.get("annual"), dict) else None
    if ar and ar.get("link"):
        src = doc.source(f"{name}, annual report", date=str(ar.get("filed"))[:10], link=ar["link"])
        where = f"It is printed in the directors' report of {F.whose(short)} annual report of {_when(ar.get('filed'))}, linked below."
    else:
        src = doc.source(f"{name}, filings", link=f"/stocks/{sym}#filings")
        where = "It is printed in the directors' report of the annual report; FinLit hasn't read one of these yet."
    verdict = f"FinLit doesn't hold the ratio of {F.whose(short)} chief executive's pay to the median employee's. {where}"
    return _finish("figure", sym, name, doc, verdict, f"From its annual report of {_when(ar.get('filed'))}." if ar and ar.get("link") else "From its filings with the exchange, as FinLit holds them.", [{"kind": "nothold", "text": "Every listed company must print each director's pay as "
                   "a multiple of the median employee's, and the rise in each, in that part of the annual report.", "source": src}],
                   (f"Who runs {short}?", f"How were {F.whose(short)} latest results?", f"Who owns {short}?"))


# ------------------------------------------------------------------------------------------------ COM-32: insiders' trades
INSIDERS = re.compile(r"\binsiders?\b|\binsider (?:trades?|trading|buying|selling)\b|\b(?:promoters?|directors?|management)\b(?: of [\w&.'’ -]{1,40}?)?"
                      r" (?:(?:have|has|been|recently) )*(?:buy|bought|sell|sold|buying|selling)\b", re.I)
_DIR = {"acquired": "Bought", "disposed": "Sold", "buy": "Bought", "sell": "Sold"}


def insiders(who: Mapping[str, Any], question: str = "") -> Dict[str, Any]:
    """COM-32: the insider and takeover-code trades FinLit has read from the company's filings, newest first; with none, that none has been read
    since FinLit began reading them, and that many filed forms could not be read, so this is never "no insider traded". `who["insider"]`: the
    insider route's body (rows, reader); `who["insider_since"]`: the day FinLit's reading of these forms begins."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    body = who.get("insider") if isinstance(who.get("insider"), dict) else {}
    since = who.get("insider_since")
    rows = [r for r in body.get("rows") or [] if isinstance(r, dict) and _num(r.get("shares"))][:ROWS]                   # type: ignore[union-attr]
    doc = F._Doc(sym)
    caveat = "Some insider filings can't be read by FinLit yet, so a trade can be missing."
    if not rows:
        src = doc.source(f"{name}, insider trading disclosures filed with the exchange", link=f"/stocks/{sym}#ownership")
        verdict = (f"FinLit has read no insider or takeover-code trade in {F.whose(short)} filings" + (f" since {_when(since)}." if since else ".") +
                   " That is what FinLit has read, not proof that no insider traded.")
        return _finish("figure", sym, name, doc, verdict, "From the insider and takeover-code forms filed with the exchange, as FinLit read them.", [{"kind": "nothold", "text": caveat, "source": src}],
                       (f"Who owns {short}?", f"How were {F.whose(short)} latest results?", f"What dividends has {short} paid?"))
    table_rows = []
    for i, r in enumerate(rows):
        sid = doc.source(f"{r.get('formName') or 'Insider trading disclosure'}, {name}", date=str(r.get("filed") or "")[:10], link=r.get("link") or f"/stocks/{sym}#ownership")
        on = str(r.get("tradeTo") or r.get("tradeFrom") or r.get("filed") or "")[:10]
        who_ = " ".join(str(r.get("person") or "An insider").split())
        if D.typed_figure(who_):
            who_ = "An insider"
        cells = {"on": {"text": _when(on) or "date not given"}, "who": {"text": who_ + (f" ({r['category']})" if r.get("category") and not D.typed_figure(str(r["category"])) else "")},
                 "did": {"text": _DIR.get(str(r.get("direction") or "").lower(), "Traded")},
                 "n": {"cell": doc.put(f"t.{i}.n", D.cell(int(r["shares"]), "count", _when(on) or "as filed", sid))}}
        cells["after"] = {"cell": doc.put(f"t.{i}.after", D.cell(round(float(r["afterPct"]), 2), "pct2", _when(on) or "as filed", sid))} if _num(r.get("afterPct")) is not None else {"blank": "not given in the form"}
        table_rows.append({"good": "none", "cells": cells})
    first = rows[0]
    verdict = (f"The latest trade FinLit has read: {table_rows[0]['cells']['who']['text']} {table_rows[0]['cells']['did']['text'].lower()} "
               f"{{t.0.n}} shares of {short}" + (f" on {_when(str(first.get('tradeTo') or first.get('filed'))[:10])}." if (first.get("tradeTo") or first.get("filed")) else "."))
    if len(rows) > 1:
        verdict += f" The table lists the latest {'trades' if len(rows) > 2 else 'two'}, newest first."
    scope = "Trades by promoters, directors, key managers and large holders, as they filed them with the exchange" + (f", read since {_when(since)}." if since else ".")
    table = {"kind": "table", "title": f"Insider trades in {short}, as filed", "columns": [{"key": "on", "label": "Traded", "type": "date", "priority": 1},
             {"key": "who", "label": "Who", "type": "text", "priority": 1}, {"key": "did", "label": "Bought or sold", "type": "text", "priority": 1},
             {"key": "n", "label": "Shares", "type": "number", "priority": 2}, {"key": "after", "label": "Holding after", "type": "percent", "priority": 2}],
             "rows": table_rows} if len(table_rows) >= 2 else None
    return _finish("figure", sym, name, doc, verdict, scope, [table, {"kind": "nothold", "text": caveat}],
                   (f"Who owns {short}?", f"How were {F.whose(short)} latest results?", f"What dividends has {short} paid?"))


# ------------------------------------------------------------------------------------------------ plans: what the company page shows each plan
def opens(tier: str, gate: str) -> bool:
    """Whether the asker's access tier opens a gate of the company page, with the page's own function (auth.entitlements.has). `tier`: the
    member's Ctx.plan ("basic", "silver", "gold"), or "all" for an administrator who sees every plan."""
    from ..auth.entitlements import has
    return tier == "all" or has(tier, gate)


def _part_of(gate: str) -> str:
    from ..auth.entitlements import part_of
    return part_of(gate)


_WORD_NO = {1: "year", 2: "two years", 3: "three years", 4: "four years", 5: "five years", 6: "six years", 7: "seven years", 8: "eight years",
            9: "nine years", 10: "ten years"}


def _years_between(a: Any, b: Any) -> str:
    """Whole years between two days, in words ("five years"); "" when either is missing."""
    try:
        d0, d1 = date.fromisoformat(str(a)[:10]), date.fromisoformat(str(b)[:10])
    except ValueError:
        return ""
    return _WORD_NO.get(round((d1 - d0).days / 365.25), "")


def _offered(who: Mapping[str, Any], part: str) -> bool:
    """Whether a part closed by the plan may be named as another plan's: only where FinLit holds it for this company (answersend._kept says so in
    who["kept"]; what it could not find out is no promise). Without that word from the builder, as the page names it."""
    kept = who.get("kept")
    return kept.get(part) is True if isinstance(kept, dict) else True


def upsell(what: str, gate: str, many: bool = False) -> str:
    """One line for a figure the asker's plan doesn't show: the page's own words for the plans that open it, never the figure or a hint of it."""
    from ..auth.entitlements import part_of
    return f"{what} {'are' if many else 'is'} part of {part_of(gate)}."


# ------------------------------------------------------------------------------------------------ COM-43: how much the price swings
VOLATILE = re.compile(r"\bvolatil\w*\b|\bbeta\b|\b52[- ]?(?:week|wk)s?\b|\bswings?\b|\bdrawdown\b|\b(?:1|one)[- ]year (?:high|low|range)\b", re.I)
STATS_GATE, BETA_GATE = "silver", "gold"          # /stats: redact_section("stats"); Prism's beta: prism._access


def _beta_gap(who: Mapping[str, Any], question: str, tier: str) -> str:
    """Why no beta stands in an answer that was asked for one, where a plan is not the reason; "" when that is not known."""
    if not re.search(r"\bbeta\b", question or "", re.I):
        return ""
    short, became = who.get("short") or who["name"], (who.get("became") or {}).get("beta") if opens(tier, BETA_GATE) else None
    if became == "broke":
        return f"FinLit couldn't read a beta for {short} just now."
    return f"FinLit holds no beta for {short}." if became == "none" or (not opens(tier, BETA_GATE) and isinstance(who.get("kept"), dict) and who["kept"].get("beta") is False) else ""


def no_range(who: Mapping[str, Any], question: str, tier: str) -> Dict[str, Any]:
    """COM-43 without a 52-week range: the company report always carries its quote, so a report without one was not read ("couldn't read"); a quote
    with no range is a company FinLit holds none for (a new listing, or a break in its prices). What else the plan shows still answers."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    held = who.get("stock") if isinstance(who.get("stock"), dict) else {}
    unread = not (held.get("quote") or {}).get("price")                                                              # type: ignore[union-attr]
    doc, rows, parts = F._Doc(sym), [], []                                                                                  # type: ignore[var-annotated]
    st = who.get("stats") if isinstance(who.get("stats"), dict) else {}
    vol = _num((st.get("volatility") or {}).get("current")) if st.get("available") and not st.get("locked") else None     # type: ignore[union-attr]
    pr = who.get("prism") if isinstance(who.get("prism"), dict) else {}
    obs, tech = (pr.get("observations") or {}), (pr.get("technical") or {})                                             # type: ignore[union-attr]
    lost = f"FinLit couldn't read {F.whose(short)} share price and its 52-week range just now" if unread else f"FinLit doesn't hold a 52-week range for {short}"
    if opens(tier, STATS_GATE) and vol is not None:
        doc.put("vol", D.cell(vol, "pct", f"to {_when(str(st.get('to'))[:10])}", doc.source(f"FinLit price statistics, {name}", date=str(st.get("to") or "")[:10], link=f"/stocks/{sym}#stats")))   # type: ignore[union-attr]
        rows.append({"good": "none", "cells": {"m": {"text": "Volatility, yearly"}, "v": {"cell": "vol"}}})
        parts.append(f"{F.whose(short)} yearly volatility is {{vol}}.")
    if opens(tier, BETA_GATE) and _num(obs.get("beta")) is not None and obs.get("benchmark") and tech.get("asOf"):
        bs = doc.source(f"FinLit Prism report, {name}, technical", date=str(tech["asOf"])[:10], link=f"/prism/{sym}")
        doc.put("beta", D.cell(float(obs["beta"]), "num", f"about six months to {_when(str(tech['asOf'])[:10])}", bs))
        rows.append({"good": "none", "cells": {"m": {"text": f"Beta against the {obs['benchmark']}"}, "v": {"cell": "beta"}}})
        parts.append(f"{'Its' if parts else F.whose(short)} beta against the {obs['benchmark']} is {{beta}}; one means moving with it.")
    gap = _beta_gap(who, question, tier) if "beta" not in doc.cells else ""
    blocks: List[Optional[Dict[str, Any]]] = [{"kind": "table", "title": f"How {F.whose(short)} share price moves", "columns": [{"key": "m", "label": "Measure", "type": "text", "priority": 1},
                                               {"key": "v", "label": "Figure", "type": "number", "priority": 1}], "rows": rows} if len(rows) >= 2 else None]
    if not opens(tier, STATS_GATE) and _offered(who, "stats"):
        blocks.append({"kind": "nothold", "text": upsell("FinLit's price statistics (how much the price swings, and its deepest fall)", STATS_GATE, many=True)})
    if not opens(tier, BETA_GATE) and _offered(who, "beta") and re.search(r"\bbeta\b|\bmarket\b|\bvolatil", question or "", re.I):
        blocks.append({"kind": "plan", "plan": BETA_GATE, "text": upsell("FinLit's beta", BETA_GATE)})
    blocks.append({"kind": "nothold", "text": f"{gap} {F.whose(short)} page on FinLit shows its price and its 52-week range where they are held.".strip(), "source": doc.source(f"FinLit company page, {name}", link=f"/stocks/{sym}#price")})
    out = _finish("measure", sym, name, doc, " ".join([*parts, lost + "."]) + (" Please ask again in a few minutes." if unread and not parts else ""),
                  "From FinLit's price figures for the company.", blocks, (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", "What is beta?"))
    out["private"] = True
    return out


def volatility(who: Mapping[str, Any], question: str, tier: str) -> Optional[Dict[str, Any]]:
    """COM-43: the 52-week range and the price (every plan, as the page); the price's yearly volatility and its deepest fall (the page's price
    statistics, every paid plan); beta with its index, period and date (FinLit Prism's, the Gold and Platinum plans). A part the plan doesn't
    open is one line naming the plans that do. `who`: symbol, name, short, `stock` (the company report: quote.high52, low52, price, asOf),
    `stats` (the price statistics), `prism` (the newest Prism report: observations.beta, benchmark; technical.asOf). `tier`: see opens()."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    q = ((who.get("stock") or {}).get("quote") or {}) if isinstance(who.get("stock"), dict) else {}
    from .pagecards import range_of
    hi, lo, closes = range_of(who.get("stock"))
    px = _num(q.get("price"))
    if hi is None or lo is None:
        return None                                        # no_range() answers then (answersend._facts)
    on = _when(str(q.get("asOf") or "")[:10]) or "latest"
    doc = F._Doc(sym)
    qs = doc.source(f"FinLit quote, {name}", date=str(q.get("asOf") or "")[:10], link=f"/stocks/{sym}")
    rs = doc.source(f"FinLit company report, price history, {name}", date=str(q.get("asOf") or "")[:10], link=f"/stocks/{sym}#price") if closes else qs
    span = f"over the 52 weeks to {on}" + (", by closing price" if closes else "")
    doc.put("hi", D.cell(round(hi, 2), _rupees(hi), f"52 weeks to {on}", rs))
    doc.put("lo", D.cell(round(lo, 2), _rupees(lo), f"52 weeks to {on}", rs))
    rows = [{"good": "none", "cells": {"m": {"text": "52-week high"}, "v": {"cell": "hi"}}}, {"good": "none", "cells": {"m": {"text": "52-week low"}, "v": {"cell": "lo"}}}]
    verdict = f"{F.whose(short)} share price ranged from {{lo}} to {{hi}} {span}"
    if px is not None:
        doc.put("px", D.cell(round(px, 2), _rupees(px), on, qs))
        verdict += ", and stood at {px}"
        rows.append({"good": "none", "cells": {"m": {"text": "Price"}, "v": {"cell": "px"}}})
    verdict += "."
    locked: List[Tuple[str, str]] = []
    st = who.get("stats") if isinstance(who.get("stats"), dict) else {}
    if opens(tier, STATS_GATE) and st.get("available") and not st.get("locked"):                                       # type: ignore[union-attr]
        ss = doc.source(f"FinLit price statistics, {name}", date=str(st.get("to") or "")[:10], link=f"/stocks/{sym}#stats")    # type: ignore[union-attr]
        vol = st.get("volatility") or {}                                                                                 # type: ignore[union-attr]
        dd = (st.get("drawdown") or {}).get("max") or {}                                                                 # type: ignore[union-attr]
        if _num(vol.get("current")) is not None:
            doc.put("vol", D.cell(float(vol["current"]), "pct", f"to {_when(str(st.get('to'))[:10])}", ss))         # type: ignore[union-attr]
            rows.append({"good": "none", "cells": {"m": {"text": "Volatility, yearly"}, "v": {"cell": "vol"}}})
        if _num(dd.get("pct")) is not None:
            doc.put("dd", D.cell(abs(float(dd["pct"])), "pct", f"since {_when(str(st.get('from'))[:10])}", ss))      # type: ignore[union-attr]
            yrs = _years_between(st.get("from"), st.get("to"))                                                         # type: ignore[union-attr]
            rows.append({"good": "none", "cells": {"m": {"text": "Deepest fall from a high" + (f", over the last {yrs}" if yrs else ", over the years FinLit holds")},
                                                   "v": {"cell": "dd"}}})
    elif not opens(tier, STATS_GATE) and _offered(who, "stats"):
        locked.append((upsell("FinLit's price statistics (how much the price swings, and its deepest fall)", STATS_GATE, many=True), STATS_GATE))
    pr = who.get("prism") if isinstance(who.get("prism"), dict) else {}
    obs, tech = (pr.get("observations") or {}), (pr.get("technical") or {})                                             # type: ignore[union-attr]
    if opens(tier, BETA_GATE) and _num(obs.get("beta")) is not None and obs.get("benchmark") and tech.get("asOf"):
        bs = doc.source(f"FinLit Prism report, {name}, technical", date=str(tech["asOf"])[:10], link=f"/prism/{sym}")
        doc.put("beta", D.cell(float(obs["beta"]), "num", f"about six months to {_when(str(tech['asOf'])[:10])}", bs))
        rows.append({"good": "none", "cells": {"m": {"text": f"Beta against the {obs['benchmark']}"}, "v": {"cell": "beta"}}})
        b = float(obs["beta"])
        verdict += f" Its beta against the {obs['benchmark']} is {{beta}}: " + (
            "it moved more than the index; one means moving with it." if b > 1.05 else
            "it moved less than the index; one means moving with it." if b < 0.95 else "it moved about with the index.")
    elif not opens(tier, BETA_GATE) and re.search(r"\bbeta\b|\bmarket\b|\bvolatil", question or "", re.I) and _offered(who, "beta"):
        locked.append((upsell("FinLit's beta", BETA_GATE), BETA_GATE))
    gap = _beta_gap(who, question, tier) if "beta" not in doc.cells else ""
    if gap:
        locked.append((gap, ""))
    q = question or ""
    range_ = verdict.replace(f"{F.whose(short)} share price ranged", "Its share price ranged")
    if re.search(r"\bbeta\b", q, re.I) and not re.search(r"\bvolatil|\bswings?\b|\b52[- ]?(?:week|wk)", q, re.I):
        if "beta" in doc.cells:                            # the figure asked comes first
            verdict = verdict[verdict.index(" Its beta"):].strip().replace("Its beta", f"{F.whose(short)} beta", 1) + " " + verdict[:verdict.index(" Its beta")]
        elif gap or not _offered(who, "beta") or opens(tier, BETA_GATE):          # no plan shows one, or that isn't known: the range, and what became of the beta
            verdict = (gap or f"This answer doesn't have a beta for {short}.") + " " + range_ if gap or isinstance(who.get("kept"), dict) else verdict
            locked = [x for x in locked if x[0] != gap]
        else:                                              # a plan without it: said first, then what the plan shows
            verdict = f"FinLit's beta for {short} is part of {_part_of(BETA_GATE)}. " + range_
            locked = [x for x in locked if x[1] != BETA_GATE]
    elif re.search(r"\b52[- ]?(?:week|wk)s?\b|\b(?:1|one)[- ]year (?:high|low)\b", q, re.I) and re.search(r"\bhigh\b|\blow\b", q, re.I) \
            and not re.search(r"\bvolatil|\bbeta\b|\brange\b", q, re.I):
        lo_first = bool(re.search(r"\blow\b", q, re.I)) and not re.search(r"\bhigh\b", q, re.I)
        verdict = (f"{F.whose(short)} 52-week low is {{lo}}, {span}; its high was {{hi}}." if lo_first else
                   f"{F.whose(short)} 52-week high is {{hi}}, {span}; its low was {{lo}}.") + (" It stood at {px}." if "px" in doc.cells else "")
    elif "vol" in doc.cells and re.search(r"\bvolatil|\bswings?\b|\bhow much (?:does|do) .* move", q, re.I):
        lead = "{vol}"                                     # a question about swings leads with the swing where the plan shows it
        rest = verdict.replace(f"{F.whose(short)} share price ranged", "Its share price ranged").replace(", and stood at {px}", "")
        verdict = f"{F.whose(short)} yearly volatility is {lead}. " + rest
    scope = (f"From the share's own daily closing prices to {on}, on its FinLit report" if closes else f"From FinLit's quote of {on}") + (" and its price statistics" if "vol" in doc.cells or "dd" in doc.cells else "") + \
        (", and FinLit Prism's beta: how far the price has moved with its index over about the last six months of trading, the index chosen by the company's size."
         if "beta" in doc.cells else ".")
    table = {"kind": "table", "title": f"How {F.whose(short)} share price moves", "columns": [{"key": "m", "label": "Measure", "type": "text", "priority": 1},
             {"key": "v", "label": "Figure", "type": "number", "priority": 1}], "rows": rows}
    blocks: List[Optional[Dict[str, Any]]] = [table if len(rows) >= 3 else None]
    for line, gate in locked:                              # a part every paid plan opens is a plain line; a Gold one is the contract's plan line
        blocks.append({"kind": "plan", "plan": gate, "text": line} if gate in D.PLAN_NAMES else {"kind": "nothold", "text": line})
    out = _finish("measure", sym, name, doc, verdict, scope, blocks,
                  (f"How were {F.whose(short)} latest results?", f"Who owns {short}?", "What is beta?"))
    out["private"] = True                                  # what a plan opens is never cached for another person
    return out


# ------------------------------------------------------------------------------------------------ COM-44: accounting red flags
FLAGS = re.compile(r"\bred flags?\b|\baccounting (?:red flags?|issues?|concerns?|quality|irregularit\w*|manipulat\w*)\b|\bearnings quality\b|\bfudg\w*\b|"
                   r"\bcooking the books\b|\bbeneish\b|\bpiotroski\b|\baltman\b", re.I)
CHECKS_GATE = "gold"                              # acc_checks_api.checks: the Gold and Platinum plans (and the p2_checks switch)
SCORES = (("f", "Piotroski F-score", "count", "nine tests of profit, debt and efficiency, scored as how many it passes out of nine"),
          ("m", "Beneish M-score", "num", "a formula of eight ratios built to spot profit that may have been inflated"),
          ("z", "Altman Z-score", "num", "a formula of five ratios built to gauge the risk of financial distress"))


def redflags(who: Mapping[str, Any], question: str, tier: str) -> Optional[Dict[str, Any]]:
    """COM-44: line one is what the auditor's report in the newest annual report says (its own words, checked on the page), or that FinLit
    hasn't read it; then FinLit's three accounting scores, named as scores with what each measures and never read as a verdict, for the plans
    the company page shows them to. `who`: as words(), plus `checks` (the checks route's body, None when the page doesn't show them)."""
    sym, name, short = who["symbol"], who["name"], who.get("short") or who["name"]
    base = words(who, "auditor", question)
    doc = F._Doc(sym)
    blocks: List[Optional[Dict[str, Any]]] = []
    if base:
        for s in base["blocks"]:
            if s["kind"] in ("quote", "timeline"):
                for x in s.get("items") or []:
                    old = next(z for z in base["blocks"] if z["kind"] == "sources")["items"]
                    src = next(o for o in old if o["id"] == x["source"])
                    x["source"] = doc.source(src["name"], date=src.get("date"), page=src.get("page"), link=src["link"])
                blocks.append({k: v for k, v in s.items() if k != "sources"})
        verdict = base["blocks"][0]["text"]
    else:
        verdict = f"FinLit hasn't read the auditor's report in {F.whose(short)} newest annual report, or any notice of an auditor's change."
    ck = who.get("checks") if isinstance(who.get("checks"), dict) else None
    if opens(tier, CHECKS_GATE) and ck and ck.get("fy"):
        cs = doc.source(f"FinLit accounting checks, {name}, {ck['fy']}", link=f"/stocks/{sym}#earnings-quality")
        rows = []
        for key, label, unit, means in SCORES:
            sc = _num((ck.get(key) or {}).get("score"))
            if sc is None:
                continue
            cid = doc.put(f"sc.{key}", D.cell(int(sc) if unit == "count" else round(sc, 2), unit, str(ck["fy"]), cs, ck.get("basis") if ck.get("basis") in D.BASES else None))
            rows.append({"good": "none", "cells": {"s": {"text": label}, "v": {"cell": cid}, "m": {"text": means[0].upper() + means[1:]}}})
        if len(rows) >= 2:
            blocks.append({"kind": "table", "title": f"FinLit's accounting scores for {short}, {ck['fy']}", "columns": [
                {"key": "s", "label": "Score", "type": "text", "priority": 1}, {"key": "v", "label": f"{short}", "type": "number", "priority": 1},
                {"key": "m", "label": "What it measures", "type": "text", "priority": 2}], "rows": rows})
            blocks.append({"kind": "howtoread", "text": "These scores are worked out by formula from the reported statements. They point to figures worth "
                           "reading in the annual report; they don't show that anything is wrong, and the auditor's report is the company's own check."})
    elif not opens(tier, CHECKS_GATE) and who.get("checks") is not False and _offered(who, "checks"):          # False: the page's switch is off, so the page shows nothing
        blocks.append({"kind": "plan", "plan": CHECKS_GATE, "text": upsell("FinLit's accounting checks (the Piotroski, Beneish and Altman scores)", CHECKS_GATE, many=True)})
    # line one answers the question asked: FinLit finds no red flags itself, then what the auditor's report says
    verdict = ("FinLit doesn't call accounts clean or find red flags itself, and it " + verdict[len("FinLit "):] if verdict.startswith("FinLit hasn't")
               else "FinLit doesn't call accounts clean or find red flags itself; " + (verdict[0].lower() + verdict[1:] if verdict.startswith("The ") else verdict))
    if len(verdict.split()) > 45:                          # the auditor's change, if it doesn't fit, is its own line
        first, _, rest = verdict.partition(". ")
        verdict = first + "."
        blocks.append({"kind": "howtoread", "text": rest.strip()})
    if not doc.sources:                                    # nothing read: the answer stands on where FinLit looked, or on the one filing it names
        named_ = next((z for b in (base or {}).get("blocks") or [] if b["kind"] == "sources" for z in b["items"] if str(z.get("link")).startswith("https://")), None)
        blocks.append({"kind": "nothold", "text": "A company prints the auditor's report in its annual report, before the accounts.",
                       "source": doc.source(named_["name"], date=named_.get("date"), link=named_["link"]) if named_ else doc.source(f"{name}, filings", link=f"/stocks/{sym}#filings")})
    scope = (f"From {F.whose(short)} newest annual report FinLit has read and its exchange filings" if base and doc.sources and any(b and b.get("kind") == "quote" for b in blocks)
             else f"From the documents FinLit holds for {short}") + (", and FinLit's scores on its reported statements." if "sc.f" in doc.cells or "sc.m" in doc.cells else ".")
    out = _finish("report", sym, name, doc, verdict, scope, blocks, (f"Has {F.whose(short)} auditor qualified its accounts?", f"What are {F.whose(short)} contingent liabilities?",
                                                                     f"How were {F.whose(short)} latest results?"))
    out["private"] = True
    return out


# ------------------------------------------------------------------------------------------------ COM-31: institutions buying or selling
INSTITUTIONS = re.compile(r"\b(?:fiis?|fpis?|foreign (?:institutions?|investors?|portfolio investors?)|diis?|domestic institutions?|mutual funds?|institutional "
                          r"investors?)\b", re.I)


def institutions(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """COM-31: who owns the company now and a year earlier, from its shareholding filing (answerholders.holders, every plan, as the page), with
    plainly that mutual funds are counted inside the Indian institutions and are not held apart."""
    from . import answerholders
    doc = answerholders.holders(who, question)
    if not doc:
        return None
    c = doc["cells"]
    if all(k in c for k in ("fii.now", "fii.then", "dii.now", "dii.then")):   # line one answers the question: the institutions, then the rest
        name = doc["subject"]["name"]
        def way(k: str) -> str:
            return "up from" if c[f"{k}.now"]["value"] > c[f"{k}.then"]["value"] else "down from" if c[f"{k}.now"]["value"] < c[f"{k}.then"]["value"] else "the same as"
        doc["blocks"][0]["text"] = (f"Foreign institutions held {{fii.now}} of {F.whose(name)} shares in {c['fii.now']['period']}, {way('fii')} {{fii.then}} a year "
                                    f"earlier; Indian institutions, mutual funds among them, held {{dii.now}}, {way('dii')} {{dii.then}}.")
    if re.search(r"\bmutual funds?\b|\bfunds?\b", question or "", re.I):
        note = {"kind": "nothold", "text": "Mutual funds are counted inside the Indian institutions in the shareholding filing; FinLit doesn't hold "
                                           "their part apart, or which funds bought or sold."}
        at = next(i for i, b in enumerate(doc["blocks"]) if b["kind"] == "sources")
        doc["blocks"].insert(at, note)
    if not re.search(r"\bpledg|\bpromoters?\b", question or "", re.I):          # the institutions were asked about, not the promoters' pledge
        for b in [b for b in doc["blocks"] if b["kind"] == "points"]:
            b["items"] = [i for i in b["items"] if "{pledged}" not in i["claim"]]
            if len(b["items"]) < 2:
                doc["blocks"].remove(b)
        if not any("pledged" in D._cell_ids(b) or "{pledged}" in str(b.get("text")) for b in doc["blocks"]):
            c.pop("pledged", None)
    return D.with_sources(doc)


# ------------------------------------------------------------------------------------------------ BNK-08, BNK-09: a bank's CASA ratio and capital
CASA = re.compile(r"\bcasa\b|\bcurrent (?:and|&) savings? accounts?\b", re.I)
CAPITAL = re.compile(r"\bcrar\b|\bcet ?1\b|\bcapital adequacy\b|\bcommon equity tier\b|\bhow much capital\b|\btier ?(?:1|one) capital\b|\bcapital ratios?\b", re.I)
ASSETQ = re.compile(r"\bnpas?\b|\bnon[- ]performing\b|\bprovision(?:ing)? coverage\b|\basset quality\b|\bbad loans\b", re.I)   # never a bare "PCR": the put-call ratio too
BANK_KPIS = {"casa": ("casa",), "capital": ("car", "cet1"), "npa": ("gnpa", "nnpa", "pcr")}
KPI_QUARTERS = 5
GLOSSARY_TERM = {"casa": "CASA ratio", "car": "Capital adequacy ratio", "cet1": "CET1", "gnpa": "Net NPA", "nnpa": "Net NPA", "pcr": "Provision coverage ratio"}
WORDS_FOR = {"cet1": "common equity tier one ratio"}
FINANCE = "Finance (NBFC and housing finance)"        # the registry's finance companies: stage three is their NPA (OWN-16)
FINANCE_WORDS = {"gnpa": "gross stage three (gross NPA)", "nnpa": "net stage three (net NPA)", "pcr": "stage three provision coverage"}
FINANCE_ASKS = ("npa",)                                # their capital minimum and deposits are other rules: not answered here


def spelled(text: str) -> str:
    """The Glossary's words with the capital tier spelled out, since words name no figure: "Common equity tier 1 (CET1)" -> "Common equity
    tier one", "CET1 is" -> "It is"; nothing else changes. Pure."""
    t = re.sub(r"\btier 1\b", "tier one", text, flags=re.I)
    t = re.sub(r"\s*\(CET1\)", "", t)
    t = re.sub(r"(^|[.:] )CET1\b", lambda m: m.group(1) + "Common equity tier one", t)
    return re.sub(r"\bCET1\b", "common equity tier one", t)
GLOSSARY_MIN = re.compile(r"RBI requires most banks to hold at least about (\d+(?:\.\d+)?)% including buffers")    # the Glossary's words, as pagecards reads them
_RANKS = re.compile(r"\b(?:highest|lowest|best|worst|top|rank\w*|most|least|largest|smallest|compar\w+|versus|vs|peers?|rivals?|which banks?|other banks|banks)\b", re.I)
MIN_BANKS = ("Private Sector Bank", "Public Sector Bank")  # "most banks": a small finance or payments bank has a minimum of its own


def _month_end(iso: Any) -> str:
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return f"{D.MONTHS[d.month - 1]} {d.year}"


def _between(ends: Sequence[str]) -> List[str]:
    """The quarter ends missing between the newest and the oldest shown, newest first. Pure."""
    out: List[str] = []
    if len(ends) < 2:
        return out
    y, m = int(ends[0][:4]), int(ends[0][5:7])
    while True:
        y, m = (y - 1, 12) if m == 3 else (y, m - 3)
        e = f"{y}-{m:02d}"
        if e <= ends[-1][:7]:
            return out
        if e not in {x[:7] for x in ends}:
            out.append(f"{e}-28")


def _bad_loans_said(cells: Mapping[str, Any], ends: Sequence[str], year_ago: Optional[int]) -> Tuple[str, List[Dict[str, Any]]]:
    """In plain words, what the bad-loan ratios of the quarters shown say: against a year earlier, then against the quarter before; and the same as
    points with their figures. Only what the filed ratios show: a part of the loans, never why it moved. Pure."""
    def v(k: str, i: Optional[int]) -> Optional[float]:
        return cells[f"{k}.{i}"]["value"] if i is not None and f"{k}.{i}" in cells else None
    now, then = v("gnpa", 0), v("gnpa", year_ago)
    prev = v("gnpa", 1) if len(ends) > 1 and _between(ends[:2]) == [] else None
    if now is None or then is None:
        return "", []
    more = "A larger" if now > then else "A smaller" if now < then else "The same"
    plain = f"{more} part of its loans is long overdue {'than' if now != then else 'as'} a year earlier"
    items = [{"claim": f"{more} part of its loans is long overdue {'than' if now != then else 'as'} a year earlier.",
              "meaning": f"The gross figure counts every such loan: {{gnpa.0}}, against {{gnpa.{year_ago}}}" + ("." if now != then else " then.")}]
    a, b = v("nnpa", 0), v("nnpa", year_ago)
    if a is not None and b is not None:
        items.append({"claim": f"What is not yet provided for {'rose' if a > b else 'fell' if a < b else 'stayed level'}.",
                      "meaning": f"The net figure is what is left after the money set aside: {{nnpa.0}}, against {{nnpa.{year_ago}}} a year earlier." if a != b else
                      "The net figure is what is left after the money set aside: {nnpa.0}, the same as a year earlier."})
    if prev is not None:
        turned = (now < prev) == (now > then) and now != prev and now != then
        if turned:
            plain += f", {'though less' if now < prev else 'but more'} than in {_month_end(ends[1])}"
        items.append({"claim": f"Since {_month_end(ends[1])} the part long overdue has {'eased' if now < prev else 'risen' if now > prev else 'not moved'}.",
                      "meaning": "The gross figure was {gnpa.1} then. One quarter doesn't show a new direction by itself."})
    return plain, items


def bank_kpis(who: Mapping[str, Any], ask: str, question: str = "") -> Optional[Dict[str, Any]]:
    """BNK-08 (CASA ratio and why it matters) and BNK-09 (capital above the minimum: CRAR, CET1) from FinLit's KPI registry (who["kpi"]: the
    company block of kpireg.service.company_table): only figures copied from the bank's filings, each with its document, page and day; how a
    figure is read in the FinLit Glossary's own words; the minimum only as the Glossary gives it, with the margin a plain subtraction. None for a
    company that is not a bank in the registry. Pure: tested."""
    from .cards import term_of
    from .figcheck import filing_id
    from .kpicards import _filed
    block = who.get("kpi") or {}
    row = block.get("company") or {}
    finance = block.get("industry") == FINANCE
    if not (block.get("industry") == "Banks" or (finance and ask in FINANCE_ASKS)) or not row:
        return None
    sym, name = who["symbol"], who["name"]
    short = who.get("short") or name
    defs = {k["id"]: k for k in block.get("kpis") or []}
    ids = BANK_KPIS[ask]
    doc = F._Doc(sym)
    filed = {k: _filed(row, k) for k in ids}
    newest = max((c for k in ids for c in filed[k]), key=lambda c: str(c.get("periodEnd") or ""), default=None)
    basis = str((newest or {}).get("basis") or "").split(";")[0].strip().lower()
    if basis in ("standalone", "consolidated"):           # one basis throughout, the newest figure's: never two mixed in one table
        filed = {k: [c for c in v if str(c.get("basis") or "").split(";")[0].strip().lower() == basis] for k, v in filed.items()}
    filed = {k: v[:KPI_QUARTERS] for k, v in filed.items()}
    ends = sorted({c["periodEnd"] for k in ids for c in filed[k] if c.get("periodEnd")}, reverse=True)[:KPI_QUARTERS]

    # one precision for each measure: the registry's text drops a trailing zero ("0.60" is "0.6%"), so the most places any of its figures shows
    places = {k: max((len(re.sub(r"[^\d.]", "", str(c.get("valueText") or "")).partition(".")[2]) for c in filed[k] if c.get("periodEnd") in ends), default=1) for k in ids}

    def put(k: str, c: Mapping[str, Any]) -> str:
        d = c.get("document") or {}
        link = f"/filing/{filing_id(d['link'])}/{int(d['page'])}" if d.get("link") and d.get("page") else f"/stocks/{sym}"
        src = doc.source(f"{name}, {d.get('kind') or 'company filing'}", link=link, date=d.get("filed"), page=int(d["page"]) if d.get("page") else None)
        cid = f"{k}.{ends.index(c['periodEnd'])}"
        return doc.put(cid, D.cell(float(c["value"]), "pct2" if places[k] >= 2 else "pct", f"end of the quarter to {_month_end(c['periodEnd'])}", src))  # type: ignore[return-value]
    for k in ids:
        for c in filed[k]:
            if c.get("periodEnd") in ends:
                put(k, c)
    label = {k: (defs.get(k) or {}).get("name") or k for k in ids}
    head = dict(label)                                     # the table's column keeps the registry's name as written ("CET1 ratio", "Gross Stage 3 (gross NPA)")
    label = {k: (v[0].lower() + v[1:] if v[1:2].islower() else v) for k, v in label.items()}     # "capital adequacy ratio (CRAR)", "CASA ratio"
    label = {k: (FINANCE_WORDS if finance else WORDS_FOR).get(k, v) for k, v in label.items()}  # words name no figure: "CET1", "Stage 3" read as one
    gloss = list({t["id"]: t for t in (term_of(w) for w in (("Asset quality",) if finance else ()) + tuple(GLOSSARY_TERM[k] for k in ids)) if t}.values())   # "Gross and net NPA" is one term for two
    how = None
    if gloss:
        src = doc.source(spelled("FinLit Glossary: " + " and ".join(t["term"] for t in gloss)), link=f"/glossary#{gloss[0]['id']}")   # every term quoted is named
        how = {"kind": "howtoread", "text": spelled(" ".join(f"{t['term']}: {t['meaning']} {t['why']}" for t in gloss)), "source": src}
    first = ids[0]
    others = {"capital": f"How much capital does {short} hold above the minimum?", "casa": f"What is {F.whose(short)} CASA ratio?",
              "npa": f"What are {F.whose(short)} gross and net NPAs?"}
    follow = [t for k, t in others.items() if k != ask][:2]
    scope = f"{F.whose(name)} own figures as printed in its filings, quarter by quarter, at each quarter's end; each figure links to its page." + \
        (f" {basis.capitalize()} figures throughout." if basis in ("standalone", "consolidated") else "")
    if f"{first}.0" not in doc.cells and finance:          # nothing filed for a finance company: ANSWER-FORMAT's fallback (its profit after provisions) answers
        return None
    if f"{first}.0" not in doc.cells:
        where = " and ".join(str(x).lower() for x in (defs.get(first) or {}).get("filedIn") or []) or "its filings"
        v = f"FinLit hasn't read {F.whose(short)} {label[first]} from its filings yet."
        return _finish("measure", sym, name, doc, v, f"From FinLit's KPI registry for {name}.", [
            {"kind": "nothold", "text": f"A bank prints its {label[first]} in its {where}."}, how], follow)
    when = _month_end(ends[0])
    year_ago = next((i for i, e in enumerate(ends) if e[:4] == str(int(ends[0][:4]) - 1) and e[5:] == ends[0][5:]), None)
    rows = []
    for i, e in enumerate(ends):
        doc.put(f"q.{i}", D.cell(f"Quarter to {_month_end(e)}", "text", "quarter", doc.cells[next(f"{k}.{i}" for k in ids if f"{k}.{i}" in doc.cells)]["source"]))
        rows.append({"cells": {"q": {"cell": f"q.{i}"}, **{k: ({"cell": f"{k}.{i}"} if f"{k}.{i}" in doc.cells else {"blank": "not read"}) for k in ids}}})
    for e in _between(ends):                               # a quarter missing between two that are shown has its row, never left to be noticed
        rows.insert(sum(1 for x in ends if x > e) + sum(1 for x in _between(ends) if x > e), {"cells": {"q": {"text": f"Quarter to {_month_end(e)}"}, **{k: {"blank": "not read"} for k in ids}}})
    names = [label[k] for k in ids]
    table = {"kind": "table", "title": f"{F.whose(short)} {', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else names[0]}, quarter by quarter", "rows": rows,
             "columns": [{"key": "q", "label": "Quarter", "type": "text", "priority": 1},
                         *[{"key": k, "label": head[k], "type": "percent", "priority": n} for n, k in enumerate(ids, 1)]]}          # a phone moves the last one below, never the first asked
    blocks: List[Optional[Dict[str, Any]]] = [table]
    if ask == "casa":
        v = f"{F.whose(short)} CASA ratio was {{casa.0}} at the end of {when}" + (f", against {{casa.{year_ago}}} a year earlier." if year_ago is not None else ".")
        if any(t["id"] and "pay little interest" in t["why"] + t["meaning"] for t in gloss):          # why it matters, asked in the same question: the Glossary's reason
            v += " These deposits pay little interest, so a bank with more of them pays less for the money it lends."
            how = {**(how or {}), "text": spelled(" ".join(f"{t['term']}: {t['meaning']}" for t in gloss))}          # why it matters is in line one: said once
        blocks.append(how)
    elif ask == "npa":                                     # BNK-06: gross and net NPA from the results filing, the PCR as the bank states it
        has_net = "nnpa.0" in doc.cells
        if finance:
            v = f"{F.whose(short)} gross stage three loans (its gross NPA) were {{gnpa.0}} of its loans" + (" and its net stage three {nnpa.0}" if has_net else "")
        else:
            v = f"{F.whose(short)} gross NPA was {{gnpa.0}}" + (" and its net NPA {nnpa.0}" if has_net else "")
        v += f" at the end of {when}"
        last = max((i for i in range(len(ends)) if f"gnpa.{i}" in doc.cells), default=0)
        if finance and last > 0:                           # OWN-16 asks how it moved over the quarters: the first of them, in words
            v += f", against {{gnpa.{last}}} at the end of {_month_end(ends[last])}"
        v += "; its provisions covered {pcr.0} of its bad loans (provision coverage ratio)." if "pcr.0" in doc.cells else "."
        if "pcr.0" in doc.cells:
            scope += f" The provision coverage ratio is as the {'lender' if finance else 'bank'} states it, with or without technical write-offs."
        else:
            blocks.append({"kind": "nothold", "text": f"FinLit hasn't read {F.whose(short)} provision coverage ratio for {when} from its filings; " +
                                                      ("lenders print it with their results or in their investor presentation." if finance else
                                                       "banks print it in their investor presentation, not in the results filing.")})
        if "nnpa.0" not in doc.cells:
            blocks.append({"kind": "nothold", "text": f"FinLit hasn't read {F.whose(short)} {'net stage three' if finance else 'net NPA'} for {when} from its filings yet."})
        plain, meant = _bad_loans_said(doc.cells, ends, year_ago)
        if finance and plain and has_net and f"nnpa.{year_ago}" in doc.cells:          # OWN-16 asks for plain language: what it means first, both figures with a year earlier's
            said = plain.replace("its loans", f"{F.whose(short)} loans", 1) + f": its gross NPA was {{gnpa.0}}, against {{gnpa.{year_ago}}}, and its net NPA {{nnpa.0}}, against {{nnpa.{year_ago}}}, at the end of {when}."
            cover = " Provisions covered {pcr.0} of its bad loans." if "pcr.0" in doc.cells else ""
            v = next((s for s in (said + cover, said.replace(" its gross", " gross").replace(" its net", " net") + cover) if D.words_in(s, doc.cells) <= F.VERDICT_WORDS), v)
        if len(meant) >= 2:
            blocks.insert(1, {"kind": "points", "title": "What the change means", "items": meant})
        blocks.append(how)
    else:
        v = f"{F.whose(short)} capital adequacy ratio (CRAR) was {{car.0}} at the end of {when}" + (", and its common equity tier one ratio {cet1.0}." if "cet1.0" in doc.cells else ".")
        m = GLOSSARY_MIN.search(str((term_of(GLOSSARY_TERM["car"]) or {}).get("how") or ""))
        if m and "car.0" in doc.cells and block.get("basicIndustry") in MIN_BANKS:
            t = term_of(GLOSSARY_TERM["car"]) or {}
            gsrc = doc.source(f"FinLit Glossary: {t.get('term')}", link=f"/glossary#{t.get('id')}")
            doc.put("min.car", D.cell(float(m.group(1)), "pct", "RBI's minimum for most banks, buffers included, as the FinLit Glossary gives it", gsrc))
            doc.cells["gap.car"] = D.derive("difference", "the CRAR less the minimum the Glossary gives, a plain subtraction", ["car.0", "min.car"], doc.cells, "pp",
                                            f"end of the quarter to {when}")
            v = f"{F.whose(short)} capital adequacy ratio (CRAR) was about {{gap.car}} above the minimum of about {{min.car}} for most banks, buffers included: {{car.0}} at the end of {when}." + \
                (" Its common equity tier one ratio was {cet1.0}." if "cet1.0" in doc.cells else "")          # how much above is what was asked
            items = [{"claim": "CRAR {car.0}: about {gap.car} above the minimum of about {min.car}.",
                      "meaning": "RBI's minimum for most banks, buffers included, as the FinLit Glossary gives it; a plain subtraction."}]
            if "cet1.0" in doc.cells:
                items.append({"claim": "Common equity tier one {cet1.0}: FinLit's Glossary holds no minimum for it.", "meaning": "So how far it is above its minimum is not worked out here."})
                blocks.append({"kind": "points", "title": "Against the minimum", "items": items})
            else:
                blocks.append({"kind": "points", "title": "Against the minimum", "items": items + [{"claim": "Common equity tier one: not read from its filings for this quarter."}]})
        else:
            why = ("a small finance or payments bank has a minimum of its own, which FinLit doesn't hold" if block.get("basicIndustry") not in MIN_BANKS
                   else "FinLit's Glossary doesn't hold it")
            blocks.append({"kind": "nothold", "text": f"The minimum {short} must hold: {why}, so FinLit doesn't work out how far above it the bank is."})
        blocks.append(how)
    return _finish("measure", sym, name, doc, v, scope, blocks, follow)


# ------------------------------------------------------------------------------------------------ which answer a question asks for
_VIEW = re.compile(r"\bwhy\b|\bshould\b|\bbuy\b(?! back)|\bsell\b(?!ing)|\bgood\b|\bbad\b|\bsafe\b|\bworth (?:buying|it)\b|\bforecast\w*\b|\btarget\b|"
                   r"\bwhat (?:is|are) an?\b|\bmean(?:s|ing)?\b|\bdefin\w*\b", re.I)


_WHOLE = re.compile(r"\bresults\b|\bvaluation\b|\bagainst (?:its )?peers\b|\bto watch\b", re.I)
_DEFINE = re.compile(r"^\s*[Ww]hat (?:is|are) (?!the\b|its\b|their\b|this\b|[A-Z][\w&.-]*(?:'s?|’s?)?\s)[a-z][a-z /-]*\?\s*$")


# words that make a question about the market, a rule, a fund or many companies, never one company's own facts (tested over the question bank)
_GENERAL = re.compile(r"\brules?\b|\bframework\b|\btaxed\b|\bsectors?\b|\beconom\w+\b|\bindustry\b|\bplatforms?\b|\bwhich stocks\b|"
                      r"\b(?:indian |listed )?companies\b|\bmy portfolio\b|\boptions\b|\bfutures\b|\betfs?\b|\bnris?\b|\bpms\b|\bsips?\b|\bprospectus\b|"
                      r"\bsebi\b|\bvalue at risk\b|\brisk premium\b|\bsharpe\b|\bcompare\b|\bguid(?:ance|ing)\b|\bmanagement (?:say|said)\b|"
                      r"\bstandard deviation\b|\bflexi cap\b|\bfund industry\b|\besg\b|\bpick stocks\b|\bwhich (?:mutual )?funds\b", re.I)


# on a company's page with no company named: the page's company is meant only when a word points to it, or nothing else is the subject
_POINTS = re.compile(r"\b(?:its|this (?:company|stock|share|business|firm)|the company|the company's|the stock|the stock's|the share|the shares|here)\b", re.I)
_ELSE = re.compile(r"\b(?:nifty|sensex|index|indices|(?:the )?markets?|small[- ]?caps?|mid[- ]?caps?|large[- ]?caps?|stocks|equities|companies|rbi|sebi|"
                   r"government|econom\w+|sectors?|industry|banks|funds?|indian (?:shares|stocks|equities|companies)|an? (?:auditor|company|ceo|director|"
                   r"bank|promoter|insider|board|annual report|stock|share)|any stocks?|this (?:week|month)|today|tomorrow)\b", re.I)


_HOW_DONE = re.compile(r"\bhow (?:are|is|do|does) .{0,30}?\b(?:reported|disclosed|filed|calculated|worked out|regulated)\b", re.I)   # how a thing is done in general


def page_meant(question: str) -> bool:
    """Whether a question asked on a company's page, naming no company, is about that company: a word points to it ("its", "this company",
    "the stock"), or nothing else is its subject ("What are the main risks?"). Pure: tested."""
    from .companies import points_at_page
    q = question or ""
    return bool(_POINTS.search(q)) or points_at_page(q, strong_only=True) or not _ELSE.search(q)


def asked(question: str) -> Optional[str]:
    """The answer a question about one company asks for: "mix", "dates", "share", "pay", "insiders", "institutions", "volatility", "redflags",
    or an own-words key of ASKS ("contingent", "related_parties", "auditor", "risks", "management"); None for any other question, or one that
    asks for a view or a definition. Pure: tested."""
    q = question or ""
    try:                                                   # "what did management say about ..." is the call's answer (answersaid) first
        from . import answersaid
        if answersaid.asked(q):
            return None
    except ImportError:
        pass
    if _DEFINE.match(q) or _GENERAL.search(q) or _HOW_DONE.search(q):             # a term, a rule, a market or a fund: not one company's figure
        return None
    if CASA.search(q) or CAPITAL.search(q) or ASSETQ.search(q):   # a bank's own ratio: "why does it matter" is how it is read (the Glossary answers it)
        from .pagecards import KPI_WHY
        rest = KPI_WHY.sub(" ", q.lower())
        if _VIEW.search(rest) or _RANKS.search(rest):
            return None
        return "casa" if CASA.search(q) else "capital" if CAPITAL.search(q) else "npa"
    if FLAGS.search(q):
        return "redflags"
    if INSIDERS.search(q) and not re.search(r"\bshould\b|\bwhy\b", q, re.I):          # "did the promoters buy": what was filed, not a view
        return "insiders"
    if _VIEW.search(q) and not re.search(r"\bwhat (?:is|are) the (?:main )?risks\b|\bwhat are the contingent\b", q, re.I):
        return None
    for key, rx in (("pay", PAY), ("share", SHARE), ("dates", DATES), ("insiders", INSIDERS), ("institutions", INSTITUTIONS), ("volatility", VOLATILE)):
        if rx.search(q):
            return key
    own = asked_words(q)
    if own == "risks" and _WHOLE.search(q):                # "its results, valuation, main risks ...": the whole company is asked for, not one section
        return None
    if own:
        return own
    return "mix" if SEGMENTS.search(q) else None


# ------------------------------------------------------------------------------------------------ one entry for the answer's builder
def answer(who: Mapping[str, Any], ask: str, question: str, tier: str, today: Any) -> Optional[Dict[str, Any]]:
    """The document for a question asked() named, from what the builder gathered about the company (`who`), or None when there is nothing to
    build it from. `tier`: the member's access tier, or "all" (see opens()); `today`: the day in India. Pure: tested."""
    if ask == "mix":
        return mix(who, question)
    if ask == "dates":
        return dates(who, question, today)
    if ask == "share":
        return market_share(who, question)
    if ask == "pay":
        return pay(who, question)
    if ask == "insiders":
        return insiders(who, question)
    if ask == "institutions":
        return institutions(who, question)
    if ask == "volatility":
        return volatility(who, question, tier)
    if ask == "redflags":
        return redflags(who, question, tier)
    if ask == "risks":
        return risks(who, question)
    if ask in BANK_KPIS:
        return bank_kpis(who, ask, question)
    if ask in ASKS:
        return words(who, ask, question)
    return None
