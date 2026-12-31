"""Task #939: a company that has long not traded is not called "a listed Indian company", and its last price is not offered as today's.

Measured on 27 Dec 2026: the page of ICICI Securities (last price of 21 Mar 2025) and of Tayo Rolls (19 Dec 2024) read like any other. This module
answers one question, for the company page only: on which day is the last trade in FinLit's own price records, when that is long ago?

The rule (agreed on 27 Dec 2026). A day is given only when BOTH hold:
  * the company is in neither exchange's instrument list (dhan_instruments, loaded every night), by its symbol, its NSE and BSE codes and its ISIN;
  * the newest day FinLit holds a price for, the quote's own day or a stored daily close, is DAYS days old or more.
No price at all (a new company without a trade), a list that is not loaded, a read that fails: no day, and the page reads as before. The page states the
day and nothing about the reason: no exchange list FinLit reads proves a delisting. The not-trading mark of the lists and counts
(screener/trading.py) is a separate rule and is not changed here."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, List, Optional

log = logging.getLogger("finlit.lasttrade")

DAYS = 90
IST = timezone(timedelta(hours=5, minutes=30))

LISTS_SQL = """
SELECT EXISTS (SELECT 1 FROM dhan_instruments WHERE exch = 'NSE') AND EXISTS (SELECT 1 FROM dhan_instruments WHERE exch = 'BSE') AS loaded,
       EXISTS (SELECT 1 FROM dhan_instruments n WHERE n.exch = 'NSE' AND n.symbol = ANY(c.codes))
         OR EXISTS (SELECT 1 FROM dhan_instruments b WHERE b.exch = 'BSE' AND b.security_id = ANY(c.codes))
         OR EXISTS (SELECT 1 FROM dhan_instruments i WHERE i.isin = ANY(c.isins)) AS held
FROM (SELECT ARRAY[$1::text] || array_remove(array_agg(NULLIF(k.nse_code, '')) || array_agg(NULLIF(k.bse_code, '')), NULL) AS codes,
             $2::text[] || COALESCE((SELECT array_agg(d.isin) FROM disclosure_isin d WHERE d.symbol = $1), '{}') AS isins
      FROM companies k WHERE k.symbol = $1) c
"""
CLOSE_SQL = "SELECT GREATEST((SELECT max(day) FROM daily_candles WHERE symbol = $1), (SELECT max(day) FROM price_daily WHERE symbol = $1))"


def today() -> date:
    return datetime.now(IST).date()


def long_ago(day: Optional[date], now: date) -> bool:
    return day is not None and (now - day).days >= DAYS


async def day_of(conn: Any, sym: str, quote_day: Optional[date], isins: List[str]) -> Optional[str]:
    """The day of the last trade in FinLit's price records (YYYY-MM-DD) when the rule holds, else None. A company with a recent quote costs no query."""
    now = today()
    if quote_day is not None and not long_ago(quote_day, now):
        return None
    try:
        r = await conn.fetchrow(LISTS_SQL, sym, isins)
        if not r or not r["loaded"] or r["held"]:
            return None
        close = await conn.fetchval(CLOSE_SQL, sym)
    except Exception:
        log.warning("last trade not read for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)
        return None
    last = max((d for d in (quote_day, close) if d is not None), default=None)
    return last.isoformat() if last is not None and long_ago(last, now) else None
