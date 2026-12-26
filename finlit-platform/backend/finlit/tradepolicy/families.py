"""The trade-policy families (task #884). Each is one official list; `page` is the address the job reads (None: not read, and why)."""

from __future__ import annotations

from typing import Dict, Optional

DGFT_HOST = "www.dgft.gov.in"
DGFT_FILE_HOSTS = ("content.dgft.gov.in", "www.dgft.gov.in", "dgft.gov.in")      # where DGFT's own documents live (an official link)

FAMILIES: Dict[str, Dict[str, Optional[str]]] = {
    "dgft_notification": {"name": "DGFT, notifications (Foreign Trade Policy and ITC (HS) import and export policy)",
                          "page": "https://www.dgft.gov.in/CP/?opt=notification", "publisher": "Directorate General of Foreign Trade"},
    "dgft_public_notice": {"name": "DGFT, public notices (procedures, the Handbook of Procedures, quotas and allocations)",
                           "page": "https://www.dgft.gov.in/CP/?opt=public-notice", "publisher": "Directorate General of Foreign Trade"},
    "dgft_trade_notice": {"name": "DGFT, trade notices (guidance to exporters and importers)",
                          "page": "https://www.dgft.gov.in/CP/?opt=trade-notice", "publisher": "Directorate General of Foreign Trade"},
    "cbic_customs": {"name": "CBIC, customs tariff notifications (duty rates)", "page": None,
                     "publisher": "Central Board of Indirect Taxes and Customs"},
}
DGFT = ("dgft_notification", "dgft_public_notice", "dgft_trade_notice")
KNOWN_REFUSED = ("cbic_customs",)       # recorded each run with the reason; does not make the run partial (nothing is expected from it)

# Partner measures: not read in this step (docs/finlit-ai/TRADE-POLICY.md says why).
NEXT = {
    "ustr": "USTR (ustr.gov): US tariff actions on India's exports; the next family, after DGFT's lists are proven live",
    "eu_oj": "The EU Official Journal (eur-lex.europa.eu): EU trade-defence measures on Indian goods; the next family after USTR",
}
