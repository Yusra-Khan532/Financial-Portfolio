"""The ten kinds of company news that are sent, and what is left out (the pack's alert-rules.md, section 4): the one list for the page, the sorter and the review page."""
from __future__ import annotations

from typing import Dict, List

KINDS: List[Dict[str, str]] = [
    {"id": "fraud", "name": "Fraud, loan default or insolvency", "when": "Always"},
    {"id": "resignation", "name": "Auditor, CEO, MD or CFO resigns", "when": "Always"},
    {"id": "action", "name": "Action by SEBI, a court or a tax office", "when": "If serious or large"},
    {"id": "rating_cut", "name": "Credit rating cut", "when": "Always"},
    {"id": "buyback_bonus", "name": "Buyback or bonus shares", "when": "Always"},
    {"id": "order", "name": "Order won or lost", "when": "If large for the company"},
    {"id": "deal", "name": "Takeover, merger, demerger or sale of a business", "when": "If large for the company"},
    {"id": "promoter", "name": "Promoter sells shares or pledges more", "when": "If 1% or more"},
    {"id": "plant", "name": "Plant starts, shuts, or has a fire or strike", "when": "If it affects sales"},
    {"id": "licence", "name": "Key licence or approval won or lost", "when": "Always"},
]
IDS = [k["id"] for k in KINDS]
LEFT_OUT = ("Left out: rating reaffirmed, share split, meeting notices, newspaper ads, trading window, staff shares, analyst meets, and compliance forms.")
