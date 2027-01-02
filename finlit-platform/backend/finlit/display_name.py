"""Task #922: a fund's name as it is shown. AMFI sends about one name in eight in capitals ("SBI SMALL CAP FUND"); the app has always written those in title case
(frontend/src/lib/displayName.ts, task #542) while the server's own page and search title kept the capitals. This is the same rule for the server, so a
page has one heading. tests/test_fund_names_922.py holds the two word lists and a set of names to each other: change both files together."""
from __future__ import annotations

import re

ABBREV = frozenset(
    ("SBI ICICI HDFC UTI IDFC LIC DSP HSBC PGIM PPFAS JM WOC NJ BOI BNP ETF ETFS PSU IT ITI ELSS IDCW FMCG ESG MNC US NRI CPSE PSE "
          "BFSI AMC ITC NHPC NTPC SRF LNG ONGC GAIL IRCTC NMDC BHEL PI KPR CMS ABB MRF UPL ACC BEL BPCL HPCL IOC IGL MGL NCC RBL HCL TCS "
          "AU ESAB RHI CG KEI JSW JK SKF ZF TTK EID GE TD T&D IPCA SBFC CSB PB DLF PVR IRB MOIL NBCC SJVN RVNL IRFC HUDCO REC PFC BSE "
          "CDSL MCX CAMS HAL BDL GRSE DCB IIFL LG MIM BLW KFIN NSE CESC GMR IEX LTIM TVS DOMS PNB IDBI UCO BOB AIA VIP KNR PNC EPL PTC "
          "GHCL TTML ZEE NLC MMTC KIMS SAIL INOX ICRA CRISIL NIIT MTAR LT BSES CCL GNFC GSFC GSPL KEC NOCIL PCBL RITES SIS TBO IREDA").split())
MIXED = {"FOF": "FoF", "BEES": "BeES"}
_KEEP = re.compile(r"(Ltd|It|Lt|Pi|Au|Ge|Cg|Jk|Lg|Pb|Td|Us|Aia|Vip|Zee)")      # short forms that are also ordinary words when written in mixed case


def _word(w: str) -> str:
    bare = re.sub(r"[().,]", "", w)
    if bare in MIXED:
        return w.replace(bare, MIXED[bare], 1)
    if bare in ABBREV:
        return w
    return re.sub(r"(^|[-(&./])([^\W\d_])", lambda m: m[1] + m[2].upper(), w.lower())


def display_name(raw: object) -> str:
    """ "SBI HEALTHCARE OPPORTUNITIES FUND" -> "SBI Healthcare Opportunities Fund"; a name with lower-case letters is the fund house's own spelling and is
    kept, except a known short form ("Etf", "FOF") and "Of", "And" and "The" inside it."""
    n = " ".join(str(raw or "").split())
    shouting = n == n.upper() and re.search(r"[A-Z]{3}", n)
    out = []
    for w in n.split(" "):
        up = w.upper()
        if shouting:
            out.append(_word(w))
        elif up in MIXED:
            out.append(MIXED[up])
        else:
            out.append(up if up in ABBREV and re.fullmatch(r"[A-Z][a-z]+", w) and not _KEEP.fullmatch(w) else w)
    text = re.sub(r"(?<=\S )\b(Of|And|The)\b(?=\s)", lambda m: m[1].lower(), " ".join(out))
    return re.sub(r"\s+(Limited|Ltd\.)$", " Ltd", text, flags=re.I)
