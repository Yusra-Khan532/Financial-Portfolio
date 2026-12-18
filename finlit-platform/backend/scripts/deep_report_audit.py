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
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import checks, figures, sanitize   # noqa: E402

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
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).replace("&nbsp;", " ")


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


def site_checks(doc: Dict[str, Any]) -> List[str]:
    out = []
    for s in doc["sections"]:
        sec = dict(s, body_html=sanitize.clean(s.get("body_html") or ""), lead=sanitize.clean(s.get("lead") or ""))
        for i in checks.run_section(doc["doc_id"], sec):
            out.append(f"{i.level}: {i.where}: {i.what} [{i.rule}]")
    return out


def depth(doc: Dict[str, Any]) -> List[str]:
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
        if BANNED_NAMES.search((s.get("body_html") or "") + (s.get("lead") or "")):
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


def run(report: Path, facts_path: Path = None) -> Tuple[List[str], List[str], Dict[str, int]]:
    doc = json.loads(report.read_text(encoding="utf-8"))
    facts_path = facts_path or (Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" / f"{doc['doc_id']}.json")
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    errors, warns = [], []
    for line in site_checks(doc):
        (errors if line.startswith("error") else warns).append(line)
    errors += depth(doc)
    errors += audit_numbers(doc, facts)
    live_errors, marks = live_marks(doc, facts)
    errors += live_errors
    if not marks:
        warns.append("warn: no live figure marks: its prices and returns stay as written (scripts/deep_report_live.py marks them)")
    stats = {"sections": len(doc["sections"]), "live_marks": marks, "prose_words": sum(prose_words(s.get("body_html") or "") for s in doc["sections"]),
             "tables": sum((s.get("body_html") or "").count("<table") for s in doc["sections"])}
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
