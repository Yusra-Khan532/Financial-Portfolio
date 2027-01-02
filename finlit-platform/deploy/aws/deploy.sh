#!/usr/bin/env bash
# Deploy / update / roll back / inspect the FinLit stack on THIS server. Run it as the ubuntu user (after bootstrap.sh):
#   bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh              pull the latest code from the company repository, rebuild, restart, check health
#   bash .../deploy.sh rollback                                            go back to the previous build
#   bash .../deploy.sh jobs [force]                                        move the jobs container to the new code when the job code changed and no long job runs
#   bash .../deploy.sh status                                              which commit runs, container health, disk, memory
#   bash .../deploy.sh logs [service]                                      follow the logs (app, jobs, db, redis, caddy, backup); Ctrl+C to stop
#   bash .../deploy.sh restart [service]                                   restart one service or all (no rebuild); "restart app" hands over without a gap
#   bash .../deploy.sh backup                                              take a database backup now
#   bash .../deploy.sh restore FILE.dump                                   replace the database with a backup (asks first; file name as listed by "backups")
#   bash .../deploy.sh backups                                             list the backups
#   bash .../deploy.sh backup-newest                                       the name of the newest backup (auto-deploy.sh reads it)
#   bash .../deploy.sh region-copy [status]                                send the newest nightly backup to the bucket in another region (backup-region.sh)
#   bash .../deploy.sh restore-test [status|now]                           is the newest backup good? it is loaded into a scratch database (restore-test.sh)
#   bash .../deploy.sh offsite [status|fetch FILE]                         copy the backups to the other server and keep only the newest 2 here (backup-offsite.sh)
#   bash .../deploy.sh compose ARGS...                                     any docker compose command for this stack, e.g. compose ps
#
# Layout (FINLIT_HOME, default /opt/finlit):
#   $FINLIT_HOME/.env.aws        your settings and secrets (never inside the git clone, so a pull never touches it)
#   $FINLIT_HOME/src/            clone of the company repository (REPO_URL, branch REPO_BRANCH)
#   $FINLIT_HOME/src/$REPO_SUBDIR   the folder that holds the Dockerfile: the build context
#   $FINLIT_HOME/state/          small notes: which commit is running
# Private repository: export GIT_TOKEN=<a read-only deploy token> before running (it is handed to git through a throw-away helper,
# never printed, never written to disk or to the repository settings). The default repository is public and needs nothing.
set -Eeuo pipefail

FINLIT_HOME="${FINLIT_HOME:-/opt/finlit}"
REPO_URL="${REPO_URL:-https://github.com/Yusra-Khan532/Financial-Portfolio.git}"
REPO_BRANCH="${REPO_BRANCH:-main}"
REPO_SUBDIR="${REPO_SUBDIR:-finlit-platform}"
SRC="$FINLIT_HOME/src"
PROJ="$SRC/$REPO_SUBDIR"
export ENV_FILE="${ENV_FILE:-$FINLIT_HOME/.env.aws}"
STATE="$FINLIT_HOME/state"
IMAGE=finlit-app
ASKPASS=""
trap '[ -z "$ASKPASS" ] || rm -f "$ASKPASS"' EXIT
HEALTH_WAIT_S="${HEALTH_WAIT_S:-600}"

say()  { printf '\n==> %s\n' "$*"; }
info() { printf '    %s\n' "$*"; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

# Everything runs inside main(), and the file is only read to the end of the last line: the script replaces itself when git pulls a newer version.
# EXTRA_COMPOSE_FILE and FRONT_HTTP_PORT exist only so the kit can be tested on a machine whose ports 80/443 are taken; leave them unset on the server.
dc() {
  local files=(-f "$PROJ/deploy/aws/docker-compose.aws.yml")
  [ -z "${EXTRA_COMPOSE_FILE:-}" ] || files+=(-f "$EXTRA_COMPOSE_FILE")
  docker compose -p finlit "${files[@]}" --env-file "$ENV_FILE" "$@"
}

# The second website container of a zero-downtime deploy (`app-b`, docker-compose.aws.yml) has the compose profile "handoff", so a plain `up` never
# starts it. Every command that names it goes through dcb, which switches that profile on for the one command.
dcb() { dc --profile handoff "$@"; }

envval() {  # envval NAME -> the value in the env file (last assignment wins), surrounding quotes removed; the file is read, never executed
  local v
  v="$(grep -E "^[[:space:]]*$1=" "$ENV_FILE" | tail -n 1 | sed -E "s/^[[:space:]]*$1=//; s/[[:space:]]+$//")" || true
  v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  printf '%s' "$v"
}

need_docker() {
  command -v docker >/dev/null || die "docker is not installed: run deploy/aws/bootstrap.sh first."
  docker info >/dev/null 2>&1 || die "docker is not usable by this user. After bootstrap.sh you must log out and log in again (the 'docker' group), then retry."
  docker compose version >/dev/null 2>&1 || die "the docker compose plugin is missing: run bootstrap.sh again."
}

public_ip() {
  local tok ip=""
  tok="$(curl -fsS -m 2 -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' http://169.254.169.254/latest/api/token 2>/dev/null || true)"
  [ -n "$tok" ] && ip="$(curl -fsS -m 2 -H "X-aws-ec2-metadata-token: $tok" http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || true)"
  [ -n "$ip" ] || ip="$(curl -fsS -m 4 https://checkip.amazonaws.com 2>/dev/null | tr -d '[:space:]' || true)"
  printf '%s' "$ip"
}

domains() {  # DOMAIN may list several hosts for Caddy ("finlitventures.com, www.finlitventures.com, app.finlitventures.com"): one per line
  envval DOMAIN | tr ', ' '\n\n' | sed '/^$/d'
}

site_url() {
  local d; d="$(domains | head -n 1)"
  if [ -n "$d" ]; then printf 'https://%s' "$d"; else printf 'http://%s' "$(public_ip)"; fi
}

check_env() {
  [ -f "$ENV_FILE" ] || die "$ENV_FILE does not exist.
  Create it:  cp $PROJ/deploy/aws/.env.aws.example $ENV_FILE && chmod 600 $ENV_FILE && nano $ENV_FILE"
  chmod 600 "$ENV_FILE" 2>/dev/null || true
  if grep -nE '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*=.*CHANGE_ME' "$ENV_FILE" | sed -E 's/=.*/=.../' | sed 's/^/    still to fill in, line /' | grep .; then
    local ip; ip="$(public_ip)"
    die "$ENV_FILE still has CHANGE_ME values (listed above). Open it with: nano $ENV_FILE
  PUBLIC_SITE_URL for this server: http://${ip:-YOUR.ELASTIC.IP}   (or https://your-domain when DOMAIN is set)"
  fi
  local k
  for k in FINEDGE_API_KEY ADMIN_EMAIL ADMIN_PASSWORD SECRET_KEY CMS_JWT_SECRET POSTGRES_PASSWORD REDIS_PASSWORD PUBLIC_SITE_URL; do
    [ -n "$(envval "$k")" ] || die "$k is empty in $ENV_FILE"
  done
  local v
  v="$(envval SECRET_KEY)";      [ "${#v}" -ge 32 ] || die "SECRET_KEY must be at least 32 characters (openssl rand -base64 32)"
  v="$(envval CMS_JWT_SECRET)";  [ "${#v}" -ge 32 ] || die "CMS_JWT_SECRET must be at least 32 characters (openssl rand -base64 32)"
  v="$(envval ADMIN_PASSWORD)";  [ "${#v}" -ge 10 ] || die "ADMIN_PASSWORD must be at least 10 characters"
  envval POSTGRES_PASSWORD | grep -Eq '^[A-Za-z0-9_.~-]+$' || die "POSTGRES_PASSWORD may only contain letters, digits and _ . ~ - (use: openssl rand -hex 24)"
  envval REDIS_PASSWORD   | grep -Eq '^[A-Za-z0-9_.~-]+$' || die "REDIS_PASSWORD may only contain letters, digits and _ . ~ - (use: openssl rand -hex 24)"
  if grep -qE '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*=[^'"'"'"]*[$]' "$ENV_FILE"; then
    die "a value in $ENV_FILE contains a dollar sign (\$), which Docker would read as a variable. Remove it or generate a new value."
  fi
  case "$(envval ADMIN_REQUIRE_MFA)" in 1|true|yes|on) ;; *) info "NOTE: ADMIN_REQUIRE_MFA is not 1: administrators can sign in without the authenticator app." ;; esac
  case "$(envval ADMIN_STAY_SIGNED_IN)" in 0|false|no|off) ;; *) info "NOTE: administrators stay signed in until they sign out (task #914, testing period; ADMIN_STAY_SIGNED_IN=0 brings back 12 hours / 1 hour idle)." ;; esac
}

git_sync() {
  command -v git >/dev/null || die "git is not installed: run bootstrap.sh first."
  local env_git=(GIT_TERMINAL_PROMPT=0)
  if [ -n "${GIT_TOKEN:-}" ]; then
    export GIT_TOKEN; ASKPASS="$(mktemp)"; chmod 700 "$ASKPASS"; local askpass="$ASKPASS"
    printf '#!/bin/sh\ncase "$1" in\n  Username*) echo x-access-token ;;\n  *) printf "%%s\\n" "$GIT_TOKEN" ;;\nesac\n' > "$askpass"
    env_git+=(GIT_ASKPASS="$askpass")
  fi
  if [ -d "$SRC/.git" ]; then
    say "Fetching $REPO_BRANCH from $REPO_URL"
    env "${env_git[@]}" git -C "$SRC" remote set-url origin "$REPO_URL"
    env "${env_git[@]}" git -C "$SRC" fetch --depth 1 origin "$REPO_BRANCH" || die "git fetch failed (network, wrong branch, or a private repository without GIT_TOKEN)."
    git -C "$SRC" reset --hard FETCH_HEAD >/dev/null
  else
    [ ! -e "$SRC" ] || [ -z "$(ls -A "$SRC" 2>/dev/null)" ] || die "$SRC exists but is not a git clone. Move it away and run again."
    say "Cloning $REPO_URL ($REPO_BRANCH) into $SRC"
    mkdir -p "$SRC"
    env "${env_git[@]}" git clone --depth 1 --branch "$REPO_BRANCH" "$REPO_URL" "$SRC" || die "git clone failed (network, wrong branch, or a private repository without GIT_TOKEN)."
  fi
  # auto-deploy.sh deploys the branch's newest GREEN commit, which can be a little behind the branch's head (27 Nov 2026): DEPLOY_SHA names it exactly.
  if [ -n "${DEPLOY_SHA:-}" ] && [ "$(git -C "$SRC" rev-parse HEAD)" != "$DEPLOY_SHA" ]; then
    printf '%s' "$DEPLOY_SHA" | grep -Eq '^[0-9a-f]{40}$' || die "DEPLOY_SHA '$DEPLOY_SHA' is not a full commit id."
    say "Fetching commit $DEPLOY_SHA (the newest one with green checks)"
    env "${env_git[@]}" git -C "$SRC" fetch --depth 1 origin "$DEPLOY_SHA" || die "git fetch of commit $DEPLOY_SHA failed."
    git -C "$SRC" reset --hard "$DEPLOY_SHA" >/dev/null
  fi
  [ -f "$PROJ/Dockerfile" ] || die "$PROJ/Dockerfile not found. Is REPO_SUBDIR ('$REPO_SUBDIR') the folder that holds the Dockerfile?"
  [ -f "$PROJ/deploy/aws/docker-compose.aws.yml" ] || die "deploy/aws/docker-compose.aws.yml is missing in $PROJ: is the branch up to date?"
  info "code is at commit $(git -C "$SRC" rev-parse --short HEAD): $(git -C "$SRC" log -1 --format=%s | cut -c1-70)"
}

# ---------------------------------------------------------------- is a website container answering?
# ping_in SVC / health_in SVC: /api/ping (no database) and /api/health (database and cache) asked INSIDE that container, not through Caddy.
ping_in()   { dcb exec -T "$1" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/ping', timeout=3)" >/dev/null 2>&1 </dev/null; }
health_in() { dcb exec -T "$1" python -c "import json,sys,urllib.request; d=json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=8)); sys.exit(0 if d.get('ok') is True else 1)" >/dev/null 2>&1 </dev/null; }
# ready_in SVC: /api/ping?ready=1, 200 once that process has finished its start-up warm-up (finlit/ready.py: at most 60 s after its start), so it
# gets visitors only when warm. Caddy's health check asks the same address. An older build ignores the query and answers 200.
ready_in()  { dcb exec -T "$1" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/ping?ready=1', timeout=3)" >/dev/null 2>&1 </dev/null; }

wait_app() {  # wait_app SVC -> 0 when /api/ping and then /api/health answer inside that website container (app or app-b)
  local svc="$1" start now
  start="$(date +%s)"
  say "Waiting for $svc (/api/ping), up to $((HEALTH_WAIT_S / 60)) minutes; every start runs the database migrations first"
  until ping_in "$svc"; do
    now="$(date +%s)"
    if [ $((now - start)) -ge "$HEALTH_WAIT_S" ]; then
      echo "$svc did not answer in time. Last log lines:" >&2; dcb logs --tail 40 "$svc" >&2 || true
      return 1
    fi
    sleep "${HEALTH_POLL_S:-5}"
  done
  info "$svc: /api/ping answers"
  until health_in "$svc"; do
    now="$(date +%s)"
    if [ $((now - start)) -ge $((HEALTH_WAIT_S + 180)) ]; then
      echo "$svc: /api/health does not report ok. Last log lines:" >&2; dcb logs --tail 40 "$svc" >&2 || true
      return 1
    fi
    sleep "${HEALTH_POLL_S:-5}"
  done
  info "$svc: /api/health is ok"
  # Then warm (11 Dec 2026): the first handover lost no request, but a just-started process got visitors while its warm-up held its event loop
  # (14.5 s). Never a failure: the process reports ready by itself at most 60 s after its start; this only waits for it.
  local rstart; rstart="$(date +%s)"
  until ready_in "$svc"; do
    now="$(date +%s)"
    if [ $((now - rstart)) -ge "${READY_WAIT_S:-120}" ]; then info "$svc: not ready after ${READY_WAIT_S:-120} s; going on"; return 0; fi
    sleep "${HEALTH_POLL_S:-5}"
  done
  info "$svc: warmed up and ready (/api/ping?ready=1) after $(( $(date +%s) - rstart )) s"
}

front_door() {  # the same through the front door (Caddy), asked on this server (not through the internet or Cloudflare)
  local d code hosts; hosts="$(domains)"
  if [ -n "$hosts" ]; then
    for d in $hosts; do   # each host Caddy serves
      code="$(curl -ks -o /dev/null -w '%{http_code}' -m 10 --resolve "$d:443:127.0.0.1" "https://$d/api/ping" || true)"
      [ "$code" = 200 ] && info "https://$d answers" || info "https://$d does not answer yet (HTTP $code): the certificate can take a minute. Check: bash $0 logs caddy"
    done
  else
    code="$(curl -s -o /dev/null -w '%{http_code}' -m 10 http://127.0.0.1:${FRONT_HTTP_PORT:-80}/api/ping || true)"
    [ "$code" = 200 ] && info "the front door (Caddy, port ${FRONT_HTTP_PORT:-80}) answers" || { echo "Caddy does not answer on port ${FRONT_HTTP_PORT:-80} (HTTP $code)" >&2; return 1; }
  fi
  return 0
}

# Warm Cloudflare after a deploy (task #745). Every release renames the website's code files (/assets/*), so right after a deploy no Cloudflare location
# has them and the first visitors wait while each one is fetched from this server: measured live on 15 Dec 2026 with Cloudflare's copy empty, the
# company report showed its content after 20.4 s (160 files), against 2 to 4 s once warm. Here the server asks Cloudflare once for every file of the
# new build, a few at a time, in the background (the deploy does not wait for it): Cloudflare's location nearest the server keeps them, and with
# Cloudflare's Tiered Cache on (the owner's dashboard switch) every location fetches from that one instead of from here. Public website code only, the
# same for everyone; no cookie is sent. EDGE_WARM=off in the env file switches it off. Never fails a deploy.
EDGE_WARM_PARALLEL="${EDGE_WARM_PARALLEL:-4}"
edge_warm_list() {  # the new build's files to ask for, one /assets/NAME per line (code, styles, fonts; never a source map)
  dcb exec -T app sh -c 'ls -1 /app/web/assets' 2>/dev/null </dev/null | grep -E '^[A-Za-z0-9_][A-Za-z0-9_.-]*\.(js|css|woff2)$' | sed 's#^#/assets/#'
}
edge_warm() {
  [ "$(envval EDGE_WARM)" = off ] && { info "Cloudflare warm-up: off (EDGE_WARM=off)"; return 0; }
  local base list n
  base="$(site_url)"
  case "$base" in https://*) ;; *) info "Cloudflare warm-up: skipped (no domain: the site is not behind Cloudflare)"; return 0 ;; esac
  list="$(edge_warm_list)"
  n="$(printf '%s\n' "$list" | sed '/^$/d' | wc -l | tr -d ' ')"
  [ "$n" -gt 0 ] || { info "Cloudflare warm-up: no build files found in the website container; skipped"; return 0; }
  mkdir -p "$STATE"
  info "Cloudflare warm-up: asking for the new build's $n files in the background ($EDGE_WARM_PARALLEL at a time; log: $STATE/edge-warm.log)"
  ( printf '%s\n' "$list" | xargs -P "$EDGE_WARM_PARALLEL" -I{} curl -s --compressed -o /dev/null --max-time 30 \
      -w '%{http_code} %header{cf-cache-status} %{time_total} {}\n' "$base{}" > "$STATE/edge-warm.log" 2>&1 || true ) </dev/null >/dev/null 2>&1 9>&- &   # 9>&-: the warm-up never holds the deploy lock
  return 0
}

wait_healthy() {  # wait_healthy -> 0 when the website container `app` answers, and the front door too
  wait_app app && front_door
}

# ---------------------------------------------------------------- zero-downtime website deploys (11 Dec 2026)
# Before, a deploy replaced the one website container in place: for 14 s to 2 minutes nothing answered and Caddy held every request (measured on 11 Dec
# 2026: /api/ping took 14.1 s at 14:39 UTC, the moment the version changed), so the uptime checks of the home page and the company report went red at
# almost every deploy, several times a day. Now `app` is handed over:
#   1. `app-b` starts on the new build next to `app`, which keeps serving every visitor; a build that does not answer stops here: `app-b` is
#      removed and `app` was never touched, so a broken build costs visitors nothing.
#   2. `app` is replaced; while it restarts, Caddy sends every request to `app-b` (Caddyfile: lb_policy first, health checks).
#   3. once `app` answers on the new build and Caddy has seen it, `app-b` finishes what it is answering and is removed.
# At rest only `app` runs, so every command and page that names `app` works as before.
# Memory: the two websites overlap only during 1 to 3 (1 to 3 minutes). The server has 2 GB of RAM plus the swapfile bootstrap.sh makes (SWAP_GB, 2 GB
# by default; an existing swap is kept as it is, so the real size is read, never assumed). Before app-b starts, the server's MemAvailable + SwapFree
# (/proc/meminfo, now) must hold app-b's whole ceiling (APP_MEM_LIMIT, 600m) plus HANDOFF_RESERVE_MB (300): then the overlap cannot run the server out
# of memory, so the kernel never has to pick a victim outside app-b's own limit (Postgres, protected with oom_score_adj -300, least of all). With less
# free, the old in-place restart is used (visitors wait while app restarts) and the log says so with the figures.
HANDOFF_SETTLE_S="${HANDOFF_SETTLE_S:-8}"   # longer than Caddy's active check (every 2 s) and its passive window (5 s): Caddy has seen the change
# Draining (13 Dec 2026, #712). Stopping a website container that Caddy still sends requests to cost a POST now and then: measured on a local Docker
# engine with the real deploy.sh, Caddyfile and test, 3 POSTs in about 48 handovers were answered 503 within 1 to 3 ms, because a request that reaches
# the stopping process is retried by Caddy only when it is a GET. So before a website container is stopped it is told it is leaving (the file
# /tmp/finlit-draining inside it; finlit/ready.py), its /api/ping?ready=1 answers 503, and Caddy's health check (every 2 s, out after 3 failures:
# 6 s at most) takes it out of service; new requests go to the other website container, and the stop meets none. A build from before this change
# ignores the mark (its first handover drains nothing: the old behaviour); a mark left behind ends by itself after 5 minutes.
DRAIN_S="${DRAIN_S:-10}"
drain() {  # drain SVC -> SVC gets no new visitor requests: Caddy has taken it out of service
  if ! dcb exec -T "$1" sh -c ': > /tmp/finlit-draining' >/dev/null 2>&1 </dev/null; then
    info "$1 could not be marked as leaving; it is stopped all the same"; return 0
  fi
  info "$1 is marked as leaving: Caddy takes it out of service (${DRAIN_S} s) before it stops"
  sleep "$DRAIN_S"
}

svc_cid()   { dcb ps -q "$1" 2>/dev/null | head -n 1; }
svc_up()    { [ -n "$(dcb ps -q --status running "$1" 2>/dev/null)" ]; }
svc_image() { local c; c="$(svc_cid "$1")"; [ -n "$c" ] && docker inspect -f '{{.Image}}' "$c" 2>/dev/null; }
want_hash() { dc config --hash "$1" 2>/dev/null | awk '{print $2}'; }
# The settings `app` was started with: compose's hash of its service, as THIS compose computed it when deploy.sh started that container, kept with the
# container's id in $STATE/app_settings. (The hash compose writes on the container is not comparable: on the CI runner's compose it never equalled
# `config --hash`, so every check said "changed".) A container started some other way, or none recorded yet, reads as changed: one handover, no gap.
svc_hash()  { local c h; [ "$1" = app ] || return 0; read -r c h < "$STATE/app_settings" 2>/dev/null || return 0; [ "$c" = "$(svc_cid app)" ] && printf '%s' "$h"; }
record_settings() { mkdir -p "$STATE"; printf '%s %s\n' "$(svc_cid app)" "$(want_hash app)" > "$STATE/app_settings"; }

free_mb() {   # memory and swap the server has free now, in MB (empty when it cannot be read)
  [ -r "${MEMINFO:-/proc/meminfo}" ] || return 0
  awk '/^MemAvailable:/ {a=$2} /^SwapFree:/ {s=$2} END {if (a != "") print int((a + s) / 1024)}' "${MEMINFO:-/proc/meminfo}"
}

app_limit_mb() {  # the website container's memory ceiling in MB: APP_MEM_LIMIT from the env file (500m, 600M, 1g or bytes), default 600 (compose's default)
  local v n; v="$(envval APP_MEM_LIMIT 2>/dev/null | tr 'A-Z' 'a-z')"; v="${v%b}"; n="${v%[kmg]}"
  case "$n" in ''|*[!0-9]*) echo 600; return ;; esac
  case "$v" in *g) echo $((n * 1024)) ;; *m) echo "$n" ;; *k) echo $((n / 1024)) ;; *) echo $((n / 1048576)) ;; esac
}

handoff_need_mb() { echo $(( $(app_limit_mb) + ${HANDOFF_RESERVE_MB:-300} )); }   # app-b's whole ceiling plus a reserve

# 18 Dec 2026: swap is not room to run in. With 2 GB of swap, memory + swap passed the check above even with under 200 MB of RAM free (01:00 UTC,
# Prism's night run): app-b ran from swap, the disk was busy 99% of the time, the restarted app did not answer in time, both website containers stayed
# up (both builds answered by turns) and every job's database call timed out. So the RAM alone (MemAvailable) must also hold HANDOFF_RAM_MB
# (default 400, what a starting website container takes); with less, the in-place restart below is used, as for too little memory and swap.
ram_mb() {   # RAM the server has free now (MemAvailable), in MB (empty when it cannot be read)
  [ -r "${MEMINFO:-/proc/meminfo}" ] || return 0
  awk '/^MemAvailable:/ {print int($2 / 1024)}' "${MEMINFO:-/proc/meminfo}"
}
handoff_ram_mb() { local v; v="$(envval HANDOFF_RAM_MB 2>/dev/null)"; v="${HANDOFF_RAM_MB:-$v}"; case "$v" in ''|*[!0-9]*) echo 400 ;; *) echo "$v" ;; esac; }

# 24 Dec 2026 (#720): most deploys met too little RAM by a few MB and restarted app in place at once. The deploy log of 23 and 24 Dec: 358, 344, 377, 340
# and 389 MB, under the 400 needed; the last two cost visitors 5 minutes and 2 minutes without an answer. MemAvailable on this server swings between about
# 300 and 550 MB from minute to minute, so a deploy now asks again every HANDOFF_POLL_S seconds, for at most HANDOFF_WAIT_S (default 900; 0 = never
# waits, as before), while the running app keeps serving. It goes on when HANDOFF_STEADY readings in a row have the room (one reading can be a lucky
# peak). No room in that time: the in-place restart, as before. Only cmd_deploy waits: a rollback or a restart by hand is never held back.
room_short() {   # 0 when the server has too little room for app-b now; ROOM_WHY says what is short, with the figures
  local free need ram ram_need
  free="$(free_mb)"; need="$(handoff_need_mb)"; ram="$(ram_mb)"; ram_need="$(handoff_ram_mb)"
  if [ -n "$free" ] && [ "$free" -lt "$need" ]; then
    ROOM_WHY="only ${free} MB of memory and swap are free, under the ${need} MB a second website container needs (its $(app_limit_mb) MB ceiling + ${HANDOFF_RESERVE_MB:-300} MB)"; return 0
  fi
  if [ -n "$ram" ] && [ "$ram" -lt "$ram_need" ]; then
    ROOM_WHY="only ${ram} MB of RAM is free, under the ${ram_need} MB a second website container needs to run outside swap (HANDOFF_RAM_MB)"; return 0
  fi
  return 1
}
handoff_wait_s() { local v; v="$(envval HANDOFF_WAIT_S 2>/dev/null)"; v="${HANDOFF_WAIT_S:-$v}"; case "$v" in ''|*[!0-9]*) echo 900 ;; *) echo "$v" ;; esac; }
wait_room() {    # 0 once there is room for app-b; 1 when there was none in HANDOFF_WAIT_S seconds, or app stopped answering (then nothing is worth waiting for)
  local max poll waited=0 good=0 n=0 dead=0; max="$(handoff_wait_s)"; poll="${HANDOFF_POLL_S:-5}"
  [ "$max" -gt 0 ] || return 1
  info "${ROOM_WHY}: waiting for room, at most $((max / 60)) minutes; app keeps serving every visitor"
  while [ "$waited" -lt "$max" ]; do
    sleep "$poll"; waited=$((waited + poll))
    if room_short; then good=0; else good=$((good + 1)); fi
    if [ "$good" -ge "${HANDOFF_STEADY:-3}" ]; then info "there is room for a second website container after ${waited} s"; return 0; fi
    n=$((n + 1)); [ $((n % 6)) -eq 0 ] || continue            # app is asked at every sixth reading only: each question starts a small process inside it
    if ping_in app; then dead=0; else dead=$((dead + 1)); fi   # one missed answer is a slow moment, three in a row are a dead website
    [ "$dead" -lt 3 ] || { info "app stopped answering while the deploy waited for room"; return 1; }
  done
  room_short || true; info "no steady room for a second website container in $((max / 60)) minutes"
  return 1
}

retire_b() {  # app-b finishes the requests it is answering (stop_grace_period) and goes; only called once `app` answers
  [ -n "$(svc_cid app-b)" ] || return 0
  drain app-b
  info "stopping app-b: it finishes what it is answering first, then it is removed"
  dcb stop -t 30 app-b >/dev/null 2>&1 || true
  dcb rm -f app-b >/dev/null 2>&1 || true
}

# 2 Jan 2027 (#720): the restart in place made shorter. With too little RAM for app-b (MemAvailable was under 400 MB in all of 60 readings on the evening
# of 2 Jan 2027) app restarts in place and visitors wait for everything the new container does before Caddy may use it. Two parts of that wait are not needed:
#   prepare_db  the database migrations and the once-per-release data syncs (Store.migrate) run BEFORE app is touched, in a container of their own that
#               serves nobody and is removed at once; the new app then finds them done. It also reads the new build's Python files from the disk once.
#               Never with less than PREPARE_RAM_MB (200) of RAM free and never longer than PREPARE_MAX_S (240); if it cannot run or fails, app does the
#               same work at its start, as before. It is the first thing the kernel takes when memory runs out (oom_score_adj 1000), before any job.
#   alone       app is told that no other website serves, so it reports ready as soon as it answers, not after its warm-up (finlit/ready.py).
PREPARE_NAME=finlit-prepare
prepare_db() {
  local ram min max start rc=0
  ram="$(ram_mb)"; min="${PREPARE_RAM_MB:-200}"; max="${PREPARE_MAX_S:-240}"
  if [ -n "$ram" ] && [ "$ram" -lt "$min" ]; then
    info "only ${ram} MB of RAM is free, under ${min} MB: the database step is not run ahead, app does it at its start"; return 0
  fi
  info "the database step of the new build runs ahead, app still serves every visitor (at most $((max / 60)) minutes)"
  docker rm -f "$PREPARE_NAME" >/dev/null 2>&1 || true     # one left by a deploy that was cut off
  start="$(date +%s)"
  timeout "$max" docker compose -p finlit -f "$PROJ/deploy/aws/docker-compose.aws.yml" ${EXTRA_COMPOSE_FILE:+-f "$EXTRA_COMPOSE_FILE"} --env-file "$ENV_FILE" --profile handoff \
    run --rm --no-deps -T --name "$PREPARE_NAME" app-b bash -c 'echo 1000 > /proc/self/oom_score_adj 2>/dev/null; python -m finlit.worker migrate && python -c "import finlit.api"' >/dev/null 2>&1 </dev/null || rc=$?
  docker rm -f "$PREPARE_NAME" >/dev/null 2>&1 || true     # timeout ends the command above, not the container
  if [ "$rc" = 0 ]; then info "the database step is done after $(( $(date +%s) - start )) s"
  else info "the database step could not be run ahead (code $rc): app does it at its start"; fi
  return 0
}
mark_alone() { dcb exec -T app sh -c ': > /tmp/finlit-alone' >/dev/null 2>&1 </dev/null || info "app could not be marked as the only website: it answers visitors after its warm-up"; }

handoff_app() {  # handoff_app [force] -> `app` runs finlit-app:current with the current settings, and visitors never met a closed door on the way
  local want free need ROOM_WHY=""
  want="$(image_id "$IMAGE:current")"
  if ! svc_up app || { [ -n "$(svc_cid app-b)" ] && ! ping_in app; }; then
    # nothing to keep serving from `app` (a new server; it was stopped; or a handover failed at step 2 and app-b is the one serving): (re)start it.
    # A running app-b serves visitors meanwhile and goes only once app answers.
    say "Starting the website container (app)"
    dc up -d --no-deps --no-build --force-recreate app || return 1
    wait_app app || return 1
    record_settings
    sleep "$HANDOFF_SETTLE_S"; retire_b
    return 0
  fi
  local have_img have_hash wanted_hash
  have_img="$(svc_image app)"; have_hash="$(svc_hash app)"; wanted_hash="$(want_hash app)"
  if [ "${1:-}" != force ] && [ "$have_img" = "$want" ] && [ "$have_hash" = "$wanted_hash" ]; then
    info "the website container already runs this build with these settings: not restarted"
    if [ -n "$(svc_cid app-b)" ] && ping_in app; then sleep "$HANDOFF_SETTLE_S"; retire_b; fi
    return 0
  fi
  info "app runs build ${have_img:7:12} with settings ${have_hash:0:12}; wanted: build ${want:7:12} with settings ${wanted_hash:0:12}${1:+ ($1)}"
  # room for app-b? With too little, a deploy (HANDOFF_WAIT_ROOM=1) waits for it first; an app-b left by a cut-off handover holds that room itself
  if room_short && ! { [ "${HANDOFF_WAIT_ROOM:-0}" = 1 ] && [ -z "$(svc_cid app-b)" ] && wait_room; }; then
    info "WARNING: ${ROOM_WHY}:"
    info "         no app-b; restarting app in place, so visitors wait (Caddy holds their requests) until it answers"
    prepare_db
    dc up -d --no-deps --no-build --force-recreate app || return 1
    svc_up app-b || mark_alone
    wait_app app || return 1
    record_settings
    # an app-b left by an earlier handover cut off at step 2 (18 Dec 2026: it stayed up for hours next to app, on a server already short of RAM) goes
    # too, once app answers on this build
    if [ -n "$(svc_cid app-b)" ]; then sleep "$HANDOFF_SETTLE_S"; retire_b; fi
    return 0
  fi
  free="$(free_mb)"; need="$(handoff_need_mb)"
  say "Zero-downtime handover, step 1 of 3: app-b starts on the new build; app keeps serving every visitor${free:+ ($free MB of memory and swap free, $need MB needed)}"
  if svc_up app-b && [ "$(svc_image app-b)" = "$want" ] && ping_in app-b; then
    info "app-b already runs this build (a handover that was cut off): using it"
  else
    dcb up -d --no-deps --no-build --force-recreate app-b || { dcb rm -sf app-b >/dev/null 2>&1; return 1; }
  fi
  if ! wait_app app-b; then
    echo "The new build did not answer in app-b. app was NOT touched: visitors are still served by the running version." >&2
    dcb rm -sf app-b >/dev/null 2>&1 || true
    return 1
  fi
  sleep "$HANDOFF_SETTLE_S"   # Caddy's health check has seen app-b answer
  say "Zero-downtime handover, step 2 of 3: app is replaced; visitors are served by app-b meanwhile"
  drain app
  dc up -d --no-deps --no-build --force-recreate app || return 1
  if ! wait_app app; then
    echo "app did not answer on the new build; app-b keeps serving visitors on it. See: bash $0 logs app" >&2
    return 1                  # app-b is left running on purpose: the site stays up; a rollback or the next deploy hands over again
  fi
  record_settings
  sleep "$HANDOFF_SETTLE_S"   # Caddy sends visitors back to app
  say "Zero-downtime handover, step 3 of 3: app answers on the new build; app-b is retired"
  retire_b
}

# A changed Caddyfile. The new file is checked first with the same image and mounts: a file this Caddy cannot read is never switched on, so the
# running front door stays. Then it is handed to the RUNNING Caddy (caddy_reload: its admin socket, Caddyfile global options), which switches without
# closing its door and answers no 5xx. One known gap remains (measured 13 Dec 2026, #712): a request that reaches the old configuration in the very
# moment it shuts down is closed without an answer (about 10 in 140 reloads under heavy probes, each within milliseconds; browsers and Cloudflare see
# a dropped connection). It is Caddy's own: Go's HTTP server drops a request it reads after its shutdown began, and Caddy on Linux gives each
# configuration its own listening socket; no Caddyfile setting avoids it, so the Caddyfile is reloaded only when it changed. Only when that fails (a Caddy started from an older Caddyfile has no admin socket) is Caddy recreated:
# its door is closed while the new container starts, a few seconds (Cloudflare answers 521 meanwhile; grace_period 5s bounds the old one's stop).
caddy_valid() { dc run --rm --no-deps -T caddy caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile >/dev/null 2>&1 </dev/null; }
# The file is read here and given on stdin: the container's mount still shows the copy git replaced. Adapted inside the container, so {$SITE_ADDRESS}
# and the imports in /etc/caddy/extra are its own.
caddy_reload() {
  svc_up caddy || return 1
  dc exec -T caddy caddy reload --adapter caddyfile --config /dev/stdin --address unix//config/caddy-admin.sock < "$PROJ/deploy/aws/Caddyfile" >/dev/null 2>&1
}

image_id() { docker image inspect -f '{{.Id}}' "$1" 2>/dev/null || true; }
image_commit() { docker image inspect -f '{{index .Config.Labels "finlit.commit"}}' "$1" 2>/dev/null || true; }

disk_pct() { df --output=pcent / | tail -n 1 | tr -dc '0-9'; }

# Free what is safe to free (task: the "disk is almost full" alert kept coming back on days with many automatic deploys, because each build adds image layers and
# build cache and the old rule kept a whole day of cache). Never touches the running containers, the database volume, the backups volume or the two images a rollback needs.
#   - the build cache is capped by size (BUILD_CACHE_KEEP, default 512mb: the image is built on GitHub and pulled, so the server seldom builds), not by age
#   - every finlit-app image other than current, previous and pending is removed, then dangling images, stopped containers and unused networks
#   - the journal is cut to 200 MB and the package cache is emptied, when those exist
cmd_clean() {
  local before after keep id tag
  before="$(disk_pct)"; keep="${BUILD_CACHE_KEEP:-512mb}"
  info "disk ${before:-?}% full before cleaning"
  docker builder prune -af --keep-storage "$keep" >/dev/null 2>&1 || docker builder prune -af >/dev/null 2>&1 || true
  for id in $(docker images "$IMAGE" -q 2>/dev/null | sort -u); do
    tag="$(docker image inspect -f '{{join .RepoTags " "}}' "$id" 2>/dev/null || true)"
    case " $tag " in *" $IMAGE:current "*|*" $IMAGE:previous "*|*" $IMAGE:pending "*) continue ;; esac
    docker rmi "$id" >/dev/null 2>&1 || true            # refused by docker while a container still uses it: that is the point
  done
  docker image prune -f >/dev/null 2>&1 || true
  docker container prune -f >/dev/null 2>&1 || true
  docker network prune -f >/dev/null 2>&1 || true
  command -v journalctl >/dev/null 2>&1 && journalctl --vacuum-size=200M >/dev/null 2>&1 || true
  find "$FINLIT_HOME/logs" -type f \( -name '*.log.*' -o -name '*.gz' -o -name '*.old' \) -mtime +14 -delete 2>/dev/null || true   # rotated logs older than two weeks
  find /tmp -xdev -maxdepth 1 -type f -mtime +3 \( -name 'tmp*' -o -name '*.tmp' \) -delete 2>/dev/null || true               # stray temp files
  command -v apt-get >/dev/null 2>&1 && apt-get clean >/dev/null 2>&1 || true
  after="$(disk_pct)"
  info "disk ${after:-?}% full after cleaning"
  docker system df 2>/dev/null | sed 's/^/    /' || true
}

disk_guard() {  # before a deploy: from 75% clean what is safe to clean and say so; refuse above 97% (a full disk stops the database)
  local pct
  pct="$(disk_pct)"
  [ -n "$pct" ] || return 0
  if [ "$pct" -ge 75 ]; then
    info "WARNING: the disk is ${pct}% full; cleaning build cache and unused images first"
    cmd_clean
    pct="$(disk_pct)"
    info "the disk is now ${pct}% full"
  fi
  [ "${pct:-0}" -lt 97 ] || die "the disk is ${pct}% full: a deploy now could stop the database. Free space first (docker system df; bash $0 backups)."
}

# The image GitHub builds for every commit on main (.github/workflows/platform-image.yml; the repository is public, so the image is too and needs no login).
# Building on this 2 GB server took up to 2 GB for the website bundle alone, next to the live site and the jobs: every deploy pushed the server into
# swap and slowed the site for many minutes (17 Nov 2026). Waits while GitHub is still building this commit; when the image does not come (the build
# failed, GitHub cannot be reached, FINLIT_PULL_IMAGE=0 in the env file), the server builds it itself exactly as before.
PREBUILT_REPO_DEFAULT="ghcr.io/yusra-khan532/finlit-server ghcr.io/yusra-khan532/finlit-app"   # asked in this order; both hold the same image (22 Dec 2026)
pull_prebuilt() {
  local full="$1" repo repos want wait_s waited=0
  want="${FINLIT_PULL_IMAGE:-$(envval FINLIT_PULL_IMAGE)}"
  [ "$want" != "0" ] || return 1
  repos="${FINLIT_IMAGE_REPO:-$(envval FINLIT_IMAGE_REPO)}"; repos="${repos:-$PREBUILT_REPO_DEFAULT}"
  wait_s="${PREBUILT_WAIT_SECONDS:-1200}"
  [ -n "$full" ] || return 1
  info "looking for the prebuilt image of $full in $repos (waiting up to $((wait_s / 60)) minutes while GitHub builds it)"
  while :; do
    for repo in $repos; do
      docker pull -q "$repo:$full" >/dev/null 2>&1 || continue
      [ "$(docker image inspect -f '{{index .Config.Labels "finlit.commit"}}' "$repo:$full" 2>/dev/null)" = "$(git -C "$SRC" rev-parse --short=7 HEAD)" ] || {
        info "the prebuilt image is not labelled with this commit; building here instead"; docker rmi "$repo:$full" >/dev/null 2>&1 || true; return 1; }
      docker tag "$repo:$full" "$IMAGE:current" || { info "the prebuilt image could not be tagged; building here instead"; return 1; }
      docker rmi "$repo:$full" >/dev/null 2>&1 || true     # only the extra name goes: finlit-app:current keeps the image
      info "the prebuilt image came from $repo"
      return 0
    done
    [ "$waited" -lt "$wait_s" ] || { info "no prebuilt image for this commit after $((wait_s / 60)) minutes; building here instead"; return 1; }
    sleep 30; waited=$((waited + 30))
  done
}

cmd_deploy() {
  need_docker
  mkdir -p "$STATE"
  git_sync
  check_env
  local commit old_id new_id
  commit="$(git -C "$SRC" rev-parse --short=7 HEAD)"; export GIT_COMMIT="$commit"   # 7 characters, as the GitHub build labels it
  old_id="$(image_id "$IMAGE:current")"
  [ -z "$old_id" ] || docker tag "$IMAGE:current" "$IMAGE:pending"   # a second name keeps the old build alive while the new one replaces "current"
  if pull_prebuilt "$(git -C "$SRC" rev-parse HEAD)"; then
    say "Using the image GitHub built for commit $commit (no build on this server)"
  else
    say "Building the image (first time 6-12 minutes on this small server; later builds reuse the cache)"
    dc build app
  fi
  new_id="$(image_id "$IMAGE:current")"
  if [ -n "$old_id" ]; then
    if [ "$old_id" != "$new_id" ]; then
      docker tag "$IMAGE:pending" "$IMAGE:previous"
      info "kept the previous build as $IMAGE:previous (commit $(image_commit "$IMAGE:previous"))"
    fi
    docker rmi "$IMAGE:pending" >/dev/null 2>&1 || true
  fi
  disk_guard
  say "Starting the website (the jobs container is moved separately, below)"
  # Everything except `jobs`: a website deploy never stops a running job (founder, 14 Nov 2026). `app` is NOT in this list: it is handed over below
  # without a gap (handoff_app). --no-deps, because Caddy depends on `app` and compose would otherwise restart `app` in place right here.
  dcb up -d --no-deps --remove-orphans db redis caddy backup
  # Caddyfile and backup.sh are single files mounted into containers; git replaces files with new ones, so a running container would keep
  # reading the old copy. Each is followed on its own (11 Dec 2026; before, one checksum of both): a changed backup.sh recreates the backup
  # container; a changed Caddyfile is reloaded into the running Caddy (caddy_reload; see there for its one known gap), or Caddy is recreated when
  # it cannot be.
  # Before the handover, so that Caddy already knows both website containers and asks them /api/ping?ready=1.
  local caddy_sha backup_sha
  caddy_sha="$(sha256sum < "$PROJ/deploy/aws/Caddyfile" | cut -d' ' -f1)"
  backup_sha="$(sha256sum < "$PROJ/deploy/aws/backup.sh" | cut -d' ' -f1)"
  if [ ! -e "$STATE/caddyfile.sha" ] && [ -e "$STATE/mounted_files.sha" ]; then
    # the first deploy after the change: when the old checksum of both files still matches, both are what the running containers read
    if [ "$(cat "$PROJ/deploy/aws/Caddyfile" "$PROJ/deploy/aws/backup.sh" | sha256sum | cut -d' ' -f1)" = "$(cat "$STATE/mounted_files.sha")" ]; then
      echo "$caddy_sha" > "$STATE/caddyfile.sha"; echo "$backup_sha" > "$STATE/backup_sh.sha"
    fi
  fi
  if [ "$backup_sha" != "$(cat "$STATE/backup_sh.sha" 2>/dev/null || true)" ]; then
    dc up -d --force-recreate --no-deps backup && echo "$backup_sha" > "$STATE/backup_sh.sha"
  fi
  if [ "$caddy_sha" != "$(cat "$STATE/caddyfile.sha" 2>/dev/null || true)" ]; then
    if ! caddy_valid; then
      echo "WARNING: the new Caddyfile does not pass 'caddy validate' with this server's Caddy image; the running front door is kept. Check: bash $0 compose run --rm --no-deps caddy caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile" >&2
    elif caddy_reload; then
      info "the new Caddyfile is live: reloaded into the running Caddy, without a restart"
      echo "$caddy_sha" > "$STATE/caddyfile.sha"
    else
      info "the running Caddy cannot reload (started from an older Caddyfile): recreating it, a few seconds without the front door"
      dc up -d --force-recreate --no-deps caddy && echo "$caddy_sha" > "$STATE/caddyfile.sha"
    fi
  fi
  local HANDOFF_WAIT_ROOM=1   # with too little RAM a deploy waits for room (wait_room); a rollback or a restart by hand does not
  if ! handoff_app; then
    echo >&2
    echo "The new version did not become healthy. To go back to the previous build:  bash $0 rollback" >&2
    exit 1
  fi
  # Monitoring (docs/MONITORING.md): the uptime checker always; Uptime Kuma only when the env file has COMPOSE_PROFILES=kuma. A monitor that
  # cannot start never stops the deploy: the site is already up at this point.
  dc up -d --no-deps gatus || echo "note: the uptime checker (gatus) did not start; the site is not affected" >&2
  if grep -qE '^COMPOSE_PROFILES=.*kuma' "$ENV_FILE" 2>/dev/null; then dc up -d --no-deps uptime-kuma || echo "note: uptime-kuma did not start" >&2; fi
  # WhatsApp alerts (docs/WHATSAPP.md): the WAHA gateway only when the env file has COMPOSE_PROFILES=...whatsapp. Never stops the deploy; when it is
  # already running with the same image and settings, compose leaves it (and the linked WhatsApp session) untouched.
  if grep -qE '^COMPOSE_PROFILES=.*whatsapp' "$ENV_FILE" 2>/dev/null; then dc up -d --no-deps waha || echo "note: the WhatsApp gateway (waha) did not start; alerts stay in the bell and e-mail" >&2; fi
  echo "$commit" > "$STATE/current_commit"
  front_door || info "WARNING: the front door did not answer on this server (see above); the website container itself answers"
  edge_warm || true
  cmd_jobs || info "WARNING: the jobs container could not be moved to the new code now; auto-deploy tries again at its next check (bash $0 jobs)"
  docker image prune -f >/dev/null 2>&1 || true
  docker builder prune -af --keep-storage "${BUILD_CACHE_KEEP:-512mb}" >/dev/null 2>&1 || true   # the cache is capped by size: many automatic deploys in one day fill the disk otherwise
  say "Done: FinLit is running (commit $commit)"
  info "Open:        $(site_url)"
  info "Check it:    cd $PROJ && bash scripts/smoke.sh $(site_url)"
  info "Admin login: $(site_url)/login"
}

# ---------------------------------------------------------------- the jobs container (founder, 14 Nov 2026: a website deploy never stops a job)
# The jobs run in their own container from the same image (deploy/jobs.sh). It is moved to a new build only when the code the jobs run changed (most
# merges are website-only, and then it is not touched at all), and only when no long job is running: the deploy gate (backend/finlit/jobs/deploy_gate.py)
# answers "wait" while one runs and lets no new long one start, so the running job finishes and the move goes in the gap, at most DEPLOY_HOLD_MAX_MIN
# (150) minutes later. Until then $STATE/jobs_pending is there and auto-deploy calls this again at every check.
JOBS_CODE_PATHS=(backend/finlit backend/finlit_technicals backend/requirements.txt Dockerfile deploy/scheduler.sh deploy/jobs.sh)

jobs_code_id() {   # one id for the code the jobs container runs: the git object ids of those paths (works in the shallow clone deploy.sh keeps)
  local p
  for p in "${JOBS_CODE_PATHS[@]}"; do git -C "$SRC" rev-parse "HEAD:$REPO_SUBDIR/$p" 2>/dev/null || echo "missing:$p"; done | sha256sum | cut -c1-16
}

jobs_gate() { timeout 90 docker compose -p finlit -f "$PROJ/deploy/aws/docker-compose.aws.yml" --env-file "$ENV_FILE" exec -T app python -m finlit.worker deploy-gate "$@" 2>/dev/null </dev/null | tail -n 1; }

cmd_jobs() {
  need_stack
  local want have running verdict
  want="$(jobs_code_id)"
  have="$(cat "$STATE/jobs_code" 2>/dev/null || true)"
  running="$(dc ps -q --status running jobs 2>/dev/null || true)"
  if [ -n "$running" ] && [ "$want" = "$have" ] && [ "${1:-}" != force ]; then
    rm -f "$STATE/jobs_pending" "$STATE/jobs_pending_since"
    info "the jobs container already runs this job code: left alone"
    return 0
  fi
  if [ -n "$running" ] && [ "${1:-}" != force ]; then
    # 11 Dec 2026: the gate batches the moves (deploy_gate.py): for the first JOBS_MOVE_BATCH_MIN minutes of a pending move nothing is held and every
    # merge joins it; then new long jobs wait and the move goes when the running ones are done. Its clock starts when the move was FIRST pending, kept
    # here: the Redis flag expires after 15 minutes and a website deploy can take longer, which used to start the wait again from nothing.
    local since
    since="$(cat "$STATE/jobs_pending_since" 2>/dev/null || true)"
    case "$since" in ''|*[!0-9]*) since="$(date +%s)"; echo "$since" > "$STATE/jobs_pending_since" ;; esac
    # 21 Dec 2026 (for #881): the jobs container moves at most once every JOBS_MOVE_SPACING_MIN (240) minutes (deploy_gate.py); a commit since its
    # last move whose message says [jobs-urgent] lets this move skip that spacing (it still waits for the running long jobs; `force` skips the gate)
    local urgent="" last started
    last="$(cat "$STATE/jobs_commit" 2>/dev/null || true)"
    if [ -n "$last" ]; then
      if git -C "$SRC" log --format=%B "$last..HEAD" 2>/dev/null | grep -F '[jobs-urgent]' >/dev/null; then urgent="--urgent"; fi   # grep reads it all: with pipefail an early exit would fail git (SIGPIPE)
    else
      # 21 Dec 2026 (for #881): no move recorded yet (the record began with this script; the move before it ran the older one), so the commits made
      # since the running jobs container started (a merge's commit time is when it was merged): a [jobs-urgent] among them counts. Without a
      # start time it is never urgent (the safe side).
      started="$(docker inspect -f '{{.State.StartedAt}}' "$(printf '%s\n' "$running" | head -n 1)" 2>/dev/null | head -n 1 || true)"
      case "$started" in *.*) started="${started%%.*}+00:00" ;; esac      # docker gives UTC with nanoseconds: 2026-12-21T04:30:40.123456789Z
      if [ -n "$started" ] && git -C "$SRC" log --since="$started" --format=%B 2>/dev/null | grep -F '[jobs-urgent]' >/dev/null; then urgent="--urgent"; fi
    fi
    verdict="$(jobs_gate check "jobs-$want" --since "$since" $urgent)"
    case "$verdict" in
      wait:*)
        rm -f "$STATE/jobs_gate_silent_since"
        echo "$want" > "$STATE/jobs_pending"
        info "the jobs container moves to the new code when the running long job is done: ${verdict#wait: }"
        return 0 ;;
      go:*) info "no long job is running: moving the jobs container now" ;;
      *)
        # 11 Dec 2026: a gate that did not answer used to mean "move now", and the gate is asked right after the website restarts, when the CPU is
        # busiest, so a slow answer could stop a long job in the middle. Now it is asked again at every check and the move waits, at most the same
        # DEPLOY_HOLD_MAX_MIN (150) minutes a held deploy waits, so a code fix still always ships.
        local silent_since max_s
        silent_since="$(cat "$STATE/jobs_gate_silent_since" 2>/dev/null || true)"
        [ -n "$silent_since" ] || { silent_since="$(date +%s)"; echo "$silent_since" > "$STATE/jobs_gate_silent_since"; }
        max_s=$(( ${DEPLOY_HOLD_MAX_MIN:-150} * 60 ))
        if [ $(( $(date +%s) - silent_since )) -lt "$max_s" ]; then
          echo "$want" > "$STATE/jobs_pending"
          info "the deploy gate did not answer (${verdict:-no reply}): the jobs container moves at a later check (at most ${DEPLOY_HOLD_MAX_MIN:-150} minutes from the first silence)"
          return 0
        fi
        info "the deploy gate has not answered for ${DEPLOY_HOLD_MAX_MIN:-150} minutes: moving the jobs container now" ;;
    esac
  else
    info "${running:+forced: }starting the jobs container on the new code now"
  fi
  dc up -d --no-deps --no-build --force-recreate jobs
  echo "$want" > "$STATE/jobs_code"
  git -C "$SRC" rev-parse HEAD > "$STATE/jobs_commit" 2>/dev/null || rm -f "$STATE/jobs_commit"   # where the next [jobs-urgent] search starts
  rm -f "$STATE/jobs_pending" "$STATE/jobs_gate_silent_since" "$STATE/jobs_pending_since"
  jobs_gate release >/dev/null 2>&1 || true   # long jobs may start again (the flag also expires by itself)
  info "the jobs container runs the new code (job code $want)"
}

cmd_rollback() {
  need_docker
  [ -f "$ENV_FILE" ] || die "$ENV_FILE does not exist"
  [ -f "$PROJ/deploy/aws/docker-compose.aws.yml" ] || die "no checkout at $PROJ: nothing has been deployed here yet"
  [ -n "$(image_id "$IMAGE:previous")" ] || die "there is no previous build to go back to (only one deploy has been made)."
  say "Rolling back from commit $(image_commit "$IMAGE:current") to commit $(image_commit "$IMAGE:previous")"
  local bad; bad="$(image_id "$IMAGE:current")"
  if [ -n "$bad" ]; then docker tag "$IMAGE:current" "$IMAGE:swap"; fi
  docker tag "$IMAGE:previous" "$IMAGE:current"
  if [ -n "$(image_id "$IMAGE:swap")" ]; then docker tag "$IMAGE:swap" "$IMAGE:previous"; docker rmi "$IMAGE:swap" >/dev/null 2>&1 || true; fi   # run rollback again to switch forward
  dcb up -d --no-deps --no-build --remove-orphans db redis caddy backup
  dc up -d --no-deps gatus >/dev/null 2>&1 || true
  # The jobs container goes back only when it runs the build rolled away from (its job code moved with it). Until 11 Dec 2026 every rollback recreated
  # it, so the automatic rollback after a website deploy that failed stopped the running jobs although they never ran the failed build.
  if [ -n "$bad" ] && [ "$(svc_image jobs)" = "$bad" ]; then
    info "the jobs container runs the build rolled away from: it goes back too"
    dc up -d --no-deps --no-build jobs
    echo "rolled-back" > "$STATE/jobs_code"   # the next deploy moves it forward again
  else
    info "the jobs container does not run the build rolled away from: left alone (a website rollback never stops a job)"
  fi
  rm -f "$STATE/jobs_pending"
  echo "$(image_commit "$IMAGE:current")" > "$STATE/current_commit" 2>/dev/null || true
  { handoff_app && front_door; } || die "the rolled-back app is not healthy either: see: bash $0 logs app"
  info "Rolled back. Database changes made by the newer version stay (migrations only go forward)."
  info "The next 'deploy.sh' pulls $REPO_BRANCH again and deploys the newest code, so fix the problem in the company repository first."
}

cmd_status() {
  need_docker
  [ -f "$PROJ/deploy/aws/docker-compose.aws.yml" ] || die "nothing deployed yet at $PROJ"
  say "Running code"
  info "image finlit-app:current   commit $(image_commit "$IMAGE:current")   built $(docker image inspect -f '{{.Created}}' "$IMAGE:current" 2>/dev/null | cut -c1-19)"
  info "previous (for rollback)    commit $(image_commit "$IMAGE:previous")"
  [ -d "$SRC/.git" ] && info "checkout on disk           commit $(git -C "$SRC" rev-parse --short HEAD) ($REPO_BRANCH)"
  info "jobs container             job code $(cat "$STATE/jobs_code" 2>/dev/null || echo unknown)$([ -s "$STATE/jobs_pending" ] && echo "   (waiting to move to $(cat "$STATE/jobs_pending") when no long job runs)")"
  say "Containers"
  dcb ps -a || true
  [ -z "$(svc_cid app-b)" ] || info "NOTE: app-b (the second website container of a handover) is there: a deploy is running, or one was cut off (the next deploy or 'deploy.sh restart app' finishes it)"
  say "Memory"
  free -h | sed 's/^/    /'
  local ids; mapfile -t ids < <(dc ps -q 2>/dev/null)
  [ "${#ids[@]}" -eq 0 ] || docker stats --no-stream --format '    {{.Name}}: {{.MemUsage}} ({{.MemPerc}}), cpu {{.CPUPerc}}' "${ids[@]}" 2>/dev/null || true
  say "Disk"
  df -h / | sed 's/^/    /'
  docker system df | sed 's/^/    /'
  if [ -f "$ENV_FILE" ]; then say "Address"; info "$(site_url)"; fi
}

cmd_logs() {
  need_docker
  [ -f "$PROJ/deploy/aws/docker-compose.aws.yml" ] || die "nothing deployed yet at $PROJ"
  if [ -n "${1:-}" ]; then
    case "$1" in app|app-b|jobs|db|redis|caddy|backup|gatus) ;; *) die "unknown service '$1' (app, app-b, jobs, db, redis, caddy, backup, gatus)";; esac
  fi
  dcb logs --tail 200 -f ${1:+"$1"}
}

need_stack() {
  need_docker
  [ -f "$ENV_FILE" ] || die "$ENV_FILE does not exist"
  [ -f "$PROJ/deploy/aws/docker-compose.aws.yml" ] || die "nothing deployed yet at $PROJ"
}

cmd_restart() {
  need_stack
  if [ "${1:-}" = app ]; then   # the website: handed over like a deploy (also picks up a changed .env.aws), no gap for visitors
    handoff_app force || die "the website did not come back on the restart: bash $0 logs app"
    info "restarted the website without a gap"
    return 0
  fi
  dc restart ${1:+"$1"}
  info "restarted ${1:-everything}; the app needs about a minute: bash $0 status"
}

cmd_backup() { need_stack; dc exec -T backup /bin/sh /backup.sh once </dev/null; }

cmd_backups() { need_stack; dc exec -T backup sh -c 'ls -lh /backups' </dev/null; }

# the name of the newest saved copy (auto-deploy.sh: a deploy that changes no data reuses a recent one instead of taking a new full copy)
cmd_backup_newest() { need_stack; dc exec -T backup sh -c 'ls -1 /backups | grep "^finlit-.*\.dump$" | sort | tail -n 1' </dev/null; }

cmd_restore() {
  need_stack
  local f="${1:-}"
  [ -n "$f" ] || die "usage: deploy.sh restore FILE.dump   (names: bash $0 backups)"
  f="/backups/$(basename "$f")"
  dc exec -T backup test -f "$f" </dev/null || die "$f is not in the backups volume (see: bash $0 backups). A dump from elsewhere: dc cp it into /backups first (README)."
  echo "This ERASES the current database and loads $f. The site is stopped meanwhile. A safety backup is taken first."
  read -r -p "Type  restore  to go on: " ans
  [ "$ans" = restore ] || die "cancelled, nothing changed"
  dcb rm -sf app-b >/dev/null 2>&1 || true
  dc stop app jobs
  dc exec -T -e CONFIRM=yes backup /bin/sh /backup.sh restore "$f" </dev/null || { echo "restore failed: starting the app again with whatever is there" >&2; dc start app jobs; exit 1; }
  dc start app jobs
  wait_healthy || die "the app is not healthy after the restore: bash $0 logs app"
  info "Restore done."
}

main() {
  case "${1:-deploy}" in   # one deploy, rollback or restore at a time (a person and the automatic deploy must never overlap)
    deploy|rollback|restore|jobs|restart) mkdir -p "$STATE"; exec 9>"$STATE/deploy.lock"; flock -n 9 || die "another deploy, rollback, restore, restart or jobs move is running right now: wait for it to finish" ;;
  esac
  case "${1:-deploy}" in
    deploy)   cmd_deploy ;;
    rollback) cmd_rollback ;;
    jobs)     shift; cmd_jobs "$@" ;;
    status)   cmd_status ;;
    logs)     shift; cmd_logs "$@" ;;
    restart)  shift; cmd_restart "$@" ;;
    backup)   cmd_backup ;;
    backups)  cmd_backups ;;
    backup-newest) cmd_backup_newest ;;
    offsite)  shift; need_stack; bash "$PROJ/deploy/aws/backup-offsite.sh" "$@" ;;
    region-copy)  shift; need_stack; bash "$PROJ/deploy/aws/backup-region.sh" "$@" ;;
    restore-test) shift; need_stack; bash "$PROJ/deploy/aws/restore-test.sh" "${1:-status}" ;;   # takes the deploy lock itself, for a test only
    clean)    cmd_clean ;;
    restore)  shift; cmd_restore "$@" ;;
    compose)  shift; need_stack; dc "$@" ;;
    -h|--help|help) sed -n '2,23p' "$0" ;;
    *) die "unknown command '$1'. Use: deploy | jobs [force] | rollback | status | logs [service] | restart [service] | backup | backups | backup-newest | clean | offsite [status|fetch FILE] | region-copy [status] | restore-test [status|now] | restore FILE | compose ARGS" ;;
  esac
}
{ main "$@"; exit $?; }
