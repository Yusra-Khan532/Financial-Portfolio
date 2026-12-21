# Task #892 fixtures: SYNTHETIC shareholding patterns (not a real company's filing)

Both exchanges and a company website refused this session's polite requests (20 Dec 2026): `https://www.bseindia.com/robots.txt`
answered 403 (Akamai "Access Denied"), `https://www.infosys.com/robots.txt` answered 403, and NSE's archive refuses FinLit's agent
in its robots.txt (seen by the filing-text job, C2 session, 20 Dec 2026). No real shareholding-pattern file was in the repository.

So these files are CONSTRUCTED in the layout SEBI prescribes for the quarterly shareholding pattern (LODR Regulation 31, Table I summary
and Table III public shareholders, with its column order III to VIII), for a made-up company "Example Industries Limited" (EXAMPLECO)
with made-up, internally consistent figures (500,000,000 shares; Mutual Funds 4,15,00,000 = 8.30%; Sub-Total (B)(1) 13.00%).
They test the reader's rules; they say nothing about any real company. The reader must be checked against a real filing before
the job's figures are shown to members (docs/OWNERSHIP.md, "Mutual funds apart from DII").

- `shp_2022_format.txt`   text as a PDF reader gives it, SEBI's 2022 format: (B)(1) Institutions (Domestic) > (a) Mutual Funds
- `shp_wrapped.txt`       the same, with the Mutual Funds label on its own line and its cells on the next (a PDF that wraps)
- `shp_pre2022.txt`       the older format: (B)(1) Institutions > (a) Mutual Funds/ UTI, nil cells left blank, FPIs inside (B)(1)
- `shp_view.html`         the exchanges' HTML view of the same 2022-format figures (one table row per category)
