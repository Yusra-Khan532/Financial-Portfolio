-- Payments for the paid plans (31 Dec 2026, docs/PAYMENTS.md). Shipped OFF: the switch below, and no keys on the server. Only adds; nothing existing changes.
-- No card number, CVV, UPI ID or bank detail is ever stored: only the gateway's own ids, the amount and the kind of payment (card, upi).
CREATE TABLE IF NOT EXISTS billing_orders (
    id               bigserial PRIMARY KEY,
    ref              text        NOT NULL UNIQUE,                 -- what a member and the team quote: FL-XXXXXXXXXX
    user_id          uuid        REFERENCES users(id) ON DELETE SET NULL,   -- the payment record outlives a deleted account (books of account)
    email            text        NOT NULL,                        -- as it was when the order was made: the receipt's address
    name             text,
    plan             text        NOT NULL CHECK (plan IN ('mfetf', 'equity', 'combined', 'gold', 'platinum')),
    plan_name        text        NOT NULL,
    amount_paise     bigint      NOT NULL CHECK (amount_paise >= 100),
    currency         text        NOT NULL DEFAULT 'INR',
    mode             text        NOT NULL CHECK (mode IN ('test', 'live')),
    status           text        NOT NULL DEFAULT 'created' CHECK (status IN ('created', 'paid', 'part_refunded', 'refunded')),
    gateway_order_id text        UNIQUE,
    payment_id       text        UNIQUE,
    method           text,
    kind             text        CHECK (kind IN ('new', 'renew', 'upgrade')),   -- set when the plan was started by this payment; NULL: it started nothing
    period_start     timestamptz,
    period_end       timestamptz,
    prev_plan        text,                                        -- what the member had just before, so a refund can put it back
    prev_until       timestamptz,
    receipt_no       text        UNIQUE,
    receipt_sent_at  timestamptz,
    refunded_paise   bigint      NOT NULL DEFAULT 0,
    review           text,                                        -- why the team must look: duplicate, amount_mismatch, dispute, refund_failed, ...
    last_error       text,                                        -- the last failed attempt, in the gateway's words
    checked_at       timestamptz,
    ended_at         timestamptz,                                 -- the plan was ended early (a refund)
    cancelled_at     timestamptz,                                 -- the member said they will not renew; the plan runs to period_end
    paid_at          timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS billing_orders_user ON billing_orders (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS billing_orders_new ON billing_orders (created_at DESC);
CREATE SEQUENCE IF NOT EXISTS billing_receipt_seq;

-- One row per webhook event: a second delivery of the same event is answered and does nothing. The payload is not kept (it can hold a UPI ID or a phone number).
CREATE TABLE IF NOT EXISTS billing_events (
    event_id     text PRIMARY KEY,
    event        text        NOT NULL,
    order_ref    text,
    result       text,
    received_at  timestamptz NOT NULL DEFAULT now(),
    processed_at timestamptz
);

CREATE TABLE IF NOT EXISTS billing_refunds (
    id                bigserial PRIMARY KEY,
    order_id          bigint      NOT NULL REFERENCES billing_orders(id),
    gateway_refund_id text        UNIQUE,
    amount_paise      bigint      NOT NULL CHECK (amount_paise > 0),
    reason            text        NOT NULL CHECK (reason IN ('duplicate', 'billing_error', 'technical', 'law', 'gateway')),   -- the refund policy's own cases; gateway: made outside FinLit
    note              text,
    status            text        NOT NULL DEFAULT 'asked' CHECK (status IN ('asked', 'pending', 'processed', 'failed')),
    end_plan          boolean     NOT NULL DEFAULT false,
    asked_by          text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS billing_refunds_order ON billing_refunds (order_id);

INSERT INTO feature_flags (name, enabled) VALUES ('payments', false) ON CONFLICT (name) DO NOTHING;
