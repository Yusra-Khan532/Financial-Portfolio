"""Readiness of a freshly started website process (11 Dec 2026, zero-downtime deploys round 2).

The first deploy with the handover (deploy.sh handoff_app) lost no request, but right after the switch visitors waited up to 14.5 s, then 5 s and 7.5 s:
a new process answers /api/ping as soon as it listens, so Caddy sent it visitors while its start-up work (the warm-up of the search list, the screener
lists and table, the first visitor's cold builds, then the collector's freeze) still ran on its one event loop.

Now a new process says when it is ready: `/api/ping?ready=1` answers 503 until the warm-up below is done, or READY_MAX_S (60) seconds after the
start, whichever comes first, so a warm-up that hangs never keeps a website out of service. Caddy's health check and deploy.sh ask that address,
so visitors reach a process only once it is warm. Plain `/api/ping` (the container's own healthcheck) still means "alive". An older build ignores the
query and answers 200, so the address is safe with every build.

The warm-up asks this process itself (in memory, not over the network) for what the first visitors and the uptime checks ask, so each of those is
built once, before anyone waits for it.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Iterable, List, Optional

log = logging.getLogger("finlit.ready")

# What the first visitors and the uptime checks (deploy/aws/gatus/config.yaml) ask first. A path that fails is logged and skipped.
WARM_PATHS = ("/api/stocks/search-index", "/api/screener/universe", "/api/screener/presets", "/api/feed?limit=1",
              "/api/stocks/RELIANCE/brief", "/api/mf/118955", "/api/jobs/status",
              # task #728 (14 Dec 2026): the slowest answers of the speed test, the same for every visitor and now kept in this process
              "/api/discovery/board", "/api/learn/hub")


def calendar_ranges(today) -> List[tuple]:
    """The results calendar's two whole-market ranges the pages ask first (task #728: the last three months to today, and the next sixty days; both
    seen in the speed test of 14 Dec 2026), so the quarters behind them are built before the first visitor asks."""
    from datetime import timedelta
    return [(today - timedelta(days=91), today), (today + timedelta(days=1), today + timedelta(days=60))]


def calendar_paths(today) -> List[str]:
    return [f"/api/results/calendar?from={lo.isoformat()}&to={hi.isoformat()}" for lo, hi in calendar_ranges(today)]


def warm_list(today) -> List[str]:
    """Everything the warm-up asks, in order: WARM_PATHS, then the calendar's ranges once their quarters are built (api.py start_warm_ups)."""
    return [*WARM_PATHS, *calendar_paths(today)]
WARM_PATH_TIMEOUT_S = 30.0


# Draining (13 Dec 2026, #712). deploy.sh tells a website container that is about to stop that it is leaving, by creating DRAIN_FILE inside it
# (its own /tmp: a new container starts without it). From then on /api/ping?ready=1 answers 503, so Caddy's health check takes this process out of
# service and sends every new request to the other website container before this one stops. Before, a POST that reached the stopping process in
# its last moment was answered 503 (3 in about 48 handovers, measured on 13 Dec 2026), because Caddy retries only GETs. A drain that is left behind
# (a deploy cut off between the drain and the stop) ends by itself DRAIN_MAX_S (300) seconds after it began, so it never keeps a website out of
# service for long. Plain /api/ping (the container's own healthcheck) is not affected.
DRAIN_FILE = os.environ.get("FINLIT_DRAIN_FILE", "/tmp/finlit-draining")  # nosec B108 - the container's own /tmp, the same fixed path deploy.sh drain writes
DRAIN_MAX_S = float(os.environ.get("DRAIN_MAX_S", "300"))


def draining(now: Optional[float] = None, path: Optional[str] = None, max_s: Optional[float] = None) -> bool:
    """True while deploy.sh's drain mark is in place and younger than DRAIN_MAX_S."""
    try:
        began = os.stat(DRAIN_FILE if path is None else path).st_mtime
    except OSError:
        return False
    return (time.time() if now is None else now) - began < (DRAIN_MAX_S if max_s is None else max_s)


# Alone (2 Jan 2027, #720). With too little memory for a second website container deploy.sh restarts the one container in place. Nothing else serves
# then, so waiting for the warm-up protected nobody: Caddy held or refused every visitor for up to READY_MAX_S more seconds although this process could
# already answer. deploy.sh writes ALONE_FILE into such a container right after it starts it (its own /tmp: the next container starts without it), and
# it reports ready as soon as it listens; the warm-up runs on behind it. A container that another one covers for never has the mark and still waits.
ALONE_FILE = os.environ.get("FINLIT_ALONE_FILE", "/tmp/finlit-alone")  # nosec B108 - the container's own /tmp, the same fixed path deploy.sh alone writes


def alone(path: Optional[str] = None) -> bool:
    """True when deploy.sh marked this container as the only website there is."""
    return os.path.exists(ALONE_FILE if path is None else path)


class Readiness:
    def __init__(self, max_s: Optional[float] = None, now: Optional[float] = None):
        self.started = time.monotonic() if now is None else now
        self.max_s = float(os.environ.get("READY_MAX_S", "60")) if max_s is None else max_s
        self.done_at: Optional[float] = None

    def done(self, now: Optional[float] = None) -> None:
        if self.done_at is None:
            self.done_at = time.monotonic() if now is None else now
            log.info("ready: start-up warm-up done after %.1f s", self.done_at - self.started)

    def ready(self, now: Optional[float] = None) -> bool:
        t = time.monotonic() if now is None else now
        return self.done_at is not None or t - self.started >= self.max_s or alone()


def warm_host(allowed_hosts: Iterable[str]) -> str:
    """A Host header the host check accepts: the first named host, or localhost when every host is allowed."""
    for h in allowed_hosts:
        if h and "*" not in h:
            return h
    return "localhost"


async def warm_paths(app, host: str, paths: Iterable[str] = WARM_PATHS, timeout: float = WARM_PATH_TIMEOUT_S) -> List[tuple]:
    """Ask this process for each path in turn (one at a time, in memory); returns (path, status or error, seconds)."""
    import httpx
    out = []
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 0))
    async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}", headers={"accept-encoding": "gzip", "user-agent": "finlit-warm-up"}) as c:
        for p in paths:
            t = time.perf_counter()
            try:
                r = await asyncio.wait_for(c.get(p), timeout)
                res = r.status_code
            except Exception as exc:   # a slow or failing page is the visitor's problem later, never the start's
                res = type(exc).__name__
            out.append((p, res, round(time.perf_counter() - t, 2)))
    log.info("ready: warmed %s", ", ".join(f"{p} {r} {s}s" for p, r, s in out))
    return out
