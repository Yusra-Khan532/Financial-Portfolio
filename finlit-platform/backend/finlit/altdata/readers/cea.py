"""Power: India's monthly electricity generation, installed capacity and peak demand from the Central Electricity Authority (task #894).

Three official reports, each at an address that names its month, so the newest is found by trying the latest complete months in turn (a 404
means "not out yet", never a refusal):
  1. generation: CEA's monthly "Energywise performance status, all India, sector wise" (Sub-report 4 of the 18-column report) on the National
     Power Portal (npp.gov.in), in GWh: thermal, nuclear and large hydro stations above 25 MW and the imports from Bhutan, for the month and
     April to date, each against the same period of last year. It excludes the other renewable sources (its own note 1), so no renewable
     generation is read from it;
  2. installed capacity: CEA's "all India installed capacity ... as on <last day of the month>" (npp.gov.in), in MW: by mode (coal, lignite,
     gas, diesel, hydro, renewable sources, nuclear), by sector (state, private, central) and the renewable sources' break-up (small hydro,
     wind, bio-power, solar);
  3. peak demand: CEA's "Peak Power Supply Position Report" for the month (cea.nic.in, an HTML table), in MW: all India peak demand, peak met
     and demand not met, for the month and April to date.

Each report is checked by its own sums before anything is kept, or refused with the reason (as the GST reader does):
  generation  thermal + nuclear + hydro + Bhutan = all India (month, last year's month, April to date, last year's April to date), each class's
              sector rows add to its total, the stated growth matches the figures (all within rounding), and the report was printed after
              the month ended (a month still running is not a monthly figure);
  capacity    coal + lignite + gas + diesel = thermal, thermal + hydro + renewable + nuclear = the grand total, state + private + central =
              the grand total, the renewable break-up adds to the renewable column, and the "as on" date is the month's last day;
  peak        peak demand - peak met = demand not met (month and April to date), the shortage percentage agrees, April to date is at least
              the month, and all India lies between the largest region and the regions added up (regional peaks fall at different times).

Every point carries the report's link, the page and the line it was read from (in `checked`, with the sums verified)."""

from __future__ import annotations

import calendar
import io
import re
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from ..store import Point
from . import mon, num

FAMILY = "cea"
NPP = "npp.gov.in"
CEA = "cea.nic.in"
_MONS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
GWH_SLACK = 1.0          # GWh: the rows are printed to 0.01 GWh
MW_SLACK = 0.5           # MW: the capacity rows are printed to 0.01 MW (the thermal total differs from its parts by 0.01 in Nov 2026)
PCT_SLACK = 0.05         # percentage points
LOOKBACK = 3             # complete months tried, newest first
NUMBER = r"-?\d[\d,]*(?:\.\d+)?"


def gen_link(m: date) -> str:
    return (f"https://{NPP}/public-reports/cea/monthly/generation/18_col_act/{m.year}/{_MONS[m.month - 1]}/"
            f"18_col_act-4_{m.year}-{_MONS[m.month - 1]}.pdf")


def cap_link(m: date) -> str:
    return f"https://{NPP}/public-reports/cea/monthly/installcap/{m.year}/{_MONS[m.month - 1]}/capacity1-{m.year}-{m.month:02d}.pdf"


def peak_link(m: date) -> str:
    return f"https://{CEA}/energy-peak-monthly-pdf?month={m.year}-{m.month:02d}&type=PEAK"


PARTS = (("generation", gen_link), ("capacity", cap_link), ("peak", peak_link))


def kind_of(link: str) -> Optional[str]:
    """Which report an address is (for links.json): generation, capacity or peak."""
    u = link.lower()
    if NPP in u and "18_col_act-4_" in u and u.endswith(".pdf"):
        return "generation"
    if NPP in u and "/installcap/" in u and u.endswith(".pdf"):
        return "capacity"
    if CEA in u and "energy-peak-monthly" in u and "type=peak" in u:
        return "peak"
    return None


def month_in_link(link: str) -> Optional[date]:
    m = re.search(r"(20\d\d)[-/](\d\d)\b", link) or re.search(r"(20\d\d)[-/](JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)", link, re.I)
    if not m:
        return None
    mm = int(m.group(2)) if m.group(2).isdigit() else _MONS.index(m.group(2).upper()) + 1
    return date(int(m.group(1)), mm, 1) if 1 <= mm <= 12 else None


def candidates(today: date, back: int = LOOKBACK) -> List[date]:
    """The months to try, newest first. The month still running is never tried: its reports are not a month's figures (the generation report
    is printed while the month runs, the capacity report is as on the month's last day), so the newest complete month comes first."""
    out = []
    y, m = today.year, today.month
    for _ in range(back):
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        out.append(date(y, m, 1))
    return out


def pdf_text(data: bytes, pages: int = 6) -> List[str]:
    """Each page's text with its columns kept in place (pypdf's layout mode); a plain read runs CEA's columns together."""
    from pypdf import PdfReader
    rd = PdfReader(io.BytesIO(data), strict=False)
    out = []
    for i, p in enumerate(rd.pages):
        if i >= pages:
            break
        try:
            out.append(p.extract_text(extraction_mode="layout") or "")
        except Exception:
            out.append("")
    return out


def _nums(s: str) -> List[float]:
    return [num(x) for x in re.findall(NUMBER, s)]


def _line(pages: Sequence[str], label: str, start: int = 0) -> Optional[Tuple[int, str, List[float], int]]:
    """(page number, the line as printed, its numbers, its index in the joined lines) of the first line from `start` that begins with label."""
    rx = re.compile(rf"^\s*{label}\s+({NUMBER}(?:\s+{NUMBER})*)\s*$", re.I)
    i = 0
    for pno, page in enumerate(pages, start=1):
        for ln in page.splitlines():
            if i >= start:
                m = rx.match(ln)
                if m:
                    return pno, " ".join(ln.split()), _nums(m.group(1)), i
            i += 1
    return None


def _lines(pages: Sequence[str]) -> List[Tuple[int, str]]:
    return [(pno, ln) for pno, page in enumerate(pages, start=1) for ln in page.splitlines()]


def _evidence(check: str, page: Optional[int], line: str) -> str:
    where = f"page {page}" if page else "the table"
    return f"{check} | {where}: \"{line[:240]}\""


def _bu(gwh: float) -> float:
    return round(gwh / 1000.0, 5)


# --- 1. generation ------------------------------------------------------------------------------------------------------------------------
# Columns of every row (the report's own numbers 2 to 16): monitored capacity (MW), target for the year, the month's programme, actual and
# actual in the same month last year, % of programme, % of last year, then April to date: programme, actual, actual last year, % of programme,
# % of last year, then plant load factors (not read).
ACT, LY, PCT_LY, YTD, YTD_LY, YTD_PCT_LY = 3, 4, 6, 8, 9, 11
CLASSES = (("thermal", "TOTAL THERMAL"), ("nuclear", "TOTAL NUCLEAR"), ("hydro", "TOTAL HYDRO"))
SECTOR_ROW = re.compile(rf"^\s*(CENTRAL|STATE|PVT|IPP)\s+SECTOR\s+({NUMBER}(?:\s+{NUMBER})*)\s*$", re.I)


def parse_generation(pages: Sequence[str], link: str) -> tuple:
    """(points, None) or ([], the reason)."""
    text = "\n".join(pages)
    p = re.search(r"PERIOD\s*:\s*([A-Z]{3})-(\d{4})\s+VIS-A-VIS\s+([A-Z]{3})-(\d{4})", text, re.I)
    if not p or not mon(p.group(1)) or mon(p.group(1)) != mon(p.group(3)) or int(p.group(2)) != int(p.group(4)) + 1:
        return [], "the report's period (PERIOD: MON-YYYY VIS-A-VIS MON-YYYY) was not found"
    month = date(int(p.group(2)), mon(p.group(1)), 1)
    printed = [date(int(a), int(b), int(c)) for a, b, c in re.findall(r"npp\.gov\.in\s+(\d{4})/(\d{2})/(\d{2})", text)]
    end = date(month.year, month.month, calendar.monthrange(month.year, month.month)[1])
    if not printed:
        return [], "the report's print date was not found, so it cannot be told whether the month was over"
    if min(printed) <= end:
        return [], f"the report was printed on {min(printed).isoformat()}, before {month.strftime('%b %Y')} ended: a month still running"
    rows: Dict[str, Tuple[int, str, List[float], int]] = {}
    for key, label in CLASSES + (("total", "ALL INDIA TOTAL"),):
        r = _line(pages, label)
        if not r or len(r[2]) < 12:
            return [], f"the row '{label}' was not read whole"
        rows[key] = r
    lines = _lines(pages)
    bh = next((i for i, (_, ln) in enumerate(lines) if re.match(r"^\s*BHUTAN\s+IMP", ln, re.I)), None)
    if bh is None:
        return [], "the row 'BHUTAN IMP' was not found"
    nxt = next(((pno, ln) for pno, ln in lines[bh + 1:bh + 4] if len(_nums(ln)) >= 12 and re.match(rf"^\s*{NUMBER}", ln)), None)
    if not nxt:
        return [], "the figures of the row 'BHUTAN IMP' were not read"
    rows["bhutan"] = (nxt[0], "BHUTAN IMP " + " ".join(nxt[1].split()), _nums(nxt[1]), -1)
    v = {k: r[2] for k, r in rows.items()}
    parts = ("thermal", "nuclear", "hydro", "bhutan")
    for col, what in ((ACT, "the month"), (LY, "the same month last year"), (YTD, "April to date"), (YTD_LY, "April to date last year")):
        got = sum(v[k][col] for k in parts)
        if abs(got - v["total"][col]) > GWH_SLACK:
            return [], f"the report does not add up: thermal + nuclear + hydro + Bhutan for {what} ({got:,.2f} GWh against {v['total'][col]:,.2f})"
    for k in parts + ("total",):
        for a, b, c, what in ((ACT, LY, PCT_LY, "the month"), (YTD, YTD_LY, YTD_PCT_LY, "April to date")):
            if v[k][b] > 0 and abs(v[k][a] / v[k][b] * 100 - v[k][c]) > PCT_SLACK:
                return [], f"the report does not add up: the stated % of last year for {k}, {what} ({v[k][c]}) against its figures"
    bounds = [rows["thermal"][3], rows["nuclear"][3], rows["hydro"][3]]
    groups: Dict[str, List[float]] = {"thermal": [], "nuclear": [], "hydro": []}
    for i, (_, ln) in enumerate(lines):
        m = SECTOR_ROW.match(ln)
        if not m:
            continue
        cls = "thermal" if i < bounds[0] else "nuclear" if i < bounds[1] else "hydro" if i < bounds[2] else None
        if cls:
            groups[cls].append(_nums(m.group(2))[ACT])
    for cls, vals in groups.items():
        if not vals or abs(sum(vals) - v[cls][ACT]) > GWH_SLACK:
            return [], f"the report does not add up: the {cls} sector rows ({sum(vals):,.2f} GWh) against TOTAL {cls.upper()} ({v[cls][ACT]:,.2f})"
    chk = "thermal + nuclear + hydro + Bhutan = all India (month and April to date, this year and last); each class's sector rows add to its total"
    pub = min(printed)
    pts = []
    for key, k in (("cea_gen_total", "total"), ("cea_gen_thermal", "thermal"), ("cea_gen_nuclear", "nuclear"), ("cea_gen_hydro", "hydro"),
                   ("cea_gen_bhutan", "bhutan")):
        pts.append(Point(key, month, _bu(v[k][ACT]), link, pub, _evidence(chk, rows[k][0], rows[k][1])))
    t = rows["total"]
    pts.append(Point("cea_gen_total_growth", month, round(v["total"][PCT_LY] - 100, 2), link, pub,
                     _evidence("the report's % of last year less 100, checked against its figures", t[0], t[1])))
    pts.append(Point("cea_gen_ytd", month, _bu(v["total"][YTD]), link, pub, _evidence(chk, t[0], t[1])))
    pts.append(Point("cea_gen_ytd_growth", month, round(v["total"][YTD_PCT_LY] - 100, 2), link, pub,
                     _evidence("the report's April-to-date % of last year less 100, checked against its figures", t[0], t[1])))
    return pts, None


# --- 2. installed capacity --------------------------------------------------------------------------------------------------------------
MODES = ("coal", "lignite", "gas", "diesel", "thermal", "hydro", "res", "nuclear", "total")
RES_PARTS = ("small_hydro", "wind", "bio", "waste", "solar", "res_total")


def parse_capacity(pages: Sequence[str], link: str) -> tuple:
    text = "\n".join(pages)
    a = re.search(r"installed\s+capacity.*?as\s+on\s+(\d{1,2})/(\d{1,2})/(\d{4})", text, re.I | re.S)
    if not a:
        return [], "the report's date (installed capacity ... as on dd/mm/yyyy) was not found"
    asof = date(int(a.group(3)), int(a.group(2)), int(a.group(1)))
    if asof.day != calendar.monthrange(asof.year, asof.month)[1]:
        return [], f"the report is as on {asof.isoformat()}, not a month's last day"
    month = date(asof.year, asof.month, 1)
    lines = _lines(pages)
    start = next((i for i, (_, ln) in enumerate(lines) if re.match(r"^\s*ALL\s+INDIA\s*$", ln, re.I)), None)
    tot = _line(pages, r"Total\s+of\s+ALL\s+INDIA")
    if start is None or not tot or len(tot[2]) != len(MODES):
        return [], "the all India rows (ALL INDIA ... Total of ALL INDIA) were not read whole"
    t = dict(zip(MODES, tot[2]))
    sectors: Dict[str, Tuple[int, str, List[float]]] = {}
    for key, label in (("state", "STATE"), ("private", "PVT"), ("central", "CENTRAL")):
        r = _line(pages, rf"\d+\s+{label}\s+SECTOR", start)
        if not r or r[3] > tot[3] or len(r[2]) != len(MODES):
            return [], f"the all India row '{label} SECTOR' was not read whole"
        sectors[key] = r[:3]
    bi = next((i for i, (_, ln) in enumerate(lines) if re.search(r"Break\s+up\s+of\s+RES", ln, re.I)), None)
    res_line = next(((pno, ln) for pno, ln in (lines[bi + 1:bi + 8] if bi is not None else []) if len(_nums(ln)) == len(RES_PARTS)), None)
    if not res_line:
        return [], "the break-up of the renewable sources was not read"
    res = dict(zip(RES_PARTS, _nums(res_line[1])))
    checks = [(t["coal"] + t["lignite"] + t["gas"] + t["diesel"], t["thermal"], "coal + lignite + gas + diesel = thermal"),
              (t["thermal"] + t["hydro"] + t["res"] + t["nuclear"], t["total"], "thermal + hydro + renewable + nuclear = total"),
              (sum(s[2][-1] for s in sectors.values()), t["total"], "state + private + central = total"),
              (sum(res[k] for k in RES_PARTS[:-1]), res["res_total"], "the renewable break-up adds to its total"),
              (res["res_total"], t["res"], "the renewable break-up's total = the renewable column")]
    for got, want, what in checks:
        if abs(got - want) > MW_SLACK:
            return [], f"the report does not add up: {what} ({got:,.2f} MW against {want:,.2f})"
    chk = ("coal + lignite + gas + diesel = thermal; thermal + hydro + renewable + nuclear = total; state + private + central = total; "
           "the renewable break-up adds to the renewable column")
    pts = []
    for key, k in (("cea_cap_total", "total"), ("cea_cap_thermal", "thermal"), ("cea_cap_coal", "coal"), ("cea_cap_lignite", "lignite"),
                   ("cea_cap_gas", "gas"), ("cea_cap_hydro", "hydro"), ("cea_cap_nuclear", "nuclear"), ("cea_cap_res", "res")):
        pts.append(Point(key, month, t[k], link, asof, _evidence(chk, tot[0], tot[1])))
    for key, k in (("cea_cap_state", "state"), ("cea_cap_private", "private"), ("cea_cap_central", "central")):
        pno, ln, vals = sectors[k]
        pts.append(Point(key, month, vals[-1], link, asof, _evidence(chk, pno, ln)))
    rl = "RES break-up: " + " ".join(res_line[1].split())
    for key, val in (("cea_cap_solar", res["solar"]), ("cea_cap_wind", res["wind"]), ("cea_cap_small_hydro", res["small_hydro"]),
                     ("cea_cap_bio", round(res["bio"] + res["waste"], 2))):
        pts.append(Point(key, month, val, link, asof, _evidence(chk + (" (bio-power: biomass and cogeneration + waste to energy)" if key == "cea_cap_bio" else ""),
                                                                 res_line[0], rl)))
    return pts, None


# --- 3. peak demand ---------------------------------------------------------------------------------------------------------------------
def page_text(html: str) -> str:
    """The page's visible text: HTML comments (CEA's page keeps older layouts commented out), scripts and tags removed."""
    t = re.sub(r"(?s)<!--.*?-->", " ", html or "")
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"<[^>]+>", " ", t).replace("&amp;", "&").replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", t)


ROW8 = rf"((?:{NUMBER}\s+){{7}}{NUMBER})"


def not_out(html: str) -> bool:
    """A month CEA has not published: the page carries no all India row at all."""
    return not re.search(r"All\s+India\s+" + ROW8, page_text(html), re.I)


def parse_peak(html: str, link: str) -> tuple:
    text = page_text(html)
    h = re.search(r"Power\s+Supply\s+Position\s*-\s*Peak\s*-\s*([A-Za-z]+)\s*,\s*(\d{4})", text, re.I)
    if not h or not mon(h.group(1)):
        return [], "the report's month (Power Supply Position - Peak - <Month>,<year>) was not found"
    month = date(int(h.group(2)), mon(h.group(1)), 1)
    full = calendar.month_name[month.month]
    head = re.search(rf"/\s*{full}\s*,\s*{month.year}\s+.*?/\s*April\s*,\s*(\d{{4}})\s+to\s+{full}\s*,\s*{month.year}", text, re.I)
    if not head:
        return [], "the table's month headings do not match the report's month"
    m = re.search(r"/\s*All\s+India\s+" + ROW8, text, re.I)
    if not m:
        return [], "the all India row was not read whole"
    d, met, short, pct, yd, ymet, yshort, ypct = _nums(m.group(1))
    regions = [_nums(x) for x in re.findall(r"Region\s*\(##\)\s+" + ROW8, text, re.I)]
    checks = []
    for a, b, c, p, what in ((d, met, short, pct, "the month"), (yd, ymet, yshort, ypct, "April to date")):
        if abs(a - b - c) > 1:
            checks.append(f"peak demand - peak met = demand not met for {what} ({a:,.0f} - {b:,.0f} against {c:,.0f})")
        if a > 0 and abs(c / a * 100 - p) > 0.1:
            checks.append(f"the shortage % for {what} ({p}) against its figures")
    if yd < d or ymet < met:
        checks.append("April to date is below the month")
    if len(regions) != 5:
        checks.append(f"{len(regions)} of the 5 regions were read")
    elif not (max(r[0] for r in regions) <= d <= sum(r[0] for r in regions)) or not (max(r[1] for r in regions) <= met <= sum(r[1] for r in regions)):
        checks.append("all India does not lie between the largest region and the regions added up")
    if checks:
        return [], "the report does not add up: " + "; ".join(checks)
    status = "provisional" if re.search(r"\(Provisional\)", text, re.I) else "revised" if re.search(r"\(Revised\)", text, re.I) else "status not stated"
    line = m.group(0).strip().lstrip("/ ").strip()
    chk = (f"CEA's {status} figures; peak demand - peak met = demand not met (month and April to date); all India between the largest region "
           "and the regions added up")
    ev = _evidence(chk, None, line)
    pts = [Point("cea_peak_demand", month, d, link, None, ev), Point("cea_peak_met", month, met, link, None, ev),
           Point("cea_peak_not_met", month, short, link, None, ev), Point("cea_peak_demand_ytd", month, yd, link, None, ev),
           Point("cea_peak_met_ytd", month, ymet, link, None, ev)]
    return pts, None


