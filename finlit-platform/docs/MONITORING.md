# Monitoring: knowing at once when the site or an API goes down

Owner's request of 24 Nov 2026: if the website or an API stops working, we must know at once (email), see it on a status page and in the admin
console, and test how the site holds up under load. Four layers do this, each catching what the others cannot.

| Layer | Runs where | How often | Catches | Tells you by |
|---|---|---|---|---|
| **Gatus** (uptime checker) | on the server, next to the site (`gatus` container) | every minute (heavier pages every 5 min) | a page or API that stops answering, answers wrongly, or answers slowly; the jobs going unhealthy; the export lock opening | email on failure and on recovery (Resend); `/status`; Console → Monitoring |
| **Outside check** (GitHub Actions) | GitHub's machines, outside AWS | every 5 minutes | the whole server, Caddy, DNS or Cloudflare being down (Gatus cannot email if the server itself is down) | email (or a GitHub issue "Site down"); Console → Monitoring |
| **Uptime Kuma** (optional) | on the server (`uptime-kuma` container, switched on by choice) | every 1-5 minutes | the same things as Gatus, plus certificate expiry, the team workspace; its own dashboard and many alert channels (email, Telegram, WhatsApp via services, Slack) | its own dashboard and alerts; link in Console → Monitoring |
| **k6 by Grafana** (load test) | GitHub's machines | smoke every night 02:31 IST; fuller test Sunday 23:41 IST | the site getting slow or erroring when several people use it at once | the GitHub run (red when a limit is missed); Console → Monitoring |

The jobs' own health (`/api/jobs/status`) is already watched by the site; Gatus adds an email when it turns unhealthy.

## What each alert means and the first steps

- **"FinLit check failed: Home page / Site health (API)"** (Gatus) or **"FinLit is DOWN (outside check)"**: visitors cannot use the site.
  1. Open https://finlitventures.com/api/health. If it answers `{"ok":true,...}` the site is back (since 11 Dec 2026 a deploy no longer restarts the site in front of visitors; see below).
  2. If not, in the server window (prompt `ubuntu@ip-`): `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose ps` — every service should say `Up` / `healthy`.
  3. Then `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose logs --tail=80 app` and send the last lines.
- **Only the outside check fails, Gatus is fine**: the server works but the path to it does not (Cloudflare, DNS, AWS network). Check Cloudflare's dashboard.
- **"Company report data / Mutual fund page data / News and filings / Stock screener data"**: the site is up but one data area fails. Open the
  same link in a browser; the admin console's Data health tab and `/api/jobs/status` show which job feeds it.
- **Why the data checks used to go red, and what holds them now (11 Dec 2026, PR #1473 and the Superinvestors PR after it).** Measured causes:
  News and filings (44% good) read the whole `feed_items` table for one row (now `feed_kind_newest_idx`, migration 237: 8 buffers instead of
  17,394); Stock screener data (61%) compressed its 5 MB answer again for every ask (now compressed once per build, the `gz` field of the
  `universe:<level>` Redis hash); Mutual fund page data (69%) expired after 15 minutes while the check asks every 5 (now served at once past its
  ttl and rebuilt after the answer, kept 6 h, `mf:<version>:*` hashes); Superinvestors rebuilt its answer on the website's event loop (now in a
  worker thread, list and tracked tab rendered once per build). All of these are caches that rebuild themselves: nothing stored was removed.
  Home page and Company report data failed while a deploy restarted the website: /api/ping took 14.1 s during the 14:39 UTC deploy on 11 Dec, and
  during the 18:02 UTC deploy (d6708fc) a probe asking every second got no answer for 2 minutes (62 requests timed out at 60 s, the rest waited up
  to 55 s). **Fixed the same day: zero-downtime deploys** (`deploy.sh handoff_app`): a second website container (`app-b`) starts on the new build,
  must answer, and serves while `app` is replaced; Caddy picks whichever answers (Caddyfile: `lb_policy first`, health checks). A build that does
  not answer never reaches visitors (`app` is not touched). Tested on a real Docker engine with probes through Caddy (`deploy/aws/test-zero-downtime.sh`,
  CI): not one failed or held request across deploys, a broken release, rollbacks and `deploy.sh restart app`. The checks' limits are unchanged.
  **Round 2 (11 Dec, after the first handover deploy at 20:46 UTC: 0 of 1,084 requests failed, but right after the switch requests waited 14.5 s,
  then 5 s and 7.5 s):** a just-started process got visitors while its start-up warm-up held its one event loop. Now it reports ready only once warm:
  `/api/ping?ready=1` answers 503 until the warm-up (lists, then what the first visitors and these checks ask, asked in memory; then the collector's
  freeze) is done, at most 60 s after the start (`backend/finlit/ready.py`, `READY_MAX_S`). Caddy's health check and deploy.sh ask that address; plain
  `/api/ping` (the container's healthcheck) still means alive, and older builds ignore the query. A changed Caddyfile is reloaded into the running
  Caddy (its admin socket in its own volume) instead of a new Caddy container, and Caddy's `grace_period 5s` bounds a stop. The real-Docker test
  now holds each new process's loop 4 s at start and requires the slowest request under 2 s (without the gate: 3.9 s).
  **Measured live, 11 Dec (probe: one /api/ping a second through Cloudflare).** The deploy of 80e51e6 (handover, no gate yet, 21:59 UTC): 0 failed,
  but single requests held up to 36 s right after the switch. The deploy of the gate itself (06b0a81, 22:55 to 22:58 UTC) still ran the script the
  server had already read, once: 11 requests got Cloudflare 521 while that script recreated Caddy for the new Caddyfile (22:55:33 to 22:55:43), and
  requests were held up to 39 s and then 15 s because that older script retired one website container before the other was warm (a step the new
  `wait_app` waits for). How long a new process takes to be ready is not measured from outside; its log says it ("ready: start-up warm-up done
  after N s", `deploy.sh logs app`). Every later deploy runs the new script: the readiness wait, and a changed Caddyfile reloaded in place.
  **Round 3 (13 Dec 2026, task #712):** a CI run of the real-Docker test failed on one POST answered 503 by Caddy in 1.6 ms. Measured locally:
  3 POSTs in about 48 handovers (a website container stopped while Caddy still sent it requests; Caddy retries only GETs), and about 10 empty
  replies in 140 Caddyfile reloads (Caddy's own gap at the moment its old configuration shuts down; never a 5xx). Now each website container is
  marked as leaving and taken out of Caddy's service before it stops (`deploy.sh drain`, `ready.draining()`); after: 0 failed requests in 34
  handovers in a row (319,548 requests). The reload gap has no Caddyfile fix and is documented in `deploy/aws/README.md`.
- **A website restart without a deploy** (the same version, a gap of 15 s to 2 minutes): Docker restarts `app` only when its main process ends; the
  health check never restarts it (Docker only reports it). The causes that can end it: the out-of-memory killer at the 500 MB limit (since 11 Dec the
  site backend inside the container volunteers as the first victim and restarts by itself in 3 s, and the health check no longer starts a 23 MB
  Python process every 15 s), the console's "Restart site" button (recorded as `admin_restart` in `audit_events`), a crash, or a restart by hand.
  To see which one it was, in the server window: `docker inspect finlit-app-1 -f '{{.State.StartedAt}} restarts={{.RestartCount}} oom={{.State.OOMKilled}} exit={{.State.ExitCode}}'`
  and `sudo journalctl -k --since "1 day ago" | grep -iE 'out of memory|oom-kill|killed process'`. A planned restart is gap-free: `deploy.sh restart app`.
- **Website-wide stalls (every check slow at the same moment, /api/ping too; 11 Dec 2026).** The website answers on ONE event loop, so Python work
  on it holds every request. Measured locally with live-sized data and kept off the loop now (worker threads, one build at a time, answers rendered
  once per build; the bytes served are unchanged): the screens' cold check `/api/screener/selfcheck` (14 s held: one full frame per screen; now one
  shared frame), each screen worked out on demand (0.35 s), the screener list (0.5 s), the screener table's rows, the search list, the Superinvestors
  maps and the sector history, "What happened next" and playback (built once per release in a thread). The next longest holds were Python's full
  garbage collections (0.2 to 0.25 s with about 400,000 objects); after the start-up warm-up the website freezes what is alive (`gc.freeze`), freezes
  long-lived survivors every 10 minutes and does one full collection a day at 02:30 to 04:00 IST (`GC_FREEZE=on`, the default; `start` = the start-up
  freeze only; `0` = Python's default). **Where to look:** Console > Monitoring's data (`GET /api/admin/monitoring`, field `eventLoop`): `worst` is
  the longest hold since the website started, `recent` the last 20 holds of 0.5 s or more (kept in Redis `looplag:recent` for 7 days, so they survive a
  restart), each with when, seconds, the route being answered (its template, e.g. `GET /api/mf/{code}`, never values or the query) and the FinLit
  functions on the stack; `gcSeconds` marks a hold during which a full garbage collection ran; `gc` gives the collector's full runs of 0.1 s or more.
  A new heavy builder must run in a worker thread and call `looplag.off_loop("name")` first: the tests fail when it runs on the loop
  (`tests/test_loop_stalls_1211.py`, `LOOP_GUARD=strict`).
- **The server around the website (task #542 rework, 18 Dec 2026).** A slow moment the website did not cause itself (the 2 GB server short of
  memory and swapping, the disk busy with a database copy, the CPU throttled) left no trace a browser could reach. The website now reads the whole
  server's counters once a minute (`finlit/hostwatch.py`: `/proc/meminfo`, `/proc/vmstat`, `/proc/stat`, `/proc/loadavg`, `/proc/pressure/*`; files
  only, nothing on the server changes; off with `HOST_WATCH=0`) and keeps two days in Redis (`hostwatch:samples`). **Where to look:** the same
  `GET /api/admin/monitoring`, field `host`: `latest`, `worst` (each figure's highest value and its minute, `memAvailMbLowest` the least free memory),
  `minutesUnderPressure` and `recentPressure` (the minutes over `limits`: memory "full" 5%, disk "full" 20%, 200 pages a second swapped in, 20% CPU
  steal). Read `eventLoop` and `host` together: a hold in `eventLoop` is the website's own code; a slow minute with no hold but high `memFull`,
  `ioFull` or `swapInPerS` is the server around it. The last hour of samples (figures only) is also public in `GET /api/jobs/status`, field `host`,
  next to the disk figures in `system`.
- **"FinLit server is short of memory" / "FinLit server disk is almost full" (task #674, 22 Dec 2026).** The website mails the team's own mailbox
  (`finlit/hostalerts.py`; a check every 5 minutes on the samples above and one disk reading; nothing new runs and nothing on the server changes).
  - Memory: 10 of the last 15 minutes with under 100 MB available, or with every task waiting for memory 20% of the time. Over when at most 3 of the
    last 30 minutes were under 130 MB or at 10%. The `limits` above are not used: 51 of 60 minutes were over them on 22 Dec with pages served normally.
  - Disk: 82% full on 3 checks in a row (the disk ladder in `jobs/resources.py`). Over below 80%.
  - At most one alert a day for each cause, repeated the next day if it is still open, and one "all right again" mail.
  - `HOST_ALERT_EMAIL` in `.env.aws`: empty = the errors mail's fallback mailbox (`FEEDBACK_NOTIFY_EMAIL`), other addresses (commas), or `-` for no mail. `GET /api/admin/monitoring`, `host.mailAlerts`: what is open and
    when it was last mailed. A server that is down cannot mail: the outside check does that.
- **"Background jobs"**: a job is failing or overdue. Console → Data health and Console → Monitoring list it by name.
- **"Scores export link locked"**: `/internal/export/scores/dates` answered without a key. That is a security fault: check `EXPORT_KEY` in `.env.aws`.
- **k6 run red**: answers were slower than the limit (95% within 1.5 s from GitHub's US machines; the server is in Sydney, so about 0.4 s is distance); the summary also lists each page's p95 and max (`http_req_duration{page:...}`, 27 Dec 2026), which name the slow page. Only the overall limit decides red or green. Console > Monitoring shows them under the k6 reading ("By page"). A site that refuses the report (an older site that does not know the page figures yet) gets it again without them, and any refusal shows as a warning on the run
  or more than 1% failed. Open the run's summary artifact; compare with the previous week.
- **Recovery** emails follow automatically once checks pass again.

## Owner setup (once)

Alert email goes through **Resend's SMTP** (owner's choice, 24 Nov 2026): host `smtp.resend.com`, port `465` (TLS), username `resend`, password
= the site's existing `RESEND_API_KEY`, from **FinLit Alerts <alerts@finlitventures.com>** (finlitventures.com is the verified Resend domain),
replies to alerts@finlitventures.com (the outside check sets Reply-To; Gatus cannot set one). Recipient: `finlit.start@gmail.com`; add more,
comma-separated, in `ALERT_EMAIL_TO`. No new mail secret is needed, but a separate one is recommended (security checkup, 24 Nov 2026): create a
second Resend key with **Sending access** only, put it in `ALERT_RESEND_API_KEY` on the server (Gatus then uses it instead of the main key) and in
GitHub's `RESEND_API_KEY` secret and Uptime Kuma, so the monitoring tools never hold the site's main mail key. Secrets stay in `/opt/finlit/.env.aws` and GitHub's secrets, never in the
repository or chat.

Each step runs where it says: **server window** = the terminal whose prompt starts `ubuntu@ip-`; **browser** = your own browser.

1. **Server window.** Check the Resend key is there (prints only `1`, never the key): `grep -c '^RESEND_API_KEY=.\+' /opt/finlit/.env.aws`
2. **Server window.** Add the recipient: `echo 'ALERT_EMAIL_TO=finlit.start@gmail.com' | sudo tee -a /opt/finlit/.env.aws >/dev/null`
3. **Server window.** Make the console key and add it (prints nothing):
   `echo "MONITOR_INGEST_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" | sudo tee -a /opt/finlit/.env.aws >/dev/null`
4. **Server window.** Show that key once, to copy into GitHub in step 6: `grep -m1 '^MONITOR_INGEST_KEY=' /opt/finlit/.env.aws | cut -d= -f2-`
5. **Server window.** Start the checker and reload the app: `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose up -d gatus app`
   (every later deploy starts Gatus by itself).
6. **Browser.** GitHub → Yusra-Khan532/Financial-Portfolio → Settings → Secrets and variables → Actions → New repository secret:
   `MONITOR_INGEST_KEY` = the value from step 4; `RESEND_API_KEY` = the same Resend key as on the server (without it the outside check opens a
   GitHub issue "Site down" instead of emailing).
7. **Browser.** Check: Console → Monitoring lists the checks within two minutes; https://finlitventures.com/status shows them to everyone;
   GitHub → Actions → "Outside uptime check" → Run workflow, and the console then shows "Outside check: the site answered".

### Uptime Kuma (optional, about 150 MB more memory)

Address: **https://uptime.finlitventures.com** (a password in front, then Kuma's own sign-in).

1. **Server window.** Switch it on and set the console link:
   `printf 'COMPOSE_PROFILES=kuma\nKUMA_URL=https://uptime.finlitventures.com\n' | sudo tee -a /opt/finlit/.env.aws >/dev/null`
2. **Browser.** Cloudflare → finlitventures.com → DNS → Add record: type `A`, name `uptime`, the same IPv4 address as the main site.
3. **Server window.** Make the front-door password hash (choose a long password; the command prints only the hash):
   `docker run --rm caddy:2 caddy hash-password --plaintext 'YOUR-LONG-PASSWORD'`
4. **Server window.** Put the Caddy file in place, then open it and paste the hash over `PASTE_THE_HASH_HERE`:
   `sudo cp /opt/finlit/src/finlit-platform/deploy/aws/uptime-kuma/uptime.caddy.example /opt/finlit/caddy-extra/uptime.caddy && sudo nano /opt/finlit/caddy-extra/uptime.caddy`
5. **Server window.** Start Kuma and reload Caddy and the app:
   `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose --profile kuma up -d uptime-kuma && bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose up -d --force-recreate --no-deps caddy app`
6. **Browser.** Open https://uptime.finlitventures.com, sign in with user `admin` and the step-3 password.
7. **Browser.** First visit only: Kuma asks you to create its admin. Choose a user name and a different long password. That is Kuma's own sign-in.
8. **Server window.** Show the Resend key once, to paste into Kuma in the next step (prints only the key):
   `grep -m1 '^RESEND_API_KEY=' /opt/finlit/.env.aws | cut -d= -f2-`
9. **Browser.** Kuma → Settings → Notifications → Setup Notification: Notification Type **SMTP (Email)**; Friendly Name `FinLit alerts (Resend)`;
   Hostname `smtp.resend.com`; Port `465`; Security **TLS (465)**; Username `resend`; Password = the step-8 key; From Email
   `FinLit Alerts <alerts@finlitventures.com>`; To Email `finlit.start@gmail.com`; tick **Default enabled** and **Apply on all existing monitors**;
   press **Test** (an email should arrive), then **Save**.
10. **Browser.** Add the monitors: Kuma → Add New Monitor, one for each entry in `deploy/aws/uptime-kuma/monitors.json` (type, name, URL, interval,
    keyword where given), with the notification ticked. About five minutes for all eight. (Kuma's JSON backup import is deprecated, so they are
    typed in once.)
11. **Browser.** Console → Monitoring now shows "open Uptime Kuma".

Without Kuma everything else works; it is a second opinion with its own dashboard, not a requirement.

## Where things are

- Gatus checks: `deploy/aws/gatus/config.yaml` (add a check there; Gatus reloads the file by itself after a deploy).
- Site side: `backend/finlit/monitoring.py` — `/api/status/public` (names, up/down and recent record only; no addresses, errors or timings; cached
  30 s; 30 requests a minute per visitor), `/api/admin/monitoring` (admins: everything), `/api/monitor/ingest` (GitHub reports with `X-Monitor-Key`;
  only the listed fields are kept, in Redis).
- The public view leaves out every check in Gatus's `security` group (now "Scores export link locked"; `PRIVATE_GROUPS` in monitoring.py) and
  works out "Everything is up" from the shown checks only, so a broken lock is never announced to visitors; admins still see it in Console → Monitoring.
  The internal checks (groups `jobs`: "Background jobs", and `internal`: "Site health (API)") are admins only too (task #542): members and
  visitors see the services they use; an admin sees them on /status under "Internal checks (admins only)", from /api/admin/monitoring (`public: false`).
  Its 30-a-minute limit uses the site's shared Redis limiter (IPv6 counted per /64; if Redis is down the page still answers).
- Pages: `/status` (`frontend/src/pages/Status.tsx`, linked in the footer) and Console → Monitoring (`frontend/src/components/admin/Monitoring.tsx`).
- GitHub: `.github/workflows/platform-uptime.yml` (outside check), `.github/workflows/platform-load.yml` (k6), `scripts/monitor_report.py`.
- k6 scripts: `tests/load/smoke.js`, `tests/load/weekly.js` — public, read-only pages only; never sign in, never write. Run by hand:
  `k6 run -e BASE_URL=https://finlitventures.com finlit-platform/tests/load/smoke.js`.

## Next ideas

- Response-time history charts in the console (Gatus keeps them; a small chart per check).
- A Telegram or WhatsApp alert channel through Kuma for phone pings.
- Error tracking for the browser and the API (the site already collects browser errors, backend/finlit/clienterrors.py; a weekly digest).
- Database and disk alerts (free space under 15%, backup older than 26 hours) as extra Gatus checks on a small admin-only health endpoint.
