# Ask FinLit AI: written answers from FinLit's own data (task #211)

Founder's decisions (17 Nov 2026): Claude Haiku (lowest cost), answers only from FinLit's data, plan limits respected, fast. Changed 5 Dec 2026:
the default is Claude Sonnet (`claude-sonnet-5-5`), and Console > FinLit AI > Engine picks Haiku, Sonnet or Opus without a restart (see "Claude model").

| Plan | Written answers a month | AI summaries of the Prism card a month (task #228, counted apart) | Listed (predefined) questions |
|---|---|---|---|
| Visitor, Basic | **0** (the panel offers the closest listed questions and says written answers are Silver and Gold) | **0** (the summary in words from the card itself) | yes, instant |
| Silver | **50** | **10** | yes, instant |
| Gold | **100** | **10** | yes, instant |

The month is the calendar month in India; the count renews on the 1st. An administrator counts as Gold (or as the plan previewed with "view as").

## How an answer is made

1. The panel (`frontend/src/components/Assistant.tsx`) answers a listed question at once, in the browser, as before (task #138). Only a question that is
   not listed, from a Silver or Gold member, goes to `POST /api/ask` (`frontend/src/lib/askAi.ts`).
2. `backend/finlit/ask/api.py` checks the member (signed in, Origin, CSRF), the plan and the month's allowance (`ask/quota.py`, table `ai_usage`,
   migration 107), then streams the answer as Server-Sent Events: `meta` (questions left), `status` ("Reading the ratios (TCS)"), `relation` (task #349 PR 4: how the member is linked to the company, right after `meta`), `since` (task #349 PR 3: what changed since the member last asked, before the words), `text` (the words as
   they are written), `replace` (an answer withdrawn as advice-like, or `""` to clear the words written before a tool round), `ping` (a keep-alive
   after 10 s of quiet), `done` (the disclaimer) or `error`. A stream that ends with neither `done` nor `error` is shown as interrupted (task #349).
3. `ask/service.py` runs Claude (the Console's Claude model, else `ASK_MODEL`, default `claude-sonnet-5-5`) with 44 read-only tools (`ask/tools.py`; task #349 PR 5 added Sector Pulse and Sector Rotation, task #562 their history and FPI flows by sector) and the web search: the company
   page tools, the page tools of `ask/pages.py`, the FinLit MCP tools (quotes, statements, ratios, shareholding, price history, FinLit Prism, results,
   results calendar, screener, market overview, FII/DII flows, IPOs, funds, ETFs, data freshness) and the member's own Equity portfolio, mutual funds
   and watchlists.
4. **Every tool calls the website's own route in-process as the member** (`ask/gateway.py`: their session cookie, CSRF token and "view as"). So the AI
   sees exactly what that member's plan shows on the website, never more; a route that refuses a plan gives the AI a "not included in this member's plan"
   message, and the answer says which plan includes it.
5. The instructions (`service.SYSTEM`): every figure from a tool, with its period or date; a blank is said with its reason; describe, never advise;
   no disclaimer of its own (the panel shows the standard one under every answer). A finished answer that reads like advice (`service.ADVICE`: "you
   should buy", a buy / sell / hold / accumulate / reduce rating or call, "target price", "price target", an analyst's or the consensus target,
   "multibagger", "top pick", "the best stock to buy" ...) is withdrawn and replaced by a plain notice. Task #349: a target of policy or of a plan
   ("RBI's inflation target of 4%", "a capex target of Rs 5,000 crore", "a target range of 2% to 6%") and "FinLit does not say which is the best
   fund" are not advice and are no longer withdrawn.

## Answer every question, in a few lines (18 Nov 2026)

The founder asked "what is future prospect of reliance": FinLit AI replied that the forecast was not available and gave the sector outlook, while
Claude itself answered from the web. Founder: answer what is asked, from the web when FinLit's data does not hold it, in simple words and few lines;
denying an answer is embarrassing.

- FinLit's data first (company cards and tools); the web (`web_search`, run by the provider, at most 2 searches an answer, results India first) for
  everything else: prospects, plans, news, management commentary, the wider economy, general questions.
- Style (task #290, 21 Nov 2026): one line that answers the question, then 2 to 4 numbered sections ("1. Business growth"), each of 1 to 3
  short points with the figure's source in square brackets; at most about 200 words in all (task #349); a lookup or a definition in one or two
  sentences; "Sources: ..." in one line when the web was used.
- Never passed on from the web: analysts' buy / sell / hold ratings, target prices, price forecasts (instructions, and the final check withdraws an
  answer that has them).
- The panel says "Searching the web" while a search runs. Daily usage counts web searches (`ask:usage:<day>` field `web_searches`).
- Cost: the provider charges about $10 per 1,000 web searches (under Rs 1 a search), on top of the tokens; most company questions are answered from
  FinLit's data without one.

## Reading the company page (rework, 18 Nov 2026)

The founder asked "prism score of jsw steels?" on JSW Steel's page and was told "FinLit has no prism score". Cause: the first tools were the MCP tools,
made for an anonymous visitor, so none read FinLit Prism or the company page's own sections, and the instructions never named FinLit's measures.
Now:

- `get_company_card`: everything at the top of a company page in one call (NSE's four levels, market cap, price, 52-week range, FinLit Prism with its
  parts and technical views, key ratios, returns, strengths and watch-outs, rank against NSE peers, F&O and margin trading), read from the
  page's own routes as the member, so each part follows the plan (Prism: Gold, and the showcase company for every member).
- `get_finlit_prism`, and `get_company_section` for every other section (peers, rank vs peers, dividends and corporate actions, segments, ownership
  insights, Prism history, forecast, macro outlook, trading facts); the company brief, the About section, has its own tool, `get_company_brief`
  (task #883: the published brief only, each line with its sources; docs/COMPANY-BRIEF.md).
- **Cards first:** the company of the page the member is on, and up to two companies the question names (`ask/companies.py`: whole names, short
  names and plurals such as "jsw steels", symbols written in capitals; loose matches need a distinctive word, so "indian banks" or "life insurance
  companies" name no company), are read before the model starts. Any wording about a company is answered from what its page shows, in one round.
  Checked against the full list of 5,745 companies: 0 false matches on 48 questions about groups of companies, 20 of 20 named companies found.
- The instructions name FinLit Prism (and "Prism score", "rating", the dots G&P, V, Q, R, S, L), Mutual Fund Score, the peer rank and NSE's levels,
  and forbid saying FinLit lacks a measure; times are written in India time. FinLit IQ is retired: asked about it, FinLit AI says so and explains
  FinLit Prism, FinLit's only company score.

## Reading every FinLit page (task #218, 18 Nov 2026)

The team asked for FinLit AI to be "aligned with our pages" (stock screener, Prism report, company report, advanced stock screener, superinvestor,
portfolio, Indian economy, FII/DII flows, results calendar, glossary, insights and blogs, news and filings), to "read the investor presentation in the
Documents section", and to be "aligned with the web pages". `backend/finlit/ask/pages.py` adds one tool per page that had none, each reading the
route that page reads, as the member:

| Page | Tool | Route |
|---|---|---|
| Superinvestor portfolios | `get_superinvestors` (list, or one investor by name) | `/api/superinvestors`, `/api/superinvestors/{key}` |
| India economy | `get_india_economy` (each reading with its period and publisher) | `/api/macro` |
| Glossary | `lookup_glossary` (FinLit's own wording) | the glossary data the page is built from |
| Insights & blog | `get_insights_and_blogs` (says plainly when nothing is published) | `/api/content` |
| News & filings, Documents | `get_news_and_filings` (news, results filings, documents by type) | `/api/feed` |
| Documents: the file itself | `read_company_document` (newest investor presentation, annual report or call transcript; the pages that answer, with page numbers and the link) | `/api/feed`, then the PDF from the exchange archive (`earnings/transcripts.Fetcher`: exchange hosts only, robots.txt, byte cap, relay on 403); the newest 24 files stay in memory |
| Basic and Advanced stock screeners | `screen_by_finlit_score` (FinLit Prism, by range, sector, size) | `/api/screener/universe` |

The company report, Prism report, stock screener, portfolios, FII/DII flows and results calendar already had tools. The instructions name every page
and its tool, FinLit's page before the web. **Links:** the `done` event carries `pages` (`[{to, label}]`, at most four, made by `pages.page_links`
from the tools the answer used), cached answers too; the panel shows them as "Read on FinLit" links under the answer, this site's pages only
(`safePages`). **Documents:** a filing is an "Investor presentation" only when it is one: NSE files meeting notices as "Analysts/Institutional Investor
Meet/Con. Call Updates", which the Documents page used to count (8 of Reliance's 9; 195 of the newest 200 filings site-wide, 55 real). The same rule
is in `frontend/src/lib/feed.ts docType` and `pages.doc_type`.

## Unlisted companies (task #806, FinLit AI plan A12b, 18 Dec 2026)

The owner: "In the deep documents there should be also unlisted companies, not only listed companies. Apply this update to everywhere where it is
to be updated." The tool `get_unlisted_company` (`finlit/ask/unlisted.py`, listed with the company tools, after `search_company_filings`) reads the public routes
`/api/unlisted/search` and `/api/unlisted/company/<key>` (`finlit/unlisted/api.py`): what the company does, its ownership (privately held,
foreign-owned, government-owned, a cooperative, part of a listed group, has filed to list) and the figures its regulator, industry body or own offer
document reported, each with its period, unit, source and link (docs/finlit-ai/UNLISTED.md). The result carries the rule the answer keeps: say the
company is unlisted; give each figure with its period and source exactly as given; never a market value, P/E, P/B, share price or return (it has
no share price); never an estimate. A name FinLit does not hold answers "found: false" with what that means, never a guess.

## The learning loop (task #821, FinLit AI plan D9, 18 Dec 2026)

"Every thumbs-down and every unanswered question goes into the test sets and decides the next documents." The night job `learning-loop`
(`finlit/ask/learning.py`) reads each new thumbs-down once, labels its question with the question bank (bank id, bucket, intent; rules only) and
the Learn document FinLit's keyword search finds, and counts it in `ai_learning_gap` by bank id: the member's words stay only in `ai_feedback`,
for administrators. Console > FinLit AI > Answer check has the question set "What members missed": the bank questions nearest to what members
missed, the most missed first, graded like the bank's test set. `GET /api/admin/ai/learning` gives the counts, the next documents (the Learn
documents most missed questions should have answered) and how many missed questions no document answers. The answer ladder (task #771) counts its
unanswered questions with `learning.note_unanswered` once it lands.

Task #842 (FinLit AI A9 and A10, part 2): two more tools, listed with the company tools after `get_unlisted_company`:
- **`get_insider_trades`** (`finlit/ask/insider.py`) reads `/api/insider/{symbol}`: a company's insider trades (SEBI Form C) and large-holding changes (Regulation 29) as filed, each with its filing link, described and never read as a signal.
- **`get_official_monthly_data`** (`finlit/ask/altdata.py`) reads `/api/alt-data` and `/api/alt-data/industry/{doc_id}`: GST collections, vehicle registrations and fund flows by month with their official links, by topic or by Learn doc. It says why UPI is not held.

The pinned tool-list hashes (`TOOLS_SHA256`, `OPEN_SHA256`) were updated for this, with the reason beside each.

## Speed

- Instant listed answers first; the model is used only for the rest.
- Streaming: the first words show as soon as they are written.
- Haiku at low effort, at most 4 rounds of reading (a paused web search is not a round). The answer's length is set in the instructions (about 200
  words); `max_tokens` (6,000, setting `ASK_MAX_TOKENS`) is the room for the model's thinking, its tool calls and the answer together.
- Time (task #349): the reads before the model (the companies named, the cards, the documents) share one budget of 15 s (`api.PREREAD_SECONDS`);
  a read not finished by then is left out. The model then has 40 s (`service.DEADLINE`); after 30 s (`service.TOOLS_UNTIL`) no more tools are
  called and the answer is written from what was read. The stream sends a keep-alive `ping` after every 10 s of quiet, for questions and summaries.
- The tool list and the instructions never change, so they are cached by the provider (`cache_control`): every question after the first sends less.
  The tool list is byte for byte the same for every question (task #349: the web search no longer carries a question type's `allowed_domains`,
  which made one cache entry per type); the type's sites go in the note with the question. Today's date, the plan and the page's company go in the
  message, after the cached part.
- The tools of one round run together; each result is cut to about 3,000 tokens (`tools.RESULT_CAP`).
- On a company page the company is sent with the question, so no search is needed.
- The same first question on the same page, plan and day is answered from Redis for 30 minutes, at once and without using the allowance (never for
  questions about the member's own lists).
- One client per process keeps its connection to the provider open.

## AI summary of the FinLit Prism card (task #228)

The "AI summary" button under the two FinLit Prism cards of the company page (`frontend/src/stock/PrismAiSummary.tsx`) sends
`POST /api/ask {"kind": "summary", "symbol"}`: no question and no history. The server writes what is asked (`ask/service.summary_question`): what the
rating means, in words, with the reasons behind it (the card's topPros and topCons), and no scores or other numbers (the team, 19 Nov 2026: "i dont want
it to show numbrrs but meaning of it"). It uses the month's **AI summaries** (10 on Silver and Gold; table `ai_summary_usage`, migration 114), never
the questions, and the questions never use it; `GET /api/ask/quota` returns both (`summary: {limit, used, left, resets}`). The same summary of the same
company, plan and day comes from the cache without using one. When FinLit AI is not used (a visitor or Basic, written answers off, the summaries used),
the button shows what the card means in words, written from the card itself (`cardSummary`), again without numbers. `scripts/ask_eval.py` checks
FinLit AI's summary has no scores.

## Allowance, failures and cost

- A question is taken from the allowance when its answer starts; if nothing could be written (provider down, busy, too slow, declined), it is given back
  and, since task #771, the member is answered from FinLit's own data instead (below).
- Written answers a month (the owner, 22 Dec 2026, task #875): Combined 60, Gold 500, Platinum 1000; Free, Mutual Fund + ETF and Equity Portfolio
  none (task #621). An administrator counts as Platinum unless previewing a plan. One source: `auth/entitlements.AI_QUESTIONS_BY_PLAN`, exported to
  `frontend/src/landing/planLimits.json` (`scripts/export_plan_limits.py`), read by the plans page, the account page and the panel's plan note;
  `tests/test_plan_limits_875.py` checks the quota, the file and the plans page agree for every plan.
- What is counted (task #875, the coordinator for the owner, 22 Dec 2026): each delivered answer on a plan with questions (Combined, Gold,
  Platinum): an answer card, FinLit's data answer (no key or local mode, rung "data"), a quoted answer (OWN-AI's F5: `api.count_delivered` at
  delivery), a written answer, and a same-day cache replay of another member's question (free for the member who already paid for it that day).
  Not counted: refusals and the advice reply, the no-estimates reply, the guard, clarifying questions, errors (the ladder after an engine
  failure is given back), the links-only "what FinLit has" (rung "have"), and an answer where time ran out before any written word (given back).
  Free and the one-area plans keep cards and the data answer uncounted (task #621); a used-up month still answers with cards and the data answer
  plus the renew note, uncounted. Each `done` says `counted`.
- Counted once (`ask/repeat.py`): an answer cut before its end (Stop, a closed panel, a dropped connection, a deploy) stays counted once, and
  asking it again in the same chat within ten minutes ("Ask again") is not counted again; the same question sent twice at once, or the same
  request again within a minute of a delivered answer (a client's retry), is counted once; an answer that calls the model several times is one
  question. Redis down: counted as before. Tests: `tests/test_ask_count_875.py`.

## Never a dead end (task #771, FinLit AI plan B7, 18 Dec 2026)

The owner: "I don't want any kind of ways that our model fails or our model didn't work, our model didn't answer." No question ends in an error, a
blank or "could not answer". `backend/finlit/ask/ladder.py` holds the ladder; each rung is tried only when the one above gave the member nothing:

| Rung | What answers | When |
|---|---|---|
| 1 `engine` | the engine the Console's switch chose | always first |
| 2 `standin` / `retry` | the next engine of the fallback order (`ask/engine.py` `answer()`); with no stand-in, a passing fault (busy, connection, timeout, 5xx) is asked once more on the same engine after 1.5 s | a provider error, a refusal with no text, an empty answer, a deadline with no text, a reply that is **only a working note, a plan or a timeout message** (task #866, reason `working_note`), and a failure **after the first words** (the half answer is cleared with `replace ""` and the stand-in writes it whole). Nothing new starts after 50 s (`STANDIN_BY`) |
| 3 `data` | an answer **without any model** from FinLit's own data: the B3 answer cards when they are in (`ladder.card_hook`), else the figures this answer already read (company cards: name, sector, price, 52-week range, key figures with their periods, returns, FinLit Prism on a plan that has it; FinLit Learn pieces with their cite and link), else quick reads made now (the companies named, Learn's pieces on the question's words; no outside API), all within 12 s | every engine failed, or rung 2 had no time |
| 3 `own` | **our own writer's kept answer** (task #814 part 2, FinLit AI plan F6): the answer the free runner's model wrote last night to this very question (word for word once case, spaces and punctuation are set aside; never a near question), every figure traced to FinLit's data read as the Free plan sees it, checked for advice again when served; it ends with `engine: "finlit-own"`, `fallback: "own"` and the label "Written by FinLit's own model from FinLit's data · every figure checked" | after the B3 cards, before the figures; **only once its gate is open** (14 straight days scored by the drill at least equal to outside mode on at least 20 questions, `ownwriter.live_ready`) and for an answer kept within 36 hours; the gate and the answers are read at most every 10 minutes |
| 4 `have` | "what FinLit has on this": FinLit holds no figure that answers it, why that can be, nothing guessed, and the FinLit pages with the nearest figures (the companies named, the pages the question's words point to, Learn) | rung 3 found nothing to show |
| `none` | a real dead end | the scorecard's target is 0 |

**The page sends the question (OWN-AI PR0, 22 Dec 2026).** The ladder only helps if the question reaches it. With no outside key, `GET /api/ask/quota`
said `enabled: false`, so the panel (`Assistant.tsx`) kept a paying member on the listed questions and the Prism summary said "unavailable". For a
signed-in member `/quota` now also says `answers: true` and `mode: "local"` (no key, or the ask feature not in outside mode) or `"written"`; the panel
and the Prism summary send on `enabled || answers`, gated by plan as before. `enabled` keeps its meaning (a model writes), and a visitor's reply is
unchanged. An answer card that finds nothing tells a member whose plan has written answers to send it as their own question, never that written
answers are a paid feature. Tests: `backend/tests/test_own_ai_pr0_typed_questions.py`, `frontend/src/components/AssistantPlan621.test.tsx`,
`frontend/src/stock/PrismAiSummary.test.tsx`.

- An answer from rung 3 or 4 ends with `done` carrying `engine: "finlit-data"`, `fallback` (`data` / `have`), `reason` and `counted: false`: it uses
  no question, is not cached and not kept in the question memory. A stand-in's answer is a written answer and is counted as always.
- **Every line is describe-only**: each passes the same advice check as a written answer (`service.reads_like_advice`); figures are FinLit's own,
  with their period and source, never worked out.
- **Time ran out** (`service.ran_out`): the figures FinLit read are added under it. **Withdrawn as advice** (or withheld by the Global Desk's check):
  the withdrawn words are never shown; the facts this answer read are added under the notice for any subject (`done.facts: true`), so the panel no
  longer fetches the company's key figures a second time.
- **Without a written answer**: no engine key, the Free plan (after the guard and the advice reply, which come first), and the month's questions or
  summaries used up are answered by rungs 3 and 4 with their note first (the plans on Free, `done.upgrade: true`; when they renew otherwise). They
  were a 503, a 403 and a 429. Read as the member, so the plan shows exactly what the website shows them.
- **Only pieces on the subject** (OWN-AI, 22 Dec 2026; `ladder.relevant`, `docs/finlit-ai/NO-KEY-READINESS.md` W1): rung 3 lists only the
  FinLit Learn pieces that carry at least half of the question's own words, the rule the drill measures. With none on the subject and nothing
  else read, rung 4 answers. Measured with every key off: 330 of 549 piece lists held no piece on the question before this. Rung 4 names the
  question it has no figure for (`ladder.asked_about`). With no model (no key, local mode, a plan without written answers) it never promises
  "a full written answer in a few minutes" (`HAVE_NARROW`). The facts kept under a withdrawn or timed-out written answer are read without a
  question, so they keep every piece, as before. Tests: `backend/tests/test_relevance_gate_own.py`.
- **Redis down**: the per-minute limit (`ask:min`) fails **open** for this limiter only (it failed closed: every question got 429). Safe because the
  month's allowance in Postgres still caps each member's written answers, and the site-wide limits still apply; every other costly path still
  closes. **Postgres down**: the allowance cannot be taken, so the question is answered and owed in Redis (`ask:quota:owed:<kind>:<month>:<user>`),
  settled into `ai_usage` by the member's next question (never past the allowance); with both stores down the answer comes from rung 3 (no model,
  nothing to count). The switches read from Postgres fall back safely (the advice reply on, the engine switch Claude only).
- **Counted**: every failure and fallback, one hash a day `ask:failed:<day>` (`total`, `reason:<code>`, `rung:<rung>`; no member, question or
  answer), and answers served from FinLit's data as `fallback` in `ask:served:<day>`. Shown as the **Unanswered** row of the scorecard (Console >
  FinLit AI; target 0 questions without an answer), with the reasons, the rungs and the newest drill.
- **A refused API key** raises a real alert in the team's bell (`jobs/alerts.Notifier`: every administrator, linking to /console; at most once every
  6 hours per engine), as the member's message always said ("The team has been told").
- **The daily drill** (job `ai-never-dead-end`, `ask/drill.py`, docs/JOBS.md): 40 questions of the bank each night, asked through the real
  `POST /api/ask` of an in-process app with every outside key empty (no API call, no cost), recorded by rung in `ask:drill:last`. Measured 18 Dec
  2026 on the test database: 40 of 40 answered (39 from FinLit's data, 1 advice reply), 8 min 16 s, peak 185 MB.
- The panel (`Assistant.tsx`): every error offers "Ask again" (except a missing plan, which links the plans); a `done` with no words says so with
  "Ask again"; an answer from FinLit's data carries the line "From FinLit's data · no written answer". The Prism card summary shows a fallback as its
  card's own summary with the reason (never "Written by FinLit AI").
- Tests: `backend/tests/test_ask_771.py` (every gap), `frontend/src/components/AssistantNeverDeadEnd771.test.tsx`.

### Never a working note or planning text (task #866, 20 Dec 2026)

Seen in the owner's Multibagg and FinLit member run of 20 Dec 2026 (M6): Q5 and Q6 ended with only a note the model wrote to itself ("SBI's
presentation search timed out"), and Q3 kept planning text in the answer ("One last web search ..."). `backend/finlit/ask/notes.py` (pure, no
model) sorts each sentence into a **note** (a plan of a retrieval step: "Let me search ...", "I'll now check ...", "One last web search ...",
"Searching the filings..."; or a tool's timeout or failure: "... search timed out", "the PDF link returned nothing"), **narration** (the model
telling its own past steps: "I found ...", "I couldn't find ...") or substance. Answer framing such as "Let's look at three ratios" or "Let me
explain" is kept, and so is a market fact ("NSE's website timed out on 24 Feb 2021"); table rows, "Sources:" lines and FinLit's own markers are
never touched.

- **Only a note** (`only_note`: a note or narration, and fewer than 12 words of substance, or fewer than 25 with no figure): `engine.no_answer`
  returns `working_note`, so the reply is a dead end and falls down the ladder like an empty answer: the stand-in engine, then FinLit's own data
  (the B3 cards, the figures read), then "what FinLit has on this". Its words are cleared from the panel. A growth or not-disclosed rewrite that
  is only a note keeps the first answer.
- **A plan in a whole answer** (`cut`): the note sentences are cut, the rest of each line kept in order, and the answer replaced (`replace`).
  Counted apart in `ask:failed:<day>` as `notes_cut` (sentences) and `notes_cut_answers`, without raising `total` (not a failure).
- **The drill** counts drill answers that still hold a note (`workingNotes`, target 0; one that is only a note is rung `none`). The **Answer
  check** takes 50 points off an answer that holds one ("holds a working note or planning text").
- **The scorecard's Unanswered row** shows "Working notes (target 0 shown)": replies that fell to the next rung, sentences cut, and the drill's
  count (`numbers.workingNotes`); a drill answer that still held a note makes the row `short`.
- Tests: `backend/tests/test_working_notes_866.py` (the M6 replies, real answers never taken for notes, the stand-in and FinLit's data
  answering through `POST /api/ask`, the cut and its count, the drill, the Answer check, the scorecard).

## AI modes: outside, local or off (task #794, FinLit AI plan F2, docs/finlit-ai/NO-API.md "The switch")

- Every feature that can call an outside AI model (the 21 rows of NO-API.md's audit, `finlit/ai_modes.py` `FEATURES`) runs **outside** (today's
  model, the default), **local** (no outside model) or **off**; one global switch `ai_outside` (feature_flags) forces every feature to local. Set
  in Console > Data health > FinLit AI modes (`GET/PUT /api/admin/ai-modes`, `PUT /api/admin/ai-modes/outside`); table `ai_feature_modes`
  (migration 286); read at most once a minute by the web process and by every job.
- **Local never reaches an outside AI host**, by the network, not by trust: `ai_modes.install()` wraps the transports of both HTTP stacks in the
  process (`httpx`, FinLit's own clients, and `httpx2`, which the Anthropic and OpenAI SDKs use), and a request to an AI host (Anthropic,
  OpenAI, Perplexity, Gemini, Groq, SambaNova, OpenRouter, Workers AI ...) is refused before a connection is made unless its feature
  (`@_ai_feature("<key>")` at the feature's entry, or the ask route) is in outside mode. The refusal is that stack's ConnectError, so every
  caller handles it as "could not be reached"; refusals are counted per feature (shown in the Console row).
- FinLit AI (`ask`, `prism_summary`) in local or off mode answers like "no key": B7's rung 3/4 from FinLit's own data, `done.reason` `local_mode`.
  The re-ranker and the question vector do not even try (fused order, keywords and our vectors).
- The nightly drill (`ai-never-dead-end`) runs with outside AI off in its process, counts any refused outside call (target 0) and scores each
  no-model answer with the question bank's own code checks (`bankcheck.fixed`, no model) against the newest outside-mode answers of the same
  questions from the Answer check (`ask_check_answers`, bank runs): "correctness within 5 points" before a feature switches (scorecard,
  Unanswered row).
- Tests: `backend/tests/test_ai_modes_794.py` (the real SDKs refused before connecting), `frontend/src/components/admin/AiModes.test.tsx`.

## Never an empty or silent answer (task #349)

1. **Out of room.** A request that ends at `max_tokens` before any answer text (the thinking took the room) or in the middle of a tool call is
   asked once more with no tools (`tool_choice: none`): the answer is written from what was read. Every request logs its stop reason and output
   tokens (`ask: request N stop=... output tokens=...`).
2. **Cut answers say so.** An answer cut by `max_tokens` or by the deadline ends with "(cut short; ask for the rest)"; a refusal after some text
   ends with "(stopped early: ...)". The panel draws these as a note under the points (`AnswerText`, `.aif-a-cut`).
3. **Only the answer.** Words written before a tool round ("Let me check ...") are cleared (`replace` with `""`) and are not part of the answer.
4. **Web-search refusals only.** A 400 is retried without the web search only when its message is about the web search; any other 400 is logged
   with the provider's message and the member sees "FinLit AI could not take this question just now" (code `refused`).
5. **Long follow-ups.** The panel cuts each earlier turn to 3,500 characters before sending it; the server cuts a turn over 4,000 instead of
   refusing it (it used to answer 422, and every later follow-up in that chat failed the same way).
6. **The panel never waits forever.** A stream that ends with no `done` or `error` shows "The answer was interrupted. Ask again." with an "Ask again"
   button; an answer still running after 120 s is stopped and says so; while an answer streams, a Stop button ends it (the server stops the work
   too). Both buttons are the shared `ui-btn` (`components/ui`).
- At most 6 questions a minute per member, whatever the allowance.
- Daily totals of questions and tokens: Redis hash `ask:usage:YYYY-MM-DD` (fields `questions`, `input`, `output`, `cache_read`, `cache_write`, kept 120 days).

## Settings (`/opt/finlit/.env.aws`)

| Setting | Meaning |
|---|---|
| `ANTHROPIC_API_KEY` | The Claude API key. Empty = written answers are off; the panel keeps its listed questions and nobody is told to upgrade for them. Since task #771 a question typed then is answered from FinLit's own data without a model (the ladder's rung 3). |
| `ASK_MODEL` | Optional. Default `claude-sonnet-5-5` (was `claude-haiku-5-5` until 5 Dec 2026). Console > FinLit AI > Engine overrides it. |
| `ASK_MAX_TOKENS` | Optional. The room for one request's output (thinking, tool calls and the answer), 2,000 to 16,000. Default 6,000. |
| `OPENAI_API_KEY` | Optional. The OpenAI key for ChatGPT as a second engine (see "Two engines"). Empty = Claude only. |
| `ASK_OPENAI_MODEL` | Optional. The ChatGPT model when the Console leaves it on the server default. Default `gpt-6-luna`. |
| `PERPLEXITY_API_KEY` | Optional. The Perplexity API key (starts `pplx-`) for Perplexity as a third engine (see "Three engines"). Empty = Claude and ChatGPT only. |
| `ASK_PERPLEXITY_MODEL` | Optional. The Perplexity model when the Console leaves it on the server default. Default `perplexity/sonar`. |
| `DOC_RERANK` | Optional. `off` switches off the reader that re-orders the best 30 document pages (task #622). Default on whenever `ANTHROPIC_API_KEY` is set. |
| `DOC_RERANK_MODEL` | Optional. The reader's model. Default `claude-haiku-5-5`. |

## Tests

`backend/tests/test_ask.py` (a scripted model, real Postgres and Redis, Basic / Silver / Gold members), `backend/tests/test_ask_pages.py` (the page
tools on copies of the live site's answers, a real PDF, the links), `frontend/src/components/AssistantMore.test.tsx`
(written answers in the panel), `frontend/src/lib/askAi.test.ts` (the event stream). Task #349: `backend/tests/test_ask_349.py` (one test per
cause of an empty or silent answer, the advice check's positive and negative table, the cache-identical tool list), `frontend/src/lib/askAi349.test.ts`
(a stream with no final event, the time limit, Stop, turns cut to 3,500), `frontend/src/components/AssistantStop349.test.tsx` (Ask again, Stop) and
`frontend/src/components/AnswerText349.test.tsx` (the cut-short note).

## Discovery (task #221, 18 Nov 2026)

`get_discovery` (in `ask/pages.py`) reads `/api/discovery`: companies grouped by the themes their newest investor presentation talks about
(docs/DISCOVERY.md). The instructions send "which companies are into ..." questions to it, with the caution that a keyword mention alone is not proof of
a material business. The same nightly reading fixed `read_company_document` for NSE's files (`.in` links, NSE's archive refusing a non-browser agent).

## The finance reference (task #240, 19 Nov 2026)

The team asked to train FinLit AI on `FinLit_AI_Finance_Training_Parameters_and_Sources.pdf`. The reference itself says how (its sections 1
and 14): curated knowledge retrieval for concepts, structured data for changing figures, evaluated examples for behaviour; fine-tuning is no
substitute for current data and comes only after evaluated examples exist (and the provider's small model cannot be retrained by us). So:

- `ask/knowledge.py` holds the reference in FinLit's words: 19 families of measures (statements, growth, earnings quality, valuation,
  profitability, leverage, efficiency, ownership, valuation methods, reasoning, portfolio, technical, funds, fixed income, macro, corporate
  actions, governance and risk), each with how it is read and its traps; 13 sector families with their own measures (banks: NIM, CASA,
  GNPA/NNPA, PCR, CRAR; NBFCs; insurers; AMCs and exchanges; IT; FMCG; autos; pharma; real estate; telecom and media; capital goods; energy;
  metals and chemicals), found from NSE's own sector and industry names; the source order (primary, secondary, education); the answer
  patterns; the quality checklist. It holds no company's figures.
- The tool `get_finance_framework` (topic or sector) returns it; the instructions (`SYSTEM_RULES`) add: the sector's own measures, never a
  valuation ratio alone, never standalone and consolidated mixed, source and period with every figure, facts apart from estimates, no invented
  filings or scores, and the web in the reference's order (NSE, BSE, SEBI, RBI, MOSPI, AMFI, Nifty Indices, the company's reports first).
- `scripts/ask_eval.py`: the reference's example questions asked of the real model, each answer checked against the checklist (run by hand
  on the server: `docker compose -f deploy/aws/docker-compose.aws.yml exec api python scripts/ask_eval.py`). When the set passes over time and
  enough good examples exist, the reference's next step (fine-tuning on stable patterns) can be weighed; it is not needed for current data.

## Every profit figure names its basis (task #867 point 5, 20 Dec 2026)

An answer gave HDFC Bank's profit without saying it was standalone, and without the consolidated figure (Rs 20,700.03 Cr). Now:

- `get_financials` says which statements its figures are (`statementBasis`). When the consolidated statements are out of date and the report
  shows the standalone ones instead (the report's `dataQuality.basis`), it says `standalone`, not `consolidated`, with a note.
- When the other basis is stored too, its profit and loss for the same view (annual or quarterly, same number of periods) comes beside the
  figures as `otherBasis`, with a note that the company files both. When it is not stored, a note says so.
- The other basis is read with `?stored=only` on `/api/stocks/{symbol}/{section}`: a part that is not stored answers 404 `not_stored` and nothing
  is queued (a build costs about 21 upstream calls). Without `stored=only` the route behaves as before.
- The finance rules in the instructions: every profit, EPS and P/E figure names its basis ("standalone net profit", "consolidated net profit");
  when the company files both, the answer gives both.
- Tests: `backend/tests/test_mcp_basis_867.py`.
- **The owner's check of 22 Dec 2026** still saw it: "The CEO cited quarterly PAT of ₹19.5 billion ..." with no basis, and the same answer gave
  ₹195.1 billion, one amount at two scales (likely a call's "19.5 thousand crore" read as billions). Two mends in `ask/api.py figure_check`, both
  always on (not behind the cut switch) and run before the figures are counted:
  - `figcheck.scale_slips`: a money figure not found in what the answer read, while the same answer states a found figure 10, 100 or 1,000 times
    it (or a tenth, a hundredth, a thousandth), is that figure at the wrong scale and is replaced by it as written. The slipped figure has three
    significant digits at least, so two unrelated amounts are never taken for one by chance. Logged as a warning.
  - `figcheck.profit_basis`: a profit figure on a line naming no basis is followed by the basis of the results read it is found in
    ("₹195.1 billion (standalone)"), `otherBasis`'s when found only there. A figure found in no read with a basis (a call's words alone) is left as
    written: its basis is not known, never guessed.
  - `figcheck.both_bases` (point 5 c: both bases when the company files both): when an answer gives a profit figure on one basis, the results
    read it is found in holds the other basis's figure for the same period (`otherBasis`), and the answer names that basis nowhere, one line under
    the figure gives it from the read: "- Consolidated net profit, Sep 2026: ₹20,403 Cr (FinLit's results)". Once an answer; nothing worked out.
    One place decides the basis line (`figcheck.basis_line`): with both bases read, this line, always on; with one basis read and the switch on,
    the one-basis line (`say_basis`, #2088) for what the inline label could not close.
  - Tests: `backend/tests/test_ask_scale_slip_867.py`.

## Question memory (task #349, PR 2, 23 Nov 2026)

FinLit AI keeps a Silver or Gold member's questions so that a later answer can say what changed "since you last asked" (the next PR). This PR
only stores, lists and deletes: no answer changes. `backend/tests/test_ask_memory.py` holds a golden test of `build_messages` and the cache key
(values taken from `main` before this PR), and an end-to-end test that the request to the model and the events to the member are identical with
memory on or off.

- **What is kept** (table `ai_question_memory`, migration 135): when it was asked, the question (at most 500 characters), a topic key, the answer's
  key lines (`points`: at most 8 of at most 160 characters, no model) and the figures the answer read (`figures`, each with its as-of date: price,
  52-week range, FinLit Prism score, label, parts and model version (only when the tool returned them), P/E, market cap, a sector's box or state,
  the latest results period and filing date, the newest news item or filing), and the plan. Figures come only from the tool results this answer
  already read (the company cards read first, the documents read before the model, the model's own tool rounds); nothing is looked up again.
- **The topic key** (`ask/memory.py topic_of`, no model): `<kind>:<id>:<intent>`. The subject, in this order: the first company the question names
  (`companies.named_in`), the page's company when the question is about it, a fund or ETF in context, a fund or ETF question, a sector
  (`routing._SECTORS`), the economy, the market (Nifty, Sensex, flows), a term (`concept:<words>`), else `general:all`. The intent is one of
  overview, results, valuation, prism, news, documents, price, risks, ownership, concept, from the same words the classifiers read, English and
  Hinglish ("munafa", "share price kya hai", "sensex kyu gira"). Examples: `company:TCS:results`, `sector:pharma:overview`, `concept:pe:concept`.
- **When nothing is written:** an AI summary of the Prism card, an answer that ended in an error, an answer withdrawn as advice-like, a refusal, an
  administrator's "view as" preview, Basic members and visitors (no written answers), and a member who switched remembering off. Since PR 3, a
  repeated first question answered from the 30-minute cache is written too: the cached answer keeps the topic and the figures its first answer read
  (each with its date), and the replay is kept with them.
- **When it is written:** in the background once the answer is complete (`memory.after_answer`, one call in `ask/api.py`), so an answer is never
  held up and a failure here is logged, never shown.
- **Retention:** 180 days and at most 200 rows per member. Each write deletes the member's rows older than 180 days and beyond the newest 200;
  reading the list also deletes rows past 180 days.
- **Privacy:** every query is scoped to the member's `user_id`; a member can never list or delete another member's rows (deleting another's row
  answers 404). Deleting the account deletes them (`ON DELETE CASCADE`).
- **Routes** (`ask/history.py`; signed in; deletes need the Origin and CSRF checks): `GET /api/ask/history?limit=50` (`items`: id, askedAt, topic,
  subjectKind, subjectId, intent, question; `count`; `remember`; `retentionDays`; `maxRows`), `DELETE /api/ask/history` (clear all),
  `DELETE /api/ask/history/{id}`. They reach the research API like `/api/ask` (the Vite proxy's `ask` prefix; Caddy sends every path to the app).
- **The member's controls:** `prefs.aiMemory` (default on; older saved prefs load as on). The panel's Chat History reads the server's list for a
  signed-in Silver or Gold member (date, subject, question; tap to ask again; × deletes one) and keeps the browser-only list for visitors and Basic.
  It opens from the full window's side menu, and from a History button in the panel header wherever that menu is not shown (the small window,
  phones and any window under 981px; `AskHistoryButton`, hidden by CSS only where the side menu shows).
  Under the input, while remembering is on: "FinLit AI keeps your questions for 180 days to tell you what changed. Manage in Account.", linking to
  Account > FinLit AI (`/account/ai`): the section "FinLit AI history" with "Remember my FinLit AI questions", how many are kept, and "Clear my
  AI history" with a confirm step.
- **Files:** `backend/finlit/ask/memory.py`, `backend/finlit/ask/history.py`, `backend/finlit/migrations/135_ai_question_memory.sql`,
  `frontend/src/lib/askMemory.ts`, `frontend/src/components/AskHistory.tsx`, `frontend/src/components/AccountAiHistory.tsx`,
  `frontend/src/styles/ask-memory.css`. Tests: `backend/tests/test_ask_memory.py`, `frontend/src/components/askMemory349.test.tsx`.

## Since you last asked (task #349, PR 3, 23 Nov 2026)

Founder: "If I ask the same question again after some hours or a day, it should not give the same repetitive answer. If something changed: last
time it was that, now it has increased. And the new points: what I read last time I already know, so give the new information and other
important information in the market." The model is unchanged (the founder's choice); the extra tokens are a few lines in the note.

- **Matching** (`memory.match`, no model). Only for a signed-in Silver or Gold member who remembers (`prefs.aiMemory`) and has a question kept
  between 1 hour and 30 days ago: one cheap read (`memory.has_recent`) decides; anyone else is answered exactly as before. Then the subject is
  worked out once (`api.subject_of`, the same steps as before, reused for the answer) and `memory.topic_of` gives the topic. **Strong:** the same
  topic key, asked 1 hour to 30 days ago. **Another question on the subject** (the same company, fund, ETF or sector with another intent: asked
  about the price, now about FinLit Prism or EPS) gets **no** since block since task #867 (the owner's member run of 20 Dec 2026: such a line opened
  answers it had nothing to do with); it is counted as `weak_other_question`. **A broad subject** (the economy, the market, all funds or sectors)
  holds every question about it under one key, so there the earlier question must also be the same one in its words (`memory.same_question`:
  less the subject's own words and the small ones, at least half of the shorter question's words shared). The owner's check of 22 Dec 2026 saw an
  RBI rate question open with a line about an earlier RBI question on lending and capital rules; that is now `weak_other_question`. **Said once:**
  a later line of the answer that opens "Since you last asked" again is dropped (`shape.one_since`; the UltraTech answer of the same check said it
  twice). **None:** a follow-up in the same chat, a concept question, no subject, `fresh: true`, an
  administrator's "view as", or when the newest question on the subject is under an hour old (the member has just read it). Every miss and hit is
  counted in Redis: `ask:memory:miss:<day>` (`followup`, `fresh`, `no_rows`, `concept`, `no_subject`, `none`, `recent`, `weak_general`,
  `weak_other_question`) and `ask:memory:hit:<day>` (`strong`; `weak` before task #867), kept 120 days.
- **What changed** (`memory.diff`, deterministic): the price before and after (₹ and % change, both dates; a price older than the one compared is
  never a change); FinLit Prism when it moved 1 point or more, a new label, each part that moved 1 point or more, and "FinLit updated the Prism
  formula on …" when both model versions are known and differ (the company card does not carry the version, so this shows only when a tool
  returned it); a new results period filed; a sector's box or state. A figure missing now because of the plan (the card says Prism is not in the
  plan, or the plan went down) is said as "not included in your plan now", never as a change; a figure simply not read this time is left out.
  **New filings:** one in-process call to `get_news_and_filings` (the company's news, read with the cards, only when there is a match); up to 3 dated
  after the day of the earlier question (India time; the feed gives a day, so a filing of that same day is never called new).
- **Prompt.** The facts go in `<since_last_asked asked="…">`, the earlier answer's key lines in `<said_before>` (strong only), and one instruction:
  first one line "Since you last asked (<date, IST>): …" from those facts only, then the new points and other important current items on the same
  subject, without repeating a `<said_before>` point unless its figure changed. All of it is in the per-question note, so the system prompt and the
  tool list stay byte for byte the same (the provider's cache). Example:

  ```
  <since_last_asked asked="20 Nov 2026, 3:52 pm IST">
  - Price ₹2,880 → ₹2,950, +₹70 (+2.4%) (20 Nov 2026 → 23 Nov 2026)
  - FinLit Prism 68 → 71 (+3) (20 Nov 2026 → 23 Nov 2026)
  - New filing: Board meeting outcome (22 Nov 2026)
  </since_last_asked>
  <said_before>
  - TCS traded at ₹2,880 [FinLit company page, 20 Nov 2026]
  </said_before>
  [The member asked this before, on 20 Nov 2026, 3:52 pm IST. First, one line "Since you last asked (20 Nov 2026, 3:52 pm IST): ..." using only the
  facts in <since_last_asked>, each with its date. Then the new points and other important current items on the same subject. Do not repeat a
  <said_before> point unless its figure changed.]
  ```
- **Cache.** When the since block applies, the 30-minute answer cache is neither read nor written for that answer (as for `get_my_*` answers).
  Every other answer keeps the cache as before; a member with no earlier question gets the same request and the same cache key (golden test).
- **Event and panel.** `since` `{askedAt, question, match, changes[], newItems[{title, date, to}], said[]}` comes before `text`.
  `lib/askAi.ts safeSince` checks it (filing links: this site's pages only, the `safePages` rule; they point at the company's News and filings
  section, `/stocks/<symbol>#news`). `components/AskSince.tsx`: a ui Card "Since you last asked · <date, time>" above the answer, one row per change,
  the new filings, "What I said then" (folded) and "Full answer", which asks the same question again as a new first question with `fresh: true`
  (no comparison). Styles: `styles/ask-since.css`, tokens only.
- **Recording** stays as in PR 2: every answered question is kept, so the next repeat compares with the latest; the news read is kept with it.
- Tests: `backend/tests/test_ask_since.py`, `frontend/src/components/AskSince349.test.tsx`, `frontend/src/lib/askSince349.test.ts`.

## Your holdings (task #349, PR 4, 23 Nov 2026)

Founder: "If I ask about Reliance and it is in my portfolio, or my ETF, or anywhere I am related to it, it should give more importance to that in
a personalised way. It can't say buy more or sell, but it can give more importance according to that." The model is unchanged (the founder's
choice on cost); the extra tokens are a few lines in the note with the question, only for a member who is linked to the company.

- **Who.** A signed-in Silver or Gold member (the plans that have written answers) who keeps shares, funds, ETFs, watchlists or alerts: one cheap
  read (`mine.linked_any`) decides. Visitors, Basic and members with no link to the company get no block: their request and cache key are byte for
  byte as before (golden test). An administrator's "view as" preview gets none.
- **The companies.** The page's company when the question is about it, then the companies the question names (`api.subject_of`, worked out once and
  reused for the answer; the same subject PR 3 uses), at most two.
- **What is read** (`backend/finlit/ask/mine.py relation(pool, user_id, symbols)`, one SQL query per source, each scoped to the member's `user_id`):
  - **Equity portfolio:** `user_state.portfolio.holdings`. Only rows marked `owned` give a quantity (a name added without one is kept as qty 1, not
    owned); sales are matched first in, first out within each portfolio (the page's `lib/ledger.ts` rule, `etfportfolio.book.open_units`). The
    price is the latest stored close (`price_daily`) with its day. **Weight:** `portfolio_page.score.weights_of`, the function behind the Equity
    portfolio page's score: by value only when every share has a quantity and a price; otherwise no weight by value is given, and the line says why.
    **Cost:** only a buy price the member entered; a price taken from a statement's Rate column (`priceFrom: "rate"`) is said as the "statement
    rate" with its date, never as what was paid, and no gain is worked out from it.
  - **ETFs:** `etf_holdings` (the open units the ETF book writes back from `etf_lots`) → the ETF's ISIN → its scheme family (`mf_schemes`) → the
    family's latest `disclosure_portfolios` file: the company's % weight and the file's date, and about how many rupees of the member's units that is
    (units × the ETF's latest price, with its date).
  - **Mutual funds:** `mf_holdings` → `mf_schemes` → family → `disclosure_portfolios`: the % weight and the file's date; about how many rupees of the
    member's units (open units, first in, first out, × the latest NAV, with its date).
  - **Watchlists:** the lists that hold the company. **Alerts:** active alerts on the company (paused ones are not said), and Sector Pulse alerts
    (`prefs.sectorAlerts`) on its NSE sector or industry.
  - Kept in Redis for 10 minutes: `ask:rel:v1:<user>:<user_state updated_at>:<symbols>` (a change to the member's lists moves `updated_at`, so it
    is read at once).
- **WRITER W1b (24 Dec 2026): no longer sent.** Account data stays home: the block below is not added to a request for the outside writer;
  the tags are still shown. See docs/finlit-ai/ANSWER-PIPELINE.md section 7.
- **Prompt (until W1b).** A `<member_relation>` block per company and one instruction, in the per-question note (never the system prompt: the provider's
  cache stays warm, and PR 1's byte-identity test passes). Every figure carries its date. Example:

  ```
  <member_relation company="RELIANCE">
  - Equity portfolio: 40 shares; ₹1,18,000 at ₹2,950 (close 21 Nov 2026); 12.4% of the Equity portfolio by value, the largest of 9.
  - Average buy price you entered ₹2,400; gain ₹22,000 (+22.9%) at the close of 21 Nov 2026.
  - Through funds: Parag Parikh Flexi Cap Fund holds 4.1% (31 Oct 2026 disclosure), about ₹6,200 of your units (NAV 21 Nov 2026).
  - Through ETFs: Nippon India ETF Nifty BeES holds 9.8% (31 Oct 2026 disclosure), about ₹4,939 of your units (price 21 Nov 2026).
  - Watchlist 'Energy'. Alert: price above ₹3,000, active, not fired yet.
  </member_relation>
  [The member is linked to this company as <member_relation> says. Open with one line on how they are linked, from those facts only, each with its
  date. Then put first the facts that touch their position: the price against their own cost, the latest results, FinLit Prism, new filings.
  Describe only, never advise: never say to buy, add, average down, trim, reduce, exit, book profits, rebalance, keep holding or stay invested, and
  never call the holding too large or too small. Say "You hold" only with the number of shares it gives; a company with no quantity saved is on
  their list, not held: say "<company> is on your Equity portfolio (no quantity saved)".]
  ```
  Fix F (24 Nov): a share with no quantity reads "BSE is on your Equity portfolio (no quantity saved), so no shares are counted." (it read
  "Equity portfolio: on your list with no quantity saved", and the answer said "You hold BSE ... with no quantity saved").
- **Cache.** When a relation block applies, the 30-minute answer cache is neither read nor written for that answer (the rule of `get_my_*` and of
  "since you last asked"). Every other answer keeps the cache as before.
- **Stricter advice check.** `service.ADVICE` also withdraws personal advice about the member's position: "you could add / buy more / average
  down", "consider trimming / reducing / exiting / booking profits", "time to sell / good time to add", "rebalance your portfolio / reduce your
  exposure / increase your stake", "safe to hold / keep holding / stay invested", "overweight / underweight / too concentrated, so …". Describing
  the position stays: "You hold 40 shares; at ₹2,950 they are worth ₹1,18,000", "This is 12.4% of your Equity portfolio by value, the largest of
  your 9 holdings", "Against the average buy price you entered (₹2,400), the price is 22.9% higher", a fund's % with its disclosure date, a
  watchlist and an alert that has not fired, results filed since the member last asked. PR 1's false-positive table still passes (also "You can
  add shares in Workspace", "the Nifty rebalance", "promoters increased their stake").
- **Event and panel.** `relation` `{tags: [{kind, text, tip}]}` comes right after `meta` (kinds: `hold`, `fund`, `etf`, `watch`, `alert`).
  `lib/askAi.ts safeRelation` checks it (known kinds only, plain text cut to size, at most 10). `components/AskRelation.tsx` shows ui Chips on the
  answer: "You hold this" (tooltip: the shares and the weight, with the close's date), "In 2 of your funds" / "In your fund", "In your ETF",
  "On your watchlist", "Alert set"; a name on the Equity portfolio with no quantity reads "In your portfolio list". A signed-out visitor never
  gets the event, and the component shows nothing without a signed-in member. Styles: `styles/ask-relation.css`, tokens only.
- Tests: `backend/tests/test_ask_holdings.py` (real Postgres and Redis), `frontend/src/components/AskRelation349.test.tsx`.

## Your portfolio inside the knowledge (task #769, FinLit AI plan D1, 18 Dec 2026)

"Which of my holdings depend on US sales", "how much of my money is in companies whose profit fell": the tool `get_my_exposure`
(`backend/finlit/ask/myexposure.py`) joins the member's Equity portfolio with what FinLit stores about each company, and says how much of their
money sits where. Describe only: where the money is and what the companies reported, never what to do about it.

- **Lenses.** `profit_change` / `sales_change`: each holding's latest quarter against the same quarter a year earlier, from the stored quarterly
  P&L (the company page's Financials, consolidated first; the year-earlier column must end a year before, within 20 days, or no comparison is
  made), else the results page's light row (`quarter_light`); one source per company, never mixed. `abroad` with `region` (`us`, `north_america`,
  `europe`, `outside_india`, `exports`): revenue by region and exports as the company disclosed them (`company_exposure`, verified rows only: the
  quote found on that page of its report and accepted by a reviewer), then the industry KPIs read from filings (`company_kpis`, task #763, read
  only when that table exists), then the Stress Lab's industry default, always labelled as the FinLit team's judgement, never the company's
  figure. A US question takes North America or the Americas too, and each figure says which region the company printed. `imported_inputs`,
  `foreign_debt`, `customer_concentration`, `us_fda`, `pricing`, `currency_hedging`: the same for the other disclosed exposure types (Global Desk
  Part 13a). `mentions` with `query`: which holdings' own kept filings mention the words (alternatives with OR; a standalone "US", a stop word to the
  search, becomes United States, USA, North America, US market, US FDA), with the newest such page and an excerpt; plus FinLit Learn pieces naming
  the holdings. A mention is said not to be a figure.
- **What every answer is made of.** The holdings: shares with an open quantity (owned rows, sales first in, first out: the page's own rule, as
  `ask/mine.py`), each at FinLit's latest stored close with its day; names with no quantity are listed apart and never counted as money; shares with
  no stored close are counted as holdings but not in the amount, and the line says so. Each group: its rupees and its share of the valued
  portfolio, and one sentence (`lines`), for example "₹47,000 (62.7% of your valued Equity portfolio) is in 2 of your 4 holdings: latest quarter
  net profit, lower than a year earlier." Each holding: its figure, its quarter (or report, year, page and quote, or the default's level), its
  source, or plainly why FinLit has no figure. Mutual funds and ETFs are not looked through here (`get_my_funds` reads them); the note says so.
- **Privacy and plans.** The list is read through the website's routes as the member (`/api/me/state`, and `/api/portfolio/overview`, which also
  applies the plan: a plan without the Equity portfolio gets its message). Company facts are read for those symbols only. Nothing is written to
  Redis or any shared cache, and the tool's `get_my_` name keeps the answer out of the 30-minute answer cache (`ask/api.py`).
- **Cost.** No model call, no job and no new table: a handful of indexed queries per answer (the stored financials of the holdings are parsed for
  the two quarter lenses).
- Tests: `backend/tests/test_ask_769.py` (the pure parts, and with real Postgres and Redis: the profit and US questions, mentions, two members
  apart, the plan's gate and the empty lists).

## Watchlist companies by name, never by code (task #867, point 3, 20 Dec 2026)

The owner's member run of 20 Dec 2026 saw FinLit AI suggest the member's watchlist companies with one shown as "532124 (a BSE code)": the watchlist
tool (`get_my_watchlists`) gave the model the bare codes the member saved. Each list now also carries `companies`: every saved code with its
company's symbol and name from FinLit's company list (`/api/stocks/search-index`, rows `[symbol, name, bse, ready]`, read once an hour through
`companies.load`; a symbol or a BSE code alike, `companies.codes_from`), and the tool's note says to name each company by its name. A code the list
does not know is said to be a saved code FinLit could not match. What the member saved (`symbols`) is unchanged. Tests:
`backend/tests/test_ask_watchlist_names_867.py`.

- A name that is two listed companies since a demerger (the owner's signed-in check, 21 Dec 2026: "What changed for Tata Motors this quarter?"
  was answered for TMCV alone, without saying so). `companies.ALIASES` maps "tata motors" to both TMPV and TMCV, and `companies.demerger_note`
  adds to the question's note: cover both, each in its own part, or say which one; name the company beside every figure. A question that names
  one of them ("commercial vehicles", "passenger vehicles", JLR) reads that one with no note. Tests: `backend/tests/test_ask_demerged_867.py`.
- The watchlist PAGE (the owner's signed-in check, 22 Dec 2026: "Reliable Ventures India Ltd (532124)" beside the name): the "Not in Discover
  yet" note under What changed (`frontend/src/lib/whatChanged.ts footnote`) and a filing's summary (`newsSentiments/summary.ts`) printed the
  symbol in brackets after the name, so a BSE-only company showed its bare code. They now print "BSE 532124" (`companyLabel.codeText`, the rule
  every other list follows); an NSE symbol is unchanged. Tests: `frontend/src/lib/whatChanged867.test.ts`.

## What's new for me (task #349, PR 5, 23 Nov 2026)

"Anything new in my holdings?", "what changed in my portfolio this week", "kya naya hai mere stocks mein", "what's new for me?" (and the panel's
"What's new in my holdings?") are one intent, `mine:-:whatsnew` (`memory.asks_whatsnew`: a word for new or changed and a word for the member's own
holdings, portfolio, stocks, shares or watchlist; a how-to such as "how do I add a new share to my portfolio" is not it). The model is unchanged
(the founder's choice on cost): the extra tokens are a few dated lines in the note with the question.

- **Who.** A signed-in Silver or Gold member, as for every written answer; Basic is refused as before and an administrator's "view as" preview is
  answered as before. A member with no shares in the Equity portfolio and no company on a watchlist gets a plain answer at once, without the model
  and without using a question: there is nothing to compare yet; add shares in Workspace > Equity portfolio or companies to a watchlist (links to
  both pages).
- **Which companies** (`ask/whatsnew.py kept`, scoped to the member's `user_id`): every one (fix A, 24 Nov: it was the first 5, so 40 of the
  founder's 45 holdings were never read). The whole Equity portfolio, shares with no quantity included (they count by their price move), then the
  watchlists; `MAX = 300` is only a guard.
- **Since when.** The company's last memory row within 30 days: a question about it, or an earlier "what's new" that compared it (its figures are
  kept with that answer). With none, or with remembering switched off, the last 7 days.
- **The diff, deterministic** (PR 3's `memory.diff` and news read):
  - the close on or before the starting day (or the price the earlier answer read) against the LATEST price, from the source the Equity portfolio
    page (/holdings) and the dashboard show (`whatsnew.latest`: the report's quote with the shared latest quote laid over it, `livequote`, or the
    newest `price_daily` close when that is newer), both with their dates (fix A: the newest `price_daily` close alone was days old: "newest prices
    from 18 Nov" while the site had 23 Nov);
  - FinLit Prism only when the earlier row had a score: read again as the member (`get_finlit_prism`, at most 10), so the plan is respected; a
    Silver member whose earlier answer was on Gold reads "FinLit Prism: not included in your plan now", never a change;
  - the company's news and results filings dated after the starting day and up to today (`whatsnew.filings`: one query on the public feed for
    every company), results first, at most 3.
  - A company with nothing new says so; one with no stored close says why.
- **Order.** The biggest price move first (fix A); new results, Prism moves and filings break ties. The first line says "Compared all N of your
  companies"; the 12 biggest are listed one by one and the rest summed up on one last line with their moves, so none is silently left out.
- **Prompt.** `<whats_new_for_you>` and one instruction, in the per-question note (the system prompt and the tool list stay byte for byte the same).
  No company card, no page company (the page is not named in the context line, since the member asked about all their companies), no
  `<since_last_asked>` and no `<member_relation>`. Example:

  ```
  <whats_new_for_you>
  Compared all 2 of your companies (1 on your Equity portfolio, 1 on watchlists only), the biggest price move first.
  - TCS (on your watchlist 'IT'), last 7 days, since 16 Nov 2026:
    - Price ₹3,000 → ₹3,150, +₹150 (+5%) (14 Nov 2026 → 22 Nov 2026)
    - New results filing: Financial results for the quarter (21 Nov 2026)
  - RELIANCE (you hold 40 shares; 100.0% of your Equity portfolio by value, close 22 Nov 2026), since your question of 21 Nov 2026, 8:54 pm IST:
    - Price ₹2,880 → ₹2,950, +₹70 (+2.4%) (20 Nov 2026 → 22 Nov 2026)
    - New filing: Outcome of board meeting (23 Nov 2026)
  </whats_new_for_you>
  [The member asked what is new in the companies they hold or watch. Answer from <whats_new_for_you>: first say how many of their companies were
  compared, as its first line says; lead with the biggest moves, in its order, one short line each with its dates; then one line for the companies
  with smaller or no moves. Every figure keeps its date. A company with no quantity saved is on their list: never say they hold it. Describe only,
  never advise: never say to buy, add, sell, trim, exit, hold or rebalance.]
  ```
- **Cache and memory.** Never read from or written to the 30-minute answer cache. The answer is kept as `mine:-:whatsnew` (subject kind `mine`,
  "Your holdings" in Chat History) with the figures it compared, so the next "what's new" starts from it. PR 1's and PR 4's advice checks apply.
- **Panel.** "What's new in my holdings?" is the first chip under "Try asking" for a signed-in member with written answers and questions left
  (`aiReady`); visitors and Basic do not see it. The `done` event links "Your Equity portfolio" first.
- Tests: `backend/tests/test_ask_whatsnew.py` (real Postgres and Redis), `frontend/src/components/AskWhatsNew349.test.tsx`.

## Follow-ups keep the earlier figures (task #349, PR 5, 23 Nov 2026)

Only the words of the last three exchanges go with a follow-up; the tool results did not, so "and its margins?" read everything again (the
company's three documents included) or lost the numbers.

- **The summary** (`ask/followup.py summary`, no model): from the tool results the answer read (the cards and documents read before the model,
  and the model's own rounds), per company (at most two): the price with its time, FinLit Prism with its date, every key ratio with its period
  (`keyMetrics` of the company card, `latest` of `get_ratios`), the 52-week range, the results filing and documents read with their filing dates;
  a header "<SYMBOL>, read <date>". At most 600 characters, cut at a whole figure. Example:
  `TCS, read 23 Nov 2026: price ₹2,460 (23 Nov 2026, 3:29 pm IST); FinLit Prism 71 Strong (20 Nov 2026); Market cap ₹8,92,474 crore (Today);
  P/E 16.65x (As of 20 Nov 2026); ... Operating margin 25.83% (TTM); ...; 52-week ₹1,976–₹3,336.70 (23 Nov 2026)`.
- **The round trip.** The `done` event carries it as `figures` (a cached answer too). The panel keeps it on the answer (`lib/askAi.ts safeFigures`:
  text of at most 600 characters; never shown) and sends it back with that answer's turn (`AskTurn.figures`). The server takes it only on an
  answer's turn, as plain text (tags and brackets removed, cut to 600, never refused: `api.Turn.figures`, `followup.clean`).
- **The note.** A follow-up whose earlier answers carry summaries gets them in the per-question note (never the system prompt; the system prompt and
  the tool list stay byte for byte the same):

  ```
  <figures_read>
  - TCS, read 23 Nov 2026: price ₹2,460 (23 Nov 2026, 3:29 pm IST); FinLit Prism 71 Strong (20 Nov 2026); ... ROE 43.37% (TTM); ...
  </figures_read>
  [<figures_read> holds the figures FinLit read for the earlier answers in this chat, each with its date. Answer a follow-up from them when they
  hold what is asked, with their dates; read again only what they lack.]
  ```
- **Fewer reads.** When the carried figures are about the same company and the follow-up names no document, the company's documents are not read
  again before the model (it may still read one itself); "what did management say on the call?" still reads the transcript first.
- A follow-up with no summary (an older panel, a listed answer, an answer that read no company figure), a first question, a visitor and Basic:
  the request is exactly as before (golden test).
- Tests: `backend/tests/test_ask_followup.py` (the scripted model answers "and its margins?" from the carried figures, with no new tool call),
  `frontend/src/components/AskFollowup349.test.tsx`.

## Sector Pulse and Sector Rotation (task #349, PR 5, 23 Nov 2026)

Sector questions went to the web. Two read-only tools (`backend/finlit/ask/sectors.py`) now read the site's own feeds in-process, as the member,
like every other tool: the routes decide what a plan sees (a locked field is null and `locked` names the plan; the tool says so in a note).

| Tool | Reads | Gives |
|---|---|---|
| `get_sector_pulse(show = sectors \| industries, slug?)` | `/api/sectors?show=`, `/api/sectors/{slug}?show=` | Every group: state, breadth (above the 9/20/50-day averages, of 100), its index against its 52-week high, the last thrust with its date, its Rotation box; the state meanings once; the groups with too few stocks. One group: state since when, meaning, the page's summary, breadth, counted and listed stocks, the ranked stocks on Silver (15, strongest 6 months first) |
| `get_sector_rotation(show, slug?)` | `/api/rotation?show=`, `/api/rotation/{slug}?show=` | Every group: box, weeks in it, rank and its 1- and 4-week change, points against the average industry, breadth; the groups that changed box this week; "what happened next" after each box (`what_next`: times entered, typical stay, where the stays went next, with the window's dates). One group: box since when, previous box, rank, best and worst rank of 26 weeks, the last 4 weeks, and what happened next after its own box |

- `show` defaults to `sectors` (NSE's 22 sectors, the pages' default once loaded); when the Sectors view is not loaded the tool reads Industries and
  says so. Every result carries the data's date (`20 Nov 2026`).
- `slug` may be a loose name: the address, then the name, then every word (its first 4 letters: "banking" finds Banks, "pharma" finds
  Pharmaceuticals & Biotechnology) starting a word of a group's name or, in the Sectors view, of an industry inside it ("cement" finds
  Construction Materials). Several matches ("IT", "auto" in the Industries view) are returned for the model to choose; none is guessed.
- The board fits one result: 38 industry groups in about 9,000 characters, 38 rotation rows with what happened next in about 10,600 (the cap is
  12,000; nothing is cut).
- A group's rotation box is kept with the answer's figures (`memory._sector_state`), so "since you last asked" can say when it moved.
- **Routing.** A question about sectors or industries in general ("which sectors are strong", "sector rotation kya hai", "banking sector breadth")
  is the kind `sectors` (`routing._SECTORS_Q`; not when a sector of `_SECTORS` is named, as those carry the tools already): the note with the
  question names `get_sector_pulse` and `get_sector_rotation` first, then NSE and the business press. A named sector ("pharma sector outlook")
  reads `get_sector_pulse`, `get_sector_rotation`, then `get_finance_framework`. The answer links "Sector Pulse" (`/sectors?show=...`) and "Sector
  Rotation" (`/sectors/rotation?show=...`).
- **The tool list changed once**, on purpose: two tools after the page tools. It is still one list for every question, member and plan (the
  byte-identity test now includes sector questions; `test_ask_sectors.TOOLS_SHA256` records the new hash). The system prompt is unchanged
  (`SYSTEM_SHA256`, the value of `main` before this PR): visitors, Basic and members with no history or links get the same prompts as before except
  for the two new tool definitions.
- Tests: `backend/tests/test_ask_sectors.py` on copies of the live feeds (`tests/fixtures/ask_sectors`, saved 23 Nov 2026 as a visitor).

## Fixes after the founder's signed-in Gold QA (task #349, 24 Nov 2026)

The model, the system prompt and the tool list are unchanged (the founder's choice on cost; the byte-identity tests still pass).

- **A. What's new reads every holding and the latest prices** (see "What's new for me" above): all companies, ranked by the size of the move,
  "Compared all N", the latest price as /holdings shows it. Tests: `test_ask_whatsnew.py` (45 made-up holdings, stale stored closes, the biggest
  mover far down the alphabet).
- **B. New chat.** A "New chat" button in the panel header (small window, phones and any width under 981px) and at the top of the full window's
  side menu: an empty thread; the earlier questions stay in Chat History. An answer still arriving never lands in the new thread.
- **C. The pinned company stays out of field answers.** `meta` carries `subject: {kind, id}` (company | economy | sector | market | fund | etf |
  mine | concept | general; `api.answer_subject` over `memory.topic_of`). A question about a field (`routing.off_company`: the economy, RBI, rates,
  inflation, sectors, the market, funds, rules, a term) asked with a company pinned is not about it unless it names it or points at it ("its",
  "this company", "here"), and does not inherit the conversation's company. The `relation` event is sent only for a company answer; a non-company
  answer links no `/stocks/` or `/prism/` page; the disclaimer follows the subject (`service.disclaimer_for`: the company one for a company, a
  describe-only line of its own for the economy, sectors, the market, funds and your holdings, a general one otherwise). The panel shows the pinned
  company's related questions only under an answer about that company, and never the company disclaimer under another subject.
- **D. Chat History labels by subject:** Economy, Sectors (or "Pharma and healthcare sector"), Market, Funds, Your holdings, a term, or the company
  symbol only for a company question. Rows kept before fix C (an RBI question stored as "company BSE") are shown by their field
  (`memory.shown_subject`); nothing stored is changed.
- **E. Nothing silently disappears.** Questions asked before the server kept them (23 Nov), and listed answers, live only in the browser's list;
  Chat History now shows them under the server's, marked "On this device", and Account > FinLit AI says how many. The side menu keeps the newest 5
  with "All your questions". Pruning was checked: 180 days, at most 200, newest kept.
- **F.** No "You hold" without a quantity (above); a source in square brackets anywhere in a line is drawn as a source (`AnswerText`).
- **G.** The side menu never scrolls sideways (its lists are one column the menu's width; long items end in an ellipsis with the whole question on
  hover); the financial year reads "FY26 (Apr ’25–Mar ’26)".
- **H.** On the company report, the six Prism dots wrap inside the name column (the technical S L under the four financial-health dots) instead of
  running under the price.
- **I.** The CPI quarter averages are calendar quarters ("2026 Q3" is Jul-Sep 2026, Q2 FY27); the model read "Q3 FY27". `macro.target_watch` adds
  each quarter's months and financial-year name, and `pages.target_watch_for_ai` gives the model only those (only complete quarters exist). Sector
  Pulse results name the averages in words (short, near, medium and long-term trend; never "50-day average"), and a Washout group is said in one
  consistent sentence: sold broadly in recent weeks, no broad rebound yet, and how many of every 100 stocks are back above their medium-term trend.
- Tests: `backend/tests/test_ask_349_fixes.py`, `test_ask_whatsnew.py`, `test_ask_sectors.py`, `test_ask_holdings.py`;
  `frontend/src/components/AskFixes349.test.tsx`, `askMemory349.test.tsx`.

## One date per event (task #867 point 6, 20 Dec 2026)

An answer dated the RBI's rate rise 5 Dec 2026; the Banks report dated it 4 Dec 2026. The MPC's resolution (2 to 4 Dec 2026,
rbi.org.in press release 64116) dates it 4 Dec. FinLit's India economy data held 5 Dec: the nightly job records a new repo rate on the day it
first sees it on rbi.org.in (`macro_meta` `repo_live`), the day after an evening announcement. Now:

- `backend/finlit/data/repo_decisions.json` records the 4 Dec 2026 rise (to 6.00%, +50 bp) with the RBI's date and link.
- `macro.with_live`: a detected change of the same rate up to 7 days after a recorded decision is that decision, so the recorded one (the RBI's
  date) replaces it on the India economy page (`/api/macro`: the repo card's last decision, the decision list, the repo series) and so in FinLit
  AI. A change not yet recorded is still shown, dated the day it was first seen. Decisions dated after the run's day are not used.
- The instructions: one date per event, from one source: a decision, result or policy move is dated as its own official statement dates it,
  and given that one date everywhere in the answer.
- Tests: `backend/tests/test_macro_one_date_867.py`.

## Two engines: Claude and ChatGPT (the founder, 3 Dec 2026)

The founder asked for a Console button to try ChatGPT (Luna) beside Claude. **Console > FinLit AI > engine** (`components/admin/AskEngine.tsx`,
`GET/PUT /api/admin/ask-engine`, table `ask_engine`, migration 164) chooses who answers members' questions:

| Choice | What members get |
|---|---|
| Claude only (default) | Every answer by Claude (`ASK_MODEL`), as before. |
| ChatGPT only | Every answer by ChatGPT (the Console's model, else `ASK_OPENAI_MODEL`, else `gpt-6-luna`). |
| Both | A share of members (0 to 100%, default 50%) on ChatGPT, the rest on Claude. Each member always gets the same engine (a hash of the member id), so their answers stay consistent. |

- **Same rules for both.** ChatGPT gets the same system prompt, the same FinLit tools (company, funds, pages, finance reference, question memory)
  and the same data; its answer goes through the same no-advice check, the same "cut short" and "stopped early" notes, the same cache and the same
  allowance. The engine code is `backend/finlit/ask/openai_engine.py` (OpenAI's Responses API, `store=False`: nothing is kept at OpenAI) and the
  switch is `backend/finlit/ask/engine.py`.
- **Stand-in.** With "If one engine fails, the other answers" on (default), a provider error before any answer text reaches the member lets the
  other engine answer ("Answering another way"). An engine without its key is never chosen; without `OPENAI_API_KEY` the Console refuses ChatGPT
  and Both (409) and says what to set.
- **Comparing them.** The answer check (Console > FinLit AI) has an "Answered by" choice: the same 48 questions run on either engine, and the card
  shows Claude against ChatGPT (latest finished run of each, per answer style). The grade is always by Claude, so read a few answers side by side
  as well. Thumbs votes on Ask answers keep the engine (`ai_feedback.engine`; the admin list returns totals `byEngine`). Today's questions,
  tokens and estimated cost per engine are on the engine card (Redis `ask:usage:YYYY-MM-DD:claude|openai`, plus `model:<id>` counts).
- **Administrators** may send `engine` with a question (`/api/ask`) to try one engine; members cannot.
- **Prices** (per million tokens, input / cached / output, 3 Dec 2026): `claude-haiku-5-5` and `gpt-6-luna` both $0.10 / $0.01 / $0.50;
  `gpt-5.6-luna` $0.20 / $0.02 / $1.20; `claude-sonnet-5-5` $2 / $0.10 / $10; `claude-opus-5-5` $4 / $0.20 / $20. A web search is $10 per 1,000 on both. The tables are in `engine.py` (`CLAUDE_MODELS`, `OPENAI_MODELS`).
- **Claude model (the founder, 5 Dec 2026).** The engine card's "Claude model" picks `claude-haiku-5-5`, `claude-sonnet-5-5` or `claude-opus-5-5`
  (column `ask_engine.claude_model`, migration 168; empty = the server's `ASK_MODEL`). It applies within a minute to members' answers and to the
  call summaries (`concall/api.py`, which also store the model that wrote each one). Per token, Sonnet costs 20 times Haiku and Opus 40 times;
  the card shows each model's price and today's cost per question. The answer cache is per model, so a change never serves another model's answer.
  The call summaries ask at effort medium (Haiku's own default), so Sonnet's or Opus's thinking does not take the summary's room.
- **Before members get ChatGPT:** the privacy policy must name OpenAI as a processor of questions (the team's step), and the landing copy that says
  answers are by Claude must be changed if ChatGPT answers members.
- Tests: `backend/tests/test_ask_engine.py`, `frontend/src/components/admin/AskEngine.test.tsx`, `AnswerCheck.test.tsx`,
  `frontend/src/components/aiFeedbackEngine.test.tsx`.

## Three engines: Perplexity, the split, routes, budgets and the cost table (the owner, 7 Dec 2026)

The owner: "i have to also check the perpexility in our AI so we can check if it can work more better ... put option in backend of switching and
multipl model working ... also its cost monitoring table" and "that should also work on our rules which are set over others".

- **Perplexity under FinLit's rules** (`ask/perplexity_engine.py`). Perplexity's Agent API (`https://api.perplexity.ai/v1`, the `/responses` alias;
  its older Sonar chat API ended on 27 Sep 2026) takes the Responses format, so the ChatGPT engine's loop (`ask/openai_engine.py`) writes its
  answers too, with a `Flavour` for what is Perplexity's own. The instructions (`service.SYSTEM`), the note with the question, FinLit's tools run as
  the member, the limits, the no-advice check and the markers are the same, and so is everything `ask/api.py` does after the answer (growth and
  "not disclosed" checks, links, the answer shape, comparison tables). Its own: the address and key, its web search (Indian results first, 8
  results, $2.50 per 1,000), the exact price it reports per request (`usage.cost.total_cost`), the raw event stream, settings it may refuse
  (dropped once and asked again), and a model that takes no custom tools answering from what FinLit read before the model and the web. Its models
  in the Console: `perplexity/sonar` (default) and other companies' models Perplexity serves through the same key. Nothing is stored there.
- **The switch** (`ask/engine.py`, migration 194). Modes: Claude, ChatGPT or Perplexity only; **split** (shares per engine, each member kept on
  one engine by a hash of their id; the older "both" reads as a split); **route** (the engine by `routing.classify`'s kind of question, with a
  default; suggested: news, economy and rules to Perplexity, the rest to Claude). The **fallback order** names who stands in, in turn, when an
  engine fails before any word reached the member. A **daily budget** (US dollars, India time) per engine: at its cap the engine is skipped until
  midnight; when every engine with a key is at its cap, members' answers come from FinLit's own data without a model until midnight (a hard
  cap since W1, 25 Dec 2026: `engine.capped`, reason "budget"; docs/finlit-ai/ANSWER-PIPELINE.md section 7). Never an engine without its key. Saved by administrators only,
  checked first (shares add up to 100%, known models and kinds, keys set), audited.
- **The cost table** (`ask_cost_log`, Console > FinLit AI > Cost). One row per answer written fresh for a member: engine, model, the engine that
  failed first, the kind of question, tokens, web searches, the cost (Perplexity's own price; Claude's and ChatGPT's from the price lists),
  seconds, how it ended. No question text. The card shows today, 7 days, the month and its projection, each engine side by side (per answer,
  thumbs up, stand-ins, budget), day by day with the model, by kind of question, the members who cost the most, and a CSV. `GET
  /api/admin/ask-engine/costs?days=N` and `/costs.csv` give the same. The daily Redis counters (`ask:usage:<day>:<engine>`) gain `spent_micro`,
  which the budgets read.
- **The Answer check** asks Perplexity too (graded by Claude) and compares it with Claude on the same questions; members' thumbs keep
  `perplexity` as the engine. The Global Desk router (`finlit/ai/providers.py`) lists Perplexity, switched off, for public text only.
- **Owner step**: add `PERPLEXITY_API_KEY` to `/opt/finlit/.env.aws` (never in code or chat) and restart the API; then choose Perplexity in the
  Console. Tests: `backend/tests/test_ask_perplexity.py`, `frontend/src/components/admin/AskEngine.test.tsx`, `AskCost.test.tsx`.
- **The background features' cost table** (`ai_cost_log`, migration 244, `backend/finlit/ai/costlog.py`; 12 Dec 2026). The concall AI summary, the
  portfolio AI summary and the document search used to throw away the token counts each reply carries, so an audit of AI costs could only say
  "not recorded" for them. Each paid call they make now writes one row: the feature (`concall-summary`, `portfolio-summary`, `doc-embed`,
  `doc-query`, `doc-search-test`), the provider and model, the tokens, and the dollars (Perplexity's own price when it gives one, marked exact;
  otherwise the tokens times the price list above, and $0.02 per million tokens for `pplx-embed-v2-context-0.6b`). A summary cut off and asked
  again writes two rows. These calls are kept apart from `ask_cost_log`, whose rows count FinLit AI's answers and feed its daily budgets. A row
  that cannot be written never breaks the feature. Read: `GET /api/admin/ai-costs?days=30` (administrators): calls, cost and cost per call per
  feature, and by day and model. No member, question or document text is kept. The portfolio summary now also says which model wrote it (`model`,
  when `wording` is `model`). Tests: `backend/tests/test_ai_costlog.py`.

## Answering levels: complete answers, no 200-word cap (task #613, the owner, 7 Dec 2026)

The owner: "remove the limit of answer content as in answers everything is not covered, think more how answer can be more best as multibag gives
best answers and have proper strategies of answering level". Three things kept answers short or incomplete: the instructions capped every answer at
about 200 words in 2 to 4 sections of 1 to 3 twenty-word points ("say less rather than stop half-way"); the model's deadline (40 s, 80 s heavy) cut an
answer while it was being written; and the panel stopped every answer at 120 s.

- **Levels** (`ask/depth.py`): brief (a figure, a definition, a how-to, a greeting: one to four sentences), standard (a focused question: a lead
  line, then as many numbered sections as it needs, usually 3 to 6, 2 to 5 points each, about 250 to 600 words) and deep (an analysis, a company's
  health or outlook, several companies or periods, a bridge, or detail asked for, in English or Hinglish: key takeaways, then complete sections
  with tables for figures over several periods, about 600 to 1,500 words). Every level says first: list every part asked and answer each, or say
  it is not available and why; never drop a part to keep it short. The level goes in the note with the question (never in the cached prompt).
- **Strategy per level**: deep reads like a heavy question (7 tool rounds, 80 s of reading), thinks at medium effort at least, and gets 14,000
  tokens of room (standard 8,000, brief the server's). The per-kind shapes (`blueprints.py`) and the comparison note (`qbank.py`) take the level.
- **Writing is never cut**: the deadline bounds reading; an answer already being written may finish up to the level's limit (60 / 110 / 170 s),
  as long as words keep coming (`service.bounded`; a stream silent for 12 s is still stopped). Both engines' loops use it. The panel waits 120 s
  for the first word and up to 240 s once the answer is being written (`askAi.WRITING_TIMEOUT_MS`).
- **The member's choice**: the panel's Answer: Auto / Brief / Detailed (remembered on the device; Auto lets the question decide) and "Go deeper"
  under a Brief or Standard answer (the same question again at Detailed, with the answer so far; it uses one written answer). The choice is part
  of the cache key (Auto keeps the old key). A Detailed answer's "Key takeaways" is drawn as its own highlighted box.
- **Checks**: `shape.problems` and the Answer check judge an answer against its own level (the "done" event carries `level`). The old caps (200
  words, 4 sections, 20-word points) are gone. Follow-ups keep up to 6,000 characters of each earlier answer.
- Tests: `backend/tests/test_ask_613.py`, `frontend/src/components/AskDepth613.test.tsx`, `src/lib/askAi349.test.ts`.

## Search every company document by keywords and meaning (task #615, the owner, 7 Dec 2026)

The owner: "see as multibag has its proper strategies ... what about multibag strategies". Multibagg answers from passages found across all of a
company's documents (dense and BM25 search, fused, page-cited); FinLit AI read at most three whole documents a question.

- **Passages** (`ask/passages.py`, migration 195 `doc_passages`): every page of every kept document (`document_pages`: 8 quarters of results
  filings, presentations and transcripts, the two newest annual reports), a long page in parts at paragraph breaks; made the moment a document is
  kept (`docstore.put_pages`) and by the `doc-index` job for the rest. A passage goes when its document is pruned.
- **Keywords**: Postgres full text; the passages holding any of the question's words, scored by the rarity of each word (BM25's idf, Multibagg's
  lesson: without it "quarter" weighs as much as "GNPA"), a passage holding them all first.
- **Meaning**: Perplexity's contextual embeddings (`pplx-embed-v2-context-0.6b`, each passage embedded in its document's context, 1,024 signed
  bytes, $0.02 per million tokens) filled by the `doc-index` job (hourly, resumable), the question embedded as a query; cosine in numpy over the
  company's passages. Without `PERPLEXITY_API_KEY` keywords answer alone.
- **Fusion and pages**: the best 30 of each, reciprocal rank fusion, grouped by page; the best pages whole (a table stays whole) with document,
  date, page, link and what found them.
- **The tool** `search_documents(query, symbol | symbols, document, since, limit)`: first for anything a company said or disclosed; then
  `read_company_document` for a whole document. "Read on FinLit" links the Documents page.
- **The retrieval test** (`python -m finlit.worker eval-doc-search --sample 60`): Multibagg's page-hit test: pages a sixth, a half and five sixths
  into each document, a question each page answers written by Claude, then how often the search returns that page first and within 6, by kind
  of document, with keywords alone and with meaning (Multibagg reports 56% page accuracy at 30).
- Tests: `backend/tests/test_ask_615.py`.

## The metadata-first document funnel (task #618, the owner, 7 Dec 2026)

The owner: "search the financial document funnel from web it can help a lot set it with ours ... make all everything perfect combinely". The
research (Multibagg's engineering notes, the financial-RAG papers) agrees: narrow to the right documents by their metadata BEFORE searching text,
so a page from the wrong quarter or the wrong company never reaches an answer.

- **Reading the question** (`ask/funnel.py`, pure, tested): the company (an NSE symbol as a word, or the filed name: "HDFC Bank", "Larsen &
  Toubro" / "Larsen and Toubro"; never a finance acronym such as EPS or PAT, never a plain word such as "reliance on debt"), the kind of document
  (concall / earnings call / transcript, presentation / deck, annual report / AR, results filing, investor day) and the period in the Indian fiscal
  year (Q2 FY27, Q2FY27, 2QFY27, "second quarter of FY 2026-27", H1 FY27, FY26, 2025-26) or "latest" / "last quarter" / "most recent".
- **A period is a filing window**: a quarter's documents are filed within 80 days of its end (95 for the fourth quarter), a year's documents from
  its second quarter to its annual report (about 200 days after the year ends); the annual report OF a year is the one filed after it ends.
  "Latest" is the newest document of each company and kind (Multibagg's latest-document-per-group).
- **What the model passes wins** (`symbol`, `symbols`, `document`, `period`, `since`); what it leaves out is read from the query.
- **Widening**: when nothing matches, the period is dropped, then the kind of document; never the company. The tool returns `narrowedBy`
  (companies, document, period, filing window, latest only, where each came from, what was widened) and, when it widened, a note that the pages
  are from other documents and must never be presented as the period asked.
- **The retrieval test** gains a `funnel` mode: the company (and any kind or period) read from the generated question, nothing given.
- Tests: `backend/tests/test_ask_618.py`.

## A page-cited article for every company document (task #620, the owner, 7 Dec 2026)

The owner: "read this very deep and briefly and understand deeply how its working" (Multibagg's "LLM articles from long documents") and "what
about multibagg next steps". Multibagg writes, once per document when it arrives, a structured article from a long filing, every line tied to its
page, and answers from those articles.

- **Written once per document** (`ask/articles.py`, migration 197 `doc_articles`, the `doc-articles` job): fixed sections by the kind of
  document (SECTIONS: a results filing's headline figures, segments, one-offs, balance sheet, auditor and board decisions; a call transcript's
  guidance, demand, margins, capex, segments, notable questions and risks; a presentation's highlights, figures, KPIs, guidance and strategy; an
  annual report's businesses, figures, strategy, risks, related parties, contingent liabilities, auditor and governance). A long document gives
  the writer its first three pages and then its most informative pages (figures and reporting words), in page order, up to about 40,000 tokens.
- **Checked before it is kept**: every point's word-for-word quote must be on its page (the company brief's normalising: quotes, dashes, spaces
  inside numbers); a quote on another page moves the point there; a quote on no page drops the point; every figure the point states must be
  printed on its page (a figure the model worked out or misread is dropped: numeric verification at write time); advice words drop the point.
  What was kept, moved and dropped (and why) is in `checks`.
- **Cost and caps**: the newest documents first; `DOC_ARTICLES_PER_DAY` (600; about $0.004 an article on the first live run, 8 Dec 2026) and `DOC_ARTICLES_USD_PER_DAY` ($5) a day (IST); a reply cut off by the output limit (16,000) keeps its whole points, each checked; why an article failed is counted in the run record (`/api/mf/status`, `run:write-doc-articles`); the cost of
  each article kept (`cost_micro`); `DOC_ARTICLE_MODEL` changes the writer; without `ANTHROPIC_API_KEY` nothing is written.
- **FinLit AI reads them first**: `search_documents` returns `articles`, the checked article of the (up to two) documents its best pages come
  from, as section, point and page; the model cites a point like a page.
- **The same evening (task #768, plan C2)**: the `filing-day` job (`finlit/filingday.py`, docs/JOBS.md) reads a new results filing, presentation or transcript of the 500 largest companies as soon as FinLit stores it (outside market hours), and asks this writer for its article at once (`articles.run(links=...)`, the same caps), so FinLit AI can cite it the same evening; its industry's Learn "What changed" gets a line too.
- Tests: `backend/tests/test_ask_620.py`, `backend/tests/test_filing_day_768.py`.

## The best pages re-ranked by a reader (task #622, the owner, 7 Dec 2026)

The owner: "search the financial document funnel ... github libraries ... try them and make all everything perfect combinely" and "what about
multibagg next steps". Multibagg's next step after hybrid search: the top candidates are re-ranked by a model that reads the question and each
candidate together, before the answering model sees them. Keyword and meaning search fused is a good guess but only a guess: a contents page holds
every word of the question, and the page that answers can sit tenth.

- **How** (`ask/rerank.py`): `search()` keeps up to 30 pages of the fused order (instead of k), cuts each to the 900-character window holding most
  of the question's words, and asks a small reader (Claude Haiku: the key FinLit already has; no new provider, no new secret; chosen over Cohere,
  Voyage or Jina rerank, which each need a new key) for the numbers of the excerpts that answer, best first. Those pages come first, every other
  page after them in the fused order (nothing is dropped); the best k go on, each page whole, with `fusedRank` (where the fused search had put it).
  The excerpts are tagged data the reader is told never to obey; a page cannot close its tag.
- **Never in the way**: without `ANTHROPIC_API_KEY`, with `DOC_RERANK=off`, with fewer than two pages, or when the reader fails, is later than 10
  seconds or replies without a ranking, the fused order stands; the search returns `reranked` saying whether it was used and why not.
- **Cost**: about 8,000 tokens in and 40 out, about $0.001 a search; counted per day in Redis (`ask:usage:<day>:rerank`: calls, tokens,
  `spent_micro`). `DOC_RERANK_MODEL` changes the reader.
- **The retrieval test** gains a `reranked` mode (the funnel, then the reader), to set against `funnel`.
- Tests: `backend/tests/test_ask_622.py`.

## The retrieval test every week (task #623, the owner, 7 Dec 2026)

The retrieval test (#615; Multibagg's "page hit", 56% on their first try) could only be run by hand on the server. The `doc-search-test` job
(docs/JOBS.md) now runs it every Sunday, and once at once after it ships:

- **A frozen question set**: 60 questions, each written once for one sampled page and kept (`mf_meta` `doc-search-testset`), so one week's
  numbers compare with the last; a question whose page was pruned is replaced. Pages are sampled from passages that have their meaning when any
  has it, so the test measures the search and not how far the embedding job has got (`coverage` beside the numbers says that).
- **Every mode**: keywords alone, keywords and meaning, the funnel (company, kind and period read from the question, nothing given) and the
  funnel re-ranked by the reader (#622); first and within six, by kind of document. The question's meaning is fetched once for all modes.
- **Where**: `/api/mf/status`, `run:eval-doc-search` (`summary`, `byKind`, `previous`, `coverage`); the last 26 runs in `mf_meta`
  `doc-search-history`. By hand on the server: `python -m finlit.worker eval-doc-search --sample 60`.
- Tests: `backend/tests/test_ask_623.py`.

## Our own vectors (task #759, FinLit AI plan B1, the owner, 18 Dec 2026)

The owner: "we have to make a proper RAG pipeline and put all this data in vectors, as after preparing all these documents we will be removing
the API AI dependencies and will make our own AI system". B1 of `docs/finlit-ai/PLAN.md`: the meaning of every filing passage and every Learn
section made on our own server, so the search no longer needs Perplexity.

- **The model**: the one already in the image for the Global Desk's stories (task #587): BAAI/bge-small-en-v1.5, int8 ONNX, 34 MB, pinned
  revision, made at image build by `scripts/export_embed_model.py`. Read with onnxruntime alone, one thread (`ask/ownvec.py`).
- **Measured on 18 Dec 2026** with that file: loaded, the process holds 121 MB (41 before); a question takes 8 ms; a 512-token window about
  263 ms; 312 MB at the peak in batches of 4 (587 MB in batches of 8). The server had 122 MB free and 2 GB of swap in use that hour (task #542),
  so the vectors are made by the `own-embed` job in the jobs container, in the night shift, under the memory gate, and the job stops by itself when
  the host's free memory stays below `OWN_EMBED_MIN_FREE_MB` (300). The website never loads the model in this step.
- **What is kept** (`own_vectors`, migration 249): one row per window of 512 tokens (64 shared with the next, at most 6 a text), each window
  starting with the text's context line (company, kind of document, date and page; or the Learn doc, view and section), 384 signed bytes a
  window (Perplexity's: 1,024). A text scores by its best window. Since task #760 the Learn texts are the pieces (`ai_piece`, below), each made
  again when the loader rewrites it (its `embed_sha`); rows whose text is gone are removed.
- **The search**: `passages.search(..., own_qv=, own_model=)` and `funnel_search` take our question vector (the model's own retrieval instruction
  before the question) in place of Perplexity's; keywords and the re-ranker are unchanged.
- **Measured before it is used**: the weekly retrieval test (#623) now also runs `own`, `own-funnel` and `own-reranked` on the same frozen
  questions, with `ownCoverage`; the job makes the test's pages first, so the two compare on the same pages within the first night.
- **What is not done yet (B1b)**: the live answers still use Perplexity's vectors. They switch to ours when the weekly test shows ours find the
  page as often (two weeks in a row), and when the website has the memory to hold the model for questions (about 80 MB a process, two
  processes; the 4 GB server, or a measured headroom). A first sign: on a direct question ("What is the gross NPA of HDFC Bank?") the model found
  the asset-quality page (0.74 against 0.62); on a loose paraphrase ("how much of the bank's lending has gone bad?") it put the branch page
  first (0.60 against 0.57). The test, not one example, decides.
- Tests: `backend/tests/test_ownvec_759.py`.

## Better pieces: the Learn docs cut at their sub-headings and searched with the filings (task #760, FinLit AI plan B2)

B2 of `docs/finlit-ai/PLAN.md`: "long sections split at sub-headings (each company snapshot, each risk, each driver its own piece), with doc,
section, as-of date and access in each piece; the Learn docs join the same search as the filings".

- **Why**: FinLit AI read the Learn docs only through `/api/learn/ai`, which gave the doc's Quick view, at most 220 words a section. The Full
  reports, the five deep reports among them (task #754, 7,000 words each), never reached it: a company snapshot 14th in a 1,555-word section, or
  the fourth risk, could not be read. There was no search across docs, and no meaning search at all.
- **The cut** (`learn/chunker.pieces`, measured over all 590 views): each `<h3>`/`<h4>` part and each drop-down (a company profile, a question
  and its answer) is a piece; a part shorter than 20 words joins the next (its heading kept in bold in the text); a part longer than 320 words
  is cut between paragraphs into runs of about 220; a table of more than 12 rows is cut every 12 rows with its header row again (the section
  chunks kept only 40 rows of a table; the pieces keep every row). 9,164 sections give 12,921 pieces, median 58 words, 99% under 320. A test
  checks over the whole library that every word and every table row of every section is in its pieces.
- **What is kept** (`ai_piece`, migration 250, written by the loader with the chunks, in the same transaction and with the same page version):
  doc, view, section, heading, access, as-of date, text, table rows, the NSE symbols the piece links to, the words to search (heading weight A,
  text B, table rows C) and `embed_sha`. 22 MB for the whole library (measured locally, compacted).
- **The search** (`learn/search.py`): three ranked lists fused by reciprocal rank, as the filing search does: keywords (any of the question's
  words, english stemming), companies (the pieces linked to a company the question names by symbol, or by name: "Maruti", "Divi's
  Laboratories"; a one-word name counts only written with a capital), and our own vectors when a question vector is given. At most two
  pieces of one section. Only what the member's plan opens (signed out and Free: the free sections; Gold and Platinum: all).
- **Where FinLit AI reads it**: `/api/learn/ai` adds the best pieces of the doc, Full report included, to its sections (and searches every doc
  when none is named); `/api/learn/pieces` searches every doc (or one, or by company); `search_documents` returns the three best pieces as
  `learn`, after the filing pages, with a note to cite them as FinLit Learn and never as a filing. The answer's "Read on FinLit" chips open the
  piece's section; that chip memory is shared within a process, so it keeps a paid piece only as its doc and section (the locked stub every
  plan sees), never its heading.
- **Our vectors of the pieces**: the `own-embed` job (B1) embeds the pieces with the context line "FinLit Learn: doc › section › heading", at
  most half of each run while filing passages wait. The website makes a question vector only with `OWN_QUERY_VECTORS=on` (off: the model would
  add about 80 MB to each website process on the 2 GB server). The route that fits the current server is one shared int8 model loaded once
  for all workers (task #898; see task #808 below). Until then the website searches the pieces by keywords and companies, and the measurement
  below shows both.
- **Measured** (`backend/scripts/learn_piece_eval.py`, 169 questions: 36 in an investor's own words about the five deep reports, written so
  they do not repeat the headings, and one about each company profile of the deep reports and 60 of the other Full reports; a question counts
  when ten words from inside its answer's piece are in what FinLit AI reads):
  measured 18 Dec 2026 on a copy of the library loaded locally, with the image's model:

  | How FinLit AI reads the Learn docs | Answer reached | Investor questions (36) | Company questions (133) | Words read a question |
  |---|---|---|---|---|
  | Today: `/api/learn/ai` on the right doc (handed it by the test) | 0 of 169 | 0 | 0 | 351 |
  | Whole sections (`ai_chunk`), the best 3 by the same keywords | 47 (28%) | 6 | 41 | 2,101 |
  | Pieces, keywords and companies (the website now) | 157 (93%) | 24 | 133 | 743 |
  | Pieces, keywords, companies and our vectors | 159 (94%) | 27 | 132 | 694 |

  The nine investor questions still missed are loose paraphrases ("Why was HDFC Bank's earnings growth sluggish?" for the FAQ "Why did HDFC
  Bank's profit grow slowly?"); the company's snapshot comes back for most of them instead. Making our vectors of all 12,921 pieces took
  559 s (43 ms a piece, 13,277 windows); a search takes 15 to 60 ms by keywords.
- Tests: `backend/tests/test_learn_760_pieces.py` (and `test_ownvec_759.py` for the vectors of the pieces).

## Industry KPIs from filings (task #763, FinLit AI plan A2)

A2 of `docs/finlit-ai/PLAN.md`: "per industry, the measures that matter, read from every results filing and presentation by the article writer
(#620) and checked on their page ... plus cash flow, capex and net debt in rupees for all. Stored as a table by company, quarter and measure, with
its page."

- **The measures** (`ask/kpis.py MEASURES`): banks (deposits, advances, CASA, GNPA, NNPA, NIM, PCR, credit cost, CAR); cement (sales volume,
  capacity, EBITDA per tonne, realisation); IT (constant-currency growth, deal wins, headcount, attrition, utilisation, revenue shares of North
  America, Europe and India); pharma (US and India revenue, R&D spend and its share of revenue, ANDAs filed and pending); autos (vehicles sold in
  all and by segment, exports, average selling price, EV share); and for every company cash flow from operations, capex and net debt, in crore.
  A company's industry is NSE's (`company_classification.industry`): Banks, Cement & Cement Products, IT - Software, Pharmaceuticals &
  Biotechnology, Automobiles (the five industries of the deep-report pilot).
- **From filings** (job `doc-kpis`, newest first, at most 250 documents and $1.50 a day): each kept results filing, presentation and call
  transcript of those companies is read with the article writer's page choice (the KPI pages first, about 24,000 tokens) for its industry's
  measures. A value is kept only when its word-for-word quote is on its page (a quote on another page moves it there), its figure is printed
  on that page and in the quote, its measure is its industry's, its unit is one the measure takes (lakh and billion become crore, bps become %,
  lakh units become units), and its period is named ("Q2 FY27", "quarter ended September 30, 2026", "H1 FY27", "FY26") and falls before the
  filing. A balance on 31 March is labelled with its quarter (Q4 FY26), so one balance is never listed twice. What is dropped is counted per
  document, by reason (`doc_kpi_reads.checks`). The model is never asked to work anything out.
- **From the statements**: cash flow from operations, capex (as a positive amount) and net debt (borrowings less cash) of every company for each
  year of its stored yearly statements, made once a day with no model and no cost; a year missing a figure is left out.
- **One value a period**: a results filing before a presentation before a call transcript before the statements, then the newest.
- **Where it is read**: `search_documents` adds the KPIs of the (at most two) companies its best pages come from; `/api/learn/ai` adds the
  industry's table (25 companies, each measure's latest value) to an industry doc's read; each value reads "34.1% (Q2 FY27) [Investor
  presentation, 2026-10-18, p.2]", so FinLit AI cites it like a page and the figure check (task #762) finds it.
  `/api/kpis/company/<symbol>` and `/api/kpis/industry/<key>` (signed-in members, the same for every plan) give the full rows with the document
  and page; Console > FinLit AI shows the coverage (`/api/admin/kpis/coverage`).
- **Decision** (task #763): the KPIs are read in their own pass, not inside the article writer's prompt. Folding them in would rewrite all 5,715
  articles (the prompt version changes) to add figures that only the five industries need, and would mix two checks in one reply. The pass
  uses the article writer's page reading, quote and figure checks, and its daily-cap pattern.
- Tests: `backend/tests/test_kpis_763.py`, `frontend/src/components/admin/KpiCoverage.test.tsx`.
## Every figure checked against what the answer read (task #762, FinLit AI plan B4)

B4 of `docs/finlit-ai/PLAN.md`: "the answer's figures traced to the tool results and documents of that answer (the audit's method, live); an
untraced figure is removed or the answer held, and each figure carries a "verified" mark that opens its source".

- **What is checked** (`ask/figcheck.py`, run in `ask/api.py figure_check` once the answer is final): every figure the answer states, as written
  with its unit ("41.2%", "₹2,40,893 Cr", "18.3x", "₹2.4 lakh crore", "25 bps"). A year, a quarter or year name (Q2, FY26), a date (17 Dec), a
  list number, a lone digit, a name (5G, 2W) and anything inside a link are not figures. Each is looked for in the tool results of the same
  answer (`memory.tool_results_of`: the company cards read first, the reads made before the model and every round of the model's own, the
  document pieces of `search_documents` included).
- **Found** means one number read, in a scale of the figure's own unit, rounds or cuts to the figure as written: a percent as read or as a
  fraction (x100), crore as read or from rupees or lakh crore, lakh crore from crore or rupees, a multiple only as read, a plain ratio as read or
  x100 or /100. Only the unit's own scales are tried, so a figure is not found by chance in a large read (240 KB of random numbers: 0 of 41
  random figures found, 25 ms, 2.4 MB at most; with every scale for every figure it was 40 of 41).
- **A date or a clock time in a read is never a source** (21 Dec 2026): a read's dates and stamps ("2026-12-21T17:13:37.5+00:00", "15:59:02+05:30",
  "09:15") are set aside before its numbers are read. A company card stamps the time it was read, so an answer's "37.5%" was "found" in a stamp
  whose seconds read 37.5 and its point was not cut (the CI test of the cut failed now and then, by the clock). The figures beside a date are read
  as before (`test_a_date_or_a_clock_time_in_a_read_is_never_where_a_figure_is_found`).
- **What the member sees** (`components/AskFigureCheck.tsx`, under the answer, before "Go deeper"): "12 of 14 figures found in the data FinLit
  read for this answer", opening to each figure with a mark: found, with the FinLit page of the read it was found in (the same page as the
  "Read on FinLit" chips), or "not found in what FinLit read (worked out from those figures, rounded another way, or from the web)". A figure
  is never called wrong: a growth rate or a sum the answer worked out is not in the reads, and says so. Kept with the cached answer.
- **Leaving out** (switch "ask_figure_check_hold", Console > Data health > Features; **off**): a point ("- ..." or "1. ...") with a figure not
  found is taken out, with the line "1 point left out: its figure could not be found in what FinLit read for this answer." The lead line and
  table rows are never cut. Off because the model's own arithmetic (a growth rate from two years' figures) is right more often than not, and
  cutting it would remove good points; the daily counts show how often that happens before it is switched on.
- **Counted** (Redis `ask:figcheck:<IST day>`, 120 days): answers, figures, found, notFound and cut, for every fresh answer; a cached answer and
  an administrator's test question (`check`, which shows the check in its done event) are not counted, and nothing is ever cut in a test question.
- **Decision on the "verified" mark** (task #762): each figure's mark is in the list under the answer, not beside the figure inside the text:
  an answer of 14 figures with a mark and a link after each would be hard to read on a phone, and the list says the same with the page.
- Never breaks an answer: a check that fails is logged and the answer is shown without the line.
- Tests: `backend/tests/test_ask_figcheck_762.py`, `frontend/src/components/AskFigureCheck.test.tsx`.

## FinLit AI reads every FinLit page (task #614, the owner, 7 Dec 2026)

The owner: "our finlit AI not covering lot of pages on our website also as i tested now it didn't even read result page ... please solve these kind
of issues on very high level". The audit: 232 of the 257 data routes the website's pages read were read by no FinLit AI tool (tools had been added
by hand, a few pages at a time); the results tools read `/api/results/quarter` without the calendar or the day's declared results, and no question
was pointed to them.

- **One registry** (`ask/site_pages.py`): 34 pages (results calendar, latest results, markets, index valuations, global markets, commodities, FII
  and DII, deals, IPOs and GMP, options, the trading lab, a sector's page, the sector map, macro outlook, the world desk, the news journal,
  concalls, a company's brief, ownership, screens and leadership, timeline, Stress Lab, DCF, Prism history, technicals, Discovery, tracked
  superinvestors, ready-made screens, the classification, funds, fund scores, fund insights, SIP Pulse, fund compare, ETFs, ETF against index
  fund), each with what it shows, the website routes it reads, its link and the words that point to it.
- **One tool, `read_finlit_page(page, symbol, id, query, date, verdict)`**: reads a page's routes as the member (the plan decides, as on the page),
  makes big answers small, passes on a plan lock, says what was not read without a symbol or id, and links the page ("Read on FinLit").
- **The page the member asked from**: the panel sends `page` (location.pathname); the note names it, and a question about it ("these results",
  "this IPO", or a short question) reads it before the model starts. The address is part of the cache key.
- **Pages for the question**: the note names the registry pages whose words the question uses (results, GMP, concall, bulk deals, gold ...),
  to read before the web; the instructions say so too.
- **For good** (`tests/test_ask_614.py`): every page of the website (App.tsx) is read by a registry page or another tool, or is in `NOT_READ`
  with its reason; every route a page reads is a real API route; every page is read through the real routes as a Gold member without a refused
  request (the test caught the quarter format of the latest results page).

## The correctness test (task #617, the owner, 7 Dec 2026)

Multibagg runs a weekly test against a fixed hand-checked set; FinLit's Answer check scored the shape and the wording, not whether an answer is right.
Two sets in Console > FinLit AI > Answer check now score correctness (`ask/factcheck.py`, migration 196):

- **Correctness: FinLit's own figures** (`facts`): about 120 questions on the 20 largest companies (latest yearly revenue and net profit, the
  latest quarter's revenue growth year on year, ROE, P/E, promoter holding), each with its right answer read from FinLit's own data (the same
  routes FinLit AI reads) when the run starts, so the test never goes stale and needs no hand-kept answers. The answer's figures are read with
  Indian units (₹, Rs, crore, lakh crore, lakhs, million, billion, %, x) and matched within a tolerance (amounts 2%, percentages 0.6 point, P/E
  10%).
- **Correctness: IndFin-Bench** (`indfin`): the Indian filings benchmark (Cofacto; 100 questions over BSE/NSE companies, FY23 to FY26, four
  tiers), downloaded from Hugging Face when the run starts; each answer judged by Claude against the benchmark's answer (right 100, partly right
  50, wrong or missing 0). CC-BY-NC-4.0, evaluation only: its questions are never kept in the code, put in a prompt or cache, or used to tune
  FinLit AI (keep tuning on the facts set and the question bank). Cofacto's published baselines without retrieval: GPT-5.4 57% right, Sonnet
  4.6 31%.
- The run's page shows the share right and partly right, by kind of figure (or IndFin-Bench tier), and each question with its verdict, the right
  answer, why, and the answer. Tests: `backend/tests/test_ask_616.py`, `AnswerCheck.test.tsx`.

## The team's question bank (task #538, PDF of 4 Dec 2026)

The PDF "Finance and Economics Question Bank" (596 questions in 26 buckets, 10 intents, 3 data codes, 14 user types, a Resources table per bucket, a
16-field labelling schema, answer rules and a training-set recipe) is now part of every answer. Files:

- `backend/finlit/ask/qbank.json`: the bank as data (questions with their labels, buckets with scope, covers, askers, data and Resources rows with links,
  intents, data codes, user types, the "Always" rules, the "Refuse or redirect" table, three gold answers per intent and the refusal examples). The
  country table (PDF pages 54-55, its own layout) is one row per country with a `country` code; the note gives a country question that country's row.
- `backend/finlit/ask/qbank.py`: the classifier. Bucket: TF-IDF nearest neighbours over the 596 questions plus each bucket's description and word cues;
  a named company adds COM; a country adds `CTY-<code>` as a second bucket. Intent and data code: a trained softmax regression (class-weighted, pure
  Python, weights in `qbank_model.json`, keyed by a hash of the questions; retrain with `python -m finlit.ask.qbank --train` after the bank changes, and
  a stale file is retrained in memory with a warning), plus rules that win: advice, calculation and how-to cues, and "today / now / latest" forces live.
  Measured on the bank (bucket leave-one-out, intent and data code 5-fold): bucket 54.9%, bucket or a second bucket 66.1%, intent 61.1%, data code 65.1%,
  advice 80%. The tests hold these floors. The label feeds `note()`: the "[Question type (the team's question bank): ...]" line that goes with the
  question (never the cached system prompt): what this kind of answer must and must not do, the data rule (dated, FY with its months), the depth for
  the user type, the refusal when one applies, the one-small-table allowance for a comparison, the bucket's sources when routing has not named them,
  and the nearest gold answer as a shape. Greetings and "what's new" get no note.
- `backend/finlit/ask/service.py` SYSTEM: "Answer rules (the team's question bank ...)", the 14 rules every answer follows. Decided: the standing
  no-advice rule wins over the bank's EST/OUT items on price targets and ratings; named macro forecasts and consensus estimates are given with their
  date and source. The bank's closing line ("information, not investment advice") is the panel's disclaimer, so the model does not repeat it.
- `backend/finlit/ask/guard.py`: a question carrying a card number (Luhn), an Aadhaar number (Verhoeff), an OTP, PIN, MPIN, UPI PIN, CVV or a
  password with its value is answered at once without the model: the secret never reaches the provider, is not cached, not kept in question memory,
  and does not use the allowance. An earlier turn with one is sent with it replaced by "[removed]".
- `frontend/src/components/AnswerText.tsx`: a comparison written as "| measure | A | B |" lines is drawn as a small table that scrolls on its own.
- Evaluation: `backend/finlit/ask/bankcheck.py` and Console > FinLit AI > Answer check > Questions: "Question bank test set" (102 questions from the
  frozen 15% test split, two of every refusal kind and advice cases). Each answer gets code checks (dated figures and a source for live and periodic
  data, what its intent must do, no advice, the right refusal) and a grade by the other engine (ChatGPT grades Claude, Claude grades ChatGPT); the
  panel shows both engines by kind of question and by bucket, and lists the high-risk answers to read. Migration 169 adds `ask_check_runs.qset`.
- Training files: `python scripts/qbank_build.py --out <folder>` (from backend/) writes the PDF's set: about 3,950 items (each question with its
  variants: entity swaps, formal, casual, typos, Hinglish, beginner, analyst, a follow-up; plus advice and refusal cases), at least 15% advice or
  refusal and 30% live, split 70/15/15 by question ID, in the 16-field schema and as OpenAI chat JSONL and Claude Messages bodies. Gold answers stay
  empty except the PDF's examples: experts write the static ones and live ones are retrieved at build time with their date. Fine-tuning was not run:
  OpenAI's supervised fine-tuning is closed to new users (existing eligible accounts until 15 Dec 2026), and there are no expert gold answers yet.
- Tests: `backend/tests/test_ask_538.py`, `frontend/src/components/AnswerText538.test.tsx`, `frontend/src/components/admin/AnswerCheck538.test.tsx`.

## Sector Pulse history and sector flows (task #562, 6 Dec 2026)

The 6 Dec head-to-head prompt T1 ("Which NSE sectors shifted from weak to broad-based strength during November 2026? Was the move FII- or DII-led?")
failed: the AI read only today's Sector Pulse. A third sector tool, `get_sector_history(show, month? | start? end?, slug?)`
(`backend/finlit/ask/sector_turns.py`, listed right after `get_sector_rotation`), reads three routes in-process as the member:

| Reads | Gives |
|---|---|
| `/api/sector-history?show=` (Gold and Platinum, like the page) | each group's state at every week close of the window (Washout, Fading, Neutral, Thrust C, Thrust CAP, Confirmed) and at the close before it, with how many of every 100 stocks were above their near-term trend; every shift into broad strength (Confirmed or a broad rebound) with its first day, the state before and whether the group was weak (Washout or Fading) in the 20 sessions before; weeks with no stored session, with the reason |
| `/api/flows/sectors` (NSDL fortnightly, docs/FLOWS.md) | for each shift: the fortnight that holds its first day and the one before, FPIs' net equity investment in that sector (Rs crore, US$ million, % of their holdings); every fortnight of the window plus the run-up, each sector's figure, or the reason it is missing |
| `/api/flows` (the FII & DII page's daily figures) | the market-wide FII and DII net over the same fortnight (all sectors together, cash market), each total with its first and last session and the flows page's own label (`basis`, task #564: sessions, trade dates, cash market, how many from NSE provisional or NSDL) |

- `diiBySector` always says that DII flows by sector are not published, and `unexplained` says the part of each move not explained by
  FPI flows cannot be split by sector. The notes tell the model to call a move FII-led only when FPIs were net buyers of that sector in that
  fortnight, and never DII-led by sector. `fpiBasis` (NSDL's sector report: net equity investment, all routes, the fortnight's dates) and each market-wide
  total's `basis` let the answer name each figure's source, basis and dates, as the head-to-head check asks.
- Default window: the last 8 weeks; `month` = YYYY-MM. The Industries view maps each industry to its NSE sector for the flows.
- A plan without Sector Pulse still gets the flows, with the reason the history is missing. Routing: sector questions list it third
  (`routing.ROUTES["sectors"]`, `SECTOR_FINLIT`); the answer links Sector Pulse and FII & DII flows.
- Tests: `backend/tests/test_ask_sector_turns.py` (T1 end to end through a fake gateway, N3's 3 Dec turn, a locked plan, missing flows).

## Index prices and the risk engine (task #563, 6 Dec 2026)

The 6 Dec FinLit vs Multibagg head-to-head (prompts T4, N5, N6): FinLit AI could not work out a portfolio's beta (no Nifty 50 return series in its
tools) or the Nifty IT vs USD/INR correlation (no rupee series). Two read-only tools in `backend/finlit/ask/risk.py`, reading the website's own routes:

- `get_market_series(series, lookback, frequency, include_levels)`: the Nifty 50, sector indices and any other index FinLit carries
  (`/api/indices/{code}/history`, FinEdge's daily closes, five years) and USD/INR (`/api/macro/usdinr/daily`, the FBIL reference rate): each
  series' change, volatility and worst fall over the window, their correlations and each one's beta against the first. Names or codes ("Nifty IT",
  "bank nifty", NIFPSUBAN, "usd/inr").
- `portfolio_risk(holdings | use_my_portfolio, compare_with, benchmark, also_correlate, lookback, frequency)`: for given weights (shares by NSE
  symbol, or an index; or the member's own Equity portfolio, weighted by saved quantity x latest price, a share without a quantity named as left out),
  the portfolio's beta and volatility, each holding's beta, volatility, correlation and share of the portfolio's variance, the correlation matrix,
  the beta working ("0.4 x 1.272 + 0.3 x 0.954 + 0.3 x 0.747 = 1.019"), and with `compare_with` the second set of weights and the difference. An
  index can be a holding with negative weights on its members, so "the Nifty 50 with 5% moved from TCS, Infosys and HCLTech into SBI, Bank of
  Baroda and PNB" is `NIF50 100, TCS/INFY/HCLTECH -1.67, SBIN/BANKBARODA/PNB +1.67`.
- The member's own portfolio (task #867, the owner's check of 22 Dec 2026: the answer said its risk "cannot be measured yet" and used five
  names): up to 25 shares (`risk.MY_MAX_HOLDINGS`, the largest by value; weights given by hand stay at 12). With no quantities saved, each share
  with a price is weighted equally and the result's notes say so ("not the member's own amounts; each share's beta and volatility are its own");
  only when no share has a price is the risk said to be unworkable. The answer itself then says so in one line after its lead line ("Equal weights,
  not your own amounts: ...", `risk.equal_mix_said` in `ask/api.py`, unless it already says equal weights) and gives no "Stance:" line: a reading
  of an equal mix is not a reading of the member's portfolio. Tests: `backend/tests/test_ask_563.py`.
- Every result states its `basis`: lookback (6m, 1y default, 2y, 3y), frequency (daily default, or weekly by each ISO week's last close), the
  first and last dates, the number of returns and the as-of date (the last date every series shares). Share prices: `/api/stocks/{s}/price`
  (NSE closes adjusted for splits and bonuses; three years on daily candles with `grain=daily`). The sums: simple returns on the shared dates,
  sample variances, volatility x sqrt(252) or sqrt(52), beta = cov / var(benchmark), a holding's share of variance = weight x cov(holding,
  portfolio) / var(portfolio) (the shares add up to 100%). A short history is said with its dates, never filled. The tools describe: every
  result says it is not a suggestion of weights, and the tool texts pass the advice check.
- Routing (`ask/routing.py`): a question with beta, volatility, correlation or variance and a portfolio, weights, an index or the rupee (or a named
  company) is of the kind `risk`, whose note sends it to these tools first ("never from memory"). "What is beta?" stays a concept question.
- The rupee series: the macro job's step `rbi_fx_daily` keeps the FBIL rate for every working day of the last three years (series
  `usdinr_fbil` in `macro_points`) from the RBI's Reference Rate Archive (the source the monthly archive step already reads): at most 12 months a
  run, newest first, paced; once filled, a run reads only the month in progress. The route adds the home page's daily reading (`usdinr_d`) on top.
  The macro page's own rupee card is unchanged.
- Tests: `backend/tests/test_ask_563.py` (hand-worked figures, numpy on the live site's closes, the rupee step and route, routing).

## The Iris head-to-head as an Answer check set (task #566, 6 Dec 2026)

On 6 Dec 2026 the team asked FinLit AI and Multibagg Iris the same 26 prompts: FinLit 7 pass, 9 partial, 10 fail; Iris 12, 9, 5. Tasks #557 to #565
fix what FinLit missed. To re-run the prompts after those fixes in one click, Console > FinLit AI > Answer check has a third question set,
"Iris head-to-head, 6 Dec".

- `backend/finlit/ask/iris_h2h.json` holds the prompts, the 6 Dec totals and the pass rule. Each prompt has its ID, the task that names it, its
  wording (`original` when a task quotes it word for word, `from the task text` when it is written from what the task says it asked), FinLit's grade
  on 6 Dec, its group (company or market-wide) and, where the task states one, its own pass condition (`pass_if`, with `must` and `must_not`
  patterns). The team's file (`claude/multibagg/07-finlit-vs-iris-head-to-head.md`) is not in the repository; the set holds the 13 prompts the fix
  tasks name, and the others are added to the file with their IDs when it is shared.
- `backend/finlit/ask/irischeck.py` scores each answer like the question bank's (bankcheck: code checks, then a grade by the other model, now told
  the prompt's own pass condition), takes 20 off for each own check not met, and gives a verdict: pass at 75 or more with no advice-like wording and
  the own checks met; partial from 45; otherwise fail. The team's rule is in its file; this one is used until then and is in the JSON (`rule`).
- The run's page shows each prompt's verdict next to its 6 Dec grade (better in green, worse in red), the answer and notes, and the totals against
  FinLit's 7 / 9 / 10 on the same prompts and Iris's 12 / 9 / 5 on all 26.
- Migration `184_ask_check_iris.sql` allows `qset = 'iris'`. Tests: `tests/test_ask_566.py`, `frontend/src/components/admin/AnswerCheck566.test.tsx`.
- **Re-run by the server (job `ai-h2h-check`, `backend/finlit/ask/irisjob.py`, 11 Dec 2026):** the re-run no longer waits for an administrator's
  click. Every night the job checks whether the set is due (its prompts, checks or rule changed since the job's last finished run, whose note keeps
  the file's hash; or that run is 7 days old; or there is none) and otherwise ends in a second. When due, it builds the site's own app inside the
  job's process (nothing outside can reach it) and asks each prompt through the real `POST /api/ask` with `check` on, as the first active
  administrator account, in the answer style and engine members get, exactly as the Console's run does; only the sign-in step is skipped. The run is
  in Console > Answer check (started by "ai-h2h-check job", answers and notes included). `GET /api/jobs/ai-h2h-check` (public, no-store) shows the
  newest finished head-to-head run, the job's or a Console one: each prompt's verdict and score next to FinLit's 6 Dec grade, the change, the totals,
  whether the set is due and why; never an answer's text or who started a run. While the set is due and no other check is asking, the job's probe starts it at any hour (at most every 30 minutes); a Console run cut short by a deploy (marked running, no answer for 10 minutes) no longer blocks it. `run-h2h-check --force` runs it at once. Tests:
  `tests/test_ask_566_job.py`.
- **Like with like (task #873, 23 Dec 2026):** run 6 (22 Dec) was asked on FinLit's own no-model path (`finlit-own`) and graded by code, yet its
  "28 worse" was read against the 20 Dec grades, which were answers a model wrote on the live site, graded by a person. That is two changes at once.
  `totals.comparison` now says what a run is compared with. An own-path run with an earlier own-path run of the set is compared with that run
  (`kind: own`, `againstRun`), both graded again by today's code (`irischeck.regrade`, so a grader fix such as #2314's citations applies to both
  sides), the question bank included (`totals.bank.baseline`). The first own-path run keeps the 20 Dec grades, labelled `cross-engine` (not like
  for like). A model's run is compared with them as `model`. Run 6 is the own path's first baseline. The grader also counts the own path's Learn
  citations, "(FinLit Learn: … , finlitventures.com/…)", as a named source (#2314). Tests: `tests/test_ask_873_engines.py`, `tests/test_ask_873_cite.py`.
- **Learn read as the check's member (task #873, 23 Dec 2026; OWN-AI's finding on dev):** `irisjob.private_app` answered `secure_ctx` and `user_ctx`
  with the check's member, but FinLit Learn's routes (`/api/learn/doc`, `/pieces`, `/ai`) read the member with `auth.service.current()`, which
  knew only the session cookie the private app never sends. So every Learn read in a check ran as a signed-out visitor, with free sections only,
  and run 6 measured the Gold admin's answers without a single paid Learn section. The private app now gives every request its member as
  `request.state.ctx` (`irisjob._AsMember`, a plain ASGI wrapper), so a Gold check reads the paid sections and a Free one doesn't, as those
  members' own requests would. The drill, smoke and own-writer runs that build the same private app read Learn as their member too. Tests:
  `tests/test_ask_873_learn_ctx.py`.
- **A clarify to a prompt with no anchor is a pass (task #873, the coordinator's decision, 23 Dec 2026):** when a prompt points at a company,
  fund or IPO ("this stock") but names none, the own path asks back "Which company do you mean?" (B7, #2348; `done.engine == "clarify"`). In
  the head-to-head that is the right answer, so it scores **pass**. To an anchored prompt (it names a company, or doesn't point at one) a clarify
  scores **fail**. `irischeck.clarify_is_right` uses the serve path's own rule, `ask/clarify.unanchored`, with no page or history, plus the
  prompt's own entities. It flags COM-31, MFD-10, NEW-17, EST-03 and EST-10. A clarify is recognised by its engine, never its wording, both when
  asked (`check.run`) and when graded again (`irischeck.regrade`). Tests: `tests/test_ask_873_clarify.py`.

**B8, the head-to-head again (task #799, 18 Dec 2026).** The newest job run (11 Dec, run 2, Claude Haiku) passed 10 of the 13 prompts in the file
(2 partial, 1 fail) against FinLit's 1 pass of the same 13 on 6 Dec; the other 13 of the 26 are not in the repository (the team's file
`claude/multibagg/07-finlit-vs-iris-head-to-head.md` is not here), so the whole 26 cannot be re-run until they are added to `iris_h2h.json`.
The three not passed, fixed at their cause:
- **Q7** (Jaguar Land Rover's guidance against its results, four quarters; no answer): "Jaguar Land Rover", "Land Rover" and "JLR" read no
  company. They now read Tata Motors Passenger Vehicles (NSE: TMPV), JLR's listed parent since the demerger (`companies.ALIASES`; "jaguar" alone
  is not taken, it is also the animal), so its results, presentations and calls are read before the model.
- **T2** (MF up and FPI down by more than 1 point, Nifty 50; "4 of 4 figures without a date or period"): the period was in the table's header
  ("Jun to Sep 2026"). The code check now gives a table row its header's period and a list point its heading's or lead line's
  (`bankcheck.dated_lines`); a figure with no period anywhere is still flagged.
- **N3** (sectors into confirmed strength and the date of each; "no figure"): a question that asks on what date is answered by dates, so dated
  lines count there (`bankcheck.ASKS_DATE`).
The set grows to **100 prompts**: the 13 Iris prompts and 87 of the question bank (`iris_h2h.json` "bank": every 7th question of each of the 26
buckets from its 3rd), graded by the same pass rule. The bank's totals are kept apart (`totals.bank`); the head-to-head counts only the Iris
prompts (scorecard row "Head-to-head"). The changed set makes the job due; it now starts only in the quiet hours (21:30 to 08:30 IST, `irisjob.quiet_hours`: about an
hour of answers), within a 150-minute limit. Model cost: one answer and one grade per prompt, about 100 a run, weekly or when the set changes.

## The owner's recheck as an Answer check set, and its scorecard row (task #867, 23 Dec 2026)

- **The grader** (`ask/recheck867.py`, `scripts/recheck_867.py`): the owner's signed-in recheck returns a FINAL REPORT table (one row per check,
  PASS / FAIL / NOT TESTABLE, a copied excerpt). The script checks each excerpt (or the whole answer) by code against the recheck prompt's own
  rule, sets each row beside the 22 Dec result (fixed, still fails, regressed, new) and writes the workspace note: a LIVE PROOF summary when
  every check passes, otherwise the fails with their excerpts. E-mail addresses and phone numbers are removed from excerpts.
- **The set "recheck"** (Console > FinLit AI > Answer check, "Owner recheck (#867)"): the 9 recheck questions that need no member's own data
  (checks 5, b, 6, d, d2, c, 1, 11, 12, 14, 8, 9), asked as the administrator with `check` on, each whole answer graded by code (no grader
  model): pass only when every check it carries is met, plus "no internal tool names" (2) and "no competitor" (4) on every answer. Not kept as
  training pairs. The owner keeps the member-data checks: f, g, f2, e, 7.
- **The scorecard's 13th row, "Owner recheck"**: the newest "recheck" run: checks passed of those graded, the fails with their reason, the
  questions asked, and the owner's remaining checks. Met when a whole run passes every check; short when any check fails; partial when the run
  was cut short or an answer was not measured; not measured before the first run.

## Shareholding screen (task #561, 6 Dec 2026)

The team's head-to-head of 6 Dec 2026 asked for lists across an index ("Nifty 50 stocks where MF ownership rose more than 1 pt and FPI fell more
than 1 pt, Jun to Sep 2026", "Nifty 500 promoter pledge up more than 5 pts", "FII change in Nifty IT stocks"). FinLit stored every company's
quarterly shareholding, but the AI could read it only one company at a time, so it said it could not produce the list. One read-only tool now
screens a whole index, through one public route that reads what FinLit already stores (no provider call, no new job):

| Tool | Reads | Gives |
|---|---|---|
| `screen_shareholding(index, from?, to?, conditions?, show?, limit?)` (`backend/finlit/ask/holdings.py`) | `GET /api/ownership/screen?index=&from=&to=&where=&show=&limit=` (`backend/finlit/holdings_screen.py`) | The quarters compared; each condition in words; the companies that meet all of them with `[older %, newer %, change in pts]` per holder, the largest move first; how many were checked, matched and not matched; `noData`: every company not checked, grouped by its reason; `acrossTheIndex`: per holder, how many rose, fell or stayed and the median change; `asOf`, `source` and notes |

- **Index**: any list the nightly `indices` job keeps (`index_members`: Nifty 50, Next 50, 100, 200, 500, the midcap and smallcap lists, Bank, IT,
  Pharma, FMCG, Auto, Metal, PSU Bank, Financial Services, Energy, Realty and the other sector lists), by name or code ("Nifty IT", "bank nifty").
  FinLit keeps today's list only, so the screen runs on today's members and says so (membership at the quarter end is not stored).
- **Quarters**: "Sep 2026", "2026-09" or "Q2 FY27". Without `to`, the newest quarter at least half the members have filed; without `from`, the
  quarter before.
- **Holders**: `promoter`, `fii` (FII/FPI), `dii`, `public`, `government` from the stored `ownership` section (the Ownership section of the company
  page); `pledge` (% of promoter shares pledged) and `lock_in` (% of all shares under lock-in) from `ownership_insights.extra.structure`, the
  provider's ownership structure kept by the nightly `ownership-insights` job. Pledge and lock-in are two separate figures, so a lock-in (for
  example a strategic investor's after a share issue) is never counted as a pledge; non-disposal undertakings and other encumbrances are not in
  FinLit's data and are never counted.
- **Mutual funds alone are not stored**: FinLit keeps the filings' domestic institutions total (DII: mutual funds, insurers, banks, pension
  funds). A condition on `mf` is listed under `notApplied` with the reason, the DII figure is shown under its own name, and the tool's note tells
  the model never to put DII under a mutual fund label.
- **Blanks say why, never 0**: "no filing / new listing: first filing Sep 2026", "no Sep 2026 filing in FinLit's data yet (latest Jun 2026)",
  "no shareholding filing in FinLit's data yet", "pledge and lock-in figures not fetched for this company yet" (or the provider's reason kept by the
  ownership job). A category a company's filings never show (no promoter group, as at ITC) is 0% of the filing, a real figure.
- **Routing**: a question about ownership moves across many companies (`routing._HOLDINGS` with an index or list word) is the kind `holdings`;
  "MF ownership rose" there names a holder, so it is not a fund question. The note names `screen_shareholding` first, then NSE, BSE, Trendlyne
  and Moneycontrol.
- The tool list changed once, on purpose (`test_ask_sectors.TOOLS_SHA256`); the system prompt is unchanged.
- Tests: `backend/tests/test_holdings_screen_561.py` (fixture: six Nifty 50 companies' last six quarters, read from the live site on 6 Dec 2026).

## The chat panel's UI review (task #628, the team's PDF of 8 Dec 2026, 14 issues)

- **Reading while it writes** (`components/Assistant.tsx`): the conversation follows a new answer only while the reader is within 80 px of its
  end; scrolled up, it stays where it is and a "New answer" pill takes them down. Switching between the small panel and the full window keeps
  the reader's place (the end, or the message they were reading). `AnswerText` draws only finished lines while an answer streams, and its
  Sources line, stance and notes once it is complete.
- **The box**: a text area that grows to 160 px, 1,000 characters (the server's `AskIn.question` takes 1,000; it was 300 in the panel and 500
  on the server). Enter asks, Shift+Enter starts a new line; a counter shows from 800 characters. The suggestions sit in the panel's flow
  above the box, never over the last answer.
- **One disclaimer**, in the footer: the latest answer's own (company, field or general; a refusal keeps the general one). The small panel
  shows one line ("Information only, not investment advice." and the answers left) with an ⓘ for the full text, the renewal date and the
  memory note. Answers no longer repeat it.
- **Bold**: the lead line's figures; in a point, its label ("**Margins:**") or else its first figure; never a whole sentence, a phrase or a
  date. The system prompt says the same (`test_ask_sectors.SYSTEM_SHA256` changed on purpose).
- **Wording and sources** (`ask/shape.plain_words`, every answer, every engine): "the supplied excerpts", "the provided data", "the tool
  results" become FinLit's sources or data; a repeated "Sources:" line is kept once (the panel also draws it once).
- **Companies** (`ask/companies.py`): a company whose whole name is one ordinary word (Delta Corp is "delta") counts only when written as a
  name; the words of finance (delta, gamma, theta, vega, alpha, beta, …) need the company ending ("Delta Corp") or the NSE symbol. Up to three
  companies named are read first (`api.READ_FIRST`; "Tata Motors vs Maruti vs M&M" left M&M unread), and a section read sends the symbol as
  a parameter (`symbol=M&M` was split on the "&").
- **Tables**: left-aligned (the site-wide centring in `finlit-premium.css` wrapped label cells to 3 or 4 lines); under 480 px of answer
  width each row is a card, one line per column, via a container query.
- **A refusal** is a sentence, without "Go deeper", followed by the company's key figures from FinLit's data (the listed valuation and
  returns answers; no written answer used).
- **Feedback**: Copy shows "Copied ✓"; a thumbs down on a FinLit AI answer asks Wrong data, Outdated, Didn't answer or Formatting, kept in
  `ai_feedback.reason` (migration 202) and shown in the administrators' list.
- Tests: `frontend/src/components/AskUi628.test.tsx`, `aiFeedback628.test.tsx`, `backend/tests/test_ask_628.py`, `test_ai_feedback_366.py`.

## Answer cards without a model (task #767, FinLit AI plan B3, 18 Dec 2026)

A first question that FinLit's own documents or data answer outright gets a card at once, before the model is asked: no model call, no question of
the month used (`finlit/ask/cards.py`, called from `POST /api/ask` after the guard, the SWOT answer, the advice reply and "what's new for me", and
before "since you last asked"). The plan's words: "questions the documents answer (what, how much, explain, compare, define) get a structured card
from pieces and live data, with source chips". The card is the answer's text in the house shape (a lead line, points, or a table), each line
ending with its source in square brackets (the panel's source chip) and the date, and `done` carries `engine: "card"`, `card` (its shape),
`label` ("Answer card: FinLit's documents and data, no AI model", shown as the answer's tag), `level: "brief"` (so "Go deeper" asks the model for
a written answer) and `counted: false`.

| Shape | Asked as | Built from |
|---|---|---|
| define | "What is ROE?", "what does EBITDA mean", "define CAGR" | the Glossary entry whose name or alias is exactly the term (meaning, why it matters, how to read it, formula, example); for a term the India economy page measures (repo rate, CPI, WPI, ...) a "Now:" line with today's figure; asked on a company's page, that company's own figure for a ratio |
| terms | "difference between P/E and P/B", "direct plan vs regular plan" | two Glossary entries side by side in a table (one entry that explains both, like CPI and WPI, is one definition) |
| economy | "What is the current repo rate?", "India's CPI inflation", "USD INR" | the India economy page's own cards (`/api/macro`): the figure, its period and publisher, the reading before and a year earlier |
| figures | "What is TCS's P/E?", "Infosys market cap", "HDFC Bank ROCE and P/E" | the company report's ratios and quote, read as the member (their plan's view), each with its period and the date it was updated or priced, plus what the measure means (Glossary). Since 22 Dec 2026 (B3's launch run): working-capital days, the cash conversion cycle = debtor days + inventory days - payable days from the report's ratios, formula and period shown ("How long does Pidilite take to collect cash from customers?", "debtor days"), never for a bank or finance company (the card says why); cash and investments from the balance sheet: cash and bank balances, with the investments total named and not added (it holds long-term and current together) |
| compare | "compare TCS and Infosys", "HDFC Bank vs ICICI Bank P/E" | the same, side by side in a table, same measures and periods; from FinLit's standard set (market cap, P/E, P/B, ROE, ROCE, net margin, 5-year sales and profit CAGR, debt/equity) a measure one company has no figure for (a bank's ROCE) is left out and named under the table |
| page (22 Dec 2026) | asked on a company's page, naming no company: "What is the dividend yield and payout history?", "How volatile is the stock (beta, 52-week range)?", "Have insiders bought or sold shares recently?", "Have FIIs or mutual funds been buying or selling this stock?" | for the page's company (`ask/pagecards.py`): dividends (yield, payout now and by year, dividend per share by year), the 52-week range and price (beta and moves against the market said plainly not held), the latest insider and takeover-code trades as filed, foreign and domestic institutions' share with the quarter and year changes (mutual funds named as part of the domestic institutions); never when another company, an index, a fund, the market, tax or rules is the subject, or the question asks more than the figures; which funds hold the most, the next results date and the promoter pledge are not these cards |
| faq | "How concentrated is the cement industry?" | the answer under that very question in the doc's "Questions people ask" (`<details><summary>` of the section's HTML, about 1,900 pairs) |
| section | "What are the key risks for the cement industry?", "How does the cement industry make money?" | that doc's section of the topic (risks, growth drivers, how it makes money, policy, what changed, demand, dates ahead, indicators, terms, companies): its one-line answer and its table or sub-headings, the Full report where the plan opens it, else the Quick view |
| calc (task #843) | "What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?", "What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?" | the figures in the question alone, through the formula (`finlit/ask/calc.py`): SIP, lump sum, EMI, CAGR, present value, doubling time (rule of 72 and exact), gain needed after a loss, real return, a deal's IRR and multiple, a bond's yield to maturity, the duration estimate; the formula, the inputs and the assumptions are on the card, and it says it is not a forecast. No card when a figure the sum needs is missing (no rate: never an assumed return) or the question asks for advice |
| profile (COM, 22 Dec 2026) | "What does Reliance do?", "What business is Infosys in?" | the company's published brief (the About section, written from its own filings, only when it passed its citation checks): up to four lines, each with its document, date and page, and its NSE classification (`ask/profilecards.py`); no published brief, no card |
| mix (COM, 22 Dec 2026) | "What are TCS's business segments?", "Infosys revenue by geography" | the company's revenue by segment or geography in its newest quarter from its own results filing (`/api/company-mix`, task #889): each segment's share of the sum of the segments and its revenue as printed, with the filing, date and page; a company that prints only the other kind gets the reason, then that kind; no segment table read, no card |
| kpi_table (M6, 22 Dec 2026) | "Which private banks have the highest CASA ratio, and how has it changed over the last four quarters?", "Compare gross and net NPA of the five largest public sector banks over the last five quarters.", "CASA of HDFC Bank and ICICI Bank" | a comparable KPI (one or two) for two to six named companies of one registry industry, or an NSE group (private or public sector banks, cement companies, IT companies ...) chosen by market value ("the five largest") or by the newest filed figure ("highest", "lowest"): only filed cells, each with its filing and page, a blank with its reason (`ask/kpitable.py`); a KPI each company prints on its own base (NIM, PCR, credit cost) gets the not-ranked card; any word the table does not answer (a measure the registry does not hold, such as cost per tonne) means no card |

**When there is no card** (the written answer runs exactly as before): any word of the question the shape does not account for ("why", "should",
"outlook", a period or filing, another country, a second topic), a follow-up (history), "Go deeper" (depth deep), the Answer check's test
questions, a measure the member named that FinLit has no figure for, a doc question about now ("today", "current"), a doc question that does not
name the doc's subject itself or points at a page ("this industry", "here", "they": no page reaches a card, so "Which sector grew fastest?" is not
healthcare's FAQ; the subject rule, `cards.points_at_page` and `cards.names_subject`, shared with the FAQ matcher, 22 Dec 2026), a section the member's plan
does not open (a Free member never gets a card built from paid text), two docs answering the same question alike, or a card that would read like
advice (`service.reads_like_advice`). The lookup has 6 s; a card not ready in time is left to the written answer. `ASK_CARDS=off` in
`/opt/finlit/.env.aws` switches cards off. With no model key at all (`docs/finlit-ai/NO-API.md`: "an answer: card (B3) -> ... never an error"), a first
question is still answered by its card (and by the replies that never needed a model); anything else answers 503 "not_enabled", as before.

**Coverage, task #843 (18 Dec 2026).** Besides the calc shape: three or four Glossary terms side by side ("the difference between revenue, EBITDA,
operating profit and net profit"; every one must be an entry), "What is A, and how is it different from B?", a shared last word ("growth and IDCW
options" = growth option and IDCW), "with an example" only when the entry keeps one; company comparisons by theme ("compare TCS, Infosys and HCL
Tech on growth, margins and valuation": growth = 5-year sales and profit CAGR, margins = operating and net margin, valuation = P/E, P/B, EV/EBITDA,
also return ratios, profitability, debt), a theme measure one company lacks left out and named, a theme FinLit does not carry ("asset quality")
no card; "revenue and profit growth over the last five years" = the 5-year CAGRs; India economy wording ("IIP growth last month", "unemployment
rate in the latest labour force survey"). Measured with the same script: question bank 6 -> 27 of 596 (1.0% -> 4.5%; CALC 0 -> 10, CMP 2 -> 7,
DEF 2 -> 5, FACT 2 -> 5), the 36 paraphrases 0 -> 0, everyday 51 of 51 as expected, lookups 47 of 48, no untraced figure. A calc card's result
is worked out a second way in the script (month by month, or by bisection instead of the formula) and must match to 0.05%; all 27 bank cards were
read against their question. Not done, on purpose: the "explain" questions and the paraphrases need a passage chosen and ranked (blocked on the
re-ranker, #1793; F5 measured relevance 6 in 10, the bar is 9 in 10); questions about data FinLit does not hold (other countries' markets,
analyst estimates, NPAs, fund flows) stay written answers.

**Coverage, task #843 (20 Dec 2026).** 12 Glossary entries the bank asked for and the Glossary lacked (time value of money, the 50/30/20
budgeting rule, contango, backwardation, fiscal, revenue and primary deficit, NRE and NRO accounts, REIT, InvIT, value at risk), and one
more shape, "What are A and B?", when both are entries (a single entry of that name is still tried first, as a definition). 5 more bank
questions answered by a card; local run of the script without the Learn library: 21 -> 26 bank cards, 0 untraced. A Glossary worked
example (3 to 5 steps) now reads as its steps on one line (it printed the stored list).

**Shared cache.** Only Glossary, document and calculation cards (the same for everyone) are kept, in Redis `ask:card:c1:<tier>:<hash>`, by the Learn access tier (`free` or `paid`) and
the question's words, so the same card is never served across tiers; live figures (economy, company) are read on every ask, and the "Now:" and
company lines are added after the kept card is read, never kept. The nightly job `ask-cards` (docs/JOBS.md) builds the cards of the 500 questions
asked most in 90 days (the question memory and the Learn question log, by their words; topped up from the question bank when fewer were asked) for
both tiers, kept 36 hours.

**Counted.** Each card is a "computed" answer in `ask:served:<day>` and also `card`, with `card_ms` (milliseconds to the card); the scorecard's cost
row shows the share of answers given as cards, its speed row the cards' seconds (target under 2 s).

**Measured (18 Dec 2026, `backend/scripts/ask_cards_eval.py` on a copy of the full Learn library and the live site's public routes):**

| Set | Questions | Cards | Every figure traced to its source |
|---|---|---|---|
| The team's question bank (`qbank.json`) | 596 | 6 (1.0%): 2 definitions, 2 side-by-side terms, 1 economy figure, 1 company figures | 6 of 6 |
| Investor questions on the deep reports (`learn_piece_questions.json`, task #760) | 36 | 0 (paraphrases, not the docs' own questions: left to the written answer, which reads the pieces) | - |
| Everyday questions with the expected outcome (`ask_cards_questions.json`, written before measuring) | 51 | 37 on Gold/Platinum, 32 on the Free Learn tier | 37 of 37; the outcome as expected for 51 of 51 (Gold) and 46 of 51 (Free: the 5 section questions read paid sections, so the Free tier correctly gets the written answer) |
| Company lookups and comparisons in fixed wordings, 16 large companies (live public routes) | 48 | 47 | 47 of 47 (the 48th asked for a measure a bank has no figure for: the written answer) |

How correctness was checked: (1) every figure on every card is looked for in what the card was built from (the Glossary entry, the section's own
text and table, the India economy page's JSON, the company routes' values in the house format), all found; (2) the 14 everyday questions that must
not get a card (advice, why, outlook, another country, a filing period, a question the docs do not answer as asked) got none; (3) each card of the
bank and the everyday set and 20 of the lookups were read against their question by hand, all answer what was asked. The share on the live
questions is read from the nightly job (`ask:cards:last`, its `sharePaid`) and from the served counters on the scorecard.

## Proof you can open: a figure opens its filing page (task #840, FinLit AI plan D7, part 1)

B4's figure check (`ask/figcheck.py`) now splits each filing read (`read_company_document`, `search_documents`, `search_company_filings`) into its
pages, so a figure found in a filing carries its document, filing date and page ("Results filing, 17 Oct 2026, p.7") and links to
`/filing/<id>/<page>?f=<the figure>` (`id`: the first 16 hex of the filing link's md5, `figcheck.filing_id`; indexed by migration 315). That page
(`pages/FilingPage.tsx`) shows the page as FinLit read it from the company's file (`GET /api/filings/{id}/{page}`, `ask/filingpage.py`, public, kept
an hour), the sentences holding the figure marked and the first scrolled into view, the next and previous pages, and the exchange's own file opened
at that page. A figure from any other read links where it did before. Part 2 (same task): with the Console switch "ask_trace" on (migration 316, **off** by default), each written answer keeps what it read
(`ask/replay.py`): filing pages as references (the kept filing's link and page), every other read as one compressed copy shared by sha256, the
member's own lists never (no member id is kept either); `done` carries the answer's `trace` id, and `GET /api/ask/trace/<id>` (administrators)
shows the answer, the data it read and its figures checked again on that data (`same`: the check gives what it gave then). Kept 30 days, pruned
as answers are written (at most hourly). Measured read sizes and the growth estimate: docs/STORAGE.md, 18 Dec 2026, task #840.

## Answer cards for visitors and the Free plan (task #827, FinLit AI plan E1, 18 Dec 2026)

The B3 cards above, opened to visitors (not signed in) and to the plans without written answers (Free, Mutual Fund + ETF, Equity Portfolio),
behind a Console switch: **Console > Features, "FinLit AI: answer cards (no model) for visitors ... and the Free plan"** (`ai_cards_open`,
migration 314, **off** until the team switches it on; administrators can always try it). While it is off, nothing changes: visitors and Free keep
the listed questions, and written answers stay on the paid plans of 27 Nov either way: this path never calls a model.

- `GET /api/ask/card/open` -> `{"open"}` (the switch; true for administrators; a minute in the browser). The panel asks only when it is open.
- `POST /api/ask/card` `{question, symbol?}` (`finlit/ask/opencards.py`): the same `cards.card_for` as `/api/ask`, with the visitor's Learn tier
  (free pieces) or the member's, and company figures read as that visitor or member. Only from FinLit's own pages (Origin); a signed-in member's
  CSRF token is checked; at most 10 a minute.
- Limits (the plan's recommended ones): **3 cards a day for a visitor**, counted by a keyed hash of the address, browser and day (`ask:open:v:<day>:<hash>`,
  kept 2 days; the address itself is never stored); **30 a month for a Free member**, by account (`ask:open:m:<month>:<user id>`, kept 40 days); a
  member with written answers is not limited here (their cards come through `/api/ask`). Only a card given is counted.
- No card (the documents and data do not answer it outright), or the limit used: never a dead end. The reply says that written answers are part of
  the paid plans, gives up to 3 FinLit Learn sections closest to the question (links) and the panel adds the closest listed questions; if the route
  cannot be reached at all, the panel answers from its listed questions as before.
- Counted as "computed" and "card" in `ask:served:<day>`, plus `open_card` for the cards given here.
- The panel (`components/Assistant.tsx`): a visitor's or Free member's own question that no listed answer covers goes to the card first (switch
  open); the card is drawn like a written answer, with its source chips, its links, the "Answer card" tag and the line of cards left.

## The owner's recheck set asked by the server after each deploy (task #867, job ai-recheck)

The Answer check's set "recheck" (the owner's recheck questions that need no member's own data, `ask/recheck867.py`) is asked by the job
`ai-recheck` (`finlit/ask/recheckjob.py`, docs/JOBS.md) after each deploy (the code version changed since its last run) or once a week, in the
quiet hours only, on FinLit's own path (no outside key), at most five questions a minute, each answer graded by code. The run shows in Console >
Answer check (started by "ai-recheck job") and on the scorecard's Owner recheck row. The owner keeps only the member-data checks (f, g, f2, e, 7).

## The Answer check and the correctness test without a grader model (task #833, FinLit AI plan F3, rows 13-14 of docs/finlit-ai/NO-API.md)

When no grader model can be asked (no key at all), the Answer check's graded part is given by code (`finlit/ask/graders_local.py`), never left
out: direct (the first line carries the question's words or a figure), specific (figure lines with a source mark and a date), clear (no
paragraph-long lead or point, a length in reason), and for the question bank its rules grade from its own code checks. Each such grade says
`grader: "code"`, so a run graded by code is never mistaken for one graded by a model. The correctness test (task #617) judges a written right
answer (IndFin-Bench) by its figures, read with Indian units, within the test's own tolerances: all found correct, some partial, none wrong; a
right answer with no figure stays unjudged.

## FinLit's own reports and KPI facts first (task #868, B3, 20 Dec 2026)

Seen in the owner's member run of 20 Dec 2026 (M6, `docs/finlit-ai/runs/MULTIBAGG-2026-12-20.md`): asked for the combined profit of India's banks,
FinLit AI said no combined figure exists while FinLit's own Banks report states ₹1,22,534 Cr for the 24 largest (Jul-Sep 2026); CASA, PSU bank
NPAs, TCS and HCLTech geography and auto market shares ended without figures. The figures were on FinLit; the answer did not reach them first.
`finlit/ask/ownreports.py`, no model and no outside service:

- **The card of an industry's combined figure** (kind `sums`, from `cards.library_card`, before the doc FAQ and section cards): a question naming
  one of the five industries with a deep Full report (banks, IT software, automobiles, cement, pharma; by the words people use: "PSU banks",
  "IT services companies", "carmakers", "drugmakers" ...), a combined-figure word ("combined", "total", "together", "aggregate", "industry-wide")
  and a measure the Key highlights state (profit, revenue or income, market value, loans and deposits, NPAs) gets that section's one-line answer
  and the first bullet that states the measure with a rupee figure (NPAs a percentage), the report's own sentences, each with
  "FinLit Learn: <industry> › Key highlights · <date>" and the link to the Full report. A question naming one company ("Ltd") gets none.
- **The report read before the model** (`ask/api.py` prepare): a question about one of those industries that asks a combined figure, a peer table
  ("which", "top", "compare", "fastest", "market share" ...) or one of its KPIs (CASA, GNPA, NNPA, NIM, credit cost, CRAR, attrition, deal wins,
  geography, BFSI, EBITDA per tonne, volumes, EV share, US generics ...) reads the industry's Learn doc first (`read_finlit_page`, page
  `learn_docs`: the sections this plan opens, the parts of the Full report that answer it and the KPI table from the companies' filings,
  `ask/kpis.py`), shown as "Reading FinLit's own industry report", with a note to take sums, peer tables and KPI rows from it, cite the doc,
  section and date, say which companies a sum covers, and search the web only for what it does not hold. A question naming companies but no
  industry ("TCS and HCLTech's revenue by geography") counts when it asks a KPI and every company it names is in the same report (the companies
  each packaged report links to); companies of two industries read no report.
- **A company's KPI row, from FinLit's KPI registry** (part 3, 21 Dec 2026; kind `kpi`, `finlit/ask/kpicards.py`, from `cards.card_for` after
  the live figures and before the Learn docs): a question naming one company and one or two KPIs of its industry in the registry (task #887:
  banks, IT software, pharma, cement, automobiles, insurance; "HDFC Bank CASA ratio", "Infosys attrition", "UltraTech EBITDA per tonne") and
  asking nothing else (no why, comparison, forecast, opinion or definition) gets the registry's company block (`kpireg.service.company_table`,
  read in the process, as agreed with the A13 session) as a card: only filed cells, the last three filed quarters newest first, each value as the
  registry writes it with its document kind, filing date and PDF page, the newest with the line it was copied from, and the registry's
  definition. The KPI words are matched only against the company's own industry ("volumes" is tonnes for a cement company, vehicles for an
  automaker) and never inside the company's name. A KPI with no filed value gives no card (never 0, never filled by FinLit); the ladder goes
  on. Not kept in the shared card cache (the figures move each quarter). Tested in `tests/test_kpi_cards_868.py`.
- **The owner's signed-in check, 21 Dec 2026** (live f74d34f): the KPI card's document is a link now, FinLit's own page of the filing
  (`/filing/<id>/<page>?f=<figure>`, task #840, the figure marked), the same link an answer's figure opens. "Why did textile profits jump?" had
  leaned on press with FinLit's Textiles doc unread: the report-first read now covers every industry with a Learn doc (`ownreports.WIDE`:
  textiles, chemicals, fertilizers, steel, non-ferrous metals, realty, power, telecom, insurance, NBFCs, oil marketing, city gas, consumer
  durables, hospitals, defence, retail, paper, electrical equipment, beverages, tobacco, airlines and logistics, by the words people use), for a
  question about the industry that names no company (its word used for the group: "textile profits", "the steel sector", never "Tata Steel"),
  and a "why" or "how is it doing" question about one of the five deep-report industries reads its report first too. The note puts the
  companies' filings and FinLit's results data before press reports and asks for no first-person "could not verify" lines.
- **A KPI never ranked across companies** (21 Dec 2026, the coordinator, with the registry's `Kpi.comparable`, API
  `comparableAcrossCompanies`, A13's #1962): NIM, PCR and credit cost are printed by each company on its own base, so FinLit never ranks or
  compares them across companies. A ranking or comparison of such a KPI (no company named and a ranking word, "Which bank has the highest
  NIM?"; two companies named, "Compare HDFC Bank and ICICI Bank PCR"; one company with words that bring in others, "HDFC Bank NIM vs peers")
  gets a short card (kind `kpi_not_ranked`, `kpicards.not_ranked_card`) saying why, with the registry's own "how it is read" words for each
  industry that has it and its definition; no company's figure is printed. One company against its own past ("HDFC Bank's NIM compared with
  last year") is not a ranking.
  The company card leaves out a quote the registry marks `quoteHasLabel: false` (a bare row of numbers, A13's #1975) and cites the document
  and page alone.

- **The reading order, measured** (22 Dec 2026, B3; `ask/owncheck.py`, applied by the check run after the fixed checks): when FinLit holds what a question asks, its own industry report
  (the Learn doc ownreports reads first) or filed KPI registry values for the company asked about (a page company in the answer check, filed cells
  only), an answer that uses neither loses 15 points per thing missed (at most two) in the answer check's code checks (`bankcheck.fixed`,
  `check.fixed_score`), with the reason named ("FinLit's own report on Textiles & Apparels was not used"; "FinLit's filed Gross NPA for
  CENTRALBK (2.39%, Q2 FY27) was not used"). Used means the report cited (FinLit Learn) or one of the KPI's last filed values in the text. A
  fixed reply (guard, advice, no estimates) is never marked down for what it did not read; a store that cannot be read costs nothing.

## The Prism summary without a model (task #832, FinLit AI plan F3, row 2 of docs/finlit-ai/NO-API.md)

With no model key at all, `POST /api/ask` kind "summary" writes the FinLit Prism summary from the card by rules (`finlit/ask/prism_local.py`):
the business (Fundamental and growth, Quality), the share price against earnings (Valuation), how the share has traded (Risk, and whether the
recent and longer trends agree), then what the parts mean together, each in the method's own words for a high, middling or low part
(`ask/prism_meaning.PARTS`). No score, no band word, no list, no advice: the text passes `service.stance_problems`, the rule the model's summary
must pass, or no text is given (then "not switched on", as before). A card with no overall rating says so. Not taken from the month's summaries;
`done` carries `engine: "local"` and the label "Written from the FinLit Prism card by FinLit's rules, no AI model". Tested over every band
combination of the four parts and the two trends (12,960 cards: every text passes the rule; 46 of 1,296 rated cards with at most one scored part
get none).

## Launch fixes from the Iris head-to-head run (B3, 21 Dec 2026)

From the owner's Console > FinLit AI reading of 21 Dec 2026, for the 25 Dec launch:

- **Figures without a source, counted right** (`ask/scorecard.py` `check_marks`): the answer check's bank and Iris sets keep the bank checker's
  measures (`ask/bankcheck.py` `measures()`: "cited" is one yes or no for the whole answer, no "citedFigures"), so the scorecard counted every
  figure line of those runs as unmarked ("663 of 663", Iris run of 19 Dec). The scorecard now counts the lines with a figure and those with a
  source mark from the answers' own text, by the rule that counts the live answers (`ask/shape.py` `measure()`), for every set; older runs read
  right at once, with no re-run.
- **What others bought or sold is a figure, not advice** (`ask/qbank.py` `_OTHERS_TRADED`, `_MINE`): "How much did foreign investors (FIIs) buy
  or sell this month?" (Iris MKT-17, 7.1) took the advice intent from the cue "buy or sell". A question about what FIIs, DIIs, mutual funds,
  promoters or insiders bought or sold is a flow figure (MKT, FACT) unless the member asks about their own money ("should I", "my").
- **No analysts' estimates: the honest fixed reply** (`ask/nodata.py`, in `ask/api.py` after the advice reply): FinLit keeps no analysts'
  estimates (no coverage count, no range or consensus, no revisions, no brokers' views). A question about them (Iris EST-03, EST-17, EST-10)
  gets FinLit's fixed reply at once, without a model, not counted: what FinLit does not keep, and what it keeps instead (the company's own
  guidance beside what it reported next, its results and its company report). The economy's consensus (CPI, GDP, the RBI) is not this, and a
  price target stays the advice reply's.

## The FinLit AI scorecard (task #761, 18 Dec 2026)

Console > FinLit AI opens with the scorecard: the eight measures of `docs/finlit-ai/PLAN.md` ("every claim of better is one of these numbers"),
from GET `/api/admin/ai-scorecard` (administrators only, never cached; `finlit/ask/scorecard.py`, `components/admin/AiScorecard.tsx`). Each row
has its target, where it stands (target met, short of the target, part measured, not measured yet, not read just now), its number, the lines
behind it, its date and where it comes from. Nothing is guessed: a measure FinLit does not record yet says so, and one store that does not answer
is said on its own row only.

| Measure | Read from |
|---|---|
| Figures without a source | the figure lines of every fresh answer and those with a source mark (`ask:served:<day>`, new), and the newest Answer check run; a proxy until step B4 traces each figure |
| Correct figures | the newest correctness runs (task #617, sets `facts` and `indfin`); the test has no schedule yet |
| Right page in the first 6 | the weekly retrieval test (`run:eval-doc-search`), the best way and every way |
| Head-to-head | the newest run of the head-to-head set (`/api/jobs/ai-h2h-check`) against the other AI's 6 Dec counts; part measured while the set holds 13 of the 26 prompts |
| Freshness | minutes from a filing reaching FinLit (`feed_items.created_at`) to its pages being searchable (`document_pages.passages_at`), filings read in 30 days |
| Coverage | first, documents live and fresh by kind (UPGRADE-PLAN 5c: 600 by 31 Jan 2027, about 2,500 once A4 covers every listed company): industry deep reports (live, a current Full report, re-synced by `learn-docs` within 30 h, no written figure moved without a published rewrite), company documents (A4, built within 30 h), economy and index documents (live, re-synced within 30 h, and the `macro` or `indices` job inside its data window from `ask/coverage.py`), tool documents (live, re-synced within 30 h); scheme (A6) and world (A7) documents show as not built yet. Then the deep reports (5 industries), companies with a deep document (0: step A4), companies named in the Learn pieces |
| Cost | rupees per fresh answer (`ask_cost_log`, at FBIL's reference rate from the world data) and the share of answers served without a model (`ask:served:<day>`, new) |
| Speed | seconds to the first words (`ask_cost_log.first_seconds`, new) and to the whole answer; the answer cards' seconds (task #767, `card_ms`) |

New records written for it (docs/STORAGE.md, 18 Dec 2026): every answer counted by how it was served (fresh, cached, worked out from FinLit's
data, the guard's reply, advice declined; test questions not counted) and the figure lines of fresh answers, one Redis hash a day kept 120 days;
and the seconds to the first words of each fresh answer, a new column of the cost table. The listed questions answer in the browser and are not
counted.

## FinLit AI searches the member's own past chats (task #867 point 7, 20 Dec 2026)

In the owner's member run of 20 Dec 2026 FinLit AI said it cannot search past chats, though Chat History can (task #781, D18). FinLit AI now has
`get_my_past_chats` (after `get_my_watchlists`, "Searching your past chats"): the same search as Chat History (`GET /api/ask/history?q=`), so only
the member's own kept questions, each with when it was asked, its subject and, for a search, the answer's key line that matched. With no words it
gives the latest questions. The search matches the words as written, so a phrase that matches nothing is tried word by word (the three longest
words of 3 letters or more). Memory switched off and nothing found are said in the notes. The instructions name the tool and say never to claim
that past chats cannot be searched. Private: listed with the member's own data in the coverage map. Tests: `backend/tests/test_ask_past_chats_867.py`.
**WRITER W1b (24 Dec 2026):** the outside writer no longer has this tool (account data stays home); a past-chats question is answered on
FinLit's own server, and the instructions say so (never "cannot search past chats"). Open: a past-chats answer in FinLit's own ladder.

## Actions from chat and asking back (task #775, FinLit AI plan D16, 18 Dec 2026)

Until now every FinLit AI tool only read. A member can now ask the chat to do things, each shown as a card with a button and never done silently:

| Ask | Proposed | Done by (when the member presses the button) |
|---|---|---|
| "add TCS and Infosys to my IT watchlist", "put this in my watchlist" (on a company page) | Add to watchlist, with the member's lists to pick from (the list the question named, or a new list of that name) | the watchlist store; on a plan that keeps watchlists on the account, PUT /api/me/watchlist first (its plan limits) |
| "remove Wipro from my watchlist", "take HDFC Bank off my banks watchlist" | Remove (one list, or every list) | the same |
| "alert me when TCS falls below 3,500", "notify me if Reliance moves 5% in a day", "tell me when ITC's P/E goes below 22", "remind me 3 days before TCS results", "alert me on any new filing by Infosys" | Set alert, saying the condition, where the measure stands now and whether it is already met | POST /api/alerts (the alert engine's plan, limit and duplicate checks) |
| an answer that ran the screener ("companies with ROE above 20% and low debt") | Save screen, named from its filters | the saved screens store (the plan's number of screens), PUT /api/me/screens |

- **Read by rules, not the model** (`ask/actions.py` `detect`): the ask is answered before anything is counted, cached or kept in the question
  memory, on every signed-in plan (the free plan included: the site's own route decides when the button is pressed; written answers stay on the
  paid plans). A question about the site ("how do I add a stock to my watchlist?") is answered as before.
- **The server only proposes.** The `action` event carries what would change; the panel (`components/AskActionCard.tsx`, `lib/askActions.ts`)
  runs it through the site's own stores and routes with the member's session and CSRF token, says what happened in the route's own words (a plan
  limit, a duplicate alert), offers Undo and a link to the page. A watchlist is saved whole by the browser, so the server never writes it.
- **Plans**: an alert on a measure outside the plan says which plan has it and offers no button (`alertengine.allowed`).
- **Save a screen** comes from the filters of the answer's own `screen_stocks` call (never from the model's words); an index filter is not part
  of a saved screen and is said to be left out. "save this screen" typed with no screen run says how.
- **Recorded**: every proposal and what the member did (`done`, `cancelled`, `failed` with the route's code, `undone`) is a row of `ask_actions`
  (migration 274, the member's own, 180 days, deleted with the account; POST /api/ask/actions/<id>); administrators read the totals by kind and
  outcome at GET /api/ask/actions/summary. Daily counts in `ask:served:<day>` as `action` and `clarify`.
- **On the scorecard** (task #775, plan D16's open item): Console > FinLit AI has an "Actions and asking back" row for the last 7 days:
  requests read as an action and questions asked back (`ask:served` "action", "clarify"), each proposal's outcome by kind from `ask_actions`
  (done, undone, cancelled, failed, waiting for the member's press), and the share of confirmed actions carried out. Met when no confirmed action
  failed; not measured when nothing was asked. `scorecard.actions_row`; tests: `backend/tests/test_ai_scorecard_actions_775.py`.

**Asking back** (`ask/clarify.py`): before anything is counted and without the model, on a plan with written answers, only the first question of a
chat, never a test question, never again once answered (`clarified`):
- *Which company*: a business group's word that starts several listed companies' names and no company named ("tata results", "adani debt"):
  the group's largest companies by market value as one-tap choices, each the same question with the company named in full. Not when the question
  is about the group itself ("tata group companies") or on a page of the group's own company.
- *Which period*: a figure question with "this year" / "last year" (financial year April to March, calendar year, or the last 12 months) or
  "recently" (the latest quarter, the last 12 months, the last 3 years), and no exact period beside it.
- "Answer without choosing" sends the question as it was. Events: `clarify {question, kind, options: [{label, ask}], skip}`.

## The time machine (task #813, FinLit AI plan D6, 18 Dec 2026)

- "What did the Banks report say a year ago, and what changed": `backend/finlit/learn/timemachine.py` reads back the section versions task #764
  (A5) keeps (the current one, the newest five, the newest of every quarter, every version of the last 30 days, with a verified archive of the
  rest). No migration (297 was reserved and is unused).
- `GET /api/learn/versions?path=&view=` (each section's versions and the dates to go back to), `GET /api/learn/as-of?path=&view=&date=` (the
  document as it read that day: each section's newest version of that day or before, plain text with its date), `GET /api/learn/changes?path=
  &view=&since=` (per section, the sentences added and taken out since that day, and the word counts).
- As the member reads the document today (`learn/access.py`): a section a plan cannot open shows its title and which plan opens it, never its
  text, for any date. Tests: `backend/tests/test_learn_timemachine_813.py`. Open: the page's "as it read on" and "what changed" view, and FinLit
  AI reading it for "what changed since" questions.

## Research on demand (task #804, FinLit AI plan D5, 18 Dec 2026)

- `backend/finlit/research.py`, page `/research-reports` (`frontend/src/pages/ResearchReports.tsx`; private, never indexed): a sourced report for
  **a company**, **a comparison of 2 to 4 companies** or **an industry** (the five with industry measures: banks, cement, IT, pharma, autos),
  built in about a second from FinLit's own data, **with no outside model** (zero budget, NO-API.md).
- It reads as the member (their plan, exactly what the website shows them): the company card, the quarterly and yearly results, the industry
  measures read from filings with their document and page (task #763), the checked articles of the newest filings (each point with its page,
  task #620), FinLit's own strengths and watch-outs; for an industry, its measures by company and FinLit Learn's pieces.
- Written by code: figures copied with their periods, never worked out. Then audited: every line through the advice check, every figure traced to
  a read by the B4 figure check (`ask/figcheck.py`); a line whose figure is not found is left out, and the report says "N of N figures traced".
  A read that is not available is listed under "Not available in this report", never filled in.
- Kept per member (table `research_reports`, migration 270); the same report asked again the same day on the same plan is served from it. At
  most 30 a day per member (Redis, fails open). `POST /api/research`, `GET /api/research`, `GET /api/research/{id}`.
- Measured 18 Dec 2026 on the test data: a RELIANCE company report, 49 of 49 figures traced, 0.05 s.
- Tests: `backend/tests/test_research_804.py`, `frontend/src/pages/ResearchReports.test.tsx`.

## One document per listed company (task #807, FinLit AI plan A4, 18 Dec 2026)

- `backend/finlit/company_docs.py`, job `company-docs` (docs/JOBS.md): every company with a company page gets its own document, the D5 company
  report built by code from FinLit's public data **as a visitor** (the site's own routes in the job's process: the same for everyone, so it may be
  shared and cached), every figure traced (B4), every line through the advice check, **no outside model**. Never-built companies first, then the
  oldest past 20 hours; resumable.
- Stored in `company_docs` (migration 271, one row per company, replaced by each rebuild); `GET /api/company-docs/<symbol>` (public, cached an
  hour; a company without one says so) and `GET /api/company-docs` (how many, the newest, figures traced). The scorecard's coverage row now counts
  them ("company documents").
- Measured 18 Dec 2026 (the worker command as its own process, test data): one company, 49 of 49 figures traced, 1.1 s, peak 174 MB.
- Tests: `backend/tests/test_company_docs_807.py`.


## Charts in answers (task #779, FinLit AI plan D17, 18 Dec 2026)

A chart under an answer is drawn only from the figures the answer's own tools returned, never from the model's words (`ask/charts.py`):

| Tool the answer read | Chart |
|---|---|
| `get_financials` | revenue and net profit by quarter or year, bars, in the statement's unit (₹ Cr), with the statement basis |
| `get_price_history` | the closing price, a line; a long span keeps every n-th close and always the last, and says so |
| `get_ratios` | the ratios the question names (ROE, ROCE, operating or net margin), else ROE and ROCE, by year, lines (%) |
| `get_shareholding` | promoters, foreign and domestic institutions by quarter, lines (% of shares) |

- At most two charts, the kind the question is about first ("why did the price fall" shows the price first). A series needs three figures; a
  missing figure stays a gap (null), never an invented point. An answer withdrawn as advice or withheld gets none.
- Each chart carries its source (the tool's own), its date (the tool's as-of) and the company page; the panel (`components/AskChart.tsx`) shows
  a legend for two or more series, a hover or tap tooltip, "See the figures" (the same numbers as a table) and "Source: ..., as of ... Drawn from
  the figures FinLit read for this answer." Plain SVG sized to its box (a phone gets a narrower chart, never smaller text).
- Colours: `--ui-achart-1..3` in `styles/ui-tokens.css`, checked with the data-viz palette validator (lightness band, chroma, colour-blind
  separation, normal-vision floor, contrast) on the light and dark surfaces.
- Event `charts {charts: [...]}` before `done`; kept with a repeated answer in the answer cache (`ask:answer:*`, 30 minutes) and replayed with it.
  Nothing new is stored on the server.

## The connection map (task #811, FinLit AI plan D4, 18 Dec 2026)

- `backend/finlit/connections.py`, job `connection-map` (nightly, light), table `connections` (migration 296): which companies and industries are
  linked to which **raw materials** (18: crude oil, coal, steel, copper, lithium, APIs ...), **customer groups** (8: Indian Railways, defence,
  power utilities, US customers, OEMs ...), **policies** (8: repo rate, GST, PLI, import and anti-dumping duties, MSP, US tariffs ...) and
  **indicators** (8: the rupee, monsoon, inflation, freight, power demand ...), for second-order questions.
- By rules, no model: company -> industry from FinLit's classification; company -> each term from the company's own filing pages by a fixed
  lexicon (`connections.TERMS`, whole words), kept when at least two pages name it, with two exact sentences and their document, date and page;
  industry -> each term when at least two of its companies' filings name it.
- `GET /api/connections/company/{symbol}`, `GET /api/connections/term/{kind}/{term}` ("which companies' filings name crude oil"),
  `GET /api/connections/terms` (public: filings and FinLit's classification, the same for everyone). A link says the filings name it, never how
  much a company depends on it.
- Measured 18 Dec 2026: about 0.3 ms a filing page (300,000 pages in about 1.4 minutes), the worker process peaking at 157 MB.
- Open: a FinLit AI tool reading it for "which of my holdings depend on ..." (D1) and second-order answers; more terms from the team.
- Tests: `backend/tests/test_connections_811.py`.

## Our own question vector in the document search (task #808, FinLit AI B1b = F4 part 2, 18 Dec 2026)

- The company-document search (`ask/passages.py` `search`, the tool `search_documents`) now makes the question's vector with our own model
  (bge-small, int8, in the image; `learn/search.query_vector`) in place of Perplexity's when there is **no Perplexity key** or the question-vector
  AI mode is **local** (task #794's switch; before it is deployed, Perplexity stays whenever its key is set), and reads FinLit's own passage
  vectors (job `own-embed`). Perplexity is then never asked.
- It follows the server's memory switch `OWN_QUERY_VECTORS` (off by default, as for the Learn search): each website worker that loads the model
  grows by **82 MB** (measured 18 Dec 2026; a question takes 3.8 ms). With the switch off, the search stays on keywords, as today without a key.
  **Route on the current 2 GB server (the owner, 20 Dec 2026: no bigger server for now, nothing compromised):** one shared int8 model loaded
  once for all website workers (about 80 MB in all, in place of 82 MB in each worker), the workers asking it for the question's vector. It
  needs a compose change, so it is routed to task #898 (C2, the server-wide routes), which measures the server's memory and the search's page
  hit before and after; the owner switches `OWN_QUERY_VECTORS=on` (in `/opt/finlit/.env.aws`, a restart in the quiet gap 21:30 to 23:00 IST)
  once #898 shows it fits. Until then the search stays on keywords when there is no Perplexity key, as today.
- Measured weekly by the retrieval test's `own`, `own-funnel` and `own-reranked` modes beside Perplexity's; the question-vector mode goes local
  only at an equal page hit. Tests: `backend/tests/test_own_question_vector_808.py`.
- **Task #809 (F4 part 3, NO-API.md row 5): our own passage vectors in place of Perplexity's.** With the passage-vector AI mode local (task #794),
  the hourly job `doc-index` still cuts every new document into passages (the keyword search's step) but sends nothing to Perplexity; FinLit's own
  vectors of the passages come from the night job `own-embed` (B1), and the search then also uses our own question vector (Perplexity's question
  vector cannot search passages that only have ours). Perplexity's stored vectors are kept as they are (nothing deleted). Switched only when the
  weekly retrieval test shows ours at least equal (the `own` modes against Perplexity's).

## Our own re-ranker (task #800, FinLit AI plan F4 = B5, 18 Dec 2026)

- `backend/finlit/ask/ownrank.py`: a small open cross-encoder, **cross-encoder/ms-marco-MiniLM-L6-v2** (22M parameters, Apache-2.0), made int8
  ONNX at image build (`scripts/export_rerank_model.py`, pinned revision `233902d2`, about 23 MB; the Dockerfile's model stage, fail-soft like
  bge-small; no download at run time). It reads the question with each candidate page's excerpt and orders the pool by its score (every page
  kept); no outside call, no cost.
- **When it reads**: when the re-ranker's AI mode is local or off, or outside AI is off (task #794, Console > Data health > FinLit AI modes); and
  in the weekly retrieval test, as two new modes measured beside the outside reader: `local-reranked` (the funnel, then ours) and
  `own-local-reranked` (our vectors, then ours: no outside call at all). The outside reader (Haiku) stays the default until ours is at least
  equal on that test (the plan's rule); no key and outside mode keep today's fused order.
- **Measured 18 Dec 2026** (development machine, one thread): loading adds 57 MB to the process (onnxruntime and tokenizers already loaded by
  bge-small elsewhere); 30 excerpts of about 200 tokens scored in 1.24 s (the outside reader: up to 10 s and about $0.001 a search). On a check
  pool ("HDFC Bank net interest margin in Q2 FY27"), it put the HDFC page first, a page on another bank's margin second, and a contents page last.
  The live process's figure is read with hostwatch after the deploy, before any mode is switched to local.
- Tests: `backend/tests/test_ownrank_800.py`.


## Memory and history (task #781, FinLit AI plan D18, 18 Dec 2026)

**What FinLit AI remembers about you** (`ask/facts.py`, table `ai_member_facts`, migration 276): facts the member gives FinLit AI, in their own
words, kept only when the member says so: "remember that I invest for 15 years", "note that my goal is my daughter's education in 2035",
"please remember I avoid tobacco companies" in the chat (answered at once, without the model, not counted), or added in Account > FinLit AI.
Nothing is ever inferred from questions.
- Shown and editable in Account > FinLit AI (`components/AccountAiFacts.tsx`): each fact with its kind (goal, time horizon, risk, interest,
  avoid, other) and where it came from; Edit, Delete, Add, "Delete all facts" with a confirm. "forget that I avoid tobacco" deletes the facts
  that match; "forget everything you know about me" deletes all; "what do you remember about me?" lists them.
- Used only in the member's own written answers, in the note with the question after the cached prefix, with the rule to use a fact only where
  it helps describe and never to advise. **WRITER W1b (24 Dec 2026): no longer sent to the outside writer** (account data stays home); they are
  kept, shown and editable as before. An answer that read the facts is never kept in or served from the shared answer cache.
- "Remember my FinLit AI questions" off: no new fact from the chat and none used; the kept ones stay listed until deleted.
- At most 30 facts of 200 characters; a password, OTP, PIN or card number is never kept (`guard.find`, 422). Routes: `GET/POST/DELETE
  /api/ask/facts`, `PATCH/DELETE /api/ask/facts/{id}` (signed in, Origin and CSRF; another member's fact answers 404).

**Search over past chats**: Chat History has a search box. For a member whose questions are kept on the server, `GET /api/ask/history?q=` searches
the member's own kept questions, their subjects and the key lines of the answers (case-insensitive; % and _ are plain characters), says how many
match and shows the key line that matched under each question. This browser's own list is searched by its questions and by the conversations
kept here (`lib/askChats`), answers included.

## An answer never contradicts its own figures (task #867, the owner's check of 22 Dec 2026)

Two mends with no model, on every answer after the working-note cut (`ask/claims.py`, called in `ask/api.py`; tests:
`backend/tests/test_ask_claims_867.py`):

- **"Unchanged" beside two different amounts** (TCS's dividend called "unchanged" beside ₹12 and ₹11). A line that calls a figure unchanged,
  flat, steady, the same or held, and states two amounts of one unit that differ while close enough to be one measure at two dates (the larger at
  most 1.5 times the smaller), loses the claim: "unchanged from ₹11" becomes "against ₹11", "unchanged at ₹12" becomes "at ₹12", "is the same as"
  becomes "compares with", a bare "unchanged" is dropped. The figures stay as written. A truly unchanged figure (₹11 and ₹11) is left alone.
- **Parts and a total that do not add up** (UltraTech's 210.1 mtpa and 46.1 mtpa beside management's 240 mt, never reconciled). When an answer
  states three or more capacities in one unit (mtpa, million tonnes, MW, GW, GWh, tpa) and two add up to within 15% of a third but not to it (and
  no two add up to a third exactly), one line goes above its "Sources:" line: "Note: 210.1 + 46.1 = 256.2 mtpa, which differs from the 240 mtpa
  also given above." It states the arithmetic only, never a reason. B3's grader (#2069, #2070) measures the same faults across the answer bank.

## The address /ai opens FinLit AI (task #876, seen 20 Dec 2026)

https://finlitventures.com/ai showed "Page not found" (a true 404 from the server); the panel opened only from the header's "Ask FinLit AI" button.
Now the server answers /ai with a 301 to `/?ask=1`, its query kept (`seo.KEEP_QUERY`, so `/ai?q=What is ROE?` carries the question), and the
site's own routes send an in-app link to /ai the same way (`App.tsx`). On the home page `AssistantLauncher` sees `ask=1`, opens the panel exactly
as the button does (the same `OPEN_AI` event, so a signed-out visitor sees what the button shows them) and asks `q` once open (`openAiWith`); the
two parameters leave the address, so a reload does not open it again. /ai is never listed in the sitemap. Tests:
`frontend/src/components/aiDeepLink876.test.tsx`, `backend/tests/test_ai_address_876.py`.

## What an answer names as its source (task #867, points 2 and 4, 20 Dec 2026)

The owner's member run of 20 Dec 2026 saw an answer name its source "portfolio_risk, FinLit, 1 year daily to 17 Dec 2026", the internal name of the
tool it called. Every answer now goes through `shape.tool_names` with the other mends (after `clean_links` and `plain_words`, whichever engine wrote
it): each tool's internal name, with or without code marks, becomes the tool's own title (`TOOL_TITLES` in `ask/api.py`, from `tools.BY_NAME`:
"Portfolio risk", "Company card"). Only snake_case tool names are replaced, so an everyday word is never touched. Tests:
`backend/tests/test_ask_tool_names_867.py`.

Point 4: the same run saw a source written "UltraTech presentation, via Multibagg". FinLit never takes a text, a table or a figure from a competitor,
and never cites one. The web search never reads a competitor's site (`tools.COMPETITOR_DOMAINS` as the web search's `blocked_domains`, one fixed
list, so the tool list stays one cache entry); the answer rules say to cite the company's own filing, an exchange, a regulator or an official source;
and `shape.competitors` takes a competitor's credit ("via Multibagg", "(Multibagg)", "According to Multibagg, ...") or link out of every answer,
keeping the source the competitor named ("UltraTech presentation"). To keep another competitor out, add its domain to `COMPETITOR_DOMAINS` and its
name to `shape.COMPETITOR_NAMES`. Tests: `backend/tests/test_ask_sources_867.py`.

- One "Sources:" line (the owner's signed-in check, 21 Dec 2026: an answer on TCS's dividends ended with two). `shape.one_sources` merges every
  "Sources:" line, inline or a list under a bare "Sources:", into one line where the last one stood, each source once and in the order written
  (split on ";" only, as a source's name can hold commas). Same pass as `clean_links`. Tests: `backend/tests/test_ask_one_sources_867.py`.
- The owner's signed-in check of 22 Dec 2026, three more mends in the same pass (tests: `backend/tests/test_ask_mends_867.py`):
  - **A repeated "date not given"** (a watchlist answer cited every name "... FinLit watchlists, date not given"): said on two names or more, it is
    dropped from all of them (`shape.one_date_note`); said once, it stays.
  - **No stance without a measure** (the portfolio-risk answer said its risk "cannot be measured yet" and still ended "Stance: Mixed"): an answer
    that says its measure could not be made gives no "Stance:" line (`shape.no_stance_unmeasured`); the plain summary line under it stays.
  - **FinLit's reads named** (that answer named no source): an answer about the member's own data (it read `get_my_*` or `portfolio_risk`) with no
    "Sources:" line ends with one naming its FinLit reads by their titles, "Sources: FinLit: My equity portfolio, Portfolio risk"
    (`shape.sources_line`); the web search is never named there. Other answers carry FinLit's page links as before.
