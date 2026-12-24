# FinLit Knowledge Centre: the second round (184 deep documents)

The owner, 24 Dec 2026, sent the roadmap "FinLit Knowledge Centre: Detailed Document Creation Roadmap". It lists 184 educational and analytical documents in 8 categories, beyond the 268 industry deep reports and the 623-question bank. In the owner's words: first complete the work in hand; then, in the second round, make a "very high level and very deep report" on each topic, "properly updated" to the latest rules and the changes coming; "not any kind of quality issue ... more than perfect"; "run multiple agents ... full deep research"; and set the pipeline for it.

The topic register, with one row per document, is in `knowledge-centre-topics.csv`. Each row gives the number, the doc id (K001-K184), the category, the title, the roadmap's scope line and the wave.

## 1. Order of work

1. **Now, until launch (25 Dec):** the launch work keeps priority: trains 29-30, the deploys and the live proofs. In parallel, one planning session (KC-PLAN) builds the pipeline below and writes three pilot documents. Nothing from it ships before the launch work is done.
2. **From the first post-launch train:** the pilots go live with their live proof. Then the writer lanes start, wave by wave.
   **Changed on 25 Dec 2026 (the coordinator, after the owner called these documents very important):** the writing of wave 1 starts now, in three lanes (KC-1, KC-2, KC-3; `knowledge-centre-briefs/lane.md`), because writing on a branch touches nothing live. Merging still waits for the launch, #2575 and the pilots' live proof.
3. Every document lands through the normal merge trains, with the same proofs as the deep reports.

## 2. Categories and waves

| # | Category | Documents | Doc ids |
|---|---|---|---|
| 1 | Macroeconomics & Economic Indicators | 20 | K001-K020 |
| 2 | Global Economy, Institutions & Financial Markets | 18 | K021-K038 |
| 3 | Mutual Funds, ETFs & Fund Investing | 46 | K039-K083, K185 |
| 4 | IPO, Primary Markets & Capital Raising | 32 | K084-K115 |
| 5 | Alternative Investments & Private Capital | 19 | K116-K131, K186, K193, K198 |
| 6 | Financial Instruments & Structured Products | 24 | K132-K150, K187-K189, K192, K195 |
| 7 | Corporate Finance, Investment Banking & Portfolio Strategy | 20 | K151-K170 |
| 8 | Financial Glossary & Market Concepts | 20 | K171-K184, K190, K191, K194, K196, K197, K199 |
| | **All** | **199** | K001-K199 |

The waves follow the roadmap's rollout sequence:

| Wave | Focus | Documents |
|---|---|---|
| 1 | Investor education: mutual funds (all of category 3) and IPO basics to the risk-factor guide (K084-K098); from the gap research K188, K190, K194-K198, which the wave's documents link to | 67 |
| 2 | Economic literacy and global markets: categories 1 and 2, plus the core glossary concepts K171-K182 | 50 |
| 3 | Capital markets: anchors, lock-ins, SME IPOs, FPO, rights, QIP, OFS, bonus, buyback, ESOP, green shoe, ICDR (K099-K115); bonds, T-bills, CP/CD, zero-coupon, convertibles, AT1 (K132-K137); InvITs (K125); leverage and insider trading (K183-K184); NPS and REITs (K185, K186); from the gap research K187, K189, K191-K193, K199 | 34 |
| 4 | Institutional finance: PE, VC, hedge funds, private credit, AIFs and the rest of category 5 | 15 |
| 5 | Advanced instruments and corporate finance: K138-K150 and category 7 | 33 |

The roadmap's waves name **NPS** and **REITs**, but neither has a document number. They are added as **K185 National Pension System** and **K186 REITs in India**, with their own register rows. The gap research in stage P0 proposed 13 more, and the coordinator accepted all of them on 24 Dec 2026, on the owner's standing rule ("do whatever you recommend"): K187-K199 (section 8c), each with its own register row. K190, K194 and K196 are in wave 1 by the coordinator's decision; K188, K195, K197 and K198 are in wave 1 too, because wave-1 documents link to them (K061, K049, K069, K039). The rest are in wave 3, the wave of the documents that link to them.

## 3. Where the documents live, and how they relate to what exists

- **New family K**, at `/learn/knowledge/<category-slug>/<doc-slug>`.
  - Stored like the deep reports: one JSON per document under `backend/finlit/learn/data/knowledge/`, with doc_id, path, title, category, as_of, sections, facts, sources, questions, aspects and reviewed fields.
  - Served by the Learn pages and read by FinLit AI's index.
  - Open sections and member-only sections follow the deep reports' split.
- **What exists today, and stays:**
  - the 268 industry deep reports;
  - 41 economy data pages (`/learn/economy/...`: GDP and GVA, CPI, WPI, IIP, PMI, current account, rupee and forex reserves, RBI policy, rates and yields, FPI/DII flows, and others);
  - 47 concept documents (B42-B94: the neutral rate, the equity risk premium, XIRR, PPP and others);
  - 7 index pages and 45 tool guides.
- A K document explains a topic in full. It does **not** copy an existing page's text. It links to the economy data page for the live figures and to the related concept documents, and those link back. The overlap map (P0) lists, for every K document, the existing pages it must link and the points it must not repeat.
- **Overlaps inside the roadmap** are kept as separate documents with different angles. Each core explanation is written once and cross-linked, as the roadmap asks:
  - K077 / K171 (alpha and beta: in fund analysis vs the general concept);
  - K078 / K172 (Sharpe and Sortino);
  - K079 / K173 / K174 (drawdown and volatility);
  - K111 / K160 (buybacks: the corporate action vs payout policy);
  - K105 / K114 (FPO, and the comparison).

## 4. The pipeline: seven stages, each with its own check

**P0. Register, overlap map and gap research (KC-PLAN, before any writing)**
- The slug registry and URLs for K001-K186.
- The overlap map against all 610 existing Learn docs and the 623-question bank (which unanswered bank questions each K document will answer).
- Gap research: topics an Indian investor needs that neither the roadmap nor the library covers. Candidates to test include small savings (PPF, EPF, NSC, SCSS), Sovereign Gold Bonds, ULIPs and insurance-linked products, demat and depositories, T+1 settlement and ASBA/UPI applications, record date and corporate-action mechanics, F&O participation rules, the taxation of virtual digital assets, and SEBI's investor-grievance routes (SCORES, ODR).
- Each candidate gets a reason and evidence.

**P1. Research pack per topic (researcher agent)**
- Facts come only from the roadmap's source hierarchy:
  - India: RBI, SEBI, AMFI, NSE, Ministry of Finance, MOSPI/NSO, DPIIT, CCI, IBBI, PFRDA, IRDAI;
  - global: IMF, World Bank, BIS, WTO, OECD, the Federal Reserve/FRED, ECB, Bank of England, US Treasury;
  - filings: offer documents, SIDs/KIMs, factsheets, index methodology documents, annual reports.
- Every fact records its publisher, document, page or section, URL, publication date and the date it was read.
- **Current rules and what is coming:** each pack holds:
  - the rule in force, with its circular number and effective date;
  - every change announced but not yet in force (SEBI board decisions, consultation papers, Budget proposals, RBI draft directions), with the stage it has reached and its expected date.
  - The document then says "data as of" and "changes announced".
- The standing network rules apply:
  - no fetching around a site's refusal;
  - crisil.com, BSE and niti.gov.in are closed to us;
  - ICRA at most one request a minute in :00-:19.
- Where a primary source is closed, the fact comes from another primary source or is left out, with the gap stated.

**P2. Fact file**
- The pack becomes the document's fact file: every figure, date, ratio, limit and rate the text may use.
- Formulas come with worked examples computed in code (CAGR, XIRR, NAV, duration, convexity, WACC, DCF, IRR/MOIC, tracking error, Sharpe/Sortino, drawdown, yield to maturity and others). The text quotes the computed result, never a hand calculation.
- Where FinLit holds live data (economy pages, fund data, IPO data, flows), the document embeds the live block rather than a copied number.

**P3. Writing (writer agent)**
- The roadmap's 13 sections, in order:
  1. Executive summary
  2. Definition and context
  3. How it works
  4. Types and classifications
  5. Key metrics and formulas
  6. India-specific framework
  7. Global context
  8. Real-world case studies
  9. Impact on investors and markets
  10. Risks and limitations
  11. What to monitor
  12. FAQs and glossary
  13. Sources and methodology
- Depth as for the deep reports:
  - 5,000 words is a floor, not a cap, with no padding;
  - every sentence carries a fact, a mechanism or an example;
  - a section with nothing true to say states the gap.
- House rules:
  - describe, never advise (no buy/sell/hold, no "you should");
  - no AI model or provider names;
  - never copy any outside site's text;
  - every figure in the fact file with its source and date.
- Case studies are real, dated and sourced (for example the 1991 balance-of-payments crisis, IL&FS, the 2020 Franklin Templeton debt-fund wind-up, Yes Bank AT1, SVB, LIC's IPO), each with what happened, why and what changed after.

**P4. Independent check (a separate checker agent, which never sees the writer's reasoning)**
- It re-reads every cited source and confirms each fact against it.
- It recomputes every worked example.
- It checks the rule in force and the announced changes against the regulator's own page on the day.
- It checks that the 13 sections are complete and deep enough for the topic, and that nothing is repeated from the existing library or from another K document.
- Any failure goes back to P1 or P3, never to a softer check.

**P5. Automated audit (CI, as for the deep reports)**
- Tests fail on:
  - a missing section;
  - a figure absent from the fact file;
  - a source without a date;
  - advice wording;
  - a provider name;
  - a dead internal link;
  - a duplicate paragraph across the library;
  - a missing "data as of";
  - an unverified formula.
- The audit must PASS with no unexplained warning. Known warnings are listed in the PR body, with the reason for each.

**P6. FinLit AI wiring and live proof**
- The document's FAQs and questions enter the question bank.
- The chunker indexes it, and answers cite it in the new conversational shape (lead, what it means, context, what to watch, follow-ups).
- The bank's pass count is measured before and after, and it must not fall.
- Live proof after deploy: the page serves all 13 sections, every link works, and FinLit AI answers three of its questions citing it.

## 5. Sessions

- **KC-PLAN (starts 24 Dec):**
  - P0 for all topics;
  - the K schema, the Learn page route and the P5 audit, test-first;
  - three pilots through P1-P6: K039 Mutual funds: complete introduction, K062 SIP, lumpsum and step-up SIP, and K084 IPO: complete introduction.
  - The pilots set the bar. Every later document is held to them.
- **Writer lanes (start after launch, once the pilots pass):** six lanes, each running researcher, writer and checker as separate agents:
  - KC-1 mutual funds part 1 (K039-K061; K188 gold routes, K198 PMS and the ladder);
  - KC-2 mutual funds part 2 (K062-K083, K185; K187 small savings, K196 investment tax, K197 nomination and unclaimed investments);
  - KC-3 IPOs and capital raising (K084-K115; K190 demat and settlement, K191 corporate actions);
  - KC-4 economy and global (K001-K038; K199 NRI investing);
  - KC-5 alternatives and instruments (K116-K150, K186; K189 insurance, K192 derivatives rules, K193 virtual digital assets, K195 fixed deposits);
  - KC-6 corporate finance and glossary (K151-K184; K194 investor protection).
  - Each of K187-K199 sits with the lane whose documents it is closest to; KC-4 takes only one, because it is already the largest lane (38).
  - Each lane works in wave order within its range.
- The existing sessions keep their work. A K document that needs a FinLit data block asks the owning session (for example C2 for filings, A13 for the KPI registry); it doesn't build that itself.

## 6. Targets and how progress is reported

- Every document has P0-P6 done, the audit PASS and a live proof. Progress is reported as documents live out of 199, per wave.
- It goes on workspace task #796 and in the owner's half-hourly reports.
- **Expected pace, to be measured on the pilots and then restated:**
  - pilots live in the first post-launch train;
  - waves 1-2 (117 documents) about 7 days after the lanes start;
  - waves 3-5 about 5 days after that.
  - If measured pace differs, this section is corrected with the measured figure, and quality is never traded for speed.
- **Upkeep:** every K document carries a refresh rule, like the concept docs. When a rule or tax changes, the document changes too, and the regulator's page is re-read on each refresh.

## 7. Record

| Date | What changed |
|---|---|
| 24 Dec 2026 | The owner's roadmap received. Register K001-K184 written, K185 NPS and K186 REITs added, pipeline set, KC-PLAN started. |
| 24 Dec 2026 | Stage P0 done (KC-PLAN): addresses for K001-K186, the overlap map (`knowledge-centre-overlap.csv`: 956 links, 273 primary and 218 background bank questions), gap research (`knowledge-centre-gaps.csv`: 31 candidates; 13 new documents K187-K199 proposed, for the coordinator) and the one-home rule for the roadmap's internal overlaps (section 8). |
| 24 Dec 2026 | The coordinator's decisions on P0: all 13 gap documents accepted (K187-K199; register 199 rows; lanes and waves in sections 2 and 5); the 16 folds and 2 not-needed stand; migration 343 for family K; a tax or budget figure from a page that refuses us is confirmed from another primary source that answers (the Gazette, CBDT notifications, the Finance Act, the Parliament bill text) or left out with the gap stated, never shipped as "not verified". The overlap map now has 199 rows: 997 links, 290 primary and 529 background bank questions, 501 of the 623 touched; 12 primaries moved to the new documents (section 8c). |
| 24 Dec 2026 | The P-build and the three pilots (KC-PLAN): the schema, Learn route, P5 audit, P6 bank check and migration 343 in #2575 (green); K039, K062 and K084 each researched, written and independently checked to a checker PASS (#2587, #2588, #2589); the measured times, the checkers' findings and the lessons in section 9; the role briefs in `knowledge-centre-briefs/`. |
| 24 Dec 2026 | Three measured runs of the updated briefs (K190, K194, K196) to a checker PASS (#2603, #2604, #2605): 68 agent-minutes a document, as the pilots; the rule for concept-doc collisions (DEA-06 to B93, MFD-22 to B91; the list in `knowledge-centre-briefs/concept-doc-collisions.csv`); section 9 updated. |

## 8. Stage P0 results (KC-PLAN, 24 Dec 2026)

Files: `knowledge-centre-overlap.csv` (one row per K document: path, the pages it must link, the points it must not repeat, the bank questions it answers, its angle) and `knowledge-centre-gaps.csv` (one row per gap candidate, with evidence). The address list is also `backend/finlit/learn/data/knowledge_docs.csv` in the schema pull request.

### 8a. Addresses: /learn/knowledge/<category>/<slug>

| # | Category | Category slug | Example |
|---|---|---|---|
| 1 | Macroeconomics & Economic Indicators | `macroeconomics` | K001 `/learn/knowledge/macroeconomics/gdp` |
| 2 | Global Economy, Institutions & Financial Markets | `global-markets` | K030 `/learn/knowledge/global-markets/imf` |
| 3 | Mutual Funds, ETFs & Fund Investing (and K185 NPS) | `mutual-funds` | K039 `/learn/knowledge/mutual-funds/mutual-funds-introduction` |
| 4 | IPO, Primary Markets & Capital Raising | `ipo-and-capital-raising` | K084 `/learn/knowledge/ipo-and-capital-raising/ipo-introduction` |
| 5 | Alternative Investments & Private Capital (and K186 REITs) | `alternative-investments` | K186 `/learn/knowledge/alternative-investments/reits` |
| 6 | Financial Instruments & Structured Products | `financial-instruments` | K133 `/learn/knowledge/financial-instruments/treasury-bills` |
| 7 | Corporate Finance, Investment Banking & Portfolio Strategy | `corporate-finance` | K155 `/learn/knowledge/corporate-finance/discounted-cash-flow-valuation` |
| 8 | Financial Glossary & Market Concepts | `market-concepts` | K175 `/learn/knowledge/market-concepts/duration-and-convexity` |

- The rule: the title in lower case, `&` as "and", other characters as `-`, and a trailing "complete guide / introduction / overview" dropped. Twenty-one titles that read long were set by hand (for example K001 `gdp`, K030 `imf`, K186 `reits`).
- All 186 are unique and at most 60 characters long. None holds a year or a month, so an address never goes stale.
- `knowledge` is added to the Learn reserved names, so no sector slug can take it.

### 8b. Overlap map: 186 documents against the library and the bank

- **Measured against:** 430 Learn pages, which hold the 610 docs (both views of each page) plus the 47 concept docs B42-B88. They are the 268 deep reports and other sector pages, 41 economy pages, 7 index pages and 45 tool guides. Also measured against the 623-question bank (`ask/qbank.json` 596 plus `ask/smoke.json` 27).
- **Method:** a word-weight match first proposed candidate pages and questions for each K document. Four lane agents (K001-K038, K039-K083 with K185, K084-K131 with K186, K132-K184) then read every candidate's section leads and body text and decided each row. Every path and bank id was checked to exist.
- **Results:**
  - 956 must-link pages, 2 to 8 per document.
  - Every document has its must-not-repeat points: the concrete figures, rules, worked examples and definitions the linked pages already give. Where no page overlaps, the row says "none found" and names what was searched.
  - **273 bank questions** have exactly one K document as their main answer. A further 218 are background only (504 background links).
  - So 491 of the 623 questions are touched by the register.
- **Six questions were claimed as primary by two lanes.** Each went to its most specific document, and the other keeps it as background:
  - CUR-12 to K027;
  - EDU-07 to K084;
  - CUR-11 to K145;
  - BND-18 to K049;
  - PRT-03 to K060;
  - PEQ-14 to K116, the home of IRR and MOIC.
- **Questions passed between lanes:** 25 questions one lane passed to another were placed where no other document had claimed them.
- **The 132 untouched questions are mostly live-figure or single-company asks** that a K document cannot answer:
  - COM 20 and EST 17 (one company's figures, estimates);
  - BNK 12 (one bank's NPAs);
  - NEW 10;
  - the 27 smoke questions;
  - the 5 advice asks the gate refuses.
  - Ten of them (ALT-06 to ALT-09, PFT-10, PFT-11, PFT-25, REG-04 to REG-06) are answered by the gap proposals in 8c. BNK-20 (credit scores) is left to a short library page (8c, not needed).
- **Topics with almost nothing in the library** (so their documents have little to avoid repeating):
  - IMF lending, World Bank institutions, WTO rules, Basel and the BIS, sovereign ratings, swap lines, MSCI classification, the 2008 and Asian crises;
  - NPS, SWP/STP, exit loads, KYC, fund managers, rolling returns, tracking error, SID/KIM, turnover;
  - green shoe, anchors, fixed-price issues, family offices, endowments;
  - MBS, ABS, CDOs, CDS, swaps, SPVs, AT1 and the IBC.
- **The heaviest overlaps,** where a K document must link and not re-explain:
  - K146 with B61 (the SEBI loss study, the straddle example);
  - K154 with B77 (the L&T and ITC bridges);
  - K155 with the DCF and reverse-valuation guides;
  - K168 with B79;
  - K172 with the two ratio calculators;
  - K173 with B76 and B67;
  - K181 and K182 with the flows and FDI pages;
  - K184 with B44;
  - K062 with the SIP calculator guide (its formula and step-up arithmetic stay there).

### 8c. Gap research: proposed for the coordinator's decision

- **What was tested:** 31 candidates. Each was checked against the register's scope lines, the library's text and the bank, and the rule in force was read on the regulator's own page.
- **Pages that refused the fetch (403):** rbiretaildirect.org.in, incometaxindia.gov.in, indiabudget.gov.in, the pib.gov.in release pages, iepf.gov.in, mca.gov.in and one CDSL notice. They were not worked around. The figures they hold are marked "not verified" in the CSV, and each document's researcher confirms them at P1 from another primary source.
- **Recommendation:** 13 new documents, 16 folds, 2 not needed.

| Proposed | Title | Cat. | Wave | Why (evidence in the CSV) |
|---|---|---|---|---|
| K187 | Small savings schemes: PPF, EPF, NSC, SCSS, Sukanya Samriddhi and Post Office deposits | 6 | 3 | No register or library coverage; bank asks; the rates are reset every quarter by the Ministry of Finance (the NSI table read today: PPF 7.1%, SCSS 8.2%, NSC 7.7%) |
| K188 | Sovereign Gold Bonds and exchange gold routes (SGBs, EGRs, digital gold compared) | 6 | 3 | No coverage; premature redemptions are still running (RBI release, 4 Dec 2026); Budget 2026-27 narrowed the SGB exemption; SEBI's caution that digital gold is outside its purview (PR 70/2025) |
| K189 | Insurance and investing: term cover, ULIPs and endowment plans | 6 | 3 | No coverage beyond B69; IRDAI rules; the emergency fund folds in here |
| K190 | Demat accounts, depositories and how a trade settles (T+1, T+0, costs, CAS) | 8 | 1 | The depositories appear only as an industry; T+1, optional T+0, STT and stamp duty, and CAS fold in |
| K191 | Corporate actions for shareholders: record date, ex-date and entitlements | 8 | 3 | No coverage of the mechanics; needed by K106, K110 and K111 |
| K192 | Equity derivatives in India: SEBI's rules for individual traders, costs and tax | 6 | 3 | SEBI circular 2024/132 (six measures from 20 Nov 2024 to 1 Apr 2025) and 2025/76 (expiry days); Budget 2026-27 raises STT; K145 and K146 explain the instruments, not the participation rules |
| K193 | Crypto and virtual digital assets in India: tax, reporting and status | 5 | 3 | Bank ALT-07 to ALT-09; no coverage |
| K194 | Investor protection and grievance redress: SCORES, SMART ODR, ombudsmen, who may advise | 8 | 1 | No coverage; advisers vs research analysts and finfluencers fold in; supports the advice gate's B84 answer |
| K195 | Fixed deposits: bank FDs, corporate and NBFC deposits, deposit insurance | 6 | 3 | DICGC cover of Rs 5 lakh per depositor per bank; RBI's NBFC deposit rules (FAQ of 11 Nov 2026) |
| K196 | Taxing your investments in India: capital gains, dividends, interest, losses and the Income-tax Act 2025 | 8 | 1 | K068 covers funds only; the economy page is a quick rates page; the new Act's start date makes this urgent |
| K197 | Nomination, transmission and unclaimed investments (IEPF) | 8 | 3 | SEBI circular of 29 May 2026 (up to 3 nominees, from 1 Sep 2026); IEPF folds in |
| K198 | Portfolio Management Services and the MF-SIF-PMS-AIF ladder | 5 | 4 | No PMS document; bank ALT-13 (now with K039 as stop-gap); a SEBI draft of July 2026 proposes a lower minimum, its status to be confirmed |
| K199 | Investing in India as an NRI: accounts, routes, repatriation and tax | 8 | 3 | No coverage; bank asks |

- **Folds into documents already in the register:**
  - ASBA/UPI and the T+3 listing timeline go into K087 (applying and paying).
  - RBI Retail Direct and the online bond platforms go into K132 (how individuals buy bonds).
  - Specialised Investment Funds and MF Lite go into K040, with one line in K057.
  - Direct investing abroad under the LRS goes into K060.
- **Not needed:**
  - Peer-to-peer lending: concept B45 covers it; K119 links it.
  - Credit scores: borrower-side; a short library page could answer BNK-20.
- **Ids and lanes:** if accepted, K187-K199 join the register with their own rows, and the lanes are KC-5 (K187-K189, K192, K193, K195, K198) and KC-6 (K190, K191, K194, K196, K197, K199). Wave 1 takes K190, K194 and K196, because every wave-1 fund and IPO document needs them to link.
- **Decision (the coordinator, 24 Dec 2026):** all 13 accepted, with the folds and not-needed as above. Their rows are in the register, the overlap map and the address list. Lanes are in section 5 (KC-4 takes K199, KC-5 takes K195, beside the proposal above), and waves are in section 2.
- **Bank questions moved to the new documents as their main answer** (the earlier owner keeps each as background):
  - ETF-08: K061 to K188;
  - PFT-01: K050 to K189;
  - EDU-07: K084 to K190;
  - TRD-19: K169 to K190;
  - REG-01: K146 to K192;
  - PFT-16, PFT-19, PFT-20: K068 to K196;
  - BND-21: K132 to K196;
  - ALT-13: K039 to K198;
  - ALT-12: K130 to K198;
  - MFD-25: K069 to K199.
  - Newly answered: PFT-07, PFT-10, PFT-11, REG-02, COM-37, TRD-18, TRD-20, ALT-08, ALT-09, REG-04 to REG-06, PFT-15, PFT-18, ALT-06, PFT-21, PFT-22.
- **Addresses:**
  - K187 `/learn/knowledge/financial-instruments/small-savings-schemes`
  - K188 `.../financial-instruments/sovereign-gold-bonds-and-gold-routes`
  - K189 `.../financial-instruments/insurance-and-investing`
  - K190 `.../market-concepts/demat-depositories-and-settlement`
  - K191 `.../market-concepts/corporate-actions-record-date`
  - K192 `.../financial-instruments/equity-derivatives-rules-for-individuals`
  - K193 `.../alternative-investments/crypto-and-virtual-digital-assets`
  - K194 `.../market-concepts/investor-protection-and-grievance-redress`
  - K195 `.../financial-instruments/fixed-deposits`
  - K196 `.../market-concepts/taxing-your-investments`
  - K197 `.../market-concepts/nomination-transmission-and-unclaimed-investments`
  - K198 `.../alternative-investments/portfolio-management-services`
  - K199 `.../market-concepts/investing-in-india-as-an-nri`

### 8d. Overlaps inside the roadmap: one home for each core explanation

Rule: each core explanation (the definition, the formula and the one worked example computed in code) has **one home document**. The other documents on the list link to the home and take only their own angle. The P5 audit's library-wide duplicate check (section 4, P5) enforces it: a paragraph that repeats one in its home fails.

**The five pairs the roadmap names**

| Documents | Home of the core explanation | Angle of the other document(s) | What the other must not repeat |
|---|---|---|---|
| K077 Alpha, Beta and R-Squared / K171 Alpha and Beta | **K171**: the general concept. Active return against a benchmark, beta as market sensitivity (covariance over variance), how estimation choices change the result (window, frequency, benchmark), and CAPM's expected-return reading. Its worked example uses a stock against the Nifty 50. | **K077**: alpha and beta *as read in a mutual fund's factsheet*. Which benchmark SEBI makes the fund name (its TRI), why a fund's alpha against the wrong index misleads, R-squared as the test of whether alpha and beta can be read at all, and how a fund's alpha compares with its tracking error. Its example is a fund against its own TRI. | the beta formula and its derivation; CAPM; the stock example |
| K078 Sharpe, Sortino and Information Ratios / K172 Sharpe and Sortino Ratios | **K172**: the two ratios as concepts. Excess return per unit of total risk and of downside risk, the choice of risk-free rate (India's 91-day T-bill), annualising, the normal-distribution assumption, and when the two ratios rank differently. | **K078**: fund comparison. Comparing funds inside one SEBI category, the **information ratio** (its home is here: active return over tracking error), the period-choice trap (a ratio from a 3-year window that starts at a market low), and how the FinLit fund pages and calculators show them. | the Sharpe and Sortino formulas and their single-asset example |
| K079 Standard Deviation and Maximum Drawdown / K173 Maximum Drawdown and Recovery / K174 Volatility and Standard Deviation | **K174** holds volatility (standard deviation, annualising by the square root of time, realised vs implied volatility, India VIX). **K173** holds drawdown (peak to trough, recovery time, the underwater curve, the arithmetic of recovery: a fall of x% needs x/(1-x) to recover). | **K079**: the two measures *in a fund's risk section*. Category ranges by fund type, why a fund's standard deviation and its drawdown can rank funds differently, how the riskometer differs from both, and what the SID and factsheet disclose. | the standard-deviation and drawdown formulas, the recovery arithmetic (already also in concept B76 *Recovering from a loss*), India VIX's method |
| K111 Share Buybacks / K160 Dividend Policy and Share Buybacks | **K111**: the corporate action. The routes (tender offer, open market through the exchange), SEBI's Buy-back Regulations 2018 and their changes, the record date and acceptance ratio, the tax on buybacks since 1 Oct 2024 (taxed as a dividend in the shareholder's hands), and dated Indian cases. | **K160**: payout *policy*. How a board chooses between dividends, buybacks and reinvestment, payout ratios over the cycle, signalling and residual-policy theories, and a dividend-vs-buyback comparison after the 2024 tax change, linking to K111 for the mechanics. | the buyback routes, acceptance ratio arithmetic, the regulations' clauses |
| K105 FPO / K114 FPO, Rights, QIP and Preferential Issue: Comparison | **K105**: the FPO itself (purpose, pricing against the market price, dilution, use of proceeds, dated cases such as the 2023 Adani Enterprises FPO that was withdrawn after full subscription). Each other route has its own home: K106 rights, K107 preferential, K108 QIP. | **K114**: the comparison only. One table and a decision framework on cost, speed, investor base, pricing rule, dilution, disclosure and approvals, drawn from the four homes, with a dated count of each route's use from the exchanges' data. No route is re-explained. | each route's mechanics, which live in K105-K108 |

**Other overlaps found while building the map (same rule)**

| Documents | Home | Angle of the others |
|---|---|---|
| K057 Index Funds / K058 ETFs / K080 Tracking Error and Tracking Difference | **K080** holds the two measures and their causes (fees, cash drag, replication, dividends). | K057: index construction and replication choices for an index *fund*; K058: creation and redemption, market makers, iNAV, bid-ask spread. Both cite K080's measures. |
| K049 Debt Mutual Funds / K132 Bonds / K175 Duration and Convexity / K176 YTM and YTC | **K175** holds duration and convexity; **K176** holds yields; **K132** holds the bond itself (issuer, coupon, seniority, covenants). | K049: how a debt *fund* carries these (portfolio YTM, Macaulay and modified duration in the factsheet, accrual vs mark-to-market, SEBI's duration bands), linking out for the maths. |
| K139 MBS / K140 ABS / K148 Securitisation / K149 Structured Finance / K150 SPVs | **K148** holds pooling, true sale, tranching and credit enhancement; **K150** holds bankruptcy remoteness. | K139: prepayment risk and mortgage pools (including the US 2007-08 case); K140: receivable pools and India's PTC market; K149: waterfalls and structural risk across deal types. |
| K167 Factor Investing / K168 Smart Beta / concept B79 smart-beta ETFs | **K167** holds the factors and the evidence. | K168: the index rules, turnover, capacity and backtest pitfalls; B79 stays the short concept page and is linked, not repeated. |
| K164 Diversification and Asset Allocation / K165 Strategic vs Tactical / K166 Rebalancing | **K164** holds correlation and risk contribution. | K165: the governance of policy weights vs tilts; K166: calendar vs threshold rules, with costs and tax computed. |
| K012 Balance of Payments / K013 Current Account / K014 Forex Reserves | **K012** holds the accounting identity and the full account. | K013: the current account's parts and financing; K014: reserve composition, adequacy measures and intervention. The live figures stay on the economy pages *current-account* and *rupee-and-forex-reserves*. |
| K004 Monetary Policy / K025 Global Central Banks / K003 Interest Rates | **K004** holds the tools, the corridor and transmission (RBI-led). | K025: mandates compared across the Fed, ECB, BoE, BoJ and RBI, and spillovers; K003: rates from the borrower's and saver's side. |
| K016 Yield Curve / K026 Global Bond Markets | **K016** holds the term structure and the recession signal. | K026: issuance, ownership and cross-border flows. |
| K116 Private Equity / K130 AIFs in India / concept B60 private fund fees | **K116** holds fund structure, IRR, MOIC; B60 holds fees, hurdle and carry. | K130: SEBI's AIF Regulations, categories and investor rules. |
| K124 Infrastructure Funds / K125 InvITs / K186 REITs | **K125** and **K186** each hold their own trust's rules. | K124: private infrastructure funds and global examples, linking to K125. |
| K101 SME IPOs / K102 Mainboard vs SME IPOs | **K101** holds the SME framework. | K102: the comparison table only. |
| K088 Book Building / K090 Price Band and Cut-off | **K088** holds the book-building process. | K090: the band's rules (the 120% cap on the band's width under ICDR) and the retail bidder's choices. |
| K099 Anchor Investors / K100 Lock-in | **K100** holds every lock-in schedule. | K099: the anchor portion and the reading of anchor demand, linking to K100 for the anchors' lock-in. |
| K151 Investment Banking / K104 Underwriting and Merchant Bankers | **K104** holds the Indian merchant-banker role in an issue. | K151: the business lines and their economics, globally and in India. |
| K152 M&A / K153 LBOs | **K152** holds deal structures and synergies. | K153: leverage, sources and uses, and returns. |
| K158 WACC / K159 Capital Structure | **K158** holds the cost of capital. | K159: the debt-equity choice, distress and flexibility. |
| K181 FII/FPI and DII Flows / K182 FDI vs FPI | **K181** holds the investor classes and flow data. | K182: control vs portfolio exposure and the regulatory routes. The live figures stay on *fpi-and-dii-flows* and *fdi-into-india*. |

Note on the rule's figures: figures named above (for example the ICDR 120% band cap and the 1 Oct 2024 buyback tax change) are to be confirmed from the regulator's page by each document's researcher and checker; the table sets the angle only.

## 9. The pilots (KC-PLAN, 24 Dec 2026): what they measured and what changed

K039 Mutual Funds: Complete Introduction, K062 SIP, Lumpsum and Step-up SIP and K084 IPO: Complete Introduction went through every stage. RESEARCHER,
WRITER and CHECKER were separate agents; the checker saw only the finished document and its overlap row, fetched every source fresh, recomputed
every example in its own code and searched the regulators' releases to 24 Dec 2026 for what the document missed. Each is in its own pull request,
post-launch: #2587, #2588, #2589, on top of #2575 (the code).

| Doc | Words | Sources | Facts | Rules | Changes | Examples | Cases | Checker findings (error + fix level) | Rounds to PASS |
|---|---|---|---|---|---|---|---|---|---|
| K039 | 8,483 | 28 | 165 | 34 | 10 | 10 | 4 | 22, all fixed | 4 |
| K062 | 7,517 | 21 | 104 | 16 | 4 | 57 | 5 | 18, all fixed | 3 |
| K084 | 7,754 | 22 | 129 | 27 | 6 | 10 | 5 | 23, all fixed | 2 |

**Measured time per stage** (agent-minutes, from the agents' own start and finish times):

| Doc | P1 research | P3 write | P4 check | Fixes | Re-checks | Total | Elapsed |
|---|---|---|---|---|---|---|---|
| K039 | 20.9 | 6.6 | 15.3 | 15.8 | 4.0 | 62.6 | 69 min |
| K062 | 21.8 | 8.6 | 18.2 | 12.1 | 6.2 | 66.9 | 74 min |
| K084 | 21.5 | 7.6 | 21.7 | 14.2 | 8.5 | 73.5 | 80 min |

Sizing for the lanes: about 68 agent-minutes a document as measured (fixes and re-checks are a third of it, expected to fall now that the briefs
carry the lessons below; not yet measured). At 68 minutes: wave 1 (64 documents left) about 72 agent-hours, wave 2 (98) about 111, wave 3 (34)
about 39. Six lanes each running three documents at once, as the pilots did, finish about 13 documents an hour.

**What the checkers caught, and the rule each became** (now in `knowledge-centre-briefs/writer.md` and in the code):
- A decision written backwards (K084: the 22 Dec 2026 SME change cuts the minimum application; the draft said it rises). Rule: re-read the
  direction of every announced change against the release.
- Rule dates taken from a consolidated text or a master circular's update date (seven in K084). Rule: a rule's date is the date it took effect,
  from the amendment footnotes; a rule whose parts took effect on different dates is split.
- Publication dates padded to a day the page does not print ("June 1979" as 1979-06-01). Rule and code: a source is dated as its page prints
  it, a day, a month or a year (`knowledge._published`); a statistics page with only "data as on <date>" is dated by that date, labelled so.
- Changes the research missed: SEBI circulars of 10 Jul, 18 Dec, 15 Dec, 5 Nov and 21 Jul 2026 and PRIM already notified (K039); two SEBI
  consultations (K062); the monitoring-agency paper and the Innovators Growth Platform group (K084). Rule: the writer searches the last six
  months of the regulator's releases before writing the India section.
- A regulator's own arithmetic wrong (SEBI's FAQ prints 12,000/10 = 1,000). Rule: recompute before quoting, and say so when it is wrong.
- SIP examples on a convention the FinLit calculator does not use by default. Code: `kcalc.period_rate`; examples use the calculator's default
  (annual / 12, end of month) and name it.
- Assumptions cited to a page that does not print them; internal words ("pack", "researcher") in the reader's text. Rule: an assumption is
  labelled and cites FinLit's own method entry.

**What publishing a K document needed in the code** (found by the tests once the pilots were written, all in #2575): the Learn hub and its
crawler HTML list the written K documents; the rules tables are cut so no chunk passes 480 words; FinLit AI's page registry reads
/learn/knowledge; each document's primary bank questions are in `knowledge_docs.csv` and the audit fails a document that does not claim one.

**Open, stated in the documents:** the SEC page and NPCI refused (403), so the US summary page and NPCI's UPI fee on one-time purchases are not
used; EUR-Lex and IOSCO refused, so the K039 comparison is with the US Act only (from the US Government Publishing Office compilation, which
says it is not the official text).

**P6 (live proof that FinLit AI answers three questions citing each document)** waits for the coordinator's merge after launch.

### 9a. The measured runs of the updated briefs (24 Dec 2026)

K190 (demat, depositories and settlement), K194 (investor protection and grievance redress) and K196 (taxing investments, the 2025 Act) went
through every stage with the briefs in `knowledge-centre-briefs/`, each to a checker PASS, in their own pull requests on #2575.

| Doc | Words | Sources | Facts | Rules | Changes | First check (error / fix / note) | Re-check rounds | P1 | P3 | P4 | Fixes | Re-checks | Total (agent-min) | PR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K190 | 9,034 | 48 | 120 | 40 | 10 | 3 / 8 / 15 | 1 | 21.0 | 9.2 | 18.3 | 8.1 | 5.3 | 61.9 | #2603 |
| K194 | 12,170 | 56 | 177 | 32 | 2 | 4 / 12 / 11 | 2 | 26.9 | 9.1 | 19.6 | 16.8 | 15.1 | 87.5 | #2604 |
| K196 | 8,908 | 12 | 139 | 34 | 8 | 2 / 9 / 11 | 1 | 21.3 | 7.7 | 14.5 | 9.4 | 2.3 | 55.2 | #2605 |

**Sizing (the coordinator's decision): plan at 68 agent-minutes a document**, the same as the pilots. The briefs made writing faster (8 to 9
minutes against 7 to 9), but research (21 to 27) and checking (15 to 20) are fixed costs, and the checkers still found two to four errors a
document, which drive the fix rounds. Wave 1 (64 documents) about 72 agent-hours, wave 2 (98) about 111, wave 3 (34) about 39.

**What the checkers caught:** the adviser fee cap's history written backwards and SEBI case wording beyond the orders (K194); STT on F&O called
non-deductible and the old PSU tax-free bonds left out (K196); stale consolidated-statement timings, T+0 coverage overstated and the
Depositories Act's start date wrong (K190). Each became a rule in `knowledge-centre-briefs/writer.md`.

**Concept-doc collisions.** 53 bank questions were both K primaries and questions a guarded concept doc (B42-B94) answers. Two collided once
written: DEA-06 (B93 against K084's title; #2589 held for a post-launch retrieval decision) and MFD-22 (B91 against K062). The coordinator's
rule: the concept doc keeps the question and the K document links to it; the guard is never touched. DEA-06 and MFD-22 left the register
(288 primaries); the full list, with each row's status, is `knowledge-centre-briefs/concept-doc-collisions.csv`.

**Code added on #2575 for these runs:** `effective_basis: "consolidated"` for a rule dated only by its consolidated text; `kcalc.charge_at` and
`kcalc.less` for tax examples.
