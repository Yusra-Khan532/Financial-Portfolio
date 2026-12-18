# Official alternate data (FinLit AI plan A9, task #826)

PLAN.md A9: "UPI volumes (NPCI), vehicle registrations (VAHAN), GST collections (GSTN / Finance Ministry), mutual fund flows (AMFI), each from its official page with its link and date, stored by month, in the economy documents and readable by FinLit AI; linked to the industries each one describes (vehicles to autos, UPI to payments and banks)."

## What is read, and from where (checked 18 Dec 2026)

| Family | Route 1 | Route 2 | State | Series (by month) | Industries |
|---|---|---|---|---|---|
| GST collections | the GST portal's own news list (`gst.gov.in/fomessage/newsupdates`, the JSON its news page loads): each month's "Gross and Net GST revenue collections for the month of ..." item links the release file, so each release is found by itself | `backend/finlit/altdata/links.json`, a fallback only: when route 1 fails and its newest release is older than the month that should be out, the job says it is stale (in `alt_source.why` and the run) | read (Aug, Oct, Nov 2026 live) | gross, gross domestic, gross on imports, refunds, net (Rs crore) | the whole economy |
| Vehicle registrations | VAHAN's dashboard (vahan.parivahan.gov.in): no answer to FinLit's reader, and its robots.txt cannot be read | FADA's monthly "Vehicle Retail Data" release, compiled from VAHAN's registrations | read | all, two-wheelers, three-wheelers, passenger vehicles, commercial vehicles, tractors, construction equipment (units) | automobiles and their sub-industries, auto components, commercial vehicles, tractors, construction vehicles |
| Mutual fund flows | FinLit's own copy of AMFI's monthly industry report (`mf_industry_months`, the `industry` job) | AMFI's site through the server's relay (the same job) | read | net inflow of all schemes, net inflow of equity schemes, assets under management (Rs crore) | asset management companies, capital markets |
| UPI | NPCI's product statistics page: robots.txt names the crawlers it allows and disallows every other agent | the government's press releases quoting the month's UPI figures: PIB answered FinLit's reader with 403 and the Department of Financial Services did not answer; a third, RBI's payment system indicators: "Unauthorised Access" | **refused**, every reason recorded | transactions, value | financial technology, banks |

FinLit's reader names itself on every request and is never disguised. It asks robots.txt first. A refusal is recorded, never worked around. NPCI's robots.txt is asked again each run, so the state changes on its own the day it opens. PIB, the Department of Financial Services and RBI are not asked again. The team can ask NPCI, PIB or RBI for access or a data feed.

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
- **Measured:** a live run (GST, FADA, AMFI's copy, UPI's check) took 30 s at 127 MB peak and stored 78 points.

## In the documents and FinLit AI (task #842)

- **The economy documents:** each figure also belongs to the economy document on its subject: B11 GST collections, B19 auto sales and vehicle registrations, B21 digital payments (UPI), B25 mutual fund and SIP flows, and B01 the economy hub (`series.ECONOMY_DOCS`).
- **On the page:** every Learn document a series describes, economy or industry, shows "Official monthly figures" above "Ask FinLit AI" (`frontend/src/learn/OfficialData.tsx`). For each figure it gives the month, the value, the change on the month and on the year, and the source's link. A source FinLit does not hold says why: UPI's publishers refuse automated readers.
- **The route:** `/api/alt-data/industry/{doc_id}` takes an economy document's id (B11 and so on) as well, and returns each source's state.
- **FinLit AI:** the tool `get_official_monthly_data` (`backend/finlit/ask/altdata.py`, after `get_insider_trades`) takes a topic (`gst`, `vehicles`, `mutual_funds`, `upi`) or a Learn doc id. Its rule: each figure with its month, unit and source; never a forecast; a refused source said as refused.

## Open

- **UPI:** needs access from NPCI, PIB or RBI, which the team can ask for.
