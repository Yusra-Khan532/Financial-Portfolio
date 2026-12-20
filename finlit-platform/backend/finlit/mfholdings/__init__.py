"""Task #892: mutual funds' share of each listed company, apart from DII, from its quarterly shareholding pattern (docs/OWNERSHIP.md).

  reader.py   the Mutual Funds line of Table III (Institutions (Domestic) > Mutual Funds), read by rules and checked by its own sums (pure)
  job.py      the nightly `mf-holdings` job (the filings in the feed, a strict polite fetcher, kept in alt_point series shp_mf:<SYMBOL>)
  api.py      GET /api/ownership/mutual-funds/{symbol}; the shareholding screen (holdings_screen.py) and FinLit AI read the same figures
"""
