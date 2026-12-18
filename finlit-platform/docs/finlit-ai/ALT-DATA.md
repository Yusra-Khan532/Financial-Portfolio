# Official alternate data (FinLit AI plan A9, task #826)

PLAN.md A9: "UPI volumes (NPCI), vehicle registrations (VAHAN), GST collections (GSTN / Finance Ministry), mutual fund flows (AMFI), each from its official page with its link and date, stored by month, in the economy documents and readable by FinLit AI; linked to the industries each one describes (vehicles to autos, UPI to payments and banks)."

## What is read, and from where (checked 18 Dec 2026)

| Family | Route 1 | Route 2 | State | Series (by month) | Industries |
|---|---|---|---|---|---|
| GST collections | the GST portal's news page (gst.gov.in): it gives FinLit's reader no release link | the GST Network's release files on tutorial.gst.gov.in, listed in `backend/finlit/altdata/links.json` (the editor adds each month's link) | read | gross, gross domestic, gross on imports, refunds, net (Rs crore) | the whole economy |
| Vehicle registrations | VAHAN's dashboard (vahan.parivahan.gov.in): no answer to FinLit's reader, and its robots.txt cannot be read | FADA's monthly "Vehicle Retail Data" release, compiled from VAHAN's registrations | read | all, two-wheelers, three-wheelers, passenger vehicles, commercial vehicles, tractors, construction equipment (units) | automobiles and their sub-industries, auto components, commercial vehicles, tractors, construction vehicles |
| Mutual fund flows | FinLit's own copy of AMFI's monthly industry report (`mf_industry_months`, the `industry` job) | AMFI's site through the server's relay (the same job) | read | net inflow of all schemes, net inflow of equity schemes, assets under management (Rs crore) | asset management companies, capital markets |
| UPI | NPCI's product statistics page: robots.txt names the crawlers it allows and disallows every other agent | RBI's payment system indicators: rbi.org.in answered FinLit's automated request with an "Unauthorised Access" page | **refused**, with both reasons recorded | transactions, value | financial technology, banks |

FinLit's reader names itself on every request and is never disguised. It asks robots.txt first. A refusal is recorded, never worked around. NPCI's robots.txt is asked again each run, so the state changes on its own the day it opens. RBI is not asked again. The team can ask NPCI or RBI for access or a data feed.

## How each release is checked before it is kept

- **GST:** domestic + imports = gross, CGST + SGST + IGST = gross, and gross − refunds = net, each within Rs 2 crore of rounding. The table's month heading must also match the release's "as on" date.
- **Vehicles:** the six categories add up to the total exactly. Both layouts FADA uses are read: the snapshot table, and the bullet line of some months. Festive-period and provisional releases are not monthly figures and are not taken.
- **AMFI:** AMFI's own totals row. The equity line is the equity-oriented rows added up.

A release that does not add up gives no figure, and the reason goes into `alt_source.why`. A value is never changed in place: a revised figure adds a row and marks the old one superseded (`alt_point.superseded_at`).

## Where it is

- **Code:** `backend/finlit/altdata/`, the job `alt-data` (docs/JOBS.md), migration 308 (docs/STORAGE.md).
- **Public API, the same for every visitor and cached for 10 minutes:**
  - `GET /api/alt-data`: every series, with its latest month, month-on-month and year-on-year change and 13 months, plus each family's state.
  - `GET /api/alt-data/series/{key}`: one series.
  - `GET /api/alt-data/industry/{doc_id}`: the series that describe one Learn industry.
- **Measured:** a live run (GST, FADA, AMFI's copy, UPI's check) took 27 s at 126 MB peak.

## Open

- **UPI:** needs access from NPCI or RBI, which the team can ask for.
- **GST route 1:** the GST portal's news page. Until it gives FinLit a link, each month's release link goes into `links.json`.
- **The economy documents' section and the FinLit AI tool:** after #1810 merges. #1810 changes the same pinned tool-list hashes.
