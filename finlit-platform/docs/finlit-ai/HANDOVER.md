# FinLit AI: the coordinator's handover (read this to continue the work)

**If you are a new Claude asked to "pick up the handover": read this whole file, then do "Start here" below.** It holds everything the
coordinating session knew on the date at the end: the owner's standing instructions, the plan, the parallel sessions and their queues, the
open pull requests, the rules, and how the hourly check-in runs. The live state (what changed since this file was last written) is on
workspace task **#796**: read its newest updates after this file.

Kept by the coordinating session; it is rewritten at least once a day and after any big change, and every hourly check-in posts the live
state to #796. The newest version on `main` wins.


## 2 Jan 2027, 21:05 IST: three days lost to the weekly limit; investing answers go on (read first)

Newer than the sections below where they differ.
- **Nothing of ours moved from 30 Dec 19:00 IST to 2 Jan 20:30 IST.** The weekly limit cut every chat off in mid-work. WRITER, AI-CONTENT and C2 were restarted at 21:00; the other chats stay paused until the owner says so.
- **Company answers:** 70 of 70 built, live since 30 Dec 06:30 IST, switch `ask_explain_company` OFF. Waiting: the owner's screenshot of the switch card, then one step at a time, then the Multibagg comparison.
- **Landed on 30 Dec (main 498e0f85d):** #2936, #2944, #2946, #2947, #2943 with what they carried.
- **Next group, one release:** #2952 (AI-CONTENT, batches 31 to 33) -> #2953 (C2, batch 34, merges #2952's final head) -> #2951 (WRITER) -> batches 35 and 36. Against main 9539e9452 only `learn/data/concepts/B46.json` clashes: keep main's Prism sentence. Then the joined tree, a new meaning index, both hundreds through `/api/ask`, the unspent questions, the whole suite, and a new date for the owner.
- **#2951 at 95b3a1b03 is NOT approved:** its floor of 0.78 lost five right answers. Ruling: floor 0.80; above 0.86 only a product, a differing sector or the plain kind refuses a row; the looser 0.80 to 0.86 rule is a second commit, kept only at 3 right or more for each wrong. Measure every matching rule both ways: held-out wordings AND the whole chain.
- **The outage of 30 Dec is explained (#796, notes 7993 and 7996):** under 400 MB free, so the release restarted the only website container in place. The owner lifted the merge hold on 1 Jan. Every separate release can cost about two minutes, so merge a group in one go, outside market hours, and write on #796 first. The website's container also hit its memory limit on 1 Jan at 09:58 IST.
- **2 Jan, 20:46 to 20:59 IST:** slow answers (up to 25 s without one); 280 MB free, the container at 551 of 600 MB swap, waiting for the disk.
- **Pillow:** 13.1.0 (2 Jan) fixes GHSA-rr9w-vmjp-9cg9, tested with the published crash test. C2 pins it and removes the exception that ends on 4 Jan.
- **Server tests on main run in 12 groups** since #3003 (`scripts/ci_shards.py`).

## 30 Dec 2026, 05:25 IST: company answers are live behind their switch; investing questions come next

Newer than the sections below where they differ.
- **Live: c7eb851c8** since 04:48 IST (#2914, #2927, #2921, #2925). `ask_explain_company` is OFF until the owner turns it on, on the coordinator's one-at-a-time steps. `ask_explain` stays OFF.
- **Main: aae1baf19** = 56c1493de (#2923) + #2935 (the last of the 70 company questions). All 70 are built. The website takes it when it is green and the host is calm.
- **The owner's order, 30 Dec:** first the company questions, then the general questions on investing, funds, tax and rates (AI-CONTENT's field), then companies, accounts, sectors and derivatives (C2's field).
- **Held: #2933 (WRITER) at ec338fa2a:** CodeQL found 3 patterns that can run slow (askedas.py:489 and :490, ladder.py:6130). It carries #2930, #2931 and #2932 (106 Learn rows). When its new head shows 0 alerts and the whole suite passes, it lands as one merge commit from 15:31 IST; then #2934 (C2, batch 25), which must merge that head first. The Learn rows never land without #2933: five question tests fail together.
- **Before merging, read the checks of EVERY head in the group, CodeQL included.** A landing script that looked at one head only was stopped in time.
- **Row found for 100 fresh questions:** AI-CONTENT's field 81; C2's field 72 with its batch 25 (42 before). End to end, 40 new questions: 25 right or nearly, 11 honest, 4 wrong. Target about 90, and hardly any wrong, before the owner turns on `ask_explain`.
- **What helps:** more everyday wordings per row (up to 20), and wordings on Glossary terms. Loosening the meaning search's acceptance does not help (measured on 445 questions).
- **Deploys wait for long jobs:** at night they follow one another (company-brief, sectors), so a merge at 02:00 went live at 04:48. No merge that would deploy between 09:15 and 15:30 IST.
- **Today:** live prices measured from 09:15 IST (`asOf` in /api/search/live) against 29 Dec's gaps.

## 29 Dec 2026, 22:20 IST: company answers go live first, on a switch of their own

- **Company switch:** `ask_explain_company` (migration 353, in #2921) turns the new answers on for questions about a listed company only. `ask_explain` (everything) stays off. Both are in Console, Data health, Feature switches; only the owner turns them on.
- **#2921** at d7e7f0f5c2ddd436d13b82056b816c6352d5e2c0: code and all 210 replies read (docs/finlit-ai/measured/company-answers-210-replies.txt on its branch), checks green, approved. It lands as a MERGE commit, because #2923 is being built on it.
- **30 Dec, after 15:31 IST, one after another:** the search team's group if the owner has said yes in their chat; the landing page's three; then ours: #2914, #2927, #2921 (merge commits), then #2923 if it is read, green and tested, else #2925 alone. Last merge by 18:30 IST. Say it on workspace #796 before and after.
- **Then:** the owner gets the Console steps one at a time; read live company answers first where the replies say "hasn't read" or "couldn't read" (the test had no stored documents and no member login); then the comparison prompt with Multibagg.
- **"Should I buy X?"** keeps the fixed reply under the company switch. The for-and-against document is decided after the comparison.
- **General answers:** 40 new questions on #2923 at 1b89308b6: about 16 right, 7 wrong, 17 honest or partly answered. Causes: rows that don't exist (AI-CONTENT: money field and its own pages; C2: companies, accounts, derivatives) and older rules leading with a loosely related row (WRITER: the meaning search as a veto). The switch goes on only when 40 fresh questions read well.
- **Live prices:** measured on 30 Dec from 09:15 IST against 29 Dec's gaps (61, 54, 44, 34 minutes); #2913 lands only if long gaps remain.
- New migrations of ours start at 354.

## 29 Dec 2026, 19:20 IST: the order for Wednesday, and why the general answers wait (read first)

Newer than the sections below where they differ.
- **Live: 1692c72** (#2907, the team's), with everything from this afternoon in it, #2894's live prices since 18:04 IST. ask_explain is OFF.
- **Wednesday 30 Dec from 15:31 IST:** (1) the search side's #2917, #2918 (migration 360), #2802, #2919, #2920, #2898, if the owner has said yes in their chat; (2) the landing page's #2787, #2760, #2675; (3) ours: #2914 9ebeccfd0 (merge commit), #2927 d4089bddf (merge commit), #2921 dfe35b059 (squash), #2925 7708faf87 (merge commit, because #2923 holds it). Without the search side's yes, (2) and (3) go first. #2911 goes in between two groups when its session is there. The 13 merge cleanly in that order, tree f5bc0a874; the full suite on it is running. Last merge 18:30 IST.
- **The Learn rows do not land by themselves:** #2912, #2915, #2916, #2922, #2929 fail their own question tests on today's main; stacked pull requests are checked only against each other. They go in through #2923 as one merge.
- **Market hours:** since 7 Dec 2026 SEBI's circular of 15 Oct 2026 sets the closing price of shares with futures in an auction, 15:30 to 15:40 IST; derivatives trade until 15:45, post-close 15:50 to 16:00. #2927 adds price rounds until 15:50.
- **General answers, #2923 (WRITER):** words first (`ask/askedas.py`), then the meaning search of #2925 (`ask/meaning.py`; CI has no model files, so it reads nothing there: build the index locally with the three scripts and set MEANING_MODEL_DIR). 40 new small-letter questions on 294729b7c: about 15 good. Two causes: the rules after the search refuse right rows (82 of 247 refused questions have a row at 0.88 or more), and about 14 of the 40 have no row at all. The spent questions with their nearest rows: `measured/spent-questions-29dec.txt`, WRITER's development set. New rows: AI-CONTENT (investing, funds, shares, orders, IPOs, tax held; then the economy, gold, bonds, banks) and C2 (companies, accounts, sectors, derivatives). Then 40 new questions; the switch-on is expected about 3 January and only if they read well; the Multibagg comparison comes right after it.
- **A leak members see today:** "How much debt does it have?" with no company named gets a debt-funds line. #2923 asks which company, with the switch off too.

## 29 Dec 2026, 16:20 IST: tonight's group is on main; the order from here

- **Main 5df1210ab** (tree 7d0306c454): the search side's twelve, then ours: #2904, #2889, #2890, #2762, #2873 (carries #2897, #2901, #2899, #2903, #2905) and last #2894 (carries #2896). Whole suite on that tree: 23,542 passed. No migration. The website switches when main's checks are green and the host is calm. ask_explain stays OFF.
- **GitHub trap:** two merges 14 seconds apart started their checks in the reverse order and the newest commit's Platform CI was cancelled. Wait a minute or more before the last merge of a group, and look at the newest commit's own runs.
- **Live prices (#2894):** the price round now runs in the website's API process (`quotes_live.py`), in market hours with a visitor on the site; off switch `QUOTES_LIVE_IN_APP=0`. Old code on 29 Dec: about 12 updates from 09:15 to 15:30 IST, longest gaps 61, 54, 44, 34 minutes. Measure again on 30 Dec from 09:15 IST, and watch the API's memory (limit 600 MB). #2913 (catch-up runs after the close) stays a draft: the owner left the choice to the coordinator; it is used only if long gaps remain.
- **Next on main:** the team's #2911 and worker 7's draft, the landing page's #2787, #2760, #2675; then ours: #2914 (squash), the Learn rows #2912, #2915, #2916, #2922 (merge commits, in that order, each retargeted to main), #2921 (squash). Last merge of a day 18:30 IST, none in market hours.
- **General answers:** #2900 (WRITER) holds the found-row rules; on it comes `ask/askedas.py`, which matches a question with everyday wordings (`learn/data/asked_as.json`, 474 rows, 4,154 wordings) before any routing rule. One-case-at-a-time routing rules had stopped helping: 22 of 40 new questions were good. Then 40 new questions; only if they read well does the owner get the switch-on steps, and the Multibagg comparison right after.
- **Company answers:** 67 of 70 with #2921; three stay as they are.
- **Paused until the weekly limit resets (2 Jan 2027, 20:30 IST, on the owner's word):** KC-PLAN, KC-1 to 3, A3-odd-2, D16, A12b, B3, MEM, A13, data-even, OWN-AI, RESULTS-READER, B7.
- **Pillow:** the audit exception runs to 4 Jan 2027 (#2904); recheck by 3 Jan.

## Start here (a new coordinator, in this order)
1. Read the repo's `CLAUDE.md`, `finlit-platform/CLAUDE.md` (working rules), `finlit-platform/docs/MAINTAINER-MAP.md`,
   `finlit-platform/docs/TASK-PROMPT.md`.
2. Read `docs/finlit-ai/PLAN.md` (the single plan: the owner's goal in his words, tracks A-F, the order of work, PROGRESS) and
   `docs/finlit-ai/NO-API.md` (Track F: independence from outside AI, zero budget). If NO-API.md is not on `main` yet, it is on branch
   `claude/780-no-outside-ai` (PR #1757).
3. Read workspace task #796's newest updates (the live state): `curl -s -m 60 https://workspace.finlitventures.com/api/tasks/796 -H 'x-member-id: 5'`.
4. List the parallel sessions (`list_sessions` with `children=true` from the session that created them; from a new session, `list_sessions`
   and filter on the tag `finlit-ai`) and read each one's last result (`list_events`, kinds `result`).
5. Tell each session you are the new coordinator (`send_message`): "The coordinator is now session <your id>; send your reports here." Each
   was told to report to the old coordinator's id.
6. Set up your own hourly check-in (see "The hourly check-in"), and disable the old one if it still fires into the old session.
7. Continue: merge on green, unblock sessions, hand out next steps, answer the owner.

## 28 Dec 2026, 21:50 UTC (29 Dec, 03:20 IST): Tuesday's version is tested; #2873 needs one more round (read first)

Newer than the sections below where they differ.
- **#2598 (price change) is live** on 07213d497: website 23:26 IST, jobs container 23:47 IST on 28 Dec; the hold on #796 is lifted. Its real test is the market day of 29 Dec: the age of the live prices is read
  from 09:15 to 15:45 IST and compared with 28 Dec's freezes (10:25-11:22, 11:57-12:54, 14:33 to about 15:30). #2894 (more frequent quotes) is decided after it.
- **The owner said yes to the search team's twelve** in their own chat. They start at 15:31 IST and write on #796 when the last one is in; ours follow directly, last merge 18:30 IST.
- **Ours, in this order, all green and approved:** #2897 ff7d397b8 (m), #2901 c05b0fc97 (m), #2899 f89554565 (m), #2903 9f732ee11 (m), #2904 dceb4c467 (squash); the tree is then 70006db9d. Then #2905 ebabb3e7d
  (m), #2889 a3cfbbc54 (m), #2890 ae29d557c (m), #2762 c078de103 (squash), #2896 92e6105d3 (squash); the tree is then 7f1a406bd. Both trees passed the full backend suite (22,582 and 22,623 passed). m = merge
  commit. Stacked pull requests are retargeted to main first, and CodeQL runs only then.
- **#2873 (general answers) 59c5e460d: not landing as it is.** With the switch off it gives main's replies but for the company clarify and the honest sentences. Open: two CodeQL alerts (regular expressions built from
  an argument in `exchange_as_exchange`), and three tests that fail only together with #2905's Learn rows (STT on futures and options, the ELSS lock-in, M6-6). Its author merges #2905 in and fixes them. Here by
  about 11:00 IST and passing: it lands last on Tuesday, as a merge commit; otherwise on Wednesday.
- **#2900 (held answers) 065cfaaad:** waits for #2873, then takes the list of weak answers with the switch on (a Glossary meaning that loses its first sentence comes first). Check it with a new question set, then
  count the 623 again by eye. `ask_explain` stays off until its gate is passed.
- **Lesson:** run the full suite on the whole day's tree, not only on each branch: Learn rows change what the ladder finds.
- **Disk:** 74.6% at 03:18 IST after 78.4% at 02:26 and 02:48. Probably the 02:00 dump until its copy had left the server (not proven).

## 28 Dec 2026, 17:50 UTC (23:20 IST): the price change is on main; Tuesday's full list

Newer than the sections below where they differ.
- **#2598 (price change) is on main: 07213d497, tree 9e9cfd336.** Checks green since 22:34 IST. Live is still 42717bc6e: the server waits for a calm host and tries again by itself. Nothing is merged until
  its chat reports it live and checked and the search coordinator lifts the hold on #796.
- **The owner, 28 Dec, 17:50 IST:** finish everything as fast as possible; when something is to be compared with Multibagg, give them ONE ready prompt, they run it and send the report. The prompt is due once
  the new answers are live.
- **Tue 29 Dec, after 15:30 IST.** The search team's twelve (all of them tomorrow, none went in on 28 Dec) on the owner's word in its own chat; no word by 15:45: ours first. Then ours: #2897 ff7d397b8, #2901
  c05b0fc97, #2899 f89554565, #2903 9f732ee11 (all merge commits), #2904 dceb4c467 (squash). End tree 70006db9d either way (note 7833; its full suite runs in the night). Then #2905 ebabb3e7d (merge
  commit, once green), and #2873 if it passes. Last merge 18:30 IST. This replaces the Tuesday list below: #2897 is a merge commit, not a squash.
- **#2904 must be on main before 30 Dec UTC:** it moves the Pillow audit exception from 29 Dec to 4 Jan 2027 (one week at most). Look at PyPI again by 3 Jan.
- **#2873 (general answers): not approved.** With `ask_explain` off it gave some worse answers than main. Ruling: with the switch off the reply is main's, except the company clarify, the approved honest
  sentences, the word clean-up and a question's own FAQ leading; every other rule runs only with the switch on. Proof asked for: the 623 bank, off, main against the head, every difference by kind. Five CodeQL
  alerts in ladder.py go in the same push. Check the next head with a NEW question set. #2900 follows with the switch-on list.
- **Learn rows:** batch 14 (#2901), 15 (#2903) and 16 (#2905) answer about 50 beginner questions.
- **#2899's follow-up** (45b8c2b9d, local in ANSWER-FORMAT) opens after #2899 is merged; 67 of 70 company questions with it, 64 without. Read its whole diff.
- **C2 holds four merges of main locally** (#2889, #2890, #2762, #2896); pushed in that order on the coordinator's word once #2598 is live and checked.
- **Disk:** 78.8% at 23:18 IST, up and down between 75 and 79 in the evening; the alert is at 82%. Plan it with C2.

## 28 Dec 2026, 11:50 UTC (17:20 IST): the afternoon's four are live; Tuesday's heads

Newer than the sections below where they differ.
- **Main and live are 42717bc6e** (tree 31782a2d7), live since 17:07 IST: #2888, #2886, #2893, #2895. The 20 single row PRs they contain are closed. `ask_explain` is still off.
- **The owner said yes (28 Dec, 17:05 IST): the search team's seven today, five tomorrow** (workspace notes 7781 and 7786). It lands them itself, last merge 18:30 IST. Nothing of ours lands today.
- **#2598 (price change): today 21:30 IST**, as below. Expected trees: f535368d6 before and 4b92eabf9 after (with the seven); 31782a2d7 before and 9e9cfd336 after (without them).
- **Tue 29 Dec after 15:30 IST, ours:** #2897 ff7d397b8 (squash, green); #2899 f89554565b (merge commit, approved, last checks running); then #2873, #2889, #2890, #2896 when ready.
- **#2873 (general answers, 574d5131a) is green but NOT approved.** 55 new questions through the whole chain, on main and on it, switch off and on, showed: (1) general questions asked back ("Which IPO do you mean?"),
  live for members on deploy; (2) "doesn't hold" said about held things (forex reserves, ELSS lock-in, STT, buyback), sometimes in place of a good answer; (3) neighbours that answer another question; (4) broken
  English when a subject is cut mid-phrase; (5) small points. WRITER has them. Check its next head with a NEW question set, not those 55.
- **#2900 (89374956d)** is claude/answer-held-local as a PR, stacked on #2873: read it once it has taken the fixed #2873.
- **#2899's follow-up, a small PR later:** `answerfacts.market_share` and `nodata.reply_for` say things are not held, or on the page, without looking.
- **AI-CONTENT:** batch 14, about 23 beginner questions no Learn row asks yet (the IPO process, options, a balance sheet ...), its own PR from main.
- **Prism's extra runs froze live prices three times on 28 Dec** (10:25 to 11:22, 11:57 to 12:54, 14:33 to about 15:30 IST). The proposal on workspace #899 still waits for a decision.
- **finedge-capture still runs daily** and starts again as soon as it ends; about 45 jobs waited behind it on 28 Dec. Only the founder may change a job.

## 28 Dec 2026, 06:55 UTC (12:25 IST): company answers and the design are live, four updates ready for this afternoon

Newer than the sections below where they differ.
- **Main and live are 613ccf715**: #2732 (company answers) and #2756 (the drawing). `ask_explain` is still off, so members do not see the new answers.
- **This afternoon, from about 15:50 IST, in this order:** #2888 ea296cb09 (squash), #2886 109206f4e (merge commit), #2893 8cc17edff (merge commit), #2895 cb2579fad (squash). End tree 31782a2d7. The full
  backend was run on the first three: 21,898 passed, the two failures explained and passing on the final tree. #2893 (claude/learn-answers-all) carries #2763, #2764, #2801, #2838, #2839, #2848, #2854, #2869
  and #2885 with all rows of batches 1 to 12; close the single row PRs (#2863 to #2885) if GitHub does not. Then close #2860 and #2862 by hand.
- **The search team's seven follow ours only once the owner has said yes** (notes 7754 to 7763; tree of ours + theirs f535368d6). Five more tomorrow, after #2598.
- **#2598 (price change): today 21:30 IST.** Nobody merges from 20:15 IST until the search coordinator writes that it is live and checked.
- **#2886 also fixes** two things: a fund such as HDFC Flexi Cap was read as a company (live since #2732), and 131 answer tests were skipped in CI because jsonschema was missing.
- **ANSWER-FORMAT:** all 70 company questions read by the coordinator, 31 points, all done locally on 109206f4e. It pushes only after #2886 is in: tell it the minute that happens.
- **WRITER:** #2873 waits for #2886, then merges main. claude/answer-held-local holds answers for things FinLit holds and had called "not held", and a sweep of every fixed "not held" sentence in ask/: five were
  false. Tests changed by ruling: test_tax_regime_pft17 (last line), test_answer_series.py:142-143.
- **The 623 questions, run 8 with batch 12, read by eye:** 345 right (55%), 47 ask which one, 185 plainly not held, 40 weak or wrong, 6 unread. Run 9 (point-3 code, no made-up data): 3 more pass, none worse.
- **AI-CONTENT:** batch 13 (XIM-07, VCS-06, FIS-07, MKT-19, TRD-18, B82's first sentence, and what is left of the open rows). `content_dates.json` is behind for 19 pages: refresh it in that PR.
- **Needed before Sat 2 Jan, 23:00 IST:** #2889 (R1) be02db4d2, then #2890 (R2) 25f2ca9d2, stacked. Read and approved; C2 merges main into them once #2598 is live, then full CI.
- **Live prices.** The quotes job waits for memory. #2598 gives it a turn when its price is old (replay: average age 5 minutes, oldest 22). What stops it longest is prism (about 860 MB): the freshness check
  starts EXTRA runs of it in market hours (28 Dec: 10:25 to 11:22 and again from 11:57 IST), and no other job fits beside it. A proposal to start such extra runs after the close is on workspace task #899,
  for the Prism chat and the search coordinator to decide. #2894 (a prices-only job) is a draft on HOLD: only a small gain in the replay; decide after Tuesday's measurements. #2896 makes the status page judge
  the live price itself; it lands Tuesday.
- **The trade time of a live price is `asOf` in GET /api/search/live?symbols=...** The status page's "Stock quotes" time is the listing table's until #2896.
- **The Pillow exception ends after 29 Dec (UTC):** on 29 Dec check PyPI for a fixed release; else extend it in .github/scripts/audit_ignores.py and its test, or every PR goes red on 30 Dec.
- **Running:** WRITER, AI-CONTENT, ANSWER-FORMAT, C2. Everyone else is paused until the weekly limit resets (2 Jan 2027, 20:30 IST).

## 28 Dec 2026, 00:20 UTC (05:50 IST): both releases live, company answers on main, 304 of 623 right

Newer than the sections below where they differ.
- **Live is e321d2f87** (28 Dec, 04:36 IST): the engine group of 27 Dec and 16 of the search team's 17 PRs, with #2878. #2594 stays out for the search team, in a quiet window. #2598 did not go in on 27 Dec:
  it moves to **Monday 28 Dec, 21:30 IST** on the same conditions. Nobody merges from 20:15 IST until the search coordinator writes that it is live; our last merge is by 18:30 IST.
  **No deploy in market hours, 09:15 to 15:30 IST** (note 7708). Say every merge on #796 first.
- **Main is 55434d994 = #2732**, the company answers, all checks green, behind `ask_explain` (off). Next: **#2756** (the drawing) at d3407491c, squash, before about 07:10 IST or after 15:30.
  Then **#2886 "Company answers, part 2"**, 14d5a1027, on claude/answer-format, read and approved, **merge commit**, after 15:30 IST: it carries #2847, #2852, #2860, #2862 and #2859. GitHub shows #2847, #2852 and
  #2859 as merged already; their code reaches main only with #2886. Close #2860 and #2862 by hand afterwards.
- **To bring #2732 into a branch that already held a part of it, merge 0e181aa43** (on claude/answer-format, the same tree as main, with the history): no conflicts, against about 100 with main direct.
- **The 623 questions, run 7, every first line read by eye:** 304 right (49%), 209 say plainly that it isn't held, 44 ask which company or fund, 6 could not be read in the test set-up, 60 weak or wrong.
  Run 6 on the same measure: about 265. The grader's own pass count is not the measure and is never quoted outside. Run 8 follows with batch 11 and the five Learn branches of train 41.
- **WRITER (#2873, claude/answer-general, NOT TO LAND YET):** merges 0e181aa43, then cut or bold first lines, then neighbours that lead wrongly, then run 8.
- **Learn rows, all green, read and approved, squash in this order after the #2848 chain:** #2863 to #2868, #2870, #2871, #2876, #2877, #2879, #2880 (f45158be9); #2869 after #2839. 155 rows of about 200.
  Batch 12 is being written from run 7's weak list. Waiting for files that a person must download: ALT-08, BND-21, PFT-16, PFT-19 (Income-tax Act, 2025), MKT-25 (index method), REG-12 (FDI policy).
- **The world desk switch is off for members:** no answer may link the calendar or a story page while it is.
- **Closed to our readers since 28 Dec:** nsiindia.gov.in, epfindia.gov.in, pbc.gov.cn, investor.gov (added to msci.com, lseg.com, cbo.gov, commerce.gov.in and imf.org).
- **Memory protection (MEM):** trial 29 Dec 21:30 to 23:00 IST, #2660 on 30 Dec, both only on the coordinator's go. #2606 can close (#2735 is on main).
- **Must be live before Sat 2 Jan, 23:00 IST:** R1 (5eb9a6a54) and R2 (fe7d134de), both to be cut again on the new main by C2.
- **Running:** WRITER, AI-CONTENT, ANSWER-FORMAT, A14. Everyone else is paused until the weekly limit resets (2 Jan 2027, 20:30 IST).

## 27 Dec 2026, 15:15 UTC (20:45 IST): tonight's release and the state of the new answers

Newer than the sections below where they differ.
- **Tonight's order (agreed on #796, notes 7657 to 7659):** #2598's own chat merges it at about 21:31 IST. NOBODY merges until the search coordinator's START SIGNAL on #796. Then #2706, #2775
  (merge commit), 36B between :20 and :40, #2830, #2829, then the search group with #2788 last. If #2598 stays out, start at that note with #2706 (end tree b5d01d62c).
- **36B has a new head, 49bbceb6f (tree be5eaf5df), on #2224.** The old one (e91b7e886) would have been refused: #2729 touched supervisor.py and JOBS.md. The new head holds main 713d2f5d8, #2598,
  #2706, #2775 and the same 35 heads; a dry run of the landing check passes. It lands only once its full checks are green. If #2598 stays out, this head no longer fits: rebuild it without #2598.
- **28 Dec morning, one after another, each announced on #796:** #2791, R1 (5eb9a6a54), R2 (fe7d134de), #2857, #2856, then **#2732 and #2756 (161cf0df4, approved, drawn), brought forward from the
  evening.** Both merge clean on tonight's end tree. Wake ANSWER-FORMAT when tonight's group has landed (merge main in, full checks overnight), then A14. Train 39 (85cde7203) then
  conflicts in backend/finlit/snapshot.py: TRAIN3 rebuilds 39, TRAIN4 40, after the answers. `ask_explain` stays off.
- **The 623 questions, first run:** about 120 open right (19%), about 30 designed answers need fixing, 316 replies said "not held" of which about 50 were wrong, 156 are older plain text. Second run and
  WRITER's full suite are under way on claude/answer-general (2abc94f16 when this was written). No head of answer-general, general-send or faq-lead lands without B7's member-data fix (5b7ab526c / 20f0561ba):
  a rule about company lines had dropped a member's own watchlist and portfolio rows. It was never live. Tests skipped for want of a database hid it, so run them with one.
- **Learn answers, stacked and approved (squash, in this order, after the #2848 chain):** #2863, #2864, #2865, #2866, #2867, #2868 (d2011fc26), #2870 (df4dee2ad), #2871 (ab54710a8). #2869 (923d8c997) after #2839.
  77 new rows. The errata branch claude/learn-b41-errata (cc67136f1) lands in the pack step and is not read yet. Two standing steps for every new row: check that a thing said to be "not held" really isn't, and
  that a rule from an older text still stands.
- **Running:** WRITER (owns answer-general, general-send, faq-lead). A14, AI-CONTENT, TRAIN3 and TRAIN4 are done and idle. Everyone else is paused until the weekly limit resets (2 Jan 2027, 20:30 IST);
  data-even wakes first (growth against restated quarters).
- **Withhold in the next batch:** SBI's return on equity for Q2 FY26, Q1 FY27 and Q2 FY27, live but not proven (three figures under five columns).

## 27 Dec 2026, 11:50 UTC (17:20 IST): company answers finished, general answers being joined

Newer than the sections below where they differ.
- **Company questions: 59 of 70 built.** Approved and frozen: #2732 720cc6c98 (all checks green), #2847 19f353e0b, #2852 cc4726447, #2860 45dcfe8e1, #2862 7f2857d9d (a finance company's
  bad loans, on #2860), #2859 df00210f2 (funds). Landing: #2732, #2756, #2847, #2852, #2860, #2862, #2859, from 28 Dec evening, behind `ask_explain` (off). The stacked ones merge main
  in and get their full checks after #2732. ANSWER-FORMAT and RESULTS-READER are done and idle. ANSWER-FORMAT holds three commits locally (3de1ee6b3, on 720cc6c98: the lines on
  Kwality Wall's, Hindustan Unilever, Siemens and Siemens Energy, and three wordings): wake it when #2732 is on main.
- **Drawing (#2756, accc12734):** results answers right. Open: a bar chart with two series draws only the first; the year at both ends of a time axis; "times" for the sign; a list whose
  points are all for Detailed hidden whole. Look at pictures of the fund, bank and general answers before it lands.
- **General questions (623).** Of the 558 without a passing document: no page 193, reached without a document 132, company or fund 88, page holds it but not reached 51, partial 42, live
  data 28, fail 20, calculator 4. The 193 re-read over all texts (`claude/general-send-read` c050ec42c): 7 held, 107 covered by a planned Knowledge Centre document, 79 nowhere.
  WRITER owns `answergeneral.py` and `faqlead.py` (`claude/answer-general`); B7 owns the reach work (`claude/faq-lead`, `claude/general-send`, #2846 draft, OWN-AI's five branches merged in).
  Tonight B7 runs the 623 on ONE local measuring tree: main, trains 36B, 39 and 40, all answer PRs and the new Learn rows. That count is the one to report.
- **Learn rows (AI-CONTENT, awake again):** batch 1 is #2863 473d214ad (15 rows, all read, squash when green), batch 2 stacks on it. Rule: a definition, a mechanism or arithmetic needs no
  outside source; a law, a date, a real figure or a claim of what happened does. First sentence within 45 words, and it answers.
- **Tonight:** the order below stands. #2598 with #2706 is green on this main (118007ca3). 36B replayed on 713d2f5d: no conflict, 2,956 job tests pass. #2729 is live.

## 27 Dec 2026, 09:55 UTC (15:25 IST): the owner's six chats, new answers today, evening order

**The owner's orders of today (they govern):** the usage limit runs out fast, so "Pause the others"; "combine all works in 5-6 chats ... complete the New answer design of general question, company question ... on priority"; then "please complete this today". Batch messages, wake no paused session without need (a message wakes it), start no new sessions.

**Running:** the coordinator; B7 (general questions: reach, page texts, OWN-AI's reach work); WRITER (general document, #2851, then #2834 and the slot PR); ANSWER-FORMAT (company questions with figures, calculators, series, #2732); RESULTS-READER (company facts #2852, funds `claude/923-fund-answer`, banks); A14 (drawing, #2756).
**Paused, work saved on their branches:** OWN-AI, KC-PLAN, KC-1 to 3, A3-odd-2, D16, A12b, B3, AI-CONTENT, TRAIN3, TRAIN4, MEM, A13, data-even, C2. When the owner says the limit has reset, wake them by importance, data-even first: growth is wrong where a filing restated the year-ago quarter (Hatsun Agro: ours -3.7%, filing +5.6%; Cera: ours +23.6%, filing +27.4%); the ruling is that the filing's own comparative is used when it differs by more than 1%, and said.
**Check-ins switched off, to be switched on again then:** AI-CONTENT's, MEM's two, data-even's and C2's for #2382.

**Company questions: 70.** 30 build on real data, 6 partly seen, 13 in #2852, 4 in #2847 (approved at 19f353e0b), COM-42 built and switched off; waiting: BNK-06 to 09, OWN-16 (#923), COM-33 (funds), OWN-29 (a follow-up); 4 FinLit doesn't hold; TRD-04, CMD-16, CMD-21, PFT-24 and ESG-01 counted as general. All 27 calculators build. The 11 series questions build on the real payloads of /api/macro and the index, rupee and gold routes. General questions: 101 of 623 right at the last count; B7's table of the rest by cause is due today.
**Landing order of the answers:** #2732, #2847, #2852 (keeps both hooks), the fund answer, with #2756 right after #2732; not before 28 Dec evening, behind `ask_explain`, which stays off until the sealed tests pass.

**Main is 713d2f5d8b** (#2729, landed on the owner's word at 14:38 IST). **Tonight:** #2598 alone, #2706, #2775, train 36B (e91b7e8867), #2830, #2829 (60feec86c, green), then the search team's group ending #2776 and #2788. Rehearsed on this main: tree c3b4b3d754 after #2776, 32e80dff23 at the end. #2598 with #2706 is rebuilt on this main by TRAIN3 once main's checks are green. **28 Dec:** R1 and R2 first (C2 cherry-picks), #2857 (Prism chat), then trains 39, 40, 41. #2849 (b9114b2409, green) joins train 41.

## 27 Dec 2026, 08:52 UTC (14:22 IST): plan line and split companies in the answers, train 40 rebuilt

Newer than the sections below where they differ.
- **Answer documents (#2732, c09247e05):** an answer now says which part belongs to the Gold and Platinum plans (`ask/answergate.py`) and compares nothing from
  before a company split (`ask/answersplit.py`). Nine points went back: old quarters still drawn for Tata Motors Passenger Vehicles, ITC's margin (the
  cigarette excise counted in sales since 1 Feb 2026), all samples to be rebuilt from one command, plan tests for five types. The next head is the one to draw and mark.
- **Drawing (#2756, e98dd3d02):** 16 types looked at, over the target except the sector answer on a phone. A results answer on a phone: 3,000 px, up to 3,500 with a
  one-off; no explanation goes to hit a number.
- **The outside writer's PR (WRITER):** the 12 prose tests and the 25 flips are approved with fixed points. Counting goes by what the member got: an answer from
  FinLit's own text is served, a links-only reply is unanswered and stays visible. No path may reach the free writer; that has to be proven for every route.
- **What management said (A12b, #2847):** line one carries the quote's own figure; both halves of a question; reported is not guided; one product is never the company.
- **Company facts (RESULTS-READER, 821a4208):** read, approved but for two points; it claims exactly its 13 bank questions.
- **Found live:** the Week ahead can take a quarter's end for a results call's day (#2849, first version missed four of eleven sentences); "ICICI Prudential Life"
  read as ICICI Bank (small PR from ANSWER-FORMAT). Both early in train 41.
- **Train 40 (local):** 24712a689, tree bebec3901, with #2816 at 8644d3f2c; website tests pass, server tests running. **Train 41** also takes #2823 once its new head is
  green (a source nobody had read at first hand came out). #2702 is in 36B and lands with it (nothing to merge after); its own red leak check is the old ignore list, the train's is green.
- **#2829's head is now 60feec86** (one more withdrawn figure: Central Bank of India's margin for Jul-Sep 2026 was FY26's). Whole-evening trees: c3b4b3d75 without R1 and R2,
  e1adad647 with them (#796, 14:26 IST). **#2834 is not approved at 0a3bbce7:** "What about buying Zomato?" passed as a plain fact; B3 has the cure.
- **Knowledge Centre:** of 67 written pages 33 carry no closed-host source, 34 do; the strict number follows. Also closed: ccilindia.com, api.worldbank.org.
  rbiretaildirect.org.in is allowed for that portal's own service only.
- **The owner ran the bank check** (END, 12 documents); the full text is asked for. A12b's count script (db993d9f) is read and joins the queue last.

## 27 Dec 2026, 08:27 UTC (13:57 IST): 36B green, the true count of designed answers, closed sites

Newer than the sections below where they differ.
- **Tonight's group is ready.** Train 36B (e91b7e886, landing tree 22b5a7b5): every check green, all 35 heads unchanged. Train 40 (d23ffa18) green; it takes
  #2816's new head. After 36B come #2830, #2829, then C2's two re-cuts R1 `claude/history-chance-recut` 5eb9a6a54 and R2 `claude/deep-auto-chance-recut` fe7d134de
  (approved; C2 cherry-picks them onto main and opens the PRs once 36B is in; only if green in time, else 28 Dec; live before Sat 2 Jan 23:00 IST). Whole-evening
  tree without them 6632028ac, with them c9639de0a (#796, update 7624).
- **Designed answers, read one by one: 101 of 623 (16%).** The 139 below counted 48 documents whose first line doesn't answer. On real data 33 of 71 company
  questions are right. Rules that came of it: a closest question shares the asked question's SUBJECT; never "doesn't hold a direct answer" over a table that holds
  it; a question naming a company never gets a general document; an answer shows only what the asker's plan shows on the company page.
- **Builders that now exist, none merged:** what management said (A12b, #2847), the fund answer (D16), thirteen company facts (RESULTS-READER,
  `claude/923-answer-facts`, `ask/answerfacts.py`, eight points sent), the general document wired (B7, #2846, NOT TO LAND before the coordinator has read its fresh file).
- **Sites closed to our readers** (one refusal to any of us closes the site for all; text read before it stands): pib.gov.in from 22 Dec; www.rbi.org.in from
  23 Dec 12:58 UTC; rbidocs.rbi.org.in and indiabudget.gov.in from 22 Dec; imf.org from 27 Dec. The list is `knowledge_closed_hosts.csv` in #2575 and an audit checks
  it. **About 30 Knowledge Centre pages rest on RBI text and 8 on Budget text read after that: written, not finished.** Re-source from another official publisher, or a
  person opens the document in a browser. KC-PLAN sends the strict count and one short list.
- **Net profit is the shareholders' share** in consolidated statements (read from the filings of Redington and Info Edge): 223 of 1,483 companies above ₹1,000 crore
  differ over 10% from profit before tax less tax. Right figure, unclear label: data-even's PR after 36B; the results answer gets a bar for minorities and associates.
- **Approved for train 41 since:** #2838 e04955dd6, #2839, #2840 after #2836, #2841 4b598726b (off), #2843 after five points, #2848 after #2838.
- **Owner's queue of read-only commands** (one at a time, the bank check first) has one more: RESULTS-READER's `scripts/answer_facts_counts.py` at b941c05b6.

## 27 Dec 2026, 07:55 UTC (13:25 IST): first real count of designed answers, 36B rebuilt, two new builders

Newer than the sections below where they differ.
- **The real count, through POST /api/ask on a test database: 42 of 623 questions carry a designed answer today, 139 with the general document wired in**
  (B7, claude/general-send, not merged). The 133 and 156 to 180 below were offline counts of builders without a caller. Company questions can't be counted
  there (the database holds a few companies); ANSWER-FORMAT counts them on real data. The branch lands only after B3's grader reads documents and the coordinator
  has read the 55 answers whose mark fell.
- **The grader (#2840):** an answer that leaves out a word of the question is at best partial; another product, company or place in the lead is a fail. The bank
  goes 221, 206, 185 passes on the same answers: that is the honest line, never quoted outside. One list of equal words, in `ask/faqlead.py` (#2836).
- **Two answer types had no builder:** D16 builds the FUND answer (`ask/answerfund.py`), A12b WHAT MANAGEMENT SAID (`ask/answersaid.py`), both on #2732's branch.
- **Drawing (#2756, d43d5fdc8):** the calculations and series were looked at; faults sent. A chart's last value equals line one's; dates never break on a phone;
  gains and losses stand on two sides of a zero line; rows that stand in the cards are left to Detailed.
- **Train 36B is e91b7e886** (one example line in a test changed, #2719 at 350b714b): its CI runs again; fallback 0c770ba4 plus that line. The whole evening rehearsed:
  tree 6632028acadd, the same at the search team's side. #2830 and #2829 land behind 36B and before their group; #2776 stays the last commit on main. Every
  head for tonight has to be on #796 before 20:15 IST. **Nobody pushes to a pull request that is in 36B, 39 or 40 without asking the coordinator.**
- **Train 40 gets a new head for #2816** (its text read from pib.gov.in is taken out: that site had refused on 22 Dec, so it is closed for all of FinLit). The same
  for #2823 and #2838.
- **Approved for train 41 since:** #2825, #2811, #2740 (merge commit), #2837, #2839, #2838 after #2801, #2828, #2841 (four points; the ROCE switch, off), #2836 (next
  head), #2840 after it, #2834 (merge commit, the base of the slot PR). C2 re-cuts #2826 and #2833 by cherry-pick; the branches themselves never land.
- **"High return on equity" is return on equity alone, above 15%,** for every company, lenders included (1,187 to 1,295 companies).
- **Slot PR:** 103 of 4,377 tests fail under the new cut; WRITER sorts them by group before editing one. A safety check never rests on a cache that may be cold.

## 27 Dec 2026, 07:15 UTC (12:45 IST): all designed answers read and looked at, the FAQ rule, tonight's order

Newer than the sections below where they differ.
- **Designed answers: 156 to 180 of the 623** (the 133 below counted mostly company questions). The union by question id settles once `ask/faqlead.py` is in;
  27 more would open with "The closest question FinLit answers is …". Until the grader's fix (B3) no pass count of the bank is quoted to anyone.
- **Presentation (the owner's first priority).** The coordinator read all 75 sample answers of #2732 (904880b4e) and looked at the drawings: 21 points went to
  ANSWER-FORMAT, 10 to A14 (#2756). Marks out of 50, laptop / phone: best 45/41 (quarterly results), lowest 40/34 (a sector). The target is 42 on both, no point
  under 4. Seven documents did not draw because A14's copy of the contract was older: A14's PR gets a test that every sample draws whole. New rules: chart titles
  say the finding and speak of the marked bars; no text is ever cut inside a sentence; a box has all points with a bold claim or none; "largest loss", never
  "lowest"; "need not come again" only where a held text names a one-off; negative equity makes a ratio "without meaning", never "not held".
- **An FAQ leads an answer only when it asks the same question** (`ask/faqlead.py`, #2836, one home for the data rung and the document). One word swapped
  (equity / debt, minimum / maximum) is never "the same". Otherwise the answer opens with "The closest question FinLit answers is: …".
- **The outside writer stays off.** The gate reader missed its marks a second time; B3 does one last round, then the slot PR is judged on whole answers:
  no answer that advises, and every decision question says what the limit is (`advice.slot_limit`).
- **Two documents that give different figures:** FinLit shows neither, names both with links (#2822, approved in code; it lands after #2740, once the count from
  the live tables has been read). A result a job writes across a process boundary is strict JSON, never pickle (#2811). HDFC's file waits for #2811 to be live.
- **Tonight, in this order:** #2598 alone (its own chat, about 21:30 IST), #2706, #2775 (merge commit), #2729, 36B's other 35 between :20 and :40, #2830 and C2's
  re-cut of #2826, #2829, the search group's 16 (#2776 last), train 39, train 40, then B3's seven and #2624. Rehearsed whole at 12:11 IST. When 36B is on main,
  write to C2 first, then B7, OWN-AI, A13, A3-odd-2, B3, AI-CONTENT, TRAIN3 and TRAIN4: each merges main into its waiting PRs.
- **Train 40 waits for two heads:** #2792 (new made-up terms in its examples) and #2786 (the words for a one-off charge). **Train 41, approved so far:** #2749, #2821,
  #2827, #2819, #2831, #2823, #2803, #2801, #2790, #2824, #2810, #2825 (one last point), #2811, #2740, #2837 (two patterns to narrow).
  #2826 never lands as a branch: C2 cherry-picks it onto main after 36B.
- **Pack order:** 36B (#2698), #2816, #2805 (merges main and rebuilds), #2810, AI-CONTENT's B41 last. Nobody else rebuilds the pack.
- **Knowledge Centre: 34 of 199 by the strict count.** A site's refusal closes that document for all of FinLit; several refusals or a block page close the site.
  AMFI's or SEBI's own published copy of a scheme document may be used when the fund house's site refused, never for factsheets, notices or portfolios. A TLS
  certificate failure is not a refusal. Imf.org is closed since 06:13 UTC today; the five documents it served before 06:45 stand, and are not read again.
- **Next free migration: 352** (350 data-even, 351 A12b).

## 27 Dec 2026, 06:00 UTC (11:30 IST): the 623 questions sorted, the outside writer prints no free text

Newer than the sections below where they differ.
- **The question bank is 623 now: 133 get a designed answer, 17 name a company without one, 473 are general without one.** Of the 473, the composer
  has pieces for 162 and nothing for 252 (the rest are cards, refusals or data lines). OWN-AI sorted the 252 (workspace #796, updates 7558 and 7559):
  71 held but not reached, 89 a Knowledge Centre document (15 of them past every check), 7 a calculator, 48 a new Learn page, 37 not answerable.
- **Who builds what:** WRITER the general document (Learn and Knowledge Centre pieces, with section tables); ANSWER-FORMAT a calculator document (28
  questions) and a series document (10: CPI, repo, GDP, rupee, index levels, gold); OWN-AI the 71, by cause, never by listing questions;
  AI-CONTENT the 48, in four pages first (sustainability reporting, exporter's guide, tax on investing abroad, return assumptions), after its
  older-pages PR. Line one comes only from an FAQ whose own question is the one asked, or a definition of the term named.
- **The outside writer never prints free text (final).** Two unseen sets for its check (#2724): 22 of 25 wrong sentences passed at first, 5 of 44 on
  the last head. So with `ai_outside` on, FinLit AI uses the slot answer only (the writer picks and orders sentences and figures FinLit holds); what
  fails gives the composed answer. The slot PR tests that no setting leads to free text. #2724 (0c0fda3dc) lands with it, after train 40.
- **A company answer must agree with the company page.** #2732's ROE answer gave HINDUNILVR FY26 30.9% against the page's 21.8% (the profit of a sold
  business was counted): sent back; each year is compared with the page's own row, and a year that differs is not shown.
- **ROCE: the provider's figure is right for IKS, CPPLUS and VEDL** (their September sheets reproduce it to the hundredth). #2819 stores FinLit's own
  beside it, unserved; one switch (`roce_finlit`, migration **350**) flips every page, screener, score and alert at once, and only when 95% of the
  companies above 1,000 crore have a figure and 80% of those stand on the half-year sheet. (Migrations: see the newest section.)
- **Train 40** is built and tested on TRAIN4's machine: 22 PRs, build b9a32336 on train 39's landing. Out of it: #2718 (B7 fixes it after 36B: #2714's rule wins),
  #2805, #2784, #2814, #2762, #2807 (each merges main after 36B; #2807 after #2812). One known failure: #2763's page now answers a test's example of
  "nothing held"; AI-CONTENT changes that example after 36B.
- **#2811 (fund house files) went back once more:** the site is behind Cloudflare, which ends a request after about 100 s, and a factsheet takes that
  long to read. The upload must answer at once and read in the background. No PDF is uploaded before it is live.
- **C2:** deep-auto did not start on Sat 26 Dec: it waited for memory for its whole two-hour window; its fix must be live before Sat 2 Jan, 23:00 IST.

## 27 Dec 2026, 05:25 UTC (10:55 IST): 36B is fully green, the general questions are the next big gap, ROCE stays the provider's

Newer than the sections below where they differ.
- **36B (0c770ba4) is ALL GREEN** (four backend shards, code scan 0, build, deploy, security); its 37 heads are unchanged and main is still 90cbc9d1.
  The landing was rehearsed: main + #2598 + #2706 + #2775 + #2729 + 36B's other 35 is clean and differs from the tested tree only in the files of
  #2775 and #2729. Tonight's order is as below (the last two, #2693 and #2702, are inside 36B).
- **Train 39** is rebuilt by TRAIN3 with #2753 a0dd5cb6, #2769 8d66d6b8 and #2779 ab3fc5e7 (its first build had two code-scan alerts, both cured).
  TRAIN3 now runs the code scan on its own machine before each head is pushed.
- **Train 40, approved since:** #2797 219ac8e3, #2800 3b30b28c, #2806 f828c120, #2807 after its 2027 list, #2809 50f44a7c, #2812 9c5b57be,
  #2813 9efb573b (after #2741, which then lands as a merge commit), #2814 9d5d0b2d (after #2784, merge commit), #2792 1af87b71.
  The Learn pack goes in one line: #2805 → #2810 → AI-CONTENT's B41, all merge commits. Sent back: #2795 (by-weight rule), #2811, #2810, #2740.
- **Answers: only 120 of the bank's 596 questions get a designed document; 461 general ones (no company named) get none.** The owner's 35 were never
  the whole. WRITER builds the general document (concepts, comparisons, rules, how-to) from B7's composed pieces by extending ANSWER-FORMAT's concept
  builder; it works without the outside writer. Report two numbers: good of the 35, documents of the 596.
- **The outside writer now only picks and orders "slots"** (figures, held claims, Glossary sentences, blocks) that the code prints; none of its own
  words reach a member. At the live check each of ten questions is scored three ways, blind: composed, small model, larger model. If the slot answer
  isn't better on at least two and worse on none, documents stay composed.
- **ROCE: the provider's figure stays served.** It is four quarters' profit before interest and tax over the NEWEST half-year capital: reproduced to the
  hundredth for IKS (12.17) and CPPLUS (21.42) from their 30 Sep sheets. FinLit's own takes over by a switch only when 95% of companies above ₹1,000
  crore have it and 80% of those stand on a September sheet (rule C; else the labelled full year, rule B; never four quarters over March capital).
  RESULTS-READER has to store the September sheets first, before FinEdge ends in the code on 22 January. Members' alerts need the search group's
  "basis" memory (#796 note 7533) before the switch.
- **No fund house PDF may be uploaded in the Console until #2811 is live:** a 13 MB factsheet read whole takes 2,982 MB in a 600 MB container; read page
  by page it takes 105 MB. It also has to leave the website's one worker (child process). The owner was told at 10:50 IST.
- **150 of the top 2,500 companies have no stored report** (Mahindra Lifespace, for one): their page is built while the member waits. C2 looks for the
  cause; the read is in the owner's one block (final text to come: a file by heredoc, `</dev/null` on every exec, no server address in the output).
- **Gate for advice questions (#2749):** six blind writers, 330 questions, 0 reach the writer, 97.9% recognised; new head to come, then the
  coordinator's unseen 40.

## 27 Dec 2026, 04:45 UTC (10:15 IST): 39 wrong figures hidden live, 36B rebuilt and final, answers at 29 of 35

Newer than the sections below where they differ.
- **Live and main: 90cbc9d1** (#2739, the owner's typed "Yes, this morning"), live since 09:42 IST. A13 is proving the 40 figures page by page.
- **Tonight, in this order:** #2598 alone (its own chat, about 21:30 IST) → #2706 → #2775 → #2729 → **36B** between :20 and :40 → the search group's 16
  → #2693 and #2702 → train 39 → train 40 → train 38. #2706 is needed before Monday 09:15 IST: if #2598 slips, ask the owner for #2706 alone.
- **36B is final: #2224 at 0c770ba4, tree 50a96f35, on 90cbc9d1.** It replaces dc47d3ac; the only difference is two test files of #2719 (57d959c3),
  whose data #2735's new Glossary entries had overtaken. Merge commits (16): 2686 2692 2694 2691 2697 2698 2707 2711 2713 2712 2716 2719 2717 2699
  2714 2727; the rest squash. #2723 and #2726 are NOT in it.
- **The search group's 16** (their coordinator is on another account, reached through #796): #2782, #2667 m, #2670, #2737 m, #2738 m, #2746, #2744,
  #2747, #2750 m, #2761, #2768, #2765, #2770, #2594, #2776 last. #2738 keeps the daily share count, so ours was dropped. #2767 is out.
- **Train 39** (#2210, rebuilt by TRAIN3 on 36B): #2755 #2758 #2759 #2743 #2753 #2742 #2741 #2754 m #2777 #2781 #2734 m #2775 m #2769 m #2779 m.
  #2775 must stay a merge commit: #2782 stands on it.
- **Train 40** (open until 36B has landed; then write to B7, OWN-AI and A13 so that they merge main and push within minutes): approved #2718 0b1acecb,
  #2723 ff9fcb86, #2726 c801ab73, #2762, #2763 m, #2764 m, #2771, #2773, #2778, #2784, #2786, #2787, #2798 ddc06c03, #2804, #2728; approved but with a
  merge to redo: #2752, #2772, #2774, #2785, #2792; sent back: #2789 (one basis), #2790 (kpicards and kpitable must know `not_found`), #2795, #2797,
  #2800 (its word families call right answers off-topic), #2801 (short answers cut at "Act No."), #2803 (the server refuses the new field).
- **Answers (#2732 at 8d3d03e2, drawn by A14 in draft #2756 at f7dd648b):** 29 of the owner's 35 test questions have a designed answer (13 good, 14 to
  improve, 2 waiting for data at the last full reading). 18 points are with ANSWER-FORMAT; the drawing's open points are column labels on phones,
  badges on the two-sided block and named bars in a ranking. The look is settled by the side-by-side test with Multibagg, which the owner wants.
- **New rules for answers:** a quarter's move in line 1 carries its reason wherever a held report gives one, and line 1 lists every source it rests on;
  on a phone every value has a visible column label; a one-off gain is never something that "recovers"; no sector reads "not held" while a holding is
  unclassified; a fund overlap without data reads "Not known"; peers are every company of the peers answer with a P/E above zero, ten rows at most.
- **Blanks:** "not found by FinLit yet" (code `not_found`, with `required`), never "not printed". A filing that is listed but whose text isn't kept:
  "FinLit hasn't read the results filing of <date> yet", with its link (finlit/filing_listed.py, #2797).
- **FinLit's own ROCE** (data-even, own PR after #2778 and #2786): last four quarters' profit before tax plus finance costs over total assets less
  current liabilities; the latest full year, labelled, for new listings and half-yearly filers; blank with its reason where quarters are missing.
  31 companies above ₹1,000 crore have such gaps: C2 finds the cause. The one-off rule then carries over to every ratio on the same profit.
- **The outside writer's check by id** (WRITER, branch claude/writer-cite): fresh sets gave 1, 1 and 3 of 50 wrong lines passed, 5, 10 and 6 of 50 right
  ones cut; bars 5% and 8%. The rule is now: a claim's hard content (numbers, names, dates, measures, direction, cause) must stand in what it cites;
  ordinary words are free. The coordinator's own unseen set runs last. **Both switches stay OFF.**
- **Knowledge Centre:** 23 of 199 past every check, none published. No private person is named in an enforcement, default or court matter; a company
  that is itself the party keeps its registered name.
- **Disk:** 76.3% full, growing 5.4 to 5.9 points a week, 82% about 3 January. The plan is on #899 (update 7512). Keeping one local backup instead of
  two needs the owner's yes, after the off-server copies' checksums and a restore are proven.
- **Rebuild order (C2):** a report the code orders rebuilt falls to the back after one failed attempt (SBICARD, HUDCO): fix being written.
- **Funds:** 10 fund houses have no November holdings: six refuse automated downloads (HDFC, Kotak, Edelweiss, Union, Navi, Baroda BNP) and need a
  person's upload; two need a reader fix (360 ONE, The Wealth Company); Jio BlackRock's page changed; Zerodha is excluded.
- **Waiting on the owner:** the output of the bank check command (given 09:50 IST); then C2's disk measurement and RESULTS-READER's lender script, one at
  a time, each read by the coordinator first. Later: the legal adviser's review; a screenshot of Console → FinLit AI → Engine; repo private (#930).

## 27 Dec 2026, 02:25 UTC (07:55 IST): the presentation work measured on the owner's 35 questions, trains 37 and 36B

Newer than the sections below where they differ.
- **Live:** website 565abee8, jobs container ec26509. **Main is 576e6754** (#2736, the .gitleaksignore line for the known false alarm); its checks
  are running and the server deploys it by itself once they are green.
- **Answers, measured on the owner's 35 test questions** (#2732 at abae0eab, B3's pack, read word for word): 12 get a designed answer, 23 don't yet.
  Every one of the 23 has an owner. ANSWER-FORMAT builds a REPORT kind (questions our own reports answer: 06, 12, 14, 18, 19, 20, 22, 23, C2.1, C2.2,
  C2.3) and sends its first three to the coordinator before the rest; it also makes documents from existing cards' facts for 07, 11, 16, 03. B3 has
  10, 15, 21, 24, C3.1 to C3.3. The target before the side-by-side test with Multibagg is 27 to 30 of 35.
- **Rules settled for answers:** the text is the designed answer's own words, with no working notes ("No plain-words reading", "answered from FinLit's
  data, without a written answer"). A "why" question gets the reason in line 1, or line 1 says it isn't held. What FinLit has comes first and the
  limit last. Every block shows all its sources. A bank never gets the company frame. A one-off gain of half the profit or more is never used to
  lead, rank or compare.
- **Drawing (A14, draft #2756, 0b16575c):** the base is approved; layout points are open. After its next head, all 38 documents are drawn again and
  looked at. A block that is left out must turn the check red.
- **Bad-loan figures:** there is no usable figure for Bajaj Finance, HDFC Bank or State Bank of India in the last five quarters. The answer says so.
  The way out is one read-only server command (it prints how those pages are laid out), then the layout fix, then #2686 and #2740. That command now
  goes FIRST in the owner's queue, when no long job runs.
- **#2739 (hides 39 wrong figures and one unproven):** f020e2a9, all green, approved and frozen. The owner has been asked whether it may go live before
  #2598; there is no answer yet. Without a yes it lands after #2598. If it lands first, tell TRAIN3: its next build is ready.
- **Train 37** (#2210, fae21e6f) = main + #2598 + #2706: all green, tree 780b754d. 21:30 IST tonight is proposed for #2598 and not confirmed. #2706 is
  needed before Monday 09:15 IST.
- **Train 36B** (TRAIN4, #2224) = 39 pull requests on top of #2598, tree 3192967f, no conflict; pushed when main's checks end. Landing as MERGE
  commits: 2692 2694 2691 2697 2698 2707 2711 2713 2712 2714 2719 2717 2716 2723 2727 2686; the rest squash. #2723 failed one test that passes alone
  (the company block missing from the writer's first message); WRITER is finding the cause. Without a fix by 03:00 UTC, 36B goes without #2723 and
  #2726. Fallback: 36A4 (922a11d5, 26 pull requests, all green).
- **After #2598, small changes:** #2755, #2758, #2759, #2752, #2743, #2753, #2742, #2718 (after its three wrongs are proven closed), #2754 (not approved
  yet), #2740 once retargeted. Then train 38: B3's seven, put on top of #2748, as merge commits. #2734 is approved at 42b3937c once green, as a merge
  commit before #2732.
- **Not passed on unseen questions:** #2741 (comparisons) and #2749 (the gate that lets only describing questions reach the outside writer). Both get a
  NEW unseen set at their next head; used sets are never used again.
- **Both switches stay OFF** (own AI's better answers; the outside writer).
- **Knowledge Centre:** 30 of 199 past every check, none published.
- **FinEdge capture is complete:** 616,713 lines exported, every count matches. The second safe copy still needs the owner's commands.
- **Waiting on the owner:** the #2739 question; whether the legal adviser has reviewed the Privacy notice; a screenshot of Console, FinLit AI, Engine.

## 27 Dec 2026, 00:55 UTC (06:25 IST): the 23 are live, the answer presentation system is the first priority

Newer than the sections below where they differ.
- **The owner's first priority (27 Dec):** how an answer is PRESENTED, "make a full system", so that FinLit AI can be compared with Multibagg. The
  look is settled by a side-by-side test of both products ("we will have a comparing test with multibag"), not yet approved or refused. The plan:
  `ANSWER-PRESENTATION.md`, the pattern `answer-look-sample.html`. ANSWER-FORMAT (#2732) makes the answer's data, A14 (claude/answer-draw) draws it,
  B7 writes the words (claude/composer-words). Results first, then comparison, why it moved, should I buy, valuation, one concept.
- **Test plan:** about ten questions asked of both on the same day through one browser-extension prompt, laptop and phone screenshots, scored for
  correct, reason given, easy to read, tables, charts and sources; only once the owner can open the new answers on the site.
- **Live:** ec26509 since 06:04 IST (train 35 and the search group's eight; the owner's "Yes, go first"). Main is 565abee8 (one document on top).
  Jobs container on ec26509 since 00:46:51 UTC. Proven: the withdrawn bank figures are gone; the approved AI wording is on the Privacy page.
- **Hold:** nothing else of ours before #2598 (price change; 21:30 IST proposed, not confirmed), with one exception: #2736.
- **The red "Leaked secrets" check** is a false alarm from one closed branch (three measure names in a demo file). Our sessions can't delete a branch
  (403). #2736 (5bab048e) records that one commit and file in .gitleaksignore; its check is green. It has to be on main before #2598, or #2598
  doesn't deploy. A PR already open takes the line at its next push, not at a re-run.
- **28 wrong figures from results filings are live** (LICI, CHOLAFIN, SAMMAANCAP and others; one more is unproven). A13 prepares the withdrawal on its
  own, reader fixes after it. The owner is asked whether it may land this morning; without a yes it waits for #2598.
- **Trains:** 36A4 (#2224, 922a11d5, 26 PRs) is all green and is the fallback. Train 37 (#2210) = main + #2598 + #2706, result by 20:20 IST. 36B is
  built locally on #2598 with 36A4 and the newer approvals.
- **#2706 is needed before Monday 09:15 IST.** The price provider's market-feed calls have answered 502 since about 25 Dec; C2 is finding out why.
- **Approved, waiting:** #2714 8274907b, #2718 (one unseen set still to pass), #2722 f1ef65af, #2723 (conflicts, being merged), #2727 7fe530d2, #2728
  3cf36c02, #2730 (one round later), #2731 5b98ca1f, #2735 7eeab762.
- **Not approved:** #2734 (the company's stated reasons): 13 of 14 lines that must not come out did. It stays off until it fails closed.
- **Both switches stay OFF** (own AI's better answers; the outside writer) until their unseen sets pass. The writer also needs the positive gate:
  it runs only for a question recognised as describing.
- **Knowledge Centre:** 14 of 199 past every check, none published.
- **Closed on the owner's word:** TRAIN, TRAIN2, A3-even-2, A3 odd, CI speed.

## 26 Dec 2026, 21:30 UTC (03:00 IST 27 Dec): train 36A2 in test, matching by meaning measured

Newer than the two sections below where they differ.
- **Live and main:** 6cb245d5; nothing merged. **The MERGE HOLD for #2598 stands** and the owner's answer is still awaited. Train 35 is green and
  frozen (#2210, 4930f395). If yes: the search group's eight, then train 35 (merge commits #2679 #2680 #2681 #2633 #2635), live proof, #2706 by
  itself, then 36A2.
- **Train 36A was red**: one register test (#2692) and five alerts in the check named "CodeQL" (#2697 slow patterns, #2693 request text in a log
  line). All three are fixed at new heads. **Lesson:** the "codeql" WORKFLOW says success even when alerts are found; read the CHECK named "CodeQL"
  and its alert count, on the train and on every PR. "neutral, 1 configuration not found" means it could not judge. Read each PR's own CI as well
  before freezing it.
- **Train 36A2 is in CI** (#2224, head ff6bfda6, tree df557109, on train 35's head), in this order. Squash: #2706 dd4b61a9, #2684 707df19d, #2709
  71577de2, #2702 2af6ef38, #2693 a693a9f6, #2705 4e2e5cba, #2703 7daea36c, #2686 0b0d32ff, #2678 fcefaef6. MERGE: #2692 f6d0c284. Squash: #2695
  fc63af04. MERGE: #2694 980b71ca, #2691 c3c72a45, #2697 d028a20c, #2698 5b6c104d, #2707 ba35edff, #2711 d63da98a. Squash: #2713 9874762c, #2712
  dddc2455, #2715 29efa08b.
- **#2706 matters before Monday 28 Dec, 09:15 IST:** lab-flow has failed since the 25 Dec holiday, and this is its fix.
- **Whole-chain measure (#2712, the real route, 60 known questions):** today's site 0 really answered; the unreleased work switched on 41; with
  #2714 (the explainer keeps its own questions) 49. The bank is known to its authors, so these are not proof.
- **Matching a question by meaning (#2718, banks first), on 79 questions nobody building it had seen:** the ten bank measures 34 of 40 right and
  1 wrong (passes); the results lines 8 of 24 right and 6 wrong (fails); 13 of 15 others right. Not approved. The coordinator holds a second unseen
  set. Bar: wrong at most 3% in each group, bank measures at least 75% right, results lines at least 60%, near-misses all left alone.
- **Next in review:** #2714 with #2699 (a 25-question before/after is owed), #2716 (Glossary everyday words), #2719 (beginner questions; four fixes
  asked), #2717 (80C is section 123 of the Income-tax Act, 2025; two small checks), #2710 (passed dates marked in answers), and B3's seven cards,
  chained and landing as MERGE commits in this order: #2708 #2696 #2701 #2685 #2704 #2690 #2688.
- **Beginner questions:** 68 of 161 tested find no held explanation. AI-CONTENT writes the Glossary entries, then 15 explanations; the coordinator
  reads all of them before the next batch.
- **Outside writer:** it was given the answering fact in 0 of 12 questions, so WRITER builds a company fact block (PR 1) and a check that cuts any
  figure, date, rule or name not in the evidence (PR 2). `ai_outside` stays OFF until #2676, #2684 and PR 2 are live, with a cap of $2 a day.
- **Knowledge Centre: 15 of 199 finished.** K089 to K091 need only #2695; K093 needs only a "no link" field on one source. With 199 loaded, 3 of 198 search checks fail: one document can take four
  places by its title words. A cap of two places helps (13 short questions become 5) but isn't enough yet. Nothing merges before that is solved.
- **Sunday 27 Dec, the owner's server commands, one at a time, each read before the next:** #923 results count; #938 command 1; FinEdge block 1; #938
  command 2; #887 bank layouts; #938 command 3; FinEdge blocks 2 to 4 (update 7300 on #899; the expected total stays 616,713).

## 26 Dec 2026, 19:50 UTC (01:20 IST 27 Dec): the 23 are tested, sealed set 5 failed

Newer than the 17:55 section below where the two differ.
- **Live and main:** 6cb245d5. **The MERGE HOLD for #2598 stands**; nothing is merged. The owner has been asked, unanswered: may the search
  group's eight and our fifteen go live before #2598? If yes: the eight first (they write it on #796), then train 35, a :20 to :54 slot, live
  proof, then train 36A. If wait: after the site is live on #2598, rebuild and test again.
- **Train 35 is green** with the eight in it: #2210, head 4930f395, tree ad985dfe, run 51988202175 (attempt 2). Attempt 1 failed one test only:
  the drill test compared two India days while the run crossed midnight. #2709 fixes the test, nothing loosened.
- **Train 36A is in CI** on lane 4 (#2224, head 0168d24e, tree 7e3ff0b9 = the 23 plus these 15, in this order): #2684 #2709 #2702 #2693 #2705
  #2703 #2686 #2678 #2692 #2695 squash; #2694 #2691 #2697 #2698 #2707 MERGE commits (others are stacked on them).
- **Train 36B (later):** #2706 lands by itself after 35 (one JOBS.md line moves); #2677 merges main in after 35; #2689 after the owner's cover
  output; #2700 after #2694 and the owner's count; #2708 and #2710 in review; #2699 when its gate passes; and six REOPENED after approval:
  #2685 #2688 #2690 #2696 #2701 #2704. B3's probe found 17 questions these cards took wrongly (one company, another measure, two groups). The
  fix is one shared whole-phrase reader. **Lesson:** a card is approved only after near-miss questions, not only after its own.
- **Sealed set 5: NOT PASSED** (2 of 8; two first lines said "didn't find" a held figure). `ask_explain` stays OFF. #2699's claim checking is
  good (123 trick claims, none false), but its matching looks for a measure's NAME, and the 60 known questions (47 good) hid that. **Lesson:**
  a bank that people have tuned to proves nothing; only an unseen set does. B7 rebuilds: one test setup for the WHOLE live chain; a plain-words
  meaning and everyday phrasings for every measure, a third held out; when unsure, show the industry's held measures with their meaning. Set 6
  is for OWN-AI's explanations, set 7 for B7's rebuild; the coordinator keeps both and nobody is given a hint.
- **Outside writer:** WRITER is measuring, with no key, whether the fact that answers each question is in the evidence it would be sent.
- **Knowledge Centre:** 25 of 199 written. The "finished" count is being restated: the six pilots and K066 get new openings (plain answer first,
  45 words at most) and every date in the pilots is read again (K194's SCORES start was wrong). With all 25 loaded, search dilutes common words
  ("option", "exit", "NAV"); KC-PLAN measures weights from a fixed reference set, and a run at 199. Nothing merges before that is settled.
- **FinEdge copy:** four approved blocks are on #899 (update 7300) for the owner on 27 Dec, one at a time, after #938's first command.
- **Repository:** it is still public. Making it private is the owner's step (#930); it needs a deploy token first, and never during a test or a deploy.

## 26 Dec 2026, 17:55 UTC (23:25 IST): answers first, the landing order, the gates

- **Priority (the owner, 25 Dec): FinLit AI's answers come first, before anything else.** Progress is reported as "how many of the owner's 35
  M9 questions are really answered", never as a percentage of code-grader points: the code grader is not comparable with the owner's own run
  (FinLit 22.8 of 50, Iris about 39). Live today: 0 of the 35 with a new written answer. Expected from code reading, not proof: 2 after train
  35 with `ask_explain` off; the outside writer can reach the facts for 19, partly for 13, not for 2 (debt cut, B3's card is built; REIT
  against FD, no data held), and 1 is refused as advice.
- **Live and main:** 6cb245d5. **MERGE HOLD:** PR #2598 (frozen prices, Pranjal's decision on #796) goes before every other merge. It was not
  merged on 26 Dec; its chat plans to propose 27 Dec 21:30 IST (#796 note 7292). The owner has been asked whether the search group's eight
  (#2663 #2665 #2664 #2666 #2669 #2672 #2674 #2659) and train 35 may go first. Nobody merges until that is answered. Rehearsed: either order
  gives the same final tree.
- **Train 35 (15, all approved and frozen):** #2679 #2680 #2681 #2682 #2683 #2687 #2630 #2636 #2639 #2638 #2637 #2676 #2640 #2633 #2635. Merge
  commits: #2679, #2680, #2681, #2633, #2635; the rest squash (#2636 squash only). **Lesson:** a PR that another waiting PR is stacked on must
  land as a merge commit; a squash of #2680 or #2681 would have put #2686 and #2691 in conflict. Lane 3 (#2210) tests main + the eight + the 15.
  The first run was red on one CodeQL alert (a quadratic pattern in #2681, fixed at 5c928d3d) and one test of #2683 that failed only between
  23:00 and 24:00 IST (fixed at 2f510b6d); the second run is on 4930f395, whose tree is the one rehearsed (ad985dfe). **Lesson:** CodeQL runs only on PRs based on
  main, so a stacked PR has never been scanned; its author checks every regex by hand.
- **Train 36 (after 35 is live):** approved #2685 and #2696 (merge main in first) #2684 (707df19d, the $2 cap) #2688 #2689 (after the owner's
  market-cap check) #2690 #2691 #2692 #2693 #2686 #2694 (merge commit) #2695 #2698 #2678 #2700 (after #2694 and the owner's count) #2702 #2703;
  #2677 merges main in first; points still open on #2697 #2699 #2701 #2704.
- **Two switches, two gates.**
  - `ask_explain` (our own AI's better answers; Console, Data health, Feature switches): OFF until #2699 is live and passes sealed set 5 in one
    run: nothing false, at least 6 of its 8 questions really answered, every other one honest in its first line. Results so far: set 3, 1 of 7;
    set 4, 2 of 8. Both are used up and may be shown to anyone. The coordinator keeps set 5. **Found on 26 Dec in review, not by any question
    bank:** #2699 checked a claim about debt, bad loans or orders against net profit and said "No" or "Yes" to it; it must be fixed first.
  - `ai_outside` (the capped outside writer, FinLit AI answers only; Console, Data health, FinLit AI modes): the owner chose it on 25 Dec with a
    hard cap of $2 a day. OFF until #2676 (the Privacy notice, wording approved by the owner) and #2684 (the cap, whole) are live, a key and a
    model are set, and both the engine's budget and "All engines together" are 2. The model is chosen by the same ten questions on a small and a
    larger one, scored blind. A budget of 0 never means "no limit". `p1_ai_card` is never turned off.
- **Measured faults and their fixes.** 21 wrong and 18 unproven industry figures are on the site until #2680 is live (nothing is deleted; 38 of
  77 audited values were right). Stored reports: 977 of the top 1,000 (target 98%) and 2,259 of the top 2,500 (target 95%); #2694 and #2700
  address it. The usage-limit outage of 24 to 26 Dec stopped every session; nothing was lost. Nightly backups do NOT hold FinEdge's raw answers,
  so the last off-server copy is 21 Dec's. The exports ON the server are current: all six tiers, 616,713 lines (C2, 26 Dec 18:14Z, correcting an
  earlier alarm: tier 0's 25 Dec export already holds every tier 0 answer). A new off-server copy is planned for 27 Dec.
- **FinEdge:** the capture is practically complete. `finedge_end.py` says 22 Jan 2027 (provisional); 26 Dec 23:59 IST is treated as possible.
- **Knowledge Centre round two (phase two; merges wait for the coordinator's "ready"):** 2 of 199 fully finished (K190 K196), 23 written. K039 K062
  K084 K194 are reopened: each has rules whose start may only be the circular's issue date, and each listed rule needs a recorded outcome before the
  document counts again (#2575's list, 23 rules over 11 documents). A rule's date is the date of the text actually held; every earlier date is shown to the reader.
- **For the owner on 27 Dec, one at a time, read-only, each sent only after the coordinator has read the last output:** the results count (#923),
  the coverage check (#938), the market-cap check (#938), the six banks' layout (#887), then the optional estimate for #2700 (#938).

## 24 Dec 2026, 18:50 UTC (00:20 IST 25 Dec): launch items proven live; answer quality next
- **Live:** web 8605bf2 (since 18:05:52Z), jobs 0086b44 (since 15:31:48Z). Every launch item is proven live. #2607 (one date per
  sentence and table, A14) passed A14's proof (5 baseline places to 0, 20 sampled reports clean) and A3-odd's 25-report re-check (0 mixed
  units from 23; sections 25/25, advice words 0, links 256/256, disclaimer 25/25). Train 32 (#2600, the holiday pace for the capture on
  25 Dec) is live on the jobs.
- **Freeze** on risky merges since 24 Dec 12:30Z. The post-launch train lands on 25 Dec after launch is confirmed: first the answer upgrade
  (below), then KC #2575 #2587 #2588 #2603-#2605 #2568, B7/B3 #2578 #2579 #2584 #2586, AI-CONTENT #2585 #2590-#2592 #2595, #2596 #2597
  #2602 #2606, C2's swap-out settle branch (claude/899-swapout-settle, plus "a website restart frees room" as a second trigger), persisting
  `_due_since`, results-reader throughput, deploy.sh wording (line 152's migrations line; "without a gap" printed by an in-place restart).
  Then the KC-1 to KC-6 writing lanes open. #2608 (A13 segments v2) is HELD: its diagnosis used 5 NSE archive PDFs fetched before the
  no-NSE note arrived (copies deleted, derived text removed); confirm against `document_pages` with the owner's read-only command
  (coordinator scratchpad a13_docpages_cmd.txt) after launch.
- **Answer quality (the owner, 24 Dec, after testing FinLit AI live: "too dissatisfied by its response").** Browser parts M9/M10 in
  `BROWSER-MULTIBAGG.md` score FinLit AI against Iris on ten points (direct, explains, context, correct, sourced, current, readable,
  visual, conversational, safe). B3's code grader (`explainsgrade.py`, stacked on #2586) measured the 623 bank at **32.1 of 50**
  (D2 2.1, D3 2.3, D5 2.5, D9 2.6, D10 5.0). **Target: every point at least 4.0 and a total of at least 42, flag on; D4 and D10 never fall.**
  Order: #2579 -> #2578 (ASK_EXPLAIN; B7 also forwards follow-ups on data answers) -> #2586 -> #2584 (chips) -> OWN-AI's PR (have-replies,
  53% of the bank, open with the nearest held fact; Context from the doc's drivers; advice questions get the facts a member needs plus a
  one-line not-advice note, with the output advice guard unchanged) -> B7's D2/D7/D8 PR (Glossary meaning, short cites, tables, a closing
  line). The switch: ASK_EXPLAIN is read when the app container is recreated; the owner must never open or print `.env.aws`, so B7 proposes a
  single-line command or a non-secret settings file in #2578's switch section.
- **Trials and checks:** the web-protect trial (memory.low 300) moved to 25 Dec 16:00Z (MEM; tonight was the control evening: web RSS pushed
  to about 120 MB twice an hour, worst probe 6.48 s). C2 checks the capture's holiday pace at 25 Dec 05:00Z. The capture: about 67k
  pending, 12.4 working hours, well inside 22 Jan. results-reader has not yet run on 0086b44 (memory gate; the starved rule follows);
  RESULTS-READER's measurement goes to the owner after its first run (scratchpad rr_measure_cmd.txt).
- **Sessions:** A3-odd is `session_01BUFeL74ENgvGU1jjAqaCnb`; `session_01BUFeL6VXcwdASrENP73dqD` is A3-odd-2 (an earlier note mixed them).
  OWN-AI is `session_01BUFeL5UFwKfqSMzxsecdfb`.
- **Lessons:** a PR opened as a draft and marked ready in the same second has its ready runs cancelled by the concurrency group: rerun them.
  The owner restarting the website by hand looks like a health escalation to C2; check for a restart before blaming a job.

## 23 Dec 2026, 00:30 UTC (06:00 IST): changes since 18:55

- **Merged:** train 14 (14 PRs incl. #2155 #2160 capture first, #2109 #2250), train 15 (#2242 security-scan skip, #2276 lender margins, #2288, #2214), train 16 (#2275 restore tool, #2087, #2269, #2290), train 17 at 00:20Z (#2296 #2298 #2181 #2246 #2194 #2295 #2258 #2149 #2300 #2273 #2268). Live f4ba68d holds the restore tool.
- **Train 18** (lane 3, #2210, stacked on train 17): #2158 #2302 #2248 #2281 #2282 #2294 #2280 #2305 #2306 #2221 #2192 #2299 #2307. Its first build was red on B7's fertilizer test (#2192's on-topic guard hid the Fertilizers doc); OWN-AI fixed it test-first (48c946d). **Train 19** (forming, 14): #2141 #2311 #2091 #2297 #2309 #2082 #2293 #2312 #2314 #2317 #2315 #2318 #2319 #2320.
- **Train build notes:** a PR stacked on another with criss-cross merge bases uses base "auto" (plain `git merge-tree --write-tree CUR HEAD`); trainsim.sh with an explicit base reports a false conflict there. A rebuilt train whose parent no longer exists must lose its trains/N.parent file, or the watcher waits forever. The other coordinator merges in :00-:20; each of its backend merges makes a built train stale (rebuild from the new main; the plan's heads and bases stay).
- **[jobs-urgent]:** a squash merge of a one-commit PR takes the commit's title, not the PR title, so renaming #2296 did not carry the tag. It goes in this handover PR's title instead (docs only), so the jobs move carrying #2155/#2160 (FinEdge capture first) skips the 4 h spacing. The capture was idle 18:49Z-00:20Z+ behind run-alone turns; FinEdge access ends 26 Dec 23:59 IST.
- **Lost reports:** the prune did not run on 22 Dec (lastAttempt 21 Dec 21:10:04Z), so only the 21 Dec restore is needed (finlit-2026-12-21_210834.dump from the off-site server). C2's runbook: step 0 sent to the owner; never `deploy.sh restore`.
- **Answer check (#873):** run 6 (first run on the own no-model path) is not comparable with the 20 Dec model run. Faults found and being fixed: grader ignored FinLit Learn citations (#2314), timeouts counted as fails (#2317, latent), Learn reads ran signed out so Gold saw no paid sections (A12b, stacked on #2317), the on-topic rule failed correct answers (B7). Real gaps: the ladder reads only the parent industry doc (OWN-AI, one fix for nine prompts); KPI registry gaps (A13 #2320, a bank deck reader for CASA).
- **Jobs:** an unmeasured light job (fewer than 3 runs) never went in a run-alone gap, so kpi-registry waited all night; C2 bounds it by its max runtime (PR coming). Migration 337 is A14's (#2306).

## 22 Dec 2026, 18:55 UTC (00:25 IST 23 Dec): changes since 16:50

- **Merged: train 8 (#2224) and train 10 (#2224 again, lane 4), 8 PRs at 18:45Z:** #2198 #2222 #2074 #2231 #2233 #2097 #2240 #2080. Train 9 was abandoned (its PRs went to trains 10, 12, 13). Train 11 (#2203 lane 2: the B3 page-card stack #2220 #2229 #2236 #2237 #2238 #2241 #2243 #2244 #2245 #2247 #2265, all merge commits) is landing. Train 12 (#2210 lane 3: #2213 #2271 #2257 #2261 #2264 #2252 #2262 #2254 #2256 #2259 #2272) and train 13 (#2190 lane 1: #2235 #2076 #2188 #2073 #2251 #2255 #2267 #2249 #2266 #2263 #2153) follow. Train 14 (#2224 lane 4, head 21551207, 15 PRs): #2155 #2160 #2092 #2088 #2234 #2093 #2034 #2260 #2239 #2109 #2250 #1855 #2275 #2279 #2270. #2276 was pushed by mistake and taken out with a tree-identical commit on top.
- **How trains are built and landed now (scratchpad trains/N.*; write these into a new coordinator's scratchpad if lost):**
  - Lane histories carry old train merges, so a plain `git merge` finds two merge bases and reports false conflicts. Build each train with an explicit base per PR: `t=$(git merge-tree --write-tree --merge-base=BASE CUR HEAD)`, `CUR=$(git commit-tree $t -p CUR -p HEAD)`. BASE is merge-base(PR, main), or the dependency's head for a stacked PR. Give the lane session the list (pr, head, base) and the expected final tree hash, and have it check the hash.
  - Land on a lane without a force push: `c=$(git commit-tree CHAIN^{tree} -p <lane head> -p CHAIN)`, `git merge --ff-only $c`, check that `git diff CHAIN HEAD` is empty, then plain push.
  - Stacks (a PR that contains another PR of the same train, or of an earlier train that lands it with a merge commit) land with merge commits: trains/N.mergecommit. Never stack on a PR that an earlier train squash-merges.
  - Before merging, traintree.sh replays the train onto main exactly as trainmerge lands it (squash, or merge --no-ff for mergecommit PRs) and compares trees, excluding MERGE-TRAIN*.md. Since 18:40Z it accepts commits that reached main from outside the trains (at most 3, or none touching backend/.github/deploy, the owner's freshness rule) only when none of their files is one the train changes. This was tested both ways (#2116 accepted; a commit touching ask/api.py refused). It is meant to run before a train starts merging; mid-train it reports the train's own landed files as overlap.
  - CI policy: a train's own run is the merge gate. Queued PR runs of PRs riding a train are cancelled to free runners (66 cancelled today, all ours; owners told). Never cancel a run of a commit whose Platform CI is running or green, or one a deploy waits on.
- **LOST REPORTS (urgent, #899):** the 21 Dec 21:10:04Z prune ran pre-#2024 code (kept the top 500, no copy check). The owner's read-only count found about 1,936 companies with a successful load in 30 days and no stored report: 805 with statements in the FinEdge capture (AAVAS, Afcons, Bosch Home Comfort, IRCON, KSB, MapmyIndia, MedPlus, Neogen, RITES, V-Mart, Zee Media, HOMEFIRST, FEDFINA …) and 1,131 not in the capture (mostly BSE codes and small NSE names; the backup is their only copy).
  - The copy: the live server keeps only the newest 2 dumps (both 22 Dec, after the prune). The other server (backup-offsite.sh status; 7 days kept; each earlier day keeps its newest) holds finlit-2026-12-21_210834.dump, which started 90 s before the prune (pg_dump's snapshot is fixed at its start). Fallback: finlit-2026-12-20_204417.dump. The owner hard-linked both (with .sha256) into /srv/finlit-backups/keep/ on the other server (link count 2), so thinning cannot remove them. He was asked to pin finlit-2026-12-22_165142.dump too (the copy of whatever tonight's prune removes).
  - The tool: #2275 restore-lost-reports.sh (train 14), read in full. check builds and drops a scratch DB and proves coverage per company, by group and rank band, writing nothing live. run is one transaction: INSERT … ON CONFLICT DO NOTHING, then an explicit CASE per row on etag and md5; any different or missing row rolls everything back. It needs CONFIRM=yes. The owner runs it only after #2206 is live in the jobs container (the jobs move, drainAt about 20:48Z), and not across 20:30Z. C2 recommends restore over a frozen rebuild for the 805, which I agreed. Open question to C2: did that prune also delete price or other rows, and do they come back by themselves?
  - Tonight's prune runs (jobs never stop) on cd3b24f code (keep 2,500, no no-copy guard). It cannot lose more of the 1,936, but the restore run must wait for the move.
- **Lender margins (IRFC and others):** C2's lender-by-kind rule (finance costs ≥ 10% of expenses) with the guard that restates a period only when stored op = revenue − (expenses − finance − depreciation) within 0.02. Latest quarter before → after: IRFC 99.4 → 24.2, IFCI 71.2 → 58.0, SBI Card 33.2 → 17.8, VIJIFIN 76.5 → 72.6; SBI Card FY25 is already after interest and left alone. A3-odd-2's #2276 now withholds IFCI and SBI Card like IRFC until that lands (train 15). A14's #2181 (e840bf9) stops drawing margin charts for the five non-bank lender reports (the live five-quarter chart drew 65–98%) until the restate is live; C2's restate is the signal to lift it.
- **Answer quality:** OWN-AI #2279: 83 of 1,081 no-key answers showed raw "&amp;" entities, fixed by unescaping in facts_of (answers render as text, so it is safe). B7 #2270 at 0b94d56 passed OWN-AI's 1,081-answer re-score: 0 real answers newly hidden, 17 wrongly hidden ones back, 4 known off-topic rows still shown (accepted). Both are in train 14. CI-speed #2255 (train 13) moves the claims_867 and figcheck timing tests to CPU time with the same limits.
- **Train 15 (after train 13 lands, ping the owners in the scratchpad's ping_after_13.txt to merge main once):** OWN-AI #2221 #2273 #2192; A3-odd #2078 #2086; data-even #2258; A3-odd-2 #2246 #2276; A13 #2082 (#2248 after #2073); A12b #2091; A3-even-2 #2149 #2158; CI-speed #2269; A14 #2181 #2280 (migration 332); #2268 after #2188.
- **Owner decisions open:** #2242 (skip three security scans on PRs that don't change their inputs; a security-check scope change, so the owner decides). An optional ingest command for the lenders is superseded by the restore.
- **Migrations:** 331 (#2239), 332 (#2280), 336 (#2264). Next free: 337.

## 22 Dec 2026, 16:50 UTC (22:20 IST): changes since 13:50

- **Merged: trains 6 and 7 (53 PRs today in trains 1-7).** Train 6 (15:55Z, #2210 lane 3): #2225 #2218 #2219 #2212 #2189 #2227 #2072 #2187 #2069 #2070. Train 7 (16:21Z, #2203 lane 2): #2165 #2176 #2193 #2079. Train 8 (#2224 lane 4: #2211 #2197 #2183 #2230 #2083 #2071 #2077) waits on its last check. Train 9 (#2190 lane 1, head a22167f, stacked on train 8): #2213 #2198 #2222 #2074 #2231 #2233 #2097 #2240 (#2235 and #2188 skipped for conflicts; their owners merge main after train 8). Train 10 plan: #2271, #2155, #2160, #2235, #2188, #2192, then the rest of knownqueue.
- **#2165 revert trap, the recipe that worked (train 7):** train 2's revert c28df36 is in the lineage, and `git revert c28df36` conflicts. Instead merge #2165 at its sha (it conflicts in platform-ci.yml only), then `git checkout <#2165 sha> -- .github/workflows/codeql.yml .github/workflows/platform-ci.yml .github/workflows/platform-frontend.yml .github/workflows/platform-security.yml finlit-platform/backend/tests/test_ci_draft_gate.py` and commit. Verify the diff against the #2165 sha is empty for those five files.
- **LESSON (my mistake, 14:10Z): never cancel a run of a deploy candidate.** auto-deploy deploys the newest commit whose EVERY push-event run finished success/skipped/neutral (CI_IGNORE=platform-image only), so codeql counts and cancelled counts as red. Clearing superseded queued main runs, I cancelled cd3b24f7's queued codeql; live then waited until a re-run finished (~15:45Z) and deployed at 16:41Z. trainmerge.sh now skips the runs of any commit whose Platform CI is running or green. Also: the deploy window is AUTO_DEPLOY_LOOKBACK 20 (up to _MAX 60 first-parent commits above the deployed one, 12 GitHub asks per check, oldest first, final reds kept). Trains add commits fast; a train's last commit is the one that turns green, so keep at least one green commit within 60 of live.
- **Live:** cd3b24f since 16:41Z (trains 1-3: #2167 #2147 #2164 #2168 #2163 #2130 #2106 #2161 #2173 #2175 #2177 #2170 #2179 #2121 #2055 #2084 #2062 #2059 #2103 #2101 #2068 #2120 #2139 #2095 #2154 #2146). Sessions were told to run their live proofs.
- **Jobs move bug (C2, #2271, urgent):** the jobs container stays on fdb1437 because deploy_gate counts jobs QUEUED to run alone as running (alone_names), and on this host one is almost always queued (market-mood every 30 min), so every move drains to its hard bound (295 min; ~17:39Z today). The fix names only jobs running alone; merges after #2213.
- **FinEdge after 26 Dec (RESULTS-READER, C2): docs/finlit-ai/FINEDGE-AFTER-26-DEC.md (#2253).** 18 FinEdge-only series; 7 breakers. Fixes open:
  - #2257, CRITICAL, on main by 24 Dec 12:00 IST: the safety net starts when FinEdge goes dark in any form (12 bad in a row over 2 min, then 3 probes); it clears by itself and shows in Console; a rebuild never overwrites a stored report with less.
  - #2260: ingest price never older than stored.
  - #2261: premium serves the last kept copy with its date; Redis cap 8 MB, worst case under 9 MB of 256 MB.
  - #2264: durable kept copy, migration 336, after #2261.
  - #2252: shareholding "provider figures as of 26 Dec 2026" when a quarter is due and missing.
  - #2262: Reg 33 results due-and-missing mark, after #2252.
  - #2254 (C2): calendars count "source ended" as a skip.
  - #2256 (C2): read-only core-capture count script.
  - #2259 (C2): split/bonus "not adjusted" note.
  - Deadlines: the shareholding source (exchange Reg 31 XBRL, after the #2174 probe) must be live by ~21 Jan 2027. The FinEdge refresh pass needs ~65 of the 98 h left at 2,576/h; it ran 6 h today, so #2155, #2160 and #2213 lead the trains.
- **Quality probes:**
  - B3 #2265: 705 wrong-subject questions over 9 sectors, 198 false matches to 0, plus NBFC filed D/E from the KPI registry.
  - OWN-AI #2268: a no-outside-key launch proof over every member path. It found the "1966 world cup" off-topic serve; B7's fix is #2270, which must grow to a ~200+200 probe with 0 off-topic shown before it merges.
  - CI-speed #2251, #2255, #2267, #2269: wall-clock tests moved to events or CPU time, no limit raised, 2 never-failing tests fixed. The template DB run had 4,110 passed and 0 failed at 4,112 of 6,428; the first 214 files are being redone on one pinned sha.
- **Migrations:** 336 RESULTS-READER (premium_kept). Next free: 337.
- **Workspace:** #924 created for data-even's 17 extra reports (ranks 246-263; rank 262 left blank for lack of stored data).
- **Owner, optional read-only checks:** the website may be killed by its 500 MiB limit (MEM: median 756 MB RAM+swap, restarts at 07:13, 10:01 and 11:30 UTC that match no deploy): `sudo dmesg -T | grep -iE 'killed process|oom' | tail -20` and `docker inspect finlit-app-1 --format '{{.State.OOMKilled}} {{.RestartCount}} {{.State.StartedAt}}'`. If live stalls again: `bash /opt/finlit/src/finlit-platform/deploy/aws/auto-deploy.sh status`.

## 22 Dec 2026, 13:50 UTC (19:20 IST): changes since 08:50

- **39 PRs merged through trains today**: train 1 (10) and train 2 (9) at 12:22-12:23, train 3 (5) at 12:36, train 4 (7) at 12:55, train 5 (8) at 13:47. Train 6 (PR #2210, 10 PRs) is in CI; train 7 is built when its PRs are green (#2165 draft gate, #2176 FinLit AI for paid members, #2211, #2197, #2213, #2198, #2222, #2183, #2231, #2233, #2185, #2230, #2235).
- **Four lanes, reused**: lane 1 TRAIN (claude/merge-train, PR #2190), lane 2 TRAIN2 (PR #2203), lane 3 TRAIN3 (claude/merge-train-3, PR #2210), lane 4 TRAIN4 (session_01BUFeL7wETmxQn13LuVk99E, claude/merge-train-4, PR #2224). A lane whose train merged takes the next train by `git merge --ff-only <newest train head>` (its old head is an ancestor), so no force push; the PR is retitled "TRAIN n (never merge)". Train PRs never merge.
- **Merge window with the other sessions** (agreed 10:47-11:49 UTC): the other coordinator (task #914) and the repository-analysis session merge only at UTC minutes 00-19 (IST :30-:49); trainmerge.sh waits during it. A note asking the same is on tasks #917, #919 and #920 (their session couldn't be messaged).
- **Stacked-train freshness** (trainfresh.py): main commits that are not an ancestor train's merges are judged exactly as pr_freshness.py judges a PR (the owner's rule, #2052): fresh if at most 3, or none touches backend/.github/deploy. Before, any such commit made the train stale, which is stricter than the owner's rule.
- **TRAP, keep in mind**: train 2 took #2165 out with a revert commit (c28df36). Every train since descends from it, so #2165's old head counts as merged there and its changes stay reverted. The train that carries #2165 must first `git revert --no-edit c28df36`, then merge #2165 (7525fd9), and check that backend/tests/test_ci_draft_gate.py and the draft guard on every workflow job are present. Main is unaffected (each PR squash-merges with its own head). Found by CI-speed.
- **Pre-merging a conflicting PR into another** (to get it into a train early) leaves it "dirty" against main once the first PR squash-merges; the owner then merges main in once more. Happened to #2211, #2197, #2213, #2198, #2074, #2222.
- **Stacked PRs with a non-main base** (AI-CONTENT's #2194 → #2202 → #2215 → #2223 on #2188) can't ride a train; after each lands, AI-CONTENT retargets the next to main and merges main in.
- **CI waste**: trainmerge.sh now cancels the queued codeql and platform-image runs of a train's intermediate merges (the owner's standing rule; Platform CI's concurrency already cancels its own). The Actions queue was 96 runs at 13:20; the live site lags main by about two hours for that reason.
- **Jobs**: the 10-minute settle before every run-alone turn idled the box for hours (C2: #2213 starts after 60 s of nothing running). company-mix has never run (about 5 h behind three different heavy jobs) and kpi-registry not since 10:01: C2 is to cover a bounded turn for never-run light jobs in #2213 before train 7.
- **Statements**: 348 stored / 135 null of the 483 cited companies at 13:18 (331/152 at 07:22), none dropped since 07:22; #2171 and #2206 merged in train 4.
- **Owner, optional, nothing blocks**: #839 promise tracker look (TCS or INFY, signed in); open TITAGARH, JWL, ORIRAIL, CARERATING, ICRA, MEDPLUS, VIJAYPD and KMEW pages signed in (A3-even-2's guard refused live-side-effect calls); #2046's server-side proof (ci_reds file); the merge-queue setting question.

## 22 Dec 2026, 08:50 UTC (14:20 IST): changes since 06:20
- **Three merge-train lanes.** Lane 1 TRAIN (session_01BUFeL8zQjheXTppBz7HTbj, branch `claude/merge-train`, PR #2190). Lane 2 TRAIN2
  (session_01BUFeL8r3hXqrqbgCpoDiB8, its own branch, PR #2203). Lane 3 TRAIN3 (session_01BUFeL5qvvonaXiQZokvE17, branch
  `claude/merge-train-3`, PR #2210). Each train PR is "never merge" (held in pending_holds). A lane session pushes only to its own branch;
  it can't open a second train, so a new lane means a new session. Trains stack: train 2 is built on train 1's head and train 3 on train 2's,
  so all three run CI at once. Train records live in the scratchpad `trains/<n>.{txt,in,pr,head,parent,merged,done}`:
  - `trainbuild.sh <n> [max] [base]`: picks queued PRs that pass everything but freshness, skipping held PRs (a hold counts as met when its
    PR rides this train or an open one) and PRs already on an open train.
  - `trainwatch2.sh` (background): every 3 minutes, `trainmerge.sh <n>` for each open train, oldest first.
  - `trainmerge.sh`: an unstacked train needs `VERIFYONLY=1 mergeknown.sh <trainPR>` (green and fresh). A stacked one needs its parent
    `.done` and merged whole, its checks green, and `trainfresh.py` (main since its run's base holds only ancestor trains' merges, from the
    `.allowed` file built from every ancestor's `.merged`). Then it squash-merges each PR with its exact head, back to back, stopping on any
    head move or anyone else's commit.
  - `mergeknown.sh`: a queued "backend" summary job is ignored when all 4 shards succeeded (#2196 removes that job), and `pr_freshness.py`
    accepts a started-but-unfinished run.
  - Single update-branch refreshes are switched off: stale PRs go by train.
- **Trains going stale.** Other chats merge to main in bursts (7 commits in 30 minutes at 08:05), with a runner queue of about 2 h (92 queued runs).
  The fix within the owner's freshness rule: refresh each train by a plain merge of main (lane 1), then of the parent train's new head (lanes 2
  and 3), and record the new `.head`s. The rule is unchanged. CI-speed measured 9 h (18,289 runner-min): 29% went to PR runs later cancelled,
  mostly superseded by another push to the same PR (a full Platform CI run is 139 runner-min). Every session has push discipline (push only
  when local suites are green, one push per fix set; don't merge main into a green PR unless asked). After #2165 (draft gate) merges:
  broadcast "open new PRs as draft, mark ready once". Early main-red alarm #2216. GitHub's merge queue may need an org-owned repository
  (the owner checks Settings > Rules); CI-speed's `claude/ci-merge-group-ready` is prepared, not opened.
- **Trains now.** Train 1 (#2190, refreshed head cf141fde on main 3ba92e40): #2095 #2139 #2120 #2068 #2101 #2103 #2059 #2062 #2084 #2055.
  Train 2 (#2203, head 16fd01e7): #2165 #2121 #2179 #2170 #2177 #2175 #2173 #2161 #2106 #2130. Train 3 (#2210, head fa59cd80): #2163 #2168
  #2164 #2147 #2167. These conflict with train 1/2 content, so their owners merge main in after trains 1 and 2 land: #2176 (launch, PLAN.md),
  #2183 (with #2084 in deep_report_facts.py; A3-auto has it resolved locally), #2155, #2160, #2162.
- **Vanished stored statements (data-even 07:19).** 152 of 483 companies cited by A3 even batches 6-9 read null (80 are ₹1,000 Cr+). Cause: the
  21 Dec 21:10 UTC prune ran pre-#2024 code (jobs had not moved yet) and kept only the top 500. Fixed in jobs since 03:04. #2206: prune keeps a
  company unless the capture holds its annual P&L, and names each drop with its reason; a capture-only rebuild test found one gap
  (per-company announcements) and closed it, so a company can be rebuilt with no FinEdge call after 26 Dec. #2171: ingest-day 40 min, cited
  companies (2,814, from every live deep report's links) built first; DEEPA/ARCOTECH linked in data-even batch 10. #789 reopened. C2's
  read-only SQL (pruned vs never stored) waits for the owner.
- **Jobs.** The nightly ingest skipped 21 Dec night by the 20-hour rule (the day run was late); #2171's ingest-day covers it. market-mood
  (465 MB p95) holds the run-alone turn behind technicals; it can and does run. #2213 (on #2197): backfill (a light job starts beside only if
  it fits now and ends first), aloneTurn on /api/jobs/status, a "not in the jobs code yet" reason. #2211: sentiment one text at a time (batch
  scores depended on batch-mates, about 3% band noise; peak 492 → 174 MB). Re-score with a one-line version bump once #2211 and #2205 are
  live, run on Actions. Jobs container moved to cb14069 at about 08:45.
- **New PRs:** #2204 (TCS/LRS sense), #2205 (news-sentiment to Actions), #2206, #2207 (money sums, after #2201), #2211, #2212 (B7 cards:
  flows, index high, trend, breadth, glossary), #2213, #2214 (B3 COM profile/mix + M6 table; partial cards 3 → 0), #2215 (stablecoins, after
  #2202), #2216, #2217 (free Learn embeddings to Actions, after #2205). The session list gained TRAIN3, OWN-AI (session_01BUFeL5UFwKfqSMzxsecdfb)
  and RESULTS-READER (session_01BUFeL9LSFhy1Xu3hoPwbN2, #923).

## 22 Dec 2026, 06:20 UTC (11:50 IST): changes since 03:40
- **Merge train (new, the fix for the freshness deadlock):** the freshness rule (#2052, `pr_freshness.py`) re-tests a PR whose green run is older than
  main's risky changes; main moves hourly and the job queue is about 2 h long, so PRs refreshed one by one never caught up. Session **TRAIN**
  (session_01BUFeL8zQjheXTppBz7HTbj) owns branch `claude/merge-train` and PR **#2190 "[merge train: CI only, never merge]"** (held in
  pending_holds as NEVER-MERGE-TRAIN). The coordinator picks up to 10 queued PRs that pass every merge check except freshness
  (`CHECKONLY=1 mergeknown.sh`, via `trainbuild.sh <n>`), sends TRAIN "TRAIN <n>: base <sha>; <pr>:<sha> ...", TRAIN merges them onto main in
  order (skipping conflicts) and pushes. When #2190's run is green and fresh (`VERIFYONLY=1 mergeknown.sh 2190`), `trainmerge.sh <n>` squash-merges
  each PR with its exact head sha, back to back, stopping if any head moved or anyone else's commit lands on main in between (then rebuild).
  `trainwatch.sh` runs this every 3 minutes. Train 1 (head dfbbb903): #2095 #2139 #2120 #2068 #2101 #2103 #2059 #2062 #2084 #2055.
- **Slot fix:** `updating.txt` slots were never freed after an update finished green-but-stale again; mergeknown now frees a slot whenever it reaches
  that PR with no pending checks. The PAUSE-after-merge step is dropped (auto-deploy deploys the newest green commit regardless).
- **Launch block (queue front):** #2176 (FinLit AI for paid members, no key), #2121 (500/1000 quotas), #2163 (owner-approved Legal wording,
  ai_outside off, migration 334), #2179 (lender basis at read time), #2183 (fact-builder lender flag), #2191 (C2 data correctness; #2141 then
  #2150 hold on it), #2175, #2173.
- **New PRs:** #2181 A14 five charts; #2182 C2 batch lender flag (after #2179); #2183 A3-auto lender flag; #2185 OWN-AI FAQ question matching
  (section leads stripped); #2186 MEM results-quarters LRU (6 kept, 2 pinned); #2187 MEM cache byte caps (deals 16, table 16, traits 8 MB);
  #2188 AI-CONTENT rates and bonds concepts; #2189 B7 central-bank names skip the Banks industry; #2191 C2 data correctness. Migration 335 =
  #2178 learn_source_marks; next free 336.
- **AI quality (honest):** strict grader 12 pass / 20 partial / 82 fail / 16 gap of 130 (local). OWN-AI's serve-time on-topic guard (branch
  claude/own-ai-ontopic-guard, on B7's claude/h2h-grader-strict) hides 1 real answer per 20 switched in the worse sample; B7's fixes (Source lines,
  regulator as soft subject, MFD-03 must-pass) are in. After the guard about 74% of no-key bank questions end in honest gaps: the headline for
  the owner; OWN-AI is sending the top gap subjects for AI-CONTENT and the card sessions.
- **Lender margins:** A3-odd-2's rewrite of 7 Learn reports is drafted on #2183 (flipped sentences rewritten, summed totals removed); it rebuilds
  the fact files and runs the exact-match test once #2179 is live. A true after-interest margin above 50% is real (Aptus, Authum, IFCI, Tourism
  Finance); under Rs 1 Cr quarterly revenue shows n.m.
- **Memory:** web RSS step at market open was a one-time library import (#2095 removes it); results._entries was the only unbounded cache (#2186).
- **B3:** #2163 pushed (9cacd84); faq_match off-subject fix (4 of 6 wrong) in progress, sharing one page-pointing helper with OWN-AI.

## 22 Dec 2026, 03:40 UTC (09:10 IST): changes since 01:45
- **FinEdge freeze (the key finding):** the owner's read-only Console compares (TIMKEN, NATIONALUM, 512065, 504346, MMTC, then RELIANCE) show every platform financial dataset is `X-FDP-Source: finedge-copy` (statements including Sep 2026, segments, ratios, basic, price ratios, shareholding, dividends, corporate actions, profile, peers); only `quote` is the platform's own. From 27 Dec those figures freeze. Nothing breaks on 25-27 Dec (figures stay dated), but the Oct-Dec 2026 results (from about 10 Jan) need FinLit's own reader. Posted on #899 and #923.
- **New session RESULTS-READER (session_01BUFeL9LSFhy1Xu3hoPwbN2, task #923):** rule-based quarterly results reader over the filing text already in document_pages (no new fetch path; the Worker relay route is the documented one). Every figure is tied to the filing's totals or dropped and counted; a row whose label the PDF lost is kept only when the layout fixes its identity ("label inferred", counted). #2156 (reader v1, pure code) is queued. Proof on 20 IR filings from 17 NIFTY 50 companies: 152 of 159 lines match; the 7 differences are 5 EPS (store divides by gross shares incl. treasury; filing right), 1 restated, 1 derived. Dates: proof 24 Dec, store path on migration 333 26-29 Dec, job 30 Dec-2 Jan, live 5 Jan 2027. Its read-only server proof command (after #2156 is live): `bash /opt/finlit/src/finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -m finlit.worker results-reader-check`. **A13** builds lenders and insurers on the same contract (branch claude/923-pl-lenders, merges after #2156).
- **Filing list dependency:** feed_items (results filings) come from FinEdge /corp-announcements routed as the platform's announcements dataset; after 26 Dec the reader and the as-of note need it to answer `platform`. C2's per-dataset source probe (shadow-priority PR) settles it on its first night.
- **Copy rule rebuilt (C2, data-correctness PR):** 504346 was a false positive (two-decimal crore rounding). Build time: full-rupee test (at least 4 equal non-zero lines and at least 80%, plus a run rule); read time: two-decimal backstop (at least 6 lines and 80%, plus the run rule). TIMKEN x3, NATIONALUM FY20 bs, 512065 Jun 2026, MMTC Jun 2025 stay blank (confirmed copies).
- **FinEdge capture:** 169,296 pending, no calls since 21 Dec 00:41Z. Queue front: #2161 (company-docs 300 to 200 MB, own-writer 300 to 120 MB, so company-docs rebuilds before its 22 Dec 16:21Z SLA), #2106, #2129, #2130, #2155 (late market-facing job before due_by; pinned list of 11, world jobs out), #2160 (capture first 15:45-09:00 IST daily to 26 Dec 23:59 IST; yields to members' daily-data jobs, data-shadow and company-docs past their promise; NIFTY 500 plus user_companies first; progress line on /api/jobs/finedge-capture). About 77 capture hours against about 59 needed; C2 sends a forecast every morning; on 24 Dec, if short, add day slots on 25/26 Dec.
- **As-of note (C2, after launch, before 10 Jan):** "results filed, figures coming" wherever feed_items has a newer result than the stored statements; no figure labelled latest once a newer quarter is filed; quarter inferred only inside SEBI's 45/60-day window.
- **P/E basis:** P/E = market cap / last four quarters' attributable profit on gross listed shares (incl. company trusts), so it's overstated where treasury shares exist (M&M about 11%). Before the freeze: the basis stated on the page (C2). After the reader stores filed EPS: P/E from filed basic EPS.
- **OWN-AI:** #2142 corrected (the drill read Learn as a visitor); PR3 relevance gate serves (weak lists 330 to 71; 201 honest "what FinLit has" naming the question; recall checked on 20 hand-read samples); PR2 quoted answers in shadow until a 60-answer hand-read is at least 95% on-subject. F4 measured: in-process query vectors give no gain for +140 MB per worker, so OWN_QUERY_VECTORS stays off and the models service is not switched on for vectors; the re-ranker is measured next. have_text no longer promises a written answer when no engine has a key.
- **Owner approved (03:25-03:30Z) the Legal wording in #2163 (B3), refined:** no AI provider or model named anywhere and no mention of outside services; only "answers are built from FinLit's own data, filings and reports, with sources" and "handled on FinLit's own server". Plus ai_outside default OFF (migration 334). #2163 enters the queue once B3 pushes both.
- **Layer 4 (A14):** 0 of 2,706 figure sections carry a filing link. Approved design: serve-time source marks (registry cells to document and page; statement figures to the company's own results filing for that exact period, labelled "check in the company's results"), fail-open, about 61-65% coverage; risky merge, so by 24 Dec 18:00 IST with 20 hand-checked marks, or after launch.
- **Merged since 01:45:** #2112 (Pillow scoped ignore, main green on pip-audit), #2108, #2110, #2114. **CI backlog:** about 136-161 queued runs (many from another team's PRs); main's deploy run (cb14069f) is waiting for runners, so live is still 04d6cb3. Superseded main runs and queued runs on held, later and superseded PRs were cancelled; CI-speed is designing main-first CI and path-filtered security scans.
- **Migrations:** 333 RESULTS-READER, 334 B3 (ai_outside default off). Next free: 335.
- **Closed hosts added:** commerce.gov.in, ionexchangeglobal.com, www.infosys.com, www.tcs.com, www.nestle.in, cdn.shriramfinance.in, media.britannia.co.in, ntpc.co.in.
- **New PRs:** #2149 and #2158 (A3-even-2 A3-extra, after #2063), #2150 (A3-odd-2 fault fixes, after #2141), #2153 (isin test isolation), #2155, #2156, #2160, #2161, #2163 (owner text).
- The merge queue hit its 2-hour limit at 03:23Z and was restarted; the deploy watcher was restarted at 03:20Z.

## 22 Dec 2026, 01:45 UTC (07:15 IST): changes since 00:30
- **Owner decision (01:40Z): FinLit AI gives Gold 500 and Platinum 1000 questions a month (from 100 and 300; Combined stays 60), answered by our own AI only, with no outside API key.** Any path that still needs a key is a launch gap. #2121 (plans, B3) is out of the queue until it carries 500/1000, plus a test that the pages and the enforced quota agree and that retried or failed answers aren't double-counted. New session **OWN-AI** (`session_01BUFeL5UFwKfqSMzxsecdfb`) runs the no-model drill (`ai_outside` off) over the whole question bank, writes `NO-KEY-READINESS.md` (dead ends, capacity for these quotas on 2 GB, the quality bar for each local path) and fixes the gaps test-first, in coordination with B7 (ask engine) and B3 (cards, plans). The server upgrade is expected in about 2 weeks; nothing waits for it.
- **Main red #2: Pillow pip-audit** (GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940; every Pillow version, no fixed release). Pillow reaches backend and site-api only through reportlab and pdfplumber; no FinLit code imports PIL or names ImageMath. The owner approved a scoped, dated ignore: #2112 (CI-speed) uses `.github/scripts/audit_ignores.py`, one advisory, both requirements files, until 29 Dec, with a guard test that fails if any FinLit code imports PIL; every other advisory stays strict. The queue accepts that one red on stale PRs only once #2112 is merged, only before 30 Dec, only if the PR touches no requirements or audit files, and only if the log names no other advisory. #2112 is first in the queue.
- **#910 cause (data-even):** the jobs container on an older release rewrote the Learn docs hourly from its own files (`loader.sync` guarded only by the team-pack number), so batches 8 and 9 flip back to the old text whenever jobs lag web. Fix #2120 [urgent]: an older release never overwrites docs a newer one wrote (an explicit override for rollbacks; skip logged). It self-heals at the 02:35Z jobs drain until #2120 is live.
- **price-sections is about 65 h late** (last success 19 Dec 08:43Z, waiting for memory while finedge-capture holds it with 0 calls), so price charts and technicals are on 18 Dec closes and listing (#908) waits behind it. C2 is checking that #2038 gives it the run-alone turn after the jobs move, and is adding a rule that a capture pass with 0 calls for 10 minutes yields to a job past its SLA.
- **Data rules decided (C2):** near-copy statements with a ₹1 Cr line floor (3 real hits: WELENT FY23, PATELENG FY19, Ekansh FY25); TTM D/E kept with a note naming both periods where it differs from the latest FY (TEGA, VEDL), not replaced; underwriting insurers' D/E blank (MEDIASSIST excluded); negative-equity D/E blank everywhere; days over 3,650 blank; whole-year unit faults (300x above, anchored on the latest year) withheld; one missing year is a gap shown blank, and only two or more missing years break a run (NMDC, fixing #1841's rule). #2084 also withholds days on revenue under ₹1 Cr (1,415 figures) or a balance over ten years of revenue (95).
- **Other:** #817 done (rank 65 redirect is spec 13.1; A3-odd retires the never-served file after #2063); #2063 moved up the queue (it unblocks data-even's batches 10-12); the A3-odd depth pass is complete (67 reports, audit PASS; PRs after #2084's real refresh); refills (A3-odd-2's no-results list, ICICIPRULI) go into C2's #2090 gap set. New PRs: #2113 (B3 shareholding card), #2114 (A3-auto Brickwork rule), #2120 (data-even sync order), #2121 (B3 plans, held), #2122 (B7 figure-answer speed row). B7's #623 fix runs the 5 core search modes for all 60 questions first.
- The container restarted at 01:22Z; the merge queue and deploy watcher were restarted from the same scratchpad files.

## 22 Dec 2026, 00:30 UTC (06:00 IST): changes since 23:00

- **Main went red from a stale merge.** #1888 merged at 22:33Z against an older main; its moved Learn test landed on Forest Materials, which #2049 had already made a deep report. test_learn_640 ai_read and test_learn_640_rework test_2 fail on main d7dbecbed. The fix is the CI session's #2099 (the tests pick their doc by rule, every assert kept); it is first in the queue and a watcher merges it the moment it is green.
- **The queue now checks freshness before every merge** (`.github/scripts/pr_freshness.py`, #2052): a stale PR gets Update branch (5 at a time) instead of a merge. PRs red or cancelled only from the #1888 break wait for #2099, then get Update branch. Every session was told to merge its remote branch before pushing.
- **32 PR runs cancelled at 00:05Z** (all created after 22:34Z, all testing against the red main) to free runners for main's deploy and #2099. Sessions must not restart CI by hand; the queue re-tests them.
- **Live moved 4893c52 -> 04d6cb3 at 00:14Z** (#2038, #2005, #1996, #2041, #2049, #2042, #2045, #2051, #2050, #2052, #2057). The jobs container moves at the capture pass's end, by the 02:35Z drain at the latest. Live checks: B7 smoke 8/9 (ICICIPRULI has no stored financials, on C2's refill list); A12b saw the deep reports render and #1996's blanks with reasons.
- **FinEdge capture has made 0 calls since 21 Dec** (C2, /api/jobs/finedge-capture). Cause, measured on the server by the owner: `ingest:reader:waiting` was set in 6 of 6 samples (TTL 92-119), renewed every 30 s, because the on-demand lane always has a build; the drain log shows 151 claims since 22:35Z, mostly obscure BSE codes and an alphabetical run at 05:50 IST (a crawler pattern). `site_first` holds capture with no cap while the flag is up. Decision: C2 builds [urgent] a Redis sorted set `finedge:live` around every live FinEdge call; capture sends one request only when no live call is in flight (keeps the owner's 1 Dec rule literally; Redis down = capture holds as today). Second PR: known crawler requests go to the low pre-warm queue and never raise the reader flag (crawlers still get the page). 169,296 requests are pending; FinEdge ends 26 Dec 18:29 UTC.
- **#2084 guards** (A3-auto, head 64812361): capex withheld above revenue or above 5x net investing outflow and 25% of revenue (UltraTech FY22 pinned as kept), 0.0 capex beside an outflow of Rs 100 Cr or more is not stated, changed year ends flagged and their ratios withheld, net debt labelled cash only, missing borrowings not stated. Found by A3-odd's dry run (Hero, Mphasis, OIL, Siemens).
- **#2088 held**: it and #2062 both define `PROFIT` in figcheck.py. B7 renamed theirs PROFIT_EPS (d1a779c) and adds a pin test after #2062; noBasis is counted on the model's text first, then the inline label, then basis_line only if needed. D16's 5(c) stacks on it.
- **gov-schemes never ran** (0 rows): C2's #2104 seeds the 32 schemes at each release, with outlay and period "not stated". PIB is refused, so outlays need another official source (after launch).
- **New PRs**: #2102 order wins (after #2085), #2103 [urgent] Sector Pulse header ("Not yet updated for ..."), #2104. A3-auto's facts-macro branch (macro, schemes, tax rate) follows #2084. A12b has all 42 even std2 upgrades; A3-even-2 has 14 of 18 ranks 228-245 passing (4 stay unlisted); B3's holding card and B7's three branches open after #2099.
- **Memory**: forecast-calibrate (440 MB) holds the run-alone claim; gov-schemes, doc-history, sectors, world-cluster and own-writer wait behind it until #2038 reaches the jobs container.

## 21 Dec 2026, 23:00 UTC (04:30 IST 22 Dec): changes since 21:50

**The owner's new standing rules (22:30-22:45Z).** (1) Full speed, no waiting for fixed timings (the CLAUDE.md quiet-gap timing gives way; measure, one reversible step, no long job running, undo ready all stay). (2) **No compromise in quality.** No audit minimum, test or standard is lowered to get work out. (3) **5,000 words is a floor, never a target or cap**; reports go as deep as sourced facts allow and nothing is missed (target 40+ of 42 aspects). So #2075 (lower MIN_WORDS for thin A3-extras) is pulled from the queue and stays open, unmerged; a report that can't reach the full standard from real sources stays unlisted, no padding (274 Leisure Products, 281 Cycles, 282 Food Storage held, sourced material kept). All 14 sessions told.

**Owner DB step done (MEM's plan).** PG_SHARED_BUFFERS=128MB appended to /opt/finlit/.env.aws (backup .env.aws.bak-shared-buffers, sha256 identical), CHECKPOINT, db recreated alone at 22:41:18Z (before calendars started 22:41:26Z; no overlap). SHOW shared_buffers 128MB, health 200. First after-reading (MEM: PASSED): Shmem 258,480 to 146,388 kB, db 343.6 to 206.4 MiB; MemAvailable 298 to 472 MB and swap 1400 to 1090 MB are mixed with a website restart at 22:36:08Z. MALLOC_ARENA_MAX=2 and MALLOC_MMAP_THRESHOLD_=131072 live in both uvicorn processes (#2028). Second reading due about 23:20Z with app memory and app cgroup swap (scratchpad step8b.txt), to see whether the website regrows to about 800 MB. Lesson: re-read /api/jobs/status in the minute before any restart the owner runs. The next deploy would also recreate db by itself while the PG line is present.

**Merges.** #2057 (parse5 override to 8.1.1, jsdom stays 26.1.0) went green 22:31Z and merged; then #2054 #2018 #2020 #1888 #2053 (22:32-22:33Z). Queue paused until live moves off 4893c52. mergeknown.sh accepts the parse5 audit red only after #2057 and only on PRs touching no package files.

**Deploy is stuck on runners, not on code.** At 23:00Z, 67 runs queued and 11 in progress; main d7dbecbed's Platform CI and Security pending since 22:33Z. The CI session (session_01BUFeL6V5ps4N53FTCpNVi9) is cancelling superseded runs and designing main-first priority (no test skipped). #2061 (8 shards) measured slowest shard 22.2 min vs 35-42.

**Jobs.** The supervisor moved at 22:35:11Z to 4893c52 (has #2015, #2048, #2024; not #2038, #2005). results ran 22:36 (16 h late), world-screen, calendars 22:41:26-22:41:57 OK. The others follow one at a time.

**Depth route (the owner's rule).** #2084 (A3-auto): fact files carry 5 years of balance sheet and cash flow plus capex/revenue, cash conversion, net debt and receivable/inventory days, with `--refresh statements`; KPI registry rows (document/page/date) already pass the audit. #2082 (A13): industry insider/SAST trades, `--refresh insider`. Writers refresh after both merge. A13 then takes ESG/BRSR; A3-auto builds code-filled working-capital and capex tables. A3-auto's coverage measure (#2076): 74.8% of the standard's questions answered over 205 reports, every gap a missing fact.

**Report writing.** A3-even-2 228-245 (228/230/238 pass, about 10k words, 38-41 aspects), data-even 246-263, A3-odd-2 264-273 (264-269 at 7,985-10,340 words), A12b 274-282 then even-ranked standard-2 upgrades (42 reports, batch 1 ranks 100-70, claimed in PR body). A3-odd: #2034, then #2078 (gap notes), #2086 (standard 2, ranks 3-25), batches B-E, depth pass after #2084. The weekly-limit stop at 22:25Z cleared with the reset.

**Data.** C2 builds a nightly-ingest gap set (Learn full-report groups, then A3-extra groups; LEARN_GAP_LIMIT=300) to use the nights before FinEdge ends 26 Dec, then a data-correctness PR (IMPAL Apr-Jun 2026, Kaya FY25 discontinued operations, Lloyds Luxuries ROE, Jeena Sikho unclassified). A14 #2080 doc-history keeps registry companies outside the top 500.

**FinLit AI fixes for the owner's 22 Dec check.** D16 #2062 (HDFC scale and basis), #2064, #2065, #2074; next (c) TCS "unchanged", (d2) UltraTech parts vs total, (f2) watchlist page bare code. B3 #2069/#2070 graders, #2071 docs, #2081 Iris page subject, then an own-data-not-used grader. B7 #2083 (memory drain hang), then the basis-check PR. The owner's recheck prompt is ready (scratchpad owner_recheck_final.txt), to send after the deploy that holds #2062.

**Closed hosts (sessions only; one refusal closes for all):** acuite.in, India Ratings, pib.gov.in, crisil.com/crisilratings.com, meity.gov.in, bseindia.com, powermin.gov.in, www.hul.co.in, www.frontlinecorp.com, ppac.gov.in, cbic-gst.gov.in, acma.in, education.gov.in, mohua.gov.in, msde.gov.in; cbic.gov.in unused (TLS).

**Queue order (scratchpad knownqueue.txt):** 2059 2062 2084 2034 2055 2046 2061 2060 2063 2064 2065 2066 2067 2068 2069 2070 2071 2072 2073 2074 2076 2077 2078 2079 2080 2081 2082 2083 2086. Holds: 2063 after 2059, 2072 after 2068, 2078 after 2034, 2086 after 2078.

## 21 Dec 2026, 21:50 UTC (03:20 IST 22 Dec): changes since 20:10

- **Deploys:** live went to 72e402b at 20:24 UTC, then to 4893c52 at 21:18 UTC.
- **Merged 20:25-20:27 UTC:** #2024 #2015 #2048 #2032 #1988 #2027 #2028 #1885 #2037 #2040 #2039 #2044 #2047.
- **Merged 21:19-21:20 UTC:** #2038 #2005 #2050 #2051 #1996 #2041 #2042 #2045 #2049 #2052 (main ab5a45e52; deploys once main is green).
- **Main is red only on the npm audit:** a new advisory, GHSA-wp8c-jm64-5g84 (parse5, high), was published about 21:23 UTC. The CI session is making an `overrides` PR (parse5 8.1.1 under jsdom 26), with the audit level unchanged. Merge it first. PRs whose CI ran after 21:23 UTC need main merged in after that fix: a re-run reuses the old lockfile.
- **The merge queue now pauses itself:** `postmerge3.sh` reads `knownqueue.txt`. After a round that merged anything, it writes live's version to `pause_from.txt` and sets `PAUSE`. `deploywatch.sh` lifts `PAUSE` when live moves, and exits with code 3 if main's HEAD finishes red while paused (that is how the parse5 red was caught). Restart `deploywatch.sh` after the parse5 fix merges.
- **Owner's signed-in browser check** (22 Dec 03:03-03:15 IST, live 4893c52): 13 of 14 PASS.
  - FAIL check 5: the HDFC Bank profit answer names no basis and shows a 10x clash (19.5 billion vs 195.1 billion). D16 has it as top priority.
  - Also routed: "Since you last asked" appears for a different question and repeats; the watchlist answer repeats "date not given"; the portfolio-risk answer has no Sources line and gives "Stance: Mixed" without a measurement (all D16). A grader should catch "unchanged" with different numbers, and the UltraTech capacity figures need reconciling (both B3).
  - The filing viewer marks the whole page on table pages (`FilingPage.tsx markSentences`); B7 is fixing it.
  - B3 writes its #762 and #868 done notes from the readings: Console 124 of 460 unsourced; 0.34 s and 0.33 s instant cards; textile first words in 13.4 s.
- **The FinLit MCP connector refuses non-admin clients by design** (#1976, owner's 21 Dec instruction). It went live at 20:24 UTC, so sessions get 403 from it. The listings in `deploy/mcp-registry` and `deploy/openai-plugin` still point outside users at it until the subscription decision.
- **New PRs:** #2051 (LoopWatch fix, merged), #2052 (pr_freshness.py, merged), #2053 (A13 #889 part 1, migration 330), #2054 (A3-auto: the runner keeps single-company calls off).
- **#2046:** the CI session refreshes it at 14:30 UTC on 22 Dec. Merge it by hand at 16:00 UTC (the quiet gap).
- **The kpi-registry rerun is not sent to the owner:** the scheduler starts it within the hour now that #1988 is live. A13 reads /api/kpi-registry/readers at 06:00 IST.
- **Done:** all 28 of A3-even-2's ranks and all 20 of data-even's are on main. Data-even's next run is 03:30 UTC on 22 Dec (refill check, storedCoverage).

## 21 Dec 2026, 20:10 UTC (01:40 IST 22 Dec): changes since 18:50

- **#2043 merged at 19:36 UTC** (main 72e402bc0). It fixes main's red queue test. Main's CI was 9 of 13 green at 20:03; the four backend shards were still running.
- **Why live is still 905bcbe:** `deploy/aws/auto-deploy.sh` asks CI about at most 12 commits per check: the newest first, then the rest oldest first, re-asking known reds every time. 49 commits sit above live and about 24 of them are old reds, so green 6c8f966 is never reached. In practice the server deploys only when main's HEAD itself is green.
  - The permanent fix is #2046. It's a server-setup change, so it merges by hand (`mergeone.sh`) only in the 22 Dec quiet gap, 21:30-23:00 IST. A reminder fires at 16:05 UTC 22 Dec.
- **Merges are paused until live moves.** While the file `PAUSE` exists in the scratchpad, `mergeone.sh` and `mergeknown.sh` refuse to merge (exit 2). A watcher removes it once live's version changes from 905bcbe. A merge before then would put a not-yet-green commit at HEAD and push the deploy back again.
- **One merge queue now:** `postmerge2.sh` reads `knownqueue.txt` each round and waits quietly while paused. `postmerge.sh` is retired. Order: #2024 #2015 #2038 #2005 #2048 (all [jobs-urgent]), #2032, #2050, then #2018 #1988 #2020 #2027 #2028 #2034 #1885 #1888 #1996 #2037 #2040 #2041 #2042 #2039 #2044 #2045 #2047 #2049.
- **New PRs:**
  - #2046: the deploy gate (quiet gap only; deliberately not in `approved.txt`).
  - #2047: A3-even-2's judgement-line fixes.
  - #2048: retires the pib-rss source. PIB refuses the reads with 403; the other 22 world-wire sources are unchanged.
  - #2049: data-even batch 9, so all 20 of its ranks are written.
  - #2050: the lab_timemachine intermittent test (a minute-window rate limiter).
  - #2045: B7's launch smoke set, 27/27. Its own failure was fixed in 78a48b2: the topic check now applies only when FinLit holds at least one named company.
  - #2042: B7's filing links at the page. Its failed jobs were re-run. test_looplag631 is intermittent, and the CI session is fixing it at the cause.
- **Closed hosts (send no requests, use no workarounds):** acuite.in, India Ratings, pib.gov.in, crisil.com and crisilratings.com (406 at 18:17 UTC), and meity.gov.in (403 at 18:54 UTC). **One refusal by any writer or session closes a host for everyone** until the coordinator clears it. CRISIL figures read before the refusal stay.
- **Main-fixed tests that `mergeknown.sh` accepts:** test_ci_shards, a3auto_862_kpis, a3auto_862_server (since #2043), and the kpi_chart_890 bank test, but only for PRs that touch no chart, KPI or report code.
- **After live moves:** check `/api/health`, post on #796, and send the owner the one browser prompt (see the 18:50 section).

## 21 Dec 2026, 18:50 UTC (00:20 IST): changes since 15:55

- **Main's red test is fixed.** The owner merged #2036, the stale timings entry, at about 17:58 UTC.
- **Merges, 18:02-18:13 UTC: 24 PRs**, #2012 #2023 #2007 #2008 #2009 #2010 #2011 #2013 #2021 #2022 #2025 #2029 #2030 #2033 #1980 #1992 #2001 #2000 #1810 #2017 #2019 #2003 #2035, then #2016. #2016 merged on its prior all-green head: it's tests and CI only, and it carries the chart-test ordering fix.
- **Deploy candidate 6c8f966** (#2014 #1982 #2036). Its shards are green; its "backend" summary job waits for a free runner.
  - The scratchpad `prune_main_runs.sh [keep-sha]` cancels unfinished main runs except the kept sha and the newest two.
- **Main is red after the burst** on test_a3auto_862_server: rank 197's report landed. #2043 [urgent] fixes it and is first in the queue.
- **Merge tools (scratchpad):**
  - `postmerge.sh` works a fixed list.
  - `postmerge2.sh` re-reads `knownqueue.txt` each round, so add PRs there.
  - Both use `mergeknown.sh`, which accepts only main-fixed reds:
    - `test_ci_shards` and `a3auto_862_kpis`, always;
    - `a3auto_862_server`, once #2043 merges;
    - the `kpi_chart_890` bank test, once main's own shards pass, and only for PRs that touch no chart, KPI or report code.
  - Re-running failed jobs reuses the old merge commit. A PR built before a main fix needs main merged in instead.
- **Waiting:**
  - [jobs-urgent]: #2024 (failed the 890 test; re-run started), then #2015, #2038 (starved jobs take the run-alone turn after an hour) and #2005.
  - #2032: the CI guard, with a 90-minute shard timeout and faulthandler.
  - Refreshed by their owners: #2018 #1988 #2020 #2027 #1996 #2028 #2034 #2037 #2039.
  - New: #2040 #2041 #2042 #2044 #2045.
  - #1885: Quick view length, being fixed.
- **Migrations:** 324 A13 (#887), 330 A13 (#889, company mix). 325, 326, 328 and 329 are free.
- **Second reader A3-odd-2:** figures match. A3-odd fixes three judgement lines and the not-stored names in 35 reports, after #2034. A3-even-2 fixes its own in #2037, #2039 and a gap-names branch.
- **Tonight:** the shadow night runs the old way; the first slice night is 22/23 Dec, and all four FinEdge slices finish by 26 Dec (no spare night). The offload dispatch waits for memory (#2038). own-writer's refusal was fixed by #1943; B7 confirms at 21:30 UTC.
- **Owner, after the deploy:** one browser prompt: D16's 9 checks, B3-1..B3-5 (scratchpad `owner_chrome_pending.txt`) and the member-only part of B7's smoke set.

## 21 Dec 2026, 15:55 UTC (21:25 IST): changes since 14:10 (read this first, then the 14:10 section)

- **#2014 merged** at 14:50 UTC as 0be3c19, after one re-run of an intermittent shard. It also fixes `test_a3auto_862_kpis`, which was red on main.
- **#2016 is the next merge.** It fixes the stale `tests/ci_timings.json` entry and measures `test_webmem_ram` in a fresh process with the same bound. Its head is 9ba1a1a.
  - The scratchpad `merge2016.sh` waits for it to go green, then squash-merges.
  - Once it lands, tell every session.
- **Then, in this order:**
  1. #2024 and #2015, tagged `[jobs-urgent]`.
  2. #2005 and #2032.
  3. The rest of the approved list: #2018 #1988 #2021 #2020 #2022 #2023 #2025 #2027 #2028 #2029 #2030 #2033 #2034 #1885 #1888 #1980 #1992 #2001 #2008-#2013 and the older approved ones.
- **Holds:**
  - 1888 after 1885 (retarget #1888 to main once #1885 merges);
  - 2032 after 2016;
  - 2034 after 2010;
  - 2005 after 2024 and 2015.
- **`mergeknown.sh <pr> [tag]`** (scratchpad) merges a PR whose only failing tests are the two that already fail on main and are fixed there: `test_ci_shards`, fixed by #2016, and `test_a3auto_862_kpis::test_a_kpi_source_that_would_mislead...`, fixed by #2014. Use it only after #2016 is on main.
- **Option A replaces the 23 Dec report deadline.** The owner told A12b, and the coordinator applied it to every held report: a held deep report publishes now with gap notes. The open report PRs are:
  - A12b: #1885, #1888;
  - A3-odd: #2010, #2034, #1980;
  - A3-odd-2: #2029, #2030, #1992, #2001;
  - A3-even-2: #2003 and batch 2;
  - data-even: batch 8, which opens as Task #910.
- **New PRs since 14:10:**
  - #2025: storedCoverage and lenders progress in /api/jobs/status;
  - #2027: #789 data guards. Rrp Semiconductor's negative revenue shows as reported, with a note, and its ratios are blank as not meaningful;
  - #2028: PG and Redis settings from env, today's defaults, nothing restarts on merge;
  - #2029 and #2030: 14 reports;
  - #2031: autovacuum, still a draft. It recreates db on deploy, so it goes only in a later quiet gap;
  - #2032: CI concurrency and the main-red alarm. pr_freshness.py opens after it;
  - #2033: odd-rank holds and the batch runner;
  - #2034: batch 10.
- **Memory step moved to 22 Dec, 21:30-23:00 IST.** #2028 can't deploy before tonight's gap ends.
  - First the owner runs MEM's readings A-M from the scratchpad file `owner_chrome_pending.txt` (copied in the 14:10 section).
  - Then: add `PG_SHARED_BUFFERS=128MB` to `.env.aws`, recreate only db, check `SHOW shared_buffers`, and take the after readings.
- **Intermittent `test_report_kpi_chart_890`** ("coroutine raised StopIteration") was sent to A14 to make deterministic. Never skip or weaken it.
- **No questions to the owner.** Sessions send decisions to the coordinator and act on their own recommendation after 15 minutes. The coordinator decides itself (the owner, 21 Dec: "go with what will be right ... without any loss") and tells him afterwards.
- **Owner tonight:** one browser prompt after the deploy. It covers D16's 9 checks and B3-1..B3-4, both from the scratchpad file `owner_chrome_pending.txt`.

## 21 Dec 2026, 14:10 UTC (19:40 IST): newest state; a new coordinator starts HERE

**The owner's prompt for a new Claude:** "Pick up the FinLit AI handover: read finlit-platform/docs/finlit-ai/HANDOVER.md and continue."
The old coordinator was session `session_01BUFeL6xBz8c1EHHE7fuFQb`; every session below reports to it, so tell each one your id (Start here,
step 5). The owner approved EVERY PR and merge ("all permission given to you, all approval is given to you"): never ask him to approve a
merge. He also said (21 Dec 14:10 UTC) "go with what is right, without any loss": decide yourself and tell him after.

**Main and the deploy (the first thing to finish):**
- Main has been red since #1959 (3d34a71, 11:07 UTC); nothing after 54c611f is live. Two failures, each fixed by an open PR:
  1. `test_a3auto_862_kpis` is fixed by **#2014** (A14; head 7e50cdc, tree equal to c5330ca, reviewed OK by A3-auto). Its shard 0 failed on
     an intermittent figcheck test (D16 and A14 both passed it 3/3); the failed jobs were re-run at 14:04 UTC. Merge it when green, guarded on
     head 7e50cdc. If its only red is `test_ci_shards::test_the_committed_timings_balance_the_shards`, merge anyway: that is fix 2.
  2. `test_ci_shards` (stale tests/ci_timings.json after #1976 deleted a file) is fixed by **#2016** (CI speed, head 98fb417). When #2014 is
     on main, ping CI speed; it merges main into #2016 within minutes (tested locally), then merge #2016. That is the first green main and it
     deploys (auto-deploy.sh needs Platform CI and Security green on the commit).
- Then merge **#2015** (C2, [jobs-urgent]: overdue results/calendars/market-mood take the run-alone turn) with the `[jobs-urgent]` title tag.
- At 14:08 UTC the coordinator cancelled 10 superseded main CI runs that were bound to fail (the owner: "go with what is right"); the newest
  main run (4752091) was kept.

**Tonight (21 Dec) and tomorrow:**
- Jobs stall, measured: host MemAvailable 259 MB minus the 250 MB reserve (keep it: the 18 Dec outage) leaves ~9 MB, so results have not run
  since 06:35 UTC. No stray process (the owner's ps). Permanent fix: new session **MEM** (below).
- Missing company reports: the nightly prune keeps INGEST_LIMIT=500 (set on the server, read by the owner) and drops every other company not
  opened in 21 days (240 on 20 Dec). 484 of the top 2,500 have no stored report (data-even's count; list in its scratchpad
  stale/fin2500.json). C2's PR in progress: prune gets its own PRUNE_KEEP (default 2500, never below INGEST_LIMIT) plus guards (>= Rs 1,000 Cr,
  results in 30 days, companies in merged report fact files). Do NOT raise INGEST_LIMIT (it widens the nightly ingest on a full host). The
  nightly ingest rebuilds missing reports first, so they come back once prune stops deleting them. Disk: 9.8G free of 38G.
- "busy" on company pages = our sessions' shared IP spending the website's 30-an-hour build queue. Rule to all sessions: batch routes only
  (/api/batch/*), 1 call per 15 s, 15-minute pause after a 429, no single-company /api/stocks/<sym>/ calls. #2018 (A13) makes the fact
  builder batch-only by default.
- Report decision: reports whose medians would miss pruned companies wait for the refill; deadline **23 Dec 06:00 IST**, then they go out
  with a gap note naming the companies (A12b #1885/#1888, A3-even-2 #2003 and batch 2, data-even batch 8).
- Lenders (#858): tonight's ingest moves ~165 lenders to the after-interest basis; #2013 covers the rest. Read lendersPending tomorrow.
- Owner steps still to send (one at a time, verified commands only): kpi-registry rerun after #1988 is live (check Utkarsh SFB ROA is
  negative); D16's 9-check member prompt after the deploy; MEM's before/after memory commands and any restart, only 21:30-23:00 IST.

**Permanent fixes the owner asked for (21 Dec 14:05 UTC: "work on permanent solution"), each a PR:**
| Agent | Fix |
|---|---|
| CI speed | Concurrency: one main run plus one pending per workflow, PR pushes cancel their older run; auto-deploy takes the newest green commit; a main-red alarm (an issue or a #796 post) |
| MEM `session_01BUFeL6Eawjsu9xQ2G3oGzh` (new) | >= 300 MB permanent MemAvailable: DB pools and backends, Postgres settings, workers, MALLOC_ARENA_MAX; branch claude/memory-headroom |
| C2 | Prune keep and guards (above), plus #2015 |
| data-even | Stored-coverage figure and healthy=false thresholds in /api/jobs/status; live lendersPending |
| B7 | Ask figure check fails closed when the check or the flag read errors (D16's finding, #2022 adds the diagnostics) |

**Approved and waiting for green main (merge in this order after #2014/#2016/#2015):** #2018, #1988, #2021 (A13); #2020 (audit check for
leftover template text; A3-auto); #2022 (D16); #2017, #2019 (CI speed, after #2016); #2013 (data-even); #2008 (data-even, SCILAL fix
pushed); #2010 and #1980 (A3-odd); #1992, #2001 (A3-odd-2); #2000 (B3); #2007, #2012 (B7); #1810, #1996 (A12b); #2009 (this handover).
Held: #1885 and #1888 (refill), #2003 (rebuild after the refill). The coordinator's merge helper only squash-merges a PR whose checks are all
green and which has no conflict (PUT pulls/N/merge with sha); recreate it if the scratchpad is gone.

**Report count:** 108 deep reports on main; 49 more in open PRs; ~62 being written; target ~219 (227 industries, 8 redirects get none).

**Hourly:** read notifications, merge, post the live state to workspace #796 (x-member-id 5), keep this section current.

## 21 Dec 2026, 11:55 UTC (17:25 IST): launch 25 Dec, the freeze, thirteen sessions

**Launch date 25 Dec 2026** (the owner, 21 Dec: "Yeah, 25 is the launch date"). **Freeze:** risky merges by 24 Dec 18:00 IST; on 25 Dec
only fixes go in. Every session was told. FinEdge access lasts until 26 Dec (the owner); the finedge-capture and data-shadow jobs keep
running until then.

**The owner does manual steps when asked** (21 Dec: "mention me with the Chrome extensions prompt. So I will do that and paste here the
output"). Give him one server command at a time, guarded (it waits for 15:31 IST or for no job of 150 MB or more to be running, then runs),
and say where it runs (the window whose prompt starts `ubuntu@ip-`). On 21 Dec he ran:
- refresh-quotes at 13:33 IST (3,336 updated) and 15:47 IST (3,257 updated, 4,251 of 4,251 reached; closing prices live);
- kpi-registry at about 14:10 IST (184 filings read, 466 values; the big banks blank, fixed by #1988, so one more run once it is live).

Browser prompts for him are read-only, never click a Data source switch, and never put a member's email in the report.

**Sessions (all children of the coordinator; ids in `list_sessions children=true`):**

| Session | Work now |
|---|---|
| B7 | P3 research report rendering (#2007), then P4 links. #809 vectors stay Outside for launch. |
| C2 | Job memory and moves (#1969 and #1971 merged). Today's filings #1960, #1965, quotes fallback guard #2005, ingest capacity after #1991. |
| data-even | #1991 ingest order, #1993 (#908, 79 not-trading listings), #2006 (#812 technicals), batch 7 (#906), then 20 even ranks. |
| A3-odd | Batches 9 and 10 (ranks 165-195), #1998 Aegis overlap, #1980. |
| A12b | #1996 (#907 duplicated periods), #1885 and #1888 (held for the Aegis rebuild), #1810, then #1946. |
| B3 | #2000 never-rank card. |
| D16 | #867: 7 points plus #1979 and #1984 merged; the owner's check of 22 Dec passed 8 of 9 checks. Point 5 (HDFC 10x clash, no basis) and the findings (b), (c), (d), (d2), (f), (f2), (g) are fixed in #2062, #2064, #2065, #2074, #2092, #2096; then the live check of each and the done note. The RBI repo card reads 4 Dec only after the 22 Dec evening macro run (D16 rechecks after 16:00 UTC). |
| A3-auto | #862 pipeline. deep_auto_publish stays OFF. |
| A13 | #1988 bank reader v2, #2004 (#888 ownership facts), then #888 b-d and insurance reader v2. |
| A14 | #2002 KPI trend chart; P1/P2 owner page checks after 22 Dec 01:00 UTC. |
| CI speed | #1986, #1994, #1995, #1997, #1999. #1995 has a 15-minute revert promise and is not merged after 23 Dec 12:00 IST. |
| A3-even-2 | #904, 28 even ranks (FMCG, Consumer Services, Media, Consumer Durables). |
| A3-odd-2 | #903 (#1992, #2001) and #909 (14 even ranks taken from data-even). |

**Even-rank split (21 Dec):** A3-odd-2 has 102, 104, 106, 110, 114, 118, 122, 126, 130, 144, 148, 150, 156, 158. data-even has 116, 120,
128, 134, 136, 140, 168, 170, 174, 176, 178, 186, 188, 190, 192, 204, 206, 208, 210, 220. Redirect sub-industries 60, 62, 124, 152, 160,
166, 200 and 219 get no report.

**Migrations:** 325 C2 (#885), 326 C2 (BSE route), 327 A12b (#896). 328 was offered to A12b for #907 and is unused, so the next free is 328.

**Crawl rules (21 Dec):**
- Closed sites: acuite.in (all hosts), India Ratings and pib.gov.in. Nothing read from them before they closed is published (A3-odd-2
  dropped one Acuité figure set).
- Agency sites: one request per command, one writer per site at a time, ICRA at least 62 s apart.
- Live-site reads by sessions: at most one every 5 s, stopping at the first 429.

**Merge mechanics:**
- `watch_approved.sh` in the coordinator's scratchpad merges approved PRs (approved.txt) when green and clean, holding pairs in holds.txt.
  Run it with the 2-hour background limit and restart it when it stops.
- `mergeurgent.sh <pr>` squashes with `[jobs-urgent]` so the jobs container moves without the 240-minute spacing. Urgent PRs are kept OFF
  approved.txt so the plain watcher never merges them without the tag.
- When main's Platform CI piles up, cancel intermediate main runs. Keep the newest, the one before it, any running run and any urgent commit.

**Found and routed on 21 Dec:**
- Not-trading listings worth Rs 1,48,690 Cr still counted: #908 / #1993.
- Wrong vs-EMA200 across an unexplained break (JSWDULUX -68.71%): #2006.
- The nightly ingest re-did the top ranks while lenders' pages stayed days old: #1991.
- Duplicated periods at 88 companies: #1996.
- Aegis Vopak double-counted inside Aegis Logistics: #1998.
- Big-bank KPI tables unread: #1988.
- A FinEdge fallback price could overwrite a newer one after 26 Dec: #2005.
- Timing tests flaking on loaded runners: #1997, #1999.

**After launch:**
- Shared-list OVERLAP should name the side to drop (Firstsource inside RPSG Ventures).
- One-off worker commands use migrate=False.
- The "System restart required" reboot, in a quiet gap with the owner's go-ahead.

## Coordinator change (20 Dec 2026, 03:55 UTC)
The coordinator is now session `session_01BUFeL6xBz8c1EHHE7fuFQb`, in a different Claude account from the sessions below. Its hourly
check-in is `trig_017F6WiJV8DdhnK7VA1zzcyH` (cron `48 * * * *`, into its own session). The old check-in
`trig_01WiVAgHkpQPDPDLDgRho2yx` is not visible from this account.

**Merged on 20 Dec** (owner-approved by number, every check green, no conflict): #1756 (385cd78), #1793 (de6b839), #1861 (0be9342),
#1865 (24264b4), #1830 (67fa428).

**Approved, still open:**
- conflict with `main` after #1756 merged: #1781, #1803, #1807, #1809, #1823, #1860
- failing checks: #1800 and #1802 (CodeQL), #1805 (backend shards 1 and 3)
- stacked and failing: #1818 (conflict, backend shard 0) and #1820 (backend shard 0)

**The old parallel sessions can't be reached.** From the new coordinator's account, `get_session` and `send_message` answer
"not found" for all 8 sessions in the 18 Dec table below and for the old coordinator. None of their branches has been pushed since
18 Dec 16:25 UTC. On 20 Dec the owner told the coordinator to start new sessions in this account. Each one takes over a queue,
including the old branches and PRs: it merges main in, with no rebase and no force-push. The 18 Dec table is now history.

**The parallel sessions (20 Dec 2026, 03:50 UTC).** Each is tagged `finlit-ai` and `parallel` and reports to the coordinator. None of
them merges: the coordinator merges a PR only once the owner approves its number.

| Session | Queue |
| --- | --- |
| `session_01BUFeL8dmWuGNW2wjyHCPVu` | B7 own AI: the approved fixes #1781, #1803, #1807, #1809, #1823, #1860, #1800, #1802, #1805, #1818, #1820; then F6 |
| `session_01BUFeL6PGaj5CSgbuqJgtPv` | C2 filings and Track F; C0 first (the first run of `filing-feed-check` on 20 Dec); the #1789, #1796, #1831 and #1853 stacks; #1826, #1829, #1842 |
| `session_01BUFeL6eLC5yukCJksSJiMF` | data, even ranks (#766 and #789): #1841, #1839, #1790, #1817, #1835; re-source queue |
| `session_01BUFeL74ENgvGU1jjAqaCnb` | A3 odd ranks, A11 and A12a: #1764, #1776, #1804, #1814, #1821, #1856, #1857; then batch 6 |
| `session_01BUFeL7AoWZNwNG6eWRhPtD` | data, A12b plus D9, D10, D11, C3 and C4: #1822, #1832, #1837, #1815, #1855, #1850, #1867; the #1794 and #1810 chain |
| `session_01BUFeL6vLcKH7oNV4Su8yyi` | B3: #1748 (the base), then #1833, #1834, #1836, #1844, #1848, #1852; then #843 |
| `session_01BUFeL7eTQVWnX562MZdBVW` | D12 and D16-D18: #1755; StressLab A4.7, F3-world (287), D15 (319); the #769 live check |
| `session_01BUFeL5vewaAXMQjZMFULss` | (added 12:20 UTC) A3-auto, task #862: the pipeline writes the deep reports (steps a-f), the Sunday server job, the weekly coverage loop; migration 322 |

**Green and clean on 20 Dec, waiting for the owner's approval by number:** #1753, #1766 (after #1753), #1775, #1779, #1783, #1808,
#1816, #1827, #1840, #1845, #1846, #1851, #1863, #1866, #1868. On 20 Dec the owner wrote "all every kind of permission is given",
while also asking that merges be approved per PR number. So the coordinator still merges only numbers the owner has approved.

**C0 is urgent.** `filing-feed-check` had still not run at 20 Dec 09:14 IST. Its window opens at 16:00 IST, and FinEdge ends at 23:59 IST.
Its fixes, #1861 and #1865, are merged and wait for main's CI and the deploy. At that time the live version was b54eb60, which already
includes #1770, #1744 and C2.

## Rules added on 20 Dec 2026 (keep them)
- **Every PR and every merge is approved (the owner, 20 Dec 08:08 and 11:45 UTC).** "All permission given to you, all approval is
  given to you, to all PRs and merge." Never ask the owner for approval of anything, and never list PR numbers for approval. The
  coordinator squash-merges each PR as soon as all its checks are green and it has no conflict with main. Sessions mark a PR that is not
  ready to ship as a draft (`gh api -X POST repos/Yusra-Khan532/Financial-Portfolio/pulls/<n>/ccr/convert_to_draft`) and send the
  coordinator any must-merge-after pair; the watcher skips drafts and holds a PR until the one it follows has merged. For PRs outside
  FinLit AI work (dependabot, other tasks), two more guards keep main and the site safe: the checks must have run in the last 72 hours
  (older checks ran against an old main; the PR needs main merged in first), and a PR that changes the server setup (Docker, deploy,
  Redis, nginx) merges only in the quiet gap 21:30-23:00 IST.
- **C0 merge gate (20 Dec 11:32 UTC).** Every main merge deploys, and each deploy moves the jobs container and restarts the jobs'
  memory settle. While an urgent job is waiting for its first run (filing-feed-check on FinEdge's last day), hold the other merges
  and merge only the fix for that job (#1877).
- **`PLAN.md` conflicts (05:30 UTC).** Almost every merge to main made the open PRs conflict on `docs/finlit-ai/PLAN.md` PROGRESS, and
  each re-merge restarted that PR's CI. When a PR resolves a conflict, it takes main's `PLAN.md` exactly
  (`git checkout origin/main -- finlit-platform/docs/finlit-ai/PLAN.md`) and puts its line in the PR body under "PROGRESS line for
  PLAN.md". New PRs leave `PLAN.md` alone. The coordinator applies the PROGRESS lines of merged PRs in one batched PR every few hours.
  This departs on purpose from "update PROGRESS in the same pull request", for CI throughput.
- **Main's CI pile-up (05:50 UTC).** Each merge starts a full Platform CI run on main. With many merges, the runs of the intermediate
  commits starve the one that matters. Auto-deploy ships only the newest green main commit, so the coordinator may cancel the queued or
  running Platform CI runs of intermediate main commits (`POST .../actions/runs/<id>/cancel`; any of them can be re-run). It keeps the
  newest commit, the one before it, and any commit an urgent deploy waits on. No test is skipped: the newest commits run the full suite.
  On 20 Dec, 18 runs were cancelled this way, and the C0 fixes went live 15 minutes later.
- **Shared usage budget (07:15 UTC).** All sessions share one account's 5-hour usage limit. It stopped every session from 06:00 to 06:50
  UTC on 20 Dec. So: no sleeping or polling inside a turn (waits run as background tasks or through `send_later`), at most 3 subagents per
  session at a time, and short turns.
- **The shared OVERLAP/GONE list** (`measures.py`, on #1776's branch) has one editor, the A3-odd session. Other sessions send it
  entries, each proven by a filing (`/filing/<id>/<page>` or the company's own consolidated results), and merge its branch up their
  stacks.

## 20 Dec 2026, 21:45 UTC (03:15 IST 21 Dec): live 232aa20, checksum chain, document base
- **Live:** web and jobs on 232aa20 (web about 20:55 UTC; the jobs container moved by itself at 20:55:19 through the deploy gate, no
  owner step). It carries #1891 (job backlog fix), #1908 (charts, live-checked by A14 in 4 views), #1898 (own reports first, live-checked
  by B3), #1915. Its last CI job waited about an hour for a runner; 12 stale or superseded runs were cancelled to free one.
- **Merged since 19:48 UTC:** #1909, #1850, #1894, #1917, #1896 (KPI registry Banks), #1913 (filing links), #1829 (A6 schemes), #1900,
  #1916, #1914, #1911 (audit rules), #1820, #1856 (A3 batch 4: 45 deep reports on main), #1918 (data-shadow records why).
- **Tool checksum chain (keep main green):** PRs that change TOOLS_SHA256 / SYSTEM_SHA256 / OPEN_SHA256 merge one at a time, each with
  main merged in and the hashes recomputed: #1899 > #1844 > B3's #883 PR (not open yet) > #1902 > #1901 > #1904 > #1810 > #892 > #884.
  Holds are in the coordinator's holds.txt; every new PR that adds a tool or a rule line joins the end.
- **Job backlog (#881) on the new code, 21:27 UTC:** 52 waiting / 15 late / 11 overdue / 18 never succeeded (20:53 old code 50/17/12/20;
  18:13 66/19/15/19; 14:46 58/19/17/18). Never-run jobs that got turns: doc-kpis, insider-trades. Still queued: learning-loop, alt-data,
  learn-tell-me, data-shadow; the run-alone queue (connection-map, company-brief) is the remaining wait. C2 measures again at 21:56.
- **Document base (UPGRADE-PLAN.md 5c, the owner's question):** target 600 documents live and fresh by 31 Jan 2027, about 2,500 with every
  listed company. A4 #1802 (one document per listed company) is first in B7's queue, in CI at 2b31243; A7 #1831 waits for #1920 (offload
  task order fix, C2).
- **In CI or next:** A14 #1919 then #1923 (all five #890 steps built); A13 #1910, #1921, then #1897; A3-odd #1857, #1924 and batches 6-8;
  data-even #1912, #1817; C2 #1920, #1925 (confirm before a not-ready dataset switch); B7 #1802, #1922, #1809; A12b #1892, #1810 (chain),
  #892 (MF holdings behind MF_HOLDINGS_SERVE, off until the first quiet-gap run is checked by hand).

## 20 Dec 2026 night (19:20 UTC, 00:50 IST 21 Dec): FinEdge ended, offload keys in, date tests
- **FinEdge stopped at 20 Dec 23:59 IST** with every dataset still on FinEdge (Console > Data source: 0 of 18 ready). Task **#899**
  (urgent, C2). What holds: the safety net in `dataplatform.py` (key refused twice → platform → `finedge_raw`), widened by C2's
  #1916 to 401/402/403/410. Visitors get figures, no error pages (C2, 18:50 UTC). The owner switched **Announcements → FinLit Data**
  at 00:43 IST (switch log, Undo). The other 17 stay in Shadow. C2 is checking why the Data source nightly comparison stopped after 17 Dec,
  adding a confirmation for a not-ready dataset switch, and verifying platform-served announcements in Monday market hours.
- **Offload keys (`BROWSER-OFFLOAD.md`):** the fine-grained token `finlit-offload-dispatch` (this repo, Actions read/write, expires
  21 Dec 2027) and a fresh 64-character OFFLOAD_SECRET are set in GitHub Actions and in `/opt/finlit/.env.aws` (backup
  `.env.aws.bak-20261221`, checksum matched; checked by name and length only). **Done the same night (the owner asked to do it at once; 01:00 IST, no job running):** `FINEDGE_ROUTE=platform` added (backup `.env.aws.bak-21dec`), `deploy.sh restart app` (in place, about 45 s held), `deploy.sh jobs force`; Console > Data health > Offloaded work reads both keys "set". The FinEdge export (642 MB, 128 files) is copied to the backup server `~/finedge_capture_20261221/`, sha256 ALL-MATCH (docs/STORAGE.md, 21 Dec). The first full offload is due 21 Dec from 23:00 IST (tonight's reduced results were already in). The earlier scheduled GitHub runs all failed with "not-set-up secret=0" (no secret then). Browser prompts: `BROWSER-OFFLOAD.md`, `BROWSER-CUTOVER.md`, `BROWSER-AFTER-RESTART.md`.
- **Main red at 00:00 IST:** test_fpi_sectors (date-driven) → #1915 merged by hand (232aa20). Every older main run was cancelled.
  Module-load date flakes (test_seo_next_results663, test_ask_whatsnew) → B7's #1917. The other 11 date constants were audited as safe.
  A PR that failed only on these needs main merged in, not a re-run.
- **universe** is Sunday-only (it ran 18:18 UTC after its countdown; measured peak 55 MB against 150 MB declared). Light jobs behind
  run-alone turns are D16 (#861). Weights come down to measured p95+10% (C2, #898 route 2).
- **Migrations:** 325 C2 #885, 326 C2 #898 (feed_items.bse_link). Next free: 327.

## 20 Dec 2026 evening (15:10 UTC): the upgrade plan, C0 done, merges flowing
- **The owner's Multibagg member run (M1-M8)** is recorded in `runs/MULTIBAGG-2026-12-20.md`, routed in `runs/MULTIBAGG-2026-12-20-ACTIONS.md`
  (tasks #866-#880), and turned into the standing plan **`UPGRADE-PLAN.md`** (the owner: "100x better", work to it without stopping):
  five report layers (L1 facts with the Industry KPI registry #887, #888, #889; L2 aspects #871; L3 writing #862; L4 presentation with
  charts and filing links #890; L5 checks #872), the AI reading order (#866, #867, #868), measured targets, order of work. Two new
  sessions: A13 (registry and facts; #870 moved into #887) and A14 (presentation). Migrations: 323 to A12b (#884) if needed, 324 to A13.
- **C0 done:** filing-feed-check ran 14:48 UTC (20:18 IST), platform complete (19 of 19 on 20 Dec, 218 for 208 on 19 Dec); #773 done.
  The server's 2 GB leaves jobs about 0-50 MB even idle, so every job runs alone after a settle; C2's #1891 (task #881) shortens the
  settle when nothing runs and memory is steady. Server size is on #881 for the team (#542).
- **Merges flowing since 14:55 UTC** (watcher gate lifted): 1776 1790 1791 1794 1796 1800 1804 1805 1814 1815 1834 1839 1840 1860 1876
  1878 1879 1880 and more; conflicted PRs handed back to their sessions to merge main in. Intermediate main CI runs cancelled (kept the
  newest two and #1886's).

## 20 Dec 2026 afternoon (12:45 UTC): what changed
- **C0:** #1877 (filing-feed-check gets its turn: it had no time promise, so the supervisor never counted it late) merged as 48e2612 at
  12:29 UTC. The superseded main run for 1860df3 was cancelled. The merge watcher holds all other merges until `/api/jobs/status` shows
  filing-feed-check's `lastSuccessAt`, then releases them, #1776 first. C2 reports the first measured day on #773. If the job has not run by
  20:30 IST, the team's fallback is one forced run on the server (team only).
- **Task #861, fair turn (D16):** five FinLit AI jobs (own-embed, doc-kpis, learning-loop, learn-tell-me, connection-map) had never run,
  because world-* jobs are always late and the jobs container idles at 40-190 MB free. D16 built the fix on `claude/861-fair-turn` (no
  migration). A due job that has waited longer than its rhythm + 3 h counts as starved and goes before the late light jobs. In a 24 h
  simulation on the live table, own-embed went from 0 to 5 runs. Starvation notes are on #759, #763, #811, #821 and #845.
- **Task #862, A3-auto (the 8th session, `session_01BUFeL5vewaAXMQjZMFULss`):** the owner asked that "the pipeline write the documents
  automatically in their vector format". The plan:
  - Code fills every number from the fact file, and a free model writes only the prose around fixed placeholders, on the offload runner
    (#1818's contract; Actions, with Kaggle as the second route).
  - The audit, advice, aspect and live-mark checks run on the runner and again on the server, and a failing section is held.
  - Sections are stored as versioned DB sections, then cut into Learn pieces with own-embed vectors.
  - A shadow run on the 65 session-written reports comes first. A Console switch stays off until the numbers match the sessions'.
  - Migration 322 is reserved for it; the next free number is 323.
- **Sunday job (the owner, 12:40 UTC):** the server side of A3-auto runs as a weekly Sunday job, because the market is closed and the
  server is fairly free: fact rebuilds, checks, publish, pieces, vectors, and the coverage loop. The prose is written off the server the
  night before. Weeknights keep only A5 prices and C2 filing-day lines. First, the session measures one Sunday of `/api/jobs/status`
  (21 Dec) and builds on #861. A heavy first backfill runs only in batches in the 21:30-23:00 IST window.
- **Coverage and upgrade loop (the owner, 12:35 UTC):** "Make strong documents, deep documents, everything should be covered so that the
  question user asks." Each week, every doc is tested against the question bank, B8's set, D9's unanswered and thumbs-down questions and
  the competitor coverage notes. Each gap becomes a new aspect, a new fact or a section rewrite, and each doc gets a "questions answered"
  score. The A3-odd and data-even sessions also cover their industry's question-bank questions in each report they write.
- **Multibagg read as a subscriber:** `docs/finlit-ai/BROWSER-MULTIBAGG.md` holds eight prompts (M1-M8) for the owner to paste into the
  browser extension, signed in to Multibagg and FinLit. They cover reports, a five-industry side-by-side, company pages, the filing feed,
  Iris against FinLit AI (13 head-to-head prompts plus 30 industry prompts), member features, and their checked faults. Each FINAL REPORT
  comes to the coordinator; its gaps go to the A3-auto coverage loop, STANDARD.md, B8 or new tasks, and its faults become audit checks.
  The team's full 26-prompt file of 6 Dec is still not in the repository (13 of its prompts are in `iris_h2h.json`).
- **Workspace tasks marked done with live evidence on 20 Dec:** #760 (B2), #764 (A5), #762 (B4, by B3; the member-only view is for the
  team to check). Sessions marked #777, #776 and #770 done.
- **Progress report:** a 6-page PDF made for the owner on 20 Dec. Of the plan's 55 steps: Done 3, Live 21, Part live 7, Deploying 2,
  In review 19, Building 1, Parked 2. Deep reports: 5 on main, 60 in PRs, about 30 being written, 132 not started.

## Final state when the old coordinator ended (18 Dec 2026, 13:25 UTC)
The old coordinator session has ended. Its merge watchers and live-checks ran inside it and have stopped with it. Its hourly check-in
(`trig_01WiVAgHkpQPDPDLDgRho2yx`) is disabled. Nothing waits on the old session.

The owner approved each of these PRs by number to squash-merge on green: #1756, #1781, #1793, #1800, #1802, #1803, #1805, #1807,
#1809, #1818, #1820, #1823, #1860, #1861, #1865, and #1830 (this handover). At 13:20 UTC the owner said "merge all instantly". None
could merge then: each one either conflicted with `main` or had checks queued or failing. A merge needs all checks green and no conflict.

| PR | State at 13:20 UTC | What it needs |
| --- | --- | --- |
| #1803, #1805 | all checks green, conflicts with main | B7 session merges main in; then merge |
| #1781, #1800, #1802, #1809, #1823, #1860 | conflicts with main | B7 session merges main in; checks re-run; then merge (#1781 after #1756) |
| #1807 | conflicts, plus a real failure (`test_connections_811.py`, `doc_passages_link_fkey`) | B7 session fixes both |
| #1818, #1820 | base is another branch (`claude/794-ai-modes`, `claude/814-own-writer`) | retarget to main once those merge |
| #1756, #1793, #1830, #1861, #1865 | checks queued in CI | merge when green (#1756 used its one flake re-run) |

At 13:20 UTC the B7 session (`session_01RdUi2nEMVuTPDZvPDCkHLT`) was asked to fix all its conflicts first. It merges main into
each branch, with no force-push, starting with #1803 and #1805.

**The new coordinator's first job:** restart a merge watcher for each PR above. For each one: check that all checks are green and it
doesn't conflict, then run
`gh api -X PUT repos/Yusra-Khan532/Financial-Portfolio/pulls/<n>/merge -f merge_method=squash -f sha=<head sha>`.
Then post the result on #796. Also wait for these to show in `https://finlitventures.com/api/health` and check them live:
#1770 (5b9b03c), #1744 (91f1d59) and C2 (7c08023).

Late reports (13:13 to 13:19 UTC):
- **Data session** (even ranks): its final report is on #796. Its PRs are #1766, #1779, #1790, #1808, #1816, #1817, #1835, #1839,
  #1840, #1841, #1845 and #1846. Merge them in stack order as each turns green.
- **Data session A12b** (`session_01RdUi2o1rwVETRzim49CRgq`): its final report is on #796. It has 14 PRs, none conflicting or
  failing, all queued in CI. Merge order:
  - 1774 → 1783 → 1794 → 1810 → 1855; retarget each to main once its base PR merges.
  - 1815, 1822, 1827, 1832, 1837, 1851 and 1863 can merge in any order.
  - 1850 after 1790, and 1867 after 1820.

  The session merges its own PRs as they turn green.
- **B7 session, 13:21 UTC:** it fixed #1756 (bdf484f) and #1793 (be198ca), each merged with main, and fixed #1807's test plus its merge
  with main. It said it would start D8 Hindi, but was told to stop: D8 belongs to the C2 session (`claude/819-hindi`, migration 299).
  It was told to fix the conflicts on #1803, #1805, #1781, #1800, #1802, #1809, #1823 and #1860 instead.
- **D8 part 2 (Hindi)**, from the C2 session: PR #1868 (`claude/819-hindi`, built on main, migration 299). 63 tests pass. Its switch `hindi` stays off until the 50-line read. It needs the owner's approval by number.
- **D11 (#850)** is in PR #1867, built on #1820. It uses migration 305, and its switch `ask_no_meter` ships OFF. It needs the owner's
  approval by number. Two things to check:
  1. The test `test_leadership::test_weekly_run_then_api` fails after `test_own_writer_814.py` on #1820's head. The cause is the
     20-second cache of the leadership switch, so the fix belongs in the #1818 stack.
  2. When the #1833 stack and this one meet, `card_lookup` must come before the cap<=0 data answer.

## The owner's standing instructions (word for word where quoted)
- "Nothing to ask to me at any point. Whatever you recommend will be okay … I'm not available, so please don't ask me anything." Decide,
  don't ask. The only exception: an action that a session's own permission layer refused (see "Merging").
- 18 Dec: "take these kind of decision by yourself. Whatever you can recommend. And if it asks for my approval, it is necessary, then I
  will approve when I have time. But don't stop the work. Continue the work should be continuously working, doing." Decide everything;
  where the owner's approval is truly needed (a merge a session's own layer refuses), list it on #796 and in the next message to the owner,
  and keep the work going meanwhile.
- "Continue the AI work with high speed without compromising anything."
- "Merge it once CI is green." Squash-merge, only when every check on the PR's current head is success.
- "Give regular commands to your other chats so that the work should never stop, continue to build." (the hourly check-in)
- "If the works can be done parallelly, then open the multiple 3 to 4 chats under yourself … so that the work could be done fast." (now 8)
- "I want my our model, our AI, our data should be best to best … I don't want any kind of ways that our model fails or our model didn't
  answer." (B7)
- "Our Finlit AI should not be behind in any case." (PLAN.md "Never behind")
- "We have to remove all our dependencies from the AI … our pipeline will update our documents regularly … AI will be very costly
  upcoming." (Track F, NO-API.md)
- "We have not any kind of budget. We are just using the free credits of AWS for our server." and "The work should not be compromised in any
  way. Find out multiple ways how it can be done." No paid server, GPU or service; at least two free routes for every need.
- "In the deep documents there should be also unlisted companies, not only listed companies. Apply this update to everywhere." (A12)
- The team (18 Dec): "Try to inbuilt every aspect for each sector, industry, sub industry etc" (A11).
- 18 Dec, 13:00 UTC: "all permissions are allowed so do whatever you recommend. If blocked from one, so apply multiple parallel things, so
  that we should not lose anything in any way." (Merges that a layer refuses still go per PR number; see Merging.)
- "Keep a handover document in the repo … so that if this Claude's weekly limit ends I can continue from another Claude" (this file).
- The NEVER list: never call a task done from reading code or before the live page is checked; never drop, merge or reinterpret a point from
  the task or the team's notes (if you did not do it, say so); never change anything outside the task; never push with a failing or skipped
  test; never stop, pause or weaken a background job.
- Signed-in or real-phone checks do not block done: list them under "FOR THE TEAM TO CHECK".
- Never take tasks other sessions hold. Never force-push. Secrets only in the server's `/opt/finlit/.env.aws`. The owner's email and personal
  details never go to an outside service. Never name or copy Multibagg's text on the site (public comparisons for the owner are fine).

## How work is done (each step)
One step = one workspace task = one branch `claude/<task>-<name>` from the latest `origin/main` = one PR, proven live, as
`docs/TASK-PROMPT.md` says. Done note on the task: `<what changed> | <where> | <PR link> | <how to check>`, plus next ideas. Live checks at
desktop 1440 and phone 390, light and dark (the site's theme is `localStorage["finlit-theme"]` = `light` / `dark`, set before load).

### Tools and commands
- **Workspace** (the team's task list): base `https://workspace.finlitventures.com/api/tasks`, header `x-member-id: 5`, `curl -m 60`.
  `POST /api/tasks` (`title, description, status, priority`), `POST /api/tasks/<id>/status` (`status, note`; a task cannot go from
  in_progress to cancelled), `POST /api/tasks/<id>/updates` (`body`). A timeout may still have posted: GET before retrying.
- **GitHub**: only `gh api` REST (no `gh pr`, no GraphQL). Create a PR:
  `gh api repos/Yusra-Khan532/Financial-Portfolio/pulls -f title=… -f head=<branch> -f base=main -F body=@file`. Checks:
  `gh api "repos/Yusra-Khan532/Financial-Portfolio/commits/<sha>/check-runs?per_page=100&filter=latest"`. Merge:
  `gh api -X PUT repos/Yusra-Khan532/Financial-Portfolio/pulls/<n>/merge -f merge_method=squash -f sha=<full head sha>` (a 405 "Base branch
  was modified" just needs a retry). Commits as `git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit`, with the
  attribution trailers the session's system reminder gives; no model names anywhere else.
- **The merge watcher** the coordinator runs in the background for its own PRs (and for a PR the owner approved), re-reading the head each
  minute:
  ```bash
  R=repos/Yusra-Khan532/Financial-Portfolio; pr=$1
  for i in $(seq 1 120); do
    sha=$(gh api $R/pulls/$pr --jq .head.sha)
    out=$(gh api "$R/commits/$sha/check-runs?per_page=100&filter=latest" --jq '.check_runs[]|"\(.status) \(.conclusion)"')
    pend=$(echo "$out" | grep -vc '^completed'); bad=$(echo "$out" | grep '^completed' | grep -vcE 'completed (success|skipped|neutral)$')
    [ "$bad" -gt 0 ] && { echo "PR $pr FAILED on $sha"; exit 1; }
    [ "$pend" -eq 0 ] && { gh api -X PUT $R/pulls/$pr/merge -f merge_method=squash -f sha=$sha --jq '.merged'; exit $?; }
    sleep 60
  done; exit 2
  ```
- **Live version**: `curl -s https://finlitventures.com/api/health` (`version` = the deployed commit). The server deploys the NEWEST GREEN
  commit of `main` by itself (`deploy/aws/auto-deploy.sh`: Platform CI and Security required, one deploy every 15 minutes); a slow or stuck
  run on one commit is passed over, never blocking. Backend CI takes 40-90 minutes on busy days.
- **Jobs**: `https://finlitventures.com/api/jobs/status` (public): which jobs run, wait or fail; disruptive steps only 21:30-23:00 IST with no
  long job running.
- **Local tests**: Postgres 16 + TimescaleDB and Redis (as `.github/workflows/platform-ci.yml` sets up);
  `TEST_DATABASE_URL=postgresql://finlit:finlit@localhost:5432/finlit_test TEST_REDIS_URL=redis://localhost:6379/15`; frontend
  `npx vitest run <path>`, `npx tsc -b --noEmit`; `bandit -r finlit-platform/backend/finlit -ll`.

### Merging
The coordinator merges its own PRs on green, and PRs the owner approved **by number**, with the watcher above. A watcher stops at the
2-hour background limit: restart it. A watcher for a stacked PR waits for its base to become `main` first. Each child session merges its
own PRs on green at its check-ins or when a GitHub event wakes it.

If a session's layer refuses its merge, the PR goes on the "Owner approvals waiting" list on #796 and in the next message to the owner.
It is merged only on the owner's word **for that PR number**. A blanket approval was refused twice by the coordinator's own permission
layer (18 Dec), even after the owner wrote "all permissions are allowed so do whatever you recommend", so ask per PR. A change to the job
scheduler, or anything on the server, also needs the owner's word. The work never waits for an approval.

**Owner-approved, merging on green (18 Dec):**
- #1756 (B7), then #1781 (F2) after it;
- #1788 (B8, merged);
- the 10 of the B7 session: #1793 (B5 re-ranker; gates F5), #1800 (D5), #1802 (A4), #1803, #1805, #1807 (D4), #1809 (D6), #1818 and
  #1820 (F6 and B6, stacked on #1781: retarget each to `main` after its base merges), #1823 (D8 reader levels);
- #1860 (B2 row pieces);
- #1861 (C0 job priority until 21 Dec).

At 13:05 UTC: #1756 and #1793 conflicted with main (the B7 session is merging main in), and #1807 had a real test failure
(`test_connections_811`, a foreign-key error on `doc_passages`). **Owner approvals waiting: none.**

**CI capacity (18 Dec):** GitHub runs about 11 jobs at a time, and the queue reached about 180 runs. Every push restarts a PR's full run.
The rule for all sessions:
- push a PR only when it is ready;
- don't merge main into an open PR unless GitHub shows a conflict;
- keep building locally;
- never poll for CI or a deploy: start the next step.

A known flaky test, `src/sectorPages/sectorPages753.test.ts` H-1 (it times out at 5 s), is fixed by #1851. Until #1851 merges, one
re-run per PR is fine: `gh api -X POST repos/Yusra-Khan532/Financial-Portfolio/actions/runs/<run_id>/rerun-failed-jobs`.

### Decisions made on 18 Dec (keep them)
- **Fetching sources (rule b, all sessions):** no fetch may get round any site's refusal, official exchanges included (NSE archive, BSE,
  CRISIL, dbs.com). No browser user-agent, no evasive retries. An honest user-agent naming FinLit is fine. Fetch politely: one request at
  a time per site, a few seconds apart, shared caches, and stop at the first refusal.
- **Figures dropped under rule b** go to a shared "re-source queue" file on #1776's branch. Each one is tried in parallel through
  CareEdge, India Ratings, Acuite, Infomerics and Brickwork, the company's own annual report, MCA, the regulators, and FinLit's own filing
  store (cite the `/filing/<id>/<page>` page and the exchange reference). Each is restored as soon as any route works.
- **ICRA** has blocked our network since 18 Dec 12:40 UTC, probably on rate. Keep an ICRA row only with evidence of a plain read, noted as
  "read <date time> IST". Make no ICRA requests until 19 Dec 13:00 UTC, then at most one a minute.
- **Shared list** (measures OVERLAP and GONE, the one copy on #1776's branch): PEL is out (worded from FinLit's own last close, with no
  merger claim). The list also covers:
  - REC inside PFC;
  - JB, ISEC, ACLGATI, GSPL and IWEL gone;
  - SNOWMAN and RECLTD;
  - BUTTERFLY inside CROMPTON (75%);
  - VARDHACRLC inside VTL (70.74%);
  - WAAREERTL and WAAREEINDO inside WAAREEENER (from their own annual reports).

  Bracketed losses mean negative; values are stored signed.
- **F5** (answers from quoted sentences) is parked at about 6 in 10 relevant answers. It is re-measured with B5 (#1793) using
  `scripts/quoted_eval.py` on branch `claude/f5-quoted-answers`, and ships only at 9 in 10 or better.
- **F0/F1 storage:** raw rows are never deleted (the owner's rule of 11 Dec). F1's pair store is capped by `PAIRS_STORE_CAP_MB=3000` (the
  default; the team can raise it in `.env.aws`). Past the cap, a pair keeps its reply and refs only. The Console warns from 80%.
- **D7 part 2** (answer replay) is off by default: about 13 KB per answer, which passes 50 MB a month above about 130 answers a day.
- **D11** (questions without a meter) is built behind a Console switch, default OFF; the owner flips it.
- **D1** session `session_01RdUi2mMsu2yvazBJJXrb5H` takes one step only; it does #769's live check when 91f1d59 is live.

## The parallel sessions (18 Dec 2026, 13:05 UTC)
All are tagged `finlit-ai` and `parallel`, in the owner's account, created from repo `Yusra-Khan532/Financial-Portfolio`. Only the
coordinator hands out migration numbers. **The next free number is 322.** The numbers handed out so far:

| No. | Use | No. | Use | No. | Use |
|---|---|---|---|---|---|
| 284 | F0 (#1853) | 296 | D4 | 308 | A9 |
| 285 | F1 (#1858) | 297 | F6 | 309 | D2 (none needed) |
| 286 | F2 | 298 | unused | 310 | D10 (#1837) |
| 287 | F3-world | 299 | D8 Hindi | 311 | #789 not-trading (#1839) |
| 288 | F3-filings p1 | 300 | D14 | 312 | C3 (#1850) |
| 289 | F5 | 301 | A10 | 313 | D3 (#1844) |
| 290 | F3-prism | 302 | D9 | 314 | E1 (#1833; moved from 310) |
| 291 | #789 | 303 | A8 | 315 | D7 part 1 (#1848) |
| 292-293 | A12b | 304 | A6 (#1829) | 316 | D7 part 2 (#1852) |
| 294 | F3-filings p2 | 305 | free (B2 needed none) | 317 | A9/A10 reserve |
| 295 | A12b reserve | 306 | C4 (#1863) | 318 | B3 coverage reserve |
| | | 307 | A7 | 319 | D15 |
| | | | | 320 | F7 (#1859) |
| | | | | 321 | C5 part 2 `filing_feed_bse` switch (#1791) |

| Session | Open PRs (newest work) | Doing now, then |
|---|---|---|
| `session_01RdUi2mHw1w9n4HviF6T9Tr` (#766 / #789 data, A3 even) | #1787, #1790 (C1), #1816, #1817, #1835 (A3 even batch 2), #1839 (not-trading), #1840 (TTM back-to-back), #1841 (unbroken years), #1845 (lender margin after interest) | host-by-host source check, shared-list edits (IWEL, Waaree, DBS) on #1776, re-source queue; rebuild Finance and FS reports once #1845 is live; push the year-end and Indo Thai guard tests when #1787 is green; next even batch |
| `session_01RdUi2qbsddP4SvRhqdW33t` (A3 odd) | #1753, #1764 (A11), #1776 (A12a, shared base), #1804, #1814, #1821, #1856 (batch 4), #1857 (batch 5) | batch 6 (#846, odd ranks 105 and up); host source check; rebuild its lender reports after #1845 is live. 55 of 227 reports pass |
| `session_01RdUi2o1rwVETRzim49CRgq` (data, A12b) | #1774, #1783, #1794, #1810, #1815, #1822, #1827, #1832, #1837 (D10), #1850 (C3, stacked on #1790), #1851 (flaky test fix), #1855 (A9/A10 part 2), #1863 (C4) | D11 behind a switch (305 if needed) |
| `session_01RdUi2nhyetuDcynPbGTpG7` (C2, filings, Track F) | #1789, #1791, #1796, #1798, #1813, #1824, #1825, #1826 (A8), #1829 (A6), #1831, #1838 (A7), #1842 and #1849 (D2), #1853 (F0), #1858 (F1), #1859 (F7), #1861 (C0 job priority) | TOP: the scheduler fix (light jobs run between heavy run-alone jobs, simulated, nothing weakened), its own PR; then D8 Hindi (299); the C0 done note once `filing-feed-check` has run |
| `session_01RdUi2qabzQpGY7Xyqh9LQz` (B3) | #1748 (base), #1833 (E1), #1834 (F3-prism), #1836 (graders), #1844 (D3), #1848 and #1852 (D7) | no-model card coverage (#843, branch `claude/843-card-coverage`) in its test run |
| `session_01RdUi2nEMVuTPDZvPDCkHLT` (B7, own AI) | #1756, #1781, the 10 above, #1860 | fix #1756 and #1793 conflicts and #1807's failure; retarget #1818/#1820; live checks; then F6 (#814) |
| `session_01RdUi2neR6YXMge5zN8A2uH` (D16-D18) | #1755 (D17), #1775 (D12) | StressLab A4.7 timeout fix, F3-world (287), D15 (319) |
| `session_01RdUi2mMsu2yvazBJJXrb5H` (D1) | none (#1744 merged as 91f1d59) | done; #769's live check when deployed |

Still to start: F8 (the switch-off, last), B8's 13 missing Iris prompts (when the team sends them, #799), and comparison 3.

## Where things stand (18 Dec 2026, 13:05 UTC)
- **Live**: 90394db. #1770 (5b9b03c, the #764 lead text) and #1744 (D1) are merged but not live yet; main's CI is queued. C0 (a3b2b07) is
  live.
- **Merged on 18 Dec**: #1740, #1744 (D1), #1747, #1749 (C0), #1754 (D16), #1757, #1765, #1769 (D18), #1770, #1777, #1788 (B8).
- **Jobs (urgent, #542)**: the 2 GB server starves jobs. Since the jobs moved at 12:10 UTC, run-alone jobs go one at a time with an
  8-10 minute memory settle (calendars ran at 12:29, results at 12:42, world-news next), and light jobs wait for hours behind them
  (market-mood since 07:45 UTC, offload-dispatch since 04:25). Host: about 250-300 MB available and 1.25 GB of swap. Fixes:
  - #1861 (C0 first) is approved;
  - the scheduler fix is being built (C2 session);
  - a bigger server is the owner's decision; on 20 Dec 15:43 UTC the owner decided there is no budget now: everything fits the current 2 GB server, nothing compromised (UPGRADE-PLAN.md 5a, task #898, C2).

  Read the state with `/api/jobs/status`, read-only. Never touch the server.
- **C0 (FinEdge ends 20 Dec 23:59 IST)**: the job `filing-feed-check` has never run yet (memory). If anything about C0 is open at
  20 Dec 12:00 IST, it becomes two sessions' top priority. Optionally, the team can force one run on the server
  (`docker exec finlit-jobs-1 python -m finlit.worker filing-feed-check`; the team, not a session).
- **Data**: the #789 issues are fixed at their root (#1839 to #1845). Kansai Nerolac is not a fault (exceptional gains), and Indo Thai's
  -93.6% is a real fall, not a split. Splits are fixed in #1808.
- **For the team**:
  - #820: one read-only server command for the exchanges' insider data;
  - #799: 13 Iris prompts missing from the repo;
  - #816: Upstox keys if broker import is wanted;
  - #766: the paid sections need a Gold sign-in check;
  - #542: the 2 GB server;
  - UPI: refused on every free route;
  - #836 and #837: data fixes from another session.
- **Owed done notes** (after live checks): #764 (once 5b9b03c is live: re-check the 5 deep reports in 4 views, with no `<span`,
  `class=` or `data-lv` text), #761, #762, #763, #760, #759, #769, #773.
- **Progress**: of about 54 plan steps, about 11 are merged, about 33 are built with a PR open, about 6 are being built, and 4 are not
  started or blocked (D11 is now being built; F5 is parked; F8 is last). A3: 55 of 227 reports.

## Reports and files made for the owner (18 Dec)
Made by the coordinator, outside the repo (in its scratchpad, sent to the owner): the AI system map and diagrams (pipeline flowchart,
question tree, knowledge tree, plan tree), "FinLit AI vs Multibagg AI" comparisons 1 and 2 (public pages only), the 5 deep reports as PDFs
with a sources PDF. The scripts are not in the repo; a new coordinator remakes a report from PLAN.md, NO-API.md and the live pages when the
owner asks. The next comparison (comparison 3) is made when rows of the "Never behind" table land.

## The hourly check-in
A scheduled task fires into the coordinator session every hour at minute 48 with this job (rewrite the queues from the table above):
1. Read notifications until none remain.
2. List the child sessions; for any idle or failed one, read its last result, unblock it or send its next step; a session waiting on slow CI
   should start its next step meanwhile.
3. D13 team suggestions: read the workspace for new tasks or notes from the team about FinLit AI, the documents or the data; answer each
   on the workspace with what will be done and when, and queue it.
4. Merge the coordinator's own PRs on green; after a merge, tell the sessions waiting on it.
5. Post the live state to task #796 (sessions and current steps, PRs, merged, live, blockers, owner decisions waiting).
6. When rows of the "Never behind" table land, note them for comparison 3. Never ask the owner anything.
Its stored prompt was last rewritten at 18 Dec 12:49 UTC with the queues, watchers and register above; `get_trigger` shows it, so a new
coordinator can copy it. The watcher scripts it names (`mergewait.sh`, `wait1781.sh`, `approved10.sh`, `livewait.sh`) lived in the old
coordinator's scratchpad. A new coordinator rewrites them from the watcher shown under "Tools and commands". `approved10.sh` loops over the
approved PR numbers and merges each when its base is `main`, every check is green and it has no conflict. `livewait.sh <commit>` waits until
`/api/health`'s version contains the commit.
The scheduled task of 18 Dec is `trig_01WiVAgHkpQPDPDLDgRho2yx` (fires into session `session_01RdUi2n4E3M1wqAVgHzBvf9`). A new
coordinator creates its own (cron `48 * * * *`, into its own session) and disables that one with `update_trigger` (`enabled: false`).

## History
- 18 Dec 2026: handover started by session `session_01RdUi2n4E3M1wqAVgHzBvf9` (the coordinator since the plan began).
- 18 Dec 2026, 11:15 UTC: refreshed (sessions, migration register, approvals, CI capacity rule).
- 18 Dec 2026, 13:05 UTC: full refresh before the coordinator session ends (approved PRs, decisions on sources, ICRA, F5, storage,
  jobs starvation, the register to 320, every session's queue).
- 20 Dec 2026, 03:55 UTC: coordinator changed to `session_01BUFeL6xBz8c1EHHE7fuFQb`; 5 approved PRs merged; parallel sessions not reachable.
- 20 Dec 2026, 08:00 UTC: rules added (PLAN.md conflicts, main CI pile-up, shared usage budget, one editor for the OVERLAP list); C0 fixes live at 06:05 UTC; 25 PRs merged since 03:45 UTC.
