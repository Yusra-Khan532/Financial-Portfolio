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
The coordinator merges its own PRs on green, and PRs the owner approved by number, with the watcher above (it stops at the 2-hour background
limit: restart it; `wait1781.sh` style wrappers wait for a PR's base to merge first). Each child session merges its own PRs on green at its
check-ins or when a GitHub event wakes it. If a session's layer refuses its merge, the PR goes on the "Owner approvals waiting" list on #796
and in the next message to the owner; it is merged only on the owner's word for that PR (approved so far: #1756, #1781, #1788). The work
never waits for it.

**CI capacity (18 Dec):** GitHub runs about 11 jobs at a time and the queue reached 145 runs. Every push restarts a PR's full run. Rule for
all sessions: push a PR only when it is ready; do not merge main into an open PR unless GitHub shows a conflict; keep building locally.

## The parallel sessions (18 Dec 2026, 11:15 UTC)
All tagged `finlit-ai` and `parallel`, in the owner's account, created from repo `Yusra-Khan532/Financial-Portfolio`. Migration numbers are
handed out by the coordinator only (two branches once picked the same one): 284 F0, 285 F1, 286 F2, 287 F3-world, 288 F3-filings p1, 289 F5,
290 F3-prism, 291 #789, 292-293 A12b, 294 F3-filings p2, 295 A12b reserve, 296 D4, 297 F6, 298 (unused), 299 D8 Hindi, 300 D14, 301 A10,
302 D9, 303 A8, 304 C4, 305 B2, 306 A6, 307 A7, 308 A9, 309 D2, 310 E1, 311 not-trading listings. **The next free number is 312.**

| Session | Open PRs | Doing now, then |
|---|---|---|
| `session_01RdUi2mHw1w9n4HviF6T9Tr` (#766 fixes, A3 even) | #1766, #1779, #1787, #1790 (C1), #1808 (splits), #1816 (Banks sections), #1817 (A3 even batch 1) | the shared GONE commit onto #1776's branch; A3 even batch 2 (#822); the universe marks not-trading listings (311) |
| `session_01RdUi2qbsddP4SvRhqdW33t` (A3 odd) | #1753, #1764 (A11), #1776 (A12a, the shared base), #1804, #1814, #1821 | batches 4-5, then on; adds SNOWMAN inside GATEWAY after the GONE commit |
| `session_01RdUi2o1rwVETRzim49CRgq` (A12b and data readers) | #1774, #1783, #1794, #1810, #1815 (D14), #1822 (D9), #1827 (A10) | A9 official alternate data (308); C3 after #1790; A10 exchange route after #820 |
| `session_01RdUi2nhyetuDcynPbGTpG7` (C2, filings) | #1746, #1789, #1791, #1796, #1798, #1813, #1824, #1825, #1826 (A8) | A6 (306), A7 (307), D2 (309) |
| `session_01RdUi2qabzQpGY7Xyqh9LQz` (B3) | #1748 | E1 (310), F5 (289), F3-prism (290), D3, D7 |
| `session_01RdUi2mMsu2yvazBJJXrb5H` (D1) | #1744 | F0 (284), F1 URGENT (285), D10, D15 |
| `session_01RdUi2nEMVuTPDZvPDCkHLT` (B7, own AI) | #1756, #1781, #1788 (owner approved); #1793, #1800, #1802, #1803, #1805, #1807, #1809, #1818, #1820, #1823 (owner approval waiting) | B2 (305), C4 (304), D8 Hindi (299) |
| `session_01RdUi2neR6YXMge5zN8A2uH` (D16-D18) | #1755, #1775 | StressLab test timeout fix, F3-world (287) |

Still unassigned: F7 (training, once F1 holds 2,000 checked pairs), F8 (switch off), D11.

## Where things stand (18 Dec 2026, 11:15 UTC)
- **Live**: dee922f (D16 actions from chat; #766 fixes 1-6 checked live; the Banks missing sections fix is #1816).
- **Merged on 18 Dec**: #1740, #1747, #1749 (C0), #1754 (D16), #1757 (Track F + A12 plan), #1765, #1769 (D18), #1770 (#764 lead text,
  waiting for deploy), #1777 (this file).
- **Urgent**: FinEdge ends 20 Dec 23:59 IST. C0 is merged but not live yet; switch order on #773. If anything about C0 is open at
  20 Dec 12:00 IST, it becomes two sessions' top priority.
- **Data**: wrong returns from unadjusted splits fixed in #1808 (6 unexplained breaks listed on #812); 118 universe rows don't trade (PEL,
  ISEC, IWEL, JBCHEPHARM, ACLGATI confirmed; GSPL being checked); double counts listed in measures.OVERLAP.
- **For the team**: #820 (one read-only server command for the exchanges' insider data), #799 (13 Iris prompts missing from the repo),
  #816 (Upstox keys if broker import is wanted), #766 paid sections need a Gold sign-in check, #542 (2 GB server).
- **Owed done notes** (after live checks): #764 (after #1770 deploys), #761, #762, #763, #760, #759.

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
- 18 Dec 2026, 11:15 UTC: refreshed (sessions, migration register, approvals, CI capacity rule).
