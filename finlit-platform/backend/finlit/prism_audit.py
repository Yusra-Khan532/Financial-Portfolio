"""Why are companies NOT RATED or PROVISIONAL in FinLit Prism? One database query over the stored reports, no provider calls.

Reads prism_reports (migration 063; the reader view of the newest report per company and statement basis) with jsonb paths, so only the few
fields needed leave the database, and sorts every NOT RATED / PROVISIONAL report into a reason bucket:

  classification        the company's industry label is not mapped to a model group (the report says: 'Prism has no model group for this industry yet ("X")';
                        trusts and funds say 'for this instrument' and stay unrated on purpose). Reports of an older CLASSIFICATION_VERSION are
                        counted separately ("staleClassification"): the nightly job or `precompute-prism --stale-not-rated` recalculates them.
                        Reports stored before the classification fix carry the older wording ('model group could not be verified'): the same bucket.
  low_confidence        less than 50% of the model's inputs were found (NOT RATED)
  insufficient_history  fewer than 4 quarters (or 2 annual results) of sales: usually a recently listed company (NOT RATED)
  provisional_coverage  RATED-able but 50% to 80% of the inputs found, so the label is capped (PROVISIONAL)
  provisional_history   fewer than 6 comparable quarters (PROVISIONAL)
  other                 anything else (for example a data-integrity blocker, or an older report without reasons)

For the classification bucket it lists each distinct label text with the number of companies and the first 10 symbols; for low_confidence and
insufficient_history it lists the inputs most often missing (factors the report marks "not reported" or "estimated").
Valuation (model 3.6.22, owner, 15 December 2026; LTM Ltd), over EVERY stored report, rated or not:
  historyUnavailable    P/E or P/B vs own history "Substituted": the own history had too few readings, so the sector comparison stands in
  implausibleBenchmark  P/E or P/B vs sector/industry more than 5x or under 0.2x: the benchmark itself is suspect (LTM: 25.35x / 1.41x = 17.98x)
  setAside              reports in which an implausible reported benchmark was set aside for the peer median (3.6.22 onwards)
each with its count and symbols, and the reports per model version (3.6.21 ones are rebuilt by the nightly job; the counts fall as it goes).

The summary is stored in mf_meta under 'prism-audit:last' (like integrity:last and provider-compare:last). Run: python -m finlit.worker audit-prism
docs/prism/AUDIT.md explains how to read it.
"""

from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional

META_LAST = "prism-audit:last"
BUCKETS = ("classification", "low_confidence", "insufficient_history", "provisional_coverage", "provisional_history", "other")
SYMBOLS_SHOWN = 10
MISSING_SHOWN = 10
LABEL_RE = re.compile(r'industry label "(.*?)" is not yet mapped|no model group for this (?:industry yet|instrument) \("(.*?)"\)')

QUERY = """
SELECT symbol, status,
       (report #>> '{rating,confidence}')::float                      AS confidence,
       (report #>> '{rating,judgedQuarters}')::int                    AS judged,
       report #> '{rating,alerts}'                                    AS alerts,
       report #> '{rating,notRatedReasons}'                           AS reasons,
       report #>> '{inputMeta,groupLabel}'                            AS group_label,
       report #>> '{inputMeta,classificationVersion}'                 AS classification_version,
       report #>> '{company,industry}'                                AS industry,
       report #>> '{company,sector}'                                  AS sector,
       jsonb_path_query_array(report, '$.rating.metrics[*] ? (@.status == "L" || @.status == "F").label') AS missing
FROM prism_reports
WHERE statement = $1 AND status IN ('NOT RATED', 'PROVISIONAL')
"""


VALUATION_QUERY = """
SELECT symbol, status,
       report #>> '{rating,modelVersion}'                             AS version,
       jsonb_path_query_array(report, '$.rating.metrics[*] ? (@.metric == "PE_VS_HISTORY" || @.metric == "PB_VS_HISTORY" ||
                                                           @.metric == "PE_VS_INDUSTRY" || @.metric == "PB_VS_INDUSTRY")') AS valuation,
       jsonb_path_query_array(report, '$.benchmark.metrics.* ? (exists(@.setAside)).setAside')                    AS set_aside
FROM prism_reports
WHERE statement = $1
"""
IMPLAUSIBLE = (0.2, 5.0)    # company multiple / benchmark outside this: the benchmark is suspect (benchmark_resolution.PLAUSIBLE_FACTOR)


def summarise_valuation(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """historyUnavailable / implausibleBenchmark / setAside over every stored report (see the module docstring)."""
    hist: Dict[str, List[str]] = {"PE": [], "PB": []}
    odd: List[Dict[str, Any]] = []
    aside: List[Dict[str, Any]] = []
    versions: Counter = Counter()
    for row in rows:
        versions[row.get("version") or "unknown"] += 1
        for m in _loads(row.get("valuation")) or []:
            metric, status, value = m.get("metric"), m.get("status"), m.get("value")
            if metric in ("PE_VS_HISTORY", "PB_VS_HISTORY") and status == "S":
                hist[metric[:2]].append(row["symbol"])
            if metric in ("PE_VS_INDUSTRY", "PB_VS_INDUSTRY") and status == "A" and isinstance(value, (int, float)) and value > 0 \
                    and not IMPLAUSIBLE[0] <= value <= IMPLAUSIBLE[1]:
                odd.append({"symbol": row["symbol"], "metric": metric, "value": value})
        for a in _loads(row.get("set_aside")) or []:
            aside.append({"symbol": row["symbol"], **{k: a.get(k) for k in ("provider", "value", "reason")}})
    return {
        "reports": len(rows), "byVersion": dict(versions),
        "historyUnavailable": {k: {"count": len(v), "symbols": v[:SYMBOLS_SHOWN * 5]} for k, v in hist.items()},
        "implausibleBenchmark": {"count": len(odd), "items": sorted(odd, key=lambda x: -max(x["value"], 1 / x["value"]))[:SYMBOLS_SHOWN * 5]},
        "setAside": {"count": len(aside), "items": aside[:SYMBOLS_SHOWN * 5]},
    }


def _loads(value: Any) -> Any:
    return json.loads(value) if isinstance(value, (str, bytes)) else value


def bucket(row: Dict[str, Any]) -> str:
    """The reason bucket of one NOT RATED / PROVISIONAL report (pure: takes the fields QUERY selects)."""
    alerts = [str(a) for a in _loads(row.get("alerts")) or []]
    codes = [r.get("code") for r in _loads(row.get("reasons")) or [] if isinstance(r, dict)]
    confidence = row.get("confidence")
    if row["status"] == "NOT RATED":
        if "classification" in codes or any("model group" in a for a in alerts):
            return "classification"
        if "insufficient_history" in codes or any("Not enough reported history" in a for a in alerts):
            return "insufficient_history"
        if "low_confidence" in codes or (confidence is not None and confidence < 0.5):
            return "low_confidence"
        return "other"
    if row["status"] == "PROVISIONAL":
        if confidence is not None and confidence < 0.8:
            return "provisional_coverage"
        if row.get("judged") is not None and row["judged"] < 6:
            return "provisional_history"
    return "other"


def label_of(row: Dict[str, Any]) -> str:
    """The label text the classification check saw: from the report's own message, else the stored label, else the company's industry / sector."""
    for alert in _loads(row.get("alerts")) or []:
        found = LABEL_RE.search(str(alert))
        if found:
            return found.group(1) or found.group(2)
    if row.get("group_label"):
        return row["group_label"]
    parts = [p for p in (row.get("industry"), row.get("sector")) if p]
    return " / ".join(dict.fromkeys(parts)) or "(no label)"


def _older_version(value: Any) -> bool:
    from .prism import CLASSIFICATION_VERSION
    try:
        return int(value) < CLASSIFICATION_VERSION
    except (TypeError, ValueError):
        return True    # reports stored before the version was stamped


def summarise(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    counts: Counter = Counter()
    status_counts: Counter = Counter()
    labels: Dict[str, List[str]] = defaultdict(list)
    missing: Dict[str, Counter] = {"low_confidence": Counter(), "insufficient_history": Counter()}
    symbols: Dict[str, List[str]] = defaultdict(list)
    stale: List[str] = []
    for row in rows:
        b = bucket(row)
        counts[b] += 1
        status_counts[row["status"]] += 1
        if len(symbols[b]) < SYMBOLS_SHOWN:
            symbols[b].append(row["symbol"])
        if b == "classification":
            labels[label_of(row)].append(row["symbol"])
            if _older_version(row.get("classification_version")): stale.append(row["symbol"])
        if b in missing:
            missing[b].update(_loads(row.get("missing")) or [])
    return {
        "total": len(rows), "byStatus": dict(status_counts), "buckets": {b: counts.get(b, 0) for b in BUCKETS},
        "staleClassification": {"count": len(stale), "symbols": stale[:SYMBOLS_SHOWN]},
        "symbols": {b: symbols[b] for b in BUCKETS if symbols[b]},
        "classificationLabels": [{"label": k, "count": len(v), "symbols": v[:SYMBOLS_SHOWN]} for k, v in sorted(labels.items(), key=lambda kv: (-len(kv[1]), kv[0]))],
        "topMissing": {b: [{"input": k, "count": n} for k, n in c.most_common(MISSING_SHOWN)] for b, c in missing.items() if c},
    }


async def audit(store, statement: str = "consolidated") -> Dict[str, Any]:
    from .integrity import _meta_set
    started = time.monotonic()
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(QUERY, statement)]
        valuation = summarise_valuation([dict(r) for r in await conn.fetch(VALUATION_QUERY, statement)])
        result = {**summarise(rows), "valuation": valuation, "statement": statement, "at": time.time(), "seconds": round(time.monotonic() - started, 2)}
        await _meta_set(conn, META_LAST, result)
    return result


async def last_result(pool) -> Optional[dict]:
    from .integrity import _meta_get
    try:
        async with pool.acquire() as conn:
            return await _meta_get(conn, META_LAST)
    except Exception:
        return None


def render(result: Dict[str, Any]) -> str:
    lines = [f"Prism audit ({result['statement']}): {result['total']} reports not fully rated  {result['byStatus']}", ""]
    for b in BUCKETS:
        n = result["buckets"].get(b, 0)
        if n:
            lines.append(f"{b:22} {n:5}  e.g. {', '.join(result['symbols'].get(b, []))}")
    stale = result.get("staleClassification") or {}
    if stale.get("count"):
        lines += ["", f"{stale['count']} classification-blocked reports were calculated under older rules: run `precompute-prism --stale-not-rated` (e.g. {', '.join(stale.get('symbols', []))})"]
    if result["classificationLabels"]:
        lines += ["", "Industry labels not mapped to a model group (add them to premium_classification.py):"]
        lines += [f"  {x['count']:4}  {x['label']}   [{', '.join(x['symbols'])}]" for x in result["classificationLabels"]]
    for b, items in result["topMissing"].items():
        lines += ["", f"Inputs most often missing ({b}):"]
        lines += [f"  {x['count']:4}  {x['input']}" for x in items]
    v = result.get("valuation")
    if v:
        lines += ["", f"Valuation, every stored report ({v['reports']}; by model version {v['byVersion']}):"]
        for k, name in (("PE", "P/E"), ("PB", "P/B")):
            h = v["historyUnavailable"][k]
            lines.append(f"  {name} vs own history unavailable (sector stands in): {h['count']:5}  e.g. {', '.join(h['symbols'][:SYMBOLS_SHOWN])}")
        odd = v["implausibleBenchmark"]
        lines.append(f"  implausible sector/industry benchmark (ratio over 5x or under 0.2x): {odd['count']}")
        lines += [f"      {x['symbol']:12} {x['metric']:15} {x['value']:.2f}x" for x in odd["items"][:SYMBOLS_SHOWN * 2]]
        aside = v["setAside"]
        lines.append(f"  benchmarks set aside for the peer median (3.6.22): {aside['count']}")
        lines += [f"      {x['symbol']:12} {x.get('provider') or ''} {x.get('value')}x: {x.get('reason') or ''}" for x in aside["items"][:SYMBOLS_SHOWN * 2]]
    return "\n".join(lines)
