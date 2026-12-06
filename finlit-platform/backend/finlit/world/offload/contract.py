"""The offload contract (docs/WORLD.md, Part 24): how a runner and the server prove themselves to each other. Standard library only.

One shared secret, OFFLOAD_SECRET (at least 32 characters): in the server's /opt/finlit/.env.aws, in the repository's Actions secrets and in a
Kaggle notebook's secrets. Nothing else is shared and no runner ever connects to the database.

  Export (the runner reads its inputs):
      GET /api/world/offload/export/<task>?run=<run id>&exp=<unix seconds>&sig=<hex>[&fmt=json|csv]
      sig = HMAC-SHA256(secret, "export\\n<task>\\n<run id>\\n<exp>"). Refused when the signature does not match (403), when exp has passed (410), or
      when exp is more than EXPORT_MAX_S ahead (403: no address lives longer than six hours). The answer is a gzip file.

  Results (the runner hands back what it computed, or that it failed):
      POST /api/world/offload/results/<task>    body: the JSON, gzip-compressed (Content-Encoding: gzip) or plain
      X-Offload-Run: <run id>    X-Offload-Time: <unix seconds>    X-Offload-Signature: <hex>
      signature = HMAC-SHA256(secret, "results\\n<task>\\n<run id>\\n<time>\\n<sha256 hex of the body bytes as sent>")
      Refused when the time is more than REPLAY_S away from the server's clock (401) or the signature does not match (401). The same run id
      twice is one write: the second answer is "duplicate" and nothing changes.

A run id is 6 to 64 characters: lower-case letters, digits and hyphens, starting with a letter or digit.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import time
from typing import Mapping, Optional
from urllib.parse import urlencode

SECRET_ENV = "OFFLOAD_SECRET"
SECRET_MIN = 32
EXPORT_MAX_S = 6 * 3600       # the longest an export address may live
EXPORT_DEFAULT_S = 15 * 60    # what the client asks for: it fetches at once
REPLAY_S = 300                # a results post must be signed within five minutes of the server's clock
RUN_ID = re.compile(r"^[a-z0-9][a-z0-9-]{5,63}$")
TASK = re.compile(r"^[a-z][a-z0-9-]{2,40}$")
H_RUN, H_TIME, H_SIG = "X-Offload-Run", "X-Offload-Time", "X-Offload-Signature"


def secret(env: Optional[Mapping[str, str]] = None) -> Optional[bytes]:
    """The shared secret, or None when it is not set (or too short to be one)."""
    import os
    raw = ((env if env is not None else os.environ).get(SECRET_ENV) or "").strip()
    return raw.encode() if len(raw) >= SECRET_MIN else None


def _mac(key: bytes, msg: str) -> str:
    return hmac.new(key, msg.encode(), hashlib.sha256).hexdigest()


def export_sig(key: bytes, task: str, run_id: str, exp: int) -> str:
    return _mac(key, f"export\n{task}\n{run_id}\n{int(exp)}")


def export_query(key: bytes, task: str, run_id: str, exp: int, fmt: str = "json") -> str:
    q = {"run": run_id, "exp": str(int(exp)), "sig": export_sig(key, task, run_id, exp)}
    if fmt != "json":
        q["fmt"] = fmt
    return urlencode(q)


def check_export(key: bytes, task: str, run_id: str, exp: str, sig: str, now: Optional[float] = None) -> Optional[tuple]:
    """None when the export address is good; else (HTTP status, reason)."""
    now = time.time() if now is None else now
    if not (TASK.match(task or "") and RUN_ID.match(run_id or "")):
        return 400, "bad task or run id"
    try:
        e = int(exp)
    except (TypeError, ValueError):
        return 400, "bad expiry"
    if not hmac.compare_digest(export_sig(key, task, run_id, e), str(sig or "")):
        return 403, "the signature does not match"
    if e < now:
        return 410, "this export address has expired"
    if e > now + EXPORT_MAX_S + 60:
        return 403, "an export address may live at most six hours"
    return None


def body_hash(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def results_sig(key: bytes, task: str, run_id: str, ts: int, body: bytes) -> str:
    return _mac(key, f"results\n{task}\n{run_id}\n{int(ts)}\n{body_hash(body)}")


def results_headers(key: bytes, task: str, run_id: str, body: bytes, now: Optional[float] = None) -> dict:
    ts = int(time.time() if now is None else now)
    return {H_RUN: run_id, H_TIME: str(ts), H_SIG: results_sig(key, task, run_id, ts, body)}


def check_time(ts: str, now: Optional[float] = None) -> Optional[str]:
    """None when the post's time is inside the replay window; else why not. Checked before the body is read."""
    now = time.time() if now is None else now
    try:
        t = int(ts)
    except (TypeError, ValueError):
        return "missing or bad X-Offload-Time"
    if abs(now - t) > REPLAY_S:
        return "X-Offload-Time is outside the five-minute window (an old post replayed, or a clock that is wrong)"
    return None


def check_results(key: bytes, task: str, run_id: str, ts: str, sig: str, body: bytes) -> bool:
    if not (TASK.match(task or "") and RUN_ID.match(run_id or "")):
        return False
    try:
        t = int(ts)
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(results_sig(key, task, run_id, t, body), str(sig or ""))
