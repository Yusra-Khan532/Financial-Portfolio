"""Ingest worker: FinEdge -> snapshot sections -> Postgres + Redis.

    python -m finlit.worker migrate
    python -m finlit.worker refresh-universe            # stock list for search
    python -m finlit.worker ingest RELIANCE TCS ...     # build snapshots now
    python -m finlit.worker probe RELIANCE              # is the key + network + plan good for every endpoint?
    python -m finlit.worker compare-provider --symbols LUMAXTECH   # FinEdge raw figure vs our stored report, with the rule behind each
    python -m finlit.worker ingest-all --limit 500      # load the whole universe (resumable; run without --limit for everything)
    python -m finlit.worker refresh-stale --hours 24    # nightly fundamentals refresh
    python -m finlit.worker refresh-quotes              # live price patch, every minute in market hours
    python -m finlit.worker drain-queue --loop          # stocks users opened before they were ingested

Run by the AWS job supervisor (see docs/JOBS.md). The API process never calls FinEdge.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import itertools
import json
import logging
import os
import time
from datetime import date, timedelta
from typing import Any, Collection, Dict, Iterable, List, Optional, Tuple

from . import jsonx
from . import scorelive, seofacts, snapshot, wake
from .calendars import why as fail_reason
from .config import Settings, get_settings
from .finedge import ESSENTIAL_KEYS, KEEP_PARTS, PREWARM, FinEdgeClient, FinEdgeError, PartKeeper, _has_rows, bundle_requests
from .normalize import market
from .normalize.common import bad_dates
from .store import BY_HAND_COMMAND_TIMEOUT_S, REFUSED_HOLD_S, Store, code_version, refused_key

log = logging.getLogger("finlit.worker")

ONDEMAND_LANES = int(os.getenv("ONDEMAND_LANES") or 2)      # reports visitors wait for are built this many at a time (its own cap, apart from the bulk jobs)
ONDEMAND_EXTRAS = int(os.getenv("ONDEMAND_EXTRAS") or 2)    # and the rest of those reports (parts not needed for the first paint) this many at a time
FIRST_PAINT_TIMEOUT_S = float(os.getenv("FIRST_PAINT_TIMEOUT_S") or 150)
LANE_TIMEOUT_S = float(os.getenv("LANE_TIMEOUT_S") or 300)   # no on-demand load (first paint or a refresh) ever holds a lane longer than this
QUEUE_RECHECK_S = float(os.getenv("QUEUE_RECHECK_SECONDS") or 120)   # the loop looks at the queue this often even with no flag (a lost flag never strands it)   # a visitor's report never holds a lane longer than this: the page says "try again"


class DataRejected(Exception):
    def __init__(self, issues):
        super().__init__(f"{len(issues)} critical data issue(s)")
        self.issues = issues


# Without these a report is not worth showing; if any of them failed to load, the load is retried later instead of saved.
CORE_PARTS = ("profile", "quote", "pl_annual", "bs_annual", "daily_quotes", "ratios_pr")



async def _hold_quote(store: Store, symbol: str, bundle: dict) -> None:
    """Task #923, B2: the quote the stored report holds, for the build to compare with the bundle's (market.newest_quote): a rebuild from the
    stored copy or the platform never puts an older price back. One cached read; nothing stored, or a read that fails, changes nothing."""
    statement = bundle.get("requestedStatement") or bundle.get("statement") or "consolidated"
    try:
        hit = await store.get_section(symbol, statement, "summary")
        held = (jsonx.loads(hit[0]) or {}).get("quote") if hit else None
    except Exception:
        held = None
    if isinstance(held, dict) and held.get("price"):
        bundle["heldQuote"] = held


KEPT_NOTE_S = 3 * 86400     # task #923: how long the "kept the stored report" note stays in Redis (ingest:kept:<symbol>:<statement>)


def _n(sec: Any, *path: str) -> int:
    for k in path:
        sec = sec.get(k) if isinstance(sec, dict) else None
    return len(sec) if isinstance(sec, (list, dict)) else 0


def thinner_than_stored(new: dict, stored: Dict[str, Any]) -> List[str]:
    """Task #923, B1 (22 Dec 2026): what a freshly built report lacks that the stored one has: a price, the profile, the yearly P&L, the balance
    sheet, the quarterly P&L or the ratios. After FinEdge ends a core part may come back as a 404 or an empty answer ("404 everywhere"); the
    report built from it must never replace a stored one that has those figures. Pure: `stored` is {section: parsed body}."""
    out: List[str] = []
    ns, ss = new.get("summary") or {}, stored.get("summary") or {}
    if not (ns.get("quote") or {}).get("price") and (ss.get("quote") or {}).get("price"):
        out.append("price")
    keys = ("sector", "industry", "description")
    if not any((ns.get("profile") or {}).get(k) for k in keys) and any((ss.get("profile") or {}).get(k) for k in keys):
        out.append("profile")
    nf, sf = new.get("financials") or {}, stored.get("financials") or {}
    for label, path in (("yearly P&L", ("yearly", "pl", "periods")), ("balance sheet", ("yearly", "bs", "periods")),
                        ("quarterly P&L", ("quarterly", "pl", "periods"))):
        if not _n(nf, *path) and _n(sf, *path):
            out.append(label)
    if not _n(new.get("ratios"), "latest") and _n(stored.get("ratios"), "latest"):
        out.append("ratios")
    return out


async def _keep_if_thinner(store: Store, symbol: str, bundle: dict, sections: dict) -> None:
    """Raises FinEdgeError (the stored report is kept, as on any provider failure) when a core part came back as a 404 or empty and the new
    report would lack figures the stored one has; the reason is noted in Redis (ingest:kept:...) and logged. Reads the store only then."""
    errors = bundle.get("errors") or {}
    if not any(errors.get(k) == "404" or not _has_rows(bundle.get(k)) for k in CORE_PARTS):
        return
    statement = bundle.get("requestedStatement") or bundle.get("statement") or "consolidated"
    stored: Dict[str, Any] = {}
    for name in ("summary", "financials", "ratios"):
        try:
            hit = await store.get_section(symbol, statement, name)
            stored[name] = jsonx.loads(hit[0]) if hit else {}
        except Exception:
            stored[name] = {}
    thinner = thinner_than_stored(sections, stored)
    if not thinner:
        return
    why = f"kept the stored report: this load had no {', '.join(thinner)}, which the stored report has"
    log.warning("%s %s: %s", symbol, statement, why)
    try:
        await store.redis.set(f"ingest:kept:{symbol}:{statement}", json.dumps({"why": why, "missing": thinner, "at": int(time.time())}), ex=KEPT_NOTE_S)
    except Exception:   # nosec B110 - the note is a convenience; the log line and the run's error carry the same reason
        pass
    raise FinEdgeError("bundle", None, why)


async def _mf_dashboard_empty(store) -> bool:
    """True while no scheme has a fund size, SIP return or checklist yet (a deploy that added those columns after the last refresh ran): the boot
    refresh then runs even though the last run is recent, so the mutual fund dashboard does not stay empty until the next nightly run."""
    async with store.pool.acquire() as conn:
        n = await conn.fetchval("SELECT count(*) FROM mf_schemes WHERE aum_lakh IS NOT NULL OR sip3y IS NOT NULL OR chk_mask IS NOT NULL")
    return not n

async def _build_sections(client: FinEdgeClient, store: Store, symbol: str, bundle: dict, company, slim: bool = False, supplement: bool = True) -> dict:
    """The checks and the build shared by every kind of load: second source, basis guard, core parts, quality gate. Raises FinEdgeError / DataRejected."""
    if supplement and bundle.get("errors", {}).get("pl_annual") in (None, "404"):   # secondary source fills only what the main provider left empty
        try:
            from . import upstox
            up = upstox.UpstoxClient(settings=client.settings, redis=store.redis)
            try:
                await upstox.supplement(bundle, up, dict(company) if company else None)
            finally:
                await up.aclose()
        except Exception:
            log.exception("secondary source skipped for %s", symbol)
    # task #923: the quarters FinLit read from the company's own results filings (finlit/resultsread): a quarter the provider copy lacks is filled,
    # a quarter it holds changes only in the fields logged as the filing's own figures (never raises)
    from .resultsread import store as filing_rows
    await filing_rows.supplement(store, symbol, bundle)
    # and the years of the balance sheet and cash flow it read (a year the provider lacks or shows blank as a copy; borrowings on one basis)
    from .resultsread import statements as filing_years
    await filing_years.supplement(store, symbol, bundle)
    if company:
        bundle["symbol_row"] = {"symbol": company["symbol"], "name": company["name"], "nse_code": company["nse_code"],
                                "bse_code": company["bse_code"], "consolidated_ind": company["has_consolidated"],
                                "provider_codes": dict(company).get("provider_codes")}
    if bundle.get("statement") == "consolidated" and bundle.get("pl_annual") and not bundle.get("pl_annual_standalone"):   # for the consolidated-vs-standalone revenue guard; best effort
        try:
            path, params, _t = bundle_requests(symbol, "standalone")["pl_annual"]
            bundle["pl_annual_standalone"] = await client.get(path, params, timeout=12, retries=1)
        except Exception:   # nosec B110 - best effort
            pass
    if not bundle.get("pl_annual") and not bundle.get("daily_quotes"):
        raise FinEdgeError("bundle", 404, "no statements or prices for symbol")
    # a part the FinLit Data platform could not answer ("keep", Part 13): the stored report is kept whole, whichever part it is, so no section is
    # overwritten with nothing
    failed_core = sorted(k for k, why in (bundle.get("errors") or {}).items() if (k in CORE_PARTS and why != "404") or why == "keep")
    if failed_core:   # never store a half-loaded report (price 0, empty sections): keep the last good one and try again later
        raise FinEdgeError("bundle", None, "provider did not answer for " + ", ".join(failed_core))
    await _hold_quote(store, symbol, bundle)
    sections = snapshot.build(bundle)
    await _keep_if_thinner(store, symbol, bundle, sections)   # task #923: never overwrite a stored report with less
    checks = sections["summary"]["dataQuality"]["checks"]
    if checks["status"] == "rejected":
        # Keep serving the last good snapshot; a human reviews the logged issues.
        raise DataRejected([i for i in checks["issues"] if i["severity"] == "critical"])
    if not slim:
        sections["peers"]["items"] = await store.peer_rows(sections["peers"]["symbols"])
    if sections["summary"].get("quote", {}).get("price"):
        sections["summary"]["quote"]["refPrice"] = sections["summary"]["quote"]["price"]
    if not slim:   # task #896: the EPS the company reported in its own filings, beside the provider's (never raises)
        from .repeps import service as repeps
        await repeps.attach(store, symbol, sections, bundle)
    return sections


def refused_periods(sections: dict) -> dict:
    """Task #907, the ingest check: every period this load refused because its figures equal an earlier period's of the same table (the later one
    is the copy; normalize/duplicates.py). The period is stored blank with its reason in the financials section (`blanked`), never served with
    figures, and named here, so the run's row in ingest_runs (errors.duplicatePeriods) and the bulk runs' summaries (refusedPeriods) count it.
    The provider's raw answer is kept as received."""
    from .normalize.duplicates import blanked_of, describe
    found = blanked_of((sections or {}).get("financials"))
    if found:
        log.warning("refused %d period(s) copying an earlier one: %s", len(found), "; ".join(describe(found)))
    return {"duplicatePeriods": describe(found)} if found else {}


class RefusedCount:
    """Task #907: the periods a bulk run refused as copies of an earlier period (refused_periods), for the run's summary: how many periods, in how
    many companies, and the first few named."""
    SHOWN = 20

    def __init__(self) -> None:
        self.periods, self.companies, self.named = 0, 0, []

    def add(self, r: dict) -> None:
        n = int(r.get("refusedPeriods") or 0)
        if n:
            self.periods += n
            self.companies += 1
            for line in ((r.get("errors") or {}).get("duplicatePeriods") or [])[: max(0, self.SHOWN - len(self.named))]:
                self.named.append(f"{r.get('symbol')} {line}")

    def summary(self) -> dict:
        return {"refusedPeriods": self.periods, "refusedCompanies": self.companies, **({"refusedNamed": self.named} if self.named else {})}


async def _after_load(store: Store, symbol: str, statement: str) -> None:
    try:
        await store.redis.delete(f"pending:{symbol}:{statement}")   # whoever was waiting on this report asks again now
    except Exception:   # nosec B110 - Redis is a convenience here
        pass


async def _will_retry(store: Store, symbol: str, status: str, errors: dict, attempts: int = 2) -> bool:
    """A load that failed only because the provider did not answer is tried again (twice at most per quarter hour)."""
    if status != "failed" or "did not answer" not in str((errors or {}).get("error", "")):
        return False
    try:
        key = f"ingest:retry:{symbol}"
        n = int(await store.redis.incr(key)); await store.redis.expire(key, 900)
    except Exception:
        return False
    return n <= attempts


async def _record_failure(store: Store, symbol: str, statement: str, status: str, errors: dict) -> None:
    """A load that ended without a report leaves a short note the page reads (so it can say so at once instead of asking for minutes)."""
    try:
        if status in ("failed", "rejected"):
            await store.redis.set(f"ingest:fail:{symbol}:{statement}", status, ex=90)
        else:
            await store.redis.delete(f"ingest:fail:{symbol}:{statement}")
        if status == "rejected":      # held for REFUSED_HOLD_S with the code version that refused it: visits in between are answered at once, not rebuilt
            await store.redis.set(refused_key(symbol, statement), code_version(), ex=REFUSED_HOLD_S)
        elif status in ("ok", "warnings", "partial"):
            await store.redis.delete(refused_key(symbol, statement))
    except Exception:   # nosec B110
        pass


async def _exchange_candles(store: Store, bundle: dict, symbol: str) -> None:
    """The exchange's own daily candles (NSE first) in place of the provider's daily series, when they are stored (candles.apply). Every build that
    writes a report's charts goes through here: the full load (ingest_one) and, since 28 Nov 2026 (task #394 re-check), the on-demand first paint
    (ingest_essential) and its rest (ingest_rest). Before, a report rebuilt because somebody opened it drew its 1M-MAX charts from the provider's
    series (BSE-sized volume, a different close: Hikal 231.85 and 27,834 shares on 27 Nov against the exchange's 230.86 and 3,31,721), while the
    lists and the 3Y daily chart read the candles."""
    try:
        from . import candles
        await candles.apply(store, bundle, symbol)
    except Exception:
        log.exception("exchange candles skipped for %s", symbol)


# 26 Dec 2026 (task #938): where one company's build spends its time, kept in its ingest_runs row (errors.timing): fetchMs (the provider parts),
# buildMs (the checks and the report), saveMs (the store), keptParts and fetchedParts (what a cut build kept and what this try asked for), and
# throttles (the shared client's 429/503 count during the build; with --parallel it includes the other company's). ingest-all sets the dict per
# company, so a run cut at the cap still writes what it measured up to then.
from contextvars import ContextVar  # noqa: E402
PHASES: ContextVar[Optional[Dict[str, Any]]] = ContextVar("ingest_phases", default=None)


def _phase(name: str, since: float) -> None:
    ph = PHASES.get()
    if ph is not None:
        ph[name] = int((time.perf_counter() - since) * 1000)


async def ingest_one(client: FinEdgeClient, store: Store, symbol: str, statement: str = "consolidated", slim: bool = False, low: bool = False) -> dict:
    """Load one company. `slim` keeps only its score and screener figures (about 5 KB) and not its report or prices (about 100 KB): how the bulk
    scoring covers every listed company inside a small database. The report is built in full when somebody opens the company."""
    with bad_dates() as seen:   # 23 Dec 2026 (for #899): the provider's dates read as missing are named in the run (errors.badDates)
        result = await _ingest_one(client, store, symbol, statement, slim, low, seen)
    return result


def _timing() -> Dict[str, Any]:
    """The build's phases and parts for its run row (errors.timing), when ingest-all measured them; {} otherwise. Never raises."""
    ph = PHASES.get()
    keeper = KEEP_PARTS.get()
    out = dict(ph or {})
    if keeper is not None:
        out.update(keptParts=keeper.reused, fetchedParts=keeper.fetched)
    return {"timing": out} if out else {}


BAD_DATES_REASON = ("dates the provider sent that are no usable date (a placeholder such as 0001-01-01 or 9999-12-31, or no calendar date); "
                    "read as missing, the load went on")


def _bad_dates_error(seen: List[str]) -> Dict[str, Any]:
    return {"badDates": {"count": len(seen), "values": sorted(set(seen))[:10], "reason": BAD_DATES_REASON}} if seen else {}


async def _ingest_one(client: FinEdgeClient, store: Store, symbol: str, statement: str, slim: bool, low: bool, seen: List[str]) -> dict:
    started, calls_before = time.perf_counter(), client.calls
    throttled_before = getattr(client, "throttled", 0) or 0
    symbol = symbol.strip().upper()
    company = await store.company(symbol)
    try:
        t = time.perf_counter()
        bundle = await client.fetch_bundle(symbol, statement, low=low)
        _phase("fetchMs", t)
        t = time.perf_counter()
        if not slim:   # task #325 (file 26, 5.5): the exchange's own daily candles (NSE first) in place of the provider's series, when they are stored: see candles.py
            await _exchange_candles(store, bundle, symbol)
        sections = await _build_sections(client, store, symbol, bundle, company, slim=slim)
        _phase("buildMs", t)
        checks = sections["summary"]["dataQuality"]["checks"]
        row = snapshot.score_row(sections)
        t = time.perf_counter()
        if slim:
            await store.save_score_only(symbol, statement, row)
        else:
            # Saved once, under the basis that was asked for (a company with only standalone accounts is not stored twice).
            await store.save_snapshot(symbol, statement, sections, row, sections["price"]["daily"])
        await seofacts.keep(store, symbol, statement, sections)   # task #663: the company page's own figures, kept after its report is pruned (never raises)
        _phase("saveMs", t)
        try:
            cov = sections["summary"]["dataQuality"]["coverage"]
            if not slim:
                await store.save_coverage(symbol, statement, cov)
            if cov["mismatches"]:   # the provider sent it and the report lacks it: a bug in this code, never a data gap
                log.error("COVERAGE MISMATCH %s: %s", symbol, "; ".join(cov["mismatches"]))
        except Exception:
            log.exception("coverage not recorded for %s", symbol)
        prof = sections["summary"]["profile"]
        await store.set_company_meta(symbol, prof.get("sector"), prof.get("industry"), prof.get("website"))
        status = "ok" if checks["status"] == "ok" else "warnings"
        errors = {**(bundle.get("errors") or {}), **({"quality": checks["issues"]} if checks["issues"] else {}), **refused_periods(sections)}
    except DataRejected as exc:
        log.warning("ingest %s rejected by quality gate: %s", symbol, exc.issues)
        status, errors = "rejected", {"quality": exc.issues}
    except Exception as exc:  # one bad stock must never stop a batch
        log.exception("ingest %s failed", symbol)
        status, errors = "failed", {"error": failure_text(exc)}
    if PHASES.get() is not None:
        PHASES.get()["throttles"] = (getattr(client, "throttled", 0) or 0) - throttled_before
    errors = {**errors, **_bad_dates_error(seen), **_timing()}
    if seen:
        log.warning("ingest %s %s: dates read as missing (no usable date): %s", symbol, statement, ", ".join(sorted(set(seen))[:10]))
    await _after_load(store, symbol, statement)
    await _record_failure(store, symbol, statement, status, errors)
    duration = int((time.perf_counter() - started) * 1000)
    await store.log_run(symbol, statement, status, client.calls - calls_before, duration, errors)
    log.info("ingest %s %s %s in %d ms (%d calls)", symbol, statement, status, duration, client.calls - calls_before)
    return {"symbol": symbol, "status": status, "ms": duration, "errors": errors, "refusedPeriods": len(errors.get("duplicatePeriods") or [])}


# ---------------------------------------------------------------- a report somebody is waiting for: key numbers first, the rest after
LATER_PARTS = tuple(sorted(k for k in bundle_requests("X", "consolidated") if k not in ESSENTIAL_KEYS))
LATER_SECTIONS = ("ownership", "peers", "segments", "events")   # the blocks built from LATER_PARTS (shareholding, peers, segments, announcements)


async def ingest_essential(client: FinEdgeClient, store: Store, symbol: str, statement: str = "consolidated") -> Tuple[dict, Optional[dict]]:
    """First paint: only ESSENTIAL_KEYS are fetched (about a third of the calls, with the provider's slots all to itself), the report is built from
    them, stored with meta.partial=true (and no score row: the scores need the parts still to come) and the waiting page is released at once.
    Returns (result, bundle); the bundle is handed to ingest_rest(), which stores the complete report."""
    started, calls_before = time.perf_counter(), client.calls
    symbol = symbol.strip().upper()
    company = await store.company(symbol)
    bundle = None
    prog_key = f"ingest:progress:{symbol}:{statement}"

    async def on_part(_key):
        try:
            await store.redis.incr(prog_key); await store.redis.expire(prog_key, 600)
        except Exception:   # nosec B110
            pass
    try:
        try:
            await store.redis.delete(prog_key)
        except Exception:   # nosec B110
            pass
        bundle = await client.fetch_bundle(symbol, statement, only=ESSENTIAL_KEYS, on_part=on_part)
        await _exchange_candles(store, bundle, symbol)
        sections = await _build_sections(client, store, symbol, bundle, company)
        checks = sections["summary"]["dataQuality"]["checks"]
        meta = sections["summary"]["meta"]
        meta["partial"], meta["pendingParts"] = True, list(LATER_PARTS)
        quality = sections["summary"]["dataQuality"]
        quality["missing"] = [k for k in quality.get("missing") or [] if k not in LATER_PARTS]   # not asked for yet is not missing
        for name in LATER_SECTIONS:   # no row at all: the API answers "still loading" for them (not an empty ownership table or "no peers")
            sections.pop(name, None)
        await store.save_snapshot(symbol, statement, sections, None, sections["price"]["daily"])
        prof = sections["summary"]["profile"]
        await store.set_company_meta(symbol, prof.get("sector"), prof.get("industry"), prof.get("website"))
        status = "ok" if checks["status"] == "ok" else "warnings"
        errors = {**(bundle.get("errors") or {}), **({"quality": checks["issues"]} if checks["issues"] else {}), **refused_periods(sections)}
    except DataRejected as exc:
        log.warning("ingest %s rejected by quality gate: %s", symbol, exc.issues)
        status, errors, bundle = "rejected", {"quality": exc.issues}, None
    except Exception as exc:  # one bad stock must never stop the others
        log.exception("ingest %s failed", symbol)
        status, errors, bundle = "failed", {"error": str(exc)[:500]}, None
    retry = await _will_retry(store, symbol, status, errors)
    if not retry:   # when it will be tried again the page keeps waiting (the pending note stays, no failure note) instead of being told "failed" in between
        await _after_load(store, symbol, statement)
        await _record_failure(store, symbol, statement, status, errors)
    duration = int((time.perf_counter() - started) * 1000)
    await store.log_run(symbol, statement, "partial" if bundle else status, client.calls - calls_before, duration, errors)
    log.info("ingest %s %s first paint %s in %d ms (%d calls)", symbol, statement, status, duration, client.calls - calls_before)
    return {"symbol": symbol, "status": status, "ms": duration, "errors": errors, "retry": retry, "refusedPeriods": len(errors.get("duplicatePeriods") or [])}, bundle


async def ingest_rest(client: FinEdgeClient, store: Store, symbol: str, statement: str, bundle: dict, warm_peers: int = 5) -> dict:
    """The other parts of a report whose key numbers are already shown: fetched at low priority, then the complete report (with its score) replaces
    the partial one. A part the provider does not send never fails this; if the whole step fails the partial report stays and is completed by the
    next refresh (api.broken() queues it again after a few minutes)."""
    started, calls_before = time.perf_counter(), client.calls
    symbol = symbol.strip().upper()
    company = await store.company(symbol)
    try:
        await client.fetch_rest(bundle)
        await _exchange_candles(store, bundle, symbol)      # the rest may bring the provider's daily series back: the candles go over it again
        sections = await _build_sections(client, store, symbol, bundle, company, supplement=False)
        checks = sections["summary"]["dataQuality"]["checks"]
        await store.save_snapshot(symbol, statement, sections, snapshot.score_row(sections), sections["price"]["daily"])
        await seofacts.keep(store, symbol, statement, sections)   # task #663 (never raises)
        try:
            await store.save_coverage(symbol, statement, sections["summary"]["dataQuality"]["coverage"])
        except Exception:
            log.exception("coverage not recorded for %s", symbol)
        status = "ok" if checks["status"] == "ok" else "warnings"
        errors = {**(bundle.get("errors") or {}), **({"quality": checks["issues"]} if checks["issues"] else {}), **refused_periods(sections)}
        if warm_peers:
            await warm_peers_of(store, sections, warm_peers)
    except DataRejected as exc:
        log.warning("ingest %s (rest) rejected by quality gate: %s", symbol, exc.issues)
        status, errors = "rejected", {"quality": exc.issues}
    except Exception as exc:
        log.exception("ingest %s (rest) failed", symbol)
        status, errors = "failed", {"error": failure_text(exc)}
    duration = int((time.perf_counter() - started) * 1000)
    await store.log_run(symbol, statement, status, client.calls - calls_before, duration, errors)
    log.info("ingest %s %s rest %s in %d ms (%d calls)", symbol, statement, status, duration, client.calls - calls_before)
    return {"symbol": symbol, "status": status, "ms": duration, "errors": errors, "refusedPeriods": len(errors.get("duplicatePeriods") or [])}


async def warm_peers_of(store: Store, sections: dict, n: int = 5) -> int:
    """Pre-warm: the first `n` peers of a freshly built company that are not stored yet are queued at low priority (they only run when no visitor
    waits), so the next click from this page is instant too."""
    syms = [s for s in (sections.get("peers") or {}).get("symbols") or [] if isinstance(s, str)]
    own = str(sections["summary"]["meta"]["symbol"]).upper()
    todo = await store.unstored([s for s in syms if s.upper() != own])
    for sym in todo[:n]:
        await store.enqueue_low(sym, "consolidated")
    return len(todo[:n])


STEPPED_ASIDE = {"seconds": 0.0, "times": 0}   # 23 Dec 2026 (for #899): the bulk loader's waits for visitors, for each chunk's log line


async def _step_aside(store: Store, patience: float = 240.0) -> None:
    """The bulk loader waits while a visitor is waiting on a report: on a small free server, the two would share one slow CPU and the one
    request somebody is staring at would crawl. A hard cap keeps the bulk load moving even if the flag is never cleared. Each wait is counted
    (STEPPED_ASIDE) so ingest-all's log says how long its companies stood aside (23 Dec 2026: 90 companies in 77 minutes, unexplained)."""
    waited = 0.0
    try:
        while waited < patience:
            try:
                if not await store.redis.exists(store.READER_FLAG):
                    return
            except Exception:
                return
            await asyncio.sleep(2.0)
            waited += 2.0
    finally:
        if waited:
            STEPPED_ASIDE["seconds"] += waited
            STEPPED_ASIDE["times"] += 1


async def _results_at(store: Store, symbols: Collection[str]) -> Optional[Dict[str, float]]:
    """When FinLit learned of each company's latest results filing (feed_items, kind 'result', created_at, epoch seconds), for the companies
    whose kept parts may be read; None when it cannot be read, and then no kept part is read (the build asks live, as before task #938)."""
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, max(created_at) AS at FROM feed_items WHERE kind = 'result' AND symbol = ANY($1::text[]) "
                                    "GROUP BY symbol", [str(x).upper() for x in symbols])
        return {r["symbol"]: r["at"].timestamp() for r in rows if r["at"] is not None}
    except Exception:
        log.warning("results filings not read; kept parts are not used this run")
        return None


async def ingest_many(client: FinEdgeClient, store: Store, items: Iterable[Tuple[str, str]], parallel: int = 2, yield_to_readers: bool = False,
                      slim: bool = False, deadline: Optional[float] = None, company_timeout_s: Optional[float] = None,
                      long_for: Optional[Collection[str]] = None, long_timeout_s: Optional[float] = None) -> List[dict]:
    # Each stock already fans out ~21 requests; a couple of stocks at a time keeps us inside rate limits.
    # With `deadline` (time.monotonic()) no new company starts after it ("skipped", taken by the next run); with `company_timeout_s` one slow company
    # never holds the run longer than that ("failed", tried again next run). Together they keep a capped run inside its job's time limit.
    sem = asyncio.Semaphore(parallel)
    # task #938: a company cut last time reads what that run kept, unless a results filing came in since (its statements may have changed)
    results_at = await _results_at(store, long_for) if long_for else {}

    async def run(symbol, statement):
        async with sem:
            if deadline is not None and time.monotonic() > deadline:
                return {"symbol": symbol, "status": "skipped"}
            if yield_to_readers:
                await _step_aside(store)
            return await _one(symbol, statement)

    async def _one(symbol, statement):
        if company_timeout_s is None:
            return await ingest_one(client, store, symbol, statement, slim=slim)
        cut_last = bool(long_for and symbol in long_for)
        cap = long_timeout_s if cut_last and long_timeout_s else company_timeout_s   # last run cut at the cap: the long one
        calls_before, t0 = getattr(client, "calls", 0), time.perf_counter()
        throttled_before = getattr(client, "throttled", 0) or 0
        # task #938: what this build fetches is kept, and a company whose last run was cut takes what that run kept (finedge.PartKeeper)
        keeper = PartKeeper(getattr(store, "redis", None), symbol, read=cut_last and results_at is not None,
                            results_at=(results_at or {}).get(symbol))
        phases: Dict[str, Any] = {}
        tokens = (KEEP_PARTS.set(keeper), PHASES.set(phases))
        try:
            result = await asyncio.wait_for(ingest_one(client, store, symbol, statement, slim=slim), cap)
            if isinstance(result, dict) and result.get("status") in ("ok", "warnings", "rejected"):
                await keeper.clear()          # finished: the next build asks live
            return result
        except asyncio.TimeoutError:
            # 23 Dec 2026 (for #899): ingest_one was cancelled before it wrote its ingest_runs row, so a run cut at the cap left no row at all
            # and the company looked untried since its last one (VINATIORGA's 19 Dec build took 130.6 s against this 150 s cap). The cap writes it.
            reason = f"timed out after {cap:g} s"
            log.warning("%s: no answer within %g s, tried again next run (%d parts kept for it)", symbol, cap, keeper.fetched)
            phases.update(throttles=(getattr(client, "throttled", 0) or 0) - throttled_before)
            timing = {**{k: v for k, v in phases.items() if v}, **({"keptParts": keeper.reused, "fetchedParts": keeper.fetched}
                                                                      if keeper.reused or keeper.fetched else {})}
            errors = {"error": reason, **({"timing": timing} if timing else {})}
            try:
                await store.log_run(symbol, statement, "failed", getattr(client, "calls", 0) - calls_before, int((time.perf_counter() - t0) * 1000),
                                    errors)
            except Exception:   # the run's row is a record; never a reason to stop the batch
                log.exception("ingest %s: the timed-out run's row was not written", symbol)
            return {"symbol": symbol, "status": "failed", "error": reason, "errors": errors}
        finally:
            KEEP_PARTS.reset(tokens[0])
            PHASES.reset(tokens[1])

    return await asyncio.gather(*(run(s, st) for s, st in items))


async def refresh_universe(client: FinEdgeClient, store: Store) -> int:
    from .exchange_shares import add_missing, meet
    try:
        count = await store.upsert_companies(await meet(store, await client.stock_symbols()))
        log.info("universe: %d companies", count)
    finally:
        await add_missing(store)      # task #955: from the exchanges' own list, whether or not the provider answered
    return count


QUOTES_AT_ONCE = 24            # companies updated at the same time (a read and a write of each stored summary): never thousands at once
QUOTES_BUDGET_S = 7 * 60       # a run stops starting new companies after this long, inside the job's 10-minute limit; the next run carries on from there
QUOTES_CURSOR_KEY = "quotes:cursor"
QUOTES_SLICE = 240           # companies priced, then followed up (live scores, screener numbers), before the next slice starts
# 17 Nov 2026, after the slices above: the two steps the budget still did not cover. The Dhan batch calls before the first slice (each up to 4 tries of
# 20 s plus back-off, with the account's call pacing shared with the Prism price-history lane) and a company that never answers inside a slice.
QUOTES_ROUND_WAIT_S = 20     # quotes waits at most this long for the API's live price round of the minute (quotes_live) before going on as after a Dhan failure
QUOTES_DHAN_S = 90             # the Dhan batch phase; slower than this, the run goes on with FinEdge as for a Dhan error
QUOTES_COMPANY_S = 30          # one company (read, live score, write); a slower one is left for a later run (the cursor comes back to it)
# 24 Dec 2026 (the coordinator, member-visible: prices stood at 10:31 IST for hours with the market open while the price jobs said "ok"): a quote
# run that reached at least QUOTES_SILENT_MIN companies with a stored summary and a price, in market hours, and changed none of them stored nothing
# newer (the provider answering with the prices held, or every fallback older than the price held): it is recorded as a failure, never a silent ok.
QUOTES_SILENT_MIN = 200
QUOTES_LAST: Dict[str, Any] = {}       # the last run's counts (reached, priced, updated, total), read by the command to give its verdict


def _now_utc() -> "datetime":
    from datetime import datetime as _dt, timezone as _tz
    return _dt.now(_tz.utc)


QUOTES_VERDICT_FROM = (9, 45)   # no verdict in the first 30 minutes after the 09:15 open (the provider's first ticks come in over that time)


def _trade_day(as_of: Any) -> Optional[str]:
    """The Indian trading day (ISO date) of a quote's trade time; a time with no offset is Indian time; None when it cannot be read. Pure."""
    if not as_of:
        return None
    try:
        from datetime import datetime as _dt
        from .jobs.schedule import IST
        t = _dt.fromisoformat(str(as_of).replace("Z", "+00:00"))
        t = t.replace(tzinfo=IST) if t.tzinfo is None else t.astimezone(IST)
        return t.date().isoformat()
    except (TypeError, ValueError):
        return None


def quotes_verdict(stats: Dict[str, Any], now: "datetime") -> Optional[str]:
    """The failure line of a quote run that stored nothing newer while the exchange was trading, or None. Pure: tested.
    It fires only when all hold: a weekday in market hours from QUOTES_VERDICT_FROM (30 minutes after the open); QUOTES_SILENT_MIN or more companies
    priced and none changed; and most of those quotes carry a trade time from TODAY (the exchange traded today). On an exchange holiday, a
    market-wide halt or before the first ticks the quotes carry an older trade time, so it never fires there (no holiday is guessed: the
    quotes' own trade times say whether the exchange traded). Such a run gets a plain note instead (quotes_note)."""
    from datetime import time as _time
    from .jobs.schedule import ist, market_open
    priced, updated = int(stats.get("priced") or 0), int(stats.get("updated") or 0)
    if priced < QUOTES_SILENT_MIN or updated or not market_open(now):
        return None
    i = ist(now)
    if i.time() < _time(*QUOTES_VERDICT_FROM):
        return None
    today = int((stats.get("tradeDays") or {}).get(i.date().isoformat(), 0))
    if today * 2 < priced:
        return None
    return (f"failed: stored nothing newer: {priced} companies had a stored price and a quote traded today ({today}) in market hours, and none of "
            f"the {int(stats.get('reached') or 0)} reached changed (a write skipped, or the price compared from the wrong field)")


def quotes_note(stats: Dict[str, Any], now: "datetime") -> Optional[str]:
    """A plain line (not a failure) when a market-hours run changed nothing and its quotes carry no trade time from today: an exchange holiday,
    a halt, or a provider answering with an older session's prices. Pure: tested."""
    from .jobs.schedule import ist, market_open
    priced, updated = int(stats.get("priced") or 0), int(stats.get("updated") or 0)
    if priced < QUOTES_SILENT_MIN or updated or not market_open(now) or quotes_verdict(stats, now):
        return None
    days = stats.get("tradeDays") or {}
    newest = max(days) if days else "none"
    return (f"note: {priced} companies priced in market hours, none changed, newest trade day in the quotes {newest} "
            f"(today {ist(now).date().isoformat()}): an exchange holiday, a halt, or the provider's prices are from an older session")


def listing_verdict(res: Any) -> Optional[str]:
    """The failure line of a listing refresh that stored nothing (the provider's market-wide list refused as too short), or None. Pure: tested."""
    if isinstance(res, dict) and res.get("refused"):
        return (f"failed: listing refused: the provider sent {res.get('quotes')} quotes for {res.get('listed')} listed companies; "
                "nothing stored, the last good rows are kept")
    return None


QUOTES_PROGRESS_S = 60         # a progress line this often in a scheduled run, so the supervisor's hang check (it reads the log) sees it working


def one_market_cap(summary: Dict[str, Any]) -> None:
    """The stored summary's market caps follow its live quote. The profile card always did; since task #631 DC1 (UI/UX audit, 9 Dec 2026: "Reliance market
    cap shows three values: 17.83 L Cr (page header), 17.90 L Cr (screener), 18,08,624 crore (page meta description)") the key metric marked "Today"
    does too. It is what the company page's description and questions (seo.py), the PDF and FinLit AI's company card read, and it had kept the
    figure of the day the report was built while the header moved with the price. A key metric with any other period is left as it is."""
    from . import capmove, settled_shares
    if settled_shares.on_summary(summary, (summary.get("profile") or {}).get("symbol")):      # task #935: a share count settled from the company's filing
        return
    hold = (summary.get("quote") or {}).get("capHold")
    if hold:                                                                                  # task #935: the days of a bonus or split
        if isinstance(summary.get("profile"), dict):
            capmove.on_profile(summary["profile"], hold)
        for m in summary.get("keyMetrics") or []:
            if isinstance(m, dict) and m.get("key") == "market_cap":
                m["value"] = None
        return
    cap = (summary.get("quote") or {}).get("marketCapCr")
    if not cap:
        return
    if isinstance(summary.get("profile"), dict):
        summary["profile"].pop("marketCapNote", None)        # a row that ended: its words go with it
        summary["profile"]["marketCapCr"], summary["profile"]["marketCapSource"] = cap, "quote"
        old_count = capmove.count_note(summary["quote"])
        if old_count:
            summary["profile"]["marketCapNote"] = old_count
    for m in summary.get("keyMetrics") or []:
        if isinstance(m, dict) and m.get("key") == "market_cap" and m.get("period") == "Today":
            m["value"] = cap


def fallback_not_older(new_as_of: Optional[str], held_as_of: Optional[str]) -> bool:
    """For #899: may a fallback quote (asked when Dhan has no plausible price) be written over the quote held? Only when its trade time is known
    and not older than the held quote's (a held quote with no time gives way). A fallback with no time, or one that cannot be read, never is. Pure: tested.
    Task #923: the same rule every report build uses (normalize/market.not_older); a time with no offset is Indian time, a date alone its close."""
    from .normalize.market import not_older
    return not_older(new_as_of, held_as_of)


PRUNE_KEEP_DEFAULT = 2500


def prune_keep(env) -> int:
    """How many top-ranked companies prune always keeps (for #899, 21 Dec 2026). It was INGEST_LIMIT (500 on the server): every company beyond the
    500 that nobody opened lately lost its stored report, 484 of the top 2,500 had none, and the nightly ingest and the on-demand lane rebuilt them
    only for prune to drop them again. Prune's own setting PRUNE_KEEP, else PRUNE_KEEP_DEFAULT, never below INGEST_LIMIT (the nightly ingest's set,
    which stays as it is). Pure: tested."""
    def num(name: str) -> int:
        try:
            return int(env.get(name) or 0)
        except (TypeError, ValueError):
            return 0
    return max(num("PRUNE_KEEP") or PRUNE_KEEP_DEFAULT, num("INGEST_LIMIT"))


async def refresh_quotes(client: FinEdgeClient, store: Store, symbols: Optional[List[Tuple[str, str]]] = None, dhan_client=None,
                         budget_s: Optional[float] = None) -> int:
    """Patch the live quote into each summary without re-fetching fundamentals.

    With Dhan set up, every matched company's quote comes from a few batch calls (1,000 companies each); a company Dhan does not match,
    does not answer for, or answers implausibly for (previous close more than 25% from the price held) is asked of FinEdge as before.

    With `budget_s` (the scheduled job) the work is split so every run finishes inside its time limit: a few companies at a time, starting where the last
    run stopped, and no new company after `budget_s` seconds; the companies not reached are the first of the next run (the job runs every minute or
    so), so every company is updated in turn. Before this, one run tried all of them at once and timed out every time once about 5,800 had a report."""
    items = symbols or await store.quote_symbols()
    started = time.monotonic()
    start_at = 0
    if budget_s is not None and items:
        try:
            start_at = int(await store.redis.get(QUOTES_CURSOR_KEY) or 0) % len(items)
        except Exception:
            start_at = 0
        items = items[start_at:] + items[:start_at]
    updated = 0
    priced_n = 0                 # companies with a stored summary and a usable price this run (QUOTES_LAST, quotes_verdict)
    trade_days: Dict[str, int] = {}    # the trading day of each such quote's trade time (quotes_verdict: did the exchange trade today?)
    touched: List[Tuple[str, str]] = []
    live_scores: List[dict] = []
    batch: Dict[str, dict] = {}
    bounded = budget_s is not None
    phase: Dict[str, float] = {}

    def say(msg: str) -> None:   # the scheduled run's own log: stdout is what the supervisor keeps and reads
        if bounded:
            print(f"quotes: {msg}", flush=True)

    from .store import mixed_shares
    mixed = await mixed_shares(store)      # task #936: shares the provider's quote can mistake for the company's other share
    t0 = time.monotonic()
    shared = False               # 29 Dec 2026: this run's prices came from the API's live price round (livequote), not from its own Dhan calls
    if dhan_client is not None and dhan_client.configured and items:
        from . import dhan, livequote, quotes_live
        syms = sorted({s for s, _ in items})
        # 29 Dec 2026 (for #899): in market hours the API's live price round (quotes_live) shares every company's price each minute. A round shared within
        # quotes_live.FRESH_S is read from the shared store, not asked of Dhan again; else this run claims the minute's round (one Dhan batch round
        # a minute for both jobs) and asks Dhan as before; if another job holds the round, its prices are read once it has shared them (at most
        # QUOTES_ROUND_WAIT_S), else this run goes on as after a Dhan failure. If that round does not run or fails, nothing here changes.
        if await quotes_live.fresh_round_at(store.redis):
            batch, shared = await livequote.read(store.redis, syms), True
        elif not await quotes_live.claim_round(store.redis, "quotes"):
            for _ in range(QUOTES_ROUND_WAIT_S):
                await asyncio.sleep(1)
                if await quotes_live.fresh_round_at(store.redis):
                    batch, shared = await livequote.read(store.redis, syms), True
                    break
        else:
            try:   # task #338: every company's latest price is shared at once (finlit/livequote.py), before the slow per-company writes below
                coro = quotes_live.share_round(store, dhan_client, syms)
                batch, written = await (asyncio.wait_for(coro, QUOTES_DHAN_S) if bounded else coro)
                say(f"{written} latest prices shared")
            except asyncio.TimeoutError:
                log.warning("Dhan quotes took longer than %d s, using FinEdge for all in this run", QUOTES_DHAN_S)
                say(f"Dhan did not answer within {QUOTES_DHAN_S} s; this run uses FinEdge")
            except dhan.DhanError as e:
                log.warning("Dhan quotes unavailable, using FinEdge for all: %s", e)
            except Exception:
                log.exception("Dhan quotes failed, using FinEdge for all")
        if shared:
            say(f"{len(batch)} latest prices read from this minute's shared round (the API's live price round)")
    phase["dhan"] = time.monotonic() - t0

    from . import capmove

    async def one(symbol: str, statement: str):
        nonlocal updated
        cached = await store.get_section(symbol, statement, "summary")
        if not cached:
            return
        summary = jsonx.loads(cached[0])
        old = summary.get("quote") or {}
        live, caps = batch.get(symbol), {}
        if live is not None and shared:
            from .livequote import newer
            if not newer(live, old):           # 28 Dec 2026: a shared price never goes over a newer one held, whoever wrote it
                return
        if live is not None:
            from .dhan import plausible
            if symbol not in mixed and not plausible(live, old):      # a mixed share's held price may be the other share's; its Dhan match is its own symbol
                log.warning("Dhan quote for %s is far from the price held (%s vs %s); using FinEdge", symbol, live.get("previousClose"), old.get("price"))
                live = None
            else:
                live = dict(live)
                if symbol in mixed:
                    old = old if old.get("ownShare") else market.first_own(old)
                    live["ownShare"] = True
                caps = capmove.moved(old, live["price"], live.get("asOf"))     # shares do not change intraday: the value moves with the price, but not over a bonus or split
                if old.get("high52") and live.get("high") and live["high"] > old["high52"]:
                    live["high52"] = live["high"]
                if old.get("low52") and live.get("low") and live["low"] < old["low52"]:
                    live["low52"] = live["low"]
        if live is None:
            if symbol in mixed:             # the price held stays, with its own time
                return
            try:
                live = market.quote(await client.get("/quote", {"symbol": symbol}, timeout=5), symbol)
            except FinEdgeError:
                return
            if old.get("price") and not fallback_not_older(live.get("asOf"), old.get("asOf")):
                # for #899 (21 Dec 2026): after FinEdge ends the fallback may be FinLit's frozen copy or an old platform snapshot, a real-looking
                # but older price; it is never written over the price held (stale with its own time is right, an older price is wrong)
                log.warning("quote fallback for %s is not newer than the price held (%s vs %s); kept", symbol, live.get("asOf"), old.get("asOf"))
                return
            live = market.newest_count(live, live, old)
            caps = {k: live[k] for k in capmove.CAP_KEYS if live.get(k) is not None}
            if old.get("actionDays"):
                caps.setdefault("actionDays", old["actionDays"])
            # task #935: a fallback without a market value moves the held one, never leaves it beside a new price
        if not live.get("price"):
            return
        nonlocal priced_n
        priced_n += 1
        d = _trade_day(live.get("asOf"))
        if d:
            trade_days[d] = trade_days.get(d, 0) + 1
        if old.get("price") == live["price"]:   # unchanged price: nothing to rewrite (the trade time alone is not worth a write)
            return
        summary["quote"] = capmove.lay({**old, **{k: v for k, v in live.items() if v is not None}}, caps)
        if live.get("changePct") is None:   # a closing price comes without a day's change: never the change of an earlier price beside it
            from .livequote import keep_change
            keep_change(summary["quote"], old, live)
        summary["quote"].pop("changeNote", None)
        capmove.day_change(summary["quote"])       # task #935: no change over a bonus or split
        one_market_cap(summary)   # one market cap on the page: the profile card and the "Today" key metric follow the quote
        for k in ("upperCircuit", "lowerCircuit"):   # a price band belongs to the quote it came with: never an older day's band beside a newer price
            if live.get(k) is None:
                summary["quote"].pop(k, None)
        if scored + len(live_scores) < scorelive.cohort_max():   # (a cap for the whole run, across slices) the price-driven part of the FinLit IQ follows the price (same function as the full build)
            fields = await scorelive.apply_live_price(store, symbol, statement, summary)
            if fields:
                live_scores.append(fields)
        # handed to the follow-up BEFORE the save (22 Dec 2026): the save is where QUOTES_COMPANY_S can cut a company off, and cut off after the write
        # reached the database the price was stored while its screener numbers were never refreshed; a follow-up for a save that did not happen only
        # recomputes the numbers from the price held
        touched.append((symbol, statement))
        await store.save_snapshot(symbol, statement, {"summary": summary})
        updated += 1

    gate = asyncio.Semaphore(QUOTES_AT_ONCE)
    reached = 0

    slow = 0

    async def guarded(symbol: str, statement: str):
        nonlocal reached, slow
        async with gate:
            if budget_s is not None and time.monotonic() - started > budget_s:
                return
            reached += 1
            try:
                if bounded:
                    await asyncio.wait_for(one(symbol, statement), QUOTES_COMPANY_S)
                else:
                    await one(symbol, statement)
            except asyncio.TimeoutError:   # left for a later run, which comes back to it in turn
                slow += 1
                log.warning("quote update for %s took longer than %d s; left for a later run", symbol, QUOTES_COMPANY_S)
            except Exception:      # one company never stops the others
                log.exception("quote update failed for %s", symbol)

    async def follow_up():
        """What each updated price feeds: the live FinLit IQ rows and the screener's price-based numbers (P/E, market cap, returns, 52-week position)."""
        if live_scores:   # the screener reads the same numbers the stock page now shows
            try:
                await store.update_live_scores(list(live_scores))
            except Exception:
                log.exception("live FinLit IQ rows were not stored")
            live_scores.clear()
        if touched:
            try:
                from .screener.jobs import refresh_metrics_for
                await refresh_metrics_for(store, list(touched))
            except Exception:
                log.exception("screener metrics were not refreshed after the quote update")
            touched.clear()

    # 17 November 2026: the follow-up used to run once, after every price, and outside the budget: with ~3,000 prices updated it ran past the job's
    # 10-minute limit, the job was killed ("timeout" every run) and the screener numbers of that run were never stored. Now a slice of companies is
    # priced and followed up before the next slice starts, and the budget covers both, so a run ends at most one slice after the budget.
    async def progress():
        while True:
            await asyncio.sleep(QUOTES_PROGRESS_S)
            say(f"{reached} of {len(items)} companies reached, {updated} updated, {time.monotonic() - started:.0f} s")

    scored = 0
    priced = followed = 0.0
    ticker = asyncio.create_task(progress()) if bounded else None
    try:
        for i in range(0, len(items), QUOTES_SLICE):
            if budget_s is not None and time.monotonic() - started > budget_s:
                break
            t0 = time.monotonic()
            await asyncio.gather(*(guarded(s, st) for s, st in items[i:i + QUOTES_SLICE]))
            scored += len(live_scores)
            t1 = time.monotonic()
            await follow_up()
            priced += t1 - t0
            followed += time.monotonic() - t1
    finally:
        if ticker:
            ticker.cancel()
    phase["prices"], phase["follow-up"] = priced, followed
    if budget_s is not None and items:
        try:
            await store.redis.set(QUOTES_CURSOR_KEY, str((start_at + reached) % len(items)), ex=86400)
        except Exception:
            pass
        if reached < len(items):
            log.info("quotes: reached %d of %d companies in this run; the next run starts with the rest", reached, len(items))
    QUOTES_LAST.clear()
    QUOTES_LAST.update(reached=reached, priced=priced_n, updated=updated, total=len(items), tradeDays=dict(trade_days))
    say(f"done in {time.monotonic() - started:.0f} s: {updated} updated, {reached} of {len(items)} companies reached"
        + (f", {slow} too slow (a later run)" if slow else "") + "; phases " + ", ".join(f"{k} {v:.1f} s" for k, v in phase.items()))
    return updated


async def _retry_dropped(store: Store, results: List[dict], attempts: int = 2) -> None:
    """A report somebody asked for that failed only because the provider did not answer is put back in the queue (twice at most), so the
    visitor's wait ends in a report instead of an error. Rejections and companies the provider does not have are not retried."""
    again = []
    for r in results:
        if "retry" in r:   # decided where the failure happened (ingest_essential), so the waiting page was never told "failed" in between
            if r["retry"]:
                again.append(r["symbol"])
            continue
        if r.get("status") != "failed" or "did not answer" not in str((r.get("errors") or {}).get("error", "")):
            continue
        key = f"ingest:retry:{r['symbol']}"
        try:
            n = int(await store.redis.incr(key)); await store.redis.expire(key, 900)
        except Exception:
            n = attempts + 1
        if n <= attempts:
            again.append(r["symbol"])
    if again:
        await asyncio.sleep(1.5)
        for sym in again:
            try:   # the page that waits keeps waiting for this second try instead of being told it failed
                await store.redis.set(f"pending:{sym}:consolidated", 1, ex=300)
                await store.redis.delete(f"ingest:fail:{sym}:consolidated")
            except Exception:   # nosec B110
                pass
            await store.enqueue(sym, "consolidated")


async def _usable_report(store: Store, symbol: str, statement: str) -> bool:
    """True when a complete, current report is stored (a refresh then keeps showing it while it is rebuilt; nothing is replaced by a partial one)."""
    try:
        hit = await store.get_section(symbol, statement, "summary")
        if hit is None:
            return False
        meta = jsonx.loads(hit[0])
        return bool((meta.get("quote") or {}).get("price")) and int((meta.get("meta") or {}).get("version") or 0) >= snapshot.SNAPSHOT_VERSION and not (meta.get("meta") or {}).get("partial")
    except Exception:
        return False


async def serve_one(client: FinEdgeClient, store: Store, symbol: str, statement: str, extras: "asyncio.Semaphore", background: set) -> dict:
    """One report somebody is waiting for. A company with no usable report is built key numbers first (the waiting page is released as soon as they
    are stored) and the rest follows in the background; a refresh of a good report is a plain full load."""
    if await _usable_report(store, symbol, statement):
        return await ingest_one(client, store, symbol, statement)
    try:
        result, bundle = await asyncio.wait_for(ingest_essential(client, store, symbol, statement), FIRST_PAINT_TIMEOUT_S)
    except asyncio.TimeoutError:
        # The provider kept answering "too many requests": the lane is freed for the next visitor and this page is told at once, not left waiting.
        log.warning("ingest %s %s first paint: no answer within %.0f s", symbol, statement, FIRST_PAINT_TIMEOUT_S)
        await _after_load(store, symbol, statement)
        await _record_failure(store, symbol, statement, "failed", {})
        return {"symbol": symbol, "status": "failed", "errors": {"error": f"timed out after {FIRST_PAINT_TIMEOUT_S:.0f} s"}, "retry": False}
    if bundle is not None:
        async def rest():
            async with extras:
                await ingest_rest(client, store, symbol, statement, bundle)
        task = asyncio.create_task(rest())
        background.add(task)
        task.add_done_callback(background.discard)
    return result


async def _visitor_waits(store: Store, items: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """Task #916: of the claimed companies, those a visitor is waiting for right now (the API sets pending:<symbol>:<statement> for every build it waits
    on; a background refresh from the refresh lane has none). Redis trouble counts as waiting, as before."""
    out = []
    for sym, st in items:
        try:
            if await store.redis.exists(f"pending:{sym.upper()}:{st}"):
                out.append((sym, st))
        except Exception:
            out.append((sym, st))
    return out


async def drain_queue(client: FinEdgeClient, store: Store, loop: bool = False, idle_seconds: float = 0.5, recheck_seconds: float = QUEUE_RECHECK_S,
                      lanes: int = ONDEMAND_LANES) -> int:
    """With loop=True the idle wait watches a Redis flag set by enqueue, and looks at Postgres only when the flag is up (or every
    `recheck_seconds` as a safety net). Polling Postgres every couple of seconds would keep a serverless database awake all day.
    The loop does not look at start-up either (a restart would wake the database for nothing): items left over from before are taken at the first
    recheck (QUEUE_RECHECK_SECONDS, 2 minutes). Once it takes work it keeps taking it, without a new flag, until the queue is empty; the newest request
    goes first (store.claim), because that is the company a visitor is looking at now.

    THE PRIORITY LANE. Reports visitors wait for are served by `lanes` (2) independent lanes, each taking the next waiting company the moment it is
    free, so nobody queues behind a slow company. This loop is its own process: it does not take the heavy-load lock, the memory gate or the admin
    "heavy loads" switch of the bulk jobs, which in turn step aside while a visitor waits (the VISITOR_WAITING flag). Companies pre-warmed from a
    report's peers (the low queue) are taken only when no visitor is waiting."""
    total, last_db, more = 0, (time.monotonic() if loop else float("-inf")), False
    active: set = set()
    background: set = set()
    extras = asyncio.Semaphore(ONDEMAND_EXTRAS)

    async def lane(sym: str, st: str):
        try:
            try:
                res = await asyncio.wait_for(serve_one(client, store, sym, st, extras, background), LANE_TIMEOUT_S)
            except asyncio.TimeoutError:
                log.warning("on-demand load of %s %s: no result within %.0f s, lane freed", sym, st, LANE_TIMEOUT_S)
                await _after_load(store, sym, st)
                return
            await _retry_dropped(store, [res])
            await store.invalidate_search()
        except Exception:
            log.exception("on-demand load of %s failed", sym)

    serving: set = set()      # the visitor lanes now running (not the pre-warm one): while any runs, the bulk jobs' flag is kept up
    flag_at = [0.0]

    def start(items, low: bool = False, refresh: bool = False):
        for sym, st in items:
            task = asyncio.create_task(lane_low(sym, st) if low else lane(sym, st))
            active.add(task)
            task.add_done_callback(active.discard)
            if not low and not refresh:   # task #916: a background refresh holds a lane but does not keep the bulk jobs waiting
                serving.add(task)
                task.add_done_callback(serving.discard)
                flag_at[0] = time.monotonic()

    async def lane_low(sym: str, st: str):
        PREWARM.set(True)   # #899: nobody waits for a pre-warm build, so its FinEdge calls are not marked live (this task only)
        try:
            if not await _usable_report(store, sym, st):
                res = await ingest_one(client, store, sym, st, low=True)   # nobody is waiting: a plain full load, at low priority
                await _retry_dropped(store, [res], attempts=0)
        except Exception:
            log.exception("pre-warm of %s failed", sym)

    try:
        while True:
            free = lanes - len(active)
            if free > 0:
                if loop and not more and time.monotonic() - last_db < recheck_seconds:
                    try:
                        flagged = await store.redis.exists(store.QUEUE_FLAG)
                    except Exception:
                        flagged = True  # Redis trouble: fall back to asking Postgres
                else:
                    flagged = True
                if flagged:
                    last_db = time.monotonic()
                    if loop:
                        try:
                            await store.redis.delete(store.QUEUE_FLAG)  # before claiming: an enqueue that arrives meanwhile raises it again
                        except Exception:   # nosec B110
                            pass
                    items = await store.claim(free)
                    # The queue may hold more than the free lanes took: keep taking without waiting for another flag (the flag was cleared above,
                    # and before this the rest stayed stranded until some other visitor queued a company, which also meant the oldest went first).
                    more = len(items) >= free
                    if items:
                        log.info("claimed %s (lanes busy %d of %d)", ", ".join(f"{a}/{b[:4]}" for a, b in items), len(active) + len(items), lanes)
                        waited = await _visitor_waits(store, items)
                        if waited:
                            try:
                                await store.redis.set(store.READER_FLAG, 1, ex=120)   # tells the bulk jobs to wait while these are prepared
                            except Exception:   # nosec B110
                                pass
                        total += len(items)
                        start([it for it in items if it in waited])
                        start([it for it in items if it not in waited], refresh=True)
                        continue   # more may be waiting and a lane may still be free
                    if not active:
                        try:
                            await store.redis.delete(store.READER_FLAG)   # nobody waits any more: the bulk jobs go on at once
                        except Exception:   # nosec B110
                            pass
                if not active and hasattr(store, "claim_low"):   # idle: the pre-warm queue (one at a time, only when no visitor waits)
                    try:
                        low = await store.claim_low(1) if (not loop or await store.redis.exists(store.LOW_FLAG)) else []
                        if not low and loop:
                            await store.redis.delete(store.LOW_FLAG)
                    except Exception:
                        low = []
                    if low:
                        start(low, low=True)
                        continue
            if serving and time.monotonic() - flag_at[0] > 30:   # a build can outlast the flag's 120 s: renewed while a visitor still waits
                flag_at[0] = time.monotonic()
                try:
                    await store.redis.set(store.READER_FLAG, 1, ex=120)
                except Exception:   # nosec B110
                    pass
            if active:
                await asyncio.wait(set(active), timeout=(idle_seconds if loop else (30.0 if serving else None)), return_when=asyncio.FIRST_COMPLETED)
                continue
            if not loop:
                if background:
                    await asyncio.gather(*list(background), return_exceptions=True)
                return total
            await asyncio.sleep(idle_seconds)
    finally:
        for t in list(active):
            t.cancel()


async def _cited(store: Any) -> List[str]:
    """The companies a live deep report cites (learn/cited.py); empty when they cannot be read (the order is then the one before)."""
    try:
        from .learn import cited
        pool = getattr(store, "pool", None)
        if pool is None:
            return sorted(cited.seed_cited())
        async with pool.acquire() as conn:
            return await cited.live_cited(conn)
    except Exception:
        log.exception("ingest-all: the deep reports' cited companies could not be read; the order without them")
        return []


def failure_text(exc: BaseException) -> str:
    """A failed load's reason (ingest_runs.errors.error): the exception's own words, or its class when it has none (22 Dec 2026, for #899:
    /api/jobs/ingest counted 340 of 502 failures in 7 days as "no reason recorded": a TimeoutError raised with no message). Pure: tested."""
    return (" ".join(str(exc).split()) or type(exc).__name__)[:500]


INGEST_COMPANY_TIMEOUT_S = 150.0   # one company never holds ingest-all longer than this (as score-all)
# 23 Dec 2026 (for #899): a company whose last run was cut at the cap above (its row says "timed out after ...", Store.timed_out) gets this on its
# next try. Measured: VINATIORGA's build is 65 provider calls, and the 04:29Z run's client made one call every 3.1 s while throttled: 65 x 3.1 s
# is about 200 s; 240 s leaves a fifth more, and the run's own deadline still bounds it.
INGEST_COMPANY_TIMEOUT_LONG_S = 240.0


async def ingest_all(client: FinEdgeClient, store: Store, statement: str = "consolidated", hours: int = 24, limit: Optional[int] = None,
                     parallel: int = 3, chunk: int = 30, max_minutes: Optional[float] = None) -> dict:
    """Fill (or refresh) every company in the universe, in chunks, so a long run can be stopped and restarted safely:
    each restart picks up whatever has no snapshot yet. Never-loaded companies go first.

    With `max_minutes` the run stops itself at that budget (looked at before every company, each company capped at INGEST_COMPANY_TIMEOUT_S) and
    ends normally, so the job is recorded as finished and the rest is taken by the next run. Without it (14 Nov 2026) every night's run tried all
    ~5,800 stale companies, reached the job's hard limit, was killed mid-chunk and never recorded a success, so the job showed overdue for days."""
    # 22 Dec 2026 (for #899): with a top set, the companies up to prune's kept rank that have no stored report are loaded after it
    keep = prune_keep(os.environ) if limit is not None else None
    # and (for #899, the coordinator) an unbuilt company a live deep report cites goes first of all, by rank (learn/cited.py)
    first = await _cited(store) if keep else []
    pending = await (store.pending_symbols(statement, hours, limit, keep=keep, first=first) if keep else store.pending_symbols(statement, hours, limit))
    if first:
        log.info("ingest-all: %d companies cited by a live deep report are looked at first when unbuilt", len(first))
    log.info("ingest-all: %d companies to load (%s)", len(pending), statement)
    STEPPED_ASIDE.update(seconds=0.0, times=0)
    gap_rows = await _learn_gap(store, statement, limit, pending)
    gap = [s for s, _ in gap_rows]
    if gap:
        # the cited companies pending_symbols put first stay first ("before everything else"); the gap set's share comes right after them
        lead = len(list(itertools.takewhile(set(first).__contains__, pending)))
        pending = pending[:lead] + gap[:LEARN_GAP_PER_RUN] + pending[lead:] + gap[LEARN_GAP_PER_RUN:]
        log.info("ingest-all: Learn gap set: %d companies with no stored report (%d named by a deep report, %d of Full-report groups, %d of A3-extra "
                 "groups); the first %d go first this run", len(gap), sum(1 for _, k in gap_rows if k == "named"),
                 sum(1 for _, k in gap_rows if k == "report"), sum(1 for _, k in gap_rows if k == "extra"),
                 min(len(gap), LEARN_GAP_PER_RUN))
    gap_set = set(gap)
    gap_out: Dict[str, List[str]] = {"ok": [], "notHeld": [], "failed": []}
    lenders_before = await _lenders_pending(store, statement, limit)
    fin_before = await _count(store, "financials_missing", statement, limit)
    done = {"ok": 0, "warnings": 0, "rejected": 0, "failed": 0}
    refused = RefusedCount()
    deadline = time.monotonic() + max_minutes * 60 if max_minutes is not None else None
    tried = 0
    for i in range(0, len(pending), chunk):
        if deadline is not None and time.monotonic() > deadline:
            log.info("ingest-all: time budget used, the rest waits for the next run")
            break
        batch = pending[i:i + chunk]
        skipped = 0
        kw = {"deadline": deadline, "company_timeout_s": INGEST_COMPANY_TIMEOUT_S} if deadline is not None else {}
        if kw:
            try:
                kw.update(long_for=await store.timed_out(statement, batch), long_timeout_s=INGEST_COMPANY_TIMEOUT_LONG_S)
            except Exception:   # noqa: BLE001 - the long cap is a help, never a reason to stop the run
                log.warning("ingest-all: the companies last cut at the cap were not read", exc_info=True)
        for r in await ingest_many(client, store, [(s, statement) for s in batch], parallel=parallel, yield_to_readers=True, **kw):
            if r["status"] == "skipped":
                skipped += 1
                continue
            done[r["status"]] = done.get(r["status"], 0) + 1
            refused.add(r)
            if r.get("symbol") in gap_set:
                gap_out[learn_gap_outcome(r)].append(r["symbol"])
        tried += len(batch) - skipped
        log.info("ingest-all: %d / %d  %s  (%d upstream calls, %d throttled, pace %.1f s, stood aside for visitors %.0f s in %d waits)",
                 tried, len(pending), done, client.calls, getattr(client, "throttled", 0), getattr(client, "pace", 0.0) or 0.0,
                 STEPPED_ASIDE["seconds"], STEPPED_ASIDE["times"])
    await store.invalidate_search()   # once at the end: each drop makes the next visitor read the whole name list from Postgres again
    lenders_after = await _lenders_pending(store, statement, limit)
    fin_after = await _count(store, "financials_missing", statement, limit)
    out = {**done, "tried": tried, "waiting": len(pending) - tried, "throttled": getattr(client, "throttled", 0),
           "stoodAsideS": round(STEPPED_ASIDE["seconds"]), **refused.summary()}
    if gap:
        out["learnGap"] = {"queued": len(gap), **{k: len(v) for k, v in gap_out.items()}, "notHeldSymbols": gap_out["notHeld"]}
        if gap_out["notHeld"]:
            # for the gap notes (the coordinator, 22 Dec 2026): "not held: the provider has no figures for this BSE-only company"
            log.warning("ingest-all: Learn gap set, not held (the provider has no figures for these BSE-only companies): %s", ", ".join(gap_out["notHeld"]))
        if gap_out["failed"]:
            log.warning("ingest-all: Learn gap set, not loaded this run (asked again after %d h): %s", Store.LEARN_GAP_RETRY_H, ", ".join(gap_out["failed"]))
    if fin_before is not None:
        out["financialsMissing"] = {"before": fin_before, "after": fin_after}
        log.info("ingest-all: top-set companies with a summary but no financials section: before %s, after %s", fin_before, fin_after)
    if lenders_before is not None:
        out["lendersPending"] = {"before": lenders_before, "after": lenders_after}
        log.info("ingest-all: lenders still before #1845 (no lenderOp): before %s, after %s", lenders_before, lenders_after)
    return out


# 22 Dec 2026 (the coordinator): the Learn gap set (Store.learn_gap_symbols, at most LEARN_GAP_LIMIT) gets the first LEARN_GAP_PER_RUN places of each
# night's run, ahead of the top set (24 Dec 2026, the coordinator: right after the cited companies, which go before everything else). Strictly after the top set it would never start: the top set alone is more than a night's budget (ranks 1-500
# were a median 46 h old on 21 Dec), so the run never reaches its end. The rest of the gap set follows the top set; the run's length and budget are
# unchanged, the share only decides which companies the same budget loads first. 300 companies at 100 a night: three nights.
LEARN_GAP_PER_RUN = int(os.environ.get("LEARN_GAP_PER_RUN") or 100)


def learn_gap_outcome(r: dict) -> str:
    """Which list a gap company's result goes to: "ok" (loaded, warnings included), "notHeld" (a numeric BSE-only code the provider refused or
    has no figures for: the gap notes say "not held: the provider has no figures for this BSE-only company") or "failed" (anything else: asked
    again after Store.LEARN_GAP_RETRY_H). Pure."""
    if r.get("status") in ("ok", "warnings"):
        return "ok"
    if str(r.get("symbol") or "").isdigit() and r.get("status") in ("rejected", "failed"):
        return "notHeld"
    return "failed"


async def _learn_gap(store, statement: str, limit: Optional[int], pending: List[str]) -> List[Tuple[str, str]]:
    """The Learn gap set not already pending, as [(symbol, kind)] in load order; [] when the store cannot give it or there is no top-set limit.
    Never raises."""
    get = getattr(store, "learn_gap_symbols", None)
    if get is None or limit is None:
        return []
    try:
        have = set(pending)
        return [(s, k) for s, k in await get(statement, limit) if s not in have]
    except Exception:   # noqa: BLE001 - the gap set never stops the night's load
        log.warning("ingest-all: Learn gap set not read", exc_info=True)
        return []


async def _count(store, name: str, statement: str, limit: Optional[int]) -> Optional[int]:
    """One of the store's counts for the run's log and result (financials_missing); None when the store cannot tell. Never raises."""
    count = getattr(store, name, None)
    if count is None:
        return None
    try:
        return await count(statement, limit)
    except Exception:   # noqa: BLE001 - a count never stops the run
        log.warning("ingest-all: %s not read", name, exc_info=True)
        return None


async def _lenders_pending(store, statement: str, limit: Optional[int]) -> Optional[Dict[str, int]]:
    """Task #789: the count of non-bank lenders still on the basis before #1845, inside and outside the top set; None when the store cannot tell."""
    count = getattr(store, "lender_rebuilds_pending", None)
    if count is None:
        return None
    try:
        return await count(statement, limit)
    except Exception:   # noqa: BLE001 - a count never stops the run
        log.warning("ingest-all: lender count not read", exc_info=True)
        return None


# The date check runs first (MATERIALIZED), so only reports not reloaded lately are parsed: parsing every stored report took longer than the pool's
# 10-second query limit on the server (15 Nov 2026, TimeoutError on the first run after the fix below).
SHORT_HISTORY_SQL = ("WITH stale AS MATERIALIZED (SELECT symbol, statement, generated_at, body FROM snapshots WHERE section = 'financials' "
                     "AND generated_at < now() - make_interval(secs => $1)) "
                     "SELECT symbol, statement, generated_at FROM stale "
                     "WHERE jsonb_array_length(body::jsonb #> '{yearly,pl,periods}') BETWEEN 1 AND 4 OR jsonb_array_length(body::jsonb #> '{yearly,cf,periods}') BETWEEN 1 AND 3 "
                     "OR jsonb_array_length(body::jsonb #> '{yearly,bs,periods}') BETWEEN 1 AND 4 "
                     "ORDER BY generated_at, symbol, statement LIMIT $2")
SHORT_HISTORY_QUERY_S = 120.0     # this one query's own limit (the pool's default is 10 s)
SHORT_HISTORY_MAX = 2000          # a 45-minute run reloads well under this many; the rest are taken next run, oldest first


async def refresh_short_history(client: FinEdgeClient, store: Store, days: float = 7.0, max_minutes: Optional[float] = None, parallel: int = 2) -> dict:
    """Reload the stored reports whose yearly statements cover four years or fewer, so the second source can add older years.

    Only reports not reloaded in the last `days` days are taken, oldest first, and a reload stamps the report's time, so each run carries on where
    the last one stopped. With `max_minutes` no company starts after that budget and each company is capped at INGEST_COMPANY_TIMEOUT_S, so the run
    ends normally and is recorded as finished. Before 15 Nov 2026 every run reloaded the whole list in name order with no budget: many companies
    listed recently really have four years or fewer, so the list never shrank, each run reached the job's 60-minute limit, was killed and started
    again at A, and the job had not finished since 31 Oct."""
    async with store.pool.acquire() as conn:
        due = await conn.fetch(SHORT_HISTORY_SQL, days * 86400.0, SHORT_HISTORY_MAX, timeout=SHORT_HISTORY_QUERY_S)
    log.info("short-history: %d reports with a short history not reloaded in %g days (oldest first, at most %d)", len(due), days, SHORT_HISTORY_MAX)
    deadline = time.monotonic() + max_minutes * 60 if max_minutes is not None else None
    kw = {"deadline": deadline, "company_timeout_s": INGEST_COMPANY_TIMEOUT_S} if deadline is not None else {}
    done: dict = {"ok": 0, "warnings": 0, "rejected": 0, "failed": 0, "skipped": 0}
    results = await ingest_many(client, store, [(r["symbol"], r["statement"]) for r in due], parallel=parallel, **kw) if due else []
    refused = RefusedCount()
    for r in results:
        done[r["status"]] = done.get(r["status"], 0) + 1
        refused.add(r)
        if r["status"] != "skipped":
            log.info("%-14s %-7s %6s ms  %s", r["symbol"], r["status"], r.get("ms", ""), r.get("errors") or r.get("error") or "")
    if results:
        await store.invalidate_search()
    waiting = done.pop("skipped")
    return {"due": len(due), **done, "waiting": waiting, **refused.summary()}


SCORE_COMPANY_TIMEOUT_S = 150.0   # one company (~21 provider calls) never holds score-all longer than this (as results_run.COMPANY_TIMEOUT_S)


async def score_all(client: FinEdgeClient, store: Store, limit: int = 1500, days: int = 7, parallel: int = 2, chunk: int = 30, max_minutes: float = 90.0) -> dict:
    """Give every listed company a score: those with none first, biggest first, then the oldest. Only the small score row is kept (see ingest_one slim),
    so all ~5,800 companies fit in the free database. A run is capped (`limit` companies, `max_minutes`) and resumable: the next run takes whatever is
    still missing, so the whole market is covered within a few nights and refreshed about weekly after that. The time cap is looked at before every
    company (not only between chunks) and each company is capped at SCORE_COMPANY_TIMEOUT_S, so a run with a slow provider ends near `max_minutes`
    instead of overrunning to the job's hard limit and being killed (13 Nov 2026: a 70-minute run was still going at 86 minutes)."""
    pending = await store.slim_pending(days, limit)
    log.info("score-all: %d companies to score", len(pending))
    done = {"ok": 0, "warnings": 0, "rejected": 0, "failed": 0}
    refused = RefusedCount()
    deadline = time.monotonic() + max_minutes * 60
    tried = 0
    for i in range(0, len(pending), chunk):
        if time.monotonic() > deadline:
            log.info("score-all: time budget used, the rest waits for the next run")
            break
        batch = pending[i:i + chunk]
        skipped = 0
        for r in await ingest_many(client, store, [(s, "consolidated") for s in batch], parallel=parallel, yield_to_readers=True, slim=True,
                                   deadline=deadline, company_timeout_s=SCORE_COMPANY_TIMEOUT_S):
            if r["status"] == "skipped":
                skipped += 1
                continue
            done[r["status"]] = done.get(r["status"], 0) + 1
            refused.add(r)
        tried += len(batch) - skipped
        log.info("score-all: %d / %d  %s  (%d upstream calls)", tried, len(pending), done, client.calls)
    try:
        await store.invalidate_search()
    except Exception:
        pass
    return {**done, "tried": tried, "waiting": len(pending) - tried, **refused.summary()}


async def results_candidates(store: Store, today: Optional[date] = None, max_age_days: int = 4, with_dates: bool = False) -> List:
    """Companies that have declared quarterly results within the last `max_age_days` and whose stored report is still on an older quarter (the
    results job's own work). The rule lives in results.candidates (24 Dec 2026), so the supervisor's work probe reads exactly the same rule."""
    from . import results
    return await results.candidates(store, today=today, max_age_days=max_age_days, with_dates=with_dates, refresh=True)


RESULTS_BATCH = 3            # companies rebuilt at a time (the time budget, the stop request and the progress note are looked at between batches)
RESULTS_PER_RUN = 120
RESULTS_BUDGET_FALLBACK_MIN = 16.0   # 80% of the registry's 20-minute max_runtime (results_run.budget_minutes reads the real figure)


async def _fair_order(store: Store, cands: List[Tuple[str, date]]) -> List[str]:
    """Symbols in the order they are asked: never asked first, then the longest unasked (3-hour bands), and only inside a band the bigger company first
    (`cands` arrives biggest first). Biggest-first alone starved every smaller company behind the same big ones when a run could not finish."""
    from . import results_run
    asked: Dict[str, Optional[float]] = {}
    try:
        raw = await store.redis.hmget(ASKED_KEY, [s for s, _ in cands]) if cands else []
        asked = {s: (float(v) if v else None) for (s, _), v in zip(cands, raw)}
    except Exception:   # nosec B110 - Redis down: the size order is the fallback
        pass
    now = time.time()
    keyed = [(results_run.fair_band(None if asked.get(s) is None else (now - asked[s]) / 3600), i, s) for i, (s, _) in enumerate(cands)]
    return [s for _, _, s in sorted(keyed)]


ASKED_KEY = "results:asked"      # symbol -> when the full rebuild last asked the provider about it (epoch seconds); only for the fair order


async def refresh_results(client: FinEdgeClient, store: Store, limit: int = RESULTS_PER_RUN, retry_minutes: int = 50, max_minutes: Optional[float] = None,
                          clock=time.monotonic) -> dict:
    """Run every 25 minutes: a company that has just reported is rebuilt from the provider, so its new quarter shows on the site within hours
    (the provider usually has it within a few hours of the filing). A company the provider has not updated yet is tried again later (see
    results.retry_minutes), and for up to four days after its declaration.

    Bounded, so the job is never killed by its limit: it stops by itself at `max_minutes` (default 80% of the job's max_runtime) or when asked to end
    (SIGTERM), between batches of RESULTS_BATCH; one batch never holds it longer than COMPANY_TIMEOUT_S; the pace of the client is capped
    (PACE_MAX_BOUNDED). The "asked recently" lock is taken per batch as it starts, so the companies a run did not reach are NOT locked out: they are the
    first in line next run (never asked first, then the longest unasked). It reports `left` and `stoppedBy` so the status page shows the progress."""
    from . import results, results_run
    from .finedge import PACE_MAX_BOUNDED
    started = clock()
    budget_s = (max_minutes if max_minutes is not None else results_run.budget_minutes("results", RESULTS_BUDGET_FALLBACK_MIN)) * 60
    deadline = started + budget_s
    if client is not None and hasattr(client, "pace_max"):
        client.pace_max = min(client.pace_max, PACE_MAX_BOUNDED)
    today = results.today_ist()
    cands = await results_candidates(store, with_dates=True)
    waits = {sym: results.retry_minutes(retry_minutes, declared, today) for sym, declared in cands}   # asked every run for two days, then less often: a late provider is not hammered
    todo: List[str] = []
    for sym in await _fair_order(store, cands):
        try:
            if await store.redis.exists(f"results:try:{sym}"):
                continue
        except Exception:   # nosec B110 - Redis down: the company is asked
            pass
        todo.append(sym)
    due = len(todo)
    todo = todo[:limit]
    done: Dict[str, Any] = {"candidates": due, "planned": len(todo), "tried": 0, "ok": 0, "failed": 0, "timedOut": 0}
    reasons: Dict[str, int] = {}
    failed_syms: Dict[str, str] = {}
    prog = results_run.Progress(store.redis, "refresh-results", budget_s, len(todo))
    stop = ""

    def failed(sym: str, reason: str, status: str):
        done["failed"] += 1
        failed_syms[sym] = reason
        kind = reason.split(" [")[0]
        reasons[kind[:100]] = reasons.get(kind[:100], 0) + 1
        return note_result_failure(store, sym, status, reason)

    for i in range(0, len(todo), RESULTS_BATCH):
        if results_run.Stop.requested:
            stop, done["stoppedBy"] = f"told to stop ({results_run.Stop.signal_name or 'signal'}) after {done['tried']} companies; the next run continues", "signal"
            break
        if clock() >= deadline:
            stop, done["stoppedBy"] = f"the time budget of {budget_s / 60:.0f} minutes was reached after {done['tried']} companies; the next run continues", "budget"
            break
        batch = todo[i:i + RESULTS_BATCH]
        for sym in batch:   # locked from here: this batch is being asked; the ones after it are not
            try:
                await store.redis.set(f"results:try:{sym}", 1, ex=waits.get(sym, retry_minutes) * 60)
                await store.redis.hset(ASKED_KEY, sym, str(time.time()))
            except Exception:   # nosec B110
                pass
        await prog.step(batch[0], f"rebuilding {', '.join(batch)} from the provider", done=done["tried"])
        done["tried"] += len(batch)
        try:
            rows = await asyncio.wait_for(ingest_many(client, store, [(s, "consolidated") for s in batch], parallel=RESULTS_BATCH, yield_to_readers=True), results_run.COMPANY_TIMEOUT_S)
        except asyncio.TimeoutError:
            done["timedOut"] += len(batch)
            for sym in batch:
                await failed(sym, f"provider did not answer within {results_run.COMPANY_TIMEOUT_S:g} s (skipped, asked again next run)", "failed")
            continue
        for r in rows:
            if r["status"] in ("ok", "warnings"):
                done["ok"] += 1
                await clear_result_failure(store, r["symbol"])
                await scorelive.enqueue_prism(store, r["symbol"], "consolidated")   # the FinLit IQ was stored with the rebuild; the Prism rating follows within minutes
                continue
            # why a rebuild did not store: rejected by the quality gate (which check), or the provider did not answer (which part)
            await failed(r["symbol"], result_failure_reason(r), r["status"])
    try:
        await store.redis.expire(ASKED_KEY, 15 * 86400)
    except Exception:   # nosec B110
        pass
    if reasons:
        done["why"] = dict(sorted(reasons.items(), key=lambda kv: -kv[1])[:4])
    if failed_syms:
        done["failedSymbols"] = dict(list(failed_syms.items())[:20])   # per symbol, shown at /api/results/status; each is asked again on the next run
    done["left"] = max(0, due - done["tried"])
    if stop:
        done["stoppedEarly"], done["stopReason"] = True, stop
    done["durationSeconds"] = int(clock() - started)
    if todo:
        await store.invalidate_search()
    await prog.finish("partial" if stop else "done", done=done["tried"], stopReason=stop or None)
    log.info("refresh-results: %s", {k: v for k, v in done.items() if k != "failedSymbols"})
    return done


# A company the full rebuild could not store is never dropped: the reason is kept per symbol (shown at /api/results/status) and the company is asked again
# on the NEXT run (the "asked recently" lock is released). A quality-gate rejection is retried the same way for QUALITY_RETRIES runs, then at the normal
# slower rhythm (the data may simply be wrong at the provider and need days to be corrected).
FAIL_KEY = "results:fail"
FAIL_TTL_S = 15 * 86400
QUALITY_RETRIES = 6


def result_failure_reason(r: dict) -> str:
    """One readable sentence for a rebuild that stored nothing: 'rejected by the quality gate: <checks>' or 'provider did not answer for <parts>'."""
    errors = r.get("errors") or {}
    if r.get("status") == "rejected":
        issues = errors.get("quality") or []
        what = "; ".join(str(i.get("message") or i.get("key") or i)[:90] for i in issues[:3] if isinstance(i, dict)) or "critical data checks failed"
        return f"rejected by the quality gate: {what}"[:240]
    text = str(errors.get("error") or "no reason given")
    if "did not answer" in text:
        return f"provider {text[text.index('did not answer'):]}"[:240]
    return f"failed: {text}"[:240]


async def note_result_failure(store: Store, symbol: str, status: str, reason: str) -> None:
    try:
        raw = await store.redis.hget(FAIL_KEY, symbol)
        attempts = (jsonx.loads(raw).get("attempts", 0) if raw else 0) + 1
        await store.redis.hset(FAIL_KEY, symbol, jsonx.dumps({"status": status, "reason": reason, "attempts": attempts, "at": time.time()}).decode())
        await store.redis.expire(FAIL_KEY, FAIL_TTL_S)
        if status != "rejected" or attempts <= QUALITY_RETRIES:
            await store.redis.delete(f"results:try:{symbol}")   # asked again on the next run, not after the usual wait
    except Exception:   # nosec B110 - the note is for the status page; the retry rhythm still holds without it
        pass


async def clear_result_failure(store: Store, symbol: str) -> None:
    try:
        await store.redis.hdel(FAIL_KEY, symbol)
    except Exception:   # nosec B110
        pass


async def _record_results_run(store: Store, cmd: str, status: str, counts: dict, extra: dict, error: Optional[str] = None) -> None:
    """Outcome of refresh-calendars / refresh-results / refresh-results-light for /api/mf/status and /api/results/status: when, how it ended, counts and the
    newest result date held, so a stale pipeline shows from a browser. Never raises."""
    from . import results
    from .mf import record_run
    try:
        async with store.pool.acquire() as conn:
            newest = await results.newest_result_date(conn, results.today_ist())
    except Exception:
        newest = None
    info = {"status": status, "counts": counts, "newestResultDate": newest.isoformat() if newest else None, **{k: v for k, v in extra.items() if v}}
    if error:
        info["error"] = error
    await record_run(store, cmd, info)


async def audit_coverage(client: FinEdgeClient, symbols: List[str], deadline: Optional[float] = None, per_company_s: float = 150.0) -> dict:
    """Rebuild each company from the provider (nothing is stored) and compare what the provider sent with what the report shows.
    Any mismatch is a bug in this code. Companies the provider sent nothing for are listed, never hidden.
    `deadline` (a time.monotonic() value) stops it from starting new companies: what was checked by then is returned (and recorded by the caller),
    so a slow provider gives a smaller sample, never a job that is killed at its time limit with nothing saved. One company that hangs is given up
    after `per_company_s` seconds and listed as an error; it cannot hold the rest back."""
    from .finedge import PACE_MAX_BOUNDED
    if hasattr(client, "pace_max"):       # a time-bounded job (as refresh-results): a company is 23 to 36 calls, and 8 s apart they cannot fit its limit
        client.pace_max = min(client.pace_max, PACE_MAX_BOUNDED)
    sem, alone = asyncio.Semaphore(3), asyncio.Lock()
    out = {"checked": 0, "byState": {}, "mismatches": [], "providerEmpty": [], "errors": [], "skipped": 0, "all": {}}

    @contextlib.asynccontextmanager
    async def place():
        """Three companies at a time; one at a time while the provider asks us to slow down, so each company's calls get the whole pace and it
        finishes inside its limit, instead of three sharing it and all three running out of time."""
        async with sem:
            if getattr(client, "pace", 0):
                async with alone:
                    yield
            else:
                yield

    async def one(sym: str):
        async with place():
            if deadline is not None and time.monotonic() >= deadline:
                out["skipped"] += 1   # not started: the time limit was reached
                return
            try:
                bundle = await asyncio.wait_for(client.fetch_bundle(sym, "consolidated"), per_company_s)
                failed = [k for k, why in (bundle.get("errors") or {}).items() if k in CORE_PARTS and why != "404"]
                if failed:
                    out["errors"].append((sym, "provider did not answer: " + ", ".join(failed))); return
                cov = snapshot.build(bundle)["summary"]["dataQuality"]["coverage"]
            except asyncio.TimeoutError:
                out["errors"].append((sym, f"no answer within {per_company_s:.0f} s")); return
            except Exception as exc:
                out["errors"].append((sym, str(exc)[:80])); return
            out["checked"] += 1
            out["all"][sym] = cov
            out["byState"][cov["state"]] = out["byState"].get(cov["state"], 0) + 1
            if cov["mismatches"]:
                out["mismatches"].append((sym, cov["mismatches"]))
            if cov["state"] == "empty":
                out["providerEmpty"].append(sym)

    await asyncio.gather(*(one(s) for s in symbols))
    return out


def audit_failure(res: dict, throttled: int = 0) -> str:
    """Why a coverage run checked nothing, in one line for the job's record (25 Dec 2026: "the provider did not answer" hid that it had asked us to
    slow down). The reasons by how often they came, how many companies were never started, and the provider's slow-down answers."""
    why: Dict[str, int] = {}
    for _, reason in res["errors"]:
        why[reason] = why.get(reason, 0) + 1
    parts = [f"{n} x {reason}" for reason, n in sorted(why.items(), key=lambda x: -x[1])[:3]]
    if res["skipped"]:
        parts.append(f"{res['skipped']} not started before the time limit")
    if throttled:
        parts.append(f"the provider asked us to slow down {throttled} times")
    return "; ".join(parts) or "no reason recorded"


async def probe(client: FinEdgeClient, symbol: str = "RELIANCE", statement: str = "consolidated") -> List[Tuple[str, str, float]]:
    """One request per FinEdge endpoint the site uses: proves the key, the network path and the plan cover everything.
    Prints only endpoint names and HTTP statuses, never the key."""
    out = []
    for key, (path, params, timeout) in bundle_requests(symbol, statement).items():
        t0 = time.perf_counter()
        try:
            payload = await client.get(path, params, timeout=timeout, retries=0)
            state = "ok" if _has_rows(payload) else "empty"
        except FinEdgeError as exc:
            state = f"HTTP {exc.status}" if exc.status else "unreachable"
        out.append((key, state, (time.perf_counter() - t0) * 1000))
    return out


def _start_job_heartbeat():
    """Under the job supervisor (FINLIT_JOB_HEARTBEAT is set) touch a file every 20 seconds while the event loop is alive: a hung or blocked job stops
    touching it and the supervisor's watchdog kills and retries it. Does nothing when run by hand."""
    path = os.environ.get("FINLIT_JOB_HEARTBEAT")
    if not path:
        return None

    async def beat():
        while True:
            try:
                os.utime(path, None)
            except OSError:
                try:
                    open(path, "a").close()
                except OSError:
                    pass
            await asyncio.sleep(20)
    return asyncio.get_running_loop().create_task(beat())


def export_failure_line(res: dict):
    """The scores export's reason for a failed run as one line (task #326 follow-up): the day and the checker's words, or None when nothing failed.
    Printed last, because the supervisor keeps a failed run's last output line as its reason (jobs/runner.py, tail)."""
    failed = res.get("failed") or []
    if not failed:
        return None
    return "; ".join(f"scores export FAILED {f.get('date')}: {f.get('why')}" for f in failed)[:300]


def build_parser() -> argparse.ArgumentParser:
    """Every worker command and its options. A function of its own so a test can check that each scheduled job's arguments (jobs/registry.py) are valid."""
    parser = argparse.ArgumentParser(prog="finlit.worker")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate")
    p_isin = sub.add_parser("load-isin-list", help="load a newer NSDL ISIN list (the .zip NSDL sends, or its .csv) into isin_master (task #128)")
    p_isin.add_argument("--file", required=True)
    sub.add_parser("refresh-universe")
    p_cls = sub.add_parser("classify-companies", help="NSE's four levels (macro sector, sector, industry, basic industry) for every company (task #192)")
    p_cls.add_argument("--force", action="store_true", help="place every company again, not only new ones and those placed by older rules")
    p_short = sub.add_parser("refresh-short-history", help="reload stored reports whose yearly statements cover 4 years or fewer, so the second source can add older years (reads a few KB)")
    p_short.add_argument("--days", type=float, default=7.0, help="only reports not reloaded in this many days, oldest first")
    p_short.add_argument("--max-minutes", type=float, default=None, help="stop by itself after this long (the rest waits for the next run)")
    p_ingest = sub.add_parser("ingest")
    p_ingest.add_argument("symbols", nargs="+")
    p_ingest.add_argument("--statement", default="consolidated", choices=["consolidated", "standalone"])
    p_stale = sub.add_parser("refresh-stale")
    p_stale.add_argument("--hours", type=int, default=None)
    p_all = sub.add_parser("ingest-all", help="load every company in the universe (resumable)")
    p_all.add_argument("--statement", default="consolidated", choices=["consolidated", "standalone"])
    p_all.add_argument("--hours", type=int, default=24, help="reload snapshots older than this")
    p_all.add_argument("--limit", type=int, default=None)
    p_all.add_argument("--parallel", type=int, default=3)
    p_all.add_argument("--max-minutes", type=float, default=None, help="stop by itself after this long (the rest waits for the next run)")
    p_probe = sub.add_parser("probe", help="check the FinEdge key and every endpoint for one symbol")
    p_probe.add_argument("symbol", nargs="?", default="RELIANCE")
    p_alerts = sub.add_parser("check-alerts", help="evaluate members' alerts and watchlist targets; notify in the app and by email")
    p_alerts.add_argument("--kind", choices=["live", "daily", "all"], default="all", help="live: price metrics (market hours); daily: the rest (evenings)")
    p_copy = sub.add_parser("copy-alerts", help="task #958: copy today's alerts to the new Alerts page's table; prints read, copied and skipped with the reasons")
    p_copy.add_argument("--dry-run", action="store_true", help="count only, change nothing")
    p_al2 = sub.add_parser("alerts2", help="task #958: one run of the new Alerts: market, evening, hourly, news or send (docs/ALERTS-V2.md); ends at once while the feature is off")
    p_al2.add_argument("run", choices=("market", "evening", "hourly", "news", "send", "trial"), help="trial: what would have fired on the last trading days; nothing is kept")
    p_al2.add_argument("--days", type=int, default=30, help="trial: how many trading days")
    p_al2.add_argument("--max-minutes", type=float, default=4.0, help="news: no new file is read after this many minutes; send: no new message is sent")
    p_al2.add_argument("--sample", action="store_true", help="trial: every member with a list, with the same four alerts on all their stocks")
    sub.add_parser("send-whatsapp", help="send members' fresh alerts on WhatsApp (opted-in paid members only; needs WAHA_URL)")
    sub.add_parser("check-screens", help="email members when a company newly matches one of their saved screens")
    sub.add_parser("send-digest", help="send the weekly week-ahead email to members who switched it on")
    p_pn = sub.add_parser("portfolio-notes", help="the portfolio pages' New for you as a notice, for members who chose when to be told (task #929)")
    p_pn.add_argument("--warm", action="store_true", help="instead: work out the spread and risk answers of the saved lists of members seen lately, so the page opens at once")
    p_pn.add_argument("--max-minutes", type=float, default=8.0, help="with --warm: no new list after this long")
    sub.add_parser("errors-mail", help="mail the team yesterday's errors list (server 5xx and browser errors by fingerprint; task #672)")
    p_q = sub.add_parser("refresh-quotes")
    p_q.add_argument("--max-minutes", type=float, default=QUOTES_BUDGET_S / 60, help="no new slice of companies after this long (the rest waits for the next run)")
    p_aud = sub.add_parser("audit-coverage", help="compare what the provider sends with what the reports show, for a random sample (exit 1 on any mismatch)")
    p_aud.add_argument("--sample", type=int, default=100)
    p_aud.add_argument("--seed", type=int, default=None)
    p_aud.add_argument("--record", action="store_true", help="also store the results (the admin Data health panel then covers the sample)")
    p_aud.add_argument("--max-minutes", type=float, default=0.0, help="stop starting new companies after this many minutes (0 = no limit); what was checked is still recorded")
    p_aud.add_argument("symbols", nargs="*")
    sub.add_parser("audit-integrity", help="nightly: samples up to 40 companies (one provider call each) and checks prices, latest quarter, profit and loss identities, declared results and risk figures; stores the result for the admin Data health tab")
    p_cp = sub.add_parser("compare-provider", help="for chosen companies (or a random sample with stored reports): FinEdge's raw figure next to the figure our report shows, the difference, a verdict and the rule that produced ours (exit 1 on any unexplained mismatch)")
    p_cp.add_argument("--symbols", nargs="*", default=[], help="companies to check")
    p_cp.add_argument("--sample", type=int, default=0, help="or: this many random companies that have a stored report")
    p_cp.add_argument("--seed", type=int, default=None)
    p_cp.add_argument("--discover", action="store_true", help="also read financial-metrics cu and av and list any EV/EBITDA or yield field FinEdge sends (2 more calls per company)")
    p_cp.add_argument("--pause", type=float, default=0.4, help="seconds between provider calls")
    sub.add_parser("refresh-results", help="rebuild companies that have just declared quarterly results (hourly)")
    p_rl = sub.add_parser("refresh-results-light", help="hourly: figures for companies that declared in the last 4 days and are not held in full (one provider call each: the quarterly P&L), biggest first, capped per run")
    p_rl.add_argument("--limit", type=int, default=300, help="companies per run (results_light.PER_RUN); the run also stops by itself at 80% of its max_runtime")
    p_sa = sub.add_parser("score-all", help="score every listed company that has no score (or an old one), keeping only the small score row; capped and resumable")
    p_sa.add_argument("--limit", type=int, default=None, help="companies per run (default: SCORE_ALL_PER_RUN, else 1500)")
    p_sa.add_argument("--days", type=int, default=7, help="a score older than this many days is refreshed")
    p_sa.add_argument("--max-minutes", type=float, default=90.0, help="stop starting new batches after this long")
    p_sa.add_argument("--parallel", type=int, default=2)
    sub.add_parser("stored-coverage", help="measure how many of the top 1,000 and 2,500 companies have their report stored (shown on /api/jobs/status)")
    p_prune = sub.add_parser("prune", help="keep the database inside its storage limit (reports outside the top INGEST_LIMIT nobody opened lately, old prices and logs)")
    p_prune.add_argument("--keep", type=int, default=None, help="companies always kept (default: PRUNE_KEEP, else 2500, never below INGEST_LIMIT)")
    sub.add_parser("refresh-calendars", help="IPO and results calendars from the data provider")
    sub.add_parser("indexnow", help="tell Bing and the other IndexNow engines which public addresses are new or changed (task #664)")
    p_ip = sub.add_parser("refresh-ipo-prices", help="listed IPOs' listing-day prices and latest close from the NSE and BSE daily price files")
    p_ip.add_argument("--max-dates", type=int, default=60, help="listing dates read in this run")
    p_ip.add_argument("--max-minutes", type=float, default=10.0, help="start no new file after this many minutes")
    p_fc = sub.add_parser("capture-finedge", help="the raw copy of every FinEdge answer (finedge_capture.py): work the plan for a time box, larger companies first")
    p_fc.add_argument("--max-minutes", type=float, default=25.0, help="start no new request after this many minutes")
    p_fc.add_argument("--night-max-minutes", type=float, default=None, help="the time box instead, when the run starts 00:00-07:00 IST")
    p_fx = sub.add_parser("export-finedge-capture", help="write the FinEdge capture as one gzipped NDJSON file per tier plus a manifest")
    p_fx.add_argument("--out", default=None, help="folder to write into (default: FINEDGE_CAPTURE_EXPORT_DIR, /data/exports/finedge_capture)")
    p_fx.add_argument("--max-minutes", type=float, default=None, help="stop after the tier being written at this many minutes; the next run carries on")
    p_fx.add_argument("--if-due", action="store_true", help="only when the capture queue is empty and there are answers newer than the last export (the job)")
    p_fx.add_argument("--partial", type=int, action="append", default=None, help="also write a PARTIAL export of this tier now (what is held, marked partial; repeatable)")
    p_fx.add_argument("--all-tiers", action="store_true", help="export all six tiers 0 to 5 now, due or not (also with --if-due): a tier with requests left to capture "
                      "is an interim export (partial: true, finished: false, with what is pending)")
    p_fx.add_argument("--tier", type=int, action="append", default=None, choices=range(0, 6), help="like --all-tiers, for this tier only (repeatable)")
    p_fx.add_argument("--final", action="store_true", help="with --all-tiers or --tier: the last export (final: true); a tier with anything pending is refused")
    p_fx.add_argument("--dry-run", action="store_true", help="print each tier's pending counts and what the export would be; writes nothing")
    p_aa = sub.add_parser("finedge-ask-again", help="put chosen FinEdge requests back to pending, asked once and first by the capture job at its normal pace (no call here)")
    p_aa.add_argument("sets", nargs="+", choices=["transcripts", "corporate-actions", "limits", "price-gaps", "all", "symbols"])
    g_aa = p_aa.add_mutually_exclusive_group(required=True)
    g_aa.add_argument("--dry-run", action="store_true", help="counts only; nothing is changed")
    g_aa.add_argument("--apply", action="store_true", help="put them back to pending")
    p_aa.add_argument("--again", action="store_true", help="also those this command already put back once")
    p_aa.add_argument("--symbols", default="", help="with the set 'symbols': comma-separated NSE symbols or BSE codes (at most 50)")
    p_aa.add_argument("--endpoint", default="", help="with the set 'symbols': the requests' endpoint, a LIKE pattern such as 'shareholdings:%%'")
    sub.add_parser("finedge-key-check", help="ONE call to FinEdge: is the key still accepted? Prints the HTTP status, never the key")
    p_rp = sub.add_parser("report-pdfs", help="Part 13R: the company report PDFs (FinEdge, FinLit Data Platform, the comparison) for the queued companies, or --symbols")
    p_rp.add_argument("--symbols", default="", help="comma-separated NSE symbols to make now (the first run: RELIANCE), instead of the Console's queue")
    p_rp.add_argument("--statement", default="both", choices=("both", "consolidated", "standalone"), help="the accounts' basis (default both)")
    p_rp.add_argument("--out", default=None, help="folder to write into (default: REPORT_PDF_DIR, /data/exports/reports)")
    p_rp.add_argument("--max-minutes", type=float, default=20.0, help="start no new company after this many minutes")
    p_sc = sub.add_parser("shadow-compare", help="Part 13: each dataset in shadow mode, every company's stored FinEdge answer asked again of the FinLit Data platform and compared (0.5%)")
    p_sc.add_argument("--max-minutes", type=float, default=45.0, help="start no new comparison after this many minutes; the next run of the same night carries on")
    p_dl = sub.add_parser("refresh-deals", help="NSE's bulk, block and short-selling deals: today's files, then the history one month further back a run")
    p_dl.add_argument("--backfill-months", type=int, default=1, help="months of history read further back in this run (until two years are held)")
    p_dl.add_argument("--max-minutes", type=float, default=8.0, help="start no new request after this many minutes")
    p_ig = sub.add_parser("refresh-ipo-gmp", help="each IPO's record and GMP from InvestorGain's IPO pages (one page at a time), then NSE's subscription by category")
    p_ig.add_argument("--limit", type=int, default=100, help="pages read in this run")
    p_ig.add_argument("--nse-limit", type=int, default=40, help="listed mainboard issues whose NSE book is asked for in this run")
    p_ig.add_argument("--max-minutes", type=float, default=8.0, help="start no new page or NSE request after this many minutes")
    p_ig.add_argument("--pause", type=float, default=2.0, help="seconds between two requests to the same site")
    p_id = sub.add_parser("refresh-ipo-docs", help="each IPO's offer documents (DRHP, RHP, prospectus) as links: new ones found, every one checked at its source (task #927; finlit/ipodocs/)")
    p_id.add_argument("--limit", type=int, default=200, help="links checked in this run")
    p_id.add_argument("--hunts", type=int, default=6, help="issues without a document whose company's and lead managers' websites are looked through in this run")
    p_id.add_argument("--max-minutes", type=float, default=10.0, help="start no new check after this many minutes; the next run continues")
    p_id.add_argument("--not-public", type=int, default=None, metavar="IPO", help="by hand: this IPO's draft was filed confidentially and is not public yet (its button then says so)")
    p_rm = sub.add_parser("rebuild-metrics", help="recompute every screener filter value from stored snapshots (no provider calls)")
    p_rm.add_argument("--only-missing", action="store_true")
    sub.add_parser("refresh-indices", help="download NIFTY index constituent lists for the screener")
    p_ec = sub.add_parser("refresh-earnings-calls", help="nightly: find the latest earnings-call transcripts of the largest companies, extract their text and answer the fixed questions with the language model (docs/EARNINGS-CALLS.md; needs GEMINI_API_KEY)")
    p_ec.add_argument("--max-calls", type=int, default=None, help="summarise at most this many calls in this run")
    p_cb = sub.add_parser("refresh-company-brief", help="nightly: write the company brief (About section) draft for companies with new filings, from the company's own filings with the language model behind Ask FinLit AI; needs GEMINI_API_KEY (docs/COMPANY-BRIEF.md)")
    p_cb.add_argument("--max-writes", type=int, default=None, help="write at most this many briefs in this run (default BRIEF_MAX_WRITES_PER_NIGHT)")
    p_cb.add_argument("--max-minutes", type=float, default=40.0, help="start no new company after this many minutes")
    p_cb.add_argument("symbols", nargs="*", help="only these companies")
    p_cc = sub.add_parser("refresh-concalls", help="every few hours: read new earnings-call filings (schedule, recording, transcript) for the Concall Monitor (docs/CONCALLS.md)")
    p_cc.add_argument("--limit", type=int, default=160, help="letters read in this run")
    p_cc.add_argument("--max-minutes", type=float, default=20.0, help="start no new letter after this many minutes")
    p_cc.add_argument("symbols", nargs="*", help="only these companies")
    p_fs = sub.add_parser("feed-sort", help="daily: when the feed's sorting rules changed, re-sort every stored filing once (kind and FinLit topic; resumable; task #309)")
    p_fs.add_argument("--max-minutes", type=float, default=20.0, help="stop after this many minutes; the next run continues")
    p_ss = sub.add_parser("score-sentiment", help="nightly: the sentiment score of every news item and filing not scored yet (task #365; finlit/sentiment.py)")
    p_ss.add_argument("--limit", type=int, default=40000, help="items scored in this run")
    p_ss.add_argument("--max-minutes", type=float, default=30.0, help="stop after this many minutes; the next run continues")
    p_rf = sub.add_parser("read-filings", help="nightly: the opening words of exchange filings that have none, from the first two pages of their PDFs, for the sentiment score (task #365; finlit/filing_text.py)")
    p_rf.add_argument("--limit", type=int, default=300, help="PDFs read in this run")
    p_rf.add_argument("--max-minutes", type=float, default=20.0, help="start no new PDF after this many minutes; the next run continues")
    p_rw = sub.add_parser("learn-rewrites", help="results season (task #838, plan C3): --export writes a brief per flagged Full report for a writer; --import audits rewritten sections and publishes or holds each (finlit/learn/rewrites.py)")
    p_rw.add_argument("--export", metavar="DIR", help="write one brief (JSON) per flagged Full report into this folder")
    p_rw.add_argument("--import", dest="import_files", nargs="+", metavar="FILE", help="rewritten sections (JSON: one object or a list) to audit and publish or hold")
    p_mb = sub.add_parser("member-brief", help="weekday mornings: each member's brief of what was filed and published about the companies they hold and follow, and trend alerts on holdings (task #831; finlit/brief/)")
    p_mb.add_argument("--max-minutes", type=float, default=15.0, help="start no new member after this many minutes; the next run continues")
    p_rc = sub.add_parser("report-copies", help="mornings of the 1st to the 5th: each member's month-end copy of My investments report, once a month, with one bell row (task #957; finlit/myreport/copies.py)")
    p_rc.add_argument("--max-minutes", type=float, default=15.0, help="start no new member after this many minutes; the next run continues")
    p_ad = sub.add_parser("alt-data", help="nightly: official alternate data by month: GST collections, vehicle registrations, mutual fund flows, CEA's power generation, capacity and peak demand; UPI recorded as refused (tasks #826, #894; finlit/altdata/)")
    p_ad.add_argument("--family", action="append", choices=("gst", "vehicles", "amfi", "upi", "cea"), help="only this family (repeatable)")
    p_tp = sub.add_parser("trade-policy", help="nightly: official trade-policy notices: DGFT's notifications, public notices and trade notices, new ones kept with their links; CBIC recorded as not covered, never asked (task #884; finlit/tradepolicy/)")
    p_tp.add_argument("--family", action="append", choices=("dgft_notification", "dgft_public_notice", "dgft_trade_notice", "cbic_customs"), help="only this family (repeatable)")
    sub.add_parser("learn-tell-me", help="nightly, after learn-docs: tells each member, once, what changed in the Learn docs, companies and topics they follow (task #845, plan C4; finlit/learn/tellme.py)")
    p_it = sub.add_parser("insider-trades", help="nightly: the insider-trading (Form C) and SAST (Regulation 29) filings in the feed, read from their PDFs by rules and checked by their own sums (task #820; finlit/insider/)")
    p_it.add_argument("--limit", type=int, default=150, help="PDFs read in this run")
    p_it.add_argument("--max-minutes", type=float, default=10.0, help="start no new PDF after this many minutes; the next run continues")
    p_dc = sub.add_parser("refresh-discovery", help="nightly: read each company's newest investor presentation (Documents) and put it in the Discovery themes (docs/DISCOVERY.md)")
    p_dc.add_argument("--limit", type=int, default=300, help="presentations read in this run")
    p_dc.add_argument("--max-minutes", type=float, default=40.0, help="start no new presentation after this many minutes")
    p_dc.add_argument("symbols", nargs="*", help="only these companies")
    p_dh = sub.add_parser("refresh-doc-history", help="nightly, off-peak: FinLit AI's filing history, 8 quarters of results, presentations and transcripts plus annual reports and investor-day decks of the 500 largest companies (task #560; finlit/dochistory.py)")
    p_dh.add_argument("--limit", type=int, default=300, help="filings read in this run")
    p_dh.add_argument("--max-minutes", type=float, default=25.0, help="start no new filing after this many minutes; the next run continues")
    p_dh.add_argument("symbols", nargs="*", help="only these companies")
    p_hh = sub.add_parser("run-h2h-check", help="daily: FinLit AI's head-to-head set (task #566; finlit/ask/irisjob.py), asked and scored only when due (the set changed, or the last run is 7 days old)")
    p_hh.add_argument("--force", action="store_true", help="run the set even when it is not due")
    p_hh.add_argument("--own-when-no-key", action="store_true", help="with no model key (or outside AI off), ask the set on FinLit's own path "
                      "(every outside engine off, graded by code) instead of skipping it (the no-key launch, 22 Dec 2026)")
    p_rc = sub.add_parser("run-recheck", help="after each deploy: the owner's recheck set (task #867; finlit/ask/recheckjob.py), asked on FinLit's own path and graded by code, only when due (the code changed, or the last run is 7 days old)")
    p_rc.add_argument("--force", action="store_true", help="run the set even when it is not due")
    p_cd = sub.add_parser("company-docs", help="nightly: one document per listed company (task #807, FinLit AI A4; finlit/company_docs.py), built by code from FinLit's public data, every figure traced, no outside model")
    p_cd.add_argument("--max-minutes", type=float, default=25.0, help="stop after this many minutes; the next run continues")
    p_cd.add_argument("--limit", type=int, default=400, help="companies built in this run")
    p_cm = sub.add_parser("connection-map", help="nightly: the connection map (task #811, FinLit AI D4; finlit/connections.py): company, industry, raw material, customer, policy and indicator links from the classification and the filings, by rules, no model")
    p_cm.add_argument("--max-minutes", type=float, default=20.0, help="stop reading passages after this many minutes; the companies finished are kept")
    p_nd = sub.add_parser("ai-never-dead-end", help="daily: FinLit AI's drill (task #771; finlit/ask/drill.py): 40 questions of the bank asked with every outside engine off in-process (no API cost), recording the share still answered from FinLit's own data, by rung")
    p_nd.add_argument("--sample", type=int, default=40, help="questions asked in this drill")
    p_di = sub.add_parser("index-documents", help="FinLit AI's document search (task #615; finlit/ask/passages.py): passages of every kept document, then their meaning (Perplexity embeddings)")
    p_di.add_argument("--limit", type=int, default=400, help="documents indexed and embedded in this run")
    p_di.add_argument("--max-minutes", type=float, default=25.0, help="stop after this many minutes; the next run continues")
    p_ov = sub.add_parser("own-embed", help="FinLit's own vectors (task #759; finlit/ask/ownvec.py): every Learn piece (task #760) and every filing passage embedded on our own server by the image's bge-small model")
    p_ov.add_argument("--max-minutes", type=float, default=40.0, help="stop after this many minutes; the next run continues")
    p_ov.add_argument("--limit", type=int, default=4000, help="texts embedded in this run")
    p_pr = sub.add_parser("build-promises", help="FinLit AI's promise tracker (task #839; finlit/ask/promises.py): call guidance against what was reported next")
    p_pr.add_argument("--max-minutes", type=float, default=10.0, help="start no new company after this many minutes")
    p_ac = sub.add_parser("build-ask-cards", help="FinLit AI's answer cards (task #767; finlit/ask/cards.py): the most-asked questions' cards from the Glossary and the Learn docs, kept for both Learn tiers")
    p_ac.add_argument("--limit", type=int, default=500, help="questions given their cards in this run")
    p_ac.add_argument("--max-minutes", type=float, default=20.0, help="build no new card after this many minutes")
    p_fd = sub.add_parser("filing-day-updates", help="the evening's filings (task #768, FinLit AI plan C2; finlit/filingday.py): each new results filing, presentation and transcript read, its article and meaning made, its industry's What changed line written")
    p_fd.add_argument("--limit", type=int, default=60, help="filings read in this run")
    p_fd.add_argument("--max-minutes", type=float, default=12.0, help="stop after this many minutes; the next run continues")
    sub.add_parser("world-lines", help="FinLit AI plan A7 (task #828; finlit/world_lines.py): the Global Desk's kept stories as What changed lines in the industry documents")
    gs = sub.add_parser("gov-schemes", help="FinLit AI plan A6 (task #825; finlit/schemes.py): PIB releases linked to the central schemes they name")
    gs.add_argument("--limit", type=int, default=20000)
    sub.add_parser("ai-cost-rollup", help="FinLit AI plan F0 (task #780; finlit/ai/ledger.py): ai_cost_log summed per day and feature into ai_cost_daily")
    rom = sub.add_parser("register-own-model", help="FinLit AI plan F7 (task #848; finlit/ai/own_model.py): keep a trained model's manifest and held-out eval; it may serve only the features its eval says go for")
    rom.add_argument("manifest")
    rom.add_argument("eval")
    sub.add_parser("ai-coverage", help="FinLit AI plan A8 (task #823; finlit/ask/coverage.py): every data family checked three ways, one row a month in ai_coverage_runs")
    sub.add_parser("filing-intake", help="for #899 (finlit/filingfeed.py intake): the platform's announcement list of the day into the feed in market hours, metadata and exchange link only")
    p_bl = sub.add_parser("bse-filings-look", help="task #946, by hand (finlit/bsefilings.py): what each of the two filing sources holds for five BSE-only companies; ten requests, writes nothing")
    p_bl.add_argument("--symbols", default="", help="up to five symbols, comma-separated (default: the five of the task)")
    sub.add_parser("filing-feed-check", help="the filing feed after FinEdge (task #773, FinLit AI plan C0; finlit/filingfeed.py): the day's announcements counted from FinEdge, the data platform and FinLit's store")
    p_la = sub.add_parser("write-local-articles", help="filing articles without an outside model (FinLit AI plan F3; finlit/ask/articles_local.py): each kept document's article from its own sentences, compared with the model's")
    p_la.add_argument("--max-minutes", type=float, default=15.0, help="start no new document after this many minutes")
    p_la.add_argument("--limit", type=int, default=400, help="documents written in this run")
    p_fl = sub.add_parser("filing-lines", help="a line for every filing (task #793, FinLit AI plan C5; finlit/filing_lines.py): kind and one-line summary by rules, newest first")
    p_fl.add_argument("--max-minutes", type=float, default=6.0, help="stop after this many minutes; the next run continues")
    p_da = sub.add_parser("write-doc-articles", help="FinLit AI's document articles (task #620; finlit/ask/articles.py): a page-cited article for each kept document, newest first, within today's cap")
    p_da.add_argument("--limit", type=int, default=60, help="documents written in this run")
    p_da.add_argument("--max-minutes", type=float, default=25.0, help="start no new article after this many minutes; the next run continues")
    p_kr = sub.add_parser("kpi-registry", help="the Industry KPI registry's rule readers (task #887, UPGRADE-PLAN.md L1a; finlit/kpireg): the analytical ratios of each kept bank results filing, no model, newest first")
    p_kr.add_argument("--limit", type=int, default=200, help="documents read in this run")
    p_kr.add_argument("--max-minutes", type=float, default=10.0, help="start no new document after this many minutes; the next run continues")
    sub.add_parser("index-history", help="#899 CMD-10: each index's long price history from the capture's stored answers into index_levels (finlit/index_history.py); database only")
    p_rj = sub.add_parser("results-reader", help="task #923: the quarterly profit and loss of each kept results filing read by rules (finlit/resultsread), "
                          "kept in filing_statement_rows and merged at every report build; no model, database only, newest first")
    p_rj.add_argument("--limit", type=int, default=120, help="documents read in this run")
    p_rj.add_argument("--batch", type=int, default=10, help="documents fetched from the store at a time")
    p_rj.add_argument("--max-minutes", type=float, default=8.0, help="start no new document after this many minutes; the next run continues")
    p_rr = sub.add_parser("results-reader-check", help="task #923: the rule reader of results filings (finlit/resultsread) run on the kept filings "
                          "(document_pages) and compared with the stored quarters, every difference with its cause; read-only, nothing written, no fetch")
    p_rr.add_argument("symbols", nargs="*", help="companies to check; none: the companies with the most results filings kept")
    p_rr.add_argument("--companies", "--limit", dest="limit", type=int, default=20,
                      help="companies checked when none are named (default 20, a few minutes; raise it for the full 50)")
    p_rr.add_argument("--filings", type=int, default=6, help="newest results filings read per company")
    p_rr.add_argument("--quarters", type=int, default=4, help="newest stored quarters compared per company")
    p_rr.add_argument("--max-minutes", type=float, default=10.0, help="start no new company after this many minutes (the cap is 20)")
    p_rr.add_argument("--show", type=int, default=200, help="differences printed")
    p_cm = sub.add_parser("company-mix", help="a company's revenue by segment and geography (task #889; finlit/kpireg/mix.py): the segment revenue table of each kept results filing, read by rules, no model, newest first; then the geography note of the annual reports")
    p_cm.add_argument("--limit", type=int, default=300, help="documents read in this run")
    p_cm.add_argument("--max-minutes", type=float, default=10.0, help="start no new document after this many minutes; the next run continues")
    p_br = sub.add_parser("brsr", help="a company's ESG figures from the BRSR in its annual report (task #888; finlit/kpireg/brsr.py): kept annual reports read by rules, no model, newest first")
    p_br.add_argument("--limit", type=int, default=120, help="annual reports read in this run")
    p_br.add_argument("--max-minutes", type=float, default=10.0, help="start no new report after this many minutes; the next run continues")
    p_re = sub.add_parser("reported-eps", help="the EPS each company reported in its own results filing or annual report (task #896; finlit/repeps): kept filings read by rules, no model, newest first, small batches")
    p_re.add_argument("--limit", type=int, default=120, help="documents read in this run")
    p_re.add_argument("--batch", type=int, default=20, help="documents fetched from the store at a time")
    p_re.add_argument("--max-minutes", type=float, default=8.0, help="start no new document after this many minutes; the next run continues")
    p_rx = sub.add_parser("results-xbrl-probe", help="task #923: read-only proof that the existing exchange route reaches the companies' Reg 33 "
                          "XBRL (finlit/resultsread/xbrl.py): NSE's results list once and the newest XBRL file once per company, stopping at the "
                          "first refusal; nothing written")
    p_rx.add_argument("symbols", nargs="+", help="companies to probe, e.g. ITC BHARTIARTL WIPRO")
    p_rx.add_argument("--budget", type=int, default=15, help="the most requests in this run (robots.txt included)")
    p_xc = sub.add_parser("results-reader-xbrl-compare", help="task #923: read-only check of the rule reader against the exchange's own XBRL "
                          "(finlit/resultsread/xbrlcmp.py): each company's newest kept results filing read by the reader, its quarter beside the "
                          "same filing's XBRL line by line with the cause of each difference; the XBRL through the results-xbrl-probe route, "
                          "stopping at the first refusal; nothing written")
    p_xc.add_argument("symbols", nargs="*", help="companies to check (at most 20 with --scans), e.g. a mix of standalone and consolidated, banks, NBFCs")
    p_xc.add_argument("--scans", type=int, default=0, help="also check this many companies whose newest kept filing is a scan (found by one SELECT)")
    p_xc.add_argument("--budget", type=int, default=60, help="the most requests in this run (robots.txt included; at most 80)")
    p_xc.add_argument("--max-minutes", type=float, default=10.0, help="start no new company after this many minutes (the cap is 20)")
    p_dk = sub.add_parser("write-doc-kpis", help="industry KPIs from filings (task #763, FinLit AI A2; finlit/ask/kpis.py): the statement rows of every company once a day, then the newest documents of the five industries read and checked, within today's cap")
    p_dk.add_argument("--limit", type=int, default=60, help="documents read in this run")
    p_dk.add_argument("--max-minutes", type=float, default=20.0, help="start no new document after this many minutes; the next run continues")
    p_ms = sub.add_parser("write-mf-swot", help="mutual fund pages' AI summary (SWOT) (task #751 A1; finlit/mf_ai_swot.py): each fund written once from its page's figures, again only when its data refreshes, within today's cap")
    p_ms.add_argument("--limit", type=int, default=400, help="funds written in this run")
    p_ms.add_argument("--max-minutes", type=float, default=20.0, help="start no new fund after this many minutes; the next run continues")
    p_de = sub.add_parser("eval-doc-search", help="the document search's retrieval test (task #615): questions written for sampled pages, then how often the search finds that page")
    p_de.add_argument("--sample", type=int, default=60, help="questions in the frozen set (task #623: kept between runs; a pruned page is replaced)")
    p_de.add_argument("--max-minutes", type=float, default=25.0, help="test no new question after this many minutes")
    p_oi = sub.add_parser("refresh-ownership", help="nightly: ownership insights of every company (docs/OWNERSHIP.md): a row from the stored shareholding, then the premium filing details (shareholders, pledge, share count, lock-in, named holders) for the companies that lack them, bounded")
    p_oi.add_argument("--max-minutes", type=float, default=20.0, help="start no new premium call after this many minutes")
    p_oi.add_argument("--limit", type=int, default=120, help="premium calls per run")
    p_oi.add_argument("--concurrency", type=int, default=3, help="premium calls at the same time")
    p_oi.add_argument("symbols", nargs="*", help="only these companies")
    p_st = sub.add_parser("refresh-stress", help="nightly, after the statements and the macro refresh: builds and stores the Stress Lab page and company pack of every covered company (₹10,000 Cr or more: large, mid and small caps that are not financials), largest first, resumable (docs/STRESS.md)")
    p_st.add_argument("--max-minutes", type=float, default=40.0, help="start no new company after this many minutes")
    p_st.add_argument("--limit", type=int, default=None, help="at most this many companies in this run")
    p_st.add_argument("--force", action="store_true", help="rebuild companies already built today")
    p_st.add_argument("symbols", nargs="*", help="only these companies")
    sub.add_parser("log-baskets", help="after the presets job: each saved Query builder basket run on the day's table, compared with its last run; joined / left with the rules crossed, and the day's basket alerts (task #621 part F)")
    sub.add_parser("export-scores", help="after the presets job: the day's scores and every ready-made screen into one file for the owner's archive (task #326); stored results only")
    sub.add_parser("refresh-presets", help="nightly, after the Prism batch: momentum and growth scores, industry breadth and theme states, theme-tag top-up, and every prebuilt screen into the cache (database only)")
    p_ld = sub.add_parser("refresh-leadership", help="weekly: Leader / In line / Laggard labels from the stored weekly prices and the sector and market indices (database and cached index levels only)")
    p_ld.add_argument("--backfill-from", default=None, help="YYYY-MM-DD: also compute every 4th Friday back to this date, so the rank-history chart starts with points")
    p_ld.add_argument("--as-of", default=None, help="YYYY-MM-DD: the Friday to compute (default: the latest)")
    p_ld.add_argument("--if-stale", action="store_true", help="skip when the latest Friday is already done (a redeploy must not repeat the weekly run)")
    sub.add_parser("backfill-watchlist-prices", help="task #408: fill the added price of watchlist entries saved without one, from the stored daily closes (idempotent)")
    sub.add_parser("rebuild-peer-labels", help="one time (task #409): build the weekly peer-label record from the stored weekly readings with the two-run rule; does nothing once it has rows")
    p_ns = sub.add_parser("queue-no-sales", help="once, by hand (task #940; finlit/nosales_queue.py): put the stored reports that showed other income as Revenue on the low queue; counts only without --go")
    p_ns.add_argument("--go", action="store_true", help="queue them (without it: counts only)")
    p_ns.add_argument("--max", type=int, default=250, help="reports queued in this run")
    p_sl = sub.add_parser("refresh-scores-live", help="within minutes of a company's results being stored: recalculate its FinLit Prism rating (queued by refresh-results), one at a time, bounded (docs/REALTIME-SCORES.md)")
    p_sl.add_argument("--limit", type=int, default=0, help="companies per run (default RT_PRISM_PER_RUN, 20)")
    p_sl.add_argument("--max-minutes", type=float, default=12.0)
    p_pz = sub.add_parser("precompute-prism", help="nightly: FinLit Prism ratings for every company with a full report that has none (or one older than --days), one at a time, resumable; yields to members")
    p_pz.add_argument("--limit", type=int, default=800, help="companies per run (every company with a full report: about 500 today)")
    p_pz.add_argument("--max-minutes", type=float, default=100.0)
    p_pz.add_argument("--days", type=int, default=7, help="a stored rating older than this is calculated again")
    p_pz.add_argument("--shard", default=None, help="PART/OF, for example 0/2: work only on the companies whose symbol hashes to this part, so several workers can run side by side")
    p_pz.add_argument("--stale-not-rated", action="store_true", help="only the companies NOT RATED by the old classification check (report older than the current classification rules); at most 300 per run, 1 second apart. Run once after deploying the classification fix")
    p_rt = sub.add_parser("refresh-technicals", help="daily, after the close: recalculate ONLY the short/long-term technical view of every stored Prism report from fresh Dhan daily candles (the report's other figures are untouched); resumable, paced, gives way to members; result at /api/technicals/status")
    p_rt.add_argument("--limit", type=int, default=2500, help="companies per run")
    p_rt.add_argument("--max-minutes", type=float, default=45.0)
    p_rt.add_argument("--shard", default=None, help="PART/OF, for example 0/2: only the companies whose symbol hashes to this part")
    p_rt.add_argument("--symbols", nargs="*", default=None, help="only these companies (default: every stored report that is behind the newest session)")
    p_rt.add_argument("--force", action="store_true", help="recalculate even companies already at the newest session")
    p_sec = sub.add_parser("refresh-sectors", help="nightly, after the close: Sector Pulse. Brings NSE's daily files up to date (fetch-nse; reports honestly when NSE refuses this server), runs the finlit_technicals batch into a NEW folder and swaps it in atomically, so the last good set keeps serving on any failure (docs/SECTORS.md); recorded at /api/sectors/status and run:refresh-sectors")
    p_sec.add_argument("--no-fetch", action="store_true", help="do not download from NSE; build from the files already in SECTOR_NSE_DIR")
    p_sec.add_argument("--force", action="store_true", help="build even when the NSE files are the ones the live set was built from")
    p_sec.add_argument("--symbols", nargs="*", default=None, help="only these stocks (testing; never replaces the live set unless the checks pass)")
    p_sec.add_argument("--import", dest="import_dir", default=None, metavar="FOLDER", help="do not build: check and swap in a batch output folder built elsewhere (python -m finlit_technicals batch --out ...) and uploaded to the server")
    sub.add_parser("forecast-calibrate", help="nightly, after the statements load: the walk-forward accuracy test of the models the forecast page shows, over every company's stored financials; replaces the rows of forecast_calibration (ranges and accuracy for GET /api/forecast) in one transaction, or keeps the previous rows when it fails (finlit/forecast/job.py; database only)")
    p_lf = sub.add_parser("refresh-learn-facts", help="A14: every deep report's facts worked out from the database (finlit/learn/nightfacts.py), the oldest first, until --max-minutes; the rest at the next run")
    p_lf.add_argument("--max-minutes", type=float, default=20.0, help="start no new doc after this many minutes")
    p_lds = sub.add_parser("refresh-learn-docs", help="after each sector build: FinLit Learn's docs written again with the nightly data date (task #640 rework; finlit/learn/loader.py nightly): the checks, FinLit AI's chunks and the as-of date of every section that reads FinLit's data")
    p_lds.add_argument("--allow-older-release", action="store_true",
                   help="after a deliberate rollback only: write the docs even though a newer release wrote them last (#910; deploy/aws/README.md)")
    p_br = sub.add_parser("refresh-breadth", help="after each sector build: market breadth for Sector Pulse (Phase 2 pack 01): how many of the stocks the page scans closed above their simple 20/50/200-day averages, rose or fell, made a new 52-week high or low, for each session of the past year and by company size (finlit/breadth_job.py); new sessions only")
    p_br.add_argument("--rebuild", action="store_true", help="count every session of the past year again and overwrite the stored rows (normally a stored session is never recounted)")
    p_rs = sub.add_parser("refresh-rotation-sets", help="after each sector build: the rotation map's Company size and My stocks (Phase 2 pack 02): the rotation engine on four company-size groups and on every NSE stock as its own group, against the average group (finlit/rotation_sets_job.py)")
    p_rs.add_argument("--force", action="store_true", help="work the rows out again even when the board's session is already stored")
    sub.add_parser("prism-quarters", help="by hand, looks only (task #945; finlit/prism_quarters.py): the FinLit Prism ratings that read a quarter of the second source, and how far each score moves without it")
    p_ap = sub.add_parser("audit-prism", help="why are companies NOT RATED or PROVISIONAL? Buckets by reason (classification label, low confidence, thin history), one database query, no provider calls; stores the summary in mf_meta ('prism-audit:last')")
    p_ap.add_argument("--statement", default="consolidated", choices=("consolidated", "standalone"))
    p_fr = sub.add_parser("fill-mf-returns", help="fill the 1, 3 and 5 year returns of every fund that has none, from the public mirror of AMFI's data (held funds first; each fund's newest NAV is checked against AMFI's)")
    p_fr.add_argument("--limit", type=int, default=400, help="funds per run")
    p_fr.add_argument("--max-minutes", type=float, default=10.0)
    p_bh = sub.add_parser("backfill-history", help="nightly: weekly closes back to 2004 from the provider's daily quotes, for the Leader / Laggard reliability backtest (resumable, biggest companies first)")
    p_bh.add_argument("--limit", type=int, default=300, help="companies per run")
    p_bh.add_argument("--max-minutes", type=float, default=60.0)
    p_bh.add_argument("--results-first", action="store_true", help="companies that declared results lately first (fills the results calendar's all-time high)")
    sub.add_parser("backtest-leadership", help="quarterly: has leadership held in each peer group? Stores the hit rates behind the reliability card")
    p_ls = sub.add_parser("refresh-listing", help="nightly: price, market cap and 52-week range of EVERY listed company from the provider's market-wide quote list (two calls, one short write)")
    p_ls.add_argument("--force", action="store_true", help="run even if it ran in the last few hours")
    for _name, _help in (("refresh-etf", "nightly: ETF prices and history from Upstox (never overwrites good rows with a short answer)"),
                         ("refresh-mf", "nightly: mutual fund NAVs from AMFI (never overwrites good rows with a short answer)")):
        _p = sub.add_parser(_name, help=_help)
        _p.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours (a clean run) or the last 15 minutes (a partial one): redeploys must not repeat a full load")
        if _name == "refresh-etf":
            _p.add_argument("--resume", action="store_true", help="fetch only the ETFs not fetched since the last market close (a retry after a partial run)")
    p_ff = sub.add_parser("refresh-facts", help="nightly: fund facts from AMFI (scheme master, expense ratios, quarterly average AUM) for funds and ETFs; run after refresh-mf")
    p_ff.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_mi = sub.add_parser("refresh-industry", help="daily: AMFI's monthly category report (industry AUM, net flows, folios by scheme category) for the Mutual Fund Insights page; resumable, only new or re-published months are read")
    p_mi.add_argument("--since", default=None, help="first month to load, YYYY-MM (default and earliest: 2019-04, the first category-wise report)")
    p_mi.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_eod = sub.add_parser("refresh-eod", help="after the close: the day's official closes of every company from NSE's and BSE's end-of-day files, as soon as they are out (finlit/eod_bhav.py)")
    p_eod.add_argument("--date", default=None, help="the session to load (YYYY-MM-DD); default: today")
    p_eod.add_argument("--exchange", choices=("NSE", "BSE"), default=None, help="only this exchange's file")
    p_cdl = sub.add_parser("refresh-candles", help="nightly, after the close: daily candles from the exchange (Dhan, NSE first) into daily_candles, for prices, volume and the chart patterns")
    p_cdl.add_argument("symbols", nargs="*", help="only these companies (default: every company, the longest-unloaded first)")
    p_cdl.add_argument("--days", type=int, default=1150, help="history to load for a company seen for the first time")
    p_cdl.add_argument("--limit", type=int, default=None)
    p_cdl.add_argument("--max-minutes", type=float, default=150.0, help="time box; companies left when it is reached are first in line on the job's next try (the run is recorded as partial)")
    p_ps = sub.add_parser("refresh-price-sections", help="nightly, after refresh-candles: rewrite ONLY the chart sections (price-1M ... price-MAX) of every stored report from daily_candles; no provider calls; resumable (a chart already at its newest candle is left alone)")
    p_ps.add_argument("symbols", nargs="*", help="only these companies (default: every stored report)")
    p_ps.add_argument("--force", action="store_true", help="rewrite charts that already end on their newest candle too")
    p_ps.add_argument("--max-minutes", type=float, default=40.0, help="no new chunk of companies after this long; the next run continues (it skips charts already current)")
    p_di = sub.add_parser("refresh-instruments", help="weekly: Dhan's public instrument file (ISIN, surveillance flag, margin eligibility, F&O status of every NSE and BSE equity); needs no account")
    p_di.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_lf = sub.add_parser("refresh-lab-flow", help="every 3 minutes in market hours: the Trading Lab's Order Flow snapshot of every F&O stock (one Dhan quote call; lab/flow.py)")
    p_lf.add_argument("--history-seconds", type=float, default=90.0, help="at most this long filling missing previous-session open interest from Dhan's daily history")
    p_lr = sub.add_parser("refresh-lab-rsi", help="every 15 minutes in market hours: the Trading Lab's RSI heatmap of every F&O stock (5-minute candles from Dhan, daily closes from price_daily; lab/rsi.py)")
    p_lr.add_argument("--max-minutes", type=float, default=6.0, help="stop starting Dhan calls after this long; stocks not reached keep their stored candles")
    sub.add_parser("refresh-market-mood", help="every 30 minutes in the day: the Trading Lab's Market mood world headlines from Google News, scored by the sentiment model (lab/mood.py)")
    p_lc = sub.add_parser("refresh-lab-candles", help="weekdays 15:55 and 19:30 IST: the Trading Lab's 5-minute candle store of every F&O share for the Time Machine (candles_5m, about 100 days; lab/candles5m.py)")
    p_lc.add_argument("--max-minutes", type=float, default=6.0, help="stop starting Dhan calls after this long; shares not reached go first next run")
    p_ws = sub.add_parser("refresh-world-sources", help="every 15 minutes: the Global Desk's fallback groups, each served from its first healthy source (world/resolver.py; docs/WORLD.md Part 22)")
    p_ws.add_argument("--max-minutes", type=float, default=3.0, help="stop starting groups after this long; the groups not reached go first next run")
    p_ww = sub.add_parser("refresh-world-wire", help="every 5 minutes: the Global Desk's official wire; every official source in use read at its own pace into news_items, each new item linked to the entity dictionary, one-line summaries through the AI router where a provider is ready (world/wire.py; docs/WORLD.md Part 3)")
    p_ww.add_argument("--max-minutes", type=float, default=3.0, help="ask no new source after this long; the sources not reached are due first next run")
    p_wn = sub.add_parser("refresh-world-news", help="every 10 minutes: the Global Desk's media lane; publisher feeds, Google News searches and Currents read at their own pace into news_items as media items, tip and brokerage-call headlines held back with their reason, names linked (world/media.py; docs/WORLD.md Part 4)")
    p_wn.add_argument("--max-minutes", type=float, default=3.0, help="ask no new source after this long; the sources not reached are due first next run")
    p_wc = sub.add_parser("refresh-world-cluster", help="every 10 minutes: the Global Desk's stories; the last 72 hours of wire and media items grouped into one story per event, each story's figures, FinLit's own summaries through the AI router (world/cluster.py; docs/WORLD.md Part 4)")
    p_wc.add_argument("--max-minutes", type=float, default=4.0, help="ask no summary after this long; the stories not reached are asked next run")
    p_wt = sub.add_parser("refresh-world-tag", help="every 10 minutes: the Global Desk's story impact tags; each new or changed story of the last 7 days matched to the world drivers by FinLit's rules, with what matched, into story_drivers (world/impact.py; docs/WORLD.md Part 10)")
    p_wt.add_argument("--max-minutes", type=float, default=2.0, help="start no new batch after this long; the stories not reached go first next run")
    p_wcls = sub.add_parser("refresh-world-classify", help="every 30 minutes: the Global Desk's impact engine v2; new and changed stories typed by event (rules first, then the AI router's batched classification), linked, gated, and evidenced cards for the gated ones (world/classify.py, world/impact_v2.py; docs/WORLD.md Part 15)")
    p_wcls.add_argument("--max-minutes", type=float, default=4.0)
    sub.add_parser("world-classify-record", help="by hand: replace the recorded classify answers of the gold set with a live provider's, through the AI router (world/classify.py record_gold; docs/WORLD.md Part 15)")
    p_wgold = sub.add_parser("refresh-world-gold", help="nightly: the Global Desk's gold set; 300 labelled stories scored with the dictionary and rules the server holds, precision and recall for driver tags, entity links and India relevance into world_gold_runs (world/gold.py; docs/WORLD.md Part 12)")
    p_wgold.add_argument("--max-minutes", type=float, default=2.0, help="kept for the supervisor's command line; one scoring takes seconds")
    p_wa = sub.add_parser("refresh-world-alerts", help="every 10 minutes: Global Desk alerts and exposure digests (Part 19, world/alerts_job.py): new market-moving stories that reach members' saved feeds, holdings and watchlists, one alert a story a member, quiet hours and a daily number; the daily digest after the evening wrap and the weekly one on Sunday; opt-in e-mail through SES. Held (and recorded) while world_desk or world_alerts is off (docs/WORLD.md Part 19)")
    p_wa.add_argument("--max-minutes", type=float, default=3.0, help="no new member after this long; the rest next run")
    p_we = sub.add_parser("refresh-world-entities", help="nightly: the Global Desk's entity dictionary: NSE rename files, entities and aliases from FinLit's tables, Wikidata names, GDELT organisation names (world/entities_job.py; docs/WORLD.md Part 2)")
    p_we.add_argument("--max-minutes", type=float, default=12.0, help="no new Wikidata batch and no GDELT step after this long; what was not reached goes first next night")
    sub.add_parser("learning-loop", help="nightly: the learning loop (FinLit AI D9, task #821): each new thumbs-down on a FinLit AI answer labelled by the question bank (bank id, bucket, intent) and matched to the Learn document FinLit's search finds, counted in ai_learning_gap (never the member's words); the Answer check's set 'members' and the next documents read it (finlit/ask/learning.py)")
    p_ul = sub.add_parser("refresh-unlisted", help="weekday nights: unlisted companies and their reported figures (FinLit AI A12b, task #791): the register and the per-industry files, the listed check, then each free official source family on its own rhythm (AMFI fund-house AUM, TRAI's operator tables, GI Council's insurer-wise premiums, FADA's maker-wise vehicle retail, SEBI's draft offer documents), rules only, each figure with its link, period and quote (finlit/unlisted/job.py; docs/finlit-ai/UNLISTED.md)")
    p_ul.add_argument("--max-minutes", type=float, default=5.0, help="no new source family is started after this long; the rest next run")
    p_ul.add_argument("--force", action="store_true", help="read every family now, whatever its rhythm (a one-off check)")
    p_ul.add_argument("--family", action="append", help="only this family (amfi, trai, gic, fada, sebi); may be given more than once")
    p_wg = sub.add_parser("refresh-world-gdelt", help="every 15 minutes: GDELT coverage and tone; GDELT's 15-minute GKG files (English and translingual) streamed, each article linked to the Global Desk's entities and drivers, articles, outlets and tone per entity, driver and IST day; the DOC API's 90-day context for two drivers a run (world/coverage.py; docs/WORLD.md Part 5)")
    p_wg.add_argument("--max-minutes", type=float, default=5.0, help="no new file and no DOC API call after this long; files not reached go first next run")
    p_si = sub.add_parser("second-income-proof", help="once, by hand (task #944; finlit/second_income_proof.py): looks at the second source's live income statements of a few companies beside the stored ones; writes nothing")
    p_si.add_argument("--symbols", nargs="*", default=None)
    p_dc = sub.add_parser("audit-data-checks", help="nightly, read-only (launch pipeline L9, task #675): 20 date-seeded companies against a second source (the exchange's own close, the annual accounts' share count, Upstox's quarterly results when a token is set), splits and bonuses end to end, and last-updated dates on company pages, fund pages and the sitemap; stores the result for Console > Data health (finlit/datachecks.py)")
    p_dc.add_argument("--max-minutes", type=float, default=6.0, help="no new company after this long; the result is stored with what was checked")
    p_dc.add_argument("--date", default=None, help="repeat the draw of this day (YYYY-MM-DD); default today (IST)")
    p_ac = sub.add_parser("run-ai-canary", help="daily: the AI router's canary, a small fixed set through each enabled provider, one batched call each; a provider whose score drops is demoted (ai/canary.py; docs/WORLD.md Part 23)")
    p_ac.add_argument("--max-minutes", type=float, default=4.0, help="ask no new provider after this long; the run is recorded with what it has")
    p_od = sub.add_parser("offload-dispatch", help="every 30 minutes: Global Desk offloaded compute; sends each offloaded task to its free runner in the NIGHT window (GitHub workflow_dispatch), expires runs past their deadline, runs the reduced version on the server when a runner did not deliver (world/offload/dispatch.py; docs/WORLD.md Part 24)")
    p_od.add_argument("--max-minutes", type=float, default=3.0, help="no new task after this long")
    p_od.add_argument("--task", default=None, help="only this offloaded task")
    p_od.add_argument("--force", choices=("dispatch", "fallback"), default=None, help="send it now (outside the NIGHT window too), or run the reduced version on the server now")
    p_da = sub.add_parser("deep-auto", help="weekly, Saturday night: the deep reports' writer (task #862, A3-auto) sent to the free machine; the reports are checked here when they come back")
    p_da.add_argument("--max-minutes", type=float, default=3.0)
    p_da.add_argument("--force", choices=("dispatch",), default=None, help="send now")
    p_ow = sub.add_parser("own-writer", help="every 30 minutes: FinLit AI's own writer (task #814, plan F6; ask/ownwriter.py): in the NIGHT window the night's data packs of the most-asked questions (FinLit's data as the Free plan sees it, no outside AI), then the own-writer task sent to GitHub Actions (a small open model writes; every answer checked here before it is kept); the facts-only version when the runner did not deliver")
    p_ow.add_argument("--max-minutes", type=float, default=15.0, help="stop reading packs after this many minutes")
    p_ow.add_argument("--force", choices=("packs", "dispatch", "fallback"), default=None, help="read the packs now, send now, or store the facts-only version now")
    p_is = sub.add_parser("impact-stats", help="every 30 minutes on weekday nights: Global Desk factor statistics (Part 14a) and analogs and event studies (Part 14b); sends the factor-betas and analog-stats tasks to GitHub Actions (workflow_dispatch), expires a run past its deadline and, when the runner did not deliver, computes the reduced version on the server (factor-betas: the 35 sectors and the 100 largest companies; analog-stats: the 35 sectors; world/offload/factors.py and analogs.py; docs/WORLD.md Part 14)")
    p_is.add_argument("--max-minutes", type=float, default=3.0, help="no new task after this long")
    p_is.add_argument("--force", choices=("dispatch", "fallback"), default=None, help="send it now (outside the night too), or run the reduced version on the server now")
    p_is.add_argument("--task", choices=("factor-betas", "analog-stats"), default=None, help="only this task (with --force: default factor-betas)")
    p_xe = sub.add_parser("exposure-extract", help="every 30 minutes on weekday nights: Global Desk cited extraction (Part 13b); reads stored annual reports (each new one within a month, then the 500 largest companies), chooses pages by keyword and table cues, asks the AI router's extract task for figures with exact quotes and keeps only quote-checked figures as waiting rows for review (world/exposure_extract.py; docs/WORLD.md Part 13b)")
    p_xe.add_argument("--max-minutes", type=float, default=10.0, help="no new report after this long")
    p_xe.add_argument("--limit", type=int, default=40, help="at most this many reports a run")
    p_xe.add_argument("--symbol", action="append", default=None, help="read only this company's reports (may be given more than once)")
    p_gc = sub.add_parser("refresh-global-cues", help="twice a day: the Trading Lab's Global cues series from their publishers' own free files (Federal Reserve Board H.15 US yields, the US Treasury's file only when the Board does not give them, New York Fed EFFR, Federal Reserve Board H.10 dollar index and EUR/JPY/CNY, EIA WTI and Brent; FRED only as the last fallback; lab/global_cues.py)")
    p_gc.add_argument("--max-minutes", type=float, default=2.0, help="the whole run's deadline: nothing more is asked after this long, what came is saved (each request has 15 s)")
    p_wm = sub.add_parser("refresh-world-markets", help="every hour: the Global Desk's world data store (world_quotes_daily): the official series not fetched in the last 3 hours (world/series.py), the FBIL rupee and the market feeds (FRED index series, Twelve Data, EODHD; world/quotes.py) not fetched in the last 45 minutes, each day under its register source (world/markets.py; docs/WORLD.md Part 1)")
    p_wm.add_argument("--max-minutes", type=float, default=2.0, help="the fetch's deadline: nothing more is asked after this long, what came is stored (each request has 15 s)")
    p_wg = sub.add_parser("refresh-world-gauges", help="every hour: FinLit-computed gauges (Global Desk Part 26, world/gauges.py): reads the inputs that are due (Yahoo Finance every run; ECB, Bank of England, Bank of Japan, IMF PortWatch and Drewry twice a day; the World Bank Pink Sheet once a day) into world_quotes_daily, then works out every gauge with its inputs into world_gauges (docs/WORLD.md Part 26)")
    p_wg.add_argument("--max-minutes", type=float, default=3.0, help="the fetch's deadline: nothing more is asked after this long, what came is stored and the gauges are worked out")
    p_ws = sub.add_parser("refresh-world-screen", help="every 5 minutes: the world markets screen (Global Desk Part 7, world/screen.py): GIFT Nifty (NSE IX) and bitcoin and ether (Coinbase) every run, about 64 Yahoo Finance symbols every 10 minutes in 4 calls, the NSE IX settlement when a trading day is missing, Cboe's VIX and CCIL's India 10-year every 6 hours, the World Bank's emerging-market figures weekly; latest prices into world_quotes_live, finished sessions into world_quotes_daily (docs/WORLD.md Part 7)")
    p_ws.add_argument("--max-minutes", type=float, default=2.0, help="the reads' deadline: nothing more is asked after this long, what came is stored")
    p_wc = sub.add_parser("refresh-world-calendar", help="twice a day and in each release's 35-minute window: the Global Desk's economic calendar (econ_events): Nasdaq's economic calendar, the Fed, ECB and Bank of Japan meeting pages, the Cleveland Fed's inflation nowcast (world/calendar.py; docs/WORLD.md Part 8)")
    p_wc.add_argument("--max-minutes", type=float, default=3.0, help="nothing more is asked after this long; what came is stored")
    p_wc.add_argument("--full", action="store_true", help="do the full read now (Nasdaq's 15 days, the meeting pages and the nowcast when they are due)")
    p_wb = sub.add_parser("refresh-world-brief", help="at 07:50 and 20:30 IST: the India pre-open brief and the evening wrap (Global Desk Part 11, world/brief.py), built from FinLit's own stored figures, stories and calendar into world_briefs; the optional AI-assisted summary through the AI router's brief task; releases the router's morning reserve (docs/WORLD.md Part 11)")
    p_wb.add_argument("--max-minutes", type=float, default=3.0, help="the whole run's deadline (the AI summary is given what is left, less 30 s)")
    p_wb.add_argument("--edition", choices=("auto", "morning", "evening"), default="auto", help="auto: the edition owed now (morning from 07:50 IST, evening from 20:30 IST)")
    p_wb.add_argument("--date", default=None, help="the IST day of the edition (YYYY-MM-DD; default today)")
    p_wb.add_argument("--force", action="store_true", help="build the edition again even when it is already stored")
    p_wb.add_argument("--no-ai", action="store_true", help="the template only; the AI router is not asked")
    sub.add_parser("refresh-lab-oi-flow", help="every 3 minutes in market hours: the Trading Lab's OI Flow snapshot of each index's nearest-expiry option chain (site-wide chain turns; lab/oiflow.py)")
    p_ls = sub.add_parser("refresh-lab-scanner", help="weekday evenings, after the day's candles: which NSE stocks' latest daily bar matches each of the Trading Lab's 23 fixed rules (lab/scanner.py; stored candles only)")
    p_ls.add_argument("--max-minutes", type=float, default=12.0, help="no new batch of stocks after this long; the result says it stopped early, after how many of how many")
    p_cm = sub.add_parser("refresh-commodities", help="commodity prices: MCX futures from Dhan and international prices from metals.dev / MetalpriceAPI into Redis (--loop: keeps running)")
    p_cm.add_argument("--loop", action="store_true")
    p_ch = sub.add_parser("refresh-commodity-history", help="nightly: daily candles of every MCX commodity on the site from Dhan's historical endpoint (near-month futures) into commodity_daily; three years on first sight, then only new sessions; resumable (finlit/commodity_history.py, task #460)")
    p_ch.add_argument("codes", nargs="*", help="only these commodity codes (default: every commodity with an MCX contract)")
    p_ch.add_argument("--days", type=int, default=1100, help="history to load for a commodity seen for the first time")
    p_ch.add_argument("--max-minutes", type=float, default=12.0, help="no new call after this long; the commodities left are first in line on the next try (recorded as partial)")
    p_hp = sub.add_parser("history-probe", help="how many yearly statements each source holds for a few old companies (recorded at /api/mf/status, run:history-probe)")
    p_hp.add_argument("symbols", nargs="*", default=None)
    sub.add_parser("dhan-check", help="prove the Dhan credentials work: token, instrument file, RELIANCE's last price and candles (prints no secret)")
    p_dc = sub.add_parser("refresh-portfolios", help="fund holdings, sector split, benchmark and exit loads from the fund houses' monthly portfolio files and AMFI scheme details (resumable; files already read are skipped)")
    p_dc.add_argument("--only", nargs="*", default=None, help="steps (isin performance loads) or fund-house keys (sbi nippon ...)")
    p_dc.add_argument("--skip", nargs="*", default=None, help="steps or fund-house keys to leave out")
    p_dc.add_argument("--months", type=int, default=None, help="month-ends to read per fund house (default: the latest 3)")
    p_dc.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran in the last N hours")
    p_sc = sub.add_parser("score-mf", help="daily, after refresh-portfolios: Mutual Fund Score of every Growth scheme; exchange-traded funds are not scored (finlit/mfscore; one transaction, idempotent); recorded at /api/mf/status (run:score-mf)")
    p_sc.add_argument("--symbols", nargs="*", default=None, help="AMFI scheme codes or ETF symbols: the whole universe is scored (peer medians need it) but only these are written")
    p_sc.add_argument("--limit", type=int, default=None, help="testing only: score just the first N schemes and N ETFs (their peer sets are then not the real ones); never removes other rows")
    p_sc.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_ms = sub.add_parser("refresh-mf-screen", help="nightly, after refresh-facts / refresh-industry / refresh-portfolios: the Mutual Fund Screener's figures (volatility, worst month, downside capture, ranks in category, exit load, portfolio and category-flow summaries, theme tags) from tables already held; one transaction, idempotent, no network (finlit/mfscreen); recorded at /api/mf/status (run:refresh-mf-screen)")
    p_ms.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_mfl = sub.add_parser("refresh-mf-flags", help="nightly, after refresh-mf / refresh-facts / refresh-portfolios: every fund's red flags (task #655, finlit/mfflags) from tables already held, and the 5-year back-test of the NAV rules; one transaction, idempotent, no network; recorded at /api/mf/status (run:refresh-mf-flags)")
    p_mfl.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_fc = sub.add_parser("check-funds", help="nightly, after refresh-mf / refresh-facts / refresh-portfolios / refresh-etf: every mutual fund and ETF figure checked against its public source (task #656 F, finlit/fundcheck.py): AMFI's NAV file read again, then the stored AUM, expense ratio, returns, ETF price date, premium and index; the failures go to the admin report (GET /api/admin/fund-checks); recorded at /api/mf/status (run:check-funds)")
    p_fc.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_bf = sub.add_parser("backfill-mf", help="resumable: the full NAV history from AMFI (since April 2006), one fund house at a time; houses loaded with five years get only the missing older years")
    p_bf.add_argument("--amc", default="all", help="AMFI fund house id or name, or all")
    p_bf.add_argument("--force", action="store_true")
    p_lg = sub.add_parser("refresh-logos", help="nightly: company and fund-house logos from their own websites (robots.txt obeyed; blocked sites are left alone)")
    p_lg.add_argument("--limit", type=int, default=300, help="sites to try in one run (300: about 6-10 minutes at 4 at a time, inside the job's 30)")
    p_lg.add_argument("--profiles", type=int, default=100, help="provider company-profile calls for large companies with no website on file")
    p_mc = sub.add_parser("refresh-macro", help="nightly: India macro data from MoSPI (CPI, WPI, GDP, IIP, PLFS) and the RBI (policy rates, weekly reserves and credit)")
    p_mc.add_argument("--full", action="store_true", help="reload the full history (the first run does this by itself)")
    p_mc.add_argument("--only", nargs="*", default=None, help="steps: cpi wpi gdp iip plfs rbi_tables rbi_home rbi_wss")
    p_mc.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_mo = sub.add_parser("refresh-macro-outlook", help="evening and on new data: the Macro & Sector Outlook (finlit/macro_outlook): stored macro and commodity series -> observations with provenance -> signals -> sector scores -> immutable snapshots -> cache; database only, never calls a source")
    p_mo.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_mo.add_argument("--reconstruct-months", type=int, default=24, help="month-end history to build once for a model version that has none (labelled reconstructed)")
    p_fl = sub.add_parser("refresh-flows", help="nightly: FII/DII institutional flows from NSDL (FPI and DII reports) and NSE's participant-wise open-interest files, plus Nifty closes for the correlation")
    p_fl.add_argument("--full", action="store_true", help="reload the full FPI history, month by month (the first run does this by itself)")
    p_fl.add_argument("--only", nargs="*", default=None, help="steps: fii dii nse oi nifty")
    p_fl.add_argument("--max-age-hours", type=float, default=None, help="skip when this ran fine in the last N hours")
    p_fs = sub.add_parser("refresh-fpi-sectors", help="nightly: NSDL's fortnightly sector-wise FPI report (task #562): the fortnights not yet read, newest first, a few pages a run")
    p_fs.add_argument("--max-reports", type=int, default=8, help="at most this many report pages a run")
    p_fs.add_argument("--max-minutes", type=float, default=4.0, help="no new request after this many minutes")
    p_bd = sub.add_parser("backfill-dii", help="resumable: fill earlier days of DII flows from NSDL's own DII date form (insert-only, strictly validated); stops where NSDL has nothing older")
    p_bd.add_argument("--from", dest="start", default="2025-04-01", help="oldest day to try (YYYY-MM-DD)")
    p_bd.add_argument("--to", dest="end", default=None, help="newest day to try (default: the day before NSDL's first known DII report)")
    p_bd.add_argument("--max-requests", type=int, default=150)
    p_sw = sub.add_parser("switch-get", help="print 1 or 0 for an admin switch (loads: unreadable database = 0, paused); no migration, no other output")
    p_sw.add_argument("name", choices=["loads", "loads-explicit", "web"])   # loads-explicit: paused only when an admin switched it off (an unreadable database does not pause the light results jobs)
    p_sv = sub.add_parser("supervise", help="the job supervisor (finlit/jobs, docs/JOBS.md): decides what is due, runs it within the machine's limits, retries failures; runs for ever, or --once for one pass")
    p_sv.add_argument("--once", action="store_true", help="start what is due now, wait for it to finish, print the table and exit")
    p_sv.add_argument("--dry-run", action="store_true", help="only print what is due and why; start nothing, write nothing")
    p_sv.add_argument("--no-wait", action="store_true", help="with --once: do not wait for the started jobs")
    sub.add_parser("jobs-status", help="print the same JSON as GET /api/jobs/status")
    p_dg = sub.add_parser("deploy-gate", help="asked by auto-deploy.sh before a deploy: 'go' (exit 0) when no long job runs, or 'wait' (exit 3) while one does, holding new long jobs so the gap comes soon (finlit/jobs/deploy_gate.py); 'release' after the deploy")
    p_dg.add_argument("action", choices=["check", "release"])
    p_dg.add_argument("sha", nargs="?", default="")
    p_dg.add_argument("--since", type=float, default=None, help="when this move was first pending (seconds since 1970; deploy.sh's jobs_pending_since): the batching clock")
    p_dg.add_argument("--urgent", action="store_true", help="a commit in this move is marked [jobs-urgent]: the move does not wait for JOBS_MOVE_SPACING_MIN (it still waits for the running long jobs)")
    p_ad = sub.add_parser("audit-data", help="read-only data audit of the whole site: what is missing, stale or the wrong kind of data, per feature; prints a table and writes JSON (docs/DATA-AUDIT.md); not scheduled; exit code 0 always")
    p_ad.add_argument("--only", nargs="+", metavar="FEATURE", help="check only these feature groups: stocks screeners funds etfs indices commodities macro flows news logos dhan jobs keys")
    p_ad.add_argument("--quick", action="store_true", help="smaller samples and no heavy checks (about half the time)")
    p_ad.add_argument("--json", default="/tmp/audit-data.json", help="where to write the same findings as JSON (default /tmp/audit-data.json)")  # nosec B108 - the founder asked for exactly this report path; the file holds findings only
    sub.add_parser("canary", help="compare a few reference companies' stored price, close and market value with the exchange's own close (daily_candles), no provider call; one FinEdge probe while it has a key (task #837; recorded at /api/jobs/status)")
    p_drain = sub.add_parser("drain-queue")
    p_drain.add_argument("--loop", action="store_true")
    return parser


def resident(args: argparse.Namespace) -> Optional[str]:
    """The commands that run for the life of the jobs container (deploy/scheduler.sh): the supervisor and the two --loop commands. Only these
    trim their heap in the background (finlit/memtrim.py); a job process exits after its run and gives everything back anyway."""
    if args.cmd == "supervise" and not getattr(args, "once", False):
        return "supervise"
    if args.cmd in ("drain-queue", "refresh-commodities") and getattr(args, "loop", False):
        return args.cmd
    return None


# Commands an operator runs by hand whose statements read the whole FinEdge capture: 300 s a statement, not the website's 10 s (24 Dec 2026, for #899)
BY_HAND_LONG = ("finedge-ask-again", "export-finedge-capture")


async def main(argv: Optional[List[str]] = None, settings: Optional[Settings] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "finedge-ask-again":   # 24 Dec 2026 (for #899): the named set needs its choice, and the choice only goes with it
        named, chose = "symbols" in args.sets, bool(args.symbols.strip() or args.endpoint.strip())
        if named and not (args.symbols.strip() and args.endpoint.strip()):
            parser.error("finedge-ask-again symbols needs --symbols and --endpoint")
        if chose and not named:
            parser.error("--symbols and --endpoint go only with the set 'symbols'")
        if named:
            from .finedge_ask_again import named_rows
            try:
                named_rows(args.symbols.split(","), args.endpoint, date.today())
            except ValueError as exc:
                parser.error(f"finedge-ask-again symbols: {exc}")
    label = resident(args)
    if label:   # 23 Dec 2026 (memory headroom, task #912): the jobs container's idle baseline is part of the host RAM the morning jobs wait on
        from . import memtrim
        memtrim.start_background(label, log=log)

    settings = settings or get_settings()
    if args.cmd == "switch-get":   # before Store.connect: must stay quick and quiet, and must work when the database is down
        from .sysctl import switch_get
        print(await switch_get(settings, args.name))
        return 0
    if args.cmd == "supervise":
        from .jobs.cli import supervise
        return await supervise(settings, once=args.once, dry_run=args.dry_run, wait=not args.no_wait)
    if args.cmd == "audit-data":   # read-only, own connection, no migration, nothing written to the database; never fails (exit 0)
        from .dataaudit import run_cli
        return await run_cli(settings, args.only, args.quick, args.json)
    if args.cmd == "results-reader-xbrl-compare":   # read-only (task #923): SELECT on document_pages only, no migration; one JSON on stdout
        from .resultsread import xbrlcmp
        store = await Store.connect(settings, migrate=False)
        try:
            scans = [s for s in await xbrlcmp.scanned(store, min(args.scans, 5)) if s not in args.symbols]
            res = await xbrlcmp.run(store, (list(args.symbols) + scans)[:20], budget=min(args.budget, 80), max_minutes=min(args.max_minutes, 20.0))
            res["scans"] = scans
        finally:
            await store.close()
        print(json.dumps(res, indent=1, default=str))
        return 0
    if args.cmd == "results-xbrl-probe":     # read-only (task #923): no database, nothing written; one JSON on stdout
        from .resultsread import xbrl as rx
        print(json.dumps(await rx.probe(args.symbols[:5], budget=min(args.budget, 30)), indent=1, default=str))
        return 0
    if args.cmd == "deploy-gate":   # quick and quiet: one line on stdout; no migration
        from .jobs import deploy_gate
        store = await Store.connect(settings, migrate=False)
        try:
            if args.action == "release":
                await deploy_gate.release(store)
                print("released")
                return 0
            d = await deploy_gate.check(store, args.sha, pending_since=args.since, urgent=args.urgent)
            print(("go: " if d.go else "wait: ") + d.reason)
            return 0 if d.go else 3
        finally:
            await store.close()
    if args.cmd == "results-reader-check":   # read-only (task #923): no migration, nothing written; one JSON on stdout
        from .resultsread import check as rr_check
        store = await Store.connect(settings, migrate=False)
        try:
            res = await rr_check.run(store, symbols=args.symbols, limit=args.limit, filings=args.filings, quarters=args.quarters,
                                     max_minutes=min(args.max_minutes, 20.0), show=args.show)
        finally:
            await store.close()
        print(json.dumps(res, indent=1, default=str))
        return 0
    if args.cmd == "jobs-status":
        store = await Store.connect(settings, migrate=False)
        try:
            from .jobs import status as jobs_status
            print(json.dumps(await jobs_status.build(store, store.redis), indent=2, default=str))
        finally:
            await store.close()
        return 0
    if args.cmd == "audit-coverage":   # needs the provider only, no database
        import random
        async with FinEdgeClient(settings, routed=False) as client:   # it checks FinEdge itself (Part 13: never the platform)
            names = list(args.symbols) or [r["symbol"] for r in await client.stock_symbols()]
            picks = list(args.symbols) or random.Random(args.seed).sample(names, min(args.sample, len(names)))
            deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes and args.max_minutes > 0 else None
            res = await audit_coverage(client, picks, deadline)
        if args.record and res["checked"]:
            store = await Store.connect(settings, migrate=True)
            try:
                for sym, cov in res["all"].items():
                    await store.save_coverage(sym, "consolidated", cov)
            finally:
                await store.close()
        print(f"checked {res['checked']} of {len(picks)}  provider state {res['byState']}  mismatches {len(res['mismatches'])}  provider-empty {len(res['providerEmpty'])}  errors {len(res['errors'])}  not started (time limit) {res['skipped']}")
        for sym, lines in res["mismatches"]:
            print("MISMATCH", sym, "; ".join(lines))
        for sym in res["providerEmpty"][:15]:
            print("provider sent nothing:", sym)
        for sym, why in res["errors"][:15]:
            print("not checked:", sym, why)
        if picks and not res["checked"]:
            print("FAILED: not one company could be checked (the provider did not answer): " + audit_failure(res, getattr(client, "throttled", 0)))
            return 2
        return 1 if res["mismatches"] else 0
    looping = args.cmd in ("drain-queue", "refresh-commodities") and getattr(args, "loop", False)
    # The two never-ending loops (waiting for the Redis flag; prices into Redis) start without a migration and without any query: the first thing they
    # need from Postgres, if anything, wakes it then. Every other command is a job: it connects, works, closes, and tells the wake budget (Redis) when.
    by_hand = BY_HAND_COMMAND_TIMEOUT_S if args.cmd in BY_HAND_LONG else None
    store = await Store.connect(settings, migrate=not looping, by_hand_timeout=by_hand)
    from .ai import ledger as _ledger   # task #780 (plan F0): the outside calls this job makes are written to the job's own database
    _ledger.use_pool(store.pool)
    from . import ai_modes        # task #794 (F2): every job follows the AI modes; local mode never reaches an outside AI host
    ai_modes.install()
    await ai_modes.load(store.pool)
    _modes_keep = asyncio.create_task(ai_modes.keep_fresh(store.pool)) if not looping else None   # a long job sees a switch within a minute
    from . import dataplatform
    dataplatform.set_pool(store.pool)        # Part 13: the stored copy (frozen) and the shadow results use this process's pool
    if not looping:
        await wake.mark_start(store.redis, args.cmd)
    beat = _start_job_heartbeat()
    try:
        if args.cmd == "migrate":
            from .isin import ensure_shipped
            meta = await ensure_shipped(store)   # the depository's ISIN list shipped with the code, when newer than the stored one (task #128)
            from . import company_names
            try:   # task #657: company names the provider cut at 35 characters, completed from the depository's list just loaded (about 15 rows)
                names = await company_names.complete_stored(store.pool)
            except Exception as exc:   # never stops a deploy: the nightly company-list import completes them too
                log.exception("cut company names not completed at start")
                names = {"error": type(exc).__name__}
            await store.invalidate_search()      # the search list carries each company's ISIN: rebuilt once after a deploy
            try:   # NSE's four levels for every company not yet placed by the current rules (task #192): stored data only, a few seconds
                placed = await store.classify_all()
            except Exception as exc:   # never stops a deploy: the next start tries again, and every saved report places its company
                log.exception("NSE classification not worked out at start")
                placed = {"error": type(exc).__name__}
            print("migrated; timescale =", store.timescale, "; ISIN list", (meta or {}).get("date"), (meta or {}).get("rows"), "; NSE classification", placed,
                  "; company names", names)
            return 0
        if args.cmd == "classify-companies":
            print(json.dumps(await store.classify_all(force=args.force)))
            return 0
        if args.cmd == "load-isin-list":
            from pathlib import Path
            from .isin import load_master
            print(json.dumps(await load_master(store, Path(args.file))))
            return 0
        if args.cmd == "canary":
            from .jobs.cli import run_canary
            return await run_canary(settings, store)
        if args.cmd == "errors-mail":
            from .auth.mailer import ConsoleMailer, ResendMailer
            from . import errortrack
            mailer = ResendMailer(settings.resend_api_key, settings.mail_from) if settings.mail_mode == "resend" and settings.resend_api_key else ConsoleMailer(store.pool)
            print(json.dumps(await errortrack.send_daily(store.redis, mailer, errortrack.mail_to(settings), settings.public_site_url)))
            return 0
        if args.cmd == "portfolio-notes":
            if args.warm:
                from .portfolio_pages import warm
                print(await warm.run(store, settings, args.max_minutes))
                return 0
            from .auth.mailer import ConsoleMailer
            from .portfolio_pages import tell
            print(await tell.run(store, settings, ConsoleMailer(store.pool), settings.public_site_url))   # bell and browser notices only: no mail leaves here
            from .push import dispatch as push_dispatch
            print({"push": await push_dispatch.run(store, reminders=False)})
            return 0
        if args.cmd in ("check-screens", "send-digest"):
            from .auth.mailer import ConsoleMailer, ResendMailer
            mailer = ResendMailer(settings.resend_api_key, settings.mail_from) if settings.mail_mode == "resend" and settings.resend_api_key else ConsoleMailer(store.pool)
            if args.cmd == "check-screens":
                from .screens import check_screens
                print(await check_screens(store.pool, mailer, settings.public_site_url), "screen alerts sent")
            else:
                from .digest import send_digests
                print(await send_digests(store.pool, mailer, settings.public_site_url), "digests sent")
            return 0
        if args.cmd == "copy-alerts":
            from .alerts2 import copyold
            async with store.pool.acquire() as conn:
                print(await copyold.copy(conn, dry=args.dry_run))
            return 0
        if args.cmd == "alerts2":
            from .alerts2 import jobs as alerts2_jobs
            return await alerts2_jobs.run(store, settings, args.run, args.days, args.sample, args.max_minutes)
        if args.cmd == "send-whatsapp":
            from . import whatsapp as wa
            if not wa.enabled():
                print({"status": "not_configured", "detail": "WAHA_URL / WAHA_API_KEY are not set"})
                return 0
            out = await wa.send_pending(store.pool, settings.public_site_url)
            out["pruned"] = await wa.prune(store.pool)
            print(out)
            return 0
        if args.cmd == "check-alerts":
            from .alerts import check_alerts
            from .auth.mailer import ConsoleMailer, ResendMailer
            mailer = ResendMailer(settings.resend_api_key, settings.mail_from) if settings.mail_mode == "resend" and settings.resend_api_key else ConsoleMailer(store.pool)
            from .alertengine import evaluate
            sent = await evaluate(store.pool, mailer, settings.public_site_url, args.kind)
            if args.kind != "daily":
                sent += await check_alerts(store.pool, mailer, settings.public_site_url)
            print(sent, "alerts sent")
            # task #854 (FinLit AI plan D15): web push for the notices flagged for the browser, and on the evening run the reminders before a
            # holding's results or call. It never stops the alerts: a fault is printed in its counts.
            from .push import dispatch as push_dispatch
            print({"push": await push_dispatch.run(store, reminders=args.kind == "daily")})
            return 0
        if args.cmd == "refresh-facts":
            from .disclosure import refresh as refresh_facts
            from .mf import last_run_age_hours, make_client, refresh_hot
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            result = await refresh_facts(store, settings)       # records its own result at /api/mf/status
            if result["aum"].get("status") == "ok":            # the ready-made top 100 is now ranked by fund size; a newly ranked scheme's
                async with make_client() as client:              # NAV series is fetched (with a client), never left missing
                    result["hot"] = await refresh_hot(store, client)
            print(result)
            if result["status"] == "ok":
                return 0
            from .jobs.reasons import PARTIAL_EXIT, essential_ok
            return PARTIAL_EXIT if result["status"] == "partial" and essential_ok(result) else 1   # master ok, TER and/or AUM not: degraded, not failed
        if args.cmd == "refresh-macro":
            from . import macro
            from .mf import last_run_age_hours, record_run
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last in ("ok", "partial") and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            result = await macro.refresh(store, full=args.full, only=args.only)
            await record_run(store, args.cmd, {"status": result["status"], "calls": result["calls"], "cards": result["cards"],
                                               "failed": [k for k, v in result["steps"].items() if v["status"] == "failed"]})
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-macro-outlook":
            from .macro_outlook import store as mo_store
            from .mf import last_run_age_hours, record_run
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last in ("ok", "partial") and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            result = await mo_store.run(store, "job", reconstruct_months=args.reconstruct_months)
            await record_run(store, args.cmd, {"status": result["status"], "calc": result.get("calc"), "unusable": result.get("unusable")})
            print(result)
            return 0
        if args.cmd == "refresh-flows":
            from . import flows
            from .mf import last_run_age_hours, record_run
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last in ("ok", "partial") and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            result = await flows.refresh(store, full=args.full, only=args.only, settings=settings)
            await record_run(store, args.cmd, {"status": result["status"], "calls": result["calls"], "sessions": result["sessions"], "diiSessions": result["diiSessions"],
                                               "failed": [k for k, v in result["steps"].items() if v["status"] == "failed"]})
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-fpi-sectors":
            from . import flows_sectors
            from .mf import record_run
            result = await flows_sectors.refresh(store, max_reports=args.max_reports, max_minutes=args.max_minutes)
            await record_run(store, args.cmd, {**{k: result[k] for k in ("status", "calls", "listed", "notReached")}, "read": len(result["read"]), "failed": result["failed"]})
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "backfill-dii":
            from datetime import date as _date
            from . import flows
            from .mf import record_run
            result = await flows.backfill_dii(store, _date.fromisoformat(args.start), _date.fromisoformat(args.end) if args.end else None, max_requests=args.max_requests, settings=settings)
            await record_run(store, args.cmd, {"status": "ok", **{k: result[k] for k in ("asked", "saved", "floorFound")}})
            print(result)
            return 0
        if args.cmd == "refresh-industry":
            from . import mf_insights
            from .mf import last_run_age_hours, record_run
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            try:
                result = await mf_insights.refresh(store, settings, since=mf_insights.parse_month(args.since) if args.since else None)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, {"status": result["status"], "latest": result["latest"], "months": result["months"], "stored": result["stored"][-12:],
                                               "missing": result["missing"], "refused": dict(list(result["refused"].items())[:4]),
                                               "failed": dict(list(result["failed"].items())[:4]), "listing": result["listing"]})
            print(json.dumps(result, default=str)[:4000])
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-lab-flow":
            from .dhan import DhanClient, DhanError
            from .lab import flow as lab_flow
            from .mf import record_run
            async with DhanClient(settings, store.redis) as dc:
                if not dc.configured:
                    print({"status": "failed", "error": "Dhan is not set up (DHAN_CLIENT_ID empty)"})
                    return 1
                try:
                    result = await lab_flow.refresh(store, dc, history_seconds=args.history_seconds)
                except DhanError as e:
                    result = {"status": "failed", "error": str(e)}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-lab-rsi":
            from .dhan import DhanClient, DhanError
            from .lab import rsi as lab_rsi
            from .mf import record_run
            async with DhanClient(settings, store.redis) as dc:
                if not dc.configured:
                    print({"status": "failed", "error": "Dhan is not set up (DHAN_CLIENT_ID empty)"})
                    return 1
                try:
                    result = await lab_rsi.refresh(store, dc, max_minutes=args.max_minutes)
                except DhanError as e:
                    result = {"status": "failed", "error": str(e)}
                except Exception as e:      # the database or Redis after its retries (11 Dec 2026: four runs ended unrecorded): recorded, then failed
                    from .store import describe_error
                    result = {"status": "failed", "error": describe_error(e)}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-market-mood":
            from .lab import mood
            from .mf import record_run
            result = await mood.refresh_world(store)
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "skipped") else 1
        if args.cmd == "refresh-lab-candles":
            from .dhan import DhanClient, DhanError
            from .lab import candles5m as lab_candles
            from .mf import record_run
            async with DhanClient(settings, store.redis) as dc:
                if not dc.configured:
                    print({"status": "failed", "error": "Dhan is not set up (DHAN_CLIENT_ID empty)"})
                    return 1
                try:
                    result = await lab_candles.refresh(store, dc, max_minutes=args.max_minutes)
                except DhanError as e:
                    result = {"status": "failed", "error": str(e)}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "second-income-proof":
            from . import second_income_proof
            print("\n".join(await second_income_proof.run(store, settings, args.symbols)))
            return 0
        if args.cmd == "queue-no-sales":
            from . import nosales_queue
            print(json.dumps(await nosales_queue.run(store, go=args.go, most=args.max)))
            return 0
        if args.cmd == "audit-data-checks":
            from . import datachecks
            from .mf import record_run
            from .upstox import UpstoxClient
            from datetime import date as _date
            up = UpstoxClient(settings, store.redis)
            try:
                res = await datachecks.run(store, up if up.enabled else None, _date.fromisoformat(args.date) if args.date else None, budget_s=args.max_minutes * 60)
            finally:
                await up.aclose()
            await record_run(store, args.cmd, {"status": "ok", "level": res["level"], **{c["key"]: f"{c['bad']}/{c['checked']}" for c in res["checks"]}})
            print(res["level"], {c["key"]: c["message"] for c in res["checks"]})
            return 0
        if args.cmd == "run-ai-canary":
            from .ai import canary as ai_canary
            from .mf import record_run
            try:
                result = await ai_canary.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a provider failing is recorded on its row, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-sources":
            from .world import resolver as world_resolver
            from .mf import record_run
            try:
                result = await world_resolver.run_due(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a source failing is recorded on the source, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-news":
            from .world import media as world_media
            from .mf import record_run
            try:
                result = await world_media.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a source failing is recorded on the source, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-tag":
            from .world import impact as world_impact
            from .mf import record_run
            try:
                result = await world_impact.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself; no outside service is asked
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-classify":
            from .world import classify as world_classify
            from .mf import record_run
            try:
                result = await world_classify.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: the AI router missing or refusing never fails the run (the rules carry on)
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "waiting", "partial") else 1
        if args.cmd == "world-classify-record":
            from .world import classify as world_classify
            result = await world_classify.record_gold(store)
            print(result)
            return 0 if result["status"] in ("ok", "waiting") else 1
        if args.cmd == "refresh-world-gold":
            from .world import gold as world_gold
            from .mf import record_run
            try:
                result = await world_gold.check(store)
            except Exception as e:      # the database itself; no outside service is asked
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            # Global Desk Part 16 (D108): the nightly housekeeping, the desk's retention (world/retention.py). Its own failures are reported,
            # never the job's: the gold check is the job's work.
            from .world import retention as world_retention
            try:
                result["housekeeping"] = await world_retention.prune(store.pool)
            except Exception as e:      # nosec B110 - reported in the run, the job's status stays the gold check's
                result["housekeeping"] = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:200]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-world-cluster":
            from .world import cluster as world_cluster
            from .mf import record_run
            try:
                result = await world_cluster.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: the model or the AI router missing never fails the run
                from .store import describe_error
                result = {"status": "failed", "error": describe_error(e)}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-wire":
            from .world import wire as world_wire
            from .mf import record_run
            try:
                result = await world_wire.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a source failing is recorded on the source, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-markets":
            from .world import markets as world_markets
            from .mf import record_run
            try:
                result = await world_markets.refresh(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a publisher not answering is a reason in the result, never an exception
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-gdelt":
            from .world import coverage as world_coverage
            from .mf import record_run
            try:
                result = await world_coverage.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: GDELT not answering is recorded on its source rows, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print({k: v for k, v in result.items() if k != "lanes"}, {k: (v.get("status"), v.get("files")) for k, v in (result.get("lanes") or {}).items()})
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-gauges":
            from .world import gauges as world_gauges
            from .mf import record_run
            try:
                result = await world_gauges.refresh(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a source not answering is a reason in the result, never an exception
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print({k: v for k, v in result.items() if k != "why"})
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-screen":
            from .world import screen as world_screen
            from .mf import record_run
            try:
                result = await world_screen.refresh(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: a source not answering is a reason in the result, never an exception
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print({k: v for k, v in result.items() if k != "why"}, result.get("why") or "")
        if args.cmd == "refresh-world-calendar":
            from .world import calendar as world_calendar
            from .mf import record_run
            try:
                result = await world_calendar.refresh(store, max_minutes=args.max_minutes, full=True if args.full else None)
            except Exception as e:      # the database itself: a source not answering is recorded on its register row, never an exception
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-brief":
            from datetime import date as _date
            from .world import brief as world_brief
            from .mf import record_run
            try:
                result = await asyncio.wait_for(world_brief.refresh(store, edition=args.edition, day=_date.fromisoformat(args.date) if args.date else None,
                                                                    force=args.force, max_minutes=args.max_minutes, ai=not args.no_ai),
                                                timeout=args.max_minutes * 60)
            except asyncio.TimeoutError:
                result = {"status": "failed", "error": f"not finished within {args.max_minutes} minutes"}
            except Exception as e:      # the database itself: a part that cannot be read is a reason in the edition, never an exception
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "refresh-world-alerts":
            from .world import alerts_job as world_alerts_job
            from .mf import record_run
            try:
                result = await asyncio.wait_for(world_alerts_job.run(store, settings=settings, max_minutes=args.max_minutes),
                                                timeout=(args.max_minutes + 2) * 60)
            except asyncio.TimeoutError:
                result = {"status": "failed", "error": f"not finished within {args.max_minutes + 2} minutes"}
            except Exception as e:      # the database itself: a mail that cannot be sent is a reason on its row, never an exception
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial", "held") else 1
        if args.cmd == "refresh-world-entities":
            from .world import entities_job as world_entities_job
            from .mf import record_run
            try:
                result = await world_entities_job.run(store, max_minutes=args.max_minutes)
            except Exception as e:      # the database itself: an outside source failing is recorded on its source row, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "learning-loop":
            from .ask import learning as learning_loop
            from .mf import record_run
            try:
                result = await learning_loop.run(store.pool)
                while result.get("more") and result.get("read", 0) and result.get("runs", 1) < 20:      # a backlog: at most 20 batches of 500 a night
                    nxt = await learning_loop.run(store.pool)
                    result = {**nxt, "read": result["read"] + nxt["read"], "counted": result["counted"] + nxt["counted"],
                              "skipped": result["skipped"] + nxt["skipped"], "runs": result.get("runs", 1) + 1}
            except Exception as e:      # the database itself
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-unlisted":
            from .unlisted import job as unlisted_job
            from .mf import record_run
            try:
                result = await asyncio.wait_for(unlisted_job.run(store, max_minutes=args.max_minutes, force=args.force, families=args.family),
                                                timeout=(args.max_minutes + 5) * 60)
            except asyncio.TimeoutError:
                result = {"status": "failed", "error": f"not finished within {args.max_minutes + 5:g} minutes"}
            except Exception as e:      # the database itself: a source failing is recorded on its unlisted_source row, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, {k: v for k, v in result.items() if k != "coverage"})
            print(result)
            return 0 if result["status"] in ("ok", "partial") else 1
        if args.cmd == "offload-dispatch":
            from .world.offload import dispatch as offload_dispatch
            from .mf import record_run
            from .jobs.reasons import PARTIAL_EXIT
            try:
                result = await offload_dispatch.run(store, max_minutes=args.max_minutes, only=args.task, force=args.force, job="offload-dispatch")
            except Exception as e:      # the database itself: a runner failing is recorded in the ledger, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print({k: v for k, v in result.items() if k != "tasks"}, {n: t.get("action") for n, t in (result.get("tasks") or {}).items()})
            return 0 if result["status"] == "ok" else PARTIAL_EXIT if result["status"] == "partial" else 1
        if args.cmd == "deep-auto":
            from .world.offload import dispatch as offload_dispatch
            from .mf import record_run
            from .jobs.reasons import PARTIAL_EXIT
            try:
                result = await offload_dispatch.run(store, max_minutes=args.max_minutes, only="deep-writer", force=args.force, job="deep-auto")
            except Exception as e:      # the database itself: a runner failing is recorded in the ledger, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print({k: v for k, v in result.items() if k != "tasks"}, {n: t.get("action") for n, t in (result.get("tasks") or {}).items()})
            return 0 if result["status"] == "ok" else PARTIAL_EXIT if result["status"] == "partial" else 1
        if args.cmd == "own-writer":
            from .ask import ownwriter
            from .mf import record_run
            from .jobs.reasons import PARTIAL_EXIT
            try:
                result = await ownwriter.run(settings, store, max_minutes=args.max_minutes, force=args.force)
            except Exception as e:      # the database itself: a runner failing is recorded in the ledger, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(json.dumps(result, default=str)[:3000])
            return 0 if result["status"] == "ok" else PARTIAL_EXIT if result["status"] == "partial" else 1
        if args.cmd == "impact-stats":
            from .world.offload import dispatch as offload_dispatch
            from .world.offload.factors import TASK as FACTOR_TASK
            from .mf import record_run
            from .jobs.reasons import PARTIAL_EXIT
            try:
                only = args.task or (FACTOR_TASK if args.force else None)
                result = await offload_dispatch.run(store, max_minutes=args.max_minutes, only=only, force=args.force, job="impact-stats")
            except Exception as e:      # the database itself: a runner failing is recorded in the ledger, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print({k: v for k, v in result.items() if k != "tasks"}, {n: t.get("action") for n, t in (result.get("tasks") or {}).items()})
            return 0 if result["status"] == "ok" else PARTIAL_EXIT if result["status"] == "partial" else 1
        if args.cmd == "exposure-extract":
            from .world import exposure_extract
            from .mf import record_run
            try:
                result = await exposure_extract.run(store, max_minutes=args.max_minutes, limit=args.limit, only=args.symbol)
            except Exception as e:      # the database itself: a provider failing or a used-up quota is recorded per report, never a failed run
                result = {"status": "failed", "error": f"{type(e).__name__}: {e}"[:300]}
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-global-cues":
            from .lab import global_cues
            from .mf import record_run
            result = await global_cues.refresh(store, max_minutes=args.max_minutes)
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-lab-oi-flow":
            from .lab import oiflow as lab_oiflow
            from .mf import record_run
            if not settings.dhan_client_id:
                print({"status": "failed", "error": "Dhan is not set up (DHAN_CLIENT_ID empty)"})
                return 1
            result = await lab_oiflow.refresh(store, settings)
            await record_run(store, args.cmd, result)
            print(result)
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-lab-scanner":
            from .jobs.reasons import PARTIAL_EXIT
            from .lab import scanner as lab_scanner
            from .mf import record_run
            result = await lab_scanner.refresh(store, settings, max_minutes=args.max_minutes, progress=print)
            await record_run(store, args.cmd, result)
            print(result)
            if result["status"] == "partial":      # stopped at its own deadline: what it checked is stored, with the note; tried again later
                log.warning("refresh-lab-scanner: %s", result.get("why"))
                return PARTIAL_EXIT
            return 0 if result["status"] == "ok" else 1
        if args.cmd == "refresh-instruments":
            from . import dhan
            from .mf import last_run_age_hours, record_run
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    async with store.pool.acquire() as conn:      # a run from before the index and option-lot tables existed left them empty: load again
                        empty = not (await conn.fetchval("SELECT count(*) FROM dhan_indices") and await conn.fetchval("SELECT count(*) FROM dhan_option_lots"))
                    if not empty:
                        print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                        return 0
            from .lab.flow import FutureCollector, save_futures
            from .options import LotCollector, save_option_lots
            lots, futs = LotCollector(), FutureCollector()

            def each_row(r: dict) -> None:
                lots.add(r)
                futs.add(r)
            idx: List[dict] = []
            mcx: List[dict] = []
            try:
                n = await dhan.save_instruments(store, await dhan.fetch_instruments(indices=idx, on_row=each_row, commodities=mcx))
            except dhan.DhanError as e:
                await record_run(store, args.cmd, {"status": "failed", "error": str(e)})
                print({"status": "failed", "error": str(e)})
                return 1
            try:                                  # the index rows never hold up the equities: a short list keeps the stored ones
                ni: Any = await dhan.save_indices(store, idx)
                from .indices import DHAN_IDS_KEY
                await store.redis.delete(DHAN_IDS_KEY)   # the live index strip re-checks its mapping against the new file
            except dhan.DhanError as e:
                ni = str(e)
            result = {"status": "ok", "equities": n, "indices": ni}
            try:
                result["option_series"] = await save_option_lots(store, lots.rows())   # lot size per underlying and expiry (option chain)
            except dhan.DhanError as e:
                result["option_series_error"] = str(e)
            try:                                  # the stock futures the Trading Lab's Order Flow reads (lab/flow.py); a short list keeps the stored ones
                result["stock_futures"] = await save_futures(store, futs.rows())
            except dhan.DhanError as e:
                result["stock_futures_error"] = str(e)
            try:                                  # likewise the MCX futures: the commodity page keeps the stored contracts if the list is short
                result["commodities"] = await dhan.save_commodity_contracts(store, mcx)
                await store.redis.delete("cmd:contracts:all")
            except dhan.DhanError as e:
                result["commodities"] = str(e)
            await record_run(store, args.cmd, result)
            print(result)
            return 0
        if args.cmd == "refresh-commodities":
            from . import commodities
            print(await commodities.run(settings, store, loop=args.loop))
            return 0
        if args.cmd == "dhan-check":
            from . import dhan
            from .mf import record_run
            try:
                res = await dhan.check(settings, store.redis)
            except dhan.DhanError as e:
                await record_run(store, args.cmd, {"status": "failed", "error": str(e)})
                print({"status": "failed", "error": str(e)})
                return 1
            ok = bool(res.get("configured")) and res.get("ltp") is not None
            await record_run(store, args.cmd, {"status": "ok" if ok else "incomplete", "mode": res.get("mode"), "data_plan": (res.get("account") or {}).get("dataPlan"),
                                               "data_valid_until": (res.get("account") or {}).get("dataValidity"), "instruments": res.get("instruments"),
                                               "ltp_reliance": res.get("ltp"), "commodity_segment": res.get("commodity_segment"), "why": res.get("why")})
            print(res)
            return 0 if ok else 1
        if args.cmd == "refresh-portfolios":
            from . import portfolios as disclosure
            from .mf import record_run, last_run_age_hours
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            names = list(args.only) if args.only else [*disclosure.STEP_NAMES, *(a.key for a in disclosure.ADAPTERS)]
            names = [n for n in names if n not in set(args.skip or ())]
            try:
                result = await disclosure.refresh(store, settings, names, args.months or disclosure.KEEP_MONTHS)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            parts = {**result.get("steps", {}), **result.get("amc", {})}
            await record_run(store, args.cmd, {"status": result.get("status"), "why": str(result.get("why") or "")[:200],
                                               "parts": {k: v.get("status") for k, v in parts.items()},
                                               "stored": sum(int(v.get("stored") or 0) for v in result.get("amc", {}).values()),
                                               # task #281 (24 Nov): the exit-load step's counts only, so its progress shows on /api/mf/status
                                               "loads": {k: (parts.get("loads") or {}).get(k) for k in ("asked", "loadsStored", "blank", "refused429", "familiesLeft",
                                                                                                          "housesReached", "housesWithWork", "houseListsCached")}
                                               if isinstance(parts.get("loads"), dict) else None,
                                               "failed": [f"{k}: {str(v.get('why') or '')[:80]}" for k, v in parts.items() if v.get("status") in ("error", "refused")][:8]})
            print(json.dumps(result, default=str)[:4000])
            return 0 if result.get("status") in ("ok", "partial") else 1
        if args.cmd == "backfill-mf":
            from .mf import backfill, record_run
            try:
                from .mf import MONTH_DEEP_SECONDS
                result = await backfill(store, settings, args.amc, force=args.force, monthly_seconds=MONTH_DEEP_SECONDS)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, {"status": result.get("status"), "done": len(result.get("done", [])), "failed": len(result.get("failed", []))})
            print(result)
            return 0 if result.get("status") in ("ok", "partial") else 1   # partial: houses left for the next run, by design (the run stays inside its limit)
        if args.cmd in ("refresh-etf", "refresh-mf"):
            if args.cmd == "refresh-etf":
                from .etf import refresh as refresh_funds
            else:
                from .mf import refresh as refresh_funds
            from .mf import record_run, last_run_age_hours
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and age < (args.max_age_hours if last == "ok" else min(0.25, args.max_age_hours)) and not (args.cmd == "refresh-mf" and await _mf_dashboard_empty(store)):
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            try:
                result = await refresh_funds(store, settings, **({"resume": True} if getattr(args, "resume", False) else {}))
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, {"status": result.get("status"), "reason": str(result.get("reason") or "")[:200],
                                               **{k: [str(x)[:60] for x in v[:4]] + ([f"+{len(v) - 4} more"] if len(v) > 4 else []) for k, v in result.items() if isinstance(v, list) and v}})
            print(result)
            return 0 if result.get("status") in ("ok", "partial", "skipped") else 1   # partial = some instruments failed but good rows were kept; skipped = nothing to do (no ETF price source set up); a refused or empty answer stops the boot chain
        if args.cmd == "refresh-mf-flags":
            await _step_aside(store)
            from .mf import last_run_age_hours, record_run
            from .mfflags import job as flags_job
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            try:
                result = await flags_job.run(store, settings)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, result)
            print(json.dumps(result, default=str)[:3000])
            return 0 if result.get("status") in ("ok", "skipped") else 1
        if args.cmd == "check-funds":
            await _step_aside(store)
            from . import fundcheck
            from .mf import last_run_age_hours, record_run
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            try:
                result = await fundcheck.run(store, settings)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, {k: v for k, v in result.items() if k != "counts"})
            print(json.dumps(result, default=str)[:3000])
            return 0 if result.get("status") in ("ok", "partial", "skipped") else 1
        if args.cmd == "refresh-mf-screen":
            await _step_aside(store)
            from .mf import last_run_age_hours, record_run
            from .mfscreen import job as screen_job
            if args.max_age_hours:
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            try:
                result = await screen_job.run(store, settings)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, result)
            print(json.dumps(result, default=str)[:3000])
            return 0 if result.get("status") in ("ok", "skipped") else 1
        if args.cmd == "score-mf":
            await _step_aside(store)   # a visitor waiting for a report comes first (this job is one long CPU-bound pass)
            from .mf import last_run_age_hours, record_run
            from .mfscore import job as score_job
            if args.max_age_hours and not (args.symbols or args.limit):
                age, last = await last_run_age_hours(store, args.cmd)
                if age is not None and last == "ok" and age < args.max_age_hours:
                    print({"status": "skipped", "reason": f"ran {age:.1f} hours ago ({last})"})
                    return 0
            try:
                from .auth.mailer import ConsoleMailer, ResendMailer
                mailer = ResendMailer(settings.resend_api_key, settings.mail_from) if settings.mail_mode == "resend" and settings.resend_api_key else ConsoleMailer(store.pool)
                result = await score_job.run(store, settings, symbols=args.symbols, limit=args.limit, mailer=mailer)
            except Exception as exc:
                await record_run(store, args.cmd, {"status": "error", "error": f"{exc.__class__.__name__}: {exc}"[:300]})
                raise
            await record_run(store, args.cmd, {k: v for k, v in result.items() if k != "groups"})
            print(json.dumps(result, default=str)[:3000])
            return 0 if result.get("status") in ("ok", "skipped") else 1
        if args.cmd == "refresh-sectors":
            from . import sector_job
            if args.import_dir:
                return sector_job.exit_code(await sector_job.import_release(store, args.import_dir, force=args.force))
            res = await sector_job.refresh(store, force=args.force, fetch=False if args.no_fetch else None, symbols=[x.upper() for x in args.symbols] if args.symbols else None)
            return sector_job.exit_code(res)
        if args.cmd == "forecast-calibrate":
            from .forecast import job as forecast_job
            from .mf import record_run
            res = await forecast_job.run(store)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0 if res.get("status") == "ok" else 1
        if args.cmd == "refresh-learn-facts":
            from .learn import nightfacts
            from .mf import record_run
            res = await nightfacts.run(store.pool, budget_s=args.max_minutes * 60)
            await record_run(store, args.cmd, {"status": "ok" if not res.get("errors") else "partial", **res})
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "refresh-learn-docs":
            from .learn import loader as learn_loader
            from .mf import record_run
            res = await learn_loader.nightly(store, allow_older=getattr(args, "allow_older_release", False))
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0 if res.get("status") == "ok" else 1
        if args.cmd == "refresh-breadth":
            from . import breadth_job
            from .mf import record_run
            res = await breadth_job.refresh(store, rebuild=args.rebuild)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return breadth_job.exit_code(res)
        if args.cmd == "refresh-rotation-sets":
            from . import rotation_sets_job
            from .mf import record_run
            res = await rotation_sets_job.refresh(store, force=args.force)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return rotation_sets_job.exit_code(res)
        if args.cmd == "refresh-technicals":
            from . import prism_technical
            shard = None
            if args.shard:
                part, _, of = args.shard.partition("/")
                if not (part.isdigit() and of.isdigit() and int(of) >= 1 and int(part) < int(of)):
                    raise SystemExit("--shard must look like 0/2 (part/of, part below of)")
                shard = (int(part), int(of))
            result = await prism_technical.refresh(store, settings, limit=args.limit, max_minutes=args.max_minutes, shard=shard,
                                                   symbols=[s.upper() for s in args.symbols] if args.symbols else None, force=args.force)
            print(json.dumps(result, default=str)[:3000])
            return 0 if result.get("status") in ("ok", "skipped", "partial") else 1
        if args.cmd == "prism-quarters":
            from . import prism_quarters
            print(json.dumps(await prism_quarters.run(store), indent=1))
            return 0
        if args.cmd == "audit-prism":
            from . import prism_audit
            res = await prism_audit.audit(store, args.statement)
            print(prism_audit.render(res))
            return 0
        if args.cmd == "refresh-scores-live":
            from . import results_run
            results_run.Stop.install(asyncio.get_running_loop())
            res = await scorelive.drain_prism(store, settings, max_n=args.limit or None, max_minutes=args.max_minutes, stop=lambda: results_run.Stop.requested)
            print(res)
            return 0 if res.get("status") in ("ok", "skipped", "partial") else 1
        if args.cmd == "precompute-prism":
            from . import prism
            shard = None
            if args.shard:
                part, _, of = args.shard.partition("/")
                if not (part.isdigit() and of.isdigit() and int(of) >= 1 and int(part) < int(of)):
                    raise SystemExit("--shard must look like 0/2 (part/of, part below of)")
                shard = (int(part), int(of))
            print(await prism.precompute(store, settings, limit=args.limit, max_minutes=args.max_minutes, days=args.days, shard=shard, stale_not_rated=args.stale_not_rated))
            return 0
        if args.cmd == "backfill-watchlist-prices":
            from . import watchprices
            print(json.dumps(await watchprices.backfill(store)))
            return 0
        if args.cmd == "rebuild-peer-labels":
            from . import peerlabels
            print(json.dumps(await peerlabels.rebuild(store), default=str))
            return 0
        if args.cmd in ("refresh-leadership", "backtest-leadership"):
            from datetime import date as _date
            from . import leadership
            if args.cmd == "backtest-leadership":
                print(await leadership.backtest(store, settings))
                return 0
            as_of = _date.fromisoformat(args.as_of) if args.as_of else None
            if args.if_stale:
                async with store.pool.acquire() as conn:
                    done = await conn.fetchval("SELECT max(as_of) FROM leadership")
                if done is not None and done >= (as_of or leadership.last_friday()):
                    print({"status": "skipped", "reason": f"already computed for {done}"})
                    return 0
            print(await leadership.run(store, settings, as_of=as_of, backfill_from=_date.fromisoformat(args.backfill_from) if args.backfill_from else None))
            return 0
        if args.cmd == "refresh-earnings-calls":
            from .earnings import service as earnings_service
            from .earnings.config import MAX_CALLS_PER_RUN
            from .mf import record_run
            res = await earnings_service.run(store, settings, max_calls=args.max_calls or MAX_CALLS_PER_RUN)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "refresh-company-brief":
            from .company_brief import service as brief_service
            from .mf import record_run
            res = await brief_service.run(store, settings, max_writes=args.max_writes, max_minutes=args.max_minutes, symbols=[x.upper() for x in args.symbols] or None)
            await record_run(store, args.cmd, {k: v for k, v in res.items() if k != "written_symbols"})
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "refresh-concalls":
            from .concall import service as concall_service
            from .mf import record_run
            res = await concall_service.run(store, limit=args.limit, max_minutes=args.max_minutes, symbols=[x.upper() for x in args.symbols] or None)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "feed-sort":
            from . import feed as feed_mod
            from .mf import record_run
            res = await feed_mod.ensure_sorted(store, max_minutes=args.max_minutes)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "score-sentiment":
            from . import sentiment as sentiment_mod
            from .mf import record_run
            from .world.offload.sentiment_tasks import server_job_plan
            # task #899: the offload (GitHub's free machines) scores first; this job is the fallback and skips only while those results are
            # inside its 30-hour promise and at most one offload run's items wait; with more waiting it scores too, oldest first
            plan = await server_job_plan(store)
            if plan["action"] == "skip":
                await record_run(store, args.cmd, plan["result"])
                print(json.dumps(plan["result"], default=str)[:3000])
                return 0
            res = await sentiment_mod.score_pending(store, limit=args.limit, max_minutes=args.max_minutes, oldest_first=plan["oldestFirst"])
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            if res.get("status") == "partial":     # the scores are stored; most of a kind read neutral: shown as degraded with the reason, never a failure
                from .jobs.reasons import PARTIAL_EXIT
                log.warning("score-sentiment: %s", res.get("why"))
                return PARTIAL_EXIT
            return 0
        if args.cmd == "read-filings":
            from . import filing_text
            from .mf import record_run
            res = await filing_text.read_pending(store, limit=args.limit, max_minutes=args.max_minutes)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            if res.get("status") == "partial":     # task #469: the exchange refused files; what was read is stored: degraded with the reason, never a failure
                from .jobs.reasons import PARTIAL_EXIT
                log.warning("read-filings: %s", res.get("why"))
                return PARTIAL_EXIT
            return 0
        if args.cmd == "learn-rewrites":
            from pathlib import Path as _P
            from .learn import rewrites
            out: Dict[str, Any] = {"exported": 0, "published": 0, "held": 0, "issues": []}
            async with store.pool.acquire() as conn:
                if args.export:
                    d = _P(args.export)
                    d.mkdir(parents=True, exist_ok=True)
                    for item in await rewrites.queue(conn):
                        b = await rewrites.brief(conn, item["docId"])
                        if b:
                            (d / f"{item['docId']}.json").write_text(json.dumps(b, indent=1, default=str, ensure_ascii=False))
                            out["exported"] += 1
                for f in args.import_files or []:
                    items = json.loads(_P(f).read_text())
                    for it in (items if isinstance(items, list) else [items]):
                        res = await rewrites.submit(conn, it["doc_id"], it["section_key"], it.get("lead") or "", it["body_html"],
                                                    it.get("written_by") or "a session", it.get("view") or "full", it.get("facts_digest"))
                        out[res["status"] if res["status"] in ("published", "held") else "held"] += 1
                        if res["issues"]:
                            out["issues"].append({"doc": it["doc_id"], "section": it["section_key"], "issues": res["issues"][:5]})
            print(json.dumps(out, default=str, ensure_ascii=False)[:6000])
            return 0
        if args.cmd == "member-brief":
            from .brief import job as brief_job
            from .mf import record_run
            res = await brief_job.run(store, max_minutes=args.max_minutes)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "report-copies":
            from types import SimpleNamespace as _NS
            from .mf import record_run
            from .myreport import copies as report_copies
            res = await report_copies.run(_NS(state=_NS(store=store, settings=settings)), max_minutes=args.max_minutes)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0 if not res["failed"] or res["made"] else 1
        if args.cmd == "alt-data":
            from .altdata import job as alt_job
            from .mf import record_run
            res = await alt_job.run(store, families=args.family)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            if res.get("status") == "partial":     # no family could be read: degraded with the reason, never a failure; the next run tries again
                from .jobs.reasons import PARTIAL_EXIT
                log.warning("alt-data: %s", res.get("why"))
                return PARTIAL_EXIT
            return 0
        if args.cmd == "trade-policy":
            from .tradepolicy import job as tp_job
            from .mf import record_run
            res = await tp_job.run(store, families=args.family)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            if res.get("status") == "partial":     # a family refused or failed: what was read is stored; degraded with the reason, never a failure
                from .jobs.reasons import PARTIAL_EXIT
                log.warning("trade-policy: %s", res.get("why"))
                return PARTIAL_EXIT
            return 0
        if args.cmd == "learn-tell-me":
            from .learn import tellme
            from .mf import record_run
            res = await tellme.run(store.pool)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:2000])
            return 0
        if args.cmd == "insider-trades":
            from .insider import job as insider_job
            from .mf import record_run
            res = await insider_job.run(store, limit=args.limit, max_minutes=args.max_minutes)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            if res.get("status") == "partial":     # the exchange refused every file it was asked for: degraded with the reason, the files are tried again
                from .jobs.reasons import PARTIAL_EXIT
                log.warning("insider-trades: %s", res.get("why"))
                return PARTIAL_EXIT
            return 0
        if args.cmd == "refresh-discovery":
            from .discovery import service as discovery_service
            from .mf import record_run
            res = await discovery_service.run(store, limit=args.limit, max_minutes=args.max_minutes, symbols=[x.upper() for x in args.symbols] or None)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "refresh-doc-history":
            from . import dochistory
            from .mf import record_run
            res = await dochistory.run(store, limit=args.limit, max_minutes=args.max_minutes, symbols=[x.upper() for x in args.symbols] or None)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "run-h2h-check":
            from .ask import irisjob
            from .mf import record_run
            try:
                res = await irisjob.run(settings, store, force=args.force, own_fallback=args.own_when_no_key)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0 if res.get("status") != "failed" else 1
        if args.cmd == "run-recheck":
            from .ask import recheckjob
            from .mf import record_run
            try:
                res = await recheckjob.run(settings, store, force=args.force)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0 if res.get("status") != "failed" else 1
        if args.cmd == "company-docs":
            from . import company_docs
            from .mf import record_run
            try:
                res = await company_docs.run(settings, store, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "connection-map":
            from . import connections
            from .mf import record_run
            try:
                res = await connections.run(store, max_minutes=args.max_minutes)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "ai-never-dead-end":
            from .ask import drill
            from .mf import record_run
            try:
                res = await drill.run(settings, store, n=max(1, min(200, args.sample)))
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0 if res.get("status") != "failed" else 1
        if args.cmd == "index-documents":
            from .ask import passages
            from .mf import record_run
            try:
                res = await passages.run(store, getattr(settings, "perplexity_api_key", ""), max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why (the host's logs are not reachable from outside), then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            from .jobs.reasons import PARTIAL_EXIT
            return PARTIAL_EXIT if res.get("status") == "partial" else 0
        if args.cmd == "own-embed":
            from .ask import ownvec
            from .mf import record_run
            try:
                # task #899: the free Learn pieces are made on GitHub's free machines too; this job leaves them out only while those results
                # are inside their promise and at most one offload run's pieces wait (embed_tasks.server_job_plan); passages always here
                from .world.offload.embed_tasks import server_job_plan
                plan = await server_job_plan(store)
                res = await ownvec.run(store, max_minutes=args.max_minutes, limit=args.limit, learn_mode=plan["learnMode"])
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            from .jobs.reasons import PARTIAL_EXIT
            return PARTIAL_EXIT if res.get("status") == "partial" else 0
        if args.cmd == "build-promises":
            from .ask import promises
            from .mf import record_run
            try:
                res = await promises.run(store, max_minutes=args.max_minutes)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "build-ask-cards":
            from .ask import cards
            from .mf import record_run
            try:
                res = await cards.precompute(store, n=args.limit, max_minutes=args.max_minutes)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            from .jobs.reasons import PARTIAL_EXIT
            return PARTIAL_EXIT if res.get("status") == "partial" else 0
        if args.cmd == "filing-day-updates":
            from . import filingday
            from .mf import record_run
            try:
                res = await filingday.run(store, limit=args.limit, max_minutes=args.max_minutes, anthropic_key=settings.anthropic_api_key or "",
                                          perplexity_key=getattr(settings, "perplexity_api_key", "") or "")
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "world-lines":
            from . import world_lines
            from .mf import record_run
            res = await world_lines.run(store)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str))
            return 0
        if args.cmd == "gov-schemes":
            from . import schemes
            from .mf import record_run
            res = await schemes.run(store, limit=args.limit)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str))
            return 0
        if args.cmd == "ai-cost-rollup":
            from .ai import ledger
            from .mf import record_run
            await ledger.flush()
            res = await ledger.rollup(store.pool)
            await record_run(store, args.cmd, res)
            print(json.dumps(res))
            return 0
        if args.cmd == "ai-coverage":
            from .ask import coverage
            from .mf import record_run
            res = await coverage.run(store)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str))
            return 0
        if args.cmd == "register-own-model":
            from .ai import own_model
            with open(args.manifest, encoding="utf-8") as f:
                manifest = json.load(f)
            with open(args.eval, encoding="utf-8") as f:
                ev = json.load(f)
            async with store.pool.acquire() as conn:
                print(json.dumps(await own_model.register(conn, manifest, ev)))
            return 0
        if args.cmd == "filing-intake":
            from . import filingfeed
            from .mf import record_run
            try:
                res = await filingfeed.intake(store, settings)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, {k: v for k, v in res.items() if k != "days"} | {"days": {d: v.get("status") for d, v in res["days"].items()}})
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "bse-filings-look":
            from . import bsefilings
            async with store.pool.acquire() as conn:
                kept = await bsefilings.read(conn)
            syms = [x.strip().upper() for x in args.symbols.split(",") if x.strip()] or bsefilings.LOOK_AT
            print(json.dumps(await bsefilings.look(settings, kept, bsefilings.today_ist(), syms), indent=1))
            return 0
        if args.cmd == "filing-feed-check":
            from . import filingfeed
            from .mf import record_run
            try:
                res = await filingfeed.run(store, settings)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, {k: v for k, v in res.items() if k != "summary"} | {"verdict": res["summary"]["verdict"].get("state")})
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "write-local-articles":
            from .ask import articles_local
            from .mf import record_run
            try:
                res = await articles_local.run(store, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "filing-lines":
            from . import filing_lines
            from .mf import record_run
            try:
                res = await filing_lines.run(store, max_minutes=args.max_minutes)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "write-doc-articles":
            from .ask import articles
            from .mf import record_run
            try:
                res = await articles.run(store, settings.anthropic_api_key, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "kpi-registry":
            from .kpireg import service as kpireg
            from .mf import record_run
            try:
                started = time.monotonic()
                res = await kpireg.run(store, max_minutes=args.max_minutes, limit=args.limit)
                # task #887 (A14): then the generic operating figures of the companies no registry reader covers, in the minutes left
                from .kpireg import ops_results as kpiops
                left = max(0.5, args.max_minutes - (time.monotonic() - started) / 60)
                try:
                    res["ops"] = await kpiops.run(store, max_minutes=left, limit=args.limit)
                except Exception as e:   # noqa: BLE001 - the registry readers' work stands; recorded
                    res["ops"] = {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:200]}"}
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "company-mix":
            from .kpireg import mix as kpimix
            from .mf import record_run
            try:
                res = await kpimix.run(store, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "brsr":
            from .kpireg import esg as kpiesg
            from .mf import record_run
            try:
                res = await kpiesg.run(store, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "index-history":
            from .index_history import load_from_capture
            from .mf import record_run
            try:
                res = await load_from_capture(store)
            except Exception as e:     # recorded so the jobs status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "results-reader":
            from .mf import record_run
            from .resultsread import store as rstore
            try:
                res = await rstore.run(store, max_minutes=args.max_minutes, limit=args.limit, batch=args.batch)
            except Exception as e:     # recorded so the jobs status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "reported-eps":
            from .mf import record_run
            from .repeps import service as repeps
            try:
                res = await repeps.run(store, max_minutes=args.max_minutes, limit=args.limit, batch=args.batch)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "write-doc-kpis":
            from .ask import kpis
            from .mf import record_run
            try:
                res = await kpis.run(store, settings.anthropic_api_key, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "write-mf-swot":
            from . import mf_ai_swot
            from .mf import record_run
            try:
                res = await mf_ai_swot.run(store, settings.anthropic_api_key, max_minutes=args.max_minutes, limit=args.limit)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "eval-doc-search":
            from .ask import passages
            from .mf import record_run
            # Task #794 (F2, NO-API.md row 6): without ANTHROPIC_API_KEY (or in local mode) the frozen questions are still asked, keywords and
            # FinLit's own vectors against each other; only new questions (written by the model) and the outside re-ranker wait for a key
            try:
                res = await passages.evaluate(store, settings.anthropic_api_key or "", getattr(settings, "perplexity_api_key", ""), n=args.sample,
                                              max_minutes=args.max_minutes)
            except Exception as e:     # recorded so /api/mf/status shows why, then failed
                await record_run(store, args.cmd, {"status": "failed", "error": f"{type(e).__name__}: {str(e)[:300]}"})
                raise
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:6000])
            return 0
        if args.cmd == "refresh-ownership":
            from . import ownership_insights
            from .mf import record_run
            res = await ownership_insights.refresh(store, settings, max_minutes=args.max_minutes, limit=args.limit, concurrency=args.concurrency,
                                                   symbols=[x.upper() for x in args.symbols] or None)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 0
        if args.cmd == "refresh-stress":
            from .stress import service as stress_service
            res = await stress_service.refresh_stress(store, settings, max_minutes=args.max_minutes, limit=args.limit, force=args.force, symbols=[x.upper() for x in args.symbols] or None)
            print(json.dumps(res, default=str)[:3000])
            # Companies that are not ready yet, or that the data provider answered slowly, are waiting, not a fault: they are tried again next run. Only a run in which nothing at all
            # could be built (the provider or the macro inputs are down) is a fault the supervisor retries with its back-off.
            return 1 if res["tried"] >= 10 and res["built"] == 0 and res["not_covered"] == 0 else 0
        if args.cmd == "log-baskets":
            from .screener import basket_log
            from .mf import record_run
            from .auth.mailer import ConsoleMailer, ResendMailer
            mailer = ResendMailer(settings.resend_api_key, settings.mail_from) if settings.mail_mode == "resend" and settings.resend_api_key else ConsoleMailer(store.pool)
            res = await basket_log.run(store, mailer=mailer, site_url=settings.public_site_url)
            await record_run(store, args.cmd, res)
            print(json.dumps(res, default=str)[:3000])
            return 1 if res.get("failed") else 0
        if args.cmd == "export-scores":
            from . import scores_export
            from .mf import record_run
            res = await scores_export.run(store)
            await record_run(store, args.cmd, res)
            print(json.dumps(res.get("notes") or {}, default=str)[:3000])
            print(json.dumps({k: v for k, v in res.items() if k != "notes"}, default=str)[:3000])
            line = export_failure_line(res)
            if line:
                print(line)
            return 1 if res["failed"] else 0
        if args.cmd == "refresh-presets":
            from .presets import service as preset_service
            res = await preset_service.refresh_presets(store, settings)
            print(json.dumps(res, default=str)[:3000])
            return 0 if not res["failed"] else 1
        if args.cmd in ("rebuild-metrics", "refresh-indices"):
            from .screener import jobs
            if args.cmd == "rebuild-metrics":
                print(await jobs.rebuild_metrics(store, args.only_missing), "companies updated")
            else:
                print(await jobs.refresh_indices(store))
            return 0
        if args.cmd == "indexnow":   # task #664: no FinEdge call; the site's own sitemap and the IndexNow endpoint
            from . import indexnow
            from .mf import record_run
            res = await indexnow.run(store, settings)
            await record_run(store, args.cmd, {"status": "partial" if res.get("waiting") else "ok", "error": res.get("waiting"),   # /api/mf/status and the
                                               **{k: res[k] for k in ("sent", "left", "note", "skipped") if k in res}})            # job's public reason
            print(res.get("waiting") or json.dumps(res, default=str))
            if res.get("waiting"):   # the key is not accepted yet (first 48 hours): shown as degraded with IndexNow's own words, not as a broken job
                from .jobs.reasons import PARTIAL_EXIT
                return PARTIAL_EXIT
            return 0
        if args.cmd == "shadow-compare":   # Part 13: no FinEdge call at all (the stored answers against the platform)
            from . import data_source
            from .mf import record_run
            try:
                res = await data_source.run_night(store, settings, max_minutes=args.max_minutes)
            except Exception as e:
                # task #899 (21 Dec 2026): data-shadow failed three times on 18 Dec and left no reason anywhere public, so Console > Data source
                # showed Announcements at "0 compared" with no cause. The failure is now recorded (secrets taken out) so /api/mf/status and the
                # Console show why; the run still fails, so its retries and alerts are as before.
                from .dataplatform import redact_secrets
                await record_run(store, args.cmd, {"status": "failed", "error": redact_secrets(f"{type(e).__name__}: {str(e)[:300]}",
                                                                                               settings.finedge_api_key, getattr(settings, "data_platform_api_key", ""))})
                raise
            await record_run(store, args.cmd, {"status": "ok", "summary": f"night {res['night']}: {res['compared']} compared, {res['mismatched']} differ, "
                                                                          f"{res['missing']} not on the platform ({res['status']})"})
            print(json.dumps(res, default=str)[:2000])
            return 0
        if args.cmd == "report-pdfs":   # Part 13R: its own FinEdge client (never routed) and the platform's own; the Console's queue or --symbols
            from . import report_job
            syms = [x for x in (args.symbols or "").replace(" ", ",").split(",") if x]
            res = await report_job.run(store, settings, max_minutes=args.max_minutes, symbols=syms or None, statement=args.statement, out_dir=args.out)
            for d in res["done"]:
                print(f"report pdfs {d['symbol']}: " + (f"failed: {d['error']}" if d.get("error") else f"{d['files']} files in {d['dir']}"))
                for f in d.get("names") or []:
                    print("  " + f)
                for n in d.get("notes") or []:
                    print("  note: " + n)
            if not res["done"]:
                print("report pdfs: nothing queued")
            return 1 if any(d.get("error") for d in res["done"]) else 0
        if args.cmd == "finedge-ask-again":
            from .finedge_ask_again import NAMED, SETS, ask_again, lines as ask_lines
            names = [x for x in args.symbols.split(",") if x.strip()]
            res = await ask_again(store, (*(SETS if "all" in args.sets else [s for s in args.sets if s != NAMED]), *([NAMED] if NAMED in args.sets else [])),
                                  apply=args.apply, again=args.again, symbols=names, endpoint=args.endpoint)
            for text in ask_lines(res, args.apply):
                print(text)
            return 0
        if args.cmd == "export-finedge-capture":
            from .finedge_capture import EXPORT_DIR, export as capture_export, export_due, export_preview
            from .jobs.reasons import PARTIAL_EXIT
            force = list(range(6)) if args.all_tiers else args.tier
            if args.final and not force:
                print("finedge export: --final needs --all-tiers or --tier")
                return 2
            if args.dry_run:
                for text in await export_preview(store, force if force else list(range(6)), args.final):
                    print(text)
                return 0
            if args.if_due and not args.partial and not force and not await export_due(store):
                print("finedge export: nothing new to export")
                return 0
            res = await capture_export(store, args.out or EXPORT_DIR, max_minutes=args.max_minutes, partial=args.partial, force=force, final=args.final)
            print(json.dumps(res, default=str)[:2000])
            tiers = ", ".join(f"tier {w['tier']}{' PARTIAL' if w.get('partial') else ' INTERIM' if w.get('interim') else ' FINAL' if w.get('final') else ''} ({w['lines']} of {w['expected']} lines, counts match: {w['countsMatch']})"
                              for w in res.get("written") or [])
            print(f"finedge export: {res.get('status')}" + (f": {tiers}" if tiers else "") + (f", {res.get('reason')}" if res.get("reason") else ""))
            if res.get("status") == "disk":
                return PARTIAL_EXIT
            if res.get("status") == "refused" or (res.get("status") == "busy" and force):     # asked for by hand and not (all) done: said, not 0
                return 1
            return 0 if all(w["countsMatch"] for w in res.get("written") or []) else 1
        # Part 13: these check or copy FinEdge itself, so they never follow the data source modes (a platform answer must not stand in for FinEdge's)
        async with FinEdgeClient(settings, routed=args.cmd not in ("capture-finedge", "finedge-key-check", "audit-integrity", "compare-provider", "history-probe")) as client:
            if args.cmd == "finedge-key-check":
                from .finedge_ask_again import key_check, key_line
                status = (await key_check(client))["status"]
                print(key_line(status))
                return 0 if status == 200 else 1
            if args.cmd != "drain-queue":   # every bulk job lets a visitor's report go first on the shared provider limit
                client.yield_to = lambda: store.redis.exists(store.READER_FLAG)
            else:                           # #899: the visitor lane marks each live FinEdge call while it is on the wire (finedge.LIVE_SET)
                from .finedge import live_client
                live_client(client, store.redis)
            if args.cmd == "capture-finedge":
                # #899 (22 Dec 2026, the coordinator's option 3): the capture gives way per request to the live calls actually in flight, not for a
                # whole run while builds are queued (the flag above never dropped under steady traffic, and the capture made no call from 21 Dec)
                from .finedge_capture import wire_live
                wire_live(client, store.redis)
            if args.cmd == "capture-finedge":
                from .finedge_capture import one_line, run as capture_run
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run
                from .finedge_capture import run_minutes
                minutes = run_minutes(day=args.max_minutes, night=args.night_max_minutes) if args.night_max_minutes else args.max_minutes
                # 23 Dec 2026 (for #899): the supervisor's SIGTERM (a pause or a move) cancels the run, which records itself first (stop_on_term)
                from .finedge_capture import STOPPED_TEXT, stop_on_term
                task = asyncio.ensure_future(capture_run(store, client, max_minutes=minutes))
                try:
                    with stop_on_term(task):
                        res = await task
                except asyncio.CancelledError:
                    print(f"finedge capture: {STOPPED_TEXT}")
                    return 0
                line = one_line(res)
                refused, disk_full = bool((res.get("run") or {}).get("key_refused")), str(res.get("stop") or "").startswith("disk")
                wrong_host = res.get("status") == "skipped"            # Part 13: FINEDGE_BASE_URL is not FinEdge's own host: nothing captured
                limited = bool((res.get("run") or {}).get("dailyLimit"))   # FinEdge's daily limit (owner, 1 Dec 2026): stopped, alerted
                from .finedge_capture import plan_ended
                ended = plan_ended(res)                                # task #899: FinEdge refused the key: a completed run, said plainly
                if ended:
                    await record_run(store, args.cmd, {"status": "ok", "summary": ended})
                    print(ended)
                    return 0
                if res.get("status") in ("limit-wait", "capture-over"):                  # stopped for today, or for good: no call, recorded, not a failure
                    await record_run(store, args.cmd, {"status": "ok", "summary": f"finedge capture: {res.get('stop')}"})
                    print(f"finedge capture: {res.get('stop')}")
                    return 0
                bad = refused or disk_full or wrong_host or limited
                await record_run(store, args.cmd, {"status": "partial" if bad else "ok", "summary": line if not wrong_host else f"finedge capture: {res.get('stop')}"})
                print(line if not wrong_host else f"finedge capture: {res.get('stop')}")
                return PARTIAL_EXIT if bad else 0   # a refused key, a full disk or a wrong host: degraded (visible, alerted), not a crash
            if args.cmd == "refresh-universe":
                print(await refresh_universe(client, store), "companies")
            elif args.cmd == "history-probe":
                from .history_probe import probe as history_probe     # not named `probe`: that would shadow the FinEdge key check below
                from .mf import record_run
                res = await history_probe(client, store, settings, args.symbols or None)
                await record_run(store, args.cmd, {"status": "ok", "companies": res})
                print(res)
            elif args.cmd == "refresh-short-history":
                print(await refresh_short_history(client, store, days=args.days, max_minutes=args.max_minutes))
            elif args.cmd == "ingest":
                results = await ingest_many(client, store, [(s, args.statement) for s in args.symbols])
                await store.invalidate_search()
                for r in results:
                    print(f"{r['symbol']:<14} {r['status']:<7} {r['ms']:>6} ms  {r['errors'] or ''}")
                return 0 if all(r["status"] in ("ok", "warnings") for r in results) else 1
            elif args.cmd == "ingest-all":
                print(await ingest_all(client, store, args.statement, args.hours, args.limit, args.parallel, max_minutes=args.max_minutes))
                from . import stored_coverage   # 21 Dec 2026: how many of the top set have their report stored, shown on /api/jobs/status (never raises)
                await stored_coverage.refresh(store, "ingest-all")
            elif args.cmd == "stored-coverage":
                from . import stored_coverage
                cov = await stored_coverage.refresh(store, "manual")
                print(json.dumps(stored_coverage.judge(cov, os.environ), indent=1, default=str))
                return 0 if cov else 1
            elif args.cmd == "probe":
                results = await probe(client, args.symbol)
                for key, state, ms in results:
                    print(f"{key:<22} {state:<12} {ms:>6.0f} ms")
                return 0 if all(st in ("ok", "empty") for _, st, _ in results) else 1
            elif args.cmd == "refresh-stale":
                items = await store.snapshot_symbols(args.hours or settings.fundamentals_ttl_hours)
                await ingest_many(client, store, items)
                print(len(items), "refreshed")
            elif args.cmd == "prune":
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run as prune_record
                keep = args.keep or prune_keep(os.environ)
                try:
                    res = await store.prune(keep)
                except Exception as exc:
                    await prune_record(store, "prune", {"status": "failed", "error": fail_reason(exc)})
                    raise
                failed, ok_steps = res.pop("failed", None) or {}, res.pop("okSteps", 0)
                # each step's outcome is stored as run:prune (readable at /api/mf/status; the supervisor names the failed steps in the run history): a step
                # that failed makes the run degraded, never the whole night lost; every step failing is a failure
                info: Dict[str, Any] = {"status": ("partial" if ok_steps else "failed") if failed else "ok", "counts": res}
                info.update({k: {"status": "failed", "error": v} for k, v in failed.items()})
                await prune_record(store, "prune", info)
                from . import stored_coverage   # what the prune left of the top set, shown on /api/jobs/status (never raises)
                await stored_coverage.refresh(store, "prune")
                print(res, failed or "")
                if failed:
                    return 1 if info["status"] == "failed" else PARTIAL_EXIT
            elif args.cmd == "score-all":
                limit = args.limit or int(os.getenv("SCORE_ALL_PER_RUN") or 0) or 1500
                print(await score_all(client, store, limit, args.days, args.parallel, max_minutes=args.max_minutes))
            elif args.cmd == "refresh-listing":
                from .dhan import DhanClient     # imported here: without it Python treats DhanClient as a local of main() and this command crashed with UnboundLocalError
                from .screener.listing import refresh_listing
                async with DhanClient(settings, store.redis) as dc:
                    res = await refresh_listing(client, store, force=args.force, dhan_client=dc)
                print(res)
                bad = listing_verdict(res)      # 24 Dec 2026: a refused list stored nothing: a failure the jobs page shows, not a silent ok
                if bad:
                    print(bad)
                    return 1
            elif args.cmd == "fill-mf-returns":
                from . import mf_fill
                from .mf import record_run as mf_record
                client = mf_fill.make_client()
                try:
                    res = await mf_fill.fill(store, client, limit=args.limit, max_seconds=args.max_minutes * 60)
                finally:
                    await client.aclose()
                await mf_record(store, args.cmd, {"status": "ok", **res})
                print(res)
            elif args.cmd == "backfill-history":
                from .history import backfill as backfill_history
                print(await backfill_history(client, store, limit=args.limit, max_minutes=args.max_minutes, results_first=args.results_first))
            elif args.cmd == "refresh-logos":
                from .logos import refresh as refresh_logos
                print(await refresh_logos(store, client, limit=args.limit, profile_limit=args.profiles))
            elif args.cmd == "refresh-ipo-prices":
                from .ipobhav import refresh as refresh_ipo_prices
                print(await refresh_ipo_prices(store, max_dates=args.max_dates, max_minutes=args.max_minutes))
            elif args.cmd == "refresh-deals":
                from .deals import refresh as refresh_deals
                print(await refresh_deals(store, backfill_months=args.backfill_months, max_minutes=args.max_minutes))
            elif args.cmd == "refresh-ipo-gmp":
                from .ipogmp import refresh as refresh_ipo_gmp
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run
                res = await refresh_ipo_gmp(store, limit=args.limit, max_minutes=args.max_minutes, nse_limit=args.nse_limit, pause_s=max(0.5, args.pause))
                await record_run(store, args.cmd, res)
                print(res)
                if res["status"] != "ok":                  # pages that give nothing are a fault to look at, never a quiet "ok" (task #931)
                    return PARTIAL_EXIT if res["status"] == "partial" else 1
            elif args.cmd == "refresh-ipo-docs":
                from .ipodocs import job as ipo_docs_job
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run
                if args.not_public:
                    print("marked" if await ipo_docs_job.mark_not_public(store, args.not_public) else "no IPO with that number")
                    return 0
                res = await ipo_docs_job.run(store, limit=args.limit, max_minutes=args.max_minutes, hunts=args.hunts)
                await record_run(store, args.cmd, res)
                print(res)
                if res["status"] == "partial":             # SEBI's lists did not answer; the checks of the links held went on
                    return PARTIAL_EXIT
            elif args.cmd == "refresh-calendars":
                from .calendars import refresh_calendars
                rep: dict = {}
                try:
                    counts = await refresh_calendars(client, store, report=rep)
                except Exception as exc:
                    await _record_results_run(store, args.cmd, "failed", {}, rep, error=fail_reason(exc))
                    raise
                print(counts)
                from .calendars import run_status as _cal_status
                await _record_results_run(store, args.cmd, _cal_status(rep), counts, rep)   # #899 B6: "skipped" once FinEdge's access has ended
            elif args.cmd == "refresh-eod":
                from datetime import date as _date, datetime as _dt, timezone as _tz
                from . import eod_bhav
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run
                if args.date:
                    runs = [await eod_bhav.load(store, _date.fromisoformat(args.date), only=[args.exchange] if args.exchange else None)]
                else:      # 27 Nov 2026: the previous weekday too, when its files are missing (an evening the job missed), then today's in its hours
                    runs = await eod_bhav.catch_up(store)
                res = {"days": runs, "written": sum(r.get("written", 0) for r in runs)}
                print(res)
                failed = [f"{r['day']} {x}" for r in runs for x in ("NSE", "BSE") if (r.get(x) or {}).get("status") == "failed"]
                # a file not published yet is the normal evening wait (the job asks again in 10 minutes; the "Closing prices" freshness line says when it is
                # late); a refusal or a broken file is a fault: recorded partial, so the supervisor shows it degraded and the admins are told
                await record_run(store, args.cmd, {"status": "partial" if failed else "ok", **({"why": f"{', '.join(failed)} file failed"} if failed else {}), **res})
                if failed:
                    log.warning("refresh-eod: %s", res)
                    return PARTIAL_EXIT
            elif args.cmd == "refresh-candles":
                from . import candles
                from .dhan import DhanClient
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run
                async with DhanClient(settings, store.redis) as dc:
                    res = await candles.refresh(store, dc, symbols=[x.upper() for x in args.symbols] or None, days=args.days, max_minutes=args.max_minutes, limit=args.limit)
                print(res)
                # task #394 F1: a run that reached its time box with companies left is not "done": it is recorded as partial with the count, the
                # supervisor shows it as degraded and tries again (the companies left are the longest-unloaded, so first in line), and it is logged.
                if res.get("left"):
                    log.warning("refresh-candles stopped at its %g-minute time box with %d companies left; they are first in line on the next try", args.max_minutes, res["left"])
                    await record_run(store, args.cmd, {"status": "partial", "why": f"{res['left']} companies left at the {args.max_minutes:g}-minute time box; continued on the next try", **res})
                    return PARTIAL_EXIT
                # task #394 (live, 25 Nov): the run at 18:30 IST found no 25 Nov candles yet (Dhan had not published them) and was recorded "ok", so the
                # session counted as done and every chart stayed on 23 Nov. A full run that ends without the expected session's candles is partial: it is
                # tried again (night and morning), and the chart job follows it. On an exchange holiday this clears with the next session's candles.
                from datetime import datetime as _dt, timezone as _tz
                from .prism_candles import expected_session
                expected = expected_session(_dt.now(_tz.utc)).isoformat()
                if not args.symbols and not args.limit and (res.get("newestSession") or "") < expected:
                    why = f"waiting for the exchange's {expected} candles (the newest stored session is {res.get('newestSession') or 'none'}); tried again later"
                    log.warning("refresh-candles: %s", why)
                    await record_run(store, args.cmd, {"status": "partial", "why": why, "expectedSession": expected, **res})
                    return PARTIAL_EXIT
                await record_run(store, args.cmd, {"status": "ok", "expectedSession": expected, **res})
            elif args.cmd == "refresh-commodity-history":
                from . import commodity_history
                from .dhan import DhanClient
                from .jobs.reasons import PARTIAL_EXIT
                from .mf import record_run
                async with DhanClient(settings, store.redis) as dc:
                    res = await commodity_history.refresh(store, dc, codes=[c.lower() for c in args.codes] or None, days=args.days, max_minutes=args.max_minutes)
                print(json.dumps(res, default=str)[:3000])
                # a commodity left at the time box or a refused call is not "done": recorded as partial, the supervisor tries again (those go first)
                if res["left"] or res["failed"]:
                    why = "; ".join(x for x in (f"{res['left']} commodities left at the {args.max_minutes:g}-minute time box" if res["left"] else "",
                                                f"Dhan did not answer for {', '.join(res['failed'])}" if res["failed"] else "") if x)
                    log.warning("refresh-commodity-history: %s; tried again on the next run", why)
                    await record_run(store, args.cmd, {"status": "partial", "why": why, **res})
                    return PARTIAL_EXIT
                await record_run(store, args.cmd, {"status": "ok", **res})
            elif args.cmd == "refresh-price-sections":
                from . import price_sections
                from .mf import record_run
                try:
                    res = await price_sections.refresh(store, symbols=[x.upper() for x in args.symbols] or None, force=args.force, max_minutes=args.max_minutes)
                except Exception as exc:     # the database after its retries (11 Dec 2026: a run ended unrecorded): recorded so /api/mf/status says why
                    from .store import describe_error
                    await record_run(store, args.cmd, {"status": "failed", "error": describe_error(exc)})
                    raise
                print(json.dumps(res, default=str)[:3000])
                if res["left"]:   # stopped at its time box: recorded as partial and tried again (it continues: current charts are skipped)
                    from .jobs.reasons import PARTIAL_EXIT
                    log.warning("refresh-price-sections stopped at its %g-minute time box with %d reports left", args.max_minutes, res["left"])
                    await record_run(store, args.cmd, {"status": "partial", "why": f"{res['left']} reports left at the {args.max_minutes:g}-minute time box", **res})
                    return PARTIAL_EXIT
                await record_run(store, args.cmd, {"status": "ok", **res})
            elif args.cmd == "refresh-quotes":
                from .dhan import DhanClient
                async with DhanClient(settings, store.redis) as dc:
                    print(await refresh_quotes(client, store, dhan_client=dc, budget_s=args.max_minutes * 60), "quotes updated")
                bad = quotes_verdict(QUOTES_LAST, _now_utc())     # 24 Dec 2026: nothing newer in market hours is a failure the jobs page shows
                note = quotes_note(QUOTES_LAST, _now_utc())
                if note:
                    print(note)
                if bad:
                    print(bad)
                    return 1
            elif args.cmd == "audit-integrity":
                from . import integrity
                from .sysctl import loads_enabled
                if not await loads_enabled(store.pool):
                    print("skipped: heavy data loads are paused by the admin switch")
                else:
                    res = await integrity.audit(store, client)
                    print(res["level"], "sampled", res["sampled"], {c["key"]: f"{c['bad']}/{c['checked']}" for c in res["checks"]})
            elif args.cmd == "compare-provider":
                from . import provider_compare
                if not args.symbols and not args.sample:
                    print("give --symbols A B C or --sample N")
                    return 2
                res = await provider_compare.run(store, client, args.symbols, args.sample, args.seed, discover_fields=args.discover or bool(args.symbols and len(args.symbols) <= 3), pause=args.pause)
                print(provider_compare.render(res))
                return 1 if res["mismatches"] else 0
            elif args.cmd in ("refresh-results", "refresh-results-light"):
                from . import results_run
                results_run.Stop.install(asyncio.get_running_loop())   # the supervisor's SIGTERM at the time limit: finish the company in hand, record `partial`, exit 0
                t0 = time.monotonic()
                light = args.cmd == "refresh-results-light"
                try:   # the light job is one provider call per company: the admin "heavy loads" switch does not pause it
                    if light:
                        from . import results_light
                        res = await results_light.refresh_light(client, store, limit=args.limit)
                    else:
                        res = await refresh_results(client, store)
                except Exception as exc:
                    await _record_results_run(store, args.cmd, "failed", {}, {}, error=fail_reason(exc))
                    raise
                print(res)
                budget_s = results_run.budget_minutes("results-light" if light else "results", 24.0 if light else 16.0) * 60
                if light:
                    bad = res["failed"] and not res["filled"] and not res["providerPending"] and not res.get("throttled")
                    status = "failed" if bad else "partial" if res["failed"] or res.get("throttled") or res.get("stoppedEarly") else "ok"
                else:
                    status = "failed" if res["failed"] and not res["ok"] else "partial" if res["failed"] or res.get("stoppedEarly") else "ok"
                await _record_results_run(store, args.cmd, status, {k: v for k, v in res.items() if isinstance(v, int) and not isinstance(v, bool)},
                                          {**{k: res[k] for k in ("why", "failedSymbols", "errors", "stopReason", "deferred", "pauseSeconds") if res.get(k)},
                                           "run": results_run.run_stats(res, t0, budget_s)})
            elif args.cmd == "drain-queue":
                print(await drain_queue(client, store, loop=args.loop), "ingested")
    finally:
        if beat:
            beat.cancel()
        if not looping:
            await wake.mark_end(store.redis, args.cmd)
        await _ledger.flush()                 # the calls this job made, written before the process ends
        from .ai import pairs as _pairs
        await _pairs.flush()                  # task #782 (plan F1): and the training pairs it kept
        await store.close()
    return 0


def cli():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # FinEdge takes the key as a ?token= query parameter, so httpx's request log lines would print it.
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    raise SystemExit(asyncio.run(main()))


if __name__ == "__main__":
    cli()
