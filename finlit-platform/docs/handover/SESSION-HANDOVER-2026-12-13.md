# Handover: the Claude Code session of 12–13 Dec 2026 (search growth, launch fixes, deploys)

*Written 13 Dec 2026, about 11:10 UTC (16:40 IST), so that a new Claude Code session, on this account or another one, can carry on with no gap. A new session reads, in this order: `/CLAUDE.md`, `finlit-platform/CLAUDE.md` (the working rules), `docs/MAINTAINER-MAP.md`, this file, then `docs/search-growth/PROGRESS.md`. Everything below is checked against the live site, GitHub and the workspace at the time of writing; anything marked "to check" must be checked again before it is acted on.*

---

## 1. How to start (new account or new session)

1. **Repository:** the company repository named under "Source of truth" in `finlit-platform/CLAUDE.md`, everything in `finlit-platform/`. The session needs push access, permission to open and squash-merge pull requests, and the GitHub REST API (`gh api ...`; GraphQL is refused in cloud sessions, so `gh pr ...` does not work).
2. **Workspace (task board):** `https://workspace.finlitventures.com/api` (`docs/MAINTAINER-MAP.md` section 6). In the old session its credential was added by the environment (a network secret for that host), so no key was ever in chat or in the repository. A new environment needs the same: add the workspace credential as a network secret for `workspace.finlitventures.com` in the environment's settings, never in chat. Requests carry the header `x-member-id` with the Claude member's id (from `GET /api/members`).
   - Read a task: `GET /api/tasks/N`
   - Note: `POST /api/tasks/N/updates` with `--form-string body=...`
   - Status: `POST /api/tasks/N/status` with `--form-string status=in_progress|done --form-string note=...`
   - Done-note format the founder asked for: `<what changed> | <where> | <PR link> | <how to check>`, then a separate "next ideas" note.
3. **Tests locally** (a new cloud container starts empty): follow `finlit-platform/CLAUDE.md` for the backend virtualenv and the frontend packages. Backend tests need a local PostgreSQL and Redis: `TEST_DATABASE_URL=postgresql://finlit:finlit@localhost:5432/<a test db> TEST_REDIS_URL=redis://localhost:6379/6 .venv/bin/python -m pytest -q -p no:cacheprovider`. Never two test runs at once. Frontend: `npx tsc -b --noEmit` and `npx vitest run`. `deploy/aws/test-zero-downtime.sh` needs Docker (CI runs it on every pull request).
4. **Live checks** need only the public site: `curl` (also as Googlebot: `-A 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'`), `https://finlitventures.com/api/health` for the live version, and Playwright for what a browser shows. `main` deploys itself after its CI passes (about 30 minutes from merge to live).
5. Paste the starter message in section 9 into the new session.

## 2. Standing rules (from the founder and `CLAUDE.md`; all still in force)

- "Nothing to ask to me at any point... complete them fast and mark as done there by your own... don't compromise the work." Decide, do not ask. One task, one pull request; merge when every check is green.
- Never call a task done from reading code or before the live page is checked. Never drop, merge or reinterpret a point of a task. Never change anything outside the task. Never push with a failing or skipped test. Never stop, pause or weaken a background job.
- Servers, data, backups, caches and settings (the owner, 11 Dec 2026): nothing goes missing, nothing goes wrong. No delete without a verified copy; measure first, never guess; one reversible step at a time; disruptive steps only in the quiet gap 21:30–23:00 IST with no long job running; shared caches never mix people or plans; done only when proven live, and recorded (in the pull request and `docs/STORAGE.md`). If anything is unexpected, stop and report.
- Never real member data in code, tests, commits or kept screenshots; made-up data only. Secrets only in the server's `/opt/finlit/.env.aws` or the GitHub and host dashboards, never in chat or the repository.
- No model names in commits, code or pull requests. Use the attribution lines your own session gives you.
- Describe, never advise: no buy, sell, hold, target or "best" on the site (its advice-word checks ban "hold").
- Never pick up a task another session holds (see section 6).
- Keep out of the repository: the founder's Google Sheet address, personal names and profile links, personal e-mail addresses, the X account's birth date, GitHub user names, the Claude plan name and the OpenAI draft plugin id.
- Comment on GitHub only when the founder asks.

## 3. How the founder works with the browser extension (Claude in Chrome)

- The prompts are in `docs/search-growth/BROWSER-PROMPTS-2026-12.md` (the table at the top gives the order and the status of each). The founder pastes one prompt into the extension, and pastes its **FINAL REPORT** back into the Claude Code chat.
- For each report: record it (in `PROGRESS.md`, and the file the prompt names, for example `AI-PANEL.md`), update the prompt's line in the table, open a workspace task for each fix it shows (one task, one pull request), fix and ship them, and give the founder the next prompt.
- **The prompt page** (one card per prompt, with copy buttons) was published from the old account at a private claude.ai link that another account cannot open. Rebuild it from the repository and publish it again from the new account:
  `python3 finlit-platform/docs/search-growth/prompt-page/build.py finlit-platform/docs/search-growth/BROWSER-PROMPTS-2026-12.md /tmp/prompts.html`
  (it rebuilds the published page byte for byte: version 19 on 13 Dec 2026, 19:25 IST). Republish after every change to the prompts file.
- **Next prompts, in order (updated 13 Dec 2026, 17:30 IST, after the founder's P6, P9, P10 and P11 reports):**
  1. **P9, resume** (the extension has reminders set): Perplexity from Q19 at 20:00 IST; Copilot from Q21 on 14 Dec at 09:05 IST, after the founder turns its personalization off. The resume line is in P9.
  2. **P4, domain safety (auto-renew, 2-step logins, DNSSEC), plus the Bing Site Scan step left from P2.** Only between 21:30 and 23:00 IST, and only when `https://finlitventures.com/api/jobs/status` shows no long job running. P4 must finish by 23:00 IST.
  3. **P6 part A3** (edit Claude's directory listing, which the founder submitted at 17:15 IST and is in review; then one email to the directory team) once tasks #717 (logos cross-origin, PR #1603, live) and #719 (tool descriptions, policy statement 5) are live: check both live first, fill in the time #719 went live, then give it. Give the icon as `/brand/icon-512.png?v=717`: Cloudflare and browsers keep the plain address's older copy (without `cross-origin`) up to 4 hours. **P6 part B** again, unchanged, only after the founder completes OpenAI's identity check (Business recommended; the upload was refused with "No verified developer identity is available for this organization").
  4. **P10** is done; add its last rows when P9 ends. **P11** done for Quora on 13 Dec (8 threads; 6 fit a disclosed founder answer, written by the founder by hand); Reddit cannot be opened by the extension (by hand or skip), YouTube comments not searched. **P7** only after code stage S9 is live. **P12** on the first Monday of each month (next: 4 Jan 2027).
  - Founder-only items left from P1: steps 13–14 and one "Request indexing". From P5: the YouTube property waits for Search Console to offer the brand channel. P1 step 13 / P2 step 14 (team users): the founder's choice, or "none".

## 4. What this session finished (all merged, checked live and recorded on the workspace)

| Work | Pull request | Live check |
|---|---|---|
| F&O tool pages' own text (S5) | #1586 | costs calculator: "This tool is education only", "Explained in lesson 8.3" |
| ETF pages' own text (S5 part 7) | #1587 | `/etfs/NIFTYBEES`: ISIN, 52-week range, NAV, expense ratio |
| DCF calculator at `/dcf-calculator`, 301 from `/dcf` (S5 part 5) | #1588 | `/dcf?sym=TCS` → 301 → `/dcf-calculator?sym=TCS`; TCS loads in a browser |
| Superinvestor pages' own text (S5 part 9) | #1590 | `/superinvestors/rekha-jhunjhunwala` |
| IPO pages' own text (S5 part 8) | #1591 | `/ipo/1913`: own title, no grey-market wording |
| Crawler pages answer 503 + Retry-After when the database is busy (#708) | #1592 | crawler pages 200 with title and one H1 |
| Privacy notice: hosting facts (#700) | #1594 | `/legal/privacy` signed out and as Googlebot |
| Markdown copies of public pages (#678, S10) | #1595 | `/stocks/TCS.md` 200 `text/markdown` with a canonical Link header; `/account.md`, `/prism/TCS.md`, made-up company 404 |
| Privacy notice: the AI services that answer (#713) | #1597 | "Anthropic (Claude), OpenAI (ChatGPT) or Perplexity", Groq for the Global Desk, no Gemini |
| PROGRESS.md: S5 parts 5–9 recorded (#665) | #1599 | in `PROGRESS.md` on main |

Earlier in the same session (also done and recorded): the S0 re-audit and pipeline (#1517), the coverage map and browser prompts (#1521), S1 (#661), #682, #686–#688, #690–#692, #695, #699, the MCP Registry entry (#678 part 2), #665 parts 1–4 and 6, #1560, #1567, #1573, #1583 (#701), #1584 (funds).

## 5. Work in progress

### Task #712: a POST failed during a zero-downtime deploy (done: pull request #1602 merged as 33a1f8e, live 13 Dec 12:52 UTC)

**Branch:** `claude/zdt-post-503` (pull request #1602, with the docs). Tests in it pass locally after merging main: the 86 tests that use the ping route (including `tests/test_ready_1211.py`, 9) and `deploy/aws/test-handoff.sh` (32).

**What was measured** (a local Docker engine with the real `deploy.sh`, compose file, Caddyfile and test; Caddy 2.11.9; six probes at about 50 requests a second; Caddy's log streamed to a file):

| What | Runs | Failed | How |
|---|---|---|---|
| Website handover (app-b starts, app replaced, app-b retired) | about 48 | 3 POSTs | HTTP 503 from Caddy within 1–3 ms; GETs never failed |
| Caddy reload (changed Caddyfile) | about 140 | about 10 | connection closed with no answer (curl exit 52); never a 5xx |
| An ordinary day: one POST every 5 s, no deploy | 60 | 0 | no failure, so keep-alive settings stay as they are |

- **Cause of the CI failure:** a website container was stopped while Caddy still sent it requests. A request reaching it in its last moment failed, and Caddy retries only GETs once a connection was made, so a POST got Caddy's 503.
- **The reload gap is Caddy's own:** Go's HTTP server drops a request it reads after its shutdown began (net/http `conn.serve`), and Caddy on Linux gives each configuration its own listening socket. Caddy's log shows the drop within milliseconds of "servers shutting down; grace period initiated". No Caddyfile setting avoids it.

**The fix in the branch:**
- `deploy.sh` `drain SVC`: before a website container is stopped, it writes `/tmp/finlit-draining` inside it and waits `DRAIN_S` (10 s). `app` is drained before it is replaced (handover step 2), `app-b` before it is retired (step 3).
- `backend/finlit/ready.py` `draining()` (the mark ends by itself after `DRAIN_MAX_S`, 300 s); `/api/ping?ready=1` answers 503 `{"ok": true, "ready": false, "draining": true}` while it is there, so Caddy's health check (every 2 s, out after 3 failures) takes the container out of service. Plain `/api/ping` is unchanged.
- The first deploy of this change drains only `app-b` (the old `app` build ignores the mark).
- `test-zero-downtime.sh`: the stand-in website honours the mark; step 2 checks that app and then app-b were taken out of service; each probe line now has its start time and curl exit code; step 7 (changed Caddyfile) sets apart only an empty reply within 1 s of Caddy's "grace period initiated" line, at most 3. Every 5xx and every other failure still fails the test.
- `test-handoff.sh`: the drain order; a broken build never drains app; the low-memory in-place restart drains nothing.
- The "without a gap" wording for Caddy reloads is corrected in `deploy.sh`.

**Proof loop with the fix** (same set-up, handovers only): 34 handovers in a row, 319,548 requests, 0 failed (before the fix: 3 POST failures in about 48 handovers). The local Docker engine then stopped at its 2-hour limit (round 35 failed with "connection refused" at 11:27:31 UTC, the second it stopped; not counted). To repeat it: a copy of `test-zero-downtime.sh` that, after its first deploy, loops `deploy.sh restart app` under six fast probes (three GET, three POST, 0.02 s apart) and counts failures per round.

**How it ended (13 Dec 2026):**
1. Docs: `deploy/aws/README.md` and `docs/MONITORING.md`, in the pull request.
2. CI's `deploy (zero downtime, real Docker)` job was re-run once and passed again, 0 failed requests in every step.
3. Squash-merged as 33a1f8e.
4. Live: two deploys were probed through the site (a GET to `/api/ping` every 0.5 s, a POST to `/api/portfolio/overview` every 2 s): e608bed at 12:35:44–12:36:15 UTC and fb90bac (the first with the drain code) at about 12:52:39 UTC, with no failed request. `curl -s https://finlitventures.com/api/ping?ready=1` gives `{"ok":true,"ready":true}`.
5. Workspace: done note and next ideas on #712.
- fb90bac's deploy drained only the new side (the old build ignored the mark). The next one, c0b91e1 at about 13:09 UTC, was the first where both sides drain: probed, no failed request. Outside deploys the probe still saw two single failures (13:18:14 UTC a dropped connection, 13:23:00 UTC a POST 503): task #720.
- Never probe a deploy with POSTs to `/mcp`: it has a daily cap of 1000 requests per address (`MCP_DAILY_CAP`), and the container's address may be shared with Claude's own connector traffic.

### Task #720: the site did not answer for about two minutes (13 Dec 2026, 12:29:33–12:31:30 UTC)

While probing for #712, every request timed out for about two minutes (10 s GETs to `/api/ping`, 15 s POSTs), `/api/health` gave nothing, and one POST got a 503 after 1.6 s; there was also a 10 s stall at 12:24:32 UTC. The version stayed 42aa4ec throughout, and the next version switch (e608bed) came 6 minutes later and was clean, so this was not a deploy handover. A likely cause is the image build on the 2 GB server while heavy jobs ran; not confirmed, because the deploy log is only on the server. Workspace task #720 (high). To find the cause: the server's deploy log and `docker stats` history for that minute.

The cfba96a deploy (#719) then stalled the same way: every request hung with no answer from about 13:49:07 to 13:49:50 UTC, and the new version answered from 13:49:54 UTC (first answers 5.5 s and 12.4 s). The c0b91e1 deploy at 13:09 UTC had no failed request. Likely cause, **not confirmed**: `deploy.sh`'s low-memory path. When MemAvailable + SwapFree is under app-b's 500 MB ceiling plus the 300 MB reserve, it restarts `app` in place and "visitors wait (Caddy holds their requests) until it answers", which is what the probe saw (the jobs supervisor was running `ath` and `finedge-capture`). To confirm: the deploy log at 13:49 UTC should say "WARNING: only N MB of memory and swap are free". Fix only once confirmed: wait for memory before falling back (pause the heavy job lanes for the handover), not restart `app` with visitors waiting. Single failures outside deploys too: 13:18:14 UTC (dropped connection) and 13:23:00 UTC (a POST 503).

### Tasks #717, #719 and #718: what P6 part A2 found (13 Dec 2026)

- **#717, logos and icons can be shown on other sites** (done: pull request #1603 merged as fb90bac, live 13 Dec 12:52 UTC). Claude's directory said "Couldn't load an image from this URL" for `/brand/icon-512.png`: every answer carried `Cross-Origin-Resource-Policy: same-site` (`finlit/security.py`), so a browser on another site would not draw it (checked in Chromium: width 0, while a Google logo loaded). `finlit/web.py` `shared_image()` gives everything under `/brand/`, the root favicons and icons, and the share picture `cross-origin` and `Access-Control-Allow-Origin: *`; everything else keeps `same-site`. Test: `tests/test_shared_images_717.py`. Live check: `curl -sI https://finlitventures.com/brand/icon-512.png` shows `cross-origin-resource-policy: cross-origin`, and `/stocks/TCS` still `same-site`. Checked live on 13 Dec: the brand icon, the app icon, the favicon and the share picture all load in Chromium from a page on another site, and `fetch()` gets 200; `/stocks/TCS`, `/robots.txt` and `/assets/` stay `same-site`.
- **#719, MCP tool descriptions describe, never instruct** (done: pull request #1605 merged as cfba96a, live 13 Dec 13:49:54 UTC; `tools/list` read once: 21 tools, the new wording). The directory form's policy statement 5: "Tool descriptions contain no instructions about model behavior, other tools, or external instruction sources, and no hidden or encoded text." Two descriptions said "Use ..." (`search_stocks`, `get_fund_details`), and `get_fund_details` and its argument named another tool (`search_funds`); `get_financials` now names the latest quarters' revenue and net profit (self-test 1 had gone to web search). The server's `instructions` text was also made descriptive. FinLit's own AI reuses these descriptions, so `tests/test_ask_sectors.py` `TOOLS_SHA256` and `tests/test_world_ai_649.py` `OPEN_SHA256` changed once, on purpose. The notes inside tool results ("Never add up the daily figures yourself ...") are unchanged: they are results, not descriptions, and FinLit AI's tests #557 and #564 rely on them. Test: `tests/test_mcp_describe_719.py`. Live check: `tools/list` on `/mcp` shows the new wording.
- **#718, HEAD answers like GET** (done: pull request #1606 merged as 1e9aa8e, live 13 Dec 13:32 UTC; HEAD `/.well-known/mcp.json` gives 200, `/stocks/NOSUCHCO` stays 404). HEAD gave 404 on `/.well-known/mcp.json`, `/api/health`, `/api/ping` and `/api/stocks/TCS/answers` (FastAPI `@app.get` routes do not answer HEAD, and the website catch-all then answers 404). The first plan (give each GET route HEAD) missed routes added through included routers (FastAPI nests them privately), so the fix is `finlit/head_like_get.py` `HeadLikeGet`, a small ASGI layer added after GZip in `finlit/api.py`: a HEAD request the app answers 404 or 405 is asked again as GET, and only its status and headers are sent. A real 404 (a made-up company) stays 404. Test: `tests/test_head_718.py` (5, one on the real app).
- #717 and #719 are live: P6 part A3 was given to the founder on 13 Dec 2026 at about 19:25 IST (the listing is in review since 17:15 IST; A3 edits it and sends one email).

### Search pipeline stages (details and evidence in `docs/search-growth/PROGRESS.md`)

- **S3 (#663), company facts on every company page:** parts 1 and 2 shipped. Left: from about 20 Dec 2026, run `backend/scripts/seo_audit.py` on 40 random company pages; done when at least 38 carry the facts block.
- **S5 (#665):** parts 1–9 and the F&O tool pages shipped. Left: the shorter shared link block, then re-run the audit against "no public page under 120 words of its own".
- **S10 (#678):** the MCP Registry entry, the crawler-visit counter, the OpenAI plugin package and the Markdown copies are live. Left: P6 part A3 (after #717 and #719) and part B again (after the founder's OpenAI identity check), then whatever their reports show.
- Not started: **S4 (#664)** real `lastmod`, IndexNow (can go first) and a sitemap index; **S6 (#666)** speed; **S9 (#677)** the browser extension on the new logo; **S11 (#679)** trust pages; **S7** launch readiness (#667–#675, ordered in `docs/launch-readiness/PROGRESS.md`); **S8** the founder's part.

## 6. Other sessions' work: do not pick up

- **#660** (Equity portfolio, part M, PR #1600) belongs to another session, and so do the members' UI tasks **#698, #709, #710, #714, #715, #716**.
- Before taking any task, read its latest workspace notes: a task another session is working on says so there.

## 7. Scheduled tasks on the old account (they stop if that account stops)

| Name | When | Fires into | What |
|---|---|---|---|
| Give P4 in the quiet window | once, 13 Dec 15:55 UTC (21:25 IST) | the old session itself | check `/api/jobs/status`, then give the founder P4 and the Bing Site Scan step |
| Check PR 1600 CI | once, 13 Dec 11:53 UTC | another session (#660) | merge PR #1600 when green, live checks for part M |
| Daily jobs health check | every 2 hours at :13 | another session | read `/api/jobs/status` and `/api/mf/status`; fix any failing job with tests (never pause, skip or weaken a job); team-only items under "FOR THE TEAM TO CHECK" |

If the old account stops, recreate the ones still wanted in the new account (the jobs health check is the important one), with the same instructions.

## 8. Left in the old container (gone when it ends; nothing to copy)

Local test databases, a local Docker engine and the worktrees of the merged branches. Every change is on GitHub: merged to `main`, or (for #712) on `claude/zdt-post-503`.

## 9. Starter message for the new session (paste as it is)

```
You are continuing the FinLit work of the Claude Code session of 12–13 Dec 2026. Read /CLAUDE.md, finlit-platform/CLAUDE.md,
finlit-platform/docs/MAINTAINER-MAP.md, then finlit-platform/docs/handover/SESSION-HANDOVER-2026-12-13.md, and follow them.
Decide, do not ask; one task per pull request; merge when every check is green; never call anything done before it is checked live.
First: check you can reach GitHub (gh api) and the workspace API; if the workspace is not reachable, tell me which network secret
the environment needs (never ask me to paste a secret into chat). Then: finish task #712 from section 5 (branch claude/zdt-post-503),
then rebuild and publish the browser-prompt page (section 3) and give me its link. When I paste a FINAL REPORT from the browser
extension, record it and fix what it shows, as section 3 describes.
```
