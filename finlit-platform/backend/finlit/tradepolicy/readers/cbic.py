"""CBIC's customs tariff notifications (the duty rates): no reader in this step (task #884).

From FinLit's network, https://www.cbic.gov.in fails TLS certificate verification: the site sends an incomplete certificate chain ("unable to get
local issuer certificate", checked 20 Dec 2026, with the system's and the proxy's CA bundles). FinLit never turns verification off and never
reads the site another way. Since 23 Dec 2026 (the coordinator's decision) the job records the family as not covered without any request:
nothing asks www.cbic.gov.in, not even robots.txt. Reading it again is a code change, made when its chain is known to verify."""

from __future__ import annotations

FAMILY = "cbic_customs"
HOME = "https://www.cbic.gov.in"
REFUSAL = ("www.cbic.gov.in fails TLS certificate verification from FinLit's network (an incomplete certificate chain: 'unable to get local "
           "issuer certificate', checked 20 Dec 2026); FinLit never turns verification off, so CBIC's customs tariff notifications are not read; "
           "no CBIC reader is built yet (docs/finlit-ai/TRADE-POLICY.md)")
