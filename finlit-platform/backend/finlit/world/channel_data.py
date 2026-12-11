"""The channel rule base, as first written by the FinLit team (Global Desk Part 9, docs/WORLD.md, task #580, 7 Dec 2026).

For every world driver of Part 2 (world/entity_data.py DRIVERS): the channels through which it reaches Indian sectors and companies, the direction it
tends to push each one, and why, in one plain line. Nothing here is written by a model. Editors change it in Console > Driver rules; an edited rule is
the editor's from then on and this file no longer rewrites it (world/channels.py sync_seed).

How a rule reads (decision D41):

    When <the driver's move>, companies in <NSE sector, industry or basic industry> tend to <tends>.     Why: <why>

`effect` is what that does to the business through that channel: tailwind (helps its earnings), headwind (weighs on them) or mixed. `strength`
is how direct the link is: strong (a main cost or revenue line moves at once), moderate, or weak (indirect or slow). Targets are NSE's own names
(backend/finlit/data/nse_classification.json, the same lists `company_classification` and Sector Pulse use) at the level named:
"sector" (NSE's 22), "industry" (59) or "basic_industry" (197). Each line describes a tendency, never advice: tests/test_world_channels.py runs
`finlit.wording.problems` on every sentence here.

Sources (decision D42): each driver card carries at least two dated https sources (`DRIVER_NOTES`), which every rule of that driver cites unless
the rule names its own. A company note (`COMPANY_RULES`, decision D43) names its own. The dates are when the FinLit team read the page.
"""
from __future__ import annotations

VERSION = "2026-12-07.2"
SEEN = "2026-12-07"

# The six ways a driver reaches a business (the plan's mechanism list).
MECHANISMS = (
    ("input_cost", "Input cost", "What a business pays for what it uses"),
    ("realisation", "Realisation", "What a business gets for what it sells"),
    ("export_demand", "Export demand", "How much buyers abroad order"),
    ("domestic_demand", "Demand at home", "How much Indian households, firms and the government spend"),
    ("flows_rates", "Money and rates", "What money costs and where investors put it"),
    ("regulation", "Rules and duties", "What governments and regulators allow, charge or check"),
)

# The channels: code, name, mechanism, one plain line.
CHANNELS = (
    dict(code="input-cost", name="Input cost", mechanism="input_cost", line="What a business pays for raw materials, fuel and power."),
    dict(code="import-bill", name="Import bill", mechanism="input_cost", line="The rupee cost of what a business brings in from abroad, priced in dollars."),
    dict(code="freight", name="Freight and shipping", mechanism="input_cost", line="The cost and time of moving goods by sea, and what ship owners earn from it."),
    dict(code="realisation", name="Selling price", mechanism="realisation", line="The price a producer gets for what it sells, often set off a world benchmark."),
    dict(code="export-earnings", name="Export earnings", mechanism="realisation", line="Revenue earned abroad in dollars, euros or pounds, counted in rupees."),
    dict(code="import-competition", name="Import competition", mechanism="realisation", line="Cheaper goods from abroad that set the price Indian makers can charge at home."),
    dict(code="export-demand", name="Export demand", mechanism="export_demand", line="How much overseas customers order from Indian companies."),
    dict(code="domestic-demand", name="Demand at home", mechanism="domestic_demand", line="How much Indian households, companies and the government spend."),
    dict(code="borrowing-cost", name="Borrowing cost", mechanism="flows_rates", line="The interest a business or its customers pay on loans and bonds."),
    dict(code="interest-margin", name="Interest margin", mechanism="flows_rates", line="The gap between what a lender earns on loans and pays on deposits and borrowing."),
    dict(code="flows", name="Investor flows", mechanism="flows_rates", line="Money that foreign and Indian investors move into or out of Indian shares and bonds."),
    dict(code="regulation", name="Rules and duties", mechanism="regulation", line="Tariffs, carbon charges, inspections and trading rules set by governments and regulators."),
)

S = "sector"
I = "industry"
B = "basic_industry"


def src(title: str, url: str, publisher: str, date: str = SEEN) -> dict:
    return {"title": title, "url": url, "publisher": publisher, "date": date}


RBI_PR = src("Press releases, including monetary policy statements", "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx", "Reserve Bank of India")
RBI_MPR = src("Monetary Policy Report", "https://www.rbi.org.in/Scripts/AnnualPublications.aspx?head=Monetary+Policy+Report", "Reserve Bank of India")
RBI_AR = src("RBI Annual Report", "https://www.rbi.org.in/Scripts/AnnualReportPublications.aspx", "Reserve Bank of India")
RBI_CORP = src("Performance of Private Corporate Business Sector", "https://www.rbi.org.in/Scripts/QuarterlyPublications.aspx?head=Performance%20of%20Private%20Corporate%20Business%20Sector", "Reserve Bank of India")
RBI_REF = src("Reference rate archive", "https://www.rbi.org.in/Scripts/ReferenceRateArchive.aspx", "Reserve Bank of India")
MOSPI = src("National accounts and price statistics", "https://www.mospi.gov.in/", "Ministry of Statistics and Programme Implementation")
FED_CAL = src("FOMC meeting calendars and statements", "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "Federal Reserve Board")
FED_OMO = src("Open market operations", "https://www.federalreserve.gov/monetarypolicy/openmarket.htm", "Federal Reserve Board")
H15 = src("Selected interest rates (H.15)", "https://www.federalreserve.gov/releases/h15/", "Federal Reserve Board")
H10 = src("Foreign exchange rates (H.10), broad dollar index", "https://www.federalreserve.gov/releases/h10/summary/", "Federal Reserve Board")
UST = src("Interest rate statistics", "https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics", "US Department of the Treasury")
PPAC = src("Petroleum Planning and Analysis Cell: prices, imports and consumption", "https://ppac.gov.in/", "Ministry of Petroleum and Natural Gas")
PPAC_CRUDE = src("International prices of crude oil (Indian basket)", "https://ppac.gov.in/prices/international-prices-of-crude-oil", "Ministry of Petroleum and Natural Gas")
PPAC_GAS = src("Natural gas: production, imports and prices", "https://ppac.gov.in/natural-gas", "Ministry of Petroleum and Natural Gas")
EIA_PET = src("Petroleum and other liquids", "https://www.eia.gov/petroleum/", "U.S. Energy Information Administration")
EIA_SPOT = src("Spot prices for crude oil and petroleum products", "https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm", "U.S. Energy Information Administration")
EIA_GAS = src("Natural gas", "https://www.eia.gov/naturalgas/", "U.S. Energy Information Administration")
EIA_OPEC = src("What drives crude oil prices: supply, OPEC", "https://www.eia.gov/finance/markets/crudeoil/supply-opec.php", "U.S. Energy Information Administration")
EIA_STEO = src("Short-Term Energy Outlook", "https://www.eia.gov/outlooks/steo/", "U.S. Energy Information Administration")
FBIL = src("Reference rates", "https://www.fbil.org.in/", "Financial Benchmarks India")
NSDL_FPI = src("FPI investment data", "https://www.fpi.nsdl.co.in/", "NSDL")
SEBI_FPI = src("FPI investment statistics", "https://www.sebi.gov.in/statistics/fpi-investment.html", "Securities and Exchange Board of India")
SEBI = src("SEBI home: regulations and orders", "https://www.sebi.gov.in/", "Securities and Exchange Board of India")
SEBI_CIRC = src("Circulars", "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=1&ssid=7&smid=0", "Securities and Exchange Board of India")
BUDGET = src("Union Budget documents", "https://www.indiabudget.gov.in/", "Ministry of Finance")
SURVEY = src("Economic Survey", "https://www.indiabudget.gov.in/economicsurvey/", "Ministry of Finance")
IMD = src("Monsoon information and forecasts", "https://mausam.imd.gov.in/", "India Meteorological Department")
IMD_PUNE = src("Climate Research and Services, Pune", "https://www.imdpune.gov.in/", "India Meteorological Department")
WB_CMO = src("Commodity Markets (Pink Sheet and outlook)", "https://www.worldbank.org/en/research/commodity-markets", "World Bank")
GOLD = src("Goldhub: gold prices and demand data", "https://www.gold.org/goldhub", "World Gold Council")
IBEF_GEMS = src("Gems and jewellery industry in India", "https://www.ibef.org/industry/gems-and-jewellery", "India Brand Equity Foundation")
DFPD = src("Department of Food and Public Distribution: edible oils", "https://dfpd.gov.in/", "Government of India")
MINES = src("Ministry of Mines", "https://mines.gov.in/", "Government of India")
STEEL = src("Ministry of Steel", "https://steel.gov.in/", "Government of India")
IBEF_STEEL = src("Steel industry in India", "https://www.ibef.org/industry/steel", "India Brand Equity Foundation")
INVEST_PHARMA = src("Pharmaceuticals sector", "https://www.investindia.gov.in/sector/pharmaceuticals", "Invest India")
IBEF_PHARMA = src("Pharmaceutical industry in India", "https://www.ibef.org/industry/pharmaceutical-india", "India Brand Equity Foundation")
USTR = src("Office of the United States Trade Representative", "https://ustr.gov/", "USTR")
FEDREG = src("Federal Register: tariff notices", "https://www.federalregister.gov/", "US National Archives")
IBEF_TEX = src("Textile industry in India", "https://www.ibef.org/industry/textiles", "India Brand Equity Foundation")
CBAM = src("Carbon Border Adjustment Mechanism", "https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism_en", "European Commission")
CBAM_REG = src("Regulation (EU) 2023/956 establishing CBAM", "https://eur-lex.europa.eu/eli/reg/2023/956/oj", "EUR-Lex")
PORTWATCH = src("PortWatch: chokepoint transits", "https://portwatch.imf.org/", "IMF and University of Oxford")
UNCTAD = src("Transport and trade logistics", "https://unctad.org/topic/transport-and-trade-logistics", "UNCTAD")
FDA_IA = src("Import alerts", "https://www.fda.gov/industry/actions-enforcement/import-alerts", "U.S. Food and Drug Administration")
FDA_WL = src("Warning letters", "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters", "U.S. Food and Drug Administration")
ACN = src("Accenture newsroom: results and outlook", "https://newsroom.accenture.com/", "Accenture")
IBEF_IT = src("IT and BPM industry in India", "https://www.ibef.org/industry/information-technology-india", "India Brand Equity Foundation")
NASSCOM = src("NASSCOM: India's technology industry", "https://nasscom.in/", "NASSCOM")
MSFT = src("Microsoft investor relations: capital spending", "https://www.microsoft.com/en-us/investor", "Microsoft")
IBEF_OIL = src("Oil and gas industry in India", "https://www.ibef.org/industry/oil-gas-india", "India Brand Equity Foundation")

# Per driver: the move each rule reads from ("When ..."), the series of the world data store that shows it (Part 1's world_quotes_daily, through
# the tracker row of the same key in global_markets.SERIES; None when no market series shows the driver), a caveat that applies to every rule of the
# driver, and the sources.
DRIVER_NOTES = {
    "rbi-policy": dict(move="the RBI raises the repo rate", series=None,
                       note="A cut tends to work the other way. Banks pass changes on over months, faster on floating-rate loans than on deposits.",
                       sources=(RBI_PR, RBI_MPR)),
    "india-cpi": dict(move="India's consumer price inflation rises", series=None,
                      note="What matters is often why prices rise: food and fuel shocks reach households differently from broad price pressure.",
                      sources=(MOSPI, RBI_MPR)),
    "india-gdp": dict(move="India's GDP growth picks up", series=None,
                      note="GDP figures arrive about two months after the quarter and are revised later; spending surveys move first.",
                      sources=(MOSPI, RBI_AR)),
    "us-fed": dict(move="the US Federal Reserve raises rates", series="us2y",
                   note="What the Fed signals about future meetings often moves markets more than the decision itself. The 2-year US yield shows those expectations.",
                   sources=(FED_CAL, FED_OMO)),
    "crude-oil": dict(move="crude oil prices rise", series="brent",
                      note="India imports most of its crude, so the rupee moves the cost too. A fall tends to work the other way.",
                      sources=(PPAC_CRUDE, EIA_SPOT)),
    "rupee": dict(move="the rupee weakens against the dollar", series="usdinr",
                  note="Hedging delays the effect by one to four quarters for most exporters and importers. A stronger rupee tends to work the other way.",
                  sources=(FBIL, RBI_REF)),
    "fpi-flows": dict(move="foreign portfolio investors put more money into India", series=None,
                      note="Flows swing week to week; a lasting trend matters more than one day's figure.",
                      sources=(NSDL_FPI, SEBI_FPI)),
    "union-budget": dict(move="the Union Budget raises capital spending", series=None,
                         note="Orders follow the money with a lag: tenders, awards and execution spread over the year.",
                         sources=(BUDGET, SURVEY)),
    "monsoon": dict(move="the monsoon brings normal or above-normal rain", series=None,
                    note="Where and when the rain falls matters as much as the total. A weak monsoon tends to work the other way.",
                    sources=(IMD, IMD_PUNE)),
    "earnings-season": dict(move="listed companies report faster profit growth", series=None,
                            note="These are second-round effects: results move the businesses that serve other companies and investors.",
                            sources=(RBI_CORP, SEBI)),
    "geopolitical-shock": dict(move="a war, attack or sanctions shock hits a major region", series=None,
                               note="Most of the effect comes through oil, the dollar and risk appetite, and it often fades once supply routes settle.",
                               sources=(WB_CMO, EIA_STEO)),
    "sebi-rules": dict(move="SEBI tightens trading or product rules", series=None,
                       note="Rules usually take effect after a notice period, so the effect is spread over months.",
                       sources=(SEBI_CIRC, SEBI)),
    "us-yields": dict(move="US Treasury yields rise", series="us10y",
                      note="Higher US yields make dollar assets pay more; the effect on India runs mostly through flows and the rupee.",
                      sources=(H15, UST)),
    "broad-dollar": dict(move="the US dollar strengthens against other currencies", series="dxy",
                         note="The rupee usually weakens with a strong dollar, but by less than most emerging-market currencies.",
                         sources=(H10, FBIL)),
    "gas-lng": dict(move="natural gas and LNG prices rise", series=None,
                    note="Gas from Indian fields is priced by a government formula with a cap; imported LNG follows world prices.",
                    sources=(PPAC_GAS, EIA_GAS)),
    "gold": dict(move="the gold price rises", series="gold",
                 note="India imports almost all its gold, so the rupee price moves with both the dollar price and the rupee.",
                 sources=(GOLD, IBEF_GEMS)),
    "palm-oil": dict(move="palm and other edible oil prices rise", series=None,
                     note="India imports most of its edible oil; import duty changes can offset world price moves.",
                     sources=(WB_CMO, DFPD)),
    "base-metals": dict(move="copper, aluminium and zinc prices rise", series=None,
                        note="Contracts often reset for metal prices with a lag of a quarter, so the effect on costs arrives later than the price move.",
                        sources=(WB_CMO, MINES)),
    "china-steel": dict(move="China exports more low-priced steel", series=None,
                        note="Indian safeguard and anti-dumping duties can blunt the effect at home.",
                        sources=(STEEL, IBEF_STEEL)),
    "china-api": dict(move="China's supply of drug ingredients tightens or gets dearer", series=None,
                      note="India's production-linked incentive scheme for key starting materials is building local supply, so the dependence is changing.",
                      sources=(INVEST_PHARMA, IBEF_PHARMA)),
    "us-tariffs": dict(move="the United States raises tariffs on Indian goods", series=None,
                       note="Tariffs reach exporters through orders and prices; services such as IT are not tariffed.",
                       sources=(USTR, FEDREG)),
    "eu-cbam": dict(move="the EU's carbon border charge rises or covers more goods", series=None,
                    note="The charge depends on the carbon in each shipment, so cleaner plants pay less.",
                    sources=(CBAM, CBAM_REG)),
    "shipping-chokepoints": dict(move="shipping through the Red Sea or the Strait of Hormuz is disrupted", series=None,
                                 note="Ships reroute around Africa, adding about two weeks to Europe-bound voyages; the effect fades as routes reopen.",
                                 sources=(PORTWATCH, UNCTAD)),
    "usfda": dict(move="the USFDA issues more warning letters or import alerts on Indian plants", series=None,
                  note="Each action applies to named plants, so the effect is company-specific; approvals tend to work the other way.",
                  sources=(FDA_IA, FDA_WL)),
    "it-peers": dict(move="global IT service companies guide to stronger client spending", series=None,
                     note="Global peers report before most Indian IT companies, so their guidance is an early read of the same clients' budgets.",
                     sources=(ACN, IBEF_IT)),
    "ai-capex": dict(move="spending on AI chips and data centres rises", series=None,
                     note="The same trend creates new work and automates old work, so the net effect on IT services is still debated.",
                     sources=(MSFT, NASSCOM)),
    "opec": dict(move="OPEC+ cuts output", series="brent",
                 note="The effect runs through the crude price; members do not always produce what they agree to.",
                 sources=(EIA_OPEC, EIA_STEO)),
}


def R(driver, channel, level, name, effect, tends, why, strength="moderate", caveat=""):
    return dict(driver=driver, channel=channel, level=level, name=name, effect=effect, tends=tends, why=why, strength=strength, caveat=caveat)


T, H, M = "tailwind", "headwind", "mixed"

RULES = (
    # ---------------------------------------------------------------- RBI policy
    R("rbi-policy", "borrowing-cost", I, "Realty", H, "see home-loan demand cool as monthly payments rise",
      "Most home loans float with the repo rate, so a hike raises buyers' monthly payments.", "strong"),
    R("rbi-policy", "interest-margin", I, "Banks", M, "see lending margins widen at first and narrow later",
      "Floating-rate loans reprice within weeks, while deposits reprice only as they renew.", "moderate"),
    R("rbi-policy", "borrowing-cost", I, "Finance", H, "pay more on their own borrowing",
      "Non-bank lenders fund themselves with bank loans and bonds, which cost more after a hike.", "strong"),
    R("rbi-policy", "domestic-demand", I, "Automobiles", H, "see loan-financed vehicle sales slow",
      "Most cars and two-wheelers are bought on loans, which cost more after a hike.", "moderate"),
    R("rbi-policy", "borrowing-cost", S, "Power", H, "pay more interest on project debt",
      "Power plants and grids are built largely on borrowed money, so interest is a large cost.", "moderate"),
    # ---------------------------------------------------------------- India CPI
    R("india-cpi", "domestic-demand", S, "Fast Moving Consumer Goods", H, "see volume growth slow as households stretch budgets",
      "Dearer food and fuel leave less to spend on branded goods, most visibly in villages.", "moderate"),
    R("india-cpi", "borrowing-cost", I, "Realty", H, "face a lower chance of cheaper home loans",
      "Inflation above the RBI's 4% target makes a rate cut less likely and a hike more likely.", "weak"),
    R("india-cpi", "domestic-demand", I, "Retailing", H, "see discretionary spending slow",
      "Households cut back on clothes, eating out and gadgets before essentials.", "moderate"),
    R("india-cpi", "realisation", I, "Agricultural Food & other Products", T, "get higher prices for farm produce",
      "Food is the largest part of India's CPI, so a rise often reflects dearer crops and edible oils.", "weak"),
    # ---------------------------------------------------------------- India GDP
    R("india-gdp", "domestic-demand", I, "Banks", T, "see loan growth pick up",
      "Faster growth lifts borrowing by companies and households.", "moderate"),
    R("india-gdp", "domestic-demand", I, "Cement & Cement Products", T, "see stronger demand from building and infrastructure",
      "Construction grows with the economy, and cement goes into almost all of it.", "moderate"),
    R("india-gdp", "domestic-demand", S, "Capital Goods", T, "see more orders as companies add capacity",
      "Firms build new plants and order machines when demand for their products grows.", "moderate"),
    R("india-gdp", "domestic-demand", S, "Automobile and Auto Components", T, "see vehicle sales rise with incomes",
      "Vehicles are a large purchase that households and fleets make when incomes grow.", "moderate"),
    # ---------------------------------------------------------------- US Fed
    R("us-fed", "flows", I, "Banks", H, "see foreign money move out of their shares",
      "Higher US rates make dollar assets pay more, and large private banks are among the most foreign-owned Indian shares.", "moderate"),
    R("us-fed", "export-earnings", I, "IT - Software", T, "earn more rupees per dollar of revenue",
      "A Fed hike usually lifts the dollar, and IT companies earn most of their revenue in dollars.", "moderate"),
    R("us-fed", "borrowing-cost", I, "Finance", H, "pay more on loans raised abroad",
      "Some Indian lenders borrow in dollars, and those loans reprice with US rates.", "weak"),
    # ---------------------------------------------------------------- crude oil
    R("crude-oil", "input-cost", B, "Paints", H, "face higher raw-material costs",
      "Monomers, solvents and other paint inputs are made from crude oil.", "strong"),
    R("crude-oil", "input-cost", B, "Tyres & Rubber Products", H, "face higher raw-material costs",
      "Synthetic rubber, carbon black and nylon cord are all made from crude oil.", "strong"),
    R("crude-oil", "input-cost", B, "Airline", H, "pay more for jet fuel",
      "Jet fuel is an airline's largest single cost and is priced off crude.", "strong"),
    R("crude-oil", "realisation", B, "Oil Exploration & Production", T, "realise more for the oil they produce",
      "Crude from Indian fields is sold at prices linked to world benchmarks.", "strong",
      "Windfall taxes and gas price caps can limit the gain."),
    R("crude-oil", "input-cost", B, "Refineries & Marketing", M, "see fuel-retailing margins squeezed when pump prices are not raised",
      "They pay world prices for crude, but petrol and diesel prices are revised slowly and under government influence.", "strong"),
    R("crude-oil", "input-cost", I, "Chemicals & Petrochemicals", H, "face higher feedstock costs",
      "Many chemicals start from naphtha and other oil products.", "moderate"),
    R("crude-oil", "input-cost", B, "Road Transport", H, "pay more for diesel",
      "Diesel is the largest running cost of a truck or bus fleet.", "moderate"),
    R("crude-oil", "input-cost", I, "Cement & Cement Products", H, "face higher power, fuel and freight costs",
      "Kilns burn pet coke and fuel oil, and cement travels to buyers by diesel truck.", "moderate",
      "Pet coke follows coal as well as crude, so the link is partial."),
    R("crude-oil", "domestic-demand", B, "2/3 Wheelers", H, "see demand soften when pump prices go up",
      "Petrol is the main running cost of a scooter or motorcycle, and many buyers watch it closely.", "weak",
      "Pump prices in India change slowly, so this shows only when retail prices are raised."),
    # ---------------------------------------------------------------- rupee
    R("rupee", "export-earnings", I, "IT - Software", T, "earn more rupees for each dollar billed",
      "Indian IT companies bill most clients in dollars, euros and pounds.", "strong"),
    R("rupee", "export-earnings", I, "Pharmaceuticals & Biotechnology", T, "earn more rupees from export sales",
      "Generic medicines sold in the US and other markets are priced in dollars.", "moderate"),
    R("rupee", "export-earnings", I, "Textiles & Apparels", T, "earn more rupees from exports",
      "Garment and home-textile exports are priced in dollars and euros.", "moderate"),
    R("rupee", "import-bill", I, "IT - Hardware", H, "pay more for imported parts",
      "Most electronic components are imported and priced in dollars.", "strong"),
    R("rupee", "import-bill", B, "Gems, Jewellery And Watches", M, "pay more for imported gold, which is usually passed on at the counter",
      "India imports almost all its gold, priced in dollars.", "moderate"),
    R("rupee", "import-bill", B, "Airline", H, "pay more for leases, maintenance and fuel",
      "Aircraft leases, engine maintenance and jet fuel are priced in dollars.", "strong"),
    R("rupee", "import-bill", B, "Refineries & Marketing", H, "pay more rupees for the same barrel of crude",
      "Crude is bought in dollars, and India imports most of what it refines.", "strong"),
    # ---------------------------------------------------------------- FPI flows
    R("fpi-flows", "flows", I, "Banks", T, "see more foreign money come into their shares",
      "Large private banks are among the most foreign-owned Indian shares.", "moderate"),
    R("fpi-flows", "flows", I, "Capital Markets", T, "see higher trading volumes and fund-raising",
      "Exchanges, brokers and depositories earn from market activity, which rises when money comes in.", "moderate"),
    R("fpi-flows", "export-earnings", I, "IT - Software", H, "earn fewer rupees per dollar billed",
      "Large inflows tend to lift the rupee, and IT companies bill mostly in dollars.", "weak"),
    R("fpi-flows", "flows", I, "Finance", T, "find it easier to raise money in bond and share markets",
      "Foreign investors put money into Indian corporate bonds and new share issues.", "moderate"),
    # ---------------------------------------------------------------- Union Budget
    R("union-budget", "domestic-demand", I, "Construction", T, "see more road, rail and building orders",
      "Public capital spending is paid out largely as construction contracts.", "strong"),
    R("union-budget", "domestic-demand", I, "Cement & Cement Products", T, "see more demand from public projects",
      "Roads, railways and housing schemes use large amounts of cement.", "moderate"),
    R("union-budget", "domestic-demand", B, "Railway Wagons", T, "see more railway orders",
      "Indian Railways buys wagons and coaches from its capital budget.", "moderate"),
    R("union-budget", "domestic-demand", I, "Aerospace & Defense", T, "see more defence orders when the capital outlay for defence rises",
      "The defence ministry's capital budget pays for equipment, much of it ordered from Indian makers.", "moderate"),
    R("union-budget", "domestic-demand", B, "Iron & Steel", T, "see more demand from public projects",
      "Bridges, rail lines and buildings use large amounts of steel.", "moderate"),
    R("union-budget", "borrowing-cost", I, "Banks", M, "face higher bond yields if government borrowing rises with the spending",
      "More government borrowing can push up yields, which lowers the value of the bonds banks own.", "weak"),
    # ---------------------------------------------------------------- monsoon
    R("monsoon", "domestic-demand", B, "Tractors", T, "see more tractor sales",
      "Farm incomes rise with a good harvest, and a tractor is often the first large purchase.", "strong"),
    R("monsoon", "domestic-demand", B, "2/3 Wheelers", T, "see stronger rural sales",
      "Two-wheelers are the most common vehicle bought in villages.", "moderate"),
    R("monsoon", "domestic-demand", B, "Fertilizers", T, "see higher fertiliser volumes",
      "More land is sown when rain is good, and it needs more fertiliser.", "moderate"),
    R("monsoon", "domestic-demand", B, "Pesticides & Agrochemicals", T, "see higher crop-protection volumes",
      "Good rain means more planted area and more spraying.", "moderate"),
    R("monsoon", "domestic-demand", S, "Fast Moving Consumer Goods", T, "see rural demand pick up",
      "Villages account for a large share of soap, biscuit and tea sales.", "moderate"),
    R("monsoon", "input-cost", B, "Sugar", M, "get more cane to crush, though sugar prices can soften",
      "A good monsoon raises cane output, which lifts volumes but can pull prices down.", "weak"),
    # ---------------------------------------------------------------- earnings season
    R("earnings-season", "flows", I, "Capital Markets", T, "see more trading and fund inflows",
      "Results weeks bring heavier trading, and steady profit growth draws money into funds.", "weak"),
    R("earnings-season", "domestic-demand", I, "Banks", T, "see fewer loans go bad",
      "Companies with rising profits repay on time.", "moderate"),
    R("earnings-season", "domestic-demand", S, "Capital Goods", T, "see more orders as companies plan new capacity",
      "Profitable companies spend more on plants and machines.", "weak"),
    # ---------------------------------------------------------------- geopolitical shock
    R("geopolitical-shock", "import-bill", B, "Refineries & Marketing", H, "pay more for crude when oil prices jump",
      "Conflicts near oil producers or shipping lanes push crude prices up quickly.", "moderate"),
    R("geopolitical-shock", "domestic-demand", I, "Aerospace & Defense", T, "see more defence orders over time",
      "Conflicts lead governments to raise defence budgets and to order more from local makers.", "moderate"),
    R("geopolitical-shock", "flows", S, "Financial Services", H, "see foreign money leave as investors look for safety",
      "In a shock, global investors move money out of emerging markets into the dollar and gold.", "moderate"),
    R("geopolitical-shock", "freight", B, "Shipping", T, "earn higher freight rates when routes are disrupted",
      "Longer routes tie up ships, so fewer are free and charter rates rise.", "moderate"),
    R("geopolitical-shock", "domestic-demand", I, "Leisure Services", H, "see fewer foreign tourists and travel bookings",
      "Travel to and through affected regions falls, and some tourists stay away from the wider area.", "weak"),
    # ---------------------------------------------------------------- SEBI rules
    R("sebi-rules", "regulation", I, "Capital Markets", H, "see lower trading volumes and fee income",
      "Exchanges and brokers earn per trade, and tighter derivatives rules mean fewer trades.", "strong"),
    R("sebi-rules", "regulation", B, "Asset Management Company", M, "see changes in the fees they may charge",
      "SEBI caps the expense ratios of mutual funds, and changes to the cap move fund houses' income.", "moderate"),
    R("sebi-rules", "regulation", I, "Financial Technology (Fintech)", H, "face higher compliance costs",
      "New rules on investor money and data bring more checks and reporting.", "weak"),
    # ---------------------------------------------------------------- US yields
    R("us-yields", "flows", I, "Banks", H, "see foreign money move out of Indian shares and bonds",
      "Higher US yields make dollar assets pay more and draw money back to the US.", "moderate"),
    R("us-yields", "borrowing-cost", I, "Finance", H, "pay more as Indian bond yields tend to follow",
      "Indian long-term yields often move with US yields, which raises lenders' funding costs.", "weak"),
    R("us-yields", "export-earnings", I, "IT - Software", T, "earn more rupees as the dollar tends to strengthen",
      "Rising US yields usually lift the dollar, and IT companies bill mostly in dollars.", "weak"),
    # ---------------------------------------------------------------- broad dollar
    R("broad-dollar", "export-earnings", I, "IT - Software", T, "earn more rupees per dollar billed",
      "The rupee usually weakens when the dollar strengthens broadly.", "moderate"),
    R("broad-dollar", "realisation", S, "Metals & Mining", H, "see world metal prices soften",
      "Metals are priced in dollars, so a stronger dollar makes them dearer for other buyers and prices tend to ease.", "moderate"),
    R("broad-dollar", "flows", I, "Banks", H, "see foreign money leave emerging markets",
      "A strong dollar draws money back to US assets.", "moderate"),
    R("broad-dollar", "import-bill", I, "IT - Hardware", H, "pay more for imported components",
      "Electronic components are bought in dollars.", "moderate"),
    # ---------------------------------------------------------------- gas and LNG
    R("gas-lng", "input-cost", B, "LPG/CNG/PNG/LNG Supplier", H, "pay more for gas, passed on to customers with a lag",
      "City gas companies get part of their gas as imported LNG at world prices.", "strong",
      "Gas for homes and CNG comes partly from Indian fields at a government-set price."),
    R("gas-lng", "input-cost", B, "Fertilizers", M, "pay more for gas, though the subsidy absorbs most of it",
      "Urea is made from gas, and the government subsidy covers most changes in its cost.", "moderate"),
    R("gas-lng", "input-cost", B, "Ceramics", H, "pay more for kiln fuel",
      "Tiles and sanitaryware are fired in gas-heated kilns.", "moderate"),
    R("gas-lng", "input-cost", B, "Glass - Consumer", H, "pay more for furnace fuel",
      "Glass furnaces run on gas around the clock.", "moderate"),
    R("gas-lng", "realisation", B, "Oil Exploration & Production", T, "realise more for the gas they produce",
      "Gas from new and difficult fields is priced off world benchmarks.", "weak",
      "Gas from older fields follows a government formula with a cap."),
    # ---------------------------------------------------------------- gold
    R("gold", "realisation", B, "Gems, Jewellery And Watches", M, "see bigger bills but fewer grams bought",
      "Jewellers pass the gold price on, and buyers often spend the same amount on less gold.", "strong"),
    R("gold", "realisation", B, "Precious Metals", T, "realise more for their metal",
      "Their selling price follows the world price of gold and silver.", "moderate"),
    # ---------------------------------------------------------------- palm and edible oils
    R("palm-oil", "input-cost", B, "Edible Oil", M, "pay more for imported oil, passed on with a lag",
      "India imports most of its edible oil, and refiners reprice their packs every few weeks.", "strong"),
    R("palm-oil", "input-cost", B, "Personal Care", H, "face higher costs for soap inputs",
      "Palm oil and its derivatives are the main input for soaps.", "moderate"),
    R("palm-oil", "input-cost", B, "Packaged Foods", H, "pay more for frying and baking oil",
      "Biscuits, snacks and noodles use large amounts of palm oil.", "moderate"),
    R("palm-oil", "input-cost", B, "Diversified FMCG", H, "face higher costs for soaps and foods",
      "Large consumer companies use palm oil across soaps and packaged foods.", "moderate"),
    # ---------------------------------------------------------------- base metals
    R("base-metals", "realisation", B, "Aluminium", T, "realise more for their metal",
      "Aluminium prices in India are set off the London Metal Exchange.", "strong"),
    R("base-metals", "realisation", B, "Zinc", T, "realise more for their metal",
      "Zinc is priced off the London Metal Exchange.", "strong"),
    R("base-metals", "realisation", B, "Copper", M, "earn processing margins that move less than the metal price",
      "Indian copper makers mostly import concentrate and earn a margin for smelting and refining it.", "moderate"),
    R("base-metals", "input-cost", B, "Cables - Electricals", M, "pay more for copper and aluminium, usually passed on",
      "Metal is most of a cable's cost, and makers reprice often.", "moderate"),
    R("base-metals", "input-cost", B, "Household Appliances", H, "face higher costs for copper and steel",
      "Fans, air conditioners and refrigerators use copper wiring and coils.", "moderate"),
    R("base-metals", "input-cost", I, "Auto Components", H, "pay more for metal, recovered about a quarter later",
      "Most supply contracts with carmakers reset for metal prices with a lag.", "moderate"),
    # ---------------------------------------------------------------- China steel
    R("china-steel", "import-competition", B, "Iron & Steel", H, "see steel prices at home pushed down by cheaper imports",
      "Indian mills price against imports, and low-priced Chinese steel reaches India directly or through other countries.", "strong"),
    R("china-steel", "input-cost", I, "Automobiles", T, "pay less for steel",
      "Steel is one of the largest material costs of a vehicle.", "moderate"),
    R("china-steel", "input-cost", B, "Iron & Steel Products", T, "pay less for the steel they process",
      "Pipes, wires and fasteners are made from bought-in steel.", "moderate"),
    R("china-steel", "input-cost", I, "Construction", T, "pay less for steel on fixed-price contracts",
      "Steel is a large cost in bridges, buildings and plants.", "weak"),
    # ---------------------------------------------------------------- China API supply
    R("china-api", "input-cost", B, "Pharmaceuticals", H, "pay more for key starting materials and drug ingredients",
      "Indian formulation makers import a large share of their ingredients and intermediates from China.", "strong"),
    R("china-api", "realisation", B, "Specialty Chemicals", T, "see more orders from buyers looking for a second supplier",
      "Global buyers spread their supply across countries when China's supply is uncertain.", "weak"),
    # ---------------------------------------------------------------- US tariffs
    R("us-tariffs", "export-demand", I, "Textiles & Apparels", H, "see US orders slow or move to other countries",
      "The United States is the largest buyer of Indian garments and home textiles.", "strong"),
    R("us-tariffs", "export-demand", B, "Gems, Jewellery And Watches", H, "see fewer US orders for cut diamonds and jewellery",
      "The United States is a main market for India's cut diamonds and jewellery.", "strong"),
    R("us-tariffs", "export-demand", B, "Auto Components & Equipments", H, "see US orders slow",
      "Auto parts are among India's larger engineering exports to the United States.", "moderate"),
    R("us-tariffs", "export-demand", B, "Seafood", H, "see shrimp exports to the US slow",
      "The United States is the largest market for Indian shrimp.", "strong"),
    R("us-tariffs", "export-demand", I, "Pharmaceuticals & Biotechnology", M, "see little change unless medicines are included",
      "Generic medicines have often been left out of US tariff lists.", "weak"),
    # ---------------------------------------------------------------- EU CBAM
    R("eu-cbam", "regulation", B, "Iron & Steel", H, "pay a carbon charge on steel shipped to the EU",
      "CBAM covers steel, and most Indian steel is made in coal-based blast furnaces.", "strong"),
    R("eu-cbam", "regulation", B, "Aluminium", H, "pay a carbon charge on aluminium shipped to the EU",
      "CBAM covers aluminium, and Indian smelters run mostly on coal power.", "strong"),
    R("eu-cbam", "regulation", B, "Iron & Steel Products", H, "pay a carbon charge on pipes, wires and fasteners shipped to the EU",
      "CBAM also covers many products made from steel.", "moderate"),
    R("eu-cbam", "regulation", I, "Cement & Cement Products", H, "face a charge on any cement shipped to the EU",
      "Cement is covered, though India sends little of it to Europe.", "weak"),
    # ---------------------------------------------------------------- Red Sea and Hormuz
    R("shipping-chokepoints", "freight", B, "Shipping", T, "earn higher freight and charter rates",
      "Longer routes tie up ships, so fewer are free and rates rise.", "strong"),
    R("shipping-chokepoints", "freight", I, "Textiles & Apparels", H, "pay more and wait longer to ship to Europe and the US east coast",
      "Most of these exports go by container through the Red Sea.", "moderate"),
    R("shipping-chokepoints", "import-bill", B, "Refineries & Marketing", H, "pay more to bring in crude",
      "Much of India's crude comes from the Gulf through the Strait of Hormuz, and insurance and freight rise when it is at risk.", "strong"),
    R("shipping-chokepoints", "freight", B, "Specialty Chemicals", H, "pay more freight on imported inputs and on exports",
      "Chemical makers import inputs and export a large share of output by sea.", "weak"),
    R("shipping-chokepoints", "export-demand", B, "Other Agricultural Products", H, "see exports to West Asia delayed",
      "Rice and other farm exports to the Gulf travel through these routes.", "moderate"),
    # ---------------------------------------------------------------- USFDA
    R("usfda", "regulation", B, "Pharmaceuticals", H, "see US sales from flagged plants stop until they are cleared",
      "An import alert stops shipments from a plant to the US, and a warning letter delays new approvals from it.", "strong"),
    R("usfda", "regulation", B, "Biotechnology", H, "see US launches from flagged plants delayed",
      "The FDA inspects biologics plants before approving products made there.", "moderate"),
    # ---------------------------------------------------------------- global IT peers
    R("it-peers", "export-demand", I, "IT - Software", T, "see more deal wins and faster revenue growth",
      "Indian IT companies serve the same clients as Accenture and Cognizant.", "strong"),
    R("it-peers", "export-demand", I, "IT - Services", T, "see more outsourced work",
      "Process outsourcing budgets follow the same client spending cycles.", "moderate"),
    R("it-peers", "domestic-demand", B, "Real Estate Investment Trusts (REITs)", T, "see more office leasing from technology companies",
      "Technology firms lease a large share of India's office space.", "weak"),
    # ---------------------------------------------------------------- AI capex
    R("ai-capex", "export-demand", I, "IT - Software", M, "win new AI work while some routine work is automated",
      "Clients spend on AI projects but also use AI to need fewer people for testing and support.", "moderate"),
    R("ai-capex", "domestic-demand", B, "Heavy Electrical Equipment", T, "see more orders for transformers and switchgear",
      "Data centres need large power connections inside their buildings and on the grid.", "moderate"),
    R("ai-capex", "domestic-demand", B, "Cables - Electricals", T, "see more demand for power and data cables",
      "Data centres use large amounts of cabling.", "weak"),
    R("ai-capex", "domestic-demand", I, "Power", T, "see more power demand from data centres",
      "Data centres run around the clock and draw large, steady loads.", "weak"),
    # ---------------------------------------------------------------- OPEC+
    R("opec", "realisation", B, "Oil Exploration & Production", T, "realise more as crude prices tend to rise",
      "Indian crude is sold at prices linked to world benchmarks.", "moderate"),
    R("opec", "import-bill", B, "Refineries & Marketing", H, "pay more for crude imports",
      "Most of India's crude is imported, much of it from OPEC members.", "moderate"),
    R("opec", "input-cost", B, "Airline", H, "pay more for jet fuel",
      "Jet fuel follows crude prices.", "moderate"),
    R("opec", "input-cost", B, "Paints", H, "face higher raw-material costs",
      "Paint inputs are made from crude oil.", "weak"),
)


def C(driver, channel, symbol, effect, tends, why, basis, sources, strength="moderate", caveat=""):
    return dict(driver=driver, channel=channel, symbol=symbol, effect=effect, tends=tends, why=why, basis=basis, sources=tuple(sources),
                strength=strength, caveat=caveat)


# Company notes (decision D43): where FinLit holds the fact, a company whose business differs from its industry's usual one. Each names its own
# source. Shown under its driver, beside the rule of its industry.
COMPANY_RULES = (
    C("rupee", "export-earnings", "TMPV", T, "report more rupees from Jaguar Land Rover's sales abroad",
      "Jaguar Land Rover sells mostly in the UK, Europe, the US and China, so its earnings are counted in pounds and dollars.", "overseas",
      (src("Tata Motors investor relations: annual reports", "https://www.tatamotors.com/investors/", "Tata Motors"),)),
    C("rupee", "export-earnings", "HINDALCO", T, "report more rupees from Novelis, its overseas aluminium business",
      "Novelis rolls aluminium in North America, Europe, Brazil and Asia and earns in dollars and euros.", "overseas",
      (src("Hindalco investor relations: annual reports", "https://www.hindalco.com/investors", "Hindalco Industries"),)),
    C("gold", "realisation", "MUTHOOTFIN", T, "see the value of pledged gold rise, which supports larger loans",
      "Muthoot Finance lends mostly against gold jewellery, and the loan it can give follows the gold price.", "business",
      (GOLD, src("Gold loans: RBI directions on loan-to-value", "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx", "Reserve Bank of India"))),
    C("gold", "realisation", "MANAPPURAM", T, "see the value of pledged gold rise, which supports larger loans",
      "Manappuram Finance lends mostly against gold jewellery, and the loan it can give follows the gold price.", "business",
      (src("Manappuram Finance investor relations", "https://www.manappuram.com/investors", "Manappuram Finance"),)),
    C("crude-oil", "realisation", "RELIANCE", M, "see refining margins move with world product prices more than with pump prices",
      "Reliance exports a large share of the fuel it refines, so retail price revisions in India matter less than for state-owned refiners.", "exporter",
      (src("Reliance Industries: investor information", "https://www.reliance.com/", "Reliance Industries"), IBEF_OIL)),
    C("us-tariffs", "export-demand", "WELSPUNLIV", H, "see orders from US retailers slow",
      "Welspun Living sells a large share of its towels and bed linen to retailers in the United States.", "exporter",
      (src("Welspun Living: company information", "https://www.welspunliving.com/", "Welspun Living"),), "strong"),
    C("china-api", "realisation", "DIVISLAB", M, "see more orders from buyers looking beyond China, while some of its own inputs get dearer",
      "Divi's Laboratories makes drug ingredients for global drug makers and competes with Chinese suppliers.", "business",
      (src("Divi's Laboratories: company information", "https://www.divislabs.com/", "Divi's Laboratories"), INVEST_PHARMA)),
    C("eu-cbam", "regulation", "TATASTEEL", M, "supply EU customers from its Dutch plant without the charge, while steel shipped from India pays it",
      "Tata Steel owns a steelworks in the Netherlands, which sits inside the EU's carbon border.", "overseas",
      (src("Tata Steel investor relations", "https://www.tatasteel.com/investors/", "Tata Steel"), CBAM)),
)
