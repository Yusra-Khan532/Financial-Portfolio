"""The official world series, shared by the Trading Lab and the public pages (Global Desk Part 1, docs/WORLD.md; moved here from lab/global_cues.py
on 7 Dec 2026 so both read one set of fetchers and parsers).

Each daily series comes from its official publisher's own free, key-less file (US government publications, public domain; the New York Fed's
reference rates under its terms of use, with the notice it asks for), FRED's public download only as the fallback for a series whose publisher did
not answer (docs/TRADING-LAB.md, "Global cues"):
  US 10-year and 2-year Treasury yields: the Federal Reserve Board's H.15 data download (federalreserve.gov), the US Treasury's own yearly par
    yield curve file (home.treasury.gov) only when the Board did not give them;
  the effective Fed funds rate (EFFR): the New York Fed's markets API (markets.newyorkfed.org);
  the broad US dollar index and EUR, JPY and CNY against the dollar: the Federal Reserve Board's H.10 data download (federalreserve.gov);
  WTI and Brent crude spot prices: the U.S. EIA's daily history pages (eia.gov/dnav/pet/hist).

`refresh` saves them in macro_points under the keys they always had ("glob.<FRED id>", the same series whichever publisher answered) and names
the source of each latest download in macro_meta "glob.sources" (its publisher, the page a reader can check, and since Part 1 the register id of
the source, `sourceId`, and when it was fetched, `fetchedAt`). Two jobs call it: `global-cues` (the Lab's) and `world-markets` (the world data
store, world/markets.py), which asks only for the series not fetched in the last few hours. Every source here is a row of the register
(world_sources, REGISTER below). Facts only; nothing is ever filled in or guessed.
"""
from __future__ import annotations

import asyncio
import csv
import io
import logging
import math
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

import httpx

log = logging.getLogger("finlit.world.series")

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FRED_PAGE = "https://fred.stlouisfed.org/series/"
H15, H10, EIA = "Federal Reserve (H.15)", "Federal Reserve (H.10)", "U.S. EIA"     # the original publisher as FRED names it
# key -> (FRED id, label, unit, group, what, original publisher as FRED names it). Every id was checked on FRED for a copyright note: none has one.
FRED: dict[str, tuple[str, str, str, str, str, str]] = {
    "us10y": ("DGS10", "US 10-year Treasury yield", "%", "rates", "The yield on US government bonds due in 10 years; the main US long-term rate.", H15),
    "us2y": ("DGS2", "US 2-year Treasury yield", "%", "rates", "The yield on US government bonds due in 2 years; it follows expectations for the Fed's rate.", H15),
    "fedfunds": ("DFF", "Fed funds rate (effective)", "%", "rates", "The overnight rate US banks lend to each other at; the Federal Reserve's policy rate in practice.", H15),
    "dxy": ("DTWEXBGS", "US dollar index (broad)", "index", "fx", "The dollar against the currencies of the United States' main trading partners (Federal Reserve's broad index, Jan 2006 = 100).", H10),
    "eurusd": ("DEXUSEU", "Euro", "US$ per €", "fx", "US dollars for one euro (noon buying rate in New York).", H10),
    "usdjpy": ("DEXJPUS", "Japanese yen", "¥ per US$", "fx", "Yen for one US dollar (noon buying rate in New York).", H10),
    "usdcny": ("DEXCHUS", "Chinese yuan", "¥ per US$", "fx", "Yuan for one US dollar (noon buying rate in New York).", H10),
    "wti": ("DCOILWTICO", "WTI crude", "US$/bbl", "oil", "US crude oil, West Texas Intermediate, spot price at Cushing, Oklahoma, US dollars a barrel.", EIA),
    "brent": ("DCOILBRENTEU", "Brent crude", "US$/bbl", "oil", "Europe Brent crude, spot price, US dollars a barrel: the benchmark for most of India's oil imports.", EIA),
}

# ---- the official publishers (all free and key-less; checked from a cloud machine on 28 Nov 2026: each answered in under a second)
# The product/version form (RFC 9110 10.1.5). FRED drops a request whose User-Agent has none ("FinLit (finlitventures.com) market data" got no
# answer, from the server or a cloud machine, 7 Dec 2026), while every publisher here answers this one; tests/test_world_user_agent.py keeps it so.
UA = "FinLit/1.0 (+https://finlitventures.com; market data)"
# The same name with the site's address written without its scheme, for the one host whose firewall drops a User-Agent that carries a web address:
# NSE IX (GIFT Nifty, Part 7) closed the connection on this UA and answered "FinLit/1.0 (finlitventures.com; market data)" at once (7 Dec 2026),
# while FRED does the opposite. Still FinLit's product/version name, never a browser's.
UA_PLAIN = UA.replace("+https://", "")
REQUEST_S = 15.0        # one request, connect to last byte; a publisher that does not answer in time is not asked again this run
DEADLINE_MIN = 2.0      # the whole run (worker --max-minutes; the job's limit is 5 minutes, tests/test_jobs_limits.py wants 3 of room)
# The US Treasury's par yield curve, one CSV a year. Since early Dec 2026 its old download (daily-treasury-rates.csv/<year>/all?type=
# daily_treasury_yield_curve) and its XML feed (pages/xml?data=daily_treasury_yield_curve) answer HTTP 404, and its TextView page fills its
# table with JavaScript from these yearly files (listed in its public manifest, /api/rates/manifest.json; checked 3 Dec 2026). Same columns
# as before ("Date","1 Mo",...,"2 Yr",...,"10 Yr"); the same numbers as H.15 on every day both have (296 days checked on 3 Dec 2026).
TSY_CSV = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
TSY_PAGE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value={year}"
NYFED_EFFR = "https://markets.newyorkfed.org/api/rates/unsecured/effr/search.json"
NYFED_PAGE = "https://www.newyorkfed.org/markets/reference-rates/effr"
# The New York Fed's terms of use ask for this notice wherever its reference rate data is shown (newyorkfed.org/privacy/termsofuse, "Reference Rates").
NYFED_NOTICE = ("The Effective Federal Funds Rate (EFFR) is subject to the Terms of Use posted at newyorkfed.org. The New York Fed is not responsible "
                "for publication of the EFFR by FinLit, does not sanction or endorse any particular republication, and has no liability for your use.")
FRB_DDP = "https://www.federalreserve.gov/datadownload/Output.aspx"
FRB_PAGES = {"H10": "https://www.federalreserve.gov/releases/h10/current/", "H15": "https://www.federalreserve.gov/releases/h15/"}
# The Board's preformatted packages: name -> (release, package id), from the Data Download Program's "Choose a package" page of each release
# (H.10 on 28 Nov 2026: "Daily Indexes", "Daily rates"; H.15 on 3 Dec 2026: "Treasury Constant Maturities", the daily package, business days).
# The Board says on both pages (notice of 12 Nov 2026) that it removes the preformatted packages on 31 Mar 2027 and the Data Download pages on
# 1 Jul 2027; from then the yields come from the Treasury's file and the H.10 series from FRED (the fallbacks below) until a new Board file is
# wired in.
FRB_PACKAGES: dict[str, tuple[str, str]] = {"h10_indexes": ("H10", "122e3bcb627e8e53f1bf72a1a09cfb81"),
                                            "h10_rates": ("H10", "60f32914ab61dfab590e0e470153e3ae"),
                                            "h15_tcm": ("H15", "bf17364827e38702b42a58cf8eaa3f78")}
# A date range the Board has not been asked for lately comes back as an empty page (200, text/html, 0 bytes) for a few seconds while its file
# is built, then as the CSV (seen 28 Nov 2026: empty, empty, then the file 7 s after the first ask; H.15 on 3 Dec 2026 the same). Asked again
# up to FRB_TRIES times.
FRB_TRIES, FRB_RETRY_S = 8, 3.0
EIA_HIST = "https://www.eia.gov/dnav/pet/hist/{code}d.htm"
# key -> (publisher, the publisher's own column or series name, the request it comes in)
OWN: dict[str, tuple[str, str, str]] = {
    "us10y": ("frb_h15", "RIFLGFCY10_N.B", "h15_tcm"), "us2y": ("frb_h15", "RIFLGFCY02_N.B", "h15_tcm"),
    "fedfunds": ("nyfed", "EFFR", "effr"),
    "dxy": ("frb_h10", "JRXWTFB_N.B", "h10_indexes"), "eurusd": ("frb_h10", "RXI$US_N.B.EU", "h10_rates"),
    "usdjpy": ("frb_h10", "RXI_N.B.JA", "h10_rates"), "usdcny": ("frb_h10", "RXI_N.B.CH", "h10_rates"),
    "wti": ("eia", "RWTC", "RWTC"), "brent": ("eia", "RBRTE", "RBRTE"),
}
# A second official publisher for a series, asked only when the first did not give it (then FRED, last): the Treasury publishes the same yields.
BACKUP: dict[str, tuple[str, str, str]] = {"us10y": ("treasury", "10 Yr", "par yield curve"), "us2y": ("treasury", "2 Yr", "par yield curve")}
PUBLISHER = {"frb_h15": "Federal Reserve Board (H.15)", "frb_h10": "Federal Reserve Board (H.10)", "treasury": "U.S. Treasury (daily par yield curve)",
             "nyfed": "Federal Reserve Bank of New York (EFFR)", "eia": "U.S. EIA", "fred": "FRED"}
SOURCES_META = "glob.sources"
SERIES = {k: "glob." + v[0].lower() for k, v in FRED.items()}   # "glob." not "g_": an underscore is a LIKE wildcard
# How each publisher above is named in the register (world/register_data.py): every stored point can be traced to its register row.
REGISTER = {"frb_h15": "fed-h15", "frb_h10": "fed-h10", "treasury": "treasury-yield-curve", "nyfed": "nyfed-effr", "eia": "eia-spot-hist",
            "fred": "fred-csv"}


def parse_csv(text: str) -> dict[date, float]:
    """FRED's csv (observation_date,ID): a blank day is '.' or empty, skipped and never filled in."""
    pts: dict[date, float] = {}
    for line in text.splitlines()[1:]:
        d, _, v = line.partition(",")
        try:
            pts[date.fromisoformat(d.strip())] = round(float(v), 4)
        except ValueError:
            continue
    return pts


def _num(v: str) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return round(x, 4) if math.isfinite(x) else None


def parse_treasury(text: str) -> dict[str, dict[date, float]]:
    """The Treasury's daily par yield curve CSV (Date,"1 Mo",...,"2 Yr",...,"10 Yr",...; dates MM/DD/YYYY, newest first) as {column: points}.
    A blank cell is a day the Treasury did not publish that maturity: skipped, never filled in. The columns are read by their names, since the
    Treasury adds maturities now and then (1.5 Month in 2025)."""
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or rows[0][:1] != ["Date"]:
        return {}
    cols = [c.strip() for c in rows[0]]
    out: dict[str, dict[date, float]] = {c: {} for c in cols[1:]}
    for row in rows[1:]:
        try:
            mm, dd, yy = row[0].strip().split("/")
            d = date(int(yy), int(mm), int(dd))
        except (ValueError, IndexError):
            continue
        for c, v in zip(cols[1:], row[1:]):
            x = _num(v)
            if x is not None:
                out[c][d] = x
    return out


def parse_nyfed(body: Any) -> dict[date, float]:
    """The New York Fed's /api/rates/unsecured/effr answer ({"refRates": [{"effectiveDate", "type": "EFFR", "percentRate"}, ...]}): one rate a
    business day (it publishes none for weekends and US holidays, so none is stored for them)."""
    pts: dict[date, float] = {}
    for r in (body or {}).get("refRates") or [] if isinstance(body, dict) else []:
        if not isinstance(r, dict) or r.get("type") != "EFFR":
            continue
        try:
            d = date.fromisoformat(str(r.get("effectiveDate")))
        except ValueError:
            continue
        x = _num(r.get("percentRate"))
        if x is not None:
            pts[d] = x
    return pts


def parse_frb(text: str) -> dict[str, dict[date, float]]:
    """A Federal Reserve Board Data Download CSV (a few label rows, then "Time Period" and the series names, then one row a day) as
    {series name: points}. "ND" (no data: a holiday) is skipped, never filled in."""
    rows = list(csv.reader(io.StringIO(text)))
    head = next((i for i, r in enumerate(rows) if r[:1] == ["Time Period"]), None)
    if head is None:
        return {}
    names = [c.strip() for c in rows[head][1:]]
    out: dict[str, dict[date, float]] = {n: {} for n in names}
    for row in rows[head + 1:]:
        try:
            d = date.fromisoformat(row[0].strip())
        except (ValueError, IndexError):
            continue
        for n, v in zip(names, row[1:]):
            x = _num(v)
            if x is not None:
                out[n][d] = x
    return out


_EIA_ROW = re.compile(r"<td class='B6'>(?:&nbsp;)*\s*(\d{4}) ([A-Z][a-z]{2})-\s?(\d{1,2}) to [^<]*</td>(.*?)</tr>", re.DOTALL)
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_EIA_CELL = re.compile(r"<td class='B3'>([^<]*)</td>")
_EIA_RELEASE = re.compile(r"Release Date:\s*(\d{1,2})/(\d{1,2})/(\d{4})")


def parse_eia(text: str) -> tuple[dict[date, float], date | None]:
    """An EIA daily spot price history page (eia.gov/dnav/pet/hist/<code>d.htm): one row a week, "2026 Nov-23 to Nov-27" then the Monday to
    Friday prices; a blank cell is a day with no price (a holiday), skipped. The week's year is its Monday's ("2025 Dec-29 to Jan- 2" runs into
    January 2026). Also the page's own release date, which EIA asks to be named with the data."""
    pts: dict[date, float] = {}
    for m in _EIA_ROW.finditer(text):
        try:
            monday = date(int(m.group(1)), _MONTHS.index(m.group(2)) + 1, int(m.group(3)))
        except ValueError:
            continue
        for i, v in enumerate(_EIA_CELL.findall(m.group(4))[:5]):
            x = _num(v.strip())
            if x is not None:
                pts[monday + timedelta(days=i)] = x
    r = _EIA_RELEASE.search(text)
    released = None
    if r:
        try:
            released = date(int(r.group(3)), int(r.group(1)), int(r.group(2)))
        except ValueError:
            released = None
    return pts, released


class Unanswered(Exception):
    """The publisher did not answer (time-out, no connection): the rest of its series are not asked this run."""


class BadAnswer(Exception):
    """The publisher answered, but not with the file expected (an HTTP error, a page instead of data): only that request's series fail."""


class Deadline(Unanswered):
    """The run's own deadline was reached: nothing more is asked, what came is saved."""


class _Clock:
    def __init__(self, seconds: float, request_s: float):
        self.end, self.request_s = time.monotonic() + seconds, request_s

    def left(self) -> float:
        return self.end - time.monotonic()


async def _get(client: httpx.AsyncClient, clock: _Clock, url: str, params: dict | None = None) -> httpx.Response:
    left = clock.left()
    if left < 1:
        raise Deadline("not asked: the run's deadline was reached")
    wait = min(clock.request_s, left)
    try:
        r = await asyncio.wait_for(client.get(url, params=params), timeout=wait)
    except (asyncio.TimeoutError, httpx.TimeoutException):
        raise Unanswered(f"no answer within {wait:.0f} s" if wait >= 1 else f"no answer within {wait:.1f} s") from None
    except httpx.HTTPError as e:
        raise Unanswered(f"no connection ({type(e).__name__})") from None
    if r.status_code != 200:
        raise BadAnswer(f"answered HTTP {r.status_code}")
    return r


Points = dict[date, float]
Request_ = tuple[list[str], Any]      # (the series one request brings, an async function returning {key: points})


async def _run_source(name: str, requests: list[Request_]) -> tuple[dict[str, Points], dict[str, str]]:
    """One publisher's requests, one after another. Once it does not answer, its remaining requests are not sent (each would only wait out its
    own time-out). Returns what came, and a plain reason for each series that did not come in full."""
    got: dict[str, Points] = {}
    why: dict[str, str] = {}
    down: str | None = None
    for keys, fetch in requests:
        if down:
            for k in keys:
                why.setdefault(k, f"{name}: {down}")
            continue
        try:
            res = await fetch()
        except Unanswered as e:
            down = str(e) if isinstance(e, Deadline) else f"not asked, it did not answer an earlier request ({e})"
            for k in keys:
                why.setdefault(k, f"{name}: {e}")
            continue
        except BadAnswer as e:
            for k in keys:
                why.setdefault(k, f"{name}: {e}")
            continue
        for k in keys:
            pts = res.get(k) or {}
            if pts:
                got.setdefault(k, {}).update(pts)
            else:
                why.setdefault(k, f"{name}: no values in its answer for the days asked")
    return got, why


def _within(pts: Points, start: date, today: date) -> Points:
    return {d: v for d, v in pts.items() if start <= d <= today}


def _publisher_requests(client: httpx.AsyncClient, clock: _Clock, starts: dict[str, date], today: date, released: dict[str, date],
                        table: dict[str, tuple[str, str, str]] | None = None, only: set[str] | None = None) -> dict[str, list[Request_]]:
    """Every publisher's requests for the series `table` (OWN, or BACKUP for the second round) gives it, newest first (so a run cut short
    still has the latest days); `only`: just these series."""
    table = OWN if table is None else table
    mine = {k: v for k, v in table.items() if only is None or k in only}
    out: dict[str, list[Request_]] = {}

    tsy = [k for k, (p, *_r) in mine.items() if p == "treasury"]
    if tsy:
        start = min(starts[k] for k in tsy)
        for year in range(today.year, start.year - 1, -1):
            async def fetch(year=year):
                r = await _get(client, clock, TSY_CSV.format(year=year))
                cols = parse_treasury(r.text)
                if not cols:
                    raise BadAnswer("answered, but not with the yield curve CSV")
                return {k: _within(cols.get(mine[k][1], {}), starts[k], today) for k in tsy}
            out.setdefault("treasury", []).append((tsy, fetch))

    if "fedfunds" in mine:
        async def effr():
            r = await _get(client, clock, NYFED_EFFR, {"startDate": starts["fedfunds"].isoformat(), "endDate": today.isoformat()})
            try:
                body = r.json()
            except ValueError:
                raise BadAnswer("answered, but not with JSON") from None
            return {"fedfunds": _within(parse_nyfed(body), starts["fedfunds"], today)}
        out["nyfed"] = [(["fedfunds"], effr)]

    for package, (release, _id) in FRB_PACKAGES.items():
        keys = [k for k, (p, _c, req) in mine.items() if p.startswith("frb_") and req == package]
        if not keys:
            continue
        first = min(starts[k] for k in keys)

        async def fetch(package=package, release=release, keys=keys, first=first):
            for attempt in range(FRB_TRIES):     # a new date range comes back as an empty page while the Board builds the file (28 Nov 2026)
                r = await _get(client, clock, frb_url(package, first, today))
                if r.text.strip() or attempt == FRB_TRIES - 1:
                    break
                await asyncio.sleep(max(0.0, min(FRB_RETRY_S, clock.left() - 1)))
            if not r.text.strip():
                raise BadAnswer(f"answered with an empty file {FRB_TRIES} times")
            cols = parse_frb(r.text)
            if not cols:
                raise BadAnswer(f"answered, but not with the {release[0]}.{release[1:]} CSV")
            return {k: _within(cols.get(mine[k][1], {}), starts[k], today) for k in keys}
        out.setdefault("frb_" + release.lower(), []).append((keys, fetch))

    for key in [k for k in ("brent", "wti") if k in mine]:
        async def fetch(key=key):
            r = await _get(client, clock, EIA_HIST.format(code=mine[key][1]))
            pts, rel = parse_eia(r.text)
            if not pts:
                raise BadAnswer("answered, but not with the spot price table")
            if rel:
                released[key] = rel
            return {key: _within(pts, starts[key], today)}
        out.setdefault("eia", []).append(([key], fetch))
    return out


def frb_url(package: str, first: date, last: date) -> str:
    """The Board's package URL (its release and package id from FRB_PACKAGES), written out by hand: its server needs the dates' slashes as
    they are (an encoded %2F gives an empty file)."""
    release, series = FRB_PACKAGES[package]
    return (f"{FRB_DDP}?rel={release}&series={series}&lastobs=&from={first.strftime('%m/%d/%Y')}&to={last.strftime('%m/%d/%Y')}"
            "&filetype=csv&label=include&layout=seriescolumn&type=package")


def _fred_requests(client: httpx.AsyncClient, clock: _Clock, keys: list[str], starts: dict[str, date], today: date) -> list[Request_]:
    reqs: list[Request_] = []
    for key in keys:
        async def fetch(key=key):
            r = await _get(client, clock, FRED_CSV, {"id": FRED[key][0], "cosd": starts[key].isoformat()})
            return {key: _within(parse_csv(r.text), starts[key], today)}
        reqs.append(([key], fetch))
    return reqs


def _source_of(key: str, via: str, year: int, released: date | None = None) -> dict:
    """What the page names as the series' source: its publisher and the page a reader can check, or FRED's copy of the same series."""
    if via == "fred":
        return {"source": f"{FRED[key][5]} via FRED", "sourceUrl": FRED_PAGE + FRED[key][0], "via": "fred", "sourceId": REGISTER["fred"]}
    url = {"treasury": TSY_PAGE.format(year=year), "nyfed": NYFED_PAGE, "frb_h10": FRB_PAGES["H10"], "frb_h15": FRB_PAGES["H15"],
           "eia": EIA_HIST.format(code=OWN[key][1])}[via]
    label = PUBLISHER[via] + (f", release of {released.day} {released.strftime('%b %Y')}" if released else "")
    return {"source": label, "sourceUrl": url, "via": via, "sourceId": REGISTER[via]}


async def _round(plan: dict[str, list[Request_]], today: date, released: dict[str, date], pts: dict[str, Points], src: dict[str, dict],
                 why: dict[str, str], partial: dict[str, str]) -> None:
    """One round of publishers, all at once (each one's own requests one after another). A series that comes is taken with its source (and
    the reason an earlier round did not give it); one that does not keeps every reason so far."""
    names = list(plan)
    results = await asyncio.gather(*(_run_source(PUBLISHER[n], plan[n]) for n in names))
    for n, (got, reasons) in zip(names, results):
        for k, p in got.items():
            pts[k], src[k] = p, _source_of(k, n, today.year, released.get(k))
            if k in why:
                src[k]["fallbackBecause"] = why.pop(k)
            if k in reasons:
                partial[k] = reasons[k]
        for k, r in reasons.items():
            if k not in got:
                why[k] = "; ".join(x for x in (why.get(k), r) if x)


async def collect(client: httpx.AsyncClient, starts: dict[str, date], today: date, max_minutes: float = DEADLINE_MIN,
                  request_s: float = REQUEST_S, keys: Iterable[str] | None = None) -> tuple[dict[str, Points], dict[str, dict], dict[str, str], dict[str, str]]:
    """Ask every publisher at once, then the second publisher (BACKUP) for each series its first did not give, then FRED for what is still
    missing. Returns (points by series, source by series, failure reason by series, a note by series that came only in part). Nothing is
    filled in. `keys`: only these series (default: every one)."""
    clock = _Clock(max_minutes * 60, request_s)
    released: dict[str, date] = {}
    pts: dict[str, Points] = {}
    src: dict[str, dict] = {}
    why: dict[str, str] = {}
    partial: dict[str, str] = {}
    want = set(FRED) if keys is None else set(keys) & set(FRED)
    await _round(_publisher_requests(client, clock, starts, today, released, only=None if keys is None else want), today, released, pts, src, why,
                 partial)
    second = {k for k in BACKUP if k not in pts and k in want}
    if second:
        await _round(_publisher_requests(client, clock, starts, today, released, BACKUP, second), today, released, pts, src, why, partial)
    left = [k for k in FRED if k not in pts and k in want]
    if left:
        await _round({"fred": _fred_requests(client, clock, left, starts, today)}, today, released, pts, src, why, partial)
    return pts, src, why, partial


async def refresh(store, client: httpx.AsyncClient | None = None, today: date | None = None, max_minutes: float = DEADLINE_MIN,
                  request_s: float = REQUEST_S, keys: Iterable[str] | None = None) -> dict:
    """The `global-cues` job (refresh-global-cues --max-minutes 2) and the `world-markets` job (world/markets.py): each series from its publisher (the yields from the Treasury when the
    Board did not give them; FRED only as the last fallback), about 14 months when a series has less than a year stored, else the last 45
    days; saved in macro_points under the same keys as always. Every request has `request_s` seconds and the whole run `max_minutes`, so it
    ends inside its 5-minute limit whatever does not answer. A run that saved some series is "ok" and lists the others with the reason; one
    that saved none is "failed". Nothing is ever filled in or guessed. `keys`: only these series (the world-markets job asks only for
    the ones not fetched lately); the default is every one."""
    from ..macro import get_meta, save_points, set_meta
    t0 = time.monotonic()
    today = today or date.today()
    want = [k for k in FRED if keys is None or k in set(keys)]
    starts: dict[str, date] = {}
    async with store.pool.acquire() as conn:
        for key in want:
            row = await conn.fetchrow("SELECT count(*) AS n, min(d) AS first FROM macro_points WHERE series = $1", SERIES[key])
            full = row and row["n"] and row["first"] and row["first"] <= today - timedelta(days=365)
            starts[key] = today - timedelta(days=45 if full else 430)
    own = client is None
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(request_s), follow_redirects=True, headers={"User-Agent": UA})
    try:
        pts, src, why, partial = await collect(client, starts, today, max_minutes, request_s, keys=None if keys is None else want)
    finally:
        if own:
            await client.aclose()
    out: dict[str, Any] = {"series": {}, "from": {}, "latest": {}, "failed": {}, "partial": partial}
    async with store.pool.acquire() as conn:
        for key in want:
            if key not in pts:
                out["failed"][key] = f"{FRED[key][1]}: {why.get(key) or 'no source answered'}"
                continue
            out["series"][key] = await save_points(conn, SERIES[key], pts[key])
            out["from"][key] = src[key]["source"]
            out["latest"][key] = max(pts[key]).isoformat()
        if src:
            meta = (await get_meta(conn, SOURCES_META)) or {}
            fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
            meta.update({k: {**v, "at": today.isoformat(), "latest": out["latest"][k], "fetchedAt": fetched} for k, v in src.items()})
            await set_meta(conn, SOURCES_META, meta)
    out["seconds"] = round(time.monotonic() - t0, 1)
    out["status"] = "ok" if out["series"] else "failed"
    if not out["series"]:
        out["error"] = "no publisher and not FRED answered for any series: " + "; ".join(out["failed"].values())
    for k, reason in out["failed"].items():
        log.warning("world series: %s not refreshed (%s)", k, reason)
    return out
