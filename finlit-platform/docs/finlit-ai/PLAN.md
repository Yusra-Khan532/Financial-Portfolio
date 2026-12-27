# FinLit AI: the plan to be far better than Multibagg (the owner, 18 Dec 2026)

**Read this before any FinLit AI, Learn document, RAG or search work.** It is the single plan for that work; `PROGRESS` at the end is kept
current in the same pull request as each step. How FinLit AI works today is in `docs/ASK-AI.md`; the deep report standard is
`docs/learn-deep/STANDARD.md`.

## The owner's goal, in his words (18 Dec 2026)
- "Improve our AI … Multibagg has prepared a large number of documents … minimum 300 documents … 300 to 500 documents … RAG pipeline,
  vectorizer … automatically update daily … attach those sources … can read the whole PDF or document."
- "Our 383 docs are not that deep and structured … we have to make it again."
- "We have to make a proper RAG pipeline and put all this data in vectors, as after preparing all these documents we will be removing the API AI
  dependencies and will make our own AI system … and set the pipeline that those documents will be regularly updated, whatever new comes."
- "How can we be 10x, 100x better than Multibagg AI and our own model."
- Later the same day: "I want my our model, our AI, our data should be best to best. No one should be able to compare … I don't want any kind
  of ways that our model fails or our model didn't work, our model didn't answer. I don't want that in any case." (step B7)
- "isme government schemes or kuch update hi globally woh bhi include krna … team suggestion, that should be also in pipeline … and everything
  should be covered in pipeline so data could cover everything in very best way." (steps A6, A7, A8, D13)
- "Reverse engineering the multi-bag AI's system … and then compare to ours, in which manner we are best and where we are falling": a
  comparison from public pages only (18 Dec) gave steps A9, B8 and D14.
- The team (18 Dec): "Try to inbuilt every aspect for each sector, industry, sub industry etc" (step A11).
- "In the deep documents there should be also unlisted companies, not only listed companies; apply this update everywhere" (step A12).
- "Make also the very best plan according to it that our Finlit AI should not be behind in any case": the "Never behind" table below.
- "We have to remove all our dependencies from the AI ... maybe in future we will be removing the API of all AIs, just depending on ourselves,
  and our pipeline will update our documents regularly ... AI will be very costly upcoming ... so do set up like that." (Track F, `NO-API.md`)

## Rules that hold for every step
- One step = one workspace task = one branch and pull request, proven live, as `docs/TASK-PROMPT.md` says. Never fold two steps together.
- Every number shown is traced to FinLit's data or a filing; describe, never advise; official links only; never name or copy Multibagg's text.
- The server is 2 GB and short of memory (task #542, measured 17 Dec 2026); since 20 Dec 2026 there is no budget for a bigger server (the owner:
  "we have to do all in the current server by finding out the multiple ways by your own, but the work should not be compromised in any
  case"; UPGRADE-PLAN.md 5a, task #898). Every new job fits the current server, runs in the
  quiet hours and is measured (hostwatch) before it ships; nothing slows the site in market hours. Background jobs never stop.
- Secrets only in `/opt/finlit/.env.aws`. Shared caches never mix members or plans.

## What already exists (do not rebuild; extend)
| Piece | Where | Task |
|---|---|---|
| 44 read-only tools, every tool reads the website's own routes as the member (plan respected) | `ask/tools.py`, `ask/gateway.py` | #211, #349 |
| The member's holdings, funds, ETFs, watchlists in the answer; "since you last asked"; "what's new for me" | `ask/mine.py`, ASK-AI.md | #349 |
| Every FinLit page readable by the AI (registry of 34 pages) | `ask/site_pages.py` | #614 |
| Filing passages: keywords (BM25 idf) + meaning (Perplexity embeddings, an API), fused, page-cited | `ask/passages.py`, `doc_passages` | #615 |
| Metadata-first funnel (company, document kind, period) | `ask/funnel.py` | #618 |
| A checked, page-cited article per filing (quotes and figures verified on their page) | `ask/articles.py` | #620 |
| Re-ranking by a reader (Claude Haiku, an API) | `ask/rerank.py` | #622 |
| Weekly retrieval test (page hit), correctness test (FinLit figures, IndFin-Bench), question bank (596), Iris head-to-head nightly | `ask/factcheck.py`, `irisjob.py`, `qbank.py` | #617, #623, #538, #566 |
| Learn docs cut into pieces for the AI on every load (`ai_chunk`), read by keyword tool `/api/learn/ai` | `learn/chunker.py`, `learn/loader.py` | #640 |
| FinLit's own vectors, made by the night job `own-embed` on our server (no API); measured weekly beside Perplexity's | `ask/ownvec.py`, `own_vectors` | #759 |
| Learn sections cut at their sub-headings (`ai_piece`), searched by keywords, company names and our vectors; in `/api/learn/ai`, `/api/learn/pieces` and `search_documents` | `learn/chunker.py` `pieces`, `learn/search.py` | #760 |
| Deep sector report standard, fact builder, audit; 5 pilot reports | `docs/learn-deep/`, `scripts/deep_report_*.py` | #754 |
| The scorecard: the eight measures below on one page (Console > FinLit AI), each from FinLit's own records or said to be not measured | `ask/scorecard.py`, `AiScorecard.tsx` | #761 |

Measured gaps: the Learn docs have no meaning search; one AI piece per section (the 1,500-word company section is one piece); the answer, the
embeddings and the re-ranker all need an outside API; documents are rewritten by hand; nothing checks the figures of a finished answer before it
is shown; 12 of the 26 Iris prompts were not passed on 6 Dec (7 pass, 9 partial, 10 fail against Iris 12, 9, 5).

## The scorecard (every claim of "better" is one of these numbers)
| Measure | How it is read | Target |
|---|---|---|
| Untraceable figures in answers | the answer checker (step B4) on every answer | 0 |
| Correct figures | correctness test, FinLit set and IndFin-Bench | above 95% (FinLit set) |
| Page hit at 6 | weekly retrieval test | above Multibagg's 56% at 30 |
| Head-to-head | Iris set, nightly | pass more prompts than Iris on all 26 |
| Freshness | filing time to answer time, per filing | under 1 hour |
| Coverage | companies with a deep document | every listed company with data |
| Cost | rupees per answer, Redis usage counters | most answers at zero model cost |
| Speed | first words of an answer | under 2 s for answer cards |

## Track A: the documents (depth and coverage)
- **A1. Pilot** (#754): 5 deep industry reports, the standard, the fact builder and the audit. Then the comparison against Multibagg (the
  browser-extension prompt given 18 Dec) and the fixes it shows.
- **A2. Industry KPIs from filings** (fills the gaps the pilot writers named): per industry, the measures that matter, read from every results
  filing and presentation by the article writer (#620) and checked on their page: banks (deposits, advances, CASA, GNPA, NNPA, NIM, PCR, credit
  cost, CAR), cement (volume, capacity, EBITDA per tonne, realisation), IT (constant-currency growth, deal wins, headcount, attrition,
  utilisation, geography), pharma (US, India, R&D spend, ANDA filings), autos (volumes by segment, ASP, EV share), plus cash flow, capex and net
  debt in rupees for all. Stored as a table by company, quarter and measure, with its page. This is the data moat.
- **A3. All 227 industry Full reports** rewritten to the standard, in batches of 10-20, each batch audited; then the 41 economy, 7 index and
  45 tool docs to their own standards.
- **A4. New families**: one document per listed company (built from its facts, KPIs and checked articles), scenarios (rate cut, crude spike,
  monsoon, rupee, tariffs), events (Budget, GST council, RBI policy), concepts and how-tos; mutual funds, ETFs and IPOs.
- **A5. Live numbers in documents**: prices, P/E, returns and values in deep documents come from live blocks (as the Quick view's), so the text
  changes only when results or official data change; old section versions kept to the last few (with a copy first), so the database stays
  under about 0.5 GB (estimate of 18 Dec: up to 24 GB a year otherwise).
- **A6. Government schemes and policy** (the owner, 18 Dec): a table and a document family for central schemes and policy, from official sources
  only (PIB releases, the Union Budget documents, the ministries' scheme pages, RBI, GST council): each scheme with its ministry, outlay, period,
  what it pays for, the industries it touches and, where the government publishes them, its beneficiary companies (PLI first). Linked into each
  affected industry document and company answer; updated daily from new official releases; describe only (what the scheme is and whom it
  touches, never what to buy).
- **A7. World updates inside the knowledge** (the owner, 18 Dec): the Global Desk already gathers world stories, central-bank decisions,
  commodities and currencies with its impact engine (tasks #556 to #654), and FinLit AI reads it when asked (`ask/world.py`). A7 puts the desk's
  checked daily stories and its global links of each industry into the Learn pieces and the knowledge search, so an ordinary question about an
  industry or company also sees the world moves that touch it, dated and sourced; a "World this week" document refreshed daily.
- **A8. Everything covered** (the owner, 18 Dec): an inventory of every data family FinLit holds (from the jobs registry, the routes and the
  tables: companies, filings, KPIs, shareholding, deals, corporate actions, results calendar, sectors, economy, schemes, world, funds, ETFs, IPOs,
  the member's own data), each checked three ways: can FinLit AI read it (a tool or the search)? is it in a document? is it fresh (its job's last
  run)? Shown as a coverage table on the scorecard; every gap becomes its own task until none is left. Run again monthly.
- **A11. Every aspect at every level** (the team's suggestion of 18 Dec: "Try to inbuilt every aspect for each sector, industry, sub
  industry etc"): one aspect map that every deep document, at every level, is built and audited against.
  1. *The aspects* (about 40, in 9 groups; each with what it means, where its figures come from, the section that holds it):
     shape (what the businesses do, value chain from input to customer, sub-industries and their weights, organised against unorganised,
     concentration and market shares); demand (end markets and segments, market size and growth from official data, exports and imports,
     seasonality, cyclicality and past cycles); supply and costs (capacity and its use, raw materials and input costs with their official price
     series, energy, labour, logistics, pricing power); money (business model, unit economics, margins over five years, working capital and cash
     conversion, capital spending, debt); the latest results (the quarter, five quarters, who grew and who fell, management's own words, quoted);
     players (the leaders, mid-size and new listings, market-share moves, deals, mergers, demergers and IPOs, ownership by promoters, FIIs, DIIs
     and funds, insider and SAST trades); outside forces (policy and regulation, government schemes, taxes and duties, the world: global prices,
     demand and peers, currency, rates); valuation and market (valuation against history and peers, the sector index and its breadth, fund
     flows); what is changing (technology and disruption, sustainability and ESG disclosures, risks and who is most exposed, what to watch next
     with dates).
  2. *By level*: an economy (macro) document covers the whole economy's aspects and how each sector stands; a sector document compares its
     industries on every aspect (where value, growth, margins and risks sit inside the sector, rotation); an industry document is the current
     standard plus the missing aspects; a sub-industry document goes deepest on its own KPIs and players and links up to its industry, never
     repeating it. Each level has its own template in STANDARD.md.
  3. *By family*: about 20 industry families (banks, NBFCs, insurance, IT services, pharma, autos, auto parts, cement, metals, oil and gas,
     power, telecom, FMCG, retail, real estate, capital goods, chemicals, textiles, media, logistics, travel and hotels, agri), each with its
     own aspects and KPIs (the A2 measures, extended to every family), so a bank document never asks for "capacity" and a cement document never
     for "CASA".
  4. *Proof*: the audit checks every applicable aspect is present with its evidence, or says "not applicable" or "no data yet" with the
     reason, never silently missing; each document's aspect coverage (target 100%) and its gaps on the scorecard; the 5 pilot reports re-checked
     and filled first; every A3 batch built to it from the start.
- **A12. Unlisted companies too** (the owner, 18 Dec 2026: "in the deep documents there should be also unlisted companies, not only listed
  companies; apply this update everywhere"): every deep document, at every level, covers the industry's unlisted players (private, foreign-owned,
  government-owned, cooperatives, subsidiaries of listed groups, IPO candidates) beside the listed ones, and FinLit AI can answer about them.
  1. *Sources, free only* (zero budget), each figure with its source link, period and page: the company's own results where it files them
     although its shares are unlisted (listed debt on BSE and NSE); its offer document (DRHP, RHP) on SEBI; regulators' company-wise tables
     (RBI for every bank, NBFC and payments bank; IRDAI for insurers; AMFI for fund houses; TRAI for telecom; PNGRB and PPAC for fuel; CEA and
     Grid-India for power); industry bodies' maker-wise figures already in the official list (SIAM, FADA, ACMA, Pharmexcil, NASSCOM); MCA's free
     company master data (status, incorporation, capital; never the paid documents); the company's own annual report on its own site; and the
     SEBI-registered rating agencies' published rationales (CRISIL, ICRA, CARE, India Ratings, Acuité, Infomerics, Brickwork), added to the
     checks as "regulated disclosure" hosts, allowed for an unlisted company's reported figures only. Never: unlisted-share dealers, paid
     databases, news estimates or another research site.
  2. *Data*: one table of unlisted companies (name, CIN, industry and sub-industry, ownership, what it does) and one of their reported figures
     (measure, period, value, unit, source kind, link, page, quote, fetched), filled by rule-based readers per source family (no outside model,
     Track F) and refreshed by the C1 and C2 pipelines as each source publishes (monthly for SIAM, FADA, AMFI, TRAI; quarterly for RBI, IRDAI
     and listed-debt results; on filing for offer documents; yearly for annual reports and rating rationales). Until the readers run, a deep
     report's unlisted figures come from a checked, source-cited file per industry (`docs/learn-deep/unlisted/<doc_id>.json`), read by the fact
     builder like every other fact.
  3. *In the documents*: the overview's shape counts listed and unlisted players where an official total exists; "Scale and peers" adds a table
     of the major unlisted players (revenue, profit, size measures, market share from the industry body or regulator, with the period and
     source of each); market shares use the official industry total, so listed and unlisted sit in one picture; "Company snapshots" adds the
     largest unlisted players (no share-price figures); A11's "players" group gains the aspect "unlisted and foreign-owned players". Rules: an
     unlisted company never gets a market value, P/E, P/B or return (it has no price); its figures are reported figures with their period, never
     estimated and never live; listed-only sums and medians stay listed-only and say so, a "listed and unlisted" total is labelled as one; a
     snapshot links to its source, not to a stock page. The audit checks each unlisted figure against its source file and its link host.
  4. *Everywhere else*: FinLit AI's search and entity names include the unlisted companies (an answer names them as unlisted and gives the
     source and period); the Learn search and the industry pages list them; A8's coverage table and the scorecard count them; C1 flags a
     document when an unlisted figure is updated; a sub-industry document goes deepest on them. The 5 pilots and every A3 batch include them
     before they ship.
- **A9. Official alternate data** (from the public comparison of 18 Dec): UPI volumes (NPCI), vehicle registrations (VAHAN), GST collections
  (GSTN / Finance Ministry), mutual fund flows (AMFI), each from its official page with its link and date, stored by month, in the economy
  documents and readable by FinLit AI; linked to the industries each one describes (vehicles to autos, UPI to payments and banks).

## Track B: our own retrieval and answers (RAG, fewer APIs)
- **B1. Own vector search**: an open embedding model run on our own server (sized to the memory measured then; about 25-120 MB) for Learn
  pieces and filing passages; hybrid keywords + meaning + re-ranking; Perplexity embeddings removed. Measured by the weekly retrieval test before
  and after; it must not fall.
- **B2. Better pieces**: long sections split at sub-headings (each company snapshot, each risk, each driver its own piece), with doc, section,
  as-of date and access in each piece; the Learn docs join the same search as the filings.
- **B3. Answer cards without a model**: questions the documents answer (what, how much, explain, compare, define) get a structured card from
  pieces and live data, with source chips; the 500 most-asked questions precomputed nightly. The question bank and the logs measure the share
  answered this way.
- **B4. Every figure checked before it is shown**: the answer's figures traced to the tool results and documents of that answer (the audit's
  method, live); an untraced figure is removed or the answer held, and each figure carries a "verified" mark that opens its source.
- **B5. Own re-ranker**: a small open cross-encoder in place of the Haiku reader, if B1 shows the memory for it; else stays.
- **B6. Our own answer model (decision with numbers)**: after B3 measures the share still needing a model, compare Haiku as fallback against a
  self-hosted open model on free machines only (no budget, the owner 18 Dec 2026; the routes are in `NO-API.md` "Zero budget"). Then: distil a small open model on thousands of verified,
  audited FinLit answers (the question bank, the logs, the checked articles), so the model is ours and trained only on checked text.
- **B7. Never a dead end** (the owner, 18 Dec; task #771): no question ends in an error, a blank or "could not answer". A ladder for every
  failure: the main engine, a stand-in engine (also after a refusal, an empty answer or a failure after the first words), an answer card from
  FinLit's own data without a model (B3), then a sourced "what FinLit has on this", never an invented figure. Redis or the database being down
  never blocks a question. Every failure and every unanswered question counted (no member text shared) with a scorecard row, target 0; a daily
  drill asks the question bank with each outside API switched off.
- **B8. The head-to-head again** (from the public comparison of 18 Dec): the 26 prompts of 6 Dec (FinLit 7 pass, 9 partial, 10 fail; Iris 12, 9,
  5) asked again after B1, B2, B4, A2 and A5, the result on the scorecard, and every prompt still not passed turned into its fix (D9).

## Track C: freshness (the update pipeline)
- **C1. Nightly facts**: the fact builder runs from the database (not the public API) for every industry; a document whose figures moved is
  flagged.
- **C2. Filing-day updates**: a new results filing, presentation or transcript updates its company document, its industry's "What changed" lines
  and the search index the same evening; target under 1 hour from filing.
- **C3. Rewrites on results season**: flagged sections rewritten (by a model in batch or in a session), audited, then published; failing text is
  held, never shown.
- **C4. "Since you last read" on every document**, and "tell me when" for a topic, company or document.

## Track D: what Multibagg cannot copy easily (the 10x and 100x points)
- **D1. Your portfolio inside the knowledge**: exposure answers that join documents with holdings ("which of my holdings depend on US sales",
  "how much of my money is in companies whose profit fell"); extends #349, describe only.
- **D2. Calculations as tools**: history tests (what happened before, never a forecast), sensitivity (repo rate to bank margins, crude to paint
  margins, from measured cost shares), plain-language screens returning tables.
- **D3. Management promise tracker**: what each company said in its call against what it reported next, dated, from transcripts and results.
- **D4. The connection map**: company, industry, raw material, customer, policy, indicator; for second-order questions.
- **D5. Research on demand**: a deep report for any company, industry, theme or comparison, built in minutes from facts, KPIs and checked
  articles, audited before it is shown; Multibagg has 257 fixed sector reports.
- **D6. A time machine**: every document's earlier versions kept (A5's last few, plus one per quarter): "what did the Banks report say a year
  ago, and what changed".
- **D7. Proof you can open**: every figure opens the filing page with the line highlighted; every answer can be replayed on the same data.
- **D8. Hindi and reader levels**, charts drawn from data in answers, voice later.
- **D10. The AI comes to you**: a morning brief per member (new filings, results and policy moves touching their holdings and follows, each with
  its figure and source) and alerts when a holding's measure breaks its own trend or a company reports outside what it said it would; describe only.
- **D11. Questions without a meter**: once most answers cost nothing (B3, B6), every plan can ask far more than Multibagg's plan limits allow.
- **D12. From reader to analyst**: each deep document with its terms, a short self-check, and "explain this table" on every table, so FinLit is
  where a beginner learns to read an industry, not only where an expert looks one up.
- **D9. The learning loop**: every thumbs-down and every unanswered question goes into the test sets and decides the next documents.
- **D13. Team suggestions in the pipeline** (the owner, 18 Dec): the team's suggestions (a workspace task or note marked "AI suggestion", and
  the team's comparison and check reports) are read by the coordinating session at every check-in, each answered on the workspace with what
  will be done and when, and turned into a plan step, a document fix or a test question; the suggestion's status is kept on the workspace, so
  nothing the team suggests is lost.
- **D14. Broker import, read-only** (from the public comparison of 18 Dec): a member links one broker account to bring in holdings only (never
  orders, never trading permission), first one broker; the holdings feed D1's exposure answers and D10's brief; consent and removal in one click;
  nothing stored beyond the holdings. Needs the broker's developer account (for the team).

## Track F: independence from outside AI (the owner, 18 Dec 2026; task #780)
The full plan, the audit of the 22 outside-AI call sites and the measures are in `docs/finlit-ai/NO-API.md`. In short: measure every call, keep
every checked outside output as our own training data while the keys work, give every feature a mode with no outside model, run FinLit daily
with every outside key off and count what fails, then switch off feature by feature on numbers.
- **F0. Measure every outside call**: one ledger for every call by feature (Gemini, filing articles and KPIs added); Console "Outside AI by
  feature" and a scorecard row.
- **F1. Keep what the outside models teach us, now**: checked outside outputs kept with their inputs as training pairs (never a member's own
  data), copied off the server with the backups. Urgent: the pairs can only be made while the keys work.
- **F2. One switch and the daily no-model drill**: a mode per feature (outside, local, off) and one global `ai_outside` switch; local mode never
  calls an outside host (a test); the daily drill with B7 asks the question bank with `ai_outside` off and records the share answered.
- **F3. A local mode for every feature that has none**: rules, templates and checked quotes for the Prism summary, filing articles, KPIs, concall
  summaries, SWOT wording, earnings answers, company briefs, the checks and graders and the Global Desk lines; each measured against the outside
  output before it can switch.
- **F4. Our own finding**: B1b (one shared question-vector process, not one copy per web worker) and B5; Perplexity dropped for vectors after
  the weekly test.
- **F5. Answers from quoted sentences**: explain / why / what changed answered from the best pieces' own sentences with sources, figures checked.
- **F6. Our own writer**: a small open model on free machines (GitHub Actions through the offload contract, Kaggle's free GPU hours, an Always
  Free VM), batch writing and nightly precomputed answers first, then a rung of the answer ladder before any outside model. No paid server or GPU.
- **F7. Our own model trained on our checked text**: F6's model fine-tuned on F1's pairs on a free GPU (Kaggle, Colab); a feature moves only
  when it scores at least equal.
- **F8. Switch off**: each feature local after 2 weeks passing; the owner removes the keys.

## Never behind: every area of the public comparison closed (18 Dec 2026)
The owner: "As in the comparison we found at many places, Finlit AI is behind. So make also the very best plan according to it that our Finlit AI
should not be behind in any case." The comparison (public pages only) and a read of FinLit's own code gave the gaps below. Each row has a target
that puts FinLit ahead, not level, the steps that reach it, the session that builds it and a date to check it; the comparison is re-run when the
rows land (B8 for the answers, the whole table for the rest). Dates are targets, measured on the live site, never assumed.

| Area | Them (public) | FinLit today | Target: ahead | Steps | Check by |
|---|---|---|---|---|---|
| Filing feed | ~30,000 announcements a month, one AI line each | FinEdge feeds announcements; it ends 20 Dec 2026; the data platform's copy is not measured | every announcement of every listed company, measured daily; a one-line summary and kind for each, within the hour; page-checked articles for results, decks and calls (they have no pages) | C0, C5, C2 | C0 20 Dec; C5 31 Dec |
| Sector reports | 257, monthly, figures fixed, no citations, 52 stale | 5 deep, audited, live figures | every aspect at every level (A11), all 227 industries deep and audited, plus 41 economy, 7 index and 45 tool docs (320), every figure live, nightly facts | A11, A3 (two sessions, split by market value), C1, C3 | 227 by 10 Jan 2027 |
| Company documents | stock pages, concall pages | company pages, concall monitor, no AI document | one audited document per listed company with data (~2,000), from facts, KPIs and checked articles | A4 | top 500 by 31 Jan |
| Answers (head-to-head) | Iris 12 pass of 26 (6 Dec) | FinLit 7 of 26 (6 Dec, before B1-A5) | more passes than Iris on the 26 and on a 100-prompt set, re-run nightly on the scorecard | B8, D9 | 24 Dec |
| Never failing | not described | stand-in engine only | no dead end; drill every night with all outside engines off | B7 | 24 Dec |
| Free and visitors | 20 questions a month free; 2 for visitors | free plan: listed questions only; visitors cannot ask | answer cards (no model cost) for visitors and the free plan behind a Console switch (recommended: 3 a day for visitors, 30 a month free), written answers stay paid | B3, E1 | 28 Dec |
| Alerts and briefs | WhatsApp, push, call reminders, briefs | in-app bell; email alerts off since 19 Nov; Global Desk briefs | a morning brief per member; web push on the installable app; reminders before results and calls; WhatsApp once the team's business account exists | D10, D15 | 31 Dec |
| Alternate data | UPI, VAHAN, GST, AMFI, shipping | AMFI flows, FPI by sector, IIP, CPI, WPI, GDP, RBI | UPI, VAHAN, GST, e-way bills, power demand, each official and linked to industries; insider and SAST trades | A9, A10 | 10 Jan |
| Portfolio | Zerodha sync, red flags, forecast | CAS import for every demat and fund house, Excel/CSV, red flags, risk, stress (wider than one broker) | exposure answers (D1), the brief (D10); a read-only broker link as an extra | D1, D14 | D1 24 Dec |
| Chat actions | manages watchlists, asks back, memory, history search | read-only tools; no asking back; memory of questions only | add to a watchlist, set an alert, save a screen from chat (each confirmed by the member); a clarifying question when a question is ambiguous; charts drawn from the answer's own data; memory the member can see and edit; search over past chats | D16, D17, D18 | 10 Jan |
| Concalls | timestamps, tone, Q&A | concall monitor; Q&A for top 300, 2 quarters | every company with a transcript, 8 quarters; promise tracker; tone described from the words used, never scored as advice | D3 | 10 Jan |
| Apps and language | iPhone app; English only | installable web app (no push); AI answers in English or Hindi | push on the installable app (D15); the AI panel and documents in Hindi (D8) | D15, D8 | 31 Jan |
| Model choice and cost | "all AI models" on the top plan | the Console picks the engine | answer cards free and instant for most questions (B3); our own model later (B6) | B3, B6 | B3 24 Dec |

New steps from this table (each its own task and pull request, like every step):
- **C0. The filing feed after FinEdge** (urgent, before 20 Dec): measure the announcements that arrive each day (count, companies, delay)
  from FinEdge and from FinLit's data platform copy; switch the dataset in Console > Data source if the platform's is as complete; fill the
  gap from the exchanges' official archives where it is not; the count shown daily on the scorecard.
- **C5. A line for every filing**: each announcement of every listed company gets its kind and a one-line summary (rules first, the
  cheapest model only where rules cannot), within the hour, with a daily cost cap; shown on the filings timeline and read by FinLit AI.
- **E1. Answer cards for visitors and the free plan**: B3's no-model cards opened to visitors and the free plan behind a Console switch, with
  daily and monthly limits; written answers stay on the paid plans (the plans of 27 Nov are unchanged until the team switches it on).
- **A10. Insider and SAST trades**: the exchanges' insider-trading and substantial-acquisition disclosures, by company, in the ownership
  pages and readable by FinLit AI.
- **D15. Push and reminders**: web push on the installable app (keys in the server's env, set by the team), reminders before a holding's
  results or call, the D10 brief as a push; WhatsApp as a channel once the team has its business account.
- **D16. Actions from chat**: add to or remove from a watchlist, set an alert, save a screen, each shown as a button the member confirms;
  a clarifying question when the question is ambiguous (which company, which period).
- **D17. Charts in answers**: a chart drawn from the figures the answer read (never from the model's words), with its source.
- **D18. Memory and history**: the facts FinLit AI keeps about the member, shown and editable; search over past chats.

## Order of work (each its own task and pull request)
A1 → B1 → B2 → scorecard live on one page → B4 → A2 → A5 → C1 → C2 → B3 → D1 → C0 (urgent) → B7 → F0 → F1 (urgent: while the keys work) → F2 → B8 → A11 and A12 (before the A3 batches) → E1 → F5 → F3 (by feature family, alongside) → A8 → A6 → A7 → A9 → A10 → D13 → C5 → D16 → D17 → D18 → D15 → A3 (batches, alongside) → D2 → D3 →
D5 → A4 → D14 → C3 → C4 → B5 and F4 → D4 → D6 → D7 → D8 → D10 → D12 → B6 (decision, free routes only), then D11 → F8 (the owner removes the keys). F6 and F7 start once F1 has pairs and F2's drill runs; they do not wait for a bigger server. Since 18 Dec several sessions build in parallel, each with
its own queue; the order above is the priority when a session takes its next step. Points that add server work (B1, B4, C2, D2, D5) ship only with measured memory figures; the 4 GB server is
asked for again on the task when a measurement shows it is needed.

## PROGRESS (keep current)
- [ ] A1 pilot: 5 reports written and audited (PR #1707, 17-18 Dec 2026). Comparison against Multibagg done by the team (18 Dec 2026, task #766):
  8 faults, each now fixed where it starts with a check that fails if it returns (task #766): a bank's revenue named as interest earned with
  other and total income beside it; the page date is the figures' date; the split by type of bank from NSE's basic industry in the fact file, adding up (19+12+9 and RBL Bank not yet classified = 41);
  one P/E basis (market value over the last four quarters' profit attributable to shareholders, `pe_ttm`, in the facts and every night; the
  stored P/E freezing is task #770; PR #1766 (merged 20 Dec 03:58 UTC) measured the P/E basis and gave FinLit's own P/E on continuing profit for every scored company); net profit named "attributable to shareholders"; cement sums leave out Grasim, The India Cements and ACC
  (one list, `learn/measures.py`, for the facts and the night); held sections listed for administrators (`/api/admin/learn/held`) and a live
  check after deploys (`scripts/deep_report_live_check.py`); charts left to their own task, length kept. Open: the Banks "drivers" and "faq"
  held live (the reason is read from the admin route) (#1816 merged; live check pending); the medians on the new basis count only companies whose results FinLit stores (IT 34 of
  84, pharma 43 of 148)
- [ ] B1 own vector search: built (task #759, PR #1715, merged 18 Dec 2026): the night job makes our vectors, the weekly retrieval test measures
  them beside Perplexity's. Open: the first night's run and test (B1 is done when they are read live); B1b, the live answer on our vectors, after
  the test shows ours are not worse, on the current server by one shared process (task #898)
- [ ] B2 better pieces: built (task #760): 12,921 pieces from 9,164 sections; the Learn docs searched with the filings. Measured on 169 questions
  (`scripts/learn_piece_eval.py`): FinLit AI's read today reached the answer for 0, whole sections for 47 (2,101 words read), pieces by
  keywords and companies for 157 (743 words read), with our vectors too for 159 (694 words). Open: the live check; the website's question vector (`OWN_QUERY_VECTORS=on`) on the
  current server by one shared process (task #898)
  Task #844 (18 Dec 2026): each risk and each driver its own piece. The 732 risk and driver sections that are one table became one piece per
  row (the industry's name, the item, and the table's header row with that row as written): 12,931 -> 15,041 pieces; a deep report's driver
  under its own sub-heading stays as it was. The search's spread counts a section's Quick view and Full report as one. Measured on 229
  questions (the 169 above plus 60 risk and driver rows, `finlit/learn/evaluate.py`), before -> after: keywords answered 213 -> 216, the
  answer in the first piece 192 -> 196, words read 663 -> 622; with our own vectors 216 -> 219, first 191 -> 195, words 611 -> 566; risk and
  driver questions 56 -> 60 and 57 -> 60 of 60. One topic question is lost by keywords only ("Is dependence on a few clients a risk for CDMO
  businesses?": BPO's "Client budgets" rows now come first). Learn has no outside vectors; the filings' modes (keywords, outside and own
  vectors) are unchanged by this step. The weekly retrieval test (job doc-search-test) now records the Learn measure beside the filings'.
- [ ] Scorecard page: built (task #761): Console > FinLit AI opens with the eight measures (GET /api/admin/ai-scorecard, `ask/scorecard.py`), each
  read from what FinLit records with its date and source, or said to be not measured yet. New records for it: every answer counted by how it was
  served and the figure lines of fresh answers (`ask:served:<day>`), and the seconds to the first words (`ask_cost_log.first_seconds`). Open: the
  live check; the correctness test has no schedule (a weekly run is a next step, with its model cost measured first)
- [ ] B4 answer figure check: built (task #762): every fresh answer's figures are looked for in what that answer read (the cards read first,
  every tool round, the document pieces), in the scales of each figure's unit; the line under the answer ("12 of 14 figures found in the data
  FinLit read for this answer") opens to each figure with a mark and the FinLit page it was found in, or "not found in what FinLit read".
  Counted every day (Redis `ask:figcheck:<day>`). Leaving out a point whose figure was not found is built and tested but switched off
  (Console > Data health > Features, "ask_figure_check_hold") until a week of counts shows how often a worked-out figure (a growth rate, a sum)
  would be cut. Open: the live check; switching the cut on from the counts; the scorecard (task #761) reading `ask:figcheck` for its
  "untraced figures" row beside the check runs
- [ ] A2 industry KPIs from filings: built (task #763): one table `company_kpis` by company, period and measure. The kept results filings,
  presentations and call transcripts of the Banks, Cement, IT - Software, Pharma and Automobiles companies are read by the model for their
  industry's measures (the plan's list, 39 measures in all), each value kept only with its quote on its page and its figure printed there, a unit
  the measure takes and a named period before the filing; cash flow, capex and net debt for every company from the yearly statements (no model).
  Read by FinLit AI with the document search and the Learn industry docs; `/api/kpis/company/<symbol>`, `/api/kpis/industry/<key>`; Console >
  FinLit AI shows the coverage. Job `doc-kpis` within $1.50 a day. Open: the live check and the first week's reads (values kept and dropped per
  industry); the deep report writers (A3) reading the table; the other 222 industries' measures
- [ ] A5 live numbers and version trimming: built (task #764): 1,171 figures marked in the 5 deep reports (215 to 264 each; ranking sentences
  kept as written and dated), filled every night from the stored scores (`doc_figures`) for the page, the crawler page and FinLit AI; the
  sections no longer change with prices. Old section versions measured every night (`/api/admin/learn/versions`), taken out with a checked
  copy (`doc_section_archive`) once the switch `learn_version_trim` is on. Open: the live check after the first night; the team reads the
  counts and switches the trim on
- [ ] B7 never a dead end: built (task #771): the fallback ladder (`ask/ladder.py`, ASK-AI.md "Never a dead end"): main engine, stand-in (also
  after a refusal, an empty answer and a failure after the first words), one retry, then an answer from FinLit's own data without a model, then
  "what FinLit has on this"; no key, Free, the month used, Redis down and Postgres down all answer; withdrawn answers keep their facts; every error
  can be asked again; every failure counted (`ask:failed:<day>`, the scorecard's Unanswered row, target 0); a refused key alerts the bell; the
  nightly drill `ai-never-dead-end` (every engine off in-process, no API cost; 40 of 40 answered, peak 185 MB). Open: the live check and the first
  week's counts; plugging the B3 answer cards into `ladder.card_hook` when B3 lands
- [ ] C0 the filing feed after FinEdge: built (task #773): the job `filing-feed-check` counts each day's announcements from FinEdge, the FinLit Data platform and FinLit's store, filing by filing, every evening hour (`/api/jobs/filing-feed`, the scorecard's Filing feed row), with the verdict on switching Announcements. Open: the first live counts (evening of 18 Dec); the team's switch in Console > Data source when the verdict says complete; the gap fill from the exchanges' archives if it says short
- [ ] D4 the connection map: built (task #811): company, industry, raw material, customer group, policy and indicator links from the classification
  and each company's own filing pages by a fixed lexicon (two pages, with sentences and pages), nightly, no model (`/api/connections`, migration
  296). Open: a FinLit AI tool over it for second-order and holdings questions; more terms
- [ ] B1b our question vector live (F4 part 2): built (task #808): the document search uses our own bge-small question vector when there is no
  Perplexity key or the question-vector mode is local, under the memory switch OWN_QUERY_VECTORS (82 MB a worker, 3.8 ms a question, measured).
  Open: the switch on once the memory allows (one shared process on the current server, task #898); the mode to local at an equal weekly page hit
- [ ] F4 = B5 our own re-ranker: built (task #800): a MiniLM-L6 cross-encoder (Apache-2.0, int8 ONNX in the image, 23 MB; +57 MB loaded, 30
  excerpts in 1.24 s on one thread, measured 18 Dec) reads the pool when the re-ranker's mode is local; the weekly retrieval test measures it
  (`local-reranked`, `own-local-reranked`) beside the Haiku reader. Open: the first weekly numbers; the live memory read with hostwatch; the mode
  switched to local only at equal page hit; B1b and dropping Perplexity's passage vectors (the rest of F4)
- [ ] F4 part 3 our passage vectors: built (task #809): with the passage-vector mode local, doc-index sends nothing to Perplexity and the search
  reads our vectors with our question vector. Open: switching the mode at an equal weekly page hit; then Perplexity's key removable (F8)
- [ ] F2 one switch and the daily no-model drill: built (task #794): a mode per outside-AI feature (outside / local / off) and the global
  `ai_outside` switch in Console > Data health > FinLit AI modes (`finlit/ai_modes.py`, migration 286); local never reaches an outside AI host
  (a network guard on both HTTP stacks, proved with the real SDKs); the drill runs with outside AI off and scores correctness against outside
  mode by the bank's code checks; ai-h2h-check skipped (not failed) with no key; the retrieval test asks its frozen set with no key. Open: the
  live check; the first night's drill with correctness; F3 builds each feature's real local way
- [ ] B8 the head-to-head again: built (task #799): the 11 Dec run passed 10 of the 13 Iris prompts in the file (Iris: 12 of all 26); Q7 (JLR read no
  company: now TMPV), T2 and N3 (the code check misread a table header's period and dates as no figure) fixed at their cause; the set grown to 100
  with 87 question-bank prompts (totals apart), run in the quiet hours. Open: the other 13 Iris prompts (the team's file is not in the
  repository); the first run on the 100 (tonight, once merged) and each prompt still not passed turned into its fix
- [ ] C1 nightly facts: built (task #802, on #1753): every Full report's facts from the database each night (`doc_facts`, migration 260), the quarter's sums as reported and from continuing operations with each one-off named, and a doc whose written figures moved flagged with what moved (`GET /api/admin/learn/facts`), within a 4-minute budget of the learn-docs run. Open: the first night read live (time and rows); the fact builder script reading `doc_facts` instead of the public API; C3 rewrites from the flagged list
- [ ] C2 filing-day updates: built (task #768): the evening job `filing-day` (outside market hours and the sector job's hours) reads each new results filing, presentation and transcript of the 500 largest companies as FinLit stores it (pages and keyword passages at once), gets its meaning and checked article, and writes one "What changed" line per company and quarter in its industry's and sub-industry's Learn doc with FinLit's own figures for that quarter; each step's time per filing at `/api/jobs/filing-day`. Measured on 30 real filings of 12 companies: stored to searchable median 44 s (at most 95 s), all What changed lines in 96 s, peak memory 264-275 MB. Open: the live minutes from the exchange's stamp (first results-season evening); the per-company document waits for A4; FinLit's own vectors stay at night (own-embed); filings in market hours wait until 15:30
- [ ] C5 a line for every filing: built (task #793): every exchange filing gets its kind and a one-line summary by rules alone (no model), job `filing-lines` every 15 min, `/api/feed` `line`/`lineKind`, the filing's headline on News & filings and read by FinLit AI. Open: the live check and the backlog's first night; BSE-only companies through BSE's own list: built (part 2, switch `filing_feed_bse`, off until the team turns it on); its live reach through the relay to be read on the server
- [ ] B3 answer cards: built (task #767): a first question the Glossary, the Learn docs or FinLit's data answer outright gets a card at once,
  no model, no question used (`ask/cards.py`): define, two terms side by side, India's economy figures, a company's figures, companies compared,
  a doc's own answered question, a doc's section; every line with its source chip and date, the advice guard, Free never served paid text; the
  nightly job `ask-cards` precomputes the 500 most-asked; counted as "computed" and as `card` on the scorecard. Measured
  (`scripts/ask_cards_eval.py`): question bank 6 of 596 (1.0%), everyday set 37 of 51 with 51 of 51 outcomes as expected, company lookups 47 of
  48, every figure traced to its source. Open: the live share from the logs (the job's first night and the scorecard's counters); widening to
  more shapes (fund and ETF figures, results of a quarter) where the logs show demand
  Own reports first (task #868, 20 Dec): an industry's combined figure is a card from its deep report's Key highlights (the report's own
  sentence, with section and date; banks ₹1,22,534 Cr, Jul-Sep 2026); a question asking an industry's sums, peer tables or KPIs reads that
  industry's Learn doc (Full report parts + KPI table) before the model, the web last (ask/ownreports.py). Next: KPI-row cards from #887.
- [ ] D1 portfolio exposure answers: built (task #769): the tool `get_my_exposure` (`ask/myexposure.py`, docs/ASK-AI.md) joins the member's
  Equity portfolio with each company's latest quarter (profit, sales), its disclosed exposures (regions and the US, exports, imports, foreign debt,
  customers, US FDA, pricing, hedging; then filing KPIs, then the labelled industry default) and its own filings' mentions, in rupees and % of the
  valued portfolio, each figure with its quarter or report and page, or said to have none; no model, no job, no table, nothing cached. Open: the
  live check signed in; funds and ETFs looked through (mine.py's disclosure files) as a next step
- [ ] D16 actions from chat: built (task #775, migration 274): "add TCS and Infosys to my IT watchlist", "remove Wipro from my watchlist", "alert me
  when TCS falls below 3,500" (price, day move, P/E, P/B, RSI, dividend yield, market cap, ROE, ROCE, debt to equity, FinLit Prism, results due,
  new filing) are read by rules (`ask/actions.py`, no model, not counted) and proposed as a card with a button; an answer that ran a screen offers
  "Save screen" from its own screener call. Nothing changes until the member presses it; then the site's own stores and routes do it (the
  watchlist store and PUT /api/me/watchlist, POST /api/alerts, the saved screens store), with Undo; every proposal and its outcome in
  `ask_actions`. On every signed-in plan (the route decides). Asking back (`ask/clarify.py`): a business group's word with no company ("tata
  results": the group's largest companies as choices) and a period that reads two ways ("this year", "last year", "recently"), answered in one
  tap, only on a first question and never again once answered. Open: the live check signed in (the team); a scorecard row for actions and
  clarifications (counted daily in `ask:served` as "action" and "clarify")
- [ ] D18 memory and history: built (task #781, migration 276): the facts FinLit AI keeps about the member (`ask/facts.py`, `ai_member_facts`),
  kept only when the member says "remember ..." in the chat or adds one in Account > FinLit AI ("What FinLit AI remembers about you": edit,
  delete, add, delete all); "forget ..." and "what do you remember about me?" in the chat; never a secret; at most 30; used in the member's own
  written answers in the note after the cached prefix (describe, never advise), and such an answer is never cached; remembering switched off
  stops both. Search over past chats in Chat History: the kept questions, their subjects and the answers' key lines on the server
  (`GET /api/ask/history?q=`), with the line that matched; this browser's list by its questions and the conversations kept here. Open: the live
  check signed in (the team)
- [ ] D17 charts in answers: built (task #779): after an answer, the tool results it read (`memory.tool_results_of`) give at most two charts
  (`ask/charts.py`): revenue and net profit by quarter or year (bars), the closing price (a line, at most 120 points), the ratios the question
  names or ROE and ROCE (lines), promoters, FII and DII (lines); the question's own kind first. Every value is a value of a tool result, a gap
  stays a gap, nothing is drawn from the model's words or from fewer than three figures; each chart says its source and date and links the
  company page; a table view ("See the figures"), a hover tooltip, a legend for two or more series (`components/AskChart.tsx`), colours checked
  for colour blindness and contrast in light and dark (`--ui-achart-*`). Sent as the `charts` event before `done`, also from the answer cache.
  No table needed (migration 275 not used). Open: the live check signed in (the team)
- [ ] D9 the learning loop: built (task #821): each thumbs-down on a FinLit AI answer labelled by the question bank (bank id, bucket, intent) and
  matched to the Learn document FinLit's search finds, counted by bank id in `ai_learning_gap` (never a member's words; migration 302); the Answer
  check's set "What members missed" (the nearest bank questions, the most missed first) and the next documents (`GET /api/admin/ai/learning`);
  `note_unanswered` ready for B7's ladder (task #771). Open: B7 calling it once merged; A8's coverage table reading the next documents
- [ ] D8 reader levels: built (task #819): Simple / Standard / Detailed on every Learn document and under every FinLit AI answer, by code from
  the same text with FinLit's Glossary (no model, no migration; the reader's choice kept in their browser). Hindi planned under D8 (an open
  translation model on the free runners after F6, figures protected by code, reviewers' sample per family, migration 299 kept for it). Open: the
  live check in all four views; Hindi after F6's first live weeks
- [ ] A3 all industry reports (15 of 227: the pilot and batch 1, task #778: Financial Services, Consumer Discretionary, Industrials, Commodities, Energy, Information Technology and Telecommunication macro sectors, Healthcare and Automobile and Auto Components sectors, Telecom - Services; each with every aspect (A11) and its unlisted players (A12a), audited). The 227 are every Full-report doc (12 macro sectors, 22 sectors, 57 industries, 136 sub-industries), ranked by value in `docs/learn-deep/A3-RANKING.md` (odd ranks one session, even the other). Task #776: the fact builder,
  the nightly live figures and the audit work at every level (`finlit/learn/groups.py`; a sub-industry no longer reads its parent's figures)
  A3 batch 2 (task #803): Telecom Cellular & Fixed line, FMCG, Petroleum Products, Refineries & Marketing, Consumer Services, Public Sector Bank,
  Power, NBFC, Consumer Durables, Auto Components; each with every aspect (A11) and its unlisted players (A12a), audited. 25 of 227.
  A3 batch 3 (task #810, PR #1821): Chemicals, Construction Materials and Services sectors, Industrial Products, Insurance, Chemicals &
  Petrochemicals and Construction industries, Exchange and Data Platform, Civil Construction and Power Generation; each with every aspect (A11)
  and its unlisted players (A12a), audited. 35 of 227 (A3-odd's count).
  A3-extra (task #862, PR #1903): the 63 NSE groups with a Quick view only, 55 of them ranked 228-282 for the pipeline (A3-RANKING.md), 8 with
  no listed company named; 37 of them have reports in the public comparison.
  A14 step a (task #890, PR #1908): deep report charts from the nightly facts, figures and NSE index valuation.
- [ ] A3-auto (task #862, `docs/finlit-ai/A3-AUTO.md`): step a built: the code-filled section templates and the handle registry (`learn/autowrite/`; every table, list and figure from the fact file, the writer only writes prose around handles it cannot change, a digit of its own holds the slot), tested on the 5 pilots and checked on the 65 session-written fact files (0 untraced figures). Next: b, the runner task on F6's offload contract.
- [ ] B7 never a dead end (task #771)
- [ ] A11 every aspect at every level (the team's suggestion of 18 Dec): built (task #777): `finlit/learn/aspects.py`, 42 aspects in 9 groups,
  3 level-only aspects (macro, sector, sub-industry) and the industry's own measures, the 57 industries in 30 families (each with its KPIs and
  the aspects that do not apply, with the reason); each deep report carries `aspects`, the audit refuses one left out and the method lists
  every one not covered with its reason (B7: never a dead end); coverage per document on the scorecard. The 5 pilots re-checked and filled:
  Banks 60.5%, Pharma 67.4%, IT - Software 75.6%, Cement 76.2%, Automobiles 79.1% covered, the rest "no data yet" with the reason (cash flow,
  capex, BRSR, insider trades A10, KPIs A2). Open: the live check; raising coverage as A2, A6, A9 and A10 bring their data
- [ ] A12 unlisted companies in every deep document, FinLit AI and the search (the owner, 18 Dec): A12b part 1 built (task #791, part of #790):
  migration 292 (`unlisted_company`, `unlisted_figure`, `unlisted_flag`, `unlisted_industry_total`, `unlisted_source`; a figure without link on its family's hosts, exact
  quote, period, value and unit is refused, and so is any price-based measure; a stored figure is never changed in place; a new newest period or
  a changed value flags the sub-industry and industry documents), the editor's register of 43 companies (`finlit/unlisted/register.json`;
  ownership "not_checked" where not sure), two rule-based readers measured on the live sources (AMFI's fund-house average AUM: 40 unlisted fund
  houses, 80 figures a quarter; TRAI's top-five broadband tables: Jio, BSNL and ACT, 8 figures a month), the per-industry files of A12a loaded
  through the same rules, the light weekday-night job `unlisted` (157 MB, 35 to 42 s measured) and the reasons for the 11 families not built yet
  (`docs/finlit-ai/UNLISTED.md`). Open: A12a's files; more readers (IRDAI, FADA, RBI, listed-debt results, rating rationales); FinLit AI's search
  and entity names, the Learn search, A8's coverage and the scorecard (A12b parts 2 and 3); the fact builder reading `figures_for_doc`.
  A12b part 2 built (task #797): the General Insurance Council's monthly flash report (29 unlisted non-life insurers, 87 figures a month; IRDAI's
  robots.txt keeps automated readers off) and FADA's monthly vehicle retail release (34 unlisted makers, 70 figures a month; SIAM is sold),
  each checked on 3 and 2 months of real releases; RBI answered 418 (not read); a second free route recorded for every family not read
  A12b part 3 built (task #801): offer documents, the SEBI-prescribed restated summary of each draft abridged prospectus (Razorpay, MSEDCL,
  NLC India Renewables read; Navi and South Eastern Coalfields refused with the reason), CINs from their first pages (MCA's free route)
- [ ] A12a unlisted companies in the deep documents (the owner, 18 Dec): built (task #792): `finlit/learn/unlisted.py` (the checked, source-cited file per doc, `docs/learn-deep/unlisted/<doc_id>.json`, in the A12b pipeline's seed shape plus optional `site` and `totals`; every company's basic industry one NSE lists, so the A12b job loads every file), the fact builder's `unlisted`, the audit's `unlisted_rules` (every figure with value, unit, period, link on an allowed host and the exact quote; never a price figure; never a stock-page link or live mark), `checks.REGULATED_DISCLOSURE` (the SEBI-registered rating agencies, for unlisted figures only), A11's aspect `unlisted`. The 5 pilots: Banks 3 unlisted banks (HSBC India, Saraswat, India Post Payments Bank) and the RBI's counts, Cement 4, IT - Software 8, Pharma 7, Automobiles 10, all read plainly from free official sources, own annual reports and rating rationales. Open: the live check; A12b's tables and readers
- [ ] B8 the head-to-head again
- [ ] E1 answer cards for visitors and the free plan; D15 push and reminders
- [ ] D15 push and reminders, part 1 built (task #854, migration 319): web push on the installable app (`finlit/push/`: RFC 8291 encryption and
  VAPID on the `cryptography` library already in the image, checked against the RFC's worked example; only the browsers' own push services are
  posted to), Account > Appearance > "Notifications on this device" (on, off, what it gets, a test, the member's other devices), the push
  handlers in `public/sw.js` (the notice's own tag, so an alert is never shown twice), and the member-alert job pushing every notice flagged for
  the browser plus, on its 19:10 run, reminders the evening before a result or an earnings call of a company in the member's portfolio or
  watchlists (Friday covers the weekend). Open: the team sets `VAPID_PRIVATE_KEY` in `.env.aws` (`python -m finlit.push.webpush keys` on the
  server); part 2, the D10 brief as a push, once D10 (#1837) merges; WhatsApp once the team has its business account
- [ ] A10 insider and SAST trades: first route built (task #820): the nightly job `insider-trades` reads the Insider Trading / SAST filings already in the feed from their PDFs by rules (SEBI Form C and the Regulation 29(1)/(2) table), keeps a row only when the form's own sum agrees, and serves them at `/api/insider/{symbol}` (migration 301, docs/finlit-ai/INSIDER.md). Checked on 9 real filings: 30 rows from 7, the 2 that do not add up refused with the reason. Open: the exchanges' own insider and SAST lists as the second source (the server's fetch is asked on task #820), the ownership page's section and the FinLit AI tool (after #1810 merges, which changes the same tool-list hashes)
- [x] A8 everything covered (task #823): `ask/coverage.py` checks every data family three ways (FinLit AI reads it, a document carries it, it is fresh); the AI scorecard's "Everything covered" row and table; stored monthly by the job `ai-coverage` (`ai_coverage_runs`, migration 303). Each gap the live table shows becomes its own workspace task.
- [ ] A6 government schemes and policy; A7 world updates inside the knowledge; D13 team suggestions
- [ ] D14 broker import, read-only: built (task #816, docs/BROKER-LINK.md): Upstox first (free API; Kite Connect is paid), consent window, the token
  used once and never stored, the holdings through the Equity portfolio's usual import review; behind the switch `broker_link` (migration 300).
  Open: the team registers FinLit's app with Upstox and sets its key and secret in .env.aws, then switches it on and checks a real account
- [ ] A9 official alternate data: built (task #826): the nightly job `alt-data` stores GST collections (the GST Network's monthly release), vehicle registrations (FADA's monthly retail data, compiled from VAHAN) and mutual fund flows (AMFI, FinLit's copy) by month with each official link and date, each release checked by its own sums (migration 308, `/api/alt-data*`, docs/finlit-ai/ALT-DATA.md); each series linked to the Learn industries it describes. Each GST release is found by itself in the GST portal's news list (links.json only a fallback, flagged when stale). UPI is recorded as refused: NPCI's robots.txt keeps automated readers off, PIB answered 403, the Department of Financial Services did not answer, RBI answered "Unauthorised Access". Open: UPI (the team can ask NPCI, PIB or RBI for access), the economy documents' section and the FinLit AI tool (after #1810, which changes the same tool-list hashes)
- [x] F0 measure every outside call (task #780): `ai/ledger.py`, one choke point; every outside call (filing articles, KPIs, the answer, bank and fact checks, the re-ranker, Gemini for earnings calls and company briefs, the AI router, plus the six features already logged) is one row of `ai_cost_log` with feature, provider, model, route, tokens, seconds, cost and outcome (failed calls too), written in batches; `ai_cost_daily` (migration 284) summed hourly by `ai-cost-rollup`; Console > FinLit AI "Outside AI by feature". No behaviour changes. Raw rows are kept (no 90-day delete: the owner's rule of 11 Dec; the estimate is in STORAGE.md)
- [ ] F1 keep the training pairs (urgent); F2 one switch and the no-model drill; F3 local modes by feature family;
  F4 our own finding; F5 answers from quoted sentences; F6 our own writer; F7 our own trained model; F8 switch off (task #780 holds the plan, `NO-API.md`)
- [ ] F6 our own writer: groundwork built (task #814, migration 297): the offloaded task `own-writer` writes short answers to the most-asked
  questions and the head-to-head set with Qwen3 1.7B (Apache-2.0, pinned, SHA-256 checked) on GitHub Actions' free CPU (Kaggle as the second
  route) from packs of FinLit's own data read as the Free plan sees it; each answer checked on the runner and again on the server (figures
  traced, advice, judgement, direction, grounding, subject) and kept or dropped; scored by the drill against outside mode; nothing shown until
  14 days at least equal. Measured: about 7 s an answer on 4 cores; 2 of 30 test packs kept, both correct (NO-API.md F6). Open: the first live
  night (the offload keys were set on the server on 21 Dec 2026, 01:00 IST), its kept share on the live store, then the ladder rung
- [ ] F3 world, part 1 (task #852, migration 287): the Global Desk's story and wire one-liners with no model (`world/local_lines.py`): the
  story's first headline that reads as a report, cleaned; the wire item's headline with its publisher; each through the model line's own check
  (schema, figures only from the headlines, the desk wording check). Shadow only: kept beside the model's line in `world_local_lines` with how
  they compare, read at `/api/admin/world-local`; nothing on the desk changes. Open: the switch (F2's mode table) once the measure is read;
  parts 2 to 5 (classification, impact cards, exposure extraction, brief prose)
- [ ] F3 local modes, filings part 1 (articles): built: `doc-articles-local` writes every kept document's article from its own sentences (no model), checked like the model's and compared with it per document (`doc_articles_local`, migration 288); FinLit AI reads it where no model article exists. Open: the live comparison numbers; KPIs, concall summaries, earnings answers and company briefs (part 2)
- [ ] F3 (row 2, the Prism AI summary): built (task #832): with no model key the summary is written from the card by rules (`ask/prism_local.py`), the same 3-4 sentence stance, checked by the same rule as the model's (every one of 12,960 card variants passes or gets no text); not counted. Open: the comparison with the kept model summaries on the server before its mode can switch; the admin graders (rows 13-14) next
- [ ] D12 from reader to analyst: built (task #795): on every Learn doc, read from the doc itself in the browser (`learn/analyst.ts`,
  `learn/Analyst.tsx`; no model, nothing stored, migration 266 not used): "The terms in this report" at the top (every term its terms section
  defines); "Explain this table" on every table of every open section (what it shows, how many rows, what each column measures in the doc's own
  words, the highest and lowest row of each figure as printed, never a total row, never across a column of mixed units; "Ask FinLit AI about
  this table" where the plan has FinLit AI); "Check what you read": 3 to 5 questions from the doc's own tables and terms, answered in place with
  the reason and the section to read, the best score kept on this device. Open: the live check (the team)
- [ ] D2, D3, D5, A4, C3, D6, D7, B6, D11
- [ ] D5 research on demand: built (task #804): a sourced report for a company, a comparison of 2-4 companies or one of the five KPI industries,
  built by code from FinLit's data with no outside model (page `/research-reports`, `finlit/research.py`, migration 270), every figure traced
  (B4) and every line through the advice check; 49 of 49 figures traced on the test report. Open: the live check; an entry point in the menu or
  from FinLit AI ("full report"); themes and every industry (after A3's facts); prose by our own writer (F6)
- [ ] D10 the AI comes to you: built (task #831): the weekday-morning job `member-brief` gives each member a brief of what was filed and published about the companies they hold and follow (filings, results with FinLit's figures, insider and SAST trades once A10 merges, the day's Indian policy releases), each line with its figure and source link, one bell item linking to the new page `/brief` (switch: `prefs.morningBrief`), and a trend alert when a holding's margin or growth leaves its own range of the previous 8 quarters (migration 310, docs/finlit-ai/BRIEF.md). Measured: 1,000 members in 2 s, 106 MB. Open: "reports outside what it said it would" needs C1's guidance facts (#1790, merged 20 Dec; the brief reads them in a follow-up), A6 schemes once built, D15 push
- [ ] C4 "Since you last read" and "tell me when": built (task #845, migration 306, docs/finlit-ai/TELL-ME.md): every Learn doc tells a signed-in member which sections were rewritten or added since they last read it (by section version, `doc_read`) and how many What changed lines came since, each section a jump; "tell me when" a doc they follow changes, or a company or a topic is named in a Learn update (`learn_watch`, the hub's For you card), told once a night in one bell item by the `learn-tell-me` job after each learn-docs run. Measured: 1,000 members against 2,000 lines in 3.4 s, 113 MB
- [ ] Results reader (task #923, RESULTS-READER, docs/finlit-ai/RESULTS-READER.md): FinLit's own rule-based reader of results filings, for when FinEdge ends (26 Dec 2026). Reader v1 for the quarterly and yearly P&L is built (`finlit/resultsread/pl.py`, pure). Every figure is tied to the filing's own totals, and anything else is dropped and counted. On L&T's real Sep 2026 filing, all 198 figures of both statements tie. Open: the proof against stored figures (NIFTY 50 × 4 quarters, at least 99% of lines), the store path (migration 333), the job, then balance sheet, cash flow and shareholding.
- [x] Serve-time on-topic guard (OWN-AI, 22 Dec 2026, the coordinator's launch decision; `ladder.topic_score` over B7's `ask/ontopic.py`, NO-API.md): a Learn-only data answer with no line on the question's subject and topic is replaced by the honest not-held reply with its Learn pages. Measured: bank 217 of 340 switch, the 130 47 of 79; hand-reads of 40 switched: no clear real answer hidden, 3 partial or borderline; the 5 recall fixtures never switched. Open: the hide rate on a week of member questions (`ask:ontopic:<day>`)
- [x] Routing: a question about another country and nothing Indian reads no Indian industry doc first (OWN-AI, 22 Dec 2026, AI-CONTENT's check via the coordinator; stacked on #2189): "How deep is China's property crisis, and how exposed are banks…?" no longer reads India's Banks doc, so the open search finds the China doc (B56); a question that also names India keeps its industry (`ladder.abroad_only`). Bank: 3 questions change (CTY-CN-02, BNK-17 SVB, BNK-18 US stress test), all correctly; tests `tests/test_ladder_abroad_own.py`
- [ ] Learn concept docs for the no-key launch (AI-CONTENT, 22 Dec 2026): Learn concepts that the 130-prompt head-to-head asks about, held in no Learn doc, written in the pack's own shape as repo docs B42 onwards (`learn/data/concepts/`, `learn/data/concept_docs.csv`; `pack.concept_files`, read with the pack, never over a pack doc). First: B42 Central bank meetings and the neutral rate (CBK-03, CBK-10), B43 State development loans and RBI Retail Direct (BND-10, BND-17), official sources only (Federal Reserve, ECB, RBI), each member question word for word in "Questions people ask" (`tests/test_learn_concepts.py`). Then rules (B44-B47, a new Economy group "Rules for investors"): B44 Insider trading rules and the trading window (REG-03; SEBI PIT Regulations and FAQs), B45 Peer-to-peer lending and the RBI's rules (ALT-17; RBI P2P Directions, 28 Nov 2025), B46 Credit ratings and independent directors (REG-10; SEBI NCS reg. 10, LODR reg. 17), B47 Liberalised Remittance Scheme (PFT-24; RBI LRS FAQs; TCS rates not stated: the Income Tax Department, PIB and India Budget sites refused the fetcher on 22 Dec 2026). Then B48 Inflation expectations surveys (ECO-10; RBI household survey and SPF of 4 Dec 2026), B49 Why banks fail: Silicon Valley Bank and India's safeguards (BNK-17; Federal Reserve review of 28 Apr 2023, DICGC), B50 The dollar's share of world reserves (CUR-10; IMF COFER of 30 Sep 2026), B51 Balance-of-payments crises: India in 1991 (EDU-24; RBI speech of 10 May 2002 and working paper 14/2011); rbidocs.rbi.org.in served a bot-challenge page on 22 Dec 2026 and was not asked again. Then B52 Stablecoins and their regulation (ALT-10; the US GENIUS Act fact sheet of July 2025 and the RBI Deputy Governor's speech of 12 Dec 2025), the Glossary's "2 and 20" (PEQ-03), and a staleness test: every concept doc names when its dated figures are next due, and B42's 2027 FOMC and ECB calendars fail the test once spent. Then the country deep dives, official sources only, in the World group: B53 the US economy (CTY-US-01, -05, -06; BEA, BLS, Census Bureau, RBI LRS FAQ), B54 the euro area economy (CTY-EU-01, -03; Eurostat, European Commission Autumn 2026 forecast), B55 Japan (CTY-JP-01 to -03; Bank of Japan 18 Dec 2026, Tokyo Stock Exchange 15 Dec 2026, BIS Bulletin 90), B56 China (CTY-CN-01, -02; National Bureau of Statistics of China, December 2026 releases), B57 Taiwan (CTY-TW-01, -02, -05; Ministry of Finance 9 Dec 2026, TWSE Fact Book 2026, the central bank 17 Dec 2026); Korea waits (the trade ministry's English site reset the connection on 22 Dec 2026 and was not asked again). Next, in the coordinator's order of 22 Dec 2026: Korea from the Bank of Korea, the World Bank and OECD beside the IMF, why the rupee moves (with PPP, CUR-17), venture capital from official data, US and Japan yields; ESG-10 waits (BEE and the Ministry of Power refused robots on 22 Dec 2026). Open: the live check
- Source refused (recorded gaps), AI-CONTENT: head-to-head prompts left unanswered because the only official source refused FinLit's reader. Each was asked once, politely, after its robots.txt; none was routed around. A prompt leaves this list only when a source opens or another official one is found.
  - M6-15 (PLI outlays for pharma and autos, and the companies selected), 22 Dec 2026: heavyindustries.gov.in answered 403 on robots.txt; pharma-dept.gov.in reset the connection three times.
  - ALT-03 (how REIT distributions are taxed), 22 Dec 2026: the Income-tax Act 2025 is official only on egazette.gov.in, which fails TLS certificate checks; incometaxindia.gov.in answered 403.
  - COM-17 (a company's three-year capex plan and its funding) and COM-24 (sum-of-the-parts value of ITC), 22 Dec 2026: not a refused host. They need company filings and a valuation FinLit does not make, and FinLit's own `/api/stocks/ITC/segments` returned empty segments (consolidated and standalone), reported as a data finding.
  - CTY-KR-03 (Korea's monthly exports), 22 and 24 Dec 2026: motie.go.kr, english.motie.go.kr, customs.go.kr and unipass.customs.go.kr all reset the connection during TLS, after the proxy's tunnel opened. The bank's wording has a typo for its owner to fix: "What do Korea's monthly exports say about E global trade?" (the "E" is stray).
  - M6-02 (cement demand by end use, and India's tonnage), 24 Dec 2026: no open official source splits demand by end use. niti.gov.in answered 403 on robots.txt; a search of dpiit.gov.in found none; MoSPI's infrastructure review (open) gives tonnage only (397.8 MT in April 2025 to January 2026), not the split the prompt asks.
  - PFT-24, its TCS half (tax collected at source on LRS remittances), 24 Dec 2026: from 1 Apr 2026 TCS falls under section 394 of the Income-tax Act, 2025, but its table as amended by the Finance Act 2026 cannot be read in enacted form on incometax.gov.in or indiacode.gov.in (both open, no robots.txt); incometax.gov.in carries only the Finance Bill 2026 as introduced. The limit half is answered in B47 (#2543).
  - CMD-10 (gold against the Nifty 50 over 20 years), 24 Dec 2026: not a refused host. FinLit's Learn docs hold five years of Nifty 50 closes (from 22 Dec 2021) and niftyindices.com gives an empty reply; the FinEdge capture very likely holds the history back toward 1990, so this waits for C2's index-history reader.
  - Also closed to the reader (no single prompt waits on them): rbi.org.in (robots answers 418), pib.gov.in, indiabudget.gov.in, spglobal.com and fatf-gafi.org (403), mofcom.gov.cn (robots disallows all), iea.org, opec.org and services9.arcgis.com (403 on robots), niftyindices.com (empty reply twice), niti.gov.in (403 on robots). XIM-17, XIM-24 and REG-17 wait on these.
- [ ] WRITER W2 the writer's rules carry the ten habits (25 Dec 2026, docs/finlit-ai/ANSWER-PIPELINE.md S3/S4): ask/service.py SYSTEM gains the ten habits (the answer first and every part of it, each figure then its meaning, the question's parts as headings, findings as headings, one table where figures meet, the other side, the method from FinLit Learn and the Glossary, the member's script (Hinglish to Hinglish), period and basis with "nothing new", the close: What to watch; after B7's review no next-question text line, the next questions go to the panel's chips), the closing house parts (What it means, Context, What to watch) and the depth in words; ask/blueprints.py (B7's file, by review) gains the shared close, meaning per point, period and basis in the lead, and the question's-own-parts rule. Tests: tests/test_writer_w2.py. Measured on mock outputs only (no live writer): B3's ten-point grade 35.0 -> 42.0 on 3 hand-written pairs. B7's review (24 Dec 2026): the parts' headings, sizes and reason lines as answershape reads them, and comparisons get What it means and Context; two hand-written samples through answershape.problems() leave only "0 follow-up questions" (the chips, #2584). Open: the live measure on the 623 bank and M9 once the writer is on.
- [x] OWN-AI PR0 typed questions with no outside key (22 Dec 2026): /api/ask/quota says answers: true, mode local, so the panel sends a paying member's own question and the Prism summary asks for the card-rule summary; an answer card never tells a paying member written answers are a paid feature (docs/ASK-AI.md "Never a dead end")
- [x] OWN-AI F3 concall summaries with no outside model (22 Dec 2026): a new concall summary with no key or in local mode is written by FinLit's own rules from the company's own page-checked sentences, free and not stored, in place of 503 "not switched on yet" (NO-API.md F3, row 9)
- [x] Knowledge Centre P-build, schema and audit (KC-PLAN, 24 Dec 2026; docs/finlit-ai/KNOWLEDGE-CENTRE.md): family K at /learn/knowledge/<category>/<slug>, the 199 rows in `learn/data/knowledge_docs.csv` (K187-K199 from the gap research), migration 343 (family K and level knowledge in the doc table's CHECKs; test `test_knowledge_migration_343.py`) (drafts until written), the source schema and `to_pack` in `learn/knowledge.py` (the roadmap's 13 sections; sources and the rules and announced-changes tables rendered from the data), worked examples only from `learn/kcalc.py`, and the P5 audit (`scripts/knowledge_audit.py`; tests `test_knowledge_audit.py`). The audit fails on: a missing section; a figure absent from the fact file; a source without a date; advice wording; an AI model or provider name; a dead internal link; a paragraph duplicated across the library; a missing "data as of"; a formula result not computed in code. Also served: template T-K, the doc page route and the crawler pattern, the related links (the overlap map's pages first) and the breadcrumb. Pilots K039, K062 and K084 follow, each in its own pull request.
- [ ] WRITER W1 the writer for FinLit AI answers only (25 Dec 2026, docs/finlit-ai/ANSWER-PIPELINE.md section 7): migration 345 sets every feature but "ask" to local (a hand-set "outside" on another feature too); with ai_outside on only "ask" reaches an AI host, and a request naming no feature is refused; the daily budget is a hard cap (every engine with a key at its budget: FinLit's own data answers until midnight, reason "budget"). Tests: tests/test_writer_w1.py (17). Open: the Privacy and Disclosures wording (they say a question is handled on FinLit's own server) before the owner's switch-on steps; the live re-ask of M9.
- [ ] WRITER W1b account data stays home (24 Dec 2026, docs/finlit-ai/ANSWER-PIPELINE.md section 7): the outside writer gets no account tools (and the runner refuses them), no relation block, no saved facts, no what's-new entries; after the coordinator's review also no plan name, no account page, no "since you last asked"; it fails closed: only tools classed public are offered (tools.PUBLIC, a test fails on an unclassed tool) and only listed note blocks go out (owndata.OUTSIDE_BLOCKS), and every template of ours that writes own data keeps the chat home (tested); a question about the member's own data, or a chat that carries one, is answered on FinLit's own server (reason "own_data", ask/owndata.py); tested on every byte of the request (tests/test_writer_w1b.py). Open: a past-chats answer at home (OWN-AI's ladder)
- [ ] WRITER cap fails closed (26 Dec 2026, docs/finlit-ai/ANSWER-PIPELINE.md section 7): a budget of 0 or none, or a spend that cannot be read, means no outside answer (reasons no_budget, spend_unknown; the Console says "Set a daily budget first"); one daily total for every engine together (budgets.total, else the sum); each attempt reserves its worst cost in Redis before it starts, atomically on both workers, so answers running at once cannot pass the cap; a thrown-away attempt's cost is added to the spend. Tests: tests/test_writer_cap.py. A gate before switching on.
