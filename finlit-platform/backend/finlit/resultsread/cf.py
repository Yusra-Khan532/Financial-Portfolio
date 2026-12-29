"""Task #923 step 5: the cash flow statement of a results filing (half year and year), read by rules, no model
(docs/finlit-ai/RESULTS-READER.md, "Cash flow").

The same contract as the P&L and balance sheet readers: one table per basis, each column {periodEnd, kind, ties, row} with FinEdge's field
names in rupees, every figure kept only when a total bears it out. The ties:

- **the grand ties**: operating + investing + financing = the net change in cash; the net change + the effect of exchange rates (and any other
  line printed between, such as cash of a subsidiary acquired) + cash at the beginning = cash at the end. The three section totals and the
  net change are kept only when both hold;
- **the section ties**: the lines of a section, with the lines the PDF printed without a label, add up to the section's total (subtotals
  printed without the word total are recognised by arithmetic, as in the balance sheet). A named line inside a section (purchase of property,
  plant and equipment; dividends paid) is kept only when its section ties and the section's total is kept.

Capital expenditure is stored as the filing names it: purchase of property, plant and equipment alone as purchaseOfPPEClassifiedAsInvesting;
a line that also covers intangible assets as purchaseOfFixed&IntangibleAssets (normalize/statements._capex reads either). The definitions
travel with each table.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..kpireg import bank_results as BR
from . import bs as BS
from . import pl as PL

READER = "results-cf-1"

_TITLE = re.compile(r"cash\s*flows?\s+statement|statement\s+of\s+cash\s*flows?", re.I)
_SECTION = (("operating", re.compile(r"operating\s+activities", re.I)), ("investing", re.compile(r"investing\s+activities", re.I)),
            ("financing", re.compile(r"financing\s+activities", re.I)))
_NET = re.compile(r"^net\s+cash\b|^net\s+cash\s+(?:flows?\s+)?(?:from|generated|used|\(used)", re.I)
_CHANGE = re.compile(r"^net\s+(?:increase|decrease|\(decrease\)|\(increase\)|change)\b.*\bcash|^increase\s*/\s*\(?decrease\)?\s+in\s+cash", re.I)
_OPENING = re.compile(r"(?:ca[as]h\s+(?:and|&)\s+ca[as]h\s+equivalents).{0,40}\b(?:beginning|opening|start)\b|"
                      r"\bopening\s+(?:balance\s+of\s+)?cash", re.I)
_CLOSING = re.compile(r"(?:ca[as]h\s+(?:and|&)\s+ca[as]h\s+equivalents).{0,40}\b(?:end|closing)\b|"
                      r"\bclosing\s+(?:balance\s+of\s+)?cash", re.I)
_LINES = {
    "investing": (("purchaseOfFixed&IntangibleAssets", re.compile(r"^(?:payments?\s+for\s+|purchases?\s+of\s+|acquisition\s+of\s+)"
                                                                  r"(?:property,?\s+plant\s+and\s+equipment|fixed\s+assets).*intangible", re.I)),
                  ("purchaseOfPPEClassifiedAsInvesting", re.compile(r"^(?:payments?\s+for\s+|purchases?\s+of\s+|acquisition\s+of\s+)"
                                                                    r"(?:property,?\s+plant\s+and\s+equipment|fixed\s+assets)"
                                                                    r"(?:\s*\(including[^)]*\))?$", re.I))),
    "financing": (("dividendsPaidClassifiedAsFinancing", re.compile(r"^dividends?\s+paid(?:\s+to\s+(?:the\s+)?(?:owners|shareholders|equity"
                                                                     r"\s+shareholders)(?:\s+of\s+the\s+(?:company|parent))?)?(?:\s*\(net\s+of[^)]*\))?$", re.I)),),
}
DEFINITIONS = {
    "capex": "the filing's purchase of property, plant and equipment (with intangible assets where the filing prints them in one line)",
    "dividendsPaid": "dividends paid to the company's own shareholders, as the filing prints them",
}

Fig = Tuple[Optional[float], int]


def _clean(label: str) -> str:
    low = PL.clean_label(label)
    low = re.sub(r"^\(?[a-h]\)\s*", "", low)
    return re.sub(r"\s+", " ", low).strip(" :-")


def columns(text: str) -> List[date]:
    """The columns' dates: the first two dates printed before the operating activities heading, newest first. Pure."""
    head = re.split(r"(?i)operating\s+activities", text or "", maxsplit=1)[0]
    out: List[date] = []
    for _, d in BR.header_dates(head):
        if d not in out:
            out.append(d)
    return out[:2] if len(out) >= 2 and out[0] > out[1] else []


def _kind(end: date, text: str) -> str:
    if end.month == 3:
        return "FY"
    if end.month == 9 and re.search(r"(?i)six\s+mont\w+|half[\s-]*year", text[:2500]):
        return "H1"
    return "PERIOD"


def read_page(text: str) -> Optional[Dict[str, Any]]:
    """One cash flow page, or None when it is not one this reader can read (no title, not two dated columns, no unit). Pure."""
    text = PL._norm(text or "")
    if not _TITLE.search(text[:2500]) or not re.search(r"(?i)operating\s+activities", text):
        return None
    cols = columns(text)
    unit = PL.unit_of(text)
    if len(cols) != 2 or not unit:
        return None
    section: Optional[str] = None
    lines: Dict[str, List[Tuple[str, List[Fig]]]] = {s: [] for s, _ in _SECTION}
    totals: Dict[str, List[Fig]] = {}
    grand: Dict[str, List[Fig]] = {}
    between: List[List[Fig]] = []
    for raw in text.splitlines():
        raw = re.sub(r"(?<=\s)\.(?=\s|$)", "-", raw)        # a scan's nil printed as a lone dot ("(27.50) ."), as "-"
        lab, fs = PL.split_row(PL._mend_decimals(re.sub(r"[ \t]+", " ", raw).strip()))
        if len(fs) == 3 and re.fullmatch(r"-+", fs[-1]) and re.search(r"\s-+\s*$", raw):
            fs = fs[:2]          # a scan's rule mark after the two columns, not a third figure: the ties below still have to hold
        low = _clean(lab)
        vals = [PL.value_of(f) for f in fs] if len(fs) == 2 else None
        heading = next((s for s, pat in _SECTION if pat.search(low)), None) if low else None
        if vals is None:
            if heading and not _NET.search(low):
                section = heading
            continue
        if heading and _NET.search(low) and heading not in totals:
            totals[heading] = vals
            section = None
            continue
        if _CHANGE.search(low) and "change" not in grand:
            grand["change"] = vals
            continue
        if _OPENING.search(low):
            grand["opening"] = vals
            continue
        if _CLOSING.search(low):
            grand["closing"] = vals
            continue
        if section:
            lines[section].append((lab, vals))
        elif "change" in grand and "closing" not in grand:
            between.append(vals)        # exchange rate effect, cash of a subsidiary acquired: printed between the change and closing cash
    if not totals:
        return None
    return _tie(cols, unit, lines, totals, grand, between, text)


def _close(total: Fig, parts: Sequence[Fig], nil_is_zero: bool = False) -> bool:
    """Whether the parts add up to the total. A section's lines may print "-" for nil (nil_is_zero); a grand tie may not. Pure."""
    if total[0] is None or (not nil_is_zero and any(v is None for v, _ in parts)):
        return False
    return abs(sum(v or 0.0 for v, _ in parts) - total[0]) <= PL._tol([d for _, d in parts] + [total[1]], len(parts) + 1)


def _tie(cols: List[date], unit: Tuple[float, str], lines: Dict[str, list], totals: Dict[str, list], grand: Dict[str, list],
         between: list, text: str) -> Dict[str, Any]:
    mult = unit[0]
    out: Dict[str, Any] = {"reader": READER, "basis": PL._basis(text[:2500], text), "unit": unit[1], "columns": [], "dropped": [],
                           "counts": {"kept": 0, "dropped": 0}, "definitions": dict(DEFINITIONS)}
    field_of = {"operating": "cashFlowsFromOperatingActivities", "investing": "cashFlowsFromInvestingActivities",
                "financing": "cashFlowsFromFinancingActivities"}
    for i, end in enumerate(cols):
        ties: Dict[str, bool] = {}
        row: Dict[str, float] = {}
        have = all(s in totals for s in field_of)
        if have and "change" in grand:
            ties["sections_to_change"] = _close(grand["change"][i], [totals[s][i] for s in field_of])
        if "change" in grand and "opening" in grand and "closing" in grand:
            ties["change_to_closing"] = _close(grand["closing"][i], [grand["change"][i], grand["opening"][i]] + [b[i] for b in between])
        grand_ok = bool(ties.get("sections_to_change")) and bool(ties.get("change_to_closing"))
        for s, field in field_of.items():
            rows = lines[s]
            if s in totals and rows:
                vals = [r[1] for r in rows]
                ties[s] = any(_close(totals[s][i], [v[i] for v in cand], nil_is_zero=True) for cand in (vals, BS._without_running_subtotals(vals, i)))
            if s not in totals or totals[s][i][0] is None:
                continue
            if grand_ok:
                row[field] = round(totals[s][i][0] * mult, 2)
                out["counts"]["kept"] += 1
            else:
                out["dropped"].append({"column": end.isoformat(), "field": field, "value": totals[s][i][0],
                                       "reason": "no total of the filing bears it out"})
                out["counts"]["dropped"] += 1
            for name, pat in _LINES.get(s, ()):
                hit = [r for r in rows if pat.search(_clean(r[0]))]
                if len(hit) != 1 or hit[0][1][i][0] is None:
                    continue
                if grand_ok and ties.get(s):
                    row[name] = round(hit[0][1][i][0] * mult, 2)
                    out["counts"]["kept"] += 1
                else:
                    out["dropped"].append({"column": end.isoformat(), "field": name, "label": hit[0][0], "value": hit[0][1][i][0],
                                           "reason": f"does not tie ({s})" if grand_ok else "no total of the filing bears it out"})
                    out["counts"]["dropped"] += 1
        if grand_ok and grand["change"][i][0] is not None:
            row["netCashFlow"] = round(grand["change"][i][0] * mult, 2)
            out["counts"]["kept"] += 1
        out["columns"].append({"periodEnd": end.isoformat(), "kind": _kind(end, text), "ties": ties, "row": row})
    return out


def read(pages: Sequence[Any]) -> List[Dict[str, Any]]:
    """Every cash flow statement in a filing's pages, the first of each basis, with its page number. A statement that runs onto the next
    page is read with that page joined. Pure."""
    out: List[Dict[str, Any]] = []
    seen = set()
    texts = [PL.page_text(p) for p in pages]
    for i, text in enumerate(texts):
        tab = read_page(text)
        if tab and not all(c["ties"].get("change_to_closing") for c in tab["columns"]) and i + 1 < len(texts):
            joined = read_page(text + "\n" + texts[i + 1])
            if joined and sum(bool(c["ties"].get("change_to_closing")) for c in joined["columns"]) > \
                    sum(bool(c["ties"].get("change_to_closing")) for c in tab["columns"]):
                tab = joined
        if not tab or tab["basis"] in seen:
            continue
        seen.add(tab["basis"])
        tab["page"] = i + 1
        out.append(tab)
    return out
