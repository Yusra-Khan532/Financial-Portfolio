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
from typing import Any, Dict, List, Set, Tuple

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
    syms = {c.get("symbol") for c in (facts or {}).get("companies") or []} if isinstance(facts, dict) else set()
    for row in (fault_lists().get("de_vs_statements") or []) if syms else []:     # C2's dated D/E list: a stored and an own-statement ratio
        if row and row[0] in syms:                                                 # of a company in this report are FinLit's own figures
            for v in row[1:3]:
                known |= variants(abs(float(v)))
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


# ------------------------------------------------------------------------------------------------------------------------ filing marks
# Task #890 (A14; the coordinator's go of 23 Dec 2026): how many of a report's figures can be linked to a company's own results filing. The marks
# are added when the report is served, from the filings FinLit stores (learn/sourcemarks.py), so the audit counts the figures that CAN take one:
# a statement figure of one named company for one period, or a company row of a period table. Measured on the 255 reports of 23 Dec 2026: median
# 55 such figures, 33% of the sections that hold figures have one; the 5th percentile 5 figures and 13%. The floor warns only the really thin.
MARK_FLOOR_SECTIONS = 2
MARK_FLOOR_FIGURES = 5
_FIGURE_RE = re.compile(r"₹\s?\d|\d(?:\.\d+)?\s?%|\d(?:\.\d+)?\s?×|data-lv=\"c:")


def mark_coverage_stats(doc: Dict[str, Any], facts: Any) -> Dict[str, int]:
    """{figure_sections, sections_with_mark, markable}: the sections that hold figures (not the glossary or method notes), those with at least one
    figure that can take a filing mark, and how many such figures. Pure."""
    from finlit.learn import sourcemarks
    names = {c["symbol"]: c["name"] for c in (facts or {}).get("companies") or [] if c.get("symbol") and c.get("name")}
    secs = doc.get("sections") or []
    fig = {s["key"] for s in secs if s.get("key") not in sourcemarks.SKIP_SECTIONS
           and _FIGURE_RE.search((s.get("lead") or "") + (s.get("body_html") or ""))}
    cands = sourcemarks.candidates(secs, names) if names else []
    marked = {secs[c["section"]]["key"] for c in cands} & fig
    return {"figure_sections": len(fig), "sections_with_mark": len(marked), "markable": len(cands)}


def mark_coverage(doc: Dict[str, Any], facts: Any) -> List[str]:
    """A warning when a report is really thin on figures a filing mark can link: fewer than MARK_FLOOR_SECTIONS sections AND fewer than
    MARK_FLOOR_FIGURES figures. Never an error: a report on companies whose results FinLit does not hold says so in its own words."""
    st = mark_coverage_stats(doc, facts)
    if not st["figure_sections"] or st["sections_with_mark"] >= MARK_FLOOR_SECTIONS or st["markable"] >= MARK_FLOOR_FIGURES:
        return []
    n = st["markable"]
    said = (f"no figure in any of its {st['figure_sections']} sections" if not n else
            f"only {n} figure{'' if n == 1 else 's'} in {st['sections_with_mark']} of {st['figure_sections']} sections")
    return [f"warn: filing marks: {said} can be linked to a company's results filing (floor: fewer than {MARK_FLOOR_SECTIONS} sections and fewer than {MARK_FLOOR_FIGURES} figures; "
            "the median report has 55): name each company and its period beside its statement figures, or give them a company table"]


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


# Internal names a member cannot read (the coordinator, 27 Dec 2026, the wording PR): the team's analyst pack, the fact file and its builder,
# the KPI registry's build state, plan layers and task numbers. A report names what FinLit holds, its own pages and its data instead. Words
# inside quotation marks (a source's own words) are left alone.
INTERNAL = re.compile(r"\b(?:the )?team's (?:dated )?pack\b|\bthe pack(?:'s)?\b|\bfact (?:file|builder)s?\b|\bregistry is not built\b"
                      r"|\bstored on FinLit when\b|\bUPGRADE-PLAN\b|\btask #\d+|\bthe team's figures\b|\bFinLit's files?\b"
                      r"|\baggregate\.\w+|\bresults_top\b|\(plan A\d+", re.I)
_QUOTED = re.compile(r"[\"\u201c][^\"\u201d]{0,400}[\"\u201d]")


def internal_words(doc: Dict[str, Any]) -> List[str]:
    """Every internal name in the report's text (each section's lead and body, and the aspects' reasons and evidence), outside quotations."""
    out: List[str] = []
    parts = [(f"{s.get('key')}", (s.get("lead") or "") + " " + (s.get("body_html") or "")) for s in doc.get("sections") or []]
    parts += [(f"aspects.{k}", (a.get("reason") or "") + " " + (a.get("evidence") or "")) for k, a in (doc.get("aspects") or {}).items()
              if isinstance(a, dict)]
    for where, h in parts:
        t = _QUOTED.sub(" ", text_of(h))
        for m in INTERNAL.finditer(t):
            out.append(f"error: internal name {m.group(0)!r} in {where}: ...{t[max(0, m.start() - 50):m.end() + 50]}... (say what FinLit holds)")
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
    # task #834: an error since 24 Dec 2026, when every deep report on main passed (both A3 queues; 268 reports, 0 warnings after #2495 and #2507)
    errs += bare_counts(doc, facts)
    warns += ["warn: " + w for w in stored_faults(doc, facts)]   # the coordinator, 22 Dec 2026: a warning until every live report is fixed
    warns += ["warn: " + w for w in live_mark_faults(doc, facts)]   # A12b's finding, 22 Dec 2026: a warning until every stored report is fixed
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


FAULT_LISTS = Path(__file__).resolve().parents[2] / "docs" / "data-faults" / "2026-12-22-lists.json"


FAULT_LISTS_DE = FAULT_LISTS.parent / "2026-12-23-de-lists.json"


def fault_lists() -> Dict[str, Any]:
    """C2's stored-data fault lists (one read of every stored report, 22 Dec 2026), with C2's D/E lists of 23 Dec beside them when that file
    is on the branch. Until C2's data-correctness module is on main this reads the files C2 published; switching is this one function."""
    out: Dict[str, Any] = {}
    for path in (FAULT_LISTS, FAULT_LISTS_DE):
        try:
            out.update(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


_SF_NOTE = re.compile(r"provider's figure|latest balance sheet (?:it|the provider) holds", re.I)
_SF_NOT_MEANINGFUL = re.compile(r"not meaningful for an insurer|not compared for (?:an )?insurer", re.I)
_SF_OWN = re.compile(r"disagrees? with|does not match|do not match|contradict|FinLit's own [^.;]{0,60}balance sheet|\bstale\b|"
                     r"(?:its|an earlier|the) FY\d\d (?:figure|ratio)", re.I)
_SF_NO_DEBT = re.compile(r"\bno (?:debt|borrowings)\b(?! (?:line|row))|debt[- ]free|zero debt|borrowings (?:of |were |was |at )?₹\s?0(?:\.0+)?\s*Cr", re.I)
_SF_NEG = re.compile(r"negative equity|equity is negative|equity (?:was|turned) negative", re.I)
_SF_COPY = re.compile(r"identical|repeats?\b|repeated|same figures|read the same|reads the same|a copy|copies|copied|figure in question", re.I)
_SF_UNIT = re.compile(r"unit fault|unit error|wrong unit", re.I)
_SF_GAP = re.compile(r"skips|does not hold its FY|without FY|missing FY|no FY\d\d|gap in", re.I)
_SF_DE = re.compile(r"debt\b.{0,40}?(?:×|times).{0,30}?equity|debt[- ]to[- ]equity|debt to equity|debt / equity|d/e|leverage|gearing", re.I)
_SF_DE_HEAD = re.compile(r"debt|d/e|leverage|gearing", re.I)
_SF_DAYS = re.compile(r"\b(?:receivable|debtor|inventory|inventories)\b[^.;]{0,30}\bdays\b|\bdays of (?:receivables|inventory|sales)", re.I)
_SF_GROWTH = re.compile(r"a year over|five years|5 years|five-year|CAGR|% a year", re.I)
_SF_Q = {"Mar": "Jan–Mar", "Jun": "Apr–Jun", "Sep": "Jul–Sep", "Dec": "Oct–Dec"}
# a bare ratio ("0.76×") that is another ratio: book, earnings, sales and the like after it, or P/E, P/B, EV before it
_SF_OTHER_AFTER = re.compile(r"^\s*(?:its\s+|the\s+)?(?:book|earnings|sales|revenue|ebitda|profit|net worth|cash|times\s+(?:book|earnings|sales))", re.I)
_SF_OTHER_BEFORE = re.compile(r"(?:p/e|p/b|ev/|price|valued|trades? at|trading at|multiple|times its)\W{0,3}(?:\w+\W+){0,3}$", re.I)
_SF_INSURER = re.compile(r"insurance|insurer|assurance", re.I)
_SF_NOT_INSURER = re.compile(r"distribut|brok|agent|aggregator", re.I)


def is_insurer(c: Dict[str, Any]) -> bool:
    """A company is an insurer by its own sector or industry data (the coordinator, 22 Dec 2026: not by a list): its basic industry or
    FinLit's industry says insurance, and it is not a distributor or broker of insurance."""
    vals = [str(c.get(k) or "") for k in ("basic_industry", "cls_industry", "industry", "nse_industry", "sector")]
    return any(_SF_INSURER.search(v) for v in vals) and not any(_SF_NOT_INSURER.search(v) for v in vals)


def _sf_values(v: float) -> List[str]:
    a = abs(v)
    out = {f"{a:.2f}", f"{a:.1f}", f"{a:g}"}
    return [x for x in out if x not in ("0", "0.0", "0.00")]


def stored_faults(doc: Dict[str, Any], facts: Any, lists: Any = None) -> List[str]:
    """The coordinator's data-quality sweep (22 Dec 2026): a sentence that quotes a company's figure which C2's fault lists mark as wrong must
    carry the handling agreed for its class (tests/test_deep_report_stored_faults.py lists them). A table row is covered when its section
    states the handling for that company in a sentence."""
    lists = (fault_lists() if lists is None else lists) or {}
    comps = {c["symbol"]: c for c in (facts or {}).get("companies") or [] if c.get("symbol")}
    rules: Dict[str, List[Tuple[str, Any]]] = {}
    for sym, c in comps.items():                         # every insurer, on a list or not: its D/E is never quoted as a plain ratio
        if is_insurer(c):
            rules.setdefault(sym, []).append(("ins_de", None))
    for sym, ttm, _own, _yr, _nc in lists.get("ttm_de_vs_year") or []:
        if not (sym in comps and is_insurer(comps[sym])):    # an insurer's D/E is caught by ins_de, whatever its value
            rules.setdefault(sym, []).append(("ttm_de", float(ttm)))
    for sym, de in lists.get("neg_equity_de") or []:
        rules.setdefault(sym, []).append(("neg_de", float(de)))
    for sym, stored, _own, _yr in lists.get("de_vs_statements") or []:     # a stored D/E that its own statements of the same year contradict
        rules.setdefault(sym, []).append(("own_de", float(stored)))
    for sym, _stored, _yr in lists.get("own_de_unknown_no_borrowings_row") or []:   # no borrowings row: its own D/E is unknown, never "no debt"
        rules.setdefault(sym, []).append(("own_unknown", None))
    for sym, table, per, _same, *rest in (lists.get("exact_copies") or []) + (lists.get("near_copies") or []):
        if table in ("yearly pl", "quarterly pl"):
            label = per if table == "yearly pl" else f"{_SF_Q.get(per.split()[0], per.split()[0])} {per.split()[-1]}"
            rules.setdefault(sym, []).append(("copy", label))
    for sym, years in (lists.get("unit_years") or {}).items():
        for y in years:
            rules.setdefault(sym, []).append(("unit", y))
    for sym, before, after in lists.get("one_missing_year") or []:
        y0, y1 = int(before[:4]), int(after[:4])
        if y1 - y0 == 2 and y0 + 1 >= 2022:              # a gap inside the reports' five-year window
            rules.setdefault(sym, []).append(("gap", f"FY{str(y0 + 1)[2:]}"))
    for key in ("days_over_3650", "days_rev_under_1cr"):
        for sym in (lists.get(key) or {}):
            rules.setdefault(sym, []).append(("days", None))
    present = {s: r for s, r in rules.items() if s in comps}
    industries = {(c.get("basic_industry") or "").lower() for c in comps.values()} | {(c.get("cls_industry") or "").lower() for c in comps.values()}
    if not present:
        return []
    out: List[str] = []
    for s in doc.get("sections") or []:
        for part in ("lead", "body_html"):
            h = s.get(part) or ""
            prose = text_of(re.sub(r"<table[\s\S]*?</table>", " ", h))
            rows: List[str] = []
            de_cell: Dict[str, str] = {}             # a row's D/E cell, when its table has a D/E column
            for t in re.findall(r"<table[\s\S]*?</table>", h):
                trs = re.findall(r"<tr[\s\S]*?</tr>", t)
                cells = [[text_of(c) for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", tr)] for tr in trs]
                col = next((i for i, c in enumerate(cells[0]) if _SF_DE_HEAD.search(c)), None) if cells else None
                for tr, cs in zip(trs[1:], cells[1:]):
                    rt = text_of(tr)
                    rows.append(rt)
                    if col is not None and col < len(cs):
                        de_cell[rt] = cs[col]
            sents = [x for x in re.split(r"(?<=[.;!?])\s", prose) if x.strip()]
            for sym, rl in present.items():
                c = comps[sym]
                words = _short(c.get("name") or sym).split()
                n = 2
                while n < len(words) and " ".join(words[:n]).lower() in industries:    # "General Insurance" and "Life Insurance" are also groups' names:
                    n += 1                                                              # the next word makes it the company ("Life Insurance Corporation")
                key = " ".join(words[:n])
                kre = re.compile(r"(?<![\w])" + re.escape(key) + r"(?![\w])", re.I)
                longer = [_short(o.get("name") or "") for o2, o in comps.items() if o2 != sym and kre.search(_short(o.get("name") or ""))]

                def names_it(x: str) -> bool:
                    for ln in longer:                    # "NMDC" inside "NMDC Steel" is the other company
                        x = re.sub(re.escape(" ".join(ln.split()[:2])) + r"\S*", " ", x, flags=re.I)
                    return bool(kre.search(x) or re.search(r"\b" + re.escape(sym) + r"\b", x))
                named = [x for x in sents if names_it(x)]
                named_rows = [x for x in rows if names_it(x)]
                if not named and not named_rows:
                    continue
                for kind, val in rl:
                    for where, items in (("sentence", named), ("table row", named_rows)):
                        for x in items:
                            hit, handled, what = False, False, ""
                            if kind == "ins_de":
                                anynum = r"(?<![\d.,₹])\d{1,3}(?:\.\d+)?(?![\d%,])(?!\s*%)(?!\s*(?:Cr|lakh|crore|bps))"
                                if where == "table row":     # an insurer's figure in a D/E column
                                    hit = x in de_cell and bool(re.search(anynum, de_cell[x]))
                                else:                        # a number in the same clause as a D/E word
                                    hit = any(re.search(anynum, x[max(0, m.start() - 40):m.end() + 160]) for m in _SF_DE.finditer(x))
                                handled, what = bool(_SF_NOT_MEANINGFUL.search(x)), "an insurer's D/E is not quoted (not meaningful for an insurer)"
                            elif kind in ("ttm_de", "neg_de", "own_de"):
                                vals = _sf_values(val) or (["0.00", "0.0", "0"] if kind == "own_de" else [])   # a stored 0.00 is a figure here
                                num = lambda v, t: re.search(r"(?<![\d.])" + re.escape(v) + r"(?![\d%])(?!\.\d)(?!\s*%)"     # a "%" figure is never a ratio; "0" of "0.2" is not 0
                                                             r"(?!\s*(?:×|x\b|times\b)\s*(?:a year's\s+)?(?:operating profit|EBITDA|profit|earnings))", t)   # a net-debt multiple is not a D/E
                                if where == "table row":     # only the D/E column of a table with one
                                    hit = x in de_cell and any(num(v, de_cell[x]) for v in vals)
                                else:                        # the figure in the same clause as a D/E word
                                    hit = any(num(v, x[max(0, m.start() - 40):m.end() + 160]) for m in _SF_DE.finditer(x) for v in vals)
                                    if not hit and kind in ("ttm_de", "own_de"):     # or the listed figure written as a bare ratio ("0.76×") that is no other ratio
                                        for v in vals:
                                            for m in re.finditer(r"(?<![\d.])" + re.escape(v) + r"(?!\.\d)\s*(?:×|x\b|times\b)(?!\s*(?:a year's\s+)?(?:operating profit|EBITDA|profit|earnings))", x):
                                                if not _SF_OTHER_AFTER.search(x[m.end():m.end() + 30]) and not _SF_OTHER_BEFORE.search(x[max(0, m.start() - 40):m.start()]):
                                                    hit = True
                                if kind == "own_de":
                                    handled, what = bool(_SF_OWN.search(x) or _SF_NOTE.search(x)), "the stored D/E disagrees with the company's own statements: say so, or give the own-statement ratio"   # the two-period note explains it too
                                elif kind == "ttm_de":
                                    handled, what = bool(_SF_NOTE.search(x)), "the provider's D/E needs the two-period note"
                                else:
                                    handled, what = bool(_SF_NEG.search(x)), "a negative-equity D/E must say negative equity"
                            elif kind == "own_unknown":
                                hit = bool(_SF_NO_DEBT.search(x))
                                handled, what = False, "no borrowings row in its statements: its own D/E is unknown, never no debt or ₹0 borrowings"
                            elif kind == "copy":
                                hit = val in x
                                held_none = re.search(r"\b(?:holds?|has|have)\s+no\s+" + re.escape(val) + r"\s+(?:result|results|figures?)\b", x, re.I)
                                handled, what = bool(_SF_COPY.search(x) or held_none), f"{val} copies an earlier period: name the copy"   # or say FinLit holds no result for it (the builder blanks a copy)
                            elif kind == "unit":                 # the faulted year next to the company's name, not another company's year
                                hit = bool(re.search(re.escape(key) + r"[^.;]{0,60}?\b" + val + r"\b|\b" + val + r"\b[^.;]{0,30}?" + re.escape(key), x, re.I))
                                handled, what = bool(_SF_UNIT.search(x)), f"{val} carries a unit fault: name it"
                            elif kind == "gap":
                                hit = bool(_SF_GROWTH.search(x))
                                handled, what = bool(_SF_GAP.search(x)), f"the stored years skip {val}: name the gap"
                            elif kind == "days":
                                hit = bool(_SF_DAYS.search(x))
                                handled, what = False, "receivable or inventory days of a listed company are not quoted"
                            if hit and not handled and where == "table row":
                                handled = any(_SF_NOTE.search(y) or _SF_NEG.search(y) or _SF_OWN.search(y) or _SF_COPY.search(y) or _SF_UNIT.search(y) or _SF_GAP.search(y)
                                              or _SF_NOT_MEANINGFUL.search(y) for y in named)
                            if hit and not handled:
                                out.append(f"{s['key']} {part}: {key} ({sym}): {what} (C2's fault lists, 22 Dec 2026): {x[:140]}")
    return out


# a live company mark's field and the words that must stand beside it (in its sentence, or in its table column's header): the nightly fill
# writes that company's field into the mark, so a mark in a sentence about another company or another figure would be overwritten wrongly
_LV_FIELD = {
    "pe_ttm": re.compile(r"p/e|earnings|profit", re.I),
    "pb": re.compile(r"p/b|book", re.I),
    "market_cap": re.compile(r"worth|market value|valued|value|market cap|₹|crore|\bcr\b", re.I),
    "dividend_yield": re.compile(r"yield|dividend", re.I),
    "pct_from_high": re.compile(r"high|peak|below|off\b", re.I),
}
_LV_COMMON = {"india", "indian", "bharat", "hindustan", "national", "gujarat", "bombay", "delhi", "madras", "kerala", "bengal", "punjab", "rajasthan",
              "tamil", "maharashtra", "andhra", "karnataka", "asian", "global", "international", "united", "general", "shree", "shri", "sri", "royal",
              "premier", "super", "star", "universal", "first", "new", "great", "modern", "standard", "central", "eastern", "western", "southern"}
_LV_BARE_PE = re.compile(r"^[^\s×]*\s*(?:×|times\b)(?!\s*(?:its\s+|the\s+)?(?:book|sales|revenue|ebitda|equity|net worth))", re.I)   # "trades at 33.1×": the house P/E
_LV_MARK = re.compile(r'<span class="lv" data-lv="c:([^:"]+):([a-z_0-9]+)(?::[^"]*)?">([^<]*)</span>')


def live_mark_faults(doc: Dict[str, Any], facts: Any) -> List[str]:
    """A live company mark (c:SYMBOL:field) must sit in a sentence, or a table row, that names that company, and beside the words of its
    field (P/B beside "P/B" or "book", in its sentence or its column's header); A12b's writers found JSW Steel's net debt wrapped in Tata
    Steel's P/B mark (the coordinator, 22 Dec 2026). Fields without a fixed wording (returns, shares of value) are checked for the company only."""
    comps = {c["symbol"]: c for c in (facts or {}).get("companies") or [] if c.get("symbol")}
    industries = {(c.get("basic_industry") or "").lower() for c in comps.values()} | {(c.get("cls_industry") or "").lower() for c in comps.values()}

    pats: Dict[str, Any] = {}
    alltext = " ".join(text_of((s.get("lead") or "") + " " + (s.get("body_html") or "")) for s in doc.get("sections") or [])
    links: Dict[str, set] = {}
    for s in doc.get("sections") or []:                  # the report's own links name a company the way the report writes it ("GIC Re")
        for sym, txt in re.findall(r'href="/stocks/([^"?#]+)"[^>]*>([^<]{2,60})</a>', (s.get("lead") or "") + (s.get("body_html") or "")):
            named = re.match(r"\s*Open the (.+?) company report", txt, re.I)       # "Open the IndiGo company report"
            if named:
                links.setdefault(sym, set()).add(named.group(1).strip())
            elif not re.search(r"report|page|open|here", txt, re.I):
                links.setdefault(sym, set()).add(text_of(txt).strip())

    def pat(sym: str):
        if sym not in pats:
            c = comps.get(sym) or {}
            words = _short(c.get("name") or sym).split()
            n = 2 if len(words) > 1 else 1
            while n < len(words) and " ".join(words[:n]).lower() in industries:
                n += 1
            alt = re.sub(r"\s+(?:India|Industries|Corporation|Company|Enterprises|Limited)$", "", _short(c.get("name") or ""), flags=re.I)
            keys = {k for k in (" ".join(words[:n]), alt) if k} | links.get(sym, set())
            if sym.isalpha() and len(sym) >= 4:            # the symbol in the company's own casing: "IndiGo" (INDIGO), "Paytm", "Nykaa", "KFintech"
                keys.add(sym)
            if words and len(words[0]) == 3 and words[0].isupper() and words[0].isalpha():
                keys.add(words[0])                        # "HEG" (Advanced Materials)
            if (words and len(words[0]) > 3 and words[0].lower() not in industries and words[0].lower() not in _LV_COMMON
                    and sum(1 for o in comps.values() if _short(o.get("name") or "").split()[:1] == words[:1]) == 1
                    and not re.search(r"\b" + re.escape(words[0].lower()) + r"\b", alltext)):
                keys.add(words[0])                        # a first word the report never writes in lower case is a name ("Kajaria"), not a word ("garment")
            for w in words[1:]:                           # so is a later word of the name that no other company shares ("Airtel", "Hexacom")
                if (len(w) > 3 and w[:1].isupper() and w.lower() not in _LV_COMMON and w.lower() not in industries
                        and w.lower() not in ("india", "industries", "corporation", "company", "enterprises", "limited", "services", "finance", "bank", "energy", "power")
                        and sum(1 for o in comps.values() if w in _short(o.get("name") or "").split()) == 1
                        and not re.search(r"\b" + re.escape(w.lower()) + r"\b", alltext)):
                    keys.add(w)
            base = re.sub(r"\s+of\s+India\b.*$", "", c.get("name") or "", flags=re.I)           # "National Stock Exchange of India" is "NSE"
            caps = [w for w in re.findall(r"[A-Za-z][\w']*|&", base) if w == "&" or (w[0].isupper() and w.lower() not in ("of", "the", "and"))]
            ini = "".join(w if w == "&" else w[0] for w in caps if w.lower() not in ("ltd", "limited"))
            acr = ({ini, ini + "L", ini.replace("&", "")} if "&" in ini else {ini, ini + "L"}) if len(ini.replace("&", "")) >= 2 else set()
            full = "".join(w[0] for w in re.findall(r"[A-Za-z][\w']*", c.get("name") or "") if w[0].isupper() and w.lower() not in ("of", "the", "and", "ltd", "limited"))
            if len(full) >= 3:
                acr.add(full)                             # "SBI" (State Bank of India)
            acr = {x for x in acr if len(x.replace("&", "")) >= 3 or "&" in x}    # "NSDL", "NSE", "L&T" in capitals; never "IT" or "ROE"-like words
            ci = re.compile(r"(?<![\w&])(?:" + "|".join(sorted((re.escape(k) for k in keys if k), key=len, reverse=True)) + r")(?![\w&])", re.I) if keys else None
            cs = re.compile(r"(?<![\w&])(?:" + "|".join([re.escape(sym)] + sorted((re.escape(k) for k in acr), key=len, reverse=True)) + r")(?![\w&])")
            pats[sym] = (ci, cs)
        return pats[sym]

    def spans(sym: str, x: str) -> List[int]:
        ci, cs = pat(sym)                            # a name is written with a capital ("a state bank" is not State Bank of India)
        return sorted([m.start() for m in ci.finditer(x) if any(ch.isupper() for ch in m.group(0)) or not m.group(0)[:1].isalpha()] if ci else []) + \
            [m.start() for m in cs.finditer(x)]

    def hit(sym: str, x: str) -> bool:
        return bool(spans(sym, x))

    def names(sym: str, x: str) -> bool:           # a company outside the fact file is not this check's to judge; in a one-company report every mark is its
        return sym not in comps or len(comps) == 1 or hit(sym, x)

    out: List[str] = []
    for s in doc.get("sections") or []:
        for part in ("lead", "body_html"):
            h = s.get(part) or ""
            for t in re.findall(r"<table[\s\S]*?</table>", h):           # a table: the row names the company, the column header the field
                trs = re.findall(r"<tr[\s\S]*?</tr>", t)
                if not trs:
                    continue
                head = [text_of(c) for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", trs[0])]
                for tr in trs[1:]:
                    raw = re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", tr)
                    row = text_of(tr)
                    for j, cell in enumerate(raw):
                        for m in _LV_MARK.finditer(cell):
                            sym, field = html.unescape(m.group(1)), m.group(2)
                            if not names(sym, row) and any(hit(o, row) for o in comps):    # a row that names another company; a one-company table names none
                                out.append(f"{s['key']} {part}: live mark c:{sym}:{field} in a table row that does not name {sym}: {row[:120]}")
                            elif (field in _LV_FIELD and j < len(head) and head[j] and not _LV_FIELD[field].search(head[j])
                                  and any(f != field and r.search(head[j]) for f, r in _LV_FIELD.items())):    # a column of another figure; "Latest" belongs to none
                                out.append(f"{s['key']} {part}: live mark c:{sym}:{field} under the column {head[j]!r}: {row[:120]}")
            prose = re.sub(r"<table[\s\S]*?</table>", " ", h)
            heading = ""
            for block in re.split(r"(?=<h[1-6][\s>])|</p>|</li>|</h[1-6]>", prose):     # a paragraph, a list item or a heading
                if re.match(r"\s*<h[1-6]", block):
                    heading = text_of(block)
                    continue
                marks: List[Tuple[str, str]] = []

                def tok(m):
                    marks.append((html.unescape(m.group(1)), m.group(2)))
                    return f" \u27e6{len(marks) - 1}\u27e7{m.group(3)} "
                t = text_of(_LV_MARK.sub(tok, block))
                if not marks:
                    continue
                context = heading + " " + re.sub(r"\u27e6\d+\u27e7", "", t)
                prev = ""
                for sent in re.split(r"(?<=[.;!?])\s", t):
                    for m in re.finditer(r"\u27e6(\d+)\u27e7", sent):
                        sym, field = marks[int(m.group(1))]
                        plain = re.sub(r"\u27e6\d+\u27e7", "", sent)
                        near = prev + " " + plain           # its sentence, or the paragraph before it ("On P/E and P/B: A at 9× and 2×; B at ...")
                        after = re.sub(r"\u27e6\d+\u27e7", "", sent[m.end():m.end() + 60])
                        # its sentence, its paragraph or the heading above names the mark's company ("It trades at ..." under "8. United
                        # Spirits"); JSW Steel's net debt in Tata Steel's mark, in a paragraph about JSW Steel, names neither
                        ok = names(sym, plain) or names(sym, context)
                        if not ok:
                            out.append(f"{s['key']} {part}: live mark c:{sym}:{field} in a sentence that does not name {sym}: {plain[:140]}")
                        elif field in _LV_FIELD and not _LV_FIELD[field].search(near) and not (field == "pe_ttm" and _LV_BARE_PE.match(after)):
                            out.append(f"{s['key']} {part}: live mark c:{sym}:{field} beside words of another figure: {plain[:140]}")
                    prev = prev + " " + re.sub(r"\u27e6\d+\u27e7", "", sent)
    return out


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
    errors += internal_words(doc)                 # the wording PR: no internal names in a member's text
    warns += depth_warnings(doc, facts)
    warns += mark_coverage(doc, facts)            # task #890: filing marks a report can carry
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
