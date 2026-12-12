"""Why a run did not end well, in one short public line, and what stopped it (11 Dec 2026).

The "Background jobs" uptime check was red for more than 8 hours while every status row said only `lastStatus: killed` or `failed`. The reason sat in
`job_runs` and the container logs, which nobody outside the server can read, so each failure was a guess. Now every finished run that did not end ok
carries a CAUSE (counts.cause, written by the supervisor) and GET /api/jobs/status shows, per job, the last such run with its cause and a scrubbed reason,
plus a 24-hour count of the causes. Pure functions, no I/O.

Causes
  oom                 the kernel's memory limit killed the process (the container's OOM counter moved while it ran)
  sigkill             killed by SIGKILL, but not by the memory limit (the OOM counter did not move)
  signal              killed by another signal
  supervisor-restart  the supervisor process restarted while the run was in progress (a crash or a restart of the same code)
  deploy-move         the jobs container was moved to new code while the run was in progress
  supervisor-stop     the supervisor was stopped (its container stopped) while the run was in progress
  paused              paused for the job that has the long-job lane to itself (the sector job on weekend nights), or a no-promise job paused
                      for a job that needs the memory to itself; never a failure
  move-yield          a resumable job with no time promise stopped at a move's drain point and continues after the move; never a failure
  timeout             ran past its time limit (a resumable job's polite yield is also a timeout, never a failure)
  hung                no output and no heartbeat for its stall limit
  could-not-start     the process could not be created
  failed              the job itself exited with an error
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Optional
from urllib.parse import urlsplit

CAUSES = ("oom", "sigkill", "signal", "supervisor-restart", "deploy-move", "supervisor-stop", "paused", "move-yield", "timeout", "hung", "could-not-start", "failed")
SYSTEM_CAUSES = ("oom", "sigkill", "supervisor-restart", "deploy-move", "supervisor-stop", "move-yield")   # the job did nothing wrong: the machine or a deploy stopped it

CAUSE_TEXT = {
    "oom": "out of memory (the memory limit killed it)",
    "sigkill": "killed (SIGKILL, not by the memory limit)",
    "signal": "killed by a signal",
    "supervisor-restart": "the job supervisor restarted",
    "deploy-move": "the jobs container moved to new code",
    "supervisor-stop": "the jobs container was stopped",
    "paused": "paused for a job that has the lane or the memory to itself",
    "move-yield": "paused for a move of the jobs container (no time promise; it continues after the move)",
    "timeout": "ran past its time limit",
    "hung": "hung (no output)",
    "could-not-start": "could not start",
    "failed": "the job reported an error",
}

# the reasons the supervisor itself writes; older rows have no counts.cause and are classified by these words
_BY_TEXT = (
    ("most likely out of memory", "oom"), ("out of memory", "oom"), ("killed by SIGKILL", "sigkill"), ("killed by SIG", "signal"),
    ("moved to new code", "deploy-move"), ("supervisor restarted", "supervisor-restart"), ("supervisor was stopped", "supervisor-stop"),
    ("paused for the move of the jobs container", "move-yield"), ("paused for ", "paused"), ("hung", "hung"), ("ran longer than", "timeout"), ("could not start", "could-not-start"),
)


def cause_of(status: Optional[str], reason: Optional[str], counts: Optional[Mapping[str, Any]] = None) -> Optional[str]:
    """The cause of a finished run that did not end ok (None for ok, partial, skipped and running rows)."""
    if status not in ("failed", "killed", "timeout"):
        return None
    c = (counts or {}).get("cause") if isinstance(counts, Mapping) else None
    if c in CAUSES:
        return c
    text = reason or ""
    for words, cause in _BY_TEXT:
        if words in text:
            return cause
    return {"timeout": "timeout", "killed": "signal"}.get(status or "", "failed")


# ------------------------------------------------------------------------------------------------ the public line
_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s'\"<>)\],;]+", re.I)
_BEARER = re.compile(r"\b(bearer|token|basic)\s+[A-Za-z0-9._~+/=-]{8,}", re.I)
_KV = re.compile(r"\b([A-Za-z_]*(?:key|token|secret|password|passwd|pwd|signature|sig|auth|cookie|session)[A-Za-z_]*)\s*[=:]\s*['\"]?[^\s&'\",;)]+", re.I)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")
_INTERNAL_HOST = re.compile(r"\b(?:localhost|app|db|redis|postgres|jobs|caddy|backup|gatus|finlit-[a-z0-9-]+)(?::\d+)\b|\b[a-z0-9.-]+\.(?:internal|local|lan)\b", re.I)
_LONG_HEX = re.compile(r"\b[A-Fa-f0-9]{24,}\b|\b[A-Za-z0-9_-]{40,}\b")
_ENV_NAME = re.compile(r"\b[A-Z][A-Z0-9_]*(?:_KEY|_TOKEN|_SECRET|_PASSWORD)\b")
_PATH = re.compile(r"(?:/[\w.@-]+){3,}")


def _host_only(m: "re.Match[str]") -> str:
    host = (urlsplit(m.group(0)).hostname or "").lower()
    if not host or _IPV4.fullmatch(host) or "." not in host or host.endswith((".internal", ".local", ".lan")):
        return "an internal address"
    return host


def public_reason(text: Any, n: int = 200) -> Optional[str]:
    """A run's reason fit for the public status: one line, no key, token, password, cookie, e-mail address, internal host or IP, a web address reduced
    to its host name (a token in its query never shows), long ids and file paths shortened. The keys the process knows are removed first with the site's
    own redactor (dataplatform.redact_secrets); then the patterns above."""
    if text is None:
        return None
    s = " ".join(str(text).split())
    if not s:
        return None
    try:
        from ..dataplatform import redact_secrets
        s = redact_secrets(s)
    except Exception:   # nosec B110 - the patterns below still apply
        pass
    s = _URL.sub(_host_only, s)
    s = _BEARER.sub(lambda m: m.group(1) + " ***", s)
    s = _KV.sub(lambda m: m.group(1) + "=***", s)
    s = _EMAIL.sub("an e-mail address", s)
    s = _INTERNAL_HOST.sub("an internal address", s)
    s = _IPV4.sub("an internal address", s)
    s = _ENV_NAME.sub("a key", s)
    s = _LONG_HEX.sub("***", s)
    s = _PATH.sub(lambda m: "…/" + m.group(0).rsplit("/", 1)[-1], s)
    return s[:n] + ("…" if len(s) > n else "")


def last_failure(run: Optional[Mapping[str, Any]]) -> Optional[dict]:
    """The status row's `lastFailure` from a job_runs row (newest failed, killed or timeout run), or None."""
    if not run:
        return None
    counts = run.get("counts")
    if isinstance(counts, str):
        import json
        try:
            counts = json.loads(counts)
        except ValueError:
            counts = {}
    cause = cause_of(run.get("status"), run.get("reason"), counts if isinstance(counts, Mapping) else {})
    if cause is None:
        return None
    at = run.get("finished_at") or run.get("started_at")
    out = {"at": at.isoformat(timespec="seconds") if hasattr(at, "isoformat") else at, "status": run.get("status"), "cause": cause,
           "causeText": CAUSE_TEXT.get(cause, cause), "system": cause in SYSTEM_CAUSES, "reason": public_reason(run.get("reason"))}
    if isinstance(counts, Mapping) and counts.get("peakMb") is not None:
        out["peakMb"] = counts.get("peakMb")
    return out
