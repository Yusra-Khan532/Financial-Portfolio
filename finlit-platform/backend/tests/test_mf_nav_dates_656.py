"""Task #656 (team review, 12 Dec 2026): "Every live scheme should carry the latest published NAV". On 12 Dec the PPFAS Flexi Cap page showed
"NAV, 10 Dec 2026" while the list said "NAVs up to 11 Dec 2026": the only NAV load of the night ran at 02:18 IST, before PPFAS and ICICI had published
the 11 Dec NAV in AMFI's file, and the schedule allowed no morning retry (6 h after 02:18 is past the morning window) and no 21:10 run (20 h). One NAV
table serves every page (mf_schemes); the fix is the schedule, plus the late schemes named in the job's result, counted in the facts every page reads,
and the NAV in use on each fund page so a live scheme still on an older NAV shows its date in amber."""
from datetime import timedelta

import pytest

from finlit import mf
from finlit.jobs.due import Ctx, JobState, evaluate
from finlit.jobs.registry import by_name
from jobs_fakes import ist
from test_mf import amfi_client, api, loaded, needs_db, store  # noqa: F401  (fixtures)

ENV = {"FUND_LOADS_ENABLED": "1"}
MF = by_name(ENV)["mf"]


def _due_between(last_ok, start, end):
    """The first moment from `start` to `end` (5-minute steps) at which the NAV job is due for a schedule reason, or None."""
    t = start
    while t <= end:
        st = JobState(job="mf", first_seen_at=t - timedelta(days=60), last_success_at=last_ok, last_attempt_at=last_ok)
        v = evaluate(MF, st, Ctx(now=t, env=ENV))
        if v.due and "SLA" not in v.reason and "never" not in v.reason:
            return t
        t += timedelta(minutes=5)
    return None


def test_a_night_run_at_0218_is_followed_by_a_morning_retry_and_the_evening_run():
    last = ist(2026, 12, 12, 2, 18)                                            # the 12 Dec run, on AMFI's file before PPFAS and ICICI had published
    morning = _due_between(last, ist(2026, 12, 12, 5, 0), ist(2026, 12, 12, 7, 55))
    assert morning is not None and morning <= ist(2026, 12, 12, 5, 30)        # before: not due until 08:18, after the morning window had closed
    evening = _due_between(morning, ist(2026, 12, 12, 18, 30), ist(2026, 12, 12, 21, 30))
    assert evening == ist(2026, 12, 12, 21, 10)                                # before: 20 h after the last success, 22:18, past the evening window


def test_the_night_still_runs_every_hour_and_a_half_and_the_evening_run_is_not_repeated_within_3_hours():
    assert _due_between(ist(2026, 12, 12, 21, 10), ist(2026, 12, 12, 23, 0), ist(2026, 12, 12, 23, 0)) == ist(2026, 12, 12, 23, 0)
    assert _due_between(ist(2026, 12, 12, 19, 0), ist(2026, 12, 12, 21, 10), ist(2026, 12, 12, 21, 30)) is None


@needs_db
@pytest.mark.integration
async def test_live_schemes_on_an_older_nav_are_counted_named_and_dated_on_their_page(api):  # noqa: F811
    store = api.app.state.store
    async with store.pool.acquire() as c:
        d = await c.fetchval(f"SELECT {mf.screen_spec.NAV_IN_USE}")
        base = await mf.late_schemes(store, sample=100000)
        hot = {i["code"] for i in (await api.get("/api/mf/hot")).json()["items"]}
        late = [r["code"] for r in await c.fetch("SELECT code FROM mf_schemes WHERE active AND nav_date = $1 ORDER BY code", d) if r["code"] not in hot][:2]
        stopped = await c.fetchval("SELECT code FROM mf_schemes WHERE NOT active AND nav_date < $1 LIMIT 1", d)
        assert len(late) == 2
        await c.execute("UPDATE mf_schemes SET nav_date = nav_date - 1 WHERE code = ANY($1::int[])", late)
    await mf._bump(store, d)
    got = await mf.late_schemes(store, sample=100000)
    assert got["count"] == base["count"] + 2 and got["navInUse"] == d.isoformat()
    named = {s["code"]: s["navDate"] for s in got["schemes"]}
    assert all(named[k] == (d - timedelta(days=1)).isoformat() for k in late)
    if stopped is not None:
        assert stopped not in named                                            # a scheme that stopped publishing keeps its last date and is not late
    lst = (await api.get("/api/mf?size=5")).json()
    assert lst["dataDate"] == d.isoformat() and lst["navLate"] == got["count"]
    page = (await api.get(f"/api/mf/{late[0]}")).json()
    assert page["navLatest"] == d.isoformat() and page["navDate"] == (d - timedelta(days=1)).isoformat()


@needs_db
@pytest.mark.integration
async def test_the_nav_refresh_reports_its_late_schemes(store):  # noqa: F811
    async with amfi_client() as c:
        res = await mf.refresh(store, None, client=c)
    assert res["status"] == "ok"
    assert set(res["late"]) == {"count", "navInUse", "schemes"} and res["late"]["count"] == len(res["late"]["schemes"]) or res["late"]["count"] > 25
