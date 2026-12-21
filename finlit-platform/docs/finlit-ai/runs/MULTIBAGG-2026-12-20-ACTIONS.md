# What the 20 Dec 2026 member run led to

The run: `MULTIBAGG-2026-12-20.md` (the owner, parts M1 to M8). Every gap and fault became a workspace task, or a note on the task that
already covers it. Each is routed to one session. Recorded by the FinLit AI coordinator on 20 Dec 2026, 14:50 UTC.
Rule for all of them: nothing from Multibagg is copied. FinLit's figures come from its own data, filings and official sources, and the
wording describes, never advises.

## The scores at a glance
| Part | What | Multibagg | FinLit |
|---|---|---|---|
| M2 | Figure checks against BSE (their reports) | 13 match, 2 differ (UltraTech, Cement report) | not checked in M2 |
| M3 | Largest company's latest-quarter revenue against BSE, 5 industries | 3 of 5 shown, all match | 5 of 5, all match |
| M3 | Source links in the report | 0 | 5 to 9 per report |
| M2 | Reports older than 90 days | 52 of 257 | 0 |
| M5 | 13 head-to-head prompts (pass / partial / fail) | 4 / 7 / 2 | 10 / 3 / 0 (6 Dec: 7 / 9 / 10) |
| M6 | 30 industry prompts: answered / figures / sourced / current | 23 / 26 / 8 / 21 | 22 / 25 / 27 / 25 |
| M8 | Speed: company page / Banks report / profit answer (s) | 2.7 / 0.9 / ~11 | 1.3 / 1.9 / ~21 |

## New tasks (workspace, 20 Dec)
| Task | What | Owner |
|---|---|---|
| #866 | FinLit AI never ends on a working note or planning text (M6 Q3, Q5, Q6) | B7 session |
| #867 | Answer hygiene: no unrelated "Since you last asked", no internal tool names, names not codes, never a competitor as source, profit/P/E basis stated and both given, one date per event, AI past-chat search | D16 session |
| #868 | Answers use FinLit's own deep reports and KPI facts first (M6 Q5, Q6, Q7, Q10, Q11, Q16) | B3 session |
| #869 | Three live report faults: Banks blank repo-rate number, Pharma two median P/Es, quick vs full data date | data-even session (first) |
| #870 | Per-bank KPI table (CASA, NIM, GNPA, NNPA, PCR, credit cost, CRAR/CET1, RoA, RoE) in bank reports and on bank company pages, never 0.00 | data-even session (next) |
| #871 | STANDARD.md: new aspects (value chain, product split, seasonality, pricing power, ESG metrics with BRSR, schemes heading, industry KPI tables per company, regulatory transition per company, highlights box, named mid-size snapshots) | A3-odd session (A11) |
| #872 | Audit checks for every fault seen on either site (missing number in a sentence, two values for one measure, stale or mislabelled period, bank revenue label, 0.00 KPI, basis missing, parts not adding up, EBIT above EBITDA unexplained, undated source, targets or "overvalued") | A3-odd session |
| #873 | Head-to-head: the 20 Dec results on the scorecard, the 30 M6 prompts in the set, each weaker prompt's cause and fix (B8, D9) | A12b session |
| #874 | Company page P/E basis (HDFC Bank 16.85x matches neither filed basis) | data-even after #870, or the team |
| #875 | Plans: figures that disagree (AI 300 vs counter 100; watchlists 50 vs 1/4/8) | the team |
| #876 | /ai address shows Page not found | the team |
| #877 | Home page full reload never reports loaded (48 s) | the team (launch: speed) |
| #878 | Alerts page counts disagree (0 active, 50 triggered, 160 unread) | the team |
| #879 | Search card says Reliance not rated while its page shows Prism 59.5 | the team |
| #880 | Internal job alert shown in FinLit AI ("FinLit job failing: data-shadow"); data-shadow waiting since 17 Dec | the team and C2 (C0) |

## Gaps already covered by a task (notes added on 20 Dec)
| Gap seen | Task | State on 20 Dec |
|---|---|---|
| WhatsApp alerts | #859 | code live 19:04 IST; the channel was not yet visible to the owner at 19:51 IST |
| Morning brief | #831 (D10) | PR #1837 green, waits behind the C0 merge hold |
| Broker sync | #816 (D14) | PR #1815 green (Upstox first), waits behind the hold |
| Phone push, reminders, concall alert kind, email for every alert kind | #854 (D15) | PR #1878 green, waits behind the hold |
| Alternate data (UPI, vehicle registrations, GST) | #826 (A9) | merged 20 Dec 08:15 UTC; live check of the first run open (the owner saw AMFI only on /macro) |
| AI memory and past-chat search | #781 (D18) | memory works as designed (on the member's word); AI-side past-chat search is #867 point 7 |
| Filing feed empty on Sunday | #773 (C0) | fits filing-feed-check not having run; #1886 in CI |
| Deep report coverage: Multibagg lists 257 reports, FinLit plans 227 | #862 (A3-auto, step f) | compare the two lists by industry; add any NSE industry FinLit lacks |

## Decided not to copy
- **Price targets, "Strong Buy" and labels such as "OVERVALUED".** These break FinLit's wording rule (describe, never advise). Estimates
  without a target need a licensed source; not planned.
- **Concall transcripts and audio on the concall page.** The team removed them by decision (task #339: "remove the listen feature from this and
  transcript feature, just give document and ai summary feature in concall"). FinLit keeps documents and the AI summary with page references.
  Not reopened without the team.
- **A flat list of 257 reports with duplicates.** FinLit keeps the NSE levels (macro sector, sector, industry, basic industry).

## Multibagg's faults FinLit must never repeat (all in #872's audit checks)
Undated sources (22 of 30 answers); reports past 90 days and a date label that does not match the data period; bank "revenue" that is
interest earned only; a negative "financing profit" for a profitable bank; 0.00% NPA placeholders; P/E with no basis; totals that do not add
up; contradictory plan terms; a stale feature with no notice (evening brief not sent for 10 sessions).

## Next run
First Monday of January 2027 (4 Jan), and after the A3 batches and the merge-hold PRs are live: the same eight parts, so each row above is
measured again.
