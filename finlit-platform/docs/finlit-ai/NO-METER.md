# Questions without a meter (FinLit AI plan D11, task #850, 18 Dec 2026)

PLAN.md D11: "once most answers cost nothing (B3, B6), every plan can ask far more than Multibagg's plan limits allow." B6's decision
(NO-API.md "B6") puts the free routes first: answer cards (B3), quoted sentences (F5), the own writer's ready answers once their gate passes
(F6), the outside model only while its mode is on, then "what FinLit has" (B7). This step makes the plan's allowance follow that order.

## The switch
`ask_no_meter` in Console > Data health > Features (the `feature_flags` table, migration 305). **Off** at deploy: it changes what each plan's
allowance means, so the owner switches it on. Off, nothing changes. Read at most every 30 seconds; when it cannot be read, off. Flipping it in
Console takes effect at once on the worker that served the request and within 30 seconds on the others.

## The rule (`backend/finlit/ask/meter.py`, `counts`)
A question is taken from the plan's month **only when an outside AI model wrote its answer**. Already free before this step and unchanged: the
local mode and every no-model answer of the ladder (F2, B7), a repeated question answered from the cache, the guard (a password or card number
in the question) and the fixed advice reply, the member's facts and actions (D16, D18), the portfolio SWOT. B3's answer cards are free in their
own pull request (#1833 stack).

## What the switch adds
1. **Free routes first, for every plan.** A first question (not a follow-up, not "Go deeper", not an administrator's test question, not "what's
   new in my holdings") is tried on the free routes after the guard and the advice reply and before the plan's allowance:
   - the own writer's **ready answer** to that very question: the same words once word order and the small words are set aside, never a near
     question (a ready answer about TCS must never answer a question about Infosys); only while the own writer's 14-day gate has passed
     (`ownwriter.live_ready`: every one of the last 14 days scored, own at least equal to outside on 20 or more questions); kept answers of the
     last 72 hours; read from Postgres at most every 10 minutes;
   - else the **B3 answer card**, when it is in (`ladder.card_hook`), within 4 seconds.
   This reaches the Free plan and a member whose month is used up too: they get the ready answer or the card, not only FinLit's data.
2. **Said plainly.** The `done` event carries `meter: "free"`, `counted: false` and the route (`free`: "ready" or "card"); `meta` and
   `/api/ask/quota` carry `noMeter: true`. The panel shows "Free answer · did not use a question" under such an answer (and under any other
   answer the server did not count, except the advice reply, which has its own line), the allowance box adds "Answers from FinLit's own data,
   without an outside AI model, are free and do not use one", and the ⓘ note says the same. On the Free plan the tag is not shown (there is no
   allowance to keep).
3. **Abuse limits stay.** Every question keeps the 6 a minute per member and the site-wide limits. Free answers have their own on top: at most
   **300 a member a day** and **600 an address an hour** (an office or a college behind one address), counted in Redis before the route is
   tried. Past either, the question goes on the usual path (and is counted if a model writes it). Redis down: no free route (fail closed), the
   usual path answers. The 2 GB server is never asked for more than a dictionary lookup and one Redis pipeline per question.

## Load, measured (scripts/no_meter_load.py, 18 Dec 2026, this repository's test Postgres and Redis)
1,000 members asking 12 questions each (12,000 questions, a busy day; a person reading hard asks well under 12), with 150 ready answers (the own
writer's nightly most):

| Measure | Value |
|---|---|
| Time the switch adds per question (switch, limits, ready-answer lookup) | 0.14 ms (1.68 s for all 12,000) |
| Redis keys the limits add | 2,000 (one a member a day, one an address an hour; each expires itself) |
| Peak memory of the process | 99 MB (the 150 ready answers are about 0.2 MB of it) |
| Postgres reads | the switch at most every 30 s, the ready answers and the gate at most every 10 minutes, per worker |

A free answer costs less than a written one: no model call, no tool round trips; the card's own reads are B3's (measured there).

## What is counted where
- `ask:free:served:<day>` (Redis, 40 days): free answers by route, no member and no words.
- The scorecard's served paths (`served`, "computed") include them.

## Open
- The owner's switch (Console > Data health > Features > "FinLit AI: questions without a meter").
- The share served free once B3's cards and F6's gate are live (read `ask:free:served:<day>`).
- F5's quoted sentences join the free routes when F5 lands (its own pull request).
