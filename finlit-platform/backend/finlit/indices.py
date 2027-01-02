"""Market indices: live prices for every NSE and BSE index, and each index's valuation history (P/E, P/B, dividend yield).

Straight from the data providers, not through the site backend. Every index, its P/E, P/B and yield, and its history come from FinEdge.
When Dhan is set up (finlit/dhan.py), the level, day move and day range of each index in DHAN_INDEX come from Dhan instead while the
market is open (09:15 to 15:30 IST, weekdays) and until the closing auction is over; an index Dhan does not answer for, or answers for
implausibly, keeps FinEdge's figures. In the evening every index shows FinEdge's row of the day once it is filed, until then Dhan's reading
of 15:50 or later (is_final). Answers are kept in Redis and served at once: index prices are fresh
for a minute while the market is open (15 minutes otherwise), valuation history for six hours; past that the saved copy is still served
instantly while one background call refreshes it, so Dhan is asked at most once a minute however many people are reading. Prices are
public (the strip at the top of every page uses them); valuation history is a Gold tool.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import statistics
import time
import zlib
from datetime import date, datetime, time as dtime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request, Response

from .auth.routes import NO_STORE, Ctx, fail
from .finedge import FinEdgeClient, FinEdgeError
from .premium import premium_ctx
from .background import spawn
from .dhan import DhanClient, DhanError, plausible, to_quote

log = logging.getLogger("finlit.indices")
router = APIRouter(prefix="/api/indices")
IST = ZoneInfo("Asia/Kolkata")
CODE = re.compile(r"^[A-Z0-9]{2,24}$")
KEEP = 7 * 24 * 3600            # how long a saved answer may still be served while a refresh runs
HISTORY_YEARS = 5
# 24 Dec 2026 (for #899, CMD-10): the history route may reach further back than the live five years, from the stored days FinEdge gave the
# capture (finlit/index_history.py, index_levels)
MAX_YEARS = 30


def pack_saved(value: Any, t: Optional[float] = None) -> bytes:
    """A saved index answer as Redis keeps it: {"t": when it was saved, "v": the answer}, zlib-compressed. Five years of daily rows are about 250 KB as
    plain text and about 45 KB compressed; on 11 Dec 2026 the plain copies (idx:val, idx:px: about 550 of them) filled Redis's 256 MB, so it kept
    throwing answers out (281,654 by then; 63% found) and most of what it held sat in swap. Reading one back costs under a millisecond."""
    return zlib.compress(json.dumps({"t": time.time() if t is None else t, "v": value}, separators=(",", ":")).encode(), 6)


def read_saved(raw: Any) -> Optional[Dict[str, Any]]:
    """{"t", "v"} of a saved index answer, compressed (pack_saved) or plain JSON (a copy saved before the change, or by another writer); None when
    nothing is saved. A damaged copy raises, as json.loads did, so every caller keeps its own handling."""
    if not raw:
        return None
    if isinstance(raw, str):
        return json.loads(raw)
    if raw[:1] in (b"{", b"["):
        return json.loads(raw)
    return json.loads(zlib.decompress(raw))
# Shown first, in this order: the strip at the top of the site and the key tiles on the dashboard.
KEY = ["NIF50", "SNSXSENSEX", "NIFBAN", "NIFMID100", "NIFSMA100", "NIFIT", "INDVIX"]
DHAN_KEY, DHAN_IDS_KEY = "idx:dhan", "idx:dhan:ids"
DHAN_FRESH = 60                 # seconds between Dhan calls while the market is open
DHAN_MAX_AGE = 180              # a saved Dhan reading older than this is not shown (its refresh is failing): FinEdge's figures are
DHAN_LIMIT = 0.10               # a Dhan level further than this from the last one held is refused for that index
SESSION = (dtime(9, 15), dtime(15, 30))
# Task #960 (31 Dec 2026): since 7 Dec 2026 the shares with F&O get their official close in a closing auction from 15:30 to 15:40, matched by 15:45 (SEBI
# circular of 15 Oct 2026), so an index's close is known only after it. The last reading was taken at 15:38 and stayed as "the day's final level" until
# midnight: Nifty 50 at 25,260.40 (+0.72%) on 31 Dec against NSE's 25,309.90 (+0.92%); 110 of 128 indices differed.
FINAL_FROM = dtime(15, 50)      # a level is the day's close only when it was read at or after this: the ONE place that says so (is_final)
DHAN_UNTIL = dtime(16, 0)       # Dhan is asked up to here
FINAL_TRY_UNTIL = dtime(23, 0)  # a closing reading that is still missing is tried again up to here (final_owed)
FINAL_RETRY = 300               # seconds between those tries

# Our index (FinEdge code) -> (Dhan security id under IDX_I, Dhan SYMBOL_NAME, the name the site shows), read off Dhan's instrument file
# by hand, one by one: only where Dhan's row is unmistakably the same index. Not matched by similar names at run time, and an entry is used
# only while the stored instrument file still has that id with that symbol on the same exchange, and FinEdge still calls the code by that
# name. Left out on purpose: indices Dhan does not carry (BSE SmallCap, MidCap, LargeCap; NIFTY500 Healthcare ...), FinEdge's stale
# second SENSEX (SNSXBSE30), and BSE rows whose Dhan name differs from ours (Dhan's "BSE Basic Materials" for our "BSE Commodities",
# "BSE Finance" for "BSE Financial Services", "Consumer Discretionary Goods & Services", "BSE India Leaders", "BSE India Technology",
# "BSE Service Sector", "BSE Business Grps Ex Fin Services"), even where the symbol suggests a match.
DHAN_INDEX: Dict[str, Tuple[str, str, str]] = {
    "NIF50": ("13", "NIFTY", "Nifty 50"),   # Dhan: Nifty 50
    "NIFBAN": ("25", "BANKNIFTY", "Nifty Bank"),   # Dhan: Nifty Bank
    "NIFMID100": ("37", "NIFTY MID100 FREE", "NIFTY MIDCAP 100"),   # Dhan: NIFTY Midcap 100
    "NIFSMA100": ("5", "NIFTY SMALLCAP 100", "NIFTY Smallcap 100"),   # Dhan: NIFTY Smallcap 100
    "NIFIT": ("29", "NIFTYIT", "Nifty IT"),   # Dhan: Nifty IT
    "INDVIX": ("21", "INDIA VIX", "INDIA VIX"),   # Dhan: India VIX
    "NIFNEX50": ("38", "NIFTYNXT50", "Nifty Next 50"),   # Dhan: Nifty Next 50
    "NIF100": ("17", "NIFTY 100", "Nifty 100"),   # Dhan: NIFTY 100
    "NIF200": ("18", "NIFTY 200", "Nifty 200"),   # Dhan: NIFTY 200
    "NIF500": ("19", "NIFTY 500", "Nifty 500"),   # Dhan: NIFTY 500
    "NIFMID150": ("1", "NIFTY MIDCAP 150", "Nifty Midcap 150"),   # Dhan: NIFTY Midcap 150
    "NIFSMA250": ("3", "NIFTY SMALLCAP 250", "Nifty smallcap 250"),   # Dhan: NIFTY Smallcap 250
    "NIFSMA50": ("22", "NIFTY SMALLCAP 50", "NIFTY SMALLCAP 50"),   # Dhan: Nifty Smallcap 50
    "NIFMID50": ("20", "NIFTYMCAP50", "Nifty Midcap 50"),   # Dhan: Nifty Mid Cap 50
    "NIFLAR250": ("6", "NIFTY LARGEMID250", "NIFTY LargeMidcap 250"),   # Dhan: Nifty Largemid250
    "NIFMID400": ("7", "NIFTY MIDSMALLCAP 400", "Nifty MidSmallcap 400"),   # Dhan: Nifty MidSmallCap 400
    "NIFMIC250": ("444", "NIFTY MICROCAP250", "NIFTY MICROCAP 250"),   # Dhan: Nifty Microcap 250
    "NIFTOTMAR": ("443", "NIFTY TOTAL MKT", "NIFTY TOTAL MARKET"),   # Dhan: Nifty Total mkt
    "NIFMIDSEL2": ("442", "MIDCPNIFTY", "NIFTY MIDCAP SELECT"),   # Dhan: Nifty Midcap Select
    "NIFFINSER": ("27", "FINNIFTY", "Nifty Financial Services"),   # Dhan: Finnifty
    "NIFAUT": ("14", "NIFTY AUTO", "Nifty Auto"),   # Dhan: NIFTY Auto
    "NIFPRIBAN": ("15", "NIFTY PVT BANK", "Nifty Private Bank"),   # Dhan: NIFTY Private Bank
    "NIFFMC": ("28", "NIFTY FMCG", "Nifty FMCG"),   # Dhan: NIFTY FMCG
    "NIFMED": ("30", "NIFTY MEDIA", "Nifty Media"),   # Dhan: NIFTY Media
    "NIFMET": ("31", "NIFTY METAL", "Nifty Metal"),   # Dhan: NIFTY Metal
    "NIFPHA": ("32", "NIFTY PHARMA", "Nifty Pharma"),   # Dhan: NIFTY Pharma
    "NIFPSUBAN": ("33", "NIFTY PSU BANK", "Nifty PSU Bank"),   # Dhan: NIFTY PSU Bank
    "NIFREA": ("34", "NIFTY REALTY", "Nifty Realty"),   # Dhan: NIFTY Realty
    "NIFENE": ("42", "NIFTY ENERGY", "Nifty Energy"),   # Dhan: NIFTY Energy
    "NIFINF": ("43", "NIFTYINFRA", "Nifty Infrastructure"),   # Dhan: NIFTY Infra
    "NIFMNC": ("44", "NIFTY MNC", "Nifty MNC"),   # Dhan: NIFTY MNC
    "NIFCPS": ("45", "NIFTYCPSE", "Nifty CPSE"),   # Dhan: Nifty CPSE
    "NIFPSE": ("41", "NIFTYPSE", "Nifty PSE"),   # Dhan: Nifty PSE
    "NIFSERSEC": ("46", "NIFTY SERV SECTOR", "Nifty Services Sector"),   # Dhan: NIFTY Services Sector
    "NIFCOM": ("39", "NIFTY COMMODITIES", "Nifty Commodities"),   # Dhan: Nifty Commodities
    "NIFINDCON": ("40", "NIFTY CONSUMPTION", "Nifty India Consumption"),   # Dhan: NIFTY Consumption
    "NIFHEAIND": ("447", "NIFTY HEALTHCARE", "NIFTY HEALTHCARE INDEX"),   # Dhan: Nifty Healthcare
    "NIFCONDUR": ("466", "NIFTY CONSR DURBL", "NIFTY CONSUMER DURABLES"),   # Dhan: Nifty Consumer Durable
    "NIFOILGAS": ("470", "NIFTY OIL AND GAS", "NIFTY OIL & GAS"),   # Dhan: Nifty Oil and Gas
    "NIFMIDHEA": ("471", "NIFTY MIDSML HLTH", "Nifty MidSmall Healthcare"),   # Dhan: Nifty MidSmall Healthcare
    "NIFINDDIG2": ("473", "NIFTY IND DIGITAL", "NIFTY INDIA DIGITAL"),   # Dhan: Nifty India Digital
    "NIFINDMAN": ("474", "NIFTY INDIA MFG", "NIFTY INDIA MANUFACTURING"),   # Dhan: Nifty India Manufacturing
    "NIFINDCORGRO4": ("475", "NIFTY TATA 25 CAP", "Nifty India Corporate Group Index - Tata Group 25% Cap"),   # Dhan: Nifty India Corporate Group Index - Tata Group 25% Cap
    "NIFMULINDMAN": ("476", "NIFTY MULTI MFG", "Nifty500 Multicap India Manufacturing 50:30:20"),   # Dhan: Nifty 500 Multicap India Manufacturing 50:30:20
    "NIFMULINF503": ("477", "NIFTY MULTI INFRA", "Nifty500 Multicap Infrastructure 50:30:20"),   # Dhan: Nifty 500 Multicap Infrastructure 50:30:20
    "NIFESG": ("478", "NIFTY100 ESG", "NIFTY100 ESG"),   # Dhan: Nifty100 ESG
    "NIFESGSECLEA": ("479", "NIFTY100ESGSECLDR", "Nifty100 ESG Sector Leaders"),   # Dhan: Nifty100 ESG Sector Leaders
    "NIFENHESG": ("832", "Nifty100 Enh ESG", "NIFTY100 ENHANCED ESG"),   # Dhan: Nifty 100 Enhanced ESG
    "NIFMOM30": ("480", "NIFTY200MOMENTM30", "Nifty200 Momentum 30"),   # Dhan: Nifty 200 Momentum 30
    "NIFALP302": ("481", "NIFTY200 ALPHA 30", "NIFTY200 ALPHA 30"),   # Dhan: Nifty 200 Alpha 30
    "NIFALPLOWVOL": ("482", "NIFTY ALPHALOWVOL", "NIFTY ALPHA LOW-VOLATILITY 30"),   # Dhan: Nifty Alpha Low Volatility 30
    "NIFMIDMOM50": ("483", "NIFTYM150MOMNTM50", "Nifty Midcap150 Momentum 50"),   # Dhan: Nifty Midcap150 Momentum 50
    "NIFDIVPOI": ("484", "NIFTY50 DIV POINT", "NIFTY50 Dividend Points"),   # Dhan: Nifty 50 Dividend Points
    "NIFEQUWEI2": ("485", "NIFTY50 EQL WGT", "Nifty50 Equal Weight"),   # Dhan: Nifty 50 Equal Weight
    "NIFPR1XINV": ("486", "NIFTY50 PR 1X INV", "Nifty50 PR 1x Inverse"),   # Dhan: Nifty 50 PR 1x Inverse
    "NIFPR2XLEV": ("487", "NIFTY50 PR 2X LEV", "Nifty50 PR 2x Leverage"),   # Dhan: Nifty 50 PR 2x Leverage
    "NIFTR1XINV": ("488", "NIFTY50 TR 1X INV", "Nifty50 TR 1x Inverse"),   # Dhan: Nifty 50 TR 1x Inverse
    "NIFTR2XLEV": ("489", "NIFTY50 TR 2X LEV", "Nifty50 TR 2x Leverage"),   # Dhan: Nifty 50 TR 2x Leverage
    "NIFQUA30": ("490", "NIFTY200 QUALTY30", "NIFTY200 QUALITY 30"),   # Dhan: Nifty 200 Quality 30
    "NIFEVNEWAGEA": ("491", "NIFTY EV", "Nifty EV & New Age Automotive"),   # Dhan: Nifty EV and New Age Auto
    "NIFSMAMOMQUA": ("492", "NIFTYSML250MQ 100", "Nifty Smallcap250 Momentum Quality 100"),   # Dhan: Nifty Smallcap250 Momentum Quality 100
    "NIFINDDEF": ("493", "NIFTY IND DEFENCE", "NIFTY INDIA DEFENCE"),   # Dhan: Nifty India Defence
    "NIFTOP10EQUW": ("494", "NIFTY TOP 10 EW", "Nifty Top 10 Equal Weight"),   # Dhan: Nifty Top 10 Equal Weight
    "NIFFINSEREXB": ("495", "NIFTY FINSEREXBNK", "NIFTY FINANCIAL SERVICES EX-BANK"),   # Dhan: Nifty Financial Services Ex Bank
    "NIFVAL30": ("496", "NIFTY200 VALUE 30", "Nifty200 Value 30"),   # Dhan: Nifty 200 Value 30
    "NIFMULMOMQUA": ("497", "NIFTY MULTI MQ 50", "Nifty500 Multicap Momentum Quality 50"),   # Dhan: Nifty 500 Multicap Momentum Quality 50
    "NIFMOM50": ("498", "NIFTY500MOMENTM50", "Nifty500 Momentum 50"),   # Dhan: Nifty 500 Momentum 50
    "NIFALPQUALOW": ("801", "Nifty AQL 30", "NIFTY ALPHA QUALITY LOW-VOLATILITY 30"),   # Dhan: Nifty Alpha Quality Low Volatility 30
    "NIFALPQUAVAL": ("802", "Nifty AQLV 30", "NIFTY ALPHA QUALITY VALUE LOW-VOLATILITY 30"),   # Dhan: Nifty Alpha Quality Value Low Vol 30
    "NIFCAPMAR": ("803", "Nifty Capital Mkt", "Nifty Capital Markets"),   # Dhan: Nifty Capital Markets
    "NIFCORHOU": ("804", "Nifty CoreHousing", "Nifty Core Housing"),   # Dhan: Nifty Core Housing
    "NIFINDSEL5CO": ("805", "Nifty Corp MAATR", "NIFTY INDIA SELECT 5 CORPORATE GROUPS (MAATR)"),   # Dhan: Nifty India Select 5 Corp Grps (MAATR)
    "NIFHIGBET50": ("813", "Nifty HighBeta 50", "Nifty High Beta 50"),   # Dhan: Nifty High Beta 50
    "NIFHOU": ("814", "Nifty Housing", "NIFTY HOUSING"),   # Dhan: Nifty Housing
    "NIFINDTOU": ("815", "Nifty Ind Tourism", "Nifty India Tourism"),   # Dhan: Nifty India Tourism
    "NIFIPO": ("816", "Nifty IPO", "NIFTY IPO"),   # Dhan: Nifty IPO
    "NIFMOB": ("818", "Nifty Mobility", "NIFTY MOBILITY"),   # Dhan: Nifty Mobility
    "NIFMIDFINSER": ("819", "Nifty MS Fin Serv", "Nifty MidSmall Financial Services"),   # Dhan: Nifty Mid Small Financial Services
    "NIFMIDINDCON": ("820", "Nifty MS Ind Cons", "NIFTY MIDSMALL INDIA CONSUMPTION"),   # Dhan: Nifty Mid Small India Consumption
    "NIFMIDITTEL": ("821", "Nifty MS IT Telcm", "Nifty MidSmall IT & Telecom"),   # Dhan: Nifty Mid Small IT Telecom
    "NIFINDNEWAGE": ("822", "Nifty New Consump", "NIFTY INDIA NEW AGE CONSUMPTION"),   # Dhan: Nifty India New Age Consumption
    "NIFNONCYCCON": ("823", "Nifty NonCyc Cons", "NIFTY NON-CYCLICAL CONSUMER"),   # Dhan: Nifty Non Cyclical Consumer
    "NIFQUALOWVOL": ("824", "Nifty Qlty LV 30", "NIFTY QUALITY LOW-VOLATILITY 30"),   # Dhan: Nifty Quality Low Volatility 30
    "NIFRUR": ("825", "Nifty Rural", "NIFTY RURAL"),   # Dhan: Nifty Rural
    "NIFSHA25": ("826", "Nifty Shariah 25", "Nifty Shariah 25"),   # Dhan: Nifty Shariah 25
    "NIFSMAQUA50": ("827", "Nifty Sml250 Q50", "Nifty Smallcap250 Quality 50"),   # Dhan: Nifty Smallcap 250 Quality 50
    "NIFTOP15EQUW": ("828", "Nifty Top 15 EW", "NIFTY TOP 15 EQUAL WEIGHT"),   # Dhan: Nifty Top 15 Equal Weight
    "NIFTOP20EQUW": ("829", "Nifty Top 20 EW", "NIFTY TOP 20 EQUAL WEIGHT"),   # Dhan: Nifty Top 20 Equal Weight
    "NIFTRALOG": ("830", "Nifty Trans Logis", "NIFTY TRANSPORTATION & LOGISTICS"),   # Dhan: Nifty Transportation Logistics
    "NIFALP30": ("831", "Nifty100 Alpha 30", "NIFTY100 ALPHA 30"),   # Dhan: Nifty 100 Alpha 30
    "NIFSHA": ("833", "Nifty50 Shariah", "Nifty50 Shariah"),   # Dhan: Nifty 50 Shariah
    "NIFEQUWEI3": ("834", "Nifty500 EW", "Nifty500 Equal Weight"),   # Dhan: Nifty 500 Equal Weight
    "NIFLAREQUCAP": ("835", "Nifty500 LMS Eql", "Nifty500 LargeMidSmall Equal-Cap Weighted"),   # Dhan: Nifty 500 Lrg Mid Sml Equal Wtd
    "NIFLOWVOL502": ("836", "Nifty500 LowVol50", "NIFTY500 LOW VOLATILITY 50"),   # Dhan: Nifty 500 Low Volatility 50
    "NIFMULMQV50": ("837", "Nifty500 MQVLv50", "NIFTY500 MULTIFACTOR MQVLV 50"),   # Dhan: Nifty 500 Multifactor MQVLv 50
    "NIFQUA50": ("838", "Nifty500 Qlty50", "NIFTY500 QUALITY 50"),   # Dhan: Nifty 500 Quality 50
    "NIFSHA2": ("839", "Nifty500 Shariah", "NIFTY500 SHARIAH"),   # Dhan: Nifty 500 Shariah
    "NIFVAL50": ("840", "Nifty500 Value 50", "NIFTY500 VALUE 50"),   # Dhan: Nifty 500 Value 50
    "NIFMIDMOMQUA": ("841", "NiftyMS400 MQ 100", "Nifty MidSmallcap400 Momentum Quality 100"),   # Dhan: Nifty Mid Small 400 MQ 100
    "NIFEQUWEI": ("10", "NIFTY100 EQUAL WEIGHT", "NIFTY100 EQUAL WEIGHT"),   # Dhan: Nifty100 Equal Weight
    "NIFLOWVOL30": ("11", "NIFTY100 LOW VOLATILITY 30", "NIFTY100 LOW VOLATILITY 30"),   # Dhan: Nifty 100 Low Volatility 30
    "NIFALP50": ("12", "NIFTY ALPHA 50", "Nifty Alpha 50"),   # Dhan: NIFTY ALPHA 50
    "NIFMIDLIQ15": ("16", "NIFTY MID LIQ 15", "Nifty Midcap Liquid 15"),   # Dhan: Nifty Midcap Liquid 15
    "NIFLIQ15": ("35", "NIFTY100 LIQ 15", "Nifty100 Liquid 15"),   # Dhan: Nifty100 Liquid 15
    "NIFDIVOPP502": ("284", "NIFTY DIV OPPS 50", "NIFTY DIVIDEND OPPORTUNITIES 50"),   # Dhan: Nifty Dividend Opportunities 50
    "NIFGROSEC15": ("285", "NIFTY GROWSECT 15", "Nifty Growth Sectors 15"),   # Dhan: Nifty Growth Sectors 15
    "NIFVAL20": ("286", "NIFTY50 VALUE 20", "Nifty50 Value 20"),   # Dhan: Nifty50 Value 20 Index
    "NIFQUA302": ("287", "NIFTY100 QUALTY30", "NIFTY100 QUALITY 30"),   # Dhan: Nifty100 Qualty30
    "NIFMIDQUA50": ("446", "NIFTY M150 QLTY50", "NIFTY MIDCAP150 QUALITY 50"),   # Dhan: NIFTY Midcap150 Quality 50
    "NIFFINSER255": ("469", "NIFTY FINSRV25 50", "Nifty Financial Services 25/50"),   # Dhan: Nifty Financial Services 25/50
    "NIFMUL502": ("467", "NIFTY500 MULTICAP", "NIFTY500 MULTICAP 50:25:25"),   # Dhan: Nifty 500 Multicap 50:25:25
    "SNSXSENSEX": ("51", "SENSEX", "BSE SENSEX"),   # Dhan: Sensex
    "SNSXBANKEX": ("69", "BANKEX", "BSE BANKEX"),   # Dhan: BSE BANKEX
    "SNSXBSE100": ("65", "BSE100", "BSE 100"),   # Dhan: BSE 100
    "SNSXBSE200": ("66", "BSE200", "BSE 200"),   # Dhan: BSE 200
    "SNSXBSE500": ("67", "BSE500", "BSE 500"),   # Dhan: BSE 500
    "SNSX50": ("83", "SNSX50", "BSE SENSEX 50"),   # Dhan: BSE Sensex 50
    "SNSXSNSXT50": ("310", "SNXT50", "BSE SENSEX Next 50"),   # Dhan: Sensex Next 50 Index
    "SNSXSNSXN30": ("98", "SNXN30", "BSE SENSEX NEXT 30"),   # Dhan: BSE Sensex Next 30
    "SNSX60": ("860", "SNSX60", "BSE SENSEX SIXTY"),   # Dhan: BSE Sensex 60
    "SNSXSS6535": ("861", "SS6535", "BSE SENSEX SIXTY 65:35"),   # Dhan: BSE Sensex Sixty 65:35
    "SNSXSENEQW": ("859", "SENEQW", "BSE SENSEX EQUAL WEIGHT"),   # Dhan: BSE Sensex Equal Weight
    "SNSXAUTO": ("68", "AUTO", "BSE AUTO"),   # Dhan: BSE Auto
    "SNSXBSECD": ("70", "BSE CD", "BSE CONSUMER DURABLES"),   # Dhan: BSE Consumer Durables
    "SNSXBSECG": ("71", "BSE CG", "BSE CAPITAL GOODS"),   # Dhan: BSE Capital Goods
    "SNSXBSEFMCG": ("72", "BSEFMC", "BSE Fast Moving Consumer Goods"),   # Dhan: BSE FMCG
    "SNSXBSEHC": ("73", "BSE HC", "BSE Healthcare"),   # Dhan: BSE Healthcare
    "SNSXBSEIT": ("74", "BSE IT", "BSE Information Technology"),   # Dhan: BSE IT
    "SNSXMETAL": ("75", "METAL", "BSE METAL"),   # Dhan: BSE Metals
    "SNSXOILGAS": ("76", "OILGAS", "BSE OIL & GAS"),   # Dhan: BSE Oil and Gas
    "SNSXPOWER": ("77", "POWER", "BSE POWER"),   # Dhan: BSE Power
    "SNSXBSEPSU": ("78", "BSEPSU", "BSE PSU"),   # Dhan: BSE PSU
    "SNSXREALTY": ("79", "REALTY", "BSE REALTY"),   # Dhan: BSE Realty
    "SNSXTECK": ("80", "TECK", "BSE TECK"),   # Dhan: BSE TECk
    "SNSXBSEPBI": ("52", "BSEPBI", "BSE Private Banks Index"),   # Dhan: BSE Private Banks Index
    "SNSXESG100": ("53", "ESG100", "BSE 100 ESG Index"),   # Dhan: BSE 100 ESG
    "SNSXLCTMCI": ("54", "LCTMCI", "BSE 100 LargeCap TMC Index"),   # Dhan: BSE 100 LargeCap TMC Index
    "SNSXLMI250": ("55", "LMI250", "BSE 250 LargeMidCap Index"),   # Dhan: BSE 250 Large Mid
    "SNSXMID150": ("56", "MID150", "BSE 150 MidCap Index"),   # Dhan: BSE 150 MidCap
    "SNSXMSL400": ("57", "MSL400", "BSE 400 MidSmallCap Index"),   # Dhan: BSE 400 Mid Small
    "SNSXSML250": ("309", "SML250", "BSE 250 SmallCap Index"),   # Dhan: BSE 250 Small Cap
    "SNSXBSEDSI": ("2", "BSEDSI", "BSE Dividend Stability Index"),   # Dhan: BSE DSI
    "SNSXBSEEVI": ("4", "BSEEVI", "BSE Enhanced Value Index"),   # Dhan: BSE Enhanced Value Index
    "SNSXBSELVI": ("23", "BSELVI", "BSE Low Volatility Index"),   # Dhan: BSELVI
    "SNSXBSEMOI": ("36", "BSEMOI", "BSE Momentum Index"),   # Dhan: BSE Momentum Index
    "SNSXBSEQUI": ("81", "BSEQUI", "BSE Quality Index"),   # Dhan: BSEQUI
    "SNSXSPBSAIP": ("84", "ALLCAP", "BSE AllCap"),   # Dhan: BSE AllCap
    "SNSXINFRA": ("85", "INFRA", "BSE India Infrastructure Index"),   # Dhan: BSE India Infrastructure Index
    "SNSXCPSE": ("86", "CPSE", "BSE CPSE"),   # Dhan: BSE CPSE
    "SNSXMFG": ("87", "MFG", "BSE India Manufacturing Index"),   # Dhan: BSE India Mfg
    "SNSXUTILS": ("88", "UTILS", "BSE Utilities"),   # Dhan: BSE Utilities
    "SNSXTELCOM": ("89", "TELCOM", "BSE Telecommunication"),   # Dhan: BSE Telecom
    "SNSXSMLSEL": ("90", "SMLSEL", "BSE SmallCap Select Index"),   # Dhan: BSE SmallCap Select Index
    "SNSXMIDSEL": ("95", "MIDSEL", "BSE MidCap Select Index"),   # Dhan: BSE MidCap Select Index
    "SNSXENERGY": ("92", "ENERGY", "BSE Energy"),   # Dhan: BSE Energy
    "SNSXINDSTR": ("97", "INDSTR", "BSE Industrials"),   # Dhan: BSE Industrials
    "SNSXCAPINS": ("99", "CAPINS", "BSE CAPITAL MARKETS & INSURANCE"),   # Dhan: BSE Capital Markets & Insurance
    "SNSXBHRT22": ("301", "BHRT22", "BSE Bharat 22 Index"),   # Dhan: BSE Bharat 22 Index
    "SNSXBSEIPO": ("303", "BSEIPO", "BSE IPO"),   # Dhan: BSE IPO
    "SNSXSMEIPO": ("304", "SMEIPO", "BSE SME IPO"),   # Dhan: BSE SME IPO
    "SNSXDFRGRI": ("307", "DFRGRI", "BSE Diversified Financials Revenue Growth Index"),   # Dhan: DFRGRI
    "SNSX200EQW": ("842", "200EQW", "BSE 200 EQUAL WEIGHT INDEX"),   # Dhan: BSE 200 Equal Weight
    "SNSXBS1000": ("844", "BS1000", "BSE 1000"),   # Dhan: BSE 1000
    "SNSXFOCIT": ("850", "FOCIT", "BSE Focused IT"),   # Dhan: BSE Focused IT
    "SNSXFOCMID": ("851", "FOCMID", "BSE FOCUSED MIDCAP"),   # Dhan: BSE Focused Midcap
    "SNSXIND150": ("852", "IND150", "BSE India 150"),   # Dhan: BSE India 150
    "SNSXPOWENE": ("855", "POWENE", "BSE POWER & ENERGY"),   # Dhan: BSE Power Energy
    "SNSXPRECON": ("856", "PRECON", "BSE PREMIUM CONSUMPTION"),   # Dhan: BSE Premium Consumption
    "SNSXPSUBNK": ("857", "PSUBNK", "BSE PSU BANK"),   # Dhan: BSE PSU Bank
    "SNSXSELIPO": ("858", "SELIPO", "BSE SELECT IPO"),   # Dhan: BSE Select IPO
}

SECTOR = re.compile(r"\b(bank|it|pharma|auto|fmcg|metal|realty|energy|media|financial|fin serv|healthcare|oil|gas|consumer durables|chemicals|"
                    r"infra|commodit|capital goods|telecom|utilities|power|industrials|services sector|private bank|psu bank|insurance|"
                    r"cement|construction|textile|teck|tech|consumption|manufacturing|transport|logistics|defence|housing|rural|digital)\b", re.I)
BROAD = re.compile(r"^(nifty ?(50|100|200|500|next 50|midcap|smallcap|microcap|largemidcap|total market|midsmallcap|mid ?small)|"
                   r"bse (sensex|100|200|500|midcap|smallcap|largecap|allcap|large ?cap|mid ?cap|small ?cap|sensex next|150|250|400|1000)|"
                   r"nifty mid|nifty small|nifty large|nifty500|nifty total)", re.I)


def market_open(now: Optional[datetime] = None) -> bool:
    """Pre-open to the end of the closing session: how often FinEdge's figures are refreshed."""
    t = now or datetime.now(IST)
    return t.weekday() < 5 and (9, 0) <= (t.hour, t.minute) <= (15, 45)


def session_open(now: Optional[datetime] = None) -> bool:
    """The normal market, 09:15 to 15:30 IST on weekdays: when Dhan is asked, and what "market open" means on the site."""
    t = (now or datetime.now(IST)).astimezone(IST)
    return t.weekday() < 5 and SESSION[0] <= t.time() <= SESSION[1]


def dhan_window(now: Optional[datetime] = None) -> bool:
    """When Dhan is asked: the session and on to DHAN_UNTIL, so the day's closing levels are read once the closing auction is over."""
    t = (now or datetime.now(IST)).astimezone(IST)
    return t.weekday() < 5 and SESSION[0] <= t.time() <= DHAN_UNTIL


def is_final(taken: Any, day: date) -> bool:
    """Is a level read at `taken` (a time, or its ISO text) the CLOSE of `day`? Only when it was read that day at or after FINAL_FROM. Pure."""
    try:
        t = (taken if isinstance(taken, datetime) else datetime.fromisoformat(str(taken))).astimezone(IST)
    except ValueError:
        return False
    return t.date() == day and t.time() >= FINAL_FROM


def is_close_reading(q: Dict[str, dict], now: datetime) -> bool:
    """Are these levels, read now, the day's closing ones? Only once the closing auction is over. Pure."""
    return bool(q) and now.astimezone(IST).time() >= FINAL_FROM


def closing_due(dh: Optional[Dict[str, Any]], now: datetime) -> bool:
    """Task #660 (O1): the day's closing levels are still to be read: it is a weekday evening and the saved copy holds no closing reading of today
    (read from FINAL_FROM on, once the closing auction is over). A day the exchange is shut asks nothing."""
    t, day = now.astimezone(IST), now.astimezone(IST).date().isoformat()
    return (t.weekday() < 5 and FINAL_FROM <= t.time() <= FINAL_TRY_UNTIL and (dh or {}).get("closed") != day
            and ((dh or {}).get("final") or {}).get("d") != day)


def final_owed(dh: Optional[Dict[str, Any]], now: datetime) -> bool:
    """Is the day's closing reading still to be made, outside dhan_window? It is closing_due: nobody opened the site from FINAL_FROM to DHAN_UNTIL, or Dhan
    did not answer then. Asked again by the next visitor, at most every FINAL_RETRY seconds, until FINAL_TRY_UNTIL. Never on a day found shut. Pure."""
    t = now.astimezone(IST)
    if t.time() <= DHAN_UNTIL or not closing_due(dh, now):
        return False
    if not dh or not is_final(dh.get("t"), t.date()):
        return True
    return not dh.get("q") and (t - datetime.fromisoformat(dh["t"])).total_seconds() >= FINAL_RETRY


def exchange_of(code: str) -> str:
    return "BSE" if code.startswith("SNSX") else "NSE"


def group_of(name: str, code: str) -> str:
    if code == "INDVIX" or "vix" in name.lower():
        return "Volatility"
    if BROAD.match(name.strip()) and not SECTOR.search(name):
        return "Broad market"
    if SECTOR.search(name):
        return "Sector"
    return "Strategy & theme"


def _num(v: Any, zero_is_none: bool = False) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f or (zero_is_none and f == 0):
        return None
    return f


def one_per_name(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One row per index: FinEdge lists BSE SENSEX twice (SNSXSENSEX and a stale SNSXBSE30, seen 15 Dec 2026), so rows with the same
    name on the same exchange are kept once: the key index if one of them is, else the most recently dated."""
    best: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for x in items:
        k = (x["exchange"], x["name"].casefold())
        o = best.get(k)
        if o is None or (x["code"] in KEY, x["date"] or "") > (o["code"] in KEY, o["date"] or ""):
            best[k] = x
    keep = {id(x) for x in best.values()}
    return [x for x in items if id(x) in keep]


def shape_feed(payload: Any) -> Dict[str, Any]:
    rows = payload if isinstance(payload, list) else next((v for v in (payload or {}).values() if isinstance(v, list)), [])
    items = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        code, name = str(r.get("index_symbol") or "").strip().upper(), " ".join(str(r.get("index_name") or "").split())
        if not code or not name:
            continue
        items.append({"code": code, "name": name, "group": group_of(name, code), "exchange": exchange_of(code),
                      "close": _num(r.get("close_price")), "changePct": _num(r.get("change_pct")), "points": _num(r.get("points_change")),
                      "open": _num(r.get("open_price")), "high": _num(r.get("high_price")), "low": _num(r.get("low_price")),
                      "pe": _num(r.get("pe"), True), "pb": _num(r.get("pb"), True), "divYield": _num(r.get("div_yield"), True),
                      "date": str(r.get("quote_date") or "")[:10] or None})
    items = one_per_name(items)
    order = {c: i for i, c in enumerate(KEY)}
    items.sort(key=lambda x: (order.get(x["code"], len(KEY)), x["exchange"] != "NSE", x["name"].lower()))
    as_of = max((x["date"] for x in items if x["date"]), default=None)
    return {"items": items, "key": [c for c in KEY if c in {x["code"] for x in items}], "asOf": as_of}


def _stats(values: List[float]) -> Optional[Dict[str, float]]:
    if len(values) < 2:
        return None
    now = values[-1]
    return {"now": now, "median": statistics.median(values), "mean": statistics.fmean(values), "sd": statistics.pstdev(values),
            "min": min(values), "max": max(values), "pctile": round(100 * sum(v <= now for v in values) / len(values), 1), "n": len(values)}


def shape_history(payload: Any, years: int) -> Dict[str, Any]:
    rows = (payload or {}).get("rows") if isinstance(payload, dict) else payload
    out = []
    for r in rows or []:
        d = str((r or {}).get("quote_date") or "")[:10]
        if len(d) != 10:
            continue
        out.append({"d": d, "pe": _num(r.get("pe"), True), "pb": _num(r.get("pb"), True), "dy": _num(r.get("div_yield"), True)})
    out.sort(key=lambda x: x["d"])
    if out:
        cut = (date.fromisoformat(out[-1]["d"]) - timedelta(days=round(365.25 * years))).isoformat()
        out = [x for x in out if x["d"] >= cut]
    stats = {k: _stats([x[k] for x in out if x[k] is not None]) for k in ("pe", "pb", "dy")}
    return {"rows": out, "stats": stats, "from": out[0]["d"] if out else None, "to": out[-1]["d"] if out else None}


def shape_levels(payload: Any, years: int) -> Dict[str, Any]:
    """Daily closing level of an index (points), oldest first, for up to `years` back from its latest day. Task #616 (pack 07, FINDINGS 53-54): the
    provider's open, high and low of the day are kept too ("o", "h", "l") when all three are there and consistent with the close, so the dashboard can
    draw candles; a day without them has the close only."""
    rows = (payload or {}).get("rows") if isinstance(payload, dict) else payload
    out = []
    for r in rows or []:
        d = str((r or {}).get("quote_date") or "")[:10]
        c = _num((r or {}).get("close_price"), True)
        if len(d) == 10 and c is not None:
            row: Dict[str, Any] = {"d": d, "c": c}
            o, h, lo = (_num((r or {}).get(k), True) for k in ("open_price", "high_price", "low_price"))
            if o is not None and h is not None and lo is not None and lo <= min(o, c) and h >= max(o, c):
                row.update(o=o, h=h, l=lo)
            out.append(row)
    out.sort(key=lambda x: x["d"])
    return cut_years(out, years)


def cut_years(out: List[Dict[str, Any]], years: int) -> Dict[str, Any]:
    if out:
        cut = (date.fromisoformat(out[-1]["d"]) - timedelta(days=round(365.25 * years))).isoformat()
        out = [x for x in out if x["d"] >= cut]
    return {"rows": out, "from": out[0]["d"] if out else None, "to": out[-1]["d"] if out else None}


# Task 748, D-02 (seen 15 Dec 2026): FinEdge's Sensex history starts on 26 Dec 2024 and misses whole weeks (1-4 and 8-10 Dec), while
# Nifty 50's has every day back to Dec 2021. For an index Dhan carries (the confirmed DHAN_INDEX mapping), the days FinEdge lacks are
# filled from Dhan's daily candles, only when the two agree on the days both have.
FILL_RECENT_DAYS = 90           # the window in which a stored history must hold at least FILL_COVER of the weekdays
FILL_COVER = 0.9                # exchange holidays take about three weekdays a quarter
FILL_MATCH = 0.005              # Dhan's closes are used only while their median gap to FinEdge's, on shared days, is within 0.5%
FILL_MIN_SHARED = 20            # and only when at least this many days can be compared


def incomplete(rows: List[Dict[str, Any]], years: int, today: date) -> bool:
    """True when a stored history is shorter than `years` (by more than a month) or misses more than a tenth of the recent weekdays."""
    if not rows:
        return True
    if date.fromisoformat(rows[0]["d"]) > today - timedelta(days=round(365.25 * years) - 30):
        return True
    start = today - timedelta(days=FILL_RECENT_DAYS)
    weekdays = sum(1 for i in range(FILL_RECENT_DAYS) if (start + timedelta(days=i)).weekday() < 5)
    have = sum(1 for r in rows if r["d"] >= start.isoformat())
    return have < FILL_COVER * weekdays


def fill_levels(base: List[Dict[str, Any]], extra: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
    """The stored rows with the days only `extra` has added, oldest first, and how many were added. Nothing is added when the two sources
    cannot be shown to be the same index (fewer than FILL_MIN_SHARED shared days, or a median close gap above FILL_MATCH)."""
    have = {r["d"]: r for r in base}
    gaps = sorted(abs(x["c"] / have[x["d"]]["c"] - 1) for x in extra if x["d"] in have and have[x["d"]]["c"])
    if len(gaps) < FILL_MIN_SHARED or gaps[len(gaps) // 2] > FILL_MATCH:
        return list(base), 0
    add = [x for x in extra if x["d"] not in have]
    return sorted(list(base) + add, key=lambda x: x["d"]), len(add)


def shape_candles(candles: List[dict]) -> List[Dict[str, Any]]:
    """Dhan's daily candles in the history's own row shape; the open, high and low only when consistent with the close (as shape_levels)."""
    out = []
    for k in candles or []:
        d, c = k.get("day"), _num(k.get("close"), True)
        if not isinstance(d, date) or c is None:
            continue
        row: Dict[str, Any] = {"d": d.isoformat(), "c": round(c, 2)}
        o, h, lo = (_num(k.get(f), True) for f in ("open", "high", "low"))
        if o is not None and h is not None and lo is not None and lo <= min(o, c) and h >= max(o, c):
            row.update(o=round(o, 2), h=round(h, 2), l=round(lo, 2))
        out.append(row)
    return sorted(out, key=lambda x: x["d"])


async def _fetch_dhan_levels(app, code: str) -> List[Dict[str, Any]]:
    """Dhan's daily candles for one confirmed index over the stored span; an empty list on any failure (saved like an answer, so Dhan is
    asked again only when the copy is due, and FinEdge's rows alone are shown meanwhile)."""
    dc = _dhan(app)
    try:
        sid = (await _dhan_ids(app))["ids"].get(code) if dc is not None else None
        if not sid:
            return []
        today = datetime.now(IST).date()
        start = today - timedelta(days=round(365.25 * HISTORY_YEARS) + 7)
        return shape_candles(await dc.daily(sid, "IDX_I", start, today + timedelta(days=1), "INDEX"))   # Dhan's end date is not included
    except Exception as e:                                         # noqa: BLE001 - the history is still served from FinEdge
        log.warning("Dhan history for %s not loaded: %s", code, type(e).__name__)
        return []


# ---------------------------------------------------------------- provider + cache

def _client(app) -> FinEdgeClient:
    c = getattr(app.state, "index_client", None)
    if c is None:
        from .finedge import live_client   # #899: the app's own FinEdge calls are live calls: marked, so the capture never sends beside them
        c = app.state.index_client = live_client(FinEdgeClient(app.state.settings), getattr(getattr(app.state, "store", None), "redis", None))
    return c


async def _fetch_feed(app) -> Dict[str, Any]:
    return shape_feed(await _client(app).get("/index/market-price/daily-feed", {}, timeout=20, retries=1))


async def _fetch_history(app, code: str) -> Any:
    today = datetime.now(IST).date()
    return await _client(app).get("/index/valuation/historical", {"index_symbol": code, "from_date": (today - timedelta(days=round(365.25 * HISTORY_YEARS) + 7)).isoformat(),
                                                                   "to_date": today.isoformat()}, timeout=25, retries=1)


async def _fetch_levels(app, code: str, years: int = HISTORY_YEARS) -> Any:
    today = datetime.now(IST).date()
    return await _client(app).get("/index/market-price/historical", {"index_symbol": code, "from_date": (today - timedelta(days=round(365.25 * years) + 7)).isoformat(),
                                                                      "to_date": today.isoformat()}, timeout=25, retries=1)


async def _cached(app, key: str, fresh: float, fetch, wait: bool = True) -> Optional[Dict[str, Any]]:
    """Saved copy at once (refreshed behind the scenes once it is older than `fresh` seconds); the provider is asked only when nothing is saved,
    and then waited for unless `wait` is false (the first visitor gets None while the copy is made)."""
    redis = app.state.store.redis
    try:
        raw = await redis.get(key)
    except Exception:
        raw = None
    if raw:
        hit = read_saved(raw)
        if time.time() - hit["t"] > fresh:
            spawn(_refresh(app, key, fetch))
        return hit["v"]
    if not wait:
        spawn(_refresh(app, key, fetch))
        return None
    return await _refresh(app, key, fetch, wait=True)


async def _refresh(app, key: str, fetch, wait: bool = False) -> Optional[Dict[str, Any]]:
    redis = app.state.store.redis
    try:
        if not await redis.set(key + ":lock", "1", nx=True, ex=30):
            if not wait:
                return None
            for _ in range(60):   # another request is already asking the provider: use its answer
                await asyncio.sleep(0.25)
                raw = await redis.get(key)
                if raw:
                    return read_saved(raw)["v"]
    except Exception:
        pass
    try:
        value = await fetch()
    except FinEdgeError as exc:
        log.warning("index data not refreshed (%s): %s", key, exc)
        value = None
    try:
        if value is not None:
            await redis.set(key, pack_saved(value), ex=KEEP)
        await redis.delete(key + ":lock")
    except Exception:
        pass
    return value


# ---------------------------------------------------------------- Dhan: live levels for the mapped indices

def _dhan(app) -> Optional[DhanClient]:
    c = getattr(app.state, "index_dhan", None)
    if c is None:
        if not getattr(app.state.settings, "dhan_client_id", ""):
            return None
        c = app.state.index_dhan = DhanClient(app.state.settings, app.state.store.redis)
    return c if c.configured else None


def confirm(rows) -> Tuple[Dict[str, str], List[str]]:
    """The DHAN_INDEX entries the stored instrument file confirms ({our code: security id}), and the codes it does not: the id must be
    there once, on the index's own exchange, with the same Dhan symbol (an id Dhan has given to another index is not followed)."""
    by_id: Dict[str, List[Tuple[str, str]]] = {}
    for r in rows:
        by_id.setdefault(str(r["security_id"]), []).append((r["exch"], r["symbol"]))
    ok: Dict[str, str] = {}
    off: List[str] = []
    for code, (sid, sym, _) in DHAN_INDEX.items():
        if by_id.get(sid) == [(exchange_of(code), sym)]:
            ok[code] = sid
        else:
            off.append(code)
    return ok, off


async def _dhan_ids(app) -> Dict[str, Any]:
    """{"ids": confirmed mapping, "probe": RELIANCE's NSE security id}, kept in Redis for six hours so the database is not asked each minute
    (the daily instrument load clears it)."""
    redis = app.state.store.redis
    try:
        raw = await redis.get(DHAN_IDS_KEY)
        if raw:
            return json.loads(raw)
    except Exception:
        pass
    async with app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT exch, security_id, symbol FROM dhan_indices")
        probe = await conn.fetchval("SELECT security_id FROM dhan_instruments WHERE exch = 'NSE' AND symbol = 'RELIANCE' AND series = 'EQ' LIMIT 1")
    ids, off = confirm(rows)
    if rows and off:
        log.warning("Dhan's instrument file does not confirm %d mapped indices (%s): they keep FinEdge's figures", len(off), ", ".join(off[:20]))
    out = {"ids": ids, "probe": probe}
    try:
        await redis.set(DHAN_IDS_KEY, json.dumps(out), ex=6 * 3600 if rows else 600)
    except Exception:
        pass
    return out


PREV_TOL = 0.001                # Dhan's previous close is trusted only while it is within 0.1% of the official one FinEdge holds
PREV_MAX_DAYS = 5               # a FinEdge row older than this is not used as the previous close (a long weekend plus a holiday fits)


def day_bases(prev: Optional[Dict[str, Any]], today: str) -> Dict[str, float]:
    """{code: the previous close} as today's first good reading of each index had it, kept with every reading of the day (a failed one too). Needed because
    after the bell Dhan's previous close of a BSE index is the day's OWN close: on 31 Dec 2026 the Sensex, up 702.77 points, read +4.04 and +0.00% all
    evening, as FinEdge's row, which would have told, was days old. Pure."""
    if str((prev or {}).get("t") or "")[:10] != today:
        return {}
    out = {c: round(float(r["close"]) - float(r["points"]), 2) for c, r in ((prev or {}).get("q") or {}).items() if r.get("close") and r.get("points") is not None}
    return {**out, **((prev or {}).get("base") or {})}


def last_session(items: List[Dict[str, Any]], today) -> Optional[date]:
    """The last session before today that the feed knows: the latest date of an NSE row dated before today (NSE files the same evening).
    Task 748 (17 Dec 2026): FinEdge files BSE rows a day late, so a BSE row can still hold the close of the session before the last one."""
    out = None
    for x in items or []:
        try:
            d = date.fromisoformat(str(x.get("date") or "")[:10])
        except ValueError:
            continue
        if x.get("exchange") == "NSE" and d < today and (out is None or d > out):
            out = d
    return out


def stored_prev(row: Optional[Dict[str, Any]], today, session: Optional[date] = None) -> Optional[float]:
    """The official close of the last session before today, from FinEdge's row: its close when the row is from an earlier day (at most
    PREV_MAX_DAYS old, and not older than `session`, the last session the feed knows), its close less its points when FinEdge has
    already filed today. None when it cannot be told."""
    if not row or not row.get("close") or not row.get("date"):
        return None
    try:
        d = date.fromisoformat(str(row["date"])[:10])
    except ValueError:
        return None
    if d < today and (today - d).days <= PREV_MAX_DAYS and (session is None or d >= session):
        return float(row["close"])
    if d == today and row.get("points") is not None:
        v = round(float(row["close"]) - float(row["points"]), 2)
        return v if v > 0 else None
    return None


def readings(raw: Dict[Tuple[str, str], dict], ids: Dict[str, str], probe: Optional[str], feed: Optional[Dict[str, Any]],
             prev: Optional[Dict[str, Any]], now: datetime) -> Dict[str, dict]:
    """Dhan's answer, index by index, as the figures to show, keeping only what passes every check:
      * FinEdge still names the code as the mapping does (and so holds a value to compare with);
      * a level above zero, from today's session: its own update time if Dhan sends one, else RELIANCE's last trade must be today
        (an exchange holiday on a weekday, or a feed stuck on yesterday, falls back);
      * within 10% of the last level we hold: today's earlier Dhan reading, else FinEdge's.
    The day's move is Dhan's net change (level minus the previous close), as for stocks (dhan.to_quote)."""
    today = now.date().isoformat()
    held = {x["code"]: x for x in (feed or {}).get("items") or []}
    session = last_session((feed or {}).get("items") or [], now.date())   # a FinEdge row older than this is not the previous close
    kept = (prev or {}).get("final") or {}                                # Dhan's closing levels of the last session, for a row FinEdge has not filed yet (O1)
    kq = (kept.get("q") or {}) if session and kept.get("d") == session.isoformat() else {}
    last = (prev or {}).get("q") or {} if str((prev or {}).get("t") or "")[:10] == today else {}
    bases = day_bases(prev, today)
    p = to_quote(raw.get(("NSE_EQ", str(probe))) or {}) if probe else {}
    trading = bool(p.get("asOf")) and p["asOf"][:10] == today
    out: Dict[str, dict] = {}
    skipped: Dict[str, List[str]] = {}
    for code, sid in ids.items():
        row, q = held.get(code), to_quote(raw.get(("IDX_I", sid)) or {})
        why = None
        if row is None or row["name"].casefold() != DHAN_INDEX[code][2].casefold():
            why = "name"
        elif not q:
            why = "no level"
        elif (q["asOf"][:10] != today) if q["asOf"] else not trading:
            why = "not today"
        else:
            ref = (last.get(code) or {}).get("close") or row.get("close")
            if ref and not plausible({"price": q["price"]}, {"price": ref}, DHAN_LIMIT):
                log.warning("Dhan's %s for %s is more than 10%% from the %s held; FinEdge's figures are shown", q["price"], code, ref)
                why = "implausible"
        if why:
            skipped.setdefault(why, []).append(code)
            continue
        pts, pct = q["change"], q["changePct"]
        base = stored_prev(row, now.date(), session) or (kq.get(code) or {}).get("close")
        if not base:
            base = bases.get(code)
            if not base and exchange_of(code) == "BSE" and now.time() >= SESSION[1]:
                pts = pct = None                                      # nothing to check Dhan's previous close with: no move rather than a false +0.00%
        if base and (not q.get("previousClose") or abs(q["previousClose"] / base - 1) > PREV_TOL):
            # Dhan's previous close for a BSE index is, after the bell, often the day's own close (seen 16 Dec 2026: Sensex at 83,536.51
            # shown as -0.81 points, -0.00%, against an official 84,459.91 the day before), or missing: the move is worked out from the
            # official close FinEdge holds for the last session instead. A row dated before the last session is stale and not used (seen
            # 17 Dec 2026 at 10:25: FinEdge's Sensex row still held 15 Dec's 84,459.91, so the day read -945 points while Nifty was -0.11%).
            pts = round(q["price"] - base, 2)
            pct = round(pts / base * 100, 2)
        out[code] = {"close": q["price"], "points": pts, "changePct": pct, "open": q["open"], "high": q["high"], "low": q["low"],
                     "time": q["asOf"] or now.isoformat(timespec="seconds"), "date": today}
    if skipped:
        log.info("Dhan index levels not used: %s", "; ".join(f"{k} {len(v)} ({', '.join(v[:8])})" for k, v in skipped.items()))
    return out


async def _fetch_dhan(app) -> Dict[str, Any]:
    """One /marketfeed/quote call for every confirmed index (segment IDX_I) and RELIANCE, then readings(). Never raises: a failure is saved
    as no readings, so every index shows FinEdge's figures until the next try a minute later."""
    now = datetime.now(IST)
    out: Dict[str, Any] = {"t": now.isoformat(timespec="seconds"), "q": {}}
    redis = app.state.store.redis
    try:
        prev = read_saved(raw)["v"] if (raw := await redis.get(DHAN_KEY)) else None
        if (prev or {}).get("final"):
            out["final"] = prev["final"]                              # the last closing levels stay until the next ones are read (O1)
        out["base"] = day_bases(prev, out["t"][:10])
        if (prev or {}).get("closed") == now.date().isoformat():
            return prev                                               # the exchange is shut today: no more calls until tomorrow
        dc, m = _dhan(app), await _dhan_ids(app)
        if dc is None or not m["ids"]:
            return {**out, "error": "no confirmed index mapping (instrument file not loaded yet?)"}
        feed = read_saved(raw)["v"] if (raw := await redis.get("idx:feed")) else None
        keys = [("IDX_I", sid) for sid in sorted(set(m["ids"].values()), key=int)] + ([("NSE_EQ", str(m["probe"]))] if m["probe"] else [])
        got = await dc.quotes(keys)                                   # about 170 instruments: one call
    except DhanError as e:
        log.warning("Dhan index levels unavailable, FinEdge's are shown: %s", e)
        return {**out, "error": str(e)}
    except Exception as e:
        log.exception("Dhan index levels failed, FinEdge's are shown")
        return {**out, "error": type(e).__name__}
    out["q"] = readings(got, m["ids"], m["probe"], feed, prev, now)
    out["base"] = day_bases(out, out["t"][:10])
    p = to_quote(got.get(("NSE_EQ", str(m["probe"]))) or {}) if m["probe"] else {}
    if is_close_reading(out["q"], now):
        out["final"] = {"d": out["t"][:10], "q": out["q"]}
    if not out["q"] and p.get("asOf") and p["asOf"][:10] < out["t"][:10] and now.time() >= dtime(9, 30):
        out["closed"] = out["t"][:10]                                 # nothing traded by 09:30: a weekday holiday
    return out


def overlay(feed: Dict[str, Any], dh: Optional[Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    """The FinEdge feed with Dhan's level, move and day range in place for each index that has a reading: from the open on
    from a reading at most three minutes old (it carries its own time), in the evening only from one that is_final. From FINAL_FROM on a row FinEdge has
    filed for the same day is the exchange's official close and wins. P/E, P/B and yield stay FinEdge's, dated by valDate; `source` says which provider
    each row's level is from and `time` when Dhan last updated it."""
    # a reading taken once the closing auction is over is the day's final level: it stays (after midnight as `final`, below) in place of a FinEdge figure that may still be
    # yesterday's. An earlier one never does (task #960): then FinEdge's last close stands, with its own day, until final_owed's next try
    at, today = now.astimezone(IST), now.astimezone(IST).date().isoformat()
    after = at.time() >= FINAL_FROM
    running = at.weekday() < 5 and at.time() >= SESSION[0]
    fresh = dh and ((running and (now - datetime.fromisoformat(dh["t"])).total_seconds() <= DHAN_MAX_AGE) or (after and is_final(dh["t"], at.date())))
    q = (dh.get("q") or {}) if fresh else {}
    # Task #660 (O1, 28 Dec 2026): FinEdge files the BSE indices days late (Sensex of 23 Dec on 29 Dec), and Dhan's closing levels were dropped at midnight.
    # They now stay until the next ones, for each index whose FinEdge row is older than they are; a row of the same day is FinEdge's own official one.
    kept = (dh or {}).get("final") or {}
    kq = (kept.get("q") or {}) if kept.get("d") else {}
    items = []
    for x in feed["items"]:
        official = after and str(x.get("date") or "")[:10] == today and x.get("close")   # FinEdge's own row of the day
        r, src = (None if official else q.get(x["code"])), "dhan"
        if not r and str(x.get("date") or "") < str(kept.get("d") or ""):
            r, src = kq.get(x["code"]), "close"                       # never "dhan": the pages call that live while the market is open
        if r:
            items.append({**x, "close": r["close"], "points": r["points"], "changePct": r["changePct"], "open": r["open"], "high": r["high"],
                          "low": r["low"], "date": r["date"], "time": r["time"], "valDate": x["date"], "source": src})
        else:
            items.append({**x, "time": None, "valDate": x["date"], "source": "finedge"})
    live = [x for x in items if x["code"] in feed["key"] and x["source"] == "dhan"]
    return {**feed, "items": items, "asOf": max((x["date"] for x in items if x["date"]), default=None), "live": bool(live)}


def close_of(feed: Optional[Dict[str, Any]], dh: Optional[Dict[str, Any]], code: str, day: date, now: datetime) -> Optional[float]:
    """The close of index `code` for the session of `day`, from the same rows GET /api/indices serves (FinEdge's, with Dhan's final reading after the
    bell), or None when that session's close is not held. Task #660 (W4, 29 Dec 2026). Pure."""
    row = next((x for x in (feed or {}).get("items") or [] if x.get("code") == code), None)
    if not row:
        return None
    if day < now.date():
        kept = (dh or {}).get("final") or {}
        late = ((kept.get("q") or {}).get(code) or {}).get("close") if kept.get("d") == day.isoformat() else None
        return stored_prev(row, now.date(), day) or late              # FinEdge's own close first; Dhan's closing level when FinEdge has not filed it
    if now.astimezone(IST).time() < FINAL_FROM:
        return None                                                   # today's level is not a close yet
    if not is_final((dh or {}).get("t"), day):
        dh = None                                                     # only FinEdge's own row of the day may answer
    top = next(x for x in overlay({**(feed or {}), "items": [row], "key": []}, dh, now)["items"])
    return float(top["close"]) if top.get("close") and str(top.get("date") or "")[:10] == day.isoformat() else None


async def saved_close(redis: Any, code: str, day: date, now: datetime) -> Optional[float]:
    """close_of from the copies the site already keeps; no provider is asked. None when a copy is missing or cannot be read."""
    if redis is None:
        return None
    try:
        feed, dh = [(read_saved(raw) or {}).get("v") for raw in (await redis.get("idx:feed"), await redis.get(DHAN_KEY))]
        return close_of(feed, dh, code, day, now)
    except Exception:
        log.warning("the saved index levels could not be read", exc_info=True)
        return None


@router.get("")
async def indices(request: Request) -> Response:
    """Every index with today's level, move and valuation; the key indices first. Dhan's live levels where it has them during the session."""
    app = request.app
    fresh = 60 if market_open() else 900
    data = await _cached(app, "idx:feed", fresh, lambda: _fetch_feed(app))
    if data is None:
        raise fail(502, "provider_unavailable", "Index prices are not available right now. Please try again in a moment.")
    dh = None
    if _dhan(app) is not None:
        if dhan_window():
            dh = await _cached(app, DHAN_KEY, DHAN_FRESH, lambda: _fetch_dhan(app), wait=False)
        else:                                                         # shut: no call to Dhan, only the day's last saved reading (overlay decides if it is the final one)
            try:
                raw = await app.state.store.redis.get(DHAN_KEY)
                dh = read_saved(raw)["v"] if raw else None
            except Exception:
                dh = None
            if final_owed(dh, datetime.now(IST)):                     # waited for: the one before it is not the close, so there is nothing right to show meanwhile
                dh = await _refresh(app, DHAN_KEY, lambda: _fetch_dhan(app), wait=True) or dh
    return Response(json.dumps({**overlay(data, dh, datetime.now(IST)), "marketOpen": session_open()}), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=30"})


@router.get("/{code}/history")
async def history(request: Request, code: str, years: int = Query(5, ge=1, le=MAX_YEARS)) -> Response:
    """Daily closing level of one index in points: five years by default, up to MAX_YEARS where FinLit holds older days (the stored copy of what
    FinEdge gave the capture, index_levels). Public, like the index prices; one saved copy per index serves every viewer."""
    code = code.strip().upper()
    if not CODE.match(code):
        raise fail(400, "bad_request", "Unknown index.")
    raw = await _cached(request.app, f"idx:px:{code}", 3600 if market_open() else 6 * 3600, lambda: _fetch_levels(request.app, code))
    if raw is None:
        raise fail(502, "provider_unavailable", "The index history is not available right now. Please try again in a moment.")
    full = shape_levels(raw, HISTORY_YEARS)["rows"]
    own = {r["d"] for r in full}
    if code in DHAN_INDEX and _dhan(request.app) is not None and incomplete(full, HISTORY_YEARS, datetime.now(IST).date()):
        extra = await _cached(request.app, f"idx:dh:{code}", 3600 if market_open() else 6 * 3600, lambda: _fetch_dhan_levels(request.app, code), wait=False)
        if extra:
            full, _ = fill_levels(full, extra)
    older: List[Dict[str, Any]] = []
    if years > HISTORY_YEARS:
        from .index_history import stored_levels
        older = await stored_levels(request.app.state.store, code, full[0]["d"] if full else "9999-12-31")
        full = older + full
    out = cut_years(full, years)
    kept = {r["d"] for r in older}
    out["filled"] = sum(1 for r in out["rows"] if r["d"] not in own and r["d"] not in kept)   # days taken from Dhan (D-02); 0 when FinEdge's history is whole
    out["stored"] = sum(1 for r in out["rows"] if r["d"] in kept)       # days from the stored copy, older than the live five years (#899)
    if not out["rows"]:
        raise fail(404, "not_found", "There is no price history for this index.")
    feed = await _cached(request.app, "idx:feed", 900, lambda: _fetch_feed(request.app)) or {"items": []}
    name = next((x["name"] for x in feed["items"] if x["code"] == code), code)
    return Response(json.dumps({"code": code, "name": name, "years": years, "unit": "points", **out}), media_type="application/json",
                    headers={"Cache-Control": "public, max-age=300"})


@router.get("/{code}/valuation")
async def valuation(request: Request, code: str, years: int = Query(5, ge=1, le=HISTORY_YEARS), ctx: Ctx = Depends(premium_ctx)) -> Response:
    """Daily P/E, P/B and dividend yield of one index for up to five years, with where today sits against that history."""
    code = code.strip().upper()
    if not CODE.match(code):
        raise fail(400, "bad_request", "Unknown index.")
    raw = await _cached(request.app, f"idx:val:{code}", 6 * 3600, lambda: _fetch_history(request.app, code))
    if raw is None:
        raise fail(502, "provider_unavailable", "The valuation history is not available right now. Please try again in a moment.")
    out = shape_history(raw, years)
    if not out["rows"]:
        raise fail(404, "not_found", "There is no valuation history for this index.")
    feed = await _cached(request.app, "idx:feed", 900, lambda: _fetch_feed(request.app)) or {"items": []}
    name = next((x["name"] for x in feed["items"] if x["code"] == code), code)
    return Response(json.dumps({"code": code, "name": name, "years": years, **out}), media_type="application/json", headers=NO_STORE)


# ---------------------------------------------------------------- task #322: every index at once (the Market events & index table)

BOARD_KEY = "idx:board"
BOARD_FRESH = 6 * 3600          # rebuilt behind the scenes after six hours (valuations are published once a day)
BOARD_LOCK = 20 * 60            # one build at a time; about 2 x 229 provider calls, a few minutes
BOARD_PAR = 4                   # provider calls at once
RET_SESSIONS = {"w1": 5, "m1": 21, "m3": 63, "y1": 252}


def band(pctile: Optional[float]) -> Optional[str]:
    """Where today's P/E sits in the index's own past: 'low' is lower than on three days in four, 'high' higher than on three days in four.
    It describes the past, never what comes next."""
    if pctile is None:
        return None
    return "low" if pctile < 25 else "high" if pctile > 75 else "usual"


def board_row(code: str, val: Any, lev: Any) -> Dict[str, Any]:
    """One index's line: P/E now, its 5-year median and percentile with the band; returns over 1 week, 1, 3 and 12 months (5, 21, 63 and 252
    sessions of daily closes) and where today's level sits between the 1-year low and high (0 to 1)."""
    out: Dict[str, Any] = {"code": code, "pe": None, "ret": {}, "lo1y": None, "hi1y": None, "pos1y": None}
    if val is not None:
        st = (shape_history(val, HISTORY_YEARS)["stats"] or {}).get("pe")
        if st:
            out["pe"] = {"now": round(st["now"], 2), "median": round(st["median"], 2), "pctile": st["pctile"], "band": band(st["pctile"]), "n": st["n"]}
    if lev is not None:
        rows = shape_levels(lev, 1)["rows"]
        closes = [r["c"] for r in rows]
        if closes:
            now = closes[-1]
            for k, n in RET_SESSIONS.items():
                if len(closes) > n and closes[-1 - n]:
                    out["ret"][k] = round(100 * (now / closes[-1 - n] - 1), 2)
            lo, hi = min(closes), max(closes)
            out["lo1y"], out["hi1y"] = lo, hi
            out["pos1y"] = round((now - lo) / (hi - lo), 3) if hi > lo else None
            out["asOf"] = rows[-1]["d"]
    return out


async def _build_board(app) -> Optional[Dict[str, Any]]:
    feed = await _cached(app, "idx:feed", 900, lambda: _fetch_feed(app))
    if not feed:
        return None
    sem = asyncio.Semaphore(BOARD_PAR)

    async def one(code: str) -> Dict[str, Any]:
        async with sem:
            val = await _cached(app, f"idx:val:{code}", BOARD_FRESH, lambda: _fetch_history(app, code))
            lev = await _cached(app, f"idx:px:{code}", BOARD_FRESH, lambda: _fetch_levels(app, code))
        return board_row(code, val, lev)

    codes = [x["code"] for x in feed["items"]]
    rows = await asyncio.gather(*(one(c) for c in codes), return_exceptions=True)
    items = [r for r in rows if isinstance(r, dict)]
    return {"items": items, "built": datetime.now(IST).isoformat(timespec="minutes"), "indices": len(codes),
            "withPe": sum(1 for r in items if r["pe"]), "withReturns": sum(1 for r in items if r["ret"])}


async def _board_job(app) -> None:
    redis = app.state.store.redis
    try:
        if not await redis.set(BOARD_KEY + ":build", "1", nx=True, ex=BOARD_LOCK):
            return
    except Exception:
        return
    try:
        value = await _build_board(app)
        if value is not None:
            await redis.set(BOARD_KEY, json.dumps({"t": time.time(), "v": value}), ex=KEEP)
    except Exception:
        log.exception("index board not built")
    finally:
        try:
            await redis.delete(BOARD_KEY + ":build")
        except Exception:
            pass


@router.get("/board")
async def board(request: Request, ctx: Ctx = Depends(premium_ctx)) -> Response:
    """Every index's P/E against its own five years and its returns, in one answer (task #322). Served from a saved copy; the first ask, and any
    ask after six hours, builds it behind the scenes, and until the first copy exists the answer says it is being prepared."""
    redis = request.app.state.store.redis
    try:
        raw = await redis.get(BOARD_KEY)
    except Exception:
        raw = None
    hit = json.loads(raw) if raw else None
    if hit is None or time.time() - hit["t"] > BOARD_FRESH:
        spawn(_board_job(request.app))
    if hit is None:
        return Response(json.dumps({"ready": False, "items": []}), media_type="application/json", headers=NO_STORE)
    return Response(json.dumps({"ready": True, **hit["v"]}), media_type="application/json", headers=NO_STORE)


async def warm(app) -> None:
    """Index prices for the strip, and NIFTY 50's history, ready before the first visitor asks."""
    try:
        await _cached(app, "idx:feed", 60, lambda: _fetch_feed(app))
        await _cached(app, "idx:val:NIF50", 6 * 3600, lambda: _fetch_history(app, "NIF50"))
        spawn(_board_job(app))   # task #322: every index's valuation position and returns, built once behind the scenes
    except Exception:
        log.exception("index warm-up failed")
