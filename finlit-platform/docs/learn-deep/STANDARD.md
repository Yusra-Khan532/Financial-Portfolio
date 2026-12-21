# FinLit Learn: the deep sector report standard (task #754, 18 Dec 2026)

Why: the owner's brief of 18 Dec 2026. FinLit AI should answer from deep, well-structured documents that a reader can open and study, the way a long-form sector report reads. The team's pack v44 Full reports have the figures (10-11 tables each) but little explanation: growth drivers 30-55 words, risks 19-41, outlook 51-79 (measured from `finlit/learn/data/docs.jsonl.xz`, 18 Dec 2026). A deep report keeps the figures and adds the analysis around them.

A deep report replaces an industry's Full report (`?view=full`) in place: same address, same page, same access rules. Its file is `backend/finlit/learn/data/deep/<doc_id>.json`, in the pack's own shape (`finlit/learn/pack.py`). The Quick view stays the pack's.

## How a report is made
1. **Facts:** `python scripts/deep_report_facts.py <doc_id>` writes `docs/learn-deep/facts/<doc_id>.json`. It holds FinLit's own data for the industry (every company's size, valuation, ratios and returns; the last five quarters and five years of the largest 25, with other income and total income; sums, medians, shares and growth rates already worked out), plus the text of the doc's current Quick view and Full report. That text is the team's analyst-written pack v44, with dated official figures and company statements. Since task #766 it also holds `measures` (what each results line means for this industry, in the words the report uses), `aggregate.split` (the industry by NSE's basic industry, the classification the nightly figures and the sub-industry docs use, with a "Not classified" row, adding up to the total), each company's P/E on the report's basis (`pe_ttm`, with `pe_stored_differs` naming where the screener's stored P/E differs by more than 2%), and `aggregate.overlap` where a company is inside another's results. `--prices-from <old facts>` refreshes the results and measures while keeping the prices of the day a report was written.
2. **Writing:** the report is written from that file only. **A number may appear only if it is in the fact file**, as a value, a display text or inside the pack text. Nothing comes from memory, another website or a guess. A useful number that is missing is added to the fact builder first.
3. **Live figures (task #764, plan A5):** `python scripts/deep_report_live.py backend/finlit/learn/data/deep/<doc_id>.json --write --report out.txt` (add `--fresh` after changing a marked report's words or fact file) marks every figure that moves with share prices (see "Live figures" below). Read `out.txt`: it lists the figures it did not mark and the ranking sentences it kept as written; mark by hand any it missed (the converter is careful, not complete).
4. **Audit:** `python scripts/deep_report_audit.py backend/finlit/learn/data/deep/<doc_id>.json` must print PASS. It runs:
   - the site's own pre-publish checks on every section;
   - the depth rules below;
   - the number check: every figure is traced to the fact file;
   - the live figure check: every mark can be filled, and filled with the fact file's figures it reads exactly as written.
5. **Review:** the team reads the pilot reports before the roll-out.

## Levels: macro sector, sector, industry, sub-industry (task #776, plan A3)
The 227 docs A3 makes deep are every Learn doc with a Full report: 12 macro sectors, 22 sectors, 57 industries and 136 sub-industries (NSE's basic industries). The order they are written in, and which A3 session writes each, is `A3-RANKING.md` (made by `scripts/deep_report_rank.py`).
- **Which companies:** one rule, `finlit/learn/groups.py`, read by the fact builder, the nightly live figures and the ranking: the companies FinLit's classification table (`company_classification`, NSE Indices July 2023) places in the doc's group (macro sector, sector, industry, or industry and basic industry). A sub-industry report never reads its parent industry's figures. The fact file's `group` names the level; call the group by its word ("the sub-industry", "the macro sector").
- **The split** (`aggregate.split`) is by the first level down that holds two or more labels: a macro sector by sector (Financial Services, a single sector, by industry), a sector by industry, an industry by sub-industry; a sub-industry has none. Its rows add up to the total, "Not classified" included.
- **Banks beside other companies** (Financial Services): each result item marked `lender` is a bank, whose revenue is its interest earned and whose operating margin is over total income; the quarter's sums add each company's own first line (`measures` says so) and the method says what a bank's revenue is (the audit checks it).
- **KPIs from filings** are per industry (task #763): industry and sub-industry reports carry the ones of their companies; macro sector and sector reports point to their industries' reports.
- **Twins:** a macro sector and a sector, or a sector and an industry, can hold the same companies (Financial Services, Healthcare, Energy and Oil, Gas & Consumable Fuels, Information Technology, Telecommunication, FMCG, Power, Services, Realty, Construction). The wider report leads with the economy-wide picture and splits by the levels below; the narrower one goes into its businesses' operating detail. Neither copies the other's text.

## Every aspect at every level (task #777, plan A11, the team's suggestion of 18 Dec 2026)
"Try to inbuilt every aspect for each sector, industry, sub industry etc." One aspect map, `finlit/learn/aspects.py`, that every deep document is built and audited against: 43 aspects in 9 groups, three level-only aspects, and the 57 NSE industries in 30 families.

**How a report accounts for them:** a top-level `aspects` object, one entry per applicable aspect:
- `{"status": "covered", "section": "<section key>", "evidence": "<a phrase copied from that section>"}` — the phrase must be in the section's text and the sentence holding it must carry a figure (except `business`, `value_chain`, `technology`, which may be words only);
- `{"status": "no_data", "reason": "<why: which source FinLit does not hold yet, and the plan step that brings it>"}`;
- `{"status": "not_applicable", "reason": "<why this aspect does not apply here>"}` (the family's not-applicable aspects are already left out and need no entry).
**The reasons are in the report itself** (plan B7, never a dead end): the method section ends with a list headed "Not covered here, and why" (`<h4>` and `<ul>`), one `<li>` per aspect that is no_data or not_applicable, and per not-applicable aspect of the family: `<b>` the aspect's title `</b>`, then its reason word for word, so a reader and FinLit AI can give the reason. The audit checks it.
The audit (`scripts/deep_report_audit.py`) fails a report with an applicable aspect missing, a covered aspect whose evidence is not in its section, or a no-data / not-applicable entry without a reason (20 characters or more). Never silently missing; never filled from outside FinLit's data, official data and filings; never a forecast (cycles are history; "what to watch" is indicators and dates). The audit's stats line gives the coverage; the FinLit AI scorecard (Console > FinLit AI, measure 6) shows each deep document's coverage and its gaps.

### By level: four templates over the same 17 sections
| Level | What the report is | Aspects only this level has | Where the weight goes |
|---|---|---|---|
| Macro sector | the whole economy's view: how the macro sector sits in the market and the economy, and how each of its sectors stands | `sector_standing` | overview, demand (official economy-wide data), the split by sector, policy, flows; company detail brief (the sector and industry reports carry it) |
| Sector | its industries compared on every aspect: where value, growth, margins and risks sit inside the sector, and rotation between them | `industry_compare` | the split by industry in overview, quarter, profit, val and risk; each industry's leaders |
| Industry | today's standard plus every aspect, with the family's KPIs | `kpis` | as the pilot reports, with the missing aspects added in their usual sections |
| Sub-industry | deepest on its own KPIs and players; links up to its industry report and never repeats it | `kpis`, `links_up` | money, bs (KPIs), peer and cos (every company of the sub-industry), a link to the industry report in overview |

Twins (a macro sector and a sector, or a sector and an industry, with the same companies) follow the "Levels" section above: the wider report keeps the wider view.

### The aspects
| Group | id | Aspect | What it means | Figures from | Usually in |
|---|---|---|---|---|---|
| Shape | `business` | What the businesses do | the products and services, who the customers are | pack text, filings | overview |
| Shape | `value_chain` | Value chain | from input to customer: who supplies, who makes, who sells | pack text, filings | overview |
| Shape | `sub_split` | Parts and their weights | the group split by the next level down, counts and values adding up | aggregate.split | overview |
| Shape | `organised` | Organised against unorganised | the listed and organised share of the market, where official data says it | official data, pack text | overview |
| Shape | `concentration` | Concentration and market shares | top-5 and top-10 shares of value, the leaders' shares | aggregate | overview |
| Demand | `end_markets` | End markets and segments | where demand comes from, by segment | official data, pack text | demand |
| Demand | `market_size` | Market size and growth | the market's size and growth from official data, dated | official data | demand |
| Demand | `trade` | Exports and imports | what is sold abroad and bought from abroad, from official trade data | official trade data | demand |
| Demand | `seasonality` | Seasonality | the quarters that are usually strong or weak, from FinLit's quarterly results | results_top | quarter |
| Demand | `cycles` | Cyclicality and past cycles | how revenue and margins moved in past up- and down-turns: history only | results_top yearly, pack text | drivers |
| Supply and costs | `capacity` | Capacity and its use | installed capacity and utilisation, from filings or official data | filings, official data | demand |
| Supply and costs | `inputs` | Raw materials and input costs | the main inputs and their official price series | official price series (WPI, ministries) | profit |
| Supply and costs | `energy_labour` | Energy, labour and logistics | the other costs that move margins | filings, official data | profit |
| Supply and costs | `pricing_power` | Pricing power | who sets prices and how margins held when costs moved: history only | results_top, pack text | profit |
| Money | `model` | Business model | how the companies earn, with a worked example from one company's quarter | results_top | money |
| Money | `unit_economics` | Unit economics | revenue and profit per unit (tonne, vehicle, customer, employee) where filings give it | kpis, filings | money |
| Money | `margins_5y` | Margins over five years | operating and net margins across the last five years | results_top yearly | profit |
| Money | `working_capital` | Working capital and cash conversion | how much cash the profit turns into | filings (cash flow) | bs |
| Money | `capex` | Capital spending | what the companies spend on new capacity | filings (cash flow), kpis | bs |
| Money | `debt` | Debt and balance sheet | debt to equity, net debt, and for lenders deposits, loans and bad loans | companies, kpis | bs |
| The latest results | `quarter` | The latest quarter | the quarter's sums and growth, with their group named | aggregate.quarter_sums | quarter |
| The latest results | `five_quarters` | Five quarters | the leaders' last five quarters | results_top | profit |
| The latest results | `spread` | Who grew and who fell | how many grew and fell, and the companies at each end | aggregate | quarter |
| The latest results | `mgmt_words` | Management's own words | what the companies said, quoted with document and date | filings, pack text | quarter |
| Players | `leaders` | The leaders | the largest companies side by side | companies | peer |
| Players | `mid_new` | Mid-size and new listings | the next largest and the recently listed | companies | cos |
| Players | `share_moves` | Market-share moves | who gained or lost share of revenue or value, from FinLit's figures | results_top, companies | peer |
| Players | `deals` | Deals, mergers, demergers and IPOs | the dated corporate actions that changed the group | filings, pack text | drivers |
| Players | `ownership` | Ownership | promoters, foreign and domestic institutions and funds | FinLit shareholding data, pack text | val |
| Players | `unlisted` | Unlisted and foreign-owned players | the largest unlisted players (private, foreign-owned, government, cooperative, subsidiaries of listed groups, IPO candidates) with their reported figures, period and source; never a price figure | docs/learn-deep/unlisted (regulators, industry bodies, offer documents, annual reports, rating rationales) | peer |
| Players | `insider` | Insider and SAST trades | the exchanges' insider-trading and substantial-acquisition disclosures | exchange disclosures (plan A10) | watch |
| Outside forces | `policy` | Policy and regulation | the dated rules and who they affect | official sources | policy |
| Outside forces | `schemes` | Government schemes | the central schemes that touch the group (PLI and others), from official pages | PIB, ministries, Budget | policy |
| Outside forces | `taxes` | Taxes and duties | GST, customs and other duties that apply | GST council, CBIC, Budget | policy |
| Outside forces | `world` | The world | global prices, demand and peers that move the group | official data, pack text | drivers |
| Outside forces | `currency_rates` | Currency and interest rates | the rupee and rates, and who is exposed | RBI, FBIL | risk |
| Valuation and market | `val_history` | Valuation against history and peers | P/E, P/B and returns, medians named, never a call | companies, aggregate | val |
| Valuation and market | `index_breadth` | Index and breadth | how many rose and fell over the year, the group's returns | aggregate | val |
| Valuation and market | `flows` | Fund flows | foreign and domestic flows into the group | NSDL, AMFI, pack text | val |
| What is changing | `technology` | Technology and disruption | the changes in how the businesses work, from filings and official data | filings, pack text | drivers |
| What is changing | `esg` | Sustainability and ESG disclosures | what the companies disclose (BRSR) and the rules that apply | SEBI BRSR, filings | risk |
| What is changing | `risks` | Risks and who is most exposed | each risk with the companies most exposed per the data | all | risk |
| What is changing | `watch` | What to watch next | the indicators and dates ahead: never a forecast | official calendars | watch |
| One level only (macro) | `sector_standing` | How each sector stands | every sector of the macro sector compared: value, growth, margins, P/E | aggregate.split | overview |
| One level only (sector) | `industry_compare` | The industries compared | where value, growth, margins and risks sit inside the sector | aggregate.split | overview |
| One level only (industry) | `kpis` | The industry's own measures | the family's KPIs from the companies' filings, each with its document | kpis (task #763) | bs |
| One level only (sub) | `kpis` | The sub-industry's own measures | the family's KPIs from the companies' filings, each with its document | kpis (task #763) | bs |
| One level only (sub) | `links_up` | The link to its industry | where the sub-industry sits in its industry, linking the industry report, never repeating it | groups, the parent's split | overview |

### Standard 2: the aspects the 20 Dec member run found missing (task #871, UPGRADE-PLAN L2)
The owner's Multibagg and FinLit member run of 20 Dec 2026 (parts M2, M3) found aspects FinLit's reports lacked. Value chain, seasonality, pricing power and government schemes were already aspects (task #777) and stay. The eight below are new. A report that declares `"standard": 2` at the top of its JSON accounts for them like every other aspect (covered with its evidence, or no_data / not_applicable with the reason in its method). A report without it (standard 1) is not failed for them; the audit's stats line names what it still owes ("owes standard 2: ..."), and it takes them up when it is next rebuilt. Every new report from batch 8 on is built to standard 2. No figure comes from Multibagg or any other competitor (the audit refuses a competitor as a source); describe, never advise.

| Aspect | What it holds | Levels and families | Questions it answers | Audit rule |
|---|---|---|---|---|
| `product_split` Product split within the industry | the industry's revenue or volume by product (for cement: grey, white, ready-mix), from filings or official data, with its period (`overview`) | industry, sub; every family | What is the split between products in this industry? / How much of cement sales is white cement or ready-mix? | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `entry_barriers` Entry barriers | what keeps new players out or lets them in (licences, capital needed, scale, brands, distribution, approvals), each with the figure or rule that shows it (`profit`) | industry, sub; every family | How hard is it to enter this industry? / What licences or capital does a new company need? | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `esg_metrics` ESG operating measures | the companies' own reported operating measures (emissions intensity, green power share, water, waste, safety, and the industry's own: clinker factor for cement, TSR for metals) from their BRSR, each with its year (`risk`) | macro, sector, industry, sub; every family | What are the emissions of these companies? / How much green power do they use? | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources); each measure with its year and company, from its BRSR |
| `kpi_table` Industry KPI table per company | every listed company's industry KPIs for five quarters from the Industry KPI registry, a missing value with its reason, never 0.00 (`bs`) | industry, sub; every family | What is each bank's CASA ratio, NIM and gross NPA? / Which IT company has the highest attrition? | covered: every listed company's row for five quarters; a missing value with its reason, never 0.00 (audit faults(): bank KPI 0.0%) |
| `reg_transition` Regulatory transition per company | a dated rule change and what each company has said it means for it (for lenders: expected-credit-loss provisioning against today's provisions), from filings (`policy`) | industry, sub; banks, nbfc, insurance, capital_markets, fintech | How will the new expected credit loss rules affect banks? / Which lenders need the most extra provisions? | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `rate_linked` Rate-linked book | the share of loans linked to an external benchmark, MCLR or fixed rates, and of deposits repricing within a year, from the lenders' filings and the RBI (`bs`) | industry, sub; banks, nbfc | How much of a bank's loan book is linked to the repo rate? / How fast do lenders' loan rates change when the RBI cuts rates? | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `highlights` Key highlights | a box at the top with the report's five to seven main facts, each a figure from the report with its period, built from the facts and never a call (`key`) | macro, sector, industry, sub; every family | What are the key points about this industry? / Give me the main facts in short. | covered: five to seven facts at the top, each a figure from the report with its period; never a call |
| `named_midsize` Named mid-size companies | snapshots of the next companies by value beyond the top 15, each with its figures and period (`cos`) | macro, sector, industry, sub; every family | Tell me about the smaller companies in this industry. / Which companies come after the top 15? | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |

### The aspect list as data (task #871)
`finlit/learn/aspect_meta.py` holds one record per aspect: its levels and families, the fact-file keys or outside records its figures come from, the members' questions it answers (each routed by FinLit AI's question bank, `ask/qbank.py`, and never a refusal; tested), the question-bank buckets, and its audit rule. `aspect_meta.all_records()` is what FinLit AI, the writers and the audit read; `aspect_meta.for_question()` names the aspect, and so the report section, that answers a member's question (plan B7, never a dead end). The questions, one line per aspect:

| Aspect | Questions | Facts | Rule |
|---|---|---|---|
| `business` | What do companies in this industry actually do? / Who are the customers of this industry? | pack text, companies | covered: its evidence phrase is in its section (no figure needed for a description) (aspects.check) |
| `value_chain` | How does the value chain of this industry work? / Who supplies this industry and who does it sell to? | pack text, filings | covered: its evidence phrase is in its section (no figure needed for a description) (aspects.check) |
| `sub_split` | Which parts make up this sector and how big is each? / What share of the sector's value is each industry? | aggregate.split | covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks) |
| `organised` | How much of this market is organised? / What share of the market do listed companies have? | official data, pack text | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `concentration` | How concentrated is this industry? / What share do the top five companies have? | aggregate.top5_share, companies | covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks) |
| `end_markets` | Where does demand for this industry come from? / Which segments buy the most? | official data, pack text | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `market_size` | How big is this market in India? / How fast is the market growing? | official data | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `trade` | How much does India export and import in this industry? / Do imports compete with Indian makers? | official trade data | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `seasonality` | Which quarter is usually strongest for this industry? / Is this business seasonal? | results_top | covered: evidence with a figure; history only, never a forecast (checks.CALLS, audit wording) |
| `cycles` | Is this a cyclical industry? / How did these companies do in the last downturn? | results_top.yearly, pack text | covered: evidence with a figure; history only, never a forecast (checks.CALLS, audit wording) |
| `capacity` | How much capacity does this industry have? / How much of the capacity is being used? | filings, official data, kpis | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `inputs` | What are the main raw materials and what do they cost? / How do input costs affect margins here? | official price series | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `energy_labour` | How much do power, fuel and staff cost these companies? / Do freight costs matter here? | filings, official data | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `pricing_power` | Do these companies have pricing power? / Did margins hold when costs rose? | results_top, pack text | covered: evidence with a figure; history only, never a forecast (checks.CALLS, audit wording) |
| `model` | How do companies in this industry make money? / What does one quarter's revenue turn into as profit? | results_top | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `unit_economics` | What is the revenue or profit per tonne, unit or customer? / How do unit economics compare? | kpis, filings | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `margins_5y` | How have margins changed over five years? / What is the industry's net margin? | results_top.yearly | covered: evidence with a figure; ratios on their stated basis (audit bases(), bases_rest()) |
| `working_capital` | How much of their profit turns into cash? / How long are receivables in this industry? | filings (cash flow) | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `capex` | How much are these companies spending on new capacity? / Who is expanding fastest? | filings (cash flow), kpis | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `debt` | How much debt does this industry carry? / Which companies have the most debt? | companies, kpis | covered: evidence with a figure; ratios on their stated basis (audit bases(), bases_rest()) |
| `quarter` | How did the industry do in the latest quarter? / What was revenue and profit growth last quarter? | aggregate.quarter_sums | covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks) |
| `five_quarters` | How have the leaders done over the last five quarters? / Is profit rising quarter after quarter? | results_top | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `spread` | How many companies grew last quarter? / Who grew fastest and who fell most? | aggregate | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `mgmt_words` | What did management say about demand? / What did the companies say in their results? | filings, pack text | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `leaders` | Who are the biggest companies in this industry? / How do the leaders compare? | companies | covered: evidence with a figure; ratios on their stated basis (audit bases(), bases_rest()) |
| `mid_new` | Which mid-size companies are in this industry? / Which companies listed recently? | companies | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `share_moves` | Who is gaining market share? / Who lost share of revenue? | results_top, companies | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `deals` | Were there mergers or demergers in this industry? / Which IPOs came in this industry? | filings, pack text | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `ownership` | Who owns these companies? / How much do foreign investors and mutual funds hold? | shareholding | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `unlisted` | Which big companies in this industry are not listed? / How big are the unlisted players? | docs/learn-deep/unlisted | covered: every unlisted figure with its source and period, never a price figure (audit unlisted_rules) |
| `insider` | Have promoters been buying or selling? / Were there big insider trades? | exchange disclosures | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `policy` | What rules affect this industry? / Did any regulation change recently? | official sources | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `schemes` | Which government schemes help this industry? / How much PLI money went to this industry? | PIB, ministries, Budget | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `taxes` | What GST rate applies to this industry? / What import duties apply? | GST Council, CBIC, Budget | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `world` | How do global prices affect this industry? / How do Indian companies compare with global peers? | official data, pack text | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `currency_rates` | How does the rupee affect these companies? / How do interest rates affect this industry? | RBI, FBIL | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `val_history` | What is the industry's P/E? / How does its valuation compare with its history and peers? | companies, aggregate | covered: evidence with a figure; ratios on their stated basis (audit bases(), bases_rest()); never a valuation verdict (audit faults(): valuation labels) |
| `index_breadth` | How many stocks in this industry rose this year? / What did the industry return over a year? | aggregate | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `flows` | Are foreign investors buying this sector? / How much did mutual funds put into it? | NSDL, AMFI, pack text | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `technology` | What new technology is changing this industry? / Is anything disrupting this business? | filings, pack text | covered: its evidence phrase is in its section (no figure needed for a description) (aspects.check) |
| `esg` | What ESG rules apply to these companies? / Do they publish a BRSR? | SEBI BRSR, filings | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources) |
| `risks` | What are the main risks for this industry? / Which companies are most exposed to each risk? | all | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `watch` | What should I track for this industry next? / When is the next data release or results date? | official calendars | covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources); indicators and dates, never a forecast |
| `sector_standing` | How does each sector in this group compare? / Which sector grew fastest? | aggregate.split | covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks) |
| `industry_compare` | Which industry in this sector is largest? / How do the industries compare on margins? | aggregate.split | covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks) |
| `kpis` | What numbers is this industry judged by? / What are the main KPIs for these companies? | kpis | covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources |
| `links_up` | Where does this sub-industry sit in its industry? / How big is it inside its industry? | groups, the parent's split | covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks) |

### The families
| Family | NSE industries | KPIs from filings | Not applicable (reason in `finlit/learn/aspects.py`) |
|---|---|---|---|
| banks | Banks | deposits, advances, CASA ratio, gross NPA, net NPA, net interest margin, provision coverage, credit cost, capital adequacy | capacity, inputs, energy_labour, value_chain, trade |
| nbfc | Finance | assets under management, disbursements, gross stage 3, net interest margin, cost of funds, capital adequacy | capacity, inputs, energy_labour, value_chain, trade |
| capital_markets | Capital Markets | average daily turnover, active clients, assets under management, market share | inputs, capacity, trade |
| insurance | Insurance | gross written premium, value of new business, VNB margin, persistency, combined ratio, solvency ratio | capacity, inputs, energy_labour, value_chain, trade |
| fintech | Financial Technology (Fintech) | payment volumes, users, take rate | inputs, capacity |
| it_services | IT - Software, IT - Services | constant-currency growth, deal wins (TCV), headcount, attrition, utilisation, revenue by geography | inputs, capacity |
| it_hardware | IT - Hardware | volumes, order book | - |
| pharma | Pharmaceuticals & Biotechnology | US revenue, India revenue, R&D spend, ANDA filings and approvals | - |
| healthcare_services | Healthcare Services | beds, occupancy, ARPOB, tests or patients served | trade |
| medtech | Healthcare Equipment & Supplies | volumes, export share | - |
| autos | Automobiles, Agricultural, Commercial & Construction Vehicles | volumes by segment, average selling price, EV share, exports | - |
| auto_parts | Auto Components | revenue by customer segment, export share, content per vehicle | - |
| capital_goods | Aerospace & Defense, Electrical Equipment, Industrial Manufacturing, Industrial Products | order inflow, order book, book-to-bill, execution | - |
| chemicals | Chemicals & Petrochemicals, Fertilizers & Agrochemicals | volumes, realisation, capacity utilisation, subsidy receivables | - |
| construction | Construction | order book, order inflow, execution | - |
| building_materials | Cement & Cement Products, Other Construction Materials | volume, capacity, EBITDA per tonne, realisation per tonne | trade |
| consumer_durables | Consumer Durables | volumes, channel mix, PLI production | - |
| consumer_services | Retailing, Leisure Services, Other Consumer Services | stores or rooms, same-store growth, revenue per square foot or room, occupancy | trade |
| fmcg | Diversified FMCG, Food Products, Personal Products, Household Products, Beverages, Cigarettes & Tobacco Products, Agricultural Food & other Products | volume growth, rural and urban growth, gross margin, advertising spend | - |
| metals | Ferrous Metals, Non - Ferrous Metals, Diversified Metals, Minerals & Mining, Metals & Minerals Trading | production, sales volume, EBITDA per tonne, realisation | - |
| oil_gas | Oil, Gas, Petroleum Products, Consumable Fuels | throughput, gross refining margin, marketing margin, production, volumes | - |
| power | Power, Other Utilities | capacity (MW), generation, plant load factor, receivables days | - |
| realty | Realty | pre-sales, collections, area sold, net debt | trade |
| transport | Transport Infrastructure, Transport Services | cargo or passenger volumes, fleet, yield | - |
| business_services | Commercial Services & Supplies, Engineering Services, Public Services | order book, headcount | inputs, capacity |
| telecom | Telecom - Services, Telecom - Equipment & Accessories | subscribers, ARPU, data use per user, tower tenancy | - |
| media | Media, Entertainment, Printing & Publication | advertising revenue, subscription revenue, screens | - |
| textiles | Textiles & Apparels | volumes, export share, cotton cost | - |
| paper | Paper, Forest & Jute Products | volumes, realisation, pulp and wood cost | - |
| diversified | Diversified | revenue by business | - |

## Unlisted companies too (task #792, plan A12a; the owner, 18 Dec 2026)
"In the deep documents there should be also unlisted companies, not only listed companies." Every deep document, at every level, covers its group's unlisted players beside the listed ones: private and foreign-owned companies, government-owned ones, cooperatives, subsidiaries of listed groups and IPO candidates.
- **Where their figures come from:** a checked, source-cited file per doc, `docs/learn-deep/unlisted/<doc_id>.json` (shape in `finlit/learn/unlisted.py`, the A12b pipeline's seed shape: one row per figure with value, unit, period, source kind, link, page and the exact quote). The fact builder copies it into the fact file (`unlisted`); the number check traces each figure to it. Free sources only: the company's results where it files them for listed debt (BSE, NSE), its offer document (SEBI), regulators' company-wise tables (RBI, IRDAI, AMFI, TRAI, PNGRB, PPAC, CEA), industry bodies' maker-wise figures (SIAM, FADA, ACMA, Pharmexcil, NASSCOM), MCA's free master data, its own annual report on its own site, and the SEBI-registered rating agencies' published rationales (`checks.REGULATED_DISCLOSURE`, allowed for an unlisted company's figures only). Never an unlisted-share dealer, a paid database, a news estimate or another research site.
- **Signs as the source writes them (task #817, 18 Dec 2026):** a value carries its sign, and its quote must show the same number with the same sign: a minus sign (`-696`), accounts' brackets (`(59,051.92)` is -59051.92), "a loss of 53", or "a decrease of 4.32" all read as negative; a sign that differs is refused. A loss is a negative profit under the profit measure (`net_profit` -53), never a loss-named measure (`net_loss` is refused). A source table whose brackets hold shares, not negatives (the RBI's "(36.9)" share of the total), says so with `"brackets": "share"` on that row, and one whose brackets hold a second figure (the Ministry of Ports' "(13.54)" million TEUs beside the tonnes) with `"brackets": "figure"`.
- **In the report:**
  - *The industry today:* the shape counts listed and unlisted players where an official total exists (a regulator's or industry body's count), with its date and source.
  - *Scale and peers:* a table of the major unlisted players (revenue, profit, size measures such as deposits, premium, volumes or capacity; market share only on the official industry total from the regulator or industry body), each figure with its period and source.
  - *Company snapshots:* the largest unlisted players get their own `<h3>` after the listed ones, each ending with a link to its source (never to `/stocks/`).
  - The A11 aspect `unlisted` ("Unlisted and foreign-owned players") is covered, or says "no data yet" with the reason when the file does not exist yet, or "none of note" when the industry has no unlisted player of size.
- **Rules:** an unlisted company never gets a market value, P/E, P/B or return (it has no price), and its figures are never live marks (they change only when its source publishes again). Its figures are reported figures with their period, never estimated. Listed-only sums, shares of value and medians stay listed-only and say so ("the 41 listed banks"). The audit (`unlisted_rules`) refuses a figure without its source, quote or allowed host, an unlisted company linked to a stock page or given a live figure, and the aspect covered without the file.

## Sections (in this order; `key` · title · access · least words of prose, tables not counted)
| # | key | Title | Access | Prose | What it holds |
|---|---|---|---|---|---|
| 1 | key | Key highlights | free | - | 6-8 bullets, each one fact with its number and period |
| 2 | overview | The industry today | free | 300 | What the industry does, its shape (how many companies, combined value, how concentrated), the operating environment; a table: indicator · latest · date · what it means |
| 3 | demand | Demand and market size | paid | 300 | Where demand comes from, by segment, with the dated official figures; a table |
| 4 | money | How companies here make money | paid | 300 | The business model and its economics, with a worked example: one large company's latest quarter from revenue to operating profit to net profit, figures from the fact file |
| 5 | quarter | The latest quarter in numbers | paid | 300 | The quarter's sums and growth (year on year and on the quarter before), how many grew and fell, what explains the spread; a table |
| 6 | peer | Scale and peers | paid | 150 | The peer table (largest 15-20 companies: value, P/E, P/B, ROE, ROCE, operating margin, sales growth, 1 year) and what it shows |
| 7 | profit | Profitability and margins | paid | 250 | Five quarters of operating margin and profit for the leaders; who widened or narrowed and why, as reported; a table |
| 8 | bs | Balance sheet and quality | paid | 250 | Industry-specific: deposits, loans and bad loans for banks; debt, ROCE and cash conversion for others; a table |
| 9 | drivers | Growth drivers | paid | 400 | 4 sub-headings (`<h3>`), each 80-130 words with its evidence |
| 10 | policy | Policy and regulation | paid | 200 | The dated rules and measures that matter; a table: measure · date · who it affects |
| 11 | val | Valuation in context | paid | 200 | Medians and ranges, how the leaders compare with their own growth and returns. Describe only: never "cheap", "expensive", "attractive" or "undervalued" |
| 12 | risk | Risks and who is most exposed | paid | 300 | 5 sub-headings, each 60-90 words: the risk, why it matters, which companies are most exposed per the data |
| 13 | watch | What to watch next | paid | 150 | The numbers and dates that will show where the industry is heading; a table: indicator · why · when. Never a forecast |
| 14 | cos | Company snapshots | paid | 1000 | The 12-15 largest companies, each an `<h3>` and 70-110 words: what it does, its latest quarter, its ratios, what stands out; ends with a link to its company report |
| 15 | faq | Questions people ask | free | - | 6-8 questions in `<details><summary>`, each answered in 2-4 sentences with a figure |
| 16 | gloss | The terms used here | free | - | `<dl>` of 8-12 terms |
| 17 | meth | Method and sources | free | - | What the figures cover, their dates, FinLit data, and the official sources with links (official hosts only, `finlit/learn/checks.py` OFFICIAL) |

Whole report: at least 5,000 words of prose (about 5,500-7,000 is the aim) and at least 8 tables.

## Writing rules
- **Lead:** every section has `lead`, a one-line answer of at most 45 words that states a fact with a number. It does not describe the section ("This section shows…" fails the check).
- **Describe, never advise.** No buy / sell / hold / accumulate / avoid / target / "best" / multibagger / top pick, and no rating words. `finlit/learn/checks.py` CALLS holds every pattern. Write "trades at 40.9 times earnings, above the industry median of 27.9", never "looks expensive".
- **Every figure has its period:** "Jul-Sep 2026", "FY26", "as of 11 Dec 2026". A quarter label in the fact file names the quarter's last month (Sep 2026 = Jul-Sep 2026).
- **Every median and count names its group.** The fact file's medians and rose/fell counts cover the companies worth ₹100 Cr or more (`aggregate.scope`, `companies_100cr_plus`), each median over those with the figure (`with_pe`, `with_return_1y`): write "across the 84 companies worth ₹100 Cr or more with a profit", never "across the industry".
- **Never guess a cause.** When two figures disagree and the data does not say why, say they disagree; never offer a likely reason.
- **Indian style:** ₹ crore with Indian grouping (₹3,59,361 Cr), percentages to one decimal, multiples as 40.9×.
- **Plain English:** short sentences; explain each term the first time it is used.
- **Never names, quotes or imitates another research site.** The text is FinLit's own.
- **HTML only from the site's allowed tags** (`finlit/learn/sanitize.py`): p, h3, h4, ul, ol, li, b, em, small, table, thead, tbody, tr, th, td, caption, details, summary, dl, dt, dd, a, span, div, br.
  - Tables: `<div class="kd-tw"><table class="kd-t">`, number cells `class="kd-r"`, a rise `<span class="kd-up">`, a fall `<span class="kd-dn">`.
  - Company links: `<a class="kd-lk2" href="/stocks/SYMBOL">Name</a>`.
- **File shape:**
  - top level: `{doc_id, path, title, level: "industry", view: "full", eb: "Industry · Deep report", sub, as_of, reviewed: null, facts, type: "full", questions: [3 questions], sections: [...]}`;
  - each section: `{no, key, title, short, access, layer: "quarterly", lead, body_html, blocks: [], lenses: [], words}`;
  - `words` is the section's prose word count.
  - `lenses` tags each section for the Full report's "Read as" row (the readers: new, long, active, analyst, fund; "all" on the highlights). The pilot uses one fixed map, written by `scripts/deep_report_lenses.py`:
    key all, long, active, analyst, fund, new · overview new, long, analyst, fund · demand long, analyst, fund · money new, long, analyst · quarter active, analyst, fund, long · peer analyst, fund, long · profit long, analyst, new · bs fund, long, analyst · drivers long, analyst, fund · policy long, analyst, active · val long, fund, analyst · risk long, fund, analyst, active · watch active, fund, long · cos long, fund, analyst, active · faq new, all, long · gloss new, analyst · meth analyst.
- The page adds the disclaimer itself: "Information only, not investment advice."

## Bases and sums (task #766, the team's comparison of 18 Dec 2026)
Every mistake the team found came from a figure whose basis the fact file did not name, or a sum nobody checked. Each now has its source fixed and an audit rule (`scripts/deep_report_audit.py`, "Bases and sums") that fails the report if it comes back:
- **Name each measure with the fact file's `measures` words.** A bank's "revenue" is its **interest earned**; fees, commissions and treasury income are in **other income**; **total income** is both (HDFC Bank, Jul–Sep 2026: interest earned ₹95,132 Cr, total income ₹1,29,359 Cr). Never "revenue (interest plus other income)". A bank's operating profit is before provisions and tax and includes other income, so its operating margin is over total income. The method says what revenue is.
- **Net profit is "attributable to shareholders"** (consolidated, after minority interests; the basis EPS is quoted on). Say so in the method and at the report's first profit figure. A company's own release may give another figure (standalone, or before minorities); quote it only with its basis.
- **One P/E basis:** the market value over the last four quarters' profit attributable to shareholders, from continuing operations where a quarter had a material discontinued gain or loss (task #770) (`pe_ttm`, marked `c:SYMBOL:pe_ttm:1`; the median `a:median_pe_ttm:1` over `with_pe_ttm` companies). The method names it. The screener's stored P/E (`pe`) can be the data provider's own, of its own date (task #770), so a deep report never quotes it or marks it. The median counts only companies with four quarters of results in FinLit's stored data: name the count.
- **A split adds up.** Splitting the industry (private, public, other banks) uses `aggregate.split`, all its rows, "Not classified" included; a table's count column and a paragraph's "N listed" figures add up to the total.
- **Nothing counted twice.** Where `aggregate.overlap` names a company inside another's results (Grasim Industries holds UltraTech Cement), every sum, share, top-5/top-10 and quarter total leaves it out (the nightly figures do the same, from the one list `finlit/learn/measures.py`); the method names it. The `_with_overlap` figures are never quoted as the industry's.
- **A listing that no longer trades is not a company of the group** (A3 batch 1, 18 Dec 2026). A symbol FinLit still lists after the company was merged and delisted (ICICI Securities, Inox Wind Energy) carries a stale value, P/E and results: `measures.GONE` drops it from every count, median, sum and split, the fact file names it in `aggregate.no_longer_listed`, and the method says so with its source.
- **One date.** The page's date is the date of the figures it shows (the night's, else the written date); the night's figures are dated by the day their prices traded, never by the day the scores were last worked out (a weekend run keeps Friday's date: task #869, `learn/figures.figures_day`); every "(prices of …)" and date mark is the fact file's date.
- **Charts and length (decided in task #766):** no charts yet (a chart is its own feature, with its own data and accessibility checks; proposed as its own task); length stays 5,500–7,000 words of prose (the pilot reports run 7,000–7,200 words of prose, 8,600–9,300 with tables), because the page already offers "Answers only · 2 min" and the Quick view for a short read. **Since tasks #777 and #792 (18 Dec 2026)** every report also accounts for every aspect and its unlisted players, and its method lists what is not covered and why; that adds 1,500–3,000 words, so a deep report now runs about 8,000–10,500 words of prose (measured on the 5 pilots and A3 batch 1). The minimum stays 5,000; nothing is padded to reach a length, and the page's "Answers only" and Quick view keep the short read. **Thin A3-extra docs (the coordinator's decision of 21 Dec 2026):** an A3-extra doc (no Full report in the team's pack) whose group is worth under ₹1,000 Cr in all and whose fact file carries under 1,000 words of the team's text is written at the length its data supports: the audit's prose minimums scale to 2,000 words (each section's by the same factor, `deep_report_audit.THIN_MIN_WORDS`); every other check stays, and the report says at its top that the listed data is thin and why.

### Deeper than the comparison's list (task #766, the owner's addition of 18 Dec 2026)
The team listed ten things another site's reports carry that FinLit's did not. FinLit never copies or extracts another site's text or figures; each item is a rule filled only from FinLit's own data, official data and the companies' filings, or it waits for that data. Status as of task #766:
| # | What | Rule | Status |
|---|---|---|---|
| 1, 6 | Per-company KPIs and operating figures (banks: CASA, GNPA, NNPA, PCR, CAR, credit cost; cement: volume, EBITDA per tonne; IT: constant-currency growth, deal wins, headcount; pharma: US/India, R&D; autos: volumes, EV share) | the fact builder copies `company_kpis` (task #763: each value with its document, page and quote) into `kpis`; where the fact file holds KPIs for an industry, the report carries a KPI table, each figure with its period and source document | **waits for #763** (PR #1732 open; its route needs a sign-in). The fact builder already asks for it and records `kpis.status` when it cannot read it; the audit warns when a fact file has KPIs and the report has no KPI table |
| 2 | Adjusted profit beside reported | only where a filing states the one-off (amount, quote, document, page); FinLit never works out an "adjusted" figure itself | rule in force; the pilot reports name one-offs only from the pack's dated company statements |
| 3 | Management commentary and guidance | quoted from a transcript or presentation with document, date and page, as "the company said"; never FinLit's forecast | rule in force; filled once A2/#763 keeps the passages with their page |
| 4 | A section on the industry's defining issue | one extra industry-specific section (`<h3>` sub-headings inside "Growth drivers" or "Risks", or its own section after "Policy"), chosen from filings and official data, with its evidence | rule in force for A3; the pilot's drivers and risks already carry each industry's main issue |
| 5, 8 | A regulation's estimated impact; cost sensitivity | only as history: "when X moved by Y in <period>, margins moved by Z", from FinLit's results data; never an estimate of what will happen | rule in force; nothing forecast in the pilot |
| 7 | More mid-size and new companies profiled | at least 15 company snapshots (all companies when fewer), and every company worth ₹10,000 Cr or more not profiled gets a line in a "the next largest" table (value, P/E, latest revenue growth, link) | rule for A3; the audit warns until then (measured on the pilot: Banks 6, Pharma 26 and IT 1 such companies without a line; Autos has 14 snapshots) |
| 9 | Segment outlook for the coming year | not as a forecast; allowed only as a table of what each company's management said about the next year, quoted and dated | rule for A3 (needs the commentary of item 3) |
| 10 | A contents panel down the side on desktop; share buttons | a page feature, not report text: proposed as its own task (the section bar already lists every section) | left to its own task |

After a deploy, `python scripts/deep_report_live_check.py` reads each deep report live as a visitor and compares its sections with its file (a held section is named); an administrator sees the held sections and the check results that hold them in `GET /api/admin/learn/held`.

## Live figures (task #764, plan A5, 18 Dec 2026)
The figures that move with share prices are not fixed text: each is marked, and every night FinLit fills it from its own stored scores (`finlit/learn/figures.py`, kept in the table `doc_figures`). The page, the crawler page and FinLit AI all read the same filled figures, and the stored text (`doc_section`) changes only when the words change, so a price move never makes a new section version.
- **What is marked:** a company's market value (₹ Cr), share of the industry's value, P/E (`pe_ttm`, task #766), P/B, dividend yield, 1-year, 3-month and 6-month returns and distance from its 52-week high; the industry's companies counted, total value, top-5 and top-10 shares, the medians of P/E, P/B, dividend yield and 1-year return, and how many rose or fell over the year; the date those figures are of; and a word that follows a figure's sign ("rose"/"fell").
- **What is not marked:** results (revenue, profit, margins, growth), balance sheets, official data and policy figures. They change when results or official data change, which is a rewrite of the words.
- **Marks:** `<span class="lv" data-lv="c:HDFCBANK:pe_ttm:1">16.8</span>` (a company: symbol, field, format), `<span class="lv" data-lv="a:median_pe_ttm:1">9.4</span>` (the industry), `<span class="lv" data-lv="w:c:HDFCBANK:return_1y:rose/fell">fell</span>` (a word), `<span class="lv" data-lv="d">17 Dec 2026</span>` (the date). Format: the decimals, then `g` for Indian grouping (13,48,510), `s` for a written sign (+9.4 / −10.8), `l` for lakh crore. The text inside is the figure as written; a figure the night does not hold keeps it, and its tooltip says "As written on <date>".
- **Ranking sentences stay as written, with their date:** a sentence whose meaning depends on the order of the figures ("the highest", "runs from … to …", "the largest by value is …", "below book") would be wrong the day the order changed, so its figures are not marked and it says the day they are of: "(prices of 17 Dec 2026)". The converter does this; check its list.
- **A live median is never also fixed text** (task #869, the owner's run of 20 Dec 2026: the Pharma report showed 42.1× and 34.3× for the same 43 companies). Where a group median is marked anywhere in a report, every other copy of it for the same day is marked too. A sentence that keeps a ranking as written and also quotes the median is split in two: the ranking stays dated "(prices of …)", the median is marked. A median of another group (named with its count) or of another source and day (named with its date) is allowed. The audit (`frozen_twins`) refuses a fixed copy.
- **No missing figure** (task #869): a word that needs a number followed straight by punctuation ("to .", "by ,") fails the audit (`missing_figures`).
- **Counts must agree with the sentence:** a mark on "24 of 40 rose" is only placed when the count is the fact file's own `rose_1y` / `with_return_1y`.


## Study aids on the page (task #795, FinLit AI plan D12, 18 Dec 2026)
Every Learn doc page adds three aids, read from the doc itself in the browser (`frontend/src/learn/analyst.ts`, `Analyst.tsx`): "The terms in this
report" (from section 16's `<dl>`), "Explain this table" on every table and "Check what you read" (questions from the doc's tables and terms).
What this asks of a report: section 16 defines 8-12 terms as a `<dl>` (`<dt>` the term, with its short form in brackets where the text uses one:
"Net interest margin (NIM)", so a column headed "NIM %" is explained by it); a table's first column names the rows (company, group, quarter) and
each other column holds one measure in one unit; a total, median or "All ..." row is in bold or starts with All, Total, Median, Industry or
Overall, so it is never taken for the highest or lowest row; every table has a `<caption>`.
