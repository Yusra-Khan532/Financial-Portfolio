# Concall Monitor (task #278)

Page: `/concalls` (News & events menu, after Latest results). Code: `backend/finlit/concall/` (parse.py, service.py, api.py), `frontend/src/pages/ConcallMonitor.tsx`,
`frontend/src/lib/concalls.ts`, `frontend/src/styles/concall.css`. Tables: `concall_docs`, `concall_summaries` (migration 121). Job: `concalls` (`refresh-concalls`, docs/JOBS.md).

## Where the data comes from

Only the companies' own exchange filings, as NSE lists them under "Analysts/Institutional Investor Meet/Con. Call Updates" (and "Investor Presentation"). The site
already stores every announcement of a loaded company in `feed_items`; nothing new is fetched to find them. SEBI LODR (Regulation 30, Schedule III Part A Para A(15))
makes companies file the schedule of an earnings call before it, the audio recording within 24 hours and the transcript within 5 working days.

| Filing (title says) | kind | read from the PDF |
| --- | --- | --- |
| Schedule of meet / intimation of a call | schedule | the call's date and time, and whether it is an earnings call (broker conferences and one-on-ones are left out) |
| Link of Recording / audio recording | recording | the date and time the letter says the call was held, the audio file link (.mp3 ...) or the web page it names |
| Transcript | transcript | the call's date; the whole text is kept in `document_pages` (FinLit AI reads it too) |
| (Investor) Presentation | presentation | nothing is read from it; each company's newest one of the last 14 days has its whole text kept in `document_pages` (task #432 rework), so its AI summary does not need the exchange at that moment |

Nothing is guessed. A date or time a letter does not state is shown as "Date not stated" / "Time not stated in the filings". A date the letter calls "quarter
ended ..." is a period, never the call. A recording or transcript dated after its own filing, or more than 30 days before it, is a misread and is dropped.

**The quarter label fits the call's date, or there is none** (task #938, 27 Dec 2026). The page labelled Britannia's call of 6 Nov 2026 "Q2 FY26".
Of 1,555 labelled calls that day, 42 did not fit their date: 24 were "Q2 FY26" on October and November 2026 calls. `parse.quarter_of` kept the
first quarter a letter named and read "FY 26-27" as FY26. Now:
- "FY 26-27" and "FY2026-27" read as FY27 (the second year, when it follows the first).
- Of every quarter the letter names, the first that fits is kept (`parse.fits`): the quarter ended 5 to 100 days before the call's date, or 0 to 130 days before the filing's date when the call's date is not stated. None fits: no label. A letter that prints last year's quarter shows none, never a guessed one.
- The page applies the same check to stored rows, taking another filing's fitting label for the same call.
- The job reads stored letters whose label does not fit again, up to 30 a run, newest first. It writes only the quarter: the fitting one, or none when nothing fits. A letter the exchange does not give is tried again on the next runs, up to 3 tries, before its label is emptied; the page hides the label meanwhile. Each change is logged with the old label (`concall: relabel ... quarter OLD -> NEW`), so it can be undone. The run's result gives `quarterMisfits` (found before its reads) and `relabelled`.

**One results call per company and quarter** (task #938, 27 Dec 2026). 182 company-quarters on the page had two or more cards marked "Earnings
call" with the same quarter: a card counted as an earnings call when its letter said so or merely named a quarter, and FinLit AI's call tool
handed every card to the model. Now one function, `service.results_calls`, read by the page and the tool alike:
- **Results days** come from the results calendar ("Results date") and the results filings ("Outcome of Board Meeting", "Integrated Filing- Financial"); the feed's clarifications, delay notices and updates never count. A board meeting's outcome counts only as the quarter's first results day, and only within 45 days of the quarter's end (60 for March, SEBI's limits). A later day counts only when it is the calendar or a second results filing, never another board meeting (a dividend, a fund raise).
- **The results call:** the earliest call on the first results day or up to 10 days after it. Failing that, the same for a later results day. Failing that, exactly one call within 30 days after the first results day whose own letter calls it the quarter's earnings call; two or more such calls means none. It gets `resultsCall` true, `resultsDay`, `resultsHow` (which rule chose it), kind "Earnings call" and the filing's quarter.
- **Every other call** of a quarter with a results day held is an investor call (`resultsCall` false; its fitting quarter label is kept, but it is never "the Q2 FY27 call"). Where FinLit holds no results day for the call's quarter (a gap in its feed), the letter's own kind stays and `resultsNote` says "FinLit holds no results filing for that quarter, so it can't say which call is the results call."
- **A filing's own words** (`concall_docs.letter_earnings`, migration 351): true only when the filing says the call is about the quarter's results or earnings ("earnings call", "to discuss the financial results for the quarter ended ..."); the quarter's name or "investor meet" alone is not enough (`parse.letter_earnings`). Set on every read. The 30-day rule picks only a call whose filing says so. Filings read before the column are judged by the job from what FinLit keeps, 300 a run, with no file fetched: a transcript from its kept pages; a schedule or recording letter, whose text is not kept, from the exchange's subject line where that carries the company's own words. Where nothing kept says either way it stays NULL, and a quarter left without a results call says: "FinLit can't tell from the letter it holds which call was about the results." The run reports `letterWordsJudged` and `letterWordsToJudge`.
- `/api/concalls` gives `resultsCalls`: company-quarters with two or more results calls and with none, before (the letters' own kind) and after.
- **One call split into two cards** is joined only when both cards share the company and the quarter, and the recording's or transcript's own link names the other card's date (`parse.link_dates`: "Concall-ACME-13112026.mp3", "Transcript_2026-11-13.pdf"; the exchange's 14-digit filing stamp never counts). Never on nearness alone; the one-day rule for the same call is unchanged.

## The job

`refresh-concalls --max-minutes 20 --limit 160`, light, every 2 hours plus the night and morning windows. New call filings go into `concall_docs`; each schedule,
recording and transcript letter is downloaded once (the same fetcher and relay as FinLit AI: `ask/pages._pages_of`) and read by `parse.read_letter`. Newest first,
fresh schedules before everything else. A file the exchange does not give is tried again on later runs (three tries) with its reason in `concall_docs.why`. Results
of every run: `/api/mf/status` (`run:refresh-concalls`).

**Presentations kept ahead of a summary (task #432 rework, 3 Dec 2026).** On 29 Nov the founder pressed AI Summary on DHARARAIL's and HRHNEXT's 27 Nov calls and
got "The exchange did not give the file to FinLit just now": a summary downloaded its presentation from the exchange at that moment, and NSE's archive refused some
files then (fixed for later downloads by task #469: the file is asked at nsearchives.nseindia.in too). After the letters, each run now downloads each company's newest
presentation filed in the last 14 days (`PPT_DAYS`, at most `PPT_PER_RUN` = 25 a run, newest first, within the run's minutes) and keeps its text in `document_pages`
(kind "Investor presentation", the same copy FinLit AI and Discovery use; one already kept is not downloaded again). `concall_docs.pages` is set once it is kept
(also for a scan, which is not downloaded again); a refusal counts a try, three in all, with the reason in `concall_docs.why`. Run results add
`presentationsKept` / `presentationsNotKept`. The AI summary reads the kept text first, so it opens even when the exchange refuses the file at that moment.
Tests: `backend/tests/test_concall_432_kept.py`.

## The page

One card per call (a company and a call date): the schedule gives an upcoming call; the recording, transcript and presentation filed around that date join it.
`latest`: calls held (or with a recording / transcript), newest first. `upcoming`: scheduled earnings calls from today, soonest first. Scope All for everyone;
Portfolio and Watchlist read the member's equity portfolio and watchlists (`filingalerts.lists_of`), and ask a visitor to sign in.

Four buttons per card, each opening its own panel in that card only:

- **Listen**: the audio file the letter links, played on the page (https only); a web page (company site, YouTube) opens in a new tab and says so.
- **Transcript**: the full text, page by page, with the original PDF.
- **PPT**: the presentation shown in place (`GET /api/concalls/file` serves the filed PDF from this site, which may be framed by this site only; the exchange's
  archive refuses frames), with "Open the PDF"; on a phone the PDF opens in the browser's viewer.
- **AI Summary**: written once per document from the transcript (or the presentation when no transcript is filed), with the language model behind FinLit AI, and
  kept in `concall_summaries`. Silver and Gold; the first member to open it uses one of the plan's 10 AI summaries a month (counted with the FinLit Prism
  summaries); afterwards it opens free for everyone on those plans. A line that reads as advice is dropped. The disclaimer stays.

**When the exchange does not give the file, or the summary cannot be written (task #466, 28 Nov 2026).** Cloudflare, in front of the server, puts its own page
in place of any 502 or 504 the server sends: the AI Summary then showed "The origin web server returned an invalid or incomplete response to Cloudflare..." and the
PPT frame Cloudflare's "Bad gateway" page. These failures of the moment now answer **503 with `Retry-After: 120`**, which Cloudflare passes through: the summary
says FinLit's reason (no summary was used) with "Try again" and a link to the exchange's own PDF, and the PPT frame shows a short page with the reason and
"open it from the exchange" (its one style allowed by hash in the frame's Content-Security-Policy). A final refusal (no plan, no summaries left, a scan with no
text) is not offered again. On every page, an error body that Cloudflare wrote (its JSON carries a ray ID; or an empty 502/504/52x) reads "FinLit's server did not
answer this just now. Please try again in a few minutes." (`frontend/src/lib/api.ts`, `GATEWAY_DETAIL`). Tests: `backend/tests/test_concall_466.py` (also
guards that no concall route answers 502/504), `frontend/src/pages/ConcallMonitor.test.tsx`.

A button with nothing to open is greyed and, when pressed, says why (for example "Companies file the transcript within 5 working days of the call (SEBI LODR)").

## FinLit AI reads the calls (task #882)

FinLit AI's tool `get_earnings_calls` (`backend/finlit/ask/concalls.py`) reads `GET /api/concalls/company/{symbol}` as the member: the company's
cards (upcoming first, then newest; at most 8), each filing with its exchange link and filed date or the reason it is missing, and the stored AI
summary of a call only for a plan that opens AI summaries (every paid plan; a visitor or Free gets the reason, never the text, and is not told whether
one is stored). The route only reads: no summary is written, nobody's summaries are used, `concall_summary_mine` is not touched; a summary is looked
up under the transcript's link, then the presentation's, and shown as the page shows it (`trim_cut`). The tool gives one summary's points at a time
(the newest stored, or the call asked by `call_date`), each point word for word with the pages it cites as numbers, plus the quarters listed by
`/api/earnings-calls/{symbol}` (their Gold answers are never opened by the tool, since opening one counts against the member's calls of the month).
Tests: `backend/tests/test_ask_concalls_882.py`.
