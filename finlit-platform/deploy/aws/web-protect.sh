#!/usr/bin/env bash
# Keeps the website's own memory in RAM when the server runs short (24 Dec 2026, task #912). A runtime setting only: nothing restarts, nothing is
# written to a file that outlives a reboot, and one command takes it back.
#
#   web-protect.sh            the same as "status": read-only, changes nothing
#   web-protect.sh status     what the server has now: cgroup version and Docker's cgroup driver, whether the kernel spreads protection down the tree
#                             (memory_recursiveprot), and for each container its memory, its swap, its protection (memory.low) and how often that
#                             protection was not enough (memory.events "low")
#   web-protect.sh apply MB   protect MB of the website container (`app`) from the server-wide reclaim: sets MemoryLow=MB on the container's scope and
#                             on system.slice above it, both with `systemctl set-property --runtime` (gone at the next reboot; the container's own
#                             value is also gone when a deploy recreates the container). Refuses while a long job runs, when the server is not cgroup v2
#                             with Docker's systemd driver, or when MB is not between 64 and 450 (the website's limit is 500 MB). Prints before and after.
#   web-protect.sh undo       takes it back: both values reset (MemoryLow= on the scope and on system.slice), read back as 0. No restart.
#
# Why (measured 24 Dec 2026, /api/jobs/status host samples): while company-brief (387 MB) or even technicals (84 MB) ran, the website's RSS fell from
# 330-440 MB to 154-225 MB three times in an hour with memory pressure "full" 5.6 to 9.7, far below its own 500 MB limit: the server-wide reclaim took its
# pages, not its limit. memory.low tells the kernel to take from the others first. It is soft: when nothing else can be reclaimed the kernel still takes
# from the website, so it can never cause an out-of-memory kill by itself. The cost goes to the others (a running job and the jobs' resident
# processes, db, redis): they swap more. The jobs keep their own 800 MB limit, so a job gets slower, not killed.
#
# Why system.slice too: on cgroup v2 a container's protection only counts up to what its parent has. Docker's systemd driver puts the container in
# system.slice, whose MemoryLow is 0 by default, so the container's value alone would do nothing.
#
# How to check it live: `status` here, and the website's own samples in /api/jobs/status: webCgLowMb (its memory.low) and webLowEvents (how often the
# kernel had to go below it).
#
# Tests: backend/tests/test_web_protect.py (fake cgroup tree, fake systemctl and docker). Overrides for them: CGROUP_ROOT, MOUNTINFO, SYSTEMCTL, DOCKER,
# LONG_RUNNING_CMD, WEB_CONTAINER, FINLIT_HOME.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FINLIT_HOME="${FINLIT_HOME:-/opt/finlit}"
STATE="$FINLIT_HOME/state"
CG="${CGROUP_ROOT:-/sys/fs/cgroup}"
MOUNTINFO="${MOUNTINFO:-/proc/self/mountinfo}"
SYSTEMCTL="${SYSTEMCTL:-sudo systemctl}"
DOCKER="${DOCKER:-docker}"
WEB="${WEB_CONTAINER:-finlit-app-1}"
PARENT="system.slice"
MB_MIN=64
MB_MAX=450
CONTAINERS="finlit-app-1 finlit-db-1 finlit-redis-1 finlit-jobs-1 finlit-caddy-1 finlit-waha-1"

say() { printf '%s\n' "$*"; }
note() {   # note TEXT: printed and kept in $STATE/web-protect.log (what changed, when)
  say "$*"; mkdir -p "$STATE" 2>/dev/null && printf '%s %s\n' "$(date -u '+%F %TZ')" "$*" >> "$STATE/web-protect.log" 2>/dev/null
  return 0
}
mb() { case "${1:-}" in ''|max) printf '%s' "${1:-?}" ;; *[!0-9]*) printf '?' ;; *) printf '%d' $(( $1 / 1048576 )) ;; esac; }
rd() { if [ -r "$1" ]; then head -n 1 "$1" 2>/dev/null; else printf '?'; fi; }
low_events() { awk '$1 == "low" { print $2; exit }' "$1/memory.events" 2>/dev/null || printf '?'; }
cid() { $DOCKER inspect -f '{{.Id}}' "$1" 2>/dev/null; }
scope_of() { local id; id="$(cid "$1")"; [ -n "$id" ] && printf '%s' "docker-$id.scope"; }

cgroup2() { [ -f "$CG/cgroup.controllers" ]; }
recursiveprot() { awk '/ - cgroup2 / { if ($0 ~ /memory_recursiveprot/) print "yes"; else print "no"; f = 1; exit } END { if (!f) print "?" }' "$MOUNTINFO" 2>/dev/null; }

long_now() {   # the long jobs running now (the same list and query as auto-deploy.sh's handover gate); exit 1 when it cannot be read
  if [ -n "${LONG_RUNNING_CMD:-}" ]; then sh -c "$LONG_RUNNING_CMD"; return; fi
  local jobs q
  jobs="$(sed -n 's/^HANDOVER_LONG_JOBS="\(.*\)"$/\1/p' "$HERE/auto-deploy.sh")"
  [ -n "$jobs" ] || return 1
  q="SELECT coalesce(string_agg(DISTINCT job, ' ' ORDER BY job), '') FROM job_runs WHERE status = 'running' AND finished_at IS NULL AND started_at > now() - interval '6 hours' AND job = ANY (string_to_array('$jobs', ' '))"
  timeout 60 bash "$HERE/deploy.sh" compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -v ON_ERROR_STOP=1 -c "$1"' _ "$q" 2>/dev/null </dev/null
}

status() {
  local drv
  drv="$($DOCKER info -f '{{.CgroupDriver}} cgroup v{{.CgroupVersion}}' 2>/dev/null || printf '?')"
  say "cgroup v2: $(cgroup2 && echo yes || echo no); Docker: ${drv:-?}; memory_recursiveprot: $(recursiveprot)"
  say "$PARENT: memory.low $(mb "$(rd "$CG/$PARENT/memory.low")") MB"
  say "container          memory MB  swap MB  memory.low MB  low events"
  local c s d
  for c in $CONTAINERS; do
    s="$(scope_of "$c")"; d="$CG/$PARENT/$s"
    if [ -z "$s" ] || [ ! -d "$d" ]; then printf '%-18s (not found)\n' "$c"; continue; fi
    printf '%-18s %9s  %7s  %13s  %10s\n' "$c" "$(mb "$(rd "$d/memory.current")")" "$(mb "$(rd "$d/memory.swap.current")")" \
      "$(mb "$(rd "$d/memory.low")")" "$(low_events "$d")"
  done
}

set_low() {   # set_low UNIT VALUE: VALUE is like 350M, or empty to reset
  $SYSTEMCTL set-property --runtime "$1" "MemoryLow=$2"
}

apply() {
  local want="${1:-}" s d long
  case "$want" in ''|*[!0-9]*) say "usage: web-protect.sh apply MB  (MB between $MB_MIN and $MB_MAX)"; return 2 ;; esac
  if [ "$want" -lt "$MB_MIN" ] || [ "$want" -gt "$MB_MAX" ]; then say "refused: $want MB is outside $MB_MIN to $MB_MAX (the website's limit is 500 MB)"; return 2; fi
  cgroup2 || { say "refused: this server is not on cgroup v2 ($CG/cgroup.controllers is missing); memory.low needs it"; return 3; }
  s="$(scope_of "$WEB")"; d="$CG/$PARENT/$s"
  if [ -z "$s" ] || [ ! -d "$d" ]; then say "refused: the website container $WEB has no $PARENT/docker-<id>.scope (is Docker on its systemd cgroup driver?)"; return 3; fi
  if long="$(long_now)"; then :; else say "refused: the running jobs cannot be read (the database), so it cannot be told that no long job runs"; return 4; fi
  if [ -n "$long" ]; then say "refused: a long job is running ($long); try again when it is done"; return 4; fi
  say "before:"; status
  set_low "$PARENT" "${want}M" || { say "failed: systemctl could not set MemoryLow on $PARENT; nothing else changed"; return 5; }
  if ! set_low "$s" "${want}M"; then
    set_low "$PARENT" ""; say "failed: systemctl could not set MemoryLow on the website's scope; $PARENT put back"; return 5
  fi
  local got_p got_s exp=$(( want * 1048576 ))
  got_p="$(rd "$CG/$PARENT/memory.low")"; got_s="$(rd "$d/memory.low")"
  if [ "$got_p" != "$exp" ] || [ "$got_s" != "$exp" ]; then
    say "check failed: memory.low reads $PARENT=$(mb "$got_p") MB and the website=$(mb "$got_s") MB, not $want MB; taking it back"
    undo; return 6
  fi
  note "applied: the website ($WEB, $s) and $PARENT protected to $want MB (memory.low, runtime only; undo: web-protect.sh undo)"
  say "after:"; status
  say "to take it back at once (no restart): bash $HERE/web-protect.sh undo"
}

undo() {
  local s d rc=0
  s="$(scope_of "$WEB")"; d="$CG/$PARENT/$s"
  if [ -n "$s" ] && [ -d "$d" ]; then set_low "$s" "" || rc=5; fi
  set_low "$PARENT" "" || rc=5
  local got_p got_s
  got_p="$(rd "$CG/$PARENT/memory.low")"; got_s="$( [ -n "$s" ] && rd "$d/memory.low" || printf 0)"
  if [ "$rc" -ne 0 ] || [ "$got_p" != 0 ] || [ "$got_s" != 0 ]; then
    say "undo incomplete: memory.low reads $PARENT=$(mb "$got_p") MB and the website=$(mb "$got_s") MB"; return 5
  fi
  note "undone: memory.low back to 0 on $PARENT and the website ($WEB)"
}

case "${1:-status}" in
  status) status ;;
  apply) apply "${2:-}" ;;
  undo) undo ;;
  *) say "usage: web-protect.sh [status | apply MB | undo]"; exit 2 ;;
esac
