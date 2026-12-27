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

from . import bank_results as BR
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


# The Regulation 52(4) disclosure (task #923, the coordinator, 27 Dec 2026). Bajaj Finance's filing of 19 Oct 2026 prints it on its own page per
# basis ("... Regulation 52 (4) ... for Standalone financial results"): a head of four columns that repeats each date (the quarter and the half
# year both end 30 September), and a ratio at a date printed ONCE per distinct date ("Gross NPA ... ratio 1.33% 1.59%"). The shared reader
# borrowed the results statement's head (6 columns) and refused every line; the service then said "not printed". Read here by that shape.
_REG52 = re.compile(r"regulation\s*52\s*\(\s*4\s*\)", re.I)
_STAND = re.compile(r"\bfor\s+(?:the\s+)?standalone\b", re.I)
_CONS = re.compile(r"\bfor\s+(?:the\s+)?consolidated\b", re.I)
AT_DATE = ("gnpa", "nnpa", "car", "pcr", "debt_equity")   # ratios at the end of a period; the liquidity coverage ratio is an average, never here
_VERB = re.compile(r"\b(?:was|were|is|are|stood\s+at|at)\s*$", re.I)
_WORD = re.compile(r"[A-Za-z]{3,}")
_DECIMAL = re.compile(r"(?<![\w.,])\d{1,3}\.\d{1,2}%?(?![\w.,%])")


def _short(line: str, ndates: int) -> bool:
    """Whether a ratio line at a date prints one figure per distinct date (the shape only this table has). Pure."""
    for kpi, pat, _, _ in LABELS:
        hit = pat.search(line)
        if kpi in AT_DATE and hit and not _skip(kpi, line, (hit, None)):
            rest = line[hit.end():]
            return len(BR.tokens_pct(BR._wordless(rest)) or _DECIMAL.findall(rest)) == ndates
    return False


def _head_dates(head: str) -> List[date]:
    """The columns' dates: the head's line with the most dates (two at least; a title's own date is on another line). Pure."""
    best: List[date] = []
    for ln in head.splitlines():
        ds = [d for _, d in BR.dates_in(ln)]
        if len(ds) >= 2 and len(ds) > len(best):
            best = ds
    return best


def read_52_4(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratios at a date (AT_DATE) of a lender's Regulation 52(4) table: (values, checks). Only a page whose first lines name the disclosure
    and whose head repeats a date (a head of distinct dates is the shared reader's, read_table), with its basis in its own title (never
    borrowed; neither or both: not read). A line is read when its figures are one per DISTINCT date of a
    head whose dates repeat evenly (each the same number of times), paired in the order the dates first appear; or one per column, when the
    columns of one date agree. Anything else is dropped with its reason. Standalone first when both tables print a date. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    got: Dict[Tuple[str, date], Dict[str, Any]] = {}
    seen: set = set()
    tables = 0
    for n, page in enumerate((str(p or "") for p in pages), 1):
        top = page[:700]
        m = _REG52.search(top)
        if not m:
            continue
        lines = BR._lines(page, LABELS)
        first = next((i for i, ln in enumerate(lines) if any(p.search(ln) for k, p, _, _ in LABELS if k in AT_DATE)), None)
        if first is None:
            continue
        cols = _head_dates("\n".join(lines[:first]))
        if len(set(cols)) == len(cols) or not any(_short(ln, len(set(cols))) for ln in lines[first:]):
            continue          # no date repeats, or every ratio line has a figure per column: the shared reader's shape (read_table)
        title = top[m.start():m.start() + 260]
        st, co = bool(_STAND.search(title)), bool(_CONS.search(title))
        if st == co:
            drop("52(4) table: basis not printed")
            continue
        basis = "standalone" if st else "consolidated"
        if any(not BR._quarter_end(d) for d in cols):
            drop("52(4) table: a column not at a quarter's end")
            continue
        if filed and any(d > filed for d in cols):
            drop("52(4) table: a date after the filing")
            continue
        tables += 1
        dates = list(dict.fromkeys(cols))
        even = len({cols.count(d) for d in dates}) == 1
        for ln in lines[first:]:
            for kpi, pat, lo, hi in LABELS:
                hit = pat.search(ln)
                if kpi not in AT_DATE or not hit or _skip(kpi, ln, (hit, None)):
                    continue
                seen.add(kpi)
                rest = BR._wordless(ln[hit.end():])
                if BR._GARBLED.search(rest):
                    drop(f"{kpi}: a garbled figure")
                    break
                figs = BR.tokens_pct(rest)
                if not figs:
                    # the PDF can set a row's figures inside its printed formula ("Debt-Equity ratio {Debt securities+Borrowings (other than debt
                    # 3.34 3.18 securities)+ ...}/ Total Equity"): taken only when the line holds no digit but those plain decimals
                    raw = ln[hit.end():]
                    dec = _DECIMAL.findall(raw)
                    if dec and not re.search(r"\d", _DECIMAL.sub(" ", raw)):
                        rest = " ".join(dec)
                        figs = BR.tokens_pct(rest)
                spans = [t.span() for t in BR._TOKEN.finditer(rest)]
                if spans and (_VERB.search(rest[:spans[0][0]]) or any(_WORD.search(rest[a[1]:b[0]]) for a, b in zip(spans, spans[1:]))):
                    drop(f"{kpi}: a sentence, not a row")
                    break
                if len(figs) == len(cols):
                    by: Dict[date, set] = {}
                    for d, (v, _pct) in zip(cols, figs):
                        by.setdefault(d, set()).add(v)
                    if any(len(vs) > 1 for vs in by.values()):
                        drop(f"{kpi}: columns of one date disagree")
                        break
                    pairs = [(d, next(iter(by[d]))) for d in dates]
                elif len(figs) == len(dates) and even:
                    pairs = [(d, v) for d, (v, _pct) in zip(dates, figs)]
                else:
                    drop(f"{kpi}: {len(figs)} figures for {len(cols)} columns of {len(dates)} dates")
                    break
                for end, v in pairs:
                    if v is None:
                        continue
                    if not (lo <= v <= hi):
                        drop(f"{kpi}: outside the plausible range")
                        continue
                    row = {"kpi": kpi, "period": BR._label_of(end), "period_end": end, "value": v, "unit": UNIT.get(kpi, "%"), "page": n,
                           "quote": BR._ROMAN.sub("", ln)[:300], "basis": basis}
                    cur = got.get((kpi, end))
                    if cur is None or (cur["basis"] == "consolidated" and basis == "standalone"):
                        got[(kpi, end)] = row
                break
    for k in AT_DATE:
        if tables and k not in seen:
            drop(f"52(4) table: {k} not in it")
    for (k, end) in list(got):
        if k == "nnpa" and ("gnpa", end) in got and got[(k, end)]["basis"] == got[("gnpa", end)]["basis"] \
                and got[(k, end)]["value"] > got[("gnpa", end)]["value"] + 1e-9:
            del got[(k, end)], got[("gnpa", end)]
            drop("nnpa above gnpa")
    return sorted(got.values(), key=lambda r: (r["kpi"], r["period_end"])), checks


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The ratios of one NBFC or HFC results filing: (values, checks). The debt-equity ratio in times, the rest in %. The Regulation 52(4)
    table's own reading first (read_52_4); the shared reader only for a measure and date it leaves. Pure: tested."""
    first, checks52 = read_52_4(pages, filed)
    vals, checks = read_table(pages, filed, LABELS, pairs=(("nnpa", "gnpa"),), skip=_skip)
    for v in vals:
        v["unit"] = UNIT.get(v["kpi"], "%")
    have = {(v["kpi"], v["period_end"]) for v in first}
    out = first + [v for v in vals if (v["kpi"], v["period_end"]) not in have]
    for k, c in checks52.items():
        checks[k] = checks.get(k, 0) + c
    return sorted(out, key=lambda r: (r["kpi"], r["period_end"])), checks
