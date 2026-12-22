# FinLit without outside AI (the owner, 18 Dec 2026; task #780)

**Read this before any work that calls an outside AI model, or replaces one.** It is the plan for steps F0-F8 of `PLAN.md`. Its PROGRESS
lines are kept in `PLAN.md`.

## The owner's words (18 Dec 2026)
"We have to remove all our dependencies from the AI. That's why we are just capturing all these documents. That's why we want that best level of
documents ... because maybe in future we will be removing the API of all AIs, just depending on ourselves, and our pipeline will update our
documents regularly, so that we should be up to date and able to properly work ... AI will be very costly upcoming ... so we can remove the API
of that Haiku Claude model. So do set up like that."

## The idea in one paragraph
FinLit's knowledge is already ours: the filings, the prices, the scores, the Learn documents and the deep reports sit in our own database. What
still needs an outside model is (1) finding the right piece (query vectors, the re-ranker), (2) writing (answers, summaries, articles, one-liners)
and (3) reading filings for figures (KPIs). The plan removes each of these in order of how much of FinLit depends on it: first **measure** every
call, then **keep** every checked outside answer as our own training data while the keys still work (it cannot be made later), then give every
feature **a mode that needs no outside model** (rules, templates, quoted sentences, our own small models already in the image), then run
FinLit with **all outside keys off** every day in a drill and count what still fails, and only then switch the keys off feature by feature, each
on numbers. The documents stay current with no model at all: figures, tables, "What changed" lines and dates come from data by code every night;
only new prose needs a writer, and that writer becomes our own model.

## Three layers, and who owns each
| Layer | What it is | Ours today | Still outside | Steps |
|---|---|---|---|---|
| 1. Knowledge | filings, prices, scores, Learn docs, deep reports, KPIs | all stored in our database; live figures filled nightly (A5) | KPI reading (Haiku), filing articles (Haiku) | F3, A2, C1, C2 |
| 2. Finding | which piece answers the question | keywords (BM25), funnel, our vectors for documents (own-embed, bge-small) | query vector (Perplexity), passage vectors (Perplexity), re-ranker (Haiku) | B1b, B5, F4 |
| 3. Writing | the answer, summaries, one-liners, rewrites | answer cards (B3), templates (brief, SWOT rules), figure check (B4) | the answer engine (Claude / OpenAI / Perplexity), Gemini (earnings, company brief), router models (Global Desk) | F5, F6, F7 |

## Every outside-AI call today (audit of 18 Dec 2026, code on main; two separate read-only audits, compared)
"No key today" is what happens now when the key is missing or the provider fails. "Without a model" is the replacement this plan builds.

| # | Feature | Where | Provider, when | No key today | Without a model (step) | Effort |
|---|---|---|---|---|---|---|
| 1 | FinLit AI answers | `ask/engine.py`, `ask/service.py`, `ask/openai_engine.py`, `ask/perplexity_engine.py`; modes in table `ask_engine` | Claude (ASK_MODEL), OpenAI, Perplexity; every question; web search through the Claude engine ($10 per 1,000) | `/api/ask` 503 "not_enabled" (the browser's listed questions still answer); the stand-in engine is another outside API | answer cards (B3, E1) for what / how much / define / compare; quoted-sentence answers with sources for explain / why (F5); our own model for the rest (F6, F7) | hard |
| 2 | Prism AI summary | same engine, kind "summary", kept 26 h | Claude; first view of a stock a day | card missing | template over the computed scores and their reasons (F3) | easy |
| 3 | Re-ranker | `ask/rerank.py` (DOC_RERANK_MODEL) | Haiku; every document search | fused order kept | local cross-encoder, MiniLM-L6 class (B5, F4) | medium |
| 4 | Question vector | `ask/passages.py` embed_query | Perplexity; every question | keywords only | our bge-small (built; `OWN_QUERY_VECTORS`), in one shared process for all web workers rather than about 80 MB in each (B1b, F4) | easy |
| 5 | Passage vectors | job doc-index (hourly) | Perplexity | not embedded | own-embed already embeds them (B1); Perplexity dropped after the weekly test (F4) | easy |
| 6 | Weekly retrieval test | `passages.evaluate`, job doc-search-test | Haiku writes new questions, plus rows 3-4 | the whole test is skipped (`worker.py` checks the Anthropic key), although its questions are already frozen | run the frozen set with no key, our vectors against keywords (F2) | easy |
| 7 | Filing articles | `ask/articles.py`, job doc-articles (600 a day, $5 a day) | Haiku (DOC_ARTICLE_MODEL) | no article | template + quoted sentences found by section cues, each quote checked on its page as today (F3) | medium |
| 8 | Industry KPIs | `ask/kpis.py`, job doc-kpis ($1.50 a day) | Haiku (DOC_KPI_MODEL) | statement rows only | table and pattern rules for the 39 measures, each value kept only with its quote (as today); lower recall measured against the model's reads (F3) | medium |
| 9 | Concall summary | `concall/api.py` _write_summary | FinLit AI model; first request per call, then kept | stored summaries served; a new one by local rules (built, OWN-AI) | the same transcript's checked filing article (row 7) when it exists, else a quoted summary by section cues (guidance, margins, capex, questions asked) (F3) | medium |
| 10 | Portfolio SWOT wording | `swot/api.py` | model rewording | rule sentences kept | rule sentences are the answer (F3) | easy |
| 11 | Earnings-call answers | `earnings/provider.py`, `earnings/service.py` (job earnings-calls) | Gemini (GEMINI_API_KEY) | job does nothing | quote retrieval per standard question from the transcript (F3) | medium |
| 12 | Company brief drafts | `company_brief/service.py` | Gemini (BRIEF_*) | no draft | template from segments, annual-report quotes and scores (F3) | medium |
| 13 | Answer check grading | `ask/check.py`, `ask/bankcheck.py` (admin) | ChatGPT or Claude | code checks only | code checks and numeric tolerance (F3) | easy |
| 14 | Correctness judge | `ask/factcheck.py` (admin) | Haiku | "unjudged" | numeric tolerance against FinLit's figures (F3) | easy |
| 15 | Head-to-head re-run | `ask/irisjob.py`, job ai-h2h-check | through row 1, graded by row 13 | **fails** (status failed, the worker exits 1) without a Claude or OpenAI key: against the rule that jobs never fail | "skipped" with the reason, and the set asked of the no-model answers too (F2) | easy |
| 16 | Global Desk story one-liners | `world/cluster.py` summarise (6 a run) | router (`ai/router.py`, table `ai_providers`) | facts-only line | lead headline line, cleaned (F3; built in shadow, task #852: `world/local_lines.py`) | easy |
| 17 | Wire one-liners | `world/wire.py` | router | none | headline line (F3; built in shadow, task #852: `world/local_lines.py`) | easy |
| 18 | Story classification | `world/classify.py` (40 a day) | router | the rules' reading kept, retried later | a small linear model on our bge vectors trained on the recorded answers (`gold_classify.json`), the way `gate_model.json` is made (F3) | medium |
| 19 | Impact cards | `world/impact_v2.py` (60 a day) | router | "insufficient evidence" | exposure tables + template (F3) | medium |
| 20 | Exposure extraction | `world/exposure_extract.py` | router (spare calls only) | waits, never fails | table parsing of the pages it already picks without a model, each figure with its exact quote (F3) | hard |
| 21 | World brief prose | `world/brief.py` prose | router, 2 editions a day | the template brief (already the floor) | the template (F3: improve its wording) | easy |
| 22 | Router canary | `ai/canary.py`, daily | router | "no provider configured", ok | removed with the router (F8) | - |

Also: the router's task "ask" has no caller and its "bedrock" kind has no client (F8 removes both). `site-api` makes no live AI call (`/chat` returns 410), but
its `requirements.txt` still lists `google-genai`, a leftover removed in F8.

Already local, no key: bge-small int8 ONNX (34 MB file; own-embed 121 MB loaded, 312 MB at its peak), the headline vectors (`world/embed.py`,
about 130 MB), the financial-news sentiment model (DistilRoBERTa, int8, about 83 MB, about 300 MB while scoring), the question-bank classifier
(`ask/qbank_model.json`, 1.1 MB), the World gate (`world/gate_model.json`, 178 KB), BM25 keywords, the funnel, Learn search, the figure check (B4), SWOT rules, World
rules and the brief template, the `ai_cards` cache, and the answers served with no model counted in `ask:served:<day>`.

## The pipeline that keeps the documents current with no model
Everything a reader checks (a figure, a date, a table, "what changed") comes from data by code. Only prose about something new needs a writer.

| When | What runs | Model needed? |
|---|---|---|
| Every night | prices and scores; the deep reports' live figures filled (A5, `doc_figures`); nightly facts per industry with moved figures flagged (C1) | no |
| Each new filing | passages cut and kept; keywords and our vectors (own-embed); the company's and industry's "What changed" lines from the filing's figures (C2); KPI values by rules with their quote (F3) | no |
| Each new filing | the filing article: template + checked quotes (F3); the outside model only while its mode is "outside" | no (after F3) |
| Weekly | retrieval test on the frozen set; coverage table (A8); the no-model drill result on the scorecard (F2) | no |
| Results season | flagged sections: figures and tables rebuilt by code; prose rewritten by our own model in the quiet hours (F6), audited, else held with "text as of <date>" and the new figures beside it | our own (F6) |
| Always | an answer: card (B3) → quoted answer with sources (F5) → our own model (F6) → outside model only if its mode is on → "what FinLit has on this" (B7); never an error | no, for most |

## What switching every key off would do today
Works: keyword and funnel search, our document vectors, live figures, answer paths with no model (guard, advice refusals, SWOT rules, "what's
new", "since you last asked", same-day cache), the SWOT rule sentences, the World facts lines, rules and template brief, stored articles,
summaries and briefs. Stops or breaks: the chat and the Prism summary (503), new concall summaries (503), new filing articles, KPI values from
filings, earnings-call answers, company briefs, the re-ranker (fused order kept), question vectors (keywords only), the weekly retrieval test
(skipped) and the head-to-head job (failed). F2 and F3 close this list before any key is removed.

## The switch (one place, one table)
Every feature in the audit gets a mode: **outside** (today), **local** (our rules, templates and models) or **off**. One table in the Console
(Data health > Features), read once a minute, and one global switch `ai_outside` (on / off) that forces every feature to local. A feature in
local mode must never call an outside host; a test fails the build if one does. Keys stay in `/opt/finlit/.env.aws`; removing a key is the
owner's step at the end (F8) and nothing breaks before it, because every feature has already run in local mode.

## Measures (on the scorecard, Console > FinLit AI)
| Measure | Read from | Target |
|---|---|---|
| Outside calls and cost a day, per feature | one ledger for every call (`ai_cost_log`; Gemini, articles and KPIs added in F0) | falls every month |
| Share of questions answered without an outside model | `ask:served:<day>` by path | 60% after F5, 90% after F6, 100% possible after F7 |
| No-model drill | the question bank asked daily with `ai_outside` off (with B7's drill) | 0 dead ends; correctness within 5 points of outside mode before a feature switches |
| Quality per feature, local against outside | the checks each feature has (B4 figure check, quote check, KPI agreement, retrieval page hit) | local at least equal before its switch |
| Training pairs kept | F1's table, by feature | grows every day while the keys work |

## Our own models: what fits, measured or sourced
| Use | Model (open licence only: Apache-2.0 or MIT) | Size and speed | Fits the 2 GB server? |
|---|---|---|---|
| Vectors | bge-small-en-v1.5 int8 (in the image) | 121 MB loaded, about 263 ms a 512-token window (measured 18 Dec) | yes, quiet hours; the live question vector in one shared process (about 120 MB once, measured first) |
| Re-ranker | a MiniLM-L6 class cross-encoder (22M parameters) | about 5 to 50 ms a pair on CPU depending on the machine (published figures; measure ours) | likely, measured before it ships (B5) |
| Writer (batch) | a small open model such as Qwen3 1.7B or 4B (Apache-2.0), 4-bit, llama.cpp | about 1.4 GB (1.7B) to 2.5 GB (4B) of memory; about 5-8 tokens a second for 4B on a small CPU (published estimates; measure ours) | no: the server is a t3.small (2 vCPU, 2 GB, the jobs container capped at 800 MB); runs on the free machines instead (GitHub Actions' public-repository runners, Kaggle, an Always Free VM; F6) |
| Writer (live answers) | the same model distilled on our checked answers (F7) | as above | no; see "Zero budget" below: precomputed answers, free machines and free hosted open models, never a paid server |

Sources for the published figures: llama.cpp's llama-bench notes, the sentence-transformers efficiency notes, Qwen3's model cards (licence
Apache-2.0). Every figure is measured on our own server before a step ships (hostwatch), as the 2 GB rule says.

## Zero budget: how each part is done for free, several ways each (the owner, 18 Dec 2026)
The owner: "We have not any kind of budget. We are just using the free credits of AWS for our server" and "the work should not be compromised in
any way; find out multiple ways how it can be done." So no paid server, no paid GPU and no new paid service. The quality rule is what keeps the
work from being compromised: **a feature moves from the outside model to our own only when its measures are at least equal**
(the figure check, the quote check, the question bank, the head-to-head); until then the outside model stays on for that feature. Each need has
several free routes, so no single free service is load-bearing.

| Need | Route 1 | Route 2 | Route 3 | Route 4 | Never |
|---|---|---|---|---|---|
| A live answer on the site (instant, on the t3.small) | answer cards from our data (B3, E1) | quoted-sentence answers from our documents (F5) | **precomputed answers**: the most-asked questions (question bank, anonymous logs) answered every night by our own model on free machines, checked (B4, audit) and stored, served at once; the set grows nightly | free hosted open models already in the router (Groq, Cloudflare Workers AI's 10,000 daily neurons, Gemini's free tier, SambaNova, OpenRouter's free models), with the same checks | an error or a blank (B7: "what FinLit has on this") |
| Batch writing (articles, summaries, "What changed" prose, rewrites, the precomputed answers) | GitHub Actions: this repository is public, so its standard runners are free with no minute cap (6 hours a job; jobs in parallel), through the offload contract already built (`world/offload/`: signed export, signed results, counts-only public logs) | Kaggle's free GPU hours (about 30 a week; the runner `world/offload/runners/kaggle_notebook.py` exists) for the larger model and the hard writing | an Oracle Always Free VM (`runners/oracle_helper.sh` exists; reported cut to 2 cores and 12 GB in June 2026, enough for a small 4-bit model) | our own server in the quiet hours for rules and templates; the router's free models for extra capacity | a paid machine |
| Reading filings for figures (KPIs) | rules for tables and patterns, each value with its quote (F3) | the batch writer above, checked the same way | the router's free models | - | a value without its quote |
| Finding the right piece | keywords and our document vectors (have) | our question vector in **one** shared small process for all web workers (about 120 MB once, measured before it ships), not one copy a worker | precomputed vectors for the question bank's questions | a MiniLM-class re-ranker in the same process (B5) | an outside call |
| Training our own model (F7) | Kaggle's free GPU (a small model's adapter training fits one free GPU) | Google Colab's free GPU | GitHub Actions on CPU for the smallest model | - | a paid GPU |

Limits of the free routes, and how the plan holds up if one closes:
- **Public logs**: GitHub Actions logs of a public repository are public. The offload lint already fails a workflow that could print rows; the
  writer jobs print counts only, read their inputs from a signed, short-lived address and never write artifacts. Only public data and our own
  documents go to a free machine, **never a member's data**.
- **Acceptable use**: GitHub's terms are for work related to the project's own software; heavy daily non-test compute on Actions could be
  questioned. So Actions is never the only route: every task the offload contract runs also runs on Kaggle, the Always Free VM or (reduced) on
  our server, as the world tasks already do.
- **Free tiers change** (Oracle's allowance was reported halved in June 2026; hosted free tiers set their own daily caps). Every free route has
  its own row on `/api/jobs/status`, and a closed route moves its work to the next one; the documents stay as they are (never blank) until it does.
- **AWS free credits**: Track F needs no bigger server. If the credits cover a larger instance, the live question vector and the re-ranker get
  more room; nothing in this plan waits for it.

## B6: the decision with numbers, free routes only (18 Dec 2026, task #818)
PLAN.md B6 asked: once the share still needing a model is known, compare a hosted fallback with our own open model on free machines, with
numbers, no budget. What is measured and what is not is said on each line.

**1. The share of questions that needs written prose** (the team's 596-question bank by intent; an estimate from the bank's own labels, because
B3's answer cards are not built yet; B3's measured share replaces it when it lands):

| Intent | Questions | Share | Needs a model? |
|---|---|---|---|
| FACT (219), CMP (51), DEF (48), CALC (38), SCR (11) | 367 | 61.6% | no, when FinLit holds the figure: an answer card, a template or a computation (B3, E1); a FACT question on data FinLit does not hold (a global outlook) gets "what FinLit has" (B7) |
| EXP (168), HOW (22), NEWS (20), OUT (14) | 224 | 37.6% | yes for the prose: quoted sentences first (F5), then a writer |
| ADV (5) | 5 | 0.8% | no: the fixed rule (describe, never advise) |

So at most about 38% of questions need a writer, and fewer once F5's quoted answers are measured.

**2. Our own writer, measured (F6, task #814)**: the cost is nil. GitHub Actions minutes are free for this public repository; one night takes
about 25 minutes (a 2-minute build the first night, then about 7 s an answer for at most 150 answers), with a 4.3 GB runner peak and no model
memory on our server. On 30 test packs, the subject check sent 3 to the model and 2 answers were kept, both correct when read by hand. Without
that check, 3 of 7 answers kept by the sentence checks were wrong. A 1.7B model is therefore a safe batch writer only on packs that hold the
question's subject. It is not yet a writer for live answers or for broad EXP questions.

**3. The free routes and their limits**:

| Route | What it gives free | Limit | Source | Fits |
|---|---|---|---|---|
| GitHub Actions (offload contract) | 4 cores, 16 GB, 6 hours a job, no minute cap for a public repository | acceptable use: work for the project's own software; never the only route | measured here (F6) | the nightly batch writer (ours) |
| Kaggle notebook (offload contract) | CPU sessions; about 30 GPU hours a week | 12-hour sessions; the internet switch on | NO-API "Zero budget" (sourced earlier) | the second batch route; F7 training |
| Oracle Always Free VM | reported 2 cores, 12 GB since June 2026 | free tiers change | reported | a third batch route |
| Cloudflare Workers AI, free plan | **10,000 Neurons a day** (all models together), reset 00:00 UTC; on the free plan a request past it fails, never billed | Cloudflare's pricing page, read 18 Dec 2026 | official | see the next table |
| Groq, free plan | reported **10 requests a minute, 100 a day per model, 200,000 tokens a day** since about 14 Dec 2026 (about 1,000 a day in Oct-Nov) | third-party pages disagree; not confirmed on Groq's own page | reported, unverified | spare capacity only |

Workers AI per answer, using F6's measured size (about 800 prompt tokens and 150 written tokens) and Cloudflare's own Neuron rates. Only
Apache-2.0 or MIT models count (the rule); Llama models are left out for their licence:

| Model (Workers AI) | Licence | Neurons an answer | Answers a day free |
|---|---|---|---|
| `@cf/qwen/qwen3-30b-a3b-fp8` | Apache-2.0 | 3.7 + 4.6 = 8.3 | about 1,200 |
| `@cf/mistralai/mistral-small-3.1-24b-instruct` | Apache-2.0 | 25.5 + 7.6 = 33 | about 300 |
| `@cf/openai/gpt-oss-120b` | Apache-2.0 | 25.5 + 10.2 = 36 | about 280 |

A hosted free model is still an **outside AI call** (F2 counts it as outside, and its feature mode governs it). Only a pack of public FinLit
data may go to one, never a member's data, exactly as for the offload runners.

**4. The decision**:
- **Live answers**: no model runs at request time on our server. The order is: answer cards (B3), quoted sentences (F5), the own writer's
  precomputed answers once its 14-day gate passes (F6), the outside model only while its mode is on, then "what FinLit has" (B7).
- **Batch writing**: our own writer on GitHub Actions first (nil cost, ours, measured), Kaggle second, the Always Free VM third.
- **Workers AI's Qwen3 30B-A3B** is the one hosted free route worth building next. It is free, Apache-2.0, 17 times the size of our 1.7B, and
  its roughly 1,200 answers a day cover the nightly 150 eight times over. Build it as a comparison writer on the same packs, under the same
  checks, scored against our own and against outside mode. It is used only where it scores higher, and only while hosted-free is allowed.
  Not built in this step.
- **Groq**: not load-bearing (the limits are small, recently cut and unconfirmed); spare capacity only.
- **A paid hosted fallback (Haiku)**: not chosen for any new work (no budget). It stays only where today's keys already run, until F8.
- **Distillation (F7)**: on Kaggle's free GPU, from F1's checked pairs. Start once F1 holds at least 2,000 checked pairs, so a fine-tune has
  enough to learn from. Moved to it only when it scores at least equal to outside mode.
- **What changes this decision**: B3's measured share; the share kept on F6's first live nights (below 30% of the packs sent means the
  Workers AI comparison comes first); a free tier's limits changing (each route has its own row on `/api/jobs/status` once built).

## The steps (each its own task and pull request; see PLAN.md for order)
- **F0. Measure every outside call**: one ledger row for every call (feature, provider, model, tokens, cost, seconds), including Gemini, filing
  articles and KPIs, which are not in `ai_cost_log` today; a Console table "Outside AI by feature" (calls, cost a day, a week, a month) and the
  scorecard row. No behaviour changes.
- **F1. Keep what the outside models teach us, now**: every outside output that passed its check is kept with its input as a training pair in
  our database (answers whose figures all traced (B4) on question-bank and public questions; checked articles; KPI values with their quotes;
  classifications; summaries; re-ranker orders). No member's own data (holdings, watchlists, their question text tied to them) is kept; pairs
  from tools that read a member's own data are left out. Copied off the server with the backups (STORAGE.md). This is urgent: the pairs can only
  be made while the keys work.
- **F2. One switch and the daily no-model drill**: the per-feature mode table and the global `ai_outside` switch; a test that local mode never
  calls an outside host; the daily drill (with B7) asks the question bank with `ai_outside` off and records the share answered, dead ends (target
  0) and correctness against outside mode. Fixed in the same step, because they break with no key today: the head-to-head job (row 15) ends
  "skipped" instead of failed, and the weekly retrieval test (row 6) runs its frozen questions with no key.
- **F3. A local mode for every feature that has none** (rows 2, 7-14, 16-21): rules, templates and checked quotes; each one measured against the
  outside output on the same inputs before its mode can switch. Split into small pull requests by feature family (world, filings, reports,
  admin checks).
  Built for row 9 (OWN-AI, 22 Dec 2026): a concall summary asked with no outside key, or with the concall summary's mode not "outside", is written by
  FinLit's own rules (`concall/api.py` `local_summary`: the local article of `ask/articles_local.py`, the stored one when the doc-articles-local job
  made it by today's rules, else from the pages read now), under the same "## " headings, each point the company's own sentence with "(p. N)" and
  checked on that page again. It is never counted against the member's summaries and never stored, so a model's summary can still be written once a
  key is back; the page says no AI model wrote it and offers no "Write it again". A file with too little that checks out answers 422 `too_thin` with
  the reason (never 503). A summary already stored is still served first. Tests: `backend/tests/test_concall_local_summary_f3.py`.
  Row 2 in local mode too: the Prism summary written from the card (`ask/prism_local.py`) was used only when no key was set at all; with a key and
  the Prism summary in local mode (or `ai_outside` off) the member got the data list instead. It now gets the card's summary in both cases
  (`backend/tests/test_prism_local_f3.py`).
- **F4. Our own finding**: B1b (our question vector live, in one shared process sized to the 2 GB server), Perplexity dropped for passage vectors after the weekly test,
  B5 (our own re-ranker). Then no outside call is needed to find a piece.
- **F5. Answers from quoted sentences**: for explain / why / what changed questions that answer cards do not cover, an answer built from the best
  pieces' own sentences, each with its source and date, figures checked (B4), describe-never-advise checks as today; measured on the question
  bank against outside mode.
  **Built (OWN-AI, 22 Dec 2026; `backend/finlit/ask/quoted.py`, the hook `ladder._quoted` in `ladder.no_model`):** with no model, the data
  rung answers from FinLit Learn's own sentences before it lists pieces. A sentence is quoted only when it carries three in five of the
  question's own words (at least two), every acronym the question names (SEC, UK, GDP) and one of its proper names. Each sentence is quoted
  word for word with its source, date and link, so every figure is the source's own. A sentence that reads like advice is never quoted, and
  neither is a site or method section, a glossary entry for a question that is not a definition, boilerplate, or a question about "this
  company" or the member's own holdings. A company card's figure lines follow the quotes. With nothing on the subject, the ladder goes on as
  before. The quick reads now fetch 8 pieces (`ladder.QUOTE_POOL`); the list still shows 3. Measured on the bank with every key off: 84 of
  596 questions get a quoted answer (local store). A hand-read of 30 quoted answers found 20 good or partly good and 10 off the subject; the
  misses come from keyword retrieval. Tests: `backend/tests/test_quoted_answers_f5.py`.
  **Shadow until the bar is met (the coordinator, 22 Dec 2026):** quoted answers are served only with `ASK_QUOTED=on`, and only once a hand-read of
  at least 60 quoted answers finds at least 95% on-subject and correct with no altered quote. Until then (the default) `ladder.no_model` computes
  the quoted answer beside the answer it serves (`shadow` in its result): members get today's answer, an administrator's done event carries the
  shadow (`ladder.shadow_field`, for the drill and the Console's checks), and today's counts go to `ask:quoted:<day>` (asked, made, pieces,
  the rung served; no question text). The hand-read of 60 random quoted answers over the bank (22 Dec 2026): 33 of 60 on-subject, so the flag
  stays off. With the MiniLM re-ranker as a gate (best sentence scoring 4.0 or more, sentences below 0 dropped): 16 of 18 kept on-subject (89%),
  and 13 of 14 on the 33 answers outside the sample (93%); the misses are a "which stocks" screen question and company questions with no company
  named.
- **F6. Our own writer**: a small open model run on free machines through the existing offload contract (GitHub Actions first, Kaggle and an
  Always Free VM as the other routes; see "Zero budget"), for batch writing first (summaries, "What changed" prose, filing articles,
  results-season rewrites (C3)) and the nightly precomputed answers, audited like every document; then a rung in the answer ladder (B7) before
  any outside model.
  **Built (task #814, 18 Dec 2026, the groundwork; migration 297):** the offloaded task `own-writer` (`world/offload/writer.py` on the runner,
  `world/offload/writer_tasks.py` and `ask/ownwriter.py` on the server, workflow `.github/workflows/offload-own-writer.yml`, the Kaggle route
  `runners/kaggle_notebook.py` with `OFFLOAD_TASK=own-writer`, the job `own-writer`). What it does each night:
  1. **Questions**: the most-asked (each question asked is labelled with its nearest bank question and only that bank id is counted, Redis
     `ask:bankhits:<day>`: never the member or their words), then B8's head-to-head set, then the bank's widest-asked; at most 150; never a
     question the bank refuses or one asking for advice.
  2. **Packs**: each question read through the site's own routes **as the Free plan sees FinLit** (no member's data, no paid plan's figures,
     so an answer can later be shown to anyone) with every outside AI host refused: the companies named (cards) and FinLit Learn's pieces, the
     same reads as the ladder's data rung. Only the lines go to the runner; the reads stay on the server for the figure check.
  3. **The subject check** (`writer.coverage`): a pack goes to the model only when its facts hold at least 75% of the question's own words.
  4. **Writing**: Qwen3 1.7B (Apache-2.0; the Qwen team's own GGUF, Q8_0, pinned revision and SHA-256; the official repository has no 4-bit
     file and a third party's quantisation is not used), llama-cpp-python (MIT) on the free machine's CPU, temperature 0.2, seeded,
     thinking off. Downloaded by the free machine, never by our server.
  5. **Checks, on the runner and again on the server**: every figure traced to the pack (B4 figure check), the site's advice check, a stricter
     judgement check (no "undervalued", "reasonably valued", "good buy"...), the direction check ("rose from A to B" must have B above A),
     the grounding check (every sentence that states something takes at least 60% of its content words from the facts) and "says nothing"
     (only "the facts do not..."). Kept or dropped with the reason (table `own_answers`).
  6. **Score and gate**: the drill scores the kept answers with the bank's own code checks against outside mode's newest answers
     (`own_writer_scores`); nothing is shown to a member until 14 days in a row at least equal (`ownwriter.live_ready`). Serving the kept
     answers as a ladder rung: built (task #814 part 2, below), behind that gate.

  **Built (task #814 part 2, 20 Dec 2026): the rung.** `ladder.no_model` serves our own writer's kept answer as rung `own` (after the B3
  cards, before the figures list; `ownwriter.answer_for`), only once the gate is open, only for the answer's own question (word for word once
  case, spaces and punctuation are set aside: a small model's answer about another company or period never reads as this one's), only an
  answer kept within 36 hours, and only when it passes the advice check again; `done.engine` is `finlit-own`. The gate and the answers are
  read at most every 10 minutes per process; any failure falls through to the data rung. No migration, no new storage. Until the gate opens
  nothing changes for any member. Next: the rung before the outside model when its mode is outside (now it answers when the engine is off,
  has no key or fails), once the first live weeks show the kept share. Tests: `backend/tests/test_own_writer_rung_814.py`.

  **Measured, 18 Dec 2026** (this container: 4 cores, like GitHub's public runners; the test store, which holds one company's full data and
  FinLit Learn): the runner build 2 min 9 s the first night (the pip cache keeps it after); model download 1.83 GB in 24 s; **12 to 16 tokens
  a second, about 7 s an answer**, so 150 answers take about 18 minutes (limit 200); peak memory 4.3 GB on the runner (16 GB on Actions).
  Packs: 150 read in 5.9 s, peak 218 MB on our server, 46 KB compressed export. **Quality, read by hand on 30 packs**: without the subject
  check the sentence checks kept 7, and 3 of those were wrong (crypto "taxed at slab rates", invented Nifty 50 fund-ownership and pledging
  claims); with it 3 packs went to the model and 2 answers were kept, both correct. So a small model is safe here only on packs that hold
  the question's subject, and the share it can answer depends on the packs: re-measure on the first live night (the live store has every
  company and every Learn document). What it showed: a 1.7B model reverses directions and moves facts onto the wrong subject; figure checks
  alone do not catch either.
- **F7. Our own model, trained on our checked text**: the F6 model fine-tuned on F1's pairs (on Kaggle's free GPU hours, or Colab's free GPU;
  no paid GPU), scored on the question bank, the head-to-head and the figure check; a feature moves to it only when it scores at least
  equal to outside mode. This is B6's distillation, with the data F1 kept.
- **F8. Switch off**: each feature's mode set to local once it has passed for 2 weeks in the drill and on the scorecard; the outside keys and
  the router's unused providers removed by the owner (the keys are in `.env.aws`); the leftover `google-genai` dependency removed.

## Rules
- Nothing switches to local on the live site without its measure on the scorecard (at least equal to the outside model). The 2 GB rule holds:
  every local model on our server states its measured memory and runs in the quiet hours.
- No paid server, GPU or service (the owner, 18 Dec 2026): every step uses the free routes above, with at least two routes for each need.
- Local mode keeps every existing check: figures traced (B4), quotes checked on their page, describe never advise, official links only.
- Open-licence models only (Apache-2.0 or MIT), kept in the image like bge-small; no model downloaded at run time.
- Training pairs never hold a member's own data.
