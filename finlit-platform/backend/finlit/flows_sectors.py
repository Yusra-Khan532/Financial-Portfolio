"""NSDL's fortnightly sector-wise FPI report: what foreign portfolio investors (FPIs, the "FIIs") bought and sold in each sector, per fortnight
(task #562, 6 Dec 2026; docs/FLOWS.md "FPI flows by sector").

Where it comes from
  NSDL FPI Monitor   https://www.fpi.nsdl.co.in/web/Reports/FPI_Fortnightly_Selection.aspx lists every fortnight; each one is a static page
                     StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_<Mon><dd><yyyy>.html (the name's month is spelt
                     three ways over the years: Nov, November, NOV). A report covers the 1st to the 15th or the 16th to the month's end: the net
                     investment of the fortnight and the holdings (AUC) at its end, in Rs crore and US$ million, by asset class, for the exchanges'
                     22 sectors (the same names NSE uses) plus Sovereign and Others.

What is read, and how it is checked
  The sector table's header is a grid of merged cells (period, currency, asset class, sub-class), so every column is named by the header cells
  above it and the columns are found by name: the fortnight's net investment in equity (Rs crore and US$ million), the equity holdings at its end,
  and the fortnight's net investment in all asset classes. A report is kept only when the sectors add up to NSDL's own total and Rs crore and
  US$ million give a believable rupee rate; otherwise it is recorded as failed, with the reason, and asked again next run. Nothing is estimated.

What is NOT published
  Domestic institutions (DIIs) are not reported by sector by any official source: NSDL's DII report is one market-wide figure a day, and AMFI's
  monthly mutual fund data is by scheme category, not sector. So the payload says so (`dii`), and the AI says so, rather than inventing a figure.

The job (worker refresh-fpi-sectors, job `fpi-sectors`, docs/JOBS.md) is gentle: one listing page and at most --max-reports fortnights a run (one page each; up to three addresses each only when the list is down),
newest first, two seconds apart, never a report already read; it stops starting requests at --max-minutes.
"""
from __future__ import annotations

import calendar
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import Response

from . import flows_sources as S
from .flows import IST, NSDL, Sources
from .store import dumps

log = logging.getLogger("finlit.flows_sectors")
router = APIRouter()

LIST_URL = f"{NSDL}/Reports/FPI_Fortnightly_Selection.aspx"
REPORT_DIR = f"{NSDL}/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/"
FLOOR = date(2022, 4, 15)          # the exchanges' 22-sector classification is used from April 2022; earlier reports group sectors differently
KEEP_DAYS = 400                    # about 13 months of fortnights (26 reports) are kept current
POSTING_DAYS = 12                  # NSDL posts a fortnight's report a few days after it ends; younger than this and not listed = not posted yet
PAUSE = 2.0                        # seconds before each request to NSDL
CACHE = "public, max-age=600, stale-while-revalidate=3600"
SOURCE = {"label": "NSDL FPI Monitor: fortnightly sector-wise FPI investment", "url": LIST_URL,
          "covers": "Net investment by foreign portfolio investors (FPIs) in each sector's shares in a fortnight, and their equity holdings at its end, "
                    "Rs crore and US$ million as NSDL prints them"}
DII_REASON = ("Domestic institutions (DIIs) are not reported by sector by any official source: NSDL's DII report is one market-wide figure a day, "
              "and AMFI's monthly mutual fund data is by scheme category, not by sector. So no DII figure by sector is shown, never estimated.")
CLASSIFICATION = ("NSDL groups FPI investment by the exchanges' 22 sectors (the same sector names NSE uses: Financial Services, Healthcare, "
                  "Capital Goods ...) plus Sovereign (government securities) and Others.")
_MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
_FILE = re.compile(r"FIIInv?e?stSector_([A-Za-z]+?)(\d{1,2})(\d{4})\.html?", re.I)
_RANGE = re.compile(r"([A-Za-z]{3,9})\.?\s*(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2}),?\s*(\d{4})", re.I)
_AS_ON = re.compile(r"as\s+on\s+([A-Za-z]{3,9})\.?\s*(\d{1,2}),?\s*(\d{4})", re.I)
_USD = re.compile(r"us\s?\$|\busd\b|\bmn\b|million", re.I)
_INR = re.compile(r"\binr\b|\brs\b|\brs\.|rupee|crore|\bcr\b", re.I)
_MF = re.compile(r"\bmf\b|mutual", re.I)
_TOTAL = re.compile(r"^(grand\s+)?total$", re.I)


# ------------------------------------------------------------------------------------------------ dates
def month_of(word: str) -> Optional[int]:
    return _MONTHS.get((word or "")[:3].lower())


def fortnight_of(end: date) -> Tuple[date, date]:
    """(start, end) of the fortnight that ends on `end` (the 15th, or the month's last day)."""
    return (end.replace(day=1), end) if end.day <= 15 else (end.replace(day=16), end)


def fortnight_ends(first: date, last: date) -> List[date]:
    """Every fortnight end (15th and month end) from `first` to `last`, newest first."""
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        for d in (date(y, m, 15), date(y, m, calendar.monthrange(y, m)[1])):
            if first <= d <= last:
                out.append(d)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return sorted(out, reverse=True)


def label(start: date, end: date) -> str:
    return f"{start.day}–{end.day} {end:%b %Y}"


# ------------------------------------------------------------------------------------------------ the list of fortnights
def parse_listing(page: str) -> Dict[date, str]:
    """{fortnight end: report address} from the fortnight selection page (its drop-down values carry the report file names)."""
    out: Dict[date, str] = {}
    for m in _FILE.finditer(page or ""):
        mo = month_of(m[1])
        try:
            d = date(int(m[3]), mo, int(m[2])) if mo else None
        except ValueError:
            d = None
        if d and d >= FLOOR and d not in out:
            out[d] = REPORT_DIR + m[0]
    return out


def candidate_urls(end: date) -> List[str]:
    """The report's address in the spellings NSDL has used (for when the list page does not answer)."""
    names = [f"{end:%b}{end.day:02d}{end.year}", f"{end:%B}{end.day:02d}{end.year}", f"{end:%b}".upper() + f"{end.day:02d}{end.year}"]
    return [f"{REPORT_DIR}FIIInvestSector_{n}.html" for n in dict.fromkeys(names)]


# ------------------------------------------------------------------------------------------------ the report page
class _Tables(HTMLParser):
    """Every table as rows of (text, colspan, rowspan) cells. Tolerant of the unclosed cells of pages exported from a spreadsheet."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: List[List[List[Tuple[str, int, int]]]] = []
        self._stack: List[List[List[Tuple[str, int, int]]]] = []
        self._cell: Optional[List] = None

    def _close_cell(self):
        if self._cell is not None and self._stack and self._stack[-1]:
            text, cs, rs = self._cell
            self._stack[-1][-1].append((re.sub(r"\s+", " ", "".join(text)).strip(), cs, rs))
        self._cell = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._close_cell()
            self._stack.append([])
        elif tag == "tr" and self._stack:
            self._close_cell()
            self._stack[-1].append([])
        elif tag in ("td", "th") and self._stack:
            self._close_cell()
            if not self._stack[-1]:
                self._stack[-1].append([])

            def span(k):
                try:
                    return max(1, min(100, int(str(a.get(k) or 1).strip())))
                except ValueError:
                    return 1
            self._cell = [[], span("colspan"), span("rowspan")]
        elif tag == "br" and self._cell is not None:
            self._cell[0].append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th", "tr"):
            self._close_cell()
        elif tag == "table" and self._stack:
            self._close_cell()
            self.tables.append(self._stack.pop())

    def handle_data(self, data):
        if self._cell is not None:
            self._cell[0].append(data)


def _grid(rows: List[List[Tuple[str, int, int]]]) -> List[List[str]]:
    """The table with merged cells spread over every row and column they cover."""
    grid: List[List[Optional[str]]] = []
    for r, row in enumerate(rows):
        while len(grid) <= r:
            grid.append([])
        c = 0
        for text, cs, rs in row:
            while c < len(grid[r]) and grid[r][c] is not None:
                c += 1
            for dr in range(rs):
                while len(grid) <= r + dr:
                    grid.append([])
                line = grid[r + dr]
                while len(line) < c + cs:
                    line.append(None)
                for dc in range(cs):
                    line[c + dc] = text
            c += cs
    return [[x or "" for x in line] for line in grid]


@dataclass
class SectorRow:
    sector: str
    equity_net_cr: Optional[float] = None
    equity_net_usd_mn: Optional[float] = None
    equity_auc_cr: Optional[float] = None
    total_net_cr: Optional[float] = None


@dataclass
class Report:
    start: date
    end: date
    rows: List[SectorRow] = field(default_factory=list)
    total: Optional[SectorRow] = None
    problems: List[str] = field(default_factory=list)


def _date_in(text: str, end_hint: date) -> Optional[Tuple[date, date]]:
    m = _RANGE.search(text)
    if m and month_of(m[1]):
        try:
            return date(int(m[4]), month_of(m[1]), int(m[2])), date(int(m[4]), month_of(m[1]), int(m[3]))
        except ValueError:
            return None
    return None


def _as_on(text: str) -> Optional[date]:
    m = _AS_ON.search(text)
    if m and month_of(m[1]):
        try:
            return date(int(m[3]), month_of(m[1]), int(m[2]))
        except ValueError:
            return None
    return None


def _is_label(t: str) -> bool:
    return bool(t) and S.num(t) is None and re.search(r"[A-Za-z]", t) is not None


def parse_report(page: str, end: date) -> Report:
    """The sectors of one fortnightly report, for the fortnight ending `end`. `problems` says why nothing could be read (layout, totals, rate).
    By the headings first; when the headings cannot be matched, by position in today's 50-cell layout, kept only if every check passes."""
    rep = _by_headings(page, end)
    if not rep.problems:
        return rep
    alt = _by_position(page, end)
    if not alt.problems:
        return alt
    rep.problems.append("read by position: " + "; ".join(alt.problems))
    return rep


# Today's layout, cell by cell (50 cells a row): Sr. No., the sector, then AUC in INR Cr. (12: Equity, Debt general limit, VRR, FAR, Hybrid, MF equity,
# debt, hybrid, solution oriented, others, AIF, Total), AUC in US$ Mn. (12), the fortnight's net investment in INR Cr. (12) and in US$ Mn. (12).
POS = {"auc_inr": 2, "auc_usd": 14, "net_inr": 26, "net_total_inr": 37, "net_usd": 38}
_KNOWN = {"sovereign", "others"}


def _known() -> set:
    if len(_KNOWN) == 2:
        from . import taxonomy
        _KNOWN.update(re.sub(r"[^a-z0-9]+", "", v["sector"].lower().replace("&", "and")) for v in taxonomy.tree()["by"]["industry"].values())
    return _KNOWN


def _by_position(page: str, end: date) -> Report:
    rep = Report(*fortnight_of(end))
    p = _Tables()
    try:
        p.feed(page or "")
        p.close()
    except Exception as exc:          # noqa: BLE001
        rep.problems.append(f"the page could not be read ({type(exc).__name__})")
        return rep
    rows = [r for t in p.tables for r in _grid(t) if len(r) == 50 and _is_label(r[1]) and sum(S.num(x) is not None for x in r[2:]) >= 10]
    known = _known()
    hits = sum(re.sub(r"[^a-z0-9]+", "", r[1].lower().replace("&", "and")) in known for r in rows)
    if hits < 15:
        rep.problems.append(f"no table of 50-cell sector rows was found ({hits} known sector names)")
        return rep
    text = re.sub(r"<[^>]+>", " ", page or "")
    seen = {d for d in (_as_on(m[0]) for m in _AS_ON.finditer(text)) if d} | {x[1] for x in (_date_in(m[0], end) for m in _RANGE.finditer(text)) if x}
    if end not in seen:
        rep.problems.append(f"the page does not show the date {end:%d %b %Y}")
        return rep
    num = S.num
    for r in rows:
        row = SectorRow(r[1].strip(), num(r[POS["net_inr"]]), num(r[POS["net_usd"]]), num(r[POS["auc_inr"]]), num(r[POS["net_total_inr"]]))
        if _TOTAL.match(row.sector):
            rep.total = row
            auc_usd = num(r[POS["auc_usd"]])
            if row.equity_auc_cr and auc_usd and not 50 <= row.equity_auc_cr * 10 / auc_usd <= 150:
                rep.problems.append("the holdings in Rs crore and US$ million give an impossible rupee rate, so this is not today's layout")
            break
        rep.rows.append(row)
    _check(rep)
    return rep


def _by_headings(page: str, end: date) -> Report:
    start = fortnight_of(end)[0]
    rep = Report(start, end)
    p = _Tables()
    try:
        p.feed(page or "")
        p.close()
    except Exception as exc:          # noqa: BLE001 - a broken page is a reason, never a crash
        rep.problems.append(f"the page could not be read ({type(exc).__name__})")
        return rep
    tables = [_grid(t) for t in p.tables if t]
    tables = [g for g in tables if any("net invest" in " ".join(r).lower() for r in g[:8])]
    if not tables:
        rep.problems.append("no sector table with a 'Net Investment' heading was found on the page")
        return rep
    g = max(tables, key=len)
    width = max(len(r) for r in g)
    g = [r + [""] * (width - len(r)) for r in g]
    # the first data row: a label (not a number) followed by at least three numbers
    first = next((i for i, r in enumerate(g) if sum(S.num(x) is not None for x in r) >= 3 and any(_is_label(x) for x in r[:3])), None)
    if first is None or first == 0:
        rep.problems.append("the sector rows were not found under the heading")
        return rep
    head = [" ".join(dict.fromkeys(g[r][c] for r in range(first) if g[r][c])) for c in range(width)]
    label_col = next((c for c in range(min(3, width)) if _is_label(g[first][c])), None)
    any_ccy = any(_USD.search(h) or _INR.search(h) for h in head)
    page_inr = bool(_INR.search(re.sub(r"<[^>]+>", " ", page or "")))

    def ccy(h: str) -> Optional[str]:
        if _USD.search(h):
            return "usd"
        if _INR.search(h):
            return "inr"
        return "inr" if (not any_ccy and page_inr) else None

    def leaf(h: str, *words) -> bool:
        low = h.lower()
        return all(w in low for w in words) and not _MF.search(h)

    def find(kind: str, what: str, cur: str) -> Optional[int]:
        """The column of `kind` (net/auc) for `what` (equity/total) in `cur`, for this fortnight (the latest period when there are two)."""
        cols = []
        for c, h in enumerate(head):
            low = h.lower()
            if c == label_col or ccy(h) != cur:
                continue
            if kind == "net" and "net invest" not in low:
                continue
            if kind == "auc" and not re.search(r"\bauc\b|assets? under custody", low):
                continue
            if what == "equity" and not leaf(h, "equity"):
                continue
            if what == "total" and not (low.rstrip().endswith("total") and not _MF.search(h)):
                continue
            span = _date_in(h, end) if kind == "net" else None
            on = _as_on(h) if kind == "auc" else None
            cols.append((span[1] if span else on, c, span))
        if not cols:
            return None
        dated = [x for x in cols if x[0] is not None]
        if dated:
            best = max(dated, key=lambda x: x[0])
            if best[0] != end:
                rep.problems.append(f"the {kind} column is dated {best[0]:%d %b %Y}, not the fortnight's end {end:%d %b %Y}")
            if kind == "net" and best[2] and best[2][0] != start:
                rep.problems.append(f"the net investment is for {best[2][0]:%d %b} to {best[2][1]:%d %b %Y}, not a fortnight from {start:%d %b}")
            return best[1]
        if kind == "net" and len({x[1] for x in cols}) > 1 and what == "equity":
            # two undated net columns in the same currency would be two periods: never pick one by guess
            rep.problems.append("the page has more than one undated net investment column for equity")
            return None
        return cols[0][1]

    eq_inr, eq_usd = find("net", "equity", "inr"), find("net", "equity", "usd")
    auc_inr, tot_inr = find("auc", "equity", "inr"), find("net", "total", "inr")
    if label_col is None or eq_inr is None:
        heads = "; ".join(dict.fromkeys(h for h in head if h))[:300]
        rep.problems.append("the column of net investment in equity in Rs crore was not found (headings seen: " + (heads or "none") + ")")
        return rep
    if rep.problems:
        return rep
    num = lambda r, c: S.num(r[c]) if c is not None else None     # noqa: E731
    for r in g[first:]:
        name = r[label_col].strip()
        if not _is_label(name):
            continue
        row = SectorRow(name, num(r, eq_inr), num(r, eq_usd), num(r, auc_inr), num(r, tot_inr))
        if _TOTAL.match(name):
            rep.total = row
            break
        if all(v is None for v in (row.equity_net_cr, row.equity_auc_cr, row.total_net_cr)):
            continue
        rep.rows.append(row)
    _check(rep)
    return rep


def _check(rep: Report) -> None:
    """The checks every read report passes: enough sectors, no sector twice, the sectors add up to NSDL's total, a believable rupee rate."""
    if len(rep.rows) < 10:
        rep.problems.append(f"only {len(rep.rows)} sector rows were read (NSDL lists about 24)")
        return
    names = [x.sector.lower() for x in rep.rows]
    if len(set(names)) != len(names):
        rep.problems.append("a sector is listed twice")
    if rep.total and rep.total.equity_net_cr is not None:
        got = sum(x.equity_net_cr or 0.0 for x in rep.rows)
        tol = len(rep.rows) * 1.0 + abs(rep.total.equity_net_cr) * 0.005
        if abs(got - rep.total.equity_net_cr) > tol:
            rep.problems.append(f"the sectors add up to Rs {got:,.0f} crore, NSDL's total is Rs {rep.total.equity_net_cr:,.0f} crore")
    else:
        rep.problems.append("NSDL's total row was not found, so the sectors could not be checked against it")
    t = rep.total
    if t and t.equity_net_cr and t.equity_net_usd_mn and abs(t.equity_net_cr) >= 50:
        rate = t.equity_net_cr * 10 / t.equity_net_usd_mn
        if not 50 <= rate <= 150:
            rep.problems.append(f"Rs crore and US$ million give a rupee rate of {rate:.1f}, so the columns were misread")


# ------------------------------------------------------------------------------------------------ storage
async def stored(conn) -> Dict[date, dict]:
    return {r["fortnight_end"]: dict(r) for r in await conn.fetch("SELECT * FROM fpi_sector_reports")}


async def save_report(conn, rep: Report, url: str) -> None:
    async with conn.transaction():
        await conn.execute(
            "INSERT INTO fpi_sector_reports (fortnight_end, fortnight_start, status, reason, url, sectors, checked_at) VALUES ($1, $2, 'ok', NULL, $3, $4, now()) "
            "ON CONFLICT (fortnight_end) DO UPDATE SET fortnight_start = EXCLUDED.fortnight_start, status = 'ok', reason = NULL, url = EXCLUDED.url, "
            "sectors = EXCLUDED.sectors, checked_at = now()", rep.end, rep.start, url, len(rep.rows))
        await conn.execute("DELETE FROM fpi_sector_flows WHERE fortnight_end = $1", rep.end)
        rows = [*rep.rows, *([rep.total] if rep.total else [])]
        await conn.executemany(
            "INSERT INTO fpi_sector_flows (fortnight_end, pos, sector, equity_net_cr, equity_net_usd_mn, equity_auc_cr, total_net_cr, is_total) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8)",
            [(rep.end, i, x.sector, x.equity_net_cr, x.equity_net_usd_mn, x.equity_auc_cr, x.total_net_cr, x is rep.total) for i, x in enumerate(rows)])


async def save_miss(conn, end: date, status: str, reason: str, url: Optional[str]) -> None:
    """A fortnight not read (missing or failed), with its reason. A report already read is never replaced by a miss."""
    await conn.execute(
        "INSERT INTO fpi_sector_reports (fortnight_end, fortnight_start, status, reason, url, checked_at) VALUES ($1, $2, $3, $4, $5, now()) "
        "ON CONFLICT (fortnight_end) DO UPDATE SET status = EXCLUDED.status, reason = EXCLUDED.reason, url = COALESCE(EXCLUDED.url, fpi_sector_reports.url), "
        "checked_at = now() WHERE fpi_sector_reports.status <> 'ok'", end, fortnight_of(end)[0], status, reason[:500], url)


# ------------------------------------------------------------------------------------------------ the job
def wanted(today: date) -> List[date]:
    """The fortnights kept current: about 13 months back (not before the 22-sector classification), up to the last one that has ended."""
    return fortnight_ends(max(FLOOR, today - timedelta(days=KEEP_DAYS)), today - timedelta(days=1))


async def refresh(store, transport: Optional[httpx.AsyncBaseTransport] = None, today: Optional[date] = None, max_reports: int = 8,
                  max_minutes: float = 4.0, pause: float = PAUSE) -> dict:
    """Read the fortnights not yet read, newest first: at most `max_reports` report pages a run, none after `max_minutes`."""
    today = today or datetime.now(IST).date()
    started = time.monotonic()
    src = Sources(transport, relay=None)
    src.web.timeout = httpx.Timeout(25.0)     # a page that hangs costs at most about 90 s with the retries, inside the job's limit
    out = {"listed": 0, "read": [], "missing": [], "failed": [], "notReached": 0, "listing": "ok"}
    try:
        try:
            listing = parse_listing(await src.get(LIST_URL, pause=pause) or "")
            if not listing:
                raise RuntimeError("the page listed no fortnightly report")
        except Exception as exc:          # noqa: BLE001 - the list failing: each report is tried at its usual addresses instead
            listing, out["listing"] = {}, f"failed: {str(exc)[:160]}"
        out["listed"] = len(listing)
        async with store.pool.acquire() as conn:
            have = await stored(conn)
            todo = [e for e in wanted(today) if (have.get(e) or {}).get("status") != "ok"]
            pages = 0                     # fortnights asked this run (a fortnight asked at its usual addresses, when the list is down, counts once)
            for end in todo:
                young = (today - end).days <= POSTING_DAYS
                if listing and end not in listing:
                    why = (f"NSDL had not posted the report for {label(*fortnight_of(end))} yet when FinLit checked on {today:%d %b %Y} "
                           "(it usually posts a fortnight's report a few days after it ends)") if young else \
                          f"NSDL's fortnightly list does not include {label(*fortnight_of(end))} (checked {today:%d %b %Y})"
                    await save_miss(conn, end, "missing", why, None)
                    out["missing"].append(end.isoformat())
                    continue
                if pages >= max_reports or time.monotonic() - started > max_minutes * 60:
                    out["notReached"] += 1
                    continue
                urls = [listing[end]] if end in listing else candidate_urls(end)
                page, url, err = None, None, None
                pages += 1
                for u in urls:
                    try:
                        page = await src.get(u, ok404=True, pause=pause)
                    except Exception as exc:          # noqa: BLE001
                        err = str(exc)[:200]
                        page = None
                    if page:
                        url = u
                        break
                if not page:
                    if err:
                        await save_miss(conn, end, "failed", f"NSDL did not answer for {label(*fortnight_of(end))}: {err}", urls[0])
                        out["failed"].append(end.isoformat())
                    else:
                        why = (f"NSDL had not posted the report for {label(*fortnight_of(end))} yet when FinLit checked on {today:%d %b %Y}" if young
                               else f"NSDL has no report page for {label(*fortnight_of(end))} at its usual addresses (checked {today:%d %b %Y})")
                        await save_miss(conn, end, "missing", why, None)
                        out["missing"].append(end.isoformat())
                    continue
                rep = parse_report(page, end)
                if rep.problems:
                    log.warning("fpi sector report %s not read: %s", end, "; ".join(rep.problems))
                    await save_miss(conn, end, "failed", f"The report for {label(rep.start, rep.end)} was not read: " + "; ".join(rep.problems), url)
                    out["failed"].append(end.isoformat())
                    continue
                await save_report(conn, rep, url)
                out["read"].append(end.isoformat())
    finally:
        await src.aclose()
    bad = out["failed"] or out["listing"] != "ok"
    out["status"] = "failed" if (out["failed"] and not out["read"] and out["listing"] != "ok") else "partial" if bad else "ok"
    out["calls"], out["seconds"] = src.calls, round(time.monotonic() - started, 1)
    return out


# ------------------------------------------------------------------------------------------------ the payload
def _r(v: Optional[float], n: int = 2) -> Optional[float]:
    return None if v is None else round(v + 0.0, n)


async def build(store, today: Optional[date] = None) -> dict:
    today = today or datetime.now(IST).date()
    async with store.pool.acquire() as conn:
        reps = await conn.fetch("SELECT * FROM fpi_sector_reports ORDER BY fortnight_end DESC")
        rows = await conn.fetch("SELECT * FROM fpi_sector_flows ORDER BY fortnight_end DESC, pos")
    by: Dict[date, List[dict]] = {}
    for r in rows:
        by.setdefault(r["fortnight_end"], []).append(dict(r))
    seen = {r["fortnight_end"] for r in reps}
    fortnights = []
    for r in reps:
        s, e = r["fortnight_start"], r["fortnight_end"]
        f = {"start": s.isoformat(), "end": e.isoformat(), "label": label(s, e), "status": r["status"], "url": r["url"],
             "checkedAt": r["checked_at"].astimezone(timezone.utc).isoformat(timespec="seconds") if r["checked_at"] else None}
        if r["status"] == "ok":
            secs = by.get(e, [])
            f["sectors"] = [{"sector": x["sector"], "equityNetCr": _r(x["equity_net_cr"]), "equityNetUsdMn": _r(x["equity_net_usd_mn"]),
                             "equityHoldingsCr": _r(x["equity_auc_cr"], 0), "allAssetsNetCr": _r(x["total_net_cr"])} for x in secs if not x["is_total"]]
            tot = next((x for x in secs if x["is_total"]), None)
            f["total"] = {"equityNetCr": _r(tot["equity_net_cr"]), "equityNetUsdMn": _r(tot["equity_net_usd_mn"]), "equityHoldingsCr": _r(tot["equity_auc_cr"], 0),
                          "allAssetsNetCr": _r(tot["total_net_cr"])} if tot else None
        else:
            f["reason"] = r["reason"]
        fortnights.append(f)
    for e in wanted(today):          # a fortnight the job has not looked at yet still shows, with its reason
        if e not in seen:
            s = fortnight_of(e)[0]
            fortnights.append({"start": s.isoformat(), "end": e.isoformat(), "label": label(s, e), "status": "missing", "url": None, "checkedAt": None,
                               "reason": f"Not read yet: the nightly NSDL job reads about eight fortnights a run, newest first, and has not reached {label(s, e)}."})
    fortnights.sort(key=lambda f: f["end"], reverse=True)
    ok = [f for f in fortnights if f["status"] == "ok"]
    return {"source": SOURCE, "classification": CLASSIFICATION, "today": today.isoformat(),
            "coverage": {"from": ok[-1]["start"] if ok else None, "to": ok[0]["end"] if ok else None, "reports": len(ok),
                         "missing": sum(f["status"] != "ok" for f in fortnights)},
            "fortnights": fortnights,
            "dii": {"available": False, "reason": DII_REASON},
            "notes": ["equityNetCr: what FPIs bought minus what they sold of the sector's shares in the fortnight (all routes: exchange and primary market), Rs crore as NSDL prints it. "
                      "equityHoldingsCr: the market value of FPIs' equity holdings in the sector at the fortnight's end (NSDL's AUC). "
                      "NSDL's figures follow the settlement and reporting dates of custodians, so they can differ a little from the exchanges' daily figures."],
            "disclaimer": "Figures are reproduced from NSDL in Rs crore and US$ million. A fortnight NSDL has not posted, or that could not be read, is shown with its reason, "
                          "never estimated. Information only, not investment advice."}


@router.get("/api/flows/sectors")
async def flows_by_sector(request: Request):
    """NSDL's fortnightly FPI flows by sector (open to every plan, like /api/flows), newest fortnight first, with each missing one's reason."""
    payload = await build(request.app.state.store)
    return Response(content=dumps(payload), media_type="application/json", headers={"Cache-Control": CACHE})
