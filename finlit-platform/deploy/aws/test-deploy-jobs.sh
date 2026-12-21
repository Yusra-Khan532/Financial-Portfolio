#!/usr/bin/env bash
# Tests `deploy.sh jobs` (moving the jobs container to new code) with a fake `docker` and a real git checkout (no docker, no network).
# Run:  bash deploy/aws/test-deploy-jobs.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export FINLIT_HOME="$T/home" REPO_SUBDIR=fp ENV_FILE="$T/env"
SRC="$FINLIT_HOME/src"; P="$SRC/fp"
mkdir -p "$P/deploy/aws" "$P/backend/finlit" "$P/backend/finlit_technicals" "$P/frontend" "$FINLIT_HOME/state" "$T/bin"
: > "$ENV_FILE"; cp "$HERE/docker-compose.aws.yml" "$P/deploy/aws/"
echo one > "$P/backend/finlit/worker.py"; echo t > "$P/backend/finlit_technicals/x.py"; echo r > "$P/backend/requirements.txt"
echo d > "$P/Dockerfile"; echo s > "$P/deploy/scheduler.sh"; echo j > "$P/deploy/jobs.sh"; echo w > "$P/frontend/page.tsx"
git -C "$SRC" init -q; git -C "$SRC" add -A; git -C "$SRC" -c user.name=t -c user.email=t@t commit -q -m one
change() { echo "$2" > "$P/$1"; git -C "$SRC" add -A; git -C "$SRC" -c user.name=t -c user.email=t@t commit -q -m "$2"; }

# A fake docker: `compose ps -q --status running jobs` prints an id when $T/running exists; `compose exec ... deploy-gate check|release` answers from
# $T/gate_answer; every other compose call is recorded in $T/calls.
cat > "$T/bin/docker" <<FAKE
#!/usr/bin/env bash
args="\$*"
case "\$args" in
  *" ps -q --status running jobs"*) [ -e "$T/running" ] && echo abc123; exit 0 ;;
  *"deploy-gate check"*) echo "gate check" >> "$T/calls"; echo "\$args" > "$T/gate_args"; cat "$T/gate_answer"; exit 0 ;;
  *"deploy-gate release"*) echo "gate release" >> "$T/calls"; exit 0 ;;
  "inspect -f {{.State.StartedAt}} abc123") cat "$T/started" 2>/dev/null; exit 0 ;;
  *" up "*) echo "up \${args##* up }" >> "$T/calls"; touch "$T/running"; exit 0 ;;
esac
exit 0
FAKE
chmod +x "$T/bin/docker"; export PATH="$T/bin:$PATH"
D="$HERE/deploy.sh"
fail=0; ok() { if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (wanted '$2', got '$3')"; fail=1; fi; }
calls() { tr '\n' '|' < "$T/calls" | sed 's/|$//'; }
reset() { : > "$T/calls"; }
code() { cat "$FINLIT_HOME/state/jobs_code" 2>/dev/null; }
pending() { cat "$FINLIT_HOME/state/jobs_pending" 2>/dev/null || echo none; }
echo "go: no long job is running" > "$T/gate_answer"

# 1. no jobs container yet (the first deploy of the new layout): it is started at once, the gate is not asked
reset; bash "$D" jobs >/dev/null 2>&1
ok "no jobs container: started at once" "up -d --no-deps --no-build --force-recreate jobs|gate release" "$(calls)"
first="$(code)"; ok "its job code is recorded" "16" "${#first}"
# 2. the same job code: left alone (a website-only merge never restarts a job)
reset; bash "$D" jobs >/dev/null 2>&1;             ok "same job code: the container is left alone" "" "$(calls)"
change frontend/page.tsx two; reset; bash "$D" jobs >/dev/null 2>&1
ok "a website-only change: left alone, no gate asked" "" "$(calls)"
ok "...and the job code is unchanged" "$first" "$(code)"
# 3. the job code changed while a long job runs: it waits, nothing restarted, the move is pending
change backend/finlit/worker.py three
echo "wait: waiting for ingest to finish (held 3 of 150 min; no new long job starts meanwhile)" > "$T/gate_answer"
reset; bash "$D" jobs >/dev/null 2>&1
ok "job code changed while a long job runs: only the gate is asked" "gate check" "$(calls)"
ok "...the container keeps its old code" "$first" "$(code)"
[ "$(pending)" != none ]; ok "...and the move is pending" "0" "$?"
# 3b. the batching clock (11 Dec 2026): the first pending moment is kept and passed to the gate at every check, so an expired Redis flag never restarts it
since="$(cat "$FINLIT_HOME/state/jobs_pending_since" 2>/dev/null)"
[ -n "$since" ]; ok "...the moment the move was first pending is kept" "0" "$?"
case "$(cat "$T/gate_args")" in *"--since $since"*) r=0 ;; *) r=1 ;; esac; ok "...and passed to the gate" "0" "$r"
change backend/finlit/worker.py three-b; reset; bash "$D" jobs >/dev/null 2>&1
ok "a later merge joins the same pending move (the clock is not restarted)" "$since" "$(cat "$FINLIT_HOME/state/jobs_pending_since" 2>/dev/null)"
# 4. the long job is done: moved, the hold released, nothing pending
echo "go: no long job is running" > "$T/gate_answer"
reset; bash "$D" jobs >/dev/null 2>&1
ok "the long job is done: moved and the hold released" "gate check|up -d --no-deps --no-build --force-recreate jobs|gate release" "$(calls)"
[ "$(code)" != "$first" ]; ok "...the new job code is recorded" "0" "$?"
ok "...and nothing is pending" "none" "$(pending)"
[ ! -e "$FINLIT_HOME/state/jobs_pending_since" ]; ok "...and the batching clock is cleared" "0" "$?"
# 5. each path that the jobs run counts as job code
for f in backend/finlit_technicals/x.py backend/requirements.txt Dockerfile deploy/scheduler.sh deploy/jobs.sh; do
  before="$(code)"; change "$f" "x$RANDOM"; reset; bash "$D" jobs >/dev/null 2>&1
  [ "$(code)" != "$before" ]; ok "a change in $f moves the jobs container" "0" "$?"
done
# 6. force moves at once, even while a long job runs, and a gate that cannot answer does not block
change backend/finlit/worker.py four
echo "wait: waiting for score to finish (held 1 of 150 min)" > "$T/gate_answer"
reset; bash "$D" jobs force >/dev/null 2>&1
ok "force: moved at once, the gate not asked" "up -d --no-deps --no-build --force-recreate jobs|gate release" "$(calls)"
# 6b. a gate that cannot answer (11 Dec 2026): the move waits and the gate is asked again; it goes on once the silence is older than the most a
#     held deploy waits (DEPLOY_HOLD_MAX_MIN), so a fix still ships; an answer in between clears the silence
change backend/finlit/worker.py five; echo "gibberish" > "$T/gate_answer"
before="$(code)"; reset; bash "$D" jobs >/dev/null 2>&1
ok "a gate that cannot answer: the move waits" "gate check" "$(calls)"
ok "...the container keeps its old code" "$before" "$(code)"
[ "$(pending)" != none ]; ok "...the move is pending" "0" "$?"
[ -s "$FINLIT_HOME/state/jobs_gate_silent_since" ]; ok "...and the first silence is recorded" "0" "$?"
reset; bash "$D" jobs >/dev/null 2>&1
ok "still silent a minute later: still waiting" "gate check" "$(calls)"
echo "wait: waiting for ingest to finish (held 2 of 150 min)" > "$T/gate_answer"
reset; bash "$D" jobs >/dev/null 2>&1
[ ! -e "$FINLIT_HOME/state/jobs_gate_silent_since" ]; ok "an answer clears the silence" "0" "$?"
echo "gibberish" > "$T/gate_answer"
reset; bash "$D" jobs >/dev/null 2>&1
echo $(( $(date +%s) - 151 * 60 )) > "$FINLIT_HOME/state/jobs_gate_silent_since"
reset; bash "$D" jobs >/dev/null 2>&1
ok "silent for longer than 150 minutes: the move goes on" "gate check|up -d --no-deps --no-build --force-recreate jobs|gate release" "$(calls)"
[ ! -e "$FINLIT_HOME/state/jobs_gate_silent_since" ]; ok "...and the silence is cleared" "0" "$?"
ok "...and nothing is pending" "none" "$(pending)"
# 7. the jobs container stopped (crashed, or stopped by hand) with the same code: started again
rm -f "$T/running"; reset; bash "$D" jobs >/dev/null 2>&1
ok "a stopped jobs container is started again" "up -d --no-deps --no-build --force-recreate jobs|gate release" "$(calls)"
# 9. the commit each move went to is kept, and a commit marked [jobs-urgent] since then tells the gate (21 Dec 2026, for #881: moves at most every
#    four hours unless urgent; deploy_gate.py decides)
echo "go: no long job is running" > "$T/gate_answer"
change backend/finlit/worker.py nine-a; reset; bash "$D" jobs >/dev/null 2>&1
ok "a move records the commit it went to" "$(git -C "$SRC" rev-parse HEAD)" "$(cat "$FINLIT_HOME/state/jobs_commit" 2>/dev/null)"
echo "wait: batching" > "$T/gate_answer"
change backend/finlit/worker.py nine-b; reset; bash "$D" jobs >/dev/null 2>&1
case "$(cat "$T/gate_args")" in *"--urgent"*) r=1 ;; *) r=0 ;; esac; ok "an ordinary commit: the gate is not told urgent" "0" "$r"
echo nine-c > "$P/backend/finlit/worker.py"; git -C "$SRC" add -A; git -C "$SRC" -c user.name=t -c user.email=t@t commit -q -m "a job fix [jobs-urgent]"
reset; bash "$D" jobs >/dev/null 2>&1
case "$(cat "$T/gate_args")" in *"--urgent"*) r=0 ;; *) r=1 ;; esac; ok "a commit marked [jobs-urgent] since the last move: the gate is told" "0" "$r"
rm -f "$FINLIT_HOME/state/jobs_commit"; reset; bash "$D" jobs >/dev/null 2>&1
case "$(cat "$T/gate_args")" in *"--urgent"*) r=1 ;; *) r=0 ;; esac; ok "no recorded last move and no start time known: never urgent (the safe side)" "0" "$r"
# 10. no recorded last move (the first move after the record began, 21 Dec 2026): the commits since the jobs container started are searched
date -u -d '-1 hour' +%Y-%m-%dT%H:%M:%S.123456789Z > "$T/started"
rm -f "$FINLIT_HOME/state/jobs_commit"; reset; bash "$D" jobs >/dev/null 2>&1
case "$(cat "$T/gate_args")" in *"--urgent"*) r=0 ;; *) r=1 ;; esac; ok "no recorded move: a [jobs-urgent] merged since the container started tells the gate" "0" "$r"
date -u -d '+1 hour' +%Y-%m-%dT%H:%M:%S.123456789Z > "$T/started"
rm -f "$FINLIT_HOME/state/jobs_commit"; reset; bash "$D" jobs >/dev/null 2>&1
case "$(cat "$T/gate_args")" in *"--urgent"*) r=1 ;; *) r=0 ;; esac; ok "no recorded move: a [jobs-urgent] from before the container started does not" "0" "$r"
exit $fail
