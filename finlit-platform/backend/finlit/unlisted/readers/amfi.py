"""AMFI's fund-house average AUM (family (e) of the plan's A12 list): every fund house's average assets under management for a quarter, as AMFI
publishes it on its "Average AUM" page (fund-wise), read from the JSON answer that page reads (URL below); that address is the link stored.

One small JSON answer a quarter (about 10 KB, 57 fund houses for July - September 2026, measured 18 Dec 2026). The last four quarters are read
each run (AMFI numbers them from the newest: fyId 1 is this financial year, periodId 1 its newest quarter), so a revised quarter is seen too.
Rules: an answer with fewer than MIN_HOUSES fund houses, or a period label that does not parse, is refused whole; a fund house the register
does not hold is listed as unmatched, never stored; a fund house's figure is its asset management company's (the register maps "Axis Mutual
Fund" to Axis Asset Management Company Limited). The value is in rupees lakh, as AMFI gives it.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from ... import jsonx
from ...world.adapters.base import BadAnswer, SourceError
from ...disclosure import relay_for
from ..store import Figure, norm
from . import Reading, sha

URL = "https://www.amfiindia.com/api/average-aum-fundwise"
PERIODS = ((1, 1), (1, 2), (2, 1), (2, 2))           # the newest four quarters, newest first
MIN_HOUSES = 40
SOURCE = "AMFI, average AUM fund-wise"
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                                      "november", "december"), 1)}
EX = "average_aum_excluding_domestic_including_overseas"
FOF = "average_aum_fund_of_funds_domestic"


def period_end(label: str) -> date:
    """'July - September 2026' -> 2026-09-30. ValueError otherwise."""
    m = re.fullmatch(r"\s*([A-Za-z]+)\s*-\s*([A-Za-z]+)\s+(\d{4})\s*", label or "")
    if not m or m.group(1).lower() not in MONTHS or m.group(2).lower() not in MONTHS:
        raise ValueError(f"AMFI period {label!r} does not parse")
    end_m, y = MONTHS[m.group(2).lower()], int(m.group(3))
    nxt = date(y + (end_m == 12), end_m % 12 + 1, 1)
    return date.fromordinal(nxt.toordinal() - 1)


def parse(payload: Any, link: str, names: Dict[str, str], listed: Dict[str, str], digest: Optional[str] = None,
          min_houses: int = MIN_HOUSES) -> Tuple[str, List[Figure], List[str], List[str]]:
    """(period, figures, unmatched names, listed names) from one fund-wise answer. BadAnswer when the answer is not a whole quarter."""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise BadAnswer("AMFI's fund-wise AUM answer has no data list")
    rows = payload["data"]
    label = str(payload.get("selectedPeriod") or "")
    if len(rows) < min_houses:
        raise BadAnswer(f"AMFI gave {len(rows)} fund houses for {label or 'no period'} (fewer than {min_houses}: not a whole quarter)")
    try:
        end = period_end(label)
    except ValueError as e:
        raise BadAnswer(str(e)) from None
    figs: List[Figure] = []
    unmatched: List[str] = []
    seen_listed: List[str] = []
    for r in rows:
        name = str(r.get("MutualFundName") or "").strip()
        aum = r.get("averageAUM") or {}
        key = names.get(norm(name))
        if key is None:
            (seen_listed if norm(name) in listed else unmatched).append(name)
            continue
        for field_, measure, words in ((EX, "avg_aum_quarter", "Average assets under management for the quarter (excluding domestic fund of funds)"),
                                       (FOF, "avg_aum_fof_domestic_quarter", "Average assets under management for the quarter, domestic fund of funds")):
            v = aum.get(field_)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                continue
            quote = f'{name}: "{field_}": {v} (rupees lakh), {label}'
            figs.append(Figure(company=key, measure=measure, label=words, period=label, period_end=end, value=v, unit="rupees lakh",
                               source_kind="industry_body", source_name=SOURCE, link=link, quote=quote, reader="amfi", source_sha=digest))
    return label, figs, unmatched, seen_listed


async def read(http, names: Dict[str, str], listed: Dict[str, str], periods=PERIODS) -> List[Reading]:
    """One Reading per quarter AMFI answered for (newest first). A quarter AMFI has not filled yet (an empty answer) is skipped; SourceError only
    when no quarter could be read at all."""
    out: List[Reading] = []
    errors: List[str] = []
    for fy, per in periods:
        link = f"{URL}?fyId={fy}&periodId={per}"
        ask, headers = relay_for(link)       # www.amfiindia.com does not answer the AWS server: through the AMFI relay when it is set
        try:
            ans = await http.get(ask, headers=headers or None)
            payload = jsonx.loads(ans.text)
            label, figs, unmatched, seen_listed = parse(payload, link, names, listed, sha(ans.text))
        except (SourceError, ValueError) as e:
            errors.append(f"fyId {fy} periodId {per}: {e}")
            continue
        out.append(Reading("amfi", period=label, link=link, sha=sha(ans.text), figures=figs, unmatched=unmatched, listed=seen_listed))
    if not out:
        raise BadAnswer("; ".join(errors) or "AMFI answered nothing")
    if errors:
        out[0].note = "; ".join(errors)
    return out
