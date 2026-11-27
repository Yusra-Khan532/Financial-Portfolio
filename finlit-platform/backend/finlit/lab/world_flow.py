"""Trading Lab > Order Flow, Global: the world's largest companies outside the US beside the US 500 (docs/HANDOVER-GLOBAL-MARKETS.md, "Upgrades
worth doing after"; founder, 27 Nov 2026: internal only, all data, free sources, honest requests).

The list (COMPANIES) is curated in code: about a hundred of the largest companies by market value outside the US, each at its HOME exchange (Toyota in
Tokyo, not its US share), with its exchange, country, currency and a sector in the Nasdaq screener's own words so the US and the world group together.
The list only chooses who is shown; every figure comes from the data: each company's latest session from Yahoo Finance's public chart endpoint
(5-minute bars: price, change against the previous close, volume, the day's path), its share count from Yahoo's public fundamentals series, and the
day's exchange rates from Yahoo's currency quotes, so market value (price x shares) and value traded (each 5-minute bar's volume x its close) are in
US dollars. Nothing is filled in: a company Yahoo does not answer is named and left out until the next run.

Each market keeps its own clock (EXCHANGES: hours in local time, lunch breaks, weekend days, the holidays known here). The job `global-flow-world`
(command refresh-global-flow-world) runs every ten minutes round the clock and reads only what changed: the companies of every market open now, and
once more each market that closed since it was last read (its final bars). A market closed today shows its last session, labelled with its date.
Requests are paced like Global cues: five at a time, a pause between batches, one retry after a "too many requests" answer, and a User-Agent that
names FinLit. Describes what moved; never what to do.
"""
from __future__ import annotations

import asyncio
import logging
import time as _time
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx
import orjson

from ..dhan import IST

log = logging.getLogger("finlit.lab.world_flow")

UA = "FinLit (finlitventures.com) market data"
CHART = "https://query1.finance.yahoo.com/v8/finance/chart/"
SERIES = "https://query1.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/"
LATEST_KEY = "lab:wflow:latest"           # {takenAt, companies: {symbol: entry}, fx: {...}, missing: [...]}
SHARES_KEY = "lab:wflow:shares"           # {symbol: {shares, asOf, fetchedAt}}
FX_KEY = "lab:wflow:fx"                   # {currency: {usd, asOf}, takenAt}
KEEP = 10 * 86400                         # a market closed for a long holiday still shows its last session
FX_MAX_AGE = 30 * 60                      # the exchange rates are read again after 30 minutes
SHARES_MAX_AGE = 7 * 86400                # share counts change slowly: read again after a week
SHARES_PER_RUN = 12                       # at most this many share counts a run, so the first load spreads over a few runs
BATCH, PAUSE, RETRY_AFTER = 5, 1.0, 4.0   # five calls at a time, a second between batches, one retry 4 s after a 429
GRACE = timedelta(minutes=10)             # a market's final bars are read once at least this long after its close
SEEN_HOLIDAY = timedelta(minutes=30)      # open by the clock, but no bar of today this long after the open: closed today
MILLION = 1e6

MON_FRI, SUN_THU = (0, 1, 2, 3, 4), (6, 0, 1, 2, 3)
REGIONS = {"us": "US", "europe": "Europe", "asia": "Asia-Pacific", "me": "Middle East", "americas": "Canada"}

# code -> (name, city, IANA zone, trading weekdays, sessions in local time, region). Regular sessions only (no auctions before the open).
EXCHANGES: Dict[str, Tuple[str, str, str, Tuple[int, ...], Tuple[Tuple[time, time], ...], str]] = {
    "TSE": ("Tokyo Stock Exchange", "Tokyo", "Asia/Tokyo", MON_FRI, ((time(9), time(11, 30)), (time(12, 30), time(15, 30))), "asia"),
    "KRX": ("Korea Exchange", "Seoul", "Asia/Seoul", MON_FRI, ((time(9), time(15, 30)),), "asia"),
    "TWSE": ("Taiwan Stock Exchange", "Taipei", "Asia/Taipei", MON_FRI, ((time(9), time(13, 30)),), "asia"),
    "HKEX": ("Hong Kong Stock Exchange", "Hong Kong", "Asia/Hong_Kong", MON_FRI, ((time(9, 30), time(12)), (time(13), time(16))), "asia"),
    "SSE": ("Shanghai Stock Exchange", "Shanghai", "Asia/Shanghai", MON_FRI, ((time(9, 30), time(11, 30)), (time(13), time(15))), "asia"),
    "SZSE": ("Shenzhen Stock Exchange", "Shenzhen", "Asia/Shanghai", MON_FRI, ((time(9, 30), time(11, 30)), (time(13), time(15))), "asia"),
    "NSE": ("National Stock Exchange of India", "Mumbai", "Asia/Kolkata", MON_FRI, ((time(9, 15), time(15, 30)),), "asia"),
    "ASX": ("Australian Securities Exchange", "Sydney", "Australia/Sydney", MON_FRI, ((time(10), time(16)),), "asia"),
    "SGX": ("Singapore Exchange", "Singapore", "Asia/Singapore", MON_FRI, ((time(9), time(12)), (time(13), time(17))), "asia"),
    "LSE": ("London Stock Exchange", "London", "Europe/London", MON_FRI, ((time(8), time(16, 30)),), "europe"),
    "XETRA": ("Xetra (Deutsche Börse)", "Frankfurt", "Europe/Berlin", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "EPA": ("Euronext Paris", "Paris", "Europe/Paris", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "AMS": ("Euronext Amsterdam", "Amsterdam", "Europe/Amsterdam", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "BRU": ("Euronext Brussels", "Brussels", "Europe/Brussels", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "MIL": ("Euronext Milan", "Milan", "Europe/Rome", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "BME": ("Bolsa de Madrid", "Madrid", "Europe/Madrid", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "SIX": ("SIX Swiss Exchange", "Zurich", "Europe/Zurich", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "CPH": ("Nasdaq Copenhagen", "Copenhagen", "Europe/Copenhagen", MON_FRI, ((time(9), time(17)),), "europe"),
    "STO": ("Nasdaq Stockholm", "Stockholm", "Europe/Stockholm", MON_FRI, ((time(9), time(17, 30)),), "europe"),
    "OSL": ("Oslo Børs", "Oslo", "Europe/Oslo", MON_FRI, ((time(9), time(16, 20)),), "europe"),
    "TADAWUL": ("Saudi Exchange (Tadawul)", "Riyadh", "Asia/Riyadh", SUN_THU, ((time(10), time(15)),), "me"),
    "QSE": ("Qatar Stock Exchange", "Doha", "Asia/Qatar", SUN_THU, ((time(9, 30), time(13, 15)),), "me"),
    "TSX": ("Toronto Stock Exchange", "Toronto", "America/Toronto", MON_FRI, ((time(9, 30), time(16)),), "americas"),
}
# Full-day closures known here (each exchange's published calendar); any other holiday is seen from the data: no bar of today 30 minutes after the open.
_XMAS = ("LSE", "XETRA", "EPA", "AMS", "BRU", "MIL", "BME", "SIX", "CPH", "STO", "OSL", "HKEX", "ASX", "SGX", "TSX", "NSE", "KRX")
_NEW_YEAR = ("LSE", "XETRA", "EPA", "AMS", "BRU", "MIL", "BME", "SIX", "CPH", "STO", "OSL", "HKEX", "ASX", "SGX", "TSX", "KRX", "TWSE", "TSE", "SSE", "SZSE")
HOLIDAYS: Dict[str, Tuple[date, ...]] = {}
for _c in EXCHANGES:
    HOLIDAYS[_c] = tuple(sorted(([date(2026, 12, 25)] if _c in _XMAS else []) + ([date(2027, 1, 1)] if _c in _NEW_YEAR else [])))

# Yahoo symbol -> (name, exchange, country, currency as Yahoo quotes it, sector in the Nasdaq screener's words, the same company's US-listed share or "")
# Not covered: the Abu Dhabi listings (International Holding Company, First Abu Dhabi Bank), for which Yahoo's chart data answered "no data found"
# (IHC.AD, FAB.AD, IHC.AE; checked 27 Nov 2026).
# Curated 27 Nov 2026 from the largest companies by market value outside the US, at their home listing; the board ranks them by the market value the
# data gives, never by this order. A US share named in the last column is the same company in the US 500, left out of "All" so no company counts twice.
TECH, FIN, HEALTH, DISC, STAPLES, ENERGY, IND, MAT, TEL, UTIL = ("Technology", "Finance", "Health Care", "Consumer Discretionary", "Consumer Staples",
                                                                "Energy", "Industrials", "Basic Materials", "Telecommunications", "Utilities")
COMPANIES: Dict[str, Tuple[str, str, str, str, str, str]] = {
    # Asia-Pacific
    "2330.TW": ("TSMC", "TWSE", "Taiwan", "TWD", TECH, "TSM"),
    "2317.TW": ("Hon Hai Precision (Foxconn)", "TWSE", "Taiwan", "TWD", TECH, ""),
    "2454.TW": ("MediaTek", "TWSE", "Taiwan", "TWD", TECH, ""),
    "005930.KS": ("Samsung Electronics", "KRX", "South Korea", "KRW", TECH, ""),
    "000660.KS": ("SK hynix", "KRX", "South Korea", "KRW", TECH, "SKHY"),
    "207940.KS": ("Samsung Biologics", "KRX", "South Korea", "KRW", HEALTH, ""),
    "005380.KS": ("Hyundai Motor", "KRX", "South Korea", "KRW", DISC, ""),
    "7203.T": ("Toyota Motor", "TSE", "Japan", "JPY", DISC, "TM"),
    "8306.T": ("Mitsubishi UFJ Financial", "TSE", "Japan", "JPY", FIN, "MUFG"),
    "6758.T": ("Sony Group", "TSE", "Japan", "JPY", DISC, "SONY"),
    "6501.T": ("Hitachi", "TSE", "Japan", "JPY", IND, ""),
    "8316.T": ("Sumitomo Mitsui Financial", "TSE", "Japan", "JPY", FIN, "SMFG"),
    "9984.T": ("SoftBank Group", "TSE", "Japan", "JPY", TECH, ""),
    "8035.T": ("Tokyo Electron", "TSE", "Japan", "JPY", TECH, ""),
    "6857.T": ("Advantest", "TSE", "Japan", "JPY", TECH, ""),
    "6861.T": ("Keyence", "TSE", "Japan", "JPY", IND, ""),
    "9983.T": ("Fast Retailing", "TSE", "Japan", "JPY", DISC, ""),
    "7011.T": ("Mitsubishi Heavy Industries", "TSE", "Japan", "JPY", IND, ""),
    "8058.T": ("Mitsubishi Corporation", "TSE", "Japan", "JPY", IND, ""),
    "7974.T": ("Nintendo", "TSE", "Japan", "JPY", DISC, ""),
    "8411.T": ("Mizuho Financial", "TSE", "Japan", "JPY", FIN, "MFG"),
    "0700.HK": ("Tencent", "HKEX", "China", "HKD", TECH, ""),
    "9988.HK": ("Alibaba Group", "HKEX", "China", "HKD", DISC, "BABA"),
    "1810.HK": ("Xiaomi", "HKEX", "China", "HKD", TECH, ""),
    "3690.HK": ("Meituan", "HKEX", "China", "HKD", DISC, ""),
    "0941.HK": ("China Mobile", "HKEX", "China", "HKD", TEL, ""),
    "1211.HK": ("BYD", "HKEX", "China", "HKD", DISC, ""),
    "1299.HK": ("AIA Group", "HKEX", "Hong Kong", "HKD", FIN, ""),
    "0388.HK": ("Hong Kong Exchanges and Clearing", "HKEX", "Hong Kong", "HKD", FIN, ""),
    "600519.SS": ("Kweichow Moutai", "SSE", "China", "CNY", STAPLES, ""),
    "601398.SS": ("ICBC", "SSE", "China", "CNY", FIN, ""),
    "601288.SS": ("Agricultural Bank of China", "SSE", "China", "CNY", FIN, ""),
    "601939.SS": ("China Construction Bank", "SSE", "China", "CNY", FIN, ""),
    "601988.SS": ("Bank of China", "SSE", "China", "CNY", FIN, ""),
    "601857.SS": ("PetroChina", "SSE", "China", "CNY", ENERGY, ""),
    "601318.SS": ("Ping An Insurance", "SSE", "China", "CNY", FIN, ""),
    "300750.SZ": ("CATL", "SZSE", "China", "CNY", IND, ""),
    "RELIANCE.NS": ("Reliance Industries", "NSE", "India", "INR", ENERGY, ""),
    "HDFCBANK.NS": ("HDFC Bank", "NSE", "India", "INR", FIN, "HDB"),
    "TCS.NS": ("Tata Consultancy Services", "NSE", "India", "INR", TECH, ""),
    "BHARTIARTL.NS": ("Bharti Airtel", "NSE", "India", "INR", TEL, ""),
    "ICICIBANK.NS": ("ICICI Bank", "NSE", "India", "INR", FIN, "IBN"),
    "SBIN.NS": ("State Bank of India", "NSE", "India", "INR", FIN, ""),
    "INFY.NS": ("Infosys", "NSE", "India", "INR", TECH, "INFY"),
    "CBA.AX": ("Commonwealth Bank of Australia", "ASX", "Australia", "AUD", FIN, ""),
    "BHP.AX": ("BHP Group", "ASX", "Australia", "AUD", MAT, "BHP"),
    "CSL.AX": ("CSL", "ASX", "Australia", "AUD", HEALTH, ""),
    "D05.SI": ("DBS Group", "SGX", "Singapore", "SGD", FIN, ""),
    # Europe
    "ASML.AS": ("ASML", "AMS", "Netherlands", "EUR", TECH, "ASML"),
    "PRX.AS": ("Prosus", "AMS", "Netherlands", "EUR", TECH, ""),
    "INGA.AS": ("ING Group", "AMS", "Netherlands", "EUR", FIN, "ING"),
    "MC.PA": ("LVMH", "EPA", "France", "EUR", DISC, ""),
    "RMS.PA": ("Hermès", "EPA", "France", "EUR", DISC, ""),
    "OR.PA": ("L'Oréal", "EPA", "France", "EUR", STAPLES, ""),
    "TTE.PA": ("TotalEnergies", "EPA", "France", "EUR", ENERGY, "TTE"),
    "SU.PA": ("Schneider Electric", "EPA", "France", "EUR", IND, ""),
    "AIR.PA": ("Airbus", "EPA", "France", "EUR", IND, ""),
    "SAN.PA": ("Sanofi", "EPA", "France", "EUR", HEALTH, "SNY"),
    "SAF.PA": ("Safran", "EPA", "France", "EUR", IND, ""),
    "BNP.PA": ("BNP Paribas", "EPA", "France", "EUR", FIN, ""),
    "EL.PA": ("EssilorLuxottica", "EPA", "France", "EUR", HEALTH, ""),
    "SAP.DE": ("SAP", "XETRA", "Germany", "EUR", TECH, "SAP"),
    "SIE.DE": ("Siemens", "XETRA", "Germany", "EUR", IND, ""),
    "ALV.DE": ("Allianz", "XETRA", "Germany", "EUR", FIN, ""),
    "DTE.DE": ("Deutsche Telekom", "XETRA", "Germany", "EUR", TEL, ""),
    "RHM.DE": ("Rheinmetall", "XETRA", "Germany", "EUR", IND, ""),
    "ENR.DE": ("Siemens Energy", "XETRA", "Germany", "EUR", IND, ""),
    "MUV2.DE": ("Munich Re", "XETRA", "Germany", "EUR", FIN, ""),
    "DBK.DE": ("Deutsche Bank", "XETRA", "Germany", "EUR", FIN, "DB"),
    "NESN.SW": ("Nestlé", "SIX", "Switzerland", "CHF", STAPLES, ""),
    "ROP.SW": ("Roche", "SIX", "Switzerland", "CHF", HEALTH, ""),       # the non-voting certificates, Roche's main line (Yahoo has no ROG.SW data)
    "NOVN.SW": ("Novartis", "SIX", "Switzerland", "CHF", HEALTH, "NVS"),
    "UBSG.SW": ("UBS Group", "SIX", "Switzerland", "CHF", FIN, "UBS"),
    "ZURN.SW": ("Zurich Insurance", "SIX", "Switzerland", "CHF", FIN, ""),
    "ABBN.SW": ("ABB", "SIX", "Switzerland", "CHF", IND, ""),
    "CFR.SW": ("Richemont", "SIX", "Switzerland", "CHF", DISC, ""),
    "AZN.L": ("AstraZeneca", "LSE", "United Kingdom", "GBp", HEALTH, "AZN"),
    "HSBA.L": ("HSBC Holdings", "LSE", "United Kingdom", "GBp", FIN, "HSBC"),
    "SHEL.L": ("Shell", "LSE", "United Kingdom", "GBp", ENERGY, "SHEL"),
    "ULVR.L": ("Unilever", "LSE", "United Kingdom", "GBp", STAPLES, "UL"),
    "RIO.L": ("Rio Tinto", "LSE", "United Kingdom", "GBp", MAT, "RIO"),
    "BP.L": ("BP", "LSE", "United Kingdom", "GBp", ENERGY, "BP"),
    "GSK.L": ("GSK", "LSE", "United Kingdom", "GBp", HEALTH, "GSK"),
    "BATS.L": ("British American Tobacco", "LSE", "United Kingdom", "GBp", STAPLES, "BTI"),
    "REL.L": ("RELX", "LSE", "United Kingdom", "GBp", IND, "RELX"),
    "RR.L": ("Rolls-Royce", "LSE", "United Kingdom", "GBp", IND, ""),
    "LSEG.L": ("London Stock Exchange Group", "LSE", "United Kingdom", "GBp", FIN, ""),
    "BARC.L": ("Barclays", "LSE", "United Kingdom", "GBp", FIN, "BCS"),
    "SAN.MC": ("Banco Santander", "BME", "Spain", "EUR", FIN, "SAN"),
    "BBVA.MC": ("BBVA", "BME", "Spain", "EUR", FIN, "BBVA"),
    "IBE.MC": ("Iberdrola", "BME", "Spain", "EUR", UTIL, ""),
    "ITX.MC": ("Inditex", "BME", "Spain", "EUR", DISC, ""),
    "UCG.MI": ("UniCredit", "MIL", "Italy", "EUR", FIN, ""),
    "ISP.MI": ("Intesa Sanpaolo", "MIL", "Italy", "EUR", FIN, ""),
    "RACE.MI": ("Ferrari", "MIL", "Italy", "EUR", DISC, "RACE"),
    "ENEL.MI": ("Enel", "MIL", "Italy", "EUR", UTIL, ""),
    "NOVO-B.CO": ("Novo Nordisk", "CPH", "Denmark", "DKK", HEALTH, "NVO"),
    "DSV.CO": ("DSV", "CPH", "Denmark", "DKK", IND, ""),
    "ATCO-A.ST": ("Atlas Copco", "STO", "Sweden", "SEK", IND, ""),
    "INVE-B.ST": ("Investor AB", "STO", "Sweden", "SEK", FIN, ""),
    "EQNR.OL": ("Equinor", "OSL", "Norway", "NOK", ENERGY, "EQNR"),
    "ABI.BR": ("AB InBev", "BRU", "Belgium", "EUR", STAPLES, "BUD"),
    # Middle East
    "2222.SR": ("Saudi Aramco", "TADAWUL", "Saudi Arabia", "SAR", ENERGY, ""),
    "1120.SR": ("Al Rajhi Bank", "TADAWUL", "Saudi Arabia", "SAR", FIN, ""),
    "1180.SR": ("Saudi National Bank", "TADAWUL", "Saudi Arabia", "SAR", FIN, ""),
    "7010.SR": ("Saudi Telecom (stc)", "TADAWUL", "Saudi Arabia", "SAR", TEL, ""),
    "2082.SR": ("ACWA Power", "TADAWUL", "Saudi Arabia", "SAR", UTIL, ""),
    "2010.SR": ("SABIC", "TADAWUL", "Saudi Arabia", "SAR", MAT, ""),
    "1211.SR": ("Ma'aden (Saudi Arabian Mining)", "TADAWUL", "Saudi Arabia", "SAR", MAT, ""),
    "QNBK.QA": ("QNB Group", "QSE", "Qatar", "QAR", FIN, ""),
    # Canada
    "RY.TO": ("Royal Bank of Canada", "TSX", "Canada", "CAD", FIN, "RY"),
    "SHOP.TO": ("Shopify", "TSX", "Canada", "CAD", TECH, "SHOP"),
    "TD.TO": ("Toronto-Dominion Bank", "TSX", "Canada", "CAD", FIN, "TD"),
    "ENB.TO": ("Enbridge", "TSX", "Canada", "CAD", UTIL, "ENB"),
    "BN.TO": ("Brookfield Corporation", "TSX", "Canada", "CAD", FIN, "BN"),
    "CNQ.TO": ("Canadian Natural Resources", "TSX", "Canada", "CAD", ENERGY, "CNQ"),
    "CP.TO": ("Canadian Pacific Kansas City", "TSX", "Canada", "CAD", IND, "CP"),
    "BMO.TO": ("Bank of Montreal", "TSX", "Canada", "CAD", FIN, "BMO"),
}
# A currency Yahoo quotes in its minor unit (pence, cents): the major unit and the divisor.
MINOR = {"GBp": ("GBP", 100.0), "GBX": ("GBP", 100.0), "ZAc": ("ZAR", 100.0), "ILA": ("ILS", 100.0)}


def major(cur: str) -> Tuple[str, float]:
    return MINOR.get(cur, (cur.upper(), 1.0))


# ------------------------------------------------------------------------------------------------------------------ each market's clock

def _local(code: str, now: datetime) -> datetime:
    return now.astimezone(ZoneInfo(EXCHANGES[code][2]))


def trading_day(code: str, d: date) -> bool:
    return d.weekday() in EXCHANGES[code][3] and d not in HOLIDAYS.get(code, ())


def _at(code: str, d: date, t: time) -> datetime:
    return datetime.combine(d, t, ZoneInfo(EXCHANGES[code][2]))


def clock_state(code: str, now: datetime) -> Tuple[str, Optional[str]]:
    """By the exchange's own hours: "open", "break" (between two sessions of the day) or "closed", and why it is closed."""
    loc = _local(code, now)
    d, t = loc.date(), loc.time()
    if d.weekday() not in EXCHANGES[code][3]:
        return "closed", "weekend"
    if d in HOLIDAYS.get(code, ()):
        return "closed", "holiday"
    sessions = EXCHANGES[code][4]
    for a, b in sessions:
        if a <= t < b:
            return "open", None
    if sessions[0][0] < t < sessions[-1][1]:
        return "break", "lunch break"
    return "closed", "before the open" if t < sessions[0][0] else "after the close"


def last_end(code: str, now: datetime) -> Optional[datetime]:
    """The most recent end of a session (a lunch break's start counts) at or before `now`, on a trading day."""
    loc = _local(code, now)
    for back in range(0, 15):
        d = loc.date() - timedelta(days=back)
        if not trading_day(code, d):
            continue
        ends = [_at(code, d, b) for _a, b in EXCHANGES[code][4] if _at(code, d, b) <= now]
        if ends:
            return ends[-1]
    return None


def first_open(code: str, d: date) -> datetime:
    return _at(code, d, EXCHANGES[code][4][0][0])


def hours_text(code: str, on: date) -> str:
    """"09:00–11:30, 12:30–15:30 Tokyo time (05:30–08:00, 09:00–12:00 IST)" for that day (summer time moves the IST hours)."""
    sess = EXCHANGES[code][4]
    loc = ", ".join(f"{a:%H:%M}–{b:%H:%M}" for a, b in sess)
    ist = ", ".join(f"{_at(code, on, a).astimezone(IST):%H:%M}–{_at(code, on, b).astimezone(IST):%H:%M}" for a, b in sess)
    return f"{loc} {EXCHANGES[code][1]} time ({ist} IST)"


def session(code: str, now: datetime, session_date: Optional[str]) -> dict:
    """The market's state for the page: open, lunch break or closed, with the date of the session the figures are from, said plainly."""
    state, why = clock_state(code, now)
    loc = _local(code, now)
    today = loc.date()
    sd = date.fromisoformat(session_date) if session_date else None
    if state in ("open", "break") and sd is not None and sd < today and now >= first_open(code, today) + SEEN_HOLIDAY:
        state, why = "closed", "no trades reported today (a holiday or a gap in the feed)"
    name, city = EXCHANGES[code][0], EXCHANGES[code][1]
    day = f"{sd:%a} {sd.day} {sd:%b}" if sd else None
    if state == "open":
        label = f"{city} open"
    elif state == "break":
        label = f"{city} lunch break"
    else:
        label = f"{city} closed" + (f" · last session {day}" if day else "")
    return {"code": code, "exchange": name, "city": city, "state": state, "reason": why, "sessionDate": session_date, "label": label,
            "hours": hours_text(code, today), "region": EXCHANGES[code][5]}


# ------------------------------------------------------------------------------------------------------------------ parsing Yahoo's answers

def parse_chart(symbol: str, body: dict) -> Optional[dict]:
    """One chart answer (range 1d, interval 5m) as a world company's entry, in the major currency unit (pence become pounds): price and previous
    close, the day's high, low and volume, value traded (the sum of each 5-minute bar's volume x its close), and the latest session's bars on the IST
    clock [HH:MM, change %, close, cumulative volume]. US dollars are worked out when the page is served, at the latest rate. None when the answer
    has no price or no previous close."""
    try:
        r = body["chart"]["result"][0]
        m = r["meta"]
    except (KeyError, IndexError, TypeError):
        return None
    price, prev = m.get("regularMarketPrice"), m.get("chartPreviousClose") or m.get("previousClose")
    if not isinstance(price, (int, float)) or price <= 0 or not isinstance(prev, (int, float)) or prev <= 0:
        return None
    cur, div = major(m.get("currency") or COMPANIES[symbol][3])
    zone = ZoneInfo(m.get("exchangeTimezoneName") or EXCHANGES[COMPANIES[symbol][1]][2])
    q = ((r.get("indicators") or {}).get("quote") or [{}])[0]
    closes, vols = q.get("close") or [], q.get("volume") or []
    bars, cum, value = [], 0.0, 0.0
    for i, ts in enumerate(r.get("timestamp") or []):
        c = closes[i] if i < len(closes) else None
        if not isinstance(c, (int, float)) or c <= 0:
            continue
        v = vols[i] if i < len(vols) and isinstance(vols[i], (int, float)) else 0
        cum += v
        value += v * c / div
        t = datetime.fromtimestamp(ts, timezone.utc)
        bars.append([t.astimezone(IST).strftime("%H:%M"), round((c - prev) / prev * 100, 2), round(c / div, 6), int(cum),
                     t.astimezone(zone).date().isoformat()])
    at = datetime.fromtimestamp(m["regularMarketTime"], zone) if m.get("regularMarketTime") else None
    sdate = bars[-1][4] if bars else (at.date().isoformat() if at else None)
    bars = [b[:4] for b in bars if b[4] == sdate]          # only the latest session's bars (a 1d answer can start the evening before)
    px, pv = price / div, prev / div
    vol = m.get("regularMarketVolume")
    return {"symbol": symbol, "currency": cur, "price": round(px, 4), "previousClose": round(pv, 4), "change": round(px - pv, 4),
            "changePct": round((px - pv) / pv * 100, 2),
            "high": round(m["regularMarketDayHigh"] / div, 4) if isinstance(m.get("regularMarketDayHigh"), (int, float)) else None,
            "low": round(m["regularMarketDayLow"] / div, 4) if isinstance(m.get("regularMarketDayLow"), (int, float)) else None,
            "volume": int(vol) if isinstance(vol, (int, float)) else (int(cum) if bars else None),
            "turnover": round(value, 2) if bars else None, "sessionDate": sdate,
            "lastTrade": at.isoformat(timespec="minutes") if at else None, "bars": bars, "yahooExchange": m.get("fullExchangeName")}


def parse_fx(body: dict) -> Optional[Tuple[float, Optional[str]]]:
    """A Yahoo currency quote: its price (for "JPY=X", yen for one US dollar) and when. The "JPY=X" form is read, not "JPYUSD=X": Yahoo rounds a
    quote to four decimals, which for yen (0.0063) or won would be a large error, while 155.32 yen or 1,473.6 won a dollar keep their precision."""
    try:
        m = body["chart"]["result"][0]["meta"]
    except (KeyError, IndexError, TypeError):
        return None
    v = m.get("regularMarketPrice")
    if not isinstance(v, (int, float)) or v <= 0:
        return None
    at = datetime.fromtimestamp(m["regularMarketTime"], timezone.utc).astimezone(IST).isoformat(timespec="minutes") if m.get("regularMarketTime") else None
    return float(v), at


def parse_shares(body: dict) -> Optional[Tuple[float, str]]:
    """Yahoo's fundamentals series: the latest reported number of ordinary shares (quarterly or annual) and its date."""
    best: Optional[Tuple[str, float]] = None
    for res in ((body or {}).get("timeseries") or {}).get("result") or []:
        for key in ("quarterlyOrdinarySharesNumber", "annualOrdinarySharesNumber"):
            for p in res.get(key) or []:
                v = ((p or {}).get("reportedValue") or {}).get("raw")
                d = (p or {}).get("asOfDate")
                if isinstance(v, (int, float)) and v > 0 and d and (best is None or d > best[0]):
                    best = (d, float(v))
    return (best[1], best[0]) if best else None


# ------------------------------------------------------------------------------------------------------------------ the job

class Pacer:
    """Five Yahoo calls at a time with a pause between batches; one retry after a 429. Counts every call."""

    def __init__(self, client: httpx.AsyncClient, pause: float = PAUSE, retry_after: float = RETRY_AFTER):
        self.client, self.pause, self.retry_after, self.calls, self.limited = client, pause, retry_after, 0, 0

    async def get(self, url: str, params: Optional[dict] = None) -> Optional[dict]:
        for attempt in (0, 1):
            self.calls += 1
            try:
                r = await self.client.get(url, params=params)
            except httpx.HTTPError:
                return None
            if r.status_code == 429 and attempt == 0:
                self.limited += 1
                await asyncio.sleep(self.retry_after)
                continue
            if r.status_code != 200:
                return None
            try:
                return r.json()
            except ValueError:
                return None
        return None

    async def batches(self, items: List[Any], work, deadline: float) -> Tuple[List[Any], List[Any]]:
        """Runs `work(item)` five at a time; no new batch after `deadline` (a monotonic time). Returns (results, items not started)."""
        out: List[Any] = []
        for i in range(0, len(items), BATCH):
            if _time.monotonic() >= deadline:
                return out, items[i:]
            out.extend(await asyncio.gather(*(work(x) for x in items[i:i + BATCH])))
            if i + BATCH < len(items) and self.pause:
                await asyncio.sleep(self.pause)
        return out, []


def due(entries: Dict[str, dict], now: datetime) -> List[str]:
    """The companies to read now: every company whose market is open; and each one not read since its market's last session ended (its final bars),
    or never read. A market open by the clock that reported no trades today (a holiday) is not read again until its next session ends."""
    out = []
    for sym, (_n, code, *_r) in COMPANIES.items():
        e = entries.get(sym)
        fetched = datetime.fromisoformat(e["fetchedAt"]) if e and e.get("fetchedAt") else None
        state, _why = clock_state(code, now)
        loc_today = _local(code, now).date()
        if state == "open":
            seen_closed = (e is not None and fetched is not None and e.get("sessionDate") and e["sessionDate"] < loc_today.isoformat()
                           and fetched >= first_open(code, loc_today) + SEEN_HOLIDAY)
            if not seen_closed:
                out.append(sym)
            continue
        end = last_end(code, now)
        if fetched is None or (end is not None and fetched < end + GRACE):
            out.append(sym)
    return out


async def _fx(pacer: Pacer, redis, currencies: Iterable[str], now: datetime, deadline: float) -> Dict[str, dict]:
    try:
        raw = await redis.get(FX_KEY)
        have: Dict[str, dict] = orjson.loads(raw) if raw else {}
    except Exception:
        have = {}
    want = sorted({c for c in currencies if c != "USD"})
    stale = [c for c in want if c not in have or now.timestamp() - have[c].get("readAt", 0) > FX_MAX_AGE]

    async def one(c: str):
        body = await pacer.get(CHART + f"{c}=X", {"range": "1d", "interval": "1d"})
        return c, parse_fx(body) if body else None
    got, _left = await pacer.batches(stale, one, deadline)
    for c, v in got:
        if v:
            have[c] = {"usd": 1 / v[0], "perUsd": v[0], "asOf": v[1], "readAt": now.timestamp(), "source": f"Yahoo Finance ({c}=X)"}
    have["USD"] = {"usd": 1.0, "asOf": None, "readAt": now.timestamp(), "source": "US dollar"}
    try:
        await redis.set(FX_KEY, orjson.dumps(have), ex=KEEP)
    except Exception as e:                  # the rates are still used for this run; read again next run
        log.info("world flow: exchange rates not kept (%s)", type(e).__name__)
    return have


async def refresh(store, client: Optional[httpx.AsyncClient] = None, now: Optional[datetime] = None, max_minutes: float = 4.0, force: bool = False,
                  pause: float = PAUSE, shares_per_run: int = SHARES_PER_RUN) -> dict:
    """The `global-flow-world` job. Reads the companies that are due (`force`: all), the exchange rates they need (kept 30 minutes) and up to
    `shares_per_run` share counts older than a week; no new batch after `max_minutes`. Keeps every company's last good entry."""
    now = now or datetime.now(timezone.utc)
    started = _time.monotonic()
    deadline = started + max_minutes * 60
    redis = store.redis
    try:
        raw = await redis.get(LATEST_KEY)
        snap = orjson.loads(raw) if raw else {"companies": {}}
    except Exception:
        snap = {"companies": {}}
    entries: Dict[str, dict] = snap.get("companies") or {}
    entries = {s: e for s, e in entries.items() if s in COMPANIES}
    todo = list(COMPANIES) if force else due(entries, now)
    try:
        sraw = await redis.get(SHARES_KEY)
        shares: Dict[str, dict] = orjson.loads(sraw) if sraw else {}
    except Exception:
        shares = {}
    stale_shares = sorted((s for s in COMPANIES if now.timestamp() - (shares.get(s) or {}).get("readAt", 0) > SHARES_MAX_AGE),
                          key=lambda s: (shares.get(s) or {}).get("readAt", 0))[:shares_per_run]
    if not todo and not stale_shares:
        return {"status": "ok", "skipped": "every market in the list is closed and its last session is already read", "calls": 0}
    own = client is None
    client = client or httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": UA, "Accept": "application/json"})
    pacer = Pacer(client, pause=pause)
    missing: List[str] = []
    try:
        if todo:
            await _fx(pacer, redis, (major(COMPANIES[s][3])[0] for s in todo), now, deadline)

        async def chart(sym: str):
            body = await pacer.get(CHART + sym, {"range": "1d", "interval": "5m"})
            return sym, parse_chart(sym, body) if body else None
        got, left = await pacer.batches(todo, chart, deadline)
        for sym, e in got:
            if e is None:
                missing.append(sym)
                continue
            e["fetchedAt"] = now.isoformat(timespec="seconds")
            entries[sym] = e

        async def count(sym: str):
            body = await pacer.get(SERIES + sym, {"type": "quarterlyOrdinarySharesNumber,annualOrdinarySharesNumber",
                                                  "period1": str(int((now - timedelta(days=3 * 365)).timestamp())), "period2": str(int(now.timestamp()))})
            return sym, parse_shares(body) if body else None
        counted, _sleft = await pacer.batches(stale_shares, count, deadline)
        for sym, v in counted:
            if v:
                shares[sym] = {"shares": v[0], "asOf": v[1], "readAt": now.timestamp()}
            elif sym in shares:
                shares[sym]["readAt"] = now.timestamp() - SHARES_MAX_AGE + 86400      # try again tomorrow, keep the last count
    finally:
        if own:
            await client.aclose()
    snap = {"takenAt": now.astimezone(IST).isoformat(timespec="seconds"), "companies": entries, "missing": sorted(missing),
            "calls": pacer.calls, "limited": pacer.limited}
    await redis.set(LATEST_KEY, orjson.dumps(snap), ex=KEEP)
    await redis.set(SHARES_KEY, orjson.dumps(shares))
    read = len(todo) - len(missing) - len(left)
    status = "failed" if todo and read == 0 and not left else ("partial" if left else "ok")
    out = {"status": status, "read": read, "due": len(todo), "missing": sorted(missing), "left": len(left), "shares": len(counted),
           "calls": pacer.calls, "limited": pacer.limited, "seconds": round(_time.monotonic() - started, 1)}
    if status == "failed":
        out["error"] = "Yahoo Finance did not answer for any company that was due"
    return out


# ------------------------------------------------------------------------------------------------------------------ the page's answer

def _row(sym: str, e: dict, shares: Dict[str, dict], fxs: Dict[str, dict], now: datetime) -> dict:
    name, code, country, _cur, sector, _us = COMPANIES[sym]
    rate = fxs.get(e["currency"]) or {}
    fx = rate.get("usd")
    sh = shares.get(sym) or {}
    cap = round(e["price"] * sh["shares"] * fx, 0) if fx and sh.get("shares") else None
    pct = e.get("changePct")
    sess = session(code, now, e.get("sessionDate"))
    notes = []
    if cap is None:
        notes.append("Market value not known yet: " + ("the exchange rate was not read" if not fx else "Yahoo has not given a share count yet"))
    return {"symbol": sym, "name": name, "sector": sector, "industry": None, "lot": None, "price": e["price"], "previousClose": e["previousClose"],
            "change": e["change"], "changePct": pct, "open": None, "high": e.get("high"), "low": e.get("low"), "volume": e.get("volume"),
            "marketCap": cap, "vwap": None, "vwapGapPct": None, "oi": None, "oiChange": None, "oiChangePct": None, "buildup": None,
            "direction": 1 if (pct or 0) > 0 else -1 if (pct or 0) < 0 else 0, "pivots": None, "pivotsFrom": None, "zone": None,
            "agreement": {"score": 0, "of": 0, "facts": {}}, "asOf": e.get("lastTrade"), "notes": notes,
            "region": EXCHANGES[code][5], "country": country, "exchange": code, "exchangeName": EXCHANGES[code][0], "currency": e["currency"],
            "fxUsd": fx, "fxAsOf": rate.get("asOf"), "turnoverUsd": round(e["turnover"] * fx, 0) if fx and e.get("turnover") is not None else None,
            "shares": sh.get("shares"), "sharesAsOf": sh.get("asOf"), "session": sess, "readAt": e.get("fetchedAt")}


def world_rows(snap: Optional[dict], shares: Dict[str, dict], fxs: Dict[str, dict], now: datetime) -> Tuple[List[dict], List[list]]:
    """The stored entries as Order Flow rows (largest market value first) and their bars as snapshot points [IST time, {symbol: [change %, null,
    US$ price at the latest rate (null without one), cumulative volume]}]."""
    rows, points = [], {}
    for sym, e in ((snap or {}).get("companies") or {}).items():
        if sym not in COMPANIES or not e.get("price"):
            continue
        row = _row(sym, e, shares, fxs, now)
        rows.append(row)
        fx = row["fxUsd"]
        for t, chg, close, vol in e.get("bars") or []:
            points.setdefault(t, {})[sym] = [chg, None, round(close * fx, 4) if fx else None, vol]
    rows.sort(key=lambda r: (-(r["marketCap"] or 0), r["symbol"]))
    return rows, sorted(([t, m] for t, m in points.items()), key=lambda p: wkey(p[0]))


def wkey(hhmm: str) -> int:
    """Minutes from 04:00 IST: one IST clock on which Sydney and Tokyo come first and New York last (its session ends after midnight IST)."""
    h, m = (int(x) for x in hhmm.split(":"))
    return (h * 60 + m - 240) % 1440


def us_session(now: datetime, trade_day: Optional[str]) -> dict:
    from .global_flow import NY, session_open
    t = now.astimezone(NY)
    open_now = session_open(now) and trade_day == t.date().isoformat()
    sd = date.fromisoformat(trade_day) if trade_day else None
    day = f"{sd:%a} {sd.day} {sd:%b}" if sd else None
    return {"code": "US", "exchange": "NYSE and Nasdaq", "city": "New York", "state": "open" if open_now else "closed",
            "reason": None if open_now else ("weekend" if t.weekday() >= 5 else "outside the session or a holiday"), "sessionDate": trade_day,
            "label": "New York open" if open_now else "New York closed" + (f" · last session {day}" if day else ""),
            "hours": "09:30–16:00 New York time (" + "–".join(f"{datetime.combine(t.date(), x, NY).astimezone(IST):%H:%M}" for x in (time(9, 30), time(16))) + " IST)",
            "region": "us"}


def combine(us: Optional[dict], us_points: List[list], world: Optional[dict], shares: Dict[str, dict], fxs: Dict[str, dict], region: str,
            now: datetime) -> Tuple[List[dict], List[list], List[dict], List[str], Dict[str, int]]:
    """The rows, the snapshot points, the markets and the notes for one region filter (us, europe, asia, me, americas or all)."""
    w_rows, w_points = world_rows(world, shares, fxs, now)
    us_rows = []
    for r in (us or {}).get("stocks") or []:
        us_rows.append({**r, "region": "us", "currency": "USD", "exchange": "US", "session": us_session(now, (us or {}).get("tradeDay"))})
    twins = {COMPANIES[r["symbol"]][5]: r["symbol"] for r in w_rows if COMPANIES[r["symbol"]][5]}
    counts = {"all": sum(1 for r in us_rows if r["symbol"] not in twins) + len(w_rows), "us": len(us_rows),
              **{k: sum(1 for r in w_rows if r["region"] == k) for k in REGIONS if k != "us"}}
    notes: List[str] = []
    if region == "us":
        rows, points = us_rows, us_points
    elif region in REGIONS:
        rows = [r for r in w_rows if r["region"] == region]
        keep = {r["symbol"] for r in rows}
        points = [[t, {s: v for s, v in m.items() if s in keep}] for t, m in w_points]
        points = [p for p in points if p[1]]
    else:
        dropped = [r["symbol"] for r in us_rows if r["symbol"] in twins]
        rows = [r for r in us_rows if r["symbol"] not in twins] + w_rows
        merged: Dict[str, Dict[str, list]] = {}
        for t, m in us_points:
            merged.setdefault(t, {}).update({s: v for s, v in m.items() if s not in twins})
        for t, m in w_points:
            merged.setdefault(t, {}).update(m)
        points = sorted(([t, m] for t, m in merged.items() if m), key=lambda p: wkey(p[0]))
        if dropped:
            notes.append(f"All: {len(dropped)} US-listed shares of companies shown at their home exchange are left out so no company counts twice "
                         f"({', '.join(f'{s} = {twins[s]}' for s in dropped[:8])}{' …' if len(dropped) > 8 else ''}).")
        if w_rows and us_rows:
            notes.append("The lines put each market's latest session on one IST clock (Asia first, New York last), so markets that traded on different "
                         "days share the axis; each company's card says its session's date.")
    markets: Dict[str, dict] = {}
    for r in rows:
        s = r["session"]
        g = markets.setdefault(s["code"], {**s, "companies": 0})
        g["companies"] += 1
    order = {"asia": 0, "me": 1, "europe": 2, "americas": 3, "us": 4}
    mk = sorted(markets.values(), key=lambda m: (order.get(m["region"], 9), m["state"] != "open", m["city"]))
    if region != "us" and w_rows:
        fx_at = sorted({r["fxAsOf"] for r in rows if r.get("fxAsOf")})
        notes.append("Outside the US: each company at its home exchange from Yahoo Finance's public chart data (5-minute bars of its latest session), "
                     "price in its own currency; market value (price × the latest share count Yahoo reports) and value traded (each 5-minute bar's "
                     "volume × its close) in US dollars at the day's exchange rate from Yahoo" + (f" (read {fx_at[-1][11:16]} IST)." if fx_at else "."))
    miss = [COMPANIES[s][0] for s in (world or {}).get("missing") or [] if s in COMPANIES and (region not in REGIONS or EXCHANGES[COMPANIES[s][1]][5] == region)]
    if miss and region != "us":
        notes.append("Not answering at the last read: " + ", ".join(miss[:10]) + (" …" if len(miss) > 10 else "") + ". They come back by themselves.")
    return rows, points, mk, notes, counts
