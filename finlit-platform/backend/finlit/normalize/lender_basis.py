"""A lender's operating profit after interest, on reports stored before #1845 (22 Dec 2026, for #899, the coordinator: at 30-100 rebuilds an hour
about 571 lenders take days, so members would see 70-97% "operating margins" at launch).

#1845 (task #789) changed one line of statements._operating_profit: an NBFC's (a lender other than a bank) interest cost is the cost of its
business, so its operating profit is struck after it. Old: revenue - (expenses - finance costs - depreciation); new, for a lender row:
revenue - (expenses - depreciation) = old - finance costs. A stored report built before it (its summary's meta.lenderOp below
snapshot.LENDER_OP, iqInputs.lender true) is restated when it is served, from its own stored lines, until the nightly rebuild replaces it:

  * financials: each period whose stored operating profit is exactly the old formula (within TOL: the figures are 2-decimal crore) gets
    operating profit - finance costs. A bank's period never matches (its operating profit came from income - expenditure excluding provisions,
    unchanged by #1845), nor does a period already on the new basis, so neither is touched;
  * ratios: the provider's operating margin (before interest for an NBFC) is not shown for a lender, as a rebuilt report does
    (snapshot.NOT_FOR_LENDERS), and FinLit's own (opm, operating profit over total income for a lender) is worked out again;
  * summary: its key figures without the provider's operating margin; the screener's figures follow (screener.compute applies
    restate_sections to its inputs).

The stored rows and their Redis copies stay exactly as they are; each restated table says so ("lenderBasis"), and the etag changes only when
something did. The score inputs (iqInputs) and FinLit Prism keep their stored figures until the rebuild."""
from __future__ import annotations

import copy
import hashlib
import logging
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.lender_basis")

TOL = 0.02                 # 2-decimal crore figures: the old formula holds to within a rounding step or two
LENDER_OP = 1              # snapshot.LENDER_OP (kept equal by a test; snapshot imports this package, so it is not imported here)
NOTE = ("Operating profit restated after interest (a lender's interest cost is the cost of its business) from the stored figures; "
        "the full rebuild of this report follows.")
RATIO_NOTE = ("A lender's operating margin is FinLit's own, after interest (operating profit over total income); the data provider's figure, "
              "before interest, is not shown. Restated from the stored figures until this report is rebuilt.")
SEEN_MAX = 4096
_SEEN: "OrderedDict[tuple, Optional[Tuple[bytes, str]]]" = OrderedDict()


LENDER_RULE = 2            # snapshot.LENDER_RULE (kept equal by a test)


def _int(v: Any) -> int:
    try:
        return int(v or 0)
    except (TypeError, ValueError):
        return 0


def by_kind(summary: Any) -> bool:
    """22 Dec 2026 (for #899, IRFC): a stored summary of a company the provider files as a lender kind (statements.LENDER_SECTORS) that was not
    flagged a lender and was built before the lender-by-kind rule (meta.lenderRule). Whether its interest share qualifies is read from its
    financials (kind_ok). Pure: tested."""
    from .statements import LENDER_SECTORS
    if not isinstance(summary, dict):
        return False
    sector = str(((summary.get("profile") or {}).get("sector")) or "").strip()
    return (sector in LENDER_SECTORS and not (summary.get("iqInputs") or {}).get("lender")
            and _int((summary.get("meta") or {}).get("lenderRule")) < LENDER_RULE)


def stale(summary: Any) -> bool:
    """A stored summary of a lender built before #1845, or of a lender by its kind built before its rule (by_kind). Pure: tested."""
    if not isinstance(summary, dict):
        return False
    lender = (summary.get("iqInputs") or {}).get("lender")
    return (bool(lender) and _int((summary.get("meta") or {}).get("lenderOp")) < LENDER_OP) or by_kind(summary)


def kind_ok(financials: Any) -> bool:
    """The stored financials of a lender by its kind: finance costs at least statements.FINANCIER_SHARE of expenses in one of its two latest
    yearly or quarterly periods, as statements.financier asks of the provider's rows. Pure: tested."""
    from .statements import FINANCIER_SHARE
    for part in ("quarterly", "yearly"):
        rows = (((financials or {}).get(part) or {}).get("pl") or {}).get("rows") or {}
        for f, e in list(zip(rows.get("finance_costs") or [], rows.get("expenses") or []))[-2:]:
            f, e = _n(f), _n(e)
            if f and e and e > 0 and f / e >= FINANCIER_SHARE:
                return True
    return False


def needs(summary: Any, financials: Any) -> bool:
    """Whether a company's stored report is restated: stale, and for a lender by its kind, its interest share qualifies."""
    if not stale(summary):
        return False
    return bool((summary.get("iqInputs") or {}).get("lender")) or kind_ok(financials)


def _n(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def restate_table(table: Any) -> Tuple[Any, List[str]]:
    """(table, the periods restated). A new dict when anything changed; the same object otherwise. Pure: tested."""
    if not isinstance(table, dict) or not isinstance(table.get("rows"), dict):
        return table, []
    rows = table["rows"]
    op, fin, rev, exp, dep = (rows.get(k) or [] for k in ("operating_profit", "finance_costs", "revenue", "expenses", "depreciation"))
    periods = table.get("periods") or []
    new_op, done = list(op), []
    for i, o in enumerate(op):
        o, f, r, e = _n(o), _n(fin[i] if i < len(fin) else None), _n(rev[i] if i < len(rev) else None), _n(exp[i] if i < len(exp) else None)
        d = _n(dep[i] if i < len(dep) else None) or 0.0
        if o is None or not f or r is None or e is None:
            continue
        if abs(o - (r - (e - f - d))) <= TOL:        # exactly the old formula: interest was added back
            new_op[i] = round(o - f, 2)
            done.append(periods[i] if i < len(periods) else str(i))
    if not done:
        return table, []
    out = {**table, "rows": {**rows, "operating_profit": new_op}, "lenderBasis": {"restated": done, "note": NOTE}}
    return out, done


def restate_financials(body: Any) -> Tuple[Any, bool]:
    if not isinstance(body, dict):
        return body, False
    changed, out = False, body
    for part in ("yearly", "quarterly"):
        block = out.get(part)
        if isinstance(block, dict) and isinstance(block.get("pl"), dict):
            t, done = restate_table(block["pl"])
            if done:
                out = {**out, part: {**block, "pl": t}}
                changed = True
    return out, changed


def _opm(financials: Any) -> Optional[float]:
    """FinLit's own operating margin of the latest year, as analytics.derived does for a lender (over total income when it is stated)."""
    pl = ((financials or {}).get("yearly") or {}).get("pl") or {}
    rows = pl.get("rows") or {}
    base = rows.get("total_income") if rows.get("total_income") else rows.get("revenue")
    for num, den in reversed(list(zip(rows.get("operating_profit") or [], base or []))):
        num, den = _n(num), _n(den)
        if num is not None and den:
            return None if den < 0 else round(num / den * 100, 2)
    return None


def restate_ratios(body: Any, financials: Any) -> Tuple[Any, bool]:
    """The provider's operating margin taken out (latest and history), FinLit's own worked out from the restated financials."""
    if not isinstance(body, dict):
        return body, False
    out = copy.deepcopy(body)
    changed = False
    latest = out.get("latest")
    if isinstance(latest, dict):
        if latest.pop("operating_margin", None) is not None:
            changed = True
        opm = _opm(financials)
        if isinstance(latest.get("opm"), dict) and opm is not None and latest["opm"].get("value") != opm:
            latest["opm"] = {**latest["opm"], "value": opm, "rule": "lender-restated"}
            changed = True
    for key in ("history", "historyQuarterly"):
        h = out.get(key)
        if isinstance(h, dict) and isinstance(h.get("rows"), dict) and h["rows"].pop("operating_margin", None) is not None:
            changed = True
    if changed:
        out.setdefault("notes", []).append(RATIO_NOTE)
        out["lenderBasis"] = {"restated": True}
    return (out, True) if changed else (body, False)


def restate_summary(body: Any, financials: Any = None) -> Tuple[Any, bool]:
    """The summary's key figures without the provider's operating margin (before interest for an NBFC), as a rebuilt report shows them. Its score
    inputs (iqInputs) are left as stored: the score follows the rebuild."""
    if not isinstance(body, dict) or not stale(body) or not isinstance(body.get("keyMetrics"), list):
        return body, False
    kept = [m for m in body["keyMetrics"] if not (isinstance(m, dict) and m.get("key") == "operating_margin")]
    if len(kept) == len(body["keyMetrics"]):
        return body, False
    return {**body, "keyMetrics": kept, "lenderBasis": {"restated": True}}, True


def restate_sections(sections: Dict[str, Any]) -> Dict[str, Any]:
    """Parsed sections of one company (screener.compute's input): restated when its summary says it is a lender built before #1845."""
    summary = sections.get("summary")
    if not needs(summary, sections.get("financials")):
        return sections
    out = dict(sections)
    fin, _ = restate_financials(sections.get("financials"))
    out["financials"] = fin
    if "ratios" in sections:
        out["ratios"] = restate_ratios(sections["ratios"], fin)[0]
    out["summary"] = restate_summary(summary, fin)[0]
    return out


def restate_body(section: str, body: bytes, etag: str, summary: Any, financials: Any = None) -> Tuple[bytes, str]:
    """A served section's bytes restated (financials, ratios or summary) when the company's summary is stale; its etag gains "-l" and a short
    digest only when something changed. Each stored version is looked at once per process (remembered by its etag and the summary's)."""
    from .. import jsonx
    if section not in ("financials", "ratios", "summary") or not stale(summary):
        return body, etag
    if by_kind(summary) and not (summary.get("iqInputs") or {}).get("lender"):
        try:
            fin_for = jsonx.loads(body) if section == "financials" else financials
        except Exception:
            return body, etag
        if not kind_ok(fin_for):
            return body, etag
    key = (section, etag, (summary.get("meta") or {}).get("generatedAt"))
    if key in _SEEN:
        _SEEN.move_to_end(key)
        hit = _SEEN[key]
        return hit if hit is not None else (body, etag)
    result = None
    try:
        parsed = jsonx.loads(body)
        if section == "financials":
            new, changed = restate_financials(parsed)
        elif section == "ratios":
            new, changed = restate_ratios(parsed, restate_financials(financials)[0])
        else:
            new, changed = restate_summary(parsed, restate_financials(financials)[0])
        if changed:
            fresh = jsonx.dumps(new)
            tag = hashlib.sha1(fresh).hexdigest()[:8]  # nosec B324 - cache validator, not security
            result = (fresh, (etag[:-1] + f'-l{tag}"') if etag.endswith('"') else f"{etag}-l{tag}")
    except Exception:   # never fail a read over this; the stored bytes are served as before
        log.exception("lender restatement skipped for a stored %s section", section)
        return body, etag
    _SEEN[key] = result
    if len(_SEEN) > SEEN_MAX:
        _SEEN.popitem(last=False)
    return result if result is not None else (body, etag)
