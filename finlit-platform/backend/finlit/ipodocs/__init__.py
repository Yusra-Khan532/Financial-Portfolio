"""Task #927: the offer documents of an IPO (DRHP, RHP, prospectus), read inside FinLit. Only links are kept, never a PDF.

rules.py   names, approved sites, what a document's first page says; no network
remote.py  the careful fetch: approved https sites only, public addresses only, every redirect checked again
find.py    where links come from: the IPO record, the IPO calendar, SEBI's lists, the company's and the lead managers' websites
job.py     the job `ipo-docs`: adds links, checks them, keeps the list an administrator decides
api.py     /api/ipo-docs: which IPO has what, one IPO's documents, the PDF streamed from its source
"""
