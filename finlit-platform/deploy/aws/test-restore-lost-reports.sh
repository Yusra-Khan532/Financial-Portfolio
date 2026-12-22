#!/usr/bin/env bash
# deploy/aws/restore-lost-reports.sh, end to end on a throwaway database of the test server (the CI job's Postgres service, or a local one):
# it picks the newest dump BEFORE the cutoff (not a later one), "check" writes nothing, "run" asks for CONFIRM=yes, restores only the companies
# with no stored summary now (a company rebuilt meanwhile keeps its newer report), checks every added row against its copy, drops its scratch
# database, and a second run finds nothing to do.
# Run: PGHOST=localhost PGUSER=finlit PGPASSWORD=finlit bash deploy/aws/test-restore-lost-reports.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"; DB="rt_live_$$"
export PGHOST="${PGHOST:-localhost}" PGUSER="${PGUSER:-finlit}" PGPASSWORD="${PGPASSWORD:-finlit}" PGDATABASE="$DB" BACKUP_DIR="$T" SCRATCH_DB="rt_scratch_$$"
trap 'rm -rf "$T"; psql -d postgres -q -c "DROP DATABASE IF EXISTS $DB" -c "DROP DATABASE IF EXISTS rt_scratch_$$" >/dev/null 2>&1 || true' EXIT
fail=0
ok() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: expected [$3], got [$2]"; fail=1; fi; }
q() { psql -d "$DB" -At -v ON_ERROR_STOP=1 -c "$1"; }
psql -d postgres -q -v ON_ERROR_STOP=1 -c "CREATE DATABASE $DB"
q "CREATE TABLE snapshots (symbol text NOT NULL, statement text NOT NULL, section text NOT NULL, body text NOT NULL, etag text NOT NULL, generated_at timestamptz NOT NULL, PRIMARY KEY (symbol, statement, section))" >/dev/null
q "INSERT INTO snapshots SELECT s, 'consolidated', sec, '{\"x\":\"' || s || sec || '\"}', 'e-' || s || sec, now() FROM unnest(ARRAY['AAA','BBB','CCC']) s, unnest(ARRAY['summary','financials']) sec" >/dev/null
pg_dump --format=custom -f "$T/finlit-2026-12-21_203000.dump" "$DB"                       # the nightly dump, before the prune
q "DELETE FROM snapshots WHERE symbol IN ('BBB', 'CCC')" >/dev/null                        # the prune at 21:10
pg_dump --format=custom -f "$T/finlit-2026-12-21_222600.dump" "$DB"                       # a later dump, after it: never the one used
q "INSERT INTO snapshots VALUES ('CCC', 'consolidated', 'summary', '{\"new\":1}', 'e-new', now())" >/dev/null   # CCC rebuilt since

out="$(sh "$HERE/restore-lost-reports.sh" check 2026-12-21T21:10:00Z 2>&1)"
ok "check picks the dump before the cutoff" "$(echo "$out" | grep -c 'finlit-2026-12-21_203000.dump (the newest before')" "1"
ok "check names the lost company only" "$(echo "$out" | grep '^consolidated: ')" "consolidated: BBB"
ok "check writes nothing" "$(q "SELECT count(*) FROM snapshots")" "3"
set +e; sh "$HERE/restore-lost-reports.sh" run 2026-12-21T21:10:00Z >/dev/null 2>&1; rc=$?; set -e
ok "run without CONFIRM=yes stops" "$rc:$(q "SELECT count(*) FROM snapshots")" "1:3"
out="$(CONFIRM=yes sh "$HERE/restore-lost-reports.sh" run 2026-12-21T21:10:00Z 2>&1)"
ok "run adds BBB's two rows and checks them" "$(echo "$out" | grep -c 'added to .*: 2 of 2 rows')$(echo "$out" | grep -c 'checked: every row matches')" "11"
ok "BBB is back as it was" "$(q "SELECT string_agg(etag, ',' ORDER BY section) FROM snapshots WHERE symbol = 'BBB'")" "e-BBBfinancials,e-BBBsummary"
ok "CCC keeps its newer report" "$(q "SELECT string_agg(section || '=' || etag, ',' ORDER BY section) FROM snapshots WHERE symbol = 'CCC'")" "summary=e-new"
ok "the scratch database is gone" "$(psql -d postgres -At -c "SELECT count(*) FROM pg_database WHERE datname = 'rt_scratch_$$'")" "0"
out="$(CONFIRM=yes sh "$HERE/restore-lost-reports.sh" run 2026-12-21T21:10:00Z 2>&1)"
ok "a second run finds nothing to do" "$(echo "$out" | grep -c 'nothing to restore')" "1"
set +e; sh "$HERE/restore-lost-reports.sh" check 2026-12-21T20:00:00Z >/dev/null 2>&1; rc=$?; set -e
ok "no dump before the cutoff: it stops" "$rc" "1"
exit $fail
