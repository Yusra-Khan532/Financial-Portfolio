#!/usr/bin/env bash
# Zero-downtime website deploys, tested for real (11 Dec 2026): the real deploy.sh, docker-compose.aws.yml and Caddyfile run on a real Docker engine
# with a small stand-in for the website (uvicorn, like the real one, with a start delay in place of the migrations; same /api/ping and /api/health;
# like the real one, a just-started process holds its event loop for a while with its warm-up and answers /api/ping?ready=1 with 503 until then).
# The database, Redis, backup and uptime-checker services are replaced by idle containers; nothing touches /opt/finlit or the machine's disk check.
# While deploy.sh deploys, deploys a broken build, rolls back and restarts, three probes ask through Caddy all the time (quick GETs, slow GETs that are
# in flight when a container stops, and POSTs); every one of them must succeed, and quickly (the slowest quick one under 2 s). A changed Caddyfile
# is switched on in the running Caddy with no failed request, apart from Caddy's own known switch-over gap (reload_gaps below, at most 3 empty replies).
# Each website container is marked as leaving before it stops (deploy.sh drain), so no request reaches a stopping process (#712, 13 Dec 2026).
#   Run:  bash deploy/aws/test-zero-downtime.sh          (needs Docker with the compose plugin, curl, git and python3 with pip; about 4 minutes)
#   Without Docker it says SKIP and exits 0, unless REQUIRE_DOCKER=1 (CI), where that is a failure.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if ! docker info >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  if [ "${REQUIRE_DOCKER:-0}" = 1 ]; then echo "FAIL  Docker with the compose plugin is needed"; exit 1; fi
  echo "SKIP  no usable Docker here"; exit 0
fi
T="$(mktemp -d)"; PROJECT=finlit                       # deploy.sh always uses the compose project "finlit"
PORT="${ZDT_PORT:-18080}"
BASE_IMAGE="${ZDT_BASE_IMAGE:-mirror.gcr.io/library/python:3.13-slim}"   # Google's copy of Docker Hub's image: no Docker Hub pull limit in CI
CADDY_IMAGE="${ZDT_CADDY_IMAGE:-mirror.gcr.io/library/caddy:2}"
export FINLIT_HOME="$T/home" REPO_SUBDIR=fp ENV_FILE="$T/env.aws" REPO_URL="file://$T/origin.git" REPO_BRANCH=main
export EXTRA_COMPOSE_FILE="$T/override.yml" FRONT_HTTP_PORT="$PORT" FINLIT_PULL_IMAGE=0
export HEALTH_WAIT_S=40 HEALTH_POLL_S=1 HANDOFF_SETTLE_S=8
D="$HERE/deploy.sh"
cleanup() {
  touch "$T/stop"; wait 2>/dev/null
  if [ "${ZDT_KEEP:-0}" != 1 ]; then
    docker compose -p "$PROJECT" -f "$T/work/fp/deploy/aws/docker-compose.aws.yml" -f "$EXTRA_COMPOSE_FILE" --env-file "$ENV_FILE" --profile handoff \
      down -v -t 2 >/dev/null 2>&1
    docker rmi -f finlit-app:current finlit-app:previous finlit-zdt-aux >/dev/null 2>&1
    rm -rf "$T"
  fi
}
trap cleanup EXIT
if docker ps -a --format '{{.Names}}' | grep -q "^$PROJECT-"; then echo "FAIL  containers of a compose project '$PROJECT' already exist on this machine: not touching them"; exit 1; fi
fail=0; ok() { if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (wanted '$2', got '$3')"; fail=1; fi; }

# --- the images: the stand-in website (built by deploy.sh from the repository below, as on the server) and an idle container for the other services
docker image inspect "$BASE_IMAGE" >/dev/null 2>&1 || docker pull -q "$BASE_IMAGE" >/dev/null || { echo "FAIL  cannot pull $BASE_IMAGE"; exit 1; }
docker image inspect caddy:2 >/dev/null 2>&1 || { docker pull -q "$CADDY_IMAGE" >/dev/null && docker tag "$CADDY_IMAGE" caddy:2; } || { echo "FAIL  cannot pull Caddy"; exit 1; }
printf 'FROM %s\n' "$BASE_IMAGE" | docker build -q -t finlit-zdt-aux - >/dev/null || { echo "FAIL  cannot build the idle image"; exit 1; }
mkdir -p "$T/wheels" "$T/bin" "$T/nse" "$T/sectors"; chmod 777 "$T/sectors"   # the stand-in database step notes there what it has done (below)
python3 -m pip download -q --only-binary=:all: --python-version 3.13 --platform manylinux2014_x86_64 --dest "$T/wheels" uvicorn==0.54.0 >/dev/null 2>&1 \
  || { echo "FAIL  cannot download uvicorn"; exit 1; }
printf '#!/bin/sh\nprintf "Use%%%%\\n 40%%%%\\n"\n' > "$T/bin/df"; chmod +x "$T/bin/df"   # the machine's real disk use never triggers deploy.sh's cleaning here
export PATH="$T/bin:$PATH"

# --- the repository the server deploys from: the real deploy files, the stand-in website in place of the real Dockerfile
W="$T/work"; mkdir -p "$W/fp/deploy/aws" "$W/fp/backend/finlit"
cp "$HERE/deploy.sh" "$HERE/docker-compose.aws.yml" "$HERE/Caddyfile" "$HERE/backup.sh" "$W/fp/deploy/aws/"
cp -r "$T/wheels" "$W/fp/wheels"; echo x > "$W/fp/backend/finlit/x.py"
# the stand-in database step: 5 s for a build it has not seen, at once for one that is done (Store.migrate keeps such a mark per build too)
mkdir -p "$W/fp/finlit"; : > "$W/fp/finlit/__init__.py"; : > "$W/fp/finlit/api.py"
cat > "$W/fp/finlit/worker.py" <<'PY'
import os, pathlib, time
mark = pathlib.Path("/data/sectors/step-" + os.environ.get("APP_VERSION", "unknown"))
if not mark.exists():
    time.sleep(5); mark.touch()
PY
cat > "$W/fp/fakeapp.py" <<'PY'
import asyncio, json, os, time
VERSION = os.environ.get("APP_VERSION", "unknown")
READY = {"v": False}
async def warm_up():
    # like the real website's start-up warm-up (finlit/ready.py): it holds the event loop, so every request this process gets meanwhile waits
    await asyncio.sleep(1)
    time.sleep(float(os.environ.get("ZDT_WARM_HOLD_S", "4")))
    READY["v"] = True
async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            m = await receive()
            if m["type"] == "lifespan.startup": app.warm = asyncio.ensure_future(warm_up()); await send({"type": "lifespan.startup.complete"})
            elif m["type"] == "lifespan.shutdown": await send({"type": "lifespan.shutdown.complete"}); return
    more = True
    while more:
        m = await receive(); more = m.get("more_body", False)
    if scope["path"] == "/api/slow":
        await asyncio.sleep(3)                      # a slow page: in flight when its container is told to stop
    status = 200
    if scope["path"] == "/api/ping" and b"ready=1" in scope.get("query_string", b"") \
            and (not (READY["v"] or os.path.exists("/tmp/finlit-alone")) or os.path.exists("/tmp/finlit-draining")):
        status = 503                                # still warming up, or marked as leaving by deploy.sh (finlit/ready.py)
    body = json.dumps({"ok": True, "version": VERSION}).encode()
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": body})
PY
cat > "$W/fp/Dockerfile" <<DOCKER
FROM $BASE_IMAGE
COPY wheels /wheels
RUN pip install -q --no-index --find-links /wheels uvicorn==0.54.0
WORKDIR /app
COPY fakeapp.py marker* ./
COPY finlit ./finlit
ARG GIT_COMMIT=unknown
ENV APP_VERSION=\$GIT_COMMIT
# the stand-in database step first, like start.sh; a build with the file "marker-broken" never starts listening (a broken release)
CMD ["sh", "-c", "python -m finlit.worker migrate; if [ -e marker-broken ]; then echo broken build; exec sleep infinity; fi; exec python -m uvicorn fakeapp:app --host 0.0.0.0 --port 8000 --no-access-log"]
DOCKER
echo one > "$W/fp/marker-release"
git init -q --bare "$T/origin.git"; git -C "$W" init -q -b main
commit() { git -C "$W" add -A; git -C "$W" -c user.name=t -c user.email=t@t commit -q -m "$1"; git -C "$W" push -q "$REPO_URL" main 2>/dev/null; git -C "$W" rev-parse --short=7 HEAD; }
v1="$(commit one)"

# --- the server's settings, and the test-only changes: Caddy on $PORT, idle stand-ins for the database, Redis, backup and the uptime checker
cat > "$ENV_FILE" <<ENV
FINEDGE_API_KEY=test-key
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=test-password-123
SECRET_KEY=$(printf 'k%.0s' $(seq 1 40))
CMS_JWT_SECRET=$(printf 'j%.0s' $(seq 1 40))
POSTGRES_PASSWORD=testpass
REDIS_PASSWORD=testpass
PUBLIC_SITE_URL=http://127.0.0.1:$PORT
ADMIN_REQUIRE_MFA=1
NSE_DATA_DIR=$T/nse
SECTORS_DATA_DIR=$T/sectors
ENV
# oom_score_adj 0: a Docker engine without that right (a rootless or nested one) refuses -300; the real server keeps it
idle='{image: finlit-zdt-aux, entrypoint: ["sleep", "infinity"], command: [], oom_score_adj: 0, healthcheck: {test: ["CMD", "true"], interval: 1s, start_period: 1s}}'
cat > "$EXTRA_COMPOSE_FILE" <<YML
services:
  caddy: {ports: !override ["127.0.0.1:$PORT:80"], oom_score_adj: 0}
  db: $idle
  redis: $idle
  backup: $idle
  gatus: $idle
YML

# --- probes through the front door: quick GETs, slow GETs (3 s, in flight while a container stops) and POSTs; one line each:
#     kind code seconds started-at curl-exit-code version
probe() {   # probe KIND METHOD PATH PAUSE
  local r x t0
  while [ ! -e "$T/stop" ]; do
    rm -f "$T/body.$1"; t0="$(date +%s.%N | cut -c1-14)"
    if [ "$2" = POST ]; then r="$(curl -s -m 30 -X POST -d '{"a":1}' -H 'content-type: application/json' -o "$T/body.$1" -w '%{http_code} %{time_total}' "http://127.0.0.1:$PORT$3")"
    else r="$(curl -s -m 30 -o "$T/body.$1" -w '%{http_code} %{time_total}' "http://127.0.0.1:$PORT$3")"; fi
    x=$?
    echo "$1 $r $t0 $x $(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$T/body.$1" 2>/dev/null)" >> "$T/probe"
    sleep "$4"
  done
}
probes_on()  { rm -f "$T/stop" "$T/probe"; probe get GET /api/health 0.1 & probe slow GET /api/slow 0.2 & probe post POST /api/health 0.3 & }
probes_off() { touch "$T/stop"; wait; }
failed()  { awk '$2 != 200' "$T/probe" | wc -l | tr -d ' '; }
slowest() { awk '$1 != "slow" && $3 > m {m = $3} END {printf "%.2f", m + 0}' "$T/probe"; }   # quick requests only
quick()   { awk -v s="$(slowest)" 'BEGIN {print (s < 2) ? "yes" : "no"}'; }   # no visitor met a warming-up process
seen()    { awk '$1 == "get" && $2 == 200 {print $6}' "$T/probe" | uniq | tr '\n' ' ' | sed 's/ $//'; }
# Caddy's own known gap when it switches to a new Caddyfile (13 Dec 2026, #712): a request that reaches the OLD configuration in the moment it shuts
# down is closed without an answer (curl: exit 52, "empty reply"), never a 5xx. Go's HTTP server drops a request it reads after its shutdown began
# (net/http conn.serve), and Caddy on Linux gives each configuration its own listening socket (SO_REUSEPORT); no Caddyfile setting avoids it.
# Measured with these probes: about 10 in 140 reloads, each within milliseconds of Caddy's log line "servers shutting down; grace period initiated".
# Only such a request is set apart, and only in the Caddyfile step: an empty reply within 1 s of that line, at most 3; every other failure counts.
reload_gaps() {   # reload_gaps SINCE -> the probe lines that are Caddy's switch-over gap (as above)
  local ts; ts="$(docker logs --since "$1" "$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" --filter label=com.docker.compose.service=caddy)" 2>&1 \
    | grep 'grace period initiated' | sed -n 's/.*"ts":\([0-9.]*\).*/\1/p' | tr '\n' ' ')"
  awk -v ts="$ts" 'BEGIN {n = split(ts, T, " ")} $2 == "000" && $5 == 52 {for (i = 1; i <= n; i++) if ($4 - T[i] < 1 && T[i] - $4 < 1) {print; break}}' "$T/probe"
}
count()   { wc -l < "$T/probe" | tr -d ' '; }
running() { docker ps --filter "label=com.docker.compose.project=$PROJECT" --format '{{.Label "com.docker.compose.service"}}' | grep -E '^app(-b)?$' | sort | tr '\n' ' ' | sed 's/ $//'; }
live()    { curl -s -m 5 "http://127.0.0.1:$PORT/api/health" | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p'; }
log() { echo "---- $*" >> "$T/deploy.log"; }

# 0. the Caddyfile is accepted by Caddy (the same check deploy.sh makes before it switches a new Caddyfile on)
out="$(docker run --rm -e SITE_ADDRESS=:80 -v "$HERE/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2 caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile 2>&1)"
ok "the Caddyfile passes caddy validate" "1" "$(printf '%s' "$out" | grep -c 'Valid configuration')"

# 1. a new server: the first deploy starts everything (no handover: nothing was serving)
log "deploy $v1 (first)"; bash "$D" deploy >> "$T/deploy.log" 2>&1; rc=$?
ok "first deploy succeeds" "0" "$rc"
ok "...the site answers with its version" "$v1" "$(live)"
ok "...only the app website container runs" "app" "$(running)"
jobs_id="$(docker ps -q --no-trunc --filter "label=com.docker.compose.project=$PROJECT" --filter label=com.docker.compose.service=jobs)"
ok "...and the jobs container was started" "yes" "$([ -n "$jobs_id" ] && echo yes || echo no)"

# 2. a new release: handed over while visitors keep asking
echo two > "$W/fp/marker-release"; v2="$(commit two)"
probes_on; sleep 2; log "deploy $v2"; bash "$D" deploy >> "$T/deploy.log" 2>&1; rc=$?; sleep 2; probes_off
ok "deploy of a new release succeeds" "0" "$rc"
ok "...not one request failed across the version change ($(count) requests)" "0" "$(failed)"
ok "...answers moved from the old version to the new one" "$v1 $v2" "$(seen)"
ok "...each new process reported ready only after its warm-up" "yes" "$(grep -q 'warmed up and ready (/api/ping?ready=1)' "$T/deploy.log" && echo yes || echo no)"
ok "...no quick request waited (slowest under 2 s; was $(slowest) s)" "yes" "$(quick)"
ok "...the slow requests in flight during the switch were answered" "0" "$(awk '$1 == "slow" && $2 != 200' "$T/probe" | wc -l | tr -d ' ')"
ok "...app-b was used and retired: only app runs" "app" "$(running)"
ok "...the log shows the three handover steps" "3" "$(grep -c 'Zero-downtime handover, step' "$T/deploy.log")"
ok "...app and then app-b were taken out of service before each stopped" "app app-b" "$(sed -n "/^---- deploy $v2/,\$p" "$T/deploy.log" | sed -n 's/.* \(app[-b]*\) is marked as leaving.*/\1/p' | tr '\n' ' ' | sed 's/ $//')"

# 3. a broken release (never answers): app is never touched, visitors never notice, the deploy says it failed
touch "$W/fp/marker-broken"; v3="$(commit three-broken)"
probes_on; log "deploy $v3 (broken)"; bash "$D" deploy >> "$T/deploy.log" 2>&1; rc=$?; probes_off
ok "a broken release: the deploy fails" "1" "$rc"
ok "...not one request failed meanwhile ($(count) requests)" "0" "$(failed)"
ok "...visitors stayed on the running version" "$v2" "$(seen)"
ok "...app-b was removed, app kept" "app" "$(running)"

# 4. auto-deploy then rolls back: the running app already runs the build rolled back to, so nothing restarts
probes_on; log "rollback after the broken release"; bash "$D" rollback >> "$T/deploy.log" 2>&1; rc=$?; probes_off
ok "rollback after a broken release succeeds" "0" "$rc"
ok "...without restarting the website (it already ran that build)" "1" "$(grep -c 'already runs this build with these settings' "$T/deploy.log")"
ok "...not one request failed" "0" "$(failed)"

# 5. a fixed release, then a rollback that really changes the version: also without a gap
rm -f "$W/fp/marker-broken"; v4="$(commit four)"
log "deploy $v4"; bash "$D" deploy >> "$T/deploy.log" 2>&1; rc=$?
ok "the fixed release deploys" "0:$v4" "$rc:$(live)"
probes_on; sleep 1; log "rollback to $v2"; bash "$D" rollback >> "$T/deploy.log" 2>&1; rc=$?; sleep 1; probes_off
ok "rollback to the previous release succeeds" "0" "$rc"
ok "...not one request failed across the version change ($(count) requests)" "0" "$(failed)"
ok "...answers moved back to the previous version" "$v4 $v2" "$(seen)"
ok "...no quick request waited (slowest under 2 s; was $(slowest) s)" "yes" "$(quick)"
ok "...only app runs afterwards" "app" "$(running)"

# 6. "deploy.sh restart app" (a changed .env.aws): a new container, the same version, no gap
before="$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" --filter label=com.docker.compose.service=app)"
probes_on; log "restart app"; bash "$D" restart app >> "$T/deploy.log" 2>&1; rc=$?; probes_off
after="$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" --filter label=com.docker.compose.service=app)"
ok "restart app succeeds with a new container" "0:yes" "$rc:$([ -n "$after" ] && [ "$after" != "$before" ] && echo yes || echo no)"
ok "...not one request failed ($(count) requests)" "0" "$(failed)"
ok "...no quick request waited (slowest under 2 s; was $(slowest) s)" "yes" "$(quick)"

# 7. a changed Caddyfile: handed to the running Caddy (its admin socket), no new container, no failed request but Caddy's own switch-over gap
caddy_id="$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" --filter label=com.docker.compose.service=caddy)"
sed -i 's/^\tencode zstd gzip$/\tencode zstd gzip\n\theader X-Zdt-Reload "yes"/' "$W/fp/deploy/aws/Caddyfile"; v5="$(commit five-caddyfile)"
since7="$(date +%s)"; probes_on; sleep 1; log "deploy $v5 (Caddyfile changed)"; bash "$D" deploy >> "$T/deploy.log" 2>&1; rc=$?; sleep 1; probes_off
gaps="$(reload_gaps "$since7" | wc -l | tr -d ' ')"
ok "a deploy with a changed Caddyfile succeeds" "0" "$rc"
ok "...the new Caddyfile is live" "yes" "$(curl -s -D - -o /dev/null -m 5 "http://127.0.0.1:$PORT/api/health" | grep -qi '^x-zdt-reload: yes' && echo yes || echo no)"
ok "...reloaded into the running Caddy, not a new container" "1:$caddy_id" "$(sed -n "/^---- deploy $v5/,\$p" "$T/deploy.log" | grep -c 'reloaded into the running Caddy, without a restart'):$(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" --filter label=com.docker.compose.service=caddy)"
ok "...not one request failed ($(count) requests; $gaps set apart as Caddy's switch-over gap)" "0" "$(( $(failed) - gaps ))"
ok "...Caddy's switch-over gap stayed small (at most 3 empty replies)" "yes" "$([ "$gaps" -le 3 ] && echo yes || echo no)"
[ "$gaps" = 0 ] || { echo "NOTE  Caddy's switch-over gap (empty replies at its 'grace period initiated' line):"; reload_gaps "$since7" | sed 's/^/        /'; }
ok "...no quick request waited (slowest under 2 s; was $(slowest) s)" "yes" "$(quick)"

# 7b. (2 Jan 2027, #720) too little RAM for app-b: app restarts in place. The database step has run ahead while app still served, the lone app takes
#     visitors as soon as it listens, and Caddy holds their requests for that time: a wait, not an error
printf 'MemAvailable: 307200 kB\nSwapFree: 1843200 kB\n' > "$T/meminfo"; echo six > "$W/fp/marker-release"; v6="$(commit six-in-place)"
probes_on; sleep 1; log "deploy $v6 (in place)"; MEMINFO="$T/meminfo" HANDOFF_WAIT_S=0 bash "$D" deploy >> "$T/deploy.log" 2>&1; rc=$?; sleep 2; probes_off
part="$(sed -n "/^---- deploy $v6/,\$p" "$T/deploy.log")"
ok "a deploy with too little RAM for a second container succeeds, in place" "0:$v6:1" "$rc:$(live):$(printf '%s' "$part" | grep -c 'restarting app in place')"
ok "...its database step ran ahead" "1" "$(printf '%s' "$part" | grep -c 'the database step is done after')"
ok "...and its container is gone" "0" "$(docker ps -aq --filter name=finlit-prepare | wc -l | tr -d ' ')"
ok "...no GET failed ($(count) requests; the longest wait was $(slowest) s)" "0" "$(awk '$1 != "post" && $2 != 200' "$T/probe" | wc -l | tr -d ' ')"

# 8. no deploy, rollback or restart above stopped the jobs container (no job code changed): the one the first deploy started still runs
ok "the jobs container was never stopped or replaced" "$jobs_id:true:0" "$(docker inspect -f '{{.Id}}:{{.State.Running}}:{{.RestartCount}}' "$jobs_id" 2>/dev/null)"
ok "...the rollbacks left it alone" "2" "$(grep -c 'left alone (a website rollback never stops a job)' "$T/deploy.log")"

if [ "$fail" != 0 ]; then
  echo "---- deploy.log"; cat "$T/deploy.log"
  echo "---- failed probe lines"; awk '$2 != 200' "$T/probe" 2>/dev/null | head -20
fi
exit $fail
