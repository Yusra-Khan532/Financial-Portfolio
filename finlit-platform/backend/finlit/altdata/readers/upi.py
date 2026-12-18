"""UPI volumes and value. Both official routes refuse automated readers (checked 18 Dec 2026):
  1. NPCI's product statistics page: robots.txt names the search and AI crawlers it allows and disallows every other agent ("User-agent: *
     Disallow: /"), FinLit's reader included;
  2. RBI's payment system indicators (rbi.org.in): the site answers automated requests with an "Unauthorised Access" page (418 at www).
Each run asks NPCI's robots.txt again, so the state changes on its own the day it opens. RBI is not asked again after its refusal. FinLit
never disguises its agent."""

from __future__ import annotations

FAMILY = "upi"
NPCI = "https://www.npci.org.in/what-we-do/upi/product-statistics"
RBI = "https://rbi.org.in/Scripts/Statistics.aspx"
RBI_REFUSAL = ("rbi.org.in answered FinLit's automated request with an 'Unauthorised Access' page (18 Dec 2026); it is not asked again, "
               "and the team can ask RBI for access or a data feed")
