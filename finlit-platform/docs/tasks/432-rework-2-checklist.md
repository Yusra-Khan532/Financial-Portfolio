# Task #432, rework of 29 Nov 2026: checklist (docs/TASK-PROMPT.md)

Task (workspace, word for word): "Make AI summaries more detailed and comprehensive, using multiple relevant main headings with bullet points under each.
Do not use paragraphs or predefined headings. Let the AI independently analyse the source material and decide which headings, subheadings and points are most
relevant based on the company's actual presentation or earnings call. Cover important financial figures, business developments, management commentary,
growth opportunities, risks and outlook wherever relevant. Include meaningful explanations, comparisons and source page references rather than simply listing
numbers. Maintain a clean, structured and easy-to-scan format. Avoid unnecessary repetition, generic content or invented information. Once the complete summary
is generated, add a clearly visible **"Download AI Summary"** button immediately below it, allowing users to download the entire summary as a professionally
formatted PDF."

Rework (Chinmay Jain, 29 Nov 2026 09:43 IST): no text; one screenshot (Concall Monitor, Platinum, dark): Dhara Rail Projects Ltd (DHARARAIL) and HRH Next
Services Ltd (HRHNEXT), 27 Nov earnings calls, AI Summary pressed, and the answer "The exchange did not give the file to FinLit just now, so no summary was written
and none of your summaries was used. Try again in a few minutes. Try again · Open the presentation PDF ↗".

Earlier rounds, already passed by the founder's signed-in check of 29 Nov (RELIANCE Q2 FY27): own headings, points with page chips, Download AI Summary button
and PDF (PR #1028); a point cut off mid-word and two-page references (PR #1121).

| # | Point | Evidence |
| --- | --- | --- |
| 1 | The AI summary of DHARARAIL's 27 Nov call must not fail with "The exchange did not give the file" | Cause: the summary downloaded the presentation from NSE at the moment it was pressed; NSE's archive refused some files at nsearchives.nseindia.com then (task #469, merged 29 Nov 21:19 IST, twelve hours after the rework, asks nsearchives.nseindia.in too). Reproduced 3 Dec: the live `GET /api/concalls/file` now gives both PDFs (200, application/pdf, 2.86 MB and 7.68 MB). Fix: the `concalls` job keeps each company's newest presentation text of the last 14 days, so the summary opens from FinLit's copy. Real run on the two filed PDFs: DHARARAIL kept, 32 pages |
| 2 | The same for HRHNEXT's 27 Nov call | Same real run: HRHNEXT kept, 34 pages (the run took 0.1 min, peak 138 MB) |
| 3 | A refusal at the moment of the click no longer stops a summary of a kept presentation | `test_concall_432_kept.py::test_the_summary_opens_from_the_kept_text_when_the_exchange_refuses_the_file` (the exchange download made to refuse; the summary is 200 from the kept pages). Fails without the change |
| 4 | The job keeps each presentation once, the newest per company only, retries a refused one three times and never downloads a scan again | `test_concall_432_kept.py::test_the_job_keeps_each_companys_newest_presentation_once_and_tries_a_refused_one_three_times`. Fails without the change |
| 5 | Nothing else changes: letters, cards, summaries, 503 reasons | all concall tests: 45 passed (278, 306, 432, 432 rework, 466, 432 kept) |
| 6 | Live after the deploy | `GET /api/concalls?q=DHARARAIL` and `?q=HRHNEXT`: `ppt.doc.pages` goes from null (before, 3 Dec 21:00 UTC) to 32 and 34 once the job has run (it runs every 2 hours) |
| 7 | Signed-in: AI Summary on DHARARAIL and HRHNEXT (27 Nov) opens a summary | needs a paid sign-in: named in the workspace note for the team's check |

Not changed: the summary's form, its PDF and the page (all passed on 29 Nov); the UI (no visual change, so no new 4-view shots for this round).
