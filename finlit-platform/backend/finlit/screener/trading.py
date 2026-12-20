"""Task #789 (18 Dec 2026, the coordinator's decision): a listing that no longer trades is not a company of FinLit's lists.

Measured on the live universe (/api/screener/universe, 18 Dec 2026): 118 of 5,887 rows had no day change, because the provider's whole-market
quote list (the nightly listing refresh) no longer held them, yet they kept their last price and market value in every count and sum. Six were
worth Rs 5,000 Cr or more: J.B. Chemicals (last close 16 Jul 2026; merged into Torrent), ICICI Securities (21 Mar 2025; delisted into ICICI
Bank), Piramal Enterprises (22 Sep 2025; merged into Piramal Finance), Gujarat State Petronet (11 May 2026; into Gujarat Gas), Inox Wind Energy
(19 Jun 2025; into Inox Wind) and SML Mahindra's rights entitlement (SMLMAH-RE, not a company at all).

The rule, one place for every reader:
- every night the listing refresh records which symbols the provider's list held (`listing_seen.last_seen`) and, for each listed company it did
  not hold, the first night it was missing (`missing_since`) and its last stored daily close (`last_close`);
- a company missing for more than GRACE_DAYS calendar days (about ten trading days, so a holiday week or a one-night provider gap never trips
  it) is NOT TRADING: left out of every count, sum, median and screener result, marked in the universe list (for code look-ups) and on its page
  ("not trading since <last close>");
- a rights entitlement (symbol ending -RE, -RE1, ...) is never a company of the universe.
The admin list (GET /api/admin/screener/not-trading) and the refresh's own result name the listings that stopped trading, so a new one is seen
the next morning.
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("finlit.screener.trading")

GRACE_DAYS = 14
ENTITLEMENT = re.compile(r"-RE\d*$", re.I)
SOURCE = ("missing from the exchanges' whole-market quote list FinLit reads every night (the listing refresh) for more than "
          f"{GRACE_DAYS} days")


def is_entitlement(symbol: str) -> bool:
    """A rights entitlement (SMLMAH-RE): a right to buy shares, traded for a few days, never a company."""
    return bool(ENTITLEMENT.search(str(symbol or "")))


def cutoff(today: Optional[date] = None) -> date:
    return (today or date.today()) - timedelta(days=GRACE_DAYS)


RECORD_SEEN = """INSERT INTO listing_seen (symbol, last_seen) SELECT symbol, $1::date FROM _lq
                 ON CONFLICT (symbol) DO UPDATE SET last_seen = EXCLUDED.last_seen, missing_since = NULL, last_close = NULL, stopped_on = NULL"""
# a listed company the list did not hold: missing since the day after its last stored daily close (candles or price_daily; primary-key look-ups
# for the few missing symbols only), or tonight when FinLit holds no close; so a listing that stopped long before this table existed (ICICI
# Securities, last close 21 Mar 2025) is not trading from the first night, while one missing a single night waits out the grace
RECORD_MISSING = """INSERT INTO listing_seen (symbol, missing_since, last_close)
                    SELECT symbol, LEAST($1::date, lc + 1), lc FROM (
                        SELECT c.symbol, GREATEST((SELECT max(day) FROM daily_candles d WHERE d.symbol = c.symbol),
                                                  (SELECT max(day) FROM price_daily p WHERE p.symbol = c.symbol)) AS lc
                        FROM companies c WHERE NOT EXISTS (SELECT 1 FROM _lq q WHERE q.symbol = c.symbol)) m
                    ON CONFLICT (symbol) DO UPDATE SET missing_since = COALESCE(listing_seen.missing_since, EXCLUDED.missing_since),
                                                       last_close = COALESCE(listing_seen.last_close, EXCLUDED.last_close)"""


async def record(conn, today: Optional[date] = None) -> List[Dict[str, Any]]:
    """Inside the listing refresh's transaction, after tonight's list is in the temporary table `_lq`: mark who was in it and who was not.
    Returns the companies counted as not trading for the first time tonight (for the log and the refresh's result: the daily check)."""
    today = today or date.today()
    await conn.execute(RECORD_SEEN, today)
    await conn.execute(RECORD_MISSING, today)
    rows = await conn.fetch(
        "UPDATE listing_seen s SET stopped_on = $1 FROM companies c WHERE c.symbol = s.symbol AND s.missing_since <= $2 AND s.stopped_on IS NULL "
        "RETURNING s.symbol, c.name, s.missing_since, s.last_close", today, cutoff(today))
    new = sorted(({"symbol": r["symbol"], "name": r["name"], "since": _since(r)} for r in rows), key=lambda n: n["symbol"])
    if new:
        log.warning("listing: %d companies stopped trading (missing more than %d days): %s", len(new), GRACE_DAYS,
                    ", ".join(n["symbol"] for n in new[:20]))
    return new


def _since(r) -> Optional[str]:
    d = r["last_close"] or r["missing_since"]
    return d.isoformat() if d else None


async def not_trading(pool, today: Optional[date] = None) -> Dict[str, Dict[str, Any]]:
    """{symbol: {"since": last close or first night missing, "missingSince": ..., "source": ...}} for every listing that no longer trades.
    Empty when the table is not there yet (never raises: a list is never broken by this rule)."""
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, missing_since, last_close FROM listing_seen WHERE missing_since <= $1", cutoff(today))
    except Exception:
        log.warning("listing_seen not read; no listing is marked not trading", exc_info=True)
        return {}
    return {r["symbol"]: {"since": _since(r), "missingSince": r["missing_since"].isoformat(), "source": SOURCE} for r in rows}


async def status(pool, symbol: str, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """One company's record when it no longer trades (for its page: "not trading since <since>"), else None. Never raises."""
    try:
        async with pool.acquire() as conn:
            r = await conn.fetchrow("SELECT symbol, missing_since, last_close FROM listing_seen WHERE symbol = $1 AND missing_since <= $2",
                                    symbol, cutoff(today))
    except Exception:
        return None
    return {"since": _since(r), "missingSince": r["missing_since"].isoformat(), "source": SOURCE} if r else None


def leave_out(rows: List[dict], gone: Dict[str, Any]) -> List[dict]:
    """The rows a count, sum, median or screener result uses: no listing that no longer trades and no rights entitlement."""
    return [r for r in rows if r.get("symbol") not in gone and not is_entitlement(r.get("symbol"))]


def mark(rows: List[dict], gone: Dict[str, Any]) -> Tuple[List[dict], int]:
    """The universe list: rights entitlements out; a listing that no longer trades stays (a page can still look its code up) marked
    `not_trading` (its since date). Returns the rows and how many to take off the list's company count."""
    out, off = [], 0
    for r in rows:
        s = r.get("symbol")
        if is_entitlement(s):
            off += 1
            continue
        if s in gone:
            r = dict(r, not_trading=gone[s]["since"] or gone[s]["missingSince"])
            off += 1
        out.append(r)
    return out, off
