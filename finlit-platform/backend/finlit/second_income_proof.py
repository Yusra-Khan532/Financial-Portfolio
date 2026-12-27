"""Task #944, once after the release, by hand: does the second source's live answer carry the yearly full statement upstox.full_income reads? Its
form was built from the documented one and from the source's public pages; the live answer had not been seen when it was written.

    python -m finlit.worker second-income-proof [--symbols ...]

Looks only: one income-statement answer a company (at most MOST companies, through the client that keeps the source's limits), compared with the
stored report. Nothing is written. At most about 40 lines, with no token and no address in them."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Sequence

from . import jsonx, upstox

DEFAULT = ("LENSKART", "NESTLEIND", "HYUNDAI", "HEGRAPHITE", "DLF", "NAUKRI", "SBILIFE", "KARURVYSYA")
MOST, LINES, LIMIT_S = 8, 40, 120.0
clock = time.monotonic
CR = upstox.CRORE


def _said(v: Optional[float]) -> str:
    return "none" if v is None else f"{v:,.2f}"


def lines_for(sym: str, payload: Any, stored: Any) -> List[str]:
    """What one answer holds, year by year, beside the stored report's total income and revenue. Pure: tested."""
    keys = [k for k in ("income_statement", "full_statement") if isinstance(payload, dict) and payload.get(k)]
    names = sorted({str(x.get("particular")) for x in (payload.get("full_statement") or []) if isinstance(x, dict)}) if "full_statement" in keys else []
    out = [f"{sym}: answer holds {', '.join(keys) or 'neither part'}; full statement lines: {', '.join(names)[:160] or 'none'}"]
    pl = ((stored or {}).get("yearly") or {}).get("pl") or {}
    at = {str(e)[:7]: i for i, e in enumerate(pl.get("periodEnds") or [])}

    def ours(k: str, i: Optional[int]) -> Optional[float]:
        row = (pl.get("rows") or {}).get(k) or []
        return row[i] if i is not None and i < len(row) else None
    for r in upstox.income_rows(payload, yearly=True)[-3:]:
        i = at.get(r["period_end"][:7])
        rev = r.get("revenueFromOperations")
        out.append(f"  {r['period_end'][:7]}: total income {_said(r['income'] / CR)}, revenue {_said(None if rev is None else rev / CR)}"
                   f" | stored: total income {_said(ours('total_income', i))}, revenue {_said(ours('revenue', i))}")
    return out


async def run(store: Any, settings: Any, symbols: Optional[Sequence[str]] = None, client: Any = None) -> List[str]:
    up = client or upstox.UpstoxClient(settings=settings, redis=store.redis)
    if not up.enabled:
        return ["no second-source token on this server: nothing asked"]
    out: List[str] = []
    started = clock()
    try:
        for i, sym in enumerate(list(symbols or DEFAULT)[:MOST]):
            if clock() - started > LIMIT_S:
                out.append(f"stopped early, {i} companies read")
                break
            try:
                c: Dict[str, Any] = dict(await store.company(sym) or {})
                inst = await up.resolve(sym, [n for n in (c.get("name"), c.get("nse_code")) if n], c.get("isin"))
                if not inst:
                    out.append(f"{sym}: the second source does not list it")
                    continue
                async with store.pool.acquire() as conn:
                    row = await conn.fetchrow("SELECT statement, body FROM snapshots WHERE symbol = $1 AND section = 'financials' "
                                              "ORDER BY (statement = 'consolidated') DESC LIMIT 1", sym)
                payload = await up.statement(inst["isin"], "income-statement", row["statement"] if row else "consolidated", "yearly")
                out += lines_for(sym, payload, jsonx.loads(row["body"]) if row else None)
            except Exception as exc:   # noqa: BLE001 - its kind only: a message could hold an address
                out.append(f"{sym}: not read ({type(exc).__name__})")
    finally:
        if client is None:
            await up.aclose()
    return out[:LINES]
