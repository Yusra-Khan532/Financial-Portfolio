# FinLit AI upgrade plan after the 20 Dec 2026 member run ("100x better than Multibagg")

The owner, 20 Dec 2026: analyse the Multibagg FINAL REPORTs deeply, decide how the pipeline must change, write the plan where it is
remembered for a long time, then work to it without stopping. This file is that plan. Every FinLit AI session reads it after `PLAN.md`
and follows it. The evidence is in `runs/MULTIBAGG-2026-12-20.md`; the first routing is in `runs/MULTIBAGG-2026-12-20-ACTIONS.md`.
Nothing from Multibagg is copied: FinLit's figures come only from its own data, filings and official sources, and the wording describes,
never advises.

## 1. What the run proved (the short analysis)
- **FinLit already wins on trust and freshness.** Sources on 27 of 30 answers (Iris 8); every report current (theirs: 52 of 257 past
  90 days, data period mislabelled); sector sums, medians and basis stated (theirs: none); 5 of 5 top-company revenues match BSE.
- **FinLit loses on depth per company, not depth per report.** Their reports are shorter (27-31 min vs our 44-47) but carry
  per-company industry KPI tables (16 banks x CASA/NIM/GNPA/NNPA/PCR/credit cost/CRAR/RoA/RoE; IT deal wins and geography; pharma
  therapy and CDMO; autos EV share, capacity, exports). We have system figures and the leader only.
- **FinLit loses on topic breadth per industry.** Value chain, product split, seasonality, pricing power, ESG operating metrics, schemes
  (PLI), regulatory transition per company: present in theirs, missing as headings in ours.
- **FinLit AI loses by not reaching its own data.** It said "no combined figure exists" while our Banks report had it; it ended answers
  as working notes; it was slower (about 21 s vs 11 s) and noisier ("Since you last asked", tool names, codes).
- **FinLit loses on reach.** WhatsApp, morning brief, phone push, broker sync, memory and past-chat search: tasks exist (#859, #831,
  #854, #816, #781), most are green and merging.
- **Neither site has:** charts, figure-to-filing-page links in reports, guidance-vs-actual tracking, ownership and fund flows per
  industry, official alternate data inside the industry reports, a versioned "what changed since last month". These are where FinLit
  becomes not just better but different.

## 2. The structural changes to the pipeline (what changes and why)
The deep report pipeline becomes five layers, each owned, each measured. A report is built from layers, never written as one blob.

| Layer | What it is | Change | Owner |
|---|---|---|---|
| L1 Facts | the fact file per industry (deep_report_facts.py), from FinLit's database, filings and official series | add the **Industry KPI registry** (L1a), per-company KPI rows with document, page and date; ownership and flows per industry; official alternate-data series linked to industries; guidance vs actual from filings and calls | A13 session (new): tasks #887 (registry), #888 (facts for new aspects) |
| L2 Aspects | the STANDARD (42 aspects, 17 sections) | the aspect list becomes data: aspect id, levels and industries it applies to, the facts it needs, the questions it answers, its audit rule. New aspects from the run (#871) | A3-odd (A11) |
| L3 Writing | A3-auto: code fills every number, the model writes prose only around handles | one handle per aspect, so a new aspect is a new section, never a rewrite; prose held when weak, tables still publish | A3-auto (#862) |
| L4 Presentation | how a member reads it | **charts from the fact tables** (every chart with its data table and source), a **Key highlights** box built from facts, **every figure linked to its filing page**, a "What changed since the last version" panel, quick (10 min) and full views from one source | A14 session (new): task #890 |
| L5 Checks | the audit, on the runner and the server | every fault seen on either site becomes a check (#872); a report fails closed (held) on a missing number, two values for one measure, basis missing, period mislabelled, a 0.00 KPI that is filed, parts that do not add up, a competitor as source, advice words | A3-odd (#872), A3-auto runs it |

### L1a. The Industry KPI registry (the biggest gap)
- One registry file: for each NSE industry, the KPIs that industry is judged by, each with name, definition, unit, where it is filed
  (results, presentation, call), how it is read, and the reason shown when a company does not file it.
- First industries (by members' questions and the run): Banks (all four bank industries), IT services and software, Pharma, Cement,
  Automobiles and two-wheelers, Insurance (life and general), NBFC and housing finance, Power, Telecom, Metals, FMCG, Chemicals,
  Realty, Capital goods, Airlines, Hotels, Retail.
- Every listed company in the industry gets a row per quarter (five quarters), not only the top 15. A missing value shows its reason,
  never 0.00.
- The same rows feed: the report's KPI table, the company page KPI block (bank page: NIM, CASA, GNPA...), FinLit AI's answer cards (B3)
  and the alerts (a KPI breaking its own trend, D10).

## 3. FinLit AI answer layer (what changes)
1. **Order of reading, always:** FinLit's KPI rows and facts, then the deep report sections, then filing pages, then the web. A sum,
   peer or KPI question never goes to the web first (#868).
2. **Never a dead end** (#866): a self-note, plan or timeout is a failure and falls to the next rung.
3. **Clean answers** (#867): no unrelated preamble, no tool names, names not codes, never a competitor as source, both bases given.
4. **Speed:** figure questions answered by a card from the KPI rows without a model; target p50 under 10 s for those (Iris about 11 s).
5. **Data FinLit lacked in the run:** mutual fund scheme holdings stored on their own (AMFI monthly portfolios), so "which stocks did MFs
   add" is answered as asked (M5 T2); market shares by maker from official registrations (M6 Q16); company geography and vertical mix
   from filings (M6 Q11).
6. **Memory and past chats:** the member's own past-chat search as an AI tool (#867 point 7).

## 4. The targets (measured, not claimed)
| Measure | Multibagg on 20 Dec | FinLit target | When measured |
|---|---|---|---|
| Aspects covered per top-industry report (42) | 19 (Banks) to 30 (Cement) | 40 or more, every top-30 industry | the audit, nightly |
| Figures with a source link | 0 | every figure in reports and answers | the audit |
| Reports past 90 days | 52 of 257 | 0; none older than 45 days after a results season closes | Sunday job |
| Per-company KPI tables | about 5 industries, top 16 | every registry industry, every listed company, 5 quarters | registry coverage row |
| Companies covered per industry | 12-18 named | every listed company in a table, 15+ snapshots | the audit |
| Charts per report | 0 | 5 or more, each with its data and source | the audit |
| Head-to-head pass (13 + 30 + 100 prompts) | about 30% (Iris) | 90% or more, beating Iris on every family | nightly drill (B8) |
| Figure answer speed p50 | about 11 s | under 10 s | scorecard |
| Wrong or mixed-basis figures | 2 of 15 checked; P/E basis missing | 0 | audit plus monthly member run |
| Documents live and fresh (5c) | about 300 shown openly, 257 sector reports | 600 by 31 Jan 2027; about 2,500 with every listed company | scorecard coverage row (A8) |

## 5. Order of work (keeps one task per PR, the repo rules)
1. Live faults first: #869 (data-even), #866, #867, #868.
2. Checks before more writing: #872 audit checks, so every later report is guarded.
3. L1a registry with Banks as the pilot (#870, now part of A13, task #887), then the other industries in the order above.
4. L2 aspects (#871) and L3 handles (A3-auto step c and f) take the registry and the new aspects.
5. L4 presentation: charts, highlights, filing links, what-changed (A14, task #890).
6. Data gaps: MF scheme holdings, market shares, geography mix (A13, task #889, after #888); trade policy (#884), concalls tool (#882),
   order books (#885), company briefs (#883).
7. Reach: merge and live-check #859, #831, #854, #816, #1837.
8. Every month (first Monday): the member run again with `BROWSER-MULTIBAGG.md`; the targets table above re-measured and recorded.

## 5a. The current server, no upgrade (the owner, 20 Dec 2026, 15:43 UTC)
"As we have currently not any budget so we can't upgrade, we have to do all in the current server by finding out the multiple ways by your
own, but the work should not be compromised in any case." The server is upgraded later, once funding comes. So:
- No item waits on "the bigger server". Each item that did (B1b and `OWN_QUERY_VECTORS`, the F4 re-ranker, data-shadow, the job backlog)
  gets a route that fits the current 2 GB server: one shared int8 model process loaded once, heavy work on free runners (GitHub Actions,
  Kaggle; A3-auto already writes there) with only the results stored, heavy jobs in the quiet hours and on Sundays, the supervisor's
  run-alone turns (#1886, #1891), measured cache and worker trims. Task #898 (C2) holds the list and the routes.
- Each route is measured before and after (memory, speed, quality) and switched on only at equal quality; jobs still run and complete daily.
- Charts are drawn in the browser or at build time, never by a server image job.
- **Post-launch: heavy compute out of the website process (MEM, task #912, 22 Dec 2026).** Measured 22 Dec on the live server (`/api/jobs/status`,
  hostwatch and the hourly webMemory snapshot): with every MEM website fix live (dbc0e14), the website starts with none of numpy, pandas, scipy or
  the AI SDKs (`heavy: []`, 1,442 modules, 408 MB RSS+swap at 10 min), and at 71 min it held 569 MB against 706 to 711 MB before the fixes at the
  same uptime. Between 19:47 and 20:48 UTC a request loaded numpy and pandas (`heavy: [numpy, pandas]`, 1,874 modules). From then on they stay
  for the life of the process. Measured locally, numpy+pandas+scipy+sklearn add 135 MB to a process. The container's limit is 500 MiB, and its
  RAM+swap stood at 756 MB median at 3 to 4 h before the fixes. Website-reachable code that needs them: the equity portfolio engine
  (`portfolio_page/inputs.py`, `metrics.py` with scipy's average-linkage clustering and LAPACK eigenvalues, `risk_sizes.py`: POST
  `/api/portfolio/page`, `/risk`, `/score`), `pattern_engine.py` via `presets/patterns.py`, `forecast/*`, `advanced/stats.py`, `lab/*` and
  `myinvest/api.py`. Not before launch: these are member features, and a pure-Python port of eigenvalues and clustering can't match float
  for float. The design: the website keeps only request handling and pandas-free code. Each pandas computation becomes a pure function of
  stored inputs, run in a short-lived worker (one process, at most one at a time, exits after N jobs or M idle seconds, so its memory goes
  back to the server) or by the jobs container. It is requested through Redis the way the report queue works, with the answer cached by
  input hash as today, and the website waits up to a set time, then shows "being prepared". Steps: (1) `webmem.watch_heavy` (22 Dec) names,
  in the hourly snapshot (`heavyBy`), the route and FinLit module that first loads each heavy library, so the move starts with the paths
  live traffic actually uses. (2) Move them one route per PR, with the engine's own tests unchanged and a same-numbers test on the moved
  path. (3) Measure the website's plateau before and after each move, at the same uptime. Target: the website stays under its 500 MiB
  limit without swap at 6 h.

## 5b. Timeline at continuous running (estimated 20 Dec 2026, 18:10 UTC; re-checked at each hourly check-in)
Measured basis: 86 PRs merged on 20 Dec; a PR's CI takes 45-90 minutes; about 4-5 PRs merge an hour at most (the shared runners are the
limit); one A3 session writes about 10 deep reports in 2-3 hours.
| By | What is done |
|---|---|
| 21 Dec | Main deployed (nightly facts fix, Redis init), the job backlog fix (#1891) live; AI answer fixes #866-#868 merged |
| 23 Dec | The PRs in flight merged (about 70 more deep reports, about 95 of 227); charts, Key highlights, filing links (A14 a-c); bank KPI registry and card live |
| 27 Dec | All 227 deep reports written and merged (A3 sessions plus A3-auto); KPI registry for all 17 industries (rule readers, then #1798 local rules); #888 ownership, flows, insider, alternate data; #889 |
| 31 Dec | Live checks of the PLAN.md items read; the current-server routes (#898) measured, once the owner has set the offload keys |
| 4 Jan 2027 | Targets table re-measured with the next member run; each gap becomes a task |
| Jan 2027 | Track F to the end (F5-F8, our own writer and model), Hindi after F6's first live weeks |
What moves these dates: CI runner capacity, the owner's server steps (offload keys), the team's signed-in checks.

## 5c. The document base against Multibagg's (the owner, 20 Dec 2026, 20:00 UTC)
The owner: Multibagg shows about 300 documents openly and keeps more in its database, and that is what its AI answers from; can FinLit's
smaller base beat it, and what is being missed? Measured answer:
- **Today, on document count, no.** Live: 35 audited deep industry reports on `main` (100 written, of 227), the 383 older Learn docs (shallow,
  being rebuilt), and filing pages plus articles for the 500 largest companies (filing-day, #768; articles #620). Multibagg showed 257 fixed
  sector reports in the run (52 past 90 days) plus per-company and per-filing material we cannot count from outside.
- **What wins answers is coverage of the question, not the count.** The run lost on per-company KPIs, topic breadth per industry and the AI
  not reading its own data, never on how many files either side had. FinLit also holds a database no document base has: every listed
  company's results, ratios, shareholding, deals and prices, read by 44 tools.
- **The planned base is about 2,500 documents, all built by code from that data and refreshed by jobs**, not hand-written: 227 industry
  reports (A3), 41 economy, 7 index and 45 tool docs, about 2,000 company documents (A4, #807), scheme documents (A6, #825), the daily world
  document and world lines (A7, #828, #829), scenarios and events (A4), plus a sourced report on demand for any company or comparison (D5).
- **What was being missed (stuck, not unplanned), now first in the queues:** A4's PR #1802 (built 18 Dec, waiting on a merge conflict;
  `/api/company-docs/<symbol>` is 404 live), A6's #1829 and A7's #1831 (open since 18 Dec with a failing check), concall summaries as an AI
  tool (#882), company geography and vertical mix (#889), mutual fund scheme holdings (#892), maker shares (#893).
- **Measured target, added to section 4:** documents live and fresh (each within its refresh rule): 600 by 31 Jan 2027 (227 industry + top
  500 company documents would already pass it), about 2,500 when A4 covers every listed company with data. Counted by the scorecard's
  coverage row (A8), not claimed.

## 6. How sessions work to this plan
- Each step is a workspace task, claimed before work, one branch and one PR, tests first, the live check after deploy, the done note.
- A session finishing a step updates the targets table row it moves (with the measured number and date) in the same PR.
- The coordinator keeps this file current; a change to the plan is a PR to this file with the reason.

## Progress (updated by the PR that moves each row)
- [ ] L1a registry: Banks pilot (#887, was #870)
- [ ] L1a registry: the other 16 industries (#887)
- [ ] L1 ownership and flows per industry; alternate data in industry reports; guidance vs actual (#888)
- [ ] L2 new aspects (#871): standard 2 in 158 of the 232 deep reports with this PR, #2091 and #2297 (22 Dec 2026, A12b even batches 1, 3 and 4: +12, +12 and +6)
- [x] L3 one handle per aspect (#862 step c/f): every writer slot is one aspect's, recorded covered or owed with its reason when assembled; aspect-check errors 3,107 to 0 on 205 fact files (21 Dec)
- [ ] L4 charts, highlights, filing links, what-changed (#890): step a charts merged (PR #1908, 20 Dec); b (#1909), c filing links (#1913) in CI; d, e next.
  22 Dec (A14): charts per report, measured offline on the 210 reports (207 measurable): 3 before (187 reports), 5 or more after the
  company-by-company charts (195 reports; revenue growth, operating margin, P/E, one-year return), plus valuation and KPI trends live.
  Filing marks when served (#2178): 579 of 2,706 sections, 699 marks, from 0.
  23 Dec (A14): filing marks on tables (#2386), brands (#2411) and company snapshots (#2469): 18,064 figures that can take one, in 1,564
  sections. Step e, one data date: "prices of <date>" beside filled live figures now says the figures' date (`learn/onedate.py`, through
  figures.fill: page, crawler HTML and FinLit AI alike); 479 dates in 136 reports follow the night's figures, a sentence with a written
  price, a kept figure or a table keeps its written date.
  24 Dec (A14): each figure beside its own period takes that period's filing mark: 22,815 figures that can take one, in 1,902 sections.
- [x] L5 audit checks (#872): every fault of the 20 Dec member run is a check (PR #1945, 21 Dec), plus the bare-count warning (#1980). Measured 21 Dec: the audit passes on all 397 report views (test_learn_777)
- [ ] AI: #866, #867, #868; MF scheme holdings, market shares, geography mix (#889). #868 own reports first merged (PR #1898); #867 point 1 merged (PR #1893); #867 points 1-7 plus #1979 and #1984 merged (21 Dec); the owner's check of 22 Dec passed all but point 5: fixes #2062 (point 5, the 10x clash and the basis), #2064 (since block, broad subjects), #2065 (portfolio risk), #2074 (date notes, stance, sources), #2092 (watchlist page: BSE code), #2096 (no answer contradicts its own figures). #868 done and live-checked 22 Dec (B3): KPI-row cards from the registry, filed values only (PR #1955), the card's filing link and the industry doc first for 26 industries (PR #1989), NIM/PCR/credit cost never ranked across companies (PR #2000); the owner's signed-in readings passed
- [ ] Every "after the bigger server" item has a current-server route, measured (#898)
- [ ] Targets table re-measured on 4 Jan 2027
