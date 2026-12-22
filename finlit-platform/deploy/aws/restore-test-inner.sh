#!/bin/sh
# The restore test itself (launch step L1, task #667), run by restore-test.sh inside a container of its own from the database image. POSIX sh (busybox).
#   restore-test-inner.sh FILE.dump          FILE.dump is read from /backups (mounted read-only); standard input: "schema.table<TAB>rows" of the live
#                                            database, its own estimates, or nothing
# It starts an empty PostgreSQL of its own in this container's throwaway volume (no network, no connection to the live database), makes the scratch
# database, and loads the dump into it ONE TABLE AT A TIME: load, count, empty. So the disk it needs is the largest table, not the whole database.
# Then the indexes, keys and triggers are made on the empty tables, which proves their definitions. What this does not prove: that the rows satisfy the
# unique and foreign keys (KEEP_ROWS=1 keeps every table's rows and does prove it; it needs room for the whole database).
# The last line it prints is "RESULT {json}". Rows of the database never appear in it or in the log: errors are given as SQLSTATE codes only.
set -u
DUMP="/backups/$1"; NAME="$1"
DB="finlit_restore_test_$$"
D="${PGDATA:-/var/lib/postgresql/data}/restore-test"; W="$D.work"
MIN_FREE_MB="${MIN_FREE_MB:-3000}"      # stop when the disk has less than this free
MIN_RAM_MB="${MIN_RAM_MB:-60}"          # stop when the server has had less than this available for 30 s
MAX_MIN="${MAX_MIN:-45}"                # stop after this many minutes
KEEP_ROWS="${KEEP_ROWS:-}"; MODE="one table at a time"; [ -z "$KEEP_ROWS" ] || MODE="all rows kept"
T0="$(date +%s)"; STAGE=start; TABLES=0; ROWS=0; PEAK_KB=0; BIG=""; BIG_KB=0; ERRORS=""; NERR=0; DIFF=""; NDIFF=0; MISSING=0
export PGHOST="$W" PGUSER=postgres PGDATABASE="$DB" PGOPTIONS="-c client_min_messages=error"

mem_now_mb() {   # what the processes of this container hold now, shared memory included; the file cache is not counted: the server takes it back at will
  cat /sys/fs/cgroup/memory.stat /sys/fs/cgroup/memory/memory.stat 2>/dev/null | awk '$1 == "anon" || $1 == "shmem" || $1 == "total_rss" || $1 == "total_shmem" { n += $2 } END { print int(n / 1048576) }'
}
free_mb() { df -Pk "$1" | awk 'NR == 2 { print int($4 / 1024) }'; }
err() { NERR=$((NERR + 1)); [ "$NERR" -le 10 ] && ERRORS="$ERRORS${ERRORS:+, }\"$1\""; echo "  problem: $1"; }
diff_note() { NDIFF=$((NDIFF + 1)); [ "$NDIFF" -le 20 ] && DIFF="$DIFF${DIFF:+, }{\"table\": \"$1\", \"restored\": $2, \"live\": $3}"; return 0; }

finish() {   # finish OK WHY
  [ -n "${GUARD:-}" ] && kill "$GUARD" 2>/dev/null
  [ -f "$D/postmaster.pid" ] && pg_ctl -D "$D" -m immediate -w stop >/dev/null 2>&1
  mem="$(cat "$W/mem" 2>/dev/null || echo 0)"
  # the volume goes with the container; the files go now, so a container that is kept for a look holds nothing of the database
  rm -rf "$D" "$W"
  echo "RESULT {\"ok\": $1, \"why\": \"$2\", \"dump\": \"$NAME\", \"dumpBytes\": $(stat -c %s "$DUMP" 2>/dev/null || echo 0), \"stage\": \"$STAGE\", \"mode\": \"$MODE\", \"tables\": $TABLES, \"rows\": $ROWS, \"largestTable\": \"$BIG\", \"largestTableMb\": $((BIG_KB / 1024)), \"peakDiskMb\": $((PEAK_KB / 1024)), \"peakMemoryMb\": $mem, \"seconds\": $(($(date +%s) - T0)), \"problems\": $NERR, \"errors\": [$ERRORS], \"missing\": $MISSING, \"differences\": $NDIFF, \"differs\": [$DIFF]}"
  exit 0
}
stopped() { finish false "$(cat "$W/stop" 2>/dev/null || echo "stopped from outside") (during: $STAGE)"; }
trap stopped TERM INT

[ -f "$DUMP" ] || finish false "the dump is not there"
mkdir -p "$W" && cat > "$W/live" || finish false "no room to work in"

# the guard: watches the server's memory, the disk and the clock, and ends the test before it can harm the site. It ends the running load first: a
# shell answers a signal only when the command it waits for is over, and a big table can take many minutes.
(
  halt() { echo "stopped itself: $1" > "$W/stop"; pkill -x pg_restore; pkill -x psql; kill -TERM $$; exit; }
  low=0
  while sleep 3; do
    m="$(mem_now_mb)"; [ "${m:-0}" -gt "$(cat "$W/mem" 2>/dev/null || echo 0)" ] && echo "$m" > "$W/mem"
    f="$(free_mb "$W")"; [ "${f:-0}" -ge "$MIN_FREE_MB" ] || halt "the disk had only ${f} MB free (at least $MIN_FREE_MB)"
    m="$(awk '/^MemAvailable:/ { print int($2 / 1024) }' /proc/meminfo)"
    if [ "${m:-9999}" -lt "$MIN_RAM_MB" ]; then low=$((low + 1)); else low=0; fi
    [ "$low" -lt 10 ] || halt "the server had under $MIN_RAM_MB MB of memory available for 30 seconds"
    [ $(($(date +%s) - T0)) -lt $((MAX_MIN * 60)) ] || halt "not done after $MAX_MIN minutes"
  done
) & GUARD=$!

STAGE="starting an empty database"
initdb -D "$D" -U postgres -A trust -E UTF8 --no-sync >/dev/null 2>&1 & wait $! || finish false "an empty database could not be made"
cat >> "$D/postgresql.conf" <<CONF
listen_addresses = ''
unix_socket_directories = '$W'
shared_preload_libraries = 'timescaledb'
timescaledb.telemetry_level = off
timescaledb.max_background_workers = 0
max_worker_processes = 2
max_parallel_workers = 0
max_connections = 6
shared_buffers = 24MB
maintenance_work_mem = 16MB
work_mem = 4MB
wal_level = minimal
max_wal_senders = 0
max_wal_size = 128MB
min_wal_size = 32MB
fsync = off
full_page_writes = off
synchronous_commit = off
autovacuum = off
jit = off
max_locks_per_transaction = 512
CONF
pg_ctl -D "$D" -l "$W/server.log" -w start >/dev/null 2>&1 & wait $! || finish false "the empty database did not start"
q() { psql -XAtq -v ON_ERROR_STOP=1 -v VERBOSITY=sqlstate "$@" 2>>"$W/q.err"; }
PGDATABASE=postgres q -c "CREATE DATABASE $DB" || finish false "the scratch database could not be made"
STAGE="reading the dump's list"
pg_restore --list "$DUMP" > "$W/toc" 2>/dev/null & wait $! || finish false "the dump's list could not be read: the file is damaged"
grep -q ' EXTENSION - timescaledb' "$W/toc" && TS=1 || TS=""
# the owners the dump names (TimescaleDB's list of its own jobs refers to one): plain names here, without a password or a right
for o in $(grep -E '^[0-9]+; [0-9]+ [0-9]+ TABLE ' "$W/toc" | awk '{ print $NF }' | sort -u | grep -E '^[a-z_][a-z0-9_]*$' | grep -vE '^(postgres|pg_)'); do q -c "CREATE ROLE $o" || err "an owner could not be named"; done
[ -z "$TS" ] || q -c "CREATE EXTENSION timescaledb" -c "SELECT timescaledb_pre_restore()" >/dev/null || finish false "TimescaleDB could not be prepared"

section() {   # section NAME: one part of the dump's definitions; problems are counted by SQLSTATE
  pg_restore --no-owner --no-privileges --section="$1" -f - "$DUMP" 2>"$W/pr.err" | psql -Xq -v VERBOSITY=sqlstate >/dev/null 2>"$W/sql.err" & wait $!
  [ -s "$W/pr.err" ] && err "$1: the dump could not be read to its end"
  # 42710/42P06/42P07: what CREATE EXTENSION timescaledb has already made
  for c in $(grep -oE 'ERROR: +[0-9A-Z]{5}' "$W/sql.err" | awk '{ print $2 }' | grep -vE '^(42710|42P06|42P07)$' | sort | uniq -c | awk '{ print $2 "x" $1 }'); do err "$1: SQLSTATE $c"; done
}
STAGE="table definitions"; section pre-data

STAGE="table data"
grep -E '^[0-9]+; [0-9]+ [0-9]+ TABLE DATA ' "$W/toc" > "$W/data"
while read -r id a b c d schema table owner; do
  id="${id%;}"; t="$schema.$table"
  case "$schema$table" in *[!A-Za-z0-9_]*) err "a table name with unusual characters"; continue ;; esac
  STAGE="$t"; echo "$id; $a $b TABLE DATA $schema $table $owner" > "$W/one"
  before="$(q -c "SELECT count(*) FROM ONLY \"$schema\".\"$table\"")"          # TimescaleDB's own lists hold a few rows already
  got="$(pg_restore --no-owner -L "$W/one" -f - "$DUMP" 2>"$W/pr.err" | psql -XAt -v ON_ERROR_STOP=1 -v VERBOSITY=sqlstate 2>"$W/sql.err" | awk '/^COPY [0-9]+$/ { n += $2; seen = 1 } END { if (seen) print n }')" || true
  [ -f "$W/stop" ] && stopped
  if [ -s "$W/pr.err" ] || [ -s "$W/sql.err" ] || [ -z "$got" ]; then err "$t: not loaded${got:+ whole} ($(grep -oE 'ERROR: +[0-9A-Z]{5}' "$W/sql.err" | head -n 1 | awk '{ print "SQLSTATE " $2 }' | grep . || echo "the dump could not be read there"))"; continue; fi
  now="$(q -c "SELECT count(*) - ${before:-0} FROM ONLY \"$schema\".\"$table\"")"
  kb="$(q -c "SELECT pg_total_relation_size('\"$schema\".\"$table\"') / 1024")"
  [ "${now:-x}" = "$got" ] || err "$t: $got rows read from the dump, ${now:-none} in the table"
  TABLES=$((TABLES + 1)); ROWS=$((ROWS + got)); [ "${kb:-0}" -gt "$BIG_KB" ] && { BIG_KB="$kb"; BIG="$t"; }
  used="$(du -sk "$D" 2>/dev/null | cut -f1)"; [ "${used:-0}" -gt "$PEAK_KB" ] && PEAK_KB="$used"
  echo "$t	$got" >> "$W/counts"
  case "$schema" in _timescaledb_*) [ "${table#_}" = "$table" ] && continue ;; esac      # TimescaleDB's own lists stay: the definitions after need them
  [ -n "$KEEP_ROWS" ] || q -c "TRUNCATE ONLY \"$schema\".\"$table\"" || err "$t: could not be emptied again"
done < "$W/data"
STAGE="counters"
grep -E '^[0-9]+; [0-9]+ [0-9]+ SEQUENCE SET ' "$W/toc" > "$W/seq"
[ -s "$W/seq" ] && { pg_restore --no-owner -L "$W/seq" -f - "$DUMP" 2>/dev/null | psql -Xq -v VERBOSITY=sqlstate >/dev/null 2>"$W/sql.err"; [ -s "$W/sql.err" ] && err "counters: $(grep -c ERROR "$W/sql.err") not set"; }

STAGE="indexes, keys and triggers"; section post-data
used="$(du -sk "$D" 2>/dev/null | cut -f1)"; [ "${used:-0}" -gt "$PEAK_KB" ] && PEAK_KB="$used"
[ -z "$TS" ] || q -c "SELECT timescaledb_post_restore()" >/dev/null || err "TimescaleDB could not be switched back on"

# beside the live database: its row numbers are estimates and up to a day newer, so only a table that is empty or absent here while it holds rows there is
# a failure; one that is a fifth or more smaller is listed to be looked at. finedge_raw's rows are left out of every backup on purpose (backup.sh).
STAGE="comparing with the live database"
if [ -s "$W/live" ]; then
  touch "$W/counts"
  # TimescaleDB keeps a price history in many inner tables and moves rows between them when it compresses, so those are compared as one sum
  awk -F '\t' '
    function name(t) { return t ~ /^_timescaledb_internal\./ ? "price-history-chunks" : t }
    NR == FNR { n[name($1)] += $2; seen[name($1)] = 1; next }
    $1 ~ /^_timescaledb_(catalog|config|cache)\./ || $1 == "public.finedge_raw" { next }
    { l[name($1)] += $2 }
    END { for (t in l) { if (l[t] < 100) continue; r = seen[t] ? n[t] : 0; if (r <= 0) print "missing", t, 0, l[t]; else if (l[t] >= 1000 && r < 0.8 * l[t]) print "less", t, r, l[t] } }' "$W/counts" "$W/live" | sort > "$W/cmp"
  while read -r k t r l; do
    [ "$k" = missing ] && { MISSING=$((MISSING + 1)); err "$t: no rows in the backup, about $l in the live database"; }
    diff_note "$t" "$r" "$l"
  done < "$W/cmp"
fi
STAGE=done
[ "$TABLES" -gt 0 ] || err "no table was loaded"
if [ "$NERR" = 0 ]; then finish true "every table of the dump was loaded and counted"; else finish false "$NERR problem(s) found"; fi
