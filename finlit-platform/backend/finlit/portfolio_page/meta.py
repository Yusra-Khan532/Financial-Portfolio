"""The Equity portfolio page engine's meta for each listed company: its size code and its sector (task #183, #262). Plain Python, no pandas.

Split out of inputs.py on 18 Dec 2026: the website process imported inputs.py at start only for build_meta, and inputs.py loads pandas and
(through metrics.py) scipy, about 140 MB of the website's 500 MB limit, before any member opened the page. The pandas part (inputs.run,
build_frame, metrics) is now imported inside the worker-thread functions that use it (portfolio_page/api.py). inputs.py re-exports these
names, so every caller and test that imports them from there keeps working. Information only, not investment advice.
"""
from __future__ import annotations

from typing import Dict, Iterable, Optional

SIZE_CODE = {"Large": "L", "Mid": "M", "Small": "S", "Micro": "X"}   # task #262: four sizes on the site's ₹ rule


def size_code(band: Optional[str]) -> str:
    """The site's size ('Large', 'Mid', 'Small', 'Micro'; finlit/sizes.py) as the engine's code; 'U' when the company's market value is not known."""
    return SIZE_CODE.get(band or "", "U")


def build_meta(symbols: Iterable[str], facts: Dict[str, dict], sector_of: Dict[str, str], classes: Optional[Dict[str, dict]] = None) -> Dict[str, dict]:
    """The engine's meta for the listed companies the site knows (the order of `symbols` is kept).

    Task #183 (pack 01-equity-portfolio, A4/A5; task #192 handed it over): the engine's "sector" is NSE's macro sector (12), from the stored classification
    (company_classification), so the spread score counts macro sectors, not the screener's mixed column. `nse` carries the three levels for the page
    (macro sector, sector, industry). A company NSE's lists do not place keeps the old label, so it is still counted, as a sector of its own; with no label at
    all it gets none and the engine names it and counts it as one."""
    from ..sizes import size_of            # what calc.size_band returns; importing calc would load numpy, pandas, scipy and sklearn (21 Dec 2026)
    out: Dict[str, dict] = {}
    for s in symbols:
        f = facts.get(s)
        if not f:
            continue
        label = (f.get("sector") or "").strip()
        c = (classes or {}).get(s.upper()) or {}
        macro = c.get("macro_sector")
        out[s] = {"name": f.get("name") or s, "sector": macro or sector_of.get(label, label) or None, "size": size_code(size_of(f.get("mcap"))),
                  "mcap_cr": float(f["mcap"]) if f.get("mcap") else None,
                  "nse": {"macro_sector": macro, "sector": c.get("sector"), "industry": c.get("industry")}}
    return out
