"""CBIC's customs tariff notifications (the duty rates): no reader in this step (task #884).

From FinLit's network, https://www.cbic.gov.in fails TLS certificate verification: the site sends an incomplete certificate chain ("unable to get
local issuer certificate", checked 20 Dec 2026, with the system's and the proxy's CA bundles). FinLit never turns verification off and never
reads the site another way. Each run asks robots.txt once, with verification on: the day the chain verifies, the family turns to "waiting"
(its reader is the next step) on its own."""

from __future__ import annotations

FAMILY = "cbic_customs"
HOME = "https://www.cbic.gov.in"
ROBOTS = "https://www.cbic.gov.in/robots.txt"
REFUSAL = ("www.cbic.gov.in fails TLS certificate verification from FinLit's network (an incomplete certificate chain: 'unable to get local "
           "issuer certificate', checked 20 Dec 2026); FinLit never turns verification off, so CBIC's customs tariff notifications are not read; "
           "no CBIC reader is built yet (docs/finlit-ai/TRADE-POLICY.md)")
NOW_VERIFIES = "www.cbic.gov.in now answers with a certificate that verifies; its reader (customs tariff notifications) is the next step"
