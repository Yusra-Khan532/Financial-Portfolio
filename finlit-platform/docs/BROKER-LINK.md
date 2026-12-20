# Broker import, read-only (FinLit AI plan D14, task #816)

The plan: "a member links one broker account to bring in holdings only (never orders, never trading permission), first one broker; the holdings
feed D1's exposure answers and D10's brief; consent and removal in one click; nothing stored beyond the holdings. Needs the broker's developer
account (for the team)."

## Decisions (18 Dec 2026)
- **The first broker is Upstox.** Its developer API is free (FinLit has no budget; Zerodha's Kite Connect is paid), and FinLit already reads
  Upstox's market data (`UPSTOX_ACCESS_TOKEN`).
- **Nothing is stored for the link.** The broker's access token is used once to read the holdings and is never written anywhere (not the database,
  not Redis, not the audit log). The holdings wait 10 minutes in Redis, for this member only, and are read once.
- **The member checks every line before anything is added.** The holdings come back to the Equity portfolio page as a holdings CSV (ISIN,
  Instrument, Quantity, Average price) and go through the page's usual import of a broker file, its review and its notes.
- **Removal** is the portfolio's own Remove or Clear: the link keeps nothing to revoke. The broker's token ends with its day.

## The flow (`backend/finlit/brokerlink.py`, `frontend/src/portfolio/BrokerLink.tsx`)
1. Equity portfolio > Import ▾ > "Import: link Upstox, read-only", shown only while `GET /api/me/broker/status` says it is offered (the switch
   and the app's key and secret below).
2. The consent window lists what FinLit reads (the long-term holdings: ISIN, name, quantity, average buy price) and never reads or asks for
   (orders or trades, funds, margins or bank details, any permission to trade, the broker password). Continue: `POST /api/me/broker/upstox/start`
   (CSRF and Origin checked; plans with the Equity portfolio) makes a one-use state (10 minutes, this member) and opens Upstox's own sign-in page.
3. Upstox sends the browser back to `GET /api/me/broker/upstox/callback`: an unknown, used or another member's state is refused without asking the
   broker; the code is exchanged for the token, the holdings are read (`/v2/portfolio/long-term-holdings`, quantity plus yesterday's T1 quantity;
   a line without a valid Indian ISIN or with no quantity is left out and counted), the token is dropped, and the browser goes to
   `/holdings?broker=<nonce>`.
4. The page reads `GET /api/me/broker/import/<nonce>` (once; this member only) and imports it like an uploaded broker file.
   A link that brought nothing returns to `/holdings?broker_error=expired|declined|broker|not_offered|signed_out`, and the page says why.
5. The audit log records consent, a decline, a failure and a read (with the number of lines), never a holding or the token.

## For the team (one step at a time)
1. Create FinLit's app in Upstox's developer console (free), redirect address `https://finlitventures.com/api/me/broker/upstox/callback`.
2. Put its key and secret in the server's `/opt/finlit/.env.aws` as `BROKER_UPSTOX_API_KEY` and `BROKER_UPSTOX_API_SECRET` (never in the repo or
   chat), at the next restart in the quiet gap.
3. Console > Data health > Features: switch on `broker_link`, link a test account, check the review, then leave it on.
Until then nothing changes for members: the menu item does not show.

## Tests
`backend/tests/test_broker_816.py` (the switch and the app's keys, one-use state per member, the token never stored, one-time import, plans),
`frontend/src/portfolio/brokerLink816.test.tsx` (the consent words, Continue only, the CSV read by the page's import with quantity and price).
