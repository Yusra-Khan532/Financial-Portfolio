# FinLit AI: the coordinator's handover (read this to continue the work)

**If you are a new Claude asked to "pick up the handover": read this whole file, then do "Start here" below.** It holds everything the
coordinating session knew on the date at the end: the owner's standing instructions, the plan, the parallel sessions and their queues, the
open pull requests, the rules, and how the hourly check-in runs. The live state (what changed since this file was last written) is on
workspace task **#796**: read its newest updates after this file.

Kept by the coordinating session; it is rewritten at least once a day and after any big change, and every hourly check-in posts the live
state to #796. The newest version on `main` wins.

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

## The owner's standing instructions (word for word where quoted)
- "Nothing to ask to me at any point. Whatever you recommend will be okay … I'm not available, so please don't ask me anything." Decide,
  don't ask. The only exception: an action that a session's own permission layer refused (see "Merging").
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
The coordinator merges its own PRs on green. Each child session merges its own PRs on green **by hand at its check-ins**: some sessions'
permission layers refuse an unattended background merge loop, and a refused action is never done another way. If a session's layer refuses
even the single hand merge, the PR waits for the owner; the coordinator raises it with the owner and merges only on the owner's word (as for
#1756, approved on 18 Dec: "Merge 1756 on green").

## The parallel sessions (18 Dec 2026)
All tagged `finlit-ai` and `parallel`, in the owner's account, created from repo `Yusra-Khan532/Financial-Portfolio`. Each has its own
queue; when a queue runs out the coordinator hands out the next free steps in the plan's order of work. Migration numbers are handed out by
the coordinator so parallel PRs never collide: given so far 259-293 (see each queue); **the next free number is 294**.

| Session | Doing now | Queue after it |
|---|---|---|
| `session_01RdUi2mHw1w9n4HviF6T9Tr` (#766 deep report fixes) | #770 P/E basis, PR #1766 (migration 283) | #789 data errors (Tech Mahindra's market value equals Wipro's first; 291), C1 nightly facts, A3 even-rank batches (with A11 and A12) |
| `session_01RdUi2qbsddP4SvRhqdW33t` (A3 odd ranks) | A3 foundation PR #1753 (#776), A11 PR #1764 (#777) | A12a unlisted players in the documents (#790), A3 odd-rank batch 1 (#778; ships after A11 and A12a) |
| `session_01RdUi2o1rwVETRzim49CRgq` (A12b) | A12b unlisted companies data pipeline (#791; 292-293) | D14 broker import (read-only), C3 |
| `session_01RdUi2nhyetuDcynPbGTpG7` (C2) | C2 PR #1746 (#768), the cache-key test fix PR #1765; C0 PR #1749 merged | C5 a line for every filing incl. BSE-only (278), F3-filings (288), A8 (267), A6 (268), A7 (269), A9 (279), D2 (261), C4 (264) |
| `session_01RdUi2qabzQpGY7Xyqh9LQz` (B3) | B3 answer cards PR #1748 (#767) | E1 (273), F5 (289), F3-prism and graders (290), D3 (262), D7 (265) |
| `session_01RdUi2mMsu2yvazBJJXrb5H` (D1) | D1 portfolio answers PR #1744 (#769) | F0 (284), F1 training pairs, urgent (285), D10 (263), D15 (277), A10 (280) |
| `session_01RdUi2nEMVuTPDZvPDCkHLT` (B7) | B7 PR #1756 (#771, owner approved the merge), F2 (#794; 286) on branch `claude/794-ai-modes` | B8 (281), F4 = B5 own re-ranker, D5 (270), A4 (271) |
| `session_01RdUi2neR6YXMge5zN8A2uH` (D16-D18) | D16 PR #1754 merged; D17 charts PR #1755 (#779); D18 memory (#781) | F3-world (287), D12 (266) |

Free steps for any session whose queue empties, in order: F6 (our own writer on free machines through the offload contract, once F1 has
pairs and F2's drill runs), F7 (training on a free GPU), then C3, B5, D4, D6, D8, B6 (migrations from 294).

## Where things stand (18 Dec 2026, 14:00 IST)
- **The plan**: 54 steps. Merged 8 (A1, A2, A5, B1, B2, B4, C0, D16, plus the scorecard page), in open PRs 7 (B7, B3, C2, D1, D17, A11, A3
  foundation), being built 4 (F2, C5, A12, D18), not started 35.
- **Live**: the 5 pilot deep reports (Banks, Cement, IT - Software, Pharmaceuticals, Automobiles) with live figures filled from the night's
  data (#1740, checked 18 Dec). A display bug found on that check (raw `<span class="lv">` markup in locked-section lines and the "Answers
  only" view) is fixed in PR #1770; after it deploys, re-check the 5 reports in the 4 views and set task #764 done.
- **The coordinator's own open PRs**: #1757 (Track F with zero budget, and A12), #1770 (the lead fix), and this handover's PR.
- **Urgent**: FinEdge ends 20 Dec 23:59 IST. C0 (#1749) is merged: the filing-feed check decides on two evenings and the gap fill ships off;
  the switch order for 20 Dec is on task #773 for the team. If anything about C0 is not done by 20 Dec 12:00 IST, it becomes the top priority
  of two sessions.
- **Data errors to fix** (task #789): Tech Mahindra's market value equals Wipro's (on live pages today), Siemens FY26 stored twice, a Rs
  76,170 Cr Tata Motors PV one-off, P/B outliers, pe_ttm on only 15-20% of Rs 100 Cr+ companies (#770), 17 BSE+NSE double listings.
- **Waiting on the team**: #542 (2 GB server, memory; the owner will move to a bigger server as the AWS credits allow; server commands,
  restarts or a bigger server are asked on the task, never decided), the 20 Dec FinEdge switch order (#773).
- **Owed done notes** (after live checks): #761, #762, #763, #764, #760, #759.
- **Duplicate task**: #782 duplicates #780 (left as todo with a note; the workspace refuses cancel from in_progress).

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
The scheduled task of 18 Dec is `trig_01WiVAgHkpQPDPDLDgRho2yx` (fires into session `session_01RdUi2n4E3M1wqAVgHzBvf9`). A new
coordinator creates its own (cron `48 * * * *`, into its own session) and disables that one with `update_trigger` (`enabled: false`).

## History
- 18 Dec 2026: handover started by session `session_01RdUi2n4E3M1wqAVgHzBvf9` (the coordinator since the plan began).
