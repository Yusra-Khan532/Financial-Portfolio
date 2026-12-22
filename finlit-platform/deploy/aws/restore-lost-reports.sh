#!/bin/sh
# Put back the stored company reports a prune removed, from the newest nightly backup taken BEFORE it (22 Dec 2026, for #899: the prune of
# 21 Dec 21:10 UTC ran old code that kept only the top 500 and dropped the only stored report of companies such as HOMEFIRST, AAVAS and NEOGEN;
# the owner's rule: restore from the verified copy, do not re-capture). POSIX sh, run INSIDE the "backup" container (the database image: pg_restore
# matches the server; the backups volume at /backups; the connection from PGHOST / PGUSER / PGDATABASE / PGPASSWORD, never on a command line):
#
#   bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose exec -T backup sh -s -- check 2026-12-21T21:10:00Z \
#        < /opt/finlit/src/finlit-platform/deploy/aws/restore-lost-reports.sh          read-only: which dump, its size against the free disk, how many
#                                                                                       companies it holds that have no stored report now (with the list)
#   ... same, with "run" in place of "check" and CONFIRM=yes before sh (sh -s -- run ...; CONFIRM=yes in the exec's environment: -e CONFIRM=yes)
#                                                                                       writes: see the steps below
#
# What "run" does, one step at a time, stopping at the first failure (nothing live is changed before step 4, and step 4 is one transaction):
#   1. the dump: the newest /backups/finlit-*.dump taken before CUTOFF (its name is its UTC time), read with pg_restore --list;
#   2. room: the live snapshots table's size against the free space of the backups disk (the database's disk on this server), at least twice;
#   3. a SCRATCH database (finlit_restore, dropped first if a crashed run left it) gets only that dump's snapshots table (pg_restore -t snapshots);
#   4. for each company (and basis) with no stored summary now, its rows from the dump are added to the live snapshots table with
#      INSERT ... ON CONFLICT DO NOTHING: a report stored or rebuilt since is never touched, and nothing is deleted or updated;
#   5. the check: every row added is compared with its copy in the scratch database (count, etag and the body's md5 must all match);
#   6. the scratch database is dropped.
# The site reads Postgres for a company not in its Redis cache, so a restored report shows at its next open; the nightly loader refreshes it.
set -eu
MODE="${1:-}"
CUTOFF="${2:-}"
DIR="${BACKUP_DIR:-/backups}"
SCRATCH="${SCRATCH_DB:-finlit_restore}"
LIVE="${PGDATABASE:-finlit}"
log() { echo "$(date -u '+%F %T') UTC restore-lost-reports: $*"; }
die() { log "$*" >&2; exit 1; }
case "$MODE" in check|run) ;; *) echo "usage: restore-lost-reports.sh check|run CUTOFF (e.g. 2026-12-21T21:10:00Z)" >&2; exit 2 ;; esac
[ -n "$CUTOFF" ] || die "give the prune's time (UTC) as CUTOFF"
# finlit-YYYY-MM-DD_HHMMSS.dump sorts by time; the cutoff in the same form
cut="$(printf '%s' "$CUTOFF" | sed -E 's/^([0-9]{4}-[0-9]{2}-[0-9]{2})[T ]([0-9]{2}):?([0-9]{2}):?([0-9]{2}).*$/\1_\2\3\4/')"
printf '%s' "$cut" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}$' || die "CUTOFF not understood: $CUTOFF"

# 1. the dump
dump=""
for f in $(ls -1 "$DIR" 2>/dev/null | grep -E '^finlit-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.dump$' | sort); do
  stamp="${f#finlit-}"; stamp="${stamp%.dump}"
  if [ "$stamp" \< "$cut" ]; then dump="$DIR/$f"; fi
done
[ -n "$dump" ] || die "no backup in $DIR taken before $CUTOFF (an older one may be on the other server: backup-offsite.sh fetch FILE)"
pg_restore --list "$dump" >/dev/null 2>&1 || die "$dump is not a readable pg_dump file"
pg_restore --list "$dump" | grep -q 'TABLE DATA public snapshots ' || die "$dump holds no data for the snapshots table"
log "dump: $dump (the newest before $CUTOFF)"

# 2. room
live_bytes="$(psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -c "SELECT pg_total_relation_size('snapshots')")"
free_bytes="$(( $(df -Pk "$DIR" | awk 'NR == 2 {print $4}') * 1024 ))"
log "the live snapshots table: $((live_bytes / 1048576)) MB; free on the backups disk: $((free_bytes / 1048576)) MB"
[ "$free_bytes" -ge $((live_bytes * 2)) ] || die "not enough room: the scratch copy needs about the table's size; at least twice that must be free"

# 3. the scratch copy (also for "check": it is how the dump's own rows are counted; it never touches the live database)
psql -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS $SCRATCH" -c "CREATE DATABASE $SCRATCH"
trap 'psql -d postgres -q -c "DROP DATABASE IF EXISTS $SCRATCH" >/dev/null 2>&1 || true' EXIT
pg_restore --no-owner --no-privileges -t snapshots -d "$SCRATCH" "$dump" || die "pg_restore of the snapshots table failed (the live database is untouched)"
held="$(psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "SELECT count(*) FROM snapshots")"
log "scratch copy: $held rows"

# the companies (and bases) with no stored summary now: from the live database, as a list loaded into the scratch one
live_list="$(mktemp)"; lost_rows="$(mktemp)"
trap 'rm -f "$live_list" "$lost_rows"; psql -d postgres -q -c "DROP DATABASE IF EXISTS $SCRATCH" >/dev/null 2>&1 || true' EXIT
psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, statement FROM snapshots WHERE section = 'summary') TO STDOUT" > "$live_list"
psql -d "$SCRATCH" -v ON_ERROR_STOP=1 -q \
  -c "CREATE TABLE live_summary (symbol text, statement text)" \
  -c "\\copy live_summary FROM '$live_list'" \
  -c "CREATE TABLE lost AS SELECT s.* FROM snapshots s WHERE EXISTS (SELECT 1 FROM snapshots m WHERE m.symbol = s.symbol AND m.statement = s.statement AND m.section = 'summary') AND NOT EXISTS (SELECT 1 FROM live_summary l WHERE l.symbol = s.symbol AND l.statement = s.statement)"
companies="$(psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "SELECT count(DISTINCT (symbol, statement)) FROM lost")"
rows="$(psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "SELECT count(*) FROM lost")"
log "in the dump but with no stored summary now: $companies company-bases, $rows rows"
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "SELECT statement || ': ' || string_agg(DISTINCT symbol, ',' ORDER BY symbol) FROM lost WHERE section = 'summary' GROUP BY statement ORDER BY statement"

if [ "$MODE" = check ]; then
  log "check only: nothing was written to $LIVE"
  exit 0
fi
[ "${CONFIRM:-}" = yes ] || die "this adds $rows rows to the live snapshots table; run again with CONFIRM=yes"
[ "$rows" -gt 0 ] || { log "nothing to restore"; exit 0; }

# 4. add them, in one transaction, never replacing a row
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, statement, section, body, etag, generated_at FROM lost) TO STDOUT" > "$lost_rows"
added="$(psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -q \
  -c "BEGIN" \
  -c "CREATE TEMP TABLE restore_in (symbol text, statement text, section text, body text, etag text, generated_at timestamptz) ON COMMIT DROP" \
  -c "\\copy restore_in FROM '$lost_rows'" \
  -c "WITH ins AS (INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) SELECT symbol, statement, section, body, etag, generated_at FROM restore_in ON CONFLICT (symbol, statement, section) DO NOTHING RETURNING 1) SELECT count(*) FROM ins" \
  -c "COMMIT")"
log "added to $LIVE: $added of $rows rows (a row stored meanwhile was left as it is)"

# 5. the check: each added row equals its copy (etag and body md5)
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, statement, section, etag, md5(body) FROM lost ORDER BY 1, 2, 3) TO STDOUT" > "$lost_rows"
mismatch="$(psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -q \
  -c "CREATE TEMP TABLE want (symbol text, statement text, section text, etag text, md5 text)" \
  -c "\\copy want FROM '$lost_rows'" \
  -c "SELECT count(*) FROM want w LEFT JOIN snapshots s USING (symbol, statement, section) WHERE s.symbol IS NULL OR (s.etag = w.etag) <> (md5(s.body) = w.md5)")"
[ "$mismatch" = 0 ] || die "$mismatch rows do not match their copy: look before anything else (the scratch database is dropped on exit; the dump is untouched)"
log "checked: every row matches its copy, or a newer report stored meanwhile was kept"
# 6. the scratch database goes on exit (trap)
