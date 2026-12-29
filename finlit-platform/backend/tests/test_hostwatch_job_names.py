"""Each host sample names the jobs running in that minute (24 Dec 2026, memory headroom, workspace task #912).

On 23 Dec the minutes of memory pressure (the website's 503s at 21:54 UTC, results at 03:26, ingest at 04:34) could be tied to a job set only
through hourly looks at the supervisor. The website's host watch now reads the supervisor's heartbeat (jobs/signals.BEAT_KEY) each minute and
keeps the running job names in the sample. What must hold: names only, only from a fresh heartbeat, nothing on a missing, stale or broken one,
and the sample is kept either way."""
from __future__ import annotations

import asyncio
import json
import time

from finlit import hostwatch as H
from finlit.jobs.alerts import HEARTBEAT_STALE_S
from finlit.jobs.signals import BEAT_KEY
from test_hostwatch_542 import FakeRedis, fake_proc
from waits import until


class BeatRedis(FakeRedis):
    def __init__(self, beat=None, fail_get=False):
        super().__init__()
        self.beat, self.fail_get = beat, fail_get

    async def get(self, k):
        if self.fail_get:
            raise ConnectionError("down")
        assert k == BEAT_KEY
        return self.beat


def beat(running, age_s=5.0, **extra):
    return json.dumps({"at": time.time() - age_s, "running": running, "pid": 4242, "capacityMb": 800, **extra})


def test_the_key_and_staleness_match_the_supervisor():
    assert H.JOBS_BEAT_KEY == BEAT_KEY
    assert H.JOBS_BEAT_STALE_S == HEARTBEAT_STALE_S


def test_a_fresh_heartbeat_gives_the_sorted_names_only():
    r = BeatRedis(beat(["sectors", "finedge-capture", "own-embed"], aloneTurn={"job": "ai-h2h-check", "needMb": 650}))
    assert asyncio.run(H.running_jobs(r)) == ["finedge-capture", "own-embed", "sectors"]
    assert asyncio.run(H.running_jobs(BeatRedis(beat([])))) == []


def test_nothing_from_a_stale_missing_or_broken_heartbeat():
    assert asyncio.run(H.running_jobs(BeatRedis(beat(["sectors"], age_s=HEARTBEAT_STALE_S + 1)))) is None
    assert asyncio.run(H.running_jobs(BeatRedis(None))) is None
    assert asyncio.run(H.running_jobs(BeatRedis("not json"))) is None
    assert asyncio.run(H.running_jobs(BeatRedis(json.dumps(["sectors"])))) is None
    assert asyncio.run(H.running_jobs(BeatRedis(json.dumps({"running": ["sectors"]})))) is None           # no time: cannot say it is fresh
    assert asyncio.run(H.running_jobs(BeatRedis(json.dumps({"at": time.time(), "running": "sectors"})))) is None
    assert asyncio.run(H.running_jobs(BeatRedis(fail_get=True))) is None


def test_anything_that_is_not_a_plain_job_name_is_left_out():
    r = BeatRedis(beat(["sectors", "Bad Name", "x" * 70, 42, None, "../etc", "world-gdelt", "sectors"]))
    assert asyncio.run(H.running_jobs(r)) == ["sectors", "world-gdelt"]


def test_every_sample_carries_the_job_set_and_a_broken_heartbeat_never_stops_the_watch(tmp_path):
    fake_proc(tmp_path, pswpin=0, total=100, iowait=0, steal=0)

    async def go(r):
        t = asyncio.create_task(H.run(r, H.HostSampler(str(tmp_path)), interval=0.01))
        await until(lambda: r.tries >= 3 or t.done(), what="three samples")
        assert r.tries >= 3 and not t.done()
        t.cancel()

    r = BeatRedis(beat(["finedge-capture", "data-shadow"]))
    asyncio.run(go(r))
    got = [json.loads(x) for x in r.items]
    assert got and all(x["jobs"] == ["data-shadow", "finedge-capture"] for x in got)

    stale = BeatRedis(beat(["sectors"], age_s=HEARTBEAT_STALE_S + 60))
    asyncio.run(go(stale))
    assert stale.items and all("jobs" not in json.loads(x) for x in stale.items)        # a stale heartbeat says nothing about this minute

    broken = BeatRedis(fail_get=True)
    asyncio.run(go(broken))
    assert broken.items and all("jobs" not in json.loads(x) and json.loads(x)["memAvailMb"] == 300 for x in broken.items)
