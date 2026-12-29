# Launch readiness: progress (keep up to date every session)

*The founder's checklist of 27 Nov 2026 is `CHECKLIST.md` in this folder, word for word: everything a serious financial website needs for launch beyond SEO (SEO, AEO and GEO are in `docs/search-growth/`). Every session that works on launch readiness reads `CHECKLIST.md` and this file first. Do one item at a time, start to finish, each in its own pull request, with full focus (the founder's words: "this should be done with the full focus and clarity"). Update this file in the same pull request, and never end a session without updating it.*

*Rules that still apply to every item:*
- *`finlit-platform/CLAUDE.md`: decide, don't ask; describe, never advise; jobs never stop; secrets only in `/opt/finlit/.env.aws`.*
- *Prove each item on the live site before calling it done.*
- *Before building an item, check its line against the live site and the code: some lines may already be partly done (see "Checked against the repository" below). Never redo or undo work that exists.*

## Checked against the repository (27 Nov 2026, before any change)
These lines of CHECKLIST.md need re-checking first, because the repository or `docs/MAINTAINER-MAP.md` says something different. The founder's checklist is kept as written; the facts go here.
- **"Lock the origin to Cloudflare" (section 2):** MAINTAINER-MAP section 5 says that since 24 Nov 2026 the EC2 security group accepts ports 80/443 only from Cloudflare's 15 IPv4 ranges. To check: a direct request to the server's IP should time out.
- **"House rule: Everything stays free" (section 10):** The plans on the live site (task #410, confirmed by the owner 27 Nov 2026) are Free, Mutual Fund + ETF, Equity Portfolio, Gold and Platinum, with prices in `frontend/src/landing/goliveData.js`. There is no Silver plan, and FinLit IQ is retired: FinLit Prism is the only company score. Payments are not live yet. The SEBI question (section 0, item 1) still stands before any paid plan is charged.
- **Uptime monitoring (section 3):** `deploy/aws/gatus/` and `deploy/aws/uptime-kuma/` exist. To check: are they running, and do their alerts reach the founder's phone?
- **Backups (section 3):** `deploy/aws/backup.sh` (nightly, kept on the server) and `test-backup-prune.sh` exist. The offsite copy is the missing part.
- **favicon.ico (section 8):** `frontend/public` has `favicon-16.png` and `favicon-32.png`, but no `favicon.ico`.
- **Privacy notice out of date (found 27 Nov 2026, `frontend/src/pages/Legal.tsx`):** "Who sees it" names hosting on Render, Neon and MongoDB Atlas, and "Where it is stored" says "mainly in Singapore". The site now runs on AWS EC2 in Sydney behind Cloudflare (MAINTAINER-MAP section 5). The legal text is left for the lawyer review of the privacy notice (section 1); only the "Counting visits" section was added with the counter. **Facts corrected 13 Dec 2026 (task #700):** the two sections now name Amazon Web Services in Sydney, Cloudflare, MongoDB Atlas (blog content and form messages), Resend and Amazon SES, and say the backups are copied over an encrypted connection to a second AWS server in Sydney (not that they are encrypted); `backend/tests/test_privacy_hosting_700.py` pins each to the code. The lawyer review of the wording is still open.
- **Tab icon / favicon (section 8; task #400 belongs to another session):** the live icons are the new logo since #973. At tab size they show its "L + chart bars" part. `/favicon.ico` still returns 404. Owner asked about the tab icon on 27 Nov 2026; any change goes as a note on task #400.
- **Analytics (section 7):** the owner chose "both, in two steps" (27 Nov 2026): step 1, FinLit's own cookie-free counter (built; see search-growth PROGRESS, Phase 0); step 2, GA4 only after consent (built 13 Dec 2026, task #685: the cookie card, GA4 after Accept, the CSP opening and the privacy notice's Google Analytics section; checklist sections 1 and 7).
- **Cloudflare Web Analytics, refused by the CSP (found 17 Dec 2026, decided 18 Dec 2026):** Cloudflare's "automatic setup" of Web Analytics is on for finlitventures.com, so Cloudflare's edge adds `static.cloudflareinsights.com/beacon.min.js` (with a `data-cf-beacon` token) to the end of every page a browser receives; it is not in `index.html` and curl without browser headers does not get it. The CSP (`backend/finlit/web.py`) refuses it, so every page logs a console error and the beacon collects nothing. **Decision: switch it off in Cloudflare, do not open the CSP for it.** The owner's analytics choice above is FinLit's own counter plus GA4 after consent; Cloudflare's beacon is a third service outside that choice, would run even after "Decline", and is not in the privacy notice. Not done in code either: `Cache-Control: public, no-transform` stops the injection (Cloudflare's docs) but would mark every page `public` (the 11 Dec caching rule) and turn off Cloudflare's other page features. **Owner step:** Cloudflare dashboard > Web Analytics > finlitventures.com > Manage site > automatic setup: Disable. Check: a browser on any page shows no `cloudflareinsights` request and no CSP error. **Done 18 Dec 2026** (owner, in the Cloudflare dashboard: Web Analytics > finlitventures.com row > "..." > Manage site > Real User Measurements (RUM): "Disable", saved with "Update"; it was "Enable, excluding visitor data in the EU (EEA, GB, CH)"; the other site, getsteadycog.com, untouched). Checked the same morning: `/` and `/stocks/TCS` return no `cloudflareinsights` in their HTML, and a browser makes 0 beacon requests and logs 0 CSP errors. If the owner wants it instead, that is a new decision: script-src `https://static.cloudflareinsights.com`, connect-src `'self'` (it reports to `/cdn-cgi/rum`), the privacy notice, and the consent question.
- **Analytics (section 7), as first noted:** the same decision as `docs/search-growth/FOUNDER-STEPS.md` step 3 (recommended: FinLit's own cookie-free counter). Decide it once for both.
- **Mumbai move (sections 0 and 4):** shared with the search-growth plan (Phase 4). One plan document covers both.

## Re-checked on 12 Dec 2026 (live `9693252` and `main`; asked by Pranjal Jain with the search re-audit, `docs/search-growth/AUDIT-2026-12-12.md`)
**Done since 27 Nov, recorded now:**
- `/favicon.ico` answers 200 (#1044, 28 Nov).
- The FAQ page `/faq` answers 200. Whether it covers the "top 20" questions was not checked.
- The feedback tab ("Raise a Query" and "Share feedback") is on every page (#1414). Queries are e-mailed; feedback is stored.
- `pip-audit`, `npm audit`, `bandit` and `gitleaks` (over the full history) run on every change in `.github/workflows/platform-security.yml`. Only the OWASP ZAP scan is missing.
- Gatus is running (5 checks, `/api/status/public`), and it e-mails through Resend.
- The origin is locked to Cloudflare: a direct request to the server's IP times out.
- The domain has transfer and update locks (RDAP); it expires on 15 Aug 2027. Auto-renew is not visible from outside.

**Corrections to the lines below:**
- **Backups are not yet in another region.** The off-server copy (#1465) goes to a server reached on a private address (`BACKUP_REMOTE=ubuntu@10.0.0.x:…`), so it is in the same AWS network and region (Sydney) as the live server. That protects against losing the server or its disk, but not the region. A copy in another region and the monthly restore test are still missing.
- **The privacy notice states things that are no longer true** (`frontend/src/pages/Legal.tsx` lines 22–23):
  - it names Render, Neon and MongoDB Atlas and "mainly in Singapore" (the site runs on AWS in Sydney behind Cloudflare);
  - it says "the backups we take ourselves are encrypted", but `deploy/aws/backup*.sh` has no encryption step.
  These go to the lawyer with the DPDP draft. Until then, the facts must not be overstated.
  Corrected 13 Dec 2026 (task #700, see the bullet above); the wording still goes to the lawyer with the DPDP draft.
- **One-click unsubscribe:** the mails sent through `finlit/mailer.py` carry both headers. Five member mails sent through `auth/mailer.py` have neither:
  - digest;
  - alert engine;
  - screens;
  - basket log;
  - the MF score history mail.
- **Uptime:** the outside check `platform-uptime.yml` is set for every 5 minutes, but it ran 17 times between 5 and 12 Dec (GitHub throttles scheduled runs). No alert reaches a phone yet.
- **Job alert mails:** the owner said no on 19 Nov (`jobs/alerts.py`), because Resend allowed about 100 mails a day. SES now allows 50,000 a day, so the question is whether to change that decision.
- **New since 27 Nov, which this checklist must now cover:**
  - the new public pages (Learn, News Journal, Global Desk sources and methodology, blog, calculators): accessibility, legal review and edge-cache decisions;
  - the new mail types (basket alerts, the Console "Personal note", Global Desk alerts and digests);
  - the GitHub "offload" workflows and the backup server as processors and locations in the privacy notice;
  - the backup server itself: 2-step login, a place on the owner list, disk alerts;
  - the data licence moving from FinEdge (ends 20 Dec 2026) to the FinLit Data platform's own sources.
- **Soft 404s:** `/legal/<anything>` answers 200 with "We cannot find that page". So `/legal/refund` looks present to a quick check, but there is no refund page. Fixed in search stage S2.

## Pipeline (12 Dec 2026): the Claude items in this order, one task and one pull request each
- [ ] L1 (workspace task #667). Backups in another region:
  - the upload code (an S3 bucket in another region with versioning, or a second server in another region), switched off until the founder's bucket and key exist;
  - plus the monthly restore-test script (newest dump into a scratch database, row counts compared, the result in the admin console).
  - **Built, both switched off (22 Dec 2026, pull request "Task #667").** Nothing was changed on any server.
    - Upload: `deploy/aws/backup-region.sh` and `s3_put.py`. One dump a night, checksum confirmed there, no deletes. It works with AWS S3 and with any S3-compatible provider (`BACKUP_S3_ENDPOINT`); another provider is preferred, because a bucket in the same AWS account is lost with that account. Off until the `BACKUP_S3_` settings exist.
    - Restore test: `deploy/aws/restore-test.sh`. Once a month in the quiet gap, one table at a time, so it needs disk for the largest table only and stayed under 70 MB of memory on a live-size dump (`docs/STORAGE.md`, "Backups"). Off until `RESTORE_TEST=on`.
    - Console > Storage, "Are the backups good?", shows both.
    - Optional encryption before the upload (`BACKUP_S3_PUBKEY`, one or two public keys; encrypted or not sent at all).
  - **Still open, before the box is ticked:** who holds the private keys, if the copies are encrypted; the owner's bucket, versioning, lifecycle rule and key; the privacy notice naming the new place before the first upload; the first upload and the first passed restore test seen on the live server.
- [ ] L2 (workspace task #668). One-click unsubscribe (`List-Unsubscribe` + `List-Unsubscribe-Post`) on the five member mails sent through `auth/mailer.py`, and a test that every non-transactional mail carries them.
  - **In review (18 Dec 2026, pull request "Task #668").** Measured first, every place the backend sends mail: account mails (sign-up, reset code and link, "already a member", "mobile already linked", `auth/routes.py`) and the team's own "Raise a Query" notice (`page_feedback.py`) carry no unsubscribe; the Console's mails (`mailer.py`) and the world alerts already carried both headers; the job and data-health notices are bell only. The five member mails (weekly digest, rule alerts through `alertengine.deliver`, which also carries the rotation, target and P&L flag alerts, saved screens, basket alerts, Mutual Fund Score alerts) now go through `finlit/member_mail.py`, which reuses `mailer.py`'s scheme (the member's `mail_contacts` row, its signed token, `POST /api/mail/unsubscribe`, `mailer.unsubscribe_headers`): both headers through Resend's `headers`, a footer "why you get this / Unsubscribe: <link>" with what it stops, and never a mail to an unsubscribed address. What a click turns off follows what `mailer.py` records: the address, so every mail that is not an account mail. The `/unsubscribe` page now says account mails still arrive. Note: `mailpolicy.ALERT_EMAILS` is off (owner, 19 Nov 2026), so these five are not sent today; this is what they carry when it is on. Guard: `tests/test_unsubscribe_668.py` (each mail's headers and footer, the one-click POST on a real database stops the next mail, account mails carry none, and no `mailer.send` in `finlit/` bypasses `member_mail` except the account mails and the team's notice).
- [ ] L3 (workspace task #669). Drafts for the lawyer: the privacy notice in DPDP shape and with today's facts (hosting, locations, processors, encryption), and the terms with the paid-plan terms. The live text changes only after the lawyer's read.
  - **Drafts in review (18 Dec 2026, pull request "Task #669"), docs only; the live /legal pages are unchanged.**
    - `DATA-FACTS-2026-12.md`: every kind of personal data, where it is stored, how long it is kept, who receives it, and what a member can do, as 67 numbered facts, each with `file:line`. It also lists what is not in the code.
    - `PRIVACY-DRAFT-2026-12.md`: in DPDP Act 2023 shape (notice, purpose, consent and withdrawal, rights, grievance, children, transfer outside India, breach). Each sentence cites its fact.
    - `TERMS-DRAFT-2026-12.md`: with the paid-plan terms. Prices are not copied; it points to /plans.
    - Both are marked "DRAFT for the lawyer's review; not live". The founder's facts are placeholders, and the choices are "DECIDE:" lines.
    - Found while measuring (for the founder and #689):
      - account deletion leaves the mail-list row, page queries, feedback, older security-log rows and the Atlas form messages;
      - there is no data export;
      - several stores have no deletion rule;
      - there is no age check;
      - backups are encrypted in transit only;
      - Logo.dev and the portfolio AI summary (Anthropic) are missing from the live notice;
      - the live terms name FinEdge, whose feed ends on 20 Dec.
    - The live notice already says AWS Sydney behind Cloudflare and names Anthropic, OpenAI, Perplexity and Groq (deployed version `dee922f`), so the old Render/Neon wording is gone.
- [ ] L4 (workspace task #670). Two plan documents: the incident plan (one page: CERT-In within 6 hours, DPDP from May 2027) and the Mumbai migration plan (zero downtime, Sydney kept 1 week; also logs kept 180 days in India).
  - Incident plan: written 18 Dec 2026, `INCIDENT-PLAN.md`:
    - who is told; the first 15 minutes; the standard moves with the repository's own commands; restoring a backup and checking it first; the security steps (CERT-In within 6 hours, DPDP from May 2027); telling members; the incident note template;
    - its Gaps: no written status message or banner, no on-call or phone alert, logs a few days only, no restore test, backups in one region, no "end every session" command, no grievance page, CERT-In filing details, clock sync;
    - `backend/tests/test_incident_plan_670.py` keeps its commands, files and addresses true.
  - Mumbai: the decision page is written (22 Dec 2026), `MUMBAI-MOVE.md`: gain, cost, steps, risks and the way back. Nothing is started; the owner decides whether and when. The 180-day logs do not need the move.
- [ ] L5 (workspace task #671). Accessibility: axe-core on the 15 main pages (light and dark, desktop and phone), with the findings fixed, one pull request per page group.
  - Part 1 (18 Dec 2026): the audit tool `frontend/e2e/axe_audit.mjs` (`npm run axe`; axe-core 4.14.1 in Playwright's Chromium, WCAG 2.0/2.1/2.2 A and AA plus best practices, no rule off) against a local demo build (`VITE_DEMO=1`) and, for the sign-in page, a normal build with `/api` mocked as a signed-out visitor; never the live site. The measured "before" is `A11Y-AXE-2026-12-18.md`. CI guard: the `accessibility` job in `.github/workflows/platform-frontend.yml` fails on a serious or critical finding not listed for that page in `frontend/e2e/axe-baseline.json` (the sign-in page is clean, so any finding there fails).
  - Before (distinct failing rules, critical/serious): every shell page has `label-content-name-mismatch` (header search, the `fl-cue` link, footer social links); home also `aria-required-children`, `aria-allowed-attr`, `nested-interactive`; plans `aria-required-children`; SIP calculator `aria-valid-attr-value`, `scrollable-region-focusable` (phone); screener and fund `nested-interactive`; fund `color-contrast` (4.46:1, light). Moderate: `region` (the demo bar only), `heading-order` on 6 pages, `landmark-unique` on the fund page.
  - Part 2 (18 Dec 2026): the shared shell. The header search has no aria-label any more, so its name is its visible words, which change with the width; in the icon-only state the word "Search" is hidden visually but kept as the name. The footer's social links are named "Follow on LinkedIn: FinLit Ventures (opens in a new tab)", and the phone menu's search is named by its words. After: no serious or critical finding on 9 of the 15 pages (ETF, glossary term, Learn, News Journal, Global Desk, calculators, About, Contact, sign-in); the header and footer are pixel-identical before and after in all 4 views.
  - Part 3 (18 Dec 2026): the SIP calculator. The "Change" link names `#sipOpts` in `aria-controls` only while that panel exists, and says with `aria-expanded` whether it is open; the year-by-year table's scroll box is a named region a keyboard can reach (`tabIndex=0`, the site's pattern). After: SIP calculator and the calculators page clean, 10 of 15 pages.
  - Part 4 (18 Dec 2026): home and plans (`landing/golive.js`). The plan comparison (`.lq-t`) was `role="table"` with no rows or cells (it is a grid of disclosure buttons), so it is now a named region; the score boxes' pinned highlight is `aria-current` (aria-pressed is not allowed on a list item). After: plans clean (11 of 15 pages). Home keeps two serious findings for their own step: `nested-interactive` (the "Video" badge is a focusable control inside each tool button; a fix moves it out of the button or adds a video link to the tool's detail, a visible change to agree first) and `label-content-name-mismatch` on `.fl-cue` (`landing/GoLiveMarkup.tsx`, which open PRs #1709 and #1773 change).
  - Part 5 (18 Dec 2026): company, screener and fund pages. Company: the Share, watchlist and alert controls are named starting with their visible words. Screener: a short column heading ("Mkt cap") is named "Mkt cap: sort by Market cap"; the divider's hide/show chevron is a mouse-only span inside the separator (Enter on the separator does the same), not a nested button. Fund: the holdings tiles are named by their words in order ("Demo Bank, 9.50%, Banks"); the "Add" on the fund's own row uses the deeper mint (6.1:1, was 4.47:1). After: company and screener clean (13 of 15). Fund keeps `nested-interactive`: the "All FAQs" link inside the FAQ fold's `<summary>` (`components/PageFaqs.tsx`, on many pages).
  - Open, for the last step (nested controls, each a layout change to check pixel by pixel): the FAQ fold's "All FAQs" link inside `<summary>` (fund page and every page with that fold); home's "Video" badge inside each tool button (left open on purpose: moving it out pixel-identically means re-parenting 16 `.lp-ex-t>button` rules, 2 JS selectors and 3 tests and an absolute overlay in both the desktop list and the phone accordion, in the block `GoLiveMarkup.tsx` wraps; not reliably identical); home's `.fl-cue` (its own small PR after #1709 and #1773 merge). The FAQ fold's link is in the folded line on purpose (task #656), so it stays unless the team chooses to move it into the opened panel's footer, which already has "All FAQs". The same short-heading pattern ("Sort by <full name>" on a button showing a short name) is also in `ScreenerPro.tsx`, `ScreenerFrame.tsx` (`SortTh`), `ScreenView.tsx` and `RotationTable.tsx`, outside the 15 audited pages; their tests read those names.
  - Part 6 (18 Dec 2026): the moderate findings. Headings that skipped a level (company "How the scores have moved" and its two subheads, ETF "Price chart", glossary "Your bookmark", contact "Prefer email?", fund "AMC" / "Non-AMC" / "How to read the lists", plans' combined-plan heading) keep their tag, so they look the same, and carry `aria-level` with the right level; the fund page's FAQ is no longer wrapped in a second region of the same name. After: no `heading-order` or `landmark-unique` finding on the 15 pages; the only moderate finding left is `region` on the demo build's own banner (not on the live site); the minor `empty-table-header` (the screener's empty corner cell) stays, because a `<td>` there drew a lighter border (measured).
  - Part 7 (22 Dec 2026, branch `claude/a11y-rest-671`): the nested controls, the cue and the pages added since.
    - Home: the "Video" badge in each tool row is now only what a mouse or a finger presses; the same action is a button of its own right after the row ("Watch Sector Pulse in a short video"), not drawn, whose focus shows on the badge. `.fl-cue` has no aria-label, so its name is its visible words, "Scroll to explore".
    - FAQ fold on `/funds` and every fund's page: the line is a button and the "All FAQs" link side by side (`components/PageFaqs.tsx` `LinkFold`) in place of a link inside a `<summary>`; the button covers the line, so a click anywhere but the link opens it, as before, and the browser's find-in-page still opens it at a match (`hidden="until-found"`). Pages whose fold has no link keep `<details>`.
    - Audit: five public pages added (`/editorial-policy`, `/corrections`, `/data-sources`, `/research/data` and its December 2026 story), 20 pages and 80 audits. Four were clean; the story's two tables, which scroll sideways on a phone, are now named regions a keyboard can reach. After: no serious or critical finding on any of the 20 pages (`axe-baseline.json` has no open finding).
  - Part 8 (22 Dec 2026): what the live check found and the demo data hid.
    - The Learn hub's industry map had a link inside each card's `<summary>` (12 cards): the line is now the link and a button side by side (`LearnHub.tsx` MacroCard, `lib/untilFound.ts`), and it looks the same.
    - The company report's green change chip read 4.36:1 in the light theme on a day the price rose; it now reads 4.67:1. "Set alert" is named by its visible words.
    - The audit now has the Learn hub's data (`public/demo/learn-hub.json`) and a report on a rising day with no alert (`company-up`). Both fail on the code before this part.
  - Next parts, one pull request each, every one shrinking `axe-baseline.json` with before/after counts: (2, done) the shared shell; (3, done) the SIP calculator; (4, done) home and plans; (5, done) company, screener, fund (header search, footer social links: fixes the serious finding on 14 pages); (3) home and plans; (4) SIP calculator and calculators; (5) screener, fund, ETF and company pages; then the moderate findings.
- [x] L6 (workspace task #672; done 23 Dec 2026: first mail received, a test report counted; the first list's four faults are #2352). Error tracking with no personal data, plus a daily "errors today" mail; and real-user Core Web Vitals (first-party, CSP-safe) in the admin console. The latter also measures search stage S6 on real visitors.
  - Part 1, real-user Core Web Vitals (18 Dec 2026, pull request open; the coordinator merges in the quiet window): one page load in five measured in the browser with PerformanceObserver (LCP, INP, CLS, FCP, TTFB), one beacon to `POST /api/vitals`, stored only as daily counts per page type (`web_vitals`, migration 283; nothing that identifies a person, no single measurement), p75 per page type and per day in Console → Visitors. Same consent rule as the cookie-free visitor counter: no cookie, no identifier, nothing stored in the browser. Proven by tests on made-up figures and a local Chromium run (six page loads, six beacons, the admin view filled). Next: part 2, error tracking (server 5xx beside the browser errors, by fingerprint, an "errors today" list and a daily mail).
  - Part 2, error tracking (18 Dec 2026, pull request open; the coordinator merges in the quiet window): server answers of 500 or more counted by route beside the browser errors the site already reported, both by fingerprint (cleaned message and file:line), with nothing personal; "Errors today" in Console → Monitoring with the last 14 days; the job `errors-mail` mails the day's list to the team just after midnight (from 00:10 IST; until 23 Dec at 23:45 IST) (one message a day, allowed in `mailpolicy.py`). Search Console's 5xx (3% of Googlebot's requests, 13 Dec) can now be named by route. Part 1 (real-user Core Web Vitals) is its own pull request.
- [x] L7 (workspace task #673). Edge caching of public HTML at Cloudflare for a few minutes. Only for answers marked `public`, and only for requests without the session cookie (the 11 Dec rule).
  - 22 Dec 2026: the site's side is built (`backend/finlit/edgecache.py`, tests `test_edge_cache_673.py`): safe public pages say `public, max-age=0, s-maxage=300, must-revalidate`, every other page `private, no-cache`. Nothing is kept until the owner adds the Cloudflare rule with the one prompt in `EDGE-CACHE.md`, which also has the page lists, the proof, the times before and the undo.
  - 23 Dec 2026: on since 06:27 IST. The eight pages measured take 0.11 to 0.14 s when kept, 0.32 to 0.39 s before; requests with the session cookie are never kept (`EDGE-CACHE.md`).
- [x] L8 (workspace task #674; done 23 Dec 2026: mail alerts in #2277, a free outside monitor every 5 minutes, clock synchronized). Server alerts that reach a person: memory as well as disk, by e-mail; the chrony step for the founder; and an outside monitor that really runs every few minutes.
  - Built 22 Dec 2026: the memory and disk mail with its all-right-again mail (`finlit/hostalerts.py`, `docs/MONITORING.md`). Still to do, outside the code: the outside monitor (GitHub started the five-minute check about 30 times in 7 days, not about 2,000) and the clock-sync check on the server.
- [x] L9 (workspace task #675). Data checks: 20 random companies a day against a second source; an end-to-end splits and bonuses test; "last updated" consistent on every number block.
  - Built 18 Dec 2026: `finlit/datachecks.py`, job `data-checks` (once a night, read-only, 12-minute limit), with the result in Console > Data health (`docs/JOBS.md` section 6).
  - The second sources are the exchange's own closes and share counts from the annual accounts. Upstox's quarterly results are used when a token is set; without one, the quarter lines say "not checked".
  - Still to do: proven on made-up data only. The first live night's result is read after the deploy.

## The 6 that matter most (CHECKLIST section 0)
- [ ] 1. SEBI check before charging for any paid plan (founder + lawyer)
- [ ] 2. Offsite backups (founder: S3 bucket in another region + access key in `.env.aws`; Claude: upload in `backup.sh` + restore test)
- [ ] 3. Refund and cancellation policy, legal name, address (founder decides the terms; Claude builds `/refund` and the identity block)
- [ ] 4. Grievance officer page (founder names a person; Claude builds `/grievance` + footer link)
- [ ] 5. Uptime and error alerts on the founder's phone (check gatus / uptime-kuma first)
- [ ] 6. Mumbai move (Claude writes the plan; founder does the AWS steps)

## Claude can do now (no founder input needed), in this order
- [ ] Mumbai migration plan document (zero downtime, Sydney kept 1 week as fallback; also covers CERT-In logs in India)
- [ ] Offsite backup: the `backup.sh` upload code, tested, switched off until the bucket and key exist; plus a monthly restore-test script
  - 11 Dec 2026 (the owner's disk request): the copy to **another server** over SSH is built (`deploy/aws/backup-offsite.sh`, `deploy.sh offsite`, hourly from `auto-deploy.sh`, off until `BACKUP_REMOTE` is set; the live server then keeps only the newest 2 dumps). Still open here: the S3 copy in another region and the monthly restore test.
- [ ] Incident response plan, one page (CERT-In report within 6 hours; DPDP Board and users from May 2027)
- [x] `/favicon.ico` (#1044, 28 Nov 2026; checked live 12 Dec)
- [ ] Dependency audit (npm audit, pip-audit) + secret scan of history; OWASP ZAP baseline scan. The audits and the history scan run in CI (`platform-security.yml`); only ZAP is open.
- [ ] Accessibility: axe-core on the 15 main pages, light/dark, desktop/phone; fix findings (one PR per page group)
- [ ] One-click unsubscribe (`List-Unsubscribe` + `List-Unsubscribe-Post`) on every non-transactional mail; check opt-outs are honoured within 2 days
- [ ] Server alert at 80% disk or memory; the clock-sync step (chrony to NIC/NPL) for the founder
- [ ] Edge caching of public HTML (company, glossary, fund pages) for a few minutes at Cloudflare (with the search-growth work)
- [ ] "Report a data error" on every company page
- [ ] Daily data cross-check (20 random companies against a second source, alert on a mismatch)
- [ ] "Last updated" consistent on every number block
- [ ] Corporate actions test (splits, bonuses)
- [x] Help and FAQ page (top 20 questions); "Send feedback" (check what exists: tasks #53/#56/#90/#214 built feedback and query buttons). Live on 12 Dec: `/faq` and the feedback tab on every page (#1414). The "top 20" coverage is left for the team to check.
- [ ] Error tracking (no personal data) + a daily "errors today" mail
- [ ] Real-user Core Web Vitals (first-party, CSP-safe) in the admin console; load test at 10× expected traffic before launch
- [ ] Drafts for the lawyer: privacy notice to DPDP shape (by 13 May 2027), terms with the paid-plan terms

## Waiting on the founder (from CHECKLIST.md; ask once, record the answer here)
- [ ] SEBI RA opinion from a securities lawyer (recommended: option (c) before launch, with plans designed as option (a) until then)
- [ ] Refund terms; legal entity name as on PAN/GST, registered address, CIN, GSTIN
- [ ] Grievance officer's name and email
- [ ] "Yes" to switch job alert mails from console to real email (Resend is set up)
- [ ] S3 bucket + key for offsite backups; EC2 daily disk snapshots (Lifecycle Manager, keep 7)
- [ ] Uptime monitor alerts to the phone (10 min)
- [ ] DNSSEC (Cloudflare + registrar), domain lock and auto-renew, Cloudflare WAF managed rules + Bot Fight Mode + rate limit on `/api/auth/*`
- [ ] `security@` / `support@` / `grievance@` addresses via Cloudflare Email Routing; security.txt contact moved off Gmail
- [ ] Google Postmaster Tools; AWS budget alert (~₹7,000, 80%); 2-step login on every account; a private list of who owns what
- [ ] Written confirmation from FinEdge and Dhan that public, commercial display is allowed
- [ ] Trademark "FinLit" (classes 36 and 42); GST registration and invoices before charging
- [ ] Bios of real people for the trust pages (shared with search growth, Phase 3)

## Session log
- **27 Nov 2026:** CHECKLIST.md kept word for word, and this file created with what the repository already shows. Pointer added to `finlit-platform/CLAUDE.md`. No item has been built yet.

- **12 Dec 2026:**
  - Re-checked every line against the live site and the code (the section "Re-checked on 12 Dec 2026" above).
  - Ticked what is done, corrected what changed, and wrote the ordered pipeline L1–L9.

## Next step
- L1 (backups in another region and the restore test), as its own task and pull request. Then L2 onwards, in order.
- Waiting on the founder: the list below, plus the job-alert mail decision asked again.
