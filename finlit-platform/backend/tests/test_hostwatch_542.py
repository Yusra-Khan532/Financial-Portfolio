"""Task #542 rework (18 Dec 2026): the server's memory, swap, CPU and disk waits, read once a minute from /proc (finlit/hostwatch.py)."""
import asyncio
import json
from datetime import datetime, timezone

from finlit import hostwatch as H
from waits import until

MEM = "MemTotal:        2000000 kB\nMemAvailable:     307200 kB\nSwapTotal:       2097152 kB\nSwapFree:        1048576 kB\n"
PSI_CPU = "some avg10=12.50 avg60=3.00 avg300=1.00 total=1\n"
PSI_MEM = "some avg10=30.00 avg60=1.00 avg300=1.00 total=1\nfull avg10=8.25 avg60=1.00 avg300=1.00 total=1\n"
PSI_IO = "some avg10=40.00 avg60=1.00 avg300=1.00 total=1\nfull avg10=22.00 avg60=1.00 avg300=1.00 total=1\n"


def fake_proc(tmp_path, pswpin, total, iowait, steal):
    (tmp_path / "pressure").mkdir(exist_ok=True)
    (tmp_path / "meminfo").write_text(MEM)
    (tmp_path / "vmstat").write_text(f"nr_free_pages 1\npswpin {pswpin}\npswpout 10\n")
    user = total - iowait - steal
    (tmp_path / "stat").write_text(f"cpu  {user} 0 0 0 {iowait} 0 0 {steal} 0 0\ncpu0 1 2 3\n")
    (tmp_path / "loadavg").write_text("3.40 2.00 1.00 2/300 999\n")
    (tmp_path / "pressure" / "cpu").write_text(PSI_CPU)
    (tmp_path / "pressure" / "memory").write_text(PSI_MEM)
    (tmp_path / "pressure" / "io").write_text(PSI_IO)


def test_a_sample_reads_memory_swap_load_and_pressure_and_rates_need_two_readings(tmp_path):
    fake_proc(tmp_path, pswpin=1000, total=10000, iowait=0, steal=0)
    s = H.HostSampler(str(tmp_path))
    first = s.sample(now=0.0, wall=datetime(2026, 12, 17, 18, 32, tzinfo=timezone.utc))
    assert first["memAvailMb"] == 300 and first["swapUsedMb"] == 1024 and first["load1"] == 3.4
    assert first["cpuSome"] == 12.5 and first["memSome"] == 30.0 and first["memFull"] == 8.25 and first["ioFull"] == 22.0
    assert "cpuFull" not in first and "swapInPerS" not in first and first["t"] == "2026-12-17T18:32:00+00:00"
    fake_proc(tmp_path, pswpin=13000, total=16000, iowait=1500, steal=300)
    second = s.sample(now=60.0)
    assert second["swapInPerS"] == 200.0 and second["swapOutPerS"] == 0.0
    assert second["cpuIoWaitPct"] == 25.0 and second["cpuStealPct"] == 5.0
    assert set(H.under_pressure(second)) == {"memFull", "ioFull", "swapInPerS"}


def test_missing_files_leave_figures_out_instead_of_failing(tmp_path):
    s = H.HostSampler(str(tmp_path / "nothing"))
    assert set(s.sample(now=0.0)) == {"t"} and set(s.sample(now=60.0)) == {"t"}


def test_summary_names_the_worst_minute_and_counts_minutes_under_pressure():
    rows = [{"t": "b", "memAvailMb": 900, "ioFull": 1.0}, {"t": "a", "memAvailMb": 120, "ioFull": 35.0, "swapInPerS": 500.0}]
    out = H.summary(rows)
    assert out["latest"]["t"] == "b" and out["samples"] == 2 and out["minutesUnderPressure"] == 1
    assert out["worst"]["ioFull"] == {"value": 35.0, "t": "a"} and out["worst"]["memAvailMbLowest"] == {"value": 120, "t": "a"}
    assert out["recentPressure"] == [{"t": "a", "over": ["ioFull", "swapInPerS"]}]
    assert H.summary([])["latest"] is None


class FakeRedis:
    def __init__(self, fail=False):
        self.items, self.fail, self.tries = [], fail, 0

    async def lpush(self, k, v):
        self.tries += 1
        if self.fail:
            raise ConnectionError("down")
        self.items.insert(0, v)

    async def ltrim(self, k, a, b):
        self.items = self.items[a:b + 1]

    async def lrange(self, k, a, b):
        return self.items[a:b + 1]


def test_the_watch_keeps_samples_newest_first_and_a_redis_error_never_ends_it(tmp_path):
    fake_proc(tmp_path, pswpin=0, total=100, iowait=0, steal=0)

    async def go(r):
        t = asyncio.create_task(H.run(r, H.HostSampler(str(tmp_path)), interval=0.01))
        await until(lambda: r.tries >= 3 or t.done(), what="three samples tried")   # (before: a fixed 0.08 s, which a slow run could pass with none)
        assert r.tries >= 3 and not t.done()                                    # still running after three tries (with fail=True, three errors)
        t.cancel()

    r = FakeRedis()
    asyncio.run(go(r))
    got = asyncio.run(H.recent(r))
    assert len(got) >= 2 and all(json.loads(json.dumps(x))["memAvailMb"] == 300 for x in got)
    asyncio.run(go(FakeRedis(fail=True)))   # every lpush fails: the task is still running when cancelled


def test_the_public_hour_gives_the_samples_and_the_minutes_under_pressure():
    rows = [{"t": "b", "memAvailMb": 900}, {"t": "a", "memAvailMb": 120, "memFull": 9.0}]
    out = H.public(rows)
    assert out["samples"] == rows and out["minutesUnderPressure"] == 1 and out["limits"] == H.LIMITS
