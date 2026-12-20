# WhatsApp alerts (owner's chat request, 20 Dec 2026)

Members on a paid plan can get their alerts on WhatsApp as well as in the bell. FinLit sends them for free through **WAHA** (WhatsApp HTTP API,
Core edition, GOWS engine), a gateway on our own server that is linked to FinLit's own WhatsApp number like WhatsApp Web. There is no per-message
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
member's alert fires -> notifications row (bell)  --(job whatsapp-send, every 5 min)-->  WAHA (waha:3000) -> WhatsApp -> member
member sends START/STOP on WhatsApp -> WAHA -> POST http://app:8000/api/whatsapp/hook (HMAC-SHA512) -> whatsapp_links
```

* An alert is sent on WhatsApp when the member ticked **WhatsApp** on it, or, with "automatic alerts" on (the default), when it is an automatic
  alert (portfolio, saved screens, baskets: notifications of kind `alert`, `screen`, `basket` with no alert of the member's own behind them).
  System and Learn/World notes never go to WhatsApp.
* Tables (migration 309): `whatsapp_links` (one row a member: code, state pending/active/stopped, chat id, number when WhatsApp shows it, the
  "automatic alerts" choice, the last notification considered) and `whatsapp_log` (every message in/out and every gateway status, 30 days).
* Console > WhatsApp shows the gateway's status, the QR while it waits for a scan, the counts of the last 24 hours, and Start / Stop / Log out /
  "Send me a test" (to the administrator's own connected WhatsApp only).

## Switching it on (the owner, one step at a time, in the quiet gap 21:30-23:00 IST)

Nothing changes on the server until these steps are done; until then the Alerts page does not show WhatsApp at all.

1. **Server window (`ubuntu@ip-...`)**: make two random keys and add them, with the gateway address, to the env file. The keys are printed by
   `openssl` on the server and go straight into the file; they never go into chat or the repository.
   ```bash
   printf 'WAHA_URL=http://waha:3000\nWAHA_API_KEY=%s\nWAHA_HOOK_KEY=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" | sudo tee -a /opt/finlit/.env.aws >/dev/null
   ```
   Undo: delete those three lines from `/opt/finlit/.env.aws`.
2. **Server window**: add `whatsapp` to `COMPOSE_PROFILES` (keep anything already there, e.g. `COMPOSE_PROFILES=kuma,whatsapp`), and optionally
   `WHATSAPP_NUMBER=91XXXXXXXXXX` (the FinLit SIM's number with the country code, digits only; without it the number is read from the linked session).
   ```bash
   grep -n '^COMPOSE_PROFILES' /opt/finlit/.env.aws
   ```
   then edit that line (or add `COMPOSE_PROFILES=whatsapp` if there is none) with `sudo nano /opt/finlit/.env.aws`.
3. **Server window**: deploy as usual (`bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh`), or wait for the auto-deploy. It starts the
   `waha` container (300 MB limit; measured about 255 MB) and the app picks up the keys.
4. **Browser**: Console > WhatsApp > **Start**. When the status says `SCAN_QR_CODE`, on the FinLit phone open WhatsApp Business > Settings >
   Linked devices > Link a device, and scan the QR on the page. The status turns `WORKING` and shows the number.
5. **Browser**: on Alerts, Connect WhatsApp with your own account and send the START code from your own phone, then Console > WhatsApp > **Send me a test**.

To pause it: Console > WhatsApp > Stop (alerts keep going to the bell). To unlink the number: Log out. To remove it: STORAGE.md, 20 Dec 2026.

## If something goes wrong

* Status `FAILED` with reason `LoggedOut`: the phone unlinked it. Log out, Start, scan again.
* Status `FAILED` with reason `TemporaryBan` (or WhatsApp shows the number as banned): **do not re-link straight away**; wait out the ban, and
  lower `WHATSAPP_DAILY_CAP`. Members keep every alert in the bell.
* `UNREACHABLE`: the `waha` container is not running: `docker compose -p finlit -f deploy/aws/docker-compose.aws.yml --env-file /opt/finlit/.env.aws --profile whatsapp ps waha`.
* The job `whatsapp-send` in `/api/jobs/status` ends `waiting` while the number is not linked; that is not a failure, the bell has every alert.

## Verified (20 Dec 2026, in the build sandbox)

Image `devlikeapro/waha:gows-2026.11.1` (`{"version":"2026.11.1","engine":"GOWS","tier":"CORE"}`), run with this repository's settings:
255.5 MiB of 300 MiB idle; 401 without the API key; the webhook it sent for `session.status` carried `X-Webhook-Hmac` (SHA-512 of the body) that
`finlit/whatsapp.py`'s check accepted. Linking a real number and sending to WhatsApp can only be checked on the server (the sandbox cannot reach
WhatsApp).
