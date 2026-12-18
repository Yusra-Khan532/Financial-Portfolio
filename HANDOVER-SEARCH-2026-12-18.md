# Handover: FinLit search coordinator, 18 Dec 2026, about 18:45 IST

Paste this file's path into the new session and say: "Read this handover and continue as the search coordinator."

## Who you are, what the user wants
- You coordinate FinLit's search work (SEO, AEO, GEO, AIO, AXO, SXO) and the launch items L2–L9, in repo Yusra-Khan532/Financial-Portfolio (app under finlit-platform/).
- The user's words, 18 Dec: "is everything done? If not, continue... queue everything so nothing is forgotten" and "make multiple sub chats... work in parallel... at the best level."
- Never ask the user; decide. One task per PR. Merge only when green, and only in the quiet window 21:30–23:00 IST, after the server health check.
- Browser prompts go to the user as ONE fenced code block each, nothing else mixed in.

## The master list
- `finlit-platform/docs/search-growth/QUEUE.md`, on branch `claude/search-queue-783` (worktree /home/user/wt-783), PR #1758. Every item has a status, owner and next step. Keep it current.
- Browser-prompt records: `docs/search-growth/BROWSER-PROMPTS-2026-12.md`, on branch `claude/records-1712` (worktree /home/user/wt-rec2), PR #1679.
  - After each change, rebuild: `python3 finlit-platform/docs/search-growth/prompt-page/build.py finlit-platform/docs/search-growth/BROWSER-PROMPTS-2026-12.md <scratch>/finlit-browser-prompts.html`
  - Then republish it to https://claude.ai/artifact/Fh2kNyJAHxfh4HUQwdP5Ah (now version 41).
- AI panel counts: `docs/search-growth/AI-PANEL.md`. P9 was closed for December on 18 Dec, with Copilot at Q1–20.

## Six worker sessions (tag search-worker; this session is their parent)
Message them with the send_message tool. They do not merge; they message the coordinator per PR when it is green.
| Worker | Session | Done / now |
|---|---|---|
| 1 | session_01RdUi2nuK33QvCNNRUCEzrZ | #677 PR #1763; #672 PRs #1786 and #1801; now #849, old-logo site pictures |
| 2 | session_01RdUi2mwuXU5qb9xrZ5KLmG | #679 PR #1768; now #847, Terms provider wording and the Global Desk "two vs one working day" |
| 3 | session_01RdUi2ogmWFr4dntazXJPFp | #666 PRs #1773, #1792, #1819 (CSS split, stacked on #1773) |
| 4 | session_01RdUi2oXmn6MKYTD2bSTJJ2 | #786 PRs #1762, #1771; #668 PR #1778; #669 PR #1828 (privacy and terms DRAFTS; asked to re-run a flaky test_auth.py:831 job in run 50281508047) |
| 5 | session_01RdUi2ovJbfSHXVXHoZjUh9 | #788 PR #1759; #787 PR #1767; #675 PR #1780; #836 PR #1843; #837 PR #1847; the llms.txt line for the data story after #1736 and #1767 merge (wait for your word) |
| 6 | session_01RdUi2mwN38Wu8gNHmdDVhg | #706 PR #1760; #671 stack #1784, #1795, #1797, #1799, #1806, #1811; #670 PR #1812 (incident plan) |

## Scheduled tasks
- trig_01GBdFUb5XZS4XDa6aL7Y51A: hourly worker check (cron "8 * * * *"). It fires into the OLD session. In the new session, re-create it there and disable the old one with update_trigger enabled=false.
- trig_01Jce37pRPbhN9UvXvDZm29T: tonight's window, 15:55 UTC (21:25 IST), also bound to the old session. Re-create it or run the window yourself.
- trig_0148Yk7khUA6NtMWzYKvTNB7: 20 Dec, S3 re-measure.
- trig_01WpNDR65H8zFQDnnGRwJiZx: 25 Dec, outreach.
- trig_01MvAGakrxBgiFiVnyf1zCdP: 4 Jan 2027, P12 monthly check.

## Tonight's window (21:30–23:00 IST), in order
0. Health check first. The server was short of memory today, and auto-deploys are killed after 45 min during pg_dump (reported on #720; deploy work belongs to another session). If it is unhealthy or the last auto-deploy was cut off, move every merge to 19 Dec, same window.
1. #1619 (IndexNow) + #1622 + #1679 + #1758.
2. #1677, #1620, #1708, #1709, #1713, #1735, #1736.
3. Worker PRs, green as of 18:38 IST unless marked:
   - #1759, #1760, #1762, then #1771, #1763, #1767, #1768, #1778, #1780, #1786, #1792, #1801;
   - #1773, then #1819; #1812: both were green except the gate job;
   - the #671 stack, in order #1784, #1795, #1797, #1799, #1806, #1811; retarget each to main after the one before merges;
   - #1866 (test-only fix for the #1828 flake at test_auth.py:831: the 6-digit code was found inside the 64-hex HMAC by chance; worker 4), then #1828 after its re-run;
   - #1843, and #1847 after #1780: still in CI.
   - The "backend" gate job often sits queued. Merge when the 4 shards and every other check are green.
- Merge: `gh api -X PUT repos/Yusra-Khan532/Financial-Portfolio/pulls/N/merge -f merge_method=squash -f sha=<head>`. Then check each live with single requests, then write the workspace done note: `<what changed> | <where> | <PR link> | <how to check>`.

### Live checks per PR (from the workers)
- #1760 (#706) app host 301 — after deploy, single requests
- 301 -> https://finlitventures.com/... : curl -sI https://app.finlitventures.com/ ; curl -sI 'https://app.finlitventures.com/stocks/TCS?x=1' ; curl -sI https://app.finlitventures.com/plans
- no redirect: /api/health 200 ; /mcp GET 405 ; /.well-known/mcp.json 200 ; /sw.js 200
- undo: revert commit (deploy.sh reloads Caddy)
- #1762 (#786 p1): /glossary/return-on-equity-roe block after "Worked example"; /api/glossary/return-on-equity-roe/examples; .md copy; /glossary/loan-spread no block. Merge before #1771.
- #1759 (#788): docs only; then give P5-I to the user.
- #671 stacked: merge #1784 -> #1795 -> #1797 -> #1799 -> #1806 -> #1811, retarget each to main after the previous merges
- #1763 (#677): /extension/finlit-extension.zip ~146 KB, manifest version 1.6.0; then give P7 (P7-CHROME-STORE.md) to the user
- #1786 (#672 p1): POST /api/vitals no Origin -> 204; Console > Visitors > 'Page speed for real visitors'
- #1771 (#786 p2) after #1762: /learn/paths, /learn/paths/financial-ratios; /glossary "Learning paths" link; /glossary/return-on-equity-roe "Learning path: Financial ratios, step 3 of 14"; sitemap has 6; /learn/paths/not-a-path 404
- #1778 (#668): /unsubscribe?t=x shows "account mails still arrive" wording (member mails off: ALERT_EMAILS False)
- Note: gate job "backend" (needs shards) often stays queued; merge when all 4 shards + others green
- #1780 (#675): after first night, Console > Data health > 'Data checks (L9)'; /api/jobs/status lists data-checks
- #1792 (#666 p2): curl -sI 'https://finlitventures.com/api/batch/stocks/TCS/sections?names=events,financials,ownership' -> cache-control public, max-age=60; /stocks/TCS looks the same; (one phone run only, no loops)
- #666 order: #1773 then #1819 (stacked); #1792 independent
- #1843 (#836): in window run 'docker compose exec app python scripts/bonus_factor_836.py' (read-only, one SELECT) and record the affected list; #1847 (#837) after #1780
- #1767 (#787): open /research/data/debt-free-listed-companies-india-december-2026 once (stores figures), then .csv at /api/data-stories/<slug>.csv, .md copy, /research/data lists it; sitemap (1 h cache). Then tell worker 5 to do the llms.txt line (after #1736). Then give the founder the press pitch (in PR body).
- #1768 (#679): /editorial-policy, /corrections, /data-sources 200 with own title+canonical; /data-sources.md; sitemap lists them; home JSON-LD publishingPrinciples+correctionsPolicy; footer/About/methodology links; then seo_audit after-measure
- #1801 (#672 p2): Console > Monitoring 'Errors today'; /api/jobs/status lists errors-mail; mail after 23:45 IST

### After the window, give the user (one fenced block each)
- P6 part A4: re-sync FinLit's MCP tool in Claude and self-test "TCS latest quarter". The founder publishes the Claude directory listing only after A4 works.
- Search Console: request indexing for /etfs/NIFTYBEES; Test live URL on /stocks/539149; "Validate fix" on the Soft 404 and Server error (5xx) reasons.
- P5-I (Product Hunt, in producthunt/LAUNCH.md) after #1759 merges.
- P7 (Chrome Web Store, P7-CHROME-STORE.md) after #1763 is live.
- The data story press pitch (in the #1767 PR body), once the live figures exist.

## Waiting for the founder
P10-E part C (ValuePickr); P4-C DNSSEC; P6 part B (ChatGPT apps); S8 team facts (#784); company identity (CIN, address); M3 comparison pages (#785: an OK and a lawyer's read); the lawyer's read of the #1828 drafts (#689); the Mumbai move; who posts and pitches. Copilot panel from January: the founder switches Copilot personalization off first.

## Rules (verbatim, still in force)
- Describe, never advise (no buy, sell, hold, target, "best"). No real member data anywhere. Secrets only in the server's /opt/finlit/.env.aws or dashboards. No model names in commits or code.
- Commits end with "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" plus a Claude-Session line. PR bodies end with the Claude Code line plus the session link.
- Never call a task done before the live check. Never push with a failing or skipped test. Never drop a point. Change nothing outside the task.
- Servers and data: measure first; disruptive steps only in 21:30–23:00 IST; never delete or overwrite data without a verified copy; if anything is unexpected, stop and report.
- Never take tasks other sessions hold: #542, #646, #655, #659, #660, #698, #709–#716, #722–#753, #754, #759–#782; deploy work (fix/deploy-*).
- Keep out of the repo: the founder's Google Sheet URLs, personal names other than "Nishant Jain" (the founder; already on main), personal emails and profile links, gradenext.com, the X birth date, GitHub usernames, server IPs and SSH details.
- GitHub: only `gh api` REST (no gh pr, gh issue or GraphQL). Page with per_page=100&page=N. Re-run failed jobs with .../actions/runs/{id}/rerun-failed-jobs.
- Workspace: https://workspace.finlitventures.com/api, header `x-member-id: 5`, curl -m 60.
- Live site: only a few single requests; never POST-loop /mcp.
