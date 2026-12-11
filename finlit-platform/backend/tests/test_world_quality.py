"""Global Desk Part 12 (docs/WORLD.md D79 and D80, task #637): the lanes' freshness, the corrections log, the AI usage counts, Console > World
health and the public /api/world/methodology."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timedelta, timezone

import asyncpg
from finlit import jsonx
import pytest

from finlit.jobs import freshness as F
from finlit.jobs.registry import Job, Sla
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import FORCE_MAX_ATTEMPTS, Supervisor
from finlit.jobs.due import JobState
from finlit.world import gold, quality_api as Q
from finlit.world.offload import ledger
from finlit.world.offload.tasks import TASKS
from jobs_fakes import FakeClock, FakeNotifier, FakePause, FakeResources, FakeRunner, FakeSignals, config
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import _mfa_admin

NOW = datetime(2026, 12, 10, 19, 16, tzinfo=timezone.utc)      # 00:46 IST on 11 Dec, when the live check found world_calendar "unknown"
H = timedelta(hours=1)


def src(id, grp, ok=None, err=None, error="", newest=None, name=None, delay="realtime", max_age_h=24):
    return {"id": id, "name": name or id, "grp": grp, "delay": delay, "max_age_h": max_age_h, "enabled": True, "last_success_at": ok,
            "last_error_at": err, "last_error": error, "newest_item_at": newest}


def lane(key):
    return next(x for x in F.WORLD_LANES if x.key == key)


# ------------------------------------------------------------------------------------------------ the lanes
def test_each_lane_has_the_promised_thresholds():
    want = {"world_wire": (0.5, 2.0), "world_news": (1.0, 3.0), "world_tone": (3.0, 6.0), "world_markets": (30.0, 54.0),
            "world_calendar": (24.0, 30.0), "world_stories": (1.0, 3.0), "world_tags": (1.0, 3.0),
            "world_events": (1.0, 3.0),   # Part 15 (task #643): the impact engine v2
            "world_gauges": (3.0, 6.0)}
    assert {x.key: (x.fresh_h, x.stale_h) for x in F.WORLD_LANES} == want
    pub = F.lanes_public()
    assert [p["key"] for p in pub] == list(want) and all(p["promise"] and p["lane"] and p["basis"] for p in pub)
    # the wire: fresh at 25 minutes, late at 1 h, stale past 2 h
    for age, st in ((25 / 60, "fresh"), (1.0, "late"), (2.5, "stale")):
        f = {"world_sources": [src("wire-rbi", "wire-india", ok=NOW - age * H)]}
        assert F.judge_lane(lane("world_wire"), f, NOW).status == st, age
    # media fresh within the hour; GDELT tone within 3 h; markets within 30 h
    assert F.judge_lane(lane("world_news"), {"world_sources": [src("gn", "news-discovery", ok=NOW - 0.9 * H)]}, NOW).status == "fresh"
    assert F.judge_lane(lane("world_news"), {"world_sources": [src("gn", "news-discovery", ok=NOW - 1.5 * H)]}, NOW).status == "late"
    tone = {"world_sources": [src("gdelt-gkg-en", "coverage-gdelt", ok=NOW - 2.5 * H), src("gdelt-doc-api", "coverage-gdelt", ok=NOW - 0.1 * H)]}
    assert F.judge_lane(lane("world_tone"), tone, NOW).status == "fresh"
    tone["world_sources"][0]["last_success_at"] = NOW - 4 * H          # the GKG file decides, not the DOC API
    assert F.judge_lane(lane("world_tone"), tone, NOW).status == "late"
    assert F.judge_lane(lane("world_markets"), {"world_markets_read": NOW - 29 * H}, NOW).status == "fresh"
    assert F.judge_lane(lane("world_markets"), {"world_markets_read": NOW - 60 * H}, NOW).status == "stale"


def test_the_calendar_reads_stale_and_names_nasdaq_never_unknown():
    """Seen live on 10 Dec 2026: world_calendar "unknown" while Nasdaq's calendar had never answered and the Fed, ECB and BoJ pages had."""
    f = {"world_sources": [src("nasdaq-econ-calendar", "consensus", err=NOW - 3 * H, error="HTTP 403 from https://api.nasdaq.com/api/calendar/economicevents?date=2026-12-10",
                               name="Nasdaq economic calendar"),
                           src("fomc-calendar", "calendar-official", ok=NOW - 20 * H, name="Federal Reserve FOMC calendar")],
         "world_calendar_full": None, "world_calendar_data": NOW - 20 * H}
    ds = F.judge_lane(lane("world_calendar"), f, NOW)
    assert ds.status == "stale"
    assert ds.detail.startswith("Nasdaq economic calendar has not given a good read yet (HTTP 403 from api.nasdaq.com)")
    assert "https://" not in ds.detail and "the lane's other sources last answered" in ds.detail
    assert "late: Nasdaq economic calendar (not answering, has not answered yet" in ds.detail
    # only stored events, no source answered in this database: still stale with the reason
    f2 = {"world_sources": [src("nasdaq-econ-calendar", "consensus", err=NOW - H, error="timed out", name="Nasdaq economic calendar")],
          "world_calendar_data": NOW - 50 * H}
    assert F.judge_lane(lane("world_calendar"), f2, NOW).status == "stale"
    # nothing at all, no source tried: unknown is the honest word ("no read yet")
    blank = F.judge_lane(lane("world_calendar"), {"world_sources": []}, NOW)
    assert blank.status == "unknown" and blank.detail.startswith("no read yet")
    # Nasdaq read well 10 h ago, but its last try failed: late, with the figures' time
    f3 = {"world_sources": [src("nasdaq-econ-calendar", "consensus", ok=NOW - 10 * H, err=NOW - H, error="HTTP 500", name="Nasdaq economic calendar")],
          "world_calendar_full": NOW - 10 * H}
    ds3 = F.judge_lane(lane("world_calendar"), f3, NOW)
    assert ds3.status == "late" and ds3.lag == 10.0


def test_a_key_name_or_an_address_never_reaches_the_public_detail():
    f = {"world_sources": [src("wire-x", "wire-global", ok=NOW - 5 * H, err=NOW - H, error="401 at https://api.example.org/v2?token=abc: CURRENTS_API_KEY refused")]}
    d = F.judge_lane(lane("world_wire"), f, NOW).detail
    assert d.count("api.example.org") >= 1 and "https://" not in d and "CURRENTS_API_KEY" not in d and "token=abc" not in d and "a key" in d


def test_every_world_dataset_in_the_report_has_a_known_status_when_data_exists():
    """The live check of /api/jobs/status (10 Dec 2026): world_calendar and offload_factor_betas were "unknown" with data or a reason in hand."""
    f = {"world_sources": [src("wire-rbi", "wire-india", ok=NOW - 0.2 * H), src("gn", "news-discovery", ok=NOW - 0.3 * H),
                           src("gdelt-gkg-en", "coverage-gdelt", ok=NOW - H),
                           src("nasdaq-econ-calendar", "consensus", err=NOW - H, error="HTTP 403"), src("fomc-calendar", "calendar-official", ok=NOW - 30 * H),
                           src("yahoo-chart", "markets-global", ok=NOW - 2 * H)],
         "world_markets_read": NOW - 5 * H, "world_stories_placed": NOW - 0.2 * H, "world_tags_run": NOW - 0.1 * H, "world_classify_run": NOW - 0.3 * H,
         "world_gauges_ran": NOW - 2 * H,
         "world_calendar_data": NOW - 30 * H}
    report = {d.key: d for d in F.judge_world_lanes(f, NOW)}
    assert all(d.status != "unknown" for d in report.values()), {k: d.status for k, d in report.items() if d.status == "unknown"}
    assert report["world_calendar"].status == "stale" and report["world_wire"].status == "fresh"
    # an offloaded task with no results: stale after a failed run (the reason kept, its key name not), late before its first run
    name = next(iter(TASKS))
    failed = {"lastOk": None, "lastFull": None, "outcome": {"status": "not-sent", "error": "no-key: OFFLOAD_GH_TOKEN is not set", "runner": "github",
                                                            "created_at": NOW - 2 * H}}
    ds = ledger.judge({name: failed}, NOW)[0]
    assert ds.status == "stale" and "OFFLOAD_GH_TOKEN" not in ds.detail and "no results yet" in ds.detail
    first = ledger.judge({name: {"lastOk": None, "lastFull": None, "outcome": None}}, NOW)[0]
    assert first.status == "late" and "first run" in first.detail


@pytest.mark.asyncio
async def test_a_stale_calendar_lane_forces_its_job_and_then_alerts():
    """The supervisor reads the lane like any dataset: stale forces world-calendar now; still stale after two forced runs, the bell rings."""
    f = {"world_sources": [src("nasdaq-econ-calendar", "consensus", err=NOW - H, error="HTTP 403", name="Nasdaq economic calendar")],
         "world_calendar_data": NOW - 40 * H}

    async def fresh(now):
        return {"datasets": [asdict(d) for d in F.judge_world_lanes(f, now) if d.key == "world_calendar"]}
    clock = FakeClock(NOW)
    notifier = FakeNotifier()
    job = Job("world-calendar", ("world-calendar",), cls="light", priority=25, weight_mb=60, sla=Sla("hours", 100000), catchup=False,
              daily_at=(12, 0))
    sup = Supervisor(jobs=[job], state=MemoryState(), runner=FakeRunner(clock), resources=FakeResources(900), signals=FakeSignals(), pause=FakePause(),
                     clock=clock, config=config(), env={}, notifier=notifier, freshness=fresh)
    await sup.state.save(JobState(job="world-calendar", first_seen_at=NOW - timedelta(days=30), last_success_at=NOW - 2 * H))
    for _ in range(FORCE_MAX_ATTEMPTS):
        await sup.step()
        clock.advance(seconds=61)
        await sup.step()
        sup.runner.of("world-calendar").finish(0)
        await sup.poll()
        clock.advance(minutes=11)
    await sup.step()
    assert sup.runner.started == ["world-calendar"] * FORCE_MAX_ATTEMPTS
    sent = {k: b for k, _, b in notifier.sent}
    assert "stale:world_calendar" in sent and "Nasdaq economic calendar" in sent["stale:world_calendar"]


# ------------------------------------------------------------------------------------------------ the corrections log (migration 204)
@pytest.mark.asyncio
async def test_the_corrections_log_is_never_edited_or_deleted(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        cid = await conn.fetchval("INSERT INTO world_corrections (what_wrong, what_changed, concerns_kind, concerns_ref, by_name) "
                                  "VALUES ('The card said 2.0%', 'It now says 0.2%', 'story', 'test-204', 'FinLit desk') RETURNING id")
        with pytest.raises(asyncpg.RaiseError, match="never edited"):
            await conn.execute("UPDATE world_corrections SET what_changed = 'Something else entirely' WHERE id = $1", cid)
        with pytest.raises(asyncpg.RaiseError, match="never deleted"):
            await conn.execute("DELETE FROM world_corrections WHERE id = $1", cid)
        await conn.execute("UPDATE world_corrections SET withdrawn_at = now(), withdrawn_reason = 'added twice' WHERE id = $1", cid)
        with pytest.raises(asyncpg.RaiseError, match="already withdrawn"):
            await conn.execute("UPDATE world_corrections SET withdrawn_reason = 'x' WHERE id = $1", cid)
        for bad in ("INSERT INTO world_corrections (what_wrong, what_changed, concerns_kind, by_name) VALUES ('short', 'It now says 0.2%', 'story', 'FinLit')",
                    "INSERT INTO world_corrections (what_wrong, what_changed, concerns_kind, by_name) VALUES ('The card said', 'It now says', 'nope', 'FinLit')",
                    "INSERT INTO world_corrections (what_wrong, what_changed, concerns_kind, concerns_url, by_name) "
                    "VALUES ('The card said', 'It now says', 'story', 'javascript:alert(1)', 'FinLit')"):
            with pytest.raises(asyncpg.CheckViolationError):
                await conn.execute(bad)


def test_a_correction_describes_and_links_safely():
    def body(**kw):
        base = dict(whatWrong="The card said the rupee fell 2%", whatChanged="It now says 0.2%, as the RBI reference rate shows", concernsKind="story")
        return Q.CorrectionIn(**{**base, **kw})
    assert Q.correction_problems(body(), NOW) == []
    assert Q.correction_problems(body(concernsUrl="/world/stories/12"), NOW) == []
    assert Q.correction_problems(body(concernsUrl="https://finlitventures.com/world"), NOW) == []
    for url in ("//evil.example/x", "http://finlitventures.com", "javascript:alert(1)", "https://"):
        assert Q.correction_problems(body(concernsUrl=url), NOW), url
    assert "reads as advice" in Q.correction_problems(body(whatChanged="Readers should buy gold miners now"), NOW)[0]
    assert Q.correction_problems(body(concernsKind="nope"), NOW)
    assert Q.correction_problems(body(wrongSince=NOW + H), NOW) == ["The time it was wrong from cannot be in the future."]


# ------------------------------------------------------------------------------------------------ the routes
@pytest.mark.asyncio
async def test_world_health_methodology_labels_and_corrections(app, anon):  # noqa: F811
    store = app.state.store
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_gold_labels")
        await conn.execute("DELETE FROM world_gold_runs")
    await store.redis.delete("ai:fo:2026-12-11")
    report = {"checkedAt": NOW.isoformat(), "datasets": [
        {"key": "world_calendar", "label": "x", "jobs": ["world-calendar"], "status": "stale", "actual": "10 Dec 05:00 IST", "lag": None, "lagUnit": None,
         "detail": "Nasdaq economic calendar has not given a good read yet (no-key: NASDAQ_SECRET missing)", "expected": None, "buckets": None},
        {"key": "world_wire", "label": "x", "jobs": ["world-wire"], "status": "fresh", "actual": "11 Dec 00:40 IST", "lag": 0.1, "lagUnit": "hours",
         "detail": "", "expected": None, "buckets": None}]}
    await store.redis.set("jobs:freshness", jsonx.dumps(report))
    await Q.forget(store)
    member = await signed_in(app, "quality-member@example.com")
    for c in (anon, member):
        assert (await c.get("/api/world/admin/health")).status_code in (401, 403)
        assert (await c.get("/api/world/admin/gold")).status_code in (401, 403)
        assert (await c.post("/api/world/admin/gold/g001/label", json={"field": "india", "value": ["yes"]})).status_code in (401, 403)
        assert (await c.post("/api/world/admin/corrections", json={})).status_code in (401, 403, 422)
        assert (await c.post("/api/world/admin/gold/check")).status_code in (401, 403)

    # the public page: lanes with their state, the gold set, no corrections yet from this test
    pub = await anon.get("/api/world/methodology")
    assert pub.status_code == 200 and pub.headers["cache-control"] == "public, max-age=300"
    p = pub.json()
    lanes = {x["key"]: x for x in p["freshness"]["lanes"]}
    assert lanes["world_calendar"]["status"] == "stale" and lanes["world_wire"]["status"] == "fresh" and lanes["world_tags"]["status"] is None
    assert "NASDAQ_SECRET" not in pub.text and p["freshness"]["checkedAt"] == NOW.isoformat()
    g = p["gold"]
    assert g["version"] == gold.VERSION and g["stories"] == 300 and g["floors"] == {k: v for k, v in gold.FLOORS.items() if k in gold.FIELDS} and g["live"] is None   # Part 16: v2's floors wait for world_public_metrics
    assert g["measured"]["drivers"]["precision"] == gold.MEASURED["drivers"]["precision"] and "misses" not in g

    admin = await _mfa_admin(app, "world-quality@example.com")
    # labelling is blind: the first label shows only after this person's own
    b = (await admin.get("/api/world/admin/gold")).json()
    s1 = next(s for s in b["stories"] if s["id"] == "g001")
    assert s1["first"] == {} and s1["mine"] == {} and len(b["drivers"]) == 27 and b["done"] == 0
    first = gold.load()[0]
    r = await admin.post("/api/world/admin/gold/g001/label", json={"field": "drivers", "value": sorted(first.drivers)})
    assert r.status_code == 200 and r.json()["story"]["first"] == {"drivers": sorted(first.drivers)} and r.json()["story"]["firstBy"]["drivers"]
    assert r.json()["agreement"]["drivers"]["exact"] == 1.0
    r = await admin.post("/api/world/admin/gold/g001/label", json={"field": "india", "value": ["no" if first.india else "yes"], "note": "a second look"})
    assert r.status_code == 200 and r.json()["agreement"]["india"]["exact"] == 0.0
    r = await admin.post("/api/world/admin/gold/g001/label", json={"field": "india", "value": ["yes" if first.india else "no"]})   # replaces their own
    assert r.json()["agreement"]["india"] == {"n": 1, "stories": 1, "exact": 1.0, "overlap": 1.0, "kappa": None}
    for bad in ({"field": "drivers", "value": ["not-a-driver"]}, {"field": "india", "value": ["maybe"]},
                {"field": "entities", "value": ["co:no-such-company-xyz"]}, {"field": "nope", "value": []}):
        assert (await admin.post("/api/world/admin/gold/g001/label", json=bad)).status_code == 422, bad
    assert (await admin.post("/api/world/admin/gold/g9999/label", json={"field": "india", "value": ["yes"]})).status_code == 404

    # a correction: checked, logged, on the public page; withdrawn, off it
    bad = await admin.post("/api/world/admin/corrections", json={"whatWrong": "The card said the rupee fell 2%", "whatChanged": "Readers should buy gold now",
                                                               "concernsKind": "story"})
    assert bad.status_code == 422 and "advice" in bad.json()["detail"]
    ok = await admin.post("/api/world/admin/corrections", json={"whatWrong": "The card said the rupee fell 2% on 9 Dec", "whatChanged": "It now says 0.2%, the RBI reference rate",
                                                              "concernsKind": "story", "concernsRef": "story 4411", "concernsUrl": "/world/stories/4411",
                                                              "wrongSince": "2026-12-09T04:00:00+00:00"})
    assert ok.status_code == 200
    cid = ok.json()["id"]
    mine = next(c for c in ok.json()["corrections"] if c["id"] == cid)
    assert mine["byName"] and mine["withdrawnAt"] is None and mine["concernsName"] == "Story"
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM audit_events WHERE action = 'world_correction_add' AND target = $1", str(cid)) == 1
    pub = (await anon.get("/api/world/methodology")).json()
    shown = next(c for c in pub["corrections"] if c["id"] == cid)
    assert shown["whatChanged"].startswith("It now says 0.2%") and "withdrawnAt" not in shown and shown["wrongSince"].startswith("2026-12-09T04:00")
    w = await admin.post(f"/api/world/admin/corrections/{cid}/withdraw", json={"reason": "added in error"})
    assert w.status_code == 200 and next(c for c in w.json()["corrections"] if c["id"] == cid)["withdrawnReason"] == "added in error"
    assert (await admin.post(f"/api/world/admin/corrections/{cid}/withdraw", json={"reason": "again"})).status_code == 409
    assert all(c["id"] != cid for c in (await anon.get("/api/world/methodology")).json()["corrections"])

    # World health: lanes with full detail, the gold set, the AI counts (no key names), the offloaded tasks
    h = (await admin.get("/api/world/admin/health")).json()
    assert {x["key"] for x in h["freshness"]["lanes"]} == {x.key for x in F.WORLD_LANES}
    assert h["gold"]["secondLabels"] == {"rows": 2, "people": [h["gold"]["secondLabels"]["people"][0]], "stories": 1}
    ai = h["ai"]
    async with store.pool.acquire() as conn:
        n_prov = await conn.fetchval("SELECT count(*) FROM ai_providers")
    assert len(ai["providers"]) == n_prov >= 8 and all(set(p) >= {"used", "fallbacks", "cap", "left", "stateWord"} for p in ai["providers"])
    text = jsonx.dumps(ai).decode()
    assert "keyEnv" not in text and "_API_KEY" not in text and "modelId" not in text and "Not set on the server" not in text
    assert {p["stateWord"] for p in ai["providers"]} <= set(Q.STATE_WORD.values())
    assert [o["name"] for o in h["offload"]] == list(TASKS) and all(o["title"] for o in h["offload"])
    # Score now: a run stored with the versions, the public page shows the live score with its time and N
    s = await admin.post("/api/world/admin/gold/check")
    assert s.status_code == 200 and s.json()["result"]["stories"] == 300 and s.json()["gold"]["runs"][0]["startedBy"].startswith("console:")
    live = (await anon.get("/api/world/methodology")).json()["gold"]["live"]
    assert live["stories"] == 300 and live["goldVersion"] == gold.VERSION and live["runAt"] and "misses" not in live


@pytest.mark.asyncio
async def test_the_ai_usage_counts_fallbacks_and_facts_only(store):  # noqa: F811
    from finlit.ai.quota import Quota
    q = Quota(store.redis)
    day = "ai:fo:2026-12-11"
    await store.redis.delete(day)
    await q.facts_only("card", NOW)
    await q.facts_only("card", NOW)
    await q.facts_only("brief", NOW)
    assert await q.facts_only_today(NOW) == {"card": 2, "brief": 1}
    u = await Q.ai_usage(store, NOW, env={"GROQ_API_KEY": "test-key"})
    assert u["factsOnly"] == {"card": 2, "brief": 1} and u["factsOnlyTotal"] == 3 and u["istDay"] == "2026-12-11"
    assert "test-key" not in jsonx.dumps(u).decode()


@pytest.mark.asyncio
async def test_a_call_that_ends_on_facts_only_is_counted_for_the_panel():
    from finlit.ai.quota import Quota
    from test_world_ai_router import HOST, MORNING, PROMPT, FakeStore, R, chain, http, spec
    st = FakeStore()
    plan = {HOST["groq"]: 500, HOST["gemini"]: 503, HOST["openrouter"]: 503}
    r = R(chain(), store=st, http=http(plan, []), now=lambda: MORNING)
    res = await r.call("card", PROMPT, spec(), facts={"move_pct": 3.1})
    assert res.facts_only
    assert await Quota(st.redis).facts_only_today(MORNING) == {"card": 1}
