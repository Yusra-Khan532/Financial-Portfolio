"""Task #659, fault 4: Weekly base read 0 on two nights. The three-year candle read is chunked and retried; a failed read never empties the
Weekly base list (the last good one is kept and dated); the run records how the read went."""
import asyncio

import asyncpg

from finlit.presets import patterns


class _Bulk:
    def __init__(self, fail_chunks=(), transient_once=()):
        self.calls = []
        self.fail_chunks = set(fail_chunks)
        self.transient_once = set(transient_once)

    async def __call__(self, store, syms, days):
        self.calls.append(list(syms))
        key = syms[0]
        if key in self.transient_once:
            self.transient_once.discard(key)
            raise asyncpg.exceptions.ConnectionDoesNotExistError("gone")
        if key in self.fail_chunks:
            raise RuntimeError("bad")
        return {s: f"series-{s}" for s in syms}


def _run(monkeypatch, bulk, syms, chunk=2):
    from finlit import candles
    monkeypatch.setattr(candles, "bulk", bulk)
    return asyncio.run(patterns.read_long(object(), syms, chunk=chunk, pause_s=0))


def test_read_long_chunks_and_retries(monkeypatch):
    bulk = _Bulk(transient_once={"A"})
    got, failed, err = _run(monkeypatch, bulk, ["A", "B", "C", "D", "E"])
    assert set(got) == {"A", "B", "C", "D", "E"} and not failed and err is None
    assert [len(c) for c in bulk.calls] == [2, 2, 2, 1]          # the first chunk tried again after the dropped connection


def test_read_long_failed_chunk_is_named(monkeypatch):
    got, failed, err = _run(monkeypatch, _Bulk(fail_chunks={"C"}), ["A", "B", "C", "D", "E"])
    assert set(got) == {"A", "B", "E"} and failed == {"C", "D"} and err == "RuntimeError"


def test_keep_held_carries_last_good_list():
    prev = {"as_of": "2026-12-16", "scans": {"weekly_base": {"TCS": {"x": 1}}, "vcp": {"INFY": {}}}}
    found = {"as_of": "2026-12-17", "scans": {"weekly_base": {}, "vcp": {"HCLTECH": {}}}, "held": {"weekly_base": "why"}}
    out = patterns.keep_held(found, prev)
    assert out["scans"]["weekly_base"] == {"TCS": {"x": 1}} and out["heldAsOf"] == {"weekly_base": "2026-12-16"}
    assert out["scans"]["vcp"] == {"HCLTECH": {}}                 # other lists are tonight's
    # held a second night: the date stays the night the list was really found
    again = patterns.keep_held({"as_of": "2026-12-18", "scans": {"weekly_base": {}}, "held": {"weekly_base": "why"}}, out)
    assert again["heldAsOf"] == {"weekly_base": "2026-12-16"}


def test_keep_held_without_held_is_unchanged():
    found = {"as_of": "2026-12-17", "scans": {"weekly_base": {"A": {}}}}
    assert patterns.keep_held(found, {"scans": {"weekly_base": {"B": {}}}}) == {"as_of": "2026-12-17", "scans": {"weekly_base": {"A": {}}}}
