"""Task #656 (F): the nightly check of every mutual fund and ETF figure against its public source ("Data freshness and validation rules" in the
team's MF, ETF and SIP Pulse change list). `python -m finlit.worker check-funds`, after the night's NAV, facts, portfolio and ETF jobs.

What is checked, against what (limits in the table fund_check_limits, tunable without a deploy):
  NAV        every live scheme (and every ETF's stored NAV) against AMFI's NAV file, downloaded again here: the latest date AMFI has for the scheme
             (stale), the NAV in use on the site (late: the fund house has not published), and the value on the same day exactly (mismatch).
  AUM        each live fund (one row per scheme family): the month shown against the newest month a source has published for it (stale); the
             value against the source it was taken from for the same period, and a fund-house month-end against AMFI's month-end figure for the same
             month, within aum_pct (mismatch); none at all (missing).
  TER        every live scheme: present (missing), and within ter_pp of AMFI's TER file for the plan (mismatch). Every live ETF: present.
  Returns    1, 3 and 5 years, worked out again from the stored NAV history (funds with a full stored series) or price history (ETFs with a stored
             series) and compared with the shown figure within ret_pp (mismatch). A figure that fails is held back: the list hides the cell
             (mf_schemes.ret_hold, etf_funds.ret_hold) while the stored figures are still of the day checked.
  ETF price  the price date against the last trading day (stale; the list already shows such a price's own date in grey).
  Premium    an ETF's price against its NAV of the same day beyond premium_pct either way (review).
  Index      every live ETF: the index it follows can be told on its page (missing).
Every failure is a row in fund_check_findings (the latest run only) with the scheme, figure, source value, site value and days stale; the counts of
each run go to fund_check_runs. Nothing on the site is changed except the held-back returns. The admin report is GET /api/admin/fund-checks.
"""

from __future__ import annotations

import json
import logging
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

log = logging.getLogger("finlit.fundcheck")

DEFAULT_LIMITS = {"aum_pct": 1.0, "ter_pp": 0.01, "ret_pp": 0.01, "premium_pct": 10.0, "price_days": 0, "nav_days": 0}
SRC_NAV = "AMFI daily NAV file (NAVAll.txt)"
SRC_NAV_USE = "the NAV date in use on the site (most live schemes)"
SRC_AUM_Q = "AMFI quarterly average AUM"
SRC_AUM_M = "fund house month-end portfolio (net assets)"
SRC_AUM_A = "AMFI month-end AUM (fund performance, daily AUM)"
SRC_TER = "AMFI TER file (the plan's own row)"
SRC_TER_ANY = "AMFI TER file or the fund house's TER disclosure"
SRC_RET_MF = "recalculated from the stored NAV history"
SRC_RET_ETF = "recalculated from the stored NSE closing prices"
SRC_PRICE = "the last trading day (newest ETF closing price stored)"
SRC_PREMIUM = "NSE close against AMFI NAV of the same day"
SRC_INDEX = "the scheme's stated benchmark or its name"
RET_KEYS = (("1y", "r1y"), ("3y", "r3y"), ("5y", "r5y"))
ETF_RET_KEYS = ("ret_1y", "ret_3y", "ret_5y")


@dataclass
class Finding:
    kind: str
    key: str
    figure: str
    rule: str
    name: Optional[str]
    house: Optional[str]
    source: str
    source_value: Optional[str] = None
    site_value: Optional[str] = None
    source_date: Optional[date] = None
    site_date: Optional[date] = None
    days_stale: Optional[int] = None
    note: Optional[str] = None

    def ident(self) -> Tuple[str, str, str, str]:
        return (self.kind, self.key, self.figure, self.rule)


def num(v: Optional[float], n: int = 4) -> Optional[str]:
    if v is None:
        return None
    return f"{round(float(v), n):g}"


def days_between(a: Optional[date], b: Optional[date]) -> Optional[int]:
    return (b - a).days if a and b else None


def first_of_month(d: date) -> date:
    return d.replace(day=1)


# ====================================================================================== the rules (pure: rows in, findings out)

def check_nav(schemes: Iterable[dict], amfi: Dict[int, Tuple[Optional[float], Optional[date]]], in_use: Optional[date], limits: dict) -> List[Finding]:
    """schemes: live mf_schemes rows (code, name, amc, nav, nav_date). amfi: {code: (nav, date)} from AMFI's file read now."""
    out: List[Finding] = []
    allow = int(limits.get("nav_days", 0))
    for s in schemes:
        a_nav, a_day = amfi.get(s["code"], (None, None))
        key, nm, house, site_d = str(s["code"]), s["name"], s["amc"], s["nav_date"]
        if a_day and (site_d is None or (a_day - site_d).days > allow):
            out.append(Finding("mf", key, "nav", "stale", nm, house, SRC_NAV, num(a_nav, 8), num(s["nav"], 8), a_day, site_d, days_between(site_d, a_day),
                               "AMFI has a newer NAV than the site"))
        elif in_use and site_d and (in_use - site_d).days > allow:
            out.append(Finding("mf", key, "nav", "late", nm, house, SRC_NAV_USE, None, num(s["nav"], 8), in_use, site_d, days_between(site_d, in_use),
                               "the fund house has not published this day's NAV yet" if not a_day or a_day <= site_d else None))
        if a_day and site_d == a_day and a_nav is not None and s["nav"] is not None and abs(float(a_nav) - float(s["nav"])) > 1e-9:
            out.append(Finding("mf", key, "nav", "mismatch", nm, house, SRC_NAV, num(a_nav, 8), num(s["nav"], 8), a_day, site_d, 0))
    return out


def check_etf_nav(etfs: Iterable[dict], amfi_isin: Dict[str, Tuple[Optional[float], Optional[date]]], limits: dict) -> List[Finding]:
    out: List[Finding] = []
    allow = int(limits.get("nav_days", 0))
    for e in etfs:
        a_nav, a_day = amfi_isin.get(e["isin"], (None, None))
        if not a_day:
            continue
        site_d = e.get("nav_date")
        if site_d is None or (a_day - site_d).days > allow:
            out.append(Finding("etf", e["symbol"], "nav", "stale", e["display_name"], e.get("fund_house"), SRC_NAV, num(a_nav, 8), num(e.get("nav"), 8),
                               a_day, site_d, days_between(site_d, a_day), "AMFI has a newer NAV than the ETF page"))
        elif site_d == a_day and a_nav is not None and e.get("nav") is not None and abs(float(a_nav) - float(e["nav"])) > 1e-9:
            out.append(Finding("etf", e["symbol"], "nav", "mismatch", e["display_name"], e.get("fund_house"), SRC_NAV, num(a_nav, 8), num(e["nav"], 8), a_day, site_d, 0))
    return out


def crore(lakh: Optional[float]) -> Optional[str]:
    return None if lakh is None else f"₹{lakh / 100:,.2f} Cr"


def check_aum(funds: Iterable[dict], quarterly: Dict[str, Dict[date, float]], month_end: Dict[str, Dict[date, float]],
              amfi_month: Dict[str, Dict[date, Tuple[date, float]]], limits: dict) -> List[Finding]:
    """funds: one live scheme per family (code, name, amc, family, aum_lakh, aum_asof, aum_kind). quarterly / month_end: {family: {as of: lakh}};
    amfi_month: {family: {first of month: (day, crore)}}."""
    out: List[Finding] = []
    pct = float(limits.get("aum_pct", 1.0))
    for f in funds:
        fam, key, nm, house = f["family"], str(f["code"]), f["name"], f["amc"]
        site, asof, kind = f["aum_lakh"], f["aum_asof"], f["aum_kind"]
        offers: List[Tuple[date, float, str]] = [(d, v, SRC_AUM_Q) for d, v in quarterly.get(fam, {}).items()]
        offers += [(d, v, SRC_AUM_M) for d, v in month_end.get(fam, {}).items()]
        offers += [(day, cr * 100, SRC_AUM_A) for _m, (day, cr) in amfi_month.get(fam, {}).items()]
        if site is None:
            if offers:
                d, v, src = max(offers, key=lambda o: o[0])
                out.append(Finding("mf", key, "aum", "missing", nm, house, src, crore(v), None, d, None, None, "a source has a figure the site does not show"))
            else:
                out.append(Finding("mf", key, "aum", "missing", nm, house, "AMFI and the fund house", None, None, None, None, None, "no source has a figure yet"))
            continue
        if offers and asof:
            d, v, src = max(offers, key=lambda o: o[0])
            if first_of_month(d) > first_of_month(asof):
                out.append(Finding("mf", key, "aum", "stale", nm, house, src, crore(v), crore(site), d, asof, days_between(asof, d),
                                   f"the site shows the figure of {asof:%b %Y} ({'quarterly average' if kind == 'q' else 'month-end'}); {d:%b %Y} is published"))
        # the value against the same period: AMFI's month-end first (an outside source), then the figure it was taken from
        same = None
        if asof and kind == "m":
            got = amfi_month.get(fam, {}).get(first_of_month(asof))
            if got:
                same = (got[0], got[1] * 100, SRC_AUM_A)
        if same is None and asof:
            v = (quarterly if kind == "q" else month_end).get(fam, {}).get(asof)
            if v is not None:
                same = (asof, v, SRC_AUM_Q if kind == "q" else SRC_AUM_M)
        if same and same[1] and abs(site / same[1] - 1) * 100 > pct + 1e-9:
            out.append(Finding("mf", key, "aum", "mismatch", nm, house, same[2], crore(same[1]), crore(site), same[0], asof, 0,
                               f"{abs(site / same[1] - 1) * 100:.2f}% apart (limit {pct:g}%)"))
    return out


def check_ter(schemes: Iterable[dict], own: Dict[int, Tuple[Optional[float], Optional[date]]], limits: dict) -> List[Finding]:
    """schemes: live rows (code, name, amc, ter, ter_date). own: {code: (AMFI's TER for that plan, its date)} when AMFI's file has the scheme's own row."""
    out: List[Finding] = []
    pp = float(limits.get("ter_pp", 0.01))
    for s in schemes:
        key, nm, house = str(s["code"]), s["name"], s["amc"]
        src_v, src_d = own.get(s["code"], (None, None))
        if s["ter"] is None:
            out.append(Finding("mf", key, "ter", "missing", nm, house, SRC_TER_ANY, num(src_v), None, src_d, None, None,
                               "shown as — with “Not published yet”" if src_v is None else "AMFI has a figure the site does not show"))
        elif src_v is not None and abs(float(s["ter"]) - float(src_v)) > pp + 1e-9:
            out.append(Finding("mf", key, "ter", "mismatch", nm, house, SRC_TER, f"{src_v:g}%", f"{s['ter']:g}%", src_d, s["ter_date"], days_between(s["ter_date"], src_d)))
    return out


def check_etf_ter(etfs: Iterable[dict], ters: Dict[str, dict]) -> List[Finding]:
    out: List[Finding] = []
    for e in etfs:
        t = ters.get(e["isin"]) or {}
        if t.get("value") is None:
            out.append(Finding("etf", e["symbol"], "ter", "missing", e["display_name"], e.get("fund_house"), SRC_TER_ANY, None, None, None, None, None,
                               t.get("unavailable") or "not published in the sources loaded"))
    return out


def recalc_mf(days: List[int], navs: List[float], complete: bool) -> Dict[str, Optional[float]]:
    from .mf import continuous, trailing_returns
    r = trailing_returns(days, continuous(days, navs), complete)
    return {k: r[k]["value"] for k, _col in RET_KEYS}


def compare_returns(kind: str, key: str, name: str, house: Optional[str], shown: Dict[str, Optional[float]], again: Dict[str, Optional[float]],
                    on: date, source: str, limits: dict) -> Tuple[List[Finding], List[str]]:
    """shown / again: {column: value}. Returns the findings and the columns to hold back (a shown figure the recalculation does not give)."""
    pp = float(limits.get("ret_pp", 0.01))
    out, hold = [], []
    for col, v in shown.items():
        w = again.get(col)
        if v is None:
            continue   # nothing shown: nothing to hide (a missing return is explained on the page)
        if w is None or abs(float(v) - float(w)) > pp + 1e-9:
            out.append(Finding(kind, key, col, "mismatch", name, house, source, num(w, 4) if w is not None else "not computable", num(v, 4), on, on, 0,
                               "held back on the list until the figures are worked out again"))
            hold.append(col)
    return out, hold


def check_etf_price(etfs: Iterable[dict], last_day: Optional[date], limits: dict) -> List[Finding]:
    out: List[Finding] = []
    allow = int(limits.get("price_days", 0))
    if not last_day:
        return out
    for e in etfs:
        d = e.get("price_date")
        if d is None or (last_day - d).days > allow:
            out.append(Finding("etf", e["symbol"], "price", "stale", e["display_name"], e.get("fund_house"), SRC_PRICE, None, num(e.get("price"), 4), last_day, d,
                               days_between(d, last_day), "the list shows this price's own date in grey"))
    return out


def check_premium(etfs: Iterable[dict], limits: dict) -> List[Finding]:
    out: List[Finding] = []
    lim = float(limits.get("premium_pct", 10.0))
    for e in etfs:
        p = e.get("nav_premium")
        if p is not None and abs(float(p)) > lim + 1e-9:
            rv = e.get("premium_review")
            rv = json.loads(rv) if isinstance(rv, str) else (rv or {})
            if rv.get("premium") is not None and abs(float(p) - float(rv["premium"])) <= lim + 1e-9:   # task #656 (F2): checked by the team, shown with its note
                out.append(Finding("etf", e["symbol"], "premium", "checked", e["display_name"], e.get("fund_house"), SRC_PREMIUM, f"limit ±{lim:g}%", f"{p:+.2f}%",
                                   e.get("nav_date"), e.get("price_date"), None, f"checked at {float(rv['premium']):+.2f}%: shown with the team's note"))
                continue
            out.append(Finding("etf", e["symbol"], "premium", "review", e["display_name"], e.get("fund_house"), SRC_PREMIUM, f"limit ±{lim:g}%", f"{p:+.2f}%",
                               e.get("nav_date"), e.get("price_date"), None, f"price against NAV of {e.get('nav_date')}: beyond the limit: held back until the team checks it (Console, this report)"))
    return out


def check_index(etfs: Iterable[dict], benchmarks: Dict[str, Optional[str]]) -> List[Finding]:
    """The same test as the ETF page's Tracks (etf_vs_index.build_options): an equity ETF whose stated benchmark or name names one index."""
    from . import etf as etf_mod
    from .etf_vs_index import classify
    out: List[Finding] = []
    for e in etfs:
        bm = benchmarks.get(e["isin"])
        key = None
        if e.get("asset_class") in (None, "equity"):
            key = classify(bm, [etf_mod.tidy_scheme(e.get("scheme_name")), e.get("display_name"), e.get("short_name"), e.get("exchange_name")])["key"]
        if not key:
            out.append(Finding("etf", e["symbol"], "index", "missing", e["display_name"], e.get("fund_house"), SRC_INDEX, bm or "no benchmark stored", "index not told",
                               None, None, None, f"asset class: {e.get('asset_class') or 'not known'}"))
    return out


# ====================================================================================== reading, then one write

LIVE_SQL = """SELECT code, name, amc, family, plan, option_class, isin, isin_reinvest, nav, nav_date, aum_lakh, aum_asof, aum_kind, ter, ter_date,
                     r1y, r3y, r5y, metrics_date, has_hist FROM mf_schemes WHERE active ORDER BY code"""
OWN_TER_SQL = """SELECT s.code, CASE WHEN s.plan = 'Direct' THEN t.ter_direct WHEN s.plan = 'Regular' THEN t.ter_regular
                                     ELSE COALESCE(t.ter_regular, t.ter_direct) END AS ter, t.ter_date
                 FROM mf_schemes s JOIN mf_facts f ON f.code = s.code JOIN mf_ter t ON t.name_key = f.name_key WHERE s.active"""


async def load_limits(conn) -> dict:
    lim = dict(DEFAULT_LIMITS)
    try:
        for r in await conn.fetch("SELECT param, value FROM fund_check_limits"):
            lim[r["param"]] = float(r["value"])
    except Exception:   # the migration has not run: the brief's starting limits
        log.warning("fund_check_limits not readable; starting limits used", exc_info=True)
    return lim


async def amfi_now(client=None) -> Tuple[Dict[int, Tuple[Optional[float], Optional[date]]], Dict[str, Tuple[Optional[float], Optional[date]]]]:
    """AMFI's NAV file read again now: {code: (nav, date)} and {isin: (nav, date)}."""
    from . import mf
    own = client is None
    client = client or mf.make_client()
    try:
        parsed = mf.parse_navall(await mf.fetch_navall(client))
    finally:
        if own:
            await client.aclose()
    by_code, by_isin = {}, {}
    for s in parsed.schemes:
        by_code[s.code] = (s.nav, s.nav_date)
        for i in (s.isin, s.isin_reinvest):
            if i:
                by_isin[i] = (s.nav, s.nav_date)
    return by_code, by_isin


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


async def run(store, settings=None, *, client=None) -> dict:
    from . import disclosure
    from .etf_vs_index import BM_SQL, _bm_text
    from .mf import _set_meta, unpack_series
    from .mfscreen.spec import NAV_IN_USE
    from .etf import build_metrics
    t0 = time.perf_counter()
    findings: List[Finding] = []
    checked: Dict[str, Any] = {}
    async with store.pool.acquire() as conn:
        limits = await load_limits(conn)
        live = [dict(r) for r in await conn.fetch(LIVE_SQL)]
        in_use = await conn.fetchval(f"SELECT {NAV_IN_USE}")  # nosec B608 - fixed SQL text
        etfs = [dict(r) for r in await conn.fetch("SELECT * FROM etf_funds WHERE active ORDER BY symbol")]
    if not live:
        return {"status": "skipped", "reason": "no live schemes stored"}

    # NAV: AMFI's file read again
    try:
        by_code, by_isin = await amfi_now(client)
        findings += check_nav(live, by_code, in_use, limits)
        findings += check_etf_nav(etfs, by_isin, limits)
        checked["nav"] = {"schemes": len(live), "etfs": len(etfs), "navInUse": in_use.isoformat() if in_use else None}
    except Exception as exc:
        log.warning("AMFI's NAV file not read: the NAV check did not run", exc_info=True)
        checked["nav"] = {"schemes": 0, "why": f"AMFI's NAV file not read: {type(exc).__name__}"}

    # AUM: one row per family (its first live code)
    async with store.pool.acquire() as conn:
        q = defaultdict(dict)
        for r in await conn.fetch("SELECT s.family, f.aum_end, sum(f.aum_lakh) AS lakh FROM mf_facts f JOIN mf_schemes s ON s.code = f.code "
                                  "WHERE f.aum_lakh IS NOT NULL AND f.aum_end IS NOT NULL GROUP BY s.family, f.aum_end"):
            q[r["family"]][r["aum_end"]] = float(r["lakh"])
        m = defaultdict(dict)
        for r in await conn.fetch("SELECT fkey, as_of, net_assets_lakh FROM disclosure_portfolios WHERE net_assets_lakh IS NOT NULL AND net_assets_lakh > 0"):
            m[r["fkey"]][r["as_of"]] = float(r["net_assets_lakh"])
        a = defaultdict(dict)
        try:
            for r in await conn.fetch("SELECT fkey, month, day, aum_crore FROM mf_aum_month"):
                a[r["fkey"]][r["month"]] = (r["day"], float(r["aum_crore"]))
        except Exception:
            log.warning("mf_aum_month not readable", exc_info=True)
        own_ter = {r["code"]: (r["ter"], r["ter_date"]) for r in await conn.fetch(OWN_TER_SQL) if r["ter"] is not None}
        hist = await conn.fetch("SELECT h.code, h.d0, h.blob, h.complete FROM mf_history h JOIN mf_schemes s ON s.code = h.code "
                                "WHERE s.active AND s.option_class = 'Growth'")
        ehist = {r["symbol"]: r for r in await conn.fetch("SELECT symbol, dates, closes, highs, lows FROM etf_history")}
        try:
            bms = {b["isin"]: _bm_text(b["value"]) for b in await conn.fetch(BM_SQL, [e["isin"] for e in etfs], []) if b["isin"]}
        except Exception:
            log.warning("benchmark facts not readable", exc_info=True)
            bms = {}
    fams: Dict[str, dict] = {}
    for s in live:
        if s["family"] and s["family"] not in fams:
            fams[s["family"]] = s
    findings += check_aum(fams.values(), q, m, a, limits)
    checked["aum"] = {"funds": len(fams)}

    # TER
    findings += check_ter(live, own_ter, limits)
    ters = await disclosure.etf_ters(store.pool, [e["isin"] for e in etfs])
    findings += check_etf_ter(etfs, ters)
    checked["ter"] = {"schemes": len(live), "etfs": len(etfs), "withAmfiRow": len(own_ter)}

    # returns
    by = {s["code"]: s for s in live}
    hold_mf: Dict[int, dict] = {}
    compared = 0
    for h in hist:
        s = by.get(h["code"])
        if not s or not s["metrics_date"]:
            continue
        days, navs = unpack_series(h["blob"], h["d0"].toordinal())
        if not days or date.fromordinal(days[-1]) != s["metrics_date"]:
            continue   # the stored figures are of another day than the series: the next refresh brings them together
        again = recalc_mf(days, navs, h["complete"])
        f, hold = compare_returns("mf", str(s["code"]), s["name"], s["amc"], {col: s[col] for _k, col in RET_KEYS},
                                  {col: again[k] for k, col in RET_KEYS}, s["metrics_date"], SRC_RET_MF, limits)
        compared += 1
        findings += f
        if hold:
            hold_mf[s["code"]] = {"date": s["metrics_date"].isoformat(), "keys": hold}
    hold_etf: Dict[str, dict] = {}
    ecompared = 0
    for e in etfs:
        h = ehist.get(e["symbol"])
        if not h or not h["dates"] or h["dates"][-1] != e.get("price_date"):
            continue
        extra = _j(e.get("extra")) or {}
        dup = date.fromisoformat(extra["dup"]) if extra.get("dup") else None
        mm = build_metrics(list(h["dates"]), list(h["closes"]), list(h["highs"] or []), list(h["lows"] or []), dup)
        f, hold = compare_returns("etf", e["symbol"], e["display_name"], e.get("fund_house"), {k: e.get(k) for k in ETF_RET_KEYS},
                                  {k: mm.get(k) for k in ETF_RET_KEYS}, e["price_date"], SRC_RET_ETF, limits)
        ecompared += 1
        findings += f
        if hold:
            hold_etf[e["symbol"]] = {"date": e["price_date"].isoformat(), "keys": hold}
    checked["returns"] = {"schemes": compared, "schemesLive": len(live), "etfs": ecompared, "etfsLive": len(etfs),
                          "note": "funds and ETFs whose full NAV (price) history is stored here; the others' returns come from AMFI's history read at the start dates"}

    # ETF price, premium, index
    last_day = max((e["price_date"] for e in etfs if e.get("price_date")), default=None)
    findings += check_etf_price(etfs, last_day, limits)
    findings += check_premium(etfs, limits)
    findings += check_index(etfs, bms)
    checked["etf"] = {"etfs": len(etfs), "lastTradingDay": last_day.isoformat() if last_day else None}

    counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for f in findings:
        counts[f.figure][f.rule] += 1
    counts_j = {k: dict(v) for k, v in counts.items()}
    seconds = round(time.perf_counter() - t0, 1)
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            seen = {(r["kind"], r["key"], r["figure"], r["rule"]): r["first_seen"]
                    for r in await conn.fetch("SELECT kind, key, figure, rule, first_seen FROM fund_check_findings")}
            today = now.date()
            await conn.execute("DELETE FROM fund_check_findings")   # the table holds the latest run only; fund_check_runs keeps every run's counts
            await conn.executemany(
                "INSERT INTO fund_check_findings (kind, key, figure, rule, name, house, source, source_value, site_value, source_date, site_date, days_stale, "
                "note, first_seen, checked_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15) ON CONFLICT DO NOTHING",
                [(f.kind, f.key, f.figure, f.rule, f.name, f.house, f.source, f.source_value, f.site_value, f.source_date, f.site_date, f.days_stale, f.note,
                  seen.get(f.ident(), today), now) for f in findings])
            await conn.execute("INSERT INTO fund_check_runs (run_at, counts, checked, seconds) VALUES ($1, $2::jsonb, $3::jsonb, $4)",
                               now, json.dumps(counts_j), json.dumps(checked, default=str), seconds)
            await conn.execute("UPDATE mf_schemes SET ret_hold = NULL WHERE ret_hold IS NOT NULL AND code <> ALL($1::int[])", list(hold_mf))
            if hold_mf:
                await conn.executemany("UPDATE mf_schemes SET ret_hold = $2::jsonb WHERE code = $1", [(c, json.dumps(v)) for c, v in hold_mf.items()])
            await conn.execute("UPDATE etf_funds SET ret_hold = NULL WHERE ret_hold IS NOT NULL AND symbol <> ALL($1::text[])", list(hold_etf))
            if hold_etf:
                await conn.executemany("UPDATE etf_funds SET ret_hold = $2::jsonb WHERE symbol = $1", [(s, json.dumps(v)) for s, v in hold_etf.items()])
            await _set_meta(conn, "fundcheck:run", {"at": now.isoformat(timespec="seconds"), "findings": len(findings), "counts": counts_j, "checked": checked,
                                                    "held": {"schemes": len(hold_mf), "etfs": len(hold_etf)}, "seconds": seconds})
    return {"status": "ok" if "why" not in checked.get("nav", {}) else "partial", "findings": len(findings), "counts": counts_j,
            "held": {"schemes": len(hold_mf), "etfs": len(hold_etf)}, "seconds": seconds}


def held(r: Any, metrics_date: Any, keys: Iterable[str]) -> List[str]:
    """The return columns of a row the latest check held back, while the row's figures are still of the day checked (`metrics_date` a date, or its
    ISO text in a row read back from the Redis copy)."""
    v = _j(r.get("ret_hold") if hasattr(r, "get") else None)
    day = metrics_date.isoformat() if hasattr(metrics_date, "isoformat") else (str(metrics_date)[:10] if metrics_date else None)
    if not v or not day or v.get("date") != day:
        return []
    want = set(keys)
    return [k for k in v.get("keys") or [] if k in want]
