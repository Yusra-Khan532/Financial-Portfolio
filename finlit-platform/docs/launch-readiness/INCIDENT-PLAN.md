# Incident plan (one page)

Task #670, launch pipeline L4 (the incident plan part; the move to Mumbai is the founder's decision and is not planned here). Written on 18 Dec 2026 from what the repository really has. What does not exist yet is listed under **Gaps**, not invented. Every command below is already in the repository; `tests/test_incident_plan_670.py` checks that the files, commands and addresses named here still exist.

**An incident** is any of these:
- the site or an API down, or slow for everyone;
- data shown wrong, or late, for many members;
- a background job failing for hours;
- a security event: break-in, leaked data or secret, defacement, takeover of an account.

**The rules hold during an incident too** (`finlit-platform/CLAUDE.md`):
- Never delete or overwrite data without a verified copy.
- Measure first.
- One reversible step at a time.
- Never stop or weaken a job.

The quiet gap (21:30 to 23:00 IST) applies to disruptive steps while the site still serves; when the site is already down, bringing it back comes first.

In the commands, `D` is `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh` and `A` is `bash /opt/finlit/bin/auto-deploy.sh`. They run in the server window (the prompt starts `ubuntu@ip-`).

## 1. Who is told, and how

| What tells us | How | Where to look |
|---|---|---|
| Gatus, on the server, every minute (`deploy/aws/gatus/`) | Email on failure and on recovery to `ALERT_EMAIL_TO` in the env file (docs/MONITORING.md) | `/status` (public), Console → Monitoring |
| Outside check, GitHub Actions every 5 minutes (`.github/workflows/platform-uptime.yml`) | Email; without the mail key, a GitHub issue "Site down". It catches the server, Caddy, DNS or Cloudflare being down | Console → Monitoring |
| The jobs' own health | `/api/jobs/status`, plus a Gatus email when it turns unhealthy | Console → Data health |
| A member | The feedback and contact forms | Console → Feedback |

The person who first sees it opens a task on the team workspace: title "Incident: what is wrong", the time first seen (IST), and the alert or screenshot. They add a note at every step. The workspace is the incident's timeline.

## 2. The first 15 minutes: see what is wrong

1. **Is the site up?** Open https://finlitventures.com/api/health. `{"ok":true,"version":"<commit>"}` means the site answers, and the version is the running commit. Then open `/status`, which shows which checks fail.
2. **Only the outside check fails, Gatus is fine:** the server works but the path to it does not. Look at Cloudflare's dashboard (DNS, proxy) and AWS's status.
3. **The containers:** `D status`. It shows:
   - the running commit and the previous one (the rollback target);
   - every container and its health;
   - memory (`free -h`, each container's use);
   - disk.
4. **Logs:** `D compose logs --tail=80 app`, then the same for `jobs`, `db`, `caddy` and `redis`. To follow live: `D logs app`.
5. **Memory and swap** (2 GB server). Look at:
   - `D status`;
   - Console → Monitoring, field `host` of `GET /api/admin/monitoring`: the least free memory, the minutes under pressure, swap-ins;
   - the public last hour in `GET /api/jobs/status`, field `host`.

   A website that restarted by itself: `docker inspect finlit-app-1 -f '{{.State.StartedAt}} restarts={{.RestartCount}} oom={{.State.OOMKilled}} exit={{.State.ExitCode}}'` and `sudo journalctl -k --since "1 day ago" | grep -iE 'out of memory|oom-kill|killed process'` (docs/MONITORING.md).
6. **Disk:** `D status` (section Disk). Auto-deploy cleans the build cache and unused images by itself at 78% full and once a day (`D clean` does it now).
7. **The last deploy:** `A status` shows:
   - the deployed commit and the last failed one;
   - whether deploys are paused;
   - the last log lines.

   The full log is `/opt/finlit/logs/auto-deploy.log`. If the trouble started at a deploy, the change is that commit's pull request.
8. **Slow for everyone:** Console → Monitoring, field `eventLoop`. A hold there is the website's own code; a slow minute with no hold but memory or disk pressure is the server around it (docs/MONITORING.md).
9. **Write down** in the workspace task: what is wrong, since when, what was measured, and which step comes next.

## 3. The standard moves (each reversible)

| Move | Command | Undo | Notes |
|---|---|---|---|
| Stop new deploys while you work | `A pause` | `A resume` | Nothing else changes. Pause **before** a rollback: after one, the next check would still deploy any newer green commit |
| Go back to the previous build | `D rollback` | `D rollback` again (it switches forward) | Gap-free (a second website container serves while the first is replaced). The jobs container goes back only when its job code changed |
| Restart the website, same version | `D restart app` | — | Gap-free handover (`app-b` serves meanwhile). Without server access: account menu → System controls → Restart site (recorded as `admin_restart`); that one leaves a gap of about a minute |
| Restart one other service | `D restart jobs`, `D restart redis` (or `caddy`, `db`) | — | `db`, `caddy` and `redis` interrupt visitors: quiet gap only, unless the site is already down. `jobs`: check `/api/jobs/status` first (no long job running) |
| Pause the heavy data loads | Account menu → System controls → Heavy data loads (30 min, 2 h or 12 h) | It ends by itself, or switch it back | A time-boxed pause the bulk and fund jobs honour (docs/JOBS.md). Never stop a job otherwise |
| Deploy an urgent fix now | `A now` (or `A force`: also moves the jobs container) | `D rollback` | `A skip-ci` deploys without waiting for the checks: an emergency only; it is logged |
| What visitors see while the website cannot answer | Automatic | — | After 90 s without an answer, Caddy shows "FinLit is updating" (pages) or a 503 JSON (API), and the page reloads itself (`deploy/aws/Caddyfile`, `handle_errors`) |

## 4. Restoring the database from a backup

**Only when data is lost or damaged, not for a code fault** (a code fault is a rollback). A restore erases everything written after the dump was made, and it stops the site while it runs.

**Before using a backup**, check it:
1. `D backups` lists the dumps with their time (UTC in the name). Choose the newest one made **before** the damage.
2. Every dump was already read back once when it was made: `backup.sh` keeps a dump only after `pg_restore --list` reads it. `D restore` reads it again before it erases anything.
3. A dump on the other server: `D offsite status` shows what is there. `D offsite fetch FILE` brings one back; its SHA-256 was compared when it was copied.
   - A dump in another region or with another provider, once that is switched on: `D region-copy status` lists what was sent. The server does not read it back; it is downloaded from the provider's console (`deploy/aws/README.md`, "A backup in another region").
   - Whether the newest dumps really restore: `D restore-test status`, or Console → Storage, "Are the backups good?" (monthly, once that is switched on).
4. Write down in the workspace task the chosen file, its time and what will be lost (everything written after that time).

**Restore:** `D restore FILE.dump`. It asks you to type `restore`, takes a safety backup of the current database first, stops the app and jobs, loads the file and starts them again. Then check `/api/health`, `/status` and a few pages. Delete nothing until the site is confirmed right.

## 5. A security incident: the extra steps

1. **Keep the evidence first.** Docker keeps only 3 × 10 MB of logs per container. Copy them off before any restart: `D compose logs --no-color > incident-YYYYMMDD.log`, kept on the server and copied to the other server. Admin actions are in the database table `audit_events`.
2. **Close the hole:**
   - roll back, if the cause is a deploy;
   - change any secret that may have leaked, in the env file (and in GitHub's secrets when the same key is there), then `D restart app`;
   - a lost authenticator: `python -m finlit.auth.cli reset-mfa --email ...` (docs/accounts-and-plans.md);
   - changing `ADMIN_PASSWORD` in the env file ends every session of the administrator account.
3. **Report it.** CERT-In must be told **within 6 hours** of noticing an incident (CHECKLIST.md section 3). From May 2027 the DPDP Rules also require telling the Data Protection Board and the affected members. The owner decides and sends these reports; the workspace task records when and what.

## 6. Telling members

- **`/status`** shows, by itself, which services answer, from Gatus. It does not carry a written message.
- During an outage, Caddy's "FinLit is updating" page is what visitors see.
- No other channel exists yet (see Gaps). When members' data is affected, the owner writes to them by email.

## 7. Afterwards: the incident note

Within two days, write `docs/incidents/INCIDENT-YYYY-MM-DD-short-name.md` (one past example: `docs/technicals/INCIDENT-2026-10.md`). Link it from the workspace task, then close the task. Each heading takes one line or a few:

```
# Incident YYYY-MM-DD: <what members saw, in one line>
Status: resolved | monitoring.  Seen: <time IST, by what>.  Resolved: <time IST>.  Members affected: <who, how many, how long; measured or "not measured">.
## What happened (timeline, IST)
## Cause (one plain sentence; how it was proved)
## What we did (each step and its result; what was removed, moved or restored, and where)
## Reports sent (CERT-In, DPDP Board, members: when and what; or "not needed, because ...")
## What stops it happening again (pull requests, tests, monitoring added)
## Open questions
```

## Gaps (do not exist yet)

- **No written status message or site banner.** `/status` is automatic (up or down only), and nothing lets the team post "we know, we are fixing it" to members. A small admin-set note on `/status` and a site-wide banner are to build.
- **No on-call rota, phone alert or second contact.** Alerts go by email to `ALERT_EMAIL_TO` only. Uptime Kuma (optional, its own alert channels) is off by default (docs/MONITORING.md).
- **Logs are kept only a few days** (3 × 10 MB per container) and on a server in Sydney. CERT-In asks for 180 days within India (CHECKLIST.md section 3, "Logs kept 180 days, in India").
- **The restore test is built but not switched on** (`deploy/aws/restore-test.sh`, task #667): it needs `RESTORE_TEST=on` on the server. Until it has passed there once, no live dump has been proved by a full restore.
- **The backups are in one region:** the off-server copy is in the same AWS region. The upload to another region is built (`deploy/aws/backup-region.sh`, task #667) and waits for the owner's bucket and key (PROGRESS.md, L1).
- **No "end every member's session" command.** Sessions end per account (password change, `revoke_all`), not for everyone at once.
- **No grievance officer or DPDP contact page** (CHECKLIST.md section 1), so members have no named place to report a data issue.
- **CERT-In reporting details** (who files, the form, the contact) are not written down in the repository.
- **Clock sync to NIC/NPL** (CERT-In) is still a step for the owner (CHECKLIST.md section 3).

## What this plan depends on

The deploy script's moves: `rollback`, `restart app` with the gap-free handover, `restore` with its safety backup, and `offsite`. On 18 Dec 2026 no `fix/deploy-*` pull request was open. The latest deploy changes, merged before this plan, keep these moves as described:
- #1726: hand over only when memory holds a second container;
- #1729: an in-place restart also retires a stranded `app-b`;
- #1737: a deploy may take up to 3 hours, for a slow backup.

If a later deploy change renames or removes one of these commands, update this page in the same pull request; the test above fails until it is.
