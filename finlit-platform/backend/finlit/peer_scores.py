"""Task #502 (dev pack 44, Part C D1): the company page's peers table gets its figures and FinLit Prism scores with the peers themselves.

Before, GET /api/stocks/{symbol}/peers held only price, market value, P/E and ROE, so the page loaded the whole screener list (/api/screener/universe,
every company, about 900 KB) for six companies' sales growth, debt/equity and one-year return, and read the peers' Prism from a separate batch call
whose copy an open page kept. Now the peers answer carries, for the company and each peer:

* `figures`: the screener's six figures (the same `scores` rows the Screener and /api/screener/universe read; open to every plan, as there);
* `prism`: the newest stored Prism rating (the same `prism_reports` rows GET /api/prism/reports/latest reads, consolidated first), read at request time:
  `prism_final`, `prism_label`, `prism_status`, `prism_st_score`, `prism_lt_score`, `prism_tech_at` and `scored_at`. Gold members and administrators
  get every company's; other plans only the showcase companies' (the free example), as on the screener list and the Prism page. A locked company's
  entry is present and null, so a browser cannot tell a locked score from a missing one; `prismLocked` says which plan opens it.

Two small queries for at most a dozen companies; no job reads or writes anything new. Describes; never advice.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from . import prism_screen

FIGURES = ("market_cap", "pe", "roe", "sales_cagr", "debt_to_equity", "return_1y")
PRISM_KEYS = ("prism_final", "prism_label", "prism_status", "prism_st_score", "prism_lt_score", "prism_tech_at", "scored_at")
MAX_SYMBOLS = 12

_FIGURES_SQL = ("SELECT DISTINCT ON (symbol) symbol, " + ", ".join(FIGURES) + ", updated_at FROM scores "   # nosec B608 - fixed column list
                "WHERE model = 'v1' AND symbol = ANY($1::text[]) ORDER BY symbol, (statement = 'consolidated') DESC, updated_at DESC")


def _num(v: Any) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def symbols_of(body: dict[str, Any]) -> list[str]:
    """The company itself first, then its peers, once each (at most MAX_SYMBOLS)."""
    me = ((body.get("meta") or {}).get("symbol") or "").upper()
    out: list[str] = [me] if me else []
    for s in list(body.get("symbols") or []) + [i.get("symbol") for i in body.get("items") or [] if isinstance(i, dict)]:
        if isinstance(s, str) and s.upper() not in out:
            out.append(s.upper())
    return out[:MAX_SYMBOLS]


def prism_entry(row: dict[str, Any]) -> dict[str, Any]:
    """One prism_reports row as the peers table's fields: the screener's own shaping (prism_screen.shape), Prism to one decimal as the company page
    shows it, and when the rating was worked out."""
    s = prism_screen.shape(row)
    final = s.get("prism_final")
    at = row.get("generated_at")
    return {"prism_final": round(final, 1) if final is not None else None, "prism_label": s.get("prism_label"), "prism_status": s.get("prism_status"),
            "prism_st_score": s.get("prism_st_score"), "prism_lt_score": s.get("prism_lt_score"), "prism_tech_at": s.get("prism_tech_at"),
            "scored_at": at.isoformat() if hasattr(at, "isoformat") else None}


async def figures_of(store, symbols: list[str]) -> dict[str, dict[str, Any]]:
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(_FIGURES_SQL, symbols)
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        d = {k: _num(r[k]) for k in FIGURES}
        d["as_of"] = r["updated_at"].date().isoformat() if hasattr(r["updated_at"], "date") else None
        out[r["symbol"]] = d
    return out


async def prism_of(store, symbols: list[str]) -> dict[str, dict[str, Any]]:
    return {r["symbol"]: prism_entry(r) for r in await store.prism_cards(symbols)}


def allowed(symbol: str, gold: bool, showcase: Iterable[str]) -> bool:
    return gold or symbol in set(showcase)


async def augment(store, body: dict[str, Any], gold: bool, showcase: Iterable[str]) -> dict[str, Any]:
    """The stored peers section with `figures`, `prism`, `prismLocked`, `prismAsOf` and `techAsOf` added (see the module note). `body` is changed in place."""
    syms = symbols_of(body)
    figs = await figures_of(store, syms) if syms else {}
    wanted = [s for s in syms if allowed(s, gold, showcase)]
    stored = await prism_of(store, wanted) if wanted else {}
    body["figures"] = {s: figs.get(s) for s in syms}
    body["prism"] = {s: (stored.get(s) if allowed(s, gold, showcase) else None) for s in syms}
    body["prismLocked"] = None if gold else "gold"
    open_ = [v for v in body["prism"].values() if v]
    body["prismAsOf"] = max((v["scored_at"] for v in open_ if v.get("scored_at")), default=None)
    body["techAsOf"] = max((v["prism_tech_at"] for v in open_ if v.get("prism_tech_at")), default=None)
    return body
