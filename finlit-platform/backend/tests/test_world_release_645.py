"""Global Desk Part 16 (task #645, docs/WORLD.md D106-D108): the release switches and the desk's retention.

The three switches (world_company_stats, world_alerts, world_public_metrics) are stored like world_desk, off by default (migration 214), turned on
in the Console, and their state is in /api/jobs/status and Console > World health. While one is off, what it gates is absent from the answers for
members and visitors (administrators see it, marked); once on, it is present. The retention keeps audit rows 400 days and run logs 90 days, never
deletes a row a published card or story still needs, and runs in the world-gold job's housekeeping step (21:40 IST, outside the sector job's hours).
The company-statistics gate on the betas and events routes is proven in test_world_factor_betas.py and test_world_analogs.py, with their data."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from finlit import jsonx
import pytest

from finlit import worker
from finlit.jobs import status as jobs_status
from finlit.jobs.registry import build_jobs
from finlit.world import flags, gold, quality_api as Q, retention as R, wording as W
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import _mfa_admin

V2 = sorted(set(gold.FLOORS) - set(gold.FIELDS))      # Part 15's parts: events, links, cards


async def _set(pool, name, on):
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ($1, $2) ON CONFLICT (name) DO UPDATE SET enabled = $2", name, on)
    flags.reset()


async def _all_off(pool):
    for n in flags.NAMES:
        await _set(pool, n, False)


# ------------------------------------------------------------------------------------------------ the switches
@pytest.mark.asyncio
async def test_migration_214_adds_the_three_switches_off(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        rows = {r["name"]: r["enabled"] for r in await conn.fetch("SELECT name, enabled FROM feature_flags WHERE name = ANY($1::text[])", list(flags.NAMES))}
    assert set(rows) == set(flags.NAMES) == {"world_company_stats", "world_alerts", "world_public_metrics"}
    assert flags.NAMES == (flags.COMPANY_STATS, flags.ALERTS, flags.PUBLIC_METRICS)
    for n in (flags.DESK, *flags.NAMES):     # each with a plain line of what it releases, passing the desk's wording rules
        assert flags.RELEASES[n]["label"] and len(flags.RELEASES[n]["releases"]) > 60
        assert W.check(flags.RELEASES[n]["releases"], "desk") == [], n


@pytest.mark.asyncio
async def test_status_and_jobs_status_show_each_switch(app, anon):  # noqa: F811
    pool = app.state.store.pool
    await _all_off(pool)
    try:
        st = (await anon.get("/api/world/status")).json()
        assert st["flags"] == {"companyStats": False, "alerts": False, "publicMetrics": False, "adminOnly": []}
        member = await signed_in(app, "rel645-member@example.com", plan="platinum")
        assert (await member.get("/api/world/status")).json()["flags"]["companyStats"] is False
        admin = await _mfa_admin(app, "rel645-admin@example.com")
        st = (await admin.get("/api/world/status")).json()
        assert st["flags"] == {"companyStats": True, "alerts": True, "publicMetrics": True, "adminOnly": sorted(flags.NAMES)}

        jobs_status._cache["t"] = 0.0          # the status answer is held 10 seconds
        js = (await anon.get("/api/jobs/status")).json()
        wf = {f["name"]: f for f in js["worldFlags"]}
        assert list(wf) == [flags.DESK, *flags.NAMES]
        assert all(not wf[n]["enabled"] and wf[n]["known"] and wf[n]["releases"] for n in flags.NAMES)
        assert "updatedBy" not in jsonx.dumps(js["worldFlags"]).decode() and "@" not in jsonx.dumps(js["worldFlags"]).decode()

        await _set(pool, flags.COMPANY_STATS, True)
        assert (await anon.get("/api/world/status")).json()["flags"]["companyStats"] is True
        jobs_status._cache["t"] = 0.0
        assert {f["name"]: f["enabled"] for f in (await anon.get("/api/jobs/status")).json()["worldFlags"]}[flags.COMPANY_STATS] is True
        st = (await admin.get("/api/world/status")).json()
        assert st["flags"]["adminOnly"] == sorted([flags.ALERTS, flags.PUBLIC_METRICS])
    finally:
        await _all_off(pool)


@pytest.mark.asyncio
async def test_the_owner_turns_each_switch_on_in_the_console(app):  # noqa: F811
    pool = app.state.store.pool
    await _all_off(pool)
    try:
        member = await signed_in(app, "rel645-m2@example.com")
        assert (await member.put("/api/admin/features/world_alerts", json={"enabled": True})).status_code in (401, 403)
        admin = await _mfa_admin(app, "rel645-owner@example.com")
        assert (await admin.put("/api/admin/features/world_no_such", json={"enabled": True})).status_code == 404
        names = {f["name"] for f in (await admin.get("/api/admin/features")).json()["features"]}
        assert set(flags.NAMES) <= names                     # listed in Data health > Feature switches
        for n in flags.NAMES:
            r = await admin.put(f"/api/admin/features/{n}", json={"enabled": True})
            assert r.status_code == 200 and r.json() == {"name": n, "enabled": True}
            assert await flags.public_now(app.state.store, n) is True          # the cache was dropped with the change
        h = (await admin.get("/api/world/admin/health")).json()
        hf = {f["name"]: f for f in h["flags"]}
        assert all(hf[n]["enabled"] and hf[n]["updatedAt"] for n in flags.NAMES) and hf[flags.DESK]["label"]
        assert [x["table"] for x in h["retention"]["rules"]] == [r.table for r in R.RULES]
        for n in flags.NAMES:
            assert (await admin.put(f"/api/admin/features/{n}", json={"enabled": False})).status_code == 200
        assert not [f for f in (await admin.get("/api/world/admin/health")).json()["flags"] if f["name"] in flags.NAMES and f["enabled"]]
    finally:
        await _all_off(pool)


@pytest.mark.asyncio
async def test_public_metrics_are_absent_while_off_and_present_once_on(app, anon):  # noqa: F811
    store = app.state.store
    await _all_off(store.pool)
    await Q.forget(store)
    try:
        r = await anon.get("/api/world/methodology")
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=300"
        g = r.json()["gold"]
        assert r.json()["publicMetrics"] == {"shown": False, "adminOnly": False}
        assert not [k for k in V2 if k in g["measured"] or k in g["floors"]]
        assert "accuracy" not in jsonx.dumps(g).decode() and '"cited"' not in jsonx.dumps(g).decode()   # nowhere in the gold part
        assert {k for k in g["floors"]} == set(gold.FIELDS) and all(k in g["measured"] for k in gold.FIELDS)   # Part 12's three stay public
        member = await signed_in(app, "rel645-m3@example.com", plan="platinum")
        assert not [k for k in V2 if k in (await member.get("/api/world/methodology")).json()["gold"]["measured"]]

        admin = await _mfa_admin(app, "rel645-metrics@example.com")
        a = await admin.get("/api/world/methodology")
        assert a.headers["cache-control"] == "private, no-store" and a.json()["publicMetrics"] == {"shown": True, "adminOnly": True}
        assert all(k in a.json()["gold"]["measured"] and k in a.json()["gold"]["floors"] for k in V2)
        assert a.json()["gold"]["measured"]["events"]["accuracy"] == gold.MEASURED["events"]["accuracy"]
        # the shared copy is untouched by the administrator's answer: the next visitor still gets the trimmed one
        assert not [k for k in V2 if k in (await anon.get("/api/world/methodology")).json()["gold"]["measured"]]

        await _set(store.pool, flags.PUBLIC_METRICS, True)
        on = await anon.get("/api/world/methodology")
        assert on.headers["cache-control"] == "public, max-age=300" and on.json()["publicMetrics"] == {"shown": True, "adminOnly": False}
        assert all(k in on.json()["gold"]["measured"] and k in on.json()["gold"]["floors"] for k in V2)
        assert on.json()["gold"]["floors"] == gold.FLOORS
    finally:
        await _all_off(store.pool)


def test_public_metrics_trim_the_live_run_too():
    body = {"gold": {"floors": dict(gold.FLOORS), "measured": dict(gold.MEASURED),
                     "live": {"metrics": {"drivers": {"precision": 0.9}, "events": {"accuracy": 0.9}}, "below": ["drivers.recall", "cards.lint"]}}}
    out = Q.public_metrics(body, False)
    assert out["gold"]["live"]["metrics"] == {"drivers": {"precision": 0.9}} and out["gold"]["live"]["below"] == ["drivers.recall"]
    assert "events" in body["gold"]["measured"] and "events" in body["gold"]["live"]["metrics"]      # the shared copy is never changed
    assert Q.public_metrics(body, True)["gold"] is body["gold"]


@pytest.mark.asyncio
async def test_alerts_wait_for_their_switch_and_their_words_are_checked(store):  # noqa: F811
    await _set(store.pool, flags.ALERTS, False)
    try:
        assert await flags.alerts_released(store) is False
        await _set(store.pool, flags.ALERTS, True)
        assert await flags.alerts_released(store) is True
    finally:
        await _set(store.pool, flags.ALERTS, False)
    assert flags.alert_problems("Act now: three stories on crude oil today.")
    assert flags.alert_problems("Don't miss the winners of the tariff news.")
    assert flags.alert_problems("Brent may rise after the OPEC meeting.")
    assert flags.alert_problems("Your feed has 3 new stories on crude oil since 09:00 IST.") == []


# ------------------------------------------------------------------------------------------------ retention (D108)
async def _story(conn, version=1):
    return await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, version) VALUES ('t645', now(), now(), $1) RETURNING id", version)


async def _card(conn, story, status, age_days, n, version=1):
    rev = ("t645", datetime.now(timezone.utc)) if status in ("approved", "rejected") else (None, None)
    return await conn.fetchval(
        "INSERT INTO impact_cards (story_id, story_version, engine_version, prompt_hash, output, lint_ok, status, reviewer, reviewed_at, review_reason, "
        "created_at) VALUES ($1, $2, 'e645', $3, '{}'::jsonb, $4, $5, $6, $7, $8, now() - make_interval(days => $9)) RETURNING id",
        story, version, f"{n:016x}", status != "lint_failed", status, rev[0], rev[1], "too wide" if status == "rejected" else "", age_days)


async def _forget_t645(pool):
    """This test's own stories and cards, removed so no other test sees them (a young card cannot be deleted while the audit trigger is on, so
    the test switches it off for that one statement, inside a transaction)."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("ALTER TABLE impact_cards DISABLE TRIGGER impact_cards_audit")
            await conn.execute("DELETE FROM impact_cards WHERE engine_version = 'e645'")
            await conn.execute("ALTER TABLE impact_cards ENABLE TRIGGER impact_cards_audit")
        await conn.execute("DELETE FROM ai_cards WHERE story_id IN (SELECT 'story:' || id FROM news_stories WHERE title = 't645') "
                           "OR story_id LIKE 'company:T645-%' OR story_id = 'wire:987654645'")
        await conn.execute("DELETE FROM news_stories WHERE title = 't645'")
        await conn.execute("DELETE FROM world_classify_runs WHERE engine LIKE 'e645-%'")
        await conn.execute("DELETE FROM ai_canary_runs WHERE provider_id = 'p645'")


@pytest.mark.asyncio
async def test_retention_keeps_what_is_still_needed_and_removes_the_rest(store):  # noqa: F811
    await _forget_t645(store.pool)
    try:
        await _retention_case(store.pool)
    finally:
        await _forget_t645(store.pool)


async def _retention_case(pool):
    async with pool.acquire() as conn:
        s1 = await _story(conn, version=2)
        s2 = await _story(conn)
        keep_pub = [await _card(conn, s1, "published", 405, 0x645001), await _card(conn, s1, "published", 401, 0x645002)]   # the newest stays
        old_pub = keep_pub[0]
        keep = [keep_pub[1], await _card(conn, s2, "review", 450, 0x645003), await _card(conn, s1, "lint_failed", 30, 0x645004),
                await _card(conn, s2, "approved", 420, 0x645005)]
        gone = [old_pub, await _card(conn, s1, "lint_failed", 401, 0x645006), await _card(conn, s2, "rejected", 500, 0x645007)]
        old = "now() - make_interval(days => 401)"
        await conn.execute(f"INSERT INTO ai_cards (story_id, version, task, result, created_at) VALUES "
                           f"('story:{s1}', '1', 'card', '{{}}'::jsonb, {old}), ('story:{s1}', '2', 'card', '{{}}'::jsonb, {old}), "
                           f"('wire:987654645', '1', 'wire', '{{}}'::jsonb, {old}), ('company:T645-{s1}', '1', 'card', '{{}}'::jsonb, {old}), "
                           f"('story:{s2}', '9', 'card', '{{}}'::jsonb, now() - make_interval(days => 30))")
        await conn.execute("DELETE FROM world_gold_runs")
        for _ in range(2):
            await conn.execute("INSERT INTO world_gold_runs (run_at, gold_version, rules_version, taxonomy_version, stories, metrics, floors) "
                               "VALUES (now() - make_interval(days => 500), 'g', 'r', 't', 300, '{}', '{}')")
        newest_gold = await conn.fetchval("SELECT max(id) FROM world_gold_runs")
        cls = [await conn.fetchval("INSERT INTO world_classify_runs (run_at, status, engine) VALUES (now() - make_interval(days => $1), 'ok', $2) "
                                   "RETURNING id", d, f"e645-{s1}") for d in (120, 91, 89)]
        can = [await conn.fetchval("INSERT INTO ai_canary_runs (run_at, provider_id, note) VALUES (now() - make_interval(days => $1), 'p645', 't645') "
                                   "RETURNING id", d) for d in (200, 100)]

    # a small batch: at most batch x max_batches rows a table a night
    small = await R.prune(pool, batch=1, max_batches=1)
    assert small["status"] == "ok" and all(v <= 1 for v in small["deleted"].values())
    out = await R.prune(pool)
    assert out["status"] == "ok" and out["problems"] == [] and out["seconds"] >= 0

    async with pool.acquire() as conn:
        ids = {r["id"] for r in await conn.fetch("SELECT id FROM impact_cards WHERE engine_version = 'e645'")}
        assert set(keep) <= ids and not set(gone) & ids
        cards = {(r["story_id"], r["version"]) for r in await conn.fetch("SELECT story_id, version FROM ai_cards WHERE story_id LIKE ANY($1::text[])",
                                                                          [f"story:{s1}", f"story:{s2}", "wire:987654645", f"company:T645-{s1}"])}
        assert cards == {(f"story:{s1}", "2"), (f"company:T645-{s1}", "1"), (f"story:{s2}", "9")}
        assert [r["id"] for r in await conn.fetch("SELECT id FROM world_gold_runs")] == [newest_gold]
        left = {r["id"] for r in await conn.fetch("SELECT id FROM world_classify_runs WHERE engine = $1", f"e645-{s1}")}
        assert left == {cls[2]}
        assert {r["id"] for r in await conn.fetch("SELECT id FROM ai_canary_runs WHERE provider_id = 'p645'")} == {can[1]}   # the provider's newest
        has_briefs = await conn.fetchval("SELECT to_regclass('world_briefs')") is not None
    assert has_briefs and "world_briefs" in out["deleted"]          # Part 11's table is in (migration 211)
    last = await R.last(pool)
    assert last and last["at"] == out["at"] and last["deleted"] == out["deleted"]


@pytest.mark.asyncio
async def test_world_briefs_keep_the_newest_edition_of_each_kind(store):  # noqa: F811
    """Part 11's table (migration 211): editions older than 400 days go, the newest morning and evening edition always stays."""
    pool = store.pool
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT to_regclass('world_briefs')") is not None
        await conn.execute("DELETE FROM world_briefs WHERE template_version = 't645'")
        ids = []
        for d, ed in ((900, "morning"), (890, "morning"), (880, "evening"), (870, "evening")):
            ids.append(await conn.fetchval("INSERT INTO world_briefs (day, edition, day_kind, built_at, template_version) VALUES "
                                           "(current_date - $1::int, $2, 'trading', now() - make_interval(days => $1), 't645') RETURNING id", d, ed))
    try:
        out = await R.prune(pool)
        assert out["deleted"]["world_briefs"] >= 2 and "world_briefs" not in out["skipped"]
        async with pool.acquire() as conn:
            left = {r["id"] for r in await conn.fetch("SELECT id FROM world_briefs WHERE template_version = 't645'")}
        assert {ids[1], ids[3]} <= left and not {ids[0], ids[2]} & left
    finally:
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM world_briefs WHERE template_version = 't645'")


def test_retention_periods_and_rules():
    by = {r.table: r for r in R.RULES}
    assert {t: r.days for t, r in by.items()} == {"impact_cards": 400, "ai_cards": 400, "world_gold_runs": 400, "world_briefs": 400,
                                                  "world_classify_runs": 90, "ai_canary_runs": 90}
    assert {t for t, r in by.items() if r.kind == "audit"} == {"impact_cards", "ai_cards", "world_gold_runs", "world_briefs"}
    for r in R.RULES:
        assert "make_interval(days => $1)" in r.delete and "LIMIT $2" in r.delete and r.keeps
    assert R.describe()[0] == {"table": "impact_cards", "days": 400, "kind": "audit", "keeps": by["impact_cards"].keeps}


def test_housekeeping_runs_in_the_world_gold_job_outside_the_sector_hours():
    job = next(j for j in build_jobs() if j.name == "world-gold")
    assert job.daily_at == (21, 40) and job.max_runtime_min == 5 and "housekeeping" in job.what
    # the sector job's hours: 03:30 to 07:30 IST every morning, Saturday 23:00 to Sunday 08:00 IST; 21:40 plus the 5-minute limit is outside all
    start = 21 * 60 + 40
    assert not (3 * 60 + 30 <= start <= 7 * 60 + 30) and start + job.max_runtime_min < 23 * 60


@pytest.mark.asyncio
async def test_the_world_gold_job_runs_the_housekeeping_and_records_it(store):  # noqa: F811
    tag = f"job645-{datetime.now(timezone.utc).timestamp():.0f}"
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO world_classify_runs (run_at, status, engine) VALUES (now() - make_interval(days => 95), 'ok', $1), "
                           "(now(), 'ok', $1 || 'b')", tag)
        await conn.execute("DELETE FROM world_meta WHERE key = $1", R.META_KEY)
    before = datetime.now(timezone.utc) - timedelta(seconds=5)
    await worker.main(["refresh-world-gold", "--max-minutes", "2"], settings=make_settings())
    last = await R.last(store.pool)
    assert last and datetime.fromisoformat(last["at"]) >= before and last["status"] == "ok"
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM world_classify_runs WHERE engine = $1", tag) == 0
        assert await conn.fetchval("SELECT count(*) FROM world_classify_runs WHERE engine = $1", tag + "b") == 1
        raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = 'run:refresh-world-gold'")
    run = jsonx.loads(raw) if isinstance(raw, (str, bytes)) else raw
    assert run["housekeeping"]["status"] == "ok" and run["housekeeping"]["deleted"]["world_classify_runs"] >= 1
