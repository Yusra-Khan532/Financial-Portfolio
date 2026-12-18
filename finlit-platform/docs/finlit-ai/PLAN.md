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

## Rules that hold for every step
- One step = one workspace task = one branch and pull request, proven live, as `docs/TASK-PROMPT.md` says. Never fold two steps together.
- Every number shown is traced to FinLit's data or a filing; describe, never advise; official links only; never name or copy Multibagg's text.
- The server is 2 GB and short of memory (task #542, measured 17 Dec 2026); the owner will move to a bigger server in a few days, as the budget
  allows (18 Dec 2026). Until then every new job runs in the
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
  self-hosted open model (needs a GPU server, about $300-700 a month, estimate). Then: distil a small open model on thousands of verified,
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

## Order of work (each its own task and pull request)
A1 → B1 → B2 → scorecard live on one page → B4 → A2 → A5 → C1 → C2 → B3 → D1 → B7 → B8 → A8 → A6 → A7 → A9 → D13 → A3 (batches, alongside) → D2 → D3 →
D5 → A4 → D14 → C3 → C4 → B5 → D4 → D6 → D7 → D8 → D10 → D12 → B6 (decision, then D11). Since 18 Dec several sessions build in parallel, each with
its own queue; the order above is the priority when a session takes its next step. Points that add server work (B1, B4, C2, D2, D5) ship only with measured memory figures; the 4 GB server is
asked for again on the task when a measurement shows it is needed.

## PROGRESS (keep current)
- [ ] A1 pilot: 5 reports written and audited (PR #1707, 17-18 Dec 2026); live check; comparison against Multibagg pending (prompt given to the owner)
- [ ] B1 own vector search: built (task #759, PR #1715, merged 18 Dec 2026): the night job makes our vectors, the weekly retrieval test measures
  them beside Perplexity's. Open: the first night's run and test (B1 is done when they are read live); B1b, the live answer on our vectors, after
  the test shows ours are not worse and the bigger server is in
- [ ] B2 better pieces: built (task #760): 12,921 pieces from 9,164 sections; the Learn docs searched with the filings. Measured on 169 questions
  (`scripts/learn_piece_eval.py`): FinLit AI's read today reached the answer for 0, whole sections for 47 (2,101 words read), pieces by
  keywords and companies for 157 (743 words read), with our vectors too for 159 (694 words). Open: the live check; the website's question vector (`OWN_QUERY_VECTORS=on`) after the
  bigger server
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
- [ ] A5 live numbers and version trimming
- [ ] C1 nightly facts
- [ ] C2 filing-day updates
- [ ] B3 answer cards
- [ ] D1 portfolio exposure answers
- [ ] A3 all industry reports (0 of 227 beyond the pilot)
- [ ] B7 never a dead end (task #771)
- [ ] B8 the head-to-head again
- [ ] A8 everything covered; A6 government schemes and policy; A7 world updates inside the knowledge; A9 official alternate data; D13 team suggestions; D14 broker import (read-only)
- [ ] D2, D3, D5, A4, C3, C4, B5, D4, D6, D7, D8, D10, D12, B6, D11
