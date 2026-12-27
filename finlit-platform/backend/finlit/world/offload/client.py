"""The runner side of the offload contract (docs/WORLD.md, Part 24): fetch the signed export, compute, post the signed results. Standard library only:
GitHub Actions, a Kaggle notebook and an Oracle helper all run this same file, and need nothing but a checkout and Python.

    python -m finlit.world.offload.client world-betas --runner github [--run-id RUN] [--skip-if-fresh-hours 20]
    python -m finlit.world.offload.client factor-betas --runner github [--run-id RUN] [--skip-if-fresh-hours 20]   (Part 14a)
    python -m finlit.world.offload.client analog-stats --runner github [--run-id RUN] [--skip-if-fresh-hours 20]   (Part 14b)
    python -m finlit.world.offload.client own-writer --runner github [--run-id RUN] [--skip-if-fresh-hours 20]     (FinLit AI F6, task #814)
    python -m finlit.world.offload.client deep-writer --runner kaggle|github [--run-id RUN]                        (FinLit AI A3-auto, task #862)

Environment: OFFLOAD_SECRET (required), OFFLOAD_BASE_URL (default https://finlitventures.com), OFFLOAD_RUN_ID (when --run-id is not given;
on Actions the server's dispatch passes it in), GITHUB_RUN_ID / GITHUB_RUN_ATTEMPT (a run started by the backup schedule names itself from them).

Logs: workflow logs of a public repository are public, so this prints COUNTS AND TIMINGS ONLY, through say(), which refuses any text that is not
one of its fixed words. Never rows, bodies, addresses, prompts or keys (lint.py fails the build if this file prints any other way).
Exit codes: 0 stored, duplicate or skipped (already fresh); 1 failed (a failure report is posted when the server can be reached); 2 not set up.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import secrets as _rand
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Dict, Optional

from . import analogs, betas, contract, deep_writer, embed_runner, factors, sentiment_runner, writer

COMPUTE: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {betas.TASK: betas.compute, factors.TASK: factors.compute, analogs.TASK: analogs.compute,
                                                                  writer.TASK: writer.compute,   # task #814 (F6): our own writer
                                                                  deep_writer.TASK: deep_writer.run,   # task #862 (A3-auto): the deep reports' prose
                                                                  sentiment_runner.TASK: sentiment_runner.compute,   # task #899: news sentiment
                                                                  embed_runner.TASK: embed_runner.compute}   # task #899: own vectors, free Learn
RUNNERS = ("github", "kaggle", "oracle", "manual")
WORDS = frozenset({"export", "compute", "results", "stored", "duplicate", "skipped", "failed", "not-set-up", "retry", "http", "network",
                   "rejected", "fresh", "start"} | set(RUNNERS) | set(COMPUTE))
UA = "FinLit-offload/1"
POST_TRIES = 4


def say(event: str, **counts: Any) -> None:
    """The only output: an event word and numbers. A string value must be one of WORDS, so a row can never reach the log by mistake."""
    if event not in WORDS:
        raise ValueError("say(): unknown event word")
    parts = [event]
    for k, v in counts.items():
        if isinstance(v, bool) or isinstance(v, int):
            parts.append(f"{k}={int(v)}")
        elif isinstance(v, float):
            parts.append(f"{k}={v:.2f}")
        elif isinstance(v, str) and v in WORDS:
            parts.append(f"{k}={v}")
        else:
            raise ValueError("say(): only counts, timings and fixed words are printed")
    sys.stdout.write(" ".join(parts) + "\n")
    sys.stdout.flush()


def base_url(env: Dict[str, str]) -> str:
    url = (env.get("OFFLOAD_BASE_URL") or "https://finlitventures.com").rstrip("/")
    local = url.startswith(("http://127.0.0.1", "http://localhost"))
    if not (url.startswith("https://") or local):
        raise SystemExit(2)
    return url


def make_run_id(runner: str, given: Optional[str], env: Dict[str, str]) -> str:
    rid = (given or env.get("OFFLOAD_RUN_ID") or "").strip().lower()
    if not rid:
        gh = env.get("GITHUB_RUN_ID")
        rid = f"{runner}-{gh}-{env.get('GITHUB_RUN_ATTEMPT') or '1'}" if gh and gh.isdigit() else f"{runner}-{int(time.time())}-{_rand.token_hex(3)}"
    if not contract.RUN_ID.match(rid):
        raise ValueError("bad run id")
    return rid


def _open(req: urllib.request.Request, timeout: float):
    return urllib.request.urlopen(req, timeout=timeout)   # nosec B310 - https (or a local test address), checked in base_url


def fetch_export(base: str, key: bytes, task: str, run_id: str, now: Optional[float] = None, tries: int = POST_TRIES,
                 sleep: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """Fetches the task's inputs. Like post(), a 5xx or a dropped connection is tried again (a deploy restarts the site for up to a minute or two)
    with the same signed address; a 4xx is final. The last failure is raised, and run() reports it to the server as the run's failure, so a
    retry never hides an export that keeps failing (for #899, 26 Dec 2026: analog-stats' Actions run ended on one 503 after 14 s). The server's
    own time for the export (X-Export-Seconds) is printed, so an export that only just fits is seen before it stops fitting."""
    exp = int((time.time() if now is None else now) + contract.EXPORT_DEFAULT_S)
    url = f"{base}/api/world/offload/export/{task}?{contract.export_query(key, task, run_id, exp)}"
    for attempt in range(1, tries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
        try:
            with _open(req, 120) as r:
                raw = r.read()
                took = r.headers.get("X-Export-Seconds") if getattr(r, "headers", None) is not None else None
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == tries:
                raise
            say("retry", attempt=attempt, http=e.code)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries:
                raise
            say("retry", attempt=attempt, network=1)
        sleep(min(60.0, 5.0 * 2 ** (attempt - 1)))
    try:
        say("export", bytes=len(raw), attempts=attempt, **({"server_seconds": float(took)} if took else {}))
    except ValueError:
        say("export", bytes=len(raw), attempts=attempt)
    return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)


def post(base: str, key: bytes, task: str, run_id: str, payload: Dict[str, Any], tries: int = POST_TRIES, sleep: Callable[[float], None] = time.sleep) -> Dict[str, Any]:
    """Posts the signed results, gzip-compressed. A deploy restarts the site for up to a minute or two, so a 5xx or a dropped connection is tried
    again (the same run id: the server stores it once however many times it arrives). A 4xx is final."""
    body = gzip.compress(json.dumps(payload, separators=(",", ":")).encode(), 6)
    url = f"{base}/api/world/offload/results/{task}"
    for attempt in range(1, tries + 1):
        req = urllib.request.Request(url, data=body, method="POST", headers={
            "User-Agent": UA, "Content-Type": "application/json", "Content-Encoding": "gzip", **contract.results_headers(key, task, run_id, body)})
        try:
            with _open(req, 120) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == tries:
                say("rejected" if e.code < 500 else "failed", http=e.code)
                try:
                    return {"status": "http-error", "code": e.code, **json.loads(e.read() or b"{}")}
                except ValueError:
                    return {"status": "http-error", "code": e.code}
            say("retry", attempt=attempt, http=e.code)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries:
                say("failed", network=1)
                return {"status": "unreachable"}
            say("retry", attempt=attempt, network=1)
        sleep(min(60.0, 5.0 * 2 ** (attempt - 1)))
    return {"status": "unreachable"}


def _export_failed(base: str, key: bytes, task: str, rid: str, runner: str, why: str, t0: float, sleep: Callable[[float], None]) -> None:
    """The run's failure goes to the server at once (for #899): the jobs page then reads failed, with the reason, instead of "running ... results
    due by" until the deadline, and the failure counts towards the task's failing ladder. If the site cannot take it either, the deadline still
    expires the run (dispatch.run)."""
    post(base, key, task, rid, {"task": task, "runId": rid, "runner": runner, "status": "failed",
                                "error": f"{why} after {time.time() - t0:.0f} s; nothing was computed"[:200]}, sleep=sleep)


def run(task: str, runner: str, run_id: Optional[str] = None, skip_if_fresh_h: Optional[float] = None, env: Optional[Dict[str, str]] = None,
        sleep: Callable[[float], None] = time.sleep) -> int:
    env = dict(os.environ if env is None else env)
    key = contract.secret(env)
    if task not in COMPUTE or runner not in RUNNERS:
        say("not-set-up", task_known=task in COMPUTE, runner_known=runner in RUNNERS)
        return 2
    if key is None:
        say("not-set-up", secret=0)
        return 2
    base = base_url(env)
    rid = make_run_id(runner, run_id, env)
    say("start", runner=runner)
    t0 = time.time()
    try:
        export = fetch_export(base, key, task, rid, sleep=sleep)
    except urllib.error.HTTPError as e:
        say("failed", http=e.code)
        _export_failed(base, key, task, rid, runner, f"the export answered HTTP {e.code}" + (f" {POST_TRIES} times" if e.code >= 500 else ""), t0, sleep)
        return 1
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as e:
        say("failed", network=1)
        what = "the export could not be read" if isinstance(e, ValueError) else f"the export could not be reached {POST_TRIES} times"
        _export_failed(base, key, task, rid, runner, f"{what} ({type(e).__name__})", t0, sleep)
        return 1
    fetch_s = time.time() - t0
    age = export.get("lastOkAgeHours")
    if skip_if_fresh_h is not None and isinstance(age, (int, float)) and age < skip_if_fresh_h and export.get("lastOkScope") == "full":
        post(base, key, task, rid, {"task": task, "runId": rid, "runner": runner, "status": "skipped"}, sleep=sleep)
        say("skipped", fresh=1, age_hours=float(age))
        return 0
    if export.get("nothing"):
        # the export says there is nothing to compute (own-writer: no packs yet): recorded as skipped, so it neither fails the run nor reads as
        # fresh results (an empty "ok" would make the night's real run skip itself under --skip-if-fresh-hours)
        post(base, key, task, rid, {"task": task, "runId": rid, "runner": runner, "status": "skipped", "error": str(export["nothing"])[:200]}, sleep=sleep)
        say("skipped", nothing=1)
        return 0
    say("export", symbols=len(export.get("closes") or {}), days=len(export.get("days") or []), factors=len(export.get("factors") or {}),
        packs=len(export.get("packs") or []), items=len(export.get("items") or []), seconds=fetch_s)
    t1 = time.time()
    try:
        payload = COMPUTE[task](export)
    except Exception as e:   # noqa: BLE001 - any failure is reported to the server (its type only), the previous results stay in place
        post(base, key, task, rid, {"task": task, "runId": rid, "runner": runner, "status": "failed", "error": f"compute failed: {type(e).__name__}"[:200]}, sleep=sleep)
        say("failed", compute=1)
        return 1
    compute_s = time.time() - t1
    payload.update(runId=rid, runner=runner, status="ok", computeSeconds=round(compute_s, 3))
    say("compute", rows=len(payload.get("rows") or []), dropped=sum(int(v) for v in (payload.get("dropped") or {}).values()), seconds=compute_s)
    got = post(base, key, task, rid, payload, sleep=sleep)
    st = got.get("status")
    if st in ("stored", "duplicate"):
        say(st, rows=int(got.get("rows") or 0))
        return 0
    return 1


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(description="Run one offloaded Global Desk task: signed export in, signed results out (counts only in the log).")
    p.add_argument("task", choices=sorted(COMPUTE))
    p.add_argument("--runner", default="manual", choices=RUNNERS)
    p.add_argument("--run-id", default=None, help="the run id the server dispatched (OFFLOAD_RUN_ID also works); a new one is made when empty")
    p.add_argument("--skip-if-fresh-hours", type=float, default=None, help="stop when the server already holds full results this fresh (the backup schedule)")
    a = p.parse_args(argv)
    return run(a.task, a.runner, a.run_id, a.skip_if_fresh_hours)


if __name__ == "__main__":
    sys.exit(main())
