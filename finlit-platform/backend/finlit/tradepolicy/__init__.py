"""Task #884 (FinLit AI plan A8 gap): trade policy and tariffs, one row per official notice, linked to the industries its title names.

  families.py          the families (sources): DGFT's notifications, public notices and trade notices; CBIC's customs tariff notifications
                       (refused: its certificate chain does not verify); USTR and the EU Official Journal are the next step (docs/finlit-ai/TRADE-POLICY.md)
  hs_chapters.json     the checked mapping of an HS chapter to FinLit's Learn industries (only the chapters that map with certainty)
  industries.py        reads that mapping; HS codes and chapters to Learn industry doc ids
  store.py             trade_notice (one row per notice, never changed in place; a corrigendum is its own row linked to the notice it corrects)
                       and trade_source (each family's state)
  readers/dgft.py      DGFT's lists (https://www.dgft.gov.in/CP/?opt=notification, public-notice, trade-notice): every row parsed, HS codes and
                       chapters taken from the subject as published; a row without a number, a date or an official link is refused
  readers/cbic.py      CBIC: no reader; the refusal and its reason
  job.py               the nightly `trade-policy` job
  api.py               /api/trade-policy and /api/trade-policy/industry/{doc_id}

Describes only: what was notified and when. Never what it means for a stock.
"""
