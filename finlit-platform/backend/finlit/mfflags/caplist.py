"""Task #655: AMFI's half-yearly list of large, mid and small companies, the list SEBI's categories (large cap, mid cap, multi cap ...) are judged on.

AMFI publishes it in the first days of January and July from the six-month average market cap to 31 December / 30 June: the first 100 companies are large,
the next 150 mid, the rest small. SEBI gives a scheme one month to follow a new list. A rank by today's market cap is a different list: read with it, 19 of
26 funds shown below their mandate in Nov 2026 were not.

  link(page)         the newest workbook AMFI's page links, with its date
  parse(workbook)    {ISIN: "large" | "mid" | "small"}
  step(store, ...)   one step of the nightly `refresh-facts`: asks AMFI only while the last half-year's list is not held yet; what is held stays when AMFI
                     does not answer. Stored in mf_meta "amfi:caplist" (the last KEPT lists)
  usable(lists, mk)  the lists a portfolio of month `mk` may be judged on: the newest one, and in the change-over month the one before it as well
"""

from __future__ import annotations

import io
import json
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

import httpx

from ..mfscreen.calc import month_key

PAGE = "https://www.amfiindia.com/otherdata/categorisation-of-stocks"
KEY = "amfi:caplist"
KEPT = 3
MAX_AGE_MONTHS = 7                       # June's list is used until January's portfolios; an older one says nothing about today's mandate
MIN_ROWS = 2000                          # the 30 Jun 2026 list has 5,427 companies; a short file is not the whole list
SIZES = ("large", "mid", "small")

Lists = List[Tuple[int, Dict[str, str]]]     # [(month key of the list's date, {ISIN: size})], newest first

_LINK = re.compile(r"https://portal\.amfiindia\.com/spages/AverageMarketCapitalization(\d{1,2})([A-Za-z]{3})(\d{4})\.xlsx")
_ISIN = re.compile(r"^IN[A-Z0-9]{9}\d$")


def due(today: date) -> date:
    """The end of the last finished half-year: the newest list that can exist."""
    return date(today.year, 6, 30) if today.month > 6 else date(today.year - 1, 12, 31)


def link(page: str) -> Optional[Tuple[date, str]]:
    best = None
    for m in _LINK.finditer(page or ""):
        try:
            d = datetime.strptime(f"{m[1]} {m[2].title()} {m[3]}", "%d %b %Y").date()
        except ValueError:
            continue
        if best is None or d > best[0]:
            best = (d, m[0])
    return best


def parse(content: bytes) -> Dict[str, str]:
    """{ISIN: size}. Raises ValueError when the workbook is not the list as published (100 large, 150 mid, then small): never stored half read."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    out: Dict[str, str] = {}
    try:
        for row in wb.worksheets[0].iter_rows(values_only=True):
            cells = [str(c).strip() for c in row if isinstance(c, str)]
            isin = next((c for c in cells if _ISIN.match(c)), None)
            size = next((c.lower()[:-4] for c in cells if c.lower() in ("large cap", "mid cap", "small cap")), None)
            if isin and size:
                out[isin] = size
    finally:
        wb.close()
    n = {s: sum(1 for v in out.values() if v == s) for s in SIZES}
    if len(out) < MIN_ROWS or not 95 <= n["large"] <= 105 or not 140 <= n["mid"] <= 160:
        raise ValueError(f"not AMFI's list as published: {n}")
    return out


def pack(as_of: date, sizes: Dict[str, str]) -> dict:
    return {"asOf": as_of.isoformat(), **{s: sorted(k for k, v in sizes.items() if v == s) for s in SIZES}}


def unpack(value: Any) -> Lists:
    v = json.loads(value) if isinstance(value, str) else (value or {})
    out = [(month_key(date.fromisoformat(x["asOf"])), {i: s for s in SIZES for i in x.get(s) or ()}) for x in v.get("lists") or ()]
    return sorted(out, key=lambda x: -x[0])


def usable(lists: Lists, mk: int) -> List[Dict[str, str]]:
    old = [(m, s) for m, s in sorted(lists, key=lambda x: -x[0]) if 0 < mk - m <= MAX_AGE_MONTHS]
    return [s for _, s in (old[:2] if old and mk - old[0][0] == 1 else old[:1])]


async def load(conn) -> Lists:
    return unpack(await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", KEY))


async def step(store, client: httpx.AsyncClient, today: date) -> dict:
    from .. import mf
    async with store.pool.acquire() as conn:
        raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", KEY)
    held: Sequence[dict] = ((json.loads(raw) if isinstance(raw, str) else raw) or {}).get("lists") or []
    newest = max((x["asOf"] for x in held), default=None)
    want = due(today)
    if newest and newest >= want.isoformat():
        return {"status": "ok", "asOf": newest, "fetched": False}
    r = await client.get(PAGE)
    r.raise_for_status()
    found = link(r.text)
    if found is None:
        raise ValueError("AMFI's page links no list")
    as_of, url = found
    if newest and as_of.isoformat() <= newest:          # January and July: the new list comes out a few days into the month
        late = today - want > timedelta(days=45)
        return {"status": "late" if late else "ok", "asOf": newest, "fetched": False, "why": f"the list to {want.isoformat()} is not published yet"}
    f = await client.get(url)
    f.raise_for_status()
    sizes = parse(f.content)
    lists = sorted([pack(as_of, sizes), *(x for x in held if x["asOf"] != as_of.isoformat())], key=lambda x: x["asOf"], reverse=True)[:KEPT]
    async with store.pool.acquire() as conn:
        await mf._set_meta(conn, KEY, {"lists": lists, "source": url})
    return {"status": "ok", "asOf": as_of.isoformat(), "fetched": True, "companies": len(sizes)}
