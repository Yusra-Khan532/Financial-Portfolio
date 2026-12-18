#!/usr/bin/env bash
# Automatic deploys: every few minutes (a systemd timer, see install-auto-deploy.sh) this checks whether the branch the server follows has a new commit
# and, if so, deploys it with deploy.sh: backup first (a recent saved copy when the deploy changes no stored data, see "The backup before a deploy"),
# rebuild, restart, health check. If the new version is not healthy it goes back to the previous
# build by itself and does NOT try that commit again (it waits for the next new commit). Nothing is ever deployed from anywhere but the repository and
# branch in the configuration file.
#
#   auto-deploy.sh            one check (what the timer runs)
#   auto-deploy.sh now        the same, immediately, printing what it does
#   auto-deploy.sh status     what is deployed, what failed last, the timer, the last log lines
#   auto-deploy.sh pause      stop deploying (nothing else changes);  auto-deploy.sh resume
#   auto-deploy.sh force      deploy the new commit now AND move the jobs container at once, even while a long job runs (an urgent job fix)
#   auto-deploy.sh skip-ci    deploy the branch's newest commit now WITHOUT waiting for its checks (an emergency only; it is logged)
#
# A commit is deployed only once its checks on GitHub are green (25 Nov 2026). Before deploying, this asks GitHub for the workflow runs that the push of a
# commit started (`event=push`, so the scheduled uptime and smoke checks, which fail while the site is down, never block the fix that brings it back) and:
#   every run finished and passed (success, skipped, neutral)  -> green: may be deployed;
#   a run still queued or running, or a required one (CI_REQUIRE) not started yet -> pending: not yet;
#   a run failed, was cancelled or timed out                   -> red: never deployed while red (a re-run that turns green is deployed);
#   GitHub cannot be asked                                    -> unknown: not deployed.
# The NEWEST GREEN commit is deployed, not only the branch's newest commit (27 Nov 2026). The backend checks take 70-90 minutes and merges arrive faster than
# that, so the newest commit was almost never green and nothing was deployed for hours. Now each check looks at the branch's last AUTO_DEPLOY_LOOKBACK commits
# (default 20, first-parent order) that are newer than the deployed one, and deploys the newest green one it finds; a pending or red commit is passed over
# (it never blocks an older green one) and the next check looks again, so the newest commit is deployed as soon as it turns green. Never backwards: nothing at
# or before the deployed commit is considered, and a commit whose deploy failed is never tried again. A green verdict is final and kept in $STATE/ci_verdicts
# (a red one is asked again: a re-run can turn it green); GitHub is asked at most CI_ASK_MAX (default 12, 29 Nov 2026) times per check: the server asks with
# its token in $FINLIT_HOME/git-token (5000 an hour; without one GitHub allows 60 an hour, so set CI_ASK_MAX=4 or fewer).
# The order of asking (29 Nov 2026): the newest commit first, then the others OLDEST FIRST, keeping the newest green one seen. Asked newest first, the budget
# went on commits whose checks were still running and an older green one was never asked, so nothing was deployed (the live site waited about 90 minutes with
# 15 commits above it; the limit itself was not kept either, so every commit was asked at every check, past GitHub's 60 an hour). Oldest first, each check
# finds the older green commits or moves past them: a green verdict is kept, so it costs nothing at the next check, and the budget goes to the next ones up.
# The image build (CI_IGNORE, default platform-image) is not part of the verdict: deploy.sh waits for the image, or builds it here when it fails.
# Each change of verdict is logged once (not every tick); a wait longer than CI_WAIT_WARN_MIN minutes (default 90) is logged once as a warning.
#
# Jobs are never stopped by a website deploy (founder, 14 Nov 2026). The jobs run in their own container (the `jobs` service, deploy/jobs.sh), so a new
# commit is deployed to the website at once, and `deploy.sh deploy` then moves the jobs container (deploy.sh jobs) only when the job code itself changed and
# only when no long job is running (the deploy gate, backend/finlit/jobs/deploy_gate.py, at most DEPLOY_HOLD_MAX_MIN = 150 minutes). While that move waits,
# $STATE/jobs_pending is there and every check here asks again; nothing else waits for it.
#
# Website deploys are batched (11 Dec 2026): at most one every AUTO_DEPLOY_MIN_GAP_MIN minutes (default 15; 0 = no limit). Merges that arrive meanwhile
# wait for the next slot and go out together, as the newest green commit. This is acceptable only because a website deploy no longer drops a request
# (deploy.sh handoff_app: a second website container serves while the first restarts). What it saves is the cost of each deploy on this 2-CPU, 2 GB
# server: two website starts (CPU for about a minute) and two website containers in memory for a minute or two, which used to come 30 to 60 times a
# day. What it costs: a merged fix can reach the site up to that many minutes later. `now`, `force` and `skip-ci` never wait for the slot.
#
# Configuration: $FINLIT_HOME/auto-deploy.conf, lines NAME=value (read, never executed): REPO_URL, REPO_BRANCH, REPO_SUBDIR; for the checks: CI_GATE (on/off,
# default on), CI_REPO (owner/name, default read from a github.com REPO_URL), CI_REQUIRE (comma-separated workflow names that must have run, default
# "Platform CI,Security"), CI_IGNORE (default "platform-image"), CI_WAIT_WARN_MIN, AUTO_DEPLOY_LOOKBACK (default 20), CI_ASK_MAX (default 12),
# AUTO_DEPLOY_MIN_GAP_MIN (default 15); for the backup before a deploy: BACKUP_REUSE_MIN (120), BACKUP_WAIT_MIN (20), RUN_BUDGET_MIN (25), BACKUP_GIVE_UP_MIN (180).
# A private repository: put a read-only token alone in $FINLIT_HOME/git-token (chmod 600); it is handed to git for this run only, never printed.
set -uo pipefail

FINLIT_HOME="${FINLIT_HOME:-/opt/finlit}"
CONF="$FINLIT_HOME/auto-deploy.conf"
STATE="$FINLIT_HOME/state"
LOGDIR="$FINLIT_HOME/logs"
LOG="$LOGDIR/auto-deploy.log"
mkdir -p "$STATE" "$LOGDIR"
log() { printf '%s %s\n' "$(date '+%F %T')" "$*" | tee -a "$LOG"; }

conf() {  # conf NAME DEFAULT: a value from the configuration file (the last one wins), or the default
  local v; v="$(grep -E "^[[:space:]]*$1=" "$CONF" 2>/dev/null | tail -n 1 | sed -E "s/^[[:space:]]*$1=//; s/[[:space:]]+$//")" || true
  v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  printf '%s' "${v:-$2}"
}
REPO_URL="$(conf REPO_URL https://github.com/Yusra-Khan532/Financial-Portfolio.git)"
REPO_BRANCH="$(conf REPO_BRANCH main)"
REPO_SUBDIR="$(conf REPO_SUBDIR finlit-platform)"
CI_REPO="$(conf CI_REPO "$(printf '%s' "$REPO_URL" | sed -nE 's#^https://github\.com/([^/]+/[^/]+)$#\1#p' | sed -E 's#\.git$##; s#/$##')")"
DEPLOY_SH="${DEPLOY_SH:-$FINLIT_HOME/src/$REPO_SUBDIR/deploy/aws/deploy.sh}"
image_id() { if [ -n "${IMAGE_ID_CMD:-}" ]; then sh -c "$IMAGE_ID_CMD" 2>/dev/null; else docker image inspect -f '{{.Id}}' finlit-app:current 2>/dev/null; fi; }

case "${1:-check}" in
  pause)  : > "$STATE/auto_paused"; log "auto-deploy paused (resume with: auto-deploy.sh resume)"; exit 0 ;;
  resume) rm -f "$STATE/auto_paused"; log "auto-deploy resumed"; exit 0 ;;
  status)
    echo "follows:        $REPO_URL  branch $REPO_BRANCH  folder $REPO_SUBDIR"
    echo "paused:         $([ -e "$STATE/auto_paused" ] && echo yes || echo no)"
    echo "deployed sha:   $(cat "$STATE/auto_deployed_sha" 2>/dev/null || echo none)   (the running image: $(cat "$STATE/current_commit" 2>/dev/null || echo unknown))"
    echo "failed sha:     $(cat "$STATE/auto_failed_sha" 2>/dev/null || echo none)"
    echo "checks gate:    $(conf CI_GATE on) (asks ${CI_REPO:-no GitHub repository}); last verdict: $(cat "$STATE/ci_note" 2>/dev/null || echo none)"
    echo "deploy slot:    at most one website deploy every ${AUTO_DEPLOY_MIN_GAP_MIN:-$(conf AUTO_DEPLOY_MIN_GAP_MIN 15)} minutes; last one started $(d="$(cat "$STATE/last_deploy_at" 2>/dev/null)"; [ -n "$d" ] && date -d "@$d" '+%F %T' 2>/dev/null || echo never)"
    echo "backup:         $([ -s "$STATE/backup_asked_at" ] && echo "the deploy waits for the backup asked at $(date -d "@$(cat "$STATE/backup_asked_at")" '+%F %T' 2>/dev/null)$([ -s "$STATE/backup_started_at" ] && echo ", started in the backup container")" || echo "none waited for")"
    echo "jobs container: $([ -s "$STATE/jobs_pending" ] && echo "waiting to move to the new job code: $(cat "$STATE/jobs_note" 2>/dev/null)" || echo "up to date")"
    command -v systemctl >/dev/null && systemctl list-timers finlit-auto-deploy.timer --no-pager 2>/dev/null | head -3
    echo "--- last log lines"; tail -n 12 "$LOG" 2>/dev/null
    exit 0 ;;
  check|now|force|skip-ci) ;;
  *) echo "usage: auto-deploy.sh [now|force|skip-ci|status|pause|resume]" >&2; exit 2 ;;
esac

exec 8>"$STATE/auto_deploy.lock"
flock -n 8 || exit 0                                    # a check is already running
RUN_STARTED="$(date +%s)"                               # systemd stops a check after 45 minutes: the backup wait keeps inside RUN_BUDGET_MIN of it

# Housekeeping: when the disk is DISK_CLEAN_PCT full (default 78) or more, free build cache and unused images, at most once every 30 minutes. This runs on the
# server itself, before anything else, so it also works while deploys are paused or nothing new has been committed.
disk_pct() { if [ -n "${DISK_PCT_CMD:-}" ]; then sh -c "$DISK_PCT_CMD" 2>/dev/null; else df --output=pcent / 2>/dev/null | tail -n 1 | tr -dc '0-9'; fi; }
housekeeping() {
  local pct last now dlast
  pct="$(disk_pct)"; [ -n "$pct" ] || return 0
  now="$(date +%s)"
  # every day, whatever the disk says: clear the waste (build cache, unused images, stopped containers, old logs) before it can pile up
  dlast="$(cat "$STATE/last_daily_clean" 2>/dev/null || echo 0)"
  if [ $((now - dlast)) -ge "$(conf DAILY_CLEAN_SECONDS 86400)" ]; then
    echo "$now" > "$STATE/last_daily_clean"
    log "daily cleaning of waste (disk ${pct}% full)"
    bash "$DEPLOY_SH" clean >> "$LOG" 2>&1 || log "the daily cleaning did not finish (see above)"
    return 0
  fi
  [ "$pct" -ge "$(conf DISK_CLEAN_PCT 78)" ] || return 0
  last="$(cat "$STATE/last_clean" 2>/dev/null || echo 0)"
  [ $((now - last)) -ge 1800 ] || return 0
  echo "$now" > "$STATE/last_clean"
  log "the disk is ${pct}% full: cleaning build cache and unused images"
  bash "$DEPLOY_SH" clean >> "$LOG" 2>&1 || log "the cleaning did not finish (see above)"
}
housekeeping
# The database backups off this server (deploy/aws/backup-offsite.sh, the owner, 11 Dec 2026): once an hour, also while deploys are paused, and only once
# BACKUP_REMOTE is set in .env.aws. Each dump is copied and checked there; then this server keeps only the newest BACKUP_LOCAL_KEEP (2).
offsite() {
  grep -qE '^[[:space:]]*BACKUP_REMOTE=[^[:space:]]' "$FINLIT_HOME/.env.aws" 2>/dev/null || return 0
  local now last; now="$(date +%s)"; last="$(cat "$STATE/last_offsite" 2>/dev/null || echo 0)"
  [ $((now - last)) -ge "$(conf OFFSITE_EVERY_SECONDS 3600)" ] || return 0
  echo "$now" > "$STATE/last_offsite"
  timeout 3000 bash "$DEPLOY_SH" offsite >> "$LOG" 2>&1 || log "the backup copy to the other server did not finish (see above); tried again in an hour"
}
offsite
[ ! -e "$STATE/auto_paused" ] || exit 0
GIT_TOKEN_FILE="$FINLIT_HOME/git-token"
if [ -r "$GIT_TOKEN_FILE" ]; then
  GIT_TOKEN="$(tr -d '[:space:]' < "$GIT_TOKEN_FILE")"; export GIT_TOKEN
  ASKPASS="$(mktemp)"; chmod 700 "$ASKPASS"
  printf '#!/bin/sh\ncase "$1" in\n  Username*) echo x-access-token ;;\n  *) printf "%%s\\n" "$GIT_TOKEN" ;;\nesac\n' > "$ASKPASS"
  export GIT_ASKPASS="$ASKPASS"; trap 'rm -f "$ASKPASS"' EXIT
fi
export GIT_TERMINAL_PROMPT=0

# A jobs container still waiting to move to the code that is already deployed (see the header): ask again at every check.
jobs_pending() {
  [ -s "$STATE/jobs_pending" ] || return 0
  [ -f "$DEPLOY_SH" ] || return 0
  local out
  out="$(bash "$DEPLOY_SH" jobs 2>&1 | tail -n 1)"
  same_note "$out" || log "jobs container: ${out#    }"
  printf '%s\n' "$out" > "$STATE/jobs_note"
}
same_note() { [ "$(printf '%s' "$1" | tr -d '0-9')" = "$(tr -d '0-9' < "$STATE/jobs_note" 2>/dev/null)" ]; }   # the same wait, whatever the minutes say

# The checks gate (see the header). ci_runs SHA prints GitHub's JSON list of the workflow runs a push of SHA started (CI_RUNS_CMD replaces the call in tests).
ci_runs() {
  if [ -n "${CI_RUNS_CMD:-}" ]; then CI_SHA="$1" sh -c "$CI_RUNS_CMD" 2>/dev/null; return; fi
  [ -n "$CI_REPO" ] || return 1
  local url="https://api.github.com/repos/$CI_REPO/actions/runs?head_sha=$1&event=push&per_page=100" hdr out
  if [ -n "${GIT_TOKEN:-}" ]; then                     # the token goes in a header file, never on the command line
    hdr="$(mktemp)"; chmod 600 "$hdr"; printf 'Authorization: Bearer %s\n' "$GIT_TOKEN" > "$hdr"
    out="$(curl -fsS -m 20 -H 'Accept: application/vnd.github+json' -H @"$hdr" "$url" 2>/dev/null)"; rm -f "$hdr"
    [ -n "$out" ] && { printf '%s' "$out"; return 0; }   # a token without access to the checks: ask as a visitor (a public repository answers)
  fi
  curl -fsS -m 20 -H 'Accept: application/vnd.github+json' "$url" 2>/dev/null
}
# ci_verdict SHA prints one line: green|pending|red|unknown, then the detail
ci_verdict() {
  local json; json="$(ci_runs "$1")" || json=""
  [ -n "$json" ] || { echo "unknown: GitHub could not be asked about the checks${CI_REPO:+ of $CI_REPO}"; return; }
  command -v python3 >/dev/null || { echo "unknown: python3 is needed to read the checks"; return; }
  CI_REQUIRE="$(conf CI_REQUIRE 'Platform CI,Security')" CI_IGNORE="$(conf CI_IGNORE platform-image)" python3 -c '
import json, os, sys
try:
    runs = json.loads(sys.stdin.read())["workflow_runs"]
except Exception:
    print("unknown: GitHub answered something that is not a list of runs"); sys.exit(0)
names = lambda v: [x.strip() for x in os.environ.get(v, "").split(",") if x.strip()]
ignore = set(names("CI_IGNORE"))
latest = {}
for r in runs:                                          # the newest run of each workflow (a re-run replaces the run it repeats)
    k = (r.get("run_attempt") or 1, r.get("created_at") or "", r.get("id") or 0)
    if r.get("name") not in ignore and (r.get("name") not in latest or k > latest[r["name"]][0]):
        latest[r.get("name")] = (k, r)
missing = [n for n in names("CI_REQUIRE") if n not in latest]
red = sorted("%s %s" % (n, r[1].get("conclusion")) for n, r in latest.items()
             if r[1].get("status") == "completed" and r[1].get("conclusion") not in ("success", "skipped", "neutral"))
running = sorted(n for n, r in latest.items() if r[1].get("status") != "completed")
if red:
    print("red: " + ", ".join(red))
elif missing or running:
    print("pending: waiting for " + ", ".join(running + [m + " (not started)" for m in missing]))
else:
    print("green: " + ", ".join(sorted(latest)) + " passed")
' <<<"$json"
}
ci_note() {   # log a verdict for a commit once, when it changes; returns 1 when it was the same as last time (nothing logged)
  local line="${1:0:12} $2"
  [ "$line" != "$(cat "$STATE/ci_note" 2>/dev/null)" ] || return 1
  printf '%s\n' "$line" > "$STATE/ci_note"; log "checks of $1: $2"
}

remote="$(git ls-remote "$REPO_URL" "refs/heads/$REPO_BRANCH" 2>/dev/null | cut -f1 | head -n 1)"
if ! printf '%s' "$remote" | grep -Eq '^[0-9a-f]{40}$'; then
  [ "${1:-check}" = now ] && echo "could not read $REPO_BRANCH of $REPO_URL (network, wrong branch, or a private repository without $FINLIT_HOME/git-token)"
  jobs_pending                                           # a waiting jobs move needs nothing from the network
  exit 0                                                 # not reachable right now: try again at the next tick
fi
deployed="$(cat "$STATE/auto_deployed_sha" 2>/dev/null || true)"
failed="$(cat "$STATE/auto_failed_sha" 2>/dev/null || true)"
if [ -z "$deployed" ] && [ -d "$FINLIT_HOME/src/.git" ] && [ "$(git -C "$FINLIT_HOME/src" rev-parse HEAD 2>/dev/null)" = "$remote" ]; then
  echo "$remote" > "$STATE/auto_deployed_sha"; deployed="$remote"      # the server already runs exactly this commit
fi
failed_before() { [ -n "$1" ] && { [ "$1" = "$failed" ] || grep -qx "$1" "$STATE/auto_failed_list" 2>/dev/null; }; }
if [ "$remote" = "$deployed" ]; then
  [ "${1:-check}" = now ] && echo "nothing to do: $remote is already deployed"
  rm -f "$STATE/backup_asked_at" "$STATE/backup_started_at" "$STATE/backup_note"   # no deploy waits for a backup any more
  if [ "${1:-check}" = force ] && [ -f "$DEPLOY_SH" ]; then
    log "force: moving the jobs container to the deployed code at once"; bash "$DEPLOY_SH" jobs force >> "$LOG" 2>&1
  else
    jobs_pending
  fi
  exit 0
fi
[ -x "$DEPLOY_SH" ] || [ -f "$DEPLOY_SH" ] || { log "cannot deploy $remote: $DEPLOY_SH not found (a first deploy by hand is needed)"; exit 0; }

# The deploy slot (see the header): within AUTO_DEPLOY_MIN_GAP_MIN minutes of the last website deploy nothing new is deployed, and GitHub is not asked either;
# a waiting jobs move is still asked at every check. Said once per waiting commit.
gap_min="${AUTO_DEPLOY_MIN_GAP_MIN:-$(conf AUTO_DEPLOY_MIN_GAP_MIN 15)}"
case "$gap_min" in ''|*[!0-9]*) gap_min=15 ;; esac
last_at="$(cat "$STATE/last_deploy_at" 2>/dev/null || true)"; case "$last_at" in ''|*[!0-9]*) last_at=0 ;; esac
if [ "${1:-check}" = check ] && [ "$gap_min" -gt 0 ] && [ $(( $(date +%s) - last_at )) -lt $(( gap_min * 60 )) ]; then
  if [ "$(cat "$STATE/slot_note" 2>/dev/null)" != "$remote" ]; then
    echo "$remote" > "$STATE/slot_note"
    log "new commit $remote waits for the next deploy slot at $(date -d "@$(( last_at + gap_min * 60 ))" '+%H:%M' 2>/dev/null || echo soon) (at most one website deploy every $gap_min minutes; commits merged meanwhile go out together)"
  fi
  jobs_pending
  exit 0
fi

# The commits newer than the deployed one, newest first (first-parent: the merges on the branch), at most AUTO_DEPLOY_LOOKBACK of them. A small bare copy of
# the branch's recent history is kept in $STATE/git-cache; it never touches the checkout that runs the site.
# When it cannot be read, the reason is logged (once, until it changes) and the gate decides on the newest commit alone, as before. Until 29 Nov 2026 git's
# words were thrown away and a broken copy was never repaired, so on the live server the gate saw only the newest commit for hours and said nothing.
history_note() {   # history_note TEXT: log TEXT once (the same text is not logged again); an empty TEXT forgets it
  if [ -z "$1" ]; then [ ! -s "$STATE/history_note" ] || { rm -f "$STATE/history_note"; log "the branch's history can be read again"; }; return 0; fi
  [ "$1" != "$(cat "$STATE/history_note" 2>/dev/null)" ] || return 0
  printf '%s\n' "$1" > "$STATE/history_note"; log "$1"
}
history_read() {   # history_read CACHE N: fetch the branch's last N commits into CACHE and print them; git's own words go to $STATE/history_err
  { [ -d "$1" ] || git init -q --bare "$1"; } > "$STATE/history_err" 2>&1 || return 1
  git -c safe.directory="$1" -C "$1" fetch -q --depth "$2" "$REPO_URL" "refs/heads/$REPO_BRANCH" > "$STATE/history_err" 2>&1 || return 1
  git -c safe.directory="$1" -C "$1" rev-list --first-parent -n "$2" FETCH_HEAD 2> "$STATE/history_err"
}
history_why() { tail -n 2 "$STATE/history_err" 2>/dev/null | tr '\n' ' ' | sed -E 's/[[:space:]]+$//'; }
# The copy gains a pack of objects at every check and git never tidies it: on the live server it had grown to 3.6 GB by 11 Dec 2026 (about 300 MB a day;
# 80 MB when new). Once an hour its size is read, and a copy over HISTORY_CACHE_MAX_MB (default 300) is made again from nothing at that check.
history_trim() {   # history_trim CACHE
  local now last mb max; now="$(date +%s)"; last="$(cat "$STATE/history_sized" 2>/dev/null || echo 0)"
  [ -d "$1" ] && [ $((now - last)) -ge 3600 ] || return 0
  echo "$now" > "$STATE/history_sized"
  mb="$(du -sm "$1" 2>/dev/null | cut -f1)"; max="$(conf HISTORY_CACHE_MAX_MB 300)"
  [ -n "$mb" ] && [ "$mb" -gt "$max" ] || return 0
  rm -rf "$1" 2>/dev/null && log "the history copy had grown to ${mb} MB (over ${max} MB): made again from nothing"
}
candidates() {
  local cache="$STATE/git-cache" n revs c why now last; n="$(conf AUTO_DEPLOY_LOOKBACK 20)"
  if [ -e "$cache" ] && [ ! -O "$cache" ]; then      # made by another user (a check run by hand with sudo): git will not write to it, so keep one of our own
    history_note "the history copy $cache belongs to another user, not $(id -un): using $cache-$(id -un) (to tidy up: sudo rm -rf $cache)"
    cache="$cache-$(id -un)"
  fi
  history_trim "$cache"
  # read the whole list before the loop below: a loop that stopped early on a pipe from git made git fail (SIGPIPE, under pipefail) now and then
  if ! revs="$(history_read "$cache" "$n")" || [ -z "$revs" ]; then
    why="$(history_why)"; now="$(date +%s)"; last="$(cat "$STATE/history_rebuilt" 2>/dev/null || echo 0)"
    if [ $((now - last)) -lt 3600 ]; then           # made again less than an hour ago: do not download it again at every check
      history_note "the branch's history could not be read (git: ${why:-no message}); deciding on the newest commit alone"; return 1
    fi
    echo "$now" > "$STATE/history_rebuilt"          # a broken copy (a fetch cut off, a stale lock, files another user wrote): make it again from nothing
    rm -rf "$cache" 2>/dev/null; [ ! -e "$cache" ] || { cache="$STATE/git-cache-$(id -un)"; rm -rf "$cache" 2>/dev/null; }
    if ! revs="$(history_read "$cache" "$n")" || [ -z "$revs" ]; then
      history_note "the branch's history could not be read (git: ${why:-no message}; made again from nothing, git: $(history_why)); deciding on the newest commit alone"
      return 1
    fi
    log "the history copy could not be read (git: ${why:-no message}): made again from nothing, it reads now"
  fi
  history_note ""
  while read -r c; do
    [ -n "$c" ] || continue
    [ "$c" = "$deployed" ] && break                  # never backwards: stop at the deployed commit
    printf '%s\n' "$c"
  done <<<"$revs"
}
# ci_cached SHA: sets CI_V to a green verdict seen before (free), else asks GitHub (at most CI_ASK_MAX times per check) and keeps a final answer. It is called
# directly, never in $(...): a subshell would lose the count, and until 29 Nov 2026 it did, so the limit was never kept (every commit was asked, every check).
asked=0; CI_V=""
ci_cached() {
  CI_V="$(grep -m1 "^$1 " "$STATE/ci_verdicts" 2>/dev/null | cut -d' ' -f2-)"
  [ -z "$CI_V" ] || return 0
  if [ "$asked" -ge "$(conf CI_ASK_MAX 12)" ]; then CI_V="pending: not asked in this check (CI_ASK_MAX)"; return 0; fi
  asked=$((asked + 1))
  CI_V="$(ci_verdict "$1")"
  if [ "${CI_V%%:*}" = green ]; then              # only green is final: a red commit can still turn green on a re-run, so it is asked again
    printf '%s %s\n' "$1" "$CI_V" >> "$STATE/ci_verdicts"
    tail -n 200 "$STATE/ci_verdicts" > "$STATE/ci_verdicts.tmp" && mv -f "$STATE/ci_verdicts.tmp" "$STATE/ci_verdicts"
  fi
}

# The backup before a deploy (11 Dec 2026). Every deploy used to start with a full copy of the database (pg_dump, about 900 MB compressed). Measured on the
# live server on 11 Dec 2026: 3.5 minutes when the server is quiet, 8 to 24 minutes while jobs run, and 15 copies between 15:21 and 20:44 UTC; from 15:21 to
# 17:35 UTC a copy was running 79 of the 134 minutes. Each copy reads the whole database, and the jobs' queries waited behind it: about 20 jobs failed with
# TimeoutError (a query over 10 s) in that window, each failure inside or next to a copy. Now a deploy takes a new copy only when it is needed:
#   - the deploy changes what the database holds when the site starts (a file in DATA_PATHS: the SQL migrations, store.py's migrate() and the one-time
#     data changes it runs), or it cannot be told (the history copy lacks a commit, git fails): ALWAYS a new copy, as before;
#   - otherwise, when the newest saved copy (each one is checked with pg_restore --list before it is kept) is less than BACKUP_REUSE_MIN minutes old
#     (default 120; 0 = always a new copy), that copy is the restore point of this deploy and the log names it;
#   - no saved copy can be read, or it is older: a new copy, as before.
# A deploy that changes no data paths changes no stored data by itself; what jobs and members write between the copy and the deploy is the same risk the
# nightly backup always had. The changes a restore is for are the irreversible ones: SQL migrations and one-time conversions (iq_retire), recorded in
# schema_migrations. The seed syncs migrate() also runs (Global Desk, FinLit Learn) keep tables in step with the code and run again at every release,
# so a rollback of the code puts them back by itself; their modules and data files are in DATA_PATHS all the same, as extra care.
# backend/tests/test_deploy_data_paths.py fails when migrate() runs a module that DATA_PATHS does not name.
DATA_PATHS="backend/finlit/migrations backend/finlit/store.py backend/finlit/iq_retire.py backend/finlit/world/register.py backend/finlit/world/register_data.py backend/finlit/world/entities.py backend/finlit/world/entity_data.py backend/finlit/world/channels.py backend/finlit/world/channel_data.py backend/finlit/world/exposure.py backend/finlit/learn backend/finlit/mfflags/config.py backend/finlit/mfflags/defaults.py"
newest_backup() {   # the name of the newest saved copy, e.g. finlit-2026-12-11_203958.dump (BACKUP_NEWEST_CMD replaces the call in tests)
  if [ -n "${BACKUP_NEWEST_CMD:-}" ]; then sh -c "$BACKUP_NEWEST_CMD" 2>/dev/null; return; fi
  timeout 60 bash "$DEPLOY_SH" backup-newest 2>/dev/null
}
data_changed() {   # data_changed FROM TO: 0 = the deploy changes a data path or it cannot be told; 1 = it changes none (both commits read)
  local c paths=() p
  [ -n "$1" ] && [ -n "$2" ] || return 0
  for p in $DATA_PATHS; do paths+=("${REPO_SUBDIR:+$REPO_SUBDIR/}$p"); done
  for c in "$STATE/git-cache" "$STATE/git-cache-$(id -un)"; do
    [ -d "$c" ] || continue
    git -c safe.directory="$c" -C "$c" cat-file -e "$1^{commit}" 2>/dev/null && git -c safe.directory="$c" -C "$c" cat-file -e "$2^{commit}" 2>/dev/null || continue
    local out; out="$(git -c safe.directory="$c" -C "$c" diff --name-only "$1" "$2" -- "${paths[@]}" 2>/dev/null)" || return 0
    [ -n "$out" ] && return 0
    return 1
  done
  return 0
}
backup_reusable() {   # prints why; 0 = the newest saved copy is this deploy's restore point, 1 = take a new copy
  local max name stamp at age
  max="$(conf BACKUP_REUSE_MIN 120)"; case "$max" in ''|*[!0-9]*) max=120 ;; esac
  [ "$max" -gt 0 ] || { echo "BACKUP_REUSE_MIN=0: a new copy at every deploy"; return 1; }
  if data_changed "$deployed" "$DEPLOY_SHA"; then echo "this deploy may change what the database holds, or that cannot be told"; return 1; fi
  name="$(newest_backup | tail -n 1 | tr -d '[:space:]')"
  stamp="$(printf '%s' "$name" | sed -nE 's/^finlit-([0-9]{4}-[0-9]{2}-[0-9]{2})_([0-9]{2})([0-9]{2})([0-9]{2})\.dump$/\1 \2:\3:\4/p')"
  [ -n "$stamp" ] || { echo "no saved copy could be read"; return 1; }
  at="$(date -u -d "$stamp" +%s 2>/dev/null)" || { echo "the newest copy's time could not be read"; return 1; }
  age=$(( ( $(date +%s) - at ) / 60 ))
  if [ "$age" -lt 0 ] || [ "$age" -ge "$max" ]; then echo "the newest copy, $name, is $age minutes old"; return 1; fi
  echo "the newest copy, $name ($age minutes old, under BACKUP_REUSE_MIN=$max), is this deploy's restore point; it changes no migration or start-up data step"
  return 0
}
# The new copy runs on its own (18 Dec 2026). It used to run inside this check, and systemd stops the check at its 45-minute limit (TimeoutStartSec in
# install-auto-deploy.sh). Measured on the live server on 18 Dec 2026: with the server loaded (load 14 on 2 CPUs, 167 MB of memory free) a copy took more than
# 37 minutes, so systemd stopped the check at 03:13 and 03:59 UTC with the copy unfinished; the next check began a new copy from nothing, which was stopped
# too, and nothing was deployed for over five hours while each attempt loaded the database again. Now the copy is started inside the backup container
# (deploy.sh backup-start), where stopping this check does not stop it, and its request time is kept in $STATE/backup_asked_at:
#   - a saved copy that began at or after the request is this deploy's restore point: the deploy goes on (as soon as it is there, in this check or a later one);
#   - a copy is running (deploy.sh backup-running): this check waits for it at most BACKUP_WAIT_MIN minutes (default 20) and never past RUN_BUDGET_MIN
#     minutes (default 25) since it began, so the deploy keeps the rest of the 45 minutes; then it leaves, and the next check waits again for the SAME copy;
#   - no copy runs and none was started for this request: one is started (never two at once: a running copy, the nightly one too, is waited for first);
#   - the copy started for this request ended without a saved file, or no answer comes for BACKUP_GIVE_UP_MIN minutes (default 180): the deploy goes on with
#     a warning, as it always did when the backup failed (the nightly backup and the hourly copies on the other server exist).
backup_running() {   # 0 = a pg_dump copy runs, 1 = none, 2 = it cannot be told (BACKUP_RUNNING_CMD replaces the call in tests)
  local n
  if [ -n "${BACKUP_RUNNING_CMD:-}" ]; then n="$(sh -c "$BACKUP_RUNNING_CMD" 2>/dev/null)"; else n="$(timeout 60 bash "$DEPLOY_SH" backup-running 2>/dev/null)"; fi
  n="$(printf '%s' "$n" | tail -n 1 | tr -dc '0-9')"
  [ -n "$n" ] || return 2
  [ "$n" -gt 0 ] && return 0
  return 1
}
copy_started_at() {   # copy_started_at NAME: the epoch second a saved copy began (from its name), or nothing
  local stamp; stamp="$(printf '%s' "$1" | sed -nE 's/^finlit-([0-9]{4}-[0-9]{2}-[0-9]{2})_([0-9]{2})([0-9]{2})([0-9]{2})\.dump$/\1 \2:\3:\4/p')"
  [ -n "$stamp" ] && date -u -d "$stamp" +%s 2>/dev/null
}
backup_note() {   # backup_note TEXT: log TEXT once per request (the same text is not logged again)
  [ "$1" != "$(cat "$STATE/backup_note" 2>/dev/null)" ] || return 0
  printf '%s\n' "$1" > "$STATE/backup_note"; log "$1"
}
backup_done() { rm -f "$STATE/backup_asked_at" "$STATE/backup_started_at" "$STATE/backup_note"; }
fresh_backup() {   # 0 = go on with the deploy (a fresh copy is saved, or the backup failed: said in the log); 1 = not yet, the next check looks again
  local asked started now name at waited_to r
  asked="$(cat "$STATE/backup_asked_at" 2>/dev/null)"; case "$asked" in ''|*[!0-9]*) asked="" ;; esac
  if [ -z "$asked" ]; then asked="$(date +%s)"; echo "$asked" > "$STATE/backup_asked_at"; rm -f "$STATE/backup_started_at" "$STATE/backup_note"; fi
  waited_to=$(( $(date +%s) + $(conf BACKUP_WAIT_MIN 20) * 60 ))
  [ -z "${BACKUP_WAIT_SECONDS:-}" ] || waited_to=$(( $(date +%s) + BACKUP_WAIT_SECONDS ))
  [ "$waited_to" -le $(( RUN_STARTED + $(conf RUN_BUDGET_MIN 25) * 60 )) ] || waited_to=$(( RUN_STARTED + $(conf RUN_BUDGET_MIN 25) * 60 ))
  local first=1
  while :; do
    name="$(newest_backup | tail -n 1 | tr -d '[:space:]')"
    at="$(copy_started_at "$name")"
    if [ -n "$at" ] && [ "$at" -ge "$asked" ] && [ "$at" -le $(( $(date +%s) + 60 )) ]; then   # begun after the request, not dated in the future
      log "the backup before the deploy is saved: $name (asked $(( ( $(date +%s) - asked ) / 60 )) minutes ago)"; backup_done; return 0
    fi
    if [ -z "$first" ] && [ "$(date +%s)" -ge "$waited_to" ]; then
      backup_note "the backup before the deploy is still running (asked $(date -d "@$asked" '+%H:%M' 2>/dev/null)); the deploy waits for it and the next check looks again"
      return 1
    fi
    first=""
    backup_running; r=$?
    started="$(cat "$STATE/backup_started_at" 2>/dev/null)"
    now="$(date +%s)"
    if [ "$r" = 1 ] && [ -n "$started" ]; then
      log "WARNING: the backup before the deploy ended without a saved copy (the deploy goes on: the nightly backup and the copies on the other server exist)"
      backup_done; return 0
    fi
    if [ $(( now - asked )) -ge $(( $(conf BACKUP_GIVE_UP_MIN 180) * 60 )) ]; then
      log "WARNING: no saved copy $(( (now - asked) / 60 )) minutes after the backup before the deploy was asked (the deploy goes on: the nightly backup and the copies on the other server exist)"
      backup_done; return 0
    fi
    if [ "$r" = 1 ]; then                          # nothing runs and nothing was started for this request: start it, in the backup container
      echo "$now" > "$STATE/backup_started_at"
      if bash "$DEPLOY_SH" backup-start >> "$LOG" 2>&1; then backup_note "the backup before the deploy started in the backup container"
      else log "WARNING: the backup before the deploy could not be started (the deploy goes on: the nightly backup and the copies on the other server exist)"; backup_done; return 0; fi
    elif [ "$r" = 2 ]; then
      backup_note "whether a backup is running cannot be told (deploy.sh backup-running); waiting, at most BACKUP_GIVE_UP_MIN minutes in all"
    fi
    sleep "${BACKUP_POLL_SECONDS:-15}"
  done
}

# The checks gate: deploy the newest commit whose checks are green (see the header)
target="$remote"
if [ "${1:-check}" = skip-ci ]; then
  if failed_before "$remote"; then log "skip-ci: $remote failed before; it waits for a new commit"; jobs_pending; exit 0; fi
  log "skip-ci: deploying $remote WITHOUT waiting for its checks (asked by hand)"
elif [ "$(conf CI_GATE on)" != off ]; then
  list="$(candidates)" || list=""
  [ -n "$list" ] || list="$remote"                   # the history could not be read: decide on the newest commit alone, as before
  target=""
  # the newest commit first: when it is green, it is the one to deploy
  if failed_before "$remote"; then head_verdict="failed: its deploy failed before; it waits for a new commit"; else ci_cached "$remote"; head_verdict="$CI_V"; fi
  [ "${head_verdict%%:*}" = green ] && target="$remote"
  if [ -z "$target" ]; then                          # then the others, OLDEST first, keeping the newest green one (every one is newer than the deployed one)
    while read -r c; do
      [ -n "$c" ] && [ "$c" != "$remote" ] || continue
      failed_before "$c" && continue                 # a commit whose deploy failed is never tried again
      ci_cached "$c"                                 # past CI_ASK_MAX only kept greens answer; the rest say pending, and the next check asks them
      if [ "${CI_V%%:*}" = green ]; then target="$c"; fi
    done < <(printf '%s\n' "$list" | awk '{ l[NR] = $0 } END { for (i = NR; i > 0; i--) print l[i] }')
  fi
  ci_note "$remote" "$head_verdict" || { [ "${1:-check}" = now ] && echo "checks of $remote: $head_verdict"; }   # a new verdict of the newest commit is logged (and shown)
  if [ "${head_verdict%%:*}" = pending ]; then         # a wait that runs long is said once
    since="$(sed -n "s/^$remote //p" "$STATE/ci_wait_since" 2>/dev/null)"
    [ -n "$since" ] || { since="$(date +%s)"; echo "$remote $since" > "$STATE/ci_wait_since"; }
    if [ $(( $(date +%s) - since )) -ge $(( $(conf CI_WAIT_WARN_MIN 90) * 60 )) ] && [ "$(cat "$STATE/ci_wait_warned" 2>/dev/null)" != "$remote" ]; then
      echo "$remote" > "$STATE/ci_wait_warned"; log "WARNING: the checks of $remote have not finished after $(conf CI_WAIT_WARN_MIN 90) minutes; still waiting (skip-ci deploys it anyway)"
    fi
  fi
  if [ -z "$target" ]; then
    [ "${1:-check}" = now ] && echo "nothing to do: no commit newer than ${deployed:-none} has green checks yet"
    rm -f "$STATE/backup_asked_at" "$STATE/backup_started_at" "$STATE/backup_note"
    jobs_pending
    exit 0
  fi
  [ "$target" = "$remote" ] || log "the newest green commit is $target (the newest, $remote, is ${head_verdict%%:*}): deploying it"
elif failed_before "$remote"; then
  [ "${1:-check}" = now ] && echo "nothing to do: $remote failed before; it waits for a new commit"
  jobs_pending; exit 0
fi
if [ "$target" = "$remote" ]; then rm -f "$STATE/ci_wait_since" "$STATE/ci_wait_warned"; fi
rm -f "$STATE/deploy_wait_note" "$STATE/deploy_now" "$STATE/jobs_note"   # deploy_* are notes of the old whole-deploy hold; nothing writes them now

DEPLOY_SHA="$target"
export REPO_URL REPO_BRANCH REPO_SUBDIR FINLIT_HOME DEPLOY_SHA
if [ -s "$STATE/backup_asked_at" ]; then           # a backup asked by an earlier check: wait for it (see "The new copy runs on its own")
  fresh_backup || { jobs_pending; exit 0; }
  log "new commit $target on $REPO_BRANCH (deployed: ${deployed:-none}): deploying"
elif why="$(backup_reusable)"; then
  log "new commit $target on $REPO_BRANCH (deployed: ${deployed:-none}): deploying"
  log "no new backup before the deploy: $why"
else
  log "new commit $target on $REPO_BRANCH (deployed: ${deployed:-none}): deploying"
  log "backup before the deploy${why:+ ($why)}"
  fresh_backup || { jobs_pending; exit 0; }
fi
date +%s > "$STATE/last_deploy_at"                  # the deploy slot starts now, once the backup is there (a failed deploy took its slot too)
before="$(image_id)"
bash "$DEPLOY_SH" deploy >> "$LOG" 2>&1
rc=$?
after="$(image_id)"
if [ "$rc" = 0 ]; then
  echo "$target" > "$STATE/auto_deployed_sha"; rm -f "$STATE/auto_failed_sha"
  # keep the installed copy of this script current (replaced atomically: the running copy is never edited in place)
  new="$FINLIT_HOME/src/$REPO_SUBDIR/deploy/aws/auto-deploy.sh"
  if [ -f "$new" ] && [ -d "$FINLIT_HOME/bin" ] && ! cmp -s "$new" "$FINLIT_HOME/bin/auto-deploy.sh"; then
    cp "$new" "$FINLIT_HOME/bin/auto-deploy.sh.new" && chmod 755 "$FINLIT_HOME/bin/auto-deploy.sh.new" && mv -f "$FINLIT_HOME/bin/auto-deploy.sh.new" "$FINLIT_HOME/bin/auto-deploy.sh"
  fi
  if [ "${1:-check}" = force ]; then log "force: moving the jobs container at once"; bash "$DEPLOY_SH" jobs force >> "$LOG" 2>&1; fi
  [ -s "$STATE/jobs_pending" ] && log "the jobs container moves to this code when the running long job is done"
  log "DEPLOYED $target"
  exit 0
fi
echo "$target" > "$STATE/auto_failed_sha"; echo "$target" >> "$STATE/auto_failed_list"
log "FAILED: deploying $target did not succeed (rc=$rc)"
if [ -n "$after" ] && [ "$after" != "$before" ]; then
  log "the new build is not healthy: going back to the previous build"
  if bash "$DEPLOY_SH" rollback >> "$LOG" 2>&1; then log "ROLLED BACK: the previous version is running again"; else log "ROLLBACK FAILED: look at the site by hand (deploy.sh status, deploy.sh logs app)"; fi
else
  log "the running build was not touched (the deploy stopped before replacing it)"
fi
log "$target will not be tried again; the next new green commit will be"
exit 1
