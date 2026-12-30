# Payments for the paid plans

FinLit's own payment page, with Razorpay processing the money behind it. Asked for by the owner on 31 Dec 2026: "payment should happen on our website page".
**Shipped off.** With no keys on the server and the `payments` switch off, nothing on the site changes for anyone.

## What a member sees

`/account/plan` (Choose) -> `/checkout?plan=gold` (FinLit's page: UPI or card) -> the bank's own step for a card -> `/checkout?order=FL-...` (how it went) -> a receipt by
email, at `/receipt/FL-...` and under Account > Payments.

The page never shows the payment company's name. It says "our payment partner", and the privacy policy should name the company before launch. Never write that FinLit processes payments itself.

## Rules

- **Price:** only `frontend/src/landing/goliveData.js`. The build writes `plan-prices.json` from it and the server charges that. The browser never sends an amount.
- **One payment, one year.** Nothing renews by itself. A plan can be renewed in its last 60 days; the new year starts when the old one ends.
- **An upgrade** costs the full price and starts at once; the time left on the old plan is not taken off, and the page says so before paying.
- **GST** is not charged (the company has no GST number). When it has one, the price line, the receipt and a tax invoice must be built before charging it.
- **A plan starts only** when Razorpay itself, asked by the server, says the payment is captured, for the full amount, in rupees. The page's word is never enough.
- **Refunds** only for the policy's reasons: paid twice, billing error, technical failure on FinLit's side, required by law. Console > Payments.
- **Cancelling** keeps the plan to its end and refunds nothing; there is no charge to stop.
- **Never stored or logged:** card number, CVV, expiry, UPI ID, bank account. Payment records stay when an account is deleted (books of account), without the link to the account.

## Modes

| Keys on the server | Switch `payments` | Who can pay |
|---|---|---|
| none | any | nobody |
| `rzp_test_...` | any | administrators and `PAYMENTS_TEST_EMAILS`, with test money. Never anyone else: a test card would give a plan for nothing |
| `rzp_live_...` without `PAYMENTS_LIVE=yes` | any | nobody |
| `rzp_live_...` with `PAYMENTS_LIVE=yes` | off | administrators |
| `rzp_live_...` with `PAYMENTS_LIVE=yes` | on | every signed-in member |

## Setting up test mode (secrets go only in `/opt/finlit/.env.aws`, never in chat or here)

1. Razorpay dashboard, Test mode: Account & Settings > API keys > generate. Put `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in the file.
2. Webhooks > add `https://finlitventures.com/api/billing/webhook`, with a long random secret, also put in the file as `RAZORPAY_WEBHOOK_SECRET`. Events: `payment.captured`,
   `payment.failed`, `order.paid`, `refund.created`, `refund.processed`, `refund.failed`, and every `payment.dispute.*`.
3. Optional: `PAYMENTS_TEST_EMAILS=a@example.com,b@example.com` to try it as an ordinary member.
4. Changing the webhook secret later: keep the old one as `RAZORPAY_WEBHOOK_SECRET_OLD` for a day.

Ask Razorpay support to confirm or switch on: Custom Checkout for the website, UPI QR on desktop (`flow: qr`, on request), UPI intent on phones, which PCI paperwork applies, and
whether their name must be shown.

## Not yet proven

Built and tested against a stand-in for Razorpay's server and its real browser script (31 Dec 2026). To be proven with test keys: a card payment with the bank's step and the way
back, the QR code, UPI apps on a real phone, a webhook, a refund. The failure fields of the way back are not clear in Razorpay's documents; the order's own page asks Razorpay instead.

## Before real payments (the owner's clear yes is needed)

INC-20A filed; the refund, terms and privacy pages live and naming the payment company; the texts that say "payments are not live yet" (Plans, account, legal pages, landing) changed,
`SHOW_PRICES` on; the plan table's "Notify me" buttons turned into "Choose"; every line under "Not yet proven" done.

## Where things are

`backend/finlit/billing/` (`conf` settings and who may pay, `prices`, `gateway` Razorpay's calls and signatures, `service` what a payment does, `api` addresses), migration
`365_billing.sql`, the payment page's own security header in `web.py` (`PAY_HEADERS`: that page alone may load Razorpay's script, and it loads no analytics), `frontend/src/billing/`,
`frontend/src/lib/billing.ts`, Console > Payments (`components/admin/PaymentsAdmin.tsx`). Tests: `backend/tests/test_billing.py`, `frontend/src/billing/*.test.*`. No background job.
