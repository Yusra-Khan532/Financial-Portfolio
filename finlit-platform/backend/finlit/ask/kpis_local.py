"""Industry KPIs without an outside model (FinLit AI plan F3; the owner, 18 Dec 2026: FinLit must not depend on outside AI). Task #763's reader
(ask/kpis.py) asks Claude Haiku to copy the operating figures of a results filing, presentation or transcript (39 measures for banks, cement, IT,
pharma and autos, plus cash flow, capex and net debt); this finds the same figures by rules, from the document's own lines:

  - each measure has the words it is printed under (WORDS: "Gross NPA", "GNPA"; "CASA ratio"; "EBITDA per tonne", "EBITDA/t"; "constant
    currency"; "headcount", "total employees" ...);
  - on every line (PDF lines joined where a sentence only wrapped; each table row its own line: articles_local.unwrap) the first figure after
    the measure's words is the value, with the unit printed right after it, else the page's own unit note ("(₹ crore)", "Rs. Cr", "in %");
  - the period is the one the line names, else the document's own quarter (the quarter before it was filed, or the one its title names);
  - every value then goes through kpis.check(), the same check the model's values pass: the quote (the line) on its page, the figure printed
    there, the unit one the measure takes, the period named and before the filing.
Recall is lower than the model's (a figure printed in a chart or split across a table's cells is missed); that is measured, not guessed: each
document read both ways is compared value by value (the model's measures and periods the rules also found, and how many of those agree within
0.5%), in doc_kpis_local (migration 289), so the switch to local mode (plan F2) is decided on the numbers."""

from __future__ import annotations

import json
import re
import time
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import kpis as K
from .articles_local import FIG, market_hours, unwrap

RULES = "kpis-local-1"
MARKET_LIMIT = 40
AGREE = 0.005                       # two values agree when within 0.5% of each other

_R = lambda p: re.compile(p, re.I)  # noqa: E731
WORDS: Dict[str, re.Pattern] = {
    "deposits": _R(r"\btotal deposits\b|\bdeposits\b"), "advances": _R(r"\b(?:gross|net) advances\b|\badvances\b|\bloan book\b"),
    "casa": _R(r"\bcasa(?: ratio)?\b"), "gnpa": _R(r"\bgross npa\b|\bgnpa\b"), "nnpa": _R(r"\bnet npa\b|\bnnpa\b"),
    "nim": _R(r"\bnet interest margin\b|\bnim\b"), "pcr": _R(r"\bprovision coverage(?: ratio)?\b|\bpcr\b"),
    "credit_cost": _R(r"\bcredit cost\b"), "car": _R(r"\bcapital adequacy(?: ratio)?\b|\bcrar\b|\bcar\b"),
    "volume": _R(r"\bsales volume\b|\bcement (?:sales )?volumes?\b|\bvolumes?\b"), "capacity": _R(r"\b(?:installed |grinding |cement )?capacity\b"),
    "ebitda_per_tonne": _R(r"\bebitda\s*(?:per tonne|/\s*t(?:onne)?\b|/mt\b)"), "realisation": _R(r"\brealis?z?ation\b"),
    "cc_growth": _R(r"\bconstant currency\b|\bcc (?:terms|growth)\b"), "deal_wins": _R(r"\btotal contract value\b|\btcv\b|\bdeal wins?\b"),
    "headcount": _R(r"\bheadcount\b|\btotal employees\b|\bemployee strength\b"), "attrition": _R(r"\battrition\b"),
    "utilisation": _R(r"\butili[sz]ation\b"), "geo_north_america": _R(r"\bnorth america\b|\bamericas\b"), "geo_europe": _R(r"\beurope\b"),
    "geo_india": _R(r"\bindia\b"), "us_revenue": _R(r"\b(?:us|north america) (?:revenue|sales|formulations)\b"),
    "india_revenue": _R(r"\bindia (?:revenue|sales|formulations|business)\b|\bdomestic formulations\b"),
    "rnd_spend": _R(r"\br\s*&\s*d (?:spend|expense|expenditure)\b|\bresearch and development\b"), "rnd_pct": _R(r"\br\s*&\s*d\b[^.]{0,30}%"),
    "anda_filed": _R(r"\bandas? filed\b"), "anda_pending": _R(r"\bandas? pending\b"),
    "vol_total": _R(r"\btotal (?:vehicles? )?(?:sales|volumes?)\b"), "vol_pv": _R(r"\bpassenger vehicles?\b|\bpv\b"),
    "vol_cv": _R(r"\bcommercial vehicles?\b|\bcv\b"), "vol_2w": _R(r"\btwo-?wheelers?\b|\b2w\b"), "vol_3w": _R(r"\bthree-?wheelers?\b|\b3w\b"),
    "vol_tractor": _R(r"\btractors?\b"), "vol_export": _R(r"\bexports?\b"), "asp": _R(r"\baverage (?:selling )?(?:price|realisation)\b|\basp\b"),
    "ev_share": _R(r"\bev (?:share|penetration)\b|\belectric vehicles?\b[^.]{0,20}%"),
    "cfo": _R(r"\b(?:net )?cash (?:generated )?from operati(?:ng|ons)(?: activities)?\b|\bcfo\b"),
    "capex": _R(r"\bcapex\b|\bcapital expenditure\b|\bpurchase of property, plant and equipment\b"),
    "net_debt": _R(r"\bnet debt\b|\bnet cash\b"),
}
UNIT_AFTER = re.compile(r"^\s*(%|per cent|percent|bps|basis points|(?:rs\.?|₹|inr)?\s*(?:lakh crore|crores?|cr\b|lakhs?|mn|million|bn|billion)"
                        r"|mtpa|million tonnes(?: per annum)?|mn t(?:onnes)?|mt\b|lakh tonnes|(?:rs\.?|₹|inr)\s*/\s*t(?:onne)?|per tonne|units|nos)", re.I)
PAGE_UNIT = re.compile(r"[\(\[]\s*(?:in\s+)?((?:rs\.?|₹|inr)\s*(?:crores?|cr|lakhs?|mn|million|bn|billion)|usd mn|us\$ mn)\.?\s*[\)\]]"
                       r"|\b(?:rs\.?|₹|inr)\s*(?:in\s+)?(crores?|cr)\b", re.I)
NUMBER = re.compile(r"[-−–]?\(?\d[\d,]*(?:\.\d+)?\)?")


def _unit_for(after: str, page_unit: Optional[str], std: str) -> str:
    m = UNIT_AFTER.match(after or "")
    if m:
        return m.group(1).strip()
    if std == "%" and "%" in (after or "")[:3]:
        return "%"
    return page_unit or ("" if std in ("count", "units") else "")


def read(kind: str, title: str, filed: Optional[date], industry: str, pages: Sequence[Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The values of one document by rules, through kpis.check(). Pure: tested."""
    from ..dochistory import period_label, period_of as doc_period
    fy, q = doc_period(kind if kind in ("Results filing", "Investor presentation", "Call transcript") else "Results filing", title or "", filed or date.today())
    default = period_label(fy, q) or ""
    cands: List[Dict[str, Any]] = []
    measures = K.measures_for(industry)
    for i, raw in enumerate(pages):
        page = str(raw or "")
        pu = PAGE_UNIT.search(page)
        page_unit = (pu.group(1) or pu.group(2)) if pu else None
        for line in unwrap(page).split("\n"):
            line = " ".join(line.split())
            if len(line) < 6:
                continue
            for m in measures:
                w = WORDS.get(m.key)
                hit = w.search(line) if w else None
                if not hit:
                    continue
                rest = line[hit.end():]
                n = NUMBER.search(rest)
                if not n or n.start() > 60:
                    continue
                val = n.group(0).strip("()").replace("−", "-").replace("–", "-")
                if re.fullmatch(r"(19|20)\d\d", val.replace(",", "")):
                    continue                     # a year, not a value
                unit = _unit_for(rest[n.end():], page_unit if m.unit in ("cr", "usd_mn") else None, m.unit)
                per = K.period_of(line)
                cands.append({"measure": m.key, "value": val, "unit": unit, "period": per[0] if per else default, "page": i + 1,
                              "quote": line[:300]})
    return K.check(cands, pages, industry, filed)


def compare(local: Sequence[Dict[str, Any]], model: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """The model's values (measure, period) the rules also found, and how many agree within AGREE. Pure: tested."""
    lv = {(r["measure"], r["period"]): float(r["valueStd"]) for r in local}
    mv = {(r["measure"], r["period"]): float(r["value_std"] if "value_std" in r else r["valueStd"]) for r in model}
    found = [k for k in mv if k in lv]
    agree = [k for k in found if abs(lv[k] - mv[k]) <= AGREE * max(abs(mv[k]), 1e-9)]
    pct = lambda a, b: round(100.0 * a / b, 1) if b else None  # noqa: E731
    return {"model": len(mv), "local": len(lv), "found": len(found), "agree": len(agree), "recallPct": pct(len(found), len(mv)),
            "agreePct": pct(len(agree), len(found)), "onlyLocal": len([k for k in lv if k not in mv])}


# ---------------------------------------------------------------------------------------------------- the job
TODO = ("SELECT d.link, d.symbol, d.kind, d.title, d.filed, d.pages, c.industry AS nse_industry FROM document_pages d "
        "JOIN company_classification c ON c.symbol = d.symbol LEFT JOIN doc_kpis_local l ON l.link = d.link "
        "WHERE d.kind = ANY($2::text[]) AND jsonb_array_length(d.pages) > 0 AND (l.link IS NULL OR l.rules IS DISTINCT FROM $1 "
        "OR (l.compare IS NULL AND EXISTS (SELECT 1 FROM doc_kpi_reads r WHERE r.link = d.link AND r.status = 'ok'))) "
        "ORDER BY d.filed DESC NULLS LAST, d.link LIMIT $3")


async def run(store: Any, max_minutes: float = 15.0, limit: int = 300) -> Dict[str, Any]:
    """`doc-kpis-local`: the newest documents of the five industries (and every company's statement measures) read by rules, compared with the
    model's values of the same document; database and regular expressions only. Resumable."""
    started = time.monotonic()
    if market_hours():
        limit = min(limit, MARKET_LIMIT)
    rep: Dict[str, Any] = {"read": 0, "values": 0, "compared": 0, "rules": RULES}
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(TODO, RULES, list(K.KINDS), limit)
    sums = {"recallPct": [0.0, 0], "agreePct": [0.0, 0]}
    for r in rows:
        if time.monotonic() - started > max_minutes * 60:
            rep["stopped"] = "time"
            break
        industry = K.INDUSTRY.get(r["nse_industry"] or "", "")
        pages = r["pages"] if isinstance(r["pages"], list) else json.loads(r["pages"] or "[]")
        vals, chk = read(r["kind"], r["title"] or "", r["filed"], industry, pages)
        async with store.pool.acquire() as conn:
            model = [dict(x) for x in await conn.fetch("SELECT measure, period, value_std FROM company_kpis WHERE link = $1 AND source = 'filing'", r["link"])]
            had = await conn.fetchval("SELECT status = 'ok' FROM doc_kpi_reads WHERE link = $1", r["link"])
            cmp_ = compare(vals, model) if had else None
            await conn.execute(
                "INSERT INTO doc_kpis_local (link, symbol, industry, kind, filed, vals, checks, rules, compare, made_at) "
                "VALUES ($1,$2,$3,$4,$5,$6::jsonb,$7::jsonb,$8,$9::jsonb, now()) ON CONFLICT (link) DO UPDATE SET vals = EXCLUDED.vals, "
                "checks = EXCLUDED.checks, rules = EXCLUDED.rules, compare = EXCLUDED.compare, industry = EXCLUDED.industry, made_at = now()",
                r["link"], r["symbol"], industry or None, r["kind"], r["filed"], json.dumps(vals, default=str), json.dumps(chk, default=str), RULES,
                json.dumps(cmp_) if cmp_ else None)
        rep["read"] += 1
        rep["values"] += len(vals)
        if cmp_:
            rep["compared"] += 1
            for k in sums:
                if cmp_.get(k) is not None:
                    sums[k][0] += cmp_[k]
                    sums[k][1] += 1
    rep["againstModel"] = {k: round(v[0] / v[1], 1) if v[1] else None for k, v in sums.items()}
    rep["seconds"] = round(time.monotonic() - started, 1)
    return rep


async def has_work(store: Any) -> Optional[bool]:
    try:
        async with store.pool.acquire() as conn:
            return bool(await conn.fetch(TODO, RULES, list(K.KINDS), 1))
    except Exception:
        return None
