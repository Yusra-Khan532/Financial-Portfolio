# FinLit AI with every outside key off: readiness (OWN-AI, 22 Dec 2026)

**The owner's decision (22 Dec 2026):** once FinLit AI is ready, Gold members get 500 questions a month and Platinum members 1,000. There is
no API key, so FinLit relies only on its own AI: "if you feel that anywhere it is lagging or it will not work properly in the future, so please
fix that whatever it needs." This file holds the measured state with all outside keys off, every dead end and weak answer class, the fix and
owner for each, the capacity math for the quotas, and the bar each local path must meet before the outside path is switched off. It is read
with `NO-API.md` (steps F0-F8). Every number here is measured unless it says otherwise.

## 1. How it was measured
- **Script:** `backend/scripts/nokey_readiness.py`. It asks every question of the bank (`finlit/ask/qbank.json`, 596 questions) through the
  site's own `POST /api/ask` in this process (`ask/irisjob.private_app`). Every outside key is empty, `ai_outside` is forced off and the network
  guard is on. Each question is asked three ways: as the drill's administrator with the Answer check flag, as a Gold member and as a Platinum
  member. For each answer it records the path that served it, the status, the seconds, the process's peak memory while answering, and the
  bank's code-check score (`ask/bankcheck.fixed`). It also records the on-topic test from section 3.
- **Store:** a fresh local database, migrated, with RELIANCE ingested from the recorded fixtures and the repository's 383 Learn docs (26,360
  pieces). It holds **one company's figures**, so company questions read worse here than on the live store, which holds every company. The
  live store is not measured here; the daily drill measures it from PR1 on (section 6).
- **Machine:** a 4-core cloud container, Postgres 16 and Redis on the same machine. The live t3.small has 2 burstable vCPUs, so live seconds
  will be higher (section 4).
- **The frozen retrieval set** (`mf_meta` `doc-search-testset`) lives only in the live database. It is not measured here; the weekly
  `doc-search-test` job already runs it with no key (F2).

## 2. Results (main at 359b6d5 with PR1, 22 Dec 2026)
PR1 also fixed how the drill reads. The private app now serves every route as the asker. Before, FinLit Learn's pieces route read a
visitor, so it searched only the free sections, never the paid ones a Gold member opens. The numbers below are with that fix. The first
report to the coordinator, made before it, had 365 weak lists and 24 slow company reads of about 9 s.
**Dead ends: 0 of 596 on every path.** No 503, no blank, no error, no timeout, no answer that is only a working note, and no outside call.

| Path that answered (Gold member) | Questions | Share |
|---|---|---|
| Data rung: a list of FinLit Learn pieces and company figures, with sources | 549 | 92.1% |
| Answer card (terms 12, calculation 10, definition 4) | 26 | 4.4% |
| Advice refusal (fixed reply) | 8 | 1.3% |
| Asked back with choices (clarify) | 7 | 1.2% |
| "FinLit does not keep analysts' estimates" (fixed reply) | 6 | 1.0% |

Platinum answers on the same paths. The drill's administrator (Answer check flag) got 0 cards before PR1: data 581, refusal 8, fixed 6,
"what FinLit has" 1. After PR1 it gets the same 26 cards a member gets.

| Measure | Gold | Drill (admin), after PR1 |
|---|---|---|
| p50 / p95 / slowest | 0.09 s / 0.19 s / 9.1 s | 0.09 s / 0.19 s / 0.56 s |
| Answers taking 10 s or more | 0 | 0 |
| Peak memory of the web process | 182 MB (baseline 151 MB) | 188 MB (baseline 151 MB) |
| Mean bank code-check score | 87.6 | 88.0 |

**Peak memory by path:** about 182 to 188 MB on every path (data, card, refusal, clarify). A single answer adds about 30 MB to the process.

**Bursts in one web process (Gold, random bank questions, all answered):**

| Concurrent askers | All answered in | Slowest | Peak memory |
|---|---|---|---|
| 20 | 2.8 s | 2.8 s | 211 MB (+57) |
| 50 | 5.2 s | 5.2 s | 214 MB (+60) |
| 100 (with PR2 and PR3) | 6.0 s | 6.0 s | 220 MB (+69) |
| 200 (with PR2 and PR3) | 8.4 s | 8.4 s | 218 MB (+67) |

Memory does not grow with the number of askers past about 50 (the reads are small and short-lived), so pacing is about time, not memory.

## 3. Weak answers, by class (what "no dead end" hides)
The bank's code checks are lenient: a list of pieces that mention the right kind of thing scores 80 to 100. So the readiness bar adds a
measure of whether an answer is about the question.

**On-topic test** (`drill.on_topic`, shipped in PR1): an answer that is a piece list is **weak** when none of its pieces carries at least half
of the question's own words (the ladder's word rule: `ladder._WORD` less `ladder._COMMON`).

| Class | Count (Gold) | Samples | Fix | Owner |
|---|---|---|---|---|
| W1. Piece list with no piece on the question | **330 of 549** piece lists (60%) | "Is the world heading into a recession?" gets Carbon Black method notes. "When are the next results, and the dividend record date?" gets Iron & Steel sources. "How does a DCF work, step by step?" gets FMCG "not covered here" notes | PR3 drops the off-topic pieces, and an empty list becomes the honest "what FinLit has on this". PR2 writes a quoted answer from the on-topic ones | OWN-AI; the hook in `ask/ladder.py` is agreed with B7 |
| W2. Explain / why / how answered by a raw list, with no answer sentence | about 190 (EXP 166, HOW 22) | "How do currency futures on NSE work?" gets BSE's share of options turnover | F5 quoted-sentence answers (PR2): the best sentences of the on-topic pieces, each with its source and date, figures traced (B4), advice-checked | OWN-AI (F5) |
| W3. Company figures for a named company not answered by a card | 206 FACT and 43 CMP questions on the data rung (on the local store: one company) | "What is Bajaj Finance's ROE?" or "Compare TCS, Infosys and HCL Tech" get pieces | wider cards (B3, E1); re-measure on the live store (from PR1's drill record) | B3 (cards) |
| W4. Slow company reads | before PR1's read fix: 24 answers of about 9.1 s and 1 of 15.1 s; after it: 1 of 9.1 s (Gold), slowest 0.56 s (drill) | a visitor's reads of companies not in the local store waited out their limit (`ladder.FALLBACK_SECONDS` 12 s) | measure live (PR1's latency in the drill record); if anything is above 10 s live, each company read gets its own short limit, run in parallel | OWN-AI with B7 |
| W5. A follow-up never gets a card with no key | not in the bank (single questions); `test_ask_cards_767` shows it | "What is ROE?" asked after an earlier question gets the data rung | a follow-up that stands on its own words gets its card | B3 |
| W6. The drill did not see the cards | 26 of 596 | the Answer check flag skipped cards, so the daily drill never measured what a member gets | **fixed in PR1**: with no key or in local mode, a test question gets the card | OWN-AI |

## 4. Capacity for Gold 500 and Platinum 1,000 a month
**Worst case:** every Platinum member asks in the same evening hour. Every answer with no key is a no-model answer (card, quoted sentences,
data rung, precomputed answer), so its cost is database reads and Python. No model runs on our server at request time (NO-API.md B6).

- **Per member, already enforced:** at most 6 questions a minute (`ask:min`), so at most 360 an hour. The monthly allowance
  (`ask/quota.py`, B3's #2121 sets 500 and 1,000) is taken atomically in Postgres.
- **Per process, measured:** about 10 answers a second at a 50-question burst, on 4 cores (50 in 5.2 s). The live site runs 2 workers in a
  500 MB container (`backend/Dockerfile`, `deploy/aws` `APP_MEM_LIMIT`).
- **The t3.small's CPU credits** (not measured here): a t3.small earns 20% of each vCPU as its baseline. In a long busy hour with no credits
  left, assume a tenth of the measured rate, about 1 answer a second per worker: 2 a second, **7,200 answers an hour**.
- **Platinum demand:** 1,000 a month is about 33 a day. If every Platinum member asks a whole day's share in the same hour, N members need
  33·N answers in that hour. At 7,200 an hour, the server keeps up with **about 218 Platinum members** at the credit-less floor, and about
  10 times that with credits. Members asking at the 6-a-minute cap: 20 at once is 2 a second, the floor.
- **Memory:** 50 at once in one worker is about 214 MB. Two workers each at 214 MB is about 430 MB, under the 500 MB limit with about 70 MB to
  spare. A live worker's baseline after warm-ups is not measured here; it is read from hostwatch before any change.

**Our own models in the web process, measured (22 Dec 2026, this container):**

| Model | Added to one web process | Speed | Quality gain on the bank | Decision |
|---|---|---|---|---|
| bge-small int8 query vector (`OWN_QUERY_VECTORS=on`; the 26,906 pieces embedded locally by `own-embed`: 318 MB in the job, about 28 minutes) | +140 MB at its peak (322 MB against 182 MB); p50 0.08 s to 0.26 s | | quoted answers 80 against 84; weak lists 65 against 71: no real gain | not in the web process; worth a shared process (task #898) only together with a measured gain |
| MiniLM-L6 int8 cross-encoder (`ownrank`) | +75 MB (66 MB to load, 9 MB while scoring) | 1.9 to 6 ms a pair | off-subject quoted sentences score below 0 (read on 30) | not in the web process (2 workers at a 50-question burst would pass 500 MB); used in a nightly job instead (precomputed answers, section 6) or a shared process |

**Pacing that keeps every answer under the targets** (figure answers under 10 s; PR4, after PR1-PR3):
1. Per worker, at most 8 no-model answers run at once (an `asyncio.Semaphore`). That bounds memory to about baseline + 60 MB at any burst.
2. A question waiting for a slot holds its place for at most 8 s. The stream says "Answering…" at once, so the member sees it start. Past
   8 s it gets the answer card or "what FinLit has" at once, never an error. Its question is not counted.
3. The 6-a-minute cap per member stays. Its message tells the member when they can ask next (B3's quota work keeps the wording).
4. Precomputed answers (F6 rung `own`) and answer cards are read from Redis or Postgres in milliseconds, so the share they cover adds no load.

To re-measure on the live server before launch: the drill's own latency and peak (PR1) on the live store, and one burst of 20 run by the
coordinator in the quiet gap only (CLAUDE.md: never disturb visitors).

## 5. The bar each local path meets before the outside path is switched off
NO-API.md says local must be at least equal on the same checks. Measured daily by the drill (`ask:drill:last`, scorecard "Unanswered"):

| Path | Bar before switching outside off |
|---|---|
| Every path | 0 dead ends; 0 outside calls refused (`outsideCallsRefused`); 0 working notes |
| Answer cards (B3) | every figure traced to its source (`ask_cards_eval.py`: 0 untraced); 0 answers on the wrong subject in a read sample of 30 |
| Quoted-sentence answers (F5) | every sentence a quote of an on-topic piece with its source and date; every figure traced (B4); the advice check passes; bank code-check score within 5 points of outside mode on the same questions (`correct.gap` ≤ 5) |
| Data rung | weak lists (`weakLists`) 0; an off-topic list becomes "what FinLit has", never a list of unrelated pieces |
| Precomputed answers (F6) | its existing gate: 14 days in a row at least equal (`ownwriter.live_ready`) |
| Latency | p95 under 10 s on the drill (`latency.over10` = 0 for figure questions) |

## 6. The pull requests, in the order that removes the most weak answers first
1. **PR1, the drill measures what a member gets** (this file, `ask/drill.py`, `ask/scorecard.py`, one line in `ask/api.py`, the private
   app in `ask/irisjob.py`). With no key or in local mode, a test question gets the answer card. The private app's reads are now the
   asker's, so FinLit Learn's paid sections are searched as for a Gold member. The drill record adds `latency` (p50, p95, slowest, over
   10 s) and `weakLists` of `judgedLists`, and the scorecard shows both. Tests: `backend/tests/test_nokey_drill_member_path.py`.
2. **PR2, F5 quoted-sentence answers** for explain / why / how / what changed (W2, W1).
3. **PR3, the relevance gate on the data rung** (W1): off-topic pieces dropped; an empty list becomes "what FinLit has on this".
4. **PR4, pacing per worker** (section 4).
5. **Precomputed quoted answers, checked by our own re-ranker** (F6 groundwork, no model on the web server): every night, in the jobs
   container's quiet hours, the bank's and the most-asked questions get their quoted answer, and each sentence is scored by the MiniLM
   cross-encoder. Sentences below 0 are dropped. The answers that pass are stored and served at once by the ladder's `own` rung, under its
   existing checks.
6. Then: wider company cards with B3 (W3); the slow reads, if live shows them (W4); F4's shared question-vector and re-ranker process on
   the 2 GB server (task #898); the Prism summary and concall summaries locally (F3).
