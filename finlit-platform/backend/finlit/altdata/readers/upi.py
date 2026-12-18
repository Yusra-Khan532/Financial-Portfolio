"""UPI volumes and value. Both official routes refuse automated readers (checked 18 Dec 2026):
  1. NPCI's product statistics page: robots.txt names the search and AI crawlers it allows and disallows every other agent ("User-agent: *
     Disallow: /"), FinLit's reader included;
  2. PIB's and the Department of Financial Services' press releases quoting the month's UPI figures: PIB answers 403, DFS does not answer;
  3. RBI's payment system indicators (rbi.org.in): the site answers automated requests with an "Unauthorised Access" page (418 at www).
Each run asks NPCI's robots.txt again, so the state changes on its own the day it opens. PIB, DFS and RBI are not asked again. FinLit
never disguises its agent."""

from __future__ import annotations

FAMILY = "upi"
NPCI = "https://www.npci.org.in/what-we-do/upi/product-statistics"
RBI = "https://rbi.org.in/Scripts/Statistics.aspx"
# Route 2: the government's press releases that quote the month's UPI transactions and value. Checked 18 Dec 2026: PIB answers FinLit's reader
# with 403 (robots.txt included), the Department of Financial Services' site does not answer.
PIB = "https://www.pib.gov.in/allRel.aspx"
DFS = "https://financialservices.gov.in/beta/en/press-release"
PRESS_REFUSAL = ("the press releases quoting the month's UPI figures: PIB (pib.gov.in) answered FinLit's reader with 403 and the Department of "
                 "Financial Services (financialservices.gov.in) did not answer (18 Dec 2026); neither is asked again, and the team can ask for access")
RBI_REFUSAL = ("rbi.org.in answered FinLit's automated request with an 'Unauthorised Access' page (18 Dec 2026); it is not asked again, "
               "and the team can ask RBI for access or a data feed")
