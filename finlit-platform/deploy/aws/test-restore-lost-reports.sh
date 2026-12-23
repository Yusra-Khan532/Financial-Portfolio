#!/usr/bin/env bash
# deploy/aws/restore-lost-reports.sh, end to end on throwaway databases of the test server (the CI job's Postgres service, or a local one):
# it picks the newest dump whose NAME is before the cutoff (never a later one), says what to fetch (and the room it needs) when that dump is only
# on the other server, "check" writes nothing to the live database and reports coverage by group and rank band, only companies listed now are
# restored (a delisted one is left out), "run" asks for CONFIRM=yes, a company rebuilt meanwhile keeps its newer report, a row that would differ
# from its copy rolls the whole restore back, the scratch database is dropped, a second run finds nothing to do, and REMOVE_DUMP=yes removes the
# dump only when it is on the other server.
# Run: PGHOST=localhost PGUSER=finlit PGPASSWORD=finlit bash deploy/aws/test-restore-lost-reports.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"; DB="rt_live_$$"; SC="rt_scratch_$$"
export PGHOST="${PGHOST:-localhost}" PGUSER="${PGUSER:-finlit}" PGPASSWORD="${PGPASSWORD:-finlit}" PGDATABASE="$DB" BACKUP_DIR="$T" SCRATCH_DB="$SC"
# step 0's guards: inside the quiet gap, plenty of memory, no long job running (each guard is tested below)
printf 'MemTotal: 2000000 kB\nMemAvailable: 1500000 kB\nSwapTotal: 2000000 kB\nSwapFree: 1900000 kB\n' > "$T/meminfo"
export NOW_HHMM=1630 MEMINFO="$T/meminfo"
unset OFFSITE_DUMPS CONFIRM REMOVE_DUMP MAX_RANK FORCE QUIET_FROM QUIET_TO MIN_AVAIL_MB 2>/dev/null || true
trap 'rm -rf "$T"; psql -d postgres -q -c "DROP DATABASE IF EXISTS $DB" -c "DROP DATABASE IF EXISTS $SC" >/dev/null 2>&1 || true' EXIT
fail=0
ok() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: expected [$3], got [$2]"; fail=1; fi; }
q() { psql -d "$DB" -At -v ON_ERROR_STOP=1 -c "$1"; }
R() { sh "$HERE/restore-lost-reports.sh" "$@" 2>&1; }
# a run expected to succeed: if it does not, FAIL with its exit status and everything it printed (on stderr, past the capture; no silent stop)
R0() { local o rc=0; o="$(R "$@")" || rc=$?; if [ "$rc" = 0 ]; then printf '%s\n' "$o"; return 0; fi
  { echo "FAIL restore-lost-reports.sh $* exited $rc; it printed:"; printf '%s\n' "$o" | sed 's/^/    /'; } >&2; exit 1; }
# any other step that stops the test says so
trap 'err=$?; [[ $- == *e* ]] && echo "FAIL line $LINENO of test-restore-lost-reports.sh: a step exited $err before its check"' ERR
psql -d postgres -q -v ON_ERROR_STOP=1 -c "CREATE DATABASE $DB"
q "CREATE TABLE snapshots (symbol text NOT NULL, statement text NOT NULL, section text NOT NULL, body text NOT NULL, etag text NOT NULL, generated_at timestamptz NOT NULL, PRIMARY KEY (symbol, statement, section));
   CREATE TABLE companies (symbol text PRIMARY KEY, name text NOT NULL);
   CREATE TABLE index_members (symbol text);
   CREATE TABLE scores (symbol text, market_cap numeric, updated_at timestamptz);
   CREATE TABLE ingest_runs (symbol text, status text, started_at timestamptz);
   CREATE TABLE finedge_plan (symbol text, endpoint text, state text);
   CREATE TABLE price_daily (symbol text NOT NULL, day date NOT NULL, open numeric(14,2), high numeric(14,2), low numeric(14,2), close numeric(14,2) NOT NULL, volume bigint, PRIMARY KEY (symbol, day));
   CREATE TABLE job_runs (id bigserial PRIMARY KEY, job text NOT NULL, started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz, status text NOT NULL DEFAULT 'running')" >/dev/null
# AAA kept by the prune; BBB (in the capture) and CCC lost, CCC rebuilt since; DDD lost but delisted (no successful load in 30 days);
# EEE first built after the dump (no copy); FFF lost, the dump is its only copy (not in the capture)
q "INSERT INTO companies SELECT s, s FROM unnest(ARRAY['AAA','BBB','CCC','DDD','EEE','FFF']) s;
   INSERT INTO scores VALUES ('AAA', 900, now()), ('BBB', 800, now()), ('CCC', 700, now()), ('DDD', 600, now()), ('EEE', 500, now()), ('FFF', 400, now());
   INSERT INTO ingest_runs SELECT s, 'ok', now() - interval '2 days' FROM unnest(ARRAY['AAA','BBB','CCC','EEE','FFF']) s;
   INSERT INTO ingest_runs VALUES ('DDD', 'ok', now() - interval '60 days'), ('DDD', 'failed', now() - interval '1 day');
   INSERT INTO finedge_plan VALUES ('BBB', 'financials:pl:annual', 'ok'), ('FFF', 'financials:pl:annual', 'pending');
   INSERT INTO snapshots SELECT s, 'consolidated', sec, '{\"x\":\"' || s || sec || '\"}', 'e-' || s || sec, now() - interval '1 day'
     FROM unnest(ARRAY['AAA','BBB','CCC','DDD','FFF']) s, unnest(ARRAY['summary','financials']) sec;
   -- each report's price section holds its daily series (three recent days and one older than the 500 kept), and price_daily the same days
   INSERT INTO snapshots SELECT s, 'consolidated', 'price',
       json_build_object('daily', json_build_object('t', json_build_array(current_date - 600, current_date - 3, current_date - 2, current_date - 1),
                         'o', json_build_array(1.111, 10.5, 11.5, 12.5), 'h', json_build_array(1, 11, 12, 13), 'l', json_build_array(1, 10, 11, 12),
                         'c', json_build_array(1, 10.25, 11.25, 12.25), 'v', json_build_array(1, 1000, 2000, 3000)))::text, 'e-' || s || 'price', now() - interval '1 day'
     FROM unnest(ARRAY['AAA','BBB','CCC','DDD','FFF']) s;
   INSERT INTO price_daily SELECT s, current_date - k, 9.5 + k, 10 + k, 9 + k, 10.25 + (3 - k), 1000 * (4 - k)
     FROM unnest(ARRAY['AAA','BBB','CCC','DDD','FFF']) s, generate_series(1, 3) k" >/dev/null
pg_dump --format=custom -f "$T/finlit-2026-12-20_204417.dump" "$DB"                       # an older nightly dump
pg_dump --format=custom -f "$T/finlit-2026-12-21_210834.dump" "$DB"                       # the dump 90 s before the prune
q "DELETE FROM snapshots WHERE symbol IN ('BBB', 'CCC', 'DDD', 'FFF'); DELETE FROM price_daily WHERE symbol IN ('BBB', 'CCC', 'DDD', 'FFF')" >/dev/null   # the prune at 21:10:04: reports and prices
pg_dump --format=custom -f "$T/finlit-2026-12-22_163557.dump" "$DB"                       # a later dump, after it: never the one used
q "INSERT INTO snapshots VALUES ('CCC', 'consolidated', 'summary', '{\"new\":1}', 'e-new', now())" >/dev/null   # CCC rebuilt since
q "INSERT INTO ingest_runs VALUES ('GGG', 'ok', now())" >/dev/null                         # a load of a symbol not in companies: ignored

# the dump only on the other server: it says what to fetch, and checks the room first
mv "$T/finlit-2026-12-21_210834.dump" "$T/away.dump"
set +e; out="$(OFFSITE_DUMPS="finlit-2026-12-20_204417.dump finlit-2026-12-21_210834.dump finlit-2026-12-22_163557.dump" R check)"; rc=$?; set -e
ok "only there: it stops with exit 3" "$rc" "3"
ok "only there: it names the dump to fetch, by the time in its name" "$(echo "$out" | grep -c 'would use finlit-2026-12-21_210834.dump (the newest before 2026-12-21_211000), which is only on the other server')" "1"
ok "only there: it prints the exact fetch command" "$(echo "$out" | grep -c 'on the server: bash /opt/finlit/src/finlit-platform/deploy/aws/backup-offsite.sh fetch finlit-2026-12-21_210834.dump$')" "1"
ok "only there: it prints the room needed and the free space" "$(echo "$out" | grep -c 'room to fetch it and restore: need about .* free: ')" "1"
ok "only there: nothing written, no scratch database" "$(q "SELECT count(*) FROM snapshots"):$(psql -d postgres -At -c "SELECT count(*) FROM pg_database WHERE datname = '$SC'")" "4:0"
set +e; out="$(DUMP_BYTES=999999999999999 OFFSITE_DUMPS="finlit-2026-12-21_210834.dump" R check)"; rc=$?; set -e
ok "only there, no room: it stops before the fetch" "$rc:$(echo "$out" | grep -c 'not enough room to fetch it')" "1:1"
mv "$T/away.dump" "$T/finlit-2026-12-21_210834.dump"                                       # fetched

# step 0: the host first. Each refusal stops before anything is read from a dump or written (no scratch database)
sc0() { psql -d postgres -At -c "SELECT count(*) FROM pg_database WHERE datname = '$SC'"; }
set +e; out="$(NOW_HHMM=0130 R check)"; rc=$?; set -e
ok "outside the quiet gap (01:30 UTC): refused, nothing read or written" "$rc:$(echo "$out" | grep -c 'outside the quiet gap: it is 0130 UTC'):$(echo "$out" | grep -c 'TABLE DATA'):$(sc0)" "1:1:0:0"
ok "the host's memory and swap are printed first" "$(echo "$out" | head -n 1 | grep -c 'host memory: MemAvailable 1464 MB, swap in use 97 MB (it stops under 400 MB available)')" "1"
set +e; out="$(NOW_HHMM=1730 R check)"; rc=$?; set -e
ok "17:30 UTC is already outside the gap (16:00-17:30)" "$rc" "1"
set +e; out="$(NOW_HHMM=0130 FORCE=yes R check)"; rc=$?; set -e
ok "FORCE=yes lets it go outside the gap, and says so" "$rc:$(echo "$out" | grep -c 'outside the quiet gap (1600-1730 UTC, 21:30-23:00 IST): FORCE=yes, going on')" "0:1"
printf 'MemAvailable: 300000 kB\nSwapTotal: 2000000 kB\nSwapFree: 700000 kB\n' > "$T/meminfo_low"
set +e; out="$(MEMINFO="$T/meminfo_low" FORCE=yes R check)"; rc=$?; set -e
ok "under 400 MB available: refused even with FORCE=yes" "$rc:$(echo "$out" | grep -c 'only 292 MB available on the host (swap in use 1269 MB)'):$(sc0)" "1:1:0"
set +e; out="$(MEMINFO="$T/none" R check)"; rc=$?; set -e
ok "no MemAvailable to read: refused" "$rc:$(echo "$out" | grep -c 'cannot read MemAvailable')" "1:1"
q "INSERT INTO job_runs (job, started_at) VALUES ('ingest', now() - interval '20 minutes')" >/dev/null
set +e; out="$(FORCE=yes R check)"; rc=$?; set -e
ok "a long job running (job_runs): refused even with FORCE=yes" "$rc:$(echo "$out" | grep -c 'a long job is running (ingest, from job_runs)'):$(sc0)" "1:1:0"
q "UPDATE job_runs SET status = 'ok', finished_at = now(); INSERT INTO job_runs (job, started_at) VALUES ('quotes', now() - interval '2 minutes'), ('prism', now() - interval '7 hours')" >/dev/null
out="$(R0 check)"
ok "a light job running, or a long one's leftover row older than 6 hours, does not stop it" "$(echo "$out" | grep -c 'check only: nothing was written')" "1"
ok "it runs at the lowest CPU priority (pg_restore and psql with it)" "$(echo "$out" | grep -c 'this script, pg_restore and psql run at lowest CPU priority')" "1"
q "DELETE FROM job_runs" >/dev/null

out="$(R0 check)"
ok "check uses the dump before the cutoff, never the later one" "$(echo "$out" | grep -c 'would use: .*/finlit-2026-12-21_210834.dump (the newest before 2026-12-21_211000')" "1"
ok "check prints the dump's snapshots table data size first" "$(echo "$out" | grep -c "the dump's snapshots TABLE DATA: ")" "1"
ok "check restores only the listed companies" "$(echo "$out" | grep '^consolidated: ')" "consolidated: BBB,FFF"
ok "check names the delisted company as left out" "$(echo "$out" | grep -A1 'not listed now, left out' | tail -n 1 | tr -d ' ')" "DDD"
ok "check counts by rank band" "$(echo "$out" | grep -c '^  <=500 | 2 | 1$')" "1"
ok "check: coverage by group" "$(echo "$out" | grep -E -c '^  NOT in the capture \(the dump is the only copy\) \| 2 \| 1 \| 1$|^  statements in the FinEdge capture \| 1 \| 1 \| 0$')" "2"
ok "check: the company with no copy in the dump comes first, NONE" "$(echo "$out" | grep -A1 'per lost company' | tail -n 1 | cut -d'|' -f1,4 | tr -d ' ')" "EEE|NONE"
ok "check counts the prices to put back (3 recent days each for BBB and FFF)" "$(echo "$out" | grep -c 'their daily prices (price_daily.*): 6 rows for 2 companies')" "1"
ok "check writes nothing" "$(q "SELECT count(*) FROM snapshots")" "4"
# a pg_restore newer than the server (CI's runner: 17 against a 16 service) writes "SET transaction_timeout = 0;", which a 16 server refuses:
# a shim writes it ahead of the SQL whatever the local versions are; the script leaves it out. Any other error stops it, with the reason.
mkdir "$T/shim"
real="$(command -v pg_restore)"
printf '#!/bin/sh\ncase " $* " in *" -f - "*) echo "$SHIM_LINE";; esac\nexec "%s" "$@"\n' "$real" > "$T/shim/pg_restore"; chmod +x "$T/shim/pg_restore"
out="$(PATH="$T/shim:$PATH" SHIM_LINE="SET transaction_timeout = 0;" R0 check)"
ok "a newer pg_restore's SET transaction_timeout is left out: the check works" "$(echo "$out" | grep -c 'their daily prices (price_daily.*): 6 rows for 2 companies')" "1"
set +e; out="$(PATH="$T/shim:$PATH" SHIM_LINE="SET no_such_setting = 0;" R check)"; rc=$?; set -e
ok "a restore error stops it (exit 1), with the reason and the step" "$rc:$(echo "$out" | grep -c 'unrecognized configuration parameter "no_such_setting"'):$(echo "$out" | grep -c "restoring the dump's snapshots table into $SC failed")" "1:1:1"
ok "after a restore error: nothing written, no scratch database" "$(q "SELECT count(*) FROM snapshots"):$(psql -d postgres -At -c "SELECT count(*) FROM pg_database WHERE datname = '$SC'")" "4:0"
ok "check drops its scratch database" "$(psql -d postgres -At -c "SELECT count(*) FROM pg_database WHERE datname = '$SC'")" "0"
set +e; R run >/dev/null; rc=$?; set -e
ok "run without CONFIRM=yes stops" "$rc:$(q "SELECT count(*) FROM snapshots")" "1:4"

# a row that would not equal its copy (a trigger changes it on the way in) rolls the whole restore back
q "CREATE FUNCTION spoil() RETURNS trigger LANGUAGE plpgsql AS \$\$ BEGIN IF NEW.symbol = 'FFF' AND NEW.section = 'financials' THEN NEW.body := '{}'; END IF; RETURN NEW; END \$\$;
   CREATE TRIGGER spoil BEFORE INSERT ON snapshots FOR EACH ROW EXECUTE FUNCTION spoil()" >/dev/null
set +e; out="$(CONFIRM=yes R run)"; rc=$?; set -e
ok "a different row: rolled back, nothing added" "$rc:$(echo "$out" | grep -c 'rolled back: nothing changed'):$(q "SELECT count(*) FROM snapshots")" "1:1:4"
q "DROP TRIGGER spoil ON snapshots" >/dev/null
q "CREATE FUNCTION spoilp() RETURNS trigger LANGUAGE plpgsql AS \$\$ BEGIN IF NEW.symbol = 'BBB' AND NEW.day = current_date - 2 THEN NEW.close := 1; END IF; RETURN NEW; END \$\$;
   CREATE TRIGGER spoilp BEFORE INSERT ON price_daily FOR EACH ROW EXECUTE FUNCTION spoilp()" >/dev/null
set +e; out="$(CONFIRM=yes R run)"; rc=$?; set -e
ok "a price day that would differ: rolled back, reports and prices both" "$rc:$(q "SELECT count(*) FROM snapshots"):$(q "SELECT count(*) FROM price_daily")" "1:4:3"
q "DROP TRIGGER spoilp ON price_daily" >/dev/null

out="$(CONFIRM=yes REMOVE_DUMP=yes R0 run)"
ok "run adds BBB's and FFF's rows, each equal to its copy" "$(echo "$out" | grep -c '^  added, equal to its copy | 6$')$(echo "$out" | grep -c 'checked after the commit: 6 rows added')" "11"
ok "run puts back their prices, each day equal to its copy" "$(echo "$out" | grep -c '^  prices: added, equal to its copy | 6$')$(echo "$out" | grep -c 'checked after the commit: 6 price days added')" "11"
ok "the prices are the report's own series (FFF)" "$(q "SELECT string_agg(day - current_date || ':' || open || '/' || close || '/' || volume, ',' ORDER BY day) FROM price_daily WHERE symbol = 'FFF'")" "-3:10.50/10.25/1000,-2:11.50/11.25/2000,-1:12.50/12.25/3000"
ok "no price older than the 500 days kept, none for DDD or CCC" "$(q "SELECT count(*) FROM price_daily WHERE day < current_date - 500 OR symbol IN ('CCC', 'DDD')")" "0"
ok "BBB and FFF are back as they were" "$(q "SELECT string_agg(symbol || '=' || etag, ',' ORDER BY symbol, section) FROM snapshots WHERE symbol IN ('BBB', 'FFF')")" "BBB=e-BBBfinancials,BBB=e-BBBprice,BBB=e-BBBsummary,FFF=e-FFFfinancials,FFF=e-FFFprice,FFF=e-FFFsummary"
ok "CCC keeps its newer report, DDD stays out" "$(q "SELECT string_agg(symbol || ':' || section || '=' || etag, ',' ORDER BY symbol, section) FROM snapshots WHERE symbol IN ('CCC', 'DDD')")" "CCC:summary=e-new"
ok "the scratch database is gone" "$(psql -d postgres -At -c "SELECT count(*) FROM pg_database WHERE datname = '$SC'")" "0"
ok "REMOVE_DUMP=yes keeps a dump not on the other server" "$(ls "$T" | grep -c '^finlit-2026-12-21_210834.dump$'):$(echo "$out" | grep -c 'kept .*not named in OFFSITE_DUMPS')" "1:1"
out="$(CONFIRM=yes R0 run)"
ok "a second run finds nothing to do" "$(echo "$out" | grep -c 'nothing to restore')" "1"

# a pre-existing row is kept and named; the dump is removed after the verified restore when its copy is on the other server
q "DELETE FROM snapshots WHERE symbol = 'BBB'; INSERT INTO snapshots VALUES ('BBB', 'consolidated', 'financials', '{\"newer\":1}', 'e-newer', now());
   DELETE FROM price_daily WHERE symbol = 'BBB' AND day < current_date - 1; UPDATE price_daily SET close = 99 WHERE symbol = 'BBB'" >/dev/null
out="$(OFFSITE_DUMPS="finlit-2026-12-21_210834.dump" CONFIRM=yes REMOVE_DUMP=yes R0 run)"
ok "a row stored meanwhile is kept, counted and named" "$(echo "$out" | grep -c '^  kept: a row stored meanwhile | 1$'):$(echo "$out" | grep -c 'kept (stored meanwhile) | BBB consolidated financials')" "1:1"
ok "only the missing sections were added" "$(q "SELECT string_agg(section || '=' || etag, ',' ORDER BY section) FROM snapshots WHERE symbol = 'BBB'")" "financials=e-newer,price=e-BBBprice,summary=e-BBBsummary"
ok "a price day stored meanwhile is kept and counted; the missing days added" "$(echo "$out" | grep -c '^  prices: kept, a day stored meanwhile | 1$'):$(q "SELECT string_agg(day - current_date || '=' || close, ',' ORDER BY day) FROM price_daily WHERE symbol = 'BBB'")" "1:-3=10.25,-2=11.25,-1=99.00"
ok "REMOVE_DUMP=yes removes the verified, offsite dump; the others stay" "$(ls "$T" | grep -c '^finlit-2026-12-21_210834.dump$'):$(ls "$T" | grep -c '\.dump$')" "0:2"

# a dump named outright (the second prune's copy): it must be before the cutoff, and it is used as named
set +e; out="$(DUMP=finlit-2026-12-22_163557.dump R check 2026-12-21T21:10:00Z)"; rc=$?; set -e
ok "a named dump at or after the cutoff is refused" "$rc:$(echo "$out" | grep -c 'taken at or after the cutoff 2026-12-21_211000: refused')" "1:1"
q "DELETE FROM snapshots WHERE symbol = 'AAA'" >/dev/null                                   # a second prune, after the later dump
out="$(DUMP=finlit-2026-12-20_204417.dump R0 check 2026-12-22T21:10:00Z)"
ok "a named older dump is used as named, not the newest" "$(echo "$out" | grep -c 'would use: .*/finlit-2026-12-20_204417.dump')" "1"
out="$(DUMP=finlit-2026-12-22_163557.dump R0 check 2026-12-22T21:10:00Z)"
ok "the second prune's dump names what that prune removed" "$(echo "$out" | grep -c 'would use: .*/finlit-2026-12-22_163557.dump'):$(echo "$out" | grep '^consolidated: ')" "1:consolidated: AAA"

# the cutoff: no dump before it stops; a cutoff at the later dump's time still never picks it
set +e; R check 2026-12-20T20:00:00Z >/dev/null; rc=$?; set -e
ok "no dump before the cutoff: it stops" "$rc" "1"
out="$(R0 check 2026-12-21T21:10:00Z)"
ok "with the pre-prune dump gone, the 20 Dec dump is next, never the later one" "$(echo "$out" | grep -c 'would use: .*/finlit-2026-12-20_204417.dump')" "1"
exit $fail
