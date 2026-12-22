# Personal data at FinLit: the facts in the code (18 Dec 2026)

Workspace task #669 (launch pipeline L3), with the facts behind task #689. This is the inventory the two drafts are built from (`PRIVACY-DRAFT-2026-12.md`, `TERMS-DRAFT-2026-12.md`). Each fact has a number (F1, F2 …) that the drafts cite, and the place in the repository that shows it (`file:line`, paths from `finlit-platform/` unless they start with `.github/`). It describes the code on `main` at `ca14d2f` (18 Dec 2026) and the live site's version on that day (`/api/health` answered `dee922f`, which already carries the same `/legal/privacy` text).

What this inventory is not: a measurement of the live server. Settings that live only in the server's `.env.aws` (for example the Amazon SES region value, the AI engine the team has switched on today, `AUTO_VERIFY_EMAIL`) are named as settings, not as values, and are listed under "Not found in the code" where it matters. Task #689 asks for the live values to be read on the server before the notice goes live.

How it was made: two read-only searches of the whole repository (backend, site-api, frontend, deploy, workflows, docs), then a second look at every fact a draft sentence depends on. Nothing was sent anywhere; no member data was read.

## A. What is collected, and why

### Account (sign-up, sign-in)
- **F1.** Sign-up takes only: email, password, name (optional, at most 80 characters), mobile number (required) and the box that accepts the terms; any other field is refused. `backend/finlit/auth/routes.py:125-133`, insert at `routes.py:584`.
- **F2.** The account row (`users`) holds: id, email, name, password hash, role (member or admin), plan, plan end date, status, email-confirmed time, the admin's authenticator secret (encrypted), failed sign-in count and lock time, created, last sign-in and password-changed times (`backend/finlit/migrations/004_accounts.sql:2-20`); plus mobile (`138_user_mobile.sql:2`) and the plan's old name (`146_plans_410.sql:6`).
- **F3.** One account per email (compared in lower case) and one per mobile number; the mobile is stored as +91 and 10 digits. `004_accounts.sql:21`; `138_user_mobile.sql:1-3`; `backend/finlit/auth/crypto.py:145`. The mobile number is not checked by SMS: no SMS or OTP provider is in the code (searched for Twilio, MSG91, Fast2SMS, Textlocal, SNS).
- **F4.** The password is kept only as an argon2id hash (m = 19 MiB, t = 2, p = 1); an older hash is remade at the next sign-in. `crypto.py:16-24`; `routes.py:710-712`.
- **F5.** Email confirmation: a link valid 24 hours, stored only as a SHA-256 hash (`email_tokens`); sign-in is refused until the email is confirmed (unless the server setting `AUTO_VERIFY_EMAIL` is on). `004_accounts.sql:37-45`; `routes.py:600, 633, 688-689`; `crypto.py:96-97`; `backend/finlit/config.py:121`.
- **F6.** Password reset: a link valid 1 hour (stored as a hash) and a 6-digit code valid 15 minutes (only an HMAC of it, in Redis); five wrong codes cancel it. `routes.py:461-463, 509-510, 751-755, 816-829`.
- **F7.** Sign-in cookie: one cookie, `__Host-fl_session` (`fl_session` without HTTPS), HttpOnly, Secure on HTTPS, SameSite=Lax, holding a random token of which only a SHA-256 hash is stored. Members: 30 days at most, 7 days idle; administrators: until they sign out (task #914, 22 Dec 2026, the testing period: a 400-day cookie renewed when the site is opened; `ADMIN_STAY_SIGNED_IN=0` brings back 12 hours, 1 hour idle). `backend/finlit/auth/service.py:1, 25-26, 77-80`; `routes.py:535-536`; `config.py:165-178`.
- **F8.** Each session row keeps the internet address (first 64 characters) and the browser's user-agent (first 200 characters) from sign-in. `004_accounts.sql:23-34`; `service.py:90-91`; `routes.py:713`. A copy of the session is cached in Redis (`service.py:100, 162-173`).
- **F9.** A security log (`audit_events`) records account events (sign-up with a hash of the email, sign-in, failed sign-in, sign-out, password reset and change, authenticator on or off, plan requests, admin changes) with the time, the account id and the internet address (first 64 characters), not the user-agent; the app's database role can add to it but not delete from it. `004_accounts.sql:48-56, 92`; `service.py:187-190`; `routes.py:596, 617, 681, 716, 733, 761, 792, 844, 930, 986, 1004, 1176, 1237`.
- **F10.** Wrong-password counters are kept in Redis for 15 minutes, keyed by a hash of the email and the internet address. `routes.py:459-460, 466-468, 484`.
- **F11.** Administrators also use an authenticator app; its secret is stored encrypted (Fernet, key derived from the server's secret key). `crypto.py:100-110, 128-135`; `routes.py:963-964, 993-994`.
- **F12.** A plan request from the account page stores the plan, a note the member writes and its status (`plan_requests`). `004_accounts.sql:68-76`. Payments are not taken on the site: no payment provider is in the code (searched for Razorpay, Stripe, Cashfree, PayU); `frontend/src/pages/Legal.tsx:17, 28` say paid plans are not on sale yet.

### What a member saves
- **F13.** Watchlists, saved screens, preferences, the stock portfolio and the "invest list" are kept with the account (`user_state`). `004_accounts.sql:60-66`; `010_portfolio_and_mail.sql:2`; `120_invest_list.sql:4`; routes `routes.py:1047, 1078, 1090, 1147, 1158`. A holding row holds the symbol, quantity, buy price and date, a note, ISIN and the portfolio and broker names the member types; at most 500 rows and 10 portfolios. `routes.py:232-266`.
- **F14.** Mutual fund holdings (AMFI code, folio, units, amount invested, date) and ETF holdings are kept with the account. `079_mf_portfolio.sql:8-26`; `104_etf_portfolio.sql:8`; `112_etf_book.sql:9-25`.
- **F15.** Broker statements and CAS files are read in the browser, not uploaded: PDFs are read with pdf.js on the device ("the file and its password never leave the device"); only the rows the member keeps (ISIN, name, quantity, average price; for funds, the fund rows) are sent. `frontend/src/lib/holdingsPdf.ts:2, 12-13`; `holdingsFile.ts:1-5`; `dematCas.ts:12`; `frontend/src/pages/MfPortfolio.tsx:180`; `EtfPortfolio.tsx:115`; `components/PdfImport.tsx:134-135`. No upload handler exists in `backend/finlit` (searched for `UploadFile` and multipart).
- **F16.** Alerts (company, measure, condition, channels, note), notifications, baskets, compare sets, saved charts, DCF scenarios, follows and the other per-member tables are kept with the account. `011_alerts.sql:4-38`; `055_query_baskets.sql:9-22`; `217_basket_changes.sql:58-67`; and the tables listed in the search (`006`, `016`, `017`, `027`, `028`, `042`, `074`, `118`, `124`, `143`, `145`, `149`, `167`, `172`, `212`, `225`, `129` migrations), all deleted with the account (`ON DELETE CASCADE`).
- **F17.** The forum shows a public handle, never the email. `032_forum.sql:2-47`.
- **F18.** Without an account, a visitor's holdings and watchlist stay in the browser (`localStorage`), not on the server. `frontend/src/lib/portfolio.ts:11`; `watchlist.ts:19`.

### FinLit AI
- **F19.** A member's questions are remembered for later answers (`ai_question_memory`: the question up to 500 characters, up to 8 answer points, cited figures, topic) unless the member switches "Remember my FinLit AI questions" off; at most 200 rows per member and 180 days; the member can delete one or all. `135_ai_question_memory.sql:4-27`; `backend/finlit/ask/memory.py:30-31, 356-358, 389-390, 431, 459, 465`.
- **F20.** Whole conversations are kept only in the browser (the newest 30, about 400 KB). `frontend/src/lib/askChats.ts:1-11`.
- **F21.** Facts a member asks FinLit AI to remember (at most 30, 200 characters each) are kept and can be edited or deleted; actions FinLit AI proposes (add to a watchlist, set an alert, save a screen) and what the member did are kept 180 days. `276_ai_member_facts.sql:1-12`; `ask/facts.py:104-110`; `274_ask_actions.sql:1-14`; `ask/actions.py:38, 281`; `docs/STORAGE.md:130, 136`.
- **F22.** Thumbs up or down on an answer stores the rating, reason, the question (500 characters) and an excerpt of the answer (1,500 characters), with the account id, or for a visitor a daily salted hash of the internet address (never the address). `137_ai_feedback.sql:4-16`; `202_ai_feedback_reason.sql:3`; `backend/finlit/ai_feedback.py:45-52`.
- **F23.** Usage and cost counters: per member per month (`ai_usage`, `ai_summary_usage`) and per paid call (engine, model, tokens, cost, account id; no question text). `107_ai_usage.sql:4-10`; `114_ai_summary_usage.sql:4-10`; `194_ask_perplexity.sql:30-56`.

### Messages to the team
- **F24.** Contact form: name, email, phone, investment size, subject, message, time, kept in MongoDB Atlas (`contact_messages`) and emailed to the team through Resend. `site-api/backend/server.py:195-216, 4328-4342`; `site-api/backend/email_service.py:8-28`.
- **F25.** Service enquiry: name, email, phone, services, message, source, time, kept in MongoDB Atlas (`service_enquiries`) and emailed to the team. `server.py:236-260, 4377-4393`.
- **F26.** "Raise a Query" and "Share feedback": kind, page, category, rating, message, the email of a visitor (a member's account id instead), plan, kept in the database (`page_feedback`); a query is also emailed to the team. `097_page_feedback.sql:3-21`; `backend/finlit/page_feedback.py:46-54, 107-140`.
- **F27.** The feedback survey (`feedback`) keeps an email only when the person ticks that FinLit may contact them; "Notify me at launch" keeps the email and where it was given (`notify_signups`). `096_feedback.sql:2-12`; `backend/finlit/feedback.py:31-73`; `014_notify.sql:2-6`; `backend/finlit/notify.py:19-35`.
- **F28.** The main API forwards contact and enquiry forms to the site backend with the visitor's internet address and user-agent; cookies are not forwarded. `backend/finlit/siteproxy.py:6, 20, 64-66`.

### Mail
- **F29.** Account mails go through Resend: the address, subject and a plain-text body (sign-up confirmation with the name, reset link and code, "already a member", "mobile already linked"). `backend/finlit/auth/mailer.py:28-37`; `routes.py:577, 591, 601, 634, 759`.
- **F30.** Mails to many members and uploaded lists go through Amazon SES from contact@finlitventures.com, with a one-click unsubscribe; the mail list (`mail_contacts`) holds the email, name, where it came from, status and unsubscribe time; members are added with the source "FinLit members". `backend/finlit/mailer.py:1-13, 92-133, 144, 285-295, 378, 423, 507-510`; `139_mail.sql:4-37`.
- **F31.** Alert, digest, screen, basket and Mutual Fund Score mails are switched off today (`mailpolicy.ALERT_EMAILS = False`); they appear in the site's bell only. `backend/finlit/mailpolicy.py:1-6`. (Task #668, pull request #1778, gives them the one-click unsubscribe for when they are switched on.)

### Visits, cookies, errors
- **F32.** The site's own page counter uses no cookie and no identifier: the browser sends the page path, the referring site's name, `utm_source`, screen width and whether it is the first page; the server stores daily counts per page, source and device (`site_visits`: no address, no account). The internet address is used only for a rate limit held 61 seconds in Redis. `frontend/src/lib/visits.ts:1-25`; `148_site_visits.sql:1-12`; `backend/finlit/visits.py:9, 29, 97-98, 131`; `backend/finlit/security.py:144-154`.
- **F33.** Google Analytics 4 (`G-5LBVRHGNM0`) loads only after Accept on the cookie card; Consent Mode is denied by default; Google signals and ad personalisation are off; query strings are removed (campaign tags kept); no account id is sent; nothing is sent from the sign-in, account, admin and own-data pages; Global Privacy Control counts as Decline; Decline removes the `_ga` cookies; the choice is kept in the browser for a year. `frontend/src/lib/analytics.ts:1-32, 57-65, 89-99, 188-196, 229-237, 249-250`; `frontend/src/components/CookieBanner.tsx:15-25`. The live notice names the cookies, what Google receives and its 14-month setting (`Legal.tsx:26`).
- **F34.** The only cookie the server sets is the sign-in cookie (F7); the only `set_cookie` is `routes.py:535`. Other choices (theme, chats, guest holdings, the cookie choice) are in the browser's own storage. `frontend/src/lib/persist.ts:8`; `analytics.ts:14`.
- **F35.** Error reports from the browser carry the error message, stack (cut), page path without the query, kind, build, and the server adds the user-agent (120 characters); they go to the service log only, with no internet address. `backend/finlit/clienterrors.py:15-41`; `frontend/src/lib/resilience.ts:50-59`. No speed or Web Vitals beacon exists (searched `sendBeacon`, `PerformanceObserver`, web-vitals).
- **F36.** Service logs are kept 3 files of 10 MB per container (Docker), the system journal at most 200 MB; the app's access log is off. `deploy/aws/docker-compose.aws.yml:21-23`; `deploy/aws/deploy.sh:395`; `deploy/start.sh:101`.
- **F37.** Company logos are loaded by the visitor's browser from Logo.dev (`img.logo.dev`), so Logo.dev receives the visitor's internet address and the page as referrer. `frontend/src/lib/logoCdn.ts:2-7`; `backend/finlit/config.py:124-126`.

### The AI-assistant connector
- **F38.** The connector at `/mcp` answers FinLit's administrators only since 21 Dec 2026 (task #905), keeps no record of who asked what, keeps per-tool daily counts in Redis for 45 days and limits requests by internet address. `backend/finlit/mcp/server.py:1, 37, 123-130, 182`; `Legal.tsx:31`.

## B. Where it is stored

- **F39.** The site runs on one Amazon Web Services EC2 server in Sydney, Australia (ap-southeast-2), with Docker: the app, background jobs, PostgreSQL (TimescaleDB) and Redis on the same server; only the web server (Caddy) is reachable from outside. `docs/AWS-DEPLOY.md:10, 167`; `docs/MAINTAINER-MAP.md:215`; `deploy/aws/docker-compose.aws.yml:26-282`; `deploy/aws/README.md:38`. So account data is stored outside India. Moving to Mumbai is an open plan (`docs/launch-readiness/CHECKLIST.md:28, 86`).
- **F40.** Redis is a cache with no copy on disk (`--save '' --appendonly no`), password-protected, at most 256 MB. `deploy/aws/docker-compose.aws.yml:173`.
- **F41.** MongoDB Atlas (used by the site backend) holds the contact messages and service enquiries (F24, F25), the blog and its images, and the team's own Portfolio page report (`portfolio_state`, uploaded by an administrator; not member data). `site-api/backend/server.py:105-114, 485-492, 555-561, 4338, 4390`. Atlas keeps its own backups (`docs/AWS-DEPLOY.md:141`).
- **F42.** Every visit passes through Cloudflare's network (proxy, DNS, email routing for contact@), which sees the visitor's internet address; Cloudflare keeps only answers marked public and never for a signed-in request. `docs/MAINTAINER-MAP.md:203-213`; `deploy/aws/Caddyfile:11-14`; `frontend/src/content/site.ts:6`.
- **F43.** Database backups: a full copy every night (02:00 IST) and before an automatic deploy (one table of raw market data left out); on the server at most 14 copies and nothing older than 7 days; copied within the hour over SSH to a second server of FinLit's own, also AWS EC2 in Sydney, which keeps 14 days, checked by SHA-256. `deploy/aws/backup.sh:2-36`; `deploy/aws/backup-offsite.sh:6-18, 40, 61, 75-106`; `docs/STORAGE.md:14-20, 152-156`. No copy in another region yet (launch item L1; `docs/STORAGE.md:180`).
- **F44.** Backups are protected in transit (SSH) only: no encryption-at-rest step is in `backup.sh` or `backup-offsite.sh`, and no disk or database encryption setting was found. `docs/launch-readiness/PROGRESS.md:17, 38`.
- **F45.** The connection to the site is HTTPS (Let's Encrypt through Caddy; HSTS 30 days; Cloudflare "Full (strict)"); the server accepts web traffic only from Cloudflare and SSH only from AWS's own connect service; secrets are kept only in the server's environment file. `deploy/aws/README.md:39`; `deploy/aws/Caddyfile:40`; `docs/MAINTAINER-MAP.md:210-213`.

## C. Who else receives it (processors)

| # | Service | What it receives | Where shown |
|---|---|---|---|
| **F46** | Amazon Web Services | everything the site stores (F39, F43), and bulk mails (SES, F30) | F39, F43, F30; SES region in `docs/MAINTAINER-MAP.md:151` (Sydney) |
| **F47** | Cloudflare | every visit: address, page, browser (F42) | F42 |
| **F48** | MongoDB Atlas | contact and enquiry messages, blog (F41) | F41 |
| **F49** | Resend | account mails (F29); the team's copies of contact and enquiry messages (F24, F25); uptime alerts to the team | F29; `site-api/backend/email_service.py:8-28`; `docs/launch-readiness/PROGRESS.md:30` |
| **F50** | Anthropic, OpenAI, Perplexity (FinLit AI chat) | the member's question and what the answer needs from the account, for example holdings or watchlists when asked about them; the team chooses the engine, with a fallback | `backend/finlit/ask/engine.py:1-19, 464-475`; `ask/tools.py:44-80, 179-182`; `ask/mine.py:1-15` |
| **F51** | Anthropic (portfolio summary) | the member's portfolio, when the member asks for the AI summary of it | `backend/finlit/swot/api.py:95-113` |
| **F52** | Groq | questions members ask on the Global Desk | `backend/finlit/ai/providers.py:20-30, 56-57, 92-95`; `backend/finlit/world/register_data.py:925-932` |
| **F53** | Google Gemini, Cloudflare Workers AI, SambaNova, OpenRouter | public text only (filings, transcripts, news), never a member's text | `providers.py:1-10, 58-71`; `config.py:132-133` |
| **F54** | Google Analytics | only after Accept (F33) | F33 |
| **F55** | Logo.dev | the visitor's address and the page, when a logo loads (F37) | F37 |
| **F56** | GitHub (Actions) | market data only, for three offloaded calculations; a check stops any step that could print rows | `.github/workflows/offload-*.yml`; `backend/finlit/world/offload/tasks.py:68-97, 286-290`; `offload/__init__.py:1-20` |

- **F57.** OpenAI and Perplexity are called with `store=False` (do not keep the request), but for Perplexity that setting is in the list dropped and retried when the service refuses it, so it is not always sent. No retention setting is sent to Anthropic in the code. Groq is described in the code as not keeping requests by default, with zero data retention switched on. `ask/openai_engine.py:10, 209, 336`; `ask/perplexity_engine.py:15-20, 60`; `providers.py:67-68`; `world/register_data.py:932`.
- **F58.** Market-data sources (FinEdge, Dhan, Upstox, AMFI, NSE, BSE and others) are called by the server and receive no personal data. `docs/MAINTAINER-MAP.md:137-151`.
- **F59.** No web-push service: alerts reach the browser only while the site is open. `frontend/src/lib/alerts.ts:265-271`.

## D. How long it is kept

| Data | Kept | Where shown |
|---|---|---|
| Account and everything saved with it | until the member deletes the account | F60 |
| Unconfirmed accounts with nothing on them | 7 days | `backend/finlit/store.py:1291-1294`; `auth/service.py:193-220` |
| Sessions | 30 days at most (members); until sign-out (admins, task #914, testing period); removed at sign-out | F7 |
| Reset code, wrong-password counters | 15 minutes | F6, F10 |
| FinLit AI remembered questions | 180 days, at most 200 | F19 |
| FinLit AI proposed actions | 180 days | F21 |
| Page-counter rate limit (address) | 61 seconds | F32 |
| Connector counts | 45 days (no address) | F38 |
| Service logs | 3 × 10 MB per container (days, not months) | F36 |
| Backups | 7 days on the server, 14 days on the second server | F43 |
| Google Analytics | 14 months (Google's setting); cookies a year | F33 |
| Security log, feedback, queries, contact and enquiry messages, launch sign-ups, mail list, usage and cost counters, AI feedback | **no deletion rule found** | see "Not found in the code" |

## E. What a member can do

- **F60.** Delete the account: Account page, with the password (administrators are removed by another administrator). It deletes the account row, and with it the sessions, saved state, holdings, alerts, notifications, baskets, AI memory, facts and actions and the other per-member tables (F16). The security log keeps only a short hash of the account id for the deletion. `backend/finlit/auth/routes.py:1008-1025`; `frontend/src/pages/Account.tsx:149-156`; `frontend/src/lib/account.ts:30`.
- **F61.** What account deletion does **not** remove today: the member's row on the mail list and its sends (no link to the account), "Raise a Query" messages and their email (account id set to empty), the AI cost log rows (account id set to empty), the feedback survey and launch sign-ups, older security-log rows (they keep the account id and internet address), the contact and enquiry messages in MongoDB Atlas, and copies already in backups (until they age out, F43). `097_page_feedback.sql:13`; `194_ask_perplexity.sql:43`; `139_mail.sql`; `004_accounts.sql:48-56`.
- **F62.** Other controls: see and edit the name and mobile (`routes.py:873-906`); sign out other sessions (`routes.py:942-957`); delete remembered AI questions and facts (F19, F21); turn AI memory off (F19); clear notifications (`backend/finlit/alertapi.py:315-318`); unsubscribe from mail (F30); change the cookie choice (F33).
- **F63.** No account-wide data export exists (searched for "export my data", "download my data", `me/export`); only per-page CSV downloads on tool pages.

## F. Contacts and incidents

- **F64.** The contact address on the site is contact@finlitventures.com (Cloudflare email routing); the live notice tells people to write there to use their rights. `frontend/src/content/site.ts:6`; `Legal.tsx:34`.
- **F65.** No grievance officer page or person, and no security@ or grievance@ address yet. `docs/launch-readiness/CHECKLIST.md:26, 41, 101`.
- **F66.** No incident or breach plan yet (launch item L4, task #670: CERT-In within 6 hours, DPDP from May 2027). `CHECKLIST.md:78`; `docs/launch-readiness/PROGRESS.md:63`.
- **F67.** No age check or children's rule in sign-up (F1 lists every field taken).

## Not found in the code (the founder or the server must answer)

1. The legal entity name, registered address, CIN or GSTIN (`CHECKLIST.md:42`), and who the grievance officer is (F65).
2. The live values of server-only settings: the Amazon SES region (the docs say Sydney), whether `AUTO_VERIFY_EMAIL` is on, which AI engine and fallback the team has switched on today (task #689 asks for these to be read on the live server).
3. The MongoDB Atlas region (not in any doc or config in the repository).
4. Any encryption at rest of the server's disk, the database or the backups (F44).
5. A deletion rule for: the security log, feedback, page queries, contact and enquiry messages, launch sign-ups, the mail list, AI feedback and the usage and cost counters (section D).
6. An account-wide data export (F63).
7. An age limit or a parental-consent step (F67).
8. A data-processing agreement or each provider's own retention terms (Anthropic's in particular, F57): these are outside the code.
9. The refund and cancellation terms, the plan prices with GST, renewal and governing courts for the terms (`CHECKLIST.md:25, 37, 40`): prices exist only in `frontend/src/landing/goliveData.js` and are not repeated here.

## Gaps between the live notice and the code (for task #689)

The live `/legal/privacy` (`frontend/src/pages/Legal.tsx:22-35`) already names AWS in Sydney behind Cloudflare, MongoDB Atlas, Resend and SES, and Anthropic, OpenAI, Perplexity and Groq. What it does not say, measured against the facts above:
- the portfolio AI summary sends the portfolio to Anthropic (F51), not only "the AI chat";
- Logo.dev receives the visitor's address (F37, F55), and GitHub receives market data only (F56);
- the mobile number at sign-up and its one-account rule (F1, F3), the security log with the internet address (F9), and the per-member AI memory and how to switch it off (F19);
- that account deletion leaves the items in F61, and that there is no export (F63), while "Your rights" offers export;
- "Retention" is general; section D has the real periods and the gaps;
- backups: encrypted in transit only (F44); the notice says "over an encrypted connection", which is accurate, and claims nothing more.
