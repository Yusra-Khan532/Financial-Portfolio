"""Task #802 (FinLit AI plan C1, 18 Dec 2026): nightly facts. Every night the facts of every Learn doc with a Full report (the 227 industry docs
at all four levels, task #776) are worked out from FinLit's own database, not the public API, and a document whose figures moved is flagged.

What is worked out, per doc (the formulas of scripts/deep_report_facts.py and learn/figures.py, so a fact file, the night and a report agree):
  - its companies (learn/groups: macro sector, sector, industry or basic industry) with their price-moved figures (figures.group_of/companies_of:
    the overlap left out of sums, task #766);
  - the latest results of its largest companies from the stored financials (only the quarterly results slice is read, in SQL), and the quarter's
    sums on two bases: as reported, and from continuing operations where a quarter's discontinued profit is material, with each one-off named
    (task #789: Tata Motors PV's Jul-Sep 2025 profit of Rs 76,170 Cr held a Rs 82,616 Cr demerger gain);
  - the split by the next level down (its rows add up to the group).

A report's price-moved figures follow the night already (live marks, task #764). What a writer wrote as plain words (results, sums, counts, the
split) changes only when the words are rewritten; so each doc's `fingerprint` holds exactly those figures, and when tonight's differs from the
one kept, the doc is flagged (`doc_facts.moved`: what moved, in plain words, and since when) for the rewrite step (C3). Database only; one row per
doc (migration 260); read by the administrators' route GET /api/admin/learn/facts. Never raises: a doc that cannot be worked out keeps its row.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from datetime import date
from typing import Any, Dict, List, Optional

from .. import jsonx
from ..normalize.duplicates import guard_quarterly_pl
from ..screener import trading
from . import figures, groups, measures, tree

log = logging.getLogger(__name__)

TOP = 25                    # results are worked out for the largest companies, as the fact builder's --top
EXCEPTIONAL = 0.1           # an exceptional item a tenth or more of the quarter's profit is named
MATERIAL = 0.01             # a quarter sum moves when it changes by 1% or more (restatements of a rupee are not a rewrite)

RESULTS_SQL = """
SELECT DISTINCT ON (symbol) symbol, (body::jsonb #> '{quarterly,pl}') AS q
FROM snapshots WHERE section = 'financials' AND symbol = ANY($1::text[])
ORDER BY symbol, (statement = 'consolidated') DESC
"""
CLASS_SQL = "SELECT symbol, macro_sector, sector, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])"


def _n(v: Any) -> Optional[float]:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def results_of(symbol: str, q: Any) -> Optional[Dict[str, Any]]:
    """The last five quarters of one company (its quarterly results slice), or None without five."""
    q = jsonx.loads(q) if isinstance(q, (str, bytes)) else q
    if not isinstance(q, dict):
        return None
    q = guard_quarterly_pl(q)   # task #907: a quarter copying an earlier one's figures is blank, so it is in no quarter sum or growth rate
    per, rows = q.get("periods") or [], q.get("rows") or {}
    if len(per) < 5:
        return None

    def last(k):
        v = rows.get(k) or []
        return [_n(x) for x in v[-5:]] if len(v) >= 5 else None
    rev, npf = last("revenue"), last("net_profit")
    if not rev or not npf:
        return None
    cont = last("net_profit_continuing")
    return {"symbol": symbol, "quarters": per[-5:], "revenue": rev, "net_profit": npf, "net_profit_continuing": cont or npf,
            "operating_profit": last("operating_profit"), "discontinued": last("discontinued_profit"), "exceptional": last("exceptional_items"),
            "finance_costs": last("finance_costs")}       # a bank's: interest expended (M6-07, its net interest income)


def quarter_sums(results: List[Dict[str, Any]], left_out: List[str]) -> Optional[Dict[str, Any]]:
    """The quarter's sums of the companies with the same five quarters (the overlap left out), as reported and from continuing operations."""
    if not results:
        return None
    qp = max((r["quarters"] for r in results), key=lambda p: p[-1])
    same = [r for r in results if r["quarters"] == qp and r["symbol"] not in left_out and None not in r["revenue"] + r["net_profit"]]
    if not same:
        return None
    s = {k: [round(sum(r[k][i] or 0 for r in same), 1) for i in range(5)] for k in ("revenue", "net_profit", "net_profit_continuing")}
    one_offs = [{"symbol": r["symbol"], "quarter": qp[i], "reported": r["net_profit"][i], "continuing": r["net_profit_continuing"][i]}
                for r in same for i in range(5) if r["net_profit_continuing"][i] != r["net_profit"][i]]
    # task #789 (Reliance Infrastructure, Jul-Sep 2025: Rs 1,911 Cr of profit with a Rs 1,509 Cr exceptional gain): a quarter whose exceptional
    # items are a tenth or more of its profit is named, so a writer says so (the figure is the company's own; nothing is taken out of the sums)
    exceptional = [{"symbol": r["symbol"], "quarter": qp[i], "exceptional": r["exceptional"][i], "net_profit": r["net_profit"][i]}
                   for r in same if r.get("exceptional") for i in range(5)
                   if r["exceptional"][i] and r["net_profit"][i] is not None and abs(r["exceptional"][i]) >= EXCEPTIONAL * max(abs(r["net_profit"][i]), 1.0)]
    # M6-07 (run 6, 23 Dec 2026): for banks, revenue is interest earned and finance costs are interest expended, so their difference is net
    # interest income as each bank publishes it (checked on five banks' Jul-Sep 2025 standalone results). Summed over the same companies and
    # quarters as the lines above; a company without its finance costs in all five quarters is left out of this sum only, and named.
    costed = [r for r in same if r.get("finance_costs") and None not in r["finance_costs"]]
    nii = [round(sum(r["revenue"][i] - r["finance_costs"][i] for r in costed), 1) for i in range(5)] if costed else None
    return {"quarters": qp, "companies": len(same), **s, "one_offs": one_offs, "exceptional": exceptional,
            "net_interest_income": nii, "nii_companies": len(costed), "nii_left_out": [r["symbol"] for r in same if r not in costed]}


def split_of(rows: List[Dict[str, Any]], g: Dict[str, Any], cls: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The group split by the first level down that holds two or more labels; a company without a label is "Not classified"."""
    for level in groups.splits(g):
        labels: Dict[str, List[str]] = {}
        for r in rows:
            lab = ((cls.get(r["symbol"]) or {}).get(level) or "").strip() or "Not classified"
            labels.setdefault(lab, []).append(r["symbol"])
        if len([k for k in labels if k != "Not classified"]) >= 2:
            return {"by": level, "total": len(rows), "rows": {k: len(v) for k, v in sorted(labels.items(), key=lambda x: (-len(x[1]), x[0]))}}
    return None


async def build(conn, d: Dict[str, Any], top: int = TOP) -> Optional[Dict[str, Any]]:
    """One doc's facts from the database, or None when FinLit holds no company of its group."""
    g = groups.of(d)
    cond, args = groups.where(g, first=2)      # $1 is the not-trading grace, as in figures.compute (task #789)
    rows = [dict(r) for r in await conn.fetch(figures.ROWS_SQL.format(where=cond), trading.GRACE_DAYS, *args)]
    if not rows:
        return None
    rows.sort(key=lambda r: -(_n(r.get("market_cap")) or 0))
    syms = [r["symbol"] for r in rows]
    cls = {r["symbol"]: dict(r) for r in await conn.fetch(CLASS_SQL, syms)}
    got = {r["symbol"]: results_of(r["symbol"], r["q"]) for r in await conn.fetch(RESULTS_SQL, syms[:top])}
    results = [got[s] for s in syms[:top] if got.get(s)]
    left_out = [e["leave_out"] for e in measures.left_out(syms)]
    stamps = [r["updated_at"] for r in rows if r.get("updated_at")]
    industry = d.get("industry") or d.get("name") or ""
    return {"doc_id": d["doc_id"], "level": g["level"], "group": groups.key(g), "as_of": max(stamps).date().isoformat() if stamps else None,
            "measures": measures.of(industry), "aggregate": figures.group_of(rows), "split": split_of(rows, g, cls),
            "quarter_sums": quarter_sums(results, left_out), "results_top": results, "left_out": left_out}


def fingerprint(f: Dict[str, Any]) -> Dict[str, Any]:
    """The figures a report writes as plain words (not live marks): companies counted, each large company's latest quarter and its revenue and
    profit, the quarter's sums on both bases, and the split's counts."""
    qs = f.get("quarter_sums") or {}
    return {"companies": (f.get("aggregate") or {}).get("companies"),
            "latest": {r["symbol"]: [r["quarters"][-1], r["revenue"][-1], r["net_profit"][-1]] for r in f.get("results_top") or []},
            "sums": {"quarter": (qs.get("quarters") or [None])[-1], "companies": qs.get("companies"),
                     "revenue": (qs.get("revenue") or [None])[-1], "net_profit": (qs.get("net_profit") or [None])[-1],
                     "net_profit_continuing": (qs.get("net_profit_continuing") or [None])[-1]},
            "split": (f.get("split") or {}).get("rows")}


def digest(fp: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(fp, sort_keys=True, default=str).encode()).hexdigest()


def _off(a: Optional[float], b: Optional[float]) -> bool:
    if a is None or b is None:
        return a != b
    return abs(a - b) > MATERIAL * max(abs(a), abs(b), 1.0)


def companies(n: Any) -> str:
    """A count with its noun in the right number: "1 company", "3 companies" (#862, 26 Dec 2026: report 235's panel read "(1 companies)")."""
    return f"{n} company" if n == 1 else f"{n} companies"


_OLD_SUMS = re.compile(r"^(the quarter's sums: .*?) \((\d+) companies\) -> (.*?) \((\d+)\)$")


def tidy(line: str) -> str:
    """A moved line the night stored before companies() existed, as moved() writes it now: "Sep 2026 (1 companies) -> Sep 2026 (3)" reads
    "Sep 2026 (1 company) -> Sep 2026 (3 companies)". Any other line is returned as it was."""
    m = _OLD_SUMS.match(line or "")
    if not m:
        return line
    return f"{m.group(1)} ({companies(int(m.group(2)))}) -> {m.group(3)} ({companies(int(m.group(4)))})"


def moved(old: Optional[Dict[str, Any]], new: Dict[str, Any]) -> List[str]:
    """What moved between the fingerprint kept and tonight's, in plain words; [] when nothing a report writes in words changed."""
    if not old:
        return []
    out = []
    if old.get("companies") != new.get("companies"):
        out.append(f"companies counted: {old.get('companies')} -> {new.get('companies')}")
    ol, nl = old.get("latest") or {}, new.get("latest") or {}
    newq = sorted(s for s in nl if s in ol and nl[s][0] != ol[s][0])
    if newq:
        out.append(f"a new quarter for {len(newq)} of the largest companies ({', '.join(newq[:6])}{' …' if len(newq) > 6 else ''})")
    rev = sorted(s for s in nl if s in ol and nl[s][0] == ol[s][0] and (_off(nl[s][1], ol[s][1]) or _off(nl[s][2], ol[s][2])))
    if rev:
        out.append(f"results restated for {len(rev)} ({', '.join(rev[:6])}{' …' if len(rev) > 6 else ''})")
    os_, ns = old.get("sums") or {}, new.get("sums") or {}
    if os_.get("quarter") != ns.get("quarter") or os_.get("companies") != ns.get("companies") or any(
            _off(os_.get(k), ns.get(k)) for k in ("revenue", "net_profit", "net_profit_continuing")):
        out.append(f"the quarter's sums: {os_.get('quarter')} ({companies(os_.get('companies'))}) -> {ns.get('quarter')} ({companies(ns.get('companies'))})")
    if (old.get("split") or {}) != (new.get("split") or {}):
        out.append("the split by the next level down")
    return out


BUDGET_S = 240              # the share of the learn-docs job's 10 minutes this step may use; the docs left wait for the next night


def full_report_docs() -> List[Dict[str, Any]]:
    """The docs whose facts the night works out: family A with a Full report (the deep reports)."""
    return [d for d in tree.doc_list() if d.get("family") == "A" and d.get("full_report")]


async def has_work(store: Any) -> Optional[bool]:
    """The learn-facts probe (A14, 21 Dec 2026): a deep report whose facts were never worked out, or were worked out before the docs' last nightly
    write (learn-docs' last success). None when it cannot be read (the supervisor then keeps its last answer)."""
    try:
        ids = [d["doc_id"] for d in full_report_docs()]
        if not ids:
            return False
        async with store.pool.acquire() as conn:
            since = await conn.fetchval("SELECT last_success_at FROM job_state WHERE job = 'learn-docs'")
            made = {r["doc_id"]: r["made_at"] for r in await conn.fetch("SELECT doc_id, made_at FROM doc_facts WHERE doc_id = ANY($1::text[])", ids)}
        return any(i not in made or (since is not None and made[i] < since) for i in ids)
    except Exception:
        log.exception("learn-facts probe")
        return None


async def run(pool, docs: Optional[List[Dict[str, Any]]] = None, budget_s: float = BUDGET_S) -> Dict[str, Any]:
    """Every doc with a Full report: its facts worked out and kept, flagged when its written figures moved. The docs worked out longest ago go
    first, and the step stops at its time budget, so a slow night never holds the job: the rest go first the next night. Never raises."""
    started, counts = time.monotonic(), {"docs": 0, "built": 0, "moved": 0, "errors": 0, "left": 0}
    docs = docs if docs is not None else full_report_docs()
    try:
        async with pool.acquire() as conn:
            made = {r["doc_id"]: r["made_at"] for r in await conn.fetch("SELECT doc_id, made_at FROM doc_facts")}
        docs = sorted(docs, key=lambda d: (d["doc_id"] in made, made.get(d["doc_id"]) or 0, d["doc_id"]))
    except Exception:
        log.exception("nightly facts: the order not read; the tree's order is used")
    for d in docs:
        if time.monotonic() - started > budget_s:
            counts["left"] = len(docs) - counts["docs"]
            break
        counts["docs"] += 1
        try:
            async with pool.acquire() as conn:
                f = await build(conn, d)
                if not f:
                    continue
                fp = fingerprint(f)
                old = await conn.fetchrow("SELECT fingerprint, moved FROM doc_facts WHERE doc_id = $1", d["doc_id"])
                prev = jsonx.loads(old["fingerprint"]) if old and isinstance(old["fingerprint"], (str, bytes)) else (old["fingerprint"] if old else None)
                what = moved(prev, fp)
                await conn.execute(
                    """INSERT INTO doc_facts (doc_id, level, grp, as_of, facts, fingerprint, digest, moved, moved_at, made_at)
                       VALUES ($1, $2, $3, $4::date, $5::jsonb, $6::jsonb, $7, $8::jsonb, CASE WHEN $9 THEN now() END, now())
                       ON CONFLICT (doc_id) DO UPDATE SET level = EXCLUDED.level, grp = EXCLUDED.grp, as_of = EXCLUDED.as_of, facts = EXCLUDED.facts,
                           fingerprint = EXCLUDED.fingerprint, digest = EXCLUDED.digest,
                           moved = CASE WHEN $9 THEN EXCLUDED.moved ELSE doc_facts.moved END,
                           moved_at = CASE WHEN $9 THEN now() ELSE doc_facts.moved_at END, made_at = now()""",
                    d["doc_id"], f["level"], f["group"], date.fromisoformat(f["as_of"]) if f.get("as_of") else None, jsonx.dumps(f).decode(), jsonx.dumps(fp).decode(), digest(fp),
                    jsonx.dumps(what).decode(), bool(what))
                counts["built"] += 1
                counts["moved"] += bool(what)
        except Exception:
            counts["errors"] += 1
            log.exception("nightly facts: %s not worked out; its row stays", d.get("doc_id"))
    counts["seconds"] = round(time.monotonic() - started, 1)
    return counts

