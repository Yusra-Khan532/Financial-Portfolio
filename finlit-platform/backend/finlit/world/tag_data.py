"""The story tag rules, as first written by the FinLit team (Global Desk Part 10, docs/WORLD.md, task #592, 7 Dec 2026).

Which of Part 2's 27 world drivers (world/entity_data.py DRIVERS) a story is about, read by rules alone (no model, decision D73). The job `world-tag`
(world/impact.py) applies them to every report of a story; the impact card (GET /api/world/stories/{id}/impact) then shows each matched driver with
why it matched and the sector rules of Part 9's library (world/channel_data.py) under it.

Each driver's rule (`RULES`):

    sure     phrases that name the driver on their own ("repo rate", "brent crude", "palm oil")
    cue      phrases that name it only with a context: a context phrase (`ctx`), one of the driver's entities in the same headline, or a report from
             the driver's own publisher (`PROVIDERS`). "rate hike" is the RBI's with "RBI" beside it and the Fed's with "Fed" beside it.
    ctx      the context phrases. "@in" means a report from an Indian outlet or publisher (the item's country or region).
    avoid    phrases that cancel the driver's cue and entity evidence in that headline: "crude palm oil" and "edible oil" stop "crude" from reading
             as crude oil; "monsoon session" is Parliament's. `avoid_all` cancels the sure phrases too (a telecom tariff is not a US tariff).
    avoid_entities  the same for names the matcher found: a headline that names palm oil (cmd:palm-oil) is not read as crude oil from the word
             "crude" (the plan's palm-oil-versus-crude misfire, fixed by the entity beside it).
    defer    drivers that take the cue evidence when they matched surely: "India battles inflation" beside "RBI hikes repo rate" stays an RBI story
             and does not also read as a CPI release.
    entity   per-entity weights for the names that carry this driver (world_drivers.entities and entities.drivers): below SHOW_MIN a name only
             supports a match (an RBI notice about a co-operative bank is not a policy story); at or above it a name matches alone (the Strait of
             Hormuz, a Houthi attack). The default weight is by kind (ENTITY_KIND).
    case     words matched with their capitals as written ("Fed": a capitalised Fed is the Federal Reserve; "fed up" is not).

`PROVIDERS`: the publisher's own topic. A report from USTR is about US trade measures; from OFAC, sanctions. `words` narrows a broad publisher (a SEBI
circular is a rule change, a SEBI adjudication order is not).

GDELT's article themes (decision D74) come from Part 5's own rules (world/coverage.py DRIVER_RULES: the themes, at least THEME_MIN mentions, and the
places a driver needs), so a driver is read from the same themes on the coverage strip and on the card.

Each rule describes what a headline is about; it says nothing about prices or what to do. tests/test_world_impact.py measures the rules on a hand-
labelled set of headlines (tests/fixtures/world/impact_gold_592.txt) and runs `finlit.wording.problems` on every line the card can show.
"""
from __future__ import annotations

VERSION = "2026-12-07.1"

SURE = 0.75            # a sure phrase
CUE_CTX = 0.65         # a cue with its context
CUE_BARE = 0.3         # a cue without context: recorded, never shown alone
CTX_ENTITY = 0.3       # a name of the driver weighing at least this vouches for a cue phrase beside it (countries weigh less)
THEME = 0.5            # GDELT's article themes for the driver (Part 5's rule)
PROVIDER = 0.5         # the publisher's own topic
SHOW_MIN = 0.6         # a driver is shown on the card at or above this score
EXTRA_METHOD = 0.1     # each further method at or above 0.5 adds this much
EXTRA_ITEM = 0.03      # each further report that matched adds this much (at most MAX_EXTRA_ITEMS)
MAX_EXTRA_ITEMS = 5

# The default weight of a name by its kind; below SHOW_MIN it supports a match, at or above it matches alone. Countries and people never match alone
# (every Trump story is not a tariff story); a commodity, a market factor and an index name the driver itself.
ENTITY_KIND = {"factor": 0.7, "commodity": 0.65, "index": 0.6, "place": 0.6, "body": 0.4, "central_bank": 0.4, "company": 0.4, "person": 0.4,
               "currency": 0.4, "country": 0.2, "sector": 0.0}

US_WORDS = ("us", "u s", "usa", "america", "american", "washington", "white house", "trump", "wall street")
INDIA_WORDS = ("india", "indian", "@in")
OTHER_ECONOMIES = ("us", "u s", "american", "america", "wall street", "china", "chinese", "japan", "japanese", "uk", "britain", "british", "euro",
                   "eurozone", "euro area", "germany", "german", "europe", "european", "pakistan", "sri lanka", "bangladesh", "nepal")
NOT_INDIA_ENTITIES = ("cty:US", "cty:CN", "cty:JP", "cty:GB", "cty:EU", "cty:DE", "cty:PK", "cb:fed", "cb:ecb", "cb:boj", "cb:boe", "cb:pboc")


def R(driver: str, sure=(), cue=(), ctx=(), avoid=(), avoid_entities=(), defer=(), entity=None, case=(), avoid_all=False) -> dict:
    return dict(driver=driver, sure=tuple(sure), cue=tuple(cue), ctx=tuple(ctx), avoid=tuple(avoid), avoid_entities=tuple(avoid_entities),
                defer=tuple(defer), entity=dict(entity or {}), case=tuple(case), avoid_all=bool(avoid_all))


RULES = (
    R("rbi-policy",
      sure=("repo rate", "reverse repo", "monetary policy committee", "rbi policy", "rbi monetary policy", "cash reserve ratio", "standing deposit facility",
            "rbi rate", "rbi rates", "rbi hikes", "rbi cuts", "rbi raises rates", "rbi raises repo", "rbi cuts repo", "rbi holds rates", "rbi keeps rates",
            "rbi rate hike", "rbi rate cut", "policy repo"),
      cue=("rate hike", "rate hikes", "rate cut", "rate cuts", "rate action", "rate decision", "rate surprise", "rates", "policy rate", "policy decision",
           "monetary policy", "tightening", "easing", "liquidity", "crr", "mpc", "hike", "hikes", "bps hike", "peak rate", "stance", "hawkish", "dovish",
           "growth forecast", "inflation forecast"),
      ctx=("rbi", "reserve bank", "reserve bank of india", "malhotra", "mpc"),
      entity={"cb:rbi": 0.45, "per:sanjay-malhotra": 0.45, "fac:in-repo": 0.7, "fac:in10y": 0.3}),
    R("india-cpi",
      sure=("retail inflation", "cpi inflation", "india cpi", "india inflation", "consumer price index", "food inflation", "core inflation",
            "inflation data india"),
      cue=("inflation", "cpi", "consumer prices", "price rise", "prices of vegetables", "inflation pressures"),
      ctx=INDIA_WORDS + ("rbi", "mospi", "nso", "govt", "government", "sitharaman", "fm"),
      avoid=OTHER_ECONOMIES + ("federal reserve", "fed", "pce"), avoid_entities=NOT_INDIA_ENTITIES, defer=("us-fed",), avoid_all=True),
    R("india-gdp",
      sure=("india gdp", "india growth", "indian economy", "gva", "gross value added", "india economy", "iip", "index of industrial production",
            "industrial output"),
      cue=("gdp", "gdp growth", "growth forecast", "economic growth", "growth rate", "economy grew", "gross domestic product", "fy27 growth", "fy26 growth"),
      ctx=INDIA_WORDS + ("rbi", "mospi", "nso", "fy26", "fy27", "fy28", "malhotra", "sitharaman"),
      avoid=OTHER_ECONOMIES, avoid_entities=NOT_INDIA_ENTITIES, avoid_all=True),
    R("us-fed",
      sure=("federal reserve meeting", "fomc", "fed funds", "fed rate", "fed rates", "fed chair", "fed meeting", "fed meet", "fed decision", "fed policy",
            "fed minutes", "jerome powell", "fed hike", "fed cut", "fed rate call", "fed rate hike", "fed rate cut", "fed rate path", "fed worries",
            "fed officials", "us fed", "us federal reserve", "federal open market committee", "fed signals", "fed holds", "fed raises", "fed lowers"),
      cue=("rate hike", "rate hikes", "rate cut", "rate cuts", "rate decision", "rate call", "rate path", "interest rates", "discount rate", "policy rate",
           "balance sheet", "quantitative tightening", "dot plot", "rates", "monetary policy"),
      ctx=("federal reserve", "fed", "powell", "fomc", "@provider", "us", "u s", "wall street"), defer=("rbi-policy",),
      entity={"cb:fed": 0.45, "per:jerome-powell": 0.65, "fac:fedfunds": 0.7, "fac:us2y": 0.3},
      case=("Fed",)),
    R("crude-oil",
      sure=("crude oil", "oil price", "oil prices", "brent crude", "wti", "crude prices", "crude price", "oil futures", "crude futures", "crude check",
            "oil flows", "oil supply", "oil demand", "oil imports", "oil exports", "crude imports", "crude exports", "price of oil", "barrel of oil",
            "petrol prices", "diesel prices", "fuel prices", "atf prices", "petrol price", "diesel price"),
      cue=("crude", "oil", "brent", "barrel", "barrels", "atf"),
      ctx=("price", "prices", "brent", "opec", "futures", "output", "supply", "sanctions", "benchmark", "rally", "slump", "traders", "barrel", "barrels",
           "flows", "tankers", "shipments", "chokepoints", "sideways", "trend", "pressure", "russian", "iran", "venezuela", "production", "jumps",
           "falls", "rises", "climbs", "slips", "surges", "drops", "slashed", "hiked"),
      avoid=("palm", "edible", "soybean", "soyoil", "sunflower", "vegetable oil", "cooking oil", "castor", "olive", "coconut", "mustard", "groundnut",
             "rice bran", "essential oil", "oil paint", "oil and gas exploration licence"),
      avoid_entities=("cmd:palm-oil", "cmd:soyoil", "cmd:sunoil", "cmd:edible-oil"), avoid_all=True,
      entity={"cmd:crude": 0.25, "cmd:brent": 0.65, "cmd:wti": 0.7, "cmd:atf": 0.4, "cmd:diesel": 0.4, "cmd:petrol": 0.4, "place:hormuz": 0.4,
              "place:persian-gulf": 0.4, "place:middle-east": 0.3}),
    R("rupee",
      sure=("rupee", "rupees", "usd inr", "usdinr", "forex reserves", "forex reserve", "foreign exchange reserves", "rupee dollar", "inr"),
      cue=("currency", "forex", "fx reserves", "paise"),
      ctx=INDIA_WORDS + ("rbi", "dollar"),
      avoid=("pakistani rupee", "pakistan rupee", "sri lankan rupee", "sri lanka rupee", "nepalese rupee", "nepali rupee", "mauritian rupee", "pakistan",
             "sri lanka", "nepal", "pkr", "lkr", "npr"),
      avoid_entities=("cty:PK", "cty:LK", "cty:NP"), avoid_all=True,
      entity={"cur:INR": 0.45, "fac:usdinr": 0.7, "fac:in-forex-reserves": 0.7}),
    R("fpi-flows",
      sure=("fpi", "fpis", "fii", "fiis", "foreign portfolio", "foreign investors", "foreign institutional", "portfolio flows", "foreign fund outflows",
            "foreign fund inflows", "foreign outflows", "foreign inflows", "fii flows", "fpi flows", "fpi selling", "fii selling", "fpi buying",
            "fii buying", "msci"),
      cue=("outflows", "inflows", "flows", "foreign funds", "offshore investors", "global funds"),
      ctx=INDIA_WORDS + ("equities", "stocks", "sensex", "nifty", "dalal street", "shares", "bonds"),
      avoid=("oil flows", "trade flows", "cash flows", "cash flow", "water flows", "traffic flows"),
      entity={"fac:fpi-flows": 0.7, "idx:MSCIINDIA": 0.6, "idx:MSCIEM": 0.45, "cty:EM": 0.3}),
    R("union-budget",
      sure=("union budget", "interim budget", "fiscal deficit", "finance bill", "budget 2026", "budget 2027", "budget 2028", "government borrowing",
            "market borrowing", "borrowing calendar", "gst council", "gst rate", "gst rates", "gst collections", "capital expenditure"),
      cue=("budget", "capex", "fiscal", "borrowing", "tax", "taxes", "gst", "customs duty", "excise duty"),
      ctx=("sitharaman", "finance ministry", "finance minister", "govt", "government", "centre", "fm", "parliament", "budget", "fiscal"),
      avoid=("household budget", "budget airline", "budget airlines", "budget phone", "budget smartphone", "low budget", "budget friendly", "box office",
             "film", "movie", "budget hotel", "budget hotels", "tax evasion", "tax raid", "tax raids", "income tax department searches"),
      entity={"per:nirmala-sitharaman": 0.45}),
    R("monsoon",
      sure=("monsoon", "el nino", "la nina", "kharif", "rabi", "rainfall", "imd forecast", "monsoon rains", "rain deficit", "sowing"),
      cue=("rain", "rains", "drought", "heatwave", "heat wave", "imd"),
      ctx=("crop", "crops", "farm", "farmers", "sowing", "harvest", "output", "food", "agriculture", "rural", "reservoir", "imd"),
      avoid=("monsoon session", "monsoon sale", "monsoon offer", "monsoon offers"), avoid_all=True,
      entity={"body:imd": 0.45, "cmd:rice": 0.3, "cmd:wheat": 0.3, "cmd:sugar": 0.3}),
    R("earnings-season",
      sure=("quarterly results", "q1 results", "q2 results", "q3 results", "q4 results", "earnings season", "quarterly earnings", "q1 net profit",
            "q2 net profit", "q3 net profit", "q4 net profit", "q1 earnings", "q2 earnings", "q3 earnings", "q4 earnings", "q1 profit", "q2 profit",
            "q3 profit", "q4 profit", "q1 revenue", "q2 revenue", "q3 revenue", "q4 revenue", "quarterly profit", "quarterly revenue",
            "results season"),
      cue=("results", "earnings", "net profit", "profit", "revenue", "ebitda", "margins"),
      ctx=("q1", "q2", "q3", "q4", "quarter", "quarterly", "yoy", "year on year", "beats estimates", "misses estimates", "net profit", "sequentially"),
      avoid=("election results", "exam results", "poll results", "survey results", "test results", "trial results", "board exam", "cbse"),
      entity={}),
    R("geopolitical-shock",
      sure=("missile", "missiles", "airstrike", "airstrikes", "air strike", "air strikes", "ceasefire", "invasion", "drone attack", "drone attacks",
            "drone strike", "drone strikes", "military strike", "military strikes", "fighter jet", "fighter jets", "war live", "iran war", "ukraine war",
            "russia ukraine war", "israel iran", "gaza war", "new sanctions", "sanctions on russia", "sanctions on iran", "sanctions against"),
      cue=("war", "attack", "attacks", "strike", "strikes", "conflict", "troops", "shelling", "killed", "bombing", "military", "sanctions", "blockade",
           "nuclear", "downed", "escalation", "hostilities", "army", "navy"),
      ctx=("iran", "iranian", "israel", "israeli", "russia", "russian", "ukraine", "ukrainian", "gaza", "hamas", "hezbollah", "houthi", "houthis",
           "idf", "nato", "pentagon", "taiwan", "north korea", "syria", "lebanon", "yemen", "pakistan", "pakistani", "loc", "lac",
           "saudi", "riyadh", "ofac", "@provider"),
      avoid=("trade war", "price war", "tariff war", "currency war", "war chest", "war room", "war of words", "star wars", "talent war", "bidding war",
             "strike price", "strike rate", "hunger strike", "workers strike", "labour strike", "bank strike", "truckers strike", "transport strike",
             "cricket", "match", "box office", "film", "movie", "loan", "loans", "crore", "sanctioned"),
      entity={"body:hamas": 0.45, "body:hezbollah": 0.45, "body:houthis": 0.6, "place:gaza": 0.6, "place:taiwan-strait": 0.6,
              "place:south-china-sea": 0.55, "place:black-sea": 0.55, "place:middle-east": 0.4}),
    R("sebi-rules",
      sure=("sebi circular", "consultation paper", "sebi norms", "sebi rules", "sebi eases", "sebi tightens", "sebi proposes", "sebi framework",
            "sebi amends", "f and o rules", "sebi board", "sebi regulations", "sebi mandates", "sebi relaxes", "sebi new rules", "sebi guidelines",
            "master circular"),
      cue=("norms", "rules", "framework", "circular", "regulations", "proposes", "mandates", "amends", "guidelines", "relaxes", "eases", "tightens",
           "disclosure", "disclosures", "amendment", "consultation"),
      ctx=("sebi", "markets regulator", "capital markets regulator", "@provider"),
      avoid=("prosecution", "adjudication order", "settlement order", "penalty", "penalises", "penalizes", "fines", "bars", "debars", "show cause",
             "recovery certificate", "attachment order"),
      entity={"body:sebi": 0.45, "per:tuhin-kanta-pandey": 0.45}),
    R("us-yields",
      sure=("treasury yields", "treasury yield", "us yields", "us bond yields", "us 10 year", "10 year treasury", "treasuries", "us treasuries",
            "t bills", "treasury bills", "treasury auction", "bond selloff", "bond sell off"),
      cue=("yields", "yield", "bond yields", "10 year yield", "2 year yield"),
      ctx=US_WORDS + ("treasury", "treasuries", "fed", "federal reserve"),
      avoid=("indian bonds", "india bonds", "india 10 year", "g sec", "g secs", "gilt", "gilts", "jgb", "jgbs", "bund", "bunds", "euro", "dividend yield",
             "rbi", "indian bond"),
      entity={"fac:us10y": 0.7, "fac:us2y": 0.65}),
    R("broad-dollar",
      sure=("dollar index", "dxy", "greenback", "dollar strength", "strong dollar", "stronger dollar", "weak dollar", "weaker dollar", "dollar rally",
            "dollar slides", "dollar falls", "dollar rises", "dollar gains", "dollar weakens", "dollar strengthens", "us dollar index", "dollar firms",
            "dollar eases", "dollar steadies"),
      cue=("dollar",),
      ctx=("index", "emerging", "global", "basket", "major currencies", "yen", "euro", "currencies", "afraid"),
      avoid=("dollar debt", "dollar bonds", "dollar bond", "dollar funding", "billion dollar", "million dollar", "dollar denominated"),
      entity={"fac:dxy": 0.7, "cur:USD": 0.0}),
    R("gas-lng",
      sure=("lng", "natural gas", "henry hub", "jkm", "gas prices", "gas price", "spot lng", "gas supply", "gas supplies", "gas imports", "cng price",
            "cng prices", "png price", "png prices", "gas pipeline", "gas inventories"),
      cue=("gas",),
      ctx=("price", "prices", "supply", "supplies", "imports", "pipeline", "qatar", "russia", "russian", "cargo", "cargoes", "storage", "inventories",
           "europe"),
      avoid=("gas leak", "tear gas", "greenhouse gas", "greenhouse gases", "gas cylinder", "gas cylinders", "lpg", "gas chamber", "laughing gas",
             "nerve gas", "gas station", "gas stations"),
      entity={"cmd:lng": 0.65, "cmd:natgas": 0.65, "cmd:urea": 0.3}),
    R("gold",
      sure=("gold price", "gold prices", "gold rate", "gold rates", "bullion", "gold imports", "gold etf", "gold etfs", "sovereign gold bond",
            "gold futures", "yellow metal", "spot gold", "gold demand", "gold reserves", "gold silver rates", "gold silver prices", "gold rally"),
      cue=("gold",),
      ctx=("price", "prices", "rate", "rates", "ounce", "mcx", "lakh", "10 gram", "gram", "rally", "rallies", "jumps", "falls", "slips", "gains",
           "demand", "silver", "etf", "reserves", "buying", "imports", "steady", "shine", "shines", "record high"),
      avoid=("gold medal", "gold medals", "gold cup", "golden", "gold coast", "gold standard", "goldman", "gold card", "gold plan", "gold membership",
             "gold members", "gold award", "gold winner", "olympic", "championship", "tungsten", "rhenium", "adulteration", "hallmarking"),
      entity={"cmd:gold": 0.25}),
    R("palm-oil",
      sure=("palm oil", "crude palm oil", "edible oil", "edible oils", "soybean oil", "soyoil", "sunflower oil", "vegetable oil", "vegetable oils", "cpo",
            "cooking oil", "cooking oils", "palm oil prices"),
      cue=("palm", "import duty", "oilseeds", "oilseed"),
      ctx=("oil", "oils", "edible", "malaysia", "indonesia", "bursa", "refined", "crude palm"),
      entity={"cmd:palm-oil": 0.65, "cmd:soyoil": 0.65, "cmd:sunoil": 0.65, "cmd:edible-oil": 0.65, "cty:ID": 0.3, "cty:MY": 0.3}),
    R("base-metals",
      sure=("copper", "aluminium", "aluminum", "zinc", "nickel", "lme", "base metals", "copper prices", "aluminium prices", "metal prices"),
      cue=("metals", "lead"),
      ctx=("lme", "mcx", "prices", "smelter", "smelters", "mine", "mines", "mining"),
      avoid=("copper wire theft", "nickel cadmium", "zinc oxide cream", "lead role", "lead actor", "lead manager", "lead managers", "take the lead",
             "lead to", "leads to", "lead the", "in the lead"),
      entity={"cmd:copper": 0.65, "cmd:aluminium": 0.65, "cmd:zinc": 0.65, "cmd:nickel": 0.65, "cmd:lead": 0.6, "body:lme": 0.65, "xco:bhp": 0.4,
              "xco:glencore": 0.4, "xco:rio-tinto": 0.4}),
    R("china-steel",
      sure=("steel exports", "steel imports", "safeguard duty", "anti dumping", "iron ore", "steel prices", "steel output", "chinese steel",
            "china steel", "steel dumping", "countervailing duty", "cheap imports", "steel production", "trade remedy", "dgtr"),
      cue=("steel",),
      ctx=("china", "chinese", "imports", "duty", "duties", "prices", "output", "production", "exports", "dumping", "mills", "demand"),
      avoid=("stainless steel utensils", "steel authority strike"),
      entity={"cmd:steel": 0.45, "cmd:iron-ore": 0.65, "cmd:coking-coal": 0.55, "cmd:steelrebar": 0.6, "cb:pboc": 0.0, "xco:arcelormittal": 0.3,
              "xco:vale": 0.3}),
    R("china-api",
      sure=("active pharmaceutical ingredient", "active pharmaceutical ingredients", "key starting materials", "key starting material", "bulk drug",
            "bulk drugs", "drug intermediates", "api imports", "api prices", "api supply", "api makers", "api manufacturers"),
      cue=("api", "apis", "pli", "intermediates", "ksm", "ksms"),
      ctx=("china", "chinese", "pharma", "pharmaceutical", "pharmaceuticals", "drug", "drugs", "drugmakers", "bulk", "imports"),
      avoid=("api gateway", "open api", "rest api", "api platform", "api banking", "developers", "app", "apps", "software", "upi"),
      entity={"cty:CN": 0.2}),
    R("us-tariffs",
      sure=("reciprocal tariff", "reciprocal tariffs", "section 301", "section 232", "trump tariff", "trump tariffs", "us tariff", "us tariffs",
            "tariffs on india", "tariff on india", "india us trade deal", "us india trade deal", "india us trade", "us trade deal",
            "bilateral trade agreement", "trade talks with us", "tariff action", "american tariffs"),
      cue=("tariff", "tariffs", "trade deal", "trade talks", "duties", "levies", "trade war", "import duties", "trade agreement"),
      ctx=US_WORDS + ("ustr", "usitc", "greer", "lutnick", "goyal", "@provider"),
      avoid=("telecom", "mobile", "jio", "airtel", "vodafone", "electricity", "power tariff", "power tariffs", "water tariff", "feed in tariff",
             "tariff plan", "tariff plans", "prepaid", "postpaid", "recharge", "data tariff", "tariff hike by", "discom", "discoms", "railway fare"),
      avoid_all=True,
      entity={"body:ustr": 0.65, "body:usitc": 0.6, "body:wto": 0.3, "per:donald-trump": 0.2, "per:piyush-goyal": 0.3}),
    R("eu-cbam",
      sure=("cbam", "carbon border", "carbon border adjustment", "eu carbon tax", "eu carbon levy", "carbon border tax", "eu ets"),
      cue=("carbon tax", "carbon levy", "emissions", "carbon"),
      ctx=("eu", "european union", "europe", "european", "border", "levy", "exporters", "steel", "aluminium"),
      entity={"cty:EU": 0.2, "cmd:aluminium": 0.0, "cmd:steel": 0.0}),
    R("shipping-chokepoints",
      sure=("red sea", "hormuz", "strait of hormuz", "suez", "suez canal", "bab el mandeb", "freight rates", "shipping rates",
            "container rates", "malacca", "panama canal", "shipping lane", "shipping lanes", "chokepoint", "chokepoints", "container freight"),
      cue=("shipping", "freight", "vessels", "tankers", "ships", "shipments", "houthi", "houthis"),
      ctx=("rates", "costs", "disruption", "disruptions", "insurance", "route", "routes", "detour", "rerouted", "ships", "ship", "vessel", "vessels",
           "tanker", "tankers", "merchant", "shipping", "cargo"),
      entity={"place:hormuz": 0.65, "place:red-sea": 0.65, "place:bab-el-mandeb": 0.65, "place:suez": 0.65, "place:malacca": 0.6,
              "place:panama-canal": 0.6, "fac:wci": 0.7, "fac:bdi": 0.7, "body:houthis": 0.25, "cty:YE": 0.2, "cty:IR": 0.2, "cty:EG": 0.2}),
    R("usfda",
      sure=("usfda", "us fda", "warning letter", "import alert", "form 483", "establishment inspection report", "anda approval", "fda inspection",
            "fda observations", "fda nod", "fda approval for", "fda inspected"),
      cue=("fda", "observations", "anda", "eir", "inspection"),
      ctx=("plant", "facility", "facilities", "unit", "observations", "inspection", "approval", "nod", "anda", "pharma", "@in", "india", "indian"),
      entity={"body:usfda": 0.45}),
    R("it-peers",
      sure=("client spending", "discretionary spending", "it services demand", "it spending", "tech spending", "it services spending"),
      cue=("guidance", "deal wins", "bookings", "outlook", "results", "revenue", "earnings", "forecast", "demand", "headcount", "layoffs"),
      ctx=("accenture", "cognizant", "capgemini", "epam", "globant", "ibm", "it services", "consulting"),
      entity={"xco:accenture": 0.45, "xco:cognizant": 0.45, "xco:ibm": 0.4}),
    R("ai-capex",
      sure=("artificial intelligence", "generative ai", "ai capex", "ai spending", "data centre", "data center", "data centres", "data centers", "gpu",
            "gpus", "ai chips", "ai chip", "hyperscaler", "hyperscalers", "ai infrastructure", "ai boom", "ai bubble", "ai investment", "ai investments"),
      cue=("ai", "chips", "chip", "chipmaker", "chipmakers", "semiconductor", "semiconductors"),
      ctx=("chips", "chip", "chipmaker", "spending", "capex", "investment", "investments", "infrastructure", "compute", "servers", "shipments",
           "demand", "boom", "bubble", "stocks", "shares", "rally", "slides", "fears", "selloff", "sell off", "relief", "eye on", "trade"),
      entity={"xco:nvidia": 0.45, "xco:microsoft": 0.4, "xco:alphabet": 0.4, "xco:amazon": 0.4, "xco:meta": 0.4, "xco:openai": 0.45,
              "xco:apple": 0.25, "xco:asml": 0.45, "xco:qualcomm": 0.4, "xco:tsmc": 0.45}),
    R("opec",
      sure=("opec", "opec plus", "oil output", "output cut", "output cuts", "production cut", "production cuts", "oil production quota"),
      cue=("output", "production", "quota", "quotas"),
      ctx=("opec", "saudi", "cartel", "alliance", "bpd"),
      avoid=("steel output", "auto output", "car output", "factory output", "industrial output", "film production", "coal output"),
      entity={"body:opec": 0.65, "cmd:crude": 0.2, "cmd:brent": 0.2, "cty:SA": 0.2, "cty:RU": 0.2}),
)

# The publisher's own topic: register id -> (driver, words the title needs, or () for none).
PROVIDERS = {
    "ustr-press": (("us-tariffs", ()),),
    "ofac-recent": (("geopolitical-shock", ("sanctions", "designations", "russia", "iran", "related", "sanctioned")),),
    "fed-press": (("us-fed", ("monetary", "fomc", "rate", "rates", "minutes", "policy", "balance sheet", "discount")),),
    "rbi-press": (("rbi-policy", ("monetary policy", "repo", "policy statement", "liquidity", "mpc", "policy rate")),),
    "sebi-rss": (("sebi-rules", ("circular", "regulations", "consultation", "framework", "amendment", "guidelines", "norms")),),
    "eia-today-in-energy": (("crude-oil", ("crude", "oil", "petroleum", "gasoline", "diesel", "refiner", "refineries", "distillate")),
                            ("gas-lng", ("natural gas", "lng", "gas"))),
    "fedreg-public-inspection": (("us-tariffs", ("tariff", "duty", "duties", "antidumping", "countervailing", "section 301", "section 232", "trade")),),
    "fedreg-documents": (("us-tariffs", ("tariff", "duty", "duties", "antidumping", "countervailing", "section 301", "section 232", "trade")),),
    "wto-news": (("us-tariffs", ("tariff", "tariffs", "dispute", "trade measures")),),
}

# How each method reads on the card ("Matched because ...").
METHOD_LABEL = {"keyword": "Words in the headlines", "entity": "Names in the reports", "gdelt-theme": "GDELT's article themes",
                "provider": "The publisher's own topic"}
