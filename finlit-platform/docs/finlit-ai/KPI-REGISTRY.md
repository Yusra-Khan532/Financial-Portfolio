# The Industry KPI registry (task #887, UPGRADE-PLAN.md L1a)

The registry says, for each NSE industry, which KPIs it is judged by, and gives every listed company of the industry a row per KPI for the last five
quarters. Each cell is either a figure with its document, page, date and the line it was copied from, or no figure with its reason. Never 0.00 for a
figure not filed; never a figure worked out by FinLit. Describes the companies' filings; not a recommendation.

## Where it lives
| Part | File | What |
|---|---|---|
| The registry | `backend/finlit/kpireg/registry.py` | per industry: NSE levels; per KPI: name, definition, unit, filed in, how read, reason when not filed, whether the regulator's format requires it |
| Rule readers (no model) | `backend/finlit/kpireg/bank_results.py` | banks: the analytical ratios of the SEBI results format (CRAR, CET1, % gross NPA, % net NPA, RoA), 3 quarters per filing |
| Rule readers of presentations (no model; A14) | `backend/finlit/kpireg/deck_results.py` | IT, pharma and cement: the KPIs these industries print in the investor presentation, the results press release (filed as the results) or the call; a row under a head of periods (one figure per head) or a single unambiguous figure for the document's quarter; units converted with `ask/kpis.unit_factor`, a plausible range per KPI, consolidated preferred, every drop counted |
| Generic operating figures (no model; A14) | `backend/finlit/kpireg/ops_results.py` | every company NO registry reader covers (by symbol, from `service.READERS` at run time): installed capacity, production, sales volume, capacity utilisation from its kept annual reports, presentations and results releases; quarter and year heads; one unit family per value (mt, mtpa, MW, MU, units, msf, kl, %), never converted across families; reader `ops-generic-1`, KPI ids `ops_*`, its own read log `ops_reads` (migration 331); route `/api/kpi-registry/ops/industry/{slug}`; the fact builder's `kpis` block for an industry the registry does not cover |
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
| `not_applicable` | the KPI is for another kind of company of the industry (persistency for a general insurer; anything for an insurance distributor) |
| `not_printed` | read, and not printed (with the registry's reason); for a KPI the regulator's format requires, the blank is FinLit's (the line could not be read) |

## Row format (for the report table, the company page, B3's answer cards, A14's charts and D10's alerts; agreed with B3 on 20 Dec)
- **One vocabulary:** a KPI id is the measure key of `company_kpis` (`ask/kpis.py`: casa, nim, gnpa, nnpa, pcr, credit_cost, car, cet1, roa, roe);
  the industry key is the one `kpis.INDUSTRY` uses (banks).
- `/api/kpi-registry/company/{symbol}` gives `company.kpis[<kpi id>]`, five quarters, newest first. A filed cell:
  `{id, kpi, label, quarter, periodEnd, period, periodKind: quarter, value, valueText ("1.24%"), unit (% | cr), basis (standalone | consolidated;
  annualised | not annualised), source (rules | filing), status: filed, checked: true, updatedAt, document: {kind, filed, page, link, title}, quote,
  src}` where `src` is A14's figure-source shape (docs/finlit-ai/SOURCES.md): {doc, url, page, date, kind}, checked by `learn/sources.check`.
  A blank cell: `{kpi, label, quarter, periodEnd, value: null, status: not_filed, reason, why, document?}`.
- `id` is `rules:<kpi_rule_values.id>` or `filing:<company_kpis.id>`, stable while the row stands.
- Every value kept is checked: a rule value is the line copied from its page; a model value passed task #763's check (quote and figure on the
  cited page).
- `/api/kpi-registry/industry/{slug}` gives the same per company, plus `coverage` (cells, filled, notFilled, byReason, byKpi, companiesWithAValue)
  and the registry's KPI definitions (`kpis`: id, name, definition, unit, filedIn, howRead, whenNotFiled, requiredByFormat).
- Inside the backend, the same through `finlit.kpireg.service.industry_table(conn, ...)` and `company_table(conn, symbol)`. Rows are stored in
  `kpi_rule_values` (migration 324) and `company_kpis` (migration 253).

## Industries
| Industry (NSE) | Levels | KPIs | Source of figures |
|---|---|---|---|
| Banks | Banks; Private Sector Bank, Public Sector Bank, Other Bank | casa, nim, gnpa, nnpa, pcr, credit_cost, car, cet1, roa, roe | rules (results filing: car, cet1, gnpa, nnpa, roa); task #763 reader (the rest) |
| IT - Software | IT - Software; Computers - Software & Consulting, Software Products | cc_growth, deal_wins, headcount, attrition, utilisation, geo_north_america, geo_europe, geo_india, vertical_bfsi | rules (`kpireg/deck_results.py`, reader `it-deck-2`: presentations, results releases, calls; vertical_bfsi from the revenue-by-vertical block, after the results filing's segment table); task #763 reader |
| Pharmaceuticals & Biotechnology | the industry; Pharmaceuticals, Biotechnology | us_revenue, na_revenue, india_revenue, rnd_spend, rnd_pct, anda_filed, anda_pending | rules (`deck_results.py`, reader `pharma-deck-4`, withheld until its audit); task #763 reader |
| Cement & Cement Products | the industry and its one basic industry | volume, capacity, ebitda_per_tonne, realisation, cost_per_tonne | rules (`deck_results.py`, reader `cement-deck-2`; cost_per_tonne the printed total, never a component's, else derived in service.derive_cost); task #763 reader |
| Insurance | Insurance; Life Insurance, General Insurance | life: solvency, expense_ratio, persistency_13m, persistency_61m, conservation; general: solvency, expense_ratio, combined_ratio, net_retention, net_commission, ronw (each KPI says which insurer it is for; others show `not_applicable`) | rules (IRDAI's results format, `kpireg/insurance_results.py`) |
| Finance (NBFC and housing finance) | Finance; NBFC, Housing Finance Company, Microfinance Institutions | gnpa, nnpa, car, pcr, lcr, debt_equity (for lenders; holding and investment companies show `not_applicable`) | rules (Regulation 52(4) ratios with the results, `kpireg/nbfc_results.py`) |
| Automobiles | the industry; Passenger Cars & Utility Vehicles, 2/3 Wheelers, Auto Dealer | vol_total, vol_pv, vol_cv, vol_2w, vol_3w, vol_tractor, vol_export, asp, ev_share | task #763 reader (quarterly; monthly sales reports are not in this table) |

| Power | Power and its five basic industries | capacity_mw, plf, generation_mu, renewable_share | task #805 local rules first, the capped model as fallback (presentations) |
| Telecom - Services | the industry; cellular and fixed line, infrastructure | subscribers, arpu, churn, towers | same |
| Ferrous Metals | the industry; Iron & Steel | steel_sales, steel_production, steel_ebitda_t, steel_capacity | same |
| Non - Ferrous Metals | the industry; Aluminium, Copper, Zinc | metal_production, metal_sales, nf_ebitda_t | same |
| Fast Moving Consumer Goods | the NSE sector and its industries | volume_growth, gross_margin, ad_spend_pct | same |
| Chemicals & Petrochemicals | the industry; Specialty, Commodity | capacity_utilisation, export_share | same |
| Realty | the industry; Residential, Commercial Projects | presales, collections, area_sold | same |
| Capital Goods | the NSE sector and its industries | order_book, order_inflow, book_to_bill | same |
| Airline | the basic industry (Transport Services) | passengers, load_factor, fleet | same |
| Hotels & Resorts | the basic industry (Leisure Services) | occupancy, arr, revpar, rooms | same |
| Retailing | the industry; Speciality, Diversified | stores, retail_area, ssg | same |

Every industry of UPGRADE-PLAN.md L1a is in the registry (`registry.PLANNED` is empty). Coverage is measured per industry from the live table
(`/api/kpi-registry/industry/<slug>` -> `coverage`) once the readers have run.

Not comparable across companies (each prints it on its own basis; read against the company's own past, never ranked or charted across companies; a card may show them side by side for companies the member names, each with its own definition and basis):
banks nim, pcr, credit_cost; IT cc_growth, deal_wins, attrition, utilisation, geo_north_america, geo_europe; pharma us_revenue, na_revenue, india_revenue,
rnd_pct, anda_filed; cement volume, ebitda_per_tonne, realisation (task #887, A14, 22 Dec 2026). The deep report's KPI trend chart draws the
first comparable one: IT headcount, pharma R&D spend, cement installed capacity.


Not comparable across companies in Autos and the ten group-5 industries (each company defines the measure for itself; read against its own
past, never ranked or charted across companies; the coordinator, 22 Dec 2026): autos asp, ev_share; telecom arpu, churn; steel steel_ebitda_t;
non-ferrous nf_ebitda_t; FMCG volume_growth, gross_margin, ad_spend_pct; chemicals capacity_utilisation; capital goods book_to_bill; hotels
occupancy, arr, revpar; retail ssg. Industry-standard measures stay comparable (plant load factor, airline load factor, renewable share,
export share, and the amounts and counts).


## Reader v3 (22 Dec 2026, from the live samples of the first v2 run)

The first live run of v2 (22 Dec, 10:01 UTC) read 44 bank filings and kept values from 13 (117 values). The main drop was "no column dates"
(48). `/api/kpi-registry/readers/sample` gave the page text, and v3 (`bank-results-3`, `insurance-results-3`, `nbfc-results-2`) adds:

- **Dates the PDF split over two lines** (`bank_results.split_dates`, used by `head_columns`): the day and month of each column on one line,
  the missing years on the next. The date line is the head's line with the most dates, and the years must match one for one, else nothing.
- **CET1 printed "Common Equity Tier (CET) 1"**, or scanned as "GET 1".
- **What is not a column:** a note in brackets ("(Refer Note 7)") and a dash between words ("Ratio - Basel II"). A dash between the label and
  its figures counts only when the row would otherwise have one figure too many.
- **Capital adequacy up to 150%:** a payments bank's is near 80 to 100%.

On the seven live sample pages (measured locally on their stored text) v2 kept 26 values and v3 keeps 48:

| Bank | v2 | v3 |
|---|---|---|
| ESAF | 0 | 12 |
| TMB | 3 (capital adequacy only) | 6 (adds CET1) |
| MAHABANK | 12 | 15 (adds CET1) |
| DHANBANK | 9 | 12 (adds RoA) |
| FINOPB | 2 | 3 (capital adequacy above 80% kept) |

Pages scanned with garbled figures (SBIN on 22 Dec), and pages that are not a results table (one of SURYODAY's), still give nothing: rules never guess a figure.

## Autos and the ten group-5 industries: rule readers (A13, `kpireg/deck_more.py`)

These are built on A14's presentation reader (`kpireg/deck_results.py`: `read_deck`, `Spec`). Each industry gets its own label set, and the
reader rules stay A14's:
- a row under a head of periods, one figure per head; or a single figure for the quarter the document reports on;
- the unit converted explicitly, with a value whose unit is not clear dropped;
- a plausible range for each KPI;
- consolidated figures preferred to standalone;
- every drop counted.

Readers: `autos-deck-1`, `power-deck-1`, `telecom-deck-1`, `steel-deck-1`, `nonferrous-deck-1`, `fmcg-deck-1`, `chemicals-deck-1`,
`realty-deck-1`, `capgoods-deck-1`, `airlines-deck-1`, `hotels-deck-1`, `retail-deck-1`. They read the results filing, the investor
presentation, the investor day and the call transcript (`DECK_KINDS`).

- **Matching by level:** a reader's companies are matched at the registry's first level. The entry is an NSE industry name, or
  `sector:<name>` (FMCG, Capital goods) or `basic_industry:<name>` (Airline, Hotels & Resorts) (`service._symbols`).
- **Unit words added to `deck_results._UNIT_WORDS`:** MW, GW, MU, BU, mt, kt, msf, million and lakh units, sq ft, units, nos, times, "(x)",
  and a lone rupee sign. The lone rupee sign comes last, so "Rs crore" stays one unit.
- **Change to `ask/kpis.UNITS`:** a per-tonne KPI printed with a bare rupee sign ("EBITDA/t (Rs)") reads as Rs per tonne, because the label
  says per tonne.
- **Skipped lines:** lines about growth, shares, guidance, plans or targets are skipped where they would pass for the KPI. A count is never
  read from a line naming money, and a rupee rate never from a dollar line.

## The M6 gaps (23 Dec 2026, from the nightly answer check's fails, #873)

- **Cost per tonne (cement, M6-04).** `cost_per_tonne` is the company's total operating cost per tonne as it prints it. When it does not print
  one, and one reader read both its realisation per tonne and its EBITDA per tonne from ONE document for ONE quarter, in one unit and on one
  basis, it is that realisation less that EBITDA per tonne (`service.derive_cost`): source `derived`, the basis says so, and the quote holds both
  lines with their pages. A printed figure always comes first. Realisation and cost per tonne stay **not comparable across companies**: the
  tonnes are cement only or cement and clinker, freight is in or out, and the figure is for grey cement in India or the whole group. A FinLit
  "revenue ÷ volume" would mix in other businesses, so none is made. A question naming the companies can still show each company's own figure
  side by side, each with its basis; a question asking for a ranking cannot.
- **BFSI share (IT, M6-11).** TCS and Infosys report their Reg 33 segments by industry vertical, so `vertical_bfsi` is that segment's share of
  the segments' total, from the results filing's segment table that the company-mix job keeps (#889, `company_segment_values`). It is taken only
  when the whole printed segment name is BFSI's ("Banking, Financial Services and Insurance", "BFSI", "Financial Services", "Financial services
  and insurance"); two rows in one filing that could each be it give none. For this KPI a results filing counts as read only once the segment
  reader has read it (`company_segment_reads`, kept in the read map as `seg:<link>`). Companies whose segments are places or service lines
  (Wipro, HCLTech) give the reason. The share in their investor presentation needs a deck reader spec (A14's reader).
- North America and Europe shares stay with A14's IT deck reader (`it-deck-1`). It had not run live when the gap was measured (0 files).

## Bank presentations (23 Dec 2026, #873 M6-05)

SEBI's analytical ratios in a bank's results filing have no CASA ratio, net interest margin, provision coverage ratio, credit cost or return on
equity. Banks print those in the quarterly investor presentation. Until now no rule reader read a bank's presentation, so the private banks'
CASA cells were 0 of 95 live (55 kept but not read). `kpireg/bank_deck.py` (reader `bank-deck-1`; `bank-deck-2` from 23 Dec, so the decks are read again with A14's head fixes) gives A14's presentation reader
(`deck_results.read_deck`, unchanged) the bank labels. The job reads a bank's presentations (`Investor presentation`, `Investor day`) with it.
Each label keeps to the registry's definition:
- CASA: the ratio at quarter end. Average CASA, CASA deposits in rupees and growth lines are skipped.
- NIM, credit cost, RoE: as printed. Guidance and target lines are skipped; for RoE, tangible-equity lines are skipped too.
- PCR: as the bank labels it, with write-offs when both are printed. The "excluding" line is skipped, so the two never clash.

The run now reads every reader's results filings first, newest first, then the presentations and calls (`service.order`). So a bank's
required ratios never wait behind its decks.

Known gap (A14's head reader): a head of periods that starts with a unit ("(%) Q2FY26 Q1FY27 Q2FY27") reads the unit as one more column, so
its rows are dropped ("3 figures for 4 columns"), never misread. Sent to A14; A14's `-2` readers read a unit before the periods as no
column (`head_columns`).

## Lenders' staging (23 Dec 2026, the run 6 gap S10)

Under Ind AS a lender sorts its loans into Stage 1 (performing), Stage 2 (a significant rise in credit risk) and Stage 3 (credit-impaired),
and holds an expected credit loss (ECL) against them. The results filing gives gross and net Stage 3 and the coverage (`nbfc-results`). The
Stage 1 and Stage 2 shares and the total ECL are printed only in the presentation. The lenders' registry now holds `stage1_pct`,
`stage2_pct` and `ecl_pct` (ECL not comparable: loans or AUM as the base, each lender its own). `kpireg/nbfc_deck.py` (reader `nbfc-deck-1`)
reads them, plus the presentation's gross and net Stage 3 and Stage 3 coverage, from the lenders' presentations, with A14's
`read_deck` unchanged. Lines in rupees are skipped, and so are a coverage of Stage 1 or Stage 2 and guidance. A results filing's Stage 3
figures come before the presentation's.

## Life insurers' new business (23 Dec 2026, the run 6 gap S3)

IRDAI's results format gives a life insurer's solvency ratio, persistency and expense ratio (`insurance-results`). Its new business is printed
only in the presentation: the APE (regular premium plus a tenth of single premium), the value of new business (VNB, on the insurer's own
embedded-value assumptions) and the VNB margin (VNB as a % of APE). The insurance registry now holds `ape`, `vnb` and `vnb_margin`, for life
insurers only; VNB and its margin are not comparable across insurers. `kpireg/life_deck.py` (reader `life-deck-1`) reads them with A14's
`read_deck`, unchanged. Growth, sensitivity, market-share and guidance lines are skipped, and an amount with no rupee unit printed is dropped.
Premium growth is the APE of a quarter against the same quarter a year before: two cited values, not a figure of its own.

## Six more industries (23 Dec 2026, the coordinator: UPGRADE-PLAN layer 1)

| Industry (NSE) | KPIs | Basic industries they apply to |
|---|---|---|
| Oil | crude oil production (mt), natural gas production (bcm), crude price realised (US$/bbl, not comparable) | Oil Exploration & Production |
| Petroleum Products | crude throughput (mt), gross refining margin (US$/bbl, not comparable), product sales (mt) | Refineries & Marketing |
| Gas | transmission volume (mmscmd), sales volume (mmscmd) | pipeline owners; gas sellers and city gas |
| Consumable Fuels | coal production (mt), coal offtake (mt) | Coal |
| Healthcare Services | ARPOB (Rs, not comparable), bed occupancy (%, not comparable), operational beds | Hospital (never a diagnostics lab) |
| Transport Infrastructure | cargo handled (mt), airport passengers | Port & Port services; Airport & Airport services |

These use the same A14 presentation reader, with one label set for each industry in `kpireg/deck_more.py` (readers `oil-deck-1`,
`petroleum-deck-1`, `gas-deck-1`, `coal-deck-1`, `hospitals-deck-1`, `transport-infra-deck-1`). The new units are `usd_bbl`, `mmscmd`
and `bcm` (ask/kpis.UNITS; `"mmt"` reads as million tonnes). The unit words `mmt`, `bcm`, `mmscmd` and `US$/bbl` let a row's own unit
win over a "Rs crore" elsewhere on the page. A margin or price printed in rupees is dropped, never converted to dollars. The six NSE
industries also join ask/kpis.INDUSTRY, so the capped model reader (write-doc-kpis) can fill what the rules miss, within its daily cap.

## And six more (23 Dec 2026)

| Registry entry | NSE level | KPIs | Applies to |
|---|---|---|---|
| Construction | industry | order book, order inflow (Rs crore), book-to-bill (not comparable) | every company |
| Capital Markets | industry | assets under management (QAAUM, Rs crore), active clients, demat accounts | asset managers; brokers; depositories |
| Fertilizers & Agrochemicals | industry | fertiliser sales, fertiliser production (mt; "LMT" read as lakh tonnes) | fertiliser makers, never crop protection |
| Logistics | basic industry Logistics Solution Provider | containers (TEUs), shipments | every company |
| Cinemas | basic industry Film Production, Distribution & Exhibition | screens, footfalls, average ticket price, spend per head | every company |
| Restaurants | basic industry Restaurants | stores, same-store sales growth (not comparable) | every company |

Logistics, cinemas and restaurants are read at their basic industry. Their NSE industries (Transport Services, Entertainment, Leisure Services)
also hold the airlines and hotels the registry already reads, and a company is read by one reader only (`kpi_rule_reads` is keyed by the
document). A test now checks that no two readers select the same companies.

Changed for capital goods too (`deck_more._PCT_LABEL`): the "%" skip is now a % label ("(%)", "(% of revenue)", "% share"), never a % figure.
An order-book row with a YoY "13%" column after the quarters used to be dropped whole. Now it is read, and the YoY column is read past.

## Minerals & Mining (23 Dec 2026)

Ore production and ore sales (million tonnes; "MT", "MMT", "'000 tonnes" and "LMT" read as printed), reader `minerals-deck-1`. A small
miner that prints metric tonnes as "MT" ("1,45,000 MT") falls outside the 0.01 to 100 million tonnes range and is dropped, never misread.
Left out on purpose: Paper (its "MT" means metric tonnes, which the unit table reads as million tonnes, so rows would mostly be dropped),
IT Services (A14's IT readers; the NSE industry mixes adtech, hardware and engineering services) and Diversified Metals (one company
prints by business, so one company-level figure would be ambiguous).

## And five more (23 Dec 2026, the coordinator: the NSE industries with no entry)

| Registry entry | NSE level | KPIs | Applies to | Reader |
|---|---|---|---|---|
| Consumer Durables | industry | stores; volume growth (%, not comparable) | jewellers and footwear chains; paint makers | `durables-deck-1` (the retailers' stores label, the consumer goods makers' volume growth label) |
| Shipping | basic industry Shipping | vessels in the fleet | every company | `shipping-deck-1` |
| Paper & Paper Products | basic industry Paper & Paper Products | paper sales, paper production (million tonnes) | every company | `paper-deck-1` |
| Financial Technology (Fintech) | industry | gross merchandise value (Rs crore), monthly transacting users (both not comparable: each platform defines them) | payment platforms | `fintech-deck-1` |
| IT Enabled Services | basic industry IT Enabled Services | employees (headcount) | every company | `ites-deck-1` (the IT companies' headcount label) |

Every value keeps its document, page, period and filing date, as every registry value does.

- **Paper**, left out earlier: it is now read only where the tonnes are printed as "'000 tonnes" or "lakh tonnes". A bare "MT", which a paper
  maker uses for metric tonnes, falls outside the 0.001 to 5 million tonnes range and is dropped (a test checks this), never misread.
- **IT Enabled Services** is read on its own basic industry, with headcount only. The IT - Software readers (A14's) are unchanged.
- **Read at the basic industry:** shipping, paper and IT-enabled services. Their NSE industries also hold the airline and logistics companies
  (Transport Services) and forest and jute products. A company is read by one reader only.
- **Units:** "Rs lakh crore" and "₹ lakh cr" are now one unit (`ask/kpis.UNITS`), as a payment platform prints its GMV.
- **A vessel count** takes no unit from the page ("Rs crore" at the top of a slide is not a unit of the fleet). Vessels on order, additions,
  sales, deadweight and gross tonnage are skipped.
- **Still with no entry:** Auto Components, Textiles, Media and Entertainment, Healthcare Equipment, Diversified, the trading, utility and
  public-service industries. None of them prints one operating figure that most of its companies share.

## Each reader takes its turn (23 Dec 2026, from the live run of 22:42Z)

The job reads at most `--limit` documents a run across all its readers (`service.run`). Until now they were taken results-first and
newest-first over every industry together. The newer results filings of thirty-odd industries then filled each run, and the banks' October
results filings (`bank-results-3`) were not reached: one bank filing read in two runs.

`service.order` now keeps each reader's own order (results first, newest first) and lets the readers take turns, one document each, in
`READERS` order. The banks', insurers' and lenders' formats come first. Nothing is skipped; only the order changes. The number of documents a
run reads, and so its memory and time, is the same.

## KPIs worked out from the results filing (24 Dec 2026, the coordinator: L1a, the Banks pattern; `kpireg/results_derived.py`)

RESULTS-READER's reader keeps every company's quarterly profit and loss from its own results filing (`filing_statement_rows`, Schedule III
Division II lines, each column tied to the filing's totals). These KPIs are formulas over one filing's one column, and the formula is the
KPI's definition in the registry:

| Industry | KPI | Formula |
|---|---|---|
| Fast Moving Consumer Goods | gross margin (when the company prints none) | 100 x (revenue from operations - (cost of materials consumed + purchases of stock-in-trade + changes in inventories)) / revenue from operations |
| IT - Software | employee cost, % of revenue (new) | 100 x employee benefits expense / revenue from operations |
| Automobiles | material cost, % of revenue (new) | 100 x (cost of materials consumed + purchases of stock-in-trade + changes in inventories) / revenue from operations |
| Capital Goods, Construction, Cement & Cement Products, Ferrous Metals, Non - Ferrous Metals | EBITDA margin (new, second batch) | 100 x (revenue from operations - total expenses + finance costs + depreciation and amortisation) / revenue from operations |
| Pharmaceuticals & Biotechnology | gross margin (new, third batch) | 100 x (revenue from operations - (cost of materials consumed + purchases of stock-in-trade + changes in inventories)) / revenue from operations |
| Pharmaceuticals & Biotechnology, Power, Telecom - Services | EBITDA margin (new, third batch) | as above |

- **Missing lines:** every line the formula uses must be in the filing's column. A line printed as zero counts as zero, and the basis says
  so. A line not in the column gives a gap with its reason, never a nil: a guess would understate EBITDA for capital-heavy companies (the
  coordinator, 24 Dec 2026). RESULTS-READER keeps a line printed "-" or "NIL" out of the row, so that is a gap too. Each industry table
  counts what the formulas gave and why the rest did not (`derived: {values, gaps}`).
- **EBITDA margin:** leaves out other income and exceptional items. A loss-making quarter keeps its negative margin (range -60 to 80%).
- **Which column:** consolidated before standalone; the filing's own quarter before the same quarter printed as a comparative; a restated
  column is never used. A value outside the KPI's plausible range is dropped.
- **Recomputable:** the figure is worked out from the lines as quoted, in Rs crore to two decimals, so it recomputes from its own quote (a
  test does it for every derived KPI). It keeps the filing's link, page and date, `source: "derived"`, and the formula in its basis.
- **Printed wins, alone:** a figure the company prints itself for the quarter always wins (`service.pick`: printed before worked out,
  whatever the document), and the table shows it alone, one cell a quarter, never the worked-out figure beside it (tested). The table's rule
  says which figures are worked out.

## The deck readers' first live run (23 Dec 2026, 10:03Z, A13's samples)

`it-deck-1` read 69 files and kept 2 values, `pharma-deck-1` 75 and 13, `cement-deck-1` 16 and 0. Most of the dropped counts are documents
that are not presentations: the readers also read the company's "Results filing" kind, which holds clarification letters, a board meeting's
outcome and call intimations, and on those "no geography heading" or "not a row" is the right answer. What the samples showed, and the
`-2` readers do with it:
- A head of month ranges ("July-Sept, 26  July-Sept, 25  Apr-Sept, 26"): three months are that quarter, a longer range a column read past.
- A decimal the PDF's text split ("61 .69") is one figure, and "Lac Tonnes" is lakh tonnes (JK Lakshmi's results release: 2.983 mt in
  Jul–Sep 2026).
- A tile page ("9.7 MTPA / Grinding capacity / 6.1 MTPA / Clinker capacity", Star Cement's and NCL's presentations) stays unread: a figure
  sits above and below the label, and the text alone does not say which is its own. Reading tiles needs the page's layout, not its text.

## Banks: the presentation as a fallback, and the latest season's largest banks first (26 Dec 2026, #887, train 36)

From the live bank count of 26 Dec (19 of 41 banks blank for Q2 FY27, the largest among them):

1. **The presentation as a fallback.** `kpireg/bank_deck.py` (reader `bank-deck-4`) also reads gross NPA, net NPA, CRAR, CET1 and RoA from the investor presentation, each with its page and line, ranges checked (gross NPA 0-30 %, net NPA 0-20 %, CRAR 5-40 %, CET1 4-35 %, RoA -5 to 5 %). Each pair is kept apart (gross / net NPA, CRAR / CET1 / tier 1, RoA / RoE). The results filing always wins: `service.pick` ranks a results filing before a presentation for the same quarter, so a presentation figure shows only where the results filing gave none (an unreadable scan, or a filing not read yet). The registry already lists the presentation after the results filing for these five.
2. **The reading order.** Each reader's documents: the latest season (filed in the last 120 days) first, largest company first by market value (`listing_quotes`; a company with no quote after those with one), and within one company its results filing before its presentation and call, then newest; older filings after, results first, newest first. So UltraTech's presentation no longer waits behind every smaller cement company's results filing. RoA is read from its own line only, and RoE from its own, tested both ways ("ROA", "RoAA", "return on average assets" against "ROE", "RoAE", "return on average equity"). The SQL that picks each reader's documents uses the same order (as `mix.py` does), and the readers still take turns. Measured in the test (160 bank results filings in season, about 6 a run for a reader): the four largest banks are read in run 1, against 27 runs with the old newest-first order.
3. **A label must open its line** (the coordinator's trial, 26 Dec). In the bank and lender presentations only a bullet, a list number or the whole company's own words (Bank, Our, Overall, Total, Reported, Global, Whole bank, Consolidated, Standalone) may come before a label (`Spec.lead`). Any other word makes it another measure, dropped and counted as "other words before the label": "Agriculture GNPA", "Retail gross NPA", "Provision on Gross NPA", "AMC subsidiary RoA", "Domestic NIM". CAR counts only in capitals.
4. **Every presentation reader:** a change column ("-17 bps") is taken out before the figures are matched to the head of periods, so it can never move a figure onto another quarter. A figure in a sentence is never kept as the quarter's own if the sentence makes it cumulative or to date (unless the measure is a running total, such as ANDAs filed), an average or monthly figure, a bound ("over", "above", "more than", "300+", "~"), a multiple ("3.5x"), a CAGR, guidance or an analyst's question. The label's own words don't count: "Average ticket price" is a measure in its own right.
5. **The live audit of 26 Dec (16:07Z, version 6cb245d):** every one of the 77 values shown from a presentation or a call, in all 36 industries, was read against its quote. 15 were wrong. They are withdrawn at read time in `service.WITHDRAWN_FIGURES` (#2680): nothing is deleted, and the document reads as not read yet for that KPI.
6. **Readers read again** (no model cost): every rules reader that held a withdrawn or withheld figure has a new version, so its documents are read again under the fixed rules and the right value can fill the cell: `bank-deck-4`, `nbfc-deck-2`, `it-deck-3`, `pharma-deck-3`, `capgoods-deck-2`, `airlines-deck-2` and `cinemas-deck-2`. From the live /readers count of 26 Dec, about 162 documents are read again: 18 bank, 18 lender, 15 IT, 15 pharma, 64 capital goods, 15 airline and 17 cinema. Each read takes milliseconds. The limit is runs: the readers take turns within each run's 200 documents, the latest season and the largest companies first, so the in-season documents of these readers are read within a few runs, and capital goods' 64 within about a dozen. The model's figures among those withheld (TMPV, CENTRALBK, ALLETEC, AKUMS, WANBURY, SUNPHARMA R&D %) stay withheld until their page proves them; no model reading is repeated.

## The results-filing audit (27 Dec 2026)

The audit of 26 Dec covered the values read from presentations and calls. The 439 values read from results filings were then checked the same way: every sentence-type quote, and every value from the industry readers. 28 were wrong and 1 isn't proven. They are withdrawn or withheld at read time by PR #2739 (data lines only, on main). In all, 49 live figures were wrong and 19 unproven. The readers are fixed and read again:

- **Lender and insurer results readers** (`bank_results.read_table`; `nbfc-results-3`, `insurance-results-4`): a date's day and year are never a column's figure ("as of 30th September 2026, was at 20.62%"), and neither is an ordinal ("13th month"). A line with words after its first figure is a sentence, not a row, and is dropped as "a sentence, not a row" ("the 13th month and 61st month were 67.58% and 48.33%"). A label that runs on in words before its figures is still a row.
- **Industry readers on results filings** (`deck_results.read_deck`):
  - a list or note number opening the line is never the figure ("3. The Production ...", "47 Pearl Cargo ...");
  - a duration is never the figure ("within 9 months");
  - a sentence naming a company ("Inc.", "Private Limited") is never a count;
  - a sentence dated another month than the quarter's end ("as on March") is another period;
  - a bound is never the figure, in a row as in a sentence (">100k", "1,800+", "crossed").
  - Shipping's vessel count skips impairment and market-value lines.
  - In a sentence, a figure that appears only in brackets is a note, a total or a change, never the quarter's own ("OFFTAKE (546 Mill Te)").
- Each of the 22 stored lines behind the 28 figures is a regression case, and near misses must still read: a true 30.0% ratio row, a real 3.0 MT row, a real count of 400 stores.
- **Read again:** `nbfc-results-3`, `insurance-results-4`, and the autos, coal, minerals, shipping, telecom, retail, restaurants, hotels and transport-infra readers (version 2).

## ANSWER-FORMAT's cells (27 Dec 2026)

`service.lender_cells(conn, symbol)` returns a bank's or an NBFC's registry measures as the answer-doc contract's cells (`docs/finlit-ai/answer-doc/schema.json`), as `{kpi_id: {quarter: {value, unit, period, basis, source, display}}}`:

- Only filled cells with their document, and whose line holds its label.
- A withdrawn or withheld figure never comes, because the read is `company_table`'s.
- `%` becomes `pct2`, times becomes `x`; the basis becomes consolidated, standalone or null; the source is the document's link with `#page=`.

## The table-row audit (27 Dec 2026)

All 380 bank, NBFC and insurer table-row values of the live read (182 distinct rows) were read by eye against their quoted rows: column position, label, unit, half-year columns, and agreement with the next filing. 11 were wrong (2.9%); their data lines follow #2739. The readers now catch each kind:

- **Columns of one date must agree** (`bank_results.read_table`, for ratios at the end of a period): the half-year column repeats the quarter-end ratio, so a row like "3.1% 5.0% NA 3.1% 5.0% NA" (BANDHANBNK, whose second column was the year-earlier quarter's) is dropped as "columns of one date disagree".
- **A garbled figure** glued to letters or with four decimals for a ratio ("17.0SU/u", "17.4411/") drops the row. A scan's "o/o" for "%" stays readable.
- **A conservation or persistency line of one line of business** ("Participating Life- Individual & group") is never the insurer's ratio.
- **A negative ratio in brackets keeps its sign.** The current reader already does this; NIVABUPA's 21 Dec rows read positive.
- **Read again:** `bank-results-4` (and `nbfc-results-3`, `insurance-results-4` above).

## BRSR reader fixes (27 Dec 2026, `brsr-2`)

From the BRSR audit (45 of 48 right):
- **"Kilo-Litre" is kilolitres.** The hyphenated unit had fallen through to "litres" and been divided by 1,000 (NTPCGREEN's water, "6,50,139").
- **A safety row's quote holds its label line** ("No. of fatalities / Employees 1 0"), so the line proves which measure it is.
- **A row under one label is never taken by another.** A fatalities label with no row of its own no longer takes the LTIFR table's row.

The bracketed negative percentage ("(3.05%)") was already read with its sign. NIVABUPA's positive figures came from an older reader version, and `insurance-results-4` reads that filing again.

## The second withdrawal: the readers that bypassed the check (27 Dec 2026)

The paths that read `kpi_rule_values` directly were audited by eye, all their live values. **ops-generic-1** (operating figures for companies no registry reader covers) had 8 of its 10 live values wrong, so every value it reads is withheld by reader (`service.WITHHELD_READERS`) until it is rebuilt with the presentation readers' rules and 60 random values read by eye find none wrong. **BRSR** (brsr-1): 45 of 48 right. NTPCGREEN's two water figures are 1,000 times too small ("6,50,139" read under "in Kilo-Litre"), and NATIONALUM's fatalities line holds no fatalities label (`OTHER_READERS_FIGURES`). Annual-report geography holds no live value.

One door for every read: `service.shown(rows, reader)`, used by the registry's tables (through `withdraw`), `ops_results.table` (the ops route, which the report fact builder calls) and `industry_facts.esg` (the ESG route, which the report fact builder calls). A guard test fails when new code selects values from `kpi_rule_values` without passing them through `shown` or `withdraw`. Nothing is deleted, and the jobs keep running. An ops table left empty shows nothing in a report: no table, no heading.

## Order books, and the US apart from North America (27 Dec 2026, task #938)

The capital goods and construction readers found an order book or inflow in 2 of 92 files, and the pharma reader counted North America as the US.
- **A label in the middle of a row** (`Spec.mid_row`, order book and order inflow only). L&T's table prints the quarters' columns, then the label, then the half year's. The figures before the label are matched to the head's first columns. A "%" sits on an empty column (the change). The half year's figures are never read. A label-first row shorter than the head fills its first columns. Anything that does not line up exactly is dropped with its reason.
- **A highlights card is not read.** A label on one line with its figure on the next (L&T's order cards, Dr Reddy's "North America" / "₹ 2,489 Cr") gives no period or basis by itself. A stacked chart is never read either.
- **Year to date or approximate is never the quarter.** A row-shaped line with "YTD", "year to date", "~", "over", "about" or "nearly" is dropped, also under a slide title that reads as a one-column head (KEC's "YTD Order Intake of ~Rs. 1,200 Cr" was kept as the quarter's inflow before this).
- **us_revenue is the US alone.** A line that also names Canada or North America is neither. **na_revenue** ("North America revenue") is its own KPI, not comparable across companies. Both keep the label's own words in the basis ("consolidated; usa").
- **Gross or net, from the table itself.** An amount row read under a head of periods takes "gross sales" or "net sales" into its basis when its own head or total line says so ("Gross Sales 1,61,000 ..."), never by company. The block ends at the next head of periods. Sun's market rows are gross formulation sales.
- **"basis not stated on the page"** is said beside every figure whose basis names neither consolidated nor standalone (`service.basis_text`, in `service.cell`: every reader's values, stored or new; the stored basis is unchanged).
- **A count at a point in time with no date on its line** (ANDAs pending, cumulative ANDAs filed) is never a quarter's figure: its period is "as given in the document of 26 Nov 2026", dated by the document. It is kept, and no quarter cell shows it.
- **Two documents that disagree show neither.** Where two documents give one company's measure for one quarter on one basis (scope, and gross or net) more than 1% apart, the cell is empty with reason `documents_disagree` until both are read by eye (`service.disagree`). If one is only rounded coarser ("1.2%" beside "1.24%"), they agree. A figure FinLit works out is not a document's.
- **Versions:** `capgoods-deck-3`, `construction-deck-2` and `pharma-deck-4`, all in `service.WITHHELD_READERS` until 60 random values are read by eye with none wrong (A13's condition).

## Another period never stands in a quarter's cell (27 Dec 2026)

A withdrawal uncovered an AI-read "LTM DEAL WINS, $ MILLION … 4,270" shown as Tech Mahindra's Q2 FY27 deal wins. So `kpireg/periods.py` names the period words: LTM, TTM, last twelve months, trailing or rolling twelve months / four quarters, YTD, nine months, H1/H2, half year, six months.

- **Where the words count:** in the figure's own label, or in its head of periods with the column labels removed (columns like "H1 FY27" are skipped as before), or in the table's title just above.
- **Where the rule applies:** where the presentation and results readers keep a figure, and at the one door at read time (`service._figure_withdrawn`, used by `withdraw`, `shown` and `ask/kpis`). The door also covers AI-read rows hidden under a shown figure.
- **Exceptions:**
  - Attrition and book-to-bill are defined over the last twelve months, and their basis says "last twelve months".
  - "Annualised" and "not annualised" only describe how a quarter's figure is written, for NIM, credit cost, RoA, RoE and RoNW. A half-year or trailing figure of those is still another period.
- **Near misses that never trigger:** "the first half of the quarter", "H1N1", "FY27 guidance", "rolling stock".
- **Measured:** no right figure lost over the 362 measurable live values.
