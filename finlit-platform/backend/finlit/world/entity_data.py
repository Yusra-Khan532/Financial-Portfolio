"""The Global Desk's hand-curated dictionary (Part 2, docs/WORLD.md): the world drivers, the event types, and the entities and aliases that cannot be
read from FinLit's own tables. Everything that can be read from a table is NOT typed here: the listed companies come from `companies` and
`company_classification`, the NSE sectors from `data/nse_classification.json`, the MCX commodities from `commodity_specs.py`, the Indian indices from
`indices.DHAN_INDEX` and the world indices from `lab/global_cues.YAHOO` (world/entities.py builds them). This file adds what those do not hold: the
ADR map, the PSU abbreviations, brands of listed companies, the foreign parents of Indian-listed companies, countries, currencies, international
commodities, central banks, factors, people and bodies, plus the rules for short names that need context words (ITC, L&T, Tata, Titan ...).

Bump VERSION whenever anything here changes; world/entities.py checks the file (validate) in CI and writes it on every start.

An alias is either a plain string or a dict:
    t       the alias as written ("Larsen & Toubro")
    lang    language code (default "en")
    conf    confidence 0..1 (default 1.0; demonyms and metonyms lower)
    case    True: only matches as written (capitals kept), e.g. "HAL", "Fed"; default: True for aliases of at most 4 letters and digits
    ctx     words or phrases of which at least one must appear in the text for the alias to link (macros: "@corp", "@india")
    avoid   words or phrases that stop the alias from linking ("Olympic" for IOC)

Entity ids: co:<NSE symbol> (an Indian listed company, built from the companies table), xco:<slug> (a company listed abroad), cty:<ISO 3166 code>,
cur:<ISO 4217 code>, cmd:<code> (MCX card code for MCX commodities), cb:<slug>, fac:<slug>, sec:<NSE code>, idx:<code>, per:<slug>, body:<slug>.
"""
from __future__ import annotations

VERSION = "2026-12-07.1"

KINDS = ("company", "country", "currency", "commodity", "central_bank", "factor", "sector", "index", "person", "body", "place")

# Context macros: an alias whose ctx names "@corp" links only when the text also reads like company news; "@india" when it is about India.
CUES = {
    "@corp": ("shares", "share", "stock", "stocks", "scrip", "q1", "q2", "q3", "q4", "quarter", "quarterly", "results", "profit", "net profit",
              "revenue", "revenues", "earnings", "dividend", "buyback", "stake", "ipo", "listing", "order", "orders", "contract", "board", "ceo",
              "chairman", "merger", "acquisition", "acquires", "acquire", "demerger", "plant", "capex", "guidance", "margin", "margins", "ltd",
              "limited", "market cap", "m cap", "rating", "sales", "volumes", "deal", "subsidiary", "block deal", "promoter", "qip", "rights issue",
              "ofs", "shareholders", "agm", "ebitda", "fy26", "fy27", "fy28", "crore", "nse", "bse", "sensex", "nifty", "listed", "unit"),
    "@india": ("india", "indian", "nse", "bse", "sensex", "nifty", "crore", "lakh", "rupee", "rs", "sebi", "rbi", "mumbai", "delhi", "new delhi",
               "bengaluru", "chennai", "hyderabad", "pune", "gujarat", "maharashtra", "karnataka", "tamil nadu", "dalal street", "d street",
               "fy26", "fy27", "fy28"),
}

# Single words that never become an alias on their own when a company name is cut short (world/entities.py): everyday English words, first names,
# places and the words of the foreign parents below. Such a company keeps its full name as an alias, and any short name it has is curated here.
COMMON_WORDS = frozenset("""
abbott agri amal anmol antarctica arvind atul avro basf bata bosch castrol coal cupid cummins delta digjam disa dic empower engineers epic ethos
eternal federal foseco gabriel gillette global goodluck goodyear graphite gravita hero huhtamaki india indian insecticides jtekt kaya kennametal
kross leap linc linde mazda max metalic midwest milkfood mukand nava nestle nile novartis oil orkla pfizer power premier repro sangam sanofi
schaeffler siemens singer skipper sonam sportking suraj symphony take timken titan trident vesuvius wheels wendt whirlpool yogi apollo bharat
capital finance energy steel bank gold silver star sun vision future mercury ocean alpha united national general standard royal crown
""".split())

# Group and family names: common across company names only because a group lists many companies, never an everyday word. A two-word name with one
# of them ("Tata Steel", "Bajaj Finance", "Bharat Forge") links as written, capitals and all, with no market word needed; alone they still never
# become an alias ("Tata" is curated with context words).
GROUP_WORDS = frozenset("tata bajaj birla mahindra jindal hindustan bharat aditya godrej kirloskar".split())

# ------------------------------------------------------------------------------------------------ the world drivers (about 25)
# The 12 drivers of the Impact guide the founder pointed to, then the 15 the plan adds (docs/WORLD.md, Part 9). `entities` are the entity ids a
# story names when it touches the driver; `terms` are the words Part 10 tags with. Cadence is how often the driver's news comes.
DRIVERS = (
    dict(code="rbi-policy", name="RBI repo decision", family="india-policy", cadence="6 meetings a year",
         what="The Reserve Bank of India's policy rate, stance and liquidity steps.", entities=("cb:rbi", "fac:in-repo", "per:sanjay-malhotra"),
         terms=("repo rate", "monetary policy committee", "mpc", "crr", "liquidity", "rate cut", "rate hike", "policy stance")),
    dict(code="india-cpi", name="India CPI print", family="india-macro", cadence="monthly",
         what="India's consumer price inflation as published by MoSPI.", entities=("cty:IN", "body:mospi"),
         terms=("cpi", "retail inflation", "consumer price", "food inflation", "core inflation")),
    dict(code="india-gdp", name="India GDP", family="india-macro", cadence="quarterly",
         what="India's growth figures (GDP and GVA) as published by MoSPI.", entities=("cty:IN", "body:mospi"),
         terms=("gdp", "gva", "growth rate", "economic growth")),
    dict(code="us-fed", name="US Fed decision", family="global-rates", cadence="8 meetings a year",
         what="The US Federal Reserve's policy rate, guidance and balance sheet.", entities=("cb:fed", "fac:fedfunds", "per:jerome-powell"),
         terms=("fomc", "fed funds", "rate cut", "rate hike", "dot plot", "quantitative tightening")),
    dict(code="crude-oil", name="Crude oil", family="energy", cadence="continuous",
         what="Brent and WTI crude prices, which feed India's import bill, fuel costs and inflation.", entities=("cmd:crude", "cmd:brent", "cmd:wti"),
         terms=("crude", "oil prices", "brent", "wti", "barrel")),
    dict(code="rupee", name="Rupee move", family="fx-flows", cadence="continuous",
         what="The rupee against the dollar and other currencies.", entities=("cur:INR", "fac:usdinr"),
         terms=("rupee", "usd/inr", "forex reserves", "depreciation", "appreciation")),
    dict(code="fpi-flows", name="FPI flows", family="fx-flows", cadence="daily",
         what="Foreign portfolio investors' buying and selling of Indian shares and bonds.", entities=("fac:fpi-flows",),
         terms=("fpi", "fii", "foreign investors", "outflows", "inflows")),
    dict(code="union-budget", name="Union Budget", family="india-policy", cadence="yearly, 1 February",
         what="The central government's budget: spending, taxes, borrowing and the fiscal deficit.", entities=("per:nirmala-sitharaman", "cty:IN"),
         terms=("union budget", "fiscal deficit", "capex", "tax", "borrowing")),
    dict(code="monsoon", name="Monsoon and IMD", family="india-macro", cadence="seasonal, June to September",
         what="Rainfall and the India Meteorological Department's forecasts, which reach farm output, rural demand and food prices.",
         entities=("body:imd",), terms=("monsoon", "rainfall", "imd", "el nino", "kharif", "rabi")),
    dict(code="earnings-season", name="Earnings season", family="corporate", cadence="quarterly",
         what="Indian companies' quarterly results and what managements say about demand and costs.", entities=(),
         terms=("results", "earnings", "q1", "q2", "q3", "q4", "net profit", "revenue")),
    dict(code="geopolitical-shock", name="Geopolitical shock", family="geopolitics", cadence="unscheduled",
         what="Wars, attacks, sanctions and diplomatic breaks that move oil, the dollar and risk appetite.", entities=(),
         terms=("war", "attack", "missile", "sanctions", "ceasefire", "conflict", "strike")),
    dict(code="sebi-rules", name="SEBI rule changes", family="regulation", cadence="unscheduled",
         what="New rules and circulars from the Securities and Exchange Board of India.", entities=("body:sebi",),
         terms=("sebi", "circular", "consultation paper", "f&o rules", "regulation")),
    dict(code="us-yields", name="US yields", family="global-rates", cadence="continuous",
         what="US Treasury yields, the world's benchmark borrowing cost.", entities=("fac:us10y", "fac:us2y"),
         terms=("treasury yields", "10-year yield", "bond yields", "bond selloff")),
    dict(code="broad-dollar", name="Broad dollar", family="fx-flows", cadence="continuous",
         what="The US dollar against a basket of currencies.", entities=("fac:dxy", "cur:USD"),
         terms=("dollar index", "dxy", "greenback", "dollar strength")),
    dict(code="gas-lng", name="Gas and LNG", family="energy", cadence="continuous",
         what="Natural gas and liquefied natural gas prices and supply, which reach city gas, fertiliser and power.",
         entities=("cmd:natgas", "cmd:lng"), terms=("lng", "natural gas", "henry hub", "jkm", "spot lng")),
    dict(code="gold", name="Gold", family="metals", cadence="continuous",
         what="The gold price in dollars and rupees, and India's gold imports.", entities=("cmd:gold",),
         terms=("gold", "bullion", "gold imports", "gold prices")),
    dict(code="palm-oil", name="Palm oil and edible oils", family="agri", cadence="continuous",
         what="Palm, soy and sunflower oil prices and the export rules of Indonesia and Malaysia.",
         entities=("cmd:palm-oil", "cmd:soyoil", "cmd:sunoil", "cty:ID", "cty:MY"), terms=("palm oil", "edible oil", "soyoil", "import duty")),
    dict(code="base-metals", name="Base metals", family="metals", cadence="continuous",
         what="Copper, aluminium, zinc, nickel and lead prices on the LME and MCX.",
         entities=("cmd:copper", "cmd:aluminium", "cmd:zinc", "cmd:nickel", "cmd:lead", "body:lme"), terms=("lme", "copper", "aluminium", "zinc")),
    dict(code="china-steel", name="China steel and trade defence", family="trade", cadence="continuous",
         what="China's steel output and exports, iron ore, and the duties India and others put on cheap imports.",
         entities=("cmd:steel", "cmd:iron-ore", "cty:CN"), terms=("steel exports", "safeguard duty", "anti-dumping", "iron ore", "steel imports")),
    dict(code="china-api", name="China API supply", family="trade", cadence="unscheduled",
         what="Supply and prices of active pharmaceutical ingredients and intermediates from China.", entities=("cty:CN",),
         terms=("api", "active pharmaceutical ingredient", "key starting materials", "pli", "drug intermediates")),
    dict(code="us-tariffs", name="US tariffs", family="trade", cadence="unscheduled",
         what="Tariffs and trade measures announced by the United States.", entities=("cty:US", "body:ustr", "per:donald-trump"),
         terms=("tariff", "tariffs", "duties", "reciprocal tariff", "section 301", "section 232", "trade deal")),
    dict(code="eu-cbam", name="EU CBAM", family="trade", cadence="scheduled phases",
         what="The European Union's carbon border charge on steel, aluminium, cement, fertiliser and power imports.", entities=("cty:EU",),
         terms=("cbam", "carbon border", "carbon tax", "emissions")),
    dict(code="shipping-chokepoints", name="Red Sea and Hormuz shipping", family="shipping", cadence="unscheduled",
         what="Attacks or closures on the Red Sea, the Suez Canal and the Strait of Hormuz, which raise freight, insurance and oil costs.",
         entities=("fac:wci", "fac:bdi", "cty:YE", "cty:IR", "cty:EG"), terms=("red sea", "hormuz", "suez", "houthi", "freight rates", "shipping")),
    dict(code="usfda", name="USFDA actions", family="regulation", cadence="unscheduled",
         what="US Food and Drug Administration inspections, warning letters, import alerts and approvals for Indian drug makers' plants.",
         entities=("body:usfda",), terms=("usfda", "warning letter", "import alert", "form 483", "observations", "anda approval")),
    dict(code="it-peers", name="Global IT peer guidance", family="sector-global", cadence="quarterly",
         what="What Accenture, Cognizant and other global IT service companies say about client spending.",
         entities=("xco:accenture", "xco:cognizant", "xco:ibm"), terms=("guidance", "deal wins", "client spending", "discretionary spending")),
    dict(code="ai-capex", name="AI capex and disruption", family="sector-global", cadence="continuous",
         what="Spending on AI chips and data centres, and how AI changes demand for IT services.",
         entities=("xco:nvidia", "xco:microsoft", "xco:alphabet", "xco:amazon", "xco:meta", "xco:openai"),
         terms=("artificial intelligence", "ai", "data centre", "data center", "gpu", "generative ai")),
    dict(code="opec", name="OPEC+", family="energy", cadence="scheduled meetings",
         what="Output decisions by OPEC and its allies.", entities=("body:opec", "cty:SA", "cty:RU"),
         terms=("opec", "opec+", "output cut", "production cut", "quota")),
)

# ------------------------------------------------------------------------------------------------ the event types (40 to 80)
# A crosswalk: `cameo` holds CAMEO event codes (root or sub-code, as strings) and `acled` ACLED event / sub-event types where the type has one;
# corporate, macro and market types have none. `drivers` are the drivers the type usually touches; `priority` marks the types Part 15's
# importance gate lets through on their own.
EVENT_TYPES = (
    # monetary policy
    dict(code="cb-rate-decision", name="Central bank rate decision", family="monetary", cameo=(), acled=(), drivers=("rbi-policy", "us-fed"), priority=True),
    dict(code="cb-guidance", name="Central bank guidance, minutes or speech", family="monetary", cameo=("010",), acled=(), drivers=("rbi-policy", "us-fed"), priority=False),
    dict(code="cb-liquidity", name="Liquidity or balance-sheet step", family="monetary", cameo=(), acled=(), drivers=("rbi-policy", "us-fed"), priority=False),
    dict(code="fx-intervention", name="Currency intervention or capital controls", family="monetary", cameo=(), acled=(), drivers=("rupee", "broad-dollar"), priority=True),
    # macro data
    dict(code="inflation-data", name="Inflation release (CPI, WPI, PCE)", family="macro-data", cameo=(), acled=(), drivers=("india-cpi", "us-fed"), priority=True),
    dict(code="growth-data", name="GDP or output release", family="macro-data", cameo=(), acled=(), drivers=("india-gdp",), priority=True),
    dict(code="jobs-data", name="Jobs and wage data", family="macro-data", cameo=(), acled=(), drivers=("us-fed", "us-yields"), priority=False),
    dict(code="pmi-data", name="PMI or business survey", family="macro-data", cameo=(), acled=(), drivers=("india-gdp",), priority=False),
    dict(code="trade-data", name="Trade balance or current account release", family="macro-data", cameo=(), acled=(), drivers=("rupee",), priority=False),
    dict(code="flows-data", name="Portfolio flows or reserves release", family="macro-data", cameo=(), acled=(), drivers=("fpi-flows", "rupee"), priority=False),
    # fiscal and government
    dict(code="budget", name="Budget or fiscal statement", family="fiscal", cameo=(), acled=(), drivers=("union-budget",), priority=True),
    dict(code="tax-change", name="Tax or duty change", family="fiscal", cameo=(), acled=(), drivers=("union-budget",), priority=False),
    dict(code="govt-borrowing", name="Government borrowing or debt issue", family="fiscal", cameo=(), acled=(), drivers=("us-yields", "union-budget"), priority=False),
    dict(code="sovereign-rating", name="Sovereign rating action", family="fiscal", cameo=(), acled=(), drivers=("fpi-flows", "rupee"), priority=True),
    dict(code="debt-crisis", name="Sovereign default or debt crisis", family="fiscal", cameo=(), acled=(), drivers=("geopolitical-shock", "broad-dollar"), priority=True),
    dict(code="election", name="Election or change of government", family="politics", cameo=(), acled=("Strategic developments",), drivers=("geopolitical-shock",), priority=True),
    dict(code="policy-announcement", name="Government policy announcement", family="politics", cameo=("01", "03"), acled=(), drivers=(), priority=False),
    # trade
    dict(code="tariff", name="Tariff or import duty imposed", family="trade", cameo=("163",), acled=(), drivers=("us-tariffs", "china-steel"), priority=True),
    dict(code="tariff-relief", name="Tariff cut, exemption or truce", family="trade", cameo=("085",), acled=(), drivers=("us-tariffs",), priority=True),
    dict(code="trade-remedy", name="Anti-dumping, countervailing or safeguard duty", family="trade", cameo=("163",), acled=(), drivers=("china-steel",), priority=False),
    dict(code="export-curb", name="Export ban or curb", family="trade", cameo=("163",), acled=(), drivers=("palm-oil", "china-api", "china-steel"), priority=True),
    dict(code="trade-deal", name="Trade agreement or talks", family="trade", cameo=("046", "057", "061"), acled=(), drivers=("us-tariffs",), priority=False),
    dict(code="carbon-border", name="Carbon border or green trade rule", family="trade", cameo=(), acled=(), drivers=("eu-cbam",), priority=False),
    dict(code="tech-export-control", name="Technology export control", family="trade", cameo=("163",), acled=(), drivers=("ai-capex",), priority=False),
    # sanctions and diplomacy
    dict(code="sanctions", name="Sanctions imposed or tightened", family="geopolitics", cameo=("163", "1312"), acled=(), drivers=("geopolitical-shock", "crude-oil"), priority=True),
    dict(code="sanctions-eased", name="Sanctions eased or lifted", family="geopolitics", cameo=("085",), acled=(), drivers=("crude-oil",), priority=True),
    dict(code="diplomatic-meeting", name="Summit or diplomatic meeting", family="diplomacy", cameo=("036", "042", "043", "046"), acled=(), drivers=(), priority=False),
    dict(code="agreement", name="Agreement signed", family="diplomacy", cameo=("057",), acled=("Agreement",), drivers=(), priority=False),
    dict(code="diplomatic-break", name="Diplomatic break or expulsion", family="diplomacy", cameo=("161", "166"), acled=(), drivers=("geopolitical-shock",), priority=False),
    dict(code="threat", name="Threat of force or sanctions", family="diplomacy", cameo=("13", "138", "1312"), acled=(), drivers=("geopolitical-shock",), priority=False),
    # conflict and unrest (CAMEO 18-20, ACLED's violent types)
    dict(code="armed-conflict", name="Armed clash or offensive", family="conflict", cameo=("19", "190", "193", "194"), acled=("Battles", "Armed clash"), drivers=("geopolitical-shock", "crude-oil"), priority=True),
    dict(code="air-missile-strike", name="Air, drone or missile strike", family="conflict", cameo=("195",), acled=("Explosions/Remote violence", "Air/drone strike", "Shelling/artillery/missile attack"), drivers=("geopolitical-shock", "crude-oil"), priority=True),
    dict(code="terror-attack", name="Bombing or terror attack", family="conflict", cameo=("183", "18"), acled=("Explosions/Remote violence", "Remote explosive/landmine/IED", "Suicide bomb"), drivers=("geopolitical-shock",), priority=True),
    dict(code="ceasefire", name="Ceasefire or peace deal", family="conflict", cameo=("08", "057"), acled=("Agreement",), drivers=("geopolitical-shock", "crude-oil"), priority=True),
    dict(code="ceasefire-violation", name="Ceasefire violation", family="conflict", cameo=("196",), acled=("Armed clash",), drivers=("geopolitical-shock",), priority=False),
    dict(code="military-posture", name="Troop build-up or military alert", family="conflict", cameo=("15", "152", "154"), acled=("Strategic developments",), drivers=("geopolitical-shock",), priority=False),
    dict(code="shipping-attack", name="Attack on shipping or a chokepoint", family="conflict", cameo=("19", "195"), acled=("Explosions/Remote violence",), drivers=("shipping-chokepoints", "crude-oil"), priority=True),
    dict(code="violence-civilians", name="Violence against civilians", family="conflict", cameo=("18", "20"), acled=("Violence against civilians", "Attack"), drivers=("geopolitical-shock",), priority=False),
    dict(code="protest", name="Protest or strike", family="unrest", cameo=("14", "141", "143"), acled=("Protests", "Peaceful protest", "Protest with intervention"), drivers=(), priority=False),
    dict(code="riot", name="Riot or violent unrest", family="unrest", cameo=("145",), acled=("Riots", "Violent demonstration", "Mob violence"), drivers=("geopolitical-shock",), priority=False),
    dict(code="arrests-crackdown", name="Arrests or crackdown", family="unrest", cameo=("173", "175"), acled=("Strategic developments", "Arrests"), drivers=(), priority=False),
    dict(code="coup", name="Coup or seizure of power", family="politics", cameo=("20",), acled=("Strategic developments", "Non-state actor overtakes territory"), drivers=("geopolitical-shock",), priority=True),
    # energy and commodities
    dict(code="opec-decision", name="OPEC+ output decision", family="energy", cameo=(), acled=(), drivers=("opec", "crude-oil"), priority=True),
    dict(code="supply-disruption", name="Supply outage (field, refinery, mine, pipeline)", family="energy", cameo=(), acled=("Looting/property destruction",), drivers=("crude-oil", "gas-lng", "base-metals"), priority=True),
    dict(code="inventory-data", name="Inventory or stocks report", family="energy", cameo=(), acled=(), drivers=("crude-oil",), priority=False),
    dict(code="fuel-price-change", name="Fuel price or subsidy change", family="energy", cameo=(), acled=(), drivers=("crude-oil",), priority=False),
    dict(code="weather-crop", name="Monsoon, weather or crop report", family="agri", cameo=(), acled=(), drivers=("monsoon", "palm-oil"), priority=False),
    dict(code="natural-disaster", name="Natural disaster", family="disaster", cameo=(), acled=(), drivers=("geopolitical-shock",), priority=True),
    dict(code="health-emergency", name="Health emergency or outbreak", family="disaster", cameo=(), acled=(), drivers=(), priority=True),
    dict(code="cyberattack", name="Cyberattack or major outage", family="technology", cameo=(), acled=(), drivers=(), priority=False),
    # regulation
    dict(code="regulator-rule", name="Regulator's new rule or circular", family="regulation", cameo=(), acled=(), drivers=("sebi-rules",), priority=False),
    dict(code="regulator-action", name="Regulator's action against a company", family="regulation", cameo=("172",), acled=(), drivers=("sebi-rules", "usfda"), priority=True),
    dict(code="drug-regulator", name="Drug regulator inspection, letter or approval", family="regulation", cameo=(), acled=(), drivers=("usfda",), priority=True),
    dict(code="competition-ruling", name="Competition or court ruling", family="regulation", cameo=(), acled=(), drivers=(), priority=False),
    # corporate
    dict(code="earnings", name="Quarterly results", family="corporate", cameo=(), acled=(), drivers=("earnings-season",), priority=False),
    dict(code="guidance-change", name="Outlook or guidance change", family="corporate", cameo=(), acled=(), drivers=("earnings-season", "it-peers"), priority=False),
    dict(code="merger-acquisition", name="Merger, acquisition or stake purchase", family="corporate", cameo=(), acled=(), drivers=(), priority=True),
    dict(code="demerger", name="Demerger or spin-off", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="stake-sale", name="Stake sale, block deal or offer for sale", family="corporate", cameo=(), acled=(), drivers=("fpi-flows",), priority=False),
    dict(code="ipo-listing", name="IPO or listing", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="capital-return", name="Dividend or buyback", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="order-win", name="Order or contract win", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="capex-plant", name="Capacity, plant or investment plan", family="corporate", cameo=(), acled=(), drivers=("ai-capex",), priority=False),
    dict(code="management-change", name="Management or board change", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="credit-rating", name="Company credit rating action", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="default-insolvency", name="Default or insolvency", family="corporate", cameo=(), acled=(), drivers=(), priority=True),
    dict(code="fraud-governance", name="Fraud, probe or governance issue", family="corporate", cameo=("09",), acled=(), drivers=(), priority=True),
    dict(code="plant-incident", name="Plant fire, accident or shutdown", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="labour-action", name="Strike or layoffs at a company", family="corporate", cameo=("143",), acled=("Protests",), drivers=(), priority=False),
    dict(code="product-launch-recall", name="Product launch or recall", family="corporate", cameo=(), acled=(), drivers=(), priority=False),
    dict(code="lawsuit", name="Lawsuit or court case", family="corporate", cameo=("11",), acled=(), drivers=(), priority=False),
    dict(code="index-change", name="Index inclusion or exclusion", family="markets", cameo=(), acled=(), drivers=("fpi-flows",), priority=False),
    # markets
    dict(code="market-move", name="Large market move", family="markets", cameo=(), acled=(), drivers=("fpi-flows",), priority=False),
    dict(code="bank-stress", name="Bank failure or banking stress", family="markets", cameo=(), acled=(), drivers=("us-fed", "fpi-flows"), priority=True),
)

ACLED_TYPES = frozenset((
    "Battles", "Explosions/Remote violence", "Violence against civilians", "Protests", "Riots", "Strategic developments",
    "Armed clash", "Government regains territory", "Non-state actor overtakes territory", "Chemical weapon", "Air/drone strike", "Suicide bomb",
    "Shelling/artillery/missile attack", "Remote explosive/landmine/IED", "Grenade", "Sexual violence", "Attack", "Abduction/forced disappearance",
    "Peaceful protest", "Protest with intervention", "Excessive force against protesters", "Violent demonstration", "Mob violence", "Agreement",
    "Arrests", "Change to group/activity", "Disrupted weapons use", "Headquarters or base established", "Looting/property destruction",
    "Non-violent transfer of territory", "Other",
))


_AMERICAS = ("latin america", "south america", "north america", "central america", "latin american", "south american", "americas")


def _c(iso2, name, aliases=(), iso3=None, region=None, wiki=None, ask=None, drivers=()):
    return dict(id=f"cty:{iso2}", kind="country", name=name, codes={k: v for k, v in (("iso2", iso2), ("iso3", iso3), ("ask", ask)) if v},
                country=iso2, wiki=wiki or name, drivers=drivers, aliases=(name,) + tuple(aliases), region=region)


# ------------------------------------------------------------------------------------------------ countries and regions
# "ask" is FinLit AI's geography code (ask/qbank.py _CTY_CODE): the same places, so a question and a story about them meet on one id.
COUNTRIES = (
    _c("IN", "India", ({"t": "Indian", "conf": 0.8}, {"t": "New Delhi", "conf": 0.8}, {"t": "भारत", "lang": "hi"}), "IND", "South Asia", ask="CTY-IN"),
    _c("US", "United States", ("US", "U.S.", "USA", "U.S.A.", "United States of America", {"t": "America", "conf": 0.9, "avoid": _AMERICAS}, {"t": "American", "conf": 0.8, "avoid": _AMERICAS},
                               {"t": "Washington", "conf": 0.7, "avoid": ("Washington Post", "state of Washington")}, {"t": "अमेरिका", "lang": "hi"}), "USA", "North America", ask="CTY-US"),
    _c("CN", "China", ({"t": "Chinese", "conf": 0.8}, {"t": "Beijing", "conf": 0.8}, "PRC", "People's Republic of China", {"t": "चीन", "lang": "hi"}), "CHN", "East Asia", ask="CTY-CN"),
    _c("JP", "Japan", ({"t": "Japanese", "conf": 0.8}, {"t": "Tokyo", "conf": 0.8}, {"t": "जापान", "lang": "hi"}), "JPN", "East Asia", ask="CTY-JP"),
    _c("KR", "South Korea", ("Korea", {"t": "South Korean", "conf": 0.8}, {"t": "Seoul", "conf": 0.8}, "Republic of Korea"), "KOR", "East Asia", ask="CTY-KR"),
    _c("KP", "North Korea", ({"t": "Pyongyang", "conf": 0.8}, {"t": "North Korean", "conf": 0.8}), "PRK", "East Asia"),
    _c("TW", "Taiwan", ({"t": "Taiwanese", "conf": 0.8}, {"t": "Taipei", "conf": 0.8}), "TWN", "East Asia", ask="CTY-TW"),
    _c("HK", "Hong Kong", (), "HKG", "East Asia"),
    _c("DE", "Germany", ({"t": "German", "conf": 0.8}, {"t": "Berlin", "conf": 0.7}), "DEU", "Europe"),
    _c("FR", "France", ({"t": "French", "conf": 0.8}, {"t": "Paris", "conf": 0.6, "avoid": ("Paris Agreement",)}), "FRA", "Europe"),
    _c("GB", "United Kingdom", ("UK", "U.K.", "Britain", "Great Britain", {"t": "British", "conf": 0.8}, {"t": "London", "conf": 0.6, "avoid": ("London Metal Exchange", "London Stock Exchange")}), "GBR", "Europe", wiki="United Kingdom"),
    _c("IT", "Italy", ({"t": "Italian", "conf": 0.8}, {"t": "Rome", "conf": 0.6}), "ITA", "Europe"),
    _c("ES", "Spain", ({"t": "Spanish", "conf": 0.8}, {"t": "Madrid", "conf": 0.6}), "ESP", "Europe"),
    _c("NL", "Netherlands", ({"t": "Dutch", "conf": 0.8}, "Holland"), "NLD", "Europe"),
    _c("CH", "Switzerland", ({"t": "Swiss", "conf": 0.8},), "CHE", "Europe"),
    _c("SE", "Sweden", ({"t": "Swedish", "conf": 0.8},), "SWE", "Europe"),
    _c("NO", "Norway", ({"t": "Norwegian", "conf": 0.8},), "NOR", "Europe"),
    _c("PL", "Poland", ({"t": "Polish", "conf": 0.8, "case": True},), "POL", "Europe"),
    _c("BE", "Belgium", ({"t": "Belgian", "conf": 0.8},), "BEL", "Europe"),
    _c("IE", "Ireland", ({"t": "Irish", "conf": 0.8},), "IRL", "Europe"),
    _c("GR", "Greece", ({"t": "Greek", "conf": 0.8},), "GRC", "Europe"),
    _c("RU", "Russia", ({"t": "Russian", "conf": 0.8}, {"t": "Moscow", "conf": 0.8}, {"t": "Kremlin", "conf": 0.8}, "Russian Federation", {"t": "रूस", "lang": "hi"}), "RUS", "Europe"),
    _c("UA", "Ukraine", ({"t": "Ukrainian", "conf": 0.8}, {"t": "Kyiv", "conf": 0.8}, {"t": "Kiev", "conf": 0.8}), "UKR", "Europe"),
    _c("TR", "Turkey", ("Turkiye", "Türkiye", {"t": "Turkish", "conf": 0.8}, {"t": "Ankara", "conf": 0.8}), "TUR", "Middle East"),
    _c("SA", "Saudi Arabia", ({"t": "Saudi", "conf": 0.9}, {"t": "Riyadh", "conf": 0.8}, "KSA"), "SAU", "Middle East"),
    _c("AE", "United Arab Emirates", ("UAE", "U.A.E.", "Emirates", {"t": "Emirati", "conf": 0.8}, {"t": "Dubai", "conf": 0.7}, {"t": "Abu Dhabi", "conf": 0.7}), "ARE", "Middle East"),
    _c("QA", "Qatar", ({"t": "Qatari", "conf": 0.8}, {"t": "Doha", "conf": 0.7}), "QAT", "Middle East"),
    _c("KW", "Kuwait", ({"t": "Kuwaiti", "conf": 0.8},), "KWT", "Middle East"),
    _c("OM", "Oman", ({"t": "Omani", "conf": 0.8},), "OMN", "Middle East"),
    _c("IR", "Iran", ({"t": "Iranian", "conf": 0.8}, {"t": "Tehran", "conf": 0.8}), "IRN", "Middle East"),
    _c("IQ", "Iraq", ({"t": "Iraqi", "conf": 0.8}, {"t": "Baghdad", "conf": 0.8}), "IRQ", "Middle East"),
    _c("IL", "Israel", ({"t": "Israeli", "conf": 0.8}, {"t": "Tel Aviv", "conf": 0.7}), "ISR", "Middle East"),
    _c("YE", "Yemen", ({"t": "Yemeni", "conf": 0.8},), "YEM", "Middle East"),
    _c("EG", "Egypt", ({"t": "Egyptian", "conf": 0.8}, {"t": "Cairo", "conf": 0.7}), "EGY", "Middle East"),
    _c("PK", "Pakistan", ({"t": "Pakistani", "conf": 0.8}, {"t": "Islamabad", "conf": 0.8}, {"t": "पाकिस्तान", "lang": "hi"}), "PAK", "South Asia"),
    _c("BD", "Bangladesh", ({"t": "Bangladeshi", "conf": 0.8}, {"t": "Dhaka", "conf": 0.8}), "BGD", "South Asia"),
    _c("LK", "Sri Lanka", ({"t": "Sri Lankan", "conf": 0.8}, {"t": "Colombo", "conf": 0.7}), "LKA", "South Asia"),
    _c("NP", "Nepal", ({"t": "Nepali", "conf": 0.8}, {"t": "Kathmandu", "conf": 0.7}), "NPL", "South Asia"),
    _c("BT", "Bhutan", (), "BTN", "South Asia"),
    _c("MV", "Maldives", (), "MDV", "South Asia"),
    _c("AF", "Afghanistan", ({"t": "Afghan", "conf": 0.8}, {"t": "Kabul", "conf": 0.7}), "AFG", "South Asia"),
    _c("MM", "Myanmar", ("Burma",), "MMR", "Southeast Asia"),
    _c("SG", "Singapore", ({"t": "Singaporean", "conf": 0.8},), "SGP", "Southeast Asia"),
    _c("MY", "Malaysia", ({"t": "Malaysian", "conf": 0.8}, {"t": "Kuala Lumpur", "conf": 0.7}), "MYS", "Southeast Asia"),
    _c("ID", "Indonesia", ({"t": "Indonesian", "conf": 0.8}, {"t": "Jakarta", "conf": 0.7}), "IDN", "Southeast Asia"),
    _c("TH", "Thailand", ({"t": "Thai", "conf": 0.8, "case": True}, {"t": "Bangkok", "conf": 0.7}), "THA", "Southeast Asia"),
    _c("VN", "Vietnam", ("Viet Nam", {"t": "Vietnamese", "conf": 0.8}, {"t": "Hanoi", "conf": 0.7}), "VNM", "Southeast Asia"),
    _c("PH", "Philippines", ({"t": "Philippine", "conf": 0.8}, {"t": "Manila", "conf": 0.7}), "PHL", "Southeast Asia"),
    _c("AU", "Australia", ({"t": "Australian", "conf": 0.8}, {"t": "Canberra", "conf": 0.7}), "AUS", "Oceania"),
    _c("NZ", "New Zealand", (), "NZL", "Oceania"),
    _c("CA", "Canada", ({"t": "Canadian", "conf": 0.8}, {"t": "Ottawa", "conf": 0.7}), "CAN", "North America"),
    _c("MX", "Mexico", ({"t": "Mexican", "conf": 0.8},), "MEX", "Latin America"),
    _c("BR", "Brazil", ({"t": "Brazilian", "conf": 0.8}, {"t": "Brasilia", "conf": 0.7}), "BRA", "Latin America"),
    _c("AR", "Argentina", ({"t": "Argentine", "conf": 0.8}, {"t": "Argentinian", "conf": 0.8}), "ARG", "Latin America"),
    _c("CL", "Chile", ({"t": "Chilean", "conf": 0.8},), "CHL", "Latin America"),
    _c("PE", "Peru", ({"t": "Peruvian", "conf": 0.8},), "PER", "Latin America"),
    _c("VE", "Venezuela", ({"t": "Venezuelan", "conf": 0.8},), "VEN", "Latin America"),
    _c("ZA", "South Africa", ({"t": "South African", "conf": 0.8},), "ZAF", "Africa"),
    _c("NG", "Nigeria", ({"t": "Nigerian", "conf": 0.8},), "NGA", "Africa"),
    _c("KE", "Kenya", ({"t": "Kenyan", "conf": 0.8},), "KEN", "Africa"),
    _c("ET", "Ethiopia", ({"t": "Ethiopian", "conf": 0.8},), "ETH", "Africa"),
    _c("DZ", "Algeria", ({"t": "Algerian", "conf": 0.8},), "DZA", "Africa"),
    _c("LY", "Libya", ({"t": "Libyan", "conf": 0.8},), "LBY", "Africa"),
    _c("SD", "Sudan", ({"t": "Sudanese", "conf": 0.8},), "SDN", "Africa"),
    _c("KZ", "Kazakhstan", (), "KAZ", "Central Asia"),
    # regions FinLit AI uses as places (not countries): the euro area / EU, and emerging markets as a group
    dict(id="cty:EU", kind="country", name="European Union", codes={"iso2": "EU", "ask": "CTY-EU", "group": "region"}, country="EU", wiki="European Union",
         drivers=("eu-cbam",), region="Europe",
         aliases=("European Union", "EU", "E.U.", "euro area", "euro zone", "eurozone", "Europe", {"t": "European", "conf": 0.7}, {"t": "Brussels", "conf": 0.7})),
    dict(id="cty:EM", kind="country", name="Emerging markets", codes={"iso2": "EM", "ask": "CTY-EM", "group": "region"}, country=None, wiki="Emerging market",
         drivers=("fpi-flows",), region="Global", aliases=("emerging markets", "emerging economies", "emerging-market")),
)

# ------------------------------------------------------------------------------------------------ currencies
def _cur(code, name, aliases=(), country=None, wiki=None):
    return dict(id=f"cur:{code}", kind="currency", name=name, codes={"iso4217": code}, country=country, wiki=wiki or name, drivers=(), aliases=(name, code) + tuple(aliases))


CURRENCIES = (
    _cur("INR", "Indian rupee", ("rupee", "rupees", "Re", "₹", {"t": "रुपया", "lang": "hi"}, {"t": "रुपये", "lang": "hi"}), "IN"),
    _cur("USD", "United States dollar", ("US dollar", "U.S. dollar", "dollar", "dollars", "greenback", "US$", {"t": "डॉलर", "lang": "hi"}), "US"),
    _cur("EUR", "Euro", ("euro", "€"), "EU"),
    _cur("JPY", "Japanese yen", ("yen",), "JP"),
    _cur("CNY", "Renminbi", ("yuan", "Chinese yuan", "renminbi", "RMB", "CNH", "offshore yuan"), "CN"),
    _cur("GBP", "Pound sterling", ("British pound", "sterling", "pound sterling"), "GB"),
    _cur("CHF", "Swiss franc", ("Swiss franc",), "CH"),
    _cur("AUD", "Australian dollar", ("Aussie dollar",), "AU"),
    _cur("CAD", "Canadian dollar", ("loonie",), "CA"),
    _cur("SGD", "Singapore dollar", (), "SG"),
    _cur("HKD", "Hong Kong dollar", (), "HK"),
    _cur("KRW", "South Korean won", ("Korean won",), "KR"),
    _cur("TWD", "New Taiwan dollar", ("Taiwan dollar",), "TW"),
    _cur("AED", "United Arab Emirates dirham", ("UAE dirham", "dirham"), "AE"),
    _cur("SAR", "Saudi riyal", ("riyal",), "SA"),
    _cur("RUB", "Russian ruble", ("rouble", "ruble"), "RU"),
    _cur("IDR", "Indonesian rupiah", ("rupiah",), "ID"),
    _cur("MYR", "Malaysian ringgit", ("ringgit",), "MY"),
    _cur("BRL", "Brazilian real", ({"t": "real", "ctx": ("brazil", "brazil's", "brazilian"), "avoid": ("real estate", "real time", "real-time", "real gdp", "real wages", "real terms")},), "BR"),
    _cur("TRY", "Turkish lira", ("lira",), "TR"),
    _cur("ZAR", "South African rand", ("rand",), "ZA"),
    _cur("MXN", "Mexican peso", (), "MX"),
    _cur("BDT", "Bangladeshi taka", ("taka",), "BD"),
    _cur("PKR", "Pakistani rupee", (), "PK"),
    dict(id="cur:BTC", kind="currency", name="Bitcoin", codes={"ticker": "BTC"}, country=None, wiki="Bitcoin", drivers=(), aliases=("Bitcoin", "bitcoin", "BTC")),
)

# ------------------------------------------------------------------------------------------------ commodities
# MCX's cards come from commodity_specs.CARDS (cmd:<card code>); here are the extra aliases for them, and the international commodities MCX does
# not list.
MCX_ALIASES = {
    "gold": ({"t": "gold", "avoid": ("gold loan", "gold loans")}, "gold prices", "bullion", {"t": "सोना", "lang": "hi"}),
    "silver": ("silver", "silver prices", {"t": "चांदी", "lang": "hi"}),
    "platinum": ("platinum",),
    "crude": ("crude", "crude oil", "oil prices", "crude prices", {"t": "oil", "conf": 0.8, "avoid": ("edible", "palm", "cooking", "mustard", "soybean", "sunflower", "vegetable", "olive", "oil india", "essential")}, {"t": "कच्चा तेल", "lang": "hi"}),
    "natgas": ("natural gas", "gas prices", "Henry Hub", {"t": "gas", "conf": 0.7, "avoid": ("greenhouse", "tear gas", "gas leak", "petrol")}),
    "electricity": ("electricity futures", "power futures"),
    "copper": ("copper", "copper prices"),
    "aluminium": ("aluminium", "aluminum"),
    "zinc": ("zinc",),
    "lead": ({"t": "lead prices"}, {"t": "lead metal"}),
    "nickel": ("nickel",),
    "steelrebar": ("steel rebar", "rebar"),
    "cottoncandy": ("cotton", "cotton prices"),
    "kapas": ("kapas",),
    "cottonoil": ("cottonseed oil", "cotton seed oil"),
    "sunoil": ("sunflower oil",),
    "menthaoil": ("mentha oil", "mentha"),
    "cardamom": ("cardamom",),
}
MCX_WIKI = {"gold": "Gold", "silver": "Silver", "platinum": "Platinum", "crude": "Petroleum", "natgas": "Natural gas", "copper": "Copper",
            "aluminium": "Aluminium", "zinc": "Zinc", "lead": "Lead", "nickel": "Nickel", "cottoncandy": "Cotton", "cardamom": "Cardamom",
            "sunoil": "Sunflower oil", "menthaoil": "Mentha arvensis"}
MCX_DRIVERS = {"gold": ("gold",), "crude": ("crude-oil", "opec"), "natgas": ("gas-lng",), "copper": ("base-metals",), "aluminium": ("base-metals", "eu-cbam"),
               "zinc": ("base-metals",), "lead": ("base-metals",), "nickel": ("base-metals",), "steelrebar": ("china-steel",), "sunoil": ("palm-oil",)}


def _cmd(code, name, aliases=(), wiki=None, drivers=(), unit=None):
    return dict(id=f"cmd:{code}", kind="commodity", name=name, codes={"benchmark": unit} if unit else {}, country=None, wiki=wiki or name,
                drivers=drivers, aliases=(name,) + tuple(aliases))


COMMODITIES = (
    _cmd("brent", "Brent crude", ("Brent", "Brent oil", "Brent futures"), "Brent Crude", ("crude-oil", "opec"), "US$ per barrel"),
    _cmd("wti", "WTI crude", ("WTI", "West Texas Intermediate", "US crude"), "West Texas Intermediate", ("crude-oil",), "US$ per barrel"),
    _cmd("lng", "Liquefied natural gas", ("LNG", "spot LNG", "JKM"), "Liquefied natural gas", ("gas-lng",)),
    _cmd("coal", "Coal", ("thermal coal", "coal prices", "coal"), "Coal", ()),
    _cmd("coking-coal", "Coking coal", ("met coal", "metallurgical coal"), "Coking coal", ("china-steel",)),
    _cmd("iron-ore", "Iron ore", ("iron ore prices",), "Iron ore", ("china-steel",)),
    _cmd("steel", "Steel", ("steel prices", "steel imports", "steel exports", "crude steel", {"t": "steel", "conf": 0.8}), "Steel", ("china-steel", "eu-cbam")),
    _cmd("palm-oil", "Palm oil", ("crude palm oil", "CPO", "palm oil prices"), "Palm oil", ("palm-oil",)),
    _cmd("soyoil", "Soybean oil", ("soyoil", "soy oil", "soya oil"), "Soybean oil", ("palm-oil",)),
    _cmd("edible-oil", "Edible oil", ("edible oils", "cooking oil", "vegetable oil"), "Vegetable oil", ("palm-oil",)),
    _cmd("soybean", "Soybean", ("soybeans", "soyabean"), "Soybean", ()),
    _cmd("wheat", "Wheat", ("wheat prices", {"t": "गेहूं", "lang": "hi"}), "Wheat", ("monsoon",)),
    _cmd("rice", "Rice", ("basmati", "non-basmati rice", {"t": "चावल", "lang": "hi"}), "Rice", ("monsoon",)),
    _cmd("sugar", "Sugar", ("raw sugar", "white sugar", "sugar prices"), "Sugar", ("monsoon",)),
    _cmd("corn", "Corn", ("maize",), "Maize", ()),
    _cmd("coffee", "Coffee", ("arabica", "robusta"), "Coffee", ()),
    _cmd("rubber", "Natural rubber", ("rubber", "rubber prices"), "Natural rubber", ()),
    _cmd("urea", "Urea", ("urea prices", "DAP", "diammonium phosphate"), "Urea", ("gas-lng",)),
    _cmd("lithium", "Lithium", ("lithium prices",), "Lithium", ()),
    _cmd("cobalt", "Cobalt", (), "Cobalt", ()),
    _cmd("atf", "Jet fuel", ("ATF", "aviation turbine fuel", "jet fuel prices"), "Jet fuel", ("crude-oil",)),
    _cmd("diesel", "Diesel", ("gasoil", "diesel prices"), "Diesel fuel", ("crude-oil",)),
    _cmd("petrol", "Petrol", ("gasoline", "petrol prices"), "Gasoline", ("crude-oil",)),
)

# ------------------------------------------------------------------------------------------------ central banks
def _cb(slug, name, country, aliases=(), wiki=None, drivers=()):
    return dict(id=f"cb:{slug}", kind="central_bank", name=name, codes={}, country=country, wiki=wiki or name, drivers=drivers, aliases=(name,) + tuple(aliases))


CENTRAL_BANKS = (
    _cb("rbi", "Reserve Bank of India", "IN", ("RBI", "Reserve Bank", "RBI's MPC", "Monetary Policy Committee", {"t": "भारतीय रिज़र्व बैंक", "lang": "hi"}, {"t": "आरबीआई", "lang": "hi"}), drivers=("rbi-policy",)),
    _cb("fed", "Federal Reserve", "US", ("Fed", "US Fed", "U.S. Fed", "Federal Reserve Board", "US Federal Reserve", "FOMC", "Federal Open Market Committee"), drivers=("us-fed",)),
    _cb("ecb", "European Central Bank", "EU", ("ECB",), drivers=()),
    _cb("boj", "Bank of Japan", "JP", ("BoJ", "BOJ"), drivers=()),
    _cb("boe", "Bank of England", "GB", ("BoE", "BOE"), drivers=()),
    _cb("pboc", "People's Bank of China", "CN", ("PBOC", "PBoC", "China's central bank"), drivers=("china-steel",)),
    _cb("snb", "Swiss National Bank", "CH", ("SNB",)),
    _cb("rba", "Reserve Bank of Australia", "AU", ("RBA",)),
    _cb("boc", "Bank of Canada", "CA", ()),
    _cb("bok", "Bank of Korea", "KR", ()),
    _cb("sama", "Saudi Central Bank", "SA", ("SAMA", "Saudi Arabian Monetary Authority")),
    _cb("cbrt", "Central Bank of the Republic of Turkey", "TR", ("Turkish central bank", "CBRT")),
    _cb("bcb", "Central Bank of Brazil", "BR", ("Banco Central do Brasil", "Brazil's central bank")),
    _cb("mas", "Monetary Authority of Singapore", "SG", ("MAS",)),
    _cb("bnm", "Bank Negara Malaysia", "MY", ()),
    _cb("sbp", "State Bank of Pakistan", "PK", ()),
)

# ------------------------------------------------------------------------------------------------ factors (series the impact engine regresses on)
def _fac(slug, name, aliases=(), drivers=(), wiki=None, country=None):
    return dict(id=f"fac:{slug}", kind="factor", name=name, codes={}, country=country, wiki=wiki, drivers=drivers, aliases=(name,) + tuple(aliases))


FACTORS = (
    _fac("us10y", "US 10-year Treasury yield", ("US 10-year yield", "10-year Treasury yield", "10-year Treasury", "Treasury yields", "US bond yields", "US yields", "10-year US yield"), ("us-yields",), country="US"),
    _fac("us2y", "US 2-year Treasury yield", ("US 2-year yield", "2-year Treasury yield", "two-year Treasury yield"), ("us-yields", "us-fed"), country="US"),
    _fac("fedfunds", "Fed funds rate", ("federal funds rate", "fed funds"), ("us-fed",), country="US"),
    _fac("dxy", "US dollar index", ("dollar index", "DXY", "broad dollar index"), ("broad-dollar",), wiki="U.S. Dollar Index", country="US"),
    _fac("usdinr", "USD/INR", ("USDINR", "dollar-rupee", "rupee-dollar", "rupee against the dollar", "rupee vs dollar"), ("rupee",), country="IN"),
    _fac("in-repo", "RBI repo rate", ("repo rate", "policy repo rate", "RBI's repo rate"), ("rbi-policy",), country="IN"),
    _fac("in10y", "India 10-year bond yield", ("10-year G-sec", "10-year government bond yield", "benchmark bond yield", "India's 10-year yield", "G-sec yields"), ("rbi-policy",), country="IN"),
    _fac("fpi-flows", "FPI flows", ("FPI", "FPIs", "FII", "FIIs", "foreign portfolio investors", "foreign institutional investors", "FPI outflows", "FPI inflows", "foreign investors"), ("fpi-flows",), country="IN"),
    _fac("dii-flows", "DII flows", ("DII", "DIIs", "domestic institutional investors"), (), country="IN"),
    _fac("bdi", "Baltic Dry Index", ("Baltic Dry", "BDI"), ("shipping-chokepoints",), wiki="Baltic Dry Index"),
    _fac("wci", "Container freight rates", ("World Container Index", "Drewry WCI", "container rates", "freight rates", "SCFI", "Shanghai Containerized Freight Index"), ("shipping-chokepoints",)),
    _fac("in-forex-reserves", "India's forex reserves", ("forex reserves", "foreign exchange reserves", "forex kitty"), ("rupee",), country="IN"),
)

# ------------------------------------------------------------------------------------------------ indices FinLit does not read from a table
# The Indian indices come from indices.DHAN_INDEX (idx:<FinEdge code>) and the world indices from lab/global_cues.YAHOO (idx:<key>); these are the
# extra aliases for them, plus Sensex and GIFT Nifty, which neither list holds.
INDEX_EXTRA = (
    dict(id="idx:SNSXSENSEX", kind="index", name="BSE Sensex", codes={"finedge": "SNSXSENSEX"}, country="IN", wiki="BSE SENSEX", drivers=(),
         aliases=("Sensex", "BSE Sensex", "S&P BSE Sensex", "SENSEX", "BSE 30", {"t": "सेंसेक्स", "lang": "hi"})),
    dict(id="idx:GIFTNIFTY", kind="index", name="GIFT Nifty", codes={}, country="IN", wiki=None, drivers=(), aliases=("GIFT Nifty", "Gift Nifty", "SGX Nifty")),
    dict(id="idx:MSCIEM", kind="index", name="MSCI Emerging Markets", codes={}, country=None, wiki="MSCI Emerging Markets Index", drivers=("fpi-flows",),
         aliases=("MSCI EM", "MSCI Emerging Markets Index", "MSCI emerging markets")),
    dict(id="idx:MSCIINDIA", kind="index", name="MSCI India", codes={}, country="IN", wiki=None, drivers=("fpi-flows",), aliases=("MSCI India Index",)),
    dict(id="idx:STOXX600", kind="index", name="Stoxx 600", codes={}, country="EU", wiki="STOXX Europe 600", drivers=(), aliases=("STOXX 600", "Stoxx Europe 600", "pan-European Stoxx 600")),
)
INDEX_ALIASES = {
    "NIF50": ("Nifty", "Nifty 50", "NIFTY 50", "Nifty50", {"t": "निफ्टी", "lang": "hi"}),
    "NIFBAN": ("Bank Nifty", "Nifty Bank", "BANKNIFTY"),
    "NIFIT": ("Nifty IT", "Nifty IT index"),
    "INDVIX": ("India VIX",),
    "NIFNEX50": ("Nifty Next 50",),
    "NIFMID100": ("Nifty Midcap 100", "midcap index"),
    "NIFSMA100": ("Nifty Smallcap 100", "smallcap index"),
    "NIFFINSER": ("FinNifty", "Nifty Financial Services"),
    "NIFPSUBAN": ("Nifty PSU Bank", "PSU Bank index"),
    "NIFMET": ("Nifty Metal", "metal index"),
    "NIFPHA": ("Nifty Pharma", "pharma index"),
    "NIFAUT": ("Nifty Auto", "auto index"),
    "NIFFMC": ("Nifty FMCG", "FMCG index"),
    "NIFREA": ("Nifty Realty", "realty index"),
    "NIFENE": ("Nifty Energy",),
    "NIFOILGAS": ("Nifty Oil & Gas",),
    "sp500": ("S&P 500", "S&P500", "SPX", "Standard & Poor's 500"),
    "nasdaq": ("Nasdaq", "Nasdaq Composite", "NASDAQ"),
    "dow": ("Dow", "Dow Jones", "Dow Jones Industrial Average", "DJIA"),
    "russell2000": ("Russell 2000",),
    "usvix": ("VIX", "US VIX", "CBOE Volatility Index", "Wall Street's fear gauge"),
    "ftse": ("FTSE 100", "FTSE"),
    "dax": ("DAX",),
    "cac": ("CAC 40", "CAC"),
    "stoxx50": ("Euro Stoxx 50", "Euro STOXX 50"),
    "nikkei": ("Nikkei", "Nikkei 225"),
    "hangseng": ("Hang Seng", "Hang Seng Index"),
    "shanghai": ("Shanghai Composite", "SSE Composite"),
    "kospi": ("KOSPI", "Kospi"),
    "taiex": ("Taiex", "TAIEX", "Taiwan Weighted"),
    "asx200": ("ASX 200", "S&P/ASX 200"),
    "sti": ("Straits Times Index", "STI"),
    "bovespa": ("Bovespa", "Ibovespa"),
    "jakarta": ("Jakarta Composite",),
}
WORLD_INDEX_KEYS = ("sp500", "nasdaq", "dow", "russell2000", "usvix", "ftse", "dax", "cac", "stoxx50", "nikkei", "hangseng", "shanghai", "kospi",
                    "taiex", "asx200", "sti", "bovespa", "ipc", "jakarta")
WORLD_INDEX_COUNTRY = {"sp500": "US", "nasdaq": "US", "dow": "US", "russell2000": "US", "usvix": "US", "ftse": "GB", "dax": "DE", "cac": "FR",
                       "stoxx50": "EU", "nikkei": "JP", "hangseng": "HK", "shanghai": "CN", "kospi": "KR", "taiex": "TW", "asx200": "AU", "sti": "SG",
                       "bovespa": "BR", "ipc": "MX", "jakarta": "ID"}

# ------------------------------------------------------------------------------------------------ people
def _per(slug, name, role, country, aliases=(), wiki=None, drivers=()):
    return dict(id=f"per:{slug}", kind="person", name=name, codes={"role": role}, country=country, wiki=wiki or name, drivers=drivers,
                aliases=(name,) + tuple(aliases))


PEOPLE = (
    _per("jerome-powell", "Jerome Powell", "Chair of the US Federal Reserve", "US", ({"t": "Powell", "ctx": ("fed", "federal reserve", "rate", "rates", "fomc", "inflation", "chair")},), drivers=("us-fed",)),
    _per("sanjay-malhotra", "Sanjay Malhotra", "Governor of the Reserve Bank of India", "IN", ({"t": "Malhotra", "ctx": ("rbi", "governor", "repo", "mpc", "policy", "reserve bank")},), drivers=("rbi-policy",)),
    _per("nirmala-sitharaman", "Nirmala Sitharaman", "India's Finance Minister", "IN", ("Sitharaman", "FM Sitharaman"), drivers=("union-budget",)),
    _per("narendra-modi", "Narendra Modi", "Prime Minister of India", "IN", ("PM Modi", {"t": "Modi", "conf": 0.9}, {"t": "नरेंद्र मोदी", "lang": "hi"})),
    _per("donald-trump", "Donald Trump", "President of the United States", "US", ("Trump", "President Trump"), drivers=("us-tariffs",)),
    _per("xi-jinping", "Xi Jinping", "President of China", "CN", ({"t": "Xi", "case": True, "ctx": ("china", "chinese", "beijing", "president", "trump", "summit")},)),
    _per("vladimir-putin", "Vladimir Putin", "President of Russia", "RU", ("Putin",)),
    _per("christine-lagarde", "Christine Lagarde", "President of the European Central Bank", "EU", ("Lagarde",)),
    _per("kazuo-ueda", "Kazuo Ueda", "Governor of the Bank of Japan", "JP", ({"t": "Ueda", "ctx": ("boj", "bank of japan", "yen", "rates", "governor")},)),
    _per("andrew-bailey", "Andrew Bailey", "Governor of the Bank of England", "GB", ({"t": "Bailey", "ctx": ("boe", "bank of england", "governor", "rates")},), wiki="Andrew Bailey (banker)"),
    _per("scott-bessent", "Scott Bessent", "US Treasury Secretary", "US", ("Bessent",)),
    _per("piyush-goyal", "Piyush Goyal", "India's Commerce Minister", "IN", ({"t": "Goyal", "ctx": ("commerce", "trade", "minister", "exports")},), drivers=("us-tariffs",)),
    _per("tuhin-kanta-pandey", "Tuhin Kanta Pandey", "Chairman of SEBI", "IN", ({"t": "Pandey", "ctx": ("sebi",)},), drivers=("sebi-rules",)),
    _per("mukesh-ambani", "Mukesh Ambani", "Chairman of Reliance Industries", "IN", ()),
    _per("gautam-adani", "Gautam Adani", "Chairman of the Adani Group", "IN", ()),
    _per("n-chandrasekaran", "N Chandrasekaran", "Chairman of Tata Sons", "IN", ("N. Chandrasekaran", "Natarajan Chandrasekaran", "Chandrasekaran"), wiki="Natarajan Chandrasekaran"),
    _per("shaktikanta-das", "Shaktikanta Das", "Principal secretary to the Prime Minister; RBI governor 2018-2024", "IN", ({"t": "Das", "case": True, "ctx": ("rbi", "governor", "pmo")},)),
    _per("elon-musk", "Elon Musk", "Chief executive of Tesla", "US", ("Musk",)),
    _per("jensen-huang", "Jensen Huang", "Chief executive of Nvidia", "US", ()),
)

# ------------------------------------------------------------------------------------------------ bodies (international, regulators, exchanges)
def _body(slug, name, country, aliases=(), wiki=None, drivers=()):
    return dict(id=f"body:{slug}", kind="body", name=name, codes={}, country=country, wiki=wiki or name, drivers=drivers, aliases=(name,) + tuple(aliases))


BODIES = (
    _body("opec", "OPEC", None, ("OPEC+", "Organization of the Petroleum Exporting Countries", "OPEC Plus"), drivers=("opec",)),
    _body("imf", "International Monetary Fund", None, ("IMF",)),
    _body("world-bank", "World Bank", None, ()),
    _body("wto", "World Trade Organization", None, ("WTO", "World Trade Organisation"), drivers=("us-tariffs",)),
    _body("oecd", "OECD", None, ("Organisation for Economic Co-operation and Development",)),
    _body("sebi", "Securities and Exchange Board of India", "IN", ("SEBI", "Sebi", "markets regulator", "capital markets regulator", {"t": "सेबी", "lang": "hi"}), drivers=("sebi-rules",)),
    _body("usfda", "US Food and Drug Administration", "US", ("USFDA", "US FDA", "U.S. FDA", "FDA", "Food and Drug Administration"), wiki="Food and Drug Administration", drivers=("usfda",)),
    _body("usitc", "US International Trade Commission", "US", ("USITC", "International Trade Commission", {"t": "ITC", "ctx": ("us", "u.s.", "patent", "import ban", "trade commission", "washington", "anti-dumping", "section 337")}),
          wiki="United States International Trade Commission", drivers=("us-tariffs",)),
    _body("ustr", "Office of the United States Trade Representative", "US", ("USTR", "US Trade Representative"), drivers=("us-tariffs",)),
    _body("imd", "India Meteorological Department", "IN", ("IMD", "Met department"), drivers=("monsoon",)),
    _body("mospi", "Ministry of Statistics and Programme Implementation", "IN", ("MoSPI", "statistics ministry", "National Statistics Office", "NSO")),
    _body("nse", "National Stock Exchange of India", "IN", ("NSE", "National Stock Exchange")),
    _body("lme", "London Metal Exchange", "GB", ("LME",), drivers=("base-metals",)),
    _body("cme", "CME Group", "US", ("CME", "Chicago Mercantile Exchange")),
    _body("eu-commission", "European Commission", "EU", ("EU Commission",)),
    _body("g20", "G20", None, ("Group of Twenty", "G-20")),
    _body("g7", "G7", None, ("Group of Seven", "G-7")),
    _body("brics", "BRICS", None, ()),
    _body("gst-council", "GST Council", "IN", ()),
    _body("cci", "Competition Commission of India", "IN", ({"t": "CCI", "ctx": ("competition", "antitrust", "merger", "penalty", "india", "approves", "probe")},)),
    _body("irdai", "Insurance Regulatory and Development Authority of India", "IN", ("IRDAI",)),
    _body("us-treasury", "United States Department of the Treasury", "US", ("US Treasury Department", "Treasury Department")),
    _body("un", "United Nations", None, ("UN", "U.N.")),
    _body("nato", "NATO", None, ()),
    _body("moodys", "Moody's", "US", ("Moody's Ratings", "Moody's Investors Service")),
    _body("sp-global", "S&P Global Ratings", "US", ({"t": "S&P", "ctx": ("rating", "ratings", "upgrade", "downgrade", "outlook", "sovereign", "credit")}, "Standard & Poor's"), wiki="S&P Global Ratings"),
    _body("fitch", "Fitch Ratings", "US", ("Fitch",)),
    _body("nyse", "New York Stock Exchange", "US", ("NYSE",)),
    _body("houthis", "Houthis", "YE", ("Houthi", "Houthi rebels", "Ansar Allah"), drivers=("shipping-chokepoints", "geopolitical-shock")),
    _body("hamas", "Hamas", None, (), drivers=("geopolitical-shock",)),
    _body("hezbollah", "Hezbollah", None, (), drivers=("geopolitical-shock",)),
)


# ------------------------------------------------------------------------------------------------ places: chokepoints and regions a story names
def _place(slug, name, aliases=(), wiki=None, drivers=(), country=None):
    return dict(id=f"place:{slug}", kind="place", name=name, codes={}, country=country, wiki=wiki or name, drivers=drivers, aliases=(name,) + tuple(aliases))


PLACES = (
    _place("red-sea", "Red Sea", (), drivers=("shipping-chokepoints",)),
    _place("hormuz", "Strait of Hormuz", ("Hormuz", "Hormuz Strait"), drivers=("shipping-chokepoints", "crude-oil")),
    _place("suez", "Suez Canal", ("Suez",), drivers=("shipping-chokepoints",), country="EG"),
    _place("bab-el-mandeb", "Bab-el-Mandeb", ("Bab el-Mandeb", "Bab al-Mandab"), drivers=("shipping-chokepoints",)),
    _place("malacca", "Strait of Malacca", ("Malacca Strait",), drivers=("shipping-chokepoints",)),
    _place("panama-canal", "Panama Canal", (), drivers=("shipping-chokepoints",)),
    _place("black-sea", "Black Sea", (), drivers=("geopolitical-shock",)),
    _place("south-china-sea", "South China Sea", (), drivers=("geopolitical-shock",)),
    _place("taiwan-strait", "Taiwan Strait", (), drivers=("geopolitical-shock",)),
    _place("persian-gulf", "Persian Gulf", ("Arabian Gulf", "the Gulf", "Gulf of Oman"), drivers=("crude-oil",)),
    _place("gaza", "Gaza", ("Gaza Strip",), drivers=("geopolitical-shock",)),
    _place("middle-east", "Middle East", ("West Asia", "Mideast"), drivers=("geopolitical-shock", "crude-oil")),
)

# ------------------------------------------------------------------------------------------------ companies listed abroad
# `india` lists the Indian-listed companies the foreign company controls or is the parent of; a short name both share ("Siemens", "Nestle") links
# to the Indian company only when the text reads as about India (the ctx in INDIAN_SHORT_NAMES below), and to the parent otherwise.
def _xco(slug, name, country, aliases=(), india=(), wiki=None, drivers=(), ticker=None):
    return dict(id=f"xco:{slug}", kind="company", name=name, codes={k: v for k, v in (("ticker", ticker), ("india", list(india))) if v},
                country=country, wiki=wiki or name, drivers=drivers, aliases=(name,) + tuple(aliases))


_NOT_INDIA = ("india", "indian", "nse", "bse", "sensex", "nifty", "crore", "india unit", "indian arm", "indian unit", "ltd", "limited")
FOREIGN_COMPANIES = (
    _xco("siemens-ag", "Siemens AG", "DE", ({"t": "Siemens", "avoid": _NOT_INDIA},), ("SIEMENS",), "Siemens"),
    _xco("siemens-energy", "Siemens Energy AG", "DE", ({"t": "Siemens Energy", "avoid": _NOT_INDIA},), ("ENRIN",), "Siemens Energy"),
    _xco("abb", "ABB Ltd", "CH", ({"t": "ABB", "avoid": _NOT_INDIA},), ("ABB",), "ABB"),
    _xco("bosch", "Robert Bosch GmbH", "DE", ({"t": "Bosch", "avoid": _NOT_INDIA},), ("BOSCHLTD",), "Robert Bosch GmbH"),
    _xco("honeywell", "Honeywell International", "US", ({"t": "Honeywell", "avoid": _NOT_INDIA},), ("HONAUT",), "Honeywell"),
    _xco("cummins", "Cummins Inc", "US", ({"t": "Cummins", "avoid": _NOT_INDIA},), ("CUMMINSIND",), "Cummins"),
    _xco("3m", "3M Company", "US", ({"t": "3M", "avoid": _NOT_INDIA},), ("3MINDIA",), "3M"),
    _xco("whirlpool", "Whirlpool Corporation", "US", ({"t": "Whirlpool", "avoid": _NOT_INDIA},), ("WHIRLPOOL",), "Whirlpool Corporation"),
    _xco("pg", "Procter & Gamble", "US", ("P&G", "Procter and Gamble"), ("PGHH", "GILLETTE"), "Procter & Gamble"),
    _xco("colgate", "Colgate-Palmolive", "US", ({"t": "Colgate", "avoid": _NOT_INDIA},), ("COLPAL",), "Colgate-Palmolive"),
    _xco("unilever", "Unilever", "GB", ({"t": "Unilever", "avoid": ("hindustan unilever", "hul")},), ("HINDUNILVR",), "Unilever"),
    _xco("nestle", "Nestlé S.A.", "CH", ({"t": "Nestle", "avoid": _NOT_INDIA}, {"t": "Nestlé", "avoid": _NOT_INDIA}), ("NESTLEIND",), "Nestlé"),
    _xco("suzuki", "Suzuki Motor Corporation", "JP", ({"t": "Suzuki", "avoid": ("maruti",) + _NOT_INDIA}, "Suzuki Motor"), ("MARUTI",), "Suzuki"),
    _xco("hyundai", "Hyundai Motor Company", "KR", ({"t": "Hyundai", "avoid": _NOT_INDIA}, "Hyundai Motor"), ("HYUNDAI",), "Hyundai Motor Company"),
    _xco("lg-electronics", "LG Electronics", "KR", ({"t": "LG Electronics", "avoid": _NOT_INDIA}, {"t": "LG", "avoid": _NOT_INDIA}), ("LGEINDIA",), "LG Electronics"),
    _xco("pfizer", "Pfizer Inc", "US", ({"t": "Pfizer", "avoid": _NOT_INDIA},), ("PFIZER",), "Pfizer"),
    _xco("sanofi", "Sanofi", "FR", ({"t": "Sanofi", "avoid": _NOT_INDIA},), ("SANOFI",), "Sanofi"),
    _xco("novartis", "Novartis", "CH", ({"t": "Novartis", "avoid": _NOT_INDIA},), (), "Novartis"),
    _xco("gsk", "GSK plc", "GB", ("GSK", "GlaxoSmithKline"), ("GLAXO",), "GSK plc"),
    _xco("abbott", "Abbott Laboratories", "US", ({"t": "Abbott", "avoid": _NOT_INDIA},), ("ABBOTINDIA",), "Abbott Laboratories"),
    _xco("bayer", "Bayer AG", "DE", ({"t": "Bayer", "avoid": _NOT_INDIA},), ("BAYERCROP",), "Bayer"),
    _xco("linde", "Linde plc", "IE", ({"t": "Linde", "avoid": _NOT_INDIA},), ("LINDEINDIA",), "Linde plc"),
    _xco("bp", "BP plc", "GB", ("BP",), ("CASTROLIND",), "BP"),
    _xco("schaeffler", "Schaeffler AG", "DE", ({"t": "Schaeffler", "avoid": _NOT_INDIA},), ("SCHAEFFLER",), "Schaeffler Group"),
    _xco("timken", "The Timken Company", "US", ({"t": "Timken", "avoid": _NOT_INDIA},), ("TIMKEN",), "Timken Company"),
    _xco("skf", "SKF", "SE", ({"t": "SKF", "avoid": _NOT_INDIA},), ("SKFINDIA",), "SKF"),
    _xco("hitachi-energy", "Hitachi Energy", "CH", ({"t": "Hitachi Energy", "avoid": _NOT_INDIA},), ("POWERINDIA",), "Hitachi Energy"),
    _xco("oracle", "Oracle Corporation", "US", ("Oracle",), ("OFSS",), "Oracle Corporation"),
    _xco("vodafone", "Vodafone Group", "GB", ({"t": "Vodafone", "avoid": ("vodafone idea", "vi")},), ("IDEA",), "Vodafone"),
    _xco("basf", "BASF SE", "DE", ({"t": "BASF", "avoid": _NOT_INDIA},), (), "BASF"),
    _xco("goodyear", "Goodyear Tire & Rubber Company", "US", ({"t": "Goodyear", "avoid": _NOT_INDIA},), (), "Goodyear Tire and Rubber Company"),
    _xco("mazda", "Mazda Motor Corporation", "JP", ({"t": "Mazda", "avoid": _NOT_INDIA},), (), "Mazda"),
    _xco("walmart", "Walmart", "US", ("Walmart Inc",), (), "Walmart"),
    _xco("apple", "Apple Inc", "US", ({"t": "Apple", "case": True, "avoid": ("apple prices", "apple farmers", "apples", "kashmir", "himachal", "orchard", "orchards", "growers", "apple crop")}, "AAPL"), (), "Apple Inc.", ("ai-capex",)),
    _xco("microsoft", "Microsoft", "US", ("MSFT",), (), "Microsoft", ("ai-capex",)),
    _xco("nvidia", "Nvidia", "US", ("NVIDIA", "NVDA"), (), "Nvidia", ("ai-capex",)),
    _xco("alphabet", "Alphabet Inc", "US", ("Alphabet", {"t": "Google", "conf": 0.9}), (), "Alphabet Inc.", ("ai-capex",)),
    _xco("amazon", "Amazon", "US", ("Amazon.com", "AWS", "Amazon Web Services"), (), "Amazon (company)", ("ai-capex",)),
    _xco("meta", "Meta Platforms", "US", ({"t": "Meta", "case": True}, "Facebook parent Meta"), (), "Meta Platforms", ("ai-capex",)),
    _xco("tesla", "Tesla", "US", ("TSLA",), (), "Tesla, Inc."),
    _xco("tsmc", "TSMC", "TW", ("Taiwan Semiconductor Manufacturing", "Taiwan Semiconductor"), (), "TSMC", ("ai-capex",)),
    _xco("samsung", "Samsung Electronics", "KR", ("Samsung",), (), "Samsung Electronics"),
    _xco("intel", "Intel", "US", (), (), "Intel"),
    _xco("broadcom", "Broadcom", "US", ("AVGO",), (), "Broadcom", ("ai-capex",)),
    _xco("amd", "AMD", "US", ("Advanced Micro Devices", {"t": "AMD", "case": True}), (), "AMD", ("ai-capex",)),
    _xco("qualcomm", "Qualcomm", "US", ("QCOM",), (), "Qualcomm", ("ai-capex",)),
    _xco("sony", "Sony Group", "JP", ({"t": "Sony", "case": True},), (), "Sony"),
    _xco("volkswagen", "Volkswagen Group", "DE", ("Volkswagen", "VW Group", {"t": "VW", "ctx": ("cars", "carmaker", "skoda", "audi", "porsche", "recall", "@corp")}), (), "Volkswagen Group"),
    _xco("netflix", "Netflix", "US", ("NFLX",), (), "Netflix"),
    _xco("micron", "Micron Technology", "US", ("Micron",), (), "Micron Technology"),
    _xco("foxconn", "Foxconn", "TW", ("Hon Hai", "Hon Hai Precision"), (), "Foxconn"),
    _xco("openai", "OpenAI", "US", (), (), "OpenAI", ("ai-capex",)),
    _xco("accenture", "Accenture", "IE", ("ACN",), (), "Accenture", ("it-peers",)),
    _xco("cognizant", "Cognizant", "US", ("Cognizant Technology Solutions", "CTSH"), (), "Cognizant", ("it-peers",)),
    _xco("ibm", "IBM", "US", ("International Business Machines",), (), "IBM", ("it-peers",)),
    _xco("boeing", "Boeing", "US", (), (), "Boeing"),
    _xco("airbus", "Airbus", "FR", (), (), "Airbus"),
    _xco("aramco", "Saudi Aramco", "SA", ("Aramco",), (), "Saudi Aramco", ("crude-oil",)),
    _xco("exxonmobil", "ExxonMobil", "US", ("Exxon Mobil", "Exxon"), (), "ExxonMobil", ("crude-oil",)),
    _xco("chevron", "Chevron", "US", (), (), "Chevron Corporation", ("crude-oil",)),
    _xco("shell", "Shell plc", "GB", ({"t": "Shell", "case": True, "ctx": ("oil", "gas", "lng", "energy", "profit", "shares", "refinery", "fuel"), "avoid": ("artillery", "shelling", "shells")},), (), "Shell plc", ("crude-oil",)),
    _xco("totalenergies", "TotalEnergies", "FR", (), (), "TotalEnergies", ("crude-oil",)),
    _xco("glencore", "Glencore", "CH", (), (), "Glencore", ("base-metals",)),
    _xco("bhp", "BHP", "AU", ("BHP Group",), (), "BHP", ("base-metals",)),
    _xco("rio-tinto", "Rio Tinto", "GB", (), (), "Rio Tinto (corporation)", ("base-metals",)),
    _xco("vale", "Vale", "BR", ({"t": "Vale", "case": True, "ctx": ("iron ore", "mining", "miner", "nickel", "brazil")},), (), "Vale (company)", ("china-steel",)),
    _xco("arcelormittal", "ArcelorMittal", "LU", (), (), "ArcelorMittal", ("china-steel",)),
    _xco("toyota", "Toyota Motor", "JP", ("Toyota",), (), "Toyota"),
    _xco("byd", "BYD", "CN", ("BYD Auto",), (), "BYD Company"),
    _xco("goldman-sachs", "Goldman Sachs", "US", ("Goldman",), (), "Goldman Sachs"),
    _xco("jpmorgan", "JPMorgan Chase", "US", ("JPMorgan", "JP Morgan", "J.P. Morgan"), (), "JPMorgan Chase"),
    _xco("morgan-stanley", "Morgan Stanley", "US", (), (), "Morgan Stanley"),
    _xco("citigroup", "Citigroup", "US", ("Citi", "Citibank"), (), "Citigroup"),
    _xco("bank-of-america", "Bank of America", "US", ("BofA", "BofA Securities"), (), "Bank of America"),
    _xco("blackrock", "BlackRock", "US", (), (), "BlackRock"),
    _xco("hsbc", "HSBC", "GB", (), (), "HSBC"),
    _xco("berkshire", "Berkshire Hathaway", "US", (), (), "Berkshire Hathaway"),
    _xco("alibaba", "Alibaba", "CN", ("Alibaba Group",), (), "Alibaba Group"),
    _xco("huawei", "Huawei", "CN", (), (), "Huawei"),
    _xco("novo-nordisk", "Novo Nordisk", "DK", (), (), "Novo Nordisk"),
    _xco("eli-lilly", "Eli Lilly", "US", ("Lilly",), (), "Eli Lilly and Company"),
    _xco("asml", "ASML", "NL", (), (), "ASML Holding", ("ai-capex",)),
)

# ------------------------------------------------------------------------------------------------ Indian listed companies: what the name alone does not give
# The ADR map: the company's own entity carries the ADR ticker in its codes, and the ticker is an alias that needs a US-listing word around it.
_ADR_CTX = ("adr", "adrs", "nyse", "nasdaq", "us-listed", "us listed", "american depositary", "wall street", "new york", "pre-market", "premarket")
ADRS = {
    "INFY": ("INFY", "NYSE"),
    "WIPRO": ("WIT", "NYSE"),
    "HDFCBANK": ("HDB", "NYSE"),
    "ICICIBANK": ("IBN", "NYSE"),
    "DRREDDY": ("RDY", "NYSE"),
}

# PSU abbreviations and the other short names the market uses (symbol -> aliases). Uppercase short forms only match as written.
PSU_ABBREVIATIONS = {
    "HAL": ("HAL",), "BEL": ("BEL",), "BDL": ("BDL",), "BEML": ("BEML",), "BHEL": ("BHEL",), "SAIL": ("SAIL",), "ONGC": ("ONGC",),
    "IOC": ({"t": "IOC", "ctx": ("oil", "fuel", "refiner", "refinery", "refining", "petrol", "diesel", "omc", "omcs", "lpg", "@corp"), "avoid": ("olympic", "olympics", "games", "athletes")},
            "IndianOil", "Indian Oil", "IOCL"),
    "BPCL": ("BPCL", "Bharat Petroleum"), "HINDPETRO": ("HPCL", "Hindustan Petroleum"), "GAIL": ("GAIL",), "COALINDIA": ("CIL", "Coal India"),
    "NTPC": ("NTPC",), "POWERGRID": ("PowerGrid", "Power Grid", "PGCIL"), "NHPC": ("NHPC",), "SJVN": ("SJVN",), "PFC": ("PFC",), "RECLTD": ("REC",),
    "IRFC": ("IRFC",), "RVNL": ("RVNL",), "IRCTC": ("IRCTC",), "IRCON": ("IRCON", "Ircon"), "RAILTEL": ("RailTel",), "HUDCO": ("HUDCO",), "IREDA": ("IREDA",),
    "NLCINDIA": ("NLC India", "NLC"), "NATIONALUM": ("NALCO", "Nalco"), "HINDCOPPER": ("Hindustan Copper",), "NMDC": ("NMDC",), "MOIL": ("MOIL",),
    "MIDHANI": ("MIDHANI", "Midhani"), "MAZDOCK": ("Mazagon Dock", "MDL", "Mazagon Dock Shipbuilders"), "COCHINSHIP": ("Cochin Shipyard",), "GRSE": ("GRSE",),
    "CONCOR": ("CONCOR", "Concor"), "SCI": ({"t": "SCI", "ctx": ("@corp", "shipping")}, "Shipping Corporation"), "LICI": ("LIC",), "SBIN": ("SBI", "State Bank"),
    "BANKBARODA": ("Bank of Baroda", "BoB"), "PNB": ("PNB",), "CANBK": ("Canara Bank",), "UNIONBANK": ("Union Bank",), "BANKINDIA": ("BOI", "Bank of India"),
    "IOB": ({"t": "IOB", "ctx": ("@corp", "bank")},), "UCOBANK": ("UCO Bank",), "CENTRALBK": ("Central Bank of India",), "MAHABANK": ("Bank of Maharashtra",),
    "INDIANB": ({"t": "Indian Bank", "case": True, "ctx": ("@corp",)},), "GICRE": ("GIC Re",), "NIACL": ("New India Assurance",),
    "ENGINERSIN": ({"t": "Engineers India", "case": True}, "EIL"), "OIL": ({"t": "Oil India", "case": True, "avoid": ("crude oil india",)}, ),
    "ITI": ({"t": "ITI", "ctx": ("@corp", "telecom")},), "MMTC": ("MMTC",), "KIOCL": ("KIOCL",), "RITES": ("RITES",), "NBCC": ("NBCC",),
}

# Short names, brands and group names of listed companies (symbol -> aliases). A group name ("Tata", "Adani") appears under each company it can
# mean, each with the words that pick that company; with none of them in the text, the name links to nothing and is logged as ambiguous.
INDIAN_SHORT_NAMES = {
    "ITC": ({"t": "ITC", "ctx": ("cigarette", "cigarettes", "tobacco", "fmcg", "hotels", "paperboard", "agri", "aashirvaad", "sunfeast", "@india", "@corp"),
             "avoid": ("international trade commission", "us itc", "usitc", "u.s. itc", "patent", "section 337", "anti-dumping", "countervailing")},),
    "ITCHOTELS": ("ITC Hotels",),
    "LT": ({"t": "L&T", "ctx": ("order", "orders", "contract", "engineering", "construction", "infra", "infrastructure", "defence", "@corp")},
           "Larsen & Toubro", "Larsen and Toubro", "Larsen"),
    "LTF": ("L&T Finance", "L&T Finance Holdings", {"t": "L&T", "ctx": ("loan", "loans", "lender", "nbfc", "microfinance", "disbursement")}),
    "LTTS": ("L&T Technology Services", "L&T Tech", "LTTS"),
    "TITAN": ({"t": "Titan", "case": True, "ctx": ("jewellery", "jewelry", "tanishq", "watches", "watch", "eyewear", "gold", "@corp", "@india"),
               "avoid": ("submersible", "saturn", "moon", "oceangate", "titanic")},
              "Titan Company", "Tanishq"),
    "TMPV": ({"t": "Tata Motors", "ctx": ("passenger", "jlr", "jaguar", "land rover", "cars", "ev", "evs", "nexon", "punch")},
             "Tata Motors Passenger Vehicles", "TMPV", "Jaguar Land Rover", "JLR",
             {"t": "Tata", "ctx": ("carmaker", "car maker", "cars", "suv", "jlr", "jaguar", "land rover", "passenger vehicles", "ev maker")}),
    "TMCV": ({"t": "Tata Motors", "ctx": ("truck", "trucks", "commercial vehicle", "commercial vehicles", "bus", "buses", "cv")}, "TMCV",
             {"t": "Tata", "ctx": ("truck maker", "trucks", "commercial vehicles")}),
    "TATASTEEL": ({"t": "Tata", "ctx": ("steelmaker", "steel maker", "steel output", "netherlands plant", "port talbot")},),
    "TCS": ("TCS", "Tata Consultancy", "Tata Consultancy Services", {"t": "Tata", "ctx": ("it services", "software exporter", "it major", "outsourcer")}),
    "TATAPOWER": ("Tata Power", {"t": "Tata", "ctx": ("power utility", "power producer", "solar", "electricity distribution", "discom")}),
    "TATACONSUM": ("Tata Consumer", {"t": "Tata", "ctx": ("tea", "salt", "tata tea", "packaged food")}),
    "TATACHEM": ("Tata Chemicals", {"t": "Tata", "ctx": ("soda ash",)}),
    "TATACOMM": ("Tata Communications", "Tata Comm"),
    "TATAELXSI": ("Tata Elxsi",),
    "TATATECH": ("Tata Technologies", "Tata Tech"),
    "RELIANCE": ({"t": "Reliance", "ctx": ("ril", "ambani", "mukesh", "jio", "retail", "o2c", "refining", "petrochemicals", "refinery", "@corp", "@india"),
                  "avoid": ("reliance power", "reliance infra", "reliance infrastructure", "reliance capital", "anil ambani", "adag", "reliance on")},
                 "RIL", "Reliance Industries", "Jio", "Reliance Jio", "Jio Platforms", "Reliance Retail", "JioMart"),
    "RPOWER": ("Reliance Power", "RPower"),
    "RELINFRA": ("Reliance Infrastructure", "Reliance Infra"),
    "JIOFIN": ("Jio Financial", "Jio Financial Services", "JFSL"),
    "ADANIENT": ("Adani Enterprises", {"t": "Adani", "ctx": ("flagship", "airports", "airport", "coal trading", "fpo", "adani enterprises")}),
    "ADANIPORTS": ("Adani Ports", "APSEZ", {"t": "Adani", "ctx": ("port", "ports", "cargo", "haifa")}),
    "ADANIGREEN": ("Adani Green", {"t": "Adani", "ctx": ("renewable", "solar", "wind", "green energy")}),
    "ADANIPOWER": ("Adani Power", {"t": "Adani", "ctx": ("thermal power", "power plant", "bangladesh power")}),
    "ADANIENSOL": ("Adani Energy Solutions", "Adani Transmission", {"t": "Adani", "ctx": ("transmission", "smart meters", "smart meter")}),
    "ATGL": ("Adani Total Gas",),
    "AMBUJACEM": ("Ambuja", "Ambuja Cements", {"t": "Adani", "ctx": ("cement", "cement maker")}),
    "BAJFINANCE": ("Bajaj Finance", {"t": "Bajaj", "ctx": ("lender", "nbfc", "consumer loans", "aum", "loan book")}),
    "BAJAJFINSV": ("Bajaj Finserv", {"t": "Bajaj", "ctx": ("insurance", "finserv")}),
    "BAJAJ-AUTO": ("Bajaj Auto", {"t": "Bajaj", "ctx": ("motorcycle", "motorcycles", "two-wheeler", "two wheeler", "pulsar", "chetak", "ktm", "three-wheeler", "exports of bikes")}),
    "BAJAJHFL": ("Bajaj Housing Finance", "Bajaj Housing"),
    "M&M": ("M&M", "Mahindra & Mahindra", "Mahindra and Mahindra",
            {"t": "Mahindra", "ctx": ("suv", "suvs", "tractor", "tractors", "farm equipment", "auto", "thar", "scorpio", "xuv", "carmaker", "automaker")}),
    "TECHM": ("Tech Mahindra", "TechM", {"t": "Mahindra", "ctx": ("it services", "software")}),
    "M&MFIN": ("Mahindra Finance", "M&M Financial Services"),
    "KOTAKBANK": ("Kotak", "Kotak Bank", "Kotak Mahindra"),
    "HINDUNILVR": ("HUL", "Hindustan Unilever", {"t": "Unilever", "ctx": ("hul", "hindustan", "@india")}),
    "NESTLEIND": ("Nestle India", {"t": "Nestle", "ctx": ("@india",)}, {"t": "Nestlé", "ctx": ("@india",)}, "Maggi"),
    "SIEMENS": ("Siemens India", {"t": "Siemens", "ctx": ("@india",)}),
    "ENRIN": ("Siemens Energy India", {"t": "Siemens Energy", "ctx": ("@india",)}),
    "ABB": ("ABB India", {"t": "ABB", "ctx": ("@india",)}),
    "BOSCHLTD": ("Bosch India", {"t": "Bosch", "ctx": ("@india", "@corp")}),
    "HONAUT": ("Honeywell Automation", "Honeywell Automation India", {"t": "Honeywell", "ctx": ("@india",)}),
    "CUMMINSIND": ("Cummins India", {"t": "Cummins", "ctx": ("@india",)}),
    "3MINDIA": ("3M India", {"t": "3M", "ctx": ("@india",)}),
    "WHIRLPOOL": ("Whirlpool India", "Whirlpool of India", {"t": "Whirlpool", "ctx": ("@india",)}),
    "COLPAL": ("Colgate-Palmolive India", "Colgate India", {"t": "Colgate", "ctx": ("@india",)}),
    "PGHH": ("P&G Hygiene", "Procter & Gamble Hygiene", "P&G India"),
    "GILLETTE": ("Gillette India", {"t": "Gillette", "ctx": ("@india",)}),
    "PFIZER": ("Pfizer India", {"t": "Pfizer", "ctx": ("@india",)}),
    "SANOFI": ("Sanofi India", {"t": "Sanofi", "ctx": ("@india",)}),
    "ABBOTINDIA": ("Abbott India", {"t": "Abbott", "ctx": ("@india",)}),
    "BAYERCROP": ("Bayer CropScience", "Bayer Cropscience India", {"t": "Bayer", "ctx": ("@india",)}),
    "LINDEINDIA": ("Linde India", {"t": "Linde", "ctx": ("@india",)}),
    "CASTROLIND": ("Castrol India", "Castrol"),
    "SCHAEFFLER": ("Schaeffler India", {"t": "Schaeffler", "ctx": ("@india",)}),
    "TIMKEN": ("Timken India", {"t": "Timken", "ctx": ("@india",)}),
    "SKFINDIA": ("SKF India", {"t": "SKF", "ctx": ("@india",)}),
    "POWERINDIA": ("Hitachi Energy India", {"t": "Hitachi Energy", "ctx": ("@india",)}),
    "OFSS": ("Oracle Financial Services", "Oracle Financial Services Software", "OFSS"),
    "MARUTI": ("Maruti", "Maruti Suzuki", "MSIL", {"t": "Suzuki", "ctx": ("maruti",)}),
    "HYUNDAI": ("Hyundai Motor India", "Hyundai India", "HMIL", {"t": "Hyundai", "ctx": ("@india",)}),
    "LGEINDIA": ("LG Electronics India", "LG India", {"t": "LG Electronics", "ctx": ("@india",)}),
    "IDEA": ("Vodafone Idea", "Vi", {"t": "Vodafone", "ctx": ("idea", "@india")}),
    "BHARTIARTL": ("Airtel", "Bharti Airtel", {"t": "Bharti", "ctx": ("telecom", "airtel", "5g", "tariff", "subscribers")}),
    "HDFCBANK": ("HDFC Bank", {"t": "HDFC", "ctx": ("bank", "lender", "loans", "deposits", "credit card", "merger", "@corp")}),
    "ICICIBANK": ("ICICI Bank", {"t": "ICICI", "ctx": ("bank", "lender", "loans", "deposits")}),
    "AXISBANK": ("Axis Bank",),
    "INDUSINDBK": ("IndusInd", "IndusInd Bank"),
    "YESBANK": ("Yes Bank", "YES Bank"),
    "SBILIFE": ("SBI Life",),
    "SBICARD": ("SBI Card", "SBI Cards"),
    "HDFCLIFE": ("HDFC Life",),
    "HDFCAMC": ("HDFC AMC", "HDFC Mutual Fund"),
    "ICICIPRULI": ("ICICI Prudential Life", "ICICI Pru Life"),
    "ICICIGI": ("ICICI Lombard",),
    "INFY": ("Infosys", "Infy"),
    "WIPRO": ("Wipro",),
    "HCLTECH": ("HCLTech", "HCL Tech", "HCL Technologies"),
    "DRREDDY": ("Dr Reddy's", "Dr. Reddy's", "Dr Reddys", "Dr Reddy's Labs", "DRL"),
    "SUNPHARMA": ("Sun Pharma",),
    "DIVISLAB": ("Divi's", "Divis Labs", "Divi's Labs"),
    "ZYDUSLIFE": ("Zydus", "Zydus Lifesciences", "Cadila Healthcare"),
    "AUROPHARMA": ("Aurobindo", "Aurobindo Pharma"),
    "TORNTPHARM": ("Torrent Pharma",),
    "GLENMARK": ("Glenmark",),
    "ULTRACEMCO": ("UltraTech", "UltraTech Cement"),
    "SHREECEM": ("Shree Cement",),
    "ASIANPAINT": ("Asian Paints",),
    "BERGEPAINT": ("Berger Paints",),
    "DMART": ("DMart", "D-Mart", "Avenue Supermarts"),
    "TRENT": ({"t": "Trent", "case": True, "ctx": ("@corp", "zudio", "westside", "retailer", "tata")}, "Zudio", "Westside"),
    "ETERNAL": ({"t": "Eternal", "case": True, "ctx": ("@corp", "zomato", "blinkit", "quick commerce", "food delivery")}, "Zomato", "Blinkit"),
    "SWIGGY": ("Swiggy", "Instamart"),
    "PAYTM": ("Paytm", "One 97", "One97"),
    "NYKAA": ("Nykaa", "FSN E-Commerce"),
    "POLICYBZR": ("PB Fintech", "Policybazaar", "PolicyBazaar"),
    "NAUKRI": ("Info Edge", "Naukri"),
    "INDIGO": ("IndiGo", "InterGlobe", "InterGlobe Aviation"),
    "HEROMOTOCO": ("Hero MotoCorp", {"t": "Hero", "case": True, "ctx": ("motorcycle", "motorcycles", "two-wheeler", "two wheeler", "scooter", "splendor", "bikes", "motocorp")}),
    "EICHERMOT": ("Eicher", "Eicher Motors", "Royal Enfield"),
    "TVSMOTOR": ("TVS Motor", "TVS Motor Company"),
    "ASHOKLEY": ("Ashok Leyland",),
    "APOLLOHOSP": ("Apollo Hospitals", {"t": "Apollo", "case": True, "ctx": ("hospital", "hospitals", "healthcare", "pharmacy", "apollo 24/7")}),
    "APOLLOTYRE": ("Apollo Tyres", {"t": "Apollo", "case": True, "ctx": ("tyre", "tyres", "tire", "tires")}),
    "MFSL": ("Max Financial", "Max Life", "Axis Max Life"),
    "MAXHEALTH": ("Max Healthcare", {"t": "Max", "case": True, "ctx": ("hospital", "hospitals", "healthcare")}),
    "VEDL": ("Vedanta",),
    "HINDZINC": ("Hindustan Zinc", "HZL"),
    "HINDALCO": ("Hindalco",),
    "JSWSTEEL": ("JSW Steel", {"t": "JSW", "ctx": ("steel", "steelmaker")}),
    "JSWENERGY": ("JSW Energy", {"t": "JSW", "ctx": ("power", "energy", "renewable")}),
    "JINDALSTEL": ("Jindal Steel", "JSPL", "Jindal Steel & Power"),
    "GRASIM": ("Grasim",),
    "ABCAPITAL": ("Aditya Birla Capital",),
    "UNITDSPR": ("United Spirits", "Diageo India"),
    "VBL": ("Varun Beverages",),
    "GODREJCP": ("Godrej Consumer", "GCPL"),
    "GODREJPROP": ("Godrej Properties",),
    "DABUR": ("Dabur",),
    "BRITANNIA": ("Britannia",),
    "MARICO": ("Marico",),
    "DLF": ("DLF",),
    "LODHA": ("Lodha", "Macrotech Developers"),
    "INDHOTEL": ("Indian Hotels", "IHCL", "Taj Hotels"),
    "COFORGE": ("Coforge",),
    "MPHASIS": ("Mphasis",),
    "PERSISTENT": ("Persistent Systems",),
    "DIXON": ("Dixon", "Dixon Technologies"),
    "KAYNES": ("Kaynes", "Kaynes Technology"),
    "POLYCAB": ("Polycab",),
    "HAVELLS": ("Havells",),
    "VOLTAS": ("Voltas",),
    "SUZLON": ("Suzlon",),
    "WAAREEENER": ("Waaree", "Waaree Energies"),
    "BSE": ({"t": "BSE", "ctx": ("bse ltd", "bse shares", "shares of bse", "bourse operator", "exchange operator", "bse's profit", "bse q2", "bse q3", "bse q1", "bse q4", "transaction charges"),
             "avoid": ("sensex", "on bse", "on the bse", "nse and bse", "bse and nse", "nse, bse", "bse-listed", "listed on")}, "BSE Ltd"),
    "MCX": ({"t": "MCX", "ctx": ("mcx shares", "shares of mcx", "exchange operator", "multi commodity exchange", "mcx's profit", "mcx q1", "mcx q2", "mcx q3", "mcx q4")},
            "Multi Commodity Exchange"),
    "CDSL": ("CDSL", "Central Depository Services"),
    "ANGELONE": ("Angel One",),
    "NATIONALUM": ("National Aluminium", "Nalco", "NALCO"),
    "ZEEL": ("Zee Entertainment", {"t": "Zee", "case": True, "ctx": ("@corp", "media", "broadcaster", "channels", "sony")}),
    "JBCHEPHARM": ("JB Chemicals", "JB Pharma", "J B Chemicals"),
    "PRESTIGE": ("Prestige Estates", "Prestige Group"),
    "OLAELEC": ("Ola Electric",),
    "ARE&M": ("Amara Raja", "Amara Raja Energy", "Amara Raja Batteries"),
}

# Aliases a company name gives that must never be made (they read as something else): checked against every derived alias.
NEVER_ALIASES = frozenset(("india", "indian", "the india", "global", "national", "international", "united", "standard", "general", "the", "bank", "finance"))

# ------------------------------------------------------------------------------------------------ sectors: the words the market uses for NSE's sectors
# NSE code (sector IN0101 or industry IN010101) -> aliases. The official names are added by world/entities.py.
SECTOR_ALIASES = {
    "IN0801": ("IT sector", "IT stocks", "IT shares", "IT companies", "IT services", "IT majors", "Indian IT", "IT firms", "tech stocks", "software exporters", "IT pack"),
    "IN060101": ("pharma", "pharma stocks", "pharma companies", "drugmakers", "drug makers", "pharmaceutical companies", "pharma sector", "Indian drugmakers"),
    "IN050102": ("banks", "banking stocks", "bank stocks", "bank shares", "banking sector", "private banks", "PSU banks", "public sector banks", "state-run banks", "state-owned banks"),
    "IN050101": ("NBFCs", "NBFC stocks", "non-bank lenders", "shadow lenders", "microfinance lenders"),
    "IN050104": ("insurers", "insurance stocks", "insurance companies"),
    "IN0201": ("auto stocks", "auto sector", "automakers", "carmakers", "car makers", "auto companies", "two-wheeler makers", "auto ancillaries", "auto component makers"),
    "IN0401": ("FMCG", "FMCG stocks", "FMCG companies", "consumer goods makers", "consumer staples"),
    "IN0103": ("metal stocks", "metal shares", "metal companies", "steelmakers", "steel makers", "mining stocks", "metal sector"),
    "IN010203": ("cement", "cement stocks", "cement makers", "cement companies", "cement sector"),
    "IN030103": ("oil marketing companies", "OMCs", "OMC", "refiners", "oil refiners", "fuel retailers"),
    "IN0301": ("oil and gas stocks", "energy stocks", "oil and gas companies", "oil & gas sector"),
    "IN0205": ("realty stocks", "real estate", "real estate developers", "property developers", "realty sector", "housing sector"),
    "IN1101": ("power stocks", "power sector", "power companies", "power utilities", "discoms"),
    "IN1001": ("telecom", "telecom stocks", "telecom operators", "telcos", "telecom sector"),
    "IN0203": ("textile stocks", "textile exporters", "garment exporters", "apparel exporters", "textile sector"),
    "IN010102": ("fertiliser companies", "fertilizer companies", "fertiliser stocks", "agrochemical companies"),
    "IN010101": ("chemical stocks", "specialty chemicals", "chemical makers", "chemical companies"),
    "IN070201": ("defence stocks", "defence companies", "defence PSUs", "defense stocks", "defence sector"),
    "IN0702": ("capital goods", "capital goods stocks", "engineering companies", "industrials"),
    "IN0701": ("infra stocks", "infrastructure companies", "construction companies", "EPC companies"),
    "IN020601": ("hotel stocks", "hotel companies", "hospitality stocks", "airlines", "aviation sector", "travel stocks"),
    "IN020603": ("retailers", "retail stocks", "quick commerce"),
    "IN0202": ("consumer durables", "consumer durables makers", "white goods makers", "electronics manufacturers"),
    "IN090102": ("logistics companies", "shipping companies", "freight forwarders"),
    "IN050103": ("capital market stocks", "brokerages", "exchanges and depositories", "AMCs", "asset managers"),
    "IN020401": ("media stocks", "media companies", "broadcasters"),
    "IN060103": ("hospital stocks", "hospital chains"),
    "IN030101": ("city gas distributors", "CGD companies", "gas utilities"),
    "IN030104": ("coal miners",),
    "IN040103": ("cigarette makers", "tobacco companies"),
    "IN040102": ("beverage makers", "liquor makers", "brewers"),
    "IN010302": ("aluminium makers", "copper smelters", "non-ferrous metal companies"),
    "IN070203": ("electrical equipment makers", "power equipment makers", "transformer makers"),
    "IN080103": ("electronics manufacturing services", "EMS companies", "EMS stocks"),
}
