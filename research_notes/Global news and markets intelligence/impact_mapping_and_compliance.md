# Mapping global news events to Indian sectors and companies: methods, evidence and SEBI limits (for FinLit Ventures' "impact engine")

Scope note: researched 6 Dec 2026. Items dated before 2023 are marked **[older]**. SEBI regulation text below was read directly from SEBI's own consolidated PDFs (RA Regulations amended up to 10 Oct 2026; IA Regulations amended up to 25 Nov 2025; Intermediaries Regulations amended up to 10 Oct 2026). Most market-reaction figures come from Indian business press. They are reported raw price moves, not abnormal returns, unless the note says otherwise.

---

## 1. Transmission channels from world events to Indian equities (documented examples and sectors hit)

### Takeaway
About ten channels recur: crude, the rupee and US demand, US rates and FPI flows, China (dumping and input dependence), tariffs and trade remedies, other commodities, freight, AI/tech capex, geopolitics, and peer read-through and regulators. Each has documented Indian episodes with a sign that is usually predictable. Size varies a lot between episodes. The same event often moves sectors in opposite directions: crude up hurts OMCs, paints, tyres and airlines but helps upstream. That is why the engine must map the channel and the exposure, not general "sentiment".

### Cited Findings

#### Crude oil (OMCs, paints, tyres, aviation, chemicals, upstream ONGC/Oil India; macro via CAD, inflation, rupee)
- RBI rule of thumb **[older, 2019]**: a US$10/bbl rise adds about US$12.5 bn to the current account deficit, roughly 43 bps of GDP. It adds about 49 bps to headline CPI (24 bps direct, 26 bps indirect). If the government absorbs it instead, it adds about 43 bps to the fiscal deficit. Estimated at crude around $65 — [RBI Mint Street Memo No. 17](https://www.rbi.org.in/scripts/msm_mintstreetmemos17.aspx); [Business Standard, Jan 2019](https://business-standard.com/article/economy-policy/every-10-per-barrel-hike-in-oil-price-raises-cpi-by-0-49-says-study-119010600631_1.html). Newer private estimates (ICRA about 0.3% of GDP, SBI Research about 36 bps per $10/bbl) are lower. They were reported only in secondary 2026 press, and I did not open the primary reports — [Upstox explainer, 2026](https://upstox.com/news/personal-finance/latest-updates/what-a-10-per-barrel-rise-in-crude-oil-prices-means-for-inflation-loans-and-your-daily-budget/article-190620).
- RBI Working Paper 01/2023 (Sahoo, Shrivastava, Anthony, Sonna), "Measuring Contagion Effects of Crude Oil Prices on Sectoral Stock Price Indices in India":
  - Data: daily Brent and 10 sector indices, Jan 2007 to Dec 2020 (3,632 days). Method: extreme value theory (GPD, 95th-percentile thresholds) plus a multinomial logit, with controls for INR-USD, the 10-year G-sec and SMB.
  - All 10 sectors correlate positively with Brent (0.11–0.20).
  - Basic Materials and Commodities show the most positive co-exceedances. Financial Services, Metals, Commodities and Basic Materials show the most negative ones. IT, FMCG and Consumer Durables are least affected.
  - Oil & Gas has fewer co-exceedances than expected, partly because of administered fuel pricing.
  - Higher oil volatility raises the probability of extreme moves in three or more sectors at once.
  - The authors caution that this measures co-occurrence of extremes, not the size or sign of each sector's response, and that thresholds are time-invariant — [RBI WP 01/2023](https://rbi.org.in/Scripts/PublicationsView.aspx?id=21626).
- An RBI Bulletin article (June 2023) on OPEC supply announcements found that the Indian crude basket, sectoral stock prices and bond yields react immediately to OPEC decisions — [RBI Bulletin (search-result URL; article not opened)](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=21864).
- 2026 episode: West Asia conflict and the Strait of Hormuz closure (RBI "State of the Economy", 23 Mar 2026):
  - Brent went from US$78 to US$112.2 in March, with an intraday peak of US$119.5 on 9 March.
  - Late February brought a broad sell-off across all sectors. India VIX reached 22.8 on 20 Mar, up 66.5% from end-February.
  - FPIs took out US$10.8 bn in March (through 18 Mar). The rupee came under depreciation pressure. The 10-year G-sec rose from 6.68% to 6.74%.
  - Aluminium surged on Middle East smelter force majeure, urea rose sharply, LNG supply was disrupted, and ATF, gasoline and LPG spiked on refinery outages — [RBI Bulletin, Mar 2026](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24043).
  - Later bulletins: markets partly recovered in April on a temporary ceasefire. Brent fell below US$80 after a peace deal in the third week of June 2026 — [RBI Bulletin series 2026 (search summary)](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24109).
- Input-cost shares that set company-level sensitivity (business press; figures vary by year and source):
  - Paints: crude derivatives are reported at 25–40% of raw materials (some sources say over 60%). Imported TiO2 is about 25% of raw-material cost.
  - Tyres: crude derivatives are about 55% of the raw-material basket and natural rubber about 33%. Raw materials are close to 70% of tyre cost.
  - Airlines: ATF is described as by far the largest cost head. I found no verified percentage.
  - Sources: [Upstox on paint stocks](https://upstox.com/news/market-news/stocks/asian-paints-berger-indigo-paints-can-paint-stocks-weather-crude-price-fluctuations/article-194560/); [Business Standard 2020, paints](https://www.business-standard.com/article/companies/paint-companies-better-placed-to-tackle-higher-crude-prices-say-experts-120113000998_1.html) **[older]**; [Business Today, Mar 2026, tyres](https://www.businesstoday.in/amp/latest/economy/story/crude-oil-price-hike-sparks-double-whammy-for-tyre-companies-519917-2026-03-10); [Business Standard 2021, tyres](https://www.business-standard.com/article/companies/amid-rise-in-raw-material-costs-margin-pressures-to-weigh-on-tyre-stocks-121050601115_1.html) **[older]**; [Business Standard 2024, crude and corporate margins](https://www.business-standard.com/industry/news/crude-oil-threat-to-corporate-margins-in-india-124041100853_1.html).

#### USD/INR and US demand (IT services, pharma generics, specialty chemicals, textiles)
- IT services rule of thumb:
  - About 20–25 bps of EBIT margin per 1% rupee depreciation (2019) **[older]** — [Business Standard, 2019](https://business-standard.com/amp/article/companies/rupee-fall-may-not-prop-up-margins-of-it-cos-attrition-pricing-to-weigh-119091100547_1.html).
  - A reported Nomura estimate: about 30 bps margin and about 1.5% EPS per 1% depreciation. Nomura added that the gain is often reinvested for growth rather than kept as margin — [Deccan Herald report (attribution taken from the search snippet)](https://www.deccanherald.com/amp/story/business%2Ffalling-rupee-to-help-it-companies-earnings-report-3413015).
  - In a 2026 appreciation scenario, analysts put the drag at 50–70 bps for IT services and 60–110 bps for ER&D. The hit is larger for firms with a higher offshore delivery share. Analysts warned not to add the EPS sensitivity on top of the margin sensitivity — [Bajaj Broking](https://www.bajajbroking.in/share-market-news/rising-rupee-indian-it-firms-face-potential-margin-pressure-of-up-to-110-bps).
- US demand read-through from global peers (Accenture), with both signs observed:
  - March 2024: Accenture cut guidance and Indian IT fell up to 4–6% intraday. The headline says up to 4% and the body says up to 6% — [Business Standard, Mar 2024](https://business-standard.com/markets/news/it-shares-sink-as-accenture-cuts-guidance-tcs-infosys-hcl-fall-up-to-4-124032200185_1.html).
  - June 2026: Accenture cut its FY26 outlook. Infosys ADR fell about 10% and Wipro ADR about 4% overnight — [Business Today, Jun 2026](https://www.businesstoday.in/amp/markets/stocks/story/infosys-tcs-hcl-tech-shares-why-accentures-softer-guidance-is-alarm-bell-for-indian-it-investors-537937-2026-06-19).
  - October 2026: Accenture beat estimates. Infosys ADR rose about 8% the previous week, but analysts read the FY27 guide as a slower organic environment — [Business Today, Oct 2026](https://www.businesstoday.in/markets/stocks/story/tcs-infosys-hcl-tech-wipro-techm-3-takeaways-from-accentures-q4-results-top-picks-559576-2026-10-05).
  - September 2025: results were called neutral for Indian IT — [Business Standard, Sep 2025](https://www.business-standard.com/amp/markets/news/explained-accenture-q4-beats-estimates-but-indian-it-stocks-outlook-stays-tepid-125092600270_1.html).

#### Semiconductors / AI capex and AI disruption (IT services, EMS)
- February 2026: AI-disruption fears, linked in reports partly to Anthropic's automation push and its move into automating legal services, plus weak Gartner guidance.
  - Nifty IT fell 5.51% on 12 Feb and about 14% in February by 13 Feb, a nine-month low and the worst week in more than 10 months.
  - About US$50 bn of IT market value was lost in February, rising to US$68.6 bn by 25 Feb. FPIs sold IT while buying Indian equities overall.
  - Sources: [Reuters via Yahoo Finance](https://finance.yahoo.com/news/ai-fears-wipe-50-billion-043748743.html); [Reuters via Yahoo, $68.6 bn](https://finance.yahoo.com/news/indian-shares-trail-regional-peers-032238530.html); [Business Today, 12 Feb 2026](https://www.businesstoday.in/markets/stocks/story/nifty-it-crashes-over-5-as-ai-disruption-us-rate-cut-concerns-515910-2026-02-12).
  - The RBI's March 2026 bulletin also notes the second-half-February correction was "led by selling of IT stocks" — [RBI Bulletin, Mar 2026](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24043).
  - Counterview: CLSA argued AI is being absorbed as an incremental efficiency tool — [same Reuters/Yahoo coverage](https://finance.yahoo.com/news/ai-fears-wipe-50-billion-043748743.html).
- EMS (electronics manufacturing services) or semiconductor-capex sensitivity for Indian EMS firms: I found no quantified source. See Gaps.

#### US Fed rates, yields and the dollar (FPI flows, banks, NBFCs, real estate)
- An RBI Bulletin study using a sign-restricted VAR finds that US policy surprises strongly influence Indian output and inflation. After 2008 the effect is smaller and less persistent, and US policy uncertainty spills over — [RBI Bulletin (search summary)](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=21604).
- RBI Occasional Paper **[older, 2017]**: the liquidity channel from advanced-economy easing to Indian portfolio flows is stronger than the portfolio-balance or confidence channels — [RBI Occasional Paper](https://rbi.org.in/Scripts/bs_viewcontent.aspx?Id=3519).
- BIS paper (Banerjee & Mohanty): Indian non-financial firms borrow increasingly in USD, so US tightening that weakens the rupee can be contractionary — [Central Banking summary](https://www.centralbanking.com/central-banks/monetary-policy/international/7838801/rbi-faces-dilemma-from-us-policy-spillovers-bis-paper).
- The February 2026 Nifty IT fall was also attributed in part to "weaker US rate-cut hopes" — [Business Today, Feb 2026](https://www.businesstoday.in/markets/stocks/story/nifty-it-crashes-over-5-as-ai-disruption-us-rate-cut-concerns-515910-2026-02-12).

#### China (steel dumping, API/KSM pharma inputs, metals)
- Pharma inputs:
  - India imported US$7.4 bn of APIs in 2025. China's share across the top categories was 65–86%: 76.4% for nitrogen heterocyclics and 86.1% for antibiotics — [NITI Aayog Trade Watch via Upstox](https://upstox.com/news/business-news/latest-updates/india-s-pharma-china-problem-isn-t-over-niti-aayog-flags-heavy-api-dependence/article-195889/).
  - China's share by value went from about 68% in FY20 to about 72% in FY24 (government reply to Parliament) — [Business Today, Jul 2025](https://www.businesstoday.in/industry/story/domestic-api-production-has-begun-but-imports-still-high-govt-tells-house-486671-2025-07-28).
  - About 73% of Indian companies' API imports came from China in H1 FY2026 — [ICRA](https://www.icra.in/Media/GetNewsFile/24508).
  - There is near-100% dependence for about 25–35 HS-coded inputs — [BioSpectrum](https://www.biospectrumindia.com/features/73/27722/india-inching-towards-api-self-reliance-.html).
- Steel trade defence:
  - A 12% provisional safeguard duty applied for 200 days from 21 Apr 2025 and expired 7 Nov.
  - DGTR's final findings (16 Aug 2025) recommended 12%, 11.5% and 11% over three years. The duty was imposed around 30–31 Dec 2025 on flat products. China was covered in all five categories, and stainless and specialty steel were excluded — [S&P Global](https://www.spglobal.com/commodity-insights/en/news-research/latest-news/metals/081825-indias-dgtr-recommends-3-year-safeguard-duty-on-steel-flat-products); [Business Today, 31 Dec 2025](https://www.businesstoday.in/latest/economy/story/india-rolls-out-three-year-steel-duty-of-11-12-amid-china-imports-surge-508783-2025-12-31).
  - GTRI argued it protects a few large producers at the cost of user industries such as auto, engineering and construction. That makes it a two-sided channel — [Tribune/GTRI](https://www.tribuneindia.com/news/business/safeguard-import-duties-on-steel-could-cripple-auto-engineering-and-construction-sectors-gtri).

#### Tariffs and trade policy (US 2025–26, EU CBAM)
- US tariff of 50% from 27 Aug 2025 (25% reciprocal plus a 25% penalty for buying Russian oil):
  - Hardest hit: textiles and apparel, gems and jewellery, shrimp and seafood, carpets, organic chemicals.
  - Exempt or minimal: pharmaceuticals (US$9.8 bn), smartphones (US$10.6 bn) and petroleum products (US$4.1 bn).
  - Scope estimates differ: Commerce Ministry about US$48.2 bn of exports, GTRI about US$60.2 bn (66%) — [Al Jazeera, 27 Aug 2025](https://aljazeera.com/economy/2025/8/27/trumps-india-tariffs-take-effect-which-sector-will-be-hit-whats-exempt); [Business Today, 26 Aug 2025](https://www.businesstoday.in/india/story/us-tariffs-on-india-from-august-27-exports-worth-48-bn-to-be-hit-says-commerce-ministry-heres-a-list-of-affected-sectors-491178-2025-08-26); [Tribune/GTRI](https://www.tribuneindia.com/news/business/textile-sea-foods-and-organic-chemical-will-be-severely-impacted-because-of-50-tariff-gtri).
- February 2026 US–India deal: tariffs cut from 50% to 18%, with the 25% Russia-oil penalty dropped, in exchange for India lowering barriers and stopping Russian oil purchases. It was described as an interim framework with details to follow — [White House fact sheet, Feb 2026](https://www.whitehouse.gov/fact-sheets/2026/02/fact-sheet-the-united-states-and-india-announce-historic-trade-deal); [Al Jazeera, 2 Feb 2026](https://www.aljazeera.com/economy/2026/2/2/trump-to-slash-us-tariffs-on-india-from-50-percent-to-18-percent).
- EU CBAM: the definitive (paying) phase began 1 Jan 2026.
  - GTRI estimates Indian steel and aluminium exporters may have to cut prices 15–22% to the EU. BF-BOF steel and coal-power aluminium are worst placed.
  - EU default emission values are 30–80% above actual emissions.
  - Steel and aluminium exports to the EU had already fallen 24.4% in FY25 — [SteelOrbis/GTRI](https://www.steelorbis.com/steel-news/latest-news/gtri-eus-cbam-effective-january-1-likely-to-force-indian-steel-exporters-to-cut-prices-by-15-22-1427205.htm); [Business Standard](https://www.business-standard.com/industry/news/cbam-may-force-steel-aluminium-firms-cut-prices-gtri-125123101012_1.html).

#### Commodities (gold, edible oil, fertiliser inputs)
- Gold → gold-loan NBFCs:
  - Higher gold prices raise collateral value and loanable amounts. NBFC gold-loan AUM was about ₹2.4 lakh crore in June 2025, up about 41% YoY — [Angel One](https://www.angelone.in/news/economy/gold-loan-sector-grows-42-as-high-gold-prices-and-rising-demand-fuel-expansion); [Business Today/CRISIL, Jan 2026](https://www.businesstoday.in/personal-finance/banking/story/gold-price-rally-secured-credit-demand-to-lift-nbfc-gold-loan-aum-crisil-512457-2026-01-22).
  - Muthoot was up about 82% and Manappuram about 65% in 2025 by late December, against about 9% for the Sensex — [Business Standard, Dec 2025](https://www.business-standard.com/markets/news/manappuram-muthoot-zoom-up-to-82-in-2025-what-s-driving-gold-financiers-125122400294_1.html).
  - Jeweller (Titan) sensitivity was not found. See Gaps.
- Edible oil → FMCG:
  - India imports more than half (60–70% by some estimates) of its vegetable oil, mostly palm from Indonesia and Malaysia — [Business Standard, Sep 2024](https://business-standard.com/markets/stock-market-news/sharp-import-duty-hike-likely-to-impact-margins-of-consumer-majors-124091701126_1.html).
  - One analyst estimate: a 10% palm-oil move hits FMCG margins by about 60–80 bps before price action, and soaps are the most exposed — [The Core](https://www.thecore.in/business/fmcg-margin-pressure-india-palm-oil-crisis-2025-2027-hul-gcpl-analysis-863495).
  - July 2026: Reuters reported FMCG Q1 margin pressure from palm oil and packaging — [MPOB/Reuters](https://prestasisawit.mpob.gov.my/en/palmnews/news/39718).
- Fertiliser inputs: the 2026 Middle East disruption drove urea prices up sharply. The Red Sea crisis (2024) flagged fertilisers as among the most affected — [RBI Bulletin, Mar 2026](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=24043); [Republic/CRISIL, Feb 2024](https://www.republicworld.com/economy/global-trade/india-s-capital-goods-fertiliser-sectors-highly-impacted-by-red-sea-crisis-crisil-report/?amp=1).

#### Shipping, Red Sea and freight
- CRISIL (Jan–Feb 2024):
  - Most affected: capital goods and fertilisers, plus agri and seafood (perishable, thin margins).
  - Least affected: pharma and metals (can absorb freight).
  - Textiles were rated low or not immediately affected. Freight forwarders benefit.
  - Transit lengthened by 15–20 days.
  - Sources: [CRISIL press release](https://crisil.com/content/crisilratings/en/home/newsroom/press-releases/2024/01/red-sea-crisis-to-have-differential-impact-across-sectors.html); [Republic, Feb 2024](https://www.republicworld.com/economy/global-trade/india-s-capital-goods-fertiliser-sectors-highly-impacted-by-red-sea-crisis-crisil-report/?amp=1).
- Basmati freight to Red Sea-adjacent markets rose from US$600 to US$2,000 per 20-tonne container — [Business Standard, Jan 2024](https://business-standard.com/amp/industry/news/agricultural-commodities-may-be-significantly-impacted-by-red-sea-crisis-124012500310_1.html).
- A later account (secondary) says some India–Europe and India–US freight rates rose 200–400% at the peak and stayed about 25–40% above normal — [Outlook Business](https://www.outlookbusiness.com/news/1000-days-of-red-sea-crisis-why-indian-exporters-are-still-paying-the-price).

#### Geopolitics and war (defence, oil)
- Operation Sindoor (May 2025):
  - Defence names (HAL, BEL, BDL, Paras, Data Patterns) rose up to 3% on 7 May.
  - Nifty India Defence was up about 31% in a month by 27 May (52-week high 8,674). Some defence stocks rose up to 54% in a month against a 7% rise in Nifty 50.
  - Expected budget additions were cited as a driver but were unconfirmed media reports — [Business Standard, 7 May 2025](https://www.business-standard.com/amp/markets/news/defence-stocks-in-focus-hal-grse-gain-as-india-conducts-operation-sindoor-125050700321_1.html); [Angel One, 27 May 2025](https://www.angelone.in/news/share-market/defence-stocks-rally-garden-reach-mazagon-and-more-shine-on-may-27); [Business Standard, 16 May 2025](https://www.business-standard.com/markets/news/defence-stocks-extend-rally-bel-bdl-solar-mazagon-dock-record-new-highs-125051600332_1.html).
- Russia–Ukraine (2022) event studies on Indian sectors disagree:
  - Bhattacharjee, Gaur & Gupta (J. Economic Studies, 2024): significantly positive post-event abnormal returns in most of 10 NSE sectors, highest in metals, which soon corrected — [Emerald](https://emerald.com/insight/content/doi/10.1108/JES-03-2023-0136).
  - Saini et al. (2023): negative average abnormal returns through day +5, autos negative to day +10, banking hit hardest — [IDEAS/RePEc](https://ideas.repec.org/a/ids/ijdipe/v9y2023i1p93-111.html).

#### US regulation (USFDA → pharma)
- Reported moves, not abnormal returns:
  - Aurobindo warning letter (Aug 2024): down as much as 6.39% — [Business Standard](https://business-standard.com/markets/news/aurobindo-pharma-stock-tanks-6-after-unit-gets-warning-letter-from-usfda-124081600717_1.html).
  - Ipca import alert (2015) **[older]**: down 13% — [Business Standard](https://www.business-standard.com/article/pti-stories/ipca-labs-shares-tank-13-on-usfda-s-import-alert-115032500340_1.html).
  - Sun Pharma Gujarat plant import alert (2022) **[older]** — [Business Standard](https://business-standard.com/article/companies/sun-pharma-plant-in-gujarat-listed-under-us-fda-import-alert-says-company-122120800417_1.html).
  - Practitioner view: import alerts and OAI escalations move stocks more than warning letters, and plant-level impact depends on that plant's revenue share — [PrimeInvestor](https://primeinvestor.in/reports/pharma-stocks-investors-navigate-usfda-inspections/).

#### Weather / El Niño (agri, FMCG)
- I found no quantified, citable source this session linking El Niño or monsoon deficits to FMCG or agri stock returns. The only related item is HSBC noting that investors watch weather effects on rural consumption — [MPOB/Reuters, Jul 2026](https://prestasisawit.mpob.gov.my/en/palmnews/news/39718).

### Inferences
- **Channel → sector → sign matrix (starter rules, for review by FinLit's analysts).** These combine the cited mechanisms. Each rule should be stored with its evidence links and "last validated" date:

  | Trigger (global) | Channel | Typically adverse | Typically favourable | Evidence strength |
  |---|---|---|---|---|
  | Brent up sharply | input cost, CAD/INR, inflation | OMCs (if retail prices are sticky), paints, tyres, airlines, some chemicals, FMCG (packaging), rate-sensitives via yields | Upstream (ONGC, Oil India), possibly some refiners on cracks | High for direction of cost; medium for stock reaction (RBI WP shows broad co-movement) |
  | INR weakens vs USD | translation, export pricing | Importers, USD borrowers, OMCs | IT services, pharma exporters, specialty chemicals, textiles exporters | Medium (rule of thumb ~20–30 bps EBIT/1%; partly reinvested) |
  | US peer guidance cut (Accenture, Cognizant) | US demand read-through | Indian IT services | — | Medium (repeated episodes, both signs) |
  | AI automation breakthrough or news | disruption narrative | IT services (Feb 2026) | Possibly data-centre and EMS names (unquantified) | Low–medium (one large episode) |
  | Fed hawkish surprise or US 10Y up | FPI outflow, INR, local yields | Banks, NBFCs, real estate, broad market | IT (via INR) | Medium for flows; low for sector split |
  | China steel exports up or Indian safeguard duty | price competition / protection | Steel users (autos, capital goods) when the duty applies | Domestic steelmakers when the duty applies | Medium |
  | China API disruption or price spike | input cost and supply | Formulators dependent on Chinese KSMs/APIs | Domestic API makers (PLI) | Medium (dependence well documented) |
  | US tariff hike on India | export demand | Textiles, gems and jewellery, shrimp, carpets, organic chemicals | Exempt sectors relatively (pharma, phones) | High for exposure; medium for stock reaction |
  | EU CBAM tightening | carbon cost on exports | BF-BOF steel and aluminium exporters to the EU | — | Medium (projection) |
  | Gold up | collateral value | Jewellers' working capital and demand (unverified) | Gold-loan NBFCs | Medium |
  | Palm oil up | input cost | Soaps, snacks, FMCG | Edible-oil refiners (unverified) | Medium |
  | Red Sea / Hormuz shipping disruption | freight, transit time | Capital goods, fertilisers, agri/seafood exporters, airlines (ATF) | Freight forwarders, shipping | Medium (CRISIL) |
  | Cross-border military action | defence demand narrative | Broad market briefly | Defence PSUs and private defence | Medium (sentiment-heavy) |
  | USFDA import alert or warning letter | US revenue at the named plant | The named company | Competitors in the same molecules (weak) | High for named firm direction; size depends on plant's US revenue share |

- Signs depend on regime and policy. Administered fuel pricing changes OMC sensitivity (RBI WP 01/2023 notes this for Oil & Gas). Retail price freezes mean OMCs absorb crude, while pass-through regimes flip that. The engine must therefore store a regime flag per rule. It should not hard-code signs.
- Multi-channel events need netting. The 2026 Hormuz shock hit crude, freight, aluminium, urea, LNG, FPI flows and the rupee at once. A single "oil up → OMCs down" rule would miss aluminium producers, who may benefit from higher prices, and fertiliser makers.

### Gaps
- No quantified Indian evidence was found for: El Niño/monsoon → FMCG or agri returns; AI and semiconductor capex → Indian EMS (Dixon, Kaynes and others); gold price → jewellers (Titan); cotton and sugar price → textile and sugar stocks; coal → power and cement margins; LME metals or China PMI → Indian metal stock betas.
- Airline ATF cost share (% of opex) was not verified.
- I found no formal event study (CARs) on USFDA actions for Indian pharma. Only press-reported raw moves.
- I did not open the full RBI June 2023 OPEC study or the October 2026 RBI Box V.1 on crude shocks, so their quantitative sector results are not captured here.

---

## 2. Quantitative methods: event studies, macro-factor betas, analogs, lead-lag, and showing uncertainty honestly

### Takeaway
A defensible engine combines three things:
1. Rolling sector and stock betas to observable macro factors (Brent, USD/INR, DXY, US 10Y, LME metals, China PMI).
2. Historical analog search ("last N times X happened") reported with hit rate and spread.
3. Event-study abnormal returns around tagged event types.

Indian evidence shows that relationships are modest (correlations around 0.1–0.26), regime-dependent and sometimes contradictory across studies. So the engine should present ranges, hit rates and sample sizes, not point forecasts.

### Cited Findings
- **Event studies on Indian sectors.** Both Russia–Ukraine studies use classic market-model abnormal returns over event windows, yet reach opposite signs depending on window and sample. One finds positive post-event AR, highest in metals, which then corrected. The other finds negative AAR to day +5 and banking hit hardest. This shows how sensitive results are to window and benchmark choice — [Bhattacharjee et al. 2024](https://emerald.com/insight/content/doi/10.1108/JES-03-2023-0136); [Saini et al. 2023](https://ideas.repec.org/a/ids/ijdipe/v9y2023i1p93-111.html).
- **Extreme-event (tail) dependence.** RBI WP 01/2023 models the probability that sectors make extreme moves together when oil makes an extreme move (EVT plus multinomial logit). It controls for INR, G-sec and SMB, and conditions on oil volatility. It notes that time-invariant thresholds are a limitation — [RBI WP 01/2023](https://rbi.org.in/Scripts/PublicationsView.aspx?id=21626).
- **Lead-lag (US → India).**
  - NSE working paper (Paper 39, date not confirmed): one-way Granger causality from the NASDAQ and S&P 500 to Nifty. Previous-day returns of both markets significantly affect Nifty overnight returns. Volatility spillover runs only from NASDAQ — [NSE Paper 39](https://nsearchives.nseindia.com/content/research/Paper39.pdf).
  - Practitioner tally for 2005–2026: Nifty closed in the same direction as the prior-day S&P 500 59.7% of the time, but matched large (±1%) moves only 33.7% of the time — [Groww Digest](https://digest.groww.in/p/what-if-the-indian-markets-were-not).
  - Older academic estimates put Nifty–S&P correlation at about 0.19 (1998–2000) and 0.26 (2001–2008) **[older]** — [Camilleri, Univ. of Malta](https://www.um.edu.mt/library/oar/bitstream/123456789/19017/1/Article%20-%20Published%20Version%20-%20Unformatted%20Resp%20of%20Ind.pdf).
- **GIFT Nifty as the overnight bridge.** It started on NSE International Exchange on 3 Jul 2023 and trades about 21 hours a day:
  - Session 1: 06:30–15:40 IST.
  - Session 2: 16:35–02:45 IST.
  - It overlaps US hours, so the US close → GIFT Nifty → Indian open chain can be observed directly. Indian retail investors cannot trade it under LRS rules — [Business Today, 3 Jul 2023](https://www.businesstoday.in/markets/market-commentary/story/gift-nifty-trading-hours-and-other-things-you-should-know-387885-2023-07-03); [NSE](https://www.nseindia.com/resources/nse-international-exchange-unveils-a-new-identity-for-gift-nifty).
- **Regime change and structural shifts.**
  - The IT margin sensitivity to INR has drifted over time: about 30 bps per rupee in 2018, 20–25 bps per 1% in 2019, and 50–110 bps in 2026 appreciation scenarios. Coefficients estimated on old data go stale — [Business Standard 2019](https://business-standard.com/amp/article/companies/rupee-fall-may-not-prop-up-margins-of-it-cos-attrition-pricing-to-weigh-119091100547_1.html); [Bajaj Broking 2026](https://www.bajajbroking.in/share-market-news/rising-rupee-indian-it-firms-face-potential-margin-pressure-of-up-to-110-bps).
  - The RBI finds US spillovers became smaller and less persistent after 2008 — [RBI Bulletin](https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx?Id=21604).
- **Small samples and confounding.** Event-driven moves combine the event with concurrent shocks. The February 2026 IT fall had both AI-disruption news and weaker US rate-cut hopes — [Business Today](https://www.businesstoday.in/markets/stocks/story/nifty-it-crashes-over-5-as-ai-disruption-us-rate-cut-concerns-515910-2026-02-12). The defence rally of May 2025 mixed the event with budget speculation — [Business Standard](https://www.business-standard.com/markets/news/defence-stocks-extend-rally-bel-bdl-solar-mazagon-dock-record-new-highs-125051600332_1.html).
- **Event-type heterogeneity.** An LLM-extracted event-structure study finds that even within the same event type or entity, predictive effects "can differ substantially", and that categories inform returns over different horizons. This argues for per-channel, per-horizon calibration — [Li, Qiao, Zheng, arXiv 2512.19484 (Dec 2025)](https://arxiv.org/abs/2512.19484v1).

### Inferences
- **Recommended computation stack** (Postgres plus nightly jobs):
  1. **Factor table**: daily Brent, WTI, USD/INR, DXY, US 2Y and 10Y, India 10Y, LME copper, aluminium and zinc, gold (INR), palm oil, China PMI (monthly), Baltic/containerised freight index, GIFT Nifty overnight change, S&P 500 and NASDAQ close-to-close.
  2. **Rolling betas**: per NSE sector index and per stock, 250-day and 750-day rolling OLS of excess returns on factor changes. Use a Newey-West SE and keep each window's coefficient, t-stat and R². Flag sign instability when the sign of beta flips in more than 30% of windows over 5 years (threshold to be tuned).
  3. **Analog engine**: define a trigger (for example "Brent weekly change ≥ +5%"). Find all past episodes (non-overlapping, at least 10 trading days apart). Report the N, the median and IQR of sector excess return over t+1, t+5 and t+20, and the hit rate (share with the same sign). Show "N too small" when N < 8.
  4. **Event-study module**: for tagged event types (USFDA import alert, guidance cut by a global peer, tariff announcement), compute market-model CARs over [0,+1], [0,+5] and [-1,+5] against the Nifty 500. Include placebo dates and a non-parametric sign test, because return distributions are fat-tailed.
  5. **Lead-lag**: for pre-open notes, regress the Nifty open gap on the prior US close and the GIFT Nifty overnight return. Describe only, since GIFT Nifty already embeds the US move.
- **Honest uncertainty for retail users**:
  - Show three numbers: direction consistency (hit rate with N), typical magnitude range (IQR), and how much of the sector's daily variance the factor explains (R²).
  - Use plain-language confidence tiers driven by explicit criteria. Example rule: **High** = documented mechanism, company disclosure of exposure, stable beta sign in ≥80% of rolling windows, and analog N ≥ 10 with hit rate ≥ 70%. **Low** = mechanism only, with no stable statistics.
  - Always state "past co-movement, not a forecast" and the sample period.
- Avoid causal language from Granger tests. Granger "causality" is predictive precedence, and the 59.7% directional agreement shows how noisy day-to-day transmission is.

### Gaps
- I did not obtain India-specific published sector betas to Brent, INR, US 10Y or LME on a recent sample (for example from NSE Indices research). FinLit would need to estimate these itself.
- The publication date of NSE Paper 39 was not confirmed.
- I did not find the 2026 Rohatgi (IJFMR) paper's results on S&P 500 → Nifty opening gaps conditional on VIX.

---

## 3. Exposure data that grounds company-level impact (Ind AS 108, XBRL, import dependence, hedging, customers, supply chains, LLM extraction)

### Takeaway
Indian disclosures support a usable exposure table:
- **Ind AS 108** entity-wide disclosures give domestic vs foreign revenue (material countries) and the existence of any customer at 10% or more of revenue.
- **NSE/BSE XBRL** gives machine-readable quarterly results.
- **Annual-report narrative** (import dependence, hedging, plant-level USFDA status) mostly needs LLM extraction with citations back to the page.

Commercial supply-chain graphs and verified India coverage were not confirmed.

### Cited Findings
- **Ind AS 108 / IFRS 8 entity-wide disclosures**: these apply to every entity, including single-segment ones. They require revenue from external customers attributed to the country of domicile and to foreign countries, with material countries shown separately. Where a single external customer is 10% or more of revenue, the entity must disclose that fact, the amount and the segments involved, but need not name the customer. Entities under common control count as one customer — [AASB copy of IFRS 8 entity-wide disclosures](https://standards.aasb.gov.au/node/408); [TaxGuru, Ind AS 108 summary](https://taxguru.in/chartered-accountant/indian-accounting-standard-ind-as-108.html); [KPMG India, trends in operating segment disclosures (Nov 2025)](https://assets.kpmg.com/content/dam/kpmgsites/in/pdf/2025/11/chapter-2-trends-in-the-operating-segments-disclosure.pdf.coredownload.pdf).
- **Exchange XBRL**:
  - NSE publishes downloadable XBRL for Regulation 33 financial results (separate taxonomies for banks, NBFCs, insurers, REITs/InvITs). Companies file through NEAPS — [NSE XBRL information](https://www.nseindia.com/companies-listing/xbrl-information).
  - NSE also hosts annual reports with an XBRL section — [NSE annual reports XBRL](https://www.nseindia.com/companies-listing/corporate-filings-annual-reports-xbrl).
  - BSE's voluntary XBRL programme began in June 2015, with taxonomies for financial results, shareholding and governance — [BSE XBRL](https://bseindia.com/static/about/xbrl_info.aspx).
  - Listed companies also file XBRL separately with MCA — [NSE XBRL page](https://www.nseindia.com/companies-listing/xbrl-information).
- **Import dependence (sector level)**: China supplies about 65–86% of key API categories (NITI 2025) and about 73% of API imports (ICRA, H1 FY26). India imports more than half of its edible oil. Tyres are about 55% crude-linked inputs. See section 1 for sources.
- **Commercial taxonomies and graphs**: RavenPack's taxonomy covers 7,000+ business, geopolitical and macro events (WRDS flyer). It includes relevance (how central the entity is to the story) and novelty (new vs repeat) — [WRDS RavenPack one-sheet](https://wrds-www.wharton.upenn.edu/documents/1164/RavenPack-one-sheet.pdf); [Celent](https://www.celent.com/solutions/676764665).
- **LLM-built relationship graphs as a substitute for commercial supply-chain data**:
  - Zhou, Costa Sperb & Ma (FinNLP 2025) use an LLM as a zero-shot extractor to build supply-chain, competitor and partnership edges for stock ranking — [ACL Anthology](https://preview.aclanthology.org/ingest-emnlp/2025.finnlp-2.2.pdf).
  - "Cross-Stock Predictability via LLM-Augmented Semantic Networks" (2026) uses an LLM to classify candidate edges and prune spurious embedding-similarity links — [arXiv 2604.19476](https://arxiv.org/html/2604.19476).
  - "Supply Chain Propagation of Textual Signals" (2026) propagates 10-K embedding signals over a curated supply-chain graph and runs a placebo with reshuffled graphs. It notes the graph is static and manual — [arXiv 2606.29290](https://arxiv.org/abs/2606.29290).
- **Grounded extraction tooling (Claude API)**:
  - The Citations feature returns `cited_text` with `page_location` (start and end page) for PDF documents. It cannot be combined with structured outputs (`output_config.format`) in the same request.
  - The PDF input limit is 32 MB per request and 600 pages.
  - Sources: [Anthropic docs: Citations](https://platform.claude.com/docs/en/build-with-claude/citations); [Anthropic docs: Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs). The details are from the claude-api skill reference cached Nov 2026.

### Inferences
- **Proposed exposure schema** (Postgres). One row per company, fiscal year and exposure type, always with provenance:
  - `company_exposure(company_id, fy, exposure_type, metric, value, unit, basis, source_doc_url, page, cited_text, extracted_by_model, extracted_at, verified_by, confidence)`
  - Exposure types:
    - `revenue_geo`: % from US, EU, India, other (Ind AS 108).
    - `export_share`.
    - `customer_concentration`: a ≥10% customer exists, and its % (Ind AS 108).
    - `input_import_share`: KSM/API from China, crude-linked RM %, palm-oil RM %, from MD&A or annual report.
    - `fx_hedge`: hedge book, % of next-12-month exposure hedged, from the financial-instruments note.
    - `usfda_sites`: plant, status (OAI/VAI/import alert), % US revenue from that site.
    - `debt_fx`: share of foreign-currency borrowings.
    - `govt_pricing_regime`: administered or market pricing, for OMCs and fertiliser.
- **Extraction pipeline**:
  1. Pull annual-report PDFs and XBRL from NSE/BSE.
  2. Parse structured numbers (segment revenue, geography) from XBRL where tagged.
  3. For narrative items, run a small model with citations enabled to return quoted spans and page numbers.
  4. Run a second pass with structured outputs to normalise into the schema. The two passes are needed because citations and structured outputs cannot share a request.
  5. Reject any value without a `cited_text` span, and require human review for the top ~500 companies by market cap and retail following.
- **Use exposure as a multiplier on sector rules.** A sector rule (for example "INR weaker → IT favourable") becomes a company statement only when that company's disclosed exposure passes a threshold (for example US revenue ≥ 50%). The output then cites the page from which that exposure came.
- **Supply-chain links**: start with LLM-extracted, human-verified edges from annual reports (key customers, suppliers and JV partners named in RPT notes, and concall transcripts). Store edge evidence. Do not infer edges from embedding similarity alone, per the 2026 cross-stock paper.

### Gaps
- MCA21 XBRL public access terms and coverage (bulk download availability) were not verified.
- I did not verify FactSet Revere or Bloomberg SPLC coverage of Indian listed companies, or their licensing for retail display.
- I did not find a citable study on how consistently Indian companies disclose country-level revenue under Ind AS 108. Many disclose only "India / outside India".
- Forex hedging disclosure norms (Ind AS 107) and their machine-readability in XBRL were not researched.

---

## 4. NLP/LLM pipeline: event extraction, entity linking, dedup, novelty, sentiment vs impact, knowledge graphs, RAG, evaluation, hallucination and cost control

### Takeaway
Recent literature (2023–2026) supports several claims:
- LLMs extract useful event structure from news and can add predictive signal. Lopez-Lira & Tang; Chen, Kelly & Xiu across 16 markets including non-English news; Li, Qiao & Zheng with structured events.
- Gains shrink as adoption rises.
- Naive backtests are inflated by look-ahead bias (memorisation) and "distraction".
- Plain sentiment is weaker than channel-aware, entity-specific reasoning.

An engine should therefore:
- Classify events into a fixed taxonomy.
- Link entities to NSE/BSE symbols.
- Score novelty and relevance.
- Reason over retrieved exposure tables with citations.
- Be evaluated out-of-sample after the model's training cutoff, against sector excess returns.

### Cited Findings

#### Event taxonomies
- **GDELT/CAMEO**: a hierarchical codebook with 20 two-digit root codes and three- and four-digit sub-codes. Sources count about 143 event codes, while GDELT describes 300+ event types; the counting differs. The Goldstein scale (−10 to +10) is fixed per event code, so it is not context-sensitive — [GDELT taxonomy reference](https://docs.gdeltcloud.com/reference/taxonomy-complete.md); [ONS GDELT appendix](https://www.ons.gov.uk/peoplepopulationandcommunity/birthsdeathsandmarriages/deaths/methodologies/globaldatabaseofeventslanguageandtonegdeltappendix); [CAMEO manual](http://data.gdeltproject.org/documentation/CAMEO.Manual.1.1b3.pdf).
- **ACLED**: 6 event types and 25 sub-event types, grouped into 3 disorder types (political violence, demonstrations, strategic developments) — [ACLED codebook](https://acleddata.com/methodology/acled-codebook); [ACLED FAQ](https://acleddata.com/faq/what-types-events-does-acled-code).
- **RavenPack**: the taxonomy size depends on version (about 6,895 event categories in RPA 1.0 and 2,064 in RPNA 4.0 per a WRDS table; "7,000+" per the flyer). Event-similarity lookback windows are 365 days (RPA 1.0) and 100 days (RPNA 4.0). It also has novelty and relevance fields — [WRDS RavenPack documentation](https://wrds-www.wharton.upenn.edu/documents/1395/RavenPack.pdf); [Celent](https://www.celent.com/solutions/676764665).

#### LLMs and news → returns
- **Lopez-Lira & Tang (arXiv 2304.07619)**: ChatGPT headline scores predict next-day returns out of sample and subsume traditional methods. Predictability is stronger in smaller stocks and after negative news. Later versions report strategy returns declining as LLM adoption rises — [arXiv 2304.07619](https://arxiv.org/abs/2304.07619).
- **Chen, Kelly & Xiu, "Expected Returns and Large Language Models"**: uses contextual LLM embeddings of news in 16 international equity markets and 13 languages to predict returns over the next few days. Citation year varies across sources (2022–2026) — [Wharton Jacobs Levy slides](https://jacobslevycenter.wharton.upenn.edu/wp-content/uploads/2024/09/Kelly-WhartonJL.pdf).
- **Guo & Hauptmann (EMNLP 2024 Industry)**: fine-tuned encoder (DeBERTa) and decoder (Mistral, Llama 3) models for direct news-to-return forecasting, with portfolio backtests — [ACL Anthology](https://aclanthology.org/2024.emnlp-industry.77.pdf).
- **Li, Qiao & Zheng (Dec 2025)**: an LLM extracts subject–action–object events, which feed an attention model. It reports out-of-sample gains, and gradient attribution ranks the events that drive predictions. Effects differ within the same event type — [arXiv 2512.19484](https://arxiv.org/abs/2512.19484v1).
- **Barbon et al. (Oct 2025)**: the LLM judges whether news supports continuation of past returns. Its edge is strongest for news-sensitive names — [arXiv 2510.26228](https://arxiv.org/pdf/2510.26228v1).
- **Text2TimeSeries (2024)**: an LLM forecasts sequences of discrete labels for event-induced price changes — [arXiv 2407.03689](https://arxiv.org/html/2407.03689v1).
- **India-specific (Dec 2025)**: LLaMA 3.2 3B fine-tuned on Indian news for NIFTY 50 companies, with retrieval and RL. Sentiment labels are derived from market-adjusted return moves, and a feedback loop reweights news sources against next-day returns. The evaluation covers only 2024–2025 — [arXiv 2512.20082](https://arxiv.org/abs/2512.20082v1).
- **Sentiment as a feature (Feb 2026)**: FinBERT, RoBERTa and DeBERTa sentiment features help some prediction models only slightly — [arXiv 2602.00086](https://arxiv.org/html/2602.00086v1).
- **Domain LLMs**: BloombergGPT is a 50B-parameter model trained on a large financial corpus plus general data — [arXiv 2303.17564](https://arxiv.org/abs/2303.17564). FinGPT is an open-source, data-centric framework that adapts general LLMs to finance with lightweight fine-tuning — [arXiv 2306.06031](https://arxiv.org/abs/2306.06031). (Both abstracts are from prior knowledge, not re-fetched this session.)

#### Knowledge graphs and ripple effects
- **FinRipple (2025)**: aligns an LLM with a time-varying financial knowledge graph, through an adapter, to model how one company's event ripples to related firms — [arXiv 2505.23826](https://arxiv.org/html/2505.23826v1).
- **TRACE (2026)**: a temporal knowledge graph of news-linked relations, with LLM-guided multi-hop reasoning producing interpretable up/down forecasts — [arXiv 2603.12500](https://arxiv.org/html/2603.12500v1).
- The LLM-built and LLM-pruned company graphs in section 3 also belong here.

#### Evaluation pitfalls
- **Glasserman & Lin (2023)**: in-sample LLM sentiment performance mixes look-ahead bias (the model knows the outcome) with a "distraction effect" (general knowledge about the company). Anonymising company names in headlines separates the two. Out of sample the gap loses significance. The distraction effect is strongest for large firms — [arXiv 2309.17322](https://arxiv.org/abs/2309.17322).
- **Gao, Jiang & Yan (Dec 2025)**: propose a statistical test for look-ahead bias. Memorisation substantially amplifies the apparent predictive power of LLM news forecasts, especially for widely reported variables like returns — [arXiv 2512.23847](https://arxiv.org/html/2512.23847v1).

#### Cost control with Claude models (API pricing cached 3 Nov 2026; verify live)
- Per million tokens (input/output):
  - Claude Haiku 5.5 (`claude-haiku-5-5`): $0.10/$0.50 for prompts ≤100K tokens.
  - Claude Sonnet 5.5 (`claude-sonnet-5-5`): $2/$10.
  - Claude Opus 5.5 (`claude-opus-5-5`): $4/$20.
- Message Batches run asynchronously at 50% of cost.
- Prompt-cache writes cost 1.25× (5-minute TTL) or 2× (1-hour TTL). Cache reads cost about 0.1× of input, and 0.05× on Opus 5.5 and Sonnet 5.5.
- Opus 5.5 thinking cannot be disabled, and effort defaults to `medium`.
- Sources: [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing); [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching); [Batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing).

### Inferences
- **Pipeline design** (each stage writes to Postgres with provenance):
  1. **Ingest**: wire and news feeds, RBI/SEBI/PIB releases, US FDA warning letters and import alerts, USTR and White House trade actions, EU CBAM notices, exchange announcements, global peer earnings calendars.
  2. **Dedup and cluster**: MinHash or embedding near-duplicate detection within a 72-hour window. Assign a `story_id`, then attach updates to the story instead of creating new events. RavenPack-style event similarity and novelty is the model: first report = novel, later reports = repeats.
  3. **Classify (small model, Batches where latency allows)**: map each story to a FinLit event taxonomy of about 40–80 types, built as a crosswalk from CAMEO/ACLED for geopolitics and RavenPack-like corporate and macro types. Extract the following with structured outputs:
     - `event_type`
     - `actors`
     - `geography`
     - `commodity/factor` touched
     - `magnitude` (for example "+6% Brent")
     - `is_scheduled`
     - `novelty`
     - `India_relevance` (0–1)
  4. **Entity linking**: alias table (company names, former names, brand to listed parent, ADR tickers such as INFY and WIT to NSE symbols, PSU abbreviations such as HAL, BEL and BDL), with NSE and BSE codes and ISIN. Use exact match, then fuzzy match, then LLM disambiguation constrained to candidate IDs, and log unresolved mentions.
  5. **Importance gate**: escalate to the large model only when India relevance ≥ threshold **and** (factor move ≥ 1–2σ **or** event type in a priority list **or** the story names a listed company). This keeps large-model calls to the top few percent of stories.
  6. **Reason (large model with RAG)**: retrieve the channel rules, rolling betas, analog statistics and company exposure rows (with `cited_text`). Ask the model to produce, for each candidate sector and company, the channel, sign, confidence tier with explicit criteria, and evidence IDs. The model may only cite IDs present in the retrieved context, and anything uncited is dropped.
  7. **Compliance and wording pass**: a deterministic linter plus a small-model check for banned terms (buy, sell, hold, target, best, accumulate, stop-loss, "should invest"), for imperatives, and for forward price claims. See section 5.
- **Sentiment vs impact**: store sentiment only as metadata. Impact is signed per entity and per channel. "Oil up" is negative for OMCs and positive for upstream on the same story, which plain sentiment cannot express. Li, Qiao & Zheng's within-type heterogeneity supports this.
- **Evaluation protocol** ("backtest the engine's sector calls"):
  - Freeze the engine version.
  - Replay only news published after the reasoning model's training cutoff, or use entity-masked headlines per Glasserman & Lin for earlier periods.
  - Score each sector call against that sector index's excess return over the Nifty 500 at t+1 and t+5. Metrics: directional hit rate with binomial CI, Brier score for confidence tiers, and calibration plots.
  - Compare against baselines: "no move", a sentiment-only model, and beta-only without the LLM.
  - Publish the rolling hit rate on the page as a quality signal.
  - Watch decay: Lopez-Lira & Tang show weakening returns as adoption grows.
- **Hallucination controls**:
  - Closed-world evidence: answers must cite stored rows or document spans.
  - Numeric fields come from SQL, never generated.
  - Run a consistency check that a sign agrees with the channel rule's sign unless an override reason is cited.
  - Show "insufficient evidence" instead of guessing.
  - Keep a human review queue for high-attention events.
- **Cost envelope** (illustrative; verify with live pricing and token counts). With ~5,000 stories a day at ~1,500 input and 150 output tokens each on Haiku 5.5 via Batches, classification costs a few US dollars a day: 7.5M input tokens × $0.10/M × 0.5 ≈ $0.38, plus output ≈ $0.19. Reasoning on ~50 top events with ~20K tokens of retrieved context (cache the static rulebook) on Opus 5.5 or Sonnet 5.5 costs a few dollars more. The rule from the API guidance applies: measure "capable model at lower effort" before building multi-model cascades, because caches are model-scoped.

### Gaps
- I did not find a published, India-specific benchmark of LLM sector-impact calls (global event → Indian sector next-day excess return). FinLit would be building new evaluation data.
- I found no open Indian company alias dataset (name → NSE/BSE symbol, including former names) with a citable source. The exchanges' symbol-change and name-change files would be the starting point (not verified).
- No 2025–2026 study was found that measures the cost/accuracy trade-off of small-model routing for financial news specifically.

---

## 5. Indian regulation: what an unregistered platform may say about news impact, AI rules, finfluencer rules, enforcement, disclaimers and neutral wording

### Takeaway
Under SEBI's RA Regulations, a "research report" is any communication with "an opinion concerning securities ... providing a basis for investment decision". Providing research services "for consideration" (including to the general public) requires RA registration. The report definition expressly excludes:
- commentaries on economic, political or market conditions;
- discussions on broad-based indices;
- statistical summaries of financial data of companies;
- technical analysis of demand and supply in a sector or index.

So sector-level and macro descriptions of transmission channels, and factual exposure statistics, sit closest to the exclusions. Company-specific directional impact statements ("X likely to fall/benefit") drift toward "opinion concerning securities". Buy/sell/hold, price targets, stop-losses, model portfolios and trading calls are expressly research services. SEBI's AI and finfluencer rules bind regulated entities directly and reach unregistered platforms through association bans, data-sharing rules and enforcement (Avadhut Sathe). Disclaimers did not protect content that in substance induced trades.

### Cited Findings

#### Research Analyst Regulations, 2014 (consolidated text, amended up to 10 Oct 2026; read directly) — [SEBI RA Regulations PDF](https://www.sebi.gov.in/sebi_data/attachdocs/oct-2026/1792127227860.pdf)
- **Reg 2(1)(u)** (substituted w.e.f. 16-12-2024): "research analyst" means "a person who, for consideration, is engaged in the business of providing research services and includes a part-time research analyst".
- **Reg 2(1)(wa)** (inserted w.e.f. 16-12-2024): "research services" means the following, provided "with respect to securities that are listed or proposed to be listed ... to the clients or other persons or group of persons or general public":
  - (i) preparation or publication of a research report or its content;
  - (ii) providing or issuing a research report or research analysis;
  - (iii) making 'buy/sell/hold' recommendations;
  - (iv) giving a price target or stop-loss target;
  - (v) offering an opinion on a public offer;
  - (vi) recommending a model portfolio;
  - (vii) providing trading calls;
  - (viii) "any other service of similar nature or character".
- **Reg 2(1)(w)**: "research report" means "any written or electronic communication that includes research analysis or research recommendation or an opinion concerning securities or public offer, providing a basis for investment decision". It **does not include**:
  - (i) comments on general trends in the securities market;
  - (ii) discussions on the broad-based indices;
  - (iii) commentaries on economic, political or market conditions;
  - (iv) periodic reports to MF/AIF unit holders or PMS/IA clients;
  - (v) internal communications;
  - (vi) offer documents;
  - (vii) statistical summaries of financial data of the companies;
  - (viii) technical analysis relating to the demand and supply in a sector or the index;
  - (ix) anything else SEBI specifies.
- **Reg 2(1)(y)**: "significant news or event" is any news "expected to have a material impact on ... the subject company's earnings, operations or financial condition". RAs must have policies around it.
- **Reg 2(1)(q)/(r)**: a "public appearance" includes internet or web broadcasts in which an RA "makes a recommendation or offers an opinion, concerning securities". "Public media" includes internet and web.
- **Reg 3(1)**: "no person shall act as a research analyst ... or hold itself out as a research analyst unless he has obtained a certificate of registration".
- **AI provisions** (Third Amendment 2024, w.e.f. 16-12-2024):
  - An RA must "disclose to the client the extent of use of Artificial Intelligence tools in providing research services".
  - An RA using AI "irrespective of the scale and scenario of adoption" is "solely responsible for the security, confidentiality and integrity of the client data ... research services based on output of Artificial Intelligence tools and compliance with any law".
  - Model-portfolio providers must follow SEBI guidelines.
- **Later amendments**: Second Amendment 2025 (w.e.f. 25-11-2025) revised qualification and NISM certification requirements. A 2026 Amendment (w.e.f. 09-11-2026) changed compliance-officer provisions (Reg 26). Both footnoted in the same PDF.
- **Implementing circulars**: "Guidelines for Research Analysts", SEBI/HO/MIRSD/MIRSD-PoD-1/P/CIR/2025/004, dated 8 Jan 2025 (includes model-portfolio rules), later consolidated into a Master Circular for RAs dated 6 Feb 2026 — [Republic World](https://www.republicworld.com/news/sebi-issues-guideline-for-research-analysts-investment-advisers); [TaxGuru summary of the Master Circular](https://taxguru.in/wp-content/uploads/2026/02/SEBI-Consolidates-Research-Analyst-Rules-Through-Master-Circular.pdf).

#### Investment Adviser Regulations, 2013 (consolidated, amended up to 25 Nov 2025; read directly) — [SEBI IA Regulations PDF](https://www.sebi.gov.in/sebi_data/attachdocs/aug-2026/1785912187595.pdf)
- The proviso to the "investment advice" definition **is still in force**: "investment advice given through newspaper, magazines, any electronic or broadcasting or telecommunications medium, which is widely available to the public shall not be considered as investment advice for the purpose of these regulations".
- A further proviso added in Dec 2024: "trading calls shall not be considered as investment advice". Trading calls now fall under RA research services.
- Conflict resolved: one secondary search summary claimed this proviso was omitted in Dec 2024. The SEBI consolidated text shows the Dec 2024 omission applied only to the words "and investment products". The public-media proviso remains.
- **Reg 15(14)**: an IA using AI tools is solely responsible for client data security, for "investment advice based on output of Artificial Intelligence tools" and for legal compliance.
- **SEBI IA FAQs (13 Aug 2025), Q29**: an IA (or its director or employee) who "makes public appearance or makes a recommendation or offers an opinion concerning securities ... through public media is required to comply with the relevant provisions of the RA Regulations" (Reg 21(2)). So public-media opinions on securities fall under the RA rules even though they are outside the IA rules — [SEBI IA FAQs PDF](https://www.sebi.gov.in/sebi_data/faqfiles/aug-2025/1755174193178.pdf).

#### Intermediaries Regulations, 2008: finfluencer association ban and AI responsibility (consolidated to 10 Oct 2026; read directly) — [SEBI Intermediaries Regulations PDF](https://www.sebi.gov.in/sebi_data/attachdocs/oct-2026/1792753250139.pdf)
- **Reg 16A** (w.e.f. 29.08.2024): no SEBI-regulated person or its agent shall have "any direct or indirect association" with a person who:
  - (i) "provides advice or any recommendation, directly or indirectly, in respect of or related to a security or securities, unless ... registered"; or
  - (ii) "makes any claim, of returns or performance expressly or impliedly ... unless ... permitted".
  - **"Association"** includes a transaction involving money or money's worth, referral of a client, and interaction of IT systems.
  - Carve-out for a "specified digital platform" that has SEBI-satisfactory preventive and curative mechanisms.
  - **Explanation 4**: "another person" does not include a person "engaged in investor education, provided that such a person does not, directly or indirectly, indulge in" advice, recommendations or return claims without permission.
- **Reg 16C** (w.e.f. 10.02.2025): any SEBI-regulated person using AI/ML tools, "either designed by it or procured from third-party technology service providers, irrespective of the scale", is "solely responsible" for data privacy, security and integrity, "for the output arising from the usage of such tools", and for legal compliance.
- **Reg 16D/16E** (w.e.f. 21.03.2025): IAs, RAs and algo providers may make return or performance claims only as risk-return metrics verified by a SEBI-recognised CRA acting as a Past Risk and Return Verification Agency (PaRRVA).

#### Circulars on finfluencers and price data
- **22 Oct 2024 circular**: regulated persons were to end existing contracts with prohibited persons within three months — [Outlook Business](https://www.outlookbusiness.com/amp/story/markets/sebi-directs-regulated-entities-to-sever-ties-with-finfluencers-in-3-months).
- **29 Jan 2025 circular** SEBI/HO/MIRSD/MIRSD-PoD-1/P/CIR/2025/11: persons engaged solely in education could use only price data at least three months old. Intermediaries were barred from sharing client information with unauthorised advisers — [Business Standard, Jan 2025](https://www.business-standard.com/markets/news/sebi-finfluencer-circular-live-stock-data-market-education-rules-125013000571_1.html); [Business Standard](https://www.business-standard.com/markets/news/sebi-bars-intermediaries-from-sharing-info-with-unauthorised-advisers-125012901368_1.html).
- **8 May 2026 circular** (effective 1 Jul 2026): a uniform **30-day lag** for both sharing and using price data for investor education, replacing the one-day sharing lag (May 2024) and the three-month usage lag (Jan 2025).
  - Entities claiming to be solely educational may not use the preceding 30 days of price data to give advice or recommendations.
  - They must not display security names or code names in videos, screen shares or tickers "in a way that signals future price movements or trading recommendations".
  - MIIs and intermediaries must do due diligence, sign agreements and keep audit trails before sharing data. NISM keeps a one-day lag for its simulation lab.
  - Source: [Outlook Money](https://www.outlookmoney.com/invest/sebi-revises-norms-for-sharing-and-usage-of-price-data-for-educational-purposes) (secondary; circular number not stated).

#### SEBI AI guidance status
- **Consultation paper of 20 Jun 2025** (comments by 11 Jul 2025) on guiding principles for responsible AI/ML use, modelled on IOSCO: model governance, investor protection and disclosure, testing, fairness and bias, data privacy and cybersecurity — [Business Standard](https://www.business-standard.com/markets/news/sebi-proposes-ai-ml-guidelines-for-market-participants-125062001137_1.html).
- **As of 15 Nov 2026**, SEBI Chairman Tuhin Kanta Pandey said detailed AI guidelines "will soon" be issued, focused on disclosures, accountability and a "human-in-the-loop" for critical decisions. I found no final circular by 6 Dec 2026 — [YourStory, Nov 2026](https://yourstory.com/2026/11/sebi-issue-ai-usage-guidelines-investor-protection).

#### Enforcement: substance over disclaimers
- **Avadhut Sathe / Avadhut Sathe Trading Academy**, ex-parte interim order of 4 Dec 2025:
  - Unregistered IA/RA activity under the label of "education". SEBI found that despite routine "no tips" disclaimers, "the essence of the communication is to convince/induce ... to invest".
  - About ₹601.38 crore was collected from more than 3.37 lakh investors, and about ₹546.16 crore was impounded as prima facie unlawful gains.
  - The SAT granted interim relief allowing operations to continue. A later (Oct 2026) report says SEBI directed a refund of ₹546.17 crore; I did not verify this against SEBI's site.
  - Sources: [SEBI order PDF](https://www.sebi.gov.in/sebi_data/attachdocs/dec-2025/ORDER_1764842991.pdf); [Business Standard](https://www.business-standard.com/amp/markets/news/avadhut-sathe-finfluencer-sebi-ban-disgorgement-unregistered-advisory-125120500178_1.html); [LiveLaw](https://www.livelaw.in/amp/corporate-law/sebi-cracks-down-on-finfluencer-avadhut-sathe-impounds-546-crore-for-providing-unregistered-investment-advice-312335); [Free Press Journal (SAT relief)](https://www.freepressjournal.in/amp/business/sat-grants-interim-relief-to-avadhut-sathe-training-academy-allows-operations-to-continue); [Business Today, Oct 2026](https://www.businesstoday.in/markets/story/who-is-avadhut-sathe-the-trader-behind-the-academy-at-the-centre-of-sebis-rs546-crore-order-563724-2026-10-26).
- SEBI also had over 15,000 unregulated entities' content removed around the August 2024 rules — [Business Today, Aug 2024](https://www.businesstoday.in/personal-finance/investment/story/sebi-tweaks-regulations-for-finfluencers-removes-content-of-over-15000-unregulated-entities-443789-2024-08-31).

### Inferences
These are not legal advice. FinLit should obtain a written opinion from Indian securities counsel; the firms named in the brief would be relevant.

- **Where an impact engine sits**:
  - **Lower risk (closest to the statutory exclusions)**: macro and channel explainers ("higher crude typically raises India's import bill and input costs for crude-linked industries"); sector-level descriptions; factual, sourced exposure statistics ("Company X reported 58% of FY26 revenue from North America, annual report p. 212"); historical co-movement statistics presented as history.
  - **Higher risk**: company-level directional or magnitude predictions ("X will fall", "X is a beneficiary to watch"); rankings ("most impacted / best placed"); any link to execution (a broker CTA beside the impact card); any price level, target or stop.
  - The RA definition turns on "for consideration". If FinLit charges subscriptions, or monetises through broker referrals (Reg 16A treats referral and IT integration as "association"), a regulator could treat company-specific impact opinions as research services delivered for consideration.
- **The 30-day price-data rule** constrains any "education-only" positioning. If FinLit displays live or recent prices next to named securities with impact language, it cannot rely on an "investor education" characterisation and must structure itself as a non-education data or analytics platform. Live prices should come only under exchange or vendor licences that permit display, and should be visually separated from impact narratives. Whether the rule binds an unregistered platform directly or only through its data providers needs counsel.
- **Partner risk**: SEBI-registered brokers, AMCs and RAs that link to or integrate with FinLit are themselves barred from associating with a person giving unregistered advice or making return claims. FinLit's content standard therefore affects its distribution partnerships even if SEBI never acts against FinLit directly.
- **AI rules**: Reg 16C, Reg 15(14) of the IA Regulations and the RA AI-disclosure rule bind regulated entities, not FinLit as an unregistered platform. Adopting their substance is prudent and future-proof:
  - disclose AI use;
  - keep a human in the loop for published high-attention impact notes;
  - keep audit logs of model, prompt, evidence IDs and output;
  - take responsibility for outputs.
  The pending SEBI AI guidelines emphasise exactly these points.
- **If FinLit wants company-level directional calls**, the clean route is RA registration (individual, part-time or non-individual RA under the Dec 2024 framework). That brings AI disclosure, research-report disclosures and PaRRVA rules for any performance claims, including the engine's hit rates.
- **Neutral wording patterns** (describe exposure and mechanism, never action):
  - "This event relates to **[channel]**. Historically, **[sector index]** has moved in the same direction as **[factor]** in **7 of 11** comparable weeks since 2015 (median **−1.2%**, range **−4.0% to +1.5%**). Past patterns may not repeat."
  - "**[Company]** discloses that about **58%** of FY26 revenue came from North America ([source, page]). Companies with higher US revenue share are typically more sensitive to US demand and USD/INR movements."
  - "Factors that could work in the opposite direction: hedging (Company reports hedges covering ~X% of next-12-month exposure), pricing pass-through, and concurrent events."
  - "Confidence: **Low**. Mechanism documented; limited historical data; sign has changed across periods."
  - Banned: buy/sell/hold/accumulate/add/exit/avoid, target, stop-loss, "best/top picks", "should", "opportunity", "likely to rally/crash", return promises, and rankings of companies by expected gain or loss.
- **Disclaimers to show (non-registered)**:
  - "FinLit is not registered with SEBI as an Investment Adviser or Research Analyst. This content describes publicly disclosed information and historical relationships for education and information. It is not a recommendation or an opinion to buy, sell or hold any security."
  - Disclose AI use and the evidence sources.
  - State the data date and that price data shown follows applicable exchange and SEBI norms.
  - The Sathe order shows that disclaimers do not cure content that in substance induces trading. Wording controls must be substantive, not cosmetic.

### Gaps
- I could not read the primary text of the 8 May 2026 price-data circular (circular number not found). I could not confirm whether its usage restriction binds unregistered platforms directly.
- I found no SEBI order specifically against an AI-driven news-impact or analytics app. The closest precedents are finfluencer and "education" orders.
- I did not review law-firm briefs (Cyril Amarchand, AZB, Trilegal) on where "commentaries on economic ... conditions" ends and "opinion concerning securities" begins for company-specific content. No SEBI FAQ draws that line explicitly.
- I did not verify the exact disclosure items prescribed for RA research reports in the 2025/2026 Master Circular (standard warnings and "registration ... does not guarantee performance" language).
- No final SEBI AI guidelines had been issued by 6 Dec 2026, based on the latest report found (15 Nov 2026).
