"""The Global Desk's topics and areas (task #572, 7 Dec 2026): the plain names the Sources page and the Console show for the register's fallback
groups. A topic is what the desk needs (for example "US 2-year and 10-year yields"); its sources are the first one and the backups that take over
when it stops answering (Part 22, world/resolver.py). Every group in register_data.py must be named here: tests/test_world_topics.py fails otherwise,
so a new source can never reach the page under a code.

Areas are the six rows of the page's coverage map, in this order."""
from __future__ import annotations

from typing import Dict, List, Tuple

AREAS: Tuple[Tuple[str, str, str], ...] = (
    ("official", "Official announcements", "Central banks, regulators, governments and exchanges, as they publish"),
    ("news", "News coverage", "The business press in India and abroad, and how widely a story is covered"),
    ("markets", "Markets and prices", "World indices, currencies, crude, crypto and the overnight India signal"),
    ("rates", "Interest rates", "Bond yields and the path markets expect for policy rates"),
    ("economy", "Economy and calendar", "Data releases, forecasts, business surveys, freight and the release calendar"),
    ("scenes", "Behind the scenes", "The names list, AI writing help, translation and computing that FinLit's pages run on"),
)

# group id -> (area, topic name, what FinLit reads it for)
TOPICS: Dict[str, Tuple[str, str, str]] = {
    # official announcements
    "wire-in-rbi": ("official", "RBI announcements", "Policy decisions, circulars and press releases from the Reserve Bank of India"),
    "wire-in-sebi": ("official", "SEBI updates", "Orders, circulars and press releases from India's market regulator"),
    "wire-in-pib": ("official", "Government of India releases", "Ministry announcements through the Press Information Bureau"),
    "wire-in-exchange": ("official", "NSE and BSE announcements", "Company announcements and exchange notices"),
    "wire-us-fed": ("official", "Federal Reserve announcements", "Fed decisions, statements and Board actions"),
    "wire-us-trade": ("official", "US trade, tariffs and sanctions", "Tariff, export-control and sanctions actions, often a day before they take effect"),
    "wire-us-sec": ("official", "US company filings", "Material events filed by US-listed companies"),
    "wire-energy": ("official", "US energy updates", "Official notes on oil, gas and power markets"),
    "wire-eu": ("official", "European Central Bank and EU", "ECB decisions and European Commission announcements"),
    "wire-uk": ("official", "Bank of England and UK government", "Bank of England decisions and UK government announcements"),
    "wire-jp": ("official", "Bank of Japan", "Bank of Japan decisions and statements"),
    "wire-world-policy": ("official", "People's Bank of China", "China's central bank announcements in English"),
    "wire-multilateral": ("official", "WTO and IMF", "Trade rulings and IMF statements and outlooks"),
    "wire-press-release": ("official", "Company press releases", "Press releases from companies around the world"),
    # news coverage
    "news-india-media": ("news", "Indian business press", "Market and economy headlines from India's business papers"),
    "news-global-media": ("news", "World press", "World and business headlines from global publishers"),
    "news-discovery": ("news", "News search", "Finds the stories behind a company, a sector or an event"),
    "news-gdelt": ("news", "World events", "A machine-read record of events in the world's news, every 15 minutes"),
    "coverage-gdelt": ("news", "How widely a story is covered", "How many outlets carry a story, and in what tone"),
    "news-background": ("news", "Background on world events", "A short neutral background line for a world event"),
    # markets and prices
    "px-world-indices": ("markets", "World stock indices", "Closing levels of the major indices abroad"),
    "widget-live": ("markets", "Live prices board", "Live currency, crypto and index quotes on Markets today"),
    "gift-nifty": ("markets", "GIFT Nifty and the overnight India signal", "India's pre-open readings: GIFT Nifty and FinLit's own overnight estimate"),
    "fx-inr": ("markets", "Rupee reference rate", "The official rupee rates against the dollar and other currencies"),
    "fx-dollar": ("markets", "Dollar and major currencies", "The dollar against the euro, yen and other major currencies"),
    "brent": ("markets", "Brent and WTI crude", "Daily crude oil prices"),
    "india-vix": ("markets", "India VIX", "The expected swing in the Nifty 50 over the next month"),
    "us-vix": ("markets", "US market volatility", "The expected swing in the S&P 500 over the next month"),
    "crypto": ("markets", "Bitcoin and crypto", "Bitcoin and ether prices"),
    # interest rates
    "rates-us": ("rates", "US 2-year and 10-year yields", "US government bond yields"),
    "rates-fed-funds": ("rates", "US Fed funds rate", "The overnight rate the Federal Reserve targets"),
    "india-10y": ("rates", "India 10-year bond yield", "India's benchmark government bond yield"),
    "fed-odds": ("rates", "Expected Fed rate path", "Where markets and Fed officials expect US rates to go"),
    "rates-world-policy": ("rates", "Central bank rates abroad", "The ECB, Bank of England and Bank of Japan rates behind FinLit's dollar gauge"),
    # economy and calendar
    "calendar-official": ("economy", "Official release calendars", "When central banks and statistics offices publish next"),
    "widget-calendar": ("economy", "Live economic calendar", "Upcoming releases with forecasts and previous figures"),
    "calendar-peers": ("economy", "Global peer results dates", "When the world's IT services and chip companies report, read for Indian IT and electronics"),
    "india-activity": ("economy", "India activity data", "Official Indian statistics, GST collections and vehicle sales"),
    "consensus-india": ("economy", "Forecasts for India", "Professional forecasters' views on India's growth and inflation"),
    "consensus": ("economy", "Forecasts for the US and the world", "What forecasters expect before a release"),
    "pmi": ("economy", "Business surveys", "Purchasing managers' surveys of factories and services"),
    "macro-japan": ("economy", "Japan economic data", "Official Japanese statistics"),
    "freight": ("economy", "Shipping and freight", "Container freight rates and traffic through the main sea routes"),
    "em-economies": ("economy", "Emerging economies beside India", "Growth, inflation, the current account and reserves of India and sixteen other emerging economies"),
    # behind the scenes
    "entities": ("scenes", "Company and place names", "The names list that links a story to the companies and places in it"),
    "ai-llm": ("scenes", "AI writing help", "Sorting stories and drafting one-line summaries, labelled AI-assisted"),
    "translation": ("scenes", "Translation", "Hindi and other Indian languages, and stories written in other languages"),
    "compute-batch": ("scenes", "Heavy computing", "Statistics too heavy for the website's own server, run elsewhere at night"),
    "vector-store": ("scenes", "Story search index", "Finds earlier stories like the one in front of a reader"),
    "reference-weights": ("scenes", "Weights behind FinLit's gauges", "The Nifty 50's sector shares and India's import bill that weight FinLit's computed gauges"),
}

AREA_IDS = [a[0] for a in AREAS]


def topic(grp: str) -> Tuple[str, str, str]:
    """(area, name, line) of a group; an unnamed group (never in a release: the test stops it) shows under Behind the scenes with its code."""
    return TOPICS.get(grp, ("scenes", grp, ""))


def areas() -> List[Dict[str, str]]:
    return [{"id": i, "name": n, "line": l} for i, n, l in AREAS]


def topics(rows: List[Dict], serving: Dict[str, str]) -> List[Dict]:
    """Every topic that has a source on the page, in area order then name, with its sources in priority order and the one serving it now."""
    by: Dict[str, List[Dict]] = {}
    for r in rows:
        by.setdefault(r["grp"], []).append(r)
    out = []
    for grp, rs in by.items():
        area, name, line = topic(grp)
        rs = sorted(rs, key=lambda r: (r["priority"], r["name"]))
        out.append({"id": grp, "name": name, "line": line, "area": area, "serving": serving.get(grp),
                    "sources": [r["id"] for r in rs]})
    order = {a: i for i, a in enumerate(AREA_IDS)}
    return sorted(out, key=lambda t: (order.get(t["area"], 99), t["name"]))
