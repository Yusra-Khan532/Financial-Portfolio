"""Task #923 step 5: the balance sheet of a results filing (the Statement of Assets and Liabilities SEBI's Reg 33 asks for at the half year
and the year), read by rules, no model (docs/finlit-ai/RESULTS-READER.md, "Balance sheet").

The same contract as the profit and loss reader (pl.py): one table per basis, each column {periodEnd, kind "BS", ties, row} with FinEdge's field
names in rupees, and every figure that no total bears out dropped with its reason. The ties:

- each group (non-current assets, current assets, equity, non-current liabilities, current liabilities) adds up to its printed total. A group
  total the PDF prints without a label (a line of figures alone closing the group) is named by its place only when the group's lines add up
  to it, the arithmetic fixing it as the coordinator's rule allows;
- non-current assets + current assets (+ any line printed between them and the total, such as assets held for sale) = total assets;
- total equity + non-current liabilities + current liabilities (+ any line printed between, such as a suspense account) = total equity and
  liabilities = total assets.

A line is kept only when its group ties; a group total only when its group ties and it enters a grand total that ties.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..kpireg import bank_results as BR
from . import pl as PL

READER = "results-bs-1"
KIND = "BS"

_TITLE = re.compile(r"statement\s+of\s+(?:standalone\s+|consolidated\s+)?assets\s+and\s+liabilities|balance\s+sheet", re.I)
_AS_AT = re.compile(r"as\s+at\b", re.I)

# group openers and closers, on the cleaned label
_OPEN = (("nca", re.compile(r"^non[\s-]*current\s+assets$")), ("ca", re.compile(r"^current\s+assets$")),
         ("eq", re.compile(r"^equity$")), ("ncl", re.compile(r"^non[\s-]*current\s+liabilities$")),
         ("cl", re.compile(r"^current\s+liabilities$")))
_CLOSE = {"nca": re.compile(r"^total\s+non[\s-]*current\s+assets$"), "ca": re.compile(r"^total\s+current\s+assets$"),
          "eq": re.compile(r"^total\s+equity$"), "ncl": re.compile(r"^total\s+non[\s-]*current\s+liabilities$"),
          "cl": re.compile(r"^total\s+current\s+liabilities$")}
_TOTAL_ASSETS = re.compile(r"^total\s+assets$")
_TOTAL_EL = re.compile(r"^total\s+equity\s+and\s+liabilities\b")
_TOTAL_LIAB = re.compile(r"^total\s+liabilities$")
_SUBTOTAL = re.compile(r"^(?:sub[\s-]*)?total\b")

# the lines FinLit stores, by group: (field, pattern on the cleaned label)
_LINES = {
    "nca": (("propertyPlantAndEquipment", re.compile(r"^property,?\s+plant\s+and\s+equipment$")),
            ("capitalWorkInProgress", re.compile(r"^capital\s+work[\s-]*in[\s-]*progress$")),
            ("noncurrentInvestments", re.compile(r"^(?:non[\s-]*current\s+)?investments$")),
            ("tradeReceivablesNoncurrent", re.compile(r"^trade\s+receivables$"))),
    "ca": (("inventories", re.compile(r"^inventories$")),
           ("currentInvestments", re.compile(r"^(?:current\s+)?investments$")),
           ("tradeReceivablesCurrent", re.compile(r"^trade\s+receivables$")),
           ("cashAndCashEquivalents", re.compile(r"^cash\s+and\s+cash\s+equivalents$"))),
    "eq": (("equityCapital", re.compile(r"^(?:equity\s+)?share\s+capital$")),
           ("reserves", re.compile(r"^other\s+equity$")),
           ("equityAttributableToOwnersOfParent", re.compile(r"(?:equity\s+)?attributable\s+to\s+(?:the\s+)?(?:owners|equity\s+holders|shareholders)")),
           ("nonControllingInterest", re.compile(r"^non[\s-]*controlling\s+interests?$"))),
    "ncl": (("borrowingsNoncurrent", re.compile(r"^borrowings$")),
            ("leaseLiabilitiesNoncurrent", re.compile(r"^lease\s+liabilit(?:y|ies)$"))),
    "cl": (("borrowingsCurrent", re.compile(r"^borrowings$")),
           ("leaseLiabilitiesCurrent", re.compile(r"^lease\s+liabilit(?:y|ies)$"))),
}

# What "borrowings" means in a row this reader stores, recorded with every table and shown wherever a series switches from the provider's
# figures to the filing's (the coordinator, 22 Dec 2026): a change that comes only from the definition must never read as a real fall.
DEFINITIONS = {
    "borrowings": "from 26 Dec 2026: the filing's borrowings; lease liabilities shown separately",
    "borrowingsInclLeases": "the filing's borrowings plus its lease liabilities, the basis the provider used",
}
_RESTATED = re.compile(r"comparative\s+(?:figures|periods?|information)\s+(?:have|has)\s+been\s+restated[^.]*\.", re.I)


def borrowings_incl_leases(row: Dict[str, float]) -> Optional[float]:
    """Borrowings with lease liabilities added, both as the filing prints them: the provider's basis, so a series of net debt or debt to
    equity keeps one basis across the periods before and after the switch. None when the filing gave neither. Pure."""
    parts = [row.get(k) for k in ("borrowingsCurrent", "borrowingsNoncurrent", "leaseLiabilitiesCurrent", "leaseLiabilitiesNoncurrent")]
    present = [v for v in parts if v is not None]
    return sum(present) if present else None


def restatement(text: str) -> Optional[str]:
    """The filing's own sentence saying its comparative figures were restated, or None. Pure."""
    m = _RESTATED.search(re.sub(r"\s+", " ", text or ""))
    return m.group(0).strip() if m else None
_TOTAL_FIELD = {"nca": "noncurrentAssets", "ca": "currentAssets", "eq": "totalEquity", "ncl": "noncurrentLiabilities", "cl": "currentLiabilities"}
_RECEIVABLE_PARTS = re.compile(r"^(?:billed|unbilled)$")


def _clean(label: str) -> str:
    low = PL.clean_label(label)
    low = re.sub(r"(?<=\w)\s+-\s+(?=\w)", " ", low.replace("–", "-"))       # "Total - Current Assets"
    return re.sub(r"\s+", " ", low).strip(" :-")


def as_at_dates(text: str) -> List[date]:
    """The columns' dates: every date printed after "as at" on the page, in order, each once. Pure."""
    out: List[date] = []
    for m in _AS_AT.finditer(text or ""):
        for _, d in BR.header_dates(text[m.end(): m.end() + 40])[:1]:
            if d not in out:
                out.append(d)
    return out


_HEADINGS = re.compile(r"^(?:particulars|assets|equity and liabilities|equity|liabilities|(?:non[\s-]*)?current (?:assets|liabilities)|"
                       r"financial (?:assets|liabilities))$")
_PARTED = re.compile(r"^trade (?:payables|receivables)$")          # a heading only when parts follow it
_PART = re.compile(r"^(?:\(?\d\)\s*|-\s*)?(?:billed|unbilled|total outstanding dues|dues of)")


def _heading(body: Sequence[str], i: int) -> bool:
    low = _clean(body[i])
    if _HEADINGS.match(low):
        return True
    return bool(_PARTED.match(low)) and i + 1 < len(body) and bool(_PART.match(_clean(body[i + 1])))
_LONE = re.compile(r"^\s*\(?-?[\d,]+(?:\.\d+)?\)?\s*$|^\s*-\s*$")


def _lone(line: str) -> bool:
    return bool(_LONE.match(PL._mend_decimals(line.strip()))) if line.strip() else False


def columnise(text: str) -> Optional[str]:
    """A balance sheet whose text layer gives the labels as one block and each column's figures as a later block of lone figures (Reliance,
    Sun Pharma), or the first column beside the labels and the second as a later block (Tata Consumer): the lines put back as "label figure
    figure", only when a block's length is exactly the number of lines that carry a figure. A wrong pairing cannot pass: every group still has
    to add up to its printed total. Pure."""
    lines = [ln.strip() for ln in (text or "").splitlines()]
    try:
        start = next(i for i, ln in enumerate(lines) if _clean(ln) == "assets")
        end = next(i for i, ln in enumerate(lines) if i > start and _TOTAL_EL.match(_clean(PL.split_row(ln)[0])))
    except StopIteration:
        return None
    body = [ln for ln in lines[start:end + 1] if ln]
    rest = lines[end + 1:]
    runs: List[List[str]] = []
    cur: List[str] = []
    for ln in rest:
        if _lone(ln):
            cur.append(ln.strip())
            continue
        if cur:
            runs.append(cur)
        cur = []
    if cur:
        runs.append(cur)
    inline = [PL.split_row(PL._mend_decimals(ln))[1] for ln in body]
    if all(not f for f in inline):                                   # labels alone: two blocks of figures
        slots = [i for i in range(len(body)) if not _heading(body, i)]
        blocks = [r for r in runs if len(r) == len(slots)]
        if len(blocks) != 2:
            return None
        out = list(body)
        for k, i in enumerate(slots):
            out[i] = f"{body[i]} {blocks[0][k]} {blocks[1][k]}"
        return "\n".join(lines[:start] + out)
    if all(len(f) <= 1 for f in inline):                             # the first column beside the labels, the second as a block
        slots = [i for i, f in enumerate(inline) if f]
        blocks = [r for r in runs if len(r) == len(slots)]
        if len(blocks) != 1:
            return None
        out = list(body)
        for k, i in enumerate(slots):
            out[i] = f"{body[i]} {blocks[0][k]}"
        return "\n".join(lines[:start] + out)
    return None


def _figs(line: str, n: int) -> Tuple[str, Optional[List[Tuple[Optional[float], int]]]]:
    lab, fs = PL.split_row(PL._mend_decimals(re.sub(r"[ \t]+", " ", line).strip()))
    if len(fs) != n:
        return lab, None
    return lab, [PL.value_of(f) for f in fs]


def read_page(text: str, _orig: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """One balance sheet page, or None when the page is not one this reader can read (no title, not exactly two dated columns, newest first,
    no unit). Pure."""
    text = PL._norm(text or "")
    if not _TITLE.search(text[:1500]) or not re.search(r"(?i)total\s+assets", text):
        return None
    whole = _orig or text            # the dates and the unit are read on the page as printed, before any columns are put back
    cols = as_at_dates(whole)
    if len(cols) != 2:
        head = next((ln for ln in whole.splitlines() if re.match(r"(?i)\s*particulars\b", ln) and len(BR.header_dates(ln)) == 2), "")
        cols = [d for _, d in BR.header_dates(head)] if head else cols
    if len(cols) != 2 or not cols[0] > cols[1]:
        return None
    unit = PL.unit_of(whole)
    n = 2
    group: Optional[str] = None
    lines: Dict[str, List[Tuple[str, str, List[Tuple[Optional[float], int]]]]] = {g: [] for g in _TOTAL_FIELD}
    totals: Dict[str, List[Tuple[Optional[float], int]]] = {}
    between_assets: List[List[Tuple[Optional[float], int]]] = []
    between_el: List[List[Tuple[Optional[float], int]]] = []
    unlabelled_total: Dict[str, bool] = {}
    grand: Dict[str, List[Tuple[Optional[float], int]]] = {}
    pending_receivable = None
    for raw in text.splitlines():
        lab, vals = _figs(raw, n)
        low = _clean(lab)
        opened = next((g for g, pat in _OPEN if pat.match(low)), None) if low else None
        if opened and vals is None:
            group = opened
            pending_receivable = None
            continue
        if vals is None:
            if low and group:
                pending_receivable = "trade receivables" if low == "trade receivables" else (pending_receivable if _RECEIVABLE_PARTS.match(low) else None)
            continue
        if _TOTAL_ASSETS.match(low):
            grand["assets"] = vals
            group = None
            continue
        if _TOTAL_EL.match(low):
            grand["el"] = vals
            group = None
            continue
        if _TOTAL_LIAB.match(low):
            grand["liabilities"] = vals
            continue
        closing = next((g for g, pat in _CLOSE.items() if pat.match(low)), None)
        if closing:
            totals[closing] = vals
            group = None
            continue
        if not low and group and lines[group]:
            # a line of figures alone closing the group: its total, named by its place, kept only if the group adds up to it (below)
            totals[group] = vals
            unlabelled_total[group] = True
            group = None
            continue
        if group is None:
            if "ca" in totals and "assets" not in grand:
                between_assets.append(vals)
            elif "cl" in totals and "el" not in grand:
                between_el.append(vals)
            continue
        field = next((f for f, pat in _LINES.get(group, ()) if pat.search(low)), None)
        if field is None and pending_receivable and _RECEIVABLE_PARTS.match(low):
            field = "tradeReceivablesCurrent" if group == "ca" else "tradeReceivablesNoncurrent"
        lines[group].append((field or "", lab, vals))
    if ("assets" not in grand or not any(lines.values())) and _orig is None:
        again = columnise(text)
        return read_page(again, _orig=text) if again else None
    if "assets" not in grand or not unit:
        return None
    return _tie(cols, unit, lines, totals, unlabelled_total, between_assets, between_el, grand, whole)


def _sum(rows: Sequence[List[Tuple[Optional[float], int]]], i: int) -> Tuple[float, List[int]]:
    vals = [r[i] for r in rows]
    return sum(v for v, _ in vals if v is not None), [d for _, d in vals]


def _without_running_subtotals(rows: Sequence[List[Tuple[Optional[float], int]]], i: int) -> List[List[Tuple[Optional[float], int]]]:
    """The group's lines without those that equal the sum of the lines before them since the last such line ("Equity attributable to owners
    of the Company" after share capital and other equity): a subtotal printed without the word total. Pure."""
    out: List[List[Tuple[Optional[float], int]]] = []
    run: List[List[Tuple[Optional[float], int]]] = []
    for r in rows:
        if len(run) >= 2 and r[i][0] is not None:
            s, decs = _sum(run, i)
            if abs(s - r[i][0]) <= PL._tol(decs + [r[i][1]], len(run) + 1):
                run = [r]          # the subtotal stands for the lines it sums
                continue
        out.append(r)
        run.append(r)
    return out


def _tie(cols: List[date], unit: Tuple[float, str], lines: Dict[str, list], totals: Dict[str, list], unlabelled: Dict[str, bool],
         between_assets: list, between_el: list, grand: Dict[str, list], text: str) -> Dict[str, Any]:
    mult = unit[0]
    out: Dict[str, Any] = {"reader": READER, "basis": PL._basis(text[:1500], text), "unit": unit[1], "columns": [], "dropped": [],
                           "counts": {"kept": 0, "dropped": 0, "labelInferred": 0}, "notRead": []}
    for i, end in enumerate(cols):
        ties: Dict[str, bool] = {}
        row: Dict[str, float] = {}
        group_ok: Dict[str, bool] = {}
        for g, rows in lines.items():
            if g not in totals or not rows:
                continue
            total, dt = totals[g][i]
            plain = [r[2] for r in rows if not _SUBTOTAL.match(_clean(r[1]))]
            ok = False
            for cand in (plain, [r[2] for r in rows], _without_running_subtotals(plain, i)):
                s, decs = _sum(cand, i)
                if total is not None and abs(s - total) <= PL._tol(decs + [dt], len(cand) + 1):
                    ok = True
                    break
            group_ok[g] = ok
            ties[g] = ok
        a = [totals.get("nca"), totals.get("ca")] + between_assets
        assets = grand["assets"][i][0]
        if all(x is not None for x in a[:2]) and assets is not None:
            s, decs = _sum(a, i)
            ties["assets"] = abs(s - assets) <= PL._tol(decs + [grand["assets"][i][1]], len(a) + 1)
        el = grand.get("el")
        if el is not None and totals.get("eq") is not None and el[i][0] is not None:
            parts = [totals["eq"]] + [totals[g] for g in ("ncl", "cl") if g in totals] + between_el
            s, decs = _sum(parts, i)
            ties["equity_liabilities"] = abs(s - el[i][0]) <= PL._tol(decs + [el[i][1]], len(parts) + 1) and \
                abs(el[i][0] - assets) <= PL._tol([el[i][1], grand["assets"][i][1]], 2)
        grand_ok = {"nca": ties.get("assets"), "ca": ties.get("assets"), "eq": ties.get("equity_liabilities"),
                    "ncl": ties.get("equity_liabilities"), "cl": ties.get("equity_liabilities")}
        for g, rows in lines.items():
            for field, lab, vals in rows:
                v = vals[i][0]
                if not field or v is None:
                    continue
                if group_ok.get(g):
                    row[field] = round(row.get(field, 0.0) + v * mult, 2)
                    out["counts"]["kept"] += 1
                else:
                    out["dropped"].append({"column": end.isoformat(), "field": field, "label": lab, "value": v,
                                           "reason": f"does not tie ({g})" if g in group_ok else "its group has no printed total"})
                    out["counts"]["dropped"] += 1
            if g in totals and totals[g][i][0] is not None:
                if group_ok.get(g) and grand_ok.get(g):
                    row[_TOTAL_FIELD[g]] = round(totals[g][i][0] * mult, 2)
                    out["counts"]["kept"] += 1
                    if unlabelled.get(g) and i == 0:
                        out["counts"]["labelInferred"] += 1
                else:
                    out["dropped"].append({"column": end.isoformat(), "field": _TOTAL_FIELD[g], "value": totals[g][i][0],
                                           "label": "" if unlabelled.get(g) else g, "reason": "no total of the filing bears it out"})
                    out["counts"]["dropped"] += 1
        if ties.get("assets") and assets is not None:
            row["assets"] = round(assets * mult, 2)
            out["counts"]["kept"] += 1
        if ties.get("equity_liabilities"):
            row["equityAndLiabilities"] = round(el[i][0] * mult, 2)
            out["counts"]["kept"] += 1
        if "noncurrentLiabilities" in row and "currentLiabilities" in row:
            both = row["noncurrentLiabilities"] + row["currentLiabilities"]     # the two printed totals, both tied
            printed = grand.get("liabilities")
            if printed is not None and printed[i][0] is not None:
                if abs(printed[i][0] * mult - both) <= PL._tol([printed[i][1], totals["ncl"][i][1], totals["cl"][i][1]], 3) * mult:
                    out["counts"]["kept"] += 1          # a printed "Total liabilities" that the two totals bear out
                else:
                    out["dropped"].append({"column": end.isoformat(), "field": "liabilities", "value": printed[i][0], "label": "total liabilities",
                                           "reason": "no total of the filing bears it out"})
                    out["counts"]["dropped"] += 1
                    both = None
            if both is not None:
                row["liabilities"] = round(both, 2)
        out["columns"].append({"periodEnd": end.isoformat(), "kind": KIND, "ties": ties, "row": row})
    return out


def read(pages: Sequence[Any]) -> List[Dict[str, Any]]:
    """Every balance sheet in a filing's pages (standalone and consolidated), the first of each basis, with its page number. Each table
    carries the definitions of what it stores, and, when the filing's notes say its comparative figures were restated, that sentence: the
    earlier column is then marked restated, so it is never taken for the year's figures as first reported. Pure."""
    out: List[Dict[str, Any]] = []
    seen = set()
    texts = [PL.page_text(p) for p in pages]
    for i, text in enumerate(texts):
        tab = read_page(text)
        if not tab or tab["basis"] in seen:
            continue
        seen.add(tab["basis"])
        tab["page"] = i + 1
        tab["definitions"] = dict(DEFINITIONS)
        # the notes that follow this statement, up to the next statement of the other basis
        notes = []
        for t in texts[i + 1:]:
            if read_page(t):
                break
            notes.append(t)
        said = restatement("\n".join(notes))
        if said:
            tab["restated"] = said
            for col in tab["columns"][1:]:
                col["restated"] = True
        for col in tab["columns"]:
            both = borrowings_incl_leases(col["row"])
            if both is not None and any(k in col["row"] for k in ("leaseLiabilitiesCurrent", "leaseLiabilitiesNoncurrent")):
                col["borrowingsInclLeases"] = both
        out.append(tab)
    return out
