"""Task #888 (ESG): the job that reads each kept annual report's BRSR by rules (kpireg/brsr.py), and an industry's ESG block from what it read.

Storage: the KPI registry's tables (migration 324): each figure a row of kpi_rule_values (kpi = the BRSR measure, period FYxx, kind 'Annual
report', reader brsr-1, with its page and line), each report read a row of kpi_rule_reads. No other reader reads an annual report into those
tables, so one row per document holds. Only the pages that look like a BRSR leave the database (an annual report runs to hundreds of pages).
Database only; no network; no model.
"""
from __future__ import annotations

import json
import time
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from . import brsr as B

ANNUAL = "Annual report"
MEASURES = ("energy_gj", "energy_re_gj", "energy_intensity", "scope1_t", "scope2_t", "water_withdrawal_kl", "water_consumption_kl", "waste_t",
            "employees", "employees_women_pct", "ltifr_employees", "ltifr_workers", "fatalities_employees", "fatalities_workers",
            "msme_sourcing_pct", "india_sourcing_pct")
MEDIAN = ("energy_intensity", "employees_women_pct", "renewable_pct", "ltifr_employees", "ltifr_workers", "msme_sourcing_pct", "india_sourcing_pct")
NAMES = {"energy_gj": "Total energy consumed (GJ)", "energy_re_gj": "Energy from renewable sources (GJ)",
         "energy_intensity": "Energy intensity per rupee of turnover (as printed)", "scope1_t": "Scope 1 emissions (tCO2e)",
         "scope2_t": "Scope 2 emissions (tCO2e)", "water_withdrawal_kl": "Water withdrawn (kL)", "water_consumption_kl": "Water consumed (kL)",
         "employees": "Employees, permanent and other (D+E)", "employees_women_pct": "Women among employees (%)", "renewable_pct": "Renewable share of energy (%)",
         "waste_t": "Waste generated (t)", "ltifr_employees": "Lost-time injury frequency rate, employees (per million hours)",
         "ltifr_workers": "Lost-time injury frequency rate, workers (per million hours)", "fatalities_employees": "Fatalities, employees",
         "fatalities_workers": "Fatalities, workers", "msme_sourcing_pct": "Input material sourced from MSMEs and small producers (%)",
         "india_sourcing_pct": "Input material sourced from within India (%)"}
NOTE = ("From each company's Business Responsibility and Sustainability Report (BRSR, SEBI's format), printed in its annual report and read by "
        "rules: each figure with its report, page and year. SEBI requires a BRSR from the 1,000 largest listed companies; FinLit keeps annual "
        "reports for about the 500 largest, so a company without a figure is named with its reason, never counted as 0. Sums and medians are "
        "over the companies that printed the figure for that year.")

PENDING = ("FROM document_pages d LEFT JOIN kpi_rule_reads r ON r.link = d.link "
           "WHERE d.kind = $1 AND (r.link IS NULL OR r.reader IS DISTINCT FROM $2)")


async def has_work(store: Any) -> bool:
    async with store.pool.acquire() as conn:
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING})", ANNUAL, B.READER))   # nosec B608 - a constant fragment


async def run(store: Any, max_minutes: float = 10.0, limit: int = 120) -> Dict[str, Any]:
    """Read the kept annual reports not read by this reader version, newest first; each figure kept with its page and line, every read recorded
    with what was dropped and why."""
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "reader": B.READER, "read": 0, "withValues": 0, "values": 0, "dropped": {}}
    async with store.pool.acquire() as conn:
        todo = await conn.fetch(f"SELECT d.link, d.symbol, d.filed {PENDING} ORDER BY d.filed DESC NULLS LAST LIMIT $3",   # nosec B608 - constant
                                ANNUAL, B.READER, limit)
    res["pending"] = len(todo)
    for t in todo:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            n = await conn.fetchval("SELECT jsonb_array_length(pages) FROM document_pages WHERE link = $1", t["link"]) or 0
            pages = [""] * n
            for r in await conn.fetch("SELECT p.ord::int AS ord, p.value FROM document_pages d, jsonb_array_elements_text(d.pages) "
                                      "WITH ORDINALITY AS p(value, ord) WHERE d.link = $1 AND p.value ~* $2", t["link"], B.PAGES):
                pages[r["ord"] - 1] = r["value"]
            try:
                vals, checks = B.read(pages, t["filed"])
                status = "ok" if vals else "none"
            except Exception as exc:   # noqa: BLE001 - one bad file never stops the run; recorded
                vals, checks, status = [], {"error": type(exc).__name__}, "failed"
            async with conn.transaction():
                await conn.execute("DELETE FROM kpi_rule_values WHERE link = $1", t["link"])
                for v in vals:
                    await conn.execute(
                        "INSERT INTO kpi_rule_values (symbol, kpi, period, period_end, value, unit, basis, link, kind, filed, page, quote, reader) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)",
                        t["symbol"], v["kpi"], v["period"], v["period_end"], v["value"], v["unit"], v["basis"], t["link"], ANNUAL, t["filed"],
                        v["page"], v["quote"], B.READER)
                await conn.execute(
                    "INSERT INTO kpi_rule_reads (link, symbol, reader, status, checks, made_at) VALUES ($1, $2, $3, $4, $5::jsonb, now()) "
                    "ON CONFLICT (link) DO UPDATE SET reader = $3, status = $4, checks = $5::jsonb, made_at = now()",
                    t["link"], t["symbol"], B.READER, status, json.dumps(checks))
        res["read"] += 1
        res["withValues"] += 1 if vals else 0
        res["values"] += len(vals)
        for k, c in checks.items():
            if isinstance(c, int):
                res["dropped"][k] = res["dropped"].get(k, 0) + c
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


# ---------------------------------------------------------------------------------------------------- the industry block (pure)
def _median(xs: List[float]) -> Optional[float]:
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def summary(syms: Sequence[str], names: Dict[str, str], values: Sequence[Dict[str, Any]], kept: Dict[str, Optional[date]]) -> Dict[str, Any]:
    """An industry's ESG block. `values`: kpi_rule_values rows of reader brsr-1 for these companies; `kept`: each company's newest kept annual
    report's filing day (None: none kept). The year is the newest year most reporting companies printed. Per measure: the companies that
    printed it, their sum (emissions, energy, water, employees) or median (intensity, shares), and each company's figure with its document, page
    and year; the companies with no figure named with the reason. Pure: tested."""
    newest: Dict[str, date] = {}
    for v in values:
        if v["period_end"] > newest.get(v["symbol"], date.min):
            newest[v["symbol"]] = v["period_end"]
    years: Dict[date, int] = {}
    for d in newest.values():
        years[d] = years.get(d, 0) + 1
    year = max(years, key=lambda d: (years[d], d)) if years else None
    rows = [v for v in values if v["period_end"] == year] if year else []
    by: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for v in rows:
        by.setdefault(v["kpi"], {})[v["symbol"]] = v
    measures: Dict[str, Any] = {}
    for kpi in MEASURES + ("renewable_pct",):
        if kpi == "renewable_pct":
            per = {}
            for s in syms:
                re_, tot = by.get("energy_re_gj", {}).get(s), by.get("energy_gj", {}).get(s)
                if re_ and tot and tot["value"] > 0 and re_["link"] == tot["link"]:
                    per[s] = dict(tot, value=round(100.0 * re_["value"] / tot["value"], 2), quote=f"{re_['quote']} / {tot['quote']}")
        else:
            per = by.get(kpi, {})
        if not per:
            continue
        vals = [p["value"] for p in per.values()]
        agg = "median" if kpi in MEDIAN else "sum"
        measures[kpi] = {
            "name": NAMES[kpi], "companies": len(per), agg: round(_median(vals) if agg == "median" else sum(vals), 10),   # an intensity per rupee is a small number
            "by": sorted(({"symbol": s, "name": names.get(s, s), "value": p["value"],
                           "document": {"kind": ANNUAL, "link": p["link"], "filed": p["filed"].isoformat() if p.get("filed") else None,
                                        "page": p["page"]}, "quote": p["quote"]} for s, p in per.items()), key=lambda x: -x["value"])[:15]}
    reported = set(newest)
    missing = []
    for s in syms:
        if s in reported and year and newest[s] == year:
            continue
        if s in reported:
            why = f"its newest BRSR figures FinLit read are for FY{newest[s].year % 100:02d}"
        elif kept.get(s):
            why = "its annual report is kept, but FinLit could not read BRSR figures from it by rules (or it prints no BRSR)"
        else:
            why = "FinLit keeps no annual report of the company"
        missing.append({"symbol": s, "name": names.get(s, s), "why": why})
    return {"year": f"FY{year.year % 100:02d}" if year else None, "companies": len(syms),
            "reporting": sum(1 for s in syms if s in reported and newest[s] == year), "measures": measures,
            "notReported": missing[:60], "notReportedCount": len(missing), "note": NOTE}
