# Sentiment model of news and exchange filings

The score next to every news item and exchange filing on the site: the company report's 16 "Exchange filings and news" (each row, and the average on
every group tab), the News and filings page, /documents, the dashboard's Filings and news, the search box and the What changed block. It describes the
wording of what was published, from −1 (clearly negative) to +1 (clearly positive). It is shown as a number and a colour only; it is not a view on
the share and not advice. The site's disclaimer stays on every page that shows it.

| Part | Where |
|---|---|
| Model, gate, routine list, facts, output | `backend/finlit/sentiment.py` |
| Filing content (PDF lead, exchange description) | `backend/finlit/filing_text.py` (job `filing-text`), `backend/finlit/feed.py` (`save_announcements`) |
| Nightly scoring job | `news-sentiment` (`score-sentiment --max-minutes 30 --limit 40000`; `docs/JOBS.md`) |
| Tables | `feed_sentiment` (136, 152, 153), `feed_items.lead` / `lead_src` and `filing_reads` (152), `sentiment_routine` (153) |
| APIs | `/api/feed` (each item's `sentiment`), `/api/feed/sentiment?symbol=` (document blocks and the aggregate), `/api/discovery/changes` (`snt`) |
| Page | `frontend/src/lib/sentiment.ts`, `frontend/src/components/SentimentChip.tsx` |
| Tests | `backend/tests/test_sentiment_365.py`, `test_filing_text_365*.py`, `test_filing_text_469_refusals_db.py`, `test_filing_text_469_leads*.py`, `test_sentiment_v11_469*.py`; `frontend/src/components/sentiment365*.test.tsx` |

## v1.0 (task #365, 24 Nov 2026)

- A financial-news language model (an int8 ONNX file read with onnxruntime, one thread, batches of 32 texts of at most 128 tokens; exported at image
  build by `scripts/export_sentiment_model.py`) reads each item's headline plus lead and gives P(positive), P(neutral), P(negative).
- Score = P(positive) − P(negative). Five draft bands: +0.5 and above clearly positive, +0.1 to +0.5 positive, −0.1 to +0.1 neutral, −0.5 to −0.1
  negative, below −0.5 clearly negative (green, grey, red; the clear bands stronger).
- The nightly job scores every item of the last 730 days not scored yet or scored by an older model version, newest first, up to 40,000 a run.

**The fault (28 Nov 2026 root-cause report).** For exchange filings the model only ever read the one-line subject ("... has informed the Exchange about
Credit Rating"), so 497 of 514 filings (97%) scored 0.00 and every row showed "0.00 Neutral". Seen live the same day on the 15 companies of the
re-measure: 533 of 550 filings (96.9%) at 0.00, every one of LT's 34 at −0.00.

## v1.1 (amendments of 28 Nov 2026, tasks #365 re-check and #469)

The team's "Earnings Document Sentiment Model — v1.1 Amendments (Filings Fix)". A filing is scored only when we hold its actual content, routine
filings are not scored, and "no reading" is never shown or averaged as neutral. Sections 2, 6, 7, 8, 13 and Appendices A and B are unchanged.

### Sections 1 and 3: status first, then a label

Every document gets a **status** first; a label only when the status is Scored.

| Status | Meaning | Stored (`feed_sentiment.state`) | Page |
|---|---|---|---|
| Scored | readable content (a description, or PDF text of enough length) and the model produced a label | `read`, score and probabilities set | the coloured chip |
| Routine | a category that carries no news by nature (the routine table) | `routine`, no score | "Routine filing", never averaged |
| Not scored | subject line only, empty extraction, a scan with no text layer, or text shorter than the minimum | `empty`, no score | no chip |

Neutral means the document was read and shows no material change or a balanced mix; it never means "we could not read it".

**Gate rule.** The model never receives text that is only the exchange's subject line or category label. A subject line may be passed as a header to
real content, never as the content (`sentiment.gate`, `text_of(..., filing=True)` returns nothing when a filing has no content).

### Section 4: architecture

1. **L0a, content acquisition.** For a filing, the text the model reads: the exchange's longer description (kept as `feed_items.lead`,
   `lead_src = 'exchange'`, or the stored title when it is the description itself and not a label), else the opening paragraphs of the first one or two
   pages of the filing's PDF, read by the platform's existing PDF reader (`filing_text.lead_of`, job `filing-text`; `lead_src = 'pdf'`). An
   administrator's own item reads its headline and summary (`text`).
2. **L0b, routing and gate.** Routine categories get status Routine and stop; items with no usable content, or content below `MIN_CONTENT_CHARS`, get
   Not scored and stop. Only the rest reach the model.
3. **L1, event facts** (`sentiment.event_facts`, stored in `feed_sentiment.facts`): order value (₹ crore), order class and client; rating agency,
   action (upgrade, reaffirmation, downgrade, watch, assigned, withdrawn) and outlook; allotment count, instrument, kind (ESOP, preferential, QIP,
   rights, bonus, debt) and price; board decisions (results approved, dividend, buyback, fund raising, bonus, split, appointment, resignation,
   acquisition). Facts only, numbers and flags, kept even when the prose is short.
4. **L2, text model.** The input is subject plus lead, never the subject alone.
5. **L3 to L5.** Aggregation uses Scored documents only and reports how many were used (below).

**Production fix on the job.** The version string the job stores is `<model version>+v1.1` (`TEXT_RULES`), with `parser_version = intake-1`: raising
it makes the nightly job re-score the last 730 days by its own mechanism, newest first, within its unchanged limits (40,000 items and 30 minutes a run,
40-minute time limit, five attempts). Items that stay Not scored are not retried every night: each row keeps a hash of the text it was judged on and is
read again only when new content arrives (a lead from the exchange or the PDF).

### Section 4A: filing intake

Content source order: (1) the exchange's longer description; (2) text from the first one or two pages of the PDF; (3) neither (a scan with no text
layer, a missing attachment, a failed extraction): Not scored.

Routine categories are the **`sentiment_routine` table** (migration 153: name, pattern, an "unless" pattern, example, active, owner, reviewed_on,
note), owned by the team and reviewed monthly, not hard-coded. Both jobs read it each run; the list in `sentiment.py` is only the fallback when the
table cannot be read. A category moves out of Routine by setting `active = false`. The job's status says when the list was last reviewed more than
31 days ago.

| Category | Example | Source |
|---|---|---|
| ESOP/ESPS allotments | "allotment of 44116 securities pursuant to ESOP/ESPS" | v1.1 list |
| Trading-window closures | Notice that the trading window is closed | v1.1 list |
| Investor-meet schedules | Analyst and investor meet intimations (not their outcome, transcript, recording or presentation) | v1.1 list |
| Certificates under SEBI regulations | Regulation 74(5) certificate; compliance certificates under 7(3) and 40(9) | v1.1 list |
| Loss of share certificates; copies of newspaper publications | | added by the #365 re-check, for the team's review |

Not routine, always read: order wins, credit ratings, outcomes of board meetings, fund raising and large allotments, and results.

Stored fields per filing (`feed_sentiment`): `state`, `content_source` (`description`, `pdf`, `text`, `none`), `content_chars`, `score` / `pos` /
`neu` / `neg` (null unless Scored), `model`, `parser_version`, `facts`, `text_hash`, `scored_at`. The v1.0 fallback that stored 0.0 for empty text is
gone; the database refuses a score on a row that is not Scored or has no content (`feed_sentiment_gate_check`).

### Sections 5, 10 and 11

| Item | Result filing (v1.1) |
|---|---|
| Content source | Exchange description, else PDF pages 1 to 2; never the subject line alone |
| Routine class | Routine categories are not scored |
| Common failure | Scoring a category label as if it were text: a bare "Credit Rating" cannot tell an upgrade from a downgrade |

| Failure mode | Mitigation in the code |
|---|---|
| Label-only input | the L0b gate; the subject is a header, never the content |
| Routine filings scored like news | Routine status; excluded from averages |
| Mean of zeros | averages over Scored items only, with the count; blank when none |
| "No reading" shown as a reading | chip only for Scored items; never −0.00 |
| Scanned or missing PDF | Not scored; OCR only if approved (decision 10) |
| Silent degradation | per-kind warnings in the job's status (Section 9) |

**Output.** `/api/feed/sentiment?symbol=` gives each document as a block:

```
{"status": "scored", "content_source": "pdf", "score": 0.63, "band": "clearly_positive", "label": "positive", "probs": [0.07, 0.23, 0.70], "confidence": 0.70}
{"status": "routine", "content_source": "description", "score": null, "band": "routine", "label": null, "probs": null, "confidence": null}
{"status": "not_scored", "content_source": "none", "score": null, "band": null, "label": null, "probs": null, "confidence": null}
```

`probs` are [negative, neutral, positive]; `label` and `confidence` are the largest of them; `facts` is added when there are any. The answer also carries
`aggregate`: `{score, band, n_scored, n_total, n_routine, n_not_scored}`, the mean over Scored documents only, null when none was scored. `/api/feed`
keeps its compact `sentiment` ({score, band}, a routine mark, or null). The page shows an average as "+0.32 · 4 read", shows nothing when none was read,
shows "Routine filing" for routine items and no chip for Not scored items; a score is shown to two decimals and −0.00 is shown as 0.00.

**Why an item is Not scored (task #736, 14 Dec 2026).** Each `/api/feed` item with no score also carries `notScored` (null when it has a score), built
from what the database already holds (`sentiment.not_scored`): `{"why": "routine", "routine": "<the routine table's name>"}`; `pending` (no reading yet,
or its words arrived after the last run; `lastRun` is news-sentiment's last success from `job_state`); `no_text` (a scan, `filing_reads.status`
no_text); `pdf_unavailable` (the archive did not give the PDF; `retry` the day it is asked again, null after the last try); `too_large`; `long_report`
(a report the filing-text job skips); `awaiting_pdf` (only a subject line so far, its exchange PDF not fetched yet); `no_document` (no link);
`subject_only` (a link FinLit does not fetch); `too_short` (`chars`, under 80); `too_old` (beyond the 730-day reach). News sentiments shows the
reason in the feed row, its tooltip, the reader and the Not scored card (`frontend/src/lib/notScored.ts`, one place for the words); the dashboard's
filings card uses it as the dash's hover text.

### Section 9: evaluation, reported by every run of the job (`/api/mf/status`, `run:score-sentiment`)

| Check | In the run's result | Target |
|---|---|---|
| Neutral share by kind | `byKind.<kind>.zeroShare` (Scored items at exactly 0.00) and `neutralShare` (in the neutral band) | warning (status `partial`, never a failure) above 90% for any kind with 50 or more |
| Coverage | `coverage`: filings Scored, Routine, Not scored, each by content source | reported nightly; no target until measured |
| 15-company re-measure | `remeasure15`: their filings, how many Scored and how many at exactly 0.00 | well below 97% |
| Routine handling | ESOP allotments, window closures, meet schedules show "Routine filing" | tests |
| Gate integrity | `gateIntegrity`: rows with a score and no content | zero (warning otherwise; the database also refuses them) |

The robustness suite has the two v1.1 tests: label-only input returns Not scored, never Neutral; adding the real description to the same subject can
change the label (`test_sentiment_v11_469.py`).

**First live run, 29 Nov 2026 (03:29 UTC): "100% neutral" was the PDF leads not arriving, not the model.** The job read 10,550 items with the model
loaded (`fin-distilroberta-int8-v1+v1.1`) and warned that documents (644), results (3,344) and news (6,562) read 94 to 100% neutral. Reproduced offline
with the same exported model and `sentiment.gate`: the live items' texts score the same 0.00, because what passed the gate was the exchange's own
procedural sentence ("X has submitted to the Exchange, the financial results for the period ended September 30, 2026"), while the same subjects
with the filing's own words score +0.999 (an order won, a rating upgrade) and −0.997 (a downgrade). The words are in the PDFs, and the `filing-text`
job had read none: a single refused file (NSE's archive answers 403 to some files even through the relay) stopped the whole run before it was
recorded, so every run asked the same newest file first and stopped again ("read 0, tried 0", status ok). Fixed: a refused file is kept as failed
(asked again after 3, 9, 27 days), the run goes on, a host is left for the run only after `HOST_REFUSALS` (3) refusals in a row (robots.txt at
once), other hosts are still read, and such a run is `partial` with the reason (`test_filing_text_469_refusals_db.py`). As leads arrive, each
filing's text hash changes and the nightly job reads it again. The items still at "0.00, no content source" are v1.0 rows the re-score has not
reached yet (91,627 left after the first run, 40,000 a run, newest first).

**After #1134, 29 Nov 2026 (14:02 UTC): PDF leads arrive, but from one archive address only, and some read 0.00.** `filing-text` read 161 PDF leads
and was refused 40 times (403 from `nsearchives.nseindia.com`, also through the relay), then left that host after 3 refusals in a row; every Not-scored
filing of the 15 re-measure companies links to that address. Documents still read 99.7% neutral; the two filings with a PDF lead checked closely (an Axis
Bank rating, a Bharti filing) read exactly 0.00. Two causes, both fixed:
1. NSE serves its archive at `nsearchives.nseindia.com` and `nsearchives.nseindia.in` (the same files, task #221), but the shared fetcher only ever asked
   .com (`Fetcher.canonical`), so a file .com refused counted as refused. Now it is asked once at .in, with its own robots.txt obeyed and the same browser
   agent, relay, pause and request budget, before it counts as refused (`Fetcher.mirror`, `fromOtherHost` in the run). Once both addresses refused, both
   are left alone for the run; a file .com's robots.txt disallows is never asked at .in. No limit changed.
2. The lead could be the cover letter's furniture. The model reads only its first 128 tokens (the lead's first 600 characters after the subject), and
   when a PDF gives no blank line after the subject, the whole body was kept as "the subject" with its preamble on; a SEBI master-circular reference, a
   "please find enclosed" after the regulation lead-in, "also available on the website", one-line office addresses and table headers came first. Offline,
   with the exported model, a three-line subject naming the master circular followed by an annexure pointer and a website line scored an order of
   Rs 3,100 crore and an ICRA downgrade both 0.00, as live. Now the subject ends where the body begins, the circular and the regulation lead-in come off
   each sentence, and sentences that only point at an enclosure, the website or the record are left out (a quoted press-release title is kept):
   the same letters read +0.98 and −1.00 (`filing_text._substance`, `tests/test_filing_text_469_leads.py`). Leads taken with the older rules are read
   again once (`filing_text.LEAD_RULES = "lead-2"`, `filing_reads.rules`, migration 158), newest first within the job's unchanged limits; a lead the new
   rules find to be only furniture is removed, so that filing is Not scored, never 0.00. Each new lead changes the text hash, so news-sentiment scores
   it again by itself.

Offline before and after on the same texts (exported model, `sentiment.gate`; before is `main` at 734de4e):

| Filing | Before | After |
|---|---|---|
| L&T order win, 25 Nov 2026 (the real PDF) | +1.00 | +1.00 (unchanged) |
| L&T CRISIL reaffirmation, 4 Sep 2026 (the real text layer), with and without blank lines | +0.99 | +0.99 (unchanged) |
| Order of Rs 3,100 crore, long cover letter (master circular, annexure and website lines first) | 0.00 | +0.98 |
| ICRA downgrade, the same long cover letter | 0.00 | −1.00 |
| ICRA downgrade, no blank line after the subject | −1.00 | −1.00, lead now opens with "ICRA Limited ... has downgraded" |
| Press release enclosed after the regulation lead-in, with its page 2 | +1.00 | +1.00, lead now opens with the release's title |
| S&P rating assigned, SEBI table format | 0.00 | 0.00 (an assignment states no direction; the lead is now the table row) |

**After #1136, 30 Nov 2026 (06:25 UTC): 1,065 filings scored from PDF leads, documents still 99% at 0.00.** `run:score-sentiment`: documents 137 of 138
at exactly 0.00, results 101 of 104, news 498 of 573 (86.9%; neutral band 89.2%, under the warning); `remeasure15.atZeroShare` 0.274. Read offline
(the exported model, `filing_text.lead_of` and `sentiment.gate`) on the live PDFs of 16 large companies:
1. The `document` kind is not where the filings with a direction are. `feed.classify` puts meet schedules, call recordings, transcripts, investor
   presentations, annual reports and newspaper copies there; every Scored document item in those companies' feeds was one of these (20 of 20 at
   0.00, 19 of them from the exchange's own description, not a PDF), and they state no direction. Order wins, ratings and press releases are `news`.
   Some of those documents are routine by the team's own Section 4A list but slip past the table's patterns ("Company executives will be
   participating in ..." meet schedules, "newspaper clippings"): for the team's monthly review of `sentiment_routine`, not changed here.
2. The live PDF leads match offline (Axis 0.00, Bharti 0.00, HDFC 0.00, Infosys 0.00, Sun Pharma 0.00, L&T +1.00, Maruti +0.97, Wipro +1.00): most 0.00s
   are letters that state no direction (a director re-appointed, a rating assigned, a call recording, a record date). But in about one letter in four
   the model's 128 tokens still opened with furniture: the wrapped second line of a regulation reference ("REQUIREMENTS) REGULATIONS, 2015 (“SEBI LISTING
   REGULATIONS”)", every Axis Bank letter), what `_REGULATION` left after a comma (Bharti), the letterhead of a letter with neither a salutation nor a
   "Sub:" (Sun Pharma), "Madam/ Sir," and a reference code with its date (SBI), "Sincerely yours" / "With warm regards" and the signatory, "We are
   sending herewith ... titled" (TCS), "This is for information of the Exchanges and the Members" (Tata Motors). Fixed as `LEAD_RULES = "lead-3"`
   (`tests/test_filing_text_469_lead3.py`); every older PDF lead is read again once within the job's unchanged limits. On 75 live NSE letters:
   51 of 69 Scored at 0.00 before, 47 of 68 after; e.g. TCS "Industrial Intelligence Foundry" 0.00 to +1.00, "HFS ranks TCS a leader" 0.00 to +0.72.
   The eight letters of the table above read the same.
3. 68 of the 76 newest news filings of those companies were still Not scored: their PDFs were refused at .com on 29 Nov, before #1136, and kept with a
   3-day wait (until about 2 Dec), although .in serves them (all 75 read there offline). Since #1136 a refused NSE file's reason names what .in did, so a
   reason that ends at the .com refusal can only be from before it: such a file is asked again now, once (`tries = 1`; `REFUSED_BEFORE_MIRROR`,
   `tests/test_filing_text_469_retry_db.py`). A further failure waits 9 days as before.

Spot checks before release (after the deploy and the job's next runs): L&T order wins read positive; a credit-rating upgrade and a downgrade read
differently; ESOP allotments show "Routine filing"; each category average on the company page names how many filings it covers and is blank when none
were read; desktop and phone, light and dark.

### Section 12: roadmap

| Phase | Duration | Deliverables | Exit criterion |
|---|---|---|---|
| 0a. Filing intake and gating (before Phase 1; can run with Phase 0) | about 1 to 2 weeks | L0a content acquisition, L0b routing and gate, status fields, routine category table, honest display and aggregation, neutral-share alert | the 15-company re-measure and the spot checks above pass |

Built: everything in the deliverables column (tasks #365 re-check and #469). Open: the exit criterion, measured on the live data once the jobs have run.

### Section 14: decisions 8 to 11 (decided by the developer as CLAUDE.md asks, for the team to confirm)

8. **Routine categories:** the four of Section 4A plus the two the #365 re-check added (loss of share certificates, newspaper copies), in the
   `sentiment_routine` table; owner "Research team" (the `owner` column), reviewed monthly (`reviewed_on`; the job reminds after 31 days).
9. **PDF page budget and minimum length:** the first two pages; minimum content 80 characters (`MIN_CONTENT_CHARS`, about one full sentence; the longest
   bare subjects seen live are about 60). A PDF lead also needs 8 words (`filing_text.MIN_WORDS`).
10. **Scanned PDFs:** they stay Not scored; no OCR for now (cost and memory in the jobs container). Kept as `no_text` in `filing_reads`, never fetched again.
11. **Retroactive re-score:** yes, the last 730 days, by raising the version string; the job does it within its own limits, newest first.

## The words shown beside a filing (task #899, 27 Dec 2026)

Members saw only a filing's category ("Credit Rating", "Press Release") though FinLit holds its words. Each filing in the stock page's events section
(and so in `/api/batch/stocks/{symbol}/sections?names=events`) and in the company brief's `feed_for` now carries two added fields (`finlit/filing_words.py`):

* `words`: `exchange` (the exchange's own description: `feed_items.title`, or the full one in `lead` with `lead_src = 'exchange'`), `pdf` (the opening of
  the filing's PDF, `lead_src = 'pdf'`, from the filing-text job) or `none` (only the category or the exchange's bare subject line, "... has informed the
  Exchange about Credit Rating"). The test is this gate's own (`sentiment.subject_text`, `label_only`, in `content_of`'s order): a framed subject line is
  judged by `MIN_CONTENT_CHARS` (80) as here; any other line needs only 20 characters to be shown (`label_only(..., min_chars=filing_words.SHOW_MIN)`;
  the gate itself still needs 80 to score), so "Initial Public Offer of Jio Platforms Limited" shows but is not scored;
* `text`: the opening whole sentences, up to about 240 characters, never cut inside a sentence (an opening under 100 characters takes the next sentence
  too, up to 400; a single sentence over 240 is kept whole up to 600, longer is not shown); a sentence with an e-mail address, a Tel/Fax/Phone/Mobile
  number or a +91 number is left out; a lead that `filing_text._cut` ended at a word never shows that last part.

The events section is a stored report: the two fields are added when it is served, from `feed_items` by each filing's link (a filing with no feed row is
judged from its own description), so older reports have them too and a lead that arrives later shows at once with a new ETag. If that read fails, the
section is served exactly as stored, without the fields: a missing `words` means not known, never `none`. The text is the company's own words: a page
shows it as what "the filing says", never as FinLit's finding. Tests: `tests/test_filing_words_899.py`.
