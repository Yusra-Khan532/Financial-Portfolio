"""The jobs container's long-running processes trim their heap too (23 Dec 2026, memory headroom, workspace task #912).

The morning jobs wait on the server's free memory: jobs/resources.free_memory_mb is the smaller of the container's room and MemAvailable less
250 MB, and at 04:21 UTC on 23 Dec MemAvailable 301 MB gave exactly the logged "51 MB free". The jobs container's idle baseline (about 357 MB)
is part of that RAM: three Python processes run for its whole life (deploy/scheduler.sh). What must hold: only those three start the
background trim, never a job; it runs in a daemon thread at its cadence and logs what came back; and it does nothing when switched off."""
from __future__ import annotations

import logging
import threading
import time

from finlit import memtrim
from finlit.worker import build_parser, resident


def args_of(*argv):
    return build_parser().parse_args(list(argv))


def test_only_the_three_resident_commands_trim():
    assert resident(args_of("supervise")) == "supervise"
    assert resident(args_of("drain-queue", "--loop")) == "drain-queue"
    assert resident(args_of("refresh-commodities", "--loop")) == "refresh-commodities"
    assert resident(args_of("supervise", "--once")) is None          # one pass: a short process
    assert resident(args_of("drain-queue")) is None                  # without --loop it is a job that ends
    assert resident(args_of("refresh-commodities")) is None
    for job in (("ingest",), ("refresh-macro-outlook",), ("audit-data",)):
        try:
            assert resident(args_of(*job)) is None
        except SystemExit:                                            # a command with required arguments: not a resident one either way
            pass


def test_the_background_trim_runs_in_a_daemon_thread_and_logs_what_came_back(monkeypatch, caplog):
    calls = []

    def fake_trim():
        calls.append(threading.current_thread().name)
        memtrim.TOTAL["n"] += 1
        memtrim.TOTAL["mb"] += 2.0
        return {"freedMb": 2.0, "ms": 1.0, "at": 0}

    monkeypatch.setattr(memtrim, "trim", fake_trim)
    monkeypatch.setattr(memtrim, "TOTAL", {"mb": 0.0, "n": 0})
    monkeypatch.setitem(memtrim._fn, "f", lambda n: 0)
    stop = threading.Event()
    try:
        with caplog.at_level(logging.INFO, logger="test.memtrim"):
            t = memtrim.start_background("supervise", every=0.01, log=logging.getLogger("test.memtrim"), stop=stop)
            assert t is not None and t.daemon and t.name == "memtrim-supervise"
            deadline = time.time() + 5
            while len(calls) < 3 and time.time() < deadline:
                time.sleep(0.01)
    finally:
        stop.set()
        t.join(timeout=5)
    assert not t.is_alive()                                           # the thread ends when told: nothing leaks into other tests
    assert len(calls) >= 3 and all(n == "memtrim-supervise" for n in calls)
    assert any("memtrim supervise: freed 2.0 MB" in r.getMessage() and "MB in RAM+swap" in r.getMessage() for r in caplog.records)


def test_switched_off_or_without_malloc_trim_no_thread_starts(monkeypatch):
    monkeypatch.setitem(memtrim._fn, "f", lambda n: 0)
    assert memtrim.start_background("supervise", every=0) is None
    monkeypatch.setitem(memtrim._fn, "f", None)
    assert memtrim.start_background("supervise", every=60) is None


def test_main_starts_it_right_after_reading_the_command_line():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "finlit" / "worker.py").read_text()
    body = src[src.index("async def main(argv"):]
    head = body[: body.index("settings = settings or get_settings()")]
    assert "label = resident(args)" in head and "memtrim.start_background(label, log=log)" in head
