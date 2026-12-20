# The Industry KPI registry (task #887, UPGRADE-PLAN.md L1a)

The registry says, for each NSE industry, which KPIs it is judged by, and gives every listed company of the industry a row per KPI for the last five
quarters. Each cell is either a figure with its document, page, date and the line it was copied from, or no figure with its reason. Never 0.00 for a
figure not filed; never a figure worked out by FinLit. Describes the companies' filings; not a recommendation.

## Where it lives
| Part | File | What |
|---|---|---|
| The registry | `backend/finlit/kpireg/registry.py` | per industry: NSE levels; per KPI: name, definition, unit, filed in, how read, reason when not filed, whether the regulator's format requires it |
| Rule readers (no model) | `backend/finlit/kpireg/bank_results.py` | banks: the analytical ratios of the SEBI results format (CRAR, CET1, % gross NPA, % net NPA, RoA), 3 quarters per filing |
| The model reader (task #763) | `backend/finlit/ask/kpis.py` | presentations and calls (CASA, NIM, PCR, credit cost, RoE...), table `company_kpis`; local rules for it: task #805 (PR #1798) |
| Table, reasons, job, routes | `backend/finlit/kpireg/service.py` | job `kpi-registry`; `GET /api/kpi-registry`, `/industry/{name or slug}`, `/company/{symbol}` (public, the same for everyone) |
| Storage | migration 324: `kpi_rule_values`, `kpi_rule_reads` | apart from `company_kpis`, so the model job never removes rule values |

## The reasons a cell is blank
| Code | Meaning |
|---|---|
| `due` | the quarter's results are not due yet (45 days after a quarter, 60 after 31 March) |
| `no_document` | FinLit keeps no results filing, presentation or call transcript of the company for the quarter |
| `not_kept` | the KPI is printed in a document FinLit does not keep for that quarter (CASA is in the presentation; only the results filing is kept) |
| `not_read` | the document is kept but not read for its KPIs yet |
| `not_printed` | read, and not printed (with the registry's reason); for a KPI the regulator's format requires, the blank is FinLit's (the line could not be read) |

## Row format (for the report table, the company page, B3's answer cards and D10's alerts)
`/api/kpi-registry/company/{symbol}` gives `company.kpis[<kpi id>]`, a list of five quarters, newest first; each item:
`{quarter, periodEnd, value, unit, period, basis, source: rules|filing, document: {kind, filed, page, link, title}, quote}` or
`{quarter, periodEnd, value: null, reason, why, document?}`. The industry table gives the same per company, plus `coverage`
(cells, filled, notFilled, byReason, byKpi, companiesWithAValue).

## Industries
Banks (pilot: Banks, Private Sector Bank, Public Sector Bank, Other Bank). Next, one pull request each with its coverage measured: IT, Pharma,
Cement, Autos and two-wheelers, Insurance, NBFC/HFC, Power, Telecom, Metals, FMCG, Chemicals, Realty, Capital goods, Airlines, Hotels, Retail.
