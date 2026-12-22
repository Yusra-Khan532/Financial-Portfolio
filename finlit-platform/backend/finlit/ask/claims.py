"""Task #867 (the owner's signed-in check of 22 Dec 2026): an answer must not contradict its own figures. Two mends, with no model, on every answer
(ask/api.py, after the working-note cut):

- **"Unchanged" beside two different amounts** (point c: TCS's dividend called "unchanged" beside ₹12 and ₹11). A line that calls a figure
  unchanged, flat, steady, the same or held, and states two amounts of the same unit that differ (and are close enough to be one measure at two
  dates: the larger at most 1.5 times the smaller), loses the claim: "unchanged from ₹11" becomes "against ₹11", "unchanged at ₹12" becomes
  "at ₹12", a bare "unchanged" is dropped. The figures stay as written; the answer no longer says something its own figures deny.
- **Parts and a total that do not add up** (point d2: UltraTech's 210.1 mtpa and 46.1 mtpa beside management's 240 mt, never reconciled). When
  an answer states three or more capacities in one unit (mtpa, million tonnes, MW, GW ...) and two of them add up to within 15% of a third but not
  to it, one line is added under the answer saying the sum and the figure it differs from, as plain arithmetic: "Note: 210.1 + 46.1 = 256.2 mtpa,
  which differs from the 240 mtpa also given above." Nothing is said about why: the reason is not in the figures.

Pure functions: tested in tests/test_ask_claims_867.py.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from . import figcheck

# ---------------------------------------------------------------------------------------------------- "unchanged" beside two amounts
_CLAIM_FROM = re.compile(r"\b(?:unchanged|flat|steady|the same|same|held|kept)\s+(?:from|as|with|versus|vs\.?)\b", re.I)
_CLAIM_AT = re.compile(r"\b(?:unchanged|flat|steady|held|kept|maintained)\s+(?:at|on)\b", re.I)
_CLAIM_BARE = re.compile(r"(?:,\s*|\s+[—–-]\s+|\s*\(\s*)?\b(?:unchanged|no change|flat|steady)\b(?:\s*\))?", re.I)
_ANY_CLAIM = re.compile(r"\b(?:unchanged|no change|flat|steady|the same as|same as|held at|kept at|maintained at)\b", re.I)


def _amounts(line: str) -> List[Tuple[str, float]]:
    """(unit key, value) of each money or percent figure on a line."""
    out = []
    for f in figcheck.figures_in(line):
        key = figcheck.scale_key(f["unit"], f["money"])
        if key in ("money", "crore", "lakh crore", "lakh", "billion", "million", "%"):
            out.append((key, f["value"]))
    return out


def _contradicts(line: str) -> bool:
    got = _amounts(line)
    for i, (u1, v1) in enumerate(got):
        for u2, v2 in got[i + 1:]:
            if u1 == u2 and v1 > 0 and v2 > 0 and v1 != v2 and max(v1, v2) / min(v1, v2) <= 1.5:
                return True
    return False


def unchanged_claims(text: str) -> Tuple[str, int]:
    """The answer with each "unchanged" claim taken off a line whose own two amounts differ (see above), and how many lines changed."""
    lines = (text or "").split("\n")
    n = 0
    for i, line in enumerate(lines):
        if not _ANY_CLAIM.search(line) or not _contradicts(line):
            continue
        new = re.sub(r"\bis (?:the )?same as\b", "compares with", line, flags=re.I)
        new = re.sub(r"\bwas (?:the )?same as\b", "compared with", new, flags=re.I)
        new = _CLAIM_FROM.sub("against", new)
        new = _CLAIM_AT.sub("at", new)
        new = re.sub(r"\b(?:the )?same as\b", "against", new, flags=re.I)
        new = _CLAIM_BARE.sub("", new)
        new = re.sub(r"\s{2,}", " ", new).replace(" ,", ",").replace(" .", ".")
        if new != line:
            lines[i] = new
            n += 1
    return ("\n".join(lines), n) if n else (text, 0)


# ---------------------------------------------------------------------------------------------------- parts and a total
_CAPACITY = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s?(mtpa|mn\s?tpa|million tonnes(?: a year| per annum)?|mn\s?t|mt|mw|gw|gwh|tpa)\b",
                       re.I)
_UNIT = {"mtpa": "mtpa", "mn tpa": "mtpa", "mntpa": "mtpa", "mt": "mtpa", "mn t": "mtpa", "mnt": "mtpa", "mw": "MW", "gw": "GW", "gwh": "GWh",
         "tpa": "tpa"}
MAX_CAPACITIES = 40
NOTE = "Note: {a} + {b} = {s} {u}, which differs from the {c} {u} also given above."


def _unit(raw: str) -> str:
    u = re.sub(r"\s+", " ", raw.lower().strip())
    if u.startswith("million tonnes"):
        return "mtpa"
    return _UNIT.get(u, _UNIT.get(u.replace(" ", ""), u))


def _fmt(v: float) -> str:
    return f"{v:,.1f}".rstrip("0").rstrip(".") if v != int(v) else f"{int(v):,}"


def parts_and_total(text: str) -> Tuple[str, Optional[str]]:
    """The answer with one arithmetic note added when two of its capacities add up to near, but not to, a third (see above), and that note."""
    if not text or NOTE.split("{")[0] in text:
        return text, None
    by_unit: dict = {}
    for m in _CAPACITY.finditer(text):
        v = float(m.group(1).replace(",", ""))
        if v > 0:
            by_unit.setdefault(_unit(m.group(2)), [])
            if v not in by_unit[_unit(m.group(2))]:
                by_unit[_unit(m.group(2))].append(v)
    for unit, vals in by_unit.items():
        vals = vals[:MAX_CAPACITIES]                             # a long table of capacities is read for its first 40 (the trios stay a few thousand)
        if len(vals) < 3:
            continue
        trios = [(a, b, c) for i, a in enumerate(vals) for b in vals[i + 1:] for c in vals if c not in (a, b)]
        if any(abs(a + b - c) <= 0.05 + 1e-9 for a, b, c in trios):
            continue                                            # the answer's figures add up (as rounded): nothing to say
        near = [(a, b, c) for a, b, c in trios if abs(a + b - c) / c <= 0.15]
        if near:
            a, b, c = near[0]
            note = NOTE.format(a=_fmt(a), b=_fmt(b), s=_fmt(round(a + b, 1)), c=_fmt(c), u=unit)
            lines = text.rstrip().split("\n")
            at = len(lines) - 1 if re.match(r"^\s*(?:\*\*)?sources?\s*(?:\*\*)?\s*:", lines[-1], re.I) else len(lines)
            lines[at:at] = ["", note] if at == len(lines) else [note, ""]
            return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)), note
    return text, None
