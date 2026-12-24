# FinLit Knowledge Centre: the second round (184 deep documents)

The owner, 24 Dec 2026, sent the roadmap "FinLit Knowledge Centre: Detailed Document Creation Roadmap". It lists 184 educational and analytical documents in 8 categories, beyond the 268 industry deep reports and the 623-question bank. In the owner's words: first complete the work in hand; then, in the second round, make a "very high level and very deep report" on each topic, "properly updated" to the latest rules and the changes coming; "not any kind of quality issue ... more than perfect"; "run multiple agents ... full deep research"; and set the pipeline for it.

The topic register, with one row per document, is in `knowledge-centre-topics.csv`. Each row gives the number, the doc id (K001-K184), the category, the title, the roadmap's scope line and the wave.

## 1. Order of work

1. **Now, until launch (25 Dec):** the launch work keeps priority: trains 29-30, the deploys and the live proofs. In parallel, one planning session (KC-PLAN) builds the pipeline below and writes three pilot documents. Nothing from it ships before the launch work is done.
2. **From the first post-launch train:** the pilots go live with their live proof. Then the writer lanes start, wave by wave.
3. Every document lands through the normal merge trains, with the same proofs as the deep reports.

## 2. Categories and waves

| # | Category | Documents | Doc ids |
|---|---|---|---|
| 1 | Macroeconomics & Economic Indicators | 20 | K001-K020 |
| 2 | Global Economy, Institutions & Financial Markets | 18 | K021-K038 |
| 3 | Mutual Funds, ETFs & Fund Investing | 45 | K039-K083 |
| 4 | IPO, Primary Markets & Capital Raising | 32 | K084-K115 |
| 5 | Alternative Investments & Private Capital | 16 | K116-K131 |
| 6 | Financial Instruments & Structured Products | 19 | K132-K150 |
| 7 | Corporate Finance, Investment Banking & Portfolio Strategy | 20 | K151-K170 |
| 8 | Financial Glossary & Market Concepts | 14 | K171-K184 |

The waves follow the roadmap's rollout sequence:

| Wave | Focus | Documents |
|---|---|---|
| 1 | Investor education: mutual funds (all of category 3) and IPO basics to the risk-factor guide (K084-K098) | 60 |
| 2 | Economic literacy and global markets: categories 1 and 2, plus the core glossary concepts K171-K182 | 50 |
| 3 | Capital markets: anchors, lock-ins, SME IPOs, FPO, rights, QIP, OFS, bonus, buyback, ESOP, green shoe, ICDR (K099-K115); bonds, T-bills, CP/CD, zero-coupon, convertibles, AT1 (K132-K137); InvITs (K125); leverage and insider trading (K183-K184) | 26 |
| 4 | Institutional finance: PE, VC, hedge funds, private credit, AIFs and the rest of category 5 | 15 |
| 5 | Advanced instruments and corporate finance: K138-K150 and category 7 | 33 |

The roadmap's waves name **NPS** and **REITs**, but neither has a document number. They are added as **K185 National Pension System** and **K186 REITs in India**, with their own register rows. The gap research in stage P0 may propose more (section 4). The coordinator decides those on the owner's standing rule ("do whatever you recommend") and records them here.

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
  - KC-1 mutual funds part 1 (K039-K061);
  - KC-2 mutual funds part 2 (K062-K083, K185);
  - KC-3 IPOs and capital raising (K084-K115);
  - KC-4 economy and global (K001-K038);
  - KC-5 alternatives and instruments (K116-K150, K186);
  - KC-6 corporate finance and glossary (K151-K184).
  - Each lane works in wave order within its range.
- The existing sessions keep their work. A K document that needs a FinLit data block asks the owning session (for example C2 for filings, A13 for the KPI registry); it doesn't build that itself.

## 6. Targets and how progress is reported

- Every document has P0-P6 done, the audit PASS and a live proof. Progress is reported as documents live out of 186, per wave.
- It goes on workspace task #796 and in the owner's half-hourly reports.
- **Expected pace, to be measured on the pilots and then restated:**
  - pilots live in the first post-launch train;
  - waves 1-2 (110 documents) about 7 days after the lanes start;
  - waves 3-5 about 5 days after that.
  - If measured pace differs, this section is corrected with the measured figure, and quality is never traded for speed.
- **Upkeep:** every K document carries a refresh rule, like the concept docs. When a rule or tax changes, the document changes too, and the regulator's page is re-read on each refresh.

## 7. Record

| Date | What changed |
|---|---|
| 24 Dec 2026 | The owner's roadmap received. Register K001-K184 written, K185 NPS and K186 REITs added, pipeline set, KC-PLAN started. |
