#!/bin/sh
# Put back the stored company reports a prune removed, from the newest nightly backup taken BEFORE it (22 Dec 2026, for #899: the prune of
# 21 Dec 21:10:04 UTC ran old code that kept only the top 500 and dropped the only stored report of about 1,936 companies loaded in the 30 days
# before, HOMEFIRST, AAVAS, KSB and NEOGEN among them; the owner's rule: restore from the verified copy). POSIX sh, run INSIDE the "backup"
# container (the database image: pg_restore matches the server; the backups volume at /backups; the connection from PGHOST / PGUSER /
# PGDATABASE / PGPASSWORD, never on a command line). The default cutoff is that prune: the dump used is the newest whose NAME (its UTC start
# time; pg_dump's snapshot is taken at its start) is strictly before 2026-12-21_211000, i.e. finlit-2026-12-21_210834.dump. A later dump is
# never used.
#
#   1. on the server, what is here and on the other server (the names "there" go in OFFSITE_DUMPS so the check can say what to fetch):
#      cd /opt/finlit/src/finlit-platform/deploy/aws
#      THERE="$(bash backup-offsite.sh status | sed -n '/^--- there/,$p' | grep -oE 'finlit-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.dump' | sort -u | tr '\n' ' ')"
#      bash deploy.sh compose exec -T -e OFFSITE_DUMPS="$THERE" backup sh -s -- check < restore-lost-reports.sh
#   2. if the dump is only on the other server, the check prints the exact fetch command (backup-offsite.sh fetch FILE; it checks the SHA-256)
#      and the room it needs, and stops (exit 3). After 29 Dec the two pre-prune dumps are only in keep/ on the other server
#      (/srv/finlit-backups/keep/, hard links the offsite thinning cannot remove; backup-offsite.sh fetch reads only the top folder): copy the
#      file and its .sha256 from keep/ to the top folder there first.
#   3. the check again, with the dump here: it restores the dump's snapshots table into a SCRATCH database and reports, per lost company,
#      whether the dump holds its summary and when that was built, by group (statements in the FinEdge capture or not) and by rank band.
#   4. run (same command, with -e CONFIRM=yes; add -e REMOVE_DUMP=yes to delete the fetched dump once the restore is verified, which it does
#      only for a dump named in OFFSITE_DUMPS, so its checked copy stays on the other server):
#      bash deploy.sh compose exec -T -e OFFSITE_DUMPS="$THERE" -e CONFIRM=yes -e REMOVE_DUMP=yes backup sh -s -- run < restore-lost-reports.sh
#   A second prune (22 Dec, old code, before #2206 reached the jobs container): its copy is the 22 Dec 16:51 dump. Name it outright, with that
#   prune's start (UTC) as the cutoff: -e DUMP=finlit-2026-12-22_165142.dump ... sh -s -- check 2026-12-22T21:10:00Z. Same rules. Restore the
#   NEWER dump first: a company both prunes touched then gets its newer report, and the older dump's run skips it (insert-only).
#   "run" only after #2206 (prune keeps what the FinEdge capture does not hold) is live in the jobs container, or the next prune removes the
#   restored companies outside the top 2,500 again; and not across the 20:30 UTC nightly backup (its offsite step thins the backups folder).
#
# Both "check" and "run" refuse (step 0 below, before anything is read or written) outside the quiet gap 16:00-17:30 UTC (21:30-23:00 IST;
# FORCE=yes overrides the time only), when the host has under MIN_AVAIL_MB (400) MB available, and while a long job runs (job_runs); they print
# the host's MemAvailable and swap first, and run at the lowest CPU (and idle disk) priority.
# "check" never writes to the LIVE database, but it is not free: on this same 2 GB server it creates a scratch database (SCRATCH_DB,
# finlit_restore), fills it with the dump's snapshots table (its size is printed first, measured by reading the dump) and drops it on exit; it
# stops before that unless the backups disk (the database's disk here) has twice that size free.
#
# Which companies: every company (and basis) with no stored summary now whose summary the dump holds AND that is listed now: in the companies
# table with a successful load (ingest_runs ok / warnings / partial) in the last LISTED_DAYS (30) days. A delisted or merged symbol (no successful
# load) or one no longer in companies is a deliberate removal and is left out (counted and named). #2191 removes no reports (its fault rules guard
# at build time), so there is no other deliberate removal to exclude. MAX_RANK (default 0: no limit) restores only the top N if wanted.
#
# What "run" does, one step at a time, stopping at the first failure; nothing live changes before step 4, and step 4 is ONE transaction that is
# rolled back unless every row checks:
#   1. the dump (above), read with pg_restore --list;  2. room;  3. the scratch copy of its snapshots table;
#   4. the chosen companies' rows go into the live snapshots table with INSERT ... ON CONFLICT DO NOTHING (a report stored or rebuilt since is
#      never touched; nothing is deleted or updated), then every wanted row is classed by an explicit CASE: added and equal to its copy (etag
#      and body md5 both), added but different (a failure: rolled back), not added because a row was stored meanwhile (kept; listed, with
#      its count), or missing (a failure: rolled back);
#   5. after the commit the live database is read again; 6. the scratch database is dropped (on exit, also on a failure);
#   4b. in the same transaction, the daily prices the prune also deleted (price_daily; it deletes a company's report and its prices together):
#      each restored price section holds the series the report was saved with (sections.price.daily, which save_snapshot wrote to price_daily),
#      so its last PRICE_DAYS (500) days go back with INSERT ... ON CONFLICT DO NOTHING, classed the same way (a day stored meanwhile is kept);
#   7. with REMOVE_DUMP=yes, the dump file is removed, only now and only if it is on the other server (OFFSITE_DUMPS).
# The site reads Postgres for a company not in its Redis cache, so a restored report shows at its next open; the nightly loader refreshes it.
set -eu
MODE="${1:-}"
CUTOFF="${2:-2026-12-21T21:10:00Z}"
DIR="${BACKUP_DIR:-/backups}"
SCRATCH="${SCRATCH_DB:-finlit_restore}"
LIVE="${PGDATABASE:-finlit}"
LISTED_DAYS="${LISTED_DAYS:-30}"
MAX_RANK="${MAX_RANK:-0}"
DUMP="${DUMP:-}"                           # a dump named outright (still strictly before the cutoff), e.g. tonight's prune: see the header
PRICE_DAYS="${PRICE_DAYS:-500}"             # store.PRICE_DAYS: price_daily keeps this many days
DUMP_BYTES="${DUMP_BYTES:-1400000000}"      # a nightly dump's size, for the room needed to fetch one (1.26 and 1.31 GB on 20 and 21 Dec)
FETCH="bash /opt/finlit/src/finlit-platform/deploy/aws/backup-offsite.sh fetch"
log() { echo "$(date -u '+%F %T') UTC restore-lost-reports: $*"; }
die() { log "$*" >&2; exit 1; }
mb() { echo "$(( $1 / 1048576 )) MB"; }
case "$MODE" in check|run) ;; *) echo "usage: restore-lost-reports.sh check|run [CUTOFF, default 2026-12-21T21:10:00Z]" >&2; exit 2 ;; esac
case "$LISTED_DAYS$MAX_RANK$DUMP_BYTES$PRICE_DAYS" in *[!0-9]*) die "LISTED_DAYS, MAX_RANK, DUMP_BYTES and PRICE_DAYS must be whole numbers" ;; esac

# 0. the host first (23 Dec 2026, for #899: the site stopped answering from about 01:30 UTC on 23 Dec, with the host swapping and the jobs' own
# ticks stalled; a scratch restore reads the whole dump twice and writes the table and its WAL into the shared database, so it must never run on
# a busy host). Nothing is read from a dump or written anywhere before these pass:
#   * the quiet gap: check and run go only QUIET_FROM-QUIET_TO UTC (16:00-17:30, i.e. 21:30-23:00 IST, the owner's rule for disruptive steps);
#     FORCE=yes lets it go outside the gap (said in the output). NOW_HHMM is for the tests only;
#   * the host's MemAvailable (MEMINFO, the host's /proc/meminfo inside the container) at least MIN_AVAIL_MB (400): never overridden;
#   * no long job running (bulk or audit class: LONG_JOBS, pinned to the registry by backend/tests/test_restore_guard_jobs.py), read from the
#     database's job_runs (status running, started in the last 6 hours: an older row is a leftover), never from the site: never overridden.
# Then this script, and every pg_restore and psql it starts, runs at the lowest CPU priority (renice 19) and, where ionice exists, the idle disk
# class. The database server's own work (the backend doing the COPY) is not lowered by this: the gap and the two refusals are the protection.
QUIET_FROM="${QUIET_FROM:-1600}"
QUIET_TO="${QUIET_TO:-1730}"
MIN_AVAIL_MB="${MIN_AVAIL_MB:-400}"
MEMINFO="${MEMINFO:-/proc/meminfo}"
LONG_JOBS="backfill-dii backfill-history backfill-mf backtest-leadership breadth candles commodity-history company-brief coverage data-checks data-shadow discovery doc-history earnings-calls finedge-capture finedge-export fund-checks ingest ingest-day ingest-flagship integrity lab-scanner leadership mf-flags mf-screen news-sentiment own-embed peer-labels portfolios presets price-sections prism prune rebuild-metrics rotation-sets score score-mf sectors short-history stress technicals"
case "$QUIET_FROM$QUIET_TO$MIN_AVAIL_MB" in *[!0-9]*) die "QUIET_FROM, QUIET_TO (HHMM, UTC) and MIN_AVAIL_MB must be whole numbers" ;; esac
memkb() { awk -v k="$1:" '$1 == k { print $2; exit }' "$MEMINFO" 2>/dev/null || true; }
avail_kb="$(memkb MemAvailable)"
[ -n "$avail_kb" ] || die "cannot read MemAvailable from $MEMINFO: stopped before reading or writing anything"
swap_total="$(memkb SwapTotal)"; swap_free="$(memkb SwapFree)"
avail=$(( avail_kb / 1024 )); swap=$(( (${swap_total:-0} - ${swap_free:-0}) / 1024 ))
log "host memory: MemAvailable $avail MB, swap in use $swap MB (it stops under $MIN_AVAIL_MB MB available)"
now_hhmm="${NOW_HHMM:-$(date -u +%H%M)}"
if [ "$now_hhmm" \< "$QUIET_FROM" ] || ! [ "$now_hhmm" \< "$QUIET_TO" ]; then
  if [ "${FORCE:-}" = yes ]; then
    log "outside the quiet gap ($QUIET_FROM-$QUIET_TO UTC, 21:30-23:00 IST): FORCE=yes, going on"
  else
    die "outside the quiet gap: it is $now_hhmm UTC, and check and run go only $QUIET_FROM-$QUIET_TO UTC (21:30-23:00 IST) on a quiet host (FORCE=yes overrides the time only). Nothing was read or written"
  fi
fi
[ "$avail" -ge "$MIN_AVAIL_MB" ] || die "only $avail MB available on the host (swap in use $swap MB); it stops under $MIN_AVAIL_MB MB so the website keeps its memory. Nothing was read or written"
long_now="$(psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -c "SELECT coalesce(string_agg(DISTINCT job, ' ' ORDER BY job), '') FROM job_runs WHERE status = 'running' AND finished_at IS NULL AND started_at > now() - interval '6 hours' AND job = ANY (string_to_array('$LONG_JOBS', ' '))")" \
  || die "cannot read job_runs to see whether a long job is running: stopped before reading or writing anything"
[ -z "$long_now" ] || die "a long job is running ($long_now, from job_runs): check and run wait for a moment with none running (/api/jobs/status). Nothing was read or written"
low="lowest CPU priority"
renice -n 19 -p $$ >/dev/null 2>&1 || low="normal CPU priority (renice failed)"
if command -v ionice >/dev/null 2>&1 && ionice -c 3 -p $$ >/dev/null 2>&1; then low="$low, idle disk class"; fi
log "this script, pg_restore and psql run at $low (the database server's own work is not lowered)"
# finlit-YYYY-MM-DD_HHMMSS.dump sorts by its UTC start time; the cutoff in the same form
cut="$(printf '%s' "$CUTOFF" | sed -E 's/^([0-9]{4}-[0-9]{2}-[0-9]{2})[T _]([0-9]{2}):?([0-9]{2}):?([0-9]{2}).*$/\1_\2\3\4/')"
printf '%s' "$cut" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}$' || die "CUTOFF not understood: $CUTOFF"
NAME='^finlit-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.dump$'
# the newest name strictly before the cutoff, from names on stdin
newest_before() { grep -E "$NAME" | sort -u | while read -r f; do s="${f#finlit-}"; s="${s%.dump}"; if [ "$s" \< "$cut" ]; then echo "$f"; fi; done | tail -n 1; }
free_bytes() { echo "$(( $(df -Pk "$DIR" | awk 'NR == 2 {print $4}') * 1024 ))"; }
offsite_has() { for f in ${OFFSITE_DUMPS:-}; do [ "$f" = "$1" ] && return 0; done; return 1; }

# 1. the dump: by the time in its name, strictly before the cutoff
here="$(ls -1 "$DIR" 2>/dev/null | grep -E "$NAME" | sort || true)"
log "dumps here ($DIR):"
if [ -n "$here" ]; then for f in $here; do echo "  $f  $(mb "$(wc -c < "$DIR/$f")")"; done; else echo "  (none)"; fi
if [ -n "${OFFSITE_DUMPS:-}" ]; then
  log "dumps on the other server (OFFSITE_DUMPS):"; for f in $OFFSITE_DUMPS; do echo "  $f"; done
else
  log "dumps on the other server: not given (OFFSITE_DUMPS; step 1 of this script's header)"
fi
pick_here="$(printf '%s\n' $here | newest_before)"
pick_there="$(printf '%s\n' ${OFFSITE_DUMPS:-} | newest_before)"
best="$(printf '%s\n%s\n' "$pick_here" "$pick_there" | newest_before)"
if [ -n "$DUMP" ]; then                     # named outright: the same rules (its name before the cutoff; here, or fetched first)
  DUMP="$(basename "$DUMP")"
  printf '%s\n' "$DUMP" | grep -Eq "$NAME" || die "DUMP must be a name like finlit-2026-12-22_165142.dump (got $DUMP)"
  [ "$(printf '%s\n' "$DUMP" | newest_before)" = "$DUMP" ] || die "$DUMP was taken at or after the cutoff $cut: refused"
  best="$DUMP"
  if printf '%s\n' $here | grep -qx "$DUMP"; then pick_here="$DUMP"
  elif ! printf '%s\n' ${OFFSITE_DUMPS:-} | grep -qx "$DUMP"; then die "$DUMP is not here${OFFSITE_DUMPS:+ nor on the other server}"; fi
fi
live_bytes="$(psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -c "SELECT pg_total_relation_size('snapshots')")"
if [ -n "$best" ] && [ "$best" != "$pick_here" ]; then
  need=$(( DUMP_BYTES + 2 * live_bytes )); free=$(free_bytes)
  log "would use $best (the newest before $cut), which is only on the other server${pick_here:+ (the newest here before the cutoff, $pick_here, is older)}"
  log "room to fetch it and restore: need about $(mb "$need") (the dump about $(mb "$DUMP_BYTES") + twice the live snapshots table, $(mb "$live_bytes")); free: $(mb "$free")"
  [ "$free" -ge "$need" ] || die "not enough room to fetch it: free $(mb "$free") < $(mb "$need"); nothing was fetched or written"
  log "fetch it (SHA-256 checked), on the server: $FETCH $best"
  log "(after 29 Dec it is only in keep/ on the other server: copy it and its .sha256 to the top folder there first; this script's header, step 2)"
  log "then run this check again; nothing was written"
  exit 3
fi
[ -n "$best" ] || die "no backup taken before $cut here${OFFSITE_DUMPS:+ or on the other server} (backup-offsite.sh status lists the other server)"
dump="$DIR/$best"
pg_restore --list "$dump" >/dev/null 2>&1 || die "$dump is not a readable pg_dump file"
pg_restore --list "$dump" | grep -q 'TABLE DATA public snapshots ' || die "$dump holds no data for the snapshots table"
log "would use: $dump (the newest before $cut, by the time in its name)"

# 2. room: the dump's snapshots table data, measured by reading the dump (nothing written), and twice that free
data_bytes="$(pg_restore -a -t snapshots -f - "$dump" | wc -c | tr -d ' ')"
free=$(free_bytes)
log "the dump's snapshots TABLE DATA: $(mb "$data_bytes"); the live snapshots table: $(mb "$live_bytes"); free on the backups disk: $(mb "$free")"
[ "$free" -ge $(( data_bytes * 2 )) ] || die "not enough room for the scratch copy: free $(mb "$free") < twice $(mb "$data_bytes"); nothing was written"

# 3. the scratch copy (also for "check": it is how the dump's own rows are counted; it never touches the live database)
work="$(mktemp -d)"
trap 'rm -rf "$work"; psql -d postgres -q -c "DROP DATABASE IF EXISTS $SCRATCH" >/dev/null 2>&1 || true' EXIT
psql -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS $SCRATCH" -c "CREATE DATABASE $SCRATCH"
log "scratch database $SCRATCH created on this server (dropped on exit)"
# As SQL through psql, in one transaction that stops at the first error. A pg_restore newer than the server writes settings that server does not
# know (pg_restore 17 writes "SET transaction_timeout = 0;", which a 16 server refuses); those lines, before the data starts, are left out. On
# the server pg_dump, pg_restore and Postgres are one image (16); CI's runner has a newer client. Each step says why it failed.
: > "$work/restore.err"
{ pg_restore --no-owner --no-privileges -t snapshots -f - "$dump" 2>> "$work/restore.err" || echo "pg_restore exit $?" >> "$work/restore.err"; } \
  | awk 'data || !/^SET transaction_timeout = /; /^COPY /{data = 1}' \
  | psql -d "$SCRATCH" -q -X -1 -v ON_ERROR_STOP=1 >/dev/null 2>> "$work/restore.err" || echo "psql exit $?" >> "$work/restore.err"
if grep -q 'exit [0-9]' "$work/restore.err"; then
  sed 's/^/  /' "$work/restore.err" >&2
  die "restoring the dump's snapshots table into $SCRATCH failed (the reason is above; the live database is untouched)"
fi
log "scratch copy: $(psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "SELECT count(*) FROM snapshots") rows, $(mb "$(psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "SELECT pg_total_relation_size('snapshots')")") restored"

# the live facts, read-only, loaded into the scratch database: the summaries stored now; per company its rank (the prune's order), whether it
# is listed now, whether the FinEdge capture holds its statements, and its last successful load
psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, statement FROM snapshots WHERE section = 'summary') TO STDOUT" > "$work/summary"
psql -d "$LIVE" -At -v ON_ERROR_STOP=1 -c "COPY (
  WITH ranked AS (SELECT c.symbol, row_number() OVER (ORDER BY (ix.symbol IS NULL), m.mc DESC NULLS LAST, (c.symbol ~ '^[0-9]+\$'), c.symbol) AS rn
                  FROM companies c LEFT JOIN (SELECT DISTINCT symbol FROM index_members) ix ON ix.symbol = c.symbol
                  LEFT JOIN LATERAL (SELECT market_cap AS mc FROM scores WHERE symbol = c.symbol AND market_cap IS NOT NULL ORDER BY updated_at DESC LIMIT 1) m ON true),
       ok AS (SELECT symbol, max(started_at) AS last_ok FROM ingest_runs WHERE status IN ('ok', 'warnings', 'partial') GROUP BY symbol)
  SELECT r.symbol, r.rn, (ok.last_ok >= now() - make_interval(days => $LISTED_DAYS)) IS TRUE,
         EXISTS (SELECT 1 FROM finedge_plan p WHERE p.symbol = r.symbol AND p.endpoint = 'financials:pl:annual' AND p.state = 'ok'), ok.last_ok
  FROM ranked r LEFT JOIN ok ON ok.symbol = r.symbol) TO STDOUT" > "$work/facts"
psql -d "$SCRATCH" -v ON_ERROR_STOP=1 -q \
  -c "CREATE TABLE live_summary (symbol text, statement text)" -c "\\copy live_summary FROM '$work/summary'" \
  -c "CREATE TABLE facts (symbol text PRIMARY KEY, rn int, listed boolean, in_capture boolean, last_ok timestamptz)" -c "\\copy facts FROM '$work/facts'" \
  -c "CREATE TABLE dump_summary AS SELECT symbol, statement, generated_at FROM snapshots WHERE section = 'summary'" \
  -c "CREATE TABLE gone AS SELECT d.symbol, d.statement, d.generated_at, f.rn, coalesce(f.listed, false) AS listed, coalesce(f.in_capture, false) AS in_capture
                       FROM dump_summary d LEFT JOIN facts f USING (symbol)
                       WHERE NOT EXISTS (SELECT 1 FROM live_summary l WHERE l.symbol = d.symbol AND l.statement = d.statement)" \
  -c "CREATE TABLE chosen AS SELECT symbol, statement FROM gone WHERE listed AND ($MAX_RANK = 0 OR rn <= $MAX_RANK)" \
  -c "CREATE TABLE lost AS SELECT s.* FROM snapshots s JOIN chosen c USING (symbol, statement)" \
  -c "CREATE TABLE lost_prices AS SELECT DISTINCT ON (symbol, day) symbol, day, o AS open, h AS high, l AS low, c AS close, v AS volume FROM (
        SELECT l.symbol, (t.d)::date AS day, round((b->'daily'->'o'->>(t.i - 1)::int)::numeric, 2) AS o, round((b->'daily'->'h'->>(t.i - 1)::int)::numeric, 2) AS h,
               round((b->'daily'->'l'->>(t.i - 1)::int)::numeric, 2) AS l, round((b->'daily'->'c'->>(t.i - 1)::int)::numeric, 2) AS c,
               round((b->'daily'->'v'->>(t.i - 1)::int)::numeric)::bigint AS v, l.statement
        FROM (SELECT symbol, statement, body::jsonb AS b FROM lost WHERE section = 'price') l,
             jsonb_array_elements_text(CASE WHEN jsonb_typeof(l.b->'daily'->'t') = 'array' THEN l.b->'daily'->'t' ELSE '[]'::jsonb END) WITH ORDINALITY AS t(d, i)
      ) x WHERE c IS NOT NULL AND day >= current_date - $PRICE_DAYS ORDER BY symbol, day, (statement = 'consolidated') DESC" \
  -c "CREATE TABLE lost_now AS SELECT f.* FROM facts f WHERE f.listed AND NOT EXISTS (SELECT 1 FROM live_summary l WHERE l.symbol = f.symbol)"
S() { psql -d "$SCRATCH" -At -F ' | ' -v ON_ERROR_STOP=1 -c "$1"; }
log "in the dump with no stored summary now, by rank band (company-bases; listed now = in companies with a successful load in $LISTED_DAYS days):"
echo "  band | listed now | not listed now (left out)"
S "SELECT CASE WHEN rn IS NULL THEN 'not in companies' WHEN rn <= 500 THEN '<=500' WHEN rn <= 2500 THEN '501-2,500' ELSE '>2,500' END,
          count(*) FILTER (WHERE listed), count(*) FILTER (WHERE NOT listed)
   FROM gone GROUP BY 1 ORDER BY min(coalesce(rn, 2147483647))" | sed 's/^/  /'
log "not listed now, left out (delisted, merged, out of companies, or no successful load in $LISTED_DAYS days): $(S "SELECT count(DISTINCT symbol) FROM gone WHERE NOT listed") companies"
S "SELECT '  ' || string_agg(symbol, ',' ORDER BY symbol) FROM (SELECT DISTINCT symbol FROM gone WHERE NOT listed) x"

# coverage: every company listed now with no stored summary on any basis (the lost list): does the dump hold its summary, built when
log "coverage of the lost companies (listed now, no stored summary on any basis), by group:"
echo "  group | lost | the dump holds its summary | no copy in the dump"
S "SELECT CASE WHEN in_capture THEN 'statements in the FinEdge capture' ELSE 'NOT in the capture (the dump is the only copy)' END,
          count(*), count(*) FILTER (WHERE EXISTS (SELECT 1 FROM dump_summary d WHERE d.symbol = l.symbol)),
          count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM dump_summary d WHERE d.symbol = l.symbol))
   FROM lost_now l GROUP BY 1 ORDER BY 1" | sed 's/^/  /'
log "per lost company (no copy first): symbol | rank | group | the dump's summary built (UTC) or NONE | last successful load (UTC)"
S "SELECT l.symbol, l.rn, CASE WHEN l.in_capture THEN 'capture' ELSE 'not in capture' END,
          coalesce((SELECT to_char(max(d.generated_at) AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') FROM dump_summary d WHERE d.symbol = l.symbol), 'NONE'),
          to_char(l.last_ok AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI')
   FROM lost_now l ORDER BY EXISTS (SELECT 1 FROM dump_summary d WHERE d.symbol = l.symbol), l.rn" | sed 's/^/  /'
log "no copy in the dump (first built after it, or never built; rebuild these from the capture or ingest them): $(S "SELECT count(*) FROM lost_now l WHERE NOT EXISTS (SELECT 1 FROM dump_summary d WHERE d.symbol = l.symbol)")"
companies="$(S "SELECT count(*) FROM chosen")"
rows="$(S "SELECT count(*) FROM lost")"
prices="$(S "SELECT count(*) FROM lost_prices")"
limit=""; [ "$MAX_RANK" = 0 ] || limit=" (MAX_RANK $MAX_RANK)"
log "to restore: $companies company-bases, $rows rows$limit"
log "and their daily prices (price_daily, which the prune also emptied; from each restored price section, the last $PRICE_DAYS days): $prices rows for $(S "SELECT count(DISTINCT symbol) FROM lost_prices") companies"
S "SELECT statement || ': ' || string_agg(symbol, ',' ORDER BY symbol) FROM chosen GROUP BY statement ORDER BY statement"

if [ "$MODE" = check ]; then
  log "check only: nothing was written to $LIVE (the scratch database is dropped now)"
  exit 0
fi
[ "$rows" -gt 0 ] || { log "nothing to restore"; exit 0; }
[ "${CONFIRM:-}" = yes ] || die "this adds up to $rows rows to the live snapshots table; run again with CONFIRM=yes"

# 4. add them and class every wanted row, in ONE transaction: a row added but different, or missing, rolls it all back
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, statement, section, body, etag, generated_at FROM lost) TO STDOUT" > "$work/rows"
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, day, open, high, low, close, volume FROM lost_prices) TO STDOUT" > "$work/prices"
psql -d "$LIVE" -At -F ' | ' -v ON_ERROR_STOP=1 -q > "$work/classes" <<SQL || die "rolled back: nothing changed in $LIVE (the reason is above; the scratch database is dropped on exit, the dump is kept)"
BEGIN;
CREATE TEMP TABLE restore_in (symbol text, statement text, section text, body text, etag text, generated_at timestamptz) ON COMMIT DROP;
\\copy restore_in FROM '$work/rows'
CREATE TEMP TABLE added (symbol text, statement text, section text) ON COMMIT DROP;
WITH ins AS (INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at)
             SELECT symbol, statement, section, body, etag, generated_at FROM restore_in
             ON CONFLICT (symbol, statement, section) DO NOTHING RETURNING symbol, statement, section)
INSERT INTO added SELECT symbol, statement, section FROM ins;
CREATE TEMP TABLE classed ON COMMIT DROP AS
  SELECT w.symbol, w.statement, w.section,
         CASE WHEN s.symbol IS NULL THEN 'missing'
              WHEN a.symbol IS NOT NULL AND s.etag = w.etag AND md5(s.body) = md5(w.body) THEN 'added, equal to its copy'
              WHEN a.symbol IS NOT NULL THEN 'added, DIFFERENT from its copy'
              ELSE 'kept: a row stored meanwhile'
         END AS class
  FROM restore_in w
  LEFT JOIN snapshots s USING (symbol, statement, section)
  LEFT JOIN added a USING (symbol, statement, section);
CREATE TEMP TABLE prices_in (symbol text, day date, open numeric, high numeric, low numeric, close numeric, volume bigint) ON COMMIT DROP;
\\copy prices_in FROM '$work/prices'
CREATE TEMP TABLE added_p (symbol text, day date) ON COMMIT DROP;
WITH ins AS (INSERT INTO price_daily (symbol, day, open, high, low, close, volume)
             SELECT symbol, day, open, high, low, close, volume FROM prices_in
             ON CONFLICT (symbol, day) DO NOTHING RETURNING symbol, day)
INSERT INTO added_p SELECT symbol, day FROM ins;
INSERT INTO classed
  SELECT w.symbol, 'prices', w.day::text,
         CASE WHEN p.symbol IS NULL THEN 'missing'
              WHEN a.symbol IS NOT NULL AND (p.open, p.high, p.low, p.close, p.volume) IS NOT DISTINCT FROM (w.open, w.high, w.low, w.close, w.volume)
                   THEN 'prices: added, equal to its copy'
              WHEN a.symbol IS NOT NULL THEN 'prices: added, DIFFERENT from its copy'
              ELSE 'prices: kept, a day stored meanwhile'
         END
  FROM prices_in w
  LEFT JOIN price_daily p USING (symbol, day)
  LEFT JOIN added_p a USING (symbol, day);
SELECT class, count(*) FROM classed GROUP BY class ORDER BY class;
SELECT 'kept (stored meanwhile) | ' || string_agg(symbol || ' ' || statement || ' ' || section, ', ' ORDER BY symbol, statement, section) FROM classed WHERE class LIKE 'kept%' HAVING count(*) > 0;
SELECT 'prices kept (stored meanwhile) | ' || count(*) || ' days of ' || string_agg(DISTINCT symbol, ',' ORDER BY symbol) FROM classed WHERE class = 'prices: kept, a day stored meanwhile' HAVING count(*) > 0;
DO \$\$ DECLARE bad int; BEGIN
  SELECT count(*) INTO bad FROM classed WHERE class IN ('missing', 'added, DIFFERENT from its copy', 'prices: added, DIFFERENT from its copy');
  IF bad > 0 THEN RAISE EXCEPTION 'restore-lost-reports: % rows missing or different from their copy: rolled back', bad; END IF;
END \$\$;
COMMIT;
SQL
log "committed; the rows wanted, by class:"; sed 's/^/  /' "$work/classes"
added="$(awk -F' [|] ' '$1 == "added, equal to its copy" {print $2}' "$work/classes")"; added="${added:-0}"
padded="$(awk -F' [|] ' '$1 == "prices: added, equal to its copy" {print $2}' "$work/classes")"; padded="${padded:-0}"

# 5. the live database read again, after the commit
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, statement, section, etag, md5(body) FROM lost) TO STDOUT" > "$work/want"
after="$(psql -d "$LIVE" -At -F ' ' -v ON_ERROR_STOP=1 -q \
  -c "CREATE TEMP TABLE want (symbol text, statement text, section text, etag text, md5 text)" \
  -c "\\copy want FROM '$work/want'" \
  -c "SELECT count(*) FILTER (WHERE s.symbol IS NULL), count(*) FILTER (WHERE s.etag = w.etag AND md5(s.body) = w.md5) FROM want w LEFT JOIN snapshots s USING (symbol, statement, section)")"
missing="${after% *}"; equal="${after#* }"
[ "$missing" = 0 ] || die "after the commit $missing wanted rows are missing from $LIVE: look before anything else (the dump is kept)"
[ "$equal" -ge "$added" ] || die "after the commit only $equal rows equal their copy, $added were added: look before anything else (the dump is kept)"
log "checked after the commit: $added rows added, each equal to its copy; $equal of $rows wanted rows equal their copy (the others were stored meanwhile and kept)"
psql -d "$SCRATCH" -At -v ON_ERROR_STOP=1 -c "COPY (SELECT symbol, day, open, high, low, close, volume FROM lost_prices) TO STDOUT" > "$work/pwant"
pafter="$(psql -d "$LIVE" -At -F ' ' -v ON_ERROR_STOP=1 -q \
  -c "CREATE TEMP TABLE pwant (symbol text, day date, open numeric, high numeric, low numeric, close numeric, volume bigint)" \
  -c "\\copy pwant FROM '$work/pwant'" \
  -c "SELECT count(*) FILTER (WHERE p.symbol IS NULL), count(*) FILTER (WHERE (p.open, p.high, p.low, p.close, p.volume) IS NOT DISTINCT FROM (w.open, w.high, w.low, w.close, w.volume)) FROM pwant w LEFT JOIN price_daily p USING (symbol, day)")"
pmissing="${pafter% *}"; pequal="${pafter#* }"
[ "$pmissing" = 0 ] || die "after the commit $pmissing wanted price days are missing from $LIVE: look before anything else (the dump is kept)"
[ "$pequal" -ge "$padded" ] || die "after the commit only $pequal price days equal their copy, $padded were added: look before anything else (the dump is kept)"
log "checked after the commit: $padded price days added, each equal to its copy; $pequal of $prices wanted days equal their copy (the others were stored meanwhile and kept)"
# 6. the scratch database goes on exit (trap)
# 7. the fetched dump, only now, only when asked, and only if its checked copy is on the other server
if [ "${REMOVE_DUMP:-}" = yes ]; then
  if offsite_has "$best"; then rm -f "$dump"; log "removed $dump (REMOVE_DUMP=yes; its checked copy is on the other server)"
  else log "kept $dump: REMOVE_DUMP=yes, but it is not named in OFFSITE_DUMPS, so there may be no other copy"; fi
fi
