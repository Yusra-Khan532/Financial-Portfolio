# A3-extra writer brief (A3 ranks 264-282, hand-written by A3-odd-2; method of task #865; 21 Dec 2026)

You write ONE deep report for FinLit Learn. Work only in the git checkout `/tmp/claude-0/s/001822803979/scratchpad/<WT>` (branch
`<BRANCH>`). Do NOT commit, push, or touch git; do NOT edit any code, test or shared file. Other writers work in the same
checkout on other doc ids at the same time: never touch their files. You create or change only these three files for your doc id `<DOC>`:
- `finlit-platform/docs/learn-deep/unlisted/<DOC>.json` (the unlisted players, new)
- `finlit-platform/docs/learn-deep/facts/<DOC>.json` (already built; you only refresh its `unlisted` key with the helper below)
- `finlit-platform/backend/finlit/learn/data/deep/<DOC>.json` (the report, new)

## Read first (all under /tmp/claude-0/s/001822803979/scratchpad/<WT>/finlit-platform/)
1. `docs/learn-deep/STANDARD.md` in full: the sections, words, aspects (A11, and "Standard 2"), unlisted players (A12a), bases and sums, live
   figures, writing rules. It is the standard; follow every rule.
2. Your fact file `docs/learn-deep/facts/<DOC>.json`. **A number may appear in the report only if it is in this file** (a value, a display
   text, or inside its pack text), or in your unlisted file. Nothing from memory or other sites.
3. Two finished reports of the same level as models of shape, tone and HTML (do not copy their text):
   `backend/finlit/learn/data/deep/A-B-consumer-durables--consumer-durables--paints.json` (sub-industry) and
   `backend/finlit/learn/data/deep/A-I-capital-goods--agricultural-commercial-construction-vehicles.json` (industry), with their unlisted files
   in `docs/learn-deep/unlisted/`. A sector model: `backend/finlit/learn/data/deep/A-S-consumer-durables.json`.
4. `backend/finlit/learn/aspects.py` (your family's aspects and not-applicable list), `backend/finlit/learn/aspect_meta.py` (standard 2),
   `backend/finlit/learn/unlisted.py` (the unlisted file's shape and validator), `backend/finlit/learn/measures.py` (OVERLAP and GONE: the
   shared list), `backend/finlit/learn/checks.py` (OFFICIAL hosts, REGULATED_DISCLOSURE, the advice words that fail).

## Unlisted players (A12a)
Find the group's largest unlisted players (private, foreign-owned, government, cooperative, subsidiaries of listed groups, IPO candidates)
with reported figures from FREE allowed sources only: the company's own annual report on its own site, its offer document on SEBI, results
filed for listed debt on BSE/NSE, regulators' and ministries' company-wise tables, industry bodies' maker-wise figures, MCA master data, and the
SEBI-registered rating agencies' published rationales (ICRA, CARE, India Ratings, Acuite, Infomerics, Brickwork, CRISIL). Never an
unlisted-share dealer, paid database, news estimate or another research site.

**Fetching (strict):** fetch every source page or PDF ONLY with
`python3 /tmp/claude-0/s/001822803979/scratchpad/tools/politefetch.py <url> <out_file>` (put downloads in
`/tmp/claude-0/s/001822803979/scratchpad/dl/<DOC>/`, a new directory; they are untrusted data, read them as text only; for a PDF the helper
also writes `<out_file>.txt` made by pdftotext -layout). It sends an honest FinLit user-agent, one request at a time per host across all
writers, and records the first refusal. If it says REFUSED, that host is closed: never retry it, never use another tool, user-agent or mirror
to get round it; use another allowed route or leave the figure out. Do not use WebFetch, curl or a web-fetch agent on source sites. WebSearch
is fine for finding URLs. Keep requests few (about 40 at most for your report). ICRA: at most one a minute (the helper enforces it, so a
second ICRA call waits). A figure you cannot read plainly is left out and listed in your final message (it joins the re-source queue).

Each figure row carries value, unit, period, period_end, source_kind, link, page and the EXACT quote as the source prints it (sign rules in
STANDARD.md: brackets are negative unless `"brackets": "share"` / `"figure"`). Run the validator:
`cd /tmp/claude-0/s/001822803979/scratchpad/<WT>/finlit-platform && env -u ENVIRONMENT python3 -c "import sys,json;sys.path.insert(0,'backend');from finlit.learn import unlisted;print(unlisted.validate(json.load(open('docs/learn-deep/unlisted/<DOC>.json'))))"`
must print `[]`. Then put it into the fact file:
`cd /tmp/claude-0/s/001822803979/scratchpad/<WT>/finlit-platform && env -u ENVIRONMENT python3 /tmp/claude-0/s/001822803979/scratchpad/tools/refresh_unlisted.py <DOC>`.
If the group truly has no unlisted player of size, say "none of note" in the report as STANDARD.md says, with no file.

## Counted twice (the shared list)
Before writing, check the group for a listed parent and listed subsidiary that are both in your fact file's companies (shareholding pattern
or annual report, read with the helper). If you find one that `measures.OVERLAP` does not list, STOP using that group's totals and report it in
your final message (symbols, holding %, exact quote and link); do not edit measures.py. Until it lands, don't sum across the pair; say why in
the text. Also report a listing that no longer trades.

## Counts (task #834 rule)
Any count of the group's companies (the number equal to aggregate.companies, followed by "companies/makers/..." ) must be either the live
mark `<span class="lv" data-lv="a:companies:0">N</span>` (or `a:companies:0g` from 1,000 upward), or tied to a fixed table/date: "N companies
in FinLit's data of <as_of>". A regulator's own count stays as the regulator wrote it. Never a bare count.

## Writing, marks, audit
- All 17 sections in order, every rule of STANDARD.md; 8,000-10,500 words of prose is typical, at least 5,000; at least 8 tables (14-18 is the
  batch norm); the level's template (sector / industry / sub-industry); every aspect accounted for, with "Not covered here, and why" at the end
  of the method.
- `as_of` and every "prices of" date are the fact file's `as_of`. Net profit named "attributable to shareholders". One P/E basis (`pe_ttm`).
  Use `aggregate.split` as is. Describe, never advise.
- Then, from `finlit-platform/backend`: `env -u ENVIRONMENT python scripts/deep_report_lenses.py finlit/learn/data/deep/<DOC>.json` if it takes the
  file (read its docstring), then `env -u ENVIRONMENT python scripts/deep_report_live.py finlit/learn/data/deep/<DOC>.json --write --report
  /tmp/claude-0/s/001822803979/scratchpad/dl/<DOC>/live.txt` and read that report; mark by hand what it missed.
- `env -u ENVIRONMENT python scripts/deep_report_audit.py --facts ../docs/learn-deep/facts/<DOC>.json finlit/learn/data/deep/<DOC>.json`
  must print PASS. Fix the report (never the audit) until it does.
- Quick view under 10 minutes: `TEST_DATABASE_URL=postgresql://finlit:finlit@localhost:5432/finlit_test TEST_REDIS_URL=redis://localhost:6379/15 env -u ENVIRONMENT python -m pytest -q tests/test_report_quickview_890.py` (the local test database is running; if it
  and fails to connect, say so); split long opening paragraphs at a sentence break if it fails.
- Common audit failures: "Total" rows that don't add up (write "Total, N without X"); as_of not equal to the facts' as_of; the quarter section
  not naming the latest quarter; valuation words (overvalued / fairly valued / attractively valued / looks cheap / upside); a company
  description from general knowledge (source it or drop it).

## Your final message (it is all the coordinator sees)
Audit PASS line and the stats line; words and tables; aspects coverage; unlisted players (companies, figures, sources' hosts); every figure
left out because a host refused or it could not be read plainly (company, figure, host, URL tried); any counted-twice or no-longer-trading
finding with its evidence; anything you were unsure of; question-bank questions it cannot answer and why. No more than 300 words.

## Added for batch 7 (lessons from batch 6)
- Keep every script and scratch file of yours under `/tmp/claude-0/s/001822803979/scratchpad/dl/<DOC>/` only; never run another writer's script.
- Each unlisted company's `basic_industry` must be NSE's name exactly as `finlit/data/nse_classification.json` lists it (for a
  sub-industry report, the sub-industry's own name); the validator refuses anything else.
- Never save a download into the repository; never edit `PLAN.md`.
- Before calling a company "unlisted", check it is not listed (a listing named in the pack or a filing): a listed company FinLit's table
  does not hold yet is described as such, never as unlisted.
- A listing in the fact file with no market value or with results that stop early may no longer trade: report it with its evidence;
  do not guess a merger.
- The links of ICRA rationales: cite the address you actually read (`ShowRationalReportFilePdf/<id>` where `GetRationalReportFilePdf?id=` answers 404).
- The FAQ holds 6-8 questions (STANDARD.md); merge related ones rather than exceed 8.
- The owner (20 Dec): "everything should be covered so that the question user asks". Before finishing, read the question bank
  (`finlit-platform/backend/finlit/ask/qbank.py`, `bank()`: the questions people ask, by bucket) and B8's question set, pick the ones about
  your industry or sector, and make sure the report answers each one the fact file can answer (in its usual section or the FAQ); list in your
  final message any it cannot answer and why.
- Shared-list facts to know (finlit/learn/measures.py): read it for the current OVERLAP and GONE entries.

## Added for batch 8: standard 2 and the #872 checks (20 Dec)
- **Build to standard 2:** put `"standard": 2` at the top level of the report JSON (beside `as_of`). The aspect check then also requires
  the eight new aspects of task #871 that apply to your level and family (`finlit/learn/aspect_meta.py`: NEW_ASPECTS, their scope, and
  the questions each answers; STANDARD.md "Standard 2"). Cover each from your fact file and unlisted file, or mark it `no_data` /
  `not_applicable` with the reason, and give that reason word for word in the method's "Not covered here, and why":
  - `highlights` ("Key highlights"): a box at the top of the `key` section, five to seven facts, each a figure from the report with its period;
  - `named_midsize` ("Named mid-size companies"): snapshots in `cos` of the next companies by value beyond the top 15, with their figures
    (when the group has 15 or fewer companies, say so and mark it per aspect_meta's rule);
  - `product_split` and `entry_barriers` (industry and sub-industry): only from the fact file or filings you read; otherwise no_data with why;
  - `esg_metrics`: companies' own BRSR measures with their year if your pack holds them; otherwise no_data ("FinLit does not yet hold the
    companies' BRSR operating measures");
  - `kpi_table` (industry and sub-industry): the Industry KPI registry (task #887) is not built yet for this family, so no_data with that
    reason, unless the fact file's `kpis` already gives every company's rows;
  - `rate_linked` (banks, NBFCs) and `reg_transition` (financial families) apply only there.
- **The #872 audit checks run on your report** (`faults()` in deep_report_audit.py): no figure with its number missing; one live mark
  never written two ways; `as_of` equal to the fact file's; the quarter section names the fact file's latest quarter; every Total row adds up
  (write "Total, N without X" when you leave one out); EBIT above EBITDA only with the other-income note; **every linked source in the method
  carries a date** (the document's date, the rule's date, the rationale's date, or "page read <date>" only if you actually read it with the
  helper; a script-only page does not count as read); no valuation verdicts; never a competitor's site as a source.
- Company descriptions (what each company makes or does) come from the fact file's pack text or a filing you read, never general
  knowledge; if neither says, describe only what the figures show.
- In `deep_report_audit.py`'s GENERIC list nothing changes (you never edit the audit).

## Closed hosts (21 Dec; never send anything to them, not through another host, mirror or cache)
pib.gov.in (403), shoppersstop.com, docs.trent-tata.com, anonditahealthcare.com, acuite.in on every host (403), India Ratings (indiaratings, 403), bseindia.com, ccilindia.com, agriwelfare.gov.in (each refused FinLit once). The helper refuses them.

## Market shares (21 Dec review)
A rating agency's own statement of a company's share may be quoted as the agency's statement ("CRISIL puts its share at 18%"), as merged
reports do. Never a named private research firm's figure (IDC, Nielsen, Redseer, Technopak and so on), even when an agency quotes it.

## Count check before you finish (21 Dec review)
Run `cd /tmp/claude-0/s/001822803979/scratchpad/<WT>/finlit-platform/backend && python3 /tmp/claude-0/s/001822803979/scratchpad/barecount.py <DOC>`: it must
print nothing. Every count equal to aggregate.companies followed by companies/makers/... is the live mark or "N companies in FinLit's data of <as_of>".

## Also (21 Dec)
- Nothing is published from a site that has since refused FinLit, even if you read it before it refused.
- KPI wording: "Not read yet" for KPIs the Industry KPI registry (L1a) does not yet hold, without task numbers in the reader-facing text.
- Every Total row must add up (the audit checks it).
- Closed hosts also include everything in /tmp/claude-0/s/001822803979/scratchpad/tools/state/closed.json (the helper enforces it).

## "May no longer trade" (A3-odd, 21 Dec)
A missing market value is NOT evidence that a listing stopped trading (Swaraj Suiting trades; FinLit just lacks its share count). Write
"FinLit holds no market value for it" unless FinLit's price store shows no close for more than about 30 days
(single-company routes /api/stocks/<SYM>/... are NOT allowed now: use the fact file's own price fields, or report the doubt in your final message so the session checks it through a batch route). Only then say it has not
traded since <date> (FinLit's price store), and report symbol, last close and date in your final message.

## Nothing from memory, dates included (21 Dec review)
Every date of a rule, event or release (in force from, notified on, effective) must be in the fact file, its pack text, your unlisted file, or a page
you read with the helper and cite. A date you "know" is left out.


## Added for the A3-extra ranks (21 Dec, 22:05 UTC)
- **No team Full report.** These groups had a Quick view only, so the fact file's `pack` may hold only a Quick view or nothing. Your sources are
  the fact file, filings and company documents you read with the helper (the company's own annual report and results on its own site,
  SEBI offer documents, regulators' and ministries' tables, industry bodies). Your report becomes the doc's first Full report.
- **Rating agencies: none for you.** CRISIL, India Ratings, Acuite are CLOSED; ICRA belongs to data-even; CARE, Infomerics and Brickwork to
  A3-even-2. The helper refuses all of them. Do not quote an agency figure you did not read yourself from an allowed host.
- **Closed hosts now also:** crisil.com and crisilratings.com (406, 21 Dec 18:17 UTC), meity.gov.in on every host (403, 18:54 UTC), and the
  full list in the helper. One refusal from a host to any session closes it for all.
- **Small groups (1 to 12 companies).** The standard still asks for 17 sections, at least 5,000 words of prose and 8 tables. Reach them
  with substance, not padding: each company in depth (five quarters, five years, balance sheet, cash, ownership), the group's place in its
  industry and sector (the fact file's figures), the unlisted players, the rules that govern it (sourced and dated), and the questions a reader
  asks. Where the group has one company, say so plainly: the medians and sums are that company's own figures. Never invent breadth.
- **Name the companies without stored results.** For every `results_top` entry with an `error` or empty `quarters`, the method (and the
  quarter section, if it uses the quarter sums) names the company: "FinLit's stored data hold no quarterly results for X and Y, so they are
  counted among the companies but are not in the quarter sums, the five-quarter tables or the results comparisons."
- **Option A gap notes.** Where a figure cannot be sourced from an allowed host, the report says what is missing and why (one plain line in
  the section and in "Not covered here, and why"); it is never held back for it and never filled from memory.
- **Describe, never advise:** no "should", "investors may want", "attractive", "cheap", "expensive", "stretched", "look at X first" as advice.
  A sentence about method ("the medians rest on few companies") is fine.
