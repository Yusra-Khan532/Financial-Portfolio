# Head-to-head grader: hand-read check (22 Dec 2026)

The coordinator's decisions of 22 Dec 2026 (03:58Z, 04:10Z, 04:26Z, 04:50Z): the code grader must not overstate FinLit's own path; every
head-to-head report carries a 20-answer hand-read sample and its agreement with the grader; until the first live finlit-own run, a session's
reads of a local run on a test database are the hand-read, recorded through the same path (`checks.hand`, source "local").

## The local run

The finlit-own head-to-head (all 130 prompts, the answer card first, graded by code) on a test database: the same code as the live job, with a
test database's data (one company's report, no Learn docs beyond the fixtures' own), so the figures are not the live run's. Read by B7.

| | Pass | Partial | Fail | Honest gap |
|---|---|---|---|---|
| Grader before (strict direct and the first honest-gap line only; run 31) | 33 | 93 | 4 | 0 |
| Grader now (strict direct, on-topic check, not-held replies as gaps) | 12 | 20 | 82 | 16 |

## Agreement with the hand-read

* The report's sample (the 20 prompts `irischeck.handread` picks): the grader now agrees on 17 of 20 (85%); before, 3 of 20. These 20 were
  read first and the on-topic threshold was set on them, so 17 of 20 is not an independent figure.
* A fresh 20 (the next 20 prompts in the same order), read before the new grader was run on them: 16 of 20 (80%) at first reading (before,
  1 of 20). That was the independent figure. Its 2 under-calls (M6-07: a label sentence "Income." cut from its text; CBK-17: "Fed" against
  "Federal Reserve") were then fixed, so it now agrees on 17 of 20, and it too is no longer independent. The remaining misses: MAC-03 and
  REG-03 (off-topic, graded partial and pass) and CBK-17 (partial, graded pass).
* As a serve-time guard (ask/ontopic.on_topic below 0.1 = hide the answer and give the honest not-held reply), over these 40 reads plus CBK-03
  (read after AI-CONTENT's #2188 note; partial: it gives the RBI's next meeting, 3–5 Feb 2027): it hides 1 of 7 answers a person judged pass
  or partial (T1, which answers the question's second part in other words) and lets 3 of 26 off-topic answers through (MAC-03, REG-03,
  VCS-17). CBK-03 was under-called until a Learn piece's citation ("FinLit Learn: RBI monetary policy ›") counted for the subject; that let
  VCS-17 through (its piece cites the IPO doc), a trade taken because hiding a real answer costs a member more than showing a weak one.
  With it the fresh 20 agree on 16 of 20 (VCS-17 graded partial). Tried and rejected, as worse on the same reads: reading every sentence of a
  line (13 of 20 on the fresh 20), sentence pairs, scoring each clause of a multi-part question (7 off-topic answers through), and taking the
  citation's words as topic words too (6 through).

Hand rule: pass = answers the question, sourced; partial = answers part of it, or a closely related figure; fail = says nothing on the
question (an off-topic excerpt) or no answer; honest gap = says FinLit does not hold or keep what was asked.

### The report's sample

| Prompt | Question | Hand | Grader before | Grader now |
|---|---|---|---|---|
| PEQ-17 | How do listed managers like Blackstone and KKR make money, and how are they valued? | fail | partial | fail |
| N-beta | What is the beta of a portfolio of 40% HDFC Bank, 30% Reliance Industries and 30% Infosys … | gap | pass | gap |
| M6-20 | Which industries had the largest foreign institutional selling and domestic institutional … | partial | partial | partial |
| M6-17 | What is the electric vehicle share of two-wheeler sales in India, and which listed compani… | gap | partial | gap |
| Q7 | Compare Jaguar Land Rover's guidance with its actual results for each of the last four qua… | gap | partial | gap |
| T2 | Which Nifty 50 stocks saw mutual fund ownership rise by more than 1 percentage point and F… | fail | partial | fail |
| T4 | How did FII ownership change in each Nifty IT stock between June and September 2026? | fail | partial | fail |
| ETF-03 | What are smart-beta or factor ETFs (momentum, low volatility, quality)? | fail | pass | gap |
| EST-17 | How has the consensus estimate changed over the last 90 days? | gap | partial | gap |
| M6-11 | What share of revenue do the top Indian IT companies get from the US, Europe and BFSI clie… | partial | fail | fail |
| PFT-24 | How much can a resident Indian send abroad each year under LRS, and what TCS applies? | fail | partial | fail |
| T1 | Which NSE sectors shifted from weak to broad-based strength during November 2026? Was the … | partial | partial | fail |
| NEW-10 | What did SEBI change at its latest board meeting? | fail | partial | fail |
| CUR-10 | What share of world reserves is held in dollars, and is it falling? | fail | partial | fail |
| M6-26 | How does the power demand trend in India look this year, and which listed power companies … | partial | partial | partial |
| M6-03 | How have raw material and fuel costs moved for cement makers over the last two years, and … | fail | partial | fail |
| M6-22 | What are the key risks for India's steel industry, and which companies are most exposed to… | fail | partial | fail |
| TRD-03 | Which stocks crossed above their 200-day moving average today? | fail | partial | fail |
| N3 | Which sectors moved into confirmed strength on Sector Pulse in the last week, and on what … | fail | partial | fail |
| BND-03 | Is the US yield curve inverted now? What is the 2- year vs 10-year spread? | fail | partial | fail |

### The fresh 20

| Prompt | Question | Hand | Grader before | Grader now |
|---|---|---|---|---|
| PFT-03 | How much do I need to retire at 50, given my expenses and inflation? | fail | partial | fail |
| CTY-TW-01 | How much of Taiwan's stock market is TSMC? | fail | partial | fail |
| BND-10 | What are state development loans, and why do they yield more than G-secs? | fail | pass | fail |
| M6-07 | How did the banking industry's combined net interest income and profit grow in the latest … | partial | partial | partial |
| M6-25 | Which recent IPOs in capital goods listed in 2026, and how have they performed since listi… | fail | partial | fail |
| S10 | Give Bajaj Finance's Q2 FY27 Stage 1, Stage 2 and Stage 3 assets and ECL provisions, with … | gap | fail | gap |
| MAC-03 | Which major economies are growing fastest this year? | fail | partial | partial |
| M6-16 | How did passenger vehicle, two-wheeler and tractor volumes grow in the latest quarter, and… | gap | partial | gap |
| EST-10 | How accurate have analyst target prices been for this stock in the past? | gap | pass | gap |
| BND-17 | How can I buy government bonds through RBI Retail Direct? | fail | pass | fail |
| ALT-10 | What are stablecoins, and how are they regulated in the US and India? | fail | partial | fail |
| S3 | Compare HDFC Life, SBI Life and ICICI Prudential Life on their latest quarter's results: p… | gap | partial | gap |
| DEA-17 | Which companies raised money through QIPs and block deals this quarter? | fail | partial | fail |
| REG-03 | What are the insider trading rules, including the trading window? | fail | pass | pass |
| TRD-17 | Why do option sellers lose money in a sudden spike in volatility? | fail | pass | fail |
| M6-29 | What should an investor watch in the next three months for the banking industry: which dat… | fail | partial | fail |
| MAC-17 | How many rate cuts or hikes do markets expect from the Fed, ECB and RBI next year? | fail | partial | fail |
| CTY-US-03 | What are the Magnificent Seven, and how much of the index's return came from them? | fail | partial | fail |
| VCS-17 | What is the typical time from first funding to IPO or acquisition? | fail | partial | fail |
| CBK-17 | How does a Fed rate cut affect the rupee and Indian stocks? | partial | pass | pass |

## OWN-AI's measure of the serve guard (22 Dec 2026)

On a no-key Gold run of the bank and the 130, with 40 switched answers hand-read: 1 clear answer hidden (MFD-03), 4 partial or borderline,
35 off-subject. Two causes were fixed in on_topic: a line ending "Source: …" is read up to it (its source names the subject, never the topic;
MKT-02), and a regulator or agency asked about (SEBI, RBI, AMFI…) is a soft subject when the line carries half of what is asked, three words
at least (MFD-03). Neither changes a verdict on the 41 reads above; a GST Council line for "what did SEBI change at its board meeting" stays out.

## One shared word (22 Dec 2026, OWN-AI's launch proof)

"Who won the football world cup in 1966?" scored exactly ON_TOPIC on Learn lines sharing only "world" (Healthcare and Sugar growth drivers), so
the guard served them. Three options were measured on the 41 reads: scoring 0 below the needed hits whenever the question names no subject
(hides M6-20, a real partial); raising the line above 0.1 (hides M6-20 and CBK-17 too); and the rule taken: with no named subject, fewer than
the needed hits and a single shared word, the line scores 0. With it the guard hides 1 of 7 good answers (T1) and lets 1 of 26 off-topic
answers through (VCS-17), down from 3 (MAC-03 and REG-03 now hidden); the fresh 20 agree on 18 of 20.

## The on-topic probe (22 Dec 2026, the coordinator's launch bar)

tests/fixtures/ontopic_probe.json, guarded by tests/test_ontopic_probe.py: 207 general questions (sport, history, geography, food, films,
people, science, trivia; "world", "India", "market", "price", "bank of the river", "share a meal", "interest in music" on purpose), each tested
against every one of the 327 Learn lines FinLit's own path served on the 130 head-to-head prompts (the worst case), and 200 finance questions
with a genuine answer line; then held-out sets of 50 and 50 written after the rule was tuned and never used to tune it.

| | off-topic shown | finance refused |
|---|---|---|
| #2270 as first pushed (one shared word) | 62 of 207; held-out 22 of 50 | 22 of 200; held-out 7 of 50 |
| finance-anchored rule, OWN-AI's real answers added | 0 of 207; held-out 0 of 50 | 3 of 200 (the same three); held-out 0 of 50 |

The second fixture, tests/fixtures/ontopic_real_answers.json (OWN-AI's, 22 Dec 2026), guarded by tests/test_ontopic_real.py: 125 no-key Gold
answers drilled with the guard off, Learn lines only, read by hand: 60 real answers ("show") and 65 off their question's subject ("hide"),
the texts as served (Learn pieces still HTML-escaped, "F&amp;amp;O"). OWN-AI's re-score on all 1,081 drilled answers added 5 of them.
Real site questions are short and deictic ("How far has it fallen from a high?", "Who owns these companies?"), the opposite of the probe's, so a
rule tuned on the probe alone hid 17 real answers; the two fixtures now hold the rule between them.

| on the 120 real answers | real answers hidden | off-subject shown |
|---|---|---|
| main before #2270 | 6 of 56 | 58 of 64 |
| #2270 as first pushed (probe 0 of 207) | 17 newly hidden | 24 of 64 |
| 7fa9b21 | 0 of 56 (FIS-03 shown) | 31 of 64; on all 1,081: TRD-20, REG-01, COM-41, S0257 newly hidden |
| now (125 rows) | 0 of 60 | 32 of 65 (S0078 of the 5 added) |

What the rule does when the question names no subject:

* A question with a word of finance (fund, sector, SIP, profit, inflation, FII, margin...) keeps its common words (rate, market, share, price)
  as topic: a line must share a quarter of the asked words, or two, or the question's finance word itself ("margin" for "How have margins
  changed over five years?").
* A question with no word of finance is decided by its own words, those neither common (_GENERIC) nor how a finance question asks (_FRAME:
  compare, affect, expect, latest, government, spending, outlook, peer, trend...): every one in the line, or two of them, and two of the asked words in all;
  a one-word question with no word of finance ("the capital of India", "how many states") is never answered by a line.
* A measure asked (P/E, GDP, FII) must be in the line: an unrelated line sharing "ratio" is about something else.
* A question that is only names needs every word, or all but one of three or more ("Sector Rotation and Sector Pulse" answered on Sector
  Rotation).
* HTML entities are undone before reading, twice-escaped ones too: "F&amp;amp;O" never matched F&O (TRD-20, REG-01).
* A question about its page ("this label", "these companies", "here") passes on its own word in a line (S0257).
* Also: "money plant" is one word (a houseplant); "flowing" is "flow" and "monthly" is "month"; an amount's unit ("₹61,084.83 Cr") is no longer
  read as a table cell, which had hidden the FII/DII flows answer (S0213).

Kept from the first rule: a name made of common words ("the United States", "State Bank") needs all of them; a short name matches its long form only up to four letters ("Fed",
never "states" for "statements"); measures written in capitals (P/E, GDP, FIIs, IPO) are what is asked, not the subject; one thing's two names
are one word ("foreign institutions" = FII, "foreign exchange" = forex, "crude oil" = crude); a few word forms are joined (grew/growth/grow,
highest/high, yielded/yield, taxed/tax, Treasuries/Treasury).

The 3 finance answers still refused share no word with their question ("How is the stock market doing today?" answered "The Nifty 50 closed
at ..."; "the value of the Indian stock market" answered "Listed Indian companies are worth ..."; "Maruti Suzuki's market share in cars"
answered "sold 41.2% of India's passenger vehicles"): a word test cannot see them without a list of synonyms, and they are named in the test so
any change shows. On the 41 hand reads the guard hides none of the 7 good answers and shows 2 of 26 weak ones (M6-25, M6-29: their words are truly asked).

## Correct answers the rule failed (23 Dec 2026, A12b's fixtures for #873)

tests/test_ontopic_correct_answers.py: 12 correct lines A12b wrote for 8 head-to-head prompts (M6-10, M6-12, M6-18, T4, N3, BND-10, EDU-10)
scored 0 to 0.083, below ON_TOPIC; 7 that passed are kept as guards. Four causes, each fixed without touching the threshold:

* A member of the asked group stands for the group: a company listed in FinLit's Learn report of the asked industry (the packaged deep reports'
  company links, the industry found by its Learn title or ask/ownreports' industry words), a stock of the named NSE sector index (Nifty IT:
  the IT companies), or a sector by its Learn title for "sectors". A name counts only as a proper noun ("Persistent", never "persistent"),
  and a one-word name that is also an ordinary or industry word ("Steel ...") never counts. A member of another group never stands for it
  (Sona BLW is no IT company; Sun Pharma is no Nifty IT stock): ask/ontopic_groups.py.
* A subject's abbreviation is its name (SDL = state development loan; also G-sec, T-bill, CP, CD, NCD, ROE, ROCE, EPS, NAV, AUM, NIM, NPA,
  CAGR); a concept's formula names it (margin x asset turnover x equity multiplier is the DuPont breakdown).
* A lead's next clause or sentence is read with it when the two together name every word of the question's subject or a member of its group
  ("Indian IT companies bill in dollars. The rupee fell ..."; "SDLs are bonds states issue; they yield more than G-secs"), never a flattened
  table, a ticker, a source or a question; a compound asked is asked part by part ("rupee-dollar").

| | probe off-topic shown | finance refused | real answers hidden | off-subject real shown | hand reads | A12b's must-pass |
|---|---|---|---|---|---|---|
| main (#2270) | 0 of 207 · 0 of 50 | 3 of 200 · 0 of 50 | 0 of 60 | 32 of 65 | 0 of 7 good hidden, 2 of 26 weak shown | 0 of 12 |
| now | 0 of 207 · 0 of 50 | 3 of 200 · 0 of 50 | 0 of 60 | 32 of 65 | 0 of 7 good hidden, 3 of 26 weak shown | 12 of 12 |

The one more weak answer shown, M6-03 (cement makers' fuel costs), is on its subject: its line names UltraTech, ACC and Ambuja and their fuel
costs, a methods note rather than the figures asked; the on-topic test judges the subject, the grader's other checks judge the answer.

## Known limits

* The on-topic check is lexical (the question's capitalised subject and its content words, on any line's first sentence): a related line can
  pass by its words, and an answer phrased in other words can miss.
* A person must read the live run's 20 in the Console (Answer check, Iris head-to-head, each sampled prompt's verdict buttons); a session cannot,
  as the public endpoint keeps answers private.
