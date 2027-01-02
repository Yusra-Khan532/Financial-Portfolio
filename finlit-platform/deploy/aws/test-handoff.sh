#!/usr/bin/env bash
# Tests deploy.sh's handoff_app (zero-downtime website deploys) decision by decision, with a fake docker compose: no Docker, no network, a second.
# The functions are taken from deploy.sh as they are. The real thing, on a real Docker engine with Caddy and probes, is test-zero-downtime.sh.
#   Run:  bash deploy/aws/test-handoff.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail=0; ok() { if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (wanted '$2', got '$3')"; fail=1; fi; }

# The fake engine. State: $T/run-SVC (running), $T/img-SVC (its image), $T/hash-SVC (its settings), $T/ok-SVC (answers /api/ping and /api/health).
# Knobs: $T/new-answers-SVC (a container of SVC started now will answer), $T/want-hash (the settings the compose file asks for).
dc() {
  echo "dc $*" | sed -E 's/ -T / /; s/ python -c .*ready=1.*/ ready/; s/ python -c .*//' >> "$T/calls"
  case "$1" in
    ps) local svc="${*: -1}"; [ -e "$T/run-$svc" ] && echo "id-$svc"; return 0 ;;
    exec) local svc="$3"; [ -e "$T/ok-$svc" ] || return 1          # $T/warming-SVC: answers, but /api/ping?ready=1 says "not yet"
          case "$*" in *ready=1*) [ ! -e "$T/warming-$svc" ] || { rm -f "$T/warming-$svc"; return 1; } ;; esac ;;
    config) echo "app $(cat "$T/want-hash")" ;;
    up) local svc="${*: -1}"
        touch "$T/run-$svc"; cp "$T/current" "$T/img-$svc"; cp "$T/want-hash" "$T/hash-$svc"; rm -f "$T/ok-$svc"
        [ -e "$T/new-answers-$svc" ] && touch "$T/ok-$svc"; return 0 ;;
    stop|rm) local svc="${*: -1}"; rm -f "$T/run-$svc" "$T/ok-$svc"; return 0 ;;
    logs) return 0 ;;
  esac
}
dcb() { shift 0; dc "$@"; }
docker() {   # docker inspect -f FORMAT id-SVC
  local svc="${*: -1}"; svc="${svc#id-}"
  case "$*" in *config-hash*) cat "$T/hash-$svc" 2>/dev/null ;; *) cat "$T/img-$svc" 2>/dev/null ;; esac
}
image_id() { cat "$T/current"; }
envval() { sed -n "s/^$1=//p" "$T/env" 2>/dev/null | tail -n 1; }   # the env file (.env.aws)
say() { echo "say $*" >> "$T/calls"; }; info() { echo "info $*" >> "$T/calls"; }
sleep() { :; }
IMAGE=finlit-app HEALTH_WAIT_S=0 HEALTH_POLL_S=0 STATE="$T/state" PROJ="$T/proj" ENV_FILE="$T/env"
# prepare_db runs `timeout N docker compose ... run ...`, which no shell function can answer: a small `docker` on the PATH notes it. $T/prepare-rc: how it ends.
mkdir -p "$T/bin"; printf '#!/bin/sh\ncase "$*" in *" run --rm "*) echo "prepare $*" >> "%s/calls"; exit "$(cat "%s/prepare-rc" 2>/dev/null || echo 0)" ;; esac\n' "$T" "$T" > "$T/bin/docker"
chmod +x "$T/bin/docker"; PATH="$T/bin:$PATH"
eval "$(sed -n '/^ping_in()/,/^ready_in()/p; /^wait_app() {/,/^}/p; /^HANDOFF_SETTLE_S=/,/^caddy_valid()/p' "$HERE/deploy.sh" | grep -v '^caddy_valid()')"
type handoff_app >/dev/null 2>&1 || { echo "FAIL  handoff_app not found in deploy.sh"; exit 1; }

# set-up: app runs build OLD with settings H1 and answers; nothing else runs
start() {
  rm -f "$T"/run-* "$T"/img-* "$T"/hash-* "$T"/ok-* "$T"/new-answers-* "$T/calls" "$T/prepare-rc"
  echo OLD > "$T/current"; echo H1 > "$T/want-hash"
  touch "$T/run-app" "$T/ok-app"; echo OLD > "$T/img-app"; echo H1 > "$T/hash-app"
  mkdir -p "$STATE"; echo "id-app H1" > "$STATE/app_settings"        # deploy.sh started this app with settings H1
  touch "$T/new-answers-app" "$T/new-answers-app-b"
  printf 'MemAvailable: 900000 kB\nSwapFree: 1000000 kB\n' > "$T/meminfo"; export MEMINFO="$T/meminfo"
}
ups() { grep -E '^dc (up|stop|rm) ' "$T/calls" 2>/dev/null | sed -E 's/^dc //; s/ -d//; s/ --no-deps//; s/ --no-build//; s/ --force-recreate//; s/ -t 30//; s/ -s?f / /' | tr '\n' ';' | sed 's/;$//'; }
running() { ls "$T" | sed -n 's/^run-//p' | sort | tr '\n' ' ' | sed 's/ $//'; }

# 1. the same build and settings: nothing is restarted (a rollback right after a failed deploy lands here)
start; handoff_app; rc=$?
ok "same build, same settings: nothing restarted" "0:" "$rc:$(ups)"
# 2. a new build: app-b first, then app, then app-b retired
start; echo NEW > "$T/current"; handoff_app; rc=$?
ok "a new build: app-b starts, app is replaced, app-b goes" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...app runs the new build, alone" "NEW:app" "$(cat "$T/img-app"):$(running)"
ok "...app-b answered before app was touched" "yes" "$(awk '/^dc exec app-b( ready)?$/ {b=NR} /^dc up .* app$/ {a=NR} END {print (b && a && b < a) ? "yes" : "no"}' "$T/calls")"
ok "...app was marked as leaving after app-b answered and before it was replaced; app-b before it was stopped (#712)" "yes" \
  "$(awk '/^dc exec app-b ready$/ {r=NR} /^dc exec app sh -c : > \/tmp\/finlit-draining$/ {d=NR} /^dc up .* app$/ {a=NR}
          /^dc exec app-b sh -c : > \/tmp\/finlit-draining$/ {e=NR} /^dc stop .* app-b$/ {s=NR}
          END {print (r && d && a && e && s && r < d && d < a && a < e && e < s) ? "yes" : "no"}' "$T/calls")"
# 3. the same build, changed settings (an edited .env.aws or compose file): handed over too
start; echo H2 > "$T/want-hash"; handoff_app; rc=$?
ok "changed settings: handed over" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...and the new settings are recorded with the container" "id-app H2" "$(cat "$STATE/app_settings")"
start; rm -f "$STATE/app_settings"; handoff_app; rc=$?
ok "no settings recorded (an app started some other way): one handover" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
: > "$T/calls"; handoff_app; rc=$?
ok "...after which the same build and settings restart nothing" "0:" "$rc:$(ups)"
# 4. force (deploy.sh restart app): handed over although nothing changed
start; handoff_app force; rc=$?
ok "force: handed over" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
# 5. a broken build (app-b never answers): app is never touched, app-b removed, failure reported
start; echo NEW > "$T/current"; rm -f "$T/new-answers-app-b"; handoff_app; rc=$?
ok "a build that does not answer: app untouched, app-b removed, failure" "1:up app-b;rm app-b" "$rc:$(ups)"
ok "...app still runs the old build" "OLD:app" "$(cat "$T/img-app"):$(running)"
ok "...and app was never marked as leaving" "0" "$(grep -c '^dc exec app sh -c .*finlit-draining' "$T/calls")"
# 6. app-b answers but the new app does not: app-b is KEPT, serving visitors on the new build
start; echo NEW > "$T/current"; rm -f "$T/new-answers-app"; handoff_app; rc=$?
ok "the new app does not answer: failure, app-b kept serving" "1:up app-b;up app" "$rc:$(ups)"
ok "...both containers are still there" "app app-b" "$(running)"
# 7. ...and the rollback that follows (app runs but does not answer): app is started again on the old build while app-b serves, and only then app-b
#    goes; app-b is never restarted on the old build first, which would leave nothing serving
echo OLD > "$T/current"; touch "$T/new-answers-app"; : > "$T/calls"; handoff_app; rc=$?
ok "a rollback with app not answering and app-b serving: app restarts, then app-b goes" "0:up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...app runs the old build, alone" "OLD:app" "$(cat "$T/img-app"):$(running)"
# 8. a handover cut off half way (app-b on the new build answers, app still old): app-b is reused, not restarted
start; echo NEW > "$T/current"; touch "$T/run-app-b" "$T/ok-app-b"; echo NEW > "$T/img-app-b"; handoff_app; rc=$?
ok "a cut-off handover: the running app-b is reused" "0:up app;stop app-b;rm app-b" "$rc:$(ups)"
# 9. too little memory and swap free: the old in-place restart, said in the log
start; echo NEW > "$T/current"; printf 'MemAvailable: 200000 kB\nSwapFree: 100000 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "little memory free: app restarted in place, no app-b" "0:up app" "$rc:$(ups)"
ok "...nothing marked as leaving (no other website to send visitors to)" "0" "$(grep -c 'finlit-draining' "$T/calls")"
ok "...and the log says why, with the figures" "1" "$(grep -c 'only 292 MB of memory and swap are free, under the 900 MB a second website container needs (its 600 MB ceiling + 300 MB)' "$T/calls")"
# 9b. the guard needs app-b's WHOLE ceiling plus the reserve (900 MB by default since 24 Dec 2026: 600m + 300), read live from /proc/meminfo:
#     800 MB free (enough for the old 500m default) is not enough
start; echo NEW > "$T/current"; printf 'MemAvailable: 500000 kB\nSwapFree: 319200 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "800 MB free (under 600 MB ceiling + 300 MB): in place, never a second container" "0:up app:1" "$rc:$(ups):$(grep -c 'under the 900 MB a second website container needs (its 600 MB ceiling' "$T/calls")"
start; echo NEW > "$T/current"; printf 'MemAvailable: 500000 kB\nSwapFree: 421600 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "900 MB free: the handover runs" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
# 9d. (18 Dec 2026) swap is not room to run in: 200 MB of RAM free with 1.8 GB of swap free passes memory + swap, but app-b would run from swap
start; echo NEW > "$T/current"; printf 'MemAvailable: 204800 kB\nSwapFree: 1843200 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "200 MB of RAM free, lots of swap: app restarted in place, no app-b" "0:up app" "$rc:$(ups)"
ok "...and the log says why, with the figures" "1" "$(grep -c 'only 200 MB of RAM is free, under the 400 MB a second website container needs to run outside swap' "$T/calls")"
start; echo NEW > "$T/current"; printf 'MemAvailable: 409600 kB\nSwapFree: 1843200 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "400 MB of RAM free: the handover runs" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
# 9f. (24 Dec 2026, #720) a deploy waits for the room instead of restarting app in place at once. sleep plays the clock: after $1 readings the server has
#     $2 kB of RAM, and from reading $3 on it has $4 kB (when given). The polls are 5 s apart.
clock() { local n=0; eval "sleep() { n_=\$((\${n_:-0} + 1)); [ \$n_ -lt $1 ] || printf 'MemAvailable: $2 kB\\nSwapFree: 1843200 kB\\n' > \"\$T/meminfo\"; [ -z '${3:-}' ] || [ \$n_ -lt ${3:-0} ] || printf 'MemAvailable: ${4:-0} kB\\nSwapFree: 1843200 kB\\n' > \"\$T/meminfo\"; }"; n_=0; }
little() { echo NEW > "$T/current"; printf 'MemAvailable: 398336 kB\nSwapFree: 1843200 kB\n' > "$T/meminfo"; }   # 389 MB, as on 23 Dec 19:12 UTC
start; little; clock 10 460800; HANDOFF_WAIT_ROOM=1 handoff_app; rc=$?
ok "a deploy with 389 MB of RAM waits, and hands over once 450 MB are free" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...the log says what was short and how long it took" "1:1" "$(grep -c 'only 389 MB of RAM is free.*waiting for room, at most 15 minutes' "$T/calls"):$(grep -c 'there is room for a second website container after 60 s' "$T/calls")"
ok "...and nothing was restarted in place" "0" "$(grep -c 'restarting app in place' "$T/calls")"
start; little; clock 10 460800 12 307200; HANDOFF_WAIT_ROOM=1 HANDOFF_WAIT_S=120 handoff_app; rc=$?
ok "two good readings and then too little again: not enough, in place after the wait" "0:up app:1" "$rc:$(ups):$(grep -c 'only 300 MB of RAM is free.*HANDOFF_RAM_MB):$' "$T/calls")"
start; little; clock 9999 0; HANDOFF_WAIT_ROOM=1 handoff_app; rc=$?
ok "never any room: in place, as before, after 180 readings (15 minutes)" "0:up app:180" "$rc:$(ups):$n_"
start; little; clock 9999 0; HANDOFF_WAIT_ROOM=1 HANDOFF_WAIT_S=0 handoff_app; rc=$?
ok "HANDOFF_WAIT_S=0: no wait, in place at once" "0:up app:0" "$rc:$(ups):$n_"
start; little; clock 9999 0; handoff_app; rc=$?
ok "a rollback (no HANDOFF_WAIT_ROOM) never waits" "0:up app:0" "$rc:$(ups):$n_"
start; little; clock 9999 0; rm -f "$T/ok-app"; HANDOFF_WAIT_ROOM=1 handoff_app; rc=$?
ok "app does not answer any more: the wait ends after three questions in a row" "0:up app:18" "$rc:$(ups):$n_"
start; little; clock 9999 0; touch "$T/run-app-b" "$T/ok-app-b"; echo OLD > "$T/img-app-b"; HANDOFF_WAIT_ROOM=1 handoff_app; rc=$?
ok "a leftover app-b holds the room itself: no wait, app in place, then app-b goes" "0:up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...not one reading waited for" "0" "$(grep -c 'waiting for room' "$T/calls")"
sleep() { :; }
for v in 300:300 junk:900 '':900 0:0; do echo "HANDOFF_WAIT_S=${v%%:*}" > "$T/env"; ok "HANDOFF_WAIT_S=${v%%:*} reads as ${v##*:} s" "${v##*:}" "$(handoff_wait_s)"; done
rm -f "$T/env"
ok "cmd_deploy is the caller that waits; rollback and restart are not" "1:0:0" "$(for f in cmd_deploy cmd_rollback cmd_restart; do sed -n "/^$f() {/,/^}/p" "$HERE/deploy.sh" | grep -c '^ *local HANDOFF_WAIT_ROOM=1'; done | tr '\n' ':' | sed 's/:$//')"
# 9e. an app-b left running by a handover cut off at step 2, then a deploy with little RAM: app restarts in place and the leftover app-b goes too
start; echo NEW > "$T/current"; touch "$T/run-app-b" "$T/ok-app-b"; echo OLD > "$T/img-app-b"; printf 'MemAvailable: 204800 kB\nSwapFree: 1843200 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "little RAM with a leftover app-b: app restarted in place, then app-b retired" "0:up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...app runs the new build, alone" "NEW:app" "$(cat "$T/img-app"):$(running)"
echo "HANDOFF_RAM_MB=600" > "$T/env"
start; echo NEW > "$T/current"; printf 'MemAvailable: 512000 kB\nSwapFree: 1843200 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "HANDOFF_RAM_MB=600 in the env file: 500 MB of RAM is not enough" "0:up app" "$rc:$(ups)"
for v in 600:600 junk:400 '':400; do echo "HANDOFF_RAM_MB=${v%%:*}" > "$T/env"; ok "HANDOFF_RAM_MB=${v%%:*} reads as ${v##*:} MB" "${v##*:}" "$(handoff_ram_mb)"; done
rm -f "$T/env"
# 9c. a larger APP_MEM_LIMIT in .env.aws raises what is needed (1g -> 1024 + 300)
echo "APP_MEM_LIMIT=1g" > "$T/env"
start; echo NEW > "$T/current"; printf 'MemAvailable: 900000 kB\nSwapFree: 300000 kB\n' > "$T/meminfo"; handoff_app; rc=$?
ok "APP_MEM_LIMIT=1g: 1171 MB free is under 1324 MB, in place" "0:up app:1" "$rc:$(ups):$(grep -c 'under the 1324 MB' "$T/calls")"
for v in 600M:600 500m:500 524288000:500 junk:600 '':600; do echo "APP_MEM_LIMIT=${v%%:*}" > "$T/env"; ok "APP_MEM_LIMIT=${v%%:*} reads as ${v##*:} MB" "${v##*:}" "$(app_limit_mb)"; done
rm -f "$T/env"
# 10. app not running at all (a new server): started directly, no app-b
start; echo NEW > "$T/current"; rm -f "$T/run-app" "$T/ok-app"; handoff_app; rc=$?
ok "app not running: started directly" "0:up app" "$(echo "$rc:$(ups)")"

# 11. readiness (round 2): each website container is waited for until /api/ping?ready=1 answers, after /api/health; a warming one is asked again
start; echo NEW > "$T/current"; touch "$T/warming-app-b"; handoff_app; rc=$?
ok "a warming app-b is asked again until ready, then the handover goes on" "0:up app-b;up app;stop app-b;rm app-b" "$rc:$(ups)"
ok "...ready is asked after health, before app is touched" "yes" "$(awk '/exec app-b .*ready/ {r=NR} /^dc up .* app$/ {a=NR} END {print (r && a && r < a) ? "yes" : "no"}' "$T/calls")"
ok "...and the log says each container is warmed up and ready" "2" "$(grep -c 'warmed up and ready' "$T/calls")"

# 12. (2 Jan 2027, #720) the restart in place made shorter: the database step runs ahead while app still serves, and the lone app says ready at once
short() { echo NEW > "$T/current"; printf "MemAvailable: $1 kB\nSwapFree: 1843200 kB\n" > "$T/meminfo"; }
order() { awk '/^prepare .* app-b bash -c .*finlit.worker migrate/ {p=NR} /^dc up .* app$/ {u=NR} /^dc exec app sh -c : > \/tmp\/finlit-alone$/ {a=NR} END {print (p ? "p" : "-") (u ? "u" : "-") (a ? "a" : "-") ((!p || p < u) && (!a || u < a) ? " in order" : " WRONG ORDER")}' "$T/calls"; }
start; short 307200; handoff_app; rc=$?
ok "300 MB of RAM: the database step first, then app in place, then app marked as alone" "0:up app:pua in order" "$rc:$(ups):$(order)"
ok "...the step runs in a container of its own that is removed, with no other service started" "1" "$(grep -c '^prepare .*run --rm --no-deps -T --name finlit-prepare app-b' "$T/calls")"
start; short 307200; echo 1 > "$T/prepare-rc"; handoff_app; rc=$?
ok "a database step that fails ahead never stops the deploy: app does it itself" "0:up app:pua in order:1" "$rc:$(ups):$(order):$(grep -c 'could not be run ahead (code 1)' "$T/calls")"
start; short 184320; handoff_app; rc=$?
ok "180 MB of RAM (under 200): no step ahead, app in place as before" "0:up app:-ua in order:1" "$rc:$(ups):$(order):$(grep -c 'only 180 MB of RAM is free, under 200 MB' "$T/calls")"
start; short 614400; handoff_app; rc=$?
ok "room for app-b: nothing runs ahead and nobody is marked as alone" "0:up app-b;up app;stop app-b;rm app-b:-u- in order" "$rc:$(ups):$(order)"
start; short 307200; touch "$T/run-app-b" "$T/ok-app-b"; echo OLD > "$T/img-app-b"; handoff_app; rc=$?
ok "a leftover app-b still serves: app is not marked as alone" "0:pu- in order" "$rc:$(order)"
start; handoff_app; rc=$?
ok "nothing to restart: nothing runs ahead" "0:--- in order" "$rc:$(order)"
exit $fail
