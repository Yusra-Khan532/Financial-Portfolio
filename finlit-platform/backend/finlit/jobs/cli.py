"""`python -m finlit.worker supervise [--once] [--dry-run]`, `jobs-status`, `canary`: the command-line door to the supervisor."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import sys
from datetime import timezone
from typing import Any

from . import canary as canary_mod, freshness, probes
from .alerts import Notifier
from .pause import PgPause
from .registry import JobsConfig, build_jobs
from .resources import DISK_STOP_WRITES_PCT, DiskBell, SystemResources, disk_percent
from .runner import ProcessRunner
from .signals import CANARY_KEY, RedisSignals, SystemClock, clear_credential
from .state import PgState
from .supervisor import LockHeld, Supervisor

log = logging.getLogger("finlit.jobs")


def make_mailer(settings: Any, pool: Any) -> Any:
    from ..auth.mailer import ConsoleMailer, ResendMailer
    if settings.mail_mode == "resend" and settings.resend_api_key:
        return ResendMailer(settings.resend_api_key, settings.mail_from)
    return ConsoleMailer(pool)


async def build_supervisor(settings: Any, store: Any, dry_run: bool = False) -> Supervisor:
    env = os.environ
    cfg = JobsConfig.from_env(env)
    signals = RedisSignals(store.redis, cfg.web_port)
    clock = SystemClock()
    notifier = None if dry_run else Notifier(store.pool, make_mailer(settings, store.pool), store.redis, settings.public_site_url)

    async def fresh(now):
        return await freshness.check(store, signals, now)

    disk_bell = DiskBell()

    async def extra(now):
        out = []
        from .. import storage   # Console > Storage: one reading an hour of the disk, the database and the backups (never raises, never slows a job)
        await storage.record(store.pool)
        disk = disk_percent()
        if disk_bell.open is None:
            disk_bell.open = "disk" in await notifier.open_keys()
        if disk_bell.over(disk, now):
            out.append(("disk", "FinLit server disk is almost full", f"The server disk is {disk:.0f}% full (alert at {freshness.DISK_ALERT_PCT:.0f}%; at {DISK_STOP_WRITES_PCT:.0f}% the FinEdge capture, its export and the filing history start no new download). On the server run: bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh clean "
                        "(it caps the build cache and removes unused images; the server also does this by itself from 78% full). Then check the backups volume and /var/log: "
                        "docker system df; du -xh / --max-depth=2 | sort -h | tail. The nightly prune job only clears old database rows, not Docker."))
        from .. import data_source
        ds_state = await data_source.sync(store.pool, store.redis)   # Part 13: a refused key found by any process is kept; the modes reach every process
        refused = (ds_state or {}).get("refused")
        alert = data_source.fallback_alert(ds_state)
        if alert:   # one alert for the safety net, instead of "update the FinEdge key" (FinEdge's access has an end, finedge_end.py)
            out.append(alert)
        for p, detail in (await signals.credential_refused()).items():
            if p == "finedge" and refused:
                continue
            name = {"dhan": "Dhan", "finedge": "FinEdge", "dataplatform": "FinLit Data platform"}.get(p, p)
            key = {"dataplatform": "DATA_PLATFORM_API_KEY"}.get(p, "it")
            out.append((f"cred:{p}", f"The {name} key is not accepted", f"The {name} key is not accepted ({detail}). Update {key} in /opt/finlit/.env.aws and run: docker compose up -d app (see docs/JOBS.md, failure table)."))
        try:   # owner, 1 Dec 2026: FinEdge's daily limit stopped the capture: an alert at once
            from .. import finedge_capture as fc
            from ..flows import get_meta
            async with store.pool.acquire() as conn:
                lim = fc.limit_alert(await get_meta(conn, fc.META_LIMIT))
            if lim:
                out.append(lim)
        except Exception:   # nosec B110 - an alert check never stops the supervisor
            pass
        try:   # Global Desk Part 24: an offloaded run that failed, was refused, expired or could not be sent (the previous results stay in place)
            from ..world.offload.ledger import alerts as offload_alerts
            out += await offload_alerts(store.pool, now)
        except Exception:   # nosec B110 - an alert check never stops the supervisor
            pass
        try:   # Global Desk Part 12: the gold set's last live score is under a floor
            from ..world.gold import alerts as gold_alerts
            out += await gold_alerts(store.pool, now)
        except Exception:   # nosec B110 - an alert check never stops the supervisor
            pass
        try:   # Global Desk Part 9: a driver card not reviewed for 180 days (the review reminder for stale rules)
            from ..world.channels import alerts as driver_review_alerts
            out += await driver_review_alerts(store.pool, now)
        except Exception:   # nosec B110 - an alert check never stops the supervisor
            pass
        try:   # launch pipeline L9 (task #675): a red data check (a wrong figure or date) reaches the admin bell the same night
            from .. import datachecks
            dc = await datachecks.last_result(store.pool)
            if dc and dc.get("level") == "red":
                out.append(("data-checks", "FinLit data checks found a wrong figure or date", datachecks.alert_text(dc)))
        except Exception:   # nosec B110 - an alert check never stops the supervisor
            pass
        c = await signals.get_json(CANARY_KEY)
        if c and c.get("ok") is False:
            ms = canary_mod.alert_text(c)
            out.append(("canary", "FinLit canary found data that differs from the exchange's close", ms))
        return out

    async def legacy():
        from datetime import datetime as dt
        out = {}
        async with store.pool.acquire() as conn:
            for r in await conn.fetch("SELECT key, value FROM mf_meta WHERE key LIKE 'run:%'"):
                v = json.loads(r["value"]) if isinstance(r["value"], str) else r["value"]
                try:
                    out[r["key"][4:]] = (dt.fromisoformat(v["at"]), v.get("status"))
                except Exception:   # nosec B112 - an unreadable old record is simply not used
                    continue
        return out

    async def run_detail(cmd):
        async with store.pool.acquire() as conn:
            raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", "run:" + cmd)
        return (json.loads(raw) if isinstance(raw, str) else raw) if raw else None

    from ..commodities import CycleRunner
    cycle = CycleRunner()

    async def every_cycle():
        await cycle.run(settings, store)

    sup = Supervisor(jobs=build_jobs(env), state=PgState(store.pool), runner=ProcessRunner(nice=cfg.nice, oom_adj=cfg.oom_score_adj), resources=SystemResources(),
                     signals=signals, pause=PgPause(store.pool), clock=clock, config=cfg, env=env, probes=probes.build(store), notifier=notifier, freshness=fresh, extra_alerts=extra, legacy=legacy, run_detail=run_detail, every_cycle=None if dry_run else every_cycle)
    return sup


def print_plan(plan: Any) -> None:
    print(f"{'job':<20}{'state':<10}reason")
    for name, v in sorted(plan.verdicts.items(), key=lambda kv: (kv[1].state != "due", kv[0])):
        state = "waiting" if name in plan.blocked else v.state
        reason = plan.blocked.get(name) or v.reason
        mark = "  <- would start" if any(j.name == name for j in plan.start) else ""
        print(f"{name:<20}{state:<10}{reason}{mark}")


async def supervise(settings: Any, once: bool = False, dry_run: bool = False, wait: bool = True) -> int:
    from ..store import Store
    store = await Store.connect(settings, migrate=False)
    try:
        sup = await build_supervisor(settings, store, dry_run)
        if dry_run:
            print_plan(await sup.plan())
            return 0
        if not await sup.signals.acquire_lock():
            print("another supervisor is already running (Redis lock held); nothing started", file=sys.stderr)
            return 3
        try:
            await sup.reconcile()
            if once:
                print_plan(await sup.run_once(wait=wait))
                return 0
            stop = asyncio.Event()
            loop = asyncio.get_running_loop()
            for s in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(s, stop.set)
            logging.getLogger("finlit.jobs").info("supervisor started (pid %s)", os.getpid())
            while not stop.is_set():
                try:
                    await sup.step()
                except LockHeld:
                    raise
                except Exception:
                    # 11 Dec 2026: ending the process here stops every running job (shutdown below), so an error the step did not expect is
                    # logged and the loop goes on; only another supervisor holding the lock, or a stop signal, ends it.
                    logging.getLogger("finlit.jobs").exception("a supervisor step failed; the running jobs go on and the next step tries again")
                try:
                    await asyncio.wait_for(stop.wait(), sup.cfg.poll_s)
                except asyncio.TimeoutError:
                    pass
            return 0
        except LockHeld as exc:
            print(f"supervisor stopped: {exc}", file=sys.stderr)
            return 3
        finally:
            await sup.shutdown()
    finally:
        await store.close()


async def run_canary(settings: Any, store: Any) -> int:
    """Task #837: the comparison reads only the database (the exchange's own close as the reference, canary.run). One FinEdge quote is asked apart,
    only while FinEdge has a key, so a FinEdge that answers again still steps the data-source safety net back (Part 13); its answer is recorded as
    `finedgeProbe` and never decides `ok`, so the canary keeps working after FinEdge ends."""
    from datetime import datetime
    now = datetime.now(timezone.utc)
    previous = None
    try:   # the last result: a mismatch must repeat from it (two runs in a row) before it raises the alert
        raw = await store.redis.get(CANARY_KEY)
        previous = json.loads(raw) if raw else None
    except Exception:   # nosec B110 - without it every mismatch is 'watching' once more
        pass
    result = await canary_mod.run(store, now, previous)
    result["finedgeProbe"] = await finedge_probe(settings, store)
    await store.redis.set(CANARY_KEY, json.dumps(result, default=str), ex=7 * 86400)
    from ..mf import record_run
    await record_run(store, "canary", {"status": "ok" if result["ok"] else "mismatch" if result["ok"] is False else "failed", "checked": len(result["checked"]), "mismatches": len(result["mismatches"])})
    print(json.dumps(result, default=str))
    return 0 if result["ok"] is not None else 1


async def finedge_probe(settings: Any, store: Any) -> str:
    """One FinEdge quote (RELIANCE), only while a FinEdge key is set. When it answers, the refused-key alert and the data-source safety net step back,
    as the canary's own FinEdge calls did before task #837. Never raises."""
    if not getattr(settings, "finedge_api_key", ""):
        return "not asked: no FinEdge key"
    from ..finedge import FinEdgeClient
    try:
        async with FinEdgeClient(settings, routed=False) as client:   # FinEdge itself (Part 13)
            body = await client.get("/quote", {"symbol": canary_mod.CORE[0]}, timeout=10)
    except Exception as exc:   # FinEdge down, refused or ended: reported, and the canary's result stands on the exchange's figures
        return f"FinEdge did not answer ({type(exc).__name__})"
    from .. import dataplatform as dp
    if not dp.has_rows(body):   # task #923: an empty answer is FinEdge gone dark in another form, never a reason to step the safety net back
        return "FinEdge answered with no figures: the safety net stays as it is"
    await clear_credential(store.redis, "finedge")      # a call went through: the key is accepted
    from .. import data_source
    await data_source.clear_refused(store.pool, store.redis, "canary")   # Part 13: FinEdge answers again, so the safety net steps back
    return "answered"
