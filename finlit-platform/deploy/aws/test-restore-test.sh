#!/usr/bin/env bash
# The monthly restore test (deploy/aws/restore-test.sh). Part 1: when it may start and what it keeps, with a stand-in for docker (no docker needed).
# Part 2, only with REAL=1 (CI's Docker job): a real small database is dumped by backup.sh and restored by the real script in the real image; a damaged
# dump and one without a table's rows must fail.     Run: bash deploy/aws/test-restore-test.sh        REAL=1 bash deploy/aws/test-restore-test.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"; fail=0; trap 'cleanup' EXIT
cleanup() { [ -z "${REAL:-}" ] || { docker rm -fv finlit-rt-src finlit-rt-bk; docker volume rm finlit-rt-vol; } >/dev/null 2>&1; rm -rf "$T"; }
ok() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: expected [$3], got [$2]"; fail=1; fi; }
mkdir -p "$T/bin" "$T/state" "$T/b"; : > "$T/b/finlit-2026-12-22_203002.dump"; : > "$T/calls"
GOOD='{"ok": true, "why": "every table of the dump was loaded and counted", "dump": "finlit-2026-12-22_203002.dump", "tables": 3, "rows": 12, "seconds": 5, "peakDiskMb": 1, "peakMemoryMb": 60}'
cat > "$T/bin/docker" <<SH
#!/usr/bin/env bash
case "\$1" in
  run) echo "run \$*" >> "$T/calls"; cat > "$T/stdin"; cat "$T/answer" ;;
  ps) cat "$T/left" 2>/dev/null ;;
  rm) echo "rm \$*" >> "$T/calls" ;;
esac
SH
chmod +x "$T/bin/docker"
printf 'MemAvailable:     400000 kB\n' > "$T/mem"; printf 'public.users\t120\n' > "$T/live"; echo 900 > "$T/largest"; echo '{"jobs": []}' > "$T/jobs"; echo "RESULT $GOOD" > "$T/answer"
cat > "$T/sql.sh" <<SH
case "\$1" in *max\(pg_total*) cat "$T/largest" ;; *) cat "$T/live" ;; esac
SH
cat > "$T/bk.sh" <<SH
shift 2 2>/dev/null; [ "\$#" -gt 0 ] || exit 0; sh -c "\$(printf '%s' "\$1" | sed "s#/backups#$T/b#g")"
SH
rt() {  # rt MODE NOW [VAR=value ...]
  local m="$1" n="$2"; shift 2
  env PATH="$T/bin:$PATH" STATE="$T/state" ENV_FILE="$T/env" MEMINFO="$T/mem" RT_IMAGE=img RT_NOW="$n" RT_DF="40000 27700" RT_SQL_CMD="sh $T/sql.sh" RT_BACKUP_CMD="sh $T/bk.sh" RT_JOBS_CMD="cat $T/jobs" "$@" \
    bash "$HERE/restore-test.sh" "$m" >> "$T/log" 2>&1
}
runs() { grep -c '^run ' "$T/calls" || true; }
fresh() { rm -f "$T/state"/* "$T/b/restore-tests.jsonl"; : > "$T/calls"; }
last() { tail -n 1 "$T/b/restore-tests.jsonl" 2>/dev/null | python3 -c 'import json,sys; d=json.loads(sys.stdin.read() or "{}"); print(d.get("ok"), d.get("why"))'; }
QUIET="2026-12-22 16:10:00 UTC"                                              # 21:40 IST

: > "$T/env"; rt due "$QUIET"; ok "off unless RESTORE_TEST=on" "$? $(runs)" "0 0"
echo 'RESTORE_TEST=on' > "$T/env"
rt due "2026-12-22 05:00:00 UTC"; ok "never outside the quiet gap" "$(runs)" "0"
rt due "2026-12-22 16:40:00 UTC"; ok "never late in it: it would run past 23:00 IST" "$(runs)" "0"
rt due "$QUIET"; ok "on, in the quiet gap, on a calm server: it runs" "$? $(runs)" "0 1"
ok "alone and shut in: no network, no capability, limited, first to go" "$(grep -c -- '--network none --user postgres .*--memory 192m .*--cpus 0.5 .*--oom-score-adj 1000 .*--cap-drop ALL .*/backups:ro ' "$T/calls")" "1"
ok "the image is never pulled" "$(grep -c -- '--pull never' "$T/calls")" "1"
ok "it is given the live row estimates" "$(cat "$T/stdin")" "$(cat "$T/live")"
ok "the result is kept for the console" "$(last)" "True every table of the dump was loaded and counted"
rt due "2026-12-23 16:10:00 UTC"; ok "once it passed, not again in the same month" "$(runs)" "1"
rt due "2027-01-01 16:10:00 UTC"; ok "...and again in the next" "$(runs)" "2"
for c in "RT_DF=40000 34000|the disk would reach" "RESTORE_TEST_RAM_MB=500|MB of memory available"; do fresh; rt due "2026-12-22 16:26:00 UTC" "${c%%|*}"; ok "not started: ${c#*|}" "$(runs) $(last | grep -c "None not run this evening: .*${c#*|}")" "0 1"; done
fresh; echo '{"jobs": [{"name": "score", "class": "bulk", "state": "running"}]}' > "$T/jobs"; rt due "$QUIET"; ok "not while a long job runs; it looks again at the next check" "$(runs) $(ls "$T/state" | grep -c restore_test_day)" "0 0"
echo '{"jobs": [{"name": "score", "class": "bulk", "state": "running"}, {"name": "quotes", "class": "light", "state": "running"}]}' | sed 's/{"name": "score"[^}]*}, //' > "$T/jobs"; rt due "$QUIET"; ok "a light job does not hold it" "$(runs)" "1"
fresh; echo '{"jobs": [], "deployHold": {"mode": "draining"}}' > "$T/jobs"; rt due "$QUIET"; ok "not while the jobs container is about to move" "$(runs)" "0"
fresh; echo 'no answer' > "$T/jobs"; rt due "$QUIET"; ok "not when the jobs cannot be seen" "$(runs)" "0"; echo '{"jobs": []}' > "$T/jobs"
fresh; (exec 9>"$T/state/deploy.lock"; flock -n 9; rt due "$QUIET"; ok "not beside a deploy, rollback or restore" "$(runs)" "0")
fresh; echo "RESULT {\"ok\": false, \"why\": \"2 problem(s) found\"}" > "$T/answer"; rt due "$QUIET"; ok "a failed test is an error, and kept" "$? $(last)" "1 False 2 problem(s) found"
rt due "2026-12-22 16:20:00 UTC"; ok "one try an evening" "$(runs)" "1"
rt due "2026-12-23 16:10:00 UTC"; ok "a failed one is tried again the next evening" "$(runs)" "2"
fresh; echo "Killed" > "$T/answer"; rt due "$QUIET"; ok "ended without a result: said, never taken as passed" "$? $(last | cut -c1-39)" "1 False the test ended without a result ("
fresh; echo abc123 > "$T/left"; rt now "$QUIET"; ok "a container that is there already is not touched" "$(cat "$T/calls")" ""; rm -f "$T/left"
fresh; echo "RESULT $GOOD" > "$T/answer"; for i in $(seq 30); do echo "{\"at\": \"$i\", \"ok\": true, \"why\": \"x\"}"; done > "$T/b/restore-tests.jsonl"; rt now "$QUIET"; ok "the console keeps the newest 24 results" "$(wc -l < "$T/b/restore-tests.jsonl" | tr -d ' ')" "24"
ok "neither script can drop the live database" "$(grep -ciE 'drop (database|table|schema)|dropdb' "$HERE/restore-test.sh" "$HERE/restore-test-inner.sh" | cut -d: -f2 | paste -sd+ | bc)" "0"

if [ -n "${REAL:-}" ]; then
  IMG="${RT_REAL_IMAGE:-$(sed -n 's/^    image: \(timescale\/timescaledb:.*\)$/\1/p' "$HERE/docker-compose.aws.yml" | head -n 1)}"
  docker image inspect "$IMG" >/dev/null 2>&1 || { docker pull -q "mirror.gcr.io/$IMG" >/dev/null && docker tag "mirror.gcr.io/$IMG" "$IMG"; } || { echo "FAIL the database image could not be pulled"; exit 1; }
  cleanup_first() { docker rm -fv finlit-rt-src finlit-rt-bk; docker volume rm finlit-rt-vol; }; cleanup_first >/dev/null 2>&1
  docker run -d --name finlit-rt-src -e POSTGRES_USER=finlit -e POSTGRES_PASSWORD=x -e POSTGRES_DB=finlit "$IMG" >/dev/null
  docker run -d --name finlit-rt-bk --network container:finlit-rt-src -e PGHOST=127.0.0.1 -e PGUSER=finlit -e PGPASSWORD=x -e PGDATABASE=finlit -v finlit-rt-vol:/backups -v "$HERE/backup.sh:/backup.sh:ro" --entrypoint sleep "$IMG" infinity >/dev/null
  for _ in $(seq 60); do docker exec finlit-rt-bk psql -XAtc 'select 1' >/dev/null 2>&1 && sleep 2 && docker exec finlit-rt-bk psql -XAtc 'select 1' >/dev/null 2>&1 && break; sleep 1; done
  docker exec -i finlit-rt-src psql -U finlit -d finlit -Xq -v ON_ERROR_STOP=1 >/dev/null <<'SQL'
CREATE TABLE people (id serial PRIMARY KEY, email text UNIQUE NOT NULL, note text); INSERT INTO people(email, note) SELECT 'p' || i || '@example.test', E'line\nbreak\t"' FROM generate_series(1, 3000) i;
CREATE TABLE things (id bigserial PRIMARY KEY, person int REFERENCES people(id), body text); INSERT INTO things(person, body) SELECT i, repeat(md5(i::text), 300) FROM generate_series(1, 2000) i; CREATE INDEX ON things (person);
CREATE EXTENSION IF NOT EXISTS timescaledb; CREATE TABLE prices (symbol text, day date NOT NULL, close numeric, PRIMARY KEY (symbol, day)); SELECT create_hypertable('prices', 'day', chunk_time_interval => interval '90 days');
INSERT INTO prices SELECT 'S' || s, d::date, s FROM generate_series(1, 20) s, generate_series(date '2025-01-01', date '2025-12-31', '1 day') d; ALTER TABLE prices SET (timescaledb.compress, timescaledb.compress_segmentby = 'symbol'); SELECT compress_chunk(c) FROM show_chunks('prices', older_than => date '2025-05-01') c;
CREATE TABLE finedge_raw (id int, body_gz bytea); INSERT INTO finedge_raw SELECT i, '\x00' FROM generate_series(1, 500) i; ANALYZE;
SQL
  docker exec finlit-rt-bk sh /backup.sh once >/dev/null 2>&1
  real() { env STATE="$T/real" ENV_FILE="$T/env" MEMINFO="$T/mem" RT_IMAGE="$IMG" RT_DF="40000 20000" RT_BACKUPS=finlit-rt-vol RT_BACKUP_CMD="docker exec -i finlit-rt-bk" RT_SQL_CMD="docker exec -i finlit-rt-src psql -U finlit -d finlit -XAt -F '$(printf '\t')' -c" RT_JOBS_CMD="echo '{\"jobs\": []}'" "$@" bash "$HERE/restore-test.sh" now >> "$T/log" 2>&1; }
  res() { docker exec finlit-rt-bk tail -n 1 /backups/restore-tests.jsonl | python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }
  before="$(docker exec finlit-rt-src psql -U finlit -d finlit -XAtc "select (select count(*) from people), (select count(*) from things), (select count(*) from prices), (select count(*) from finedge_raw), (select count(*) from pg_database)")"
  real; ok "REAL: a good dump passes, every row counted" "$? $(res 'd["ok"], d["problems"], d["rows"] > 9000')" "0 True 0 True"
  ok "REAL: under 128 MB of memory" "$(res 'd["peakMemoryMb"] < 128 or d["peakMemoryMb"]')" "True"
  real KEEP_ROWS=1; ok "REAL: with every row kept, the keys hold too" "$? $(res 'd["ok"], d["mode"]')" "0 True all rows kept"
  good="$(docker exec finlit-rt-bk sh -c 'ls /backups | grep dump$ | tail -n 1')"
  docker exec finlit-rt-bk sh -c "head -c \$((\$(stat -c %s /backups/$good) * 6 / 10)) /backups/$good > /backups/finlit-2098-01-01_000000.dump"
  real; ok "REAL: a dump that was cut off fails" "$? $(res 'd["ok"]')" "1 False"
  docker exec finlit-rt-bk sh -c "pg_dump --format=custom --no-owner --no-privileges --exclude-table-data=finedge_raw --exclude-table-data=things --file=/backups/finlit-2099-01-01_000000.dump 2>/dev/null"
  real; ok "REAL: a dump without one table's rows fails and names the table" "$? $(res 'd["ok"], [e for e in d["errors"] if "things" in e] != []')" "1 False True"
  ok "REAL: no row of the database is in the result or the log" "$(docker exec finlit-rt-bk cat /backups/restore-tests.jsonl | cat - "$T/log" | grep -c 'example.test')" "0"
  ok "REAL: the live database is as it was" "$(docker exec finlit-rt-src psql -U finlit -d finlit -XAtc "select (select count(*) from people), (select count(*) from things), (select count(*) from prices), (select count(*) from finedge_raw), (select count(*) from pg_database)")" "$before"
  ok "REAL: nothing is left behind" "$(docker ps -aq --filter label=finlit.restore-test=1 | wc -l | tr -d ' ')" "0"
fi
[ "$fail" = 0 ] || { echo "--- log"; tail -n 60 "$T/log"; }
exit $fail
