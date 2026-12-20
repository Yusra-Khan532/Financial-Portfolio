# Unlisted companies: the checked per-industry files

One file per deep document, `<doc_id>.json`, written by the A3 session (FinLit AI plan A12a). The `unlisted` job (task #791,
`backend/finlit/unlisted/files.py`) loads them into the tables `unlisted_company` and `unlisted_figure` every weekday night; the
Dockerfile copies this folder into the image. Shape:

```json
{"doc_id": "A-I-...", "checked_on": "2026-12-18",
 "companies": [{"key": "tata-asset-management", "name": "Tata Asset Management Private Limited", "cin": null,
                "basic_industry": "Asset Management Company", "ownership": ["private"], "parent": "Tata Sons Private Limited",
                "what": "one plain sentence", "aliases": ["Tata Mutual Fund"], "site": "tatamutualfund.com"}],
 "figures": [{"company": "tata-asset-management", "measure": "revenue_from_operations", "label": "Revenue from operations",
              "period": "FY2026", "period_end": "2026-03-31", "value": 1234.5, "unit": "rupees crore",
              "source_kind": "annual_report", "source": "Tata Asset Management, Annual Report 2025-26",
              "link": "https://...", "page": 12, "quote": "exact words from the source"}],
 "totals": [{"measure": "commercial_banks", "label": "Scheduled commercial banks", "period": "end-March 2025",
             "period_end": "2025-03-31", "value": 139, "unit": "banks", "source_kind": "regulator_table",
             "link": "https://www.rbi.org.in/...", "page": 3, "quote": "exact words from the source"}]}
```

`basic_industry` is NSE's name in `backend/finlit/data/nse_classification.json`. `ownership` is any of private, foreign_owned (a foreign
group holds the majority), government, cooperative, subsidiary_of_listed_group, ipo_candidate. `source_kind` is one of
listed_debt_results, offer_document, regulator_table, industry_body, mca_master, annual_report (only the company's own `site`, a bare
domain or an address; `website` is read too),
rating_rationale; the link must be on that kind's hosts (`backend/finlit/unlisted/store.py` HOSTS). A figure without value, unit, period,
period_end, quote or link is refused, and so is any price-based measure (market value, P/E, P/B, yield, share return): an unlisted company
has no share price. `totals` are the industry's official counts and totals (table `unlisted_industry_total`), from a regulator,
an industry body, an exchange or MCA only; a `totals` row with `"symbol": "<listed symbol>"` is a listed company's official figure the
report traces, and is not stored as an industry total. Units are kept as filed. More in `docs/finlit-ai/UNLISTED.md`.
