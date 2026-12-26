#!/usr/bin/env bash
# The monthly restore test (launch step L1, task #667): is the newest database backup really good? It loads the dump into a scratch database of its own,
# counts every table's rows and compares them, and keeps the result for Console > Storage. The live database is only asked for its row estimates.
#   bash deploy/aws/restore-test.sh due      what auto-deploy.sh calls: runs only when it is switched on, once a month, in the quiet gap, on a calm server
#   bash deploy/aws/restore-test.sh now      one test now, by hand; every check but the month and the hour still applies
#   bash deploy/aws/restore-test.sh status   is it on, what would stop it now, and the last results
#
# OFF until RESTORE_TEST=on is in /opt/finlit/.env.aws (delete the line or write off to stop it). Settings, each with its default:
#   RESTORE_TEST_MEM_MB=192        the most memory the test's container may use (measured peak: docs/STORAGE.md)
#   RESTORE_TEST_RAM_MB=260        it starts only when the server has this much memory available
#   RESTORE_TEST_DISK_PCT=80       it starts only when the disk would stay under this, with room for the largest table (82 alerts, 85 stops the writers)
#   RESTORE_TEST_MAX_MIN=45        it ends itself after this many minutes
#
# Safety: a container of its own from the database image already on the server (never pulled), with no network, no access to the live database, every
# capability dropped, half a processor at the lowest weight, and the first in line if memory runs out. Its database lives in the container's own
# throwaway volume, which goes with the container; the script removes only a container carrying its own label. The dumps are mounted read-only. It takes
# the deploy lock, so no deploy, rollback or restore runs beside it; while a long job runs or a jobs move is pending it waits for the next check.
set -Eeuo pipefail

FINLIT_HOME="${FINLIT_HOME:-/opt/finlit}"
ENV_FILE="${ENV_FILE:-$FINLIT_HOME/.env.aws}"
STATE="${STATE:-$FINLIT_HOME/state}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BOX=finlit-restore-test; LABEL=finlit.restore-test=1
KEEP_RESULTS=24                                     # results kept for the console
log() { printf '%s restore test: %s\n' "$(date -u '+%F %T') UTC" "$*"; }

envval() {  # a setting: the environment first (tests), else the env file (last assignment wins), surrounding quotes removed; the file is never executed
  local v="${!1:-}"
  if [ -z "$v" ] && [ -f "$ENV_FILE" ]; then
    v="$(grep -E "^[[:space:]]*$1=" "$ENV_FILE" | tail -n 1 | sed -E "s/^[[:space:]]*$1=//; s/[[:space:]]+$//")" || true
    v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  fi
  printf '%s' "$v"
}
num() { local v; v="$(envval "$1")"; [[ "$v" =~ ^[0-9]{1,6}$ ]] && echo "$v" || echo "$2"; }
MEM_MB="$(num RESTORE_TEST_MEM_MB 192)"; RAM_MB="$(num RESTORE_TEST_RAM_MB 260)"; DISK_PCT="$(num RESTORE_TEST_DISK_PCT 80)"; MAX_MIN="$(num RESTORE_TEST_MAX_MIN 45)"

dc() { docker compose -p finlit -f "$HERE/docker-compose.aws.yml" --env-file "$ENV_FILE" "$@"; }
# In the backup container (it can write the backups volume) and in the database: replaced in the tests
in_backup() { if [ -n "${RT_BACKUP_CMD:-}" ]; then sh -c "$RT_BACKUP_CMD \"\$@\"" - "$@"; else dc exec -T backup "$@"; fi; }
sql() { if [ -n "${RT_SQL_CMD:-}" ]; then sh -c "$RT_SQL_CMD \"\$@\"" - "$1"; else dc exec -T db psql -U finlit -d finlit -XAtF $'\t' -c "$1"; fi; }
now_utc() { date -u -d "${RT_NOW:-now}" "$@"; }

newest_dump() { in_backup sh -c 'ls -1 /backups' </dev/null 2>/dev/null | grep -E '^finlit-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.dump$' | sort | tail -n 1; }
keep_result() {  # keep_result JSON: added to the results the console reads (the backups volume is mounted read-only in the website)
  printf '%s\n' "$1" | in_backup sh -c "f=/backups/restore-tests.jsonl; { tail -n $((KEEP_RESULTS - 1)) \$f 2>/dev/null; cat; } > /backups/.restore-tests.tmp && mv -f /backups/.restore-tests.tmp \$f" \
    || log "the result could not be kept for the console"
}
skip() {  # skip WHY: said in the log, and once an evening in the console, so a month without a test is never silent
  log "not now: $1"
  local day; day="$(now_utc +%F)"
  [ "${MODE:-}" = due ] && [ "$(cat "$STATE/restore_test_skipped" 2>/dev/null)" != "$day" ] && [ "$(now_utc +%H%M)" -ge 1625 ] || return 0
  echo "$day" > "$STATE/restore_test_skipped"
  keep_result "{\"at\": \"$(now_utc +%FT%TZ)\", \"ok\": null, \"why\": \"not run this evening: $1\"}"
}

DUMP=""; BIGGEST_MB=0
unfit() {   # prints what stops a test now, or nothing
  local pct avail total used after hold age stamp img
  img="$(image)"; [ -n "$img" ] || { echo "the database image is not on this server"; return; }
  [ -z "$(docker ps -aq --filter "name=^$BOX$" 2>/dev/null)" ] || { echo "a test's container is already there"; return; }
  DUMP="$(newest_dump)"; [ -n "$DUMP" ] || { echo "there is no backup to test"; return; }
  # a backup that is not fresh is itself a finding: it is tested, and the age is in the result
  avail="$(awk '/^MemAvailable:/ { print int($2 / 1024) }' "${MEMINFO:-/proc/meminfo}")"
  [ "${avail:-0}" -ge "$RAM_MB" ] || { echo "the server has ${avail:-0} MB of memory available, the test wants $RAM_MB"; return; }
  # the largest table of the live database (finedge_raw's rows are not in the dumps), one and a half times (a freshly loaded copy measured a third larger), and 500 MB of base
  BIGGEST_MB="$(sql "SELECT coalesce(max(pg_total_relation_size(c.oid)), 0) / 1048576 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relkind = 'r' AND c.relname <> 'finedge_raw' AND n.nspname NOT IN ('pg_catalog', 'information_schema')" </dev/null | tr -dc '0-9')"
  [ -n "$BIGGEST_MB" ] || { echo "the live database did not answer"; return; }
  read -r total used < <(if [ -n "${RT_DF:-}" ]; then echo "$RT_DF"; else df -Pm / | awk 'NR == 2 { print $2, $3 }'; fi)
  after=$(( (used + BIGGEST_MB * 15 / 10 + 500) * 100 / total ))
  [ "$after" -lt "$DISK_PCT" ] || { echo "the disk would reach ${after}% (largest table $BIGGEST_MB MB); the limit is ${DISK_PCT}%"; return; }
  hold="$(running_long)"; [ -z "$hold" ] || { echo "$hold"; return; }
}
image() { if [ -n "${RT_IMAGE:-}" ]; then echo "$RT_IMAGE"; else docker inspect -f '{{.Image}}' "$(dc ps -q db)" 2>/dev/null; fi; }
running_long() {  # a long job running now, or the jobs container about to move: from the public jobs status, asked inside the website container
  local j
  if [ -n "${RT_JOBS_CMD:-}" ]; then j="$(sh -c "$RT_JOBS_CMD")"; else j="$(dc exec -T app python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/api/jobs/status', timeout=40).read().decode())" </dev/null 2>/dev/null)"; fi
  printf '%s' "$j" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
    run = [j["name"] for j in d["jobs"] if j.get("state") == "running" and j.get("class") in ("bulk", "audit")]
except Exception:
    print("the jobs status could not be read"); sys.exit()
hold = d.get("deployHold") or {}
if run: print("a long job is running: " + ", ".join(run[:3]))
elif hold.get("mode") == "draining": print("the jobs container is about to move to new code")'
}

run_test() {
  local why img out json live
  why="$(unfit)"; [ -z "$why" ] || { skip "$why"; return 0; }
  DUMP="$(newest_dump)"; img="$(image)"
  # the live tables' own row estimates (no table is read): what the restored counts are put beside
  live="$(sql "SELECT n.nspname || '.' || c.relname, greatest(c.reltuples, s.n_live_tup)::bigint FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_stat_user_tables s ON s.relid = c.oid WHERE c.relkind = 'r'" </dev/null)" || live=""
  log "testing $DUMP"
  trap 'drop_box' EXIT INT TERM
  out="$(printf '%s\n' "$live" | timeout -k 30 $((MAX_MIN * 60 + 300)) docker run --rm -i --name "$BOX" --label "$LABEL" --pull never --network none --user postgres --entrypoint sh \
      --memory "${MEM_MB}m" --memory-swap "$((MEM_MB * 2))m" --cpus 0.5 --cpu-shares 64 --oom-score-adj 1000 --pids-limit 64 --cap-drop ALL --security-opt no-new-privileges:true --log-driver none \
      -e MAX_MIN="$MAX_MIN" ${KEEP_ROWS:+-e KEEP_ROWS=1} -v "${RT_BACKUPS:-finlit_backups}:/backups:ro" -v "$HERE/restore-test-inner.sh:/restore-test-inner.sh:ro" "$img" /restore-test-inner.sh "$DUMP" 2>&1)" || true
  drop_box; trap - EXIT INT TERM
  printf '%s\n' "$out" | grep -v '^RESULT ' | tail -n 20 || true
  json="$(printf '%s\n' "$out" | sed -n 's/^RESULT //p' | tail -n 1)"
  # no result line: the container was ended from outside (the memory limit, a restart of the server's Docker)
  printf '%s' "$json" | python3 -c 'import json, sys; json.load(sys.stdin)' 2>/dev/null || json="{\"ok\": false, \"why\": \"the test ended without a result (its memory limit is $MEM_MB MB)\", \"dump\": \"$DUMP\"}"
  json="{\"at\": \"$(now_utc +%FT%TZ)\", ${json#\{}"
  keep_result "$json"
  if printf '%s' "$json" | grep -q '"ok": true'; then now_utc +%Y-%m > "$STATE/restore_test_ok"; log "PASSED: $DUMP restores. $(summary "$json")"; else log "FAILED: $DUMP. $(summary "$json")"; return 1; fi
}
summary() { printf '%s' "$1" | python3 -c 'import json, sys; d = json.load(sys.stdin); print("%s; %s tables, %s rows, %s s, disk %s MB, memory %s MB" % tuple(d.get(k, 0) for k in ("why", "tables", "rows", "seconds", "peakDiskMb", "peakMemoryMb")))' 2>/dev/null || true; }
drop_box() {  # only a container this script made: its name and its label
  local c; c="$(docker ps -aq --filter "name=^$BOX$" --filter "label=$LABEL" 2>/dev/null)" || c=""; [ -z "$c" ] || docker rm -fv "$c" >/dev/null 2>&1 || true
}

mkdir -p "$STATE"
MODE="${1:-status}"
case "$MODE" in
  due)
    [ "$(envval RESTORE_TEST)" = on ] || exit 0
    [ "$(cat "$STATE/restore_test_ok" 2>/dev/null)" != "$(now_utc +%Y-%m)" ] || exit 0          # this month's test passed
    hm="$(now_utc +%H%M)"; [ "$hm" -ge 1605 ] && [ "$hm" -lt 1635 ] || exit 0                     # 21:35 to 22:05 IST, so it is over in the quiet gap
    [ "$(cat "$STATE/restore_test_day" 2>/dev/null)" != "$(now_utc +%F)" ] || exit 0              # one try an evening
    exec 9>"$STATE/deploy.lock"; flock -n 9 || exit 0
    why="$(unfit)"; [ -z "$why" ] || { skip "$why"; exit 0; }
    now_utc +%F > "$STATE/restore_test_day"
    run_test ;;
  now) exec 9>"$STATE/deploy.lock"; flock -n 9 || { log "a deploy, rollback or restore is running right now"; exit 1; }; run_test ;;
  status)
    echo "switched $([ "$(envval RESTORE_TEST)" = on ] && echo on || echo "off (RESTORE_TEST=on in $ENV_FILE switches it on)"); passed last in: $(cat "$STATE/restore_test_ok" 2>/dev/null || echo never)"
    why="$(unfit)"; echo "right now: ${why:-it could run}"
    echo "--- last results"; in_backup sh -c 'tail -n 5 /backups/restore-tests.jsonl 2>/dev/null || echo "(none yet)"' </dev/null ;;
  *) echo "usage: restore-test.sh due | now | status" >&2; exit 2 ;;
esac
