"""#868's reading order made measurable (22 Dec 2026, the coordinator for the owner's depth rule "nothing should be missed"; B3, grader owner).
When FinLit holds what a question asks, its own industry report (a Learn doc, ask/ownreports.py) or filed KPI registry values for the company
(finlit/kpireg/service.py, filed cells only), an answer that uses neither loses points in the answer check's code checks, with the reason named
(applied by the check run, ask/check.py, to bankcheck.fixed()'s result for the bank, Iris and members' sets and to fixed_score()'s for the fixed set). The check reads the answer's own
text; it changes no answer.

  report_held(question, named)          the industry Learn doc FinLit holds for the question (the doc ownreports reads first), else None. Pure.
  holds(conn, question, symbol, today)  {"report": ..., "kpis": [the asked KPIs' filed values for the company, newest first, at most 3]}.
  unused(answer, held)                  the reasons, one per thing held and not used: the report not cited ("FinLit Learn", FinLit's report),
                                        or no filed value of the KPI (any of its last filed quarters) in the text. Pure.
  apply(fixed, answer, held)            a fixed checks' result (bankcheck.fixed or check.fixed_score) with 15 off per reason (at most two) and
                                        the reasons added to its notes; applied by the check run after either scorer. Pure.
Tested in tests/test_owncheck_868.py."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPORT_MARK = re.compile(r"\bFinLit Learn\b|\bLearn doc\b|\bFinLit(?:'s)? (?:own )?(?:industry |sector )?(?:report|Full report|Quick view)\b", re.I)


def report_held(question: str, named: Sequence[str] = ()) -> Optional[Tuple[str, str]]:
    """The industry Learn doc FinLit holds for the question, as (doc_id, name), else None. Pure over the packaged tree: tested."""
    from ..learn import tree
    from .ownreports import slugs_of, wants_report
    ind = wants_report(question, [s for s in named if s])
    return ind if ind and slugs_of(tree.by_slug()).get(ind[0]) else None


async def holds(conn: Any, question: str, symbol: Optional[str], today: Optional[date] = None) -> Dict[str, Any]:
    """What FinLit holds for the question: its industry report, and the company's filed values of the KPIs asked (none without a company)."""
    out: Dict[str, Any] = {"report": report_held(question, (symbol,) if symbol else ()), "kpis": []}
    if not symbol:
        return out
    from ..kpireg import registry as R
    from ..kpireg import service as KS
    from . import kpicards as KC
    if KC.ANY.search(KC.norm(question)) is None:
        return out
    c = await conn.fetchrow("SELECT industry, basic_industry FROM company_classification WHERE symbol = $1", symbol)
    ind = R.for_classification(c["industry"], c["basic_industry"]) if c else None
    if ind is None:
        return out
    asked = KC.kpis_asked(question, ind.kpi_ids)
    if not asked:
        return out
    row = (await KS.company_table(conn, symbol, today)).get("company") or {}
    names = {k.id: k.name for k in ind.kpis}
    for k in asked:
        cells = KC._filed(row, k)
        if cells:
            out["kpis"].append({"symbol": symbol, "kpi": k, "label": names.get(k, k), "values": [x["valueText"] for x in cells[:3]],
                                "quarter": cells[0]["quarter"]})
    return out


def _digits(value_text: str) -> str:
    return re.sub(r"[^0-9.]", "", value_text.replace(",", "")).strip(".")


def unused(answer: str, held: Optional[Dict[str, Any]]) -> List[str]:
    """The reasons an answer did not use what FinLit holds for its question (empty for no answer, or nothing held). Pure: tested."""
    t = answer or ""
    if not t.strip() or not held:
        return []
    out: List[str] = []
    rep = held.get("report")
    if rep and not REPORT_MARK.search(t):
        out.append(f"FinLit's own report on {rep[1]} was not used")
    plain = t.replace(",", "")
    for k in held.get("kpis") or []:
        nums = [d for d in (_digits(v) for v in k.get("values") or []) if d]
        if nums and not any(re.search(rf"(?<![\d.]){re.escape(d)}(?![\d])", plain) for d in nums):
            out.append(f"FinLit's filed {k['label']} for {k['symbol']} ({k['values'][0]}, {k['quarter']}) was not used")
    return out


def apply(fixed: Dict[str, Any], answer: str, held: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The fixed checks' result with 15 off per thing held and not used (at most two), the reasons in its notes. Pure: tested."""
    if not fixed or not (answer or "").strip() or fixed.get("refusalOk") is not None:
        return fixed
    missed = unused(answer, held)[:2]
    if not missed:
        return fixed
    return {**fixed, "score": max(0.0, round(float(fixed.get("score") or 0) - 15 * len(missed), 1)), "notes": list(fixed.get("notes") or []) + missed}
