# WhatsApp alerts for paid members (the owner, in chat, 20 Dec 2026)

Source: the owner's chat messages (no workspace task; recorded on the workspace when done, as with #507). Setup and design: `docs/WHATSAPP.md`.

## Step 0: the request, word for word, one point a line

1. "some kind of alerts should be given into WhatsApp, like users WhatsApp as alert notifications or message"
2. "research the way how it can be done in a very free way to the lot of peoples without limit"
3. "alerts are being sent it to the our paid registered users. So there will be no, we are not doing that any kind of advertisement"
4. "currently we have not any kind of budget. So, and also not that much of peoples we have. So that's why we currently we want to send in free"
5. "the research about this by any automation, by any GitHub library, we can do that. Connect our WhatsApp like that"
6. "Build it with WAHA"
7. "I have the new SIM with the WhatsApp business installed, so we can continue with this."
8. "while creating the account of new of the user, we are also taking the mobile numbers of there. So it will we have already the mobile number data, so we can send those alerts on that number."

## Decisions (decide, do not ask)

| Decision | Why |
|---|---|
| WAHA Core, GOWS engine, image pinned `gows-2026.11.1`, compose profile `whatsapp`, 300 MB limit, no published port | Free (point 4), a GitHub project that links our own number (5, 6); GOWS needs no browser, so it fits the 2 GB server (measured 255 MB) |
| Opt-in by the member's own `START <code>`, STOP at once, paid plans only | Point 3 (paid members, no advertising) and the lowest ban risk for the new number (7) |
| Batched, paced, capped, nothing at night, never sent late | "Without limit" (2) is not possible safely on an unofficial gateway; caps are env settings the owner can raise |
| The bell stays the record; WhatsApp is an extra channel | A ban or logout loses nothing |
| Point 8: the sign-up mobile is the first, one-tap way to connect; it is used only after the member presses the button, never for every member at once | Messaging stored numbers unasked is what gets a number banned, and it needs the member's consent (DPDP); one tap keeps it as easy as asked |
| Off until the owner adds the keys and the profile | Secrets only in `/opt/finlit/.env.aws`; nothing on the live server changes with the merge |

## Checklist and evidence

| # | Point | Done | Evidence |
|---|---|---|---|
| 1 | Alerts as WhatsApp messages | yes | `whatsapp.py` `send_pending` + `compose`; channel `whatsapp`; tests `test_sender_batches_caps_and_waits_for_the_gateway` |
| 2 | Free, to many people | yes, within safe caps | no per-message cost (self-hosted); caps 20/member, 250/day, env-tunable |
| 3 | Paid registered users only, not advertising | yes | `is_paid` on connect and before each send; opt-in only; tests `test_opt_in_needs_a_paid_plan...`, lapsed plan case |
| 4 | No budget | yes | open-source WAHA Core on the existing server; no new service paid |
| 5 | A GitHub library / automation connecting our WhatsApp | yes | WAHA (github.com/devlikeapro/waha); Console > WhatsApp QR link |
| 6 | Built with WAHA | yes | compose service `waha`; client `Waha`; webhook HMAC verified against the real image |
| 7 | The new WhatsApp Business SIM | ready | `docs/WHATSAPP.md` steps 1-5: keys, profile, deploy, scan the QR with that phone |
| 8 | Send to the mobile taken at sign-up | yes, one tap | `POST /api/me/whatsapp/use-mobile` (checks the number is on WhatsApp, welcome message, cap of new chats a day); card button "Send my alerts to +91 ••••5678"; test `test_use_the_sign_up_mobile_with_one_tap`; shots `alerts-mobile-*` |

Screenshots (all 4 views: desktop and phone, light and dark): `docs/tasks/whatsapp-shots/`.
