"""FinLit's economic-calendar catalogue (Global Desk Part 8, docs/WORLD.md, task #582; D50): which releases matter for India and how.

Every row of the calendar is matched against EVENTS by its country and words in its title (plain substring checks, lower case; the first entry
that matches wins, so the specific ones come first). A match gives the row FinLit's event code, category, importance for India (3 high, 2 medium,
1 low), the Part 2 driver it moves (world_drivers.code, linked as /world/drivers/<code>), the Part 2 event type, and FinLit's own one-line India
angle. A row nothing matches keeps importance 1, its source's title and no angle ("No India angle written for this release yet").

The angle lines are FinLit's words: they describe the route by which a release reaches India, never what anyone should do; tests run each through
finlit.wording.problems. The driver and event-type codes are checked against Part 2's taxonomy (world/entity_data.py) by the tests.
"""
from __future__ import annotations

from typing import Dict, Tuple

# The countries Nasdaq names, as ISO codes (EA: the euro area). Anything else is kept as OT with its own name.
COUNTRIES: Dict[str, Tuple[str, str]] = {
    "united states": ("US", "United States"), "india": ("IN", "India"), "euro zone": ("EA", "Euro area"), "euro area": ("EA", "Euro area"),
    "united kingdom": ("GB", "United Kingdom"), "japan": ("JP", "Japan"), "china": ("CN", "China"), "germany": ("DE", "Germany"),
    "france": ("FR", "France"), "italy": ("IT", "Italy"), "spain": ("ES", "Spain"), "canada": ("CA", "Canada"), "australia": ("AU", "Australia"),
    "brazil": ("BR", "Brazil"), "russia": ("RU", "Russia"), "south africa": ("ZA", "South Africa"), "switzerland": ("CH", "Switzerland"),
    "south korea": ("KR", "South Korea"), "new zealand": ("NZ", "New Zealand"), "mexico": ("MX", "Mexico"), "hong kong": ("HK", "Hong Kong"),
    "singapore": ("SG", "Singapore"), "indonesia": ("ID", "Indonesia"), "turkey": ("TR", "Turkey"), "saudi arabia": ("SA", "Saudi Arabia"),
}
COUNTRY_NAME: Dict[str, str] = {code: name for code, name in COUNTRIES.values()}
COUNTRY_NAME["OT"] = "Other"
# The countries the page offers as filters, in this order; the rest are under "Other countries".
FOCUS = ("IN", "US", "EA", "GB", "JP", "CN")
EURO_MEMBERS = ("DE", "FR", "IT", "ES")

CATEGORIES: Dict[str, str] = {
    "policy": "Central banks", "inflation": "Inflation", "growth": "Growth and output", "jobs": "Jobs", "pmi": "Business surveys (PMI)",
    "consumer": "Consumers", "trade": "Trade and flows", "energy": "Energy", "bonds": "Bond auctions", "earnings": "Global peer results",
    "speech": "Speeches", "other": "Other",
}
IMPORTANCE: Dict[int, str] = {3: "High for India", 2: "Medium for India", 1: "Low for India"}
NO_ANGLE = "No India angle written for this release yet."

# The angle lines, written once and shared by the entries that use them.
A = dict(
    fed="The Fed's decision moves US yields and the dollar; Indian bond yields, the rupee and foreign portfolio flows into India tend to respond.",
    fed_speech="Remarks by Fed officials can shift what markets expect for US rates, and with it the dollar and flows into India.",
    us_cpi="US inflation shapes the Fed's rate path, which moves US yields, the dollar and foreign portfolio flows into Indian shares and bonds.",
    us_jobs="US jobs figures move expectations for Fed rates, US yields and the dollar, which feed into the rupee and foreign portfolio flows.",
    us_claims="A weekly read of the US job market; a large change can move US yields and the dollar.",
    us_gdp="US growth bears on demand for India's IT services and other exports to the US, India's largest export market.",
    us_pmi="A survey of US business activity; US demand matters for Indian IT services and export-led sectors.",
    us_retail="US consumer spending bears on demand for Indian IT services, textiles, gems and other exports.",
    us_crude="US crude stocks move world oil prices; crude is India's largest import, so it reaches the rupee, inflation and fuel costs.",
    us_auction="Demand at US government debt sales moves US yields, a reference rate for foreign flows into Indian bonds.",
    us_trade="The US trade balance is watched with US tariffs, which reach Indian exporters.",
    rbi="The repo rate sets the cost of money for banks, NBFCs and borrowers; rate-sensitive sectors such as banks, housing and autos respond to it.",
    rbi_crr="The cash reserve ratio sets how much of their deposits banks hold with the RBI, which changes the money they can lend.",
    in_cpi="India's inflation is the RBI's main gauge; it shapes the repo-rate path and government bond yields.",
    in_wpi="Wholesale prices track input costs for Indian manufacturers and feed into retail inflation with a lag.",
    in_gdp="India's growth figure is the broadest measure of demand for Indian companies' goods and services.",
    in_iip="Industrial output shows how factories, mines and power plants are running in India.",
    in_pmi="A survey of Indian factories and service firms, published before the official output figures for the same month.",
    in_trade="India's trade gap bears on the rupee; crude, gold and electronics are the largest imports.",
    in_reserves="The RBI's foreign-exchange reserves show how much room it has to steady the rupee.",
    in_credit="Bank loan and deposit growth show how fast credit is reaching Indian households and companies.",
    in_fiscal="The government's borrowing and deficit figures bear on the supply of government bonds and their yields.",
    ecb="ECB rates move the euro and European demand; Europe is a large market for Indian IT services, textiles and engineering goods.",
    ea_data="Euro-area demand bears on Indian IT services, textiles, chemicals and engineering exports to Europe.",
    ea_cpi="Euro-area inflation shapes ECB rates and the euro against the rupee.",
    boe="Bank of England rates move the pound; the UK is a large market for Indian IT services and a source of investment.",
    gb_data="UK demand bears on Indian IT services and other exports to the UK.",
    boj="Bank of Japan moves shift the yen and the borrowing in yen that funds investment worldwide, which can move flows into emerging markets including India.",
    jp_data="Japan's prices and output bear on the yen and on Bank of Japan decisions.",
    cn_pmi="China's factory activity moves world demand for metals and the prices of steel and chemicals India imports or competes with.",
    cn_data="China's growth and prices move metal and chemical prices and the competition Indian manufacturers face from Chinese goods.",
    cn_trade="China's trade figures show how much it sells abroad, including steel, chemicals and APIs that compete with or supply Indian makers.",
    pboc="China's loan prime rate shows how much stimulus China's central bank is giving, which reaches world demand for metals.",
    opec="OPEC+ output decisions move crude prices, India's largest import bill.",
    it_peer="A global IT services peer's results and guidance are read for the demand outlook of Indian IT services companies.",
    chip_peer="Results from the largest chip and AI hardware makers are read for the AI spending cycle that reaches Indian IT and electronics makers.",
)

# (country or "*", words that must all be in the title, words that must not be, code, category, importance, driver, event type, angle, PMI tile label)
EVENTS: Tuple[Tuple, ...] = (
    # ------------------------------------------------------------------ central banks
    ("US", ("interest rate decision",), (), "us-fomc", "policy", 3, "us-fed", "cb-rate-decision", A["fed"], None),
    ("US", ("federal funds rate",), (), "us-fomc", "policy", 3, "us-fed", "cb-rate-decision", A["fed"], None),    # the stand-in's name (task #654)
    ("US", ("fomc", "minutes"), (), "us-fomc-minutes", "policy", 2, "us-fed", "cb-guidance", A["fed_speech"], None),
    ("US", ("fomc", "statement"), (), "us-fomc", "policy", 3, "us-fed", "cb-rate-decision", A["fed"], None),
    ("US", ("fed chair",), (), "us-fed-speech", "speech", 2, "us-fed", "cb-guidance", A["fed_speech"], None),
    ("US", ("powell",), (), "us-fed-speech", "speech", 2, "us-fed", "cb-guidance", A["fed_speech"], None),
    ("US", ("fed's balance sheet",), (), "us-fed-balance", "policy", 1, "us-fed", "cb-liquidity", A["fed_speech"], None),
    ("US", ("speaks",), (), "us-fed-speech", "speech", 1, "us-fed", "cb-guidance", A["fed_speech"], None),
    ("IN", ("interest rate decision",), (), "in-rbi-policy", "policy", 3, "rbi-policy", "cb-rate-decision", A["rbi"], None),
    ("IN", ("repo rate",), ("reverse",), "in-rbi-policy", "policy", 3, "rbi-policy", "cb-rate-decision", A["rbi"], None),
    ("IN", ("reverse repo",), (), "in-rbi-reverse-repo", "policy", 1, "rbi-policy", "cb-rate-decision", A["rbi"], None),
    ("IN", ("cash reserve ratio",), (), "in-rbi-crr", "policy", 2, "rbi-policy", "cb-liquidity", A["rbi_crr"], None),
    ("IN", ("rbi", "minutes"), (), "in-rbi-minutes", "policy", 2, "rbi-policy", "cb-guidance", A["rbi"], None),
    ("EA", ("deposit facility rate",), (), "ea-ecb", "policy", 3, "broad-dollar", "cb-rate-decision", A["ecb"], None),
    ("EA", ("main refinancing rate",), (), "ea-ecb", "policy", 3, "broad-dollar", "cb-rate-decision", A["ecb"], None),   # the stand-in's name
    ("EA", ("interest rate decision",), (), "ea-ecb", "policy", 3, "broad-dollar", "cb-rate-decision", A["ecb"], None),
    ("EA", ("ecb", "press conference"), (), "ea-ecb-press", "policy", 2, "broad-dollar", "cb-guidance", A["ecb"], None),
    ("EA", ("lagarde",), (), "ea-ecb-speech", "speech", 1, "broad-dollar", "cb-guidance", A["ecb"], None),
    ("GB", ("official bank rate",), (), "gb-boe", "policy", 2, "broad-dollar", "cb-rate-decision", A["boe"], None),   # the stand-in's name
    ("GB", ("interest rate decision",), (), "gb-boe", "policy", 2, "broad-dollar", "cb-rate-decision", A["boe"], None),
    ("JP", ("boj policy rate",), (), "jp-boj", "policy", 3, "broad-dollar", "cb-rate-decision", A["boj"], None),   # the stand-in's name
    ("JP", ("interest rate decision",), (), "jp-boj", "policy", 3, "broad-dollar", "cb-rate-decision", A["boj"], None),
    ("JP", ("boj", "outlook report"), (), "jp-boj-outlook", "policy", 2, "broad-dollar", "cb-guidance", A["boj"], None),
    ("CN", ("loan prime rate",), ("5y",), "cn-lpr", "policy", 2, "base-metals", "cb-rate-decision", A["pboc"], None),
    ("*", ("opec",), (), "opec-meeting", "energy", 3, "opec", "opec-decision", A["opec"], None),
    # ------------------------------------------------------------------ inflation
    ("US", ("core cpi",), (), "us-core-cpi", "inflation", 3, "us-fed", "inflation-data", A["us_cpi"], None),
    ("US", ("cpi",), ("cleveland",), "us-cpi", "inflation", 3, "us-fed", "inflation-data", A["us_cpi"], None),
    ("US", ("core pce",), (), "us-core-pce", "inflation", 3, "us-fed", "inflation-data", A["us_cpi"], None),
    ("US", ("pce price",), (), "us-pce", "inflation", 3, "us-fed", "inflation-data", A["us_cpi"], None),
    ("US", ("ppi",), (), "us-ppi", "inflation", 2, "us-fed", "inflation-data", A["us_cpi"], None),
    ("IN", ("wpi",), (), "in-wpi", "inflation", 2, "india-cpi", "inflation-data", A["in_wpi"], None),
    ("IN", ("cpi",), (), "in-cpi", "inflation", 3, "india-cpi", "inflation-data", A["in_cpi"], None),
    ("EA", ("cpi",), (), "ea-cpi", "inflation", 2, "broad-dollar", "inflation-data", A["ea_cpi"], None),
    ("EA", ("hicp",), (), "ea-cpi", "inflation", 2, "broad-dollar", "inflation-data", A["ea_cpi"], None),
    ("GB", ("cpi",), (), "gb-cpi", "inflation", 2, "broad-dollar", "inflation-data", A["gb_data"], None),
    ("JP", ("cpi",), (), "jp-cpi", "inflation", 2, "broad-dollar", "inflation-data", A["jp_data"], None),
    ("CN", ("cpi",), (), "cn-cpi", "inflation", 2, "china-steel", "inflation-data", A["cn_data"], None),
    ("CN", ("ppi",), (), "cn-ppi", "inflation", 2, "china-steel", "inflation-data", A["cn_data"], None),
    # ------------------------------------------------------------------ business surveys (headline PMIs carry their tile label)
    ("IN", ("manufacturing & services pmi",), (), "in-pmi-comp", "pmi", 2, "india-gdp", "pmi-data", A["in_pmi"], None),
    ("IN", ("composite pmi",), (), "in-pmi-comp", "pmi", 2, "india-gdp", "pmi-data", A["in_pmi"], None),
    ("IN", ("manufacturing pmi",), (), "in-pmi-mfg", "pmi", 3, "india-gdp", "pmi-data", A["in_pmi"], "India manufacturing (HSBC)"),
    ("IN", ("services pmi",), (), "in-pmi-svc", "pmi", 3, "india-gdp", "pmi-data", A["in_pmi"], "India services (HSBC)"),
    ("US", ("ism", "manufacturing pmi"), ("non-manufacturing",), "us-ism-mfg", "pmi", 3, "us-yields", "pmi-data", A["us_pmi"], "US manufacturing (ISM)"),
    ("US", ("ism", "non-manufacturing pmi"), (), "us-ism-svc", "pmi", 3, "it-peers", "pmi-data", A["us_pmi"], "US services (ISM)"),
    ("US", ("ism", "services pmi"), (), "us-ism-svc", "pmi", 3, "it-peers", "pmi-data", A["us_pmi"], "US services (ISM)"),
    ("US", ("ism",), (), "us-ism-detail", "pmi", 1, "us-yields", "pmi-data", A["us_pmi"], None),
    ("US", ("s&p global", "manufacturing pmi"), (), "us-spg-mfg", "pmi", 2, "us-yields", "pmi-data", A["us_pmi"], None),
    ("US", ("s&p global", "services pmi"), (), "us-spg-svc", "pmi", 2, "it-peers", "pmi-data", A["us_pmi"], None),
    ("US", ("s&p global", "composite pmi"), (), "us-spg-comp", "pmi", 2, "it-peers", "pmi-data", A["us_pmi"], None),
    ("EA", ("manufacturing pmi",), (), "ea-pmi-mfg", "pmi", 2, "it-peers", "pmi-data", A["ea_data"], "Euro area manufacturing (HCOB)"),
    ("EA", ("composite pmi",), (), "ea-pmi-comp", "pmi", 2, "it-peers", "pmi-data", A["ea_data"], "Euro area composite (HCOB)"),
    ("EA", ("services pmi",), (), "ea-pmi-svc", "pmi", 2, "it-peers", "pmi-data", A["ea_data"], None),
    ("GB", ("composite pmi",), (), "gb-pmi-comp", "pmi", 1, "it-peers", "pmi-data", A["gb_data"], None),
    ("GB", ("services pmi",), (), "gb-pmi-svc", "pmi", 1, "it-peers", "pmi-data", A["gb_data"], None),
    ("GB", ("manufacturing pmi",), (), "gb-pmi-mfg", "pmi", 1, "it-peers", "pmi-data", A["gb_data"], None),
    ("CN", ("caixin", "manufacturing pmi"), (), "cn-pmi-caixin", "pmi", 3, "base-metals", "pmi-data", A["cn_pmi"], "China manufacturing (RatingDog/Caixin)"),
    ("CN", ("ratingdog", "manufacturing pmi"), (), "cn-pmi-caixin", "pmi", 3, "base-metals", "pmi-data", A["cn_pmi"], "China manufacturing (RatingDog/Caixin)"),
    ("CN", ("manufacturing pmi",), (), "cn-pmi-nbs", "pmi", 3, "base-metals", "pmi-data", A["cn_pmi"], "China manufacturing (NBS)"),
    ("CN", ("pmi",), (), "cn-pmi-other", "pmi", 2, "base-metals", "pmi-data", A["cn_pmi"], None),
    ("JP", ("manufacturing pmi",), (), "jp-pmi-mfg", "pmi", 1, "broad-dollar", "pmi-data", A["jp_data"], None),
    ("DE", ("pmi",), (), "de-pmi", "pmi", 1, "it-peers", "pmi-data", A["ea_data"], None),
    ("FR", ("pmi",), (), "fr-pmi", "pmi", 1, "it-peers", "pmi-data", A["ea_data"], None),
    # ------------------------------------------------------------------ jobs
    ("US", ("non-farm employment change",), ("adp",), "us-payrolls", "jobs", 3, "us-fed", "jobs-data", A["us_jobs"], None),   # the stand-in's name
    ("US", ("nonfarm payrolls",), (), "us-payrolls", "jobs", 3, "us-fed", "jobs-data", A["us_jobs"], None),
    ("US", ("unemployment rate",), (), "us-unemployment", "jobs", 3, "us-fed", "jobs-data", A["us_jobs"], None),
    ("US", ("average hourly earnings",), (), "us-earnings", "jobs", 2, "us-fed", "jobs-data", A["us_jobs"], None),
    ("US", ("jolts",), (), "us-jolts", "jobs", 2, "us-fed", "jobs-data", A["us_jobs"], None),
    ("US", ("adp",), (), "us-adp", "jobs", 2, "us-fed", "jobs-data", A["us_jobs"], None),
    ("US", ("initial jobless claims",), (), "us-claims", "jobs", 2, "us-yields", "jobs-data", A["us_claims"], None),
    ("US", ("unemployment claims",), (), "us-claims", "jobs", 2, "us-yields", "jobs-data", A["us_claims"], None),   # the stand-in's name
    ("US", ("jobless claims",), (), "us-claims-other", "jobs", 1, "us-yields", "jobs-data", A["us_claims"], None),
    ("US", ("challenger",), (), "us-challenger", "jobs", 1, "us-yields", "jobs-data", A["us_claims"], None),
    # ------------------------------------------------------------------ growth and output
    ("US", ("gdp",), (), "us-gdp", "growth", 3, "us-yields", "growth-data", A["us_gdp"], None),
    ("US", ("industrial production",), (), "us-ip", "growth", 1, "us-yields", "growth-data", A["us_gdp"], None),
    ("US", ("durable",), (), "us-durables", "growth", 1, "us-yields", "growth-data", A["us_gdp"], None),
    ("US", ("factory orders",), (), "us-factory-orders", "growth", 1, "us-yields", "growth-data", A["us_gdp"], None),
    ("IN", ("gdp",), (), "in-gdp", "growth", 3, "india-gdp", "growth-data", A["in_gdp"], None),
    ("IN", ("industrial output",), (), "in-iip", "growth", 2, "india-gdp", "growth-data", A["in_iip"], None),
    ("IN", ("industrial production",), (), "in-iip", "growth", 2, "india-gdp", "growth-data", A["in_iip"], None),
    ("IN", ("manufacturing output",), (), "in-iip-mfg", "growth", 1, "india-gdp", "growth-data", A["in_iip"], None),
    ("IN", ("infrastructure output",), (), "in-core", "growth", 2, "india-gdp", "growth-data", A["in_iip"], None),
    ("EA", ("gdp",), (), "ea-gdp", "growth", 2, "it-peers", "growth-data", A["ea_data"], None),
    ("GB", ("gdp",), (), "gb-gdp", "growth", 2, "it-peers", "growth-data", A["gb_data"], None),
    ("JP", ("gdp",), (), "jp-gdp", "growth", 2, "broad-dollar", "growth-data", A["jp_data"], None),
    ("JP", ("tankan",), (), "jp-tankan", "pmi", 2, "broad-dollar", "pmi-data", A["jp_data"], None),
    ("CN", ("gdp",), (), "cn-gdp", "growth", 3, "base-metals", "growth-data", A["cn_data"], None),
    ("CN", ("industrial production",), (), "cn-ip", "growth", 2, "china-steel", "growth-data", A["cn_data"], None),
    ("CN", ("retail sales",), (), "cn-retail", "consumer", 2, "base-metals", "growth-data", A["cn_data"], None),
    ("CN", ("fixed asset",), (), "cn-fai", "growth", 2, "china-steel", "growth-data", A["cn_data"], None),
    ("DE", ("ifo",), (), "de-ifo", "pmi", 1, "it-peers", "pmi-data", A["ea_data"], None),
    ("DE", ("zew",), (), "de-zew", "pmi", 1, "it-peers", "pmi-data", A["ea_data"], None),
    ("DE", ("gdp",), (), "de-gdp", "growth", 1, "it-peers", "growth-data", A["ea_data"], None),
    # ------------------------------------------------------------------ consumers
    ("US", ("retail sales",), (), "us-retail", "consumer", 2, "it-peers", "growth-data", A["us_retail"], None),
    ("US", ("michigan",), (), "us-michigan", "consumer", 1, "us-yields", "growth-data", A["us_retail"], None),
    ("US", ("consumer confidence",), (), "us-conf", "consumer", 1, "us-yields", "growth-data", A["us_retail"], None),
    ("EA", ("retail sales",), (), "ea-retail", "consumer", 1, "it-peers", "growth-data", A["ea_data"], None),
    ("GB", ("retail sales",), (), "gb-retail", "consumer", 1, "it-peers", "growth-data", A["gb_data"], None),
    # ------------------------------------------------------------------ trade, reserves and flows
    ("US", ("trade balance",), (), "us-trade", "trade", 2, "us-tariffs", "trade-data", A["us_trade"], None),
    ("IN", ("trade balance",), (), "in-trade", "trade", 2, "rupee", "trade-data", A["in_trade"], None),
    ("IN", ("exports",), (), "in-trade", "trade", 2, "rupee", "trade-data", A["in_trade"], None),
    ("IN", ("imports",), (), "in-trade", "trade", 2, "rupee", "trade-data", A["in_trade"], None),
    ("IN", ("current account",), (), "in-cad", "trade", 2, "rupee", "trade-data", A["in_trade"], None),
    ("IN", ("fx reserves",), (), "in-reserves", "trade", 2, "rupee", "flows-data", A["in_reserves"], None),
    ("IN", ("reserves",), (), "in-reserves", "trade", 2, "rupee", "flows-data", A["in_reserves"], None),
    ("IN", ("loan growth",), (), "in-credit", "growth", 1, "rbi-policy", "flows-data", A["in_credit"], None),
    ("IN", ("deposit growth",), (), "in-credit", "growth", 1, "rbi-policy", "flows-data", A["in_credit"], None),
    ("IN", ("fiscal",), (), "in-fiscal", "growth", 1, "union-budget", "govt-borrowing", A["in_fiscal"], None),
    ("IN", ("budget",), (), "in-fiscal", "growth", 1, "union-budget", "govt-borrowing", A["in_fiscal"], None),
    ("CN", ("trade balance",), (), "cn-trade", "trade", 2, "china-steel", "trade-data", A["cn_trade"], None),
    ("CN", ("exports",), (), "cn-trade", "trade", 2, "china-steel", "trade-data", A["cn_trade"], None),
    ("CN", ("imports",), (), "cn-trade", "trade", 2, "china-steel", "trade-data", A["cn_trade"], None),
    # ------------------------------------------------------------------ energy and bonds
    ("US", ("crude oil inventories",), ("cushing",), "us-crude-stocks", "energy", 2, "crude-oil", "inventory-data", A["us_crude"], None),
    ("US", ("crude oil stocks",), (), "us-crude-stocks", "energy", 2, "crude-oil", "inventory-data", A["us_crude"], None),
    ("US", ("natural gas storage",), (), "us-gas-storage", "energy", 1, "gas-lng", "inventory-data", A["us_crude"], None),
    ("US", ("10-year note auction",), (), "us-auction-10y", "bonds", 2, "us-yields", "govt-borrowing", A["us_auction"], None),
    ("US", ("30-year bond auction",), (), "us-auction-30y", "bonds", 1, "us-yields", "govt-borrowing", A["us_auction"], None),
    ("US", ("auction",), (), "us-auction", "bonds", 1, "us-yields", "govt-borrowing", A["us_auction"], None),
)

# The official meetings the job reads from their own pages (D49): code -> (country, title, local time of the decision and its zone, register id).
OFFICIAL: Dict[str, Tuple[str, str, Tuple[int, int], str, str]] = {
    "us-fomc": ("US", "FOMC rate decision", (14, 0), "America/New_York", "fomc-calendar"),
    "ea-ecb": ("EA", "ECB monetary policy decision", (14, 15), "Europe/Berlin", "ecb-mpm-calendar"),
    "jp-boj": ("JP", "Bank of Japan policy decision", (12, 0), "Asia/Tokyo", "boj-mpm-schedule"),
    "in-rbi-policy": ("IN", "RBI repo rate decision (MPC)", (10, 0), "Asia/Kolkata", "rbi-mpc-schedule"),
}
# The BoJ announces when its meeting ends, with no fixed time: shown as "time not fixed, around noon Tokyo".
TIME_NOTES = {"jp-boj": "No fixed time: the statement comes when the meeting ends, usually around noon in Tokyo.",
              "us-fomc": "Each date is tentative until confirmed at the meeting before it (Federal Reserve)."}

# The world's results that are read for Indian sectors (the IT and electronics read-through drivers of Part 2); dates are entered by editors from
# each company's investor-relations page (register row peer-results-ir).
PEERS: Tuple[Tuple[str, str, str, str], ...] = (
    ("ACN", "Accenture", "it-peers", "it_peer"), ("NVDA", "Nvidia", "ai-capex", "chip_peer"), ("TSM", "TSMC", "ai-capex", "chip_peer"),
    ("ASML", "ASML", "ai-capex", "chip_peer"), ("CTSH", "Cognizant", "it-peers", "it_peer"), ("EPAM", "EPAM Systems", "it-peers", "it_peer"),
    ("MU", "Micron", "ai-capex", "chip_peer"), ("MSFT", "Microsoft", "ai-capex", "chip_peer"),
)

# The world macro tiles (D52): FinLit's own tracker rows from the world data store (Part 1), each with the driver it shows and its India angle.
TILES: Tuple[Tuple[str, str, str, str], ...] = (
    ("us10y", "US 10-year yield", "us-yields",
     "Higher US yields tend to draw money towards US bonds and away from emerging markets, India among them."),
    ("dxy", "US dollar, broad index", "broad-dollar",
     "A stronger dollar usually goes with a weaker rupee, dearer imports and slower foreign buying of Indian assets."),
    ("fedfunds", "US Fed funds rate (EFFR)", "us-fed",
     "The overnight rate the Fed steers; the gap with India's repo rate is one of the things foreign investors weigh."),
    ("brent", "Brent crude", "crude-oil",
     "Crude is India's largest import: its price reaches the rupee, inflation, fuel retailers, airlines and paint makers."),
    ("gold", "Gold", "gold",
     "India imports most of its gold, so the price bears on the trade gap, jewellers and gold-loan companies."),
    ("usdinr", "Rupee per US dollar", "rupee",
     "The rupee's level reaches exporters' earnings (IT services, pharma) and importers' costs (oil, electronics)."),
)
