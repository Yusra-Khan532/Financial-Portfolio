"""24 Dec 2026 (for #899; the coordinator, from MEM's host readings): on the 2 GB server the website's pages were pushed into swap while long jobs
ran together (23 Dec 21:52 UTC: finedge-capture, data-shadow and world-gdelt; /api/filings/desk 503 on 4 of 9 calls), although the memory gate
said they fitted. A SECOND long job (bulk or audit) now starts beside a running one only on a calm host: over the last minute fewer than 500
pages a second read back from swap and fewer than 1,000 pushed out, memory pressure "full" under 3% (avg10 and avg60), and MemAvailable at least
250 MB plus the job's weight. The first long job, light jobs, a run-alone turn and the sector build in its own hours are unchanged.
The fixtures are MEM's readings as hostwatch recorded them (rates over about 60 s; avg10 only)."""
from datetime import datetime, timezone

import pytest

from finlit.jobs import resources as R
from finlit.jobs.registry import SECTOR_HOURS, Job
from finlit.jobs.resources import HostCalm, HostReading, calm_verdict
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import Supervisor
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config

UTC = timezone.utc


def minute(swap_in, swap_out, full10, avail, full60=None):
    """Two readings 60 s apart with these rates (pages a second), the pressure and MemAvailable of the second."""
    then = HostReading(t=0.0, swap_in=1_000_000, swap_out=2_000_000)
    now = HostReading(t=60.0, swap_in=1_000_000 + round(swap_in * 60), swap_out=2_000_000 + round(swap_out * 60), full10=full10, full60=full60,
                      avail_mb=avail)
    return then, now


# MEM's readings of 23 Dec 2026 (UTC)
AT_2152 = minute(448.5, 1698.9, 6.80, 456)          # the website pushed out: its RAM 310 -> 137 MB, swap 251 -> 442 MB
AT_2154 = minute(94.1, 426.4, 5.13, 357)
AT_0315 = minute(2421.6, 2440.3, 25.07, 242)        # the 03:00 hour's worst minute: the website's swap at its cap
AT_0322 = minute(1976.0, 2226.7, 17.99, 327)
AT_0326 = minute(633.2, 382.2, 8.03, 321)
CALM_2054 = minute(17.8, 0.0, 0.00, 546)
CALM_2055 = minute(25.1, 0.0, 0.00, 600)


@pytest.mark.parametrize("reading", [AT_2152, AT_2154, AT_0315, AT_0322, AT_0326])
def test_mems_busy_minutes_refuse_a_second_long_job(reading):
    ok, note = calm_verdict(*reading, need_mb=180)
    assert not ok and note.startswith("the host is busy: ")


def test_the_2152_minute_is_refused_by_swap_out_and_the_pressure_spike_not_by_the_handover_three():
    ok, note = calm_verdict(*AT_2152, need_mb=180)
    assert not ok
    assert "swap-out 1699/s" in note and "memory pressure full avg10 6.80%" in note
    assert "swap-in" not in note and "MemAvailable" not in note        # #2338's handover three alone would have let it in


def test_calm_minutes_admit_a_job_that_fits_with_the_reserve():
    for reading in (CALM_2054, CALM_2055):
        ok, note = calm_verdict(*reading, need_mb=180)
        assert ok and note.startswith("the host is calm: "), note
    ok, note = calm_verdict(*CALM_2054, need_mb=300)                       # 546 < 250 + 300
    assert not ok and "MemAvailable 546 MB (at least 550 wanted)" in note


def test_avg60_counts_too_and_the_thresholds_are_the_agreed_ones():
    assert (R.HOST_CALM_SWAPIN_MAX, R.HOST_CALM_SWAPOUT_MAX, R.HOST_CALM_PSI_FULL_MAX, R.HOST_CALM_AVAIL_MIN_MB, R.HOST_CALM_WINDOW_S) == (500, 1000, 3, 250, 60)
    then, now = minute(10, 0, 0.5, 900, full60=3.2)
    assert calm_verdict(then, now, 100)[0] is False


def test_no_minute_of_readings_yet_is_not_calm_and_no_figures_at_all_change_nothing():
    _, now = CALM_2054
    ok, note = calm_verdict(None, now, 100)
    assert not ok and "for a minute first" in note
    assert calm_verdict(None, HostReading(t=0.0), 100) == (True, "no host figures to read")


def test_the_readings_come_from_the_servers_own_files(tmp_path):
    (tmp_path / "pressure").mkdir()
    (tmp_path / "meminfo").write_text("MemTotal: 2000000 kB\nMemAvailable: 466944 kB\n")
    (tmp_path / "pressure" / "memory").write_text("some avg10=9.10 avg60=2.00 avg300=0.50 total=1\nfull avg10=6.80 avg60=1.40 avg300=0.30 total=1\n")
    clock = iter([0.0, 61.0])
    calm = HostCalm(proc=str(tmp_path), clock=lambda: next(clock))
    (tmp_path / "vmstat").write_text("nr_free_pages 1\npswpin 1000\npswpout 2000\n")
    calm.sample()
    (tmp_path / "vmstat").write_text("nr_free_pages 1\npswpin 28000\npswpout 104000\n")
    ok, note = calm.verdict(180)
    busy = note.split("busy: ")[1]
    assert not ok and "swap-out 1672/s" in busy and "avg10 6.80%" in busy                  # (28000-1000)/61 = 443 in: under 500, so not named
    assert "swap-in" not in busy and "avg60" not in busy and "MemAvailable" not in busy
    r = R.read_host(0.0, str(tmp_path))
    assert (r.swap_in, r.swap_out, r.full10, r.full60, r.avail_mb) == (28000, 104000, 6.80, 1.40, 456)


# ------------------------------------------------------------------------------------------------ the supervisor
DAY = datetime(2026, 12, 24, 6, 0, tzinfo=UTC)       # 11:30 IST: a weekday, market hours, outside the sector job's hours


class CalmResources(FakeResources):
    def __init__(self, calm: bool, free_mb: int = 900) -> None:
        super().__init__(free_mb)
        self.calm, self.asked, self.samples = calm, [], 0

    def host_sample(self):
        self.samples += 1

    def host_calm(self, need_mb):
        self.asked.append(need_mb)
        return (True, "the host is calm: test") if self.calm else (False, "the host is busy: swap-out 1699/s (under 1000 wanted)")


FLAGS = {"late": False}


def make(jobs, calm, now=DAY):
    clock = FakeClock(now)
    sup = Supervisor(jobs=jobs, state=MemoryState(), runner=FakeRunner(clock), resources=CalmResources(calm), signals=FakeSignals(),
                     pause=FakePause(), clock=clock, config=config(boot_delay_s=0), env={}, probes={"w": _yes, "later": _later})
    return sup


async def _yes():
    return True


async def _later():
    return FLAGS["late"]


def bulk(name="bulky", **kw):
    return Job(name, (name,), cls="bulk", priority=20, weight_mb=200, probe="w", min_gap_min=1, **kw)


def audit(name="checker", probe="w"):
    return Job(name, (name,), cls="audit", priority=30, weight_mb=150, probe=probe, min_gap_min=1, catchup=False)


def light(name="quick"):
    return Job(name, (name,), cls="light", priority=40, weight_mb=60, probe="w", min_gap_min=1)


@pytest.mark.asyncio
async def test_on_a_busy_host_the_second_long_job_waits_and_says_why():
    FLAGS["late"] = False
    sup = make([bulk(), audit(probe="later"), light()], calm=False)
    await sup.step()
    assert sorted(sup.runner.started) == ["bulky", "quick"]                   # the first long job and the light one start as before
    FLAGS["late"] = True                                                       # now a second long job is due
    sup._probe_cache.clear()
    plan = await sup.plan()
    why = plan.blocked["checker"]
    assert why.startswith("waiting for a calm host before a second long job beside bulky (the host is busy: swap-out 1699/s")
    assert sup.resources.samples >= 2 and sup.resources.asked == [150]        # a reading every tick


@pytest.mark.asyncio
async def test_on_a_calm_host_the_second_long_job_starts():
    sup = make([bulk(), audit()], calm=True)
    await sup.step()
    assert sorted(sup.runner.started) == ["bulky", "checker"] and len(sup.resources.asked) == 1     # the second one was asked, and admitted


@pytest.mark.asyncio
async def test_a_lone_long_job_is_never_asked():
    sup = make([audit()], calm=False)
    await sup.step()
    assert sup.runner.started == ["checker"] and sup.resources.asked == []


@pytest.mark.asyncio
async def test_the_sector_build_in_its_own_hours_is_not_held():
    morning = datetime(2026, 12, 23, 22, 30, tzinfo=UTC)                     # 04:00 IST on 24 Dec: the sector job's start hours
    FLAGS["late"] = False
    sectors = Job("sectors", ("refresh-sectors",), cls="bulk", priority=13, weight_mb=300, time_rule=SECTOR_HOURS, probe="later", min_gap_min=1, catchup=False)
    sup = make([audit(), sectors], calm=False, now=morning)
    await sup.step()
    assert sup.runner.started == ["checker"]                                   # an audit is running
    FLAGS["late"] = True
    sup._probe_cache.clear()
    sup.clock.advance(seconds=60)
    await sup.step()
    assert sup.runner.started == ["checker", "sectors"] and sup.resources.asked == []    # the second long job, on a busy host, never asked


def capture():
    return Job("finedge-capture", ("capture-finedge",), cls="audit", priority=90, weight_mb=180, behind_probe="finedge-capture-behind",
               probe="w", min_gap_min=1)


@pytest.mark.asyncio
async def test_the_capture_in_its_own_audit_place_is_never_held_but_its_extra_place_waits_for_a_calm_host():
    sup = make([bulk(), capture()], calm=False)
    await sup.step()
    assert "finedge-capture" in sup.runner.started and 180 not in sup.resources.asked      # its own audit place: never asked, never held
    shadow = Job("data-shadow", ("data-shadow",), cls="audit", priority=60, weight_mb=100, probe="w", min_gap_min=1)

    async def behind():
        return True
    sup = make([shadow, capture()], calm=False)
    sup.probes["finedge-capture-behind"] = behind
    await sup.step()
    assert sup.runner.started == ["data-shadow"]                                # the extra place beyond the lane's cap waits on a busy host
    plan = await sup.plan()
    assert plan.blocked["finedge-capture"].startswith("waiting for a calm host before a second long job beside data-shadow")
    sup.resources.calm = True
    sup.clock.advance(seconds=60)
    await sup.step()
    assert sup.runner.started == ["data-shadow", "finedge-capture"]             # and takes it at the first calm minute


@pytest.mark.asyncio
async def test_a_busy_host_never_stops_a_job_from_running_it_waits_for_the_first_one_to_finish():
    FLAGS["late"] = False
    sup = make([bulk(), audit(probe="later")], calm=False)
    await sup.step()
    FLAGS["late"] = True
    sup._probe_cache.clear()
    sup.clock.advance(seconds=60)
    await sup.step()
    assert sup.runner.started == ["bulky"]                                      # held while bulky runs on a busy host
    sup.runner.of("bulky").finish(0)
    sup.clock.advance(seconds=60)
    await sup.step()
    sup.clock.advance(seconds=60)
    await sup.step()
    assert sup.runner.started[:2] == ["bulky", "checker"]                        # bulky done: alone now, never asked, it runs (as a run-alone turn would)


class BrokenResources(CalmResources):
    def host_sample(self):
        raise OSError("no /proc here")

    def host_calm(self, need_mb):
        raise OSError("no /proc here")


@pytest.mark.asyncio
async def test_an_unreadable_host_fails_open_the_job_is_admitted_and_the_reason_logged(caplog, tmp_path):
    clock = FakeClock(DAY)
    sup = Supervisor(jobs=[bulk(), audit()], state=MemoryState(), runner=FakeRunner(clock), resources=BrokenResources(False), signals=FakeSignals(),
                     pause=FakePause(), clock=clock, config=config(boot_delay_s=0), env={}, probes={"w": _yes})
    with caplog.at_level("WARNING", logger="finlit.jobs"):
        await sup.step()
    assert sorted(sup.runner.started) == ["bulky", "checker"]                     # never stuck
    assert "host-calm check unavailable for" in caplog.text and "admitted" in caplog.text
    calm = HostCalm(proc=str(tmp_path / "missing"))                                # no /proc files at all: no figures, admitted
    assert calm.verdict(180) == (True, "no host figures to read")
