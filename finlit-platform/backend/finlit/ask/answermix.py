"""The answer document for a member's own mix of companies (C3.1 to C3.3 of the owner's 35; the plan the coordinator approved on 27 Dec 2026 at
00:09 UTC, five changes, in scratchpad diversification_plan.md):

  C3.1 "I hold HDFC Bank, Infosys and ITC. What are the main risks in this mix?"
  C3.2 "What would make it more diversified, in general terms?"      (a follow-up: the companies come from the turn before)
  C3.3 "Which sectors am I missing?"

1. verdict first, scope second; 2. the verdict says what the mix leans on, never "well" or "poorly diversified" as a judgement of the member;
3. C3.1 has two sides, "What this mix spreads" / "What it leans on", each company's risk line from FinLit Learn's report on its industry (left
out, never cut, when the report holds none open to the member's plan); 4. no amounts were given, so the mix is read as equal amounts and a
follow-up offers "Tell me the amounts"; 5. C3.2 does not repeat C3.1: it names the sectors not held, with their share of the Nifty 500, and
says plainly that FinLit does not choose investments.

The document is the member's own ("private": True), so it is never passed to the word writer (answerwords refuses a private document).
Describes; never advises. Pure: tests/test_answer_mix.py."""
from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..learn import pack
from . import answerdoc as D
from . import answerfill as F
from . import companywords as W

HOLD = re.compile(r"\b(?:i (?:hold|own|have)|my (?:portfolio|holdings?|shares|stocks)|i(?:'ve| have) (?:bought|invested in))\b", re.I)
RISKS = re.compile(r"\b(?:risks?|risky|lean\w*|depend\w*|exposed|exposure|concentrat\w*)\b", re.I)
DIVERSIFY = re.compile(r"\bdiversif\w*\b|\bspread\w* (?:it|out|more)\b", re.I)
MISSING = re.compile(r"\b(?:which|what) sectors? (?:am i|do i|are) (?:missing|lacking|not (?:in|covered|held))\b|\bsectors? (?:i am|i'm) missing\b|"
                     r"\bmissing (?:any )?sectors?\b", re.I)
FOLLOW = re.compile(r"\b(?:it|this|my mix|the mix|this mix|them)\b|\bam i\b", re.I)
NIFTY500 = "C07"
MOST = 6


def kind(question: str) -> Optional[str]:
    """'missing', 'diversify' or 'risks' for a question about the member's own mix, or None. Pure: tested."""
    q = question or ""
    if MISSING.search(q):
        return "missing"
    if DIVERSIFY.search(q):
        return "diversify"
    if HOLD.search(q) and RISKS.search(q):
        return "risks"
    return None


def carried(question: str, earlier: Sequence[str]) -> str:
    """A follow-up on the mix ("What would make it more diversified?", "Which sectors am I missing?") asked with the companies of the turn that
    named them ("I hold HDFC Bank, Infosys and ITC. ..."), so the document reads the same companies. Newest turn first. Pure: tested."""
    q = " ".join((question or "").split())
    if HOLD.search(q) or kind(q) not in ("missing", "diversify"):
        return question
    first = next((t for t in earlier if HOLD.search(t or "")), "")
    if not first:
        return question
    held = re.split(r"(?<=[.?!])\s+", " ".join(first.split()))[0]
    return f"{held.rstrip('.?!')}. {q}"


def short(name: str) -> str:
    """'HDFC Bank' from 'HDFC Bank Ltd' (the document names the companies as the member did). Pure."""
    return re.sub(r"\s+(?:Ltd\.?|Limited)$", "", (name or "").strip()) or name


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower().replace("&", " ")).strip("-")


def _text(raw: str) -> str:
    raw = re.sub(r"<button.*?</button>", "", raw or "", flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


def industry_doc(c: Dict[str, Any]) -> Optional[str]:
    """FinLit Learn's report on a company's NSE basic industry, from its classification ("A-B-financial-services--banks--private-sector-bank"),
    or None when the pack has none. Pure."""
    if not (c.get("sector") and c.get("industry") and c.get("basic_industry")):
        return None
    doc_id = "A-B-" + "--".join(_slug(c[k]) for k in ("sector", "industry", "basic_industry"))
    return doc_id if pack.doc(doc_id, "quick") is not None else None


def risk_line(doc_id: Optional[str], levels: Sequence[str]) -> Optional[Tuple[str, str, str, str]]:
    """(the one-sentence lead of the report's risks section, its title, its path, its date), when that section is open to the plan and its lead
    is one whole sentence; else None (the side then leaves the company out, never a cut line). Pure."""
    d = pack.doc(doc_id, "quick") if doc_id else None
    s = next((x for x in (d or {}).get("sections") or [] if x.get("key") == "risk" and x.get("access") in levels), None)
    lead = " ".join(str((s or {}).get("lead") or "").split())
    if not lead or not lead.endswith(".") or re.search(r"[.!?]\s+\S", lead[:-1]) or len(lead) > 160:
        return None
    return lead, str(d["title"]), str(d["path"]), str(d["as_of"])[:10]


def index_mix(levels: Sequence[str]) -> Optional[Tuple[List[Tuple[str, float]], str, str, str]]:
    """The Nifty 500's sector weights from its Learn page ((sector, weight %), the page's title, path and date), when that section is open to the
    plan; else None. Pure."""
    d = pack.doc(NIFTY500, "quick")
    s = next((x for x in (d or {}).get("sections") or [] if x.get("key") == "mix" and x.get("access") in levels), None)
    if not s:
        return None
    body = s.get("body_html") or ""
    table = re.search(r"<tbody>(.*?)</tbody>", body, re.S)
    rows = []
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", table[1] if table else "", re.S):
        cells = [_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
        m = re.fullmatch(r"([\d.]+)%", cells[1]) if len(cells) >= 2 else None
        if m:
            rows.append((cells[0], float(m[1])))
    return (rows, str(d["title"]), str(d["path"]), str(d["as_of"])[:10]) if rows else None


def _and(items: Sequence[str]) -> str:
    items = list(items)
    if not items:
        return ""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + f" and {items[-1]}"


WORD = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def _unclassified(held: Sequence[Dict[str, Any]]) -> str:
    """'ITC isn't in FinLit's classification yet' for the companies with no NSE sector (never counted as a sector); '' when all have one."""
    names = [h["name"] for h in held if not h.get("sector")]
    if not names:
        return ""
    return f"{_and(names)} {'is' if len(names) == 1 else 'are'}n't in FinLit's classification yet"


def _classified_by(held: Sequence[Dict[str, Any]]) -> str:
    """Who a sector is not held by, when some holdings have no sector (the coordinator, 27 Dec 2026: never "not held" then): "HDFC Bank or
    Infosys", "the 4 classified ones" past three. Pure."""
    names = [h["name"] for h in held if h.get("sector")]
    return " or ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names) if len(names) <= 3 else f"the {len(names)} classified ones"


def _neither(held: Sequence[Dict[str, Any]]) -> str:
    """'neither HDFC Bank nor Infosys is' / 'HDFC Bank is not' / 'none of the 4 classified ones is'. Pure."""
    names = [h["name"] for h in held if h.get("sector")]
    if len(names) == 1:
        return f"{names[0]} is not"
    if len(names) == 2:
        return f"neither {names[0]} nor {names[1]} is"
    return f"none of {_and(names) if len(names) <= 3 else f'the {len(names)} classified ones'} is"


def _table(title: str, columns: Sequence[Tuple[str, str, str]], rows: Sequence[Sequence[str]], note: str = "") -> Dict[str, Any]:
    def one(v: str) -> Dict[str, str]:
        m = re.fullmatch(r"\{([a-z0-9_.]+)\}", v or "")
        return {"cell": m[1]} if m else ({"text": v} if v else {"blank": "not held"})
    return {"kind": "table", "title": title, **({"note": note} if note else {}),
            "columns": [{"key": k, "label": label, "type": t, "priority": 1 if i < 2 else 2} for i, (k, label, t) in enumerate(columns)],
            "rows": [{"cells": {k: one(v) for (k, _, _), v in zip(columns, r, strict=True)}} for r in rows]}


def _close(blocks: Sequence[Optional[Dict[str, Any]]], doc: "F._Doc", names: Sequence[str], follow: Sequence[str]) -> Dict[str, Any]:
    return {"v": D.VERSION, "type": "comparison", "subject": {"kind": "mine", "id": "mix", "name": _and(names)}, "private": True,
            "cells": doc.cells,
            "blocks": [*(b for b in blocks if b), {"kind": "sources", "items": doc.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}


def mix(question: str, held: Sequence[Dict[str, Any]], levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    """The document for kind(question), from the companies held: each {symbol, name, sector, industry, basic_industry, market_cap (₹ crore),
    roe, debt_to_equity, pe, report (the ratios' date)}; None when the question is not about a mix or fewer than two companies are read."""
    k = kind(question)
    held = [h for h in held if h.get("name")][:MOST]
    if k is None or len(held) < 2:
        return None
    return {"risks": _risks, "diversify": _diversify, "missing": _missing}[k](held, levels)


def _open(levels: Sequence[str]) -> str:
    """" open to your plan", only on a plan with something closed: a member who sees every section is never told of one."""
    return "" if "paid" in levels else " open to your plan"


def _scope(held: Sequence[Dict[str, Any]], extra: str) -> Dict[str, Any]:
    return {"kind": "scope", "text": f"{_and([h['name'] for h in held])}, read as equal amounts, since none were given; {extra}"}


def _sectors(held: Sequence[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for h in held:
        s = str(h.get("sector") or "")
        if s and s not in out:
            out.append(s)
    return out


_TOLD_AS = re.compile(r"^(.+?) (?:are the risks to watch|would show first|are the main risks|matter most|come first)\.$")


def _leading(held: Sequence[Dict[str, Any]], levels: Sequence[str]) -> str:
    """"The main risks are each industry's own: deposit costs and unsecured-loan stress for HDFC Bank; ...", every one from the lead of FinLit
    Learn's report on that industry; '' when one of the companies has no such line, for a risk of only some would read as the whole."""
    parts = []
    for h in held:
        line = risk_line(industry_doc(h), levels)
        m = _TOLD_AS.match(line[0]) if line else None
        if not m or D.typed_figure(m[1]):
            return ""
        keep = m[1] if m[1][:2].isupper() or re.match(r"(?:A|An) [A-Z]", m[1]) else m[1][0].lower() + m[1][1:]
        parts.append(f"{re.sub('^A ', 'a ', keep)} for {h['name']}")
    text = f"The main risks are each industry's own: {'; '.join(parts)}."
    return text if len(text.split()) <= F.VERDICT_WORDS else ""


def _risks(held: Sequence[Dict[str, Any]], levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    doc = F._Doc()
    rows = []
    rep = ""
    for i, h in enumerate(held):
        cid = f"h{i}"
        rep = doc.source(f"FinLit company report, ratios: {h['name']}", date=h.get("report"), link=f"/stocks/{h['symbol']}")
        cap = doc.put(f"{cid}.cap", D.cell(h["market_cap"], "inr_cr", "today", rep)) if isinstance(h.get("market_cap"), (int, float)) else None
        roe = doc.put(f"{cid}.roe", D.cell(h["roe"], "pct", "last 12 months", rep)) if isinstance(h.get("roe"), (int, float)) else None
        de = doc.put(f"{cid}.de", D.cell(h["debt_to_equity"], "x", "last 12 months", rep)) if isinstance(h.get("debt_to_equity"), (int, float)) else None
        rows.append([h["name"], str(h.get("industry") or "not classified"), "{" + cap + "}" if cap else "", "{" + roe + "}" if roe else "",
                     "{" + de + "}" if de else ""])
    sectors = _sectors(held)
    caps = [h["market_cap"] for h in held if isinstance(h.get("market_cap"), (int, float))]
    n = len(held)
    word = WORD.get(n, "these")
    placed = [h for h in held if h.get("sector")]
    unc = _unclassified(held)
    if not placed:
        spread = f"{unc}, so their sectors can't be set side by side"
        spread = spread[0].upper() + spread[1:]
    elif len(placed) == n and len(sectors) == n:
        spread = f"These {word} companies are in {word} different sectors"
    elif len(placed) == n and len(sectors) == 1:
        spread = f"All {word} companies are in one sector, {sectors[0]}"
    else:
        k = len(placed)
        spread = (f"The {WORD.get(k, 'ones')} FinLit classifies {'is' if k == 1 else 'are'} in {WORD.get(len(sectors), 'several')} "
                  f"{'sector' if len(sectors) == 1 else 'sectors'}; {unc}")
    big = ""
    if len(caps) == n and min(caps) >= 100000:          # every one worth ₹1 lakh crore or more: a fall in the whole market reaches them all
        big = f", but all {word} are large companies, so a fall in the whole market would touch them all"
    first = _leading(held, levels)
    if first and big:
        least = min(held, key=lambda h: h["market_cap"])
        doc.put("mix.smallest", D.cell(least["market_cap"], "inr_cr", "today", doc.source(f"FinLit company report, ratios: {least['name']}", date=least.get("report"), link=f"/stocks/{least['symbol']}")))
    # the question asks for the risks: they come before where the companies are filed
    verdict = {"kind": "verdict", "text": first or f"{spread}{big}."}
    table = _table("The companies in this mix", (("name", "Company", "text"), ("ind", "Industry (NSE)", "text"), ("cap", "Market value", "money"),
                                                 ("roe", "Return on equity", "percent"), ("de", "Debt against equity", "multiple")), rows)
    spreads, leans, missing = [], [], []
    for h in held:
        line = risk_line(industry_doc(h), levels)
        if line:
            doc.source(f"FinLit Learn: {line[1]}", date=line[3], link=line[2])          # the risk line holds no figure: its report is listed
            leans.append(f"{h['name']} ({h.get('industry')}): {line[0]}")
        else:
            missing.append(h["name"])
        if h.get("industry"):
            spreads.append(f"{h['name']}: {h['industry']}")
    if len(sectors) > 1:
        spread_points = [f"{WORD.get(len(sectors), 'several').capitalize()} sectors: {_and(sectors)}."] + [f"{p}." for p in spreads][:3]
    else:
        spread_points = []
    sides: Optional[Dict[str, Any]] = {"kind": "twosides", "title": "What this mix spreads, and what it leans on",
             "left": {"title": "What this mix spreads", "points": spread_points[:4], **({} if spread_points else {"emptyWhy": "All the companies are in one sector."})},
             "right": {"title": "What it leans on", "points": leans[:4],
                       **({} if leans else {"emptyWhy": "FinLit's reports on these industries hold no risk line" + _open(levels) + "."})}}
    does = [(h, h["does"]) for h in held if (h.get("does") or {}).get("text") and not D.typed_figure(h["does"]["text"])]
    what = []
    if len(does) == n:                                     # what each one is, in its report's words: how the three differ
        for h, d in does:
            W.sourced(doc, d)
            what.append(d["text"])
    if what and not first and spread_points:               # what each one does says more than the name of its industry, which stands in the table
        sides["left"]["points"] = [spread_points[0], *what][:4]          # type: ignore[index]
        if not leans:                                      # no box that only says it is empty: the line on the plan stands below
            sides = {"kind": "points", "title": "What this mix spreads", "items": [{"claim": spread_points[0]}, *({"claim": f"What {h['name']} does.", "meaning": t} for (h, _), t in zip(does, what))][:4]}
    if first:                                              # the industries' risks are in line one and the industries in the table: neither is told again
        sides = {**(sides or {}), "left": {"title": "What this mix spreads", "points": [f"{spread}.", *what[:3]]}, "right": {"title": "What it leans on", "points": [
            f"All {word} are large companies, each worth {{mix.smallest}} or more, so a fall in the whole market would touch them all."]}} if big else \
            {"kind": "howtoread", "title": "What this mix spreads", "text": f"{spread}."}
    gap = {"kind": "nothold", "text": f"FinLit Learn holds no risk line on the industry of {_and(missing)}{_open(levels)}."} if missing and leans else None
    if not spread_points and not leans:            # nothing to set on either side: no empty block, one line says why
        sides = None
        gap = {"kind": "nothold", "text": f"FinLit holds no sector or risk line{_open(levels)} for these companies to set side by side."}
    return _close([verdict, _scope(held, "each one's FinLit company report and FinLit Learn's report on its industry."), table, sides, gap], doc,
                  [h["name"] for h in held], ["Tell me the amounts", "Which sectors am I missing?", "What would make it more diversified?"])


def _not_held(held: Sequence[Dict[str, Any]], levels: Sequence[str]) -> Tuple[Optional[Tuple[List[Tuple[str, float]], str, str, str]], List[Tuple[str, float]], float]:
    m = index_mix(levels)
    if not m:
        return None, [], 0.0
    mine = set(_sectors(held))
    rest = [(s, w) for s, w in m[0] if s not in mine]
    return m, rest, sum(w for s, w in m[0] if s in mine)


def _diversify(held: Sequence[Dict[str, Any]], levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    doc = F._Doc()
    m, rest, _ = _not_held(held, levels)
    blocks: List[Optional[Dict[str, Any]]] = [
        {"kind": "verdict", "text": "In general terms, a mix is spread more widely when it holds companies in more "
                                    "sectors, of more sizes, and more than one kind of asset."},
        _scope(held, "what a mix is spread across, in general terms; the sectors from the Nifty 500's page on FinLit Learn.")]
    funds = doc.source("FinLit Learn: Mutual fund categories explained", link="/learn/economy/mutual-fund-categories")
    pts = [{"claim": "Companies in more sectors.", "meaning": "Companies in one sector tend to meet the same costs, rules and demand, so one change can reach them all."},
           {"claim": "Companies of more sizes.", "meaning": "Large, mid-sized and small companies have moved differently over the years; a Multi Cap fund, by its rules, "
                                               "holds at least a quarter in each.", "source": funds},
           {"claim": "More than one kind of asset.", "meaning": "Shares, bonds and gold respond to different things; a Multi Asset fund, by its rules, "
                                                              "holds at least a tenth in each of three.", "source": funds}]
    if m and rest:
        src = doc.source(f"FinLit Learn: {m[1]}", date=m[3], link=m[2])
        top = rest[:3]
        for i, (s, w) in enumerate(top):
            doc.cells[f"ns{i}"] = D.cell(w, "pct", f"weight in the Nifty 500, {D.day(m[3])}", src)
        unc = _unclassified(held)
        who = f"{_neither(held)} in" if unc else "none of these companies is in"
        pts[0]["meaning"] += f" The largest sectors of the Nifty 500 that {who}: " + \
            _and([f"{s} ({{ns{i}}})" for i, (s, _) in enumerate(top)]) + "." + \
            (f" {unc[0].upper() + unc[1:]}, so {'it' if unc.count(' and ') == 0 else 'they'} may be in one of them." if unc else "")
    blocks.append({"kind": "points", "title": "What a mix is spread across", "items": pts})
    blocks.append({"kind": "nothold", "text": "FinLit doesn't choose investments: this is how spreading works, not what to buy."
                   + ("" if m else " The Nifty 500's sector weights are in a part of FinLit Learn your plan doesn't open.")})
    return _close(blocks, doc, [h["name"] for h in held], ["Which sectors am I missing?", "What are the main risks in this mix?"])


def _missing(held: Sequence[Dict[str, Any]], levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    doc = F._Doc()
    m, rest, mine_w = _not_held(held, levels)
    sectors = _sectors(held)
    unc = _unclassified(held)
    if not sectors:
        for h in held:
            doc.source(f"FinLit company report, NSE classification: {h['name']}", link=f"/stocks/{h['symbol']}")
        return _close([{"kind": "verdict", "text": f"{unc[0].upper() + unc[1:]}, so FinLit can't say which sectors they're in or missing."},
                       _scope(held, "their NSE sectors from FinLit's classification."),
                       {"kind": "nothold", "text": "FinLit's classification doesn't place these companies in a sector yet."}], doc,
                      [h["name"] for h in held], ["Tell me the amounts", "What are the main risks in this mix?"])
    if not m:
        for h in held:
            doc.source(f"FinLit company report, NSE classification: {h['name']}", link=f"/stocks/{h['symbol']}")
        return _close([{"kind": "verdict", "text": f"These companies are in {_and(sectors)}." + (f" {unc}." if unc else "")},
                       _scope(held, "their NSE sectors from FinLit's classification."),
                       {"kind": "nothold", "text": "The Nifty 500's sector weights, which show what else the market holds, are in a part of FinLit "
                                                   "Learn your plan doesn't open."}], doc, [h["name"] for h in held],
                      ["Tell me the amounts", "What are the main risks in this mix?"])
    src = doc.source(f"FinLit Learn: {m[1]}", date=m[3], link=m[2])
    when = f"weight in the Nifty 500, {D.day(m[3])}"
    doc.cells["mine"] = D.cell(round(mine_w, 2), "pct", when, src)
    for i, (s, w) in enumerate(rest[:3] if not unc else []):
        doc.cells[f"top{i}"] = D.cell(w, "pct", when, src)
    if unc:      # a holding with no sector: no sector may read as missing (the coordinator, 27 Dec 2026)
        who = _and([h["name"] for h in held if h.get("sector")])
        verdict = {"kind": "verdict", "text": f"{who} {'is' if len([h for h in held if h.get('sector')]) == 1 else 'are'} in {_and(sectors)}, which "
                                              f"together weigh {{mine}} of the Nifty 500. {unc[0].upper() + unc[1:]}, so FinLit can't say which "
                                              f"sectors this mix is missing."}
    else:
        verdict = {"kind": "verdict", "text": f"These companies are in {_and(sectors)}, which together weigh {{mine}} of the Nifty 500. The largest "
                                              f"sectors they're not in are " + _and([f"{s} ({{top{i}}})" for i, (s, _) in enumerate(rest[:3])]) + "."}
    rows = []
    shown = [x for x in m[0] if x[0] in sectors] + rest[:max(0, 10 - len([x for x in m[0] if x[0] in sectors]))]
    shown = [x for x in m[0] if x in shown]                                   # in the page's own order, the heaviest first
    for i, (s, w) in enumerate(shown):
        cid = f"w{i}"
        doc.cells[cid] = D.cell(w, "pct", when, src)
        rows.append([s, "{" + cid + "}", "held" if s in sectors else (f"not by {_classified_by(held)}" if unc else "not held")])
    left = [x for x in m[0] if x not in shown]
    note = ""
    if left:
        doc.cells["rest"] = D.cell(round(sum(w for _, w in left), 2), "pct", when, src)
        note = "The smaller sectors, {rest} together, are not shown."
    table = _table("The Nifty 500's sectors, and which ones these companies are in", (("s", "Sector", "text"), ("w", "Weight", "percent"),
                                                                                      ("h", "In this mix", "text")), rows, note)
    top = [s for s, _ in rest[:3]]                         # past six: the lightest sectors these companies aren't in go to the detailed answer first
    spare = [i for i in reversed(range(len(shown))) if shown[i][0] not in top]
    for i in sorted(spare, key=lambda i: shown[i][0] in sectors)[:max(0, len(shown) - F.SHORT_ROWS)]:
        table["rows"][i]["detail"] = True
    return _close([verdict, _scope(held, "their NSE sectors from FinLit's classification, beside the Nifty 500's sector weights."), table,
                   {"kind": "howtoread", "text": "The weights show how the market's value is spread, not how a mix should be. FinLit doesn't choose "
                                                 "investments."}], doc, [h["name"] for h in held],
                  ["What would make it more diversified?", "What are the main risks in this mix?"])
