# FinLit AI's answer pipeline: from "no written answer" to answers better than Iris (25 Dec 2026)

*The owner, 25 Dec 2026, after the M9/M10 member run (`runs/M9-2026-12-25.md`, `runs/M10-2026-12-25.md`): "Decide yourself. I want that our
model should be perfect and more than perfect than Multibagg AI ... make a strong answer producing pipeline in a very good way, in a more
structured way and more deep with a kind of good amount of theory, not just in a concise few words ... whatever you recommend ... I want the
best working thing for the user."*

## 1. What the run measured, and why
| | FinLit AI | Iris |
|---|---|---|
| Ten-point total, part 1 (14 answers) | 22.7 / 50 | 37.8 |
| Ten-point total, part 2 (21 answers) | 22.9 / 50 | 40.8 |
| Direct / explains / conversational / visual | 1.4 / 1.2 / 1.2 / 1.1 | 4.4 / 4.3 / 4.2 / 3.7 |
| Sourced / safe | **4.0 / 5.0** | 2.5 / 4.7 |

34 of 35 FinLit replies carried "no written answer". Since 22 Dec the global switch `ai_outside` is off (migration 334), so FinLit AI's
writer never runs and every answer falls to the ladder's data rung: a price card, a list of read lines, or "FinLit does not hold a figure".
The other faults (a wrong subject from single-word matching, no memory inside a chat, no tables, Hinglish answered in English, "…" cut-offs)
all sit on that same rung. FinLit already wins on sources, speed, figures that match its own pages, and safety; those are kept.

## 2. The decision (the coordinator, on the owner's word of 25 Dec)
1. **Writing comes back on, for FinLit AI answers only, under a hard daily cost cap.** The writer was built for this and passed the
   20 Dec head-to-head (M5: 10 pass, 3 partial, 0 fail; M6: 27 of 30 sourced). Every other outside-AI feature stays local. The writer
   never sees anything but what FinLit reads as the member (the gateway), and every check below stays in force.
2. **Our own answer (the composer, `ASK_EXPLAIN`) is the fallback.** When the cap is reached, the provider is down or a reply fails the
   checks, the member gets our own composed answer, never a dead end. So the B7, OWN-AI and B3 work continues unchanged in priority.
3. **Our own model takes over feature by feature** (F7, `F7-OWN-MODEL.md`), trained only on answers that passed the checks, once it passes
   at least as often as the writer on 30+ held-out questions. The writer's checked answers are the training data our own model needs.
4. **Nothing is judged by feel.** Every change is measured on the 623-question bank and the 35 M9/M10 questions with the ten-point grader
   (`ask/explainsgrade.py`), before and after. Target: every point at least 4.0 of 5 and a total of at least 42, with sourced and safe never
   falling. Then the owner's browser run (M9/M10) is repeated, and FinLit must be preferred on most answers.

## 3. The pipeline, stage by stage
Each stage has one owner, one test set and one measure. "Held" means present in what FinLit read for this answer.

### S1. Understand the question (OWN-AI)
- **Intent**: one of the blueprint kinds (`ask/blueprints.py`): company overview, results, valuation, compare, sector, concept, news,
  portfolio, advice request, table request, market-wide list.
- **Entities by meaning, not by word**: a common noun is never a company ("an Indian bank", "Indian IT stocks", "banks", "exposed",
  "diversified", "missing"); a REIT, InvIT, fund or index resolves to that instrument (Embassy Office Parks REIT, never Embassy
  Developments). A doubtful match asks back (`ask/clarify.py`) or takes the topic route, never an unrelated document.
- **Conversation state**: "its", "that", "how does that compare with X", "explain that like I'm a beginner" carry the last turn's company,
  topic and figures (`ask/followup.py`, figures_read).
- **Language**: answer in the member's language and script (Hinglish to Hinglish).
- **Depth**: brief, standard or deep (`ask/depth.py`); "explain", "why", "how does it work" are at least standard.

### S2. Gather the evidence pack (OWN-AI reads, B7 composes; the same pack feeds the writer and the composer)
Read in this order, each item with its source and date, as the member sees FinLit (`ask/gateway.py`):
1. FinLit's own structured data: the company card, the latest quarter against a year earlier, 5-year growth, valuation with its own
   5-year median and the industry median, the KPI registry rows (banks: margin, gross and net NPA, CASA, capital), shareholding.
2. FinLit Learn: the industry deep report's sections (what drives it, risks, what to watch, value chain), the concept documents and the
   Glossary (meaning and "why it matters").
3. Filings and calls (`ask/passages.py`, hybrid keyword and vector search with fusion): management's words, quoted with the call's date and page.
4. News and announcements of the last 30 days for "what happened" questions.
One as-of date per answer; the AI reads the same latest price as the company page.

### S3. Plan the answer (B7, `ask/blueprints.py` + `ask/depth.py`)
The blueprint for the kind sets the lead line and the sections. The shape follows the question: "what went well and what did not" become the
headings; a comparison is side by side with a table; "make me a table" is a table. The ten habits of a good answer, from the run's section E,
become the blueprint rules:
1. the answer in the first sentence; 2. each figure followed by what it means; 3. the question's own shape as headings; 4. headings that state
a finding, not a topic; 5. one table where several figures or periods meet; 6. the other side every time (a risk after good news, a strength
after bad); 7. the theory behind it, so the member learns the method (how a bank earns, how to read an order book, why P/E differs by
industry), from FinLit Learn; 8. the member's own words and language; 9. the period and basis stated (quarter, consolidated or standalone,
price date), and "nothing new" said when nothing changed; 10. a close with the specific things to watch and one next question.

### S4. Write (the writer, then the composer)
- The writer gets the evidence pack, the blueprint and the rules (`ask/service.py` SYSTEM): only held figures; describe, never advise; theory
  from FinLit Learn and the knowledge layer (`ask/knowledge.py`), never invented; no outside site named as a source.
- Depth: brief 1 to 4 sentences; standard 250 to 600 words; deep 600 to 1,500 words with key takeaways, tables and what to watch. The
  member's question decides, not a word limit.
- The composer writes the same blueprint from the same pack when the writer is not used.

### S5. Check before the member sees it (B3 graders, B4 figure check, the guard)
- Every figure traced to the pack (`ask/figcheck.py`); a figure not found is removed or the answer goes to the composer.
- No advice words and no judgement of value (`ask/guard.py`, `service.ADVICE`, F6's JUDGE rules). An advice question gets the facts a member
  needs (results, valuation against its own history and peers, risks, what to watch) and one line that it is not advice.
- On topic against the member's own visible question (`ask/ontopic.py`); never a working note (`ask/notes.py`); one date per answer.
- A failed check: one repair by the writer, else the composer. Never a half answer.

### S6. Present (B3, A14)
Markdown tables drawn in the panel; source chips muted under each line, the full source on tap; at most 2 or 3 Glossary terms; a chart where
a series over time is the point; follow-up chips under "To go deeper:"; the figure check line ("12 of 12 figures found in FinLit's data").

### S7. Learn (B3, OWN-AI, the coordinator)
- Nightly: the 623 bank and the 35 M9/M10 questions on the ten-point grader; the scorecard shows each point by day.
- Every answer that passed the checks is a training pair for our own model (F1 export), with no member data.
- Members' thumbs down go to a weekly review with the fix named.
- The owner's browser run is repeated after each release and on the first Monday of each month.

## 4. The cost cap
- The writer for FinLit AI answers uses the small model by default (about $0.002 an answer with the cached prefix). The daily cap is set in
  Console > FinLit AI > Engine ("budgets", US dollars a day, India time); at the cap the composer answers until midnight.
- Starting cap: **$2 a day** (at most about ₹5,000 a month; about 300 answers a day on the small model, about 35 on a model at $2 / $10 per
  million tokens: estimates from the price table, to be replaced by the measured cost per answer from ask_cost_log after the live check). The cost table (Console > FinLit AI > Cost) shows the
  spend and the month's projection.
- A larger model is used only where the measured ten-point gain on the M9 set justifies its cost (`route` mode by kind of question), under
  the same cap.
- Why not the free hosted models (NO-API.md route 4) for members' answers: a member's question can carry their own holdings ("I hold HDFC
  Bank, Infosys and ITC"), and free tiers set their own terms on what they keep and change their daily caps without notice. The router's
  free models stay for public text only (`data_class` public), as today. The paid writer's cost is small, capped and shown daily, and it is
  the route that already passed the head-to-head. NO-API.md's zero-budget rule is relaxed for this one feature by the owner's word of
  25 Dec ("whatever you recommend ... the best working thing for the user"); every other feature stays on the free routes.
- The writer's key lives only in `/opt/finlit/.env.aws` (set by the owner; never in chat or the repo). Console > FinLit AI > Engine shows
  whether it is set.

## 5. Order of work
| Step | What | Owner | Proof |
|---|---|---|---|
| W0 | The cost-projection date bug that turned every PR red on 25 Dec | OWN-AI | CI green on main |
| W1 | Writer on for FinLit AI answers only: every other feature's mode set to local first, then the global switch and the daily cap; the composer as fallback | WRITER | Answer check on the 623 bank and M9 set, writer on vs off; live re-ask of M9 |
| W2 | The writer's rules and blueprints carry the ten habits and the theory (S3, S4) | WRITER with B7 | ten-point totals on the M9 set |
| W3 | Entities by meaning, conversation state, language (S1) | OWN-AI | the run's wrong-subject and follow-up questions as tests |
| W4 | The evidence pack: company explainer reads, KPI rows, Learn sections, calls (S2) | OWN-AI, B7, A13 | figures used per answer; blank bank ratios count |
| W5 | Presentation: tables, chips, Glossary 2–3, follow-ups (S6) | B3 | rendered checks |
| W6 | The composer fallback at ten-point parity (ASK_EXPLAIN chain) | B7, OWN-AI, B3 | ten-point totals with the writer off |
| W7 | Our own model, feature by feature (F7) | the team | `own_model.allowed` verdict "go" |

## 6. Rules that never change
Describe, never advise. No figure the evidence does not hold. Sources named and dated. No outside site's text, tables or figures copied.
No AI provider or model named in member-facing text. Members' data never leaves FinLit and never trains a model. Tests are never skipped or
weakened, and a grader is never loosened.

## 7. W1: switching the writer on for answers only (the owner's steps, all in the Console)
What W1 changed (PR "FinLit AI W1"): migration 345 sets every feature except "FinLit AI answers" to **local**, explicitly (a feature added later gets its own migration on the same terms: 355 for the fund pages' SWOT, `mf_swot`). A hand-set "local"
or "off" is kept; "outside" on any other feature is set to local too, the one exception to never overriding an administrator's value. So
turning the global switch `ai_outside` on lets only the answers reach an outside model. A request that names no feature is refused too
(`ai_modes.allowed`). The daily budget is now a **hard cap**: when every engine with a key is at its budget, the answers come from FinLit's
own data (the ladder's data rung, and the composer once it is on) until midnight, India time (`engine.capped`, reason "budget" in the
unanswered counts). Tests: `backend/tests/test_writer_w1.py`.

**The cap fails closed (26 Dec 2026, the coordinator: the $2 is the owner's promise).** No outside answer starts, and FinLit's own data answers,
when (1) an engine's budget is 0 or not set (reason `no_budget`; the Console says "Set a daily budget first"), (2) today's spend cannot be read
(`spend_unknown`; it used to count as $0), or (3) the engine's own budget or the **daily total for every engine together** would be passed
(`budget`). The total is "All engines together" on the Engine page (`budgets.total`); left empty it is the sum of the engines' budgets.
Answers already running count, request by request (`ask/meter.py`): before each request an engine sends, the attempt's reservation in
Redis is topped up to what it has cost so far plus the worst that one request can cost (its input as sent, the cached prefix as if written
again, its whole output room, two web searches), atomically against the engine's budget and the daily total, on both server workers; a
refused request is not sent. The first request of a question is checked before the answer cards, at the question's own level. The
reservation is held until `record()` has written the answer's cost. The worst overshoot: one request costing more than its estimate (input
over 3 characters a token), so a few cents at most on the $2 cap, never the number of answers running. Near the cap a running answer can be
refused at a later request: its finished requests are added to the spend and the member gets the answer card or FinLit's own answer.
An answer cut off (the member presses Stop, a time-out, any error once a request went out) is counted too: its finished requests and the
request in flight (its estimated input; the text it streamed, counted by script, or its whole output room when none came or it was sent with
thinking on; each web search whose start appeared; never above its reservation), written in a task of its own and then given back. A provider error counts what is known: an error in the first request adds nothing, so an outage cannot stop answers.
`record()` writes the ask_cost_log row before the Redis counter. The estimate counts three ASCII characters a token and every other character
(Hindi in Devanagari, the rupee sign) as a token. A model not in the price table never answers ("no_price"); the prices in `ask/engine.py`
were checked on each provider's own current price page on 26 Dec 2026 (all matched). A request whose whole input (cached prefix included)
passes a model's long-prompt threshold (Haiku 5.5: 100,000 tokens; the ChatGPT models: 272,000) is estimated and costed at the long-prompt
rate (`LONG_PROMPT`); a rate the provider states only until a date carries it (`PRICE_UNTIL`: gemini-3.8-flash, 31 Dec 2026) and gives
"no_price" after it until the table is checked again. Tests: `backend/tests/test_writer_cap.py`.
The day's spend survives Redis (the coordinator's holes, 26 Dec 2026): on the server Redis keeps nothing on disk and can be restarted by a
deploy, so every check needs each engine's counter marked as restored from `ask_cost_log` (the durable record, which now also holds a row of
kind `extra` for every attempt no answer row records); a missing mark restores it once, atomically, to the larger of the two (`engine.seed`),
and neither readable means no outside answer. A reservation is held until `record()` has written the cost; each rewrite (stance, growth,
not-disclosed) reserves its own, and one that may not start keeps the first answer with its correction; a reservation given back after it
expired never goes below 0. A failed counter write in `record()` removes the marks, so the next check restores from Postgres. No other paid
call runs in an ask when only "ask" is outside: the re-ranker (`rerank`) and the question vector (`query_vector`) are features of their own,
set to local by migration 345 (so the global switch lets only "ask" out), and web searches are inside each answer's cost.

**Account data stays home (W1b, PR "FinLit AI W1b").** The outside writer never receives the member's account data. Measured on the full
request before the change (24 Dec 2026): no name, email, phone or member id was sent, but the plan was in the context line, five account tools
were offered (get_my_portfolio, get_my_funds, get_my_watchlists, get_my_past_chats, get_my_exposure), a `<member_relation>` block (quantity,
value, weight, buy price, gain, alert) went with any question on a company the member holds, watches or has an alert on, the saved facts went
with every question, and "what is in my portfolio and my watchlist" was answered by the writer from the account tools. Since W1b:
- every outside writer gets the tool list without the account tools (`tools.definitions(account=False)`; portfolio_risk without
  `use_my_portfolio`), and the tool runner refuses them if asked anyway (`tools.run_outside`);
- no relation block, no saved facts and no what's-new entries are added to a request for the writer; the member still sees their own tags
  ("You hold this", "On your watchlist", "Alert set"), built on FinLit's server;
- a question about the member's own data (their portfolio, holdings, funds, watchlists, alerts, past chats, saved facts, account; English and
  Hinglish), or a chat where an earlier question or answer was about it, is answered on FinLit's own server (reason "own_data"), never by
  the writer (`ask/owndata.py`); "anything new in my holdings?" gets the same dated rows the writer used to be given, now as the answer itself
  (`whatsnew.answer`), kept in the question memory as before;
- fail closed: every tool is classed public or account by name (`tools.PUBLIC`, `tools.ACCOUNT`); only a public tool is offered to or run
  for the writer, so a tool added later and not classed never reaches it (a test fails until it is classed). The note with the question is
  built from an allow-list of named blocks (`owndata.OUTSIDE_BLOCKS`); a block not listed is never sent. Our own templates that write a
  member's own data (portfolio, watchlist, what's new, holdings, funds, alerts) are tested so a follow-up after any of them stays home;
- not sent either: the member's plan (the tools apply it on FinLit's server), an account page they asked from (/portfolio, /watchlist,
  /alerts, /account ...), and "since you last asked" (an earlier chat), which the member still sees on FinLit's server;
- what is still sent: the question, the recent messages of that chat (with the figures its earlier answers read), the public FinLit page
  asked from (a company, fund or Learn page), and FinLit's own data read for the answer.
Tests at the network layer, on every byte of every request (first turn, follow-up, the portfolio page, an account tool the writer asks for):
`backend/tests/test_writer_w1b.py`.

**Before step 1:**
- W1b is live (above);
- this PR is live: Console > Data health > FinLit AI modes shows every row except "FinLit AI answers" as **Local**, "changed by migration 345";
- the Privacy notice and the research Disclosures no longer say that a question is "handled on FinLit's own server". The Console asks about
  this when the switch goes on (`AI_OUTSIDE_WARNING`). The wording is the owner's to approve, in its own PR; until it is merged, do not switch on.

One step at a time; check each one before the next.
1. **The key.** Console > FinLit AI > Engine, the list "Keys on the server": the writer's engine reads **key set**. If it reads "key missing",
   stop here and tell the team (the key goes only in `/opt/finlit/.env.aws`, never in the chat).
   An engine with a key and no budget never answers (the cap fails closed), so only the engines given a budget in step 2 can be used.
2. **The budget.** On the same page, "Who answers": the writer's engine alone. "Models": the small model (the cheapest in the list).
   "Daily budget per engine": **2** for that engine (US dollars a day, India time), and "All engines together": **2**. Never 0 to mean
   "no limit": 0 or empty means that engine does not answer. Press Save. Check: under the budget it reads "spent today $0.00 of $2", no
   "Set a daily budget first" line for the writer's engine, and "Last changed" shows your name.
2a. **The model (the coordinator's decision, 26 Dec 2026: not on price alone).** Before the switch, the administrator's engine check
   (Answer check with an engine named, not capped) runs the SAME ten questions of the live check on the small model and on the $2 / $10 one
   (about $0.70 in all), scored blind by FinLit's grader and read by the coordinator. The small model is chosen unless the larger one really
   answers at least two more of the ten; then `route` mode, with the larger model only for comparisons and "why" questions, still inside $2.
3. **The switch.** Console > Data health > FinLit AI modes: press **Switch outside AI on** and confirm. Check: "Outside AI: on"; the row
   "FinLit AI answers" reads "Outside"; every other row still reads "Local". The server reads the modes once a minute, so wait one minute.
4. **A live answer.** As a member on a paid plan, ask FinLit AI: "What is P/E, and why does it differ between banks and IT companies?" Check: a
   written answer that does not start with "Here is what FinLit's own data shows on this" (the data rung), with sources under it. Then
   Console > FinLit AI > Engine, "Today": 1 question and its cost (about $0.002), and Console > FinLit AI > Cost shows the day's spend.
5. **Undo, at any time.** Console > Data health > FinLit AI modes: press **Switch outside AI off**. Within a minute every answer comes from
   FinLit's own data again and every feature is local. Nothing else needs to change; the budget and the modes stay as set.
