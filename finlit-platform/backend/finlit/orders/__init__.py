"""Task #885 (FinLit AI plan A8, the "Order books and order wins" family): the order wins companies file with the exchanges, read by rules alone
from the filings FinLit already stores (feed_items: the exchange's category, subject and opening text; no outside site, no outside AI model).

  rules.py  pure: one filing's text -> the order's value, currency and unit, counterparty, scope and execution period, each only where the
            filing's own words state it, each with the quote it came from, and a reason for every blank (tested)
  job.py    the light `order-wins` job: the filings the line job (finlit/filing_lines.py, task #793) kinded "Order win", newest first, resumable
  api.py    GET /api/orders/{symbol} and GET /api/orders (an industry's or the market's latest), read by FinLit AI's get_order_wins
"""
