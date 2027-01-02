# FinLit on one AWS server (Docker Compose)

Full beginner runbook with every click and command: **[docs/AWS-DEPLOY.md](../../docs/AWS-DEPLOY.md)**. This page is the reference.

**Source of truth: the company repository** (`https://github.com/Yusra-Khan532/Financial-Portfolio`, branch `main`, folder `finlit-platform/`).
Future changes are made there. To update the server run `deploy.sh`: it pulls `main` and rebuilds. The server keeps its secrets in `/opt/finlit/.env.aws`, outside the clone, so a pull never touches them.

```
/opt/finlit/.env.aws            settings and secrets (server only; chmod 600; never in git)
/opt/finlit/src/                clone of the repository (REPO_URL, REPO_BRANCH)
/opt/finlit/src/finlit-platform build context and compose project (REPO_SUBDIR)
/opt/finlit/state/              which commit is running
```

## Files
| File | Purpose |
|---|---|
| `bootstrap.sh` | once, on the fresh server: updates, Docker (official repo), 2 GB swap, ufw, fail2ban, auto security updates, `/opt/finlit` |
| `.env.aws.example` | every setting with a safe placeholder and a one-line comment |
| `deploy.sh` | `deploy` (default), `rollback`, `status`, `logs [service]`, `restart`, `backup`, `backups`, `backup-newest`, `offsite [status\|fetch FILE]`, `region-copy [status]`, `restore-test [status\|now]`, `restore FILE`, `compose ARGS` |
| `docker-compose.aws.yml` | `app`, `jobs`, `db`, `redis`, `caddy`, `backup`, `gatus`; `app-b` only during a deploy |
| `Caddyfile` | https, compression, cache and security headers, proxy to the app |
| `backup.sh` | nightly dump with 7-day rotation, and the restore procedure (runs inside the `backup` container) |
| `web-protect.sh` | `status` (read-only), `apply MB`, `undo`: keeps the website's memory in RAM under server-wide pressure (`memory.low`, runtime only; section "Memory settings") |
| `backup-offsite.sh` | the dumps copied to another server and checked there; this server then keeps only the newest 2 (`BACKUP_REMOTE`; section below) |
| `backup-region.sh`, `s3_put.py` | each night's dump also to an S3 bucket in another region or with another provider, checksum confirmed there, nothing ever deleted (`BACKUP_S3_*`; off until set; section below) |
| `restore-test.sh`, `restore-test-inner.sh` | once a month the newest dump is loaded into a scratch database and every row counted (`RESTORE_TEST=on`; off until set; section below) |

## Quick start (on a fresh Ubuntu 24.04 server, as `ubuntu`)
```bash
sudo install -d -o ubuntu -g ubuntu /opt/finlit
git clone https://github.com/Yusra-Khan532/Financial-Portfolio.git /opt/finlit/src
bash /opt/finlit/src/finlit-platform/deploy/aws/bootstrap.sh        # then log out and back in
cp /opt/finlit/src/finlit-platform/deploy/aws/.env.aws.example /opt/finlit/.env.aws && chmod 600 /opt/finlit/.env.aws && nano /opt/finlit/.env.aws
bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh
```
Overrides (environment variables for `deploy.sh`): `REPO_URL`, `REPO_BRANCH` (default `main`), `REPO_SUBDIR` (default `finlit-platform`), `FINLIT_HOME` (default `/opt/finlit`), `GIT_TOKEN` (private repository only: read-only deploy token, never printed or stored).

## Design
- **Memory (2 GB RAM + 2 GB swap):** Postgres `shared_buffers` 256 MB (container limit 640 MB), Redis `maxmemory` 256 MB with `allkeys-lru` and no persistence (limit 320 MB), the website (`app`) 600 MB plus as much swap (500 MB until 24 Dec 2026), the jobs 800 MB, Caddy and backup 128 MB each. Limits are ceilings; swappiness is 10.
- **Ports:** only Caddy publishes 80 and 443. `app` (8000), `db` and `redis` are reachable only inside the compose network. The firewall allows 22, 80, 443. (Docker bypasses ufw for published ports, which is why nothing else is published.)
- **TLS:** `DOMAIN` empty = plain http on the server's address. `DOMAIN=example.com` = automatic https (Let's Encrypt, renewed by Caddy; certificates are kept in the `caddy_data` volume).
- **Real visitor address:** Caddy overwrites `X-Forwarded-For` with the address it saw; the app has `CLIENT_IP_HEADER=x-forwarded-for` and reads the chain from the right, skipping private (Docker network) addresses, so no `TRUSTED_PROXIES` is needed.
- **Databases:** PostgreSQL (TimescaleDB image, same as `docker-compose.yml`) and Redis run here. MongoDB stays in Atlas (`MONGO_URL`); without it the app still starts (blog/forms say "not connected").
- **Rollback:** each deploy keeps the previous image as `finlit-app:previous`. A rollback hands the website over without a gap, like a deploy, and moves the jobs container back only when it runs the build rolled away from (since 11 Dec 2026; before, every rollback restarted it, also the automatic one after a website deploy failed). An image from before the jobs container runs its jobs in the app container again.
- **Learn docs after a rollback (#910, 22 Dec 2026):** a process of an older release never writes over the Learn docs a newer release wrote (`finlit/learn/loader.py`: each release's first sighting is recorded in `flows_meta` `learn:releases`; a skip logs `learn docs: release X already wrote them; this process runs the older release Y and leaves them alone`). After a deliberate rollback, write them from the rolled-back build explicitly, once: `finlit compose exec jobs python -m finlit.worker refresh-learn-docs --allow-older-release` (or set `LEARN_DOCS_ALLOW_OLDER_RELEASE=1` in `.env.aws` for the rollback and remove it after). Never automatic.
- **Zero-downtime website deploys (11 Dec 2026, `handoff_app` in deploy.sh):** a deploy used to replace `app` in place, and for 14 s to 2 minutes nothing answered (the uptime checks went red at most deploys). Now: (1) `app-b` starts on the new build beside `app`, which keeps serving; it must answer `/api/ping` and `/api/health`, otherwise it is removed and `app` was never touched; (2) `app` is replaced while Caddy sends visitors to `app-b` (Caddyfile: `reverse_proxy app:8000 app-b:8000`, `lb_policy first`, active checks of `/api/ping` every 2 s, a refused connection skips that container for 5 s); (3) once `app` answers and Caddy has seen it, `app-b` finishes its requests (30 s grace) and is removed. At rest only `app` runs, so every `compose exec app ...` command works as before. `deploy.sh restart app` (for example after editing `.env.aws`) does the same; a changed `.env.aws` or compose setting is noticed by compose's config hash. Memory: the two websites overlap for 1 to 3 minutes (one more 500 MB ceiling; all ceilings together 3.1 GB against 2 GB of RAM plus the swapfile, 2 GB by default from bootstrap.sh). The real figure is read, never assumed: app-b starts only when the server's MemAvailable + SwapFree (`/proc/meminfo`, at that moment) holds app-b's whole ceiling (`APP_MEM_LIMIT`) plus `HANDOFF_RESERVE_MB` (300), 800 MB by default, so the overlap cannot run the server out of memory and Postgres is never the kernel's victim; and only when the RAM alone (MemAvailable) holds `HANDOFF_RAM_MB` (400). **With less free a deploy waits first (24 Dec 2026, #720):** it reads again every 5 s for at most `HANDOFF_WAIT_S` (900 s, in `.env.aws`; 0 = no wait) while `app` keeps serving, and goes on after three good readings in a row; only when no room came does `app` restart in place, and the log gives the figures. On 23 and 24 Dec that restart had cost 5 and 2 minutes without an answer, 11 and 60 MB short. A rollback and `restart app` never wait. Check the swap: `swapon --show`. Migrations: each new build migrates when it starts, while the old one still serves, exactly as the jobs container has always run the previous build beside a migrated database, so a migration must keep working for the build before it (add, never rename or drop in the same release). The jobs container is never touched. `auto-deploy.sh` starts at most one website deploy every `AUTO_DEPLOY_MIN_GAP_MIN` minutes (15). Tests: `test-handoff.sh` (each decision, fake Docker) and `test-zero-downtime.sh` (real Docker, Caddy and probes), both in CI. **Readiness (round 2, 11 Dec 2026):** each new process answers `/api/ping?ready=1` with 503 until its start-up warm-up is done (at most 60 s, `READY_MAX_S`; `backend/finlit/ready.py`), and Caddy's health check and `wait_app` ask that address, so visitors never wait on a warming process; the container healthcheck stays on plain `/api/ping`. A changed Caddyfile is handed to the running Caddy (`caddy reload` through the admin socket `/config/caddy-admin.sock`, no network port), without a restart and with no 5xx (one known gap of Caddy's own, below); only a Caddy started from an older Caddyfile (no socket) is recreated once. `backup.sh` and the Caddyfile are now followed separately (`$STATE/caddyfile.sha`, `$STATE/backup_sh.sha`). **Draining (round 3, 13 Dec 2026, task #712):** a website container was stopped while Caddy still sent it requests, and now and then a POST that reached it in its last moment got Caddy's 503 within 1 to 3 ms, because Caddy retries only GETs once a connection is made (measured on a local Docker engine with the real files: 3 POSTs in about 48 handovers; one of them failed a CI run). Now `deploy.sh` marks a website container as leaving before it stops it (`drain`: the file `/tmp/finlit-draining` inside it; `ready.draining()`), its `/api/ping?ready=1` answers 503 with `"draining": true`, Caddy's health check takes it out of service (every 2 s, out after 3 failures), and only after `DRAIN_S` (10 s) is it stopped: `app` before it is replaced (step 2), `app-b` before it is retired (step 3). A mark left behind ends by itself after 5 minutes (`DRAIN_MAX_S`), a new container starts without one, and a build from before this change ignores it (its first deploy drains only `app-b`). After: 0 failed requests in 34 handovers in a row (319,548 requests from six probes at about 50 a second, GETs and POSTs, on the same local engine; it stopped at its time limit before round 35). **Caddy reloads:** a changed Caddyfile is switched on with no 5xx, but a request that reaches the old configuration in the very moment it shuts down is closed without an answer (about 10 in 140 reloads under heavy probes, each within milliseconds of Caddy's "servers shutting down; grace period initiated"). It is Caddy's own: Go's HTTP server drops a request it reads after its shutdown began, and Caddy on Linux gives each configuration its own listening socket; no Caddyfile setting avoids it, so the Caddyfile is reloaded only when it changed. `test-zero-downtime.sh` sets only such empty replies apart (at most 3, within 1 s of that line) and counts every other failure. An ordinary day was measured too: 60 POSTs 5 s apart (uvicorn closes an idle connection after 5 s, Caddy keeps one 2 minutes) all succeeded, so the keep-alive settings are unchanged.
- **Temporary, 23 Dec 2026 (for #899): website deploys at most every 4 hours.** At about 02:25 UTC the owner appended `AUTO_DEPLOY_MIN_GAP_MIN=240` as the last line of `/opt/finlit/auto-deploy.conf`.
  - Why: after the 01:30-01:39 UTC outage (a website handover on a swapping host), it batches the deploys queued that night into one handover.
  - auto-deploy.sh reads it at every check, with no restart. Within the slot no website deploy starts, but a waiting jobs move is still asked at every check. `auto-deploy.sh now` deploys at once when needed; it still waits for green checks.
  - Undo once the calm-host gate (#2338) is live: `sudo sed -i '/^AUTO_DEPLOY_MIN_GAP_MIN=/d' /opt/finlit/auto-deploy.conf`, which brings back the default of 15 minutes.
  - `bash /opt/finlit/src/finlit-platform/deploy/aws/auto-deploy.sh status` shows the slot in force.
- **The host first (23 Dec 2026, `auto-deploy.sh`):** on 23 Dec the site stopped answering from 01:30 to 01:39 UTC while a deploy ran on a host that was swapping 1.5 GB. Swap-in rose from 311 to 2,154 pages a second in the ten minutes before, and memory pressure "full" reached 7%. The measurements, from 841 per-minute samples taken 20-23 Dec:
  - a starting website container takes 300-380 MB (anon) in its first minutes;
  - MemAvailable is about 270-350 MB at every hour, and 530 MB (that peak plus a margin) was there in only 0-2% of minutes.

  So "room for a second container" is almost never there, and what breaks the site is the host swapping actively. Before the pre-deploy backup and before `deploy.sh deploy`, while nothing has changed yet, an automatic deploy waits for a calm host, read on the host itself. It needs all of these:
  - swap-in (`/proc/vmstat` pswpin) over 60 s under 500 pages a second;
  - memory pressure "full" avg60 (`/proc/pressure/memory`) under 3%;
  - MemAvailable at least 250 MB;
  - no long job running (`job_runs`; the bulk and audit jobs less finedge-capture, which runs most of the night under #2160 and whose additions the swap and pressure readings catch).

  It asks again every 30 s for up to 20 minutes, logging why with the numbers. After that the deploy is deferred to a later check: not failed, and no deploy slot taken. A waiting jobs move is asked before the first wait, and no job is stopped. In the samples the host was calm in 33% of minutes (at least 19% in the worst hour); it would have refused every minute from 01:20 to 01:29 UTC. `auto-deploy.sh force` skips the wait. Settings, in `auto-deploy.conf` or the environment: `HANDOVER_GATE` (on/off), `HANDOVER_SWAPIN_MAX`, `HANDOVER_SWAPIN_WINDOW_S`, `HANDOVER_PSI_FULL_MAX`, `HANDOVER_AVAIL_MIN_MB`, `HANDOVER_RECHECK_S`, `HANDOVER_WAIT_MIN`. Tests: `test-auto-deploy.sh` section 20, and `backend/tests/test_handover_gate_jobs.py`, which pins the job list to the registry.
- **The restart in place made shorter (2 Jan 2027, #720, `prepare_db` and `mark_alone` in deploy.sh):** with too little RAM for `app-b` the one website container is still restarted in place and visitors wait. Two parts of that wait are gone. (1) The migrations and the once-per-release data syncs run before `app` is touched, in a container of their own (`finlit-prepare`, removed at once) while `app` serves; not with under 200 MB of RAM free (`PREPARE_RAM_MB`), at most 240 s (`PREPARE_MAX_S`), and if it cannot run, `app` does the work at its start as before. (2) The restarted `app` gets the file `/tmp/finlit-alone`, so `/api/ping?ready=1` answers 200 as soon as it listens instead of after its warm-up (up to 60 s): no other container could take the visitors meanwhile. A handover with `app-b` is unchanged. The log says `the database step is done after N s`.
- **Same-version restarts:** Docker restarts `app` only when its main process ends (the health check only reports; no autoheal). The site backend inside it is the first out-of-memory victim (`oom_score_adj` 1000, restarted by start.sh in 3 s), and the health check is a few bytes over bash instead of a 23 MB Python process.
- **Two app containers from one image:** `app` (website, research API, site backend; 600 MB) and `jobs` (job supervisor, on-demand report lane, commodity loop; 800 MB). A website deploy replaces `app` only (handed over through `app-b`); `jobs` moves only when the job code changed and no long job runs (`deploy.sh jobs`, `deploy.sh status` shows which job code it runs).

## Manual compose (normally use deploy.sh)
```bash
cd /opt/finlit/src/finlit-platform
ENV_FILE=/opt/finlit/.env.aws docker compose -p finlit -f deploy/aws/docker-compose.aws.yml --env-file /opt/finlit/.env.aws ps
```

## Memory settings (21 Dec 2026, memory headroom on the 2 GB server)

**The website's ceiling, 600 MB (24 Dec 2026, task #912).** `APP_MEM_LIMIT` now defaults to `600m` for `app` and `app-b` (it was `500m`); Docker gives the
container as much swap as its limit, so the ceiling is 600 MB of RAM plus 600 MB of swap. Why: on 23 Dec the container's own limit killed the website
(06:35 UTC, `oom-kill`, constraint MEMCG) at 876 to 884 MB in all, with its 500 MB of swap full for the 30 minutes before; the host samples show no answer
from about 06:35 to 06:37 (the last sample of the old process 06:35:02, the new one up 1 minute at 06:37:20). On 24 Dec, with the heavy libraries a member's
portfolio page loads (04:13 UTC), it reached 845 MB at 04:28 while the server pushed 102 MB of its pages into its swap in one minute: 35 MB from the 23 Dec
kill point. The server's own pressure fills the website's swap allowance, so that allowance is what runs out; 600m adds 100 MB of RAM room and 100 MB of
swap room. It applies at the next website deploy (the normal handover; app-b then needs 600 + 300 MB of memory and swap free, `deploy.sh` reads the same
default). It is a ceiling, not a reservation: the website takes no more RAM than it uses, and under the server's pressure its RAM part stays where the
kernel puts it (330 to 460 MB on 24 Dec). Undo: `APP_MEM_LIMIT=500m` in `.env.aws`, or revert the change; either applies at the next website deploy.

Postgres's and Redis's memory settings are read from `/opt/finlit/.env.aws`, and when a line is missing compose uses the value the server ran with before:

| env line | default (before) | what it is |
|---|---|---|
| `PG_SHARED_BUFFERS` | `256MB` | Postgres's own page cache: shared memory that the kernel cannot reclaim, so it is never in MemAvailable (`free -m` "shared") |
| `PG_EFFECTIVE_CACHE_SIZE` | `768MB` | only a hint to the query planner; no memory |
| `PG_WORK_MEM` | `8MB` | per sort or hash step of a query, only while it runs |
| `PG_MAINTENANCE_WORK_MEM` | `64MB` | VACUUM, CREATE INDEX, and each autovacuum worker |
| `PG_AUTOVACUUM_WORK_MEM` | `32MB` (before: unset, so `maintenance_work_mem`, 64MB) | each autovacuum worker |
| `PG_AUTOVACUUM_MAX_WORKERS` | `2` (before: Postgres's 3) | autovacuum workers at once: the peak is now 2 x 32 MB instead of 3 x 64 MB |
| `PG_MAX_CONNECTIONS` | `60` | connection slots (each slot is a little shared memory; each open connection is one process) |
| `REDIS_MAXMEMORY` | `256mb` | Redis's ceiling (a cache: the oldest keys go first); it frees nothing below what Redis uses |

**Why the env file and not the compose file:** `deploy.sh` runs `up -d db redis caddy backup` on every deploy, so a value changed in the compose file would
restart the database at the next automatic deploy, whenever that falls. Merging this change restarts nothing: the resolved configuration is identical
(`backend/tests/test_memory_headroom.py`, and `docker compose config --hash db,redis` gives the same hashes before and after).

**The autovacuum caps changed the db command itself** (the PR after #2028), so the deploy that brought them restarted the database: that PR is merged only inside the quiet gap, early enough for its deploy (CI, then up to 15 minutes for the deploy slot) to finish before 23:00 IST. A `PG_SHARED_BUFFERS` line added to `.env.aws` before that merge is applied by the same restart.

**Apply** (the server window, `ubuntu@ip-...`; only in the quiet gap 21:30 to 23:00 IST, after `/api/jobs/status` shows no long job running; one step at a time):
```bash
grep -E '^(PG_|REDIS_MAXMEMORY)' /opt/finlit/.env.aws || echo "none set"              # 1. what is set now (nothing, before the first apply)
echo 'PG_SHARED_BUFFERS=128MB' | sudo tee -a /opt/finlit/.env.aws                     # 2. the one change
cd /opt/finlit/src/finlit-platform
ENV_FILE=/opt/finlit/.env.aws docker compose -p finlit -f deploy/aws/docker-compose.aws.yml --env-file /opt/finlit/.env.aws up -d --no-deps --force-recreate db   # 3. about 10-20 s: pages answer 503, jobs retry
docker exec finlit-db-1 psql -U finlit -d finlit -Atc "SHOW shared_buffers"           # 4. prints 128MB
```
**Undo:** delete the `PG_SHARED_BUFFERS` line from `/opt/finlit/.env.aws` and run step 3 again (it prints 256MB at step 4).

**Python processes:** `deploy/start.sh` and `deploy/jobs.sh` set `MALLOC_MMAP_THRESHOLD_=131072` (beside `MALLOC_ARENA_MAX=2`), so every block of 128 KB
or more that a Python process frees goes back to the kernel at once. Without it, glibc raises the threshold up to 32 MB after the first large free, and
freed query results and JSON stay in the process. This needs no special step: the website picks it up at its normal zero-downtime deploy, and the jobs
at their next move (`deploy.sh jobs`). Undo: revert the change.

**The website's heap (23 Dec 2026, `finlit/memtrim.py`):** every 5 minutes the website calls glibc's `malloc_trim(0)` from the host watch, in a
worker thread, which returns the free pages anywhere in its heap (in RAM or in swap) to the server. On 23 Dec the container's own limit killed the
website at 06:35 UTC (dmesg: `oom-kill`, constraint MEMCG), and the next process grew 419 -> 562 MB in 70 minutes with no new module: its snapshots showed the
heap +67 MB and pymalloc's arenas +82 MB against +24 MB in use, so freed memory the allocator kept. Every host sample shows the last trim
(`trimFreedMb`, `trimMs`) and the total since the start (`trimTotalMb`, `trims`) in `/api/jobs/status`. `MALLOC_TRIM_EVERY_S` in `.env.aws` sets the
seconds between trims (default 300, at least 60; `0` turns it off, picked up at the website's next start). Undo: `MALLOC_TRIM_EVERY_S=0`, or revert.
The jobs container's three long-running processes (the supervisor and the `drain-queue --loop` and `refresh-commodities --loop` commands,
`deploy/scheduler.sh`) trim the same way in a daemon thread (`finlit/worker.py` `resident`), because the morning jobs wait on the server's
MemAvailable less 250 MB (23 Dec 04:21 UTC: 301 MB gave the logged "51 MB free") and that idle baseline is part of it. They log
`memtrim <command>: freed N MB` (`docker compose logs jobs | grep memtrim`). Job processes don't trim: they end after each run. The same
`MALLOC_TRIM_EVERY_S` turns it off, picked up at the jobs' next move (`deploy.sh jobs`).

**The website's memory kept in RAM (24 Dec 2026, `web-protect.sh`, task #912; a trial, runtime only).** In one hour on 24 Dec the website's RSS fell
from 330-440 MB to 154, 201 and 225 MB while company-brief (387 MB) or technicals (84 MB) ran, with memory pressure "full" 5.6 to 9.7: far below its own
500 MB limit, so the server-wide reclaim took its pages. `web-protect.sh apply MB` sets `MemoryLow` on the website container's scope and on
`system.slice` above it (a container's protection only counts up to its parent's, and `system.slice` has none by default) with
`systemctl set-property --runtime`, so the kernel reclaims from the others first. It is soft (it never causes an out-of-memory kill), it refuses while a
long job runs, and it reads both values back. The cost goes to the others, which swap more: a running job gets slower (the jobs keep their 800 MB
limit), and db and redis may too, so a trial measures their swap (`status`) and the page timings, not only the website. Steps, in the quiet gap:
`web-protect.sh status` (read-only: cgroup v2, Docker's systemd driver, `memory_recursiveprot`, each container's memory, swap and protection), then
`web-protect.sh apply 350`, then watch `webCgLowMb` and `webLowEvents` in `/api/jobs/status` beside the website's RSS through the next busy hour.
Undo, at once and without a restart: `web-protect.sh undo`. A reboot also undoes it, and a website deploy drops the container's own value
(run `apply` again). Kept beyond a trial only after it is measured, as `mem_reservation` in `docker-compose.aws.yml` (that recreates `app`).


## Background jobs: first-deploy steps for the job supervisor (see `docs/JOBS.md`)

1. Deploy as usual (`finlit` / `deploy.sh`): migration `077_jobs.sql` creates `job_runs` and `job_state`. The jobs run in their own `jobs` container (`deploy/jobs.sh` keeps `scheduler.sh` and the supervisor alive), so a website deploy never stops a job; `deploy.sh jobs` moves that container to new job code when no long job runs (see `docs/JOBS.md`).
2. In `/opt/finlit/.env.aws` make sure the fund loads are on if you want them: `FUND_LOADS_ENABLED=1` (now on by default and ignored if set to 0; the status used to show the fund jobs as `disabledByConfig`, not overdue). Optional knobs: `BULK_CONCURRENCY` (1), `LIGHT_CONCURRENCY` (2), `JOBS_RESERVE_MB` (100).
3. Swap (for an existing server; `bootstrap.sh` does it on a new one, idempotently): `swapon --show | grep -q . || (sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab && echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-finlit.conf && sudo sysctl --system)`; check `free -m`.
4. After the restart, open `https://<site>/api/jobs/status`: `supervisor.alive` true within a minute; `healthy` turns true once the catch-up has run (technicals first, then the nightly chain, one bulk job at a time). Check `disabledByConfig`.
5. In the admin Console > Data health the green/red "Background jobs" box is the same information. Alerts arrive by email to the admin account(s).
6. `docker compose exec jobs python -m finlit.worker supervise --dry-run` prints what is due and why without starting anything. Job logs: `docker exec finlit-jobs-1 tail -n 50 /tmp/job-<name>.log`.


## Sector pages: the NSE data folder and the sector output (see `docs/SECTORS.md`)

The app container mounts two host folders (read-write; one container runs both the website and the job):

| Host folder | In the container | What it holds |
|---|---|---|
| `/opt/finlit/data/nse` | `/data/nse` (`SECTOR_NSE_DIR`) | NSE's daily files: `bhav_<year>.csv.gz`, `idx_<year>.csv.gz`, `ref/`, `amfi/` (about 240 MB, plus a 285 MB cache the job makes) |
| `/opt/finlit/data/sectors` | `/data/sectors` (`SECTOR_OUT_DIR`) | what the nightly job writes and the website reads: `releases/`, `current`, `last_run.json` |

One-time setup on the server (before the first deploy that has these mounts, otherwise Docker creates the folders owned by root and the app cannot write):
```bash
sudo install -d -o 1000 -g 1000 /opt/finlit/data/nse /opt/finlit/data/sectors
```
Then upload the NSE folder and switch the job on (`SECTORS_ENABLED=1` in `/opt/finlit/.env.aws`): the exact steps are in `docs/SECTORS.md`, section "What the founder does, one step at a time". The sector job is off by default; the status shows it as `disabledByConfig`, never as overdue. Back up `/opt/finlit/data/nse` like any other data: it is the founder's copy, not rebuilt by anything.

## Putting back reports a prune removed (`restore-lost-reports.sh`, 22 Dec 2026)

The prune of 21 Dec 21:10:04 UTC (old code: top 500, no guard) removed the only stored report of about 1,936 companies loaded in the 30 days
before. The copy is `finlit-2026-12-21_210834.dump` (pg_dump started 90 s before the prune; its snapshot is taken at its start), on the other
server only; the fallback is `finlit-2026-12-20_204417.dump`. The script runs inside the backup container; the exact commands are in its header.

- **The host first (23 Dec 2026):** before anything is read from a dump or written, `check` and `run` print the host's MemAvailable and swap,
  then refuse:
  - outside the quiet gap 16:00 to 17:30 UTC (21:30 to 23:00 IST). `FORCE=yes` overrides the time only, and says so;
  - when the host has under 400 MB available (`MIN_AVAIL_MB`), with no override;
  - while a long job (bulk or audit class) is running, read from the database's `job_runs` (never from the site), with no override.
  The script, and every `pg_restore` and `psql` it starts, then runs at the lowest CPU priority, and in the idle disk class where `ionice` exists.
  The database server's own work isn't lowered by that: the gap and the two refusals are the protection. (On 23 Dec about 01:30 UTC the site
  stopped answering on a swapping host; a scratch restore reads the dump twice and writes the table and its WAL, so it waits for a quiet host.)
- **Which dump:** the newest whose name (its UTC start) is strictly before the cutoff (default `2026-12-21T21:10:00Z`). A later dump is never used.
- **check:** lists the dumps here and on the other server (`OFFSITE_DUMPS`, from `backup-offsite.sh status`). If the dump to use is only there,
  it prints the room needed (the dump plus twice the snapshots table) against the free disk and the exact command, then stops:
  `bash /opt/finlit/src/finlit-platform/deploy/aws/backup-offsite.sh fetch finlit-2026-12-21_210834.dump`. With the dump here, it prints the
  dump's snapshots table data size, then (only with twice that free) restores that table into a scratch database **on this same server**
  (dropped on exit). It reports per lost company whether the dump holds its summary and when it was built, by group (statements in the FinEdge
  capture or not) and rank band (500 or less, 501 to 2,500, above 2,500), plus the companies left out because they are not listed now. `check`
  never writes to the live database.
- **Scope:** only companies listed now (in `companies`, with a successful load in the last 30 days). Delisted, merged and removed symbols stay out.
- **run** (`CONFIRM=yes`): adds the rows with `INSERT ... ON CONFLICT DO NOTHING`, in one transaction. Each wanted row is classed: added and equal
  to its copy (etag and body md5), added but different, kept (a row stored meanwhile, listed with its count), or missing. Any different or missing
  row rolls the whole transaction back. The live rows are read again after the commit. `REMOVE_DUMP=yes` deletes the fetched dump only after
  that, and only if it is named in `OFFSITE_DUMPS`.
- **Prices too:** the prune deleted each dropped company's report and its rows in `price_daily` together. Nothing else went per company: the
  score row stays, the page facts were kept in `seo_facts`, and the other tables are thinned by age, as they still are. Each restored `price`
  section holds the daily series the report was saved with, which is what `save_snapshot` wrote to `price_daily`. So in the same transaction,
  its last 500 days go back insert-only, classed the same way: a day stored meanwhile is kept, a day that differs rolls everything back. Until
  then, a report save puts them back only when that company is rebuilt.
- **A second prune** (22 Dec, old code): its copy is `finlit-2026-12-22_165142.dump`. Name it outright with `DUMP=` and that prune's start as
  the cutoff. Restore the newer dump first, so a company both prunes touched gets its newer report.
- **When:** `run` only after #2206 is live in the jobs container. Otherwise the next prune (old code) removes the restored companies outside the
  top 2,500 again. Not across the 20:30 UTC nightly backup, whose offsite step thins the backups folder.
- **After 29 Dec:** offsite thinning (7 days there) removes the 21 Dec dump from the top folder. Both pre-prune dumps are hard-linked in
  `/srv/finlit-backups/keep/` on the other server, with their `.sha256` files. `backup-offsite.sh fetch` reads only the top folder, so copy the
  file and its `.sha256` from `keep/` to the top folder there first (`backup-offsite.sh` is not changed for this).

Tested by `test-restore-lost-reports.sh` (CI, platform-ci shard 0).

## Backups on another server (`backup-offsite.sh`, 11 Dec 2026)

The dumps are copies for recovery only, and they were the largest thing on the live disk that the site never reads (7 GB of 33 GB on 11 Dec 2026). Once
`BACKUP_REMOTE` is set, `auto-deploy.sh` copies every dump to the other server once an hour (also while deploys are paused), checks each copy's SHA-256 there,
and only then removes it here, always keeping the newest `BACKUP_LOCAL_KEEP` (2) here so a quick restore needs no network. The other server keeps 14 days
(`BACKUP_REMOTE_KEEP_DAYS`): the newest day up to 3 dumps, every earlier day only its newest; its newest dump is never removed. A copy there that no longer matches is never a reason to remove anything here: it is copied again.

Once, in this order (`ubuntu` on both servers):
1. Live server: `ssh-keygen -t ed25519 -N "" -C finlit-backup -f ~/.ssh/finlit_backup`, then `cat ~/.ssh/finlit_backup.pub`.
2. Other server: add that one line to `~/.ssh/authorized_keys`; `sudo mkdir -p /srv/finlit-backups && sudo chown ubuntu:ubuntu /srv/finlit-backups`.
3. AWS: the other server's security group lets port 22 in from the live server (its private address when both are in the same VPC).
4. Live server: `ssh -i ~/.ssh/finlit_backup ubuntu@OTHER_ADDRESS 'df -h /srv/finlit-backups'` (answers without a password; the host key is remembered).
5. Live server: add `BACKUP_REMOTE=ubuntu@OTHER_ADDRESS:/srv/finlit-backups` to `/opt/finlit/.env.aws`.
6. Live server: `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh offsite` (the first copy; then hourly by itself) and `... deploy.sh offsite status`.

Restore from the other server: `deploy.sh offsite fetch finlit-YYYY-MM-DD_HHMMSS.dump` (checked byte for byte), then `deploy.sh restore` with that name.
Checked by `deploy/aws/test-backup-offsite.sh` (CI).

## A backup in another region (`backup-region.sh`, task #667, launch step L1)

The bucket can be in AWS or with any provider that has an S3-compatible address. **Prefer another provider:** a bucket in the live server's own AWS account is lost with that account (closed, locked or
taken over), whatever its region.

Off until these are in `/opt/finlit/.env.aws` (names only here, never the values):

| Setting | What |
|---|---|
| `BACKUP_S3_BUCKET`, `BACKUP_S3_REGION` | the bucket and its region; the server's own region is refused |
| `BACKUP_S3_KEY_ID`, `BACKUP_S3_SECRET` | a key for that bucket alone, on AWS with `s3:PutObject` and nothing else. Cloudflare R2 has no write-only key: there a bucket lock keeps the copies from being deleted or overwritten |
| `BACKUP_S3_ENDPOINT` | only for another provider: its address, `https://...` without the bucket; `BACKUP_S3_REGION` is then the region it names (Cloudflare R2: `auto`) |
| `BACKUP_S3_PUBKEY` | to encrypt each dump first: the path of a public key file, or two with a comma between them (below). Without it the dump is sent as it is |
| `BACKUP_S3_PREFIX` (`db`), `BACKUP_S3_CLASS` (`STANDARD_IA`), `BACKUP_S3_MBPS` (10) | the folder, the storage class and the fastest upload in MB a second; the values in brackets are used when the line is missing |

`auto-deploy.sh` looks once an hour (also while deploys are paused) and sends the newest nightly dump that is not there yet, so one dump a day. S3 works out the SHA-256 of
what it received, refuses a copy that differs, and its figure is compared with the dump's here. Another provider gets the older `Content-MD5` for the same purpose, and the MD5 it answers with is compared,
because AWS's newer headers are refused or not documented there. AWS and R2 are also told to take a dump only if none of that name is there; no name is used twice anyway. **The script never deletes, overwrites, lists or reads anything there**: old
copies go by the bucket's own lifecycle rule. One upload carries at most 5 GB; a larger dump is refused with that reason, and the console says so.

- See it: `deploy.sh region-copy status`, and Console > Storage, "A copy in another place".
- Switch it off: remove the `BACKUP_S3_BUCKET` line. What is in the bucket stays.
- **Restore from the bucket:** the server never reads it, and on AWS its key cannot. Someone signed in to the provider's console downloads the dump there (the bucket > `db/` > the file), puts it into the
  `backups` volume of the server that is to be restored (`deploy.sh compose cp FILE backup:/backups/`), compares `sha256sum` with the line in
  `/opt/finlit/state/region-sent` (keep a copy of that file elsewhere too; the AWS console also shows the checksum, in base64), then `deploy.sh restore FILE`.

**Encrypted before it leaves (optional, `BACKUP_S3_PUBKEY`).** The dump is encrypted here with `gpg` for one or two public keys and stored as `....dump.gpg`; either private half opens it. So neither the provider
nor the server's own bucket key can read the copies.
- **Encrypted or not at all:** a missing, expired or wrong key file, a failed encryption, a dump read only in part, or too little disk stops the upload. The console says why, and it is tried again in an hour.
- The encrypted file needs the dump's size on the disk while it is sent. The disk must stay under 80% (`BACKUP_S3_DISK_PCT`) with 500 MB to spare. Afterwards only that file, `state/region-upload.tmp.gpg`, is removed.
- **Making the keys:** each key holder makes a pair on a computer of their own (`gpg --quick-gen-key NAME future-default default never`), exports the public half (`gpg --armor --export NAME`) into a file
  for the server, and keeps the private half (`gpg --armor --export-secret-keys NAME`) offline in two places. A private key found in a file here is refused.
- `deploy.sh region-copy status` shows each key's fingerprint: compare it with the key holder's (`gpg --fingerprint NAME`).
- **A copy of a private key is proved only by opening a file with it.** On the computer where it would be used, import the offline copy and open a real backup. GnuPG 2.4.8 of Ubuntu 26.04 (measured
  26 Dec 2026) can store an imported key wrongly when the path of its home folder is short, and then says "Bad secret key". The key and the backup are fine: import it again into a folder with a longer path
  (`mkdir -m 700 ~/finlit-backup-key-home-folder`, then `gpg --homedir` that folder), or on another version (2.4.4 of Ubuntu 24.04 was always right).
- **If every private half is lost, these copies cannot be opened by anyone.** Open one real copy with each key before relying on them, then once a year; the monthly restore test reads the dump here and does not prove this.
- Restore: a key holder runs `gpg -d FILE.dump.gpg > FILE.dump`; its `sha256sum` must equal the third word of the dump's line in `state/region-sent`. Then as above.
- Copies sent before it was switched on stay unencrypted until the bucket's own rule removes them.

Before it is switched on, the privacy notice must name the new place (`backend/tests/test_privacy_hosting_700.py` keeps the notice and the hosting in step). Checked by `deploy/aws/test-backup-region.sh` and
`backend/tests/test_storage.py` (CI).

## The monthly restore test (`restore-test.sh`, task #667)

Off until `RESTORE_TEST=on` is in `/opt/finlit/.env.aws`. Then, once a month between 21:35 and 22:05 IST, the newest dump is loaded into a scratch database with a name of its own, inside a
throwaway container with no network and no way to the live database. One table is loaded at a time, its rows are counted against what the dump holds, and it is emptied before the next, so the
disk needs room for the largest table only, not for the whole database. The table sizes are then compared with the live database's own row estimates. The scratch database goes with the container; the script
removes only a container that carries its own label.

**It starts only when all of this holds**, and otherwise tries again the next evening and says in the console what stopped it:
- 260 MB of memory available (`RESTORE_TEST_RAM_MB`), and the disk staying under 80% with 1.5 times the largest table plus 500 MB on it (`RESTORE_TEST_DISK_PCT`);
- no long job running, no move of the jobs container pending, and no deploy, rollback or restore running (it holds the deploy lock, so a deploy waits for it: about 15 minutes, at most `RESTORE_TEST_MAX_MIN`, 45);
- the database image is on the server already (it is never pulled).

While it runs it has at most 192 MB (`RESTORE_TEST_MEM_MB`) and half a processor, is the first to go if memory runs out, and ends itself when the disk or the memory gets short.

- See it: `deploy.sh restore-test status`, and Console > Storage, "Are the backups good?". By hand: `deploy.sh restore-test now` (only the month and the hour are not checked).
- Switch it off: remove the line, or `RESTORE_TEST=off`.
- **What it does not prove:** keys and indexes are created on the emptied tables, so it shows that their definitions are good, not that every row satisfies them. Measured figures: `docs/STORAGE.md`, "Backups".

Checked by `deploy/aws/test-restore-test.sh` (CI; with `REAL=1` in the real database image: a good dump passes, a cut-off one and one without a table's rows fail).
