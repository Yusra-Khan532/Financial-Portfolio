"""NSE's industry classification and the groups the sector engine reads.

NSE classifies every listed company on four levels: Macro-economic Sector > Sector > Industry > Basic Industry
(for example Commodities > Metals & Mining > Ferrous Metals > Iron & Steel). The sector engine uses the Industry
level. An industry with fewer than 10 stocks in the universe today is read together with the other small industries
of its NSE Sector (for example Oil + Gas + Consumable Fuels as "Oil Gas & Consumable Fuels").

data/nse_industries.json holds the classification of every stock listed on 29 Oct 2026 and of the stocks traded
since 2016 that have since been delisted (pre-2023 labels mapped to the current names). New listings come from
<nse folder>/ref/industries_extra.json, which `fetch-nse --industries` fills when NSE's site answers.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

DATA = Path(__file__).resolve().parent / "data" / "nse_industries.json"


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def load_industries(extra: Optional[str | Path] = None) -> Dict[str, Tuple[str, str]]:
    """symbol -> (industry, sector)."""
    d = json.loads(DATA.read_text())
    out = {k: (v[0], v[1]) for k, v in d["stocks"].items()}
    if extra and Path(extra).exists():
        try:
            for k, v in json.loads(Path(extra).read_text()).get("stocks", {}).items():
                out[k] = (v[0], v[1])
        except (ValueError, KeyError, IndexError):
            pass
    return out


def _name_key(name: str) -> str:
    """One key for spellings that differ only in letter case or spacing ("CHEMICALS", "Chemicals", "Chemicals ")."""
    return " ".join(str(name).split()).casefold()


def canonical_names(names) -> Dict[str, str]:
    """Task #753 (fault D-03): NSE's site sends some new listings' classification in capitals ("CHEMICALS"), so the same sector arrived under two
    spellings and became two groups (a stray "CHEMICALS" with 0 counted stocks beside "Chemicals"). Every spelling maps to one canonical spelling of
    its case- and space-normalised key: the spelling most stocks use; on a tie the one not written in capitals, then the title-case one, then the
    first in alphabetical order. `names` is every stock's spelling (one entry per stock, repeats counted)."""
    counts: Dict[str, Dict[str, int]] = {}
    for n in names:
        by = counts.setdefault(_name_key(n), {})
        by[n] = by.get(n, 0) + 1
    out: Dict[str, str] = {}
    for by in counts.values():
        best = min(by, key=lambda s: (-by[s], s.isupper(), " ".join(s.split()) != " ".join(s.split()).title(), s))
        for s in by:
            out[s] = " ".join(best.split())
    return out


def build_groups(keys, members_now, cls: Dict[str, Tuple[str, str]], min_members: int = 10, level: str = "industry"):
    """Groups over every classified stock (history included): {name: [column, ...]} and
    {name: {"kind": "industry"|"sector", "industries": [...], "sector": ...}}.
    `members_now` is a boolean per key: in the universe on the latest day.
    FinLit patch (task #192, 22 Nov 2026): level="sector" groups every stock by its NSE sector (the 22 of taxonomy/sectors.csv), one group per
    sector, kept under NSE's own name; a sector with too few counted stocks is left for the board to list as too small.
    FinLit patch (task #753, D-03): industry and sector names are grouped by their case- and space-normalised spelling, under one canonical
    spelling (canonical_names), so "CHEMICALS" and "Chemicals" are one group. Only the grouping changes: no reading, rule or timing does."""
    present = [cls[k] for k in keys if k in cls]
    ind_name = canonical_names(c[0] for c in present)
    sec_name = canonical_names(c[1] for c in present)
    cls = {k: (ind_name[cls[k][0]], sec_name[cls[k][1]]) for k in keys if k in cls}
    if level == "sector":
        groups: Dict[str, list] = {}
        meta: Dict[str, dict] = {}
        for j, k in enumerate(keys):
            if k not in cls:
                continue
            ind, sec = cls[k]
            groups.setdefault(sec, []).append(j)
            meta.setdefault(sec, {"kind": "sector", "industries": set(), "sector": sec})["industries"].add(ind)
        return groups, {g: {"kind": "sector", "industries": sorted(m["industries"]), "sector": g} for g, m in meta.items()}
    if level != "industry":
        raise ValueError(f"level must be 'industry' or 'sector', not {level!r}")
    count: Dict[str, int] = {}
    for k, m in zip(keys, members_now):
        if m and k in cls:
            count[cls[k][0]] = count.get(cls[k][0], 0) + 1
    big = {i for i, n in count.items() if n >= min_members}
    groups: Dict[str, list] = {}
    meta: Dict[str, dict] = {}
    for j, k in enumerate(keys):
        if k not in cls:
            continue
        ind, sec = cls[k]
        name, kind = (ind, "industry") if ind in big else (sec, "sector")
        if name in big and kind == "sector":           # a sector named like a big industry
            name = sec + " (other)"
        groups.setdefault(name, []).append(j)
        m = meta.setdefault(name, {"kind": kind, "industries": set(), "sector": sec})
        m["industries"].add(ind)
    # A "sector group" that holds a single small industry is that industry: name it after the industry, so that
    # e.g. NSE's Capital Goods sector is not shown as a group made only of commercial vehicles and tractors.
    for name in [g for g, m in meta.items() if m["kind"] == "sector" and len(m["industries"]) == 1]:
        ind = next(iter(meta[name]["industries"]))
        if ind in groups:          # never merge into an existing group
            continue
        groups[ind] = groups.pop(name)
        meta[ind] = {**meta.pop(name), "kind": "industry"}
    return groups, {g: {"kind": m["kind"], "industries": sorted(m["industries"]), "sector": m["sector"]}
                    for g, m in meta.items()}
