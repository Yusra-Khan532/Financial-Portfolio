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
- **Memory (2 GB RAM + 2 GB swap):** Postgres `shared_buffers` 256 MB (container limit 640 MB), Redis `maxmemory` 256 MB with `allkeys-lru` and no persistence (limit 320 MB), app limit 1200 MB, Caddy and backup 128 MB each. Limits are ceilings; swappiness is 10.
- **Ports:** only Caddy publishes 80 and 443. `app` (8000), `db` and `redis` are reachable only inside the compose network. The firewall allows 22, 80, 443. (Docker bypasses ufw for published ports, which is why nothing else is published.)
- **TLS:** `DOMAIN` empty = plain http on the server's address. `DOMAIN=example.com` = automatic https (Let's Encrypt, renewed by Caddy; certificates are kept in the `caddy_data` volume).
- **Real visitor address:** Caddy overwrites `X-Forwarded-For` with the address it saw; the app has `CLIENT_IP_HEADER=x-forwarded-for` and reads the chain from the right, skipping private (Docker network) addresses, so no `TRUSTED_PROXIES` is needed.
- **Databases:** PostgreSQL (TimescaleDB image, same as `docker-compose.yml`) and Redis run here. MongoDB stays in Atlas (`MONGO_URL`); without it the app still starts (blog/forms say "not connected").
- **Rollback:** each deploy keeps the previous image as `finlit-app:previous`. A rollback hands the website over without a gap, like a deploy, and moves the jobs container back only when it runs the build rolled away from (since 11 Dec 2026; before, every rollback restarted it, also the automatic one after a website deploy failed). An image from before the jobs container runs its jobs in the app container again.
- **Learn docs after a rollback (#910, 22 Dec 2026):** a process of an older release never writes over the Learn docs a newer release wrote (`finlit/learn/loader.py`: each release's first sighting is recorded in `flows_meta` `learn:releases`; a skip logs `learn docs: release X already wrote them; this process runs the older release Y and leaves them alone`). After a deliberate rollback, write them from the rolled-back build explicitly, once: `finlit compose exec jobs python -m finlit.worker refresh-learn-docs --allow-older-release` (or set `LEARN_DOCS_ALLOW_OLDER_RELEASE=1` in `.env.aws` for the rollback and remove it after). Never automatic.
- **Zero-downtime website deploys (11 Dec 2026, `handoff_app` in deploy.sh):** a deploy used to replace `app` in place, and for 14 s to 2 minutes nothing answered (the uptime checks went red at most deploys). Now: (1) `app-b` starts on the new build beside `app`, which keeps serving; it must answer `/api/ping` and `/api/health`, otherwise it is removed and `app` was never touched; (2) `app` is replaced while Caddy sends visitors to `app-b` (Caddyfile: `reverse_proxy app:8000 app-b:8000`, `lb_policy first`, active checks of `/api/ping` every 2 s, a refused connection skips that container for 5 s); (3) once `app` answers and Caddy has seen it, `app-b` finishes its requests (30 s grace) and is removed. At rest only `app` runs, so every `compose exec app ...` command works as before. `deploy.sh restart app` (for example after editing `.env.aws`) does the same; a changed `.env.aws` or compose setting is noticed by compose's config hash. Memory: the two websites overlap for 1 to 3 minutes (one more 500 MB ceiling; all ceilings together 3.1 GB against 2 GB of RAM plus the swapfile, 2 GB by default from bootstrap.sh). The real figure is read, never assumed: app-b starts only when the server's MemAvailable + SwapFree (`/proc/meminfo`, at that moment) holds app-b's whole ceiling (`APP_MEM_LIMIT`) plus `HANDOFF_RESERVE_MB` (300), 800 MB by default, so the overlap cannot run the server out of memory and Postgres is never the kernel's victim; with less free, `app` restarts in place as before and the log gives the figures. Check the swap: `swapon --show`. Migrations: each new build migrates when it starts, while the old one still serves, exactly as the jobs container has always run the previous build beside a migrated database, so a migration must keep working for the build before it (add, never rename or drop in the same release). The jobs container is never touched. `auto-deploy.sh` starts at most one website deploy every `AUTO_DEPLOY_MIN_GAP_MIN` minutes (15). Tests: `test-handoff.sh` (each decision, fake Docker) and `test-zero-downtime.sh` (real Docker, Caddy and probes), both in CI. **Readiness (round 2, 11 Dec 2026):** each new process answers `/api/ping?ready=1` with 503 until its start-up warm-up is done (at most 60 s, `READY_MAX_S`; `backend/finlit/ready.py`), and Caddy's health check and `wait_app` ask that address, so visitors never wait on a warming process; the container healthcheck stays on plain `/api/ping`. A changed Caddyfile is handed to the running Caddy (`caddy reload` through the admin socket `/config/caddy-admin.sock`, no network port), without a restart and with no 5xx (one known gap of Caddy's own, below); only a Caddy started from an older Caddyfile (no socket) is recreated once. `backup.sh` and the Caddyfile are now followed separately (`$STATE/caddyfile.sha`, `$STATE/backup_sh.sha`). **Draining (round 3, 13 Dec 2026, task #712):** a website container was stopped while Caddy still sent it requests, and now and then a POST that reached it in its last moment got Caddy's 503 within 1 to 3 ms, because Caddy retries only GETs once a connection is made (measured on a local Docker engine with the real files: 3 POSTs in about 48 handovers; one of them failed a CI run). Now `deploy.sh` marks a website container as leaving before it stops it (`drain`: the file `/tmp/finlit-draining` inside it; `ready.draining()`), its `/api/ping?ready=1` answers 503 with `"draining": true`, Caddy's health check takes it out of service (every 2 s, out after 3 failures), and only after `DRAIN_S` (10 s) is it stopped: `app` before it is replaced (step 2), `app-b` before it is retired (step 3). A mark left behind ends by itself after 5 minutes (`DRAIN_MAX_S`), a new container starts without one, and a build from before this change ignores it (its first deploy drains only `app-b`). After: 0 failed requests in 34 handovers in a row (319,548 requests from six probes at about 50 a second, GETs and POSTs, on the same local engine; it stopped at its time limit before round 35). **Caddy reloads:** a changed Caddyfile is switched on with no 5xx, but a request that reaches the old configuration in the very moment it shuts down is closed without an answer (about 10 in 140 reloads under heavy probes, each within milliseconds of Caddy's "servers shutting down; grace period initiated"). It is Caddy's own: Go's HTTP server drops a request it reads after its shutdown began, and Caddy on Linux gives each configuration its own listening socket; no Caddyfile setting avoids it, so the Caddyfile is reloaded only when it changed. `test-zero-downtime.sh` sets only such empty replies apart (at most 3, within 1 s of that line) and counts every other failure. An ordinary day was measured too: 60 POSTs 5 s apart (uvicorn closes an idle connection after 5 s, Caddy keeps one 2 minutes) all succeeded, so the keep-alive settings are unchanged.
- **Same-version restarts:** Docker restarts `app` only when its main process ends (the health check only reports; no autoheal). The site backend inside it is the first out-of-memory victim (`oom_score_adj` 1000, restarted by start.sh in 3 s), and the health check is a few bytes over bash instead of a 23 MB Python process.
- **Two app containers from one image:** `app` (website, research API, site backend; 500 MB) and `jobs` (job supervisor, on-demand report lane, commodity loop; 800 MB). A website deploy replaces `app` only (handed over through `app-b`); `jobs` moves only when the job code changed and no long job runs (`deploy.sh jobs`, `deploy.sh status` shows which job code it runs).

## Manual compose (normally use deploy.sh)
```bash
cd /opt/finlit/src/finlit-platform
ENV_FILE=/opt/finlit/.env.aws docker compose -p finlit -f deploy/aws/docker-compose.aws.yml --env-file /opt/finlit/.env.aws ps
```

## Memory settings (21 Dec 2026, memory headroom on the 2 GB server)

Postgres's and Redis's memory settings are read from `/opt/finlit/.env.aws`, and when a line is missing compose uses the value the server ran with before:

| env line | default (before) | what it is |
|---|---|---|
| `PG_SHARED_BUFFERS` | `256MB` | Postgres's own page cache: shared memory that the kernel cannot reclaim, so it is never in MemAvailable (`free -m` "shared") |
| `PG_EFFECTIVE_CACHE_SIZE` | `768MB` | only a hint to the query planner; no memory |
| `PG_WORK_MEM` | `8MB` | per sort or hash step of a query, only while it runs |
| `PG_MAINTENANCE_WORK_MEM` | `64MB` | VACUUM, CREATE INDEX, and each autovacuum worker |
| `PG_MAX_CONNECTIONS` | `60` | connection slots (each slot is a little shared memory; each open connection is one process) |
| `REDIS_MAXMEMORY` | `256mb` | Redis's ceiling (a cache: the oldest keys go first); it frees nothing below what Redis uses |

**Why the env file and not the compose file:** `deploy.sh` runs `up -d db redis caddy backup` on every deploy, so a value changed in the compose file would
restart the database at the next automatic deploy, whenever that falls. Merging this change restarts nothing: the resolved configuration is identical
(`backend/tests/test_memory_headroom.py`, and `docker compose config --hash db,redis` gives the same hashes before and after).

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
