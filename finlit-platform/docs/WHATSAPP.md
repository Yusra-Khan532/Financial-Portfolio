# WhatsApp alerts (owner's chat request, 20 Dec 2026)

Members on a paid plan can get their alerts on WhatsApp as well as in the bell. FinLit sends them for free through **WAHA** (WhatsApp HTTP API,
Core edition, GOWS engine), a gateway on our own FinData server (fdp-1, below) that is linked to FinLit's own WhatsApp number like WhatsApp Web. There is no per-message
fee and no Meta account. The trade-off: WhatsApp does not officially allow automated use of an ordinary number, so it **can ban the number**. The design
keeps that risk as low as it can, and the bell (and e-mail where chosen) always keeps every alert, so a ban loses nothing.

| How the ban risk is kept low | Where |
|---|---|
| A dedicated SIM/number used only for FinLit alerts (never the founder's personal number) | the owner |
| Opt-in only, two ways. (a) **The sign-up mobile, one tap** (owner, 20 Dec 2026: every member gives a mobile at sign-up, `users.mobile`): the Alerts page offers "Send my alerts to +91 ••••5678"; the press is the member's consent; the server checks the number is on WhatsApp, sends one welcome message (with STOP) and connects it. At most `WHATSAPP_NEW_DAILY` (20) such new chats a day, since first messages are what WhatsApp watches most. (b) `START <code>` sent from any WhatsApp (for another number); the code works once, for 24 hours. Members are **never enrolled without asking**: messaging every stored number unasked is the quickest way to get the number banned, and consent is needed for it under India's data-protection rules | `me_use_mobile`, `handle_message` |
| Paid members only (any plan but Free), checked on connect and again before every send | `is_paid` |
| STOP from WhatsApp or Disconnect on the Alerts page ends it at once | `STOP_RE`, `DELETE /api/me/whatsapp` |
| One message per member per run, up to 5 alerts in it ("+N more in your bell"); typing shown first; a random 3-8 s gap between members | `send_pending`, `compose` |
| Caps: 20 messages a member a day, 250 in all a day (`WHATSAPP_MEMBER_DAILY`, `WHATSAPP_DAILY_CAP`); alerts older than a day are never sent late; nothing between 23:00 and 07:00 IST | job `whatsapp-send` |
| No reply to strangers: messages from numbers that are not connected get no answer, except a single "code not valid" reply at most once an hour | `handle_message` |

## How it fits together

```
member's alert fires -> notifications row (bell)  --(job whatsapp-send, every 5 min)-->
    https://data.finlitventures.com/wa-gw  (fdp-1: Caddy -> waha:3000) -> WhatsApp -> member
member sends START/STOP on WhatsApp -> WAHA on fdp-1 -> POST https://finlitventures.com/api/whatsapp/hook (HMAC-SHA512) -> whatsapp_links
```

**Where the gateway runs (25 Dec 2026).** Not on the live server: over an hour of its own readings it had 173-470 MB free (median 304) with
1.1-1.5 GB of swap in use, and the gateway needs about 255 MB. It runs on fdp-1, the FinLit Data Platform server (Lightsail, 4 GB,
1.7-2.1 GB free), as the `waha` service of that repository's compose file, off unless its `.env` has `COMPOSE_PROFILES=whatsapp`
(`pranjal200701-commits/finlitdata`, decision D312, SETUP section O). Caddy there publishes it at `/wa-gw/` only to requests that Cloudflare
says come from the live server (54.253.190.17), and the gateway also checks `WAHA_API_KEY`; anyone else gets 404. FinLit needs no code change,
only `WAHA_URL=https://data.finlitventures.com/wa-gw`. The `waha` service in this repository's `deploy/aws/docker-compose.aws.yml` stays for a
bigger server later; **never add `whatsapp` to the live server's `COMPOSE_PROFILES`**.

* An alert is sent on WhatsApp when the member ticked **WhatsApp** on it, or, with "automatic alerts" on (the default), when it is an automatic
  alert (portfolio, saved screens, baskets: notifications of kind `alert`, `screen`, `basket` with no alert of the member's own behind them).
  System and Learn/World notes never go to WhatsApp.
* Tables (migration 309): `whatsapp_links` (one row a member: code, state pending/active/stopped, chat id, number when WhatsApp shows it, the
  "automatic alerts" choice, the last notification considered) and `whatsapp_log` (every message in/out and every gateway status, 30 days).
* Console > WhatsApp shows the gateway's status, the QR while it waits for a scan, the counts of the last 24 hours, and Start / Stop / Log out /
  "Send me a test" (to the administrator's own connected WhatsApp only).

## Switching it on (the owner, one step at a time, in the quiet gap 21:30-23:00 IST)

Nothing changes until these steps are done; until then the Alerts page does not show WhatsApp at all. First, the fdp-1 change
(finlitdata PR #273) must be merged and deployed there: on fdp-1, `grep -c wa_gw /opt/fdp/src/deploy/caddy/Caddyfile` prints 3 or more.

1. **Live server (`ubuntu@ip-...`)**: show which WhatsApp settings exist already, names only, never values:
   ```bash
   sudo grep -oE '^(WAHA_[A-Z_]+|WHATSAPP_[A-Z_]+|COMPOSE_PROFILES|BACKUP_REMOTE)=' /opt/finlit/.env.aws
   ```
   If there is no `WAHA_` line, make the two keys and the address. The keys are made by `openssl` on the server and go straight into the file:
   ```bash
   printf 'WAHA_URL=https://data.finlitventures.com/wa-gw\nWAHA_API_KEY=%s\nWAHA_HOOK_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" | sudo tee -a /opt/finlit/.env.aws >/dev/null
   ```
   Undo: delete those three lines. `COMPOSE_PROFILES` must not contain `whatsapp` here.
2. **Live server**: copy the two keys to fdp-1 over the backup key's SSH login, without printing them (it prints `2`):
   ```bash
   R="$(sudo grep -m1 '^BACKUP_REMOTE=' /opt/finlit/.env.aws | cut -d= -f2- | cut -d: -f1)"; sudo grep -E '^WAHA_(API|HOOK)_KEY=' /opt/finlit/.env.aws | ssh -i ~/.ssh/finlit_backup -o BatchMode=yes "$R" 'sudo tee -a /opt/fdp/.env >/dev/null && sudo chmod 600 /opt/fdp/.env && sudo grep -c "^WAHA_\(API\|HOOK\)_KEY=" /opt/fdp/.env'
   ```
3. **fdp-1 (Lightsail browser SSH)**: switch the gateway on and open its route to the live server only:
   ```bash
   printf 'COMPOSE_PROFILES=whatsapp\nWA_GW_FROM=54.253.190.17\n' | sudo tee -a /opt/fdp/.env >/dev/null && cd /opt/fdp/src && sudo docker compose -f docker-compose.yml --env-file /opt/fdp/.env up -d waha caddy
   ```
   (If `/opt/fdp/.env` already has `COMPOSE_PROFILES`, add `,whatsapp` to that line instead.) Caddy restarts in about 2 seconds.
4. **Live server**: check the route, with the key (200) and as a stranger (404):
   ```bash
   K="$(sudo grep -m1 '^WAHA_API_KEY=' /opt/finlit/.env.aws | cut -d= -f2-)"; curl -s -o /dev/null -w 'with key: %{http_code}\n' -H "X-Api-Key: $K" https://data.finlitventures.com/wa-gw/api/sessions; unset K; curl -s -o /dev/null -w 'no key: %{http_code}\n' https://data.finlitventures.com/wa-gw/api/sessions
   ```
5. **Live server**: deploy as usual (`bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh`), so the app and the jobs read `WAHA_URL`.
6. **Browser**: Console > WhatsApp > **Start**. When the status says `SCAN_QR_CODE`, on the FinLit phone open WhatsApp Business > Settings >
   Linked devices > Link a device, and scan the QR on the page. The status turns `WORKING` and shows the number.
7. **Browser**: on Alerts, connect your own WhatsApp ("Send my alerts to ..." or a START code), then Console > WhatsApp > **Send me a test**.

To pause it: Console > WhatsApp > Stop (alerts keep going to the bell). To unlink the number: Log out. To remove it: STORAGE.md, 20 Dec 2026, and
finlitdata's SETUP section O (undo).

## If something goes wrong

* Status `FAILED` with reason `LoggedOut`: the phone unlinked it. Log out, Start, scan again.
* Status `FAILED` with reason `TemporaryBan` (or WhatsApp shows the number as banned): **do not re-link straight away**; wait out the ban, and
  lower `WHATSAPP_DAILY_CAP`. Members keep every alert in the bell.
* `UNREACHABLE` or HTTP 404/502: on fdp-1 `cd /opt/fdp/src && sudo docker compose -f docker-compose.yml --env-file /opt/fdp/.env ps waha caddy`
  (502: the gateway is not running; 404 from the live server: `WA_GW_FROM` is not 54.253.190.17, or Caddy was not recreated).
* START gets no reply and Console shows no gateway status rows: Cloudflare may challenge the gateway's POSTs to `/api/whatsapp/hook` from
  fdp-1 (54.66.237.222). Cloudflare > Security > Events shows it; add a WAF custom rule "Skip" for URI path `/api/whatsapp/hook` and that IP.
* The job `whatsapp-send` in `/api/jobs/status` ends `waiting` while the number is not linked; that is not a failure, the bell has every alert.

## Verified (20 Dec 2026, in the build sandbox)

Image `devlikeapro/waha:gows-2026.11.1` (`{"version":"2026.11.1","engine":"GOWS","tier":"CORE"}`), run with this repository's settings:
255.5 MiB of 300 MiB idle; 401 without the API key; the webhook it sent for `session.status` carried `X-Webhook-Hmac` (SHA-512 of the body) that
`finlit/whatsapp.py`'s check accepted. Linking a real number and sending to WhatsApp can only be checked on the server (the sandbox cannot reach
WhatsApp).

## Verified (25 Dec 2026, in the build sandbox, for the move to fdp-1)

The finlitdata compose file and Caddyfile of PR #273 were run with the real images. With the route open, `/wa-gw/api/sessions` returned 404
with no `Cf-Connecting-Ip`, with a wrong address (even with the key), with the value `closed`, on `/wa-gw/dashboard/` and on `/wa-gwX/`. The
live server's address returned 401 with no key or a wrong one, and 200 with the key (creating a session returned 201). With the route closed,
every request returned 404. The gateway used 255.8-257.6 MiB of 300 MiB. This repository's httpx client, with
`base_url=https://.../wa-gw`, called `/wa-gw/api/sessions`. The live steps above are still to be done.
