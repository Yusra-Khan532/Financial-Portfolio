"""Task #888 (UPGRADE-PLAN.md L1, the ESG aspect): a company's environmental and workforce figures from the Business Responsibility and
Sustainability Report (BRSR) in its own annual report, read by rules (no model).

SEBI makes the 1,000 largest listed companies publish a BRSR in a fixed format (and since FY23 most print it inside the annual report). Its
Section C tables give each figure for the current and the previous financial year, two columns. The reader keeps the BRSR Core figures whose
rows are fixed by the format:

  energy_gj          total energy consumption (A+B+C+D+E+F), in gigajoules
  energy_re_gj       energy from renewable sources (A+B+C), in gigajoules (with the total it gives the renewable share)
  energy_intensity   energy intensity per rupee of turnover, as printed (the company's own unit: GJ per rupee or per crore, said in its quote)
  scope1_t           total Scope 1 emissions, tonnes of CO2 equivalent
  scope2_t           total Scope 2 emissions, tonnes of CO2 equivalent
  water_withdrawal_kl, water_consumption_kl   total water withdrawal and consumption, kilolitres
  employees          employees, permanent and other than permanent: the total (D+E) of the employees table, with the women's share
  waste_t            total waste generated (the waste table's "Total (A+B+C+D+E+F+G+H)"), tonnes
  ltifr_employees, ltifr_workers, fatalities_employees, fatalities_workers   the safety table's rows, each for employees and workers
  msme_sourcing_pct, india_sourcing_pct   input material sourced directly from MSMEs / small producers, and from within India, % of purchases

How a figure is kept (each step tested, tests/test_esg_888.py):
- the two year columns are read from the table's head ("FY 2025-26 (Current Financial Year)", "FY 2024-25", "2025-26 2024-25", "FY26");
- the row is found by its label; the label, the formula in brackets ("(A+B+C)"), notes in brackets and the unit words are taken out, and the
  row must then hold exactly two figures (one for each year; "-", "NIL" and "N.A." count as a year with no figure);
- the unit is read from the row, else from the fifteen lines above it (the table's own "(in kilolitres)"), and converted explicitly (TJ, MJ, MWh,
  kWh to GJ; thousand or million tonnes to tonnes; megalitres, litres and cubic metres to kilolitres); a figure whose unit is not clear is
  dropped, except the energy intensity, kept as printed;
- renewable energy must not exceed the total, and every figure must be zero or more;
- one figure per company, measure and year: the first table read (a BRSR prints each once; a repeat with another figure drops both).
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Pattern, Sequence, Tuple

from .bank_results import _FIGURE_TOKEN, header_dates, tokens

READER = "brsr-2"   # 2 (27 Dec): "Kilo-Litre" is kilolitres (was read as litres); a safety row's quote holds its label line, and a row
#                     under one label is never taken by another (the BRSR audit)
PAGES = r"brsr|business\s+responsibility|scope\s*[12]|energy\s+consumption|water\s+withdrawal|principle\s+6|employees\s+and\s+workers|lost\s+time\s+injury|fatalit|msmes?|waste\s+generated"   # the pages worth reading

_FY_RANGE = re.compile(r"\b(?:fy\s*)?(20\d{2})\s*[-–/]\s*(\d{2}|20\d{2})\b", re.I)
_BRACKETS = re.compile(r"\([^()]{0,240}\)")
_MAX_LINE = 1200
UNIT_LOOKBACK = 15          # lines above a row searched for its table's unit ("(in Giga Joules)" in the heading)


def years(head: str) -> Optional[List[date]]:
    """The two year columns of a BRSR table, current first: two 31 March year ends a year apart, from "FY 2025-26", "2025-26", "FY26" or full
    dates. None otherwise. Pure."""
    found: List[Tuple[int, date]] = [(i, d) for i, d in header_dates(head) if (d.month, d.day) == (3, 31)]
    for m in _FY_RANGE.finditer(head or ""):
        a, b = int(m.group(1)), m.group(2)
        end = int(b) if len(b) == 4 else (a // 100) * 100 + int(b)
        if end == a + 1:
            found.append((m.start(), date(end, 3, 31)))
    ends: List[date] = []
    for _, d in sorted(found):
        if d not in ends:
            ends.append(d)
    for i in range(len(ends) - 1):
        if abs(ends[i].year - ends[i + 1].year) == 1:
            pair = [ends[i], ends[i + 1]]
            return sorted(pair, reverse=True) if pair[0] < pair[1] else pair
    return None


def year_of(text: str) -> Optional[date]:
    """The one year a table is "as at the end of" ("Details as at the end of Financial Year (FY 2025-26)"): the newest year end named. Pure."""
    found = [d for _, d in header_dates(text) if (d.month, d.day) == (3, 31)]
    for m in _FY_RANGE.finditer(text or ""):
        a, b = int(m.group(1)), m.group(2)
        end = int(b) if len(b) == 4 else (a // 100) * 100 + int(b)
        if end == a + 1:
            found.append(date(end, 3, 31))
    return max(found) if found else None


# (measure, label, unit family, low, high); a family converts the printed unit to the measure's
_ENERGY = (("\\btj\\b", 1000.0), ("tera\\s*joules?", 1000.0), ("\\bgj\\b", 1.0), ("giga\\s*joules?", 1.0), ("\\bmj\\b", 0.001),
           ("mega\\s*joules?", 0.001), ("\\bmwh\\b", 3.6), ("\\bkwh\\b", 0.0036), ("\\bgwh\\b", 3600.0), ("\\bpj\\b", 1_000_000.0),
           ("peta\\s*joules?", 1_000_000.0))
_CARBON = (("million\\s+(?:metric\\s+)?tonnes?", 1_000_000.0), ("\\bmtco2e?q?\\b", 1_000_000.0), ("'?000\\s+(?:metric\\s+)?tonnes?", 1000.0),
           ("thousand\\s+(?:metric\\s+)?tonnes?", 1000.0), ("\\bktco2e?q?\\b", 1000.0), ("(?:metric\\s+)?tonnes?", 1.0), ("\\btco2e?q?\\b", 1.0))
_WATER = (("mega[\\s-]*litres?", 1000.0), ("megalitres?", 1000.0), ("\\bml\\b", 1000.0), ("million\\s+litres?", 1000.0), ("lakh\\s+kl", 100_000.0),
          ("kilo[\\s-]*litres?", 1.0), ("kilolitres?", 1.0), ("\\bkl\\b", 1.0), ("m3|m³|cubic\\s+met(?:re|er)s?", 1.0), ("\\blitres?\\b", 0.001))
_MASS = (("million\\s+(?:metric\\s+)?tonnes?", 1_000_000.0), ("'?000\\s+(?:metric\\s+)?tonnes?", 1000.0), ("thousand\\s+(?:metric\\s+)?tonnes?", 1000.0),
         ("\\bkt\\b", 1000.0), ("(?:metric\\s+)?tonnes?", 1.0), ("\\bmt\\b", 1.0), ("\\bkgs?\\b|kilo\\s*grams?", 0.001))
UNITS = {"energy": _ENERGY, "carbon": _CARBON, "water": _WATER, "mass": _MASS}


def _p(rx: str) -> Pattern[str]:
    return re.compile(rx, re.I)


SPECS: Tuple[Tuple[str, Pattern[str], str, float, float], ...] = (
    ("energy_gj", _p(r"^\s*(?:\d+\.?\s*)?total\s+energy\s+consum(?:ption|ed)(?!\s+from)(?:\s*\(\s*[a-f\s+]+\))?"), "energy", 1.0, 5e10),
    ("energy_re_gj", _p(r"^\s*(?:\d+\.?\s*)?total\s+energy\s+consumed\s+from\s+renewable\s+sources(?:\s*\(\s*[a-c\s+]+\))?"), "energy", 0.0, 5e10),
    ("energy_intensity", _p(r"^\s*(?:\d+\.?\s*)?energy\s+intensity\s+per\s+rupee\s+of\s+turnover"), "", 0.0, 1e9),
    ("scope1_t", _p(r"^\s*(?:\d+\.?\s*)?total\s+scope\s*1\s+emissions"), "carbon", 0.0, 5e9),
    ("scope2_t", _p(r"^\s*(?:\d+\.?\s*)?total\s+scope\s*2\s+emissions"), "carbon", 0.0, 5e9),
    ("water_withdrawal_kl", _p(r"^\s*(?:\d+\.?\s*)?total\s+volume\s+of\s+water\s+withdrawal"), "water", 0.0, 1e12),
    ("water_consumption_kl", _p(r"^\s*(?:\d+\.?\s*)?total\s+volume\s+of\s+water\s+consumption"), "water", 0.0, 1e12),
    # waste: the total row of the waste table is printed as its formula, "Total (A+B+C+D+E+F+G+H)", under "Total Waste generated (in metric tonnes)"
    ("waste_t", _p(r"^\s*(?:\d+\.?\s*)?total\s*(?:waste\s+generated\s*)?\(\s*a\s*\+\s*b\s*\+\s*c\s*\+\s*d\s*\+\s*e\s*\+\s*f\s*\+\s*g\s*\+\s*h\s*\)"),
     "mass", 0.0, 1e10),
    # value chain (BRSR Core, Principle 8): input material sourced from MSMEs and small producers, and from within India, % of purchases
    ("msme_sourcing_pct", _p(r"^\s*(?:\d+\.?\s*)?directly\s+sourced\s+from\s+msmes?(?:\s*/\s*small\s+producers)?"), "pct", 0.0, 100.0),
    ("india_sourcing_pct", _p(r"^\s*(?:\d+\.?\s*)?(?:sourced\s+)?directly\s+from\s+within\s+india"), "pct", 0.0, 100.0),
)
# safety (Principle 3): rows of the safety table, each for employees and for workers, two years
SAFETY = (("ltifr", _p(r"^\s*(?:\d+\.?\s*)?lost\s+time\s+injury\s+frequency\s+rate"), 0.0, 100.0),
          ("fatalities", _p(r"^\s*(?:\d+\.?\s*)?(?:no\.?\s+of\s+|number\s+of\s+)?fatalit(?:y|ies)\b"), 0.0, 10_000.0))
_WHO = re.compile(r"\b(employees|workers)\b", re.I)
UNIT_OF = {"energy_gj": "GJ", "energy_re_gj": "GJ", "energy_intensity": "as printed", "scope1_t": "tCO2e", "scope2_t": "tCO2e",
           "water_withdrawal_kl": "kL", "water_consumption_kl": "kL", "employees": "count", "employees_women_pct": "%", "waste_t": "t",
           "msme_sourcing_pct": "%", "india_sourcing_pct": "%", "ltifr_employees": "per million hours", "ltifr_workers": "per million hours",
           "fatalities_employees": "count", "fatalities_workers": "count"}
_UNIT_WORDS = re.compile(r"metric\s+tonnes?\s+of\s+co2\s+equivalent|tonnes?\s+of\s+co2\s*(?:e|eq\.?|equivalent)?|t?co2e?q?\b|kilo[\s-]*litres?|"
                         r"\bkl\b|giga\s*joules?|\bgj\b|\btj\b|\bmwh\b|\bkwh\b|mega[\s-]*litres?|cubic\s+met(?:re|er)s?|\bm3\b", re.I)
_EMP = _p(r"^\s*(?:\d+\.?\s*)?total\s+(?:permanent\s+)?employees\s*\(\s*d\s*\+\s*e\s*\)")


def unit_factor(family: str, text: str) -> Tuple[Optional[float], str]:
    """The factor to the measure's unit from the unit words in `text`, and the words found; (None, "") when none, or when two different units
    are named. A unit word inside a longer one ("litres" in "kilo litres", "tonnes" in "'000 tonnes") does not count. Linear. Pure."""
    hits: List[Tuple[int, int, float, str]] = []
    for rx, f in UNITS.get(family, ()):
        for m in re.finditer(rx, text or "", re.I):
            hits.append((m.start(), m.end(), f, m.group(0)))
    kept = [h for h in hits if not any(o is not h and o[0] <= h[0] and h[1] <= o[1] and (o[1] - o[0]) > (h[1] - h[0]) for o in hits)]
    facts = {f for _, _, f, _ in kept}
    if len(facts) != 1:
        return None, ""
    return facts.pop(), kept[0][3]


def _figures(rest: str) -> List[Optional[float]]:
    """The figures after a label: formula and notes in brackets and unit words removed first; only figure pieces are counted (split on
    whitespace, each piece matched whole), so the time is linear. Pure."""
    plain = _UNIT_WORDS.sub(" ", _BRACKETS.sub(" ", rest or ""))
    parts = [p for p in plain.split() if _FIGURE_TOKEN.fullmatch(p)]
    return tokens(" ".join(parts))


def _lines(page: str) -> List[str]:
    """The page's lines; a label with no figure joined to the next lines that hold figures only (at most three). Pure."""
    raw = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[str] = []
    i = 0
    while i < len(raw):
        ln = raw[i]
        k = 0
        while k < 3 and i + 1 < len(raw) and raw[i + 1].split() and all(_FIGURE_TOKEN.fullmatch(p) for p in raw[i + 1].split()) and \
                not any(_FIGURE_TOKEN.fullmatch(p) for p in ln.split()[-1:]):
            ln = f"{ln} {raw[i + 1]}"
            i += 1
            k += 1
        out.append(ln)
        i += 1
    return out


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The BRSR figures of one annual report: (values, checks). A value: {kpi, period "FY26", period_end, value, unit, page, quote, basis}.
    Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    got: Dict[Tuple[str, date], Dict[str, Any]] = {}
    clash: set = set()

    def keep(kpi: str, end: date, value: float, n: int, line: str, basis: str = "") -> None:
        if filed and end > filed:
            drop(f"{kpi}: a year after the report")
            return
        row = {"kpi": kpi, "period": f"FY{end.year % 100:02d}", "period_end": end, "value": round(value, 6), "unit": UNIT_OF[kpi], "page": n,
               "quote": line[:300], "basis": basis}
        cur = got.get((kpi, end))
        if cur is None:
            got[(kpi, end)] = row
        elif abs(cur["value"] - row["value"]) > 1e-9:
            clash.add((kpi, end))

    texts = [str(p or "") for p in pages]
    for n, page in enumerate(texts, 1):
        if not page.strip():
            continue
        lines = _lines(page)
        used: set = set()                          # the safety rows already taken by a label on this page
        for i, ln in enumerate(lines):
            if len(ln) > _MAX_LINE:
                continue
            emp = _EMP.search(ln)
            if emp:
                head = "\n".join(lines[max(0, i - 12):i])
                cols = [x for x in _figures(ln[emp.end():]) if x is not None]
                end = year_of(head) or year_of(page[:2500])
                if end is None:
                    drop("employees: no year")
                elif len(cols) == 5 and cols[0] > 0 and abs(cols[1] + cols[3] - cols[0]) <= max(1.0, 0.002 * cols[0]) and 0 <= cols[4] <= 100:
                    keep("employees", end, cols[0], n, ln, "employees, permanent and other than permanent (D+E)")
                    keep("employees_women_pct", end, cols[4], n, ln, "women among employees (D+E)")
                else:
                    drop("employees: the row does not add up or is not total, men, %, women, %")
                continue
            hit = next(((k, p, lo, hi) for k, p, lo, hi in SAFETY if p.search(ln)), None)
            if hit:
                k, pat, lo, hi = hit
                ys = years("\n".join(lines[max(0, i - 20):i])) or years(page[:2500])
                if ys is None:
                    drop(f"{k}: no year columns")
                    continue
                follow = [(j, x) for j, x in enumerate(lines[i + 1:i + 3], i + 1) if _WHO.match(x) and j not in used]
                used.update(j for j, _ in follow)          # a row under this label is never taken again by another measure's label
                rows = [ln[pat.search(ln).end():]] + [x for _, x in follow]
                for row in rows:
                    who = _WHO.search(row)
                    if not who:
                        continue
                    vals = _figures(row[who.end():])
                    if len(vals) != 2:
                        drop(f"{k}_{who.group(1).lower()}: {len(vals)} figures for 2 years")
                        continue
                    for end, v in zip(ys, vals):
                        if v is None:
                            continue
                        if not (lo <= v <= hi) or (k == "fatalities" and not float(v).is_integer()):
                            drop(f"{k}_{who.group(1).lower()}: outside the plausible range")
                            continue
                        keep(f"{k}_{who.group(1).lower()}", end, v, n, (ln if row is rows[0] else f"{ln.strip()[:120]} / {row.strip()}"),
                             "per one million person-hours"
                             if k == "ltifr" else "")
                continue
            for kpi, pat, family, lo, hi in SPECS:
                m = pat.search(ln)
                if not m:
                    continue
                vals = _figures(ln[m.end():])
                if len(vals) != 2:
                    drop(f"{kpi}: {len(vals)} figures for 2 years")
                    break
                head = "\n".join(lines[max(0, i - 20):i])
                ys = years(head) or years(page[:2500])
                if ys is None and n > 1:
                    ys = years(texts[n - 2][-2500:])
                if ys is None:
                    drop(f"{kpi}: no year columns")
                    break
                if family == "pct":
                    f, word = 1.0, "%"
                elif family:
                    f, word = unit_factor(family, ln)
                    if f is None:
                        f, word = unit_factor(family, "\n".join(lines[max(0, i - UNIT_LOOKBACK):i]))
                    if f is None:
                        drop(f"{kpi}: unit not clear")
                        break
                else:
                    f, word = 1.0, "as printed"
                for end, v in zip(ys, vals):
                    if v is None:
                        continue
                    v = v * f
                    if not (lo <= v <= hi):
                        drop(f"{kpi}: outside the plausible range")
                        continue
                    keep(kpi, end, v, n, ln, f"unit printed: {word}")
                break
    for key in clash:
        got.pop(key, None)
        drop(f"{key[0]}: two different figures for the year")
    for end in {e for (_, e) in got}:
        re_, tot = got.get(("energy_re_gj", end)), got.get(("energy_gj", end))
        if re_ and tot and re_["value"] > tot["value"] * 1.001:
            got.pop(("energy_re_gj", end))
            drop("energy_re_gj: above the total")
    return sorted(got.values(), key=lambda r: (r["kpi"], r["period_end"])), checks


def renewable_share(values: Sequence[Dict[str, Any]], end: date) -> Optional[float]:
    """Renewable energy as a % of total energy for a year, from two figures of the same report; None when either is missing. Pure."""
    by = {v["kpi"]: v for v in values if v["period_end"] == end}
    re_, tot = by.get("energy_re_gj"), by.get("energy_gj")
    if not re_ or not tot or tot["value"] <= 0 or re_.get("link") != tot.get("link"):
        return None
    return round(100.0 * re_["value"] / tot["value"], 2)
