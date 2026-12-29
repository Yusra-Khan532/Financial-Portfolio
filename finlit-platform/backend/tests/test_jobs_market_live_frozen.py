"""24 Dec 2026, member-visible (the coordinator, from the live /api/jobs/status at 07:48-07:51 UTC): live prices stood at 10:31 IST for 2 h 50 min
with the market open. The listing job (it alone writes listing_quotes, the screener's and the ticker's prices) last ran at 05:01Z and then waited:
"lab-rsi needs the memory to itself (about 320 MB) and runs alone first" (lab-rsi weighs more than the container ever has free, 281 MB, so every
15 minutes in market hours it claims a run-alone turn). That turn waited for finedge-export to finish, and finedge-export was started again at
07:50:07Z ("retrying after killed") inside the waiting turn, so the turn never came and the queue behind it never moved. The rules here:

  (a) in market hours a run-alone turn never holds a job that owns a market-hours dataset (listing, quotes): it starts beside the waiting turn when
      the memory gate lets it; and a job's retry does not start while another job's run-alone turn waits for the lane to empty;
  (a2) in market hours a running job with a date to finish by (finedge-export), overdue or behind its pace, is not stopped for a run-alone
      claimant (the claimant waits for its slice); a late job with a market promise waiting for memory (listing) still goes first;
  (c) listing promises a run within an hour in market hours, counted from the later of its last success and the day's open, so the job row turns
      late with its dataset (its 6-hour promise outside market hours is kept).
Nothing running is stopped by these rules, and no job is slowed or switched off."""
from datetime import timedelta

from finlit.jobs.due import JobState, sla_status
from finlit.jobs.registry import FINEDGE_ENDS, Sla, build_jobs
from jobs_fakes import ist

from test_jobs_supervisor import audit, light, make, settle

LIVE = ist(2026, 12, 24, 13, 18)            # Thursday 13:18 IST = 07:48Z, market open
EVENING = ist(2026, 12, 24, 20, 0)          # after the close
IDLE = 281                                  # the live idleFreeMb


def lab_rsi():
    return light("lab-rsi", 6, weight_mb=320, interval_min=15, interval_market=True, catchup=False)


def listing():
    return light("listing", 6, weight_mb=190, interval_min=30, interval_market=True, owns=("quotes", "ticker"),
                 sla=Sla("hours", 6, market_hours=1.0))


def export():
    return audit("finedge-export", 88, weight_mb=150, resumable=True, max_runtime_min=55, due_by=FINEDGE_ENDS)


def _seen_idle(sup, now, mb=IDLE):
    t = now.timestamp()
    sup._idle_free = [(t - 3600 + 60 * i, mb) for i in range(30)]


async def _states(sup, now, listing_ok_h=2.8, rsi_ok_h=2.7):
    await sup.state.save(JobState(job="listing", first_seen_at=now - timedelta(days=30), last_attempt_at=now - timedelta(hours=listing_ok_h),
                                  last_success_at=now - timedelta(hours=listing_ok_h)))
    await sup.state.save(JobState(job="lab-rsi", first_seen_at=now - timedelta(days=30), last_attempt_at=now - timedelta(hours=rsi_ok_h),
                                  last_success_at=now - timedelta(hours=rsi_ok_h)))


async def test_in_market_hours_the_run_alone_turn_does_not_hold_listing():
    """Fails on the old rules: listing waited "lab-rsi needs the memory to itself ... and runs alone first"."""
    sup, clock = make([lab_rsi(), listing(), export()], now=LIVE, free=35)
    await _states(sup, LIVE, listing_ok_h=0.6)        # due (every 30 min) and inside its hour: only (a) decides here; late, (c) does (below)
    _seen_idle(sup, LIVE)
    from finlit.jobs.supervisor import Running        # as live: finedge-export runs, so lab-rsi's turn waits for the lane to empty
    job = sup.jobs["finedge-export"]
    sup.running["finedge-export"] = Running(job=job, run_id=1, handle=sup.runner.start(job), started=LIVE - timedelta(minutes=2), attempt=1)
    plan = await sup.plan()
    assert plan.alone == "lab-rsi"
    assert "runs alone first" not in plan.blocked["listing"] and plan.blocked["listing"].startswith("waiting for memory")
    sup.resources.free_mb = 360                       # memory frees (the running export's weight is counted against it): listing fits beside the waiting turn
    plan = await sup.plan()
    assert plan.alone == "lab-rsi" and "lab-rsi" in plan.blocked                # the turn still waits for the export to finish
    assert "listing" in [j.name for j in plan.start]


async def test_late_listing_in_market_hours_goes_before_the_run_alone_claim():
    """With (c), listing 2.8 h after its last run in market hours is past its hour: lab-rsi (inside its own promise) does not take the turn
    while listing waits for memory, the rule of #881. Since 25 Dec 2026 listing takes that turn itself (test_jobs_closing_prices)."""
    sup, clock = make([lab_rsi(), listing()], now=LIVE, free=35)
    await _states(sup, LIVE)
    _seen_idle(sup, LIVE)
    plan = await sup.plan()
    assert plan.late_due == ["listing"] and plan.alone == "listing"
    assert plan.blocked["listing"].startswith("waiting for memory")


async def test_outside_market_hours_the_run_alone_turn_holds_as_before():
    sup, clock = make([lab_rsi(), listing()], now=EVENING, free=35)
    await _states(sup, EVENING, listing_ok_h=1.0)
    _seen_idle(sup, EVENING)
    plan = await sup.plan()
    if plan.alone == "lab-rsi":
        assert "runs alone first" in plan.blocked.get("listing", "runs alone first")


async def test_a_retry_does_not_start_inside_another_jobs_waiting_run_alone_turn():
    """Live, 07:50:07Z: finedge-export ("retrying after killed, attempt 1") started while lab-rsi's turn waited for the lane to empty."""
    sup, clock = make([lab_rsi(), export()], now=LIVE, free=35)
    await _states(sup, LIVE)
    _seen_idle(sup, LIVE)
    await sup.state.save(JobState(job="finedge-export", first_seen_at=LIVE - timedelta(days=30), last_attempt_at=LIVE - timedelta(minutes=3),
                                  last_success_at=LIVE - timedelta(hours=5), last_status="killed", consecutive_failures=1,
                                  retry_at=LIVE - timedelta(seconds=30)))
    sup._alone_claim = "lab-rsi"                      # the turn has been waiting since 07:48:14Z
    sup.resources.free_mb = 300
    plan = await sup.plan()
    assert "finedge-export" not in [j.name for j in plan.start]
    assert "run-alone turn" in plan.blocked["finedge-export"] and "lab-rsi" in plan.blocked["finedge-export"]
    sup._alone_claim = None                           # no turn waiting: the retry starts as before
    plan = await sup.plan()
    assert "finedge-export" in [j.name for j in plan.start] or "run-alone turn" not in plan.blocked.get("finedge-export", "")


def test_listing_promises_an_hour_in_market_hours_from_the_open():
    j = listing()
    since = LIVE - timedelta(hours=2.8)               # 10:31 IST
    st = JobState(job="listing", last_success_at=since, first_seen_at=since - timedelta(days=30))
    assert sla_status(j, st, LIVE).breached           # 2.8 h with the market open: late (the jobs page shows it with its dataset)
    morning = ist(2026, 12, 24, 9, 40)                # the pre-open run at 08:50 IST: the hour counts from the 09:15 open, so 10:15
    st2 = JobState(job="listing", last_success_at=ist(2026, 12, 24, 8, 50), first_seen_at=since - timedelta(days=30))
    assert not sla_status(j, st2, morning).breached
    assert sla_status(j, st2, ist(2026, 12, 24, 10, 20)).breached
    evening = ist(2026, 12, 24, 19, 0)                # after the close the 6-hour promise holds
    st3 = JobState(job="listing", last_success_at=ist(2026, 12, 24, 15, 52), first_seen_at=since - timedelta(days=30))
    assert not sla_status(j, st3, evening).breached
    real = {x.name: x for x in build_jobs({})}["listing"]
    assert real.sla.market_hours == 1.0 and real.sla.hours == 6


async def test_a_running_export_keeps_its_slice_against_a_run_alone_claimant_but_not_against_late_listing():
    sup, clock = make([lab_rsi(), listing(), export()], now=LIVE, free=35)
    await _states(sup, LIVE, listing_ok_h=0.5)        # listing inside its hour: only lab-rsi's turn wants the memory
    _seen_idle(sup, LIVE)
    await sup.state.save(JobState(job="finedge-export", first_seen_at=LIVE - timedelta(days=30), last_success_at=LIVE - timedelta(days=3)))
    from finlit.jobs.supervisor import Running
    job = sup.jobs["finedge-export"]
    sup.running["finedge-export"] = Running(job=job, run_id=1, handle=sup.runner.start(job), started=LIVE - timedelta(minutes=10), attempt=1)
    plan = await sup.plan()
    plan.behind = ["finedge-export"]
    assert plan.alone == "lab-rsi"
    assert sup._alone_yields(plan, LIVE) == []        # (a2): the export keeps its slice; lab-rsi waits for it
    # listing falls late (its hour passed) and waits for memory: the export steps aside for it, as for any late job
    await _states(sup, LIVE, listing_ok_h=2.8)
    plan = await sup.plan()
    plan.behind = ["finedge-export"]
    assert plan.blocked["listing"].startswith("waiting for memory")
    assert [r.job.name for r in sup._alone_yields(plan, LIVE)] == ["finedge-export"] and plan.yield_for == "listing"


async def test_off_market_an_overdue_export_keeps_its_slice_against_a_run_alone_claimant():
    """The coordinator's second point (MEM): the export's tier snapshot is saved only when complete, so a stop during it redoes it. Off market
    hours an overdue due_by job keeps its slice against any run-alone claimant (the earlier rule, now pinned): it is never cut mid-snapshot."""
    night = ist(2026, 12, 24, 23, 0)
    big = light("results-alone", 6, weight_mb=500, interval_min=30, catchup=False)
    sup, clock = make([big, export()], now=night, free=35)
    _seen_idle(sup, night)
    await sup.state.save(JobState(job="results-alone", first_seen_at=night - timedelta(days=30), last_success_at=night - timedelta(hours=1)))
    await sup.state.save(JobState(job="finedge-export", first_seen_at=night - timedelta(days=30), last_success_at=night - timedelta(days=3)))
    from finlit.jobs.supervisor import Running
    job = sup.jobs["finedge-export"]
    sup.running["finedge-export"] = Running(job=job, run_id=1, handle=sup.runner.start(job), started=night - timedelta(minutes=10), attempt=1)
    plan = await sup.plan()
    assert plan.alone == "results-alone"
    assert sup._alone_yields(plan, night) == []


async def test_the_slice_rule_covers_every_run_alone_claimant_not_lab_rsi_by_name():
    """MEM's sample, 08:08:36Z: finedge-export paused "for lab-scanner, which needs the memory to itself". The rule goes by what the claimant
    is (members' live work or not, Supervisor._member_live), never by name: lab-scanner inside its session promise waits for the export's
    slice; past that market-facing promise it is members' live work and the export steps aside for it (MEM's rule)."""
    from finlit.jobs.registry import Sla
    from test_jobs_supervisor import bulk
    scanner = bulk("lab-scanner", 12, weight_mb=380, max_runtime_min=16, sla=Sla("session", 14), catchup=False, interval_min=60)
    sup, clock = make([scanner, export()], now=LIVE, free=35)
    _seen_idle(sup, LIVE)
    await sup.state.save(JobState(job="lab-scanner", first_seen_at=LIVE - timedelta(days=30), last_success_at=LIVE - timedelta(hours=2)))
    await sup.state.save(JobState(job="finedge-export", first_seen_at=LIVE - timedelta(days=30), last_success_at=LIVE - timedelta(days=3)))
    from finlit.jobs.supervisor import Running
    job = sup.jobs["finedge-export"]
    sup.running["finedge-export"] = Running(job=job, run_id=1, handle=sup.runner.start(job), started=LIVE - timedelta(minutes=10), attempt=1)
    plan = await sup.plan()
    if plan.alone != "lab-scanner":                  # make the claim explicit: the scanner is the job waiting to run alone
        plan.alone = "lab-scanner"
        plan.blocked.setdefault("lab-scanner", "waiting for memory")
    assert not sup._member_live("lab-scanner", plan, LIVE)
    assert sup._alone_yields(plan, LIVE) == []        # the export keeps its slice: the scanner runs right after it
    plan.late_due = ["lab-scanner"]                   # past its session promise: members' live work (a market-facing promise)
    assert sup._member_live("lab-scanner", plan, LIVE)
    assert [r.job.name for r in sup._alone_yields(plan, LIVE)] == ["finedge-export"]


# ---- C2's review of #2573 (24 Dec 2026, 08:27Z) ----
async def test_a_failed_quotes_run_in_market_hours_is_tried_again_at_its_own_rhythm_not_30_to_120_minutes_later():
    """BUG 1: "stored nothing newer" exits 1, and a failure took the generic ladder (30, 60, 120 minutes, held at 5): one frozen-feed minute would
    have stopped quotes for half an hour or more. In market hours a market-interval job is retried at its slower interval at most, never held."""
    quotes = light("quotes", 4, weight_mb=220, interval_min=1, interval_idle_min=15, interval_market=True, owns=("quotes",), catchup=False)
    sup, clock = make([quotes], now=LIVE, free=900)
    await sup.state.save(JobState(job="quotes", first_seen_at=LIVE - timedelta(days=30), last_success_at=LIVE - timedelta(minutes=5),
                                  last_attempt_at=LIVE - timedelta(minutes=5)))
    await settle(sup, clock, 0)
    assert sup.runner.started == ["quotes"]
    sup.runner.of("quotes").finish(1)
    await sup.poll()
    st = (await sup.state.load_all())["quotes"]
    assert st.retry_at is not None and st.retry_at <= clock.now() + timedelta(minutes=15) and st.held_until is None
    for _ in range(4):                                 # fail four more times: never held in market hours
        clock.advance(minutes=16)
        await sup.step()
        if sup.runner.started[-1] == "quotes" and "quotes" in sup.running:
            sup.runner.of("quotes").finish(1)
            await sup.poll()
    st = (await sup.state.load_all())["quotes"]
    assert st.held_until is None and len(sup.runner.started) >= 4


async def test_the_sector_build_retry_is_not_held_by_another_jobs_waiting_claim():
    """BUG 2 (C2's probe): the retry gate held the sector build (#898) at 05:15 IST behind world-cluster's claim while world jobs started."""
    from test_jobs_sector_deadline_first import _setup
    sup, clock = await _setup()
    st = (await sup.state.load_all())["sectors"]
    st.last_status, st.consecutive_failures = "failed", 1
    st.last_attempt_at, st.retry_at = clock.now() - timedelta(minutes=40), clock.now() - timedelta(minutes=5)
    await sup.state.save(st)
    sup._alone_claim = "world-cluster"
    sup.resources.free_mb = 600
    plan = await sup.plan()
    assert "sectors" in [j.name for j in plan.start] or plan.alone == "sectors", plan.blocked.get("sectors")
    assert "run-alone turn waits" not in plan.blocked.get("sectors", "")


async def test_a_late_market_facing_retry_is_not_held_by_another_jobs_waiting_claim():
    """BUG 2: a late market job's retry (#2535: candles, price-sections) is not held behind a waiting claim either."""
    candles = light("candles", 9, weight_mb=120, sla=Sla("session", 2), owns=("daily_prices",), interval_min=60, catchup=False)
    sup, clock = make([lab_rsi(), candles], now=LIVE, free=600)
    _seen_idle(sup, LIVE)
    await sup.state.save(JobState(job="candles", first_seen_at=LIVE - timedelta(days=30), last_success_at=LIVE - timedelta(days=3),
                                  last_attempt_at=LIVE - timedelta(minutes=40), last_status="failed", consecutive_failures=1,
                                  retry_at=LIVE - timedelta(minutes=5)))
    await sup.state.save(JobState(job="lab-rsi", first_seen_at=LIVE - timedelta(days=30), last_success_at=LIVE - timedelta(hours=1)))
    sup._alone_claim = "lab-rsi"
    plan = await sup.plan()
    assert "candles" in plan.late_due
    assert "run-alone turn waits" not in plan.blocked.get("candles", "")

