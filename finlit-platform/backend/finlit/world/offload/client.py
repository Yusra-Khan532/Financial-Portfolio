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


def fetch_export(base: str, key: bytes, task: str, run_id: str, now: Optional[float] = None) -> Dict[str, Any]:
    exp = int((time.time() if now is None else now) + contract.EXPORT_DEFAULT_S)
    url = f"{base}/api/world/offload/export/{task}?{contract.export_query(key, task, run_id, exp)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    with _open(req, 120) as r:
        raw = r.read()
    say("export", bytes=len(raw))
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
        export = fetch_export(base, key, task, rid)
    except urllib.error.HTTPError as e:
        say("failed", http=e.code)
        return 1
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError):
        say("failed", network=1)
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
    say("export", **export_counts(task, export), seconds=fetch_s)
    t1 = time.time()
    try:
        payload = COMPUTE[task](export)
    except Exception as e:   # noqa: BLE001 - any failure is reported to the server (its type only), the previous results stay in place
        post(base, key, task, rid, {"task": task, "runId": rid, "runner": runner, "status": "failed", "error": f"compute failed: {type(e).__name__}"[:200]}, sleep=sleep)
        say("failed", compute=1)
        return 1
    compute_s = time.time() - t1
    payload.update(runId=rid, runner=runner, status="ok", computeSeconds=round(compute_s, 3))
    say("compute", **compute_counts(task, payload), seconds=compute_s)
    got = post(base, key, task, rid, payload, sleep=sleep)
    st = got.get("status")
    if st in ("stored", "duplicate"):
        say(st, rows=int(got.get("rows") or 0))
        return 0
    return 1


DROP_REASONS = ("time", "refused", "facts")   # deep_writer.run: out of time (BUDGET_S), the facts route refused, the fact file failed its checks


def export_counts(task: str, export: Dict[str, Any]) -> Dict[str, int]:
    """The export's counts for the log. deep-writer (task #862, 27 Dec 2026): its export has docs, not closes or days, so the old line read
    'symbols=0' for every run; it now counts the docs the server named. Pure: tested."""
    if task == deep_writer.TASK:
        return {"docs": len(export.get("docs") or [])}
    return {"symbols": len(export.get("closes") or {}), "days": len(export.get("days") or []), "factors": len(export.get("factors") or {}),
            "packs": len(export.get("packs") or []), "items": len(export.get("items") or [])}


def compute_counts(task: str, payload: Dict[str, Any]) -> Dict[str, int]:
    """The results' counts for the log. deep-writer (task #862, 27 Dec 2026): its payload has docs, not rows, so the old line read 'rows=0';
    it now counts the docs written (every slot filled), the docs held (at least one slot held, with the slots held) and the docs dropped by
    each reason (time, refused, facts). Counts only. Pure: tested."""
    dropped = {k: int(v) for k, v in (payload.get("dropped") or {}).items() if isinstance(v, (int, float))}
    if task == deep_writer.TASK:
        docs = [d for d in payload.get("docs") or [] if isinstance(d, dict)]
        held = [d for d in docs if d.get("held")]
        out = {"docs": len(docs), "written": len(docs) - len(held), "held": len(held),
               "held_slots": sum(len(d.get("held") or {}) for d in docs), "dropped": sum(dropped.values())}
        out.update({f"dropped_{r}": dropped.get(r, 0) for r in DROP_REASONS})
        out["dropped_other"] = sum(v for k, v in dropped.items() if k not in DROP_REASONS)
        return out
    return {"rows": len(payload.get("rows") or []), "dropped": sum(dropped.values())}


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
