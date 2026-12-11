"""Saved index answers are kept compressed in Redis (11 Dec 2026).

On the live server Redis was full (250 MB of its 256 MB) with only 2,601 keys: the five-year index histories (idx:val, idx:px, about 550 of them) were
kept as plain JSON of about 250 KB each, so Redis kept throwing answers out (281,654 evictions, 63% found) and most of what it held sat in swap.
These tests pin the compressed copy and prove every reader of the shared copies still reads it, and still reads a plain copy saved before the change.
"""
from __future__ import annotations

import json
import time
from datetime import date, timedelta
from types import SimpleNamespace

from finlit import indices
from test_indices import FakeRedis


def _five_years(code: str = "NIF500"):
    d, c, rows = date(2021, 12, 1), 17000.0, []
    for i in range(1250):
        d += timedelta(days=1)
        c *= 1.0004 if i % 3 else 0.9993
        rows.append({"index_symbol": code, "quote_date": d.isoformat() + "T00:00:00", "open_price": round(c * 0.99, 2), "high_price": round(c * 1.01, 2),
                     "low_price": round(c * 0.98, 2), "close_price": round(c, 2), "volume": 400000000 + i, "turnover": 12345.67 + i})
    return {"rows": rows}


def _app():
    return SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(redis=FakeRedis()), settings=SimpleNamespace()))


def test_pack_and_read_round_trip_and_the_copy_is_a_fraction_of_the_plain_text():
    v = _five_years()
    packed = indices.pack_saved(v, t=123.0)
    plain = json.dumps({"t": 123.0, "v": v}).encode()
    assert indices.read_saved(packed) == {"t": 123.0, "v": v}
    assert len(packed) * 4 < len(plain), (len(packed), len(plain))   # 5-year rows: about 250 KB plain, about 45 KB kept


def test_a_plain_copy_saved_before_the_change_still_reads():
    v = {"rows": [{"quote_date": "2026-12-10", "close_price": 25000.5}]}
    as_bytes = json.dumps({"t": 1.0, "v": v}).encode()
    assert indices.read_saved(as_bytes) == {"t": 1.0, "v": v}
    assert indices.read_saved(as_bytes.decode()) == {"t": 1.0, "v": v}
    assert indices.read_saved(None) is None and indices.read_saved(b"") is None


async def test_the_shared_cache_keeps_the_answer_compressed_and_serves_it_back():
    app, calls, v = _app(), [], _five_years()

    async def fetch():
        calls.append(1)
        return v

    got = await indices._cached(app, "idx:px:NIF500", 3600, fetch)
    kept = app.state.store.redis.d["idx:px:NIF500"]
    assert got == v and calls == [1]
    # the check that would have caught the full Redis: the kept copy is not plain JSON and is far smaller than it
    assert isinstance(kept, bytes) and kept[:1] not in (b"{", b"[")
    assert len(kept) * 4 < len(json.dumps({"t": 0, "v": v}).encode())
    assert await indices._cached(app, "idx:px:NIF500", 3600, fetch) == v and calls == [1]   # served from the copy, no second provider call


async def test_an_old_plain_copy_is_served_and_refreshed_into_the_compressed_form():
    app, v = _app(), {"rows": [{"quote_date": "2026-12-10", "close_price": 1.0}]}
    app.state.store.redis.d["idx:val:NIF50"] = json.dumps({"t": time.time() - 10 * 3600, "v": v}).encode()   # stale, plain

    async def fetch():
        return {"rows": [{"quote_date": "2026-12-11", "close_price": 2.0}]}

    assert await indices._cached(app, "idx:val:NIF50", 6 * 3600, fetch) == v       # the saved answer at once
    await indices._refresh(app, "idx:val:NIF50", fetch)                             # what the background refresh does
    assert indices.read_saved(app.state.store.redis.d["idx:val:NIF50"])["v"]["rows"][0]["close_price"] == 2.0
    assert app.state.store.redis.d["idx:val:NIF50"][:1] != b"{"


async def test_every_other_reader_of_the_shared_index_copy_reads_the_compressed_form():
    from finlit import leadership
    from finlit.lab import scanner
    from finlit.presets import history, patterns
    from finlit.world.offload import analog_tasks

    v = _five_years()
    store = SimpleNamespace(redis=FakeRedis())
    for code in ("NIF500", "NIF50", "NIFIT"):
        store.redis.d[f"idx:px:{code}"] = indices.pack_saved(v)

    bench = await patterns._bench_map(store, "NIF500")
    assert bench and len(bench) == 1250 and bench[max(bench)] == v["rows"][-1]["close_price"]

    p = await leadership._index_prices(store, None, "NIFIT")
    assert p is not None and len(p) > 200

    closes = await scanner.nifty(store)
    assert closes and len(closes) > 200

    days = [date(2026, 1, 5) + timedelta(days=i) for i in range(3)]
    got = await analog_tasks.bench_series(store, days)
    assert got and "idx:px:NIF500" in json.dumps(got, default=str)

    assert await history.ensure_bench(store, None) is True


async def test_the_screen_history_writer_keeps_its_copy_compressed(monkeypatch):
    from finlit.presets import history

    v = _five_years()

    async def levels(app, code):
        return v

    monkeypatch.setattr(indices, "_fetch_levels", levels)
    store = SimpleNamespace(redis=FakeRedis())
    assert await history.ensure_bench(store, SimpleNamespace()) is True
    kept = store.redis.d["idx:px:NIF500"]
    assert kept[:1] != b"{" and indices.read_saved(kept)["v"] == v
