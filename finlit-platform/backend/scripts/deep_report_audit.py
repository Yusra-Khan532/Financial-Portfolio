"""Task #754: check a deep sector report before it is added to FinLit Learn (finlit/learn/data/deep/).

    python scripts/deep_report_audit.py <report.json> [--facts <facts.json>]     exit 0 = passes, 1 = an error

Three checks, each printed with where it failed:
  1. The site's own pre-publish checks on every section (finlit/learn/checks.py: a one-line answer that answers, no advice words, no broker or
     unofficial link for a number, no sample values), after the site's own cleaning (sanitize).
  2. Depth (docs/learn-deep/STANDARD.md): the required sections, at least MIN_WORDS words of prose, MIN_TABLES tables, and each analysis section at
     least its minimum words of prose.
  3. Numbers: every figure in the report (₹ amounts, percentages, multiples, counts) must appear in the fact file it names, as a value or a display
     text, or in the pack text the fact file carries; a figure found nowhere is an error. Years, quarter and FY labels and section numbers are not
     figures. Rounding is allowed: 12.34 in the facts covers 12.3 and 12.
  4. Live figures (task #764, plan A5): every price-moved figure marked in the report (<span class="lv" data-lv="...">) is a mark the site can
     fill (finlit/learn/figures.py), and filled with the fact file's own figures it reads exactly as written, so the report says on the day it is
     added what it was written to say. A report with no marks gets a warning (its prices would never move: STANDARD.md, "Live figures").
  5. Bases and sums (task #766, the team's comparison of 18 Dec 2026; each rule fails the mistake it is named after):
     - measures: a bank's "revenue" is its interest earned, never labelled "interest plus other income" or total income (point 1);
     - net profit names its basis, "attributable to shareholders", in the method and at the report's first profit figure (point 5);
     - P/E: one basis, the market value over the last four quarters' profit attributable to shareholders (the fact file's `pe_ttm`); the
       method names it, no live mark reads the stored P/E, and every company P/E in a table or a sentence is that company's `pe_ttm` (point 4);
     - the split: a table or a paragraph splitting the industry adds up to the fact file's total, with its "Not classified" row (point 3);
     - overlap: where a company is inside another's results (learn/measures.OVERLAP), no plain (double-counted) total is quoted and the method
       names the company left out (point 6);
     - one date: every "prices of <date>" and the date mark are the fact file's own date (point 2).
"""
from __future__ import annotations

import argparse
import html
from collections import Counter
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import checks, figures, measures, sanitize   # noqa: E402

REQUIRED = ("key", "overview", "demand", "money", "quarter", "peer", "profit", "bs", "drivers", "policy", "val", "risk", "watch", "cos", "faq",
            "gloss", "meth")
MIN_SECTION_WORDS = {"overview": 300, "demand": 300, "money": 300, "quarter": 300, "profit": 250, "bs": 250, "drivers": 400, "policy": 200,
                     "val": 200, "risk": 300, "watch": 150, "cos": 1000}
MIN_WORDS = 5000
MIN_TABLES = 8
BANNED_NAMES = re.compile(r"multibagg|\biris\b(?!\s+business)|research desk", re.I)   # IRIS Business Services is a listed company
NUM = re.compile(r"(?<![\w.])[−\-+]?(?:₹\s?)?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|×|x\b|Cr\b|crore|lakh|bn|billion|mn|million|pp|points?|bps))?")
LABEL = re.compile(r"^(?:19|20)\d\d$")


def prose_words(h: str) -> int:
    t = re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", h or "")
    return len(re.sub(r"<[^>]+>", " ", t).split())


def text_of(h: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).replace("&nbsp;", " "))


def norm(tok: str) -> Tuple[str, str]:
    """('12.3', '%') from '+12.3%': the bare number (no sign, no grouping) and its unit."""
    t = tok.strip().replace("₹", "").replace("−", "-").strip()
    m = re.match(r"^[+\-]?([\d,]*\.?\d+)\s?(.*)$", t)
    if not m:
        return "", ""
    return m.group(1).replace(",", ""), m.group(2).strip().lower()


def variants(v: float) -> Set[str]:
    out = {f"{v:.0f}", f"{v:.1f}", f"{v:.2f}"}
    if float(int(v)) == v:
        out.add(str(int(v)))
    return {s.rstrip("0").rstrip(".") if "." in s else s for s in out} | out


def fact_numbers(facts: Any) -> Set[str]:
    out: Set[str] = set()

    def walk(o: Any) -> None:
        if isinstance(o, bool) or o is None:
            return
        if isinstance(o, (int, float)):
            out.update(variants(abs(float(o))))
        elif isinstance(o, str):
            for m in NUM.finditer(o):
                n, _ = norm(m.group(0))
                if n:
                    out.add(n)                        # the figure exactly as the text writes it (3.996 litres stays 3.996)
                    try:
                        out.update(variants(abs(float(n))))
                    except ValueError:
                        pass
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(facts)
    return out


def is_label(tok: str) -> bool:
    """A bare year (2026) or a small whole number (a count, an ordinal, a day of the month up to 12) is not checked. FY27, Q2 and similar never match
    NUM at all (a digit right after a letter is not a figure)."""
    n, unit = norm(tok)
    if not n:
        return True
    return not unit and (bool(LABEL.match(n)) or (n.isdigit() and int(n) <= 12))


def audit_numbers(doc: Dict[str, Any], facts: Any) -> List[str]:
    known = fact_numbers(facts)
    bad: List[str] = []
    for s in doc["sections"]:
        if s["key"] in ("gloss",):
            continue
        t = text_of((s.get("lead") or "") + " " + (s.get("body_html") or ""))
        for m in NUM.finditer(t):
            tok = m.group(0)
            if is_label(tok):
                continue
            n, _ = norm(tok)
            if n not in known and n.rstrip("0").rstrip(".") not in known:
                bad.append(f"{s['key']}: {tok!r} not in the fact file (…{t[max(0, m.start() - 50):m.end() + 20]}…)")
    return bad


def site_checks(doc: Dict[str, Any], facts: Any = None) -> List[str]:
    """The site's pre-publish checks. Task #810: a link to an unlisted company's own site (its annual report, `site` in the unlisted file)
    is its source by the rules of task #792, not a warning."""
    from finlit.learn import unlisted as _u
    own = {_u._host(c.get("site") or "") for c in ((facts or {}).get("unlisted") or {}).get("companies") or [] if c.get("site")}
    out = []
    for s in doc["sections"]:
        sec = dict(s, body_html=sanitize.clean(s.get("body_html") or ""), lead=sanitize.clean(s.get("lead") or ""))
        for i in checks.run_section(doc["doc_id"], sec):
            m = re.search(r"official source: ([A-Za-z0-9.-]+)", i.what) if i.rule == "official_source" else None
            if m and _u._on(m.group(1).lower().removeprefix("www."), tuple(h for h in own if h)):     # its own site or a part of it
                continue
            out.append(f"{i.level}: {i.where}: {i.what} [{i.rule}]")
    return out


def names_another_site(text: str, facts: Any = None) -> bool:
    """A banned name (another site or its labels) in the text. A listed company of the group whose name only begins like one (IRIS RegTech
    Solutions, Iris Clothings: their first two words begin the name as the fact file holds it) is a company, not that site (task #869, for
    A3-odd's Software Products and Garments reports). Pure: tested."""
    listed = [re.findall(r"[a-z0-9&]+", re.sub(r"\s+(ltd|limited)\.?$", "", str(c.get("name") or ""), flags=re.IGNORECASE).lower())
              for c in (facts or {}).get("companies") or []]
    plain = re.sub(r"<[^>]+>", " ", text or "")        # the words as read (a link's address is a stock symbol, not a site)
    for m in BANNED_NAMES.finditer(plain):
        after = re.findall(r"[a-z0-9&]+", plain[m.start():m.start() + 160].lower())
        if not any(len(n) >= 2 and after[:2] == n[:2] for n in listed):
            return True
    return False


def depth(doc: Dict[str, Any], facts: Any = None) -> List[str]:
    out = []
    keys = [s["key"] for s in doc["sections"]]
    out += [f"missing section {k}" for k in REQUIRED if k not in keys]
    total = sum(prose_words(s.get("body_html") or "") for s in doc["sections"])
    tables = sum((s.get("body_html") or "").count("<table") for s in doc["sections"])
    if total < MIN_WORDS:
        out.append(f"{total} words of prose (at least {MIN_WORDS})")
    if tables < MIN_TABLES:
        out.append(f"{tables} tables (at least {MIN_TABLES})")
    for s in doc["sections"]:
        need = MIN_SECTION_WORDS.get(s["key"])
        have = prose_words(s.get("body_html") or "")
        if need and have < need:
            out.append(f"{s['key']}: {have} words of prose (at least {need})")
    for s in doc["sections"]:
        if names_another_site((s.get("body_html") or "") + " " + (s.get("lead") or ""), facts):
            out.append(f"{s['key']}: names another site or its labels")
    return out


def live_marks(doc: Dict[str, Any], facts: Any) -> Tuple[List[str], int]:
    """Every live figure mark: readable, and with the fact file's figures it reads as written. Returns (errors, marks)."""
    rows = facts.get("companies") or []
    figs = {"as_of": facts.get("as_of"), "group": figures.group_of(rows), "companies": figures.companies_of(rows)}
    out, n = [], 0
    for s in doc["sections"]:
        for where, h in (("lead", s.get("lead")), ("body", s.get("body_html"))):
            for key, was in figures.marks(h or ""):
                n += 1
                if not figures.check_key(key):
                    out.append(f"{s['key']} {where}: a live figure mark the site cannot read: {key!r}")
                    continue
                now = figures.text_for(key, figs)
                if now != was:
                    out.append(f"{s['key']} {where}: live figure {key} reads {now!r} with the fact file's figures, written {was!r}")
    return out, n


# ------------------------------------------------------------------------------------------------------------------------ 5. bases and sums
MONTHS = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
TOTAL_LABEL = re.compile(r"revenue\W{0,3}\(?\s*(?:" + "|".join(re.escape(w) for w in measures.TOTAL_INCOME_WORDS if w != "total income") + r")"
                         r"|revenue[^.;]{0,40}?\b(?:is|means|equals|=)\s+(?:the\s+)?(?:bank's\s+)?(?:"
                         + "|".join(re.escape(w) for w in measures.TOTAL_INCOME_WORDS) + r")", re.I)
PE_TEXT = (re.compile(r"P/E(?:\s+(?:of|is|was|at|stood at|near))?\s*(?:<[^>]+>\s*)*(\d+(?:\.\d+)?)\s*(?:</span>\s*)?×"),
           re.compile(r"(\d+(?:\.\d+)?)\s*(?:</span>\s*)?(?:×|\s+times)\s*(?:its\s+|trailing\s+|the\s+last\s+four\s+quarters'\s+)?(?:earnings|profit)"))
PROFIT_FIGURE = re.compile(r"profit[^.]{0,60}₹\s?\d[\d,]*|₹\s?\d[\d,.]*\s*(?:lakh\s+)?(?:Cr\b|crore)?[^.]{0,30}\bof\s+(?:net\s+)?profit", re.I)
SENTENCE = re.compile(r"(?:[^.!?]|[.!?](?=\d))+(?:[.!?](?!\d)|$)")       # a decimal point never ends a sentence


GENERIC = {"india", "indian", "state", "bank", "union", "central", "national", "global", "first", "united", "the", "small", "punjab", "western",
           "eastern", "southern", "northern", "hindustan", "bharat", "national", "power", "infra", "cement", "motors", "auto", "tech", "software",
           "worth",      # task #776: "Worth ₹… it trades at …" is not Worth Peripherals
           # A3 batch 1 (18 Dec 2026): ordinary words of a Finance, Capital Markets, Retailing or Electrical heading ("Investment" read as The
           # Investment Trust of India)
           "investment", "investments", "finance", "financial", "capital", "housing", "credit", "securities", "asset", "money", "fund", "home",
           "general", "insurance", "energy", "electric", "electricals", "retail", "consumer", "paints", "industries", "holdings", "ventures",
           "enterprises", "trust", "cables", "wires", "systems", "services",
           "share"}      # task #824: "share" of value is not Share India Securities


def _short(name: str) -> str:
    n = re.sub(r"\s+(?:Ltd|Limited|Ltd\.)$", "", (name or "").strip(), flags=re.I)
    return re.sub(r"^The\s+", "", n, flags=re.I)


def _stem(label: str) -> str:
    return re.sub(r"[^a-z ]", "", (label or "").lower()).replace("banks", "bank").replace("companies", "company").strip()


def _tables(h: str) -> List[List[List[str]]]:
    """Each table as rows of cell texts (header row first)."""
    out = []
    for t in re.findall(r"<table[\s\S]*?</table>", h or ""):
        rows = []
        for tr in re.findall(r"<tr[\s\S]*?</tr>", t):
            rows.append([text_of(c).strip() for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", tr)])
        out.append(rows)
    return out


def bases(doc: Dict[str, Any], facts: Any) -> List[str]:
    out: List[str] = []
    agg = facts.get("aggregate") or {}
    secs = doc["sections"]
    meth = text_of(next((s.get("body_html") or "" for s in secs if s["key"] == "meth"), ""))

    # point 1: what a lender's "revenue" is
    ms = facts.get("measures") or {}
    if measures.is_lender(facts.get("industry") or "") or ms.get("lender"):     # task #776: a sector or macro sector with banks in it too
        for s in secs:
            t = text_of((s.get("lead") or "") + " " + (s.get("body_html") or ""))
            for m in TOTAL_LABEL.finditer(t):
                out.append(f"{s['key']}: a bank's revenue is its interest earned, not {m.group(0)!r} (facts 'measures'; total income is its own line)")
        if "interest earned" not in meth.lower():
            out.append("meth: does not say that a bank's revenue is its interest earned (facts 'measures')")

    # point 5: the net profit's basis, in the method and at the first profit figure
    basis = measures.BASIS_NET_PROFIT
    if basis not in meth:
        out.append(f"meth: does not name the net profit's basis ({basis!r})")
    first = next((s for s in secs if s["key"] not in ("meth", "gloss") and PROFIT_FIGURE.search(text_of(s.get("body_html") or ""))), None)
    if first and basis not in text_of((first.get("lead") or "") + " " + (first.get("body_html") or "")):
        out.append(f"{first['key']}: the report's first profit figure does not name its basis ({basis!r})")

    # point 4: one P/E basis
    if "last four quarters" not in meth:
        out.append("meth: does not name the P/E's basis (market value over the last four quarters' profit attributable to shareholders)")
    cos = facts.get("companies") or []
    pe_of = {c["symbol"]: c.get("pe_ttm") for c in cos}
    names = [(_short(c.get("name")).lower(), c["symbol"]) for c in cos if c.get("name")]
    # a short form a report uses ("UltraTech", "Persistent"): a name's first word, when no other company of the industry starts with it
    firsts = Counter(n.split()[0] for n, _ in names if n)
    names += [(n.split()[0], sym) for n, sym in names if n and firsts[n.split()[0]] == 1 and len(n.split()[0]) >= 5
              and n.split()[0] not in GENERIC and len(n.split()) > 1]
    by_name = sorted(names, key=lambda x: -len(x[0]))
    medians = {f"{v:.1f}" for v in [agg.get("median_pe_ttm")] + [r.get("median_pe_ttm") for r in (agg.get("split") or {}).get("rows") or []]
               if isinstance(v, (int, float))}
    allowed = {f"{v:.1f}" for v in pe_of.values() if isinstance(v, (int, float))} | medians

    def named(txt: str, h: str) -> Set[str]:
        syms = {html.unescape(x) for x in re.findall(r'href="/stocks/([^"]+)"', h)}
        low = txt.lower()
        for nm, sym in by_name:
            if nm and re.search(r"(?<![a-z])" + re.escape(nm) + r"(?![a-z])", low):
                syms.add(sym)
        return syms
    for s in secs:
        h = (s.get("lead") or "") + " " + (s.get("body_html") or "")
        for key, _ in figures.marks(h):
            if key.split(":")[0] == "c" and key.split(":")[2:3] == ["pe"] or key.startswith("a:median_pe:") or key == "a:with_pe":
                out.append(f"{s['key']}: live mark {key} reads the stored P/E; a deep report's P/E is pe_ttm / median_pe_ttm")
        for t in _tables(s.get("body_html") or ""):
            if not t or not any(re.match(r"^P/E\b", c) for c in t[0]):
                continue
            col = next(i for i, c in enumerate(t[0]) if re.match(r"^P/E\b", c))
            raw = re.findall(r"<table[\s\S]*?</table>", s.get("body_html") or "")
            for row_txt, row_html in zip(t[1:], _rows_html(raw[_tables(s.get("body_html") or "").index(t)])[1:]):
                if col >= len(row_txt):
                    continue
                syms = named(row_txt[0], row_html.split("</t")[0])
                if len(syms) != 1:
                    continue
                want = pe_of.get(next(iter(syms)))
                got = re.sub(r"[^\d.–-]", "", row_txt[col])
                exp = f"{want:.1f}" if isinstance(want, (int, float)) else "–"
                if got.replace("-", "–") != exp:
                    out.append(f"{s['key']}: P/E of {row_txt[0]} written {row_txt[col]!r}; on the report's basis (pe_ttm) it is {exp}")
        plain_h = re.sub(r"<table[\s\S]*?</table>", " ", h)
        # in "Company snapshots" a sentence without a company name is about the company its heading names (task #766: "P/E 84.1×" under
        # Torrent Pharmaceuticals' heading passed as any company's figure)
        blocks = re.split(r"(<h3[^>]*>[\s\S]*?</h3>)", plain_h) if s["key"] == "cos" else [plain_h]
        current: Set[str] = set()
        for blk in blocks:
            if blk.startswith("<h3"):
                current = named(text_of(blk), blk)
                continue
            for sent in SENTENCE.findall(blk):
                t = text_of(sent)
                if "P/E" not in t and "earnings" not in t and "profit" not in t:
                    continue
                out.extend(_pe_in_sentence(s["key"], t, sent, named, current, pe_of, medians, allowed))
    return out


def _pe_in_sentence(key, t, sent, named, current, pe_of, medians, allowed) -> List[str]:
    """Every P/E written in one sentence must be the pe_ttm of a company it names (else of the company its heading names), or a median."""
    out = []
    for rx in PE_TEXT:
        for m in rx.finditer(t):
            v = f"{float(m.group(1)):.1f}"
            syms = named(t, sent) or set(current)
            ok = ({f"{pe_of[x]:.1f}" for x in syms if isinstance(pe_of.get(x), (int, float))} | medians) if syms else allowed
            if v not in ok:
                out.append(f"{key}: P/E {m.group(0)!r} is not on the report's basis (pe_ttm) for {sorted(syms) or 'any company'} (…{t[:140]}…)")
    return out


def bases_rest(doc: Dict[str, Any], facts: Any) -> List[str]:
    out: List[str] = []
    agg = facts.get("aggregate") or {}
    secs = doc["sections"]
    meth = text_of(next((s.get("body_html") or "" for s in secs if s["key"] == "meth"), ""))
    cos = facts.get("companies") or []

    # point 3: the split adds up
    split = agg.get("split")
    if split:
        stems = {_stem(r["label"]): r for r in split["rows"]}
        for s in secs:
            for t in _tables(s.get("body_html") or ""):
                hits = [row for row in t[1:] if row and _stem(row[0]) in stems]
                if len(hits) < 2:
                    continue
                col = next((i for i, c in enumerate(t[0]) if re.match(r"^(?:Listed|Companies|Banks|Count|Number)\b", c, re.I)), None)
                if col is None:
                    out.append(f"{s['key']}: a split table without a count column (Listed)")
                    continue
                seen = {_stem(row[0]): row for row in hits}
                for st, r in stems.items():
                    if st not in seen:
                        out.append(f"{s['key']}: the split table leaves out the row {r['label']!r} ({r['companies']} companies); its rows must add up to {split['total']}")
                    elif re.sub(r"\D", "", seen[st][col]) != str(r["companies"]):
                        out.append(f"{s['key']}: split row {r['label']!r} written {seen[st][col]!r}, the fact file has {r['companies']}")
            for para in re.findall(r"<p>([\s\S]*?)</p>", s.get("body_html") or ""):
                ns = [int(x) for x in re.findall(r"\b(\d+)\s+listed\b", text_of(para))]
                if len(ns) >= 2 and sum(ns) != split["total"] and split["total"] not in ns:
                    out.append(f"{s['key']}: a split in words adds up to {sum(ns)} ({'+'.join(map(str, ns))}), not the fact file's {split['total']}")

    # point 6: no double-counted total where an overlap exists
    if agg.get("overlap"):
        bad = [agg.get("total_value_text_with_overlap")]
        g = agg.get("total_value_cr_with_overlap")
        if isinstance(g, (int, float)):
            bad.append(f"{g / 1e5:.2f} lakh")
        w = ((agg.get("quarter_sums") or {}).get("with_overlap") or {})
        bad += [(w.get("revenue_text") or [None])[-1], (w.get("net_profit_text") or [None])[-1]]
        for s in secs:
            t = text_of((s.get("lead") or "") + " " + (s.get("body_html") or ""))
            for b in filter(None, bad):
                if b in t:
                    out.append(f"{s['key']}: quotes {b!r}, a total that counts a company twice (facts 'overlap'); quote the adjusted figure")
        names = {c["symbol"]: _short(c.get("name")) for c in cos}
        for e in agg["overlap"]:
            if names.get(e["leave_out"], e["leave_out"]).lower() not in meth.lower():
                out.append(f"meth: does not say that {names.get(e['leave_out'])} is left out of the sums ({e['why']})")

    # point 2: one date for the prices
    want = figures.day(facts.get("as_of"))
    for s in secs:
        h = (s.get("lead") or "") + " " + (s.get("body_html") or "")
        for m in re.finditer(r"prices of (\d{1,2} (?:" + MONTHS + r") \d{4})", text_of(h)):
            if m.group(1) != want:
                out.append(f"{s['key']}: 'prices of {m.group(1)}', but the fact file's prices are of {want}")
        for key, was in figures.marks(h):
            if key == "d" and was != want:
                out.append(f"{s['key']}: the date mark reads {was!r}, the fact file's date is {want}")
    return out


# ------------------------------------------------------------------------------------------------------------------------ live marks in context
# Task #890 follow-up (the coordinator's [launch] item of 22 Dec 2026; A3-odd found it on Cement): a live mark is a company's live figure
# (c:<SYMBOL>:<metric>:...). Written into the wrong sentence it shows another company's figure, or another metric, every night, while the
# number matched on the day it was written, so the number checks pass it. Two checks, each needing positive evidence so a correct page never
# fails: (1) company: a sentence names a company that has no live figure of its own there AND holds a live figure of a company it does not
# name (by name, short name or /stocks/ link; the company of the h3 above a snapshot counts as named; a sentence that opens with "It", "Its",
# "The company"... refers back and is not judged); (2) metric: the words of the clause just before a figure name another measure (net debt,
# margin, ROE, a P/E beside a P/B...) and neither they nor the words just after it name the figure's own measure.
MARK_OWN = {
    "pe_ttm": r"\bearnings\b|\bprofit|\bp\s*/\s*e\b|price[- ]to[- ]earnings|\bpe\b",
    "pb": r"\bbook\b|\bp\s*/\s*b\b|price[- ]to[- ]book|\bpb\b",
    "dividend_yield": r"dividend|\byield",
    "market_cap": r"market value|market cap|worth|valued|value|₹|crore|\bcr\b|largest|biggest|smallest",
    "share_of_value_pct": r"share|value|weight|%\s*of",
    "pct_from_high": r"high|peak|below",
}
MARK_OTHER = {
    "pe_ttm": r"\bp\s*/\s*e\b|price[- ]to[- ]earnings",
    "pb": r"\bp\s*/\s*b\b|price[- ]to[- ]book",
    "dividend_yield": r"dividend yield",
    "debt": r"net debt|debt[- ]to[- ](?:equity|ebitda)|\bebitda\b|operating profit|interest cover",
    "margin": r"\bmargin",
    "roe": r"return on equity|\broe\b|return on capital|\broce\b",
}
_BLOCK = re.compile(r"<(p|li|h3|h4|caption)\b[^>]*>([\s\S]*?)</\1>", re.I)
_MARKTAG = re.compile(r'<span class="lv" data-lv="([^"]+)">([^<]*)</span>')
_LINK = re.compile(r'<a\b[^>]*href="/stocks/([^"/?#]+)[^"]*"[^>]*>')
_PRONOUN = re.compile(r"\s*(?:it|its|it's|they|their|both|each|the company|the bank|the stock|its shares)\b", re.I)


def _company_keys(facts: Any, lower_words: Optional[Set[str]] = None) -> Dict[str, List[Tuple[bool, str]]]:
    """Each company's names as a sentence may write them: (case-sensitive, text). The symbol (when it is letters), the short name, its first
    two words, and its first word when it is not an ordinary word (GENERIC) and has 4 letters or more."""
    out: Dict[str, List[Tuple[bool, str]]] = {}
    for c in facts.get("companies") or []:
        sym, short = c.get("symbol") or "", _short(c.get("name") or "")
        keys: List[Tuple[bool, str]] = []
        if re.fullmatch(r"[A-Z][A-Z&-]{1,19}", sym):
            keys.append((True, sym))
        if len(short) >= 3:
            keys.append((False, short.lower()))
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9&'.-]*", re.sub(r"\(.*?\)", " ", short))]
        if len(words) >= 2 and not all(w.lower() in GENERIC for w in words[:2]):
            keys.append((False, " ".join(words[:2]).lower()))
        if words and re.fullmatch(r"[A-Z][A-Z&]{2,}", words[0]) and words[0].lower() not in GENERIC:
            keys.append((True, words[0]))                 # an acronym as printed (HDFC, ICICI); an ordinary capitalised word never counts
        elif (words and len(words[0]) >= 5 and words[0].lower() not in GENERIC and lower_words is not None
              and words[0].lower() not in lower_words):
            keys.append((True, words[0]))                 # a name the report only ever writes capitalised (Wakefit, Imagicaaworld), never "steel"
        out[sym] = keys
    return out


class _Names:
    """Every company's keys, looked up by a plain substring test first, so a sentence costs one cheap pass, not a regex per company."""

    def __init__(self, keys: Dict[str, List[Tuple[bool, str]]]):
        self.by: Dict[Tuple[bool, str], Set[str]] = {}
        for sym, ks in keys.items():
            for cs, k in ks:
                self.by.setdefault((cs, k), set()).add(sym)

    def said(self, text: str) -> Dict[str, Set[str]]:
        """{symbol: the key texts of it the text names}."""
        out: Dict[str, Set[str]] = {}
        low = text.lower()
        for (cs, k), syms in self.by.items():
            hay = text if cs else low
            if k in hay and re.search(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", hay):
                for sym in syms:
                    out.setdefault(sym, set()).add(k.lower())
        return out


def _brackets(text: str) -> List[Tuple[int, int]]:
    out, stack = [], []
    for k, ch in enumerate(text):
        if ch == "(":
            stack.append(k)
        elif ch == ")" and stack:
            out.append((stack.pop(), k))
    return out


# a figure that is itself an end of a live range: "between <figure>", "between <figure> and <figure>", "from <figure> to <figure>"
_RANGE_END = re.compile(r"(?:\b(?:between|from)\s*(?:₹\s*)?|\b(?:between|from)\s*(?:₹\s*)?\x00\d+\x00[^\x00]{0,20}?\b(?:and|to)\s*(?:₹\s*)?)$", re.I)


def _clause(text: str, at: int) -> Tuple[int, int]:
    """The clause around position `at`: from the comma or semicolon before it to the one after it, counting only those outside brackets,
    so "Ramco (0.49, 2.5×)" is one clause with its company. Pure."""
    depth, marks_ = 0, []
    for k, ch in enumerate(text):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif ch in ",;" and depth == 0 and not (ch == "," and 0 < k < len(text) - 1 and text[k - 1].isdigit() and text[k + 1].isdigit()):
            marks_.append(k)                       # a comma inside a figure (₹16,440) is not a clause break
    # " and " / " while " right after a figure starts a new clause ("Firstsource at 28.8× and IGI at 29.9×"); "Jammu and Kashmir Bank" does not
    for m in re.finditer(r"(?:(?<=[\d×%)])|(?<=\bCr))\s*(?:and|while|whereas|against)\s+(?=[A-Z\x00])", text):
        if not any(a <= m.start() <= b for a, b in _brackets(text)):
            marks_.append(m.start())
    marks_.sort()
    lo = max([k for k in marks_ if k < at] + [-1]) + 1
    hi = min([k for k in marks_ if k > at] + [len(text)])
    return lo, hi


def mark_context(doc: Dict[str, Any], facts: Any) -> List[str]:
    """Live company figures written into a sentence about another company or another measure (see above). Each error names the section,
    the mark and the sentence."""
    prose = " ".join(text_of((s.get("lead") or "") + " " + (s.get("body_html") or "")) for s in doc["sections"])
    keys = _company_keys(facts, set(re.findall(r"(?<![A-Za-z])[a-z][a-z]+", prose)))
    names = _Names(keys)
    out: List[str] = []
    for s in doc["sections"]:
        html_ = (s.get("lead") or "") and f"<p>{s.get('lead')}</p>"
        html_ += re.sub(r"<table[\s\S]*?</table>", " ", s.get("body_html") or "")
        heading: Optional[str] = None
        for tag, inner in _BLOCK.findall(html_):
            if tag.lower() in ("h3", "h4"):
                ht = text_of(inner).strip()
                link = _LINK.search(inner)
                exact = [sym for sym, ks in keys.items() if any(not cs and k == ht.lower() for cs, k in ks)]
                hit = exact or sorted(names.said(ht))
                heading = html.unescape(link.group(1)).upper() if link else (hit[0] if len(hit) == 1 else None)
                continue
            marks: List[str] = []

            def tok(m: "re.Match[str]") -> str:
                marks.append(html.unescape(m.group(1)))
                return f" \x00{len(marks) - 1}\x00{m.group(2)} "
            body = _MARKTAG.sub(tok, inner)
            body = _LINK.sub(lambda m: f" \x01{html.unescape(m.group(1)).upper()}\x01 ", body)
            text = html.unescape(re.sub(r"<[^>]+>", "", body))
            for sent in SENTENCE.findall(text):
                ids = [int(i) for i in re.findall(r"\x00(\d+)\x00", sent)]
                links = set(re.findall(r"\x01([^\x01]+)\x01", sent))
                plain = re.sub(r"\x01[^\x01]+\x01", " ", sent)
                clean = re.sub(r"\x00\d+\x00", "", plain)
                low = clean.lower()
                cmarks = [(i, marks[i]) for i in ids if marks[i].startswith("c:")]
                if not cmarks:
                    continue
                syms = {m.split(":")[1] for _, m in cmarks}
                if not _PRONOUN.match(clean):
                    said = names.said(clean)
                    named = set(said) | links | ({heading} if heading else set())
                    marked_texts = {t for sym in syms for t in said.get(sym, set())}
                    for i, m in cmarks:
                        sym = m.split(":")[1]
                        at = plain.find(f"\x00{i}\x00")
                        lo, hi = _clause(plain, at)
                        raw = plain[lo:hi]
                        clause = re.sub(r"\x00\d+\x00", "", raw)
                        cl = clause.lower()
                        in_said = names.said(clause)
                        in_clause = set(in_said)
                        clause_syms = {marks[int(j)].split(":")[1] for j in re.findall(r"\x00(\d+)\x00", raw) if marks[int(j)].startswith("c:")}
                        if sym in in_clause or (sym == heading and not (in_clause - clause_syms)):
                            continue
                        if sym in named and _RANGE_END.search(plain[max(0, at - 60):at]):
                            continue                       # an end of a group's range ("trade between 13.3× and 22.0×"), its company named
                        own_short = _short(next((c.get("name") or "" for c in facts.get("companies") or [] if c.get("symbol") == sym), "")).lower()
                        lonely = sorted(o for o in in_clause if o not in clause_syms and o != heading
                                        and not (got := in_said[o]) & marked_texts
                                        and not any(own_short.startswith(t) for t in got))      # "Sun Pharma" begins Sun Pharmaceutical's own name
                        if not lonely and sym in named:
                            continue
                        if lonely:
                            out.append(f"{s['key']}: live figure {m} of {sym} in a clause about {', '.join(lonely[:3])}: {clause.strip()[:120]!r} "
                                       f"(in {clean.strip()[:120]!r})")
                for i, m in cmarks:
                    metric = m.split(":")[2]
                    own = MARK_OWN.get(metric)
                    if not own:
                        continue
                    at = plain.find(f"\x00{i}\x00")
                    before = re.sub(r"\x00\d+\x00", "", plain[max(0, at - 60):at]).lower()
                    cut = max([before.rfind(ch) for ch in ",;:("] + [m_.end() - 1 for m_ in re.finditer(r"\d", before)] + [-1])
                    before = before[cut + 1:]
                    after = re.sub(r"\x00\d+\x00", "", plain[at:at + 60]).lower()
                    other = [o for o, rx in MARK_OTHER.items() if o != metric and re.search(rx, before)]
                    if other and not re.search(own, before + " " + after):
                        out.append(f"{s['key']}: live figure {m} ({metric}) sits where the words name {', '.join(other)}: {before.strip()!r} "
                                   f"(in {clean.strip()[:140]!r})")
    return out


def depth_warnings(doc: Dict[str, Any], facts: Any) -> List[str]:
    """Task #766 (the comparison's items 1, 6 and 7; STANDARD.md "Deeper than the comparison's list"): warnings until A3 makes them rules."""
    out = []
    k = facts.get("kpis") or {}
    if k.get("companies") and not re.search(r"<caption>[^<]*(?:KPI|operating figures)", " ".join(s.get("body_html") or "" for s in doc["sections"]), re.I):
        out.append("warn: the fact file holds KPIs from filings but the report has no KPI table (STANDARD.md item 1, 6)")
    cos = next((s.get("body_html") or "" for s in doc["sections"] if s["key"] == "cos"), "")
    named = {html.unescape(x) for x in re.findall(r'href="/stocks/([^"]+)"', " ".join(s.get("body_html") or "" for s in doc["sections"]))}
    cs = facts.get("companies") or []
    if cos.count("<h3") < min(15, len(cs)):
        out.append(f"warn: {cos.count('<h3')} company snapshots, the standard asks for {min(15, len(cs))} (item 7)")
    missing = [c["symbol"] for c in cs if (c.get("market_cap") or 0) >= 10000 and c["symbol"] not in named]
    if missing:
        out.append(f"warn: {len(missing)} companies worth ₹10,000 Cr or more have no line in the report: {', '.join(missing[:8])}{' …' if len(missing) > 8 else ''} (item 7)")
    return out


def frozen_dates(doc: Dict[str, Any]) -> List[str]:
    """Task #776: a sentence kept as written says the day it is of, "(prices of 18 Dec 2026)"; a live date mark there would move with the night
    and make it read as current: an error."""
    return [f"{s['key']}: a live date mark inside '(prices of …)' (the day a sentence kept as written is of never moves)"
            for s in doc["sections"] if re.search(r'prices of <span class="lv"', (s.get("lead") or "") + (s.get("body_html") or ""))]


# Task #869 (the owner's run of 20 Dec 2026: the Pharma report showed two median P/Es for the same 43 companies, 42.1x and 34.3x): a group median
# that is live somewhere in a report (filled every night) must not also be written as a fixed figure of the same day elsewhere, or the night's fill
# and the fixed copy disagree on the page. A sentence that keeps a ranking as written and also quotes the median must be split: the ranking stays
# dated, the median is marked. A median of another source and another day, named with its date, is allowed.
TWIN_MEASURES = {"median_pe_ttm": r"P/E", "median_pb": r"P/B", "median_dividend_yield": r"dividend yield", "median_return_1y": r"(?:one-year|1-year|year's) (?:return|move)"}
_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
                                         "eighteen nineteen twenty".split())}
_DAY = re.compile(r"\b(\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* 20\d\d)\b")


def frozen_twins(doc: Dict[str, Any], facts: Any) -> List[str]:
    every = "".join((s.get("lead") or "") + (s.get("body_html") or "") for s in doc["sections"])
    live = {k for k in TWIN_MEASURES if f'data-lv="a:{k}:' in every}
    if not live:
        return []
    asof = str(facts.get("as_of") or "")[:10]
    fact_day = None
    if asof:
        from datetime import date
        d = date.fromisoformat(asof)
        fact_day = f"{d.day} {d.strftime('%b')} {d.year}"
    agg = facts.get("aggregate") or {}
    same = {k: {float(v.replace(",", "")) for v in re.findall(rf'data-lv="a:{k}:[^"]*">([\d,.]+)<', every)} |
               ({float(agg[k])} if isinstance(agg.get(k), (int, float)) else set()) for k in live}     # the live median as written, and the fact file's
    groups = {agg.get(k) for k in ("with_pe_ttm", "with_pe", "companies_100cr_plus", "with_return_1y", "companies")} - {None}
    out = []
    for s in doc["sections"]:
        for fld in ("lead", "body_html"):
            h = re.sub(r"<table[\s\S]*?</table>", " ", s.get(fld) or "")                       # tables: their cells are checked by the live marks
            fixed = text_of(re.sub(r'<span class="lv"[^>]*>[^<]*</span>', " # ", h))           # the text with every live figure taken out
            for sent in re.split(r"(?<=[.;])\s+", fixed):
                days = _DAY.findall(sent)
                if days and fact_day and fact_day not in days:
                    continue                                    # another day's figure, named with its date
                counts = {int(c) if c.isdigit() else _WORDS[c.lower()] for c in
                          re.findall(rf"\b(\d{{1,4}}|{'|'.join(_WORDS)})\s+(?:[\w&,'-]+\s+){{0,5}}?(?:companies|with|exchanges|banks|lenders|makers|insurers)\b", sent, re.I)}
                if counts and groups and not counts & groups:
                    continue                                    # the median of another group (a part of the industry), named with its count
                for k in [x for x in TWIN_MEASURES if x in live]:
                    m, num = TWIN_MEASURES[k], r"(\d[\d,]*(?:\.\d+)?)\s*(?:×|%|x\b)"
                    hit = re.search(rf"\bmedian\s+(?:{m})\b[^.;\d#]{{0,25}}{num}", sent, re.I) or \
                        re.search(rf"(?:{m})[^;#]{{0,80}}?\bmedian\b(?:\s+of)?\s+{num}", sent, re.I)
                    if hit and any(abs(float(hit.group(1).replace(",", "")) - v) < 0.051 for v in same[k]):   # the same median, written again
                        out.append(f"{s['key']}{'/lead' if fld == 'lead' else ''}: a fixed copy of the live {k} («{sent[:90]}»): mark it, or split the "
                                   "sentence so the ranking stays dated and the median is live (task #869)")
                        break
    return out


# Task #869 (the owner's run of 20 Dec 2026 read "RBI raised the repo rate by 0.5 points to . reprice first"): a figure missing from a sentence
# shows as a word that needs a number followed by punctuation. Every section's text (as a reader sees it, tables included) is checked.
_MISSING = re.compile(r"\b(?:to|by|of|at|from|was|were|is|are|rose|fell)\s+[.,;:)]", re.I)


def missing_figures(doc: Dict[str, Any]) -> List[str]:
    out = []
    for s in doc["sections"]:
        for fld in ("lead", "body_html"):
            t = text_of(s.get(fld) or "")
            for m in _MISSING.finditer(t):
                out.append(f"{s['key']}{'/lead' if fld == 'lead' else ''}: a figure is missing: «{t[max(0, m.start() - 60):m.end() + 20]}» (task #869)")
    return out


DEEP_KEYS = {"overview", "demand", "money", "quarter", "peer", "profit", "bs", "drivers", "policy", "val", "risk", "watch", "cos", "meth"}


def circular(doc: Dict[str, Any], facts: Any) -> List[str]:
    """Task #777: a fact file whose pack text is a deep report (the fact builder once read the deep report in place of the team's Full report)
    lets a report's figures trace to its own words: an error. Rebuild the fact file (`--prices-from` keeps the day's prices)."""
    full = ((facts.get("pack") or {}).get("full") or {}).get("sections") or []
    if DEEP_KEYS <= {s.get("key") for s in full}:
        return ["facts: the fact file's pack text is a deep report, not the team's Full report; rebuild it with scripts/deep_report_facts.py"]
    return []


def unlisted_rules(doc: Dict[str, Any], facts: Any) -> List[str]:
    """Task #792 (plan A12a): the unlisted file is valid (every figure with its value, unit, period, link on an allowed host and exact quote);
    an unlisted company is never linked to a stock page and never carries a live (price) figure; the 'unlisted' aspect is covered only when the
    fact file holds unlisted players."""
    from finlit.learn import unlisted
    u = facts.get("unlisted") or {}
    out = [f"facts: {e}" for e in unlisted.validate(u)] if u.get("figures") else []
    for s in doc["sections"]:
        h = s.get("body_html") or ""
        for block in re.split(r"(?=<h3)", h):
            head = re.match(r"<h3[^>]*>([\s\S]*?)</h3>", block)
            if not head:
                continue
            title = text_of(head.group(1))
            for n in unlisted.names(u):
                if n in title and (re.search(r'href="/stocks/', block) or re.search(r'data-lv="c:', block)):
                    out.append(f"{s['key']}: the unlisted company {n!r} is linked to a stock page or carries a live price figure; link its source")
    a = (doc.get("aspects") or {}).get("unlisted") or {}
    if a.get("status") == "covered" and not u.get("figures"):
        out.append("aspects: unlisted is covered but the fact file holds no unlisted players (docs/learn-deep/unlisted/<doc_id>.json)")
    return out


def nested(doc: Dict[str, Any]) -> List[str]:
    """A live figure mark inside another (the converter run twice over a marked report) fills wrongly: an error."""
    return [f"{s['key']}: a live figure mark inside another mark (run scripts/deep_report_live.py with --fresh)"
            for s in doc["sections"] if re.search(r'<span class="lv"[^>]*>[^<]*<span class="lv"', (s.get("lead") or "") + (s.get("body_html") or ""))]


def _rows_html(table_html: str) -> List[str]:
    return re.findall(r"<tr[\s\S]*?</tr>", table_html)


# ---------------------------------------------------------------------------------------------- task #872: the faults of the 20 Dec member run
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
_EMPTY_FIGURE = re.compile(r"\b(?:at|of|to|was|is|were|by|from|against|stood at|rose to|fell to|reached|worth|about|nearly)\s+(?:₹\s*(?:Cr|crore|lakh)\b(?!\s*[(=])|%|×|₹\s*(?=[,.;)]|\s(?:in|and|for|from)\b))"
                           r"|\(\s*(?:%|×|₹\s*Cr)\s*\)|\b(?:P/E|P/B|EV/EBITDA) of\s*(?:×|x\b|,|\.|;)")
_VAL_WORDS = re.compile(r"\b(over-?valued|under-?valued|fairly valued|attractively valued|(?:looks|appears|seems|trades?|trading)\s+(?:cheap|expensive|rich)\b"
                         r"|cheap(?:er)?\s+(?:stocks?|shares?|valuations?)|(?:rich|stretched|attractive|undemanding|demanding|compelling)\s+valuations?"
                         r"|fair value of (?:the|its) (?:stock|shares?)|(?:upside|downside) (?:of|potential))\b", re.I)
_BANK_KPI_ZERO = re.compile(r"\b(GNPA|NNPA|gross NPA|net NPA|CASA|NIM|net interest margin|PCR|provision coverage|CRAR|capital adequacy)\b[^.<]{0,60}?(?<![\d.])0\.0+\s*%", re.I)
_EBIT = re.compile(r"\bEBIT\b(?!DA)[^.<]{0,40}?₹\s?([\d,]+(?:\.\d+)?)")
_EBITDA = re.compile(r"\bEBITDA\b[^.<]{0,40}?₹\s?([\d,]+(?:\.\d+)?)")
COMPETITORS = ("multibagg.ai", "multibagg.com", "screener.in", "trendlyne.com", "tickertape.in", "moneycontrol.com", "valueresearchonline.com",
               "marketsmojo.com", "stockedge.com", "simplywall.st", "tijorifinance.com", "finology.in", "stockanalysis.com", "morningstar.in")
_DATED = re.compile(r"\b(?:19|20)\d\d\b|\bFY\s?\d\d|\b" + MONTH + r"\b|\bQ[1-4]\b", re.I)


# template text a writer left unrendered (A3-even-2 found `{pe("SIGNPOST")}` in a written report; the coordinator, 21 Dec 2026): a code
# placeholder `{name(` or `{name}`, a handle's braces `{{ }}`, a writer's note (TODO, XXX) or a placeholder tag. Words are matched as written
# (upper case) and a symbol alone is never one: SIGNPOST is Signpost India's NSE symbol, so only the placeholder around it is caught.
LEFTOVER = re.compile(r"\{[A-Za-z_][\w.]*\s*[(}]|\{\{|\}\}|\bTODO\b|\bXXX\b|(?:<|&lt;)placeholder", re.I)
_LEFTOVER_WORDS = {"todo", "xxx"}


def leftovers(doc: Any) -> List[str]:
    """Every piece of unrendered template text anywhere in the report (every section's lead, body, quick view, FAQ and title), one error each,
    with where it is and the text around it."""
    out: List[str] = []

    def walk(o: Any, where: str) -> None:
        if isinstance(o, str):
            for m in LEFTOVER.finditer(o):
                if m.group(0).lower() in _LEFTOVER_WORDS and m.group(0) != m.group(0).upper():
                    continue                     # "todo" or "Xxx" in a name or a word is not a writer's note
                near = re.sub(r"\s+", " ", text_of(o[max(0, m.start() - 50):m.end() + 50]))
                out.append(f"error: unrendered template text {m.group(0)!r} in {where}: ...{near}...")
        elif isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{where}.{k}" if where else str(k))
        elif isinstance(o, list):
            for v in o:
                walk(v, where)
    walk(doc, "")
    return out


def _num(t: str) -> float:
    return float(t.replace(",", ""))


def faults(doc: Dict[str, Any], facts: Any) -> Tuple[List[str], List[str]]:
    """Task #872 (the owner's member run of 20 Dec 2026, parts M1-M8: every fault seen on either site becomes a check, so no FinLit report
    repeats it). Errors and warnings:
      - a figure whose number is missing in its sentence ("₹ Cr", " %", "at ×");
      - one live figure written two ways (the same mark with two different texts);
      - the report's date is not its fact file's date; a report older than 90 days (warning: refresh it);
      - the quarter section does not name the fact file's latest quarter;
      - a bank KPI of 0.0% (a bank that files the measure never reports zero);
      - a table's Total row whose parts do not add up;
      - EBIT above EBITDA in one sentence without the other-income note;
      - a source in the method with no date;
      - valuation labels ("overvalued", "looks cheap", "upside of"): describe, never advise;
      - a competitor's site as a source (FinLit's figures come only from its own data, filings and official sources).
    Bank revenue labels, profit and P/E bases and the split's sums are checked by bases() and bases_rest()."""
    errs: List[str] = []
    warns: List[str] = []
    marks: Dict[str, Set[str]] = {}
    for s in doc["sections"]:
        key = s["key"]
        for part in ("lead", "body_html"):
            h = s.get(part) or ""
            t = text_of(h)
            prose = text_of(re.sub(r"<table[\s\S]*?</table>", " ", h))      # a table header "₹ Cr" names its unit, not a missing figure
            for m in _EMPTY_FIGURE.finditer(prose):
                ctx = prose[max(0, m.start() - 40): m.end() + 30]
                errs.append(f"{key} {part}: a figure with its number missing: …{ctx}…")
            for host in re.findall(r'href="https?://(?:www\.)?([^/"]+)', h):
                if any(host == c or host.endswith("." + c) for c in COMPETITORS):
                    errs.append(f"{key} {part}: a competitor as a source ({host}): FinLit's figures come only from its own data, filings and official sources")
            for m in _VAL_WORDS.finditer(t):
                errs.append(f"{key} {part}: a valuation label ({m.group(0)!r}): describe the multiple and its comparison, never a verdict")
            for m in _BANK_KPI_ZERO.finditer(t):
                errs.append(f"{key} {part}: a bank measure reads 0.0% ({m.group(0)[:80]!r}): a bank that files it never reports zero; give the filed figure or say it is not held")
            for sent in re.split(r"(?<=[.;])\s", t):
                a, b = _EBIT.search(sent), _EBITDA.search(sent)
                if a and b and _num(a.group(1)) > _num(b.group(1)) and "other income" not in sent.lower():
                    errs.append(f"{key} {part}: EBIT above EBITDA without the other-income note: {sent[:160]}")
            for m in re.finditer(r'<span class="lv" data-lv="([^"]+)">([^<]*)</span>', h):
                if m.group(1) != "d" and not m.group(1).startswith("w:"):
                    marks.setdefault(m.group(1), set()).add(m.group(2).strip())
    # task #834: a warning until every deep report (both A3 queues) passes, then an error
    warns += ["warn: " + w for w in bare_counts(doc, facts)]
    for k, texts in marks.items():
        if len(texts) > 1:
            errs.append(f"one figure written two ways: {k} reads {sorted(texts)}")
    for s in doc["sections"]:
        for tbl in _tables(s.get("body_html") or ""):
            errs += [f"{s['key']}: {e}" for e in _total_rows(tbl)]
    # dates
    if facts and doc.get("as_of") and facts.get("as_of") and str(doc["as_of"])[:10] != str(facts["as_of"])[:10]:
        errs.append(f"the report's date {doc['as_of']} is not its fact file's date {facts['as_of']}")
    try:
        from datetime import date
        age = (date.today() - date.fromisoformat(str(doc.get("as_of"))[:10])).days
        if age > 90:
            warns.append(f"warn: the report is {age} days old (dated {doc['as_of']}): refresh it (STANDARD.md: one date, the figures' own)")
    except ValueError:
        pass
    latest = None
    for r in (facts or {}).get("results_top") or []:
        if r.get("quarters"):
            latest = r["quarters"][-1]
            break
    q = next((x for x in doc["sections"] if x["key"] == "quarter"), None)
    if latest and q:
        m = re.match(r"(Mar|Jun|Sep|Dec) (\d{4})", latest)
        if m:
            first = {"Mar": "Jan", "Jun": "Apr", "Sep": "Jul", "Dec": "Oct"}[m.group(1)]
            label = re.compile(first + r"\s*[–-]\s*" + m.group(1) + r"\s+" + m.group(2))
            qt = text_of((q.get("lead") or "") + " " + (q.get("body_html") or ""))
            if not label.search(qt):
                errs.append(f"quarter: does not name the fact file's latest quarter ({first}–{m.group(1)} {m.group(2)})")
    # sources carry a date
    meth = next((x for x in doc["sections"] if x["key"] == "meth"), None)
    if meth:
        for li in re.findall(r"<li>([\s\S]*?)</li>", meth.get("body_html") or ""):
            if 'href="http' in li and not _DATED.search(text_of(li)):
                errs.append(f"meth: a source with no date: {text_of(li)[:140]}")
    return errs, warns


_COUNT_OFFICIAL = re.compile(r'\b(?:RBI|IRDAI|NHB|TRAI|SEBI|DGCA|AMFI|PFRDA)\b[^.;]{0,60}\bcount|\bcount(?:s|ed)?\b[^.;]{0,30}\b(?:RBI|IRDAI|NHB|TRAI|SEBI|DGCA|AMFI|PFRDA)\b', re.I)   # a regulator's own count (the RBI's 12 public sector banks) is not FinLit's
_COUNT_DATED = re.compile(r"\b(?:data|prices|figures) of\b|\bon \d{1,2} " + MONTH + r"\b|\b\d{1,2} " + MONTH + r" \d{4}\b", re.I)


def bare_counts(doc: Dict[str, Any], facts: Any) -> List[str]:
    """Task #834 (data-even and A3-odd, 21 Dec 2026): the group's own count of listed companies (the fact file's aggregate.companies, followed
    by "companies", "listed companies" or the group's noun: banks, lenders, makers, insurers, exchanges, as #869's frozen_twins counts) moves when a listing stops trading, so it is either the live mark a:companies:0 or dated in its sentence
    ("in FinLit's data of <date>", "(prices of <date>)", "on <date>"). Counts of a part of the group, and counts in tables, are not this check's."""
    n = ((facts or {}).get("aggregate") or {}).get("companies")
    if not n:
        return []
    num = re.escape(f"{int(n):,}") + "|" + re.escape(str(int(n)))
    pat = re.compile(r"(?<![\d,.₹])(?:" + num + r")(?![\d,.])(?!\s+of\b)\s+(?:listed\s+)?(?:[a-z&-]+\s+){0,3}?(?:compan(?:y|ies)|banks?|lenders?|makers?|insurers?|exchanges?)\b(?!\s+(?:worth|with|that|whose|in\s+the\s+quarter))", re.I)
    out = []
    for s in doc["sections"]:
        for part in ("lead", "body_html"):
            h = re.sub(r"<table[\s\S]*?</table>", " ", s.get(part) or "")
            h = re.sub(r'<span class="lv" data-lv="(?!d")[^"]+">[^<]*</span>', "LIVE", h)   # any live figure is live (a live date keeps its text)
            t = text_of(h)
            for sent in re.split(r"(?<=[.;!?])\s", t):
                for m in pat.finditer(sent):
                    if not _COUNT_DATED.search(sent) and not _COUNT_OFFICIAL.search(sent):
                        out.append(f"{s['key']} {part}: the group's count {m.group(0)!r} is neither live (a:companies:0) nor dated in its sentence "
                                   f"(task #834): {sent[:140]}")
    return out

def _total_rows(tbl: List[List[str]]) -> List[str]:
    """A table whose last row is its Total: each plain additive column (counts, ₹ values, shares) adds up to it, within rounding."""
    if len(tbl) < 3 or not tbl[-1] or not re.match(r"^total\s*(?:$|[,(:])", tbl[-1][0].strip(), re.I):    # "Total", "Total, 12 without X"; never "Total assets" (a balance-sheet line)
        return []
    head = [h.lower() for h in tbl[0]]
    body = tbl[1:-1]
    left_out = re.search(r"\b(?:without|excluding|less)\s+(.+)$", tbl[-1][0], re.I)    # "Total, 12 without Chennai Petroleum"
    if left_out:
        names = [n.strip().lower() for n in re.split(r",| and ", left_out.group(1)) if n.strip()]
        body = [r for r in body if not any(n in r[0].lower() for n in names)]
    out = []
    for j in range(1, len(tbl[-1])):
        h = head[j] if j < len(head) else ""
        if re.search(r"median|p/e|p/b|margin|growth|yoy|cagr|return|change|roe|roce|yield|×|per |average|ratio|rate", h):
            continue
        cells = [row[j] if j < len(row) else "" for row in body]
        tot = tbl[-1][j] if j < len(tbl[-1]) else ""
        pat = re.compile(r"^[₹\s]*(-?[\d,]+(?:\.\d+)?)\s*(%|Cr)?$")
        mt = pat.match(tot.replace("−", "-"))
        ms = [pat.match(c.replace("−", "-")) for c in cells]
        if not mt or not all(ms):
            continue
        total, parts = _num(mt.group(1)), sum(_num(x.group(1)) for x in ms)
        if mt.group(2) == "%" or any(x.group(2) == "%" for x in ms):
            continue                                    # a share or a margin: a Total row's share is its own ratio, not a sum
        tol = max(1.0, 0.002 * abs(total)) + 0.5 * len(cells) * (0 if float(total).is_integer() else 0.1)
        if abs(parts - total) > tol:
            out.append(f"a Total row that its parts do not add up to: column '{tbl[0][j] if j < len(tbl[0]) else j}' sums to {parts:,.1f}, the Total says {tot}")
    return out


def run(report: Path, facts_path: Path = None) -> Tuple[List[str], List[str], Dict[str, int]]:
    doc = json.loads(report.read_text(encoding="utf-8"))
    facts_path = facts_path or (Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" / f"{doc['doc_id']}.json")
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    errors, warns = [], []
    for line in site_checks(doc, facts):
        (errors if line.startswith("error") else warns).append(line)
    errors += depth(doc, facts)
    errors += circular(doc, facts)
    errors += audit_numbers(doc, facts)
    live_errors, marks = live_marks(doc, facts)
    errors += live_errors
    errors += bases(doc, facts) + bases_rest(doc, facts) + nested(doc) + frozen_dates(doc) + unlisted_rules(doc, facts) + frozen_twins(doc, facts) + missing_figures(doc)
    errors += leftovers(doc)
    errors += mark_context(doc, facts)        # task #890 follow-up: a live figure written into another company's or another measure's words
    warns += depth_warnings(doc, facts)
    f_errors, f_warns = faults(doc, facts)        # task #872
    errors += f_errors
    warns += f_warns
    from finlit.learn import aspects        # task #777 (plan A11): every applicable aspect accounted for, with its evidence or its reason
    a_errors, cov = aspects.of_doc(doc)
    errors += a_errors
    if not marks:
        warns.append("warn: no live figure marks: its prices and returns stay as written (scripts/deep_report_live.py marks them)")
    stats = {"sections": len(doc["sections"]), "live_marks": marks, "prose_words": sum(prose_words(s.get("body_html") or "") for s in doc["sections"]),
             "tables": sum((s.get("body_html") or "").count("<table") for s in doc["sections"]),
             "aspects": f"{cov['covered']} of {cov['applicable']} covered ({cov['coverage_pct']}%), no data: {len(cov['no_data'])}"
                        + (f"; standard {cov['standard']}, owes standard 2: {', '.join(cov['owes_standard_2'])}" if cov.get("owes_standard_2") else "")}
    return errors, warns, stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--facts")
    a = ap.parse_args()
    errors, warns, stats = run(Path(a.report), Path(a.facts) if a.facts else None)
    print(json.dumps(stats))
    for w in warns:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print("PASS" if not errors else f"FAIL: {len(errors)} errors")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
