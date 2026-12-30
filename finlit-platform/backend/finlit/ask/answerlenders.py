"""Which filed ratios of a bank or finance company an answer may show (A13, 27 Dec 2026): until the KPI registry's audit is live, only the cells read
by eye against the line they were taken from. They are listed in lender_cells_read.json (company, measure, quarters); a cell that is not on the list
is left out, whatever the registry shows. Pure: tested (tests/test_answer_send.py)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List


@lru_cache(maxsize=1)
def _read() -> Dict[str, Dict[str, List[str]]]:
    return json.loads(Path(__file__).with_name("lender_cells_read.json").read_text(encoding="utf-8"))


def checked(sym: str, registry: Any) -> Any:
    """The registry's answer for one lender with only the cells on the list; None when it holds none of them."""
    allowed = _read().get(sym) or {}
    company = (registry or {}).get("company") if isinstance(registry, dict) else None
    kpis = (company or {}).get("kpis") if isinstance(company, dict) else None
    if not allowed or not isinstance(kpis, dict):
        return None
    kept = {k: [c for c in cells or [] if isinstance(c, dict) and (c.get("quarter") in allowed[k] or (c.get("value") is None and c.get("status") != "filed"))] for k, cells in kpis.items() if k in allowed}
    kept = {k: v for k, v in kept.items() if any(c.get("value") is not None for c in v)}          # a blank shows no figure: it stays, to say what is missing
    return {**registry, "company": {**company, "kpis": kept}} if kept else None        # type: ignore[dict-item]
