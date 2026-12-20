-- Task #885 (FinLit AI plan A8, the "Order books and order wins" family): the order wins companies file with the exchanges, read by rules alone
-- (finlit/orders/rules.py; no outside AI model, nothing fetched) from the filings FinLit already stores: each feed_items row the line job kinded
-- "Order win" (finlit/filing_lines.py, task #793), its category, subject and opening text (lead). Written by the light job `order-wins`.
--
-- order_win: one row per such filing (feed_id, unique). A figure is kept only where the filing's own words state it, with the quote it came from
-- (*_quote, the sentence of the subject or the opening text; an ellipsis marks a cut); a figure not stated stays NULL and its reason is kept
-- beside it (*_why). Nothing is estimated and nothing is converted between currencies.
--   status          order | not_order (an order FROM a tax, customs or appeal authority filed under the order category: status_why says so;
--                   kept so it is not read again, never shown as an order win)
--   value_num       the number as printed, in value_unit (crore, lakh crore, lakh, million, billion, or rupees when the whole amount is written)
--   value_currency  INR, USD, ... only when the filing names it (NULL with value_currency_why when it writes "120 crore" alone)
--   value_cr        rupees crore, for an INR amount only, by the arithmetic of the stated unit (NULL with value_cr_why otherwise)
--   value_qualifier the word before the amount as written ("over", "about", "up to"); value_basis the tax basis as written ("excluding GST")
--   value_class     a size class the company itself names ("significant": Larsen & Toubro's practice), never turned into a figure
--   book_*          the order book when the same filing states it
--   counterparty, scope, period   who placed it, what it is for, the execution period, each as written
--   text_read       what was read: subject | opening text | subject and opening text (a row read from the subject alone is read again when
--                   the opening text arrives: from_lead); rules the rules' version (orders.rules.RULES: a change reads every row again once)
-- Size (estimate, not measured on the live feed): a few dozen order-win filings a day, about 10,000 rows a year, about 10 MB a year with the
-- indexes. Nothing is removed (docs/STORAGE.md): a filing removed from the feed by hand leaves its row (feed_id set to NULL, as insider_trade
-- does), with its own link, date and quotes.
CREATE TABLE IF NOT EXISTS order_win (
    id                   bigserial   PRIMARY KEY,
    feed_id              bigint      UNIQUE REFERENCES feed_items (id) ON DELETE SET NULL,
    symbol               text,
    company              text,
    filed                date        NOT NULL,
    link                 text,
    category             text,
    subject              text        NOT NULL,
    status               text        NOT NULL CHECK (status IN ('order', 'not_order')),
    status_why           text,
    value_num            numeric,
    value_unit           text,
    value_currency       text,
    value_cr             numeric,
    value_qualifier      text,
    value_basis          text,
    value_text           text,
    value_quote          text,
    value_source         text,
    value_why            text,
    value_currency_why   text,
    value_cr_why         text,
    value_class          text,
    value_class_quote    text,
    book_num             numeric,
    book_unit            text,
    book_currency        text,
    book_cr              numeric,
    book_text            text,
    book_quote           text,
    book_why             text,
    counterparty         text,
    counterparty_quote   text,
    counterparty_why     text,
    scope                text,
    scope_quote          text,
    scope_why            text,
    period               text,
    period_quote         text,
    period_why           text,
    text_read            text        NOT NULL,
    from_lead            boolean     NOT NULL DEFAULT false,
    rules                text        NOT NULL,
    read_at              timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS order_win_symbol_idx ON order_win (symbol, filed DESC, id DESC);
CREATE INDEX IF NOT EXISTS order_win_filed_idx ON order_win (filed DESC, id DESC);
-- The job's queue: the order-win filings, newest first (a partial index: a few dozen rows a day).
CREATE INDEX IF NOT EXISTS feed_items_order_win_idx ON feed_items (id DESC) WHERE line_kind = 'Order win' AND source = 'Exchange filing';

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON order_win TO finlit_api;
    END IF;
END $$;
