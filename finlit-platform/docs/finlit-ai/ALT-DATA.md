# Official alternate data (FinLit AI plan A9, task #826)

PLAN.md A9: "UPI volumes (NPCI), vehicle registrations (VAHAN), GST collections (GSTN / Finance Ministry), mutual fund flows (AMFI), each from its official page with its link and date, stored by month, in the economy documents and readable by FinLit AI; linked to the industries each one describes (vehicles to autos, UPI to payments and banks)."

## What is read, and from where (checked 18 Dec 2026)

| Family | Route 1 | Route 2 | State | Series (by month) | Industries |
|---|---|---|---|---|---|
| GST collections | the GST portal's own news list (`gst.gov.in/fomessage/newsupdates`, the JSON its news page loads): each month's "Gross and Net GST revenue collections for the month of ..." item links the release file, so each release is found by itself | `backend/finlit/altdata/links.json`, a fallback only: when route 1 fails and its newest release is older than the month that should be out, the job says it is stale (in `alt_source.why` and the run) | read (Aug, Oct, Nov 2026 live) | gross, gross domestic, gross on imports, refunds, net (Rs crore) | the whole economy |
| Vehicle registrations | VAHAN's dashboard (vahan.parivahan.gov.in): no answer to FinLit's reader, and its robots.txt cannot be read | FADA's monthly "Vehicle Retail Data" release, compiled from VAHAN's registrations | read | all, two-wheelers, three-wheelers, passenger vehicles, commercial vehicles, tractors, construction equipment (units); the tractors' growth on last year (%); since task #893 each listed maker's retail units and market share by class, as FADA prints them (see below) | automobiles and their sub-industries, auto components, commercial vehicles, tractors, construction vehicles |
| Mutual fund flows | FinLit's own copy of AMFI's monthly industry report (`mf_industry_months`, the `industry` job) | AMFI's site through the server's relay (the same job) | read | net inflow of all schemes, net inflow of equity schemes, assets under management (Rs crore) | asset management companies, capital markets |
| Power (task #894) | each CEA report at its own monthly address, the newest complete month first (a 404 is "not out yet"): the generation report (Sub-report 4 of the 18-column report) and the installed capacity report on the National Power Portal (`npp.gov.in`, PDF), the peak power supply position on `cea.nic.in` (an HTML table) | `links.json` ("cea"), read only when route 1 finds no report in the 3 months it tries (CEA moved an address) | read (Nov 2026, from the fixtures; see "CEA" below) | generation: all India, thermal, nuclear, large hydro, imports from Bhutan, April to date (BU), growth on last year, month and April to date (%); installed capacity: total, thermal, coal, lignite, gas, large hydro, nuclear, renewable, solar, wind, small hydro, bio-power, central, state, private (MW); peak demand, peak met, demand not met, April-to-date peak demand and met (MW) | the Utilities macro sector, the Power sector and industry (all India totals reach every power sub-industry), Power Generation and Integrated Power Utilities (the breakdowns by fuel and owner) |
| UPI | NPCI's product statistics page: robots.txt names the crawlers it allows and disallows every other agent | the government's press releases quoting the month's UPI figures: PIB answered FinLit's reader with 403 and the Department of Financial Services did not answer; a third, RBI's payment system indicators: "Unauthorised Access" | **refused**, every reason recorded | transactions, value | financial technology, banks |

FinLit's reader names itself on every request and is never disguised. It asks robots.txt first. A refusal is recorded, never worked around. NPCI's robots.txt is asked again each run, so the state changes on its own the day it opens. PIB, the Department of Financial Services and RBI are not asked again. The team can ask NPCI, PIB or RBI for access or a data feed.

## How each release is checked before it is kept

- **GST:** domestic + imports = gross, CGST + SGST + IGST = gross, and gross − refunds = net, each within Rs 2 crore of rounding. The table's month heading must also match the release's "as on" date.
- **Vehicles:** the six categories add up to the total exactly. Both layouts FADA uses are read: the snapshot table, and the bullet line of some months. Festive-period and provisional releases are not monthly figures and are not taken.
- **FADA's maker tables (task #893):** each table is kept only when every row's share is its units over the table's Total, the Total equals the snapshot's category, and the table is for the release's month; the tractors' stated growth on last year is kept only when the tractor table's Total against last year's gives the same figure (within the two-decimal rounding).
- **AMFI:** AMFI's own totals row. The equity line is the equity-oriented rows added up.
- **CEA generation:** thermal + nuclear + hydro + Bhutan = all India for the month, last year's month, April to date and last year's April to date (within 1 GWh); each class's sector rows (central, state, private, IPP) add to its total; each stated "% of last year" matches its figures (within 0.05 points); the report was printed after the month ended (a month still running is refused).
- **CEA installed capacity:** coal + lignite + gas + diesel = thermal, thermal + hydro + renewable + nuclear = total, state + private + central = total, the renewable break-up adds to the renewable column (each within 0.5 MW); the "as on" date is the month's last day.
- **CEA peak demand:** peak demand - peak met = demand not met (month and April to date, within 1 MW), the shortage % agrees, April to date is at least the month, and all India lies between the largest region and the five regions added up. The page's own status (provisional or revised) goes into `checked`.

A release that does not add up gives no figure, and the reason goes into `alt_source.why`. A value is never changed in place: a revised figure adds a row and marks the old one superseded (`alt_point.superseded_at`).

## CEA (task #894)

The owner's head-to-head of 20 Dec 2026 found FinLit's newest power figure was CEA's of March 2026. The family "cea" reads three official reports, each at an address that names its month:

| Report | Address | Read |
|---|---|---|
| Generation (Sub-report 4, "Energywise performance status, all India, sector wise", GWh) | `npp.gov.in/public-reports/cea/monthly/generation/18_col_act/{YYYY}/{MON}/18_col_act-4_{YYYY}-{MON}.pdf` | the rows TOTAL THERMAL, TOTAL NUCLEAR, TOTAL HYDRO, BHUTAN IMP and ALL INDIA TOTAL: the month's actual, April to date, and each one's % of last year; stored in BU (GWh / 1,000) |
| Installed capacity ("as on" the month's last day, MW) | `npp.gov.in/public-reports/cea/monthly/installcap/{YYYY}/{MON}/capacity1-{YYYY}-{MM}.pdf` | the "Total of ALL INDIA" row by mode, the all India state, private and central rows, and the renewable break-up |
| Peak demand (Peak Power Supply Position Report, MW net) | `cea.nic.in/energy-peak-monthly-pdf?month={YYYY-MM}&type=PEAK` (an HTML page) | the "All India" row: peak demand, peak met, demand not met, for the month and April to date |

- **What it is not:** the generation report covers thermal, nuclear and large hydro stations above 25 MW and Bhutan's imports, and **excludes the other renewable sources** (its own note 1). So there is no monthly renewable generation series yet; renewable *capacity* is read from the capacity report.
- **The newest month:** the job tries the last 3 complete months, newest first; the month still running is never tried (its report is not a month's figure). A 404 means not out yet; the first report that exists is read and checked; a report already read is not fetched again (`alt_source.seen_links`). A host that refuses (robots.txt, 401/403/418/429/451, a captcha page) is not asked again that run, and the refusal is recorded.
- **Evidence:** every point's `checked` holds the sums verified and the page and line it was read from (for example `page 3: "ALL INDIA TOTAL 311964.53 1714950.00 132109.00 122740.42 ..."`).
- **Reading the PDFs:** pypdf (already in the image) in its layout mode, which keeps CEA's columns apart; a plain read runs them together. The file is streamed into a temporary file (about 35 KB each).
- **Read 20 Dec 2026 (the fixtures):** November 2026: all India generation 122.74 BU (+9.71% on Nov 2025), thermal 109.30 BU, nuclear 5.27 BU, large hydro 8.06 BU, Bhutan 0.11 BU; April to November 1,121.03 BU (+9.10%); installed capacity 5,69,346.92 MW on 30 Nov 2026 (coal 2,25,067.51, renewable 2,57,382.39 of which solar 1,80,537.42 and wind 59,769.02; private 3,12,150.97, state 1,30,638.03, central 1,26,557.92); peak demand 2,35,562 MW, all met (provisional); April to November peak 2,70,832 MW, 2,70,820 met.
- **Requests made to build it (20 Dec 2026, FinLit's agent, one at a time, seconds apart):** `npp.gov.in/robots.txt` 404 (no file: every address may be read); the November generation and capacity PDFs, 200; `cea.nic.in/robots.txt` 200 (`Allow: /`); `cea.nic.in/power-supply-position/?lang=en` 404 (a guessed address); the CEA home page and the "Power Supply Position - Peak" list, 200; the November peak page, 200. Nothing refused.
- **Measured:** reading the three reports adds about 7 MB to the job's process (47 MB to 54 MB peak) and 0.3 s; a run asks at most 3 report files plus a 404 or two, 3 s apart per host.

## FADA tractors and makers' shares (task #893)

The owner's head-to-head of 20 Dec 2026 (M6 Q16) found FinLit had SIAM's passenger-vehicle total only: no tractor volumes and no makers' shares. The vehicles family already read FADA's monthly release for its category totals (tractors among them, `veh_tractor`); it now also reads the same file's maker-wise tables ("Annexure": "<class> OEM <Mon'YY>", one per class), with A12b's own parser (`finlit/unlisted/readers/fada.py` `oem_tables`, factored out of A12b's reader; A12b's behaviour and tests are unchanged). No extra request: the same release file, read to its last page (up to 30 pages instead of 4).

- **Tractors:** `veh_tractor` (units, as before) and `veh_tractor_yoy`, the growth on last year the release states (the snapshot's YoY column, or the bullet line), kept only when the tractor table agrees (above). November 2026: 78,226 tractors, -39.68% (the table: 78,226 against 1,29,675, -39.6753%).
- **Listed makers:** for each listed maker row of the six tables (two-wheeler, three-wheeler, commercial vehicle, wheeled construction equipment, passenger vehicle, tractor), two series in the vehicles family: `veh_<class>_<maker>_units` (retail registrations) and `veh_<class>_<maker>_share` (FADA's printed market share, %). The share is FADA's, never computed by FinLit; a figure FADA does not give (a maker missing from the month's table, or units printed as "-") is not stored, never 0, and the reader's note says "not given"; the company route marks it `given: false` with the reason.
- **The maker table (reviewed, in code: `finlit/altdata/makers.py`):** a row is mapped only when FADA prints it under the listed company's own name or as a named unit or division of it. A name printed twice is FADA's group line followed by its parts; the first row is read (as A12b reads it) and its parts, which must add up to it, are named in `checked`. A company FADA prints under its own name stays unmapped even when a listed company owns it: unlisted makers stay with the unlisted job (A12b). Rows neither mapped nor in the unlisted register are listed with their reason (`NOT_MAPPED`); a name in no list is reported as new in `alt_source.why`.

| Class | FADA's row | NSE symbol |
|---|---|---|
| two-wheeler | HERO MOTOCORP LTD / TVS MOTOR COMPANY LTD / BAJAJ AUTO LTD / ROYAL-ENFIELD (UNIT OF EICHER LTD) / ATHER ENERGY LTD | HEROMOTOCO / TVSMOTOR / BAJAJ-AUTO / EICHERMOT / ATHERENERG |
| three-wheeler | BAJAJ AUTO LTD / MAHINDRA & MAHINDRA LIMITED (group line) / TVS MOTOR COMPANY LTD / ATUL AUTO LTD | BAJAJ-AUTO / M&M / TVSMOTOR / ATULAUTO |
| commercial vehicle | TATA MOTORS LTD / MAHINDRA & MAHINDRA LIMITED (group line) / ASHOK LEYLAND LTD (group line) / MARUTI SUZUKI INDIA LTD / FORCE MOTORS LIMITED / SML MAHINDRA LTD | TMCV / M&M / ASHOKLEY / MARUTI / FORCEMOT / SMLMAH |
| construction equipment | ACTION CONSTRUCTION EQUIPMENT LTD. / AJAX ENGINEERING LTD / ESCORTS KUBOTA LIMITED (CONSTRUCTION EQUIPMENT) / INDO FARM EQUIPMENT LIMITED | ACE / AJAXENGG / ESCORTS / INDOFARM |
| passenger vehicle | MARUTI SUZUKI INDIA LTD / TATA MOTORS LTD / MAHINDRA & MAHINDRA LIMITED / HYUNDAI MOTOR INDIA LTD / FORCE MOTORS LIMITED | MARUTI / TMPV / M&M / HYUNDAI / FORCEMOT |
| tractor | MAHINDRA & MAHINDRA LIMITED (TRACTOR) / MAHINDRA & MAHINDRA LIMITED (SWARAJ DIVISION) / ESCORTS KUBOTA LIMITED (AGRI MACHINERY GROUP) | M&M (two series, never added up) / M&M / ESCORTS |

  The RTO name "TATA MOTORS LTD" predates Tata Motors' demerger: TMPV in the passenger-vehicle table, TMCV in the commercial-vehicle table. Not mapped, with the reason in code: EICHER TRACTORS (a TAFE brand, not Eicher Motors), Mahindra Last Mile Mobility (a subsidiary printed under its own name, inside M&M's group line), VE Commercial Vehicles, Greaves Electric Mobility, Ola Electric Technologies, International Tractors (Sonalika), TAFE, John Deere and the other unlisted makers (the unlisted register).
- **Linked documents:** each maker series describes its class's Learn documents (two- and three-wheelers: Automobiles and 2/3 Wheelers; passenger vehicles: Automobiles and Passenger Cars & Utility Vehicles; commercial vehicles, construction equipment, tractors: Agricultural, Commercial & Construction Vehicles and the sub-industry); a test checks every linked document exists.
- **Not in the general list:** `GET /api/alt-data` lists the industry series only (`veh_tractor_yoy` among them). The makers' series are read by company (`GET /api/alt-data/company/{symbol}`, for example `/api/alt-data/company/M%26M`), under `makers` in `GET /api/alt-data/industry/{doc_id}`, or one by one at `/api/alt-data/series/{key}`.
- **November 2026 (the fixture):** two-wheelers: Hero MotoCorp 11,94,438 (35.28%), TVS Motor 6,19,922 (18.31%), Bajaj Auto 2,91,951 (8.62%), Royal Enfield 1,19,304 (3.52%), Ather 32,818 (0.97%); passenger vehicles: Maruti Suzuki 1,90,518 (40.22%), Tata Motors PV 67,252 (14.20%), M&M 63,874 (13.48%), Hyundai 56,774 (11.99%); tractors: M&M tractor division 18,340 (23.44%), Swaraj division 14,289 (18.27%), Escorts Kubota 8,539 (10.92%). 26 maker rows, 52 points, plus the tractors' growth.
- **Requests made to build it:** none. Everything was built and tested on FADA's real November and October 2026 releases already in the repository (`tests/fixtures/unlisted/fada_*_pages.txt`, recorded for A12b; `tests/fixtures/altdata/fada_nov2026.json`).
- **Measured (21 Dec 2026, on the fixtures):** parsing the whole release text 16 ms (40 ms on the first call with the imports) and under 0.1 MB, plus about 14 MB of process memory once for the unlisted register and reader it reuses; reading the pages of a 13-page PDF made from the fixture text 0.37 s against 0.16 s for the first 4 pages, 9.6 MB against 8.7 MB Python peak. FADA's real 740 KB file was not measured here (no request made); the unlisted job reads all its pages within its 156 MB. The job's limit, weight and schedule are unchanged.

## Where it is

- **Code:** `backend/finlit/altdata/` (CEA: `readers/cea.py`, `job.read_cea`), the job `alt-data` (docs/JOBS.md), migration 308 (docs/STORAGE.md; the family "cea" needed no new migration).
- **Public API, the same for every visitor and cached for 10 minutes:**
  - `GET /api/alt-data`: every series, with its latest month, month-on-month and year-on-year change and 13 months, plus each family's state.
  - `GET /api/alt-data/series/{key}`: one series.
  - `GET /api/alt-data/industry/{doc_id}`: the series that describe one Learn document (an industry or sub-industry, and since task #894 a sector or macro sector: `A-S-power`, `A-M-utilities`); since task #893 also `makers`, the listed makers' series of that document.
  - `GET /api/alt-data/company/{symbol}`: one listed maker's series from FADA's maker tables (task #893), each with `given` and, when FADA's newest table of its class does not give it, `notGiven`.
- **Measured:** a live run (GST, FADA, AMFI's copy, UPI's check) took 30 s at 127 MB peak and stored 78 points.

## In the documents and FinLit AI (task #842)

- **The economy documents:** each figure also belongs to the economy document on its subject: B11 GST collections, B19 auto sales and vehicle registrations, B21 digital payments (UPI), B25 mutual fund and SIP flows, and B01 the economy hub (`series.ECONOMY_DOCS`).
- **On the page:** every Learn document a series describes, economy or industry, shows "Official monthly figures" above "Ask FinLit AI" (`frontend/src/learn/OfficialData.tsx`). For each figure it gives the month, the value, the change on the month and on the year, and the source's link. A source FinLit does not hold says why: UPI's publishers refuse automated readers.
- **The route:** `/api/alt-data/industry/{doc_id}` takes an economy document's id (B11 and so on) as well, and returns each source's state.
- **FinLit AI:** the tool `get_official_monthly_data` (`backend/finlit/ask/altdata.py`, after `get_insider_trades`) takes a topic (`gst`, `vehicles`, `mutual_funds`, `upi`) or a Learn doc id. Its rule: each figure with its month, unit and source; never a forecast; a refused source said as refused.

## Open
- **Next: the A9 FinLit AI tool.** FinLit AI cannot read alt-data yet (the CEA and FADA series included): adding the tool changes the pinned tool-list hashes (`tests/test_ask_sectors.py`, `tests/test_world_ai_649.py`), which are in a strict merge chain, so task #893 adds no tool, tool description or prompt. The series and routes are ready for it.
- **FADA (task #893):** growth on last year for the other categories and for each maker (the tables print last year's units; only the tractors' growth is kept now); the maker table needs a review when FADA prints a new listed maker (the reader names it in `alt_source.why`).
- **CEA:** monthly renewable generation (not in the generation report; another CEA report would be needed), the energy power supply position (`type=ENERGY`, not read), and revised figures: a report is read once, so a later revision of the same month at the same address is not picked up.

- **UPI:** needs access from NPCI, PIB or RBI, which the team can ask for.
