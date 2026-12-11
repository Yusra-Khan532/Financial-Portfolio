"""The sector build's daily price files from FinLit's own store (finlit/sector_feed.py): NSE's archive refuses the server, so the board stayed on
20 Nov 2026 for two weeks; the same closes are in daily_candles every evening and the index closes come from Dhan."""
import csv
import gzip
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from finlit import sector_feed as sf
from finlit import sector_job as sj

STOCKS = [f"STK{i}" for i in range(10)]
HELD = [date(2026, 11, 16) + timedelta(days=k) for k in range(5)]          # Mon 16 to Fri 20 Nov: what the folder holds (NSE's files)


def weekdays(a: date, b: date):
    d = a
    while d <= b:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


def write_year(path: Path, cols, rows):
    with gzip.open(path, "wt", newline="") as g:
        w = csv.writer(g)
        w.writerow(cols)
        w.writerows(rows)


def make_folder(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in HELD:
        for i, s in enumerate(STOCKS):
            c = 100 + i + (d - HELD[0]).days
            rows.append([d.isoformat(), s, "EQ", f"INE{i:04d}01010", c, c + 1, c - 1, c, c, c - 1, 1000, c * 1000, 50])
        rows.append([d.isoformat(), "SMEONE", "SM", "INE999901010", 10, 10, 10, 10, 10, 10, 5, 50, 1])
    write_year(root / "bhav_2026.csv.gz", sf.COLS, rows)
    write_year(root / "idx_2026.csv.gz", sf.IDX_COLS, [[d.isoformat(), "Nifty 50", 24000, 24100, 23900, 24050, 0, 0, 22, 3.5, 1.2] for d in HELD])
    return root


def candles(upto: date, partial: date = None, k: int = 5):
    """The store's rows (what ROWS_SQL gives) from 1 Nov to `upto`; `partial` holds only `k` stocks (Dhan still filling it)."""
    out = []
    for d in weekdays(date(2026, 11, 2), upto):
        for i, s in enumerate(STOCKS[:k] if d == partial else STOCKS):
            c = 100.0 + i + (d - HELD[0]).days
            out.append({"day": d, "symbol": s, "series": "EQ", "isin": f"INE{i:04d}01010", "open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 2000})
    return out


class Conn:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    async def fetch(self, sql, lo, hi, series):
        self.calls.append(sql)
        got = [r for r in self.rows if lo < r["day"] <= hi and r["series"] in series]
        if sql == sf.COUNT_SQL:
            n = {}
            for r in got:
                n[r["day"]] = n.get(r["day"], 0) + 1
            return [{"day": d, "n": v} for d, v in sorted(n.items())]
        assert sql == sf.ROWS_SQL
        return sorted(got, key=lambda r: (r["day"], r["symbol"]))


class Store:
    redis = None

    def __init__(self, rows):
        self.conn = Conn(rows)

        @asynccontextmanager
        async def acquire():
            yield self.conn
        self.pool = type("P", (), {"acquire": staticmethod(acquire)})()


def dhan(skip_nifty=()):
    asked = []

    async def index_fn(store, start, end):
        asked.append((start, end))
        by_day = {}
        for d in weekdays(start, end):
            by_day[d] = [[name, 25000, 25100, 24900, 25050 + (d - start).days, 0] for name in sf.INDEX_CODES if not (name == "NIFTY 50" and d in skip_nifty)]
        return {"by_day": by_day, "missing": [], "error": None}
    index_fn.asked = asked
    return index_fn


def read(path: Path):
    with gzip.open(path, "rt") as g:
        return list(csv.DictReader(g))


async def test_complete_sessions_after_the_folder_are_written_as_nse_day_files_and_joined(tmp_path):
    nse = make_folder(tmp_path / "nse")
    idx = dhan()
    res = await sf.bring_up_to_date(Store(candles(date(2026, 12, 4), partial=date(2026, 12, 4))), nse, date(2026, 12, 4), index_fn=idx)
    new = [d.isoformat() for d in weekdays(date(2026, 11, 23), date(2026, 12, 3))]
    assert res["status"] == "ok" and res["days"] == new and res["stocks"] == 10 and res["indexDays"] == len(new)
    assert res["waiting"] == {"day": "2026-12-04", "stocks": 5, "of": 10}            # Dhan is still filling Friday: taken at the next run, never half
    assert res["nseStocksLastHeld"] == 10 and "9 new sessions" in res["message"]
    assert (nse / "bhav" / "2026" / "20261203.csv.gz").is_file() and not (nse / "bhav" / "2026" / "20261204.csv.gz").exists()
    rows = read(nse / "bhav_2026.csv.gz")
    days = sorted({r["date"] for r in rows})
    assert days[0] == "2026-11-16" and days[-1] == "2026-12-03"                       # NSE's own days are kept, the store's follow them
    assert any(r["symbol"] == "SMEONE" for r in rows)                                  # the year file's other rows are untouched
    r = next(r for r in rows if r["date"] == "2026-12-03" and r["symbol"] == "STK3")
    assert r["series"] == "EQ" and r["isin"] == "INE000301010" and float(r["close"]) == 120.0 and float(r["last"]) == 120.0
    assert float(r["value"]) == 120.0 * 2000 and r["trades"] == "" and r["prev_close"] == ""
    assert idx.asked == [(date(2026, 11, 23), date(2026, 12, 3))]
    ix = read(nse / "idx_2026.csv.gz")
    assert {r["index"] for r in ix if r["date"] == "2026-12-03"} == set(sf.INDEX_CODES) and any(r["index"] == "Nifty 50" for r in ix)


async def test_the_batch_reads_the_new_days_like_nse_s_own(tmp_path):
    from finlit_technicals.nse import load_bhav, load_indices
    nse = make_folder(tmp_path / "nse")
    await sf.bring_up_to_date(Store(candles(date(2026, 12, 3))), nse, date(2026, 12, 3), index_fn=dhan())
    b = load_bhav(nse)
    assert b["date"].max().date() == date(2026, 12, 3) and (b.groupby("date").size() == 10).all()     # main board only, every day whole
    last = b[b["date"] == "2026-12-03"]
    assert (last["value"] == last["close"] * 2000).all()                                          # traded value: close x volume
    i = load_indices(nse)
    n50 = i[i["name"] == "NIFTY 50"]
    assert n50["date"].max().date() == date(2026, 12, 3) and len(n50) == len(HELD) + 9            # one close a session, old and new
    assert len(i[i["name"] == "NIFTY PRIVATE BANK"]) == 9                                       # the batch's names (sources.INDICES)


async def test_a_second_run_waits_for_the_incomplete_session_then_takes_only_it(tmp_path):
    nse = make_folder(tmp_path / "nse")
    rows = candles(date(2026, 12, 4), partial=date(2026, 12, 4))
    await sf.bring_up_to_date(Store(rows), nse, date(2026, 12, 4), index_fn=dhan())
    again = await sf.bring_up_to_date(Store(rows), nse, date(2026, 12, 4), index_fn=dhan())
    assert again["status"] == "waiting" and again["days"] == [] and "04 Dec 2026" in again["message"] and "5 of about 10" in again["message"]
    idx = dhan()
    done = await sf.bring_up_to_date(Store(candles(date(2026, 12, 4))), nse, date(2026, 12, 4), index_fn=idx)
    assert done["status"] == "ok" and done["days"] == ["2026-12-04"] and idx.asked == [(date(2026, 12, 4), date(2026, 12, 4))]
    nothing = await sf.bring_up_to_date(Store(candles(date(2026, 12, 4))), nse, date(2026, 12, 4), index_fn=dhan())
    assert nothing["status"] == "nothing-new" and "after 04 Dec 2026" in nothing["message"]


async def test_a_session_is_never_written_past_the_expected_one(tmp_path):
    nse = make_folder(tmp_path / "nse")
    res = await sf.bring_up_to_date(Store(candles(date(2026, 12, 4))), nse, date(2026, 11, 25), index_fn=dhan())
    assert res["days"] == ["2026-11-23", "2026-11-24", "2026-11-25"]


async def test_a_session_dhan_gave_no_nifty_close_for_is_asked_again_next_time(tmp_path):
    nse = make_folder(tmp_path / "nse")
    res = await sf.bring_up_to_date(Store(candles(date(2026, 11, 25))), nse, date(2026, 11, 25), index_fn=dhan(skip_nifty={date(2026, 11, 25)}))
    assert res["indexDays"] == 2 and "no Nifty 50 close for 1 session" in res["message"]
    assert not (nse / "idx" / "2026" / "20261125.csv.gz").exists()
    idx = dhan()
    again = await sf.bring_up_to_date(Store(candles(date(2026, 11, 25))), nse, date(2026, 11, 25), index_fn=idx)
    assert idx.asked == [(date(2026, 11, 25), date(2026, 11, 25))] and again["indexDays"] == 1


async def test_a_store_that_cannot_be_read_is_a_sentence_never_an_exception(tmp_path):
    nse = make_folder(tmp_path / "nse")

    class Broken:
        redis = None
        pool = None
    res = await sf.bring_up_to_date(Broken(), nse, date(2026, 12, 4), index_fn=dhan())
    assert res["status"] == "failed" and "could not be read" in res["message"]
    empty = await sf.bring_up_to_date(Store([]), tmp_path / "none", date(2026, 12, 4), index_fn=dhan())
    assert empty["status"] == "failed" and "no stock price files" in empty["message"]


def test_complete_sessions_stop_at_the_first_gap():
    d = [date(2026, 11, 23) + timedelta(days=k) for k in range(4)]
    got = sf.complete_sessions({date(2026, 11, 20): 100, d[0]: 98, d[1]: 40, d[2]: 99}, date(2026, 11, 20), d[3])
    assert got["days"] == [d[0]] and got["waiting"] == (d[1], 40) and got["reference"] == 100


def test_a_short_session_never_stops_the_board_for_good():
    """5 Dec 2026 (owner: "it should not fail now in any condition"): a short session waits while it may still be filled, and is settled once two
    complete sessions follow it: written as it is with half the stocks or more, left out below that. Later sessions are then taken."""
    d = [date(2026, 11, 23) + timedelta(days=k) for k in range(6)]
    start = date(2026, 11, 20)
    one_after = sf.complete_sessions({start: 100, d[0]: 70, d[1]: 99}, start, d[5])
    assert one_after["days"] == [] and one_after["waiting"] == (d[0], 70) and one_after["settled"] == []          # may still be filled: wait
    two_after = sf.complete_sessions({start: 100, d[0]: 70, d[1]: 99, d[2]: 98}, start, d[5])
    assert two_after["days"] == [d[0], d[1], d[2]] and two_after["waiting"] is None and two_after["settled"] == [(d[0], 70, "written")]
    near_empty = sf.complete_sessions({start: 100, d[0]: 12, d[1]: 99, d[2]: 98, d[3]: 40}, start, d[5])
    assert near_empty["days"] == [d[1], d[2]] and near_empty["settled"] == [(d[0], 12, "left out")] and near_empty["waiting"] == (d[3], 40)
    assert sf.complete_sessions({start: 100, d[0]: 98}, start, d[5])["settled"] == []                              # the usual case is unchanged


async def test_dhan_index_candles_maps_the_batch_names_to_dhan_ids_and_never_raises():
    from finlit.indices import DHAN_INDEX
    asked = []

    class Client:
        async def daily(self, sid, segment, start, end, instrument="EQUITY"):
            asked.append((sid, segment, instrument, start, end))
            if sid == DHAN_INDEX["NIFMED"][0]:
                raise RuntimeError("boom")
            return [{"day": start, "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 0}, {"day": end, "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 0}]
    got = await sf.dhan_index_candles(None, date(2026, 12, 1), date(2026, 12, 2), client=Client())
    assert len(asked) == 18 and all(a[1:3] == ("IDX_I", "INDEX") and a[4] == date(2026, 12, 3) for a in asked)     # Dhan's end date is not included
    assert ("13", "IDX_I", "INDEX", date(2026, 12, 1), date(2026, 12, 3)) in asked                                   # NIFTY 50 is Dhan's 13
    assert got["missing"] == ["NIFTY MEDIA"] and [r[0] for r in got["by_day"][date(2026, 12, 1)]].count("NIFTY 50") == 1
    assert date(2026, 12, 3) not in got["by_day"]


def test_every_index_the_batch_reads_has_a_dhan_id():
    from finlit.indices import DHAN_INDEX
    from finlit_technicals.sources import INDICES
    assert {v["nse"].upper() for v in INDICES.values()} == set(sf.INDEX_CODES)
    assert all(code in DHAN_INDEX for code in sf.INDEX_CODES.values())


# ------------------------------------------------------------------------------------------------ in the sector job
IST = timezone(timedelta(hours=5, minutes=30))


async def test_the_job_runs_the_feed_first_and_says_what_it_said_when_still_behind(tmp_path, monkeypatch):
    from finlit import sector_data as sd
    from test_sector_job import env_for, fetch_ok, good_batch, make_nse
    monkeypatch.setattr(sj, "MIN_STOCK_FILES", 1)
    sd.clear_cache()
    make_nse(tmp_path / "nse")
    seen = []

    async def feed(store, nse, expected):
        seen.append((nse, expected))
        return {"status": "waiting", "message": "FinLit's price store does not hold the 29 Oct 2026 session completely yet (5 of about 10 stocks); it is taken at the next run", "days": []}
    now = datetime(2026, 10, 29, 19, 34, tzinfo=IST)
    await sj.refresh(type("S", (), {"redis": None})(), env=env_for(tmp_path), fetch_fn=fetch_ok, batch_fn=good_batch(date_="2026-10-28"), now=now - timedelta(days=1), feed_fn=feed)
    batch = good_batch()
    res = await sj.refresh(type("S", (), {"redis": None})(), env=env_for(tmp_path), fetch_fn=fetch_ok, batch_fn=batch, now=now, feed_fn=feed)
    assert seen[-1] == (tmp_path / "nse", date(2026, 10, 29)) and res["feed"]["status"] == "waiting"
    assert res["status"] == "behind" and "FinLit's price store" in res["reason"] and "5 of about 10" in res["reason"]
    off = []

    async def never(store, nse, expected):
        off.append(1)
        return {"status": "ok", "message": "", "days": []}
    await sj.refresh(type("S", (), {"redis": None})(), env=env_for(tmp_path, SECTOR_SOURCE="nse"), fetch_fn=fetch_ok, batch_fn=batch, now=now, feed_fn=never)
    assert off == []                                                                  # SECTOR_SOURCE=nse: NSE's archive only, as before
