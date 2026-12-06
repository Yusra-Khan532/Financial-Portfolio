"""The sector build's daily price files from FinLit's own store instead of NSE's archive (5 Dec 2026).

Why: the sector batch (finlit_technicals) reads NSE's daily files, bhav_<year>.csv.gz (every stock's day) and idx_<year>.csv.gz (every index's close), which
`fetch-nse` downloads from nsearchives.nseindia.com. NSE refuses the AWS server, the relay request was refused too, and the board stayed on 20 Nov 2026 for two
weeks. The same numbers are already in FinLit's own database every evening:
    stocks   `daily_candles`: the official open, high, low, close and volume of every company, from NSE's end-of-day file (eod_bhav, about 17:00-18:30 IST)
             and Dhan for whatever that file did not have (candles). Rows with exch = 'NSE' only, so a stock's history stays on NSE's prices.
    series   `dhan_instruments` (Dhan's instrument file, loaded daily): the share's NSE series and ISIN. Only the main board (EQ, BE, BZ) is written, as the
             batch reads only those (finlit_technicals/nse.py MAIN); a company Dhan does not list on NSE is left out, so an SME share is never taken for one.
    indices  Dhan's daily candles (segment IDX_I) for the 18 NSE indices the batch reads (finlit_technicals/sources.py INDICES), with the security ids
             of finlit/indices.py DHAN_INDEX.
This module writes those as the same day files fetch-nse writes (bhav/<year>/<yyyymmdd>.csv.gz, idx/<year>/<yyyymmdd>.csv.gz) and joins them into the
year files with fetch-nse's own join_years, so the batch reads them unchanged. It writes only sessions newer than the folder already holds, and only a
session the store holds completely (at least MIN_SHARE of the stocks of the fullest recent session): Dhan fills a day one company at a time, and a half-filled
day would read as hundreds of stocks not trading. A session that is not complete yet is "waiting" and is taken at the next run.

What NSE's file has and these do not: `value` (traded value) is close x volume here (NSE's is the sum of each trade's price x quantity; the batch uses it
only to rank liquidity), `trades` is blank, `last` is the close and `prev_close` is blank (the batch reads neither). Corporate actions, the list of
symbol changes and the industries of new listings still come from NSE when the download reaches it; without them the batch spots a split from the price
gap itself (finlit_technicals/nse.py). docs/SECTORS.md, "Where the data comes from".
"""
from __future__ import annotations

import csv
import gzip
import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

log = logging.getLogger("finlit.sectors")

SERIES = ("EQ", "BE", "BZ")           # the batch's main board (finlit_technicals/nse.py MAIN), best first
MIN_SHARE = 0.9                       # a session is complete with at least this share of the stocks of the fullest session from LOOK_BACK_DAYS before it on
LOOK_BACK_DAYS = 30                   # the window that fullest session is taken from: the last month the folder holds and everything after it
SETTLE_AFTER = 2                      # a session still short after this many complete sessions after it will not be filled any more: it is settled (below)
HALF_SHARE = 0.5                      # a settled session with at least this share is written as it is; below it, it is left out (never a near-empty day)
MAX_NEW_DAYS = 60                     # never more sessions than this in one run (the folder was two weeks behind on 5 Dec 2026)
COLS = ["date", "symbol", "series", "isin", "open", "high", "low", "close", "last", "prev_close", "volume", "value", "trades"]
IDX_COLS = ["date", "index", "open", "high", "low", "close", "volume", "turnover_cr", "pe", "pb", "div_yield"]

# the batch's index name (sources.INDICES[...]["nse"], upper case) -> our code in finlit/indices.py DHAN_INDEX, whose first item is Dhan's security id
INDEX_CODES = {
    "NIFTY 50": "NIF50", "NIFTY 500": "NIF500", "NIFTY MIDCAP 100": "NIFMID100", "NIFTY SMALLCAP 100": "NIFSMA100", "NIFTY MIDCAP 150": "NIFMID150",
    "NIFTY SMALLCAP 250": "NIFSMA250", "NIFTY IT": "NIFIT", "NIFTY PHARMA": "NIFPHA", "NIFTY PRIVATE BANK": "NIFPRIBAN", "NIFTY PSU BANK": "NIFPSUBAN",
    "NIFTY AUTO": "NIFAUT", "NIFTY ENERGY": "NIFENE", "NIFTY METAL": "NIFMET", "NIFTY REALTY": "NIFREA", "NIFTY FMCG": "NIFFMC",
    "NIFTY FINANCIAL SERVICES": "NIFFINSER", "NIFTY MEDIA": "NIFMED", "NIFTY INFRASTRUCTURE": "NIFINF",
}

_JOIN = ("FROM daily_candles dc "
         "JOIN companies c ON c.symbol = dc.symbol AND c.nse_code <> '' "
         "JOIN dhan_instruments n ON n.exch = 'NSE' AND n.symbol = c.nse_code AND n.series = ANY($3::text[]) "
         "WHERE dc.exch = 'NSE' AND dc.close > 0 AND dc.day > $1 AND dc.day <= $2 ")
COUNT_SQL = "SELECT dc.day, count(DISTINCT c.nse_code) AS n " + _JOIN + "GROUP BY dc.day ORDER BY dc.day"
ROWS_SQL = ("SELECT DISTINCT ON (dc.day, upper(c.nse_code)) dc.day, upper(c.nse_code) AS symbol, n.series, n.isin, dc.open, dc.high, dc.low, dc.close, dc.volume "
            + _JOIN + "ORDER BY dc.day, upper(c.nse_code), array_position($3::text[], n.series), dc.symbol")


# ------------------------------------------------------------------------------------------------ what the folder holds
def _day_file_dates(nse: Path, kind: str) -> Set[date]:
    root = nse / kind
    out: Set[date] = set()
    if not root.is_dir():
        return out
    for y in root.iterdir():
        if y.is_dir() and y.name.isdigit() and len(y.name) == 4:
            for p in y.glob("*.csv.gz"):
                if p.name[:8].isdigit():
                    try:
                        out.add(date(int(p.name[:4]), int(p.name[4:6]), int(p.name[6:8])))
                    except ValueError:
                        continue
    return out


def _joined_dates(path: Path) -> Set[date]:
    out: Set[date] = set()
    try:
        with gzip.open(path, "rt") as g:
            next(g, None)
            last = None
            for line in g:
                d = line[:10]
                if d != last:
                    last = d
                    try:
                        out.add(date.fromisoformat(d))
                    except ValueError:
                        continue
    except (OSError, EOFError):
        pass
    return out


def held_dates(nse: Path, kind: str, since_year: Optional[int] = None) -> Set[date]:
    """The sessions the folder holds for `kind` (bhav or idx): its day files and the dates inside its year files (from `since_year` on, as reading every
    year of stock files takes a while and only the newest matter here)."""
    out = _day_file_dates(nse, kind)
    years = sorted(nse.glob(f"{kind}_[0-9][0-9][0-9][0-9].csv.gz"))
    if since_year is None and years:
        since_year = int(years[-1].name[len(kind) + 1:len(kind) + 5])
    for p in years:
        if since_year is not None and int(p.name[len(kind) + 1:len(kind) + 5]) < since_year:
            continue
        out |= _joined_dates(p)
    return out


def main_board_count(nse: Path, day: date) -> int:
    """How many main-board stocks (EQ, BE, BZ) the folder holds for one session: what the store's first day is compared with in the result."""
    paths = [nse / "bhav" / str(day.year) / f"{day:%Y%m%d}.csv.gz", nse / f"bhav_{day.year}.csv.gz"]
    for p in paths:
        if not p.is_file():
            continue
        n, iso, seen = 0, day.isoformat(), False
        try:
            with gzip.open(p, "rt") as g:
                rd = csv.reader(g)
                head = next(rd, [])
                si = head.index("series") if "series" in head else 2
                for r in rd:
                    if r and r[0][:10] == iso:
                        seen = True
                        if len(r) > si and r[si].strip() in SERIES:
                            n += 1
                    elif seen:
                        break
        except (OSError, EOFError, ValueError):
            continue
        if n:
            return n
    return 0


# ------------------------------------------------------------------------------------------------ choosing the sessions
def complete_sessions(counts: Dict[date, int], after: date, upto: date) -> Dict[str, Any]:
    """The sessions after `after` (up to `upto`) the store holds completely, oldest first, stopping at the first that is not complete (a gap would be
    read as a day nobody traded). {"days": [...], "reference": the fullest count, "waiting": (day, count) of the first incomplete session or None,
    "settled": [(day, count, "written" | "left out")]}.

    A short session never stops the board for good (5 Dec 2026, owner: "it should not fail now in any condition"): once SETTLE_AFTER complete sessions
    follow it, the store has moved on and will not fill it, so it is settled. With at least HALF_SHARE of the stocks it is written as it is (a few stocks
    read as not traded that day); below that it is left out (one market day missing reads better than most stocks missing)."""
    ref = max(counts.values()) if counts else 0
    days: List[date] = []
    settled: List[Tuple[date, int, str]] = []
    waiting = None
    order = sorted(x for x in counts if after < x <= upto)
    full = {d for d in order if ref and counts[d] >= MIN_SHARE * ref}
    for i, d in enumerate(order):
        if d not in full:
            if sum(1 for x in order[i + 1:] if x in full) < SETTLE_AFTER:
                waiting = (d, counts[d])
                break
            if counts[d] >= HALF_SHARE * ref:
                settled.append((d, counts[d], "written"))
            else:
                settled.append((d, counts[d], "left out"))
                continue
        days.append(d)
        if len(days) >= MAX_NEW_DAYS:
            break
    return {"days": days, "reference": ref, "waiting": waiting, "settled": settled}


# ------------------------------------------------------------------------------------------------ writing the files
def _num(x: Any) -> str:
    if x is None:
        return ""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return ""
    if v != v:
        return ""
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _write_day(nse: Path, kind: str, day: date, cols: List[str], rows: Iterable[List[Any]]) -> None:
    folder = nse / kind / str(day.year)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f".{day:%Y%m%d}.tmp"
    with gzip.open(tmp, "wt", newline="") as g:
        w = csv.writer(g)
        w.writerow(cols)
        w.writerows(rows)
    tmp.rename(folder / f"{day:%Y%m%d}.csv.gz")


def bhav_rows(day: date, rows: List[Dict[str, Any]]) -> List[List[str]]:
    out = []
    for r in rows:
        close, vol = r.get("close"), r.get("volume")
        value = float(close) * float(vol) if close is not None and vol is not None else None
        out.append([day.isoformat(), r["symbol"], r["series"], r.get("isin") or "", _num(r.get("open")), _num(r.get("high")), _num(r.get("low")),
                    _num(close), _num(close), "", _num(vol), _num(value), ""])
    return out


def join(nse: Path) -> None:
    """fetch-nse's own join (it keeps the days of the year files that have no day file), pointed at this folder."""
    from finlit_technicals import fetch
    before = fetch.HERE
    fetch.HERE = nse
    try:
        fetch.join_years("bhav", fetch.COLS)
        fetch.join_years("idx", fetch.IDX_COLS)
    finally:
        fetch.HERE = before


# ------------------------------------------------------------------------------------------------ the indices from Dhan
async def dhan_index_candles(store: Any, start: date, end: date, client: Any = None) -> Dict[str, Any]:
    """{"by_day": {day: [[name, open, high, low, close, volume], ...]}, "missing": [names Dhan gave nothing for], "error": text or None} for the 18 indices,
    from `start` to `end` (both included). Never raises."""
    from .indices import DHAN_INDEX
    out: Dict[str, Any] = {"by_day": {}, "missing": [], "error": None}
    own = client is None
    try:
        if own:
            from .config import get_settings
            from .dhan import DhanClient
            client = DhanClient(get_settings(), getattr(store, "redis", None))
            if not client.configured:
                out["error"] = "Dhan is not set up on this server"
                out["missing"] = list(INDEX_CODES)
                return out
        for name, code in INDEX_CODES.items():
            sid = DHAN_INDEX[code][0]
            try:
                candles = await client.daily(sid, "IDX_I", start, end + timedelta(days=1), "INDEX")
            except Exception as exc:      # noqa: BLE001 - one index's trouble never stops the others
                log.warning("sector feed: Dhan index %s (%s) failed: %s", name, sid, type(exc).__name__)
                candles = []
            got = 0
            for c in candles:
                d = c.get("day")
                if not isinstance(d, date) or not (start <= d <= end) or not c.get("close"):
                    continue
                out["by_day"].setdefault(d, []).append([name, c.get("open"), c.get("high"), c.get("low"), c.get("close"), c.get("volume")])
                got += 1
            if not got:
                out["missing"].append(name)
    except Exception as exc:      # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"[:200]
    finally:
        if own and client is not None:
            try:
                await client.aclose()
            except Exception:     # noqa: BLE001
                pass
    return out


# ------------------------------------------------------------------------------------------------ the whole step
async def bring_up_to_date(store: Any, nse: Path, upto: date, *, index_fn: Optional[Callable[..., Any]] = None) -> Dict[str, Any]:
    """Write every complete session after the folder's newest up to `upto` from the store, and the index closes of every held session that has none,
    then join the year files. {"status": ok | nothing-new | waiting | failed, "message": plain words, "days": [...], "stocks": n, "indexDays": n}.
    Never raises."""
    try:
        return await _bring(store, nse, upto, index_fn or dhan_index_candles)
    except Exception as exc:      # noqa: BLE001 - the build then runs on the files already held, and the result says why
        log.exception("sector feed failed")
        return {"status": "failed", "message": f"FinLit's own price store could not be read ({type(exc).__name__}: {str(exc)[:160]})", "days": []}


async def _bring(store: Any, nse: Path, upto: date, index_fn: Callable[..., Any]) -> Dict[str, Any]:
    held = held_dates(nse, "bhav")
    if not held:
        return {"status": "failed", "message": "the folder holds no stock price files to continue from", "days": []}
    last = max(held)
    res: Dict[str, Any] = {"status": "nothing-new", "from": "FinLit's price store (NSE's end-of-day file and Dhan) and Dhan's index candles",
                           "heldUpTo": last.isoformat(), "days": []}
    written: List[date] = []
    if upto > last:
        async with store.pool.acquire() as conn:
            counts = {r["day"]: int(r["n"]) for r in await conn.fetch(COUNT_SQL, last - timedelta(days=LOOK_BACK_DAYS), upto, list(SERIES))}
        pick = complete_sessions(counts, last, upto)
        res["reference"] = pick["reference"]
        if pick["days"]:
            async with store.pool.acquire() as conn:
                rows = [dict(r) for r in await conn.fetch(ROWS_SQL, pick["days"][0] - timedelta(days=1), pick["days"][-1], list(SERIES))]
            by_day: Dict[date, List[Dict[str, Any]]] = {}
            for r in rows:
                by_day.setdefault(r["day"], []).append(r)
            for d in pick["days"]:
                if by_day.get(d):
                    _write_day(nse, "bhav", d, COLS, bhav_rows(d, by_day[d]))
                    written.append(d)
            res["stocks"] = len(by_day.get(written[-1], [])) if written else 0
            res["nseStocksLastHeld"] = main_board_count(nse, last)
        if pick.get("settled"):
            res["settled"] = [{"day": d.isoformat(), "stocks": n, "of": pick["reference"], "taken": how} for d, n, how in pick["settled"]]
        if pick["waiting"]:
            wd, wn = pick["waiting"]
            res["waiting"] = {"day": wd.isoformat(), "stocks": wn, "of": pick["reference"]}
    res["days"] = [d.isoformat() for d in written]
    # index closes for every held session after the newest index file (the ones just written, and any the NSE download brought without its index file)
    idx_held = held_dates(nse, "idx")
    since = max(idx_held) if idx_held else last - timedelta(days=LOOK_BACK_DAYS)
    need = sorted(d for d in (held_dates(nse, "bhav", since.year) | set(written)) if d > since)
    idx_written: List[date] = []
    if need:
        got = await index_fn(store, need[0], need[-1])
        for d in need:
            rows = got["by_day"].get(d) or []
            if any(r[0] == "NIFTY 50" for r in rows):     # the market's own calendar: no Nifty 50 bar, no session to write
                _write_day(nse, "idx", d, IDX_COLS, [[d.isoformat(), r[0], _num(r[1]), _num(r[2]), _num(r[3]), _num(r[4]), _num(r[5]), "", "", "", ""] for r in rows])
                idx_written.append(d)
        if got.get("missing"):
            res["indexMissing"] = got["missing"]
        if got.get("error"):
            res["indexError"] = got["error"]
    res["indexDays"] = len(idx_written)
    if written or idx_written:
        join(nse)
    newest = max([last] + written)
    if written:
        res["status"] = "ok"
        res["message"] = (f"{len(written)} new session{'s' if len(written) != 1 else ''} from FinLit's price store ({written[0]:%d %b} to {written[-1]:%d %b %Y}, "
                          f"{res.get('stocks', 0)} stocks on the last), index closes for {len(idx_written)} from Dhan")
    elif res.get("waiting"):
        res["status"] = "waiting"
        w = res["waiting"]
        res["message"] = (f"FinLit's price store does not hold the {date.fromisoformat(w['day']):%d %b %Y} session completely yet ({w['stocks']} of about "
                          f"{w['of']} stocks); it is taken at the next run")
    else:
        res["message"] = f"no session after {newest:%d %b %Y} in FinLit's price store yet"
    if res.get("settled"):
        res["message"] += "; " + "; ".join(f"{date.fromisoformat(x['day']):%d %b} was never filled completely ({x['stocks']} of about {x['of']} stocks) and was "
                                         f"{'taken as it is' if x['taken'] == 'written' else 'left out'}" for x in res["settled"])
    if need and len(idx_written) < len(need):
        res["message"] += f"; Dhan gave no Nifty 50 close for {len(need) - len(idx_written)} session(s) ({res.get('indexError') or 'tried again at the next run'})"
    return res
