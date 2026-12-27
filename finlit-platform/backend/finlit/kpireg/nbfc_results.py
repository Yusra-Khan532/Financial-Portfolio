"""Task #887 (UPGRADE-PLAN.md L1a, NBFC and housing finance): the ratios a listed NBFC or housing finance company prints with its quarterly
results, read by rules (no model).

SEBI's listing rules (Regulation 52(4)) make a company with listed debt, which is nearly every large NBFC and HFC, print with its results a set
of ratios for each column of its results table, and the sector's own: gross and net Stage 3 (non-performing) assets as a % of loans, the
capital to risk-weighted assets ratio (CRAR), the provision coverage ratio, the liquidity coverage ratio and the debt-equity ratio. The table
has the same column shape as a bank's, so the shared reader of bank_results.py reads it with every check it makes. What this reader adds:
- a Stage 3 line is read only when it is a ratio (its label says "%" or "ratio", or its figures are printed with "%"): the amounts in crore
  printed beside it are never taken;
- the debt-equity ratio is in times; the pairs must agree (net Stage 3 not above gross).
The ids are the measure keys FinLit already uses (gnpa, nnpa, car, pcr), so a bank's and an NBFC's figures read the same way.
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import lender_ratios as LR
from .bank_results import Label, read_table

READER = "nbfc-results-4"   # 4 (27 Dec, #923): the Regulation 52(4) table read by its own shape (read_52_4)
#        nbfc-results-3: 3 (27 Dec): a sentence is never a row; a date's day never a figure (the results-filing audit)
#        nbfc-results-2: 2 (22 Dec): dates split over two lines (bank_results.head_columns)

_S3 = r"(?:stage\s*-?\s*(?:3|iii)(?:\s+assets?)?|n\.?p\.?a\.?s?|non[-\s]performing\s+assets?)"
LABELS: Tuple[Label, ...] = (
    ("gnpa", re.compile(r"(?:%\s*of\s*)?gross\s+" + _S3 + r"(?:\s*(?:ratio|to\s+gross\s+(?:loans|advances)))?(?:\s*\(\s*%\s*\))?", re.I), 0.0, 40.0),
    ("nnpa", re.compile(r"(?:%\s*of\s*)?net\s+" + _S3 + r"(?:\s*(?:ratio|to\s+net\s+(?:loans|advances)))?(?:\s*\(\s*%\s*\))?", re.I), 0.0, 25.0),
    ("car", re.compile(r"(?:capital\s+to\s+risk[-\s]*(?:weighted\s+)?assets?\s+ratio|capital\s+adequacy\s+ratio)(?:\s*\(?\s*crar\s*\)?)?(?:\s*\(\s*%\s*\))?|"
                       r"\bcrar\b(?:\s*\(\s*%\s*\))?", re.I), 5.0, 100.0),
    ("pcr", re.compile(r"provision(?:ing)?\s+coverage\s+(?:ratio)?(?:\s*\(\s*%\s*\))?", re.I), 0.0, 150.0),
    ("lcr", re.compile(r"liquidity\s+coverage\s+ratio(?:\s*\(\s*%\s*\))?", re.I), 10.0, 2000.0),
    ("debt_equity", re.compile(r"debt[-\s]*(?:to[-\s]*)?equity\s+ratio(?:\s*\((?:times|x)\))?", re.I), 0.0, 20.0),
)
UNIT = {"debt_equity": "x"}


def _skip(kpi: str, line: str, hit: Any) -> bool:
    if kpi in ("gnpa", "nnpa"):
        m = hit[0]
        label = m.group(0).lower()
        rest = line[m.end():]
        return not ("%" in label or "ratio" in label or "%" in rest)
    return False


# a measure's words however a scan spaced them, only to tell "the line is there but not read" from "not in the table" (never to read a figure)
LOOSE = {"gnpa": re.compile(r"g\s?r\s?o\s?s\s?s[^\n]{0,40}(?:n\s?p\s?a|s\s?t\s?a\s?g\s?e)", re.I),
         "nnpa": re.compile(r"\bn\s?e\s?t\s+(?:n\s?p\s?a|s\s?t\s?a\s?g\s?e)", re.I),
         "car": re.compile(r"c\s?a\s?p\s?i\s?t\s?a\s?l[^\n]{0,20}r\s?i\s?s\s?k|\bc\s?r\s?a\s?r\b|capital\s+adequacy", re.I),
         "pcr": re.compile(r"p\s?r\s?o\s?v\s?i\s?s\s?i\s?o\s?n[^\n]{0,10}c\s?o\s?v\s?e\s?r", re.I),
         "debt_equity": re.compile(r"d\s?e\s?b\s?\w\s?-?\s?(?:t\s?o\s+)?e\s?q\s?u\s?i\s?t", re.I)}     # a scan's "Debi-Equity" too
AT_DATE = ("gnpa", "nnpa", "car", "pcr", "debt_equity")   # ratios at the end of a period; the liquidity coverage ratio is an average


def read_52_4(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The Regulation 52(4) table read by its own shape (lender_ratios.read, task #923): both bases, each named. Pure: tested."""
    return LR.read(pages, filed, LABELS, AT_DATE, UNIT, skip=_skip, loose=LOOSE)


def figure_in_label(quote: str) -> bool:
    """Whether a row's figures are both inside a bracket of words and after it ("Capital Adequacy ratio (as per RBI 19.21% 19.16%
    guidelines) 19.75% 19.21% 19.75%", Cholamandalam's filing of 30 Apr 2026): the PDF put some of the row's figures inside its label, so
    which figure is which column is a guess. A row whose figures are all inside a wrapped formula, or an item number or a footnote mark
    ("1 Debt-equity ratio (times) I 2.12 ..."), is no such row. The same test as the 52(4) reader's (lender_ratios._IN_LABEL). Pure: tested."""
    return bool(LR._IN_LABEL.search(quote) and re.search(r"\d\.\d", LR._IN_LABEL.sub(" ", quote)))


RBI_GNPA = "gnpa_rbi_norms"                                           # kept for the gnpa cell's note only (service.basis_note)
NET_WORTH = "net_worth"                                               # kept for the capital ratio's release rule only (service.move_holds)
_RBI_NORMS = re.compile(r"r\s?b\s?i\s+asset\s+class", re.I)        # "As per RBI asset classification norms", also as a scan leaves it
_GROSS_NPA = re.compile(r"^\s*gross\s+npa\b", re.I)


def rbi_norms(page: Any) -> Tuple[str, Dict[date, str]]:
    """A 52(4) table page with its lines on RBI's asset classification norms taken out, and that block's gross NPA figure at each column's
    date (the first column of a date). gnpa is Gross Stage 3 for a finance company; the RBI-norms figures are never read under that name,
    only told in a sentence beside it (the coordinator, 27 Dec 2026). The block runs from its heading to "Note". Pure: tested."""
    text = str(page or "")
    if not LR.REG52.search(text[:700]):
        return text, {}
    lines = text.splitlines()
    # the heading, or as a scan garbles it ("As-r!.f!T RBI a.s.set classifjcarfr:m"): after a Stage 3 line, a line with no figure naming
    # RBI and its classification or norms, never a label's "(Calculated as per RBI guidelines)"
    stage = next((i for i, ln in enumerate(lines) if re.search(r"stage\s*3", ln, re.I)), None)
    start = next((i for i, ln in enumerate(lines) if _RBI_NORMS.search(ln)
                  or (stage is not None and i > stage and re.search(r"\br\s?b\s?i\b", ln, re.I) and not re.search(r"\d", ln)
                      and re.search(r"class|norm", ln, re.I) and not re.search(r"guid", ln, re.I))), None)
    if start is None:
        return text, {}
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^\s*notes?\b", lines[i], re.I)), len(lines))
    cols = LR._head_dates("\n".join(lines[:15]))
    at: Dict[date, str] = {}
    for ln in lines[start + 1:end]:
        if _GROSS_NPA.search(ln):
            figs = re.findall(r"\d+\.\d+(?=\s*%)", ln)
            if len(figs) == len(cols):
                for d, f in zip(cols, figs):
                    at.setdefault(d, f)
    return "\n".join(lines[:start] + lines[end:]), at


def read(pages: Sequence[Any], filed: Optional[date] = None,
         table_checks: Optional[Dict[str, int]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratios of one NBFC or HFC results filing: (values, checks). The debt-equity ratio in times, the rest in %. The Regulation 52(4)
    table's own reading first (read_52_4); the shared reader only for a measure and date it leaves. `table_checks`, when given, receives
    the 52(4) table's own checks apart from the shared reader's. Pure: tested."""
    cut = [rbi_norms(p) for p in pages]
    pages = [c[0] for c in cut]
    rbi = {n: c[1] for n, c in enumerate(cut, 1) if c[1]}
    first, checks52 = read_52_4(pages, filed)
    # a 52(4) table whose basis is not printed is read by neither reader (the shared one would give it a neighbouring page's basis), unless
    # its own figures prove its basis (lender_ratios.proven_basis)
    unnamed = set(LR.unnamed_52_4(pages))
    proven = LR.proven_52_4(pages)
    if unnamed:
        checks52["52(4) table: basis not printed, its page not read"] = len(unnamed)
    if proven:
        checks52["52(4) table: basis not printed, proven by its own figures"] = len(proven)
    vals, checks = read_table(["" if n in unnamed else p for n, p in enumerate(pages, 1)], filed, LABELS, pairs=(("nnpa", "gnpa"),), skip=_skip)
    kept = []
    for v in vals:                     # a row with figures inside its label: which figure is which column is a guess, so none is read
        if figure_in_label(v.get("quote") or ""):
            checks[f"{v['kpi']}: figures inside its label"] = checks.get(f"{v['kpi']}: figures inside its label", 0) + 1
        else:
            kept.append(v)
    vals = kept
    for v in vals:
        v["unit"] = UNIT.get(v["kpi"], "%")
        if v.get("page") in proven:          # a table whose basis its own figures proved carries that basis, never a neighbouring page's
            v["basis"] = proven[v["page"]]
    have = {(v["kpi"], v["period_end"]) for v in first}     # the shared reader's value for a date the table gave in either basis: left out
    out = first + [v for v in vals if (v["kpi"], v["period_end"]) not in have]
    if table_checks is not None:
        table_checks.update(checks52)
    for k, c in checks52.items():
        checks[k] = checks.get(k, 0) + c
    # the net worth the same table prints at each column's date, beside its capital ratio: kept for the capital ratio's release rule (a
    # move of more than 2 points passes when the same filing's net worth moves the same way by 15%), never shown (not a registry KPI)
    for pg in sorted({v["page"] for v in out if v["kpi"] == "car" and v.get("page")}):
        basis = next(v["basis"] for v in out if v["kpi"] == "car" and v.get("page") == pg)
        for d, crore, line in LR.net_worth(str(pages[pg - 1] or "")):
            if filed is None or d <= filed:
                out.append({"kpi": NET_WORTH, "period": LR.BR._label_of(d), "period_end": d,
                            "value": crore, "unit": "crore", "page": pg, "quote": line, "basis": basis})
    # the gross NPA the same table prints on RBI's norms beside Gross Stage 3: kept under its own name for the gnpa cell's note ("The company
    # also prints 4.44% on RBI's norms."), never read as gnpa and never shown as a figure of its own (not a registry KPI)
    bases = {t["page"]: t["basis"] for t in LR.table_pages(pages)}
    for pg, at in rbi.items():
        if bases.get(pg) in ("standalone", "consolidated"):
            for d, fig in at.items():
                if filed is None or d <= filed:
                    out.append({"kpi": RBI_GNPA, "period": LR.BR._label_of(d), "period_end": d, "value": float(fig), "unit": "%", "page": pg,
                                "quote": f"Gross NPA on RBI's asset classification norms | {d:%d %b %Y}: {fig}%", "basis": bases[pg]})
    return sorted(out, key=lambda r: (r["kpi"], r["period_end"])), checks
