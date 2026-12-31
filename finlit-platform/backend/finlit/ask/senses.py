"""Acronyms with two common finance meanings in India, and the words that tell them apart (the coordinator, 27 Dec 2026: "What is LTV in
a gold loan?" was given Lifetime value). The words beside the acronym decide: exactly one meaning's cue words in the question gives that
meaning; both cued, or neither, gives none, never the first in the Glossary's index. One table, called by ask/nearest (the Glossary term a
question names) and by ask/explain (the meaning it explains), so the two never disagree. A meaning the Glossary does not hold yet still has
its row: when it is the one cued, the answer is none, not the other meaning. Pure: tested."""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple
from .sentsplit import drop_brackets


def _cues(*words: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(words) + r")(?![A-Za-z0-9])", re.I)


# acronym -> [(meaning, as the Glossary names it before any bracket; cue words)]
SENSES: Dict[str, List[Tuple[str, re.Pattern]]] = {
    "LTV": [("Loan-to-value", _cues(r"loans?", r"gold loans?", r"mortgages?", r"home loans?", r"housing financ\w*", r"lend\w*", r"NBFCs?",
                                    r"collateral", r"pledg\w*", r"borrow\w*", r"LAP", r"against property", r"RBI cap", r"flats?", r"houses?", r"property",
                                    r"homes?", r"cars?")),
            ("Lifetime value", _cues(r"customers?", r"users?", r"subscribers?", r"CAC", r"cohorts?", r"churn", r"retention", r"SaaS", r"D2C",
                                     r"apps?", r"unit economics", r"acquisition cost"))],
    "PCR": [("Put-call ratio", _cues(r"options?", r"puts?", r"calls?", r"F&O", r"OI", r"open interest", r"expiry", r"derivatives?",
                                     r"strikes?", r"Nifty", r"Bank Nifty", r"sentiment", r"traders?", r"trading", r"index")),
            ("Provision coverage ratio", _cues(r"banks?", r"NPAs?", r"GNPA", r"NNPA", r"provision\w*", r"bad loans?", r"asset quality",
                                               r"slippages?", r"lenders?", r"NBFCs?", r"stressed"))],
    "NII": [("Net interest income and NIM", _cues(r"banks?", r"NBFCs?", r"lenders?", r"NIM", r"margins?", r"loans?", r"deposits?", r"advances",
                                          r"interest earned", r"interest expended")),
            ("NII (non-institutional investor) or HNI", _cues(r"IPOs?", r"subscri\w*", r"HNIs?", r"QIBs?", r"RIIs?", r"bids?", r"allot\w*",
                                                       r"anchor", r"categor(?:y|ies)", r"retail portion", r"quotas?",
                                                       r"public issues?", r"retail investors?"))],
    "EV": [("Enterprise value", _cues(r"valuations?", r"EBITDA", r"multiples?", r"debt", r"market cap\w*", r"equity value", r"net debt",
                                      r"acquisitions?", r"takeover")),
           ("Electric vehicle", _cues(r"electric", r"batter(?:y|ies)", r"charging", r"two-wheelers?", r"cars?", r"auto\w*", r"vehicles?",
                                      r"FAME", r"PLI", r"lithium", r"adoption", r"penetration", r"scooters?"))],
    "CV": [("Coefficient of variation", _cues(r"volatility", r"standard deviation", r"returns?", r"dispersion", r"mean", r"variance",
                                              r"risk per unit")),
           ("Commercial vehicle", _cues(r"trucks?", r"bus(?:es)?", r"M&HCV", r"MHCV", r"LCVs?", r"auto\w*", r"vehicles?", r"freight",
                                        r"fleet", r"tonnage", r"Ashok Leyland", r"Eicher", r"Tata Motors"))],
    "PV": [("Discount rate and present value", _cues(r"discount\w*", r"cash flows?", r"DCF", r"NPV", r"future value", r"annuit\w*", r"time value", r"bonds?",
                                                    r"today's value", r"worth today")),
           ("Passenger vehicle", _cues(r"cars?", r"SUVs?", r"auto\w*", r"vehicles?", r"dispatch\w*", r"registrations?", r"Maruti", r"Hyundai",
                                       r"Mahindra", r"Tata Motors", r"wholesales?", r"retail sales"))],
    "CA": [("Current account", _cues(r"deficit", r"surplus", r"balance of payments", r"BoP", r"GDP", r"exports?", r"imports?", r"rupee",
                                     r"CASA", r"savings account", r"remittances?")),
           ("Chartered accountant", _cues(r"ICAI", r"audit firms?", r"auditors?", r"exams?", r"profession\w*", r"qualif\w*", r"articleship",
                                          r"career"))],
    "CFO": [("Operating cash flow", _cues(r"cash flows?", r"FCF", r"free cash", r"capex", r"working capital", r"EBITDA", r"conversion",
                                          r"operations", r"PAT", r"accruals?")),
            ("Chief financial officer", _cues(r"resign\w*", r"appoint\w*", r"steps? down", r"stepped down", r"quit\w*", r"exits?",
                                              r"CEO", r"management", r"said", r"says", r"told", r"interview", r"commentary", r"new"))],
    "GP": [("General partner", _cues(r"LPs?", r"limited partners?", r"funds?", r"private equity", r"PE", r"VC", r"venture", r"carry",
                                     r"carried interest", r"commitments?", r"GP-led")),
           ("Gross profit", _cues(r"margins?", r"revenue", r"sales", r"COGS", r"cost of goods", r"raw materials?", r"EBITDA"))],
    "OI": [("Open interest", _cues(r"options?", r"futures", r"F&O", r"contracts?", r"expiry", r"derivatives?", r"puts?", r"calls?", r"PCR",
                                   r"strikes?", r"long", r"short", r"build-?up")),
           ("Other income", _cues(r"results?", r"quarter\w*", r"profit", r"PAT", r"treasury", r"non-operating", r"interest income",
                                  r"dividend income"))],
    "TB": [("Trial balance", _cues(r"ledgers?", r"debits?", r"journal", r"bookkeeping", r"accounting entries")),
           ("Treasury bill", _cues(r"RBI", r"auctions?", r"91-day", r"182-day", r"364-day", r"yields?", r"government", r"money market",
                                   r"T-bills?"))],
    "IM": [("Investment memorandum", _cues(r"deals?", r"M&A", r"buyers?", r"sellers?", r"teaser", r"bankers?", r"sale process")),
           ("Initial margin", _cues(r"F&O", r"futures", r"options?", r"SPAN", r"exposure margin", r"brokers?", r"peak margin"))],
    "ATM": [("In the money, at the money and out of the money", _cues(r"options?", r"strikes?", r"calls?", r"puts?", r"premiums?",
                                                                       r"IV", r"implied volatility", r"ITM", r"OTM")),
            ("Automated teller machine", _cues(r"cash", r"withdraw\w*", r"debit cards?", r"cards?", r"machines?", r"interchange",
                                               r"branch\w*"))],
}


def pick(acronym: str, question: str) -> Optional[Tuple[str, ...]]:
    """None when the acronym is not in the table (carry on as before); ("term", meaning) when exactly one meaning is cued; ("none",) when
    both or neither are (the coordinator: never the first in the index). The acronym itself is not a cue for anything."""
    rows = SENSES.get(acronym)
    if rows is None:
        return None
    rest = re.sub(r"(?<![A-Za-z0-9])" + re.escape(acronym) + r"(?![A-Za-z0-9])", " ", question or "")
    cued = [name for name, rx in rows if rx.search(rest)]
    return ("term", cued[0]) if len(cued) == 1 else ("none",)


def term_named(meaning: str, terms: List[Dict]) -> Optional[Dict]:
    """The Glossary term a meaning names: its name before any bracket, case aside; None when the Glossary does not hold it yet."""
    want = meaning.lower()
    for t in terms:
        name = " ".join(str(t.get("term") or "").split())
        if name.lower() == want or drop_brackets(name).strip().lower() == want:
            return t
    return None
