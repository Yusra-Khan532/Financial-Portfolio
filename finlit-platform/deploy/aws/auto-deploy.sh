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
# (a red one whose runs have all finished is kept too, since 21 Dec 2026, and asked again only with asks left over: a re-run can turn it green; see "Kept reds"); GitHub is asked at most CI_ASK_MAX (default 12, 29 Nov 2026) times per check: the server asks with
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
# "Platform CI,Security"), CI_IGNORE (default "platform-image"), CI_WAIT_WARN_MIN, AUTO_DEPLOY_LOOKBACK (default 20), AUTO_DEPLOY_LOOKBACK_MAX (default 60:
# how far back it reads when the window does not reach the deployed commit), CI_ASK_MAX (default 12),
# AUTO_DEPLOY_MIN_GAP_MIN (default 15).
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
    echo "jobs container: $([ -s "$STATE/jobs_pending" ] && echo "waiting to move to the new job code: $(cat "$STATE/jobs_note" 2>/dev/null)" || echo "up to date")"
    command -v systemctl >/dev/null && systemctl list-timers finlit-auto-deploy.timer --no-pager 2>/dev/null | head -3
    echo "--- last log lines"; tail -n 12 "$LOG" 2>/dev/null
    exit 0 ;;
  check|now|force|skip-ci) ;;
  *) echo "usage: auto-deploy.sh [now|force|skip-ci|status|pause|resume]" >&2; exit 2 ;;
esac

exec 8>"$STATE/auto_deploy.lock"
flock -n 8 || exit 0                                    # a check is already running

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
# One backup a day in another region (deploy/aws/backup-region.sh, launch step L1, task #667): looked at once an hour, and only once BACKUP_S3_BUCKET is set.
region_copy() {
  grep -qE '^[[:space:]]*BACKUP_S3_BUCKET=[^[:space:]]' "$FINLIT_HOME/.env.aws" 2>/dev/null || return 0
  local now last; now="$(date +%s)"; last="$(cat "$STATE/last_region_copy" 2>/dev/null || echo 0)"
  [ $((now - last)) -ge "$(conf REGION_EVERY_SECONDS 3600)" ] || return 0
  echo "$now" > "$STATE/last_region_copy"
  timeout 3000 bash "$DEPLOY_SH" region-copy >> "$LOG" 2>&1 || log "the backup did not reach the other region (see above); tried again in an hour"
}
region_copy
# The monthly restore test (deploy/aws/restore-test.sh, the same task): only while RESTORE_TEST=on, once a month, in the quiet gap; it checks the server first.
restore_test() {
  grep -qE '^[[:space:]]*RESTORE_TEST=["'\'']?on["'\'']?[[:space:]]*$' "$FINLIT_HOME/.env.aws" 2>/dev/null || return 0
  timeout 3600 bash "$DEPLOY_SH" restore-test due >> "$LOG" 2>&1 || log "the restore test did not pass (see above and Console > Storage)"
}
restore_test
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
    if not running and not missing and os.environ.get("CI_FINAL_FILE"):   # final: nothing will change it until somebody re-runs a check
        open(os.environ["CI_FINAL_FILE"], "w").write("final\n")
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
  if [ -z "$1" ]; then [ ! -s "$STATE/history_note" ] || { rm -f "$STATE/history_note"; log "the branch's history can be read again" >&2; }; return 0; fi
  [ "$1" != "$(cat "$STATE/history_note" 2>/dev/null)" ] || return 0
  printf '%s\n' "$1" > "$STATE/history_note"; log "$1" >&2   # stderr: it is called inside candidates(), whose output is the commit list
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
    log "the history copy could not be read (git: ${why:-no message}): made again from nothing, it reads now" >&2
  fi
  history_note ""
  # 20 Dec 2026 (for #898, the coordinator): live stayed on 7e5da3e from about 22:49 UTC with 29 commits above it. The window held the 20 newest, all still
  # running or red, and the only green ones (26th and 27th from the top) were outside it, so nothing was deployed although green commits existed. When the
  # window does not reach the deployed commit, the history is read further, up to AUTO_DEPLOY_LOOKBACK_MAX (default 60): the commits are still asked oldest
  # first, so the older ones nearest the deployed commit (where a green one waits) are asked first, within the same CI_ASK_MAX, and a green one kept
  # costs nothing. Logged once for each deployed commit.
  local max; max="$(conf AUTO_DEPLOY_LOOKBACK_MAX 60)"; case "$max" in ''|*[!0-9]*) max=60 ;; esac
  if [ -n "$deployed" ] && ! grep -qx "$deployed" <<<"$revs" && [ "$(grep -c . <<<"$revs")" -ge "$n" ] && [ "$max" -gt "$n" ] 2>/dev/null; then
    local more; if more="$(history_read "$cache" "$max")" && [ -n "$more" ]; then
      revs="$more"
      if [ "$(cat "$STATE/lookback_note" 2>/dev/null)" != "$deployed" ]; then
        echo "$deployed" > "$STATE/lookback_note"
        log "more than AUTO_DEPLOY_LOOKBACK=$n commits are above the deployed one ($deployed): reading up to AUTO_DEPLOY_LOOKBACK_MAX=$max of them, oldest asked first" >&2   # stderr: candidates() prints the commit list
      fi
    fi
  fi
  while read -r c; do
    [ -n "$c" ] || continue
    [ "$c" = "$deployed" ] && break                  # never backwards: stop at the deployed commit
    printf '%s\n' "$c"
  done <<<"$revs"
}
# ci_cached SHA: sets CI_V to a green verdict seen before (free), else asks GitHub (at most CI_ASK_MAX times per check) and keeps a final answer. It is called
# directly, never in $(...): a subshell would lose the count, and until 29 Nov 2026 it did, so the limit was never kept (every commit was asked, every check).
# Kept reds (21 Dec 2026, live: main green from about 19:15 UTC, nothing deployed): a red verdict whose runs had all finished used to be asked again at
# every check, and the oldest-first order spent the whole budget on the same old red commits (24 of 49 above the deployed one), so the green commit 25th
# from the bottom was never asked. Now such a FINAL red is kept in $STATE/ci_reds and, while CI_USE_KEPT_RED=1 (the first pass over the older commits),
# answered free, so the budget walks up to the newest green commit; the asks left over then go to the kept reds newer than that green one (a re-run can
# turn one green, and a new verdict replaces the kept one). A red with a run still going, or a required workflow not started, is never kept.
asked=0; CI_V=""; CI_KEPT=0; CI_USE_KEPT_RED=0
ci_cached() {
  CI_KEPT=0
  CI_V="$(grep -m1 "^$1 " "$STATE/ci_verdicts" 2>/dev/null | cut -d' ' -f2-)"
  [ -z "$CI_V" ] || return 0
  if [ "$CI_USE_KEPT_RED" = 1 ]; then
    CI_V="$(grep -m1 "^$1 " "$STATE/ci_reds" 2>/dev/null | cut -d' ' -f2-)"
    if [ -n "$CI_V" ]; then CI_KEPT=1; return 0; fi
  fi
  if [ "$asked" -ge "$(conf CI_ASK_MAX 12)" ]; then CI_V="pending: not asked in this check (CI_ASK_MAX)"; return 0; fi
  asked=$((asked + 1))
  rm -f "$STATE/ci_final"
  CI_V="$(CI_FINAL_FILE="$STATE/ci_final" ci_verdict "$1")"
  if [ -s "$STATE/ci_reds" ]; then                  # a new answer replaces a kept red
    grep -v "^$1 " "$STATE/ci_reds" > "$STATE/ci_reds.tmp"; mv -f "$STATE/ci_reds.tmp" "$STATE/ci_reds"
  fi
  if [ "${CI_V%%:*}" = green ]; then              # green is final: kept for good
    printf '%s %s\n' "$1" "$CI_V" >> "$STATE/ci_verdicts"
    tail -n 200 "$STATE/ci_verdicts" > "$STATE/ci_verdicts.tmp" && mv -f "$STATE/ci_verdicts.tmp" "$STATE/ci_verdicts"
  elif [ "${CI_V%%:*}" = red ] && [ -f "$STATE/ci_final" ]; then    # a final red is kept, and asked again only with budget left over (above)
    printf '%s %s\n' "$1" "$CI_V" >> "$STATE/ci_reds"
    tail -n 400 "$STATE/ci_reds" > "$STATE/ci_reds.tmp" && mv -f "$STATE/ci_reds.tmp" "$STATE/ci_reds"
  fi
  rm -f "$STATE/ci_final"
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
    mapfile -t olds < <(printf '%s\n' "$list" | awk '{ l[NR] = $0 } END { for (i = NR; i > 0; i--) print l[i] }')
    tidx=-1; kept=()
    CI_USE_KEPT_RED=1                                # first pass: kept reds answer free, so the budget reaches the commits not known yet
    for i in "${!olds[@]}"; do
      c="${olds[$i]}"
      [ -n "$c" ] && [ "$c" != "$remote" ] || continue
      failed_before "$c" && continue                 # a commit whose deploy failed is never tried again
      ci_cached "$c"                                 # past CI_ASK_MAX only kept verdicts answer; the rest say pending, and the next check asks them
      if [ "${CI_V%%:*}" = green ]; then target="$c"; tidx=$i; elif [ "$CI_KEPT" = 1 ]; then kept+=("$i"); fi
    done
    CI_USE_KEPT_RED=0                                # then the budget left over asks the kept reds newer than that green one again, oldest first
    for i in "${kept[@]}"; do
      [ "$i" -gt "$tidx" ] || continue
      [ "$asked" -lt "$(conf CI_ASK_MAX 12)" ] || break
      ci_cached "${olds[$i]}"
      if [ "${CI_V%%:*}" = green ]; then target="${olds[$i]}"; tidx=$i; fi
    done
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

# The host first (23 Dec 2026, for #899). The site stopped answering 01:30-01:39 UTC on 23 Dec: a deploy started on a host swapping 1.5 GB (pages
# read back from swap: 311 to 2,154 a second in the ten minutes before; memory pressure "full" up to 7%), and two website containers side by side
# (handoff_app) or an in-place restart under swap kept the site from answering for minutes. Measured 20-23 Dec (841 per-minute samples): a starting
# website container takes 300-380 MB (anon) in its first minutes, while MemAvailable is about 270-350 MB at every hour, so "free memory for a second
# container" is almost never there; what breaks the site is the host swapping ACTIVELY. So before the backup and before deploy.sh starts (nothing
# has changed yet: no checkout moved, no image tagged, no slot taken), the deploy waits for a calm host, read on the host itself:
#   pages read back from swap (/proc/vmstat pswpin) over HANDOVER_SWAPIN_WINDOW_S (60) s under HANDOVER_SWAPIN_MAX (500) a second;
#   memory pressure "full" avg60 (/proc/pressure/memory) under HANDOVER_PSI_FULL_MAX (3) %;
#   MemAvailable at least what a handover without a gap needs, HANDOVER_ROOM_MB (400), see avail_need below;
#   no long job running (job_runs in the database: bulk and audit jobs, HANDOVER_LONG_JOBS, pinned to the registry by
#   backend/tests/test_handover_gate_jobs.py), so the handover lands in a gap between long jobs' runs. finedge-capture is left out: under #2160 it
#   runs most of the night, its memory is small (about 115 MB), and the swap and pressure readings already catch what it adds.
# It asks again every HANDOVER_RECHECK_S (30) s, saying why with the numbers, for at most HANDOVER_WAIT_MIN (20) minutes; then the deploy is
# DEFERRED to a later check: not counted as failed, no deploy slot taken, the commit stays the one to deploy. A waiting jobs move is asked before
# the first wait, so it never waits for this. No job is stopped or paused for it. `force` skips the wait (an emergency; said in the log). HANDOVER_GATE=off turns
# it off (auto-deploy.conf).
HANDOVER_LONG_JOBS="backfill-dii backfill-history backfill-mf backtest-leadership breadth candles commodity-history company-brief coverage data-checks data-shadow discovery doc-history earnings-calls finedge-export fund-checks ingest ingest-day ingest-flagship integrity lab-scanner leadership mf-flags mf-screen news-sentiment own-embed peer-labels portfolios presets price-sections prism prune rebuild-metrics rotation-sets score score-mf sectors short-history stress technicals"
hconf() { local v; v="${!1:-$(conf "$1" "$2")}"; case "$v" in ''|*[!0-9.]*) echo "$2" ;; *) echo "$v" ;; esac; }
swapin_rate() {   # pages read back from swap per second over the window (HOST_SWAPIN_CMD replaces the reading in tests)
  if [ -n "${HOST_SWAPIN_CMD:-}" ]; then sh -c "$HOST_SWAPIN_CMD" 2>/dev/null; return; fi
  local w a b; w="$(hconf HANDOVER_SWAPIN_WINDOW_S 60)"
  a="$(awk '$1 == "pswpin" { print $2; exit }' "${HOST_VMSTAT:-/proc/vmstat}" 2>/dev/null)"; sleep "$w"
  b="$(awk '$1 == "pswpin" { print $2; exit }' "${HOST_VMSTAT:-/proc/vmstat}" 2>/dev/null)"
  [ -n "$a" ] && [ -n "$b" ] && awk -v a="$a" -v b="$b" -v w="$w" 'BEGIN { printf "%d", (b - a) / (w > 0 ? w : 1) }'
}
psi_full() { awk '$1 == "full" { for (i = 2; i <= NF; i++) if ($i ~ /^avg60=/) { sub(/^avg60=/, "", $i); print $i; exit } }' "${HOST_PSI:-/proc/pressure/memory}" 2>/dev/null; }
avail_mb() { awk '$1 == "MemAvailable:" { print int($2 / 1024); exit }' "${HOST_MEMINFO:-/proc/meminfo}" 2>/dev/null; }
long_now() {      # the long jobs running now, from the database (LONG_RUNNING_CMD replaces the query in tests); exit 1 when it cannot be read
  local q="SELECT coalesce(string_agg(DISTINCT job, ' ' ORDER BY job), '') FROM job_runs WHERE status = 'running' AND finished_at IS NULL AND started_at > now() - interval '6 hours' AND job = ANY (string_to_array('$HANDOVER_LONG_JOBS', ' '))"
  if [ -n "${LONG_RUNNING_CMD:-}" ]; then sh -c "$LONG_RUNNING_CMD"; return; fi
  timeout 60 bash "$DEPLOY_SH" compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -v ON_ERROR_STOP=1 -c "$1"' _ "$q" 2>/dev/null </dev/null
}
# ROOM FOR A HANDOVER WITHOUT A GAP (24 Dec 2026, #720). The gate let a deploy start from 250 MB, but deploy.sh hands over only with 400 (HANDOFF_RAM_MB)
# and otherwise restarts the website in place, after waiting 15 minutes for the room (wait_room, #2476). On 24 Dec at 16:00 IST no room came: 230 to
# 397 MB in 22 samples, and visitors had no answer for about 80 seconds. By then the backup, the new image and the migrations are done, so deploy.sh
# cannot put the deploy off; here nothing has changed yet. So the gate asks for the 400 itself, and without it the deploy is deferred like any other.
# The old 250 (HANDOVER_AVAIL_MIN_MB) is enough where a restart in place is accepted: in the quiet window (HANDOVER_QUIET, IST, 2130-2300), and once
# new versions have waited HANDOVER_ROOM_MAX_H (24) hours for room alone, so nothing waits for ever. HANDOVER_ROOM_MB=250 is the gate as before.
room_min() { hconf HANDOVER_AVAIL_MIN_MB 250; }
ist_hm() { echo "${HANDOVER_NOW_HM:-$(TZ=Asia/Kolkata date +%H%M)}"; }
quiet_now() { local q hm; q="${HANDOVER_QUIET:-$(conf HANDOVER_QUIET 2130-2300)}"; case "$q" in [0-2][0-9][0-5][0-9]-[0-2][0-9][0-5][0-9]) ;; *) q=2130-2300 ;; esac
  hm="$(ist_hm)"; [ "$((10#$hm))" -ge "$((10#${q%-*}))" ] && [ "$((10#$hm))" -lt "$((10#${q#*-}))" ]; }
room_waited_s() { local t; t="$(cat "$STATE/room_since" 2>/dev/null)"; case "$t" in ''|*[!0-9]*) echo 0 ;; *) echo $(( $(date +%s) - t )) ;; esac; }
avail_need() {    # the MemAvailable the gate asks for now, in MB
  local room low; room="$(hconf HANDOVER_ROOM_MB 400)"; low="$(room_min)"; room="${room%.*}"; low="${low%.*}"
  if [ "$room" -le "$low" ] || quiet_now || awk -v w="$(room_waited_s)" -v h="$(hconf HANDOVER_ROOM_MAX_H 24)" 'BEGIN { exit !(w >= h * 3600 && w > 0) }'; then echo "$low"; else echo "$room"; fi
}
host_calm() {     # 0 when the host is calm enough for a website handover; HOST_NOTE says what it read
  local rate psi av long need why=""; need="$(avail_need)"
  rate="$(swapin_rate)"; psi="$(psi_full)"; av="$(avail_mb)"
  if long="$(long_now)"; then :; else long="?"; fi
  HOST_NOTE="swap-in ${rate:-?}/s (under $(hconf HANDOVER_SWAPIN_MAX 500)), memory pressure full avg60 ${psi:-?}% (under $(hconf HANDOVER_PSI_FULL_MAX 3)), MemAvailable ${av:-?} MB (at least $need), long jobs running: ${long:-none}"
  [ -n "$rate" ] && [ "$rate" -ge "$(hconf HANDOVER_SWAPIN_MAX 500)" ] && why="$why, swapping actively"
  [ -n "$psi" ] && awk -v p="$psi" -v m="$(hconf HANDOVER_PSI_FULL_MAX 3)" 'BEGIN { exit !(p + 0 >= m + 0) }' && why="$why, memory pressure"
  [ "$long" != "?" ] && [ -n "$long" ] && why="$why, a long job is running"
  if [ -n "$av" ] && [ "$av" -lt "$need" ]; then
    # the hours count only while room is all that is missing: a host that is busy for another reason would not have deployed anyway
    [ -n "$why" ] || [ -s "$STATE/room_since" ] || date +%s > "$STATE/room_since"
    why="$why, too little memory available"
  fi
  HOST_WHY="${why#, }"
  [ -z "$why" ]
}
if [ "${1:-check}" != force ] && [ "${HANDOVER_GATE:-$(conf HANDOVER_GATE on)}" != off ]; then
  t0="$(date +%s)"; waited=0; asked_jobs=0
  until host_calm; do
    # a waiting jobs move is asked before the wait: it never waits for the website deploy (a calm host deploys at once, as before)
    [ "$asked_jobs" = 1 ] || { jobs_pending; asked_jobs=1; }
    waited=$(( $(date +%s) - t0 ))
    if [ "$waited" -ge $(( $(hconf HANDOVER_WAIT_MIN 20) * 60 )) ]; then
      log "deferred: $target is not deployed now (the host stayed busy for $(( waited / 60 )) minutes: $HOST_WHY; $HOST_NOTE); a later check deploys it"
      [ "${1:-check}" = now ] && echo "deferred: the host is busy ($HOST_WHY); a later check deploys $target"
      exit 0
    fi
    log "waiting for a calm host before deploying $target: $HOST_WHY ($HOST_NOTE); asking again in $(hconf HANDOVER_RECHECK_S 30) s"
    sleep "$(hconf HANDOVER_RECHECK_S 30)"
  done
  log "the host is calm for the handover: $HOST_NOTE"
elif [ "${1:-check}" = force ]; then
  log "force: deploying without waiting for a calm host"
fi

log "new commit $target on $REPO_BRANCH (deployed: ${deployed:-none}): deploying"
rm -f "$STATE/room_since"                            # this deploy goes: the next version starts its own wait for room
date +%s > "$STATE/last_deploy_at"                  # the deploy slot starts now (a failed deploy took its slot too)
DEPLOY_SHA="$target"
export REPO_URL REPO_BRANCH REPO_SUBDIR FINLIT_HOME DEPLOY_SHA
if why="$(backup_reusable)"; then
  log "no new backup before the deploy: $why"
else
  log "backup before the deploy${why:+ ($why)}"
  b0="$(date +%s)"
  bash "$DEPLOY_SH" backup >> "$LOG" 2>&1 || log "WARNING: the backup before the deploy failed (the deploy goes on: a nightly backup exists)"
  log "the backup before the deploy took $(( ($(date +%s) - b0) / 60 )) minutes (the service may run 3 hours: TimeoutStartSec in install-auto-deploy.sh)"
fi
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
