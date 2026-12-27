# Writer lane brief: wave 1 (25 Dec 2026)

| Lane | Branch | Documents, in order |
|---|---|---|
| KC-1 | `claude/kc-1-funds-a` | K040-K061, K188, K198 (24) |
| KC-2 | `claude/kc-2-funds-b` | K063-K083, K197 (22) |
| KC-3 | `claude/kc-3-ipo` | K085-K098, K195 (15) |

You are KC-1, KC-2 or KC-3 (your first message says which), a writer lane of the FinLit Knowledge Centre second round, started by the coordinator (session_01BUFeL6xBz8c1EHHE7fuFQb). Report to the coordinator with send_message. Never ask the owner questions.

YOUR DOCUMENTS (wave 1, in this order): your lane's row below
Already written by KC-PLAN, do not redo: K039, K062, K084, K190, K194, K196.

READ FIRST (fetch by name): branch claude/admiring-albattani-ltyrys for CLAUDE.md, finlit-platform/CLAUDE.md, finlit-platform/docs/finlit-ai/KNOWLEDGE-CENTRE.md (the plan, the pipeline P0-P6, what the pilots taught), knowledge-centre-topics.csv, knowledge-centre-overlap.csv (your row per document: path, must_link, must_not_repeat, bank questions, angle) and the briefs research.md, writer.md, checker.md and concept-doc-collisions.csv in knowledge-centre-briefs/. Then branch claude/kc-schema-audit (PR #2575: the schema, kcalc and the audit) and the finished documents K039, K062, K084 (PRs #2587, #2588, #2589) and K190, K194, K196 (#2603-#2605) as the bar.

HOW TO WORK
- Your branch is the one in your lane's row, started from claude/kc-schema-audit. Never push to another branch.
- For each document: a RESEARCHER, a WRITER and a separate CHECKER agent, exactly as the briefs say, to a checker PASS and the audit PASS. At most three documents at once. Test each document on its own as well as beside the others. One commit per finished document, pushed at once so nothing is lost.
- Writing starts now, before launch; NOTHING merges or ships before launch is confirmed. Do not open pull requests yet: when I tell you #2575 is merged, merge main into your branch and open one PR per batch of about six documents. Merges go through the coordinator.
- **Every K lane PR is squash-merged** (the coordinator, 27 Dec 2026), so names removed under the persons rule (no private person named in an enforcement, default or court matter) never reach main from a branch's history. Do not rewrite pushed history to remove them.
- If the pilots' live proof later changes the format, I will tell you; keep every document valid against the schema so a change can be applied to all of them.

RULES
- Quality first: 5,000 words is a floor, no padding, nothing important missed, all 13 sections. No figure, date, limit or rate without a held primary source with its date. Regulation and tax carry "data as of". Rules in force and announced changes are kept apart.
- Education only: describe, never advise; no buy, sell, hold, target or "best". No AI provider or model names. Never copy another site's text.
- Never fetch around a site's refusal: never open nseindia, nsearchives or bseindia; crisil.com and niti.gov.in are closed; if a page refuses, use another primary source or leave the figure out and say so. Never disable TLS verification.
- Never skip, weaken or loosen a test, the audit or a guard. Never touch the server. No secrets anywhere. Never fix another session's branch; KC-PLAN (session_01BUFeL94eyXTyL2Jkmo7xNy) owns the schema, audit and briefs: send it any fault you find there.
- Commit with git -c user.name="Claude" -c user.email="noreply@anthropic.com" and the attribution trailers the system gives you.

REPORT to the coordinator after your first three documents, then after every six: documents finished, words, sources, checker findings and rounds, measured minutes a document, anything blocked.

FINISHED MEANS THE DATABASE TESTS RAN (the coordinator, 24 Dec 2026)
- A document is finished only after the retrieval tests have run against PostgreSQL 16 (UTF-8) and Redis, with TEST_DATABASE_URL and
  TEST_REDIS_URL set, and test_learn_concepts shows 0 skipped. A run that skipped them does not count (KC-2's and KC-3's first guard runs
  had). Re-run any document already pushed on a skipped run.

LESSONS FROM THE CHECKS OF K085-K087 (KC-3, 24 Dec 2026)
- Counting rows in a regulator's list: print every distinct label first. SEBI's archive spells "pre-filing" three ways ("Pre-filing",
  "Pre-Filing", "Pre filing"); the first count found 16 drafts where there were 21 (K087).
- An offer document's cover may name only the ten largest sellers: take ranges and maximums from the full list inside ("The Offer", the
  capital structure). The highest seller cost was first given as ₹178.58; it is ₹182.10 (K086).
- Read what a total includes before tying it to one event: ₹1,346.4 crore was all of a company's exceptional items for the year, of which
  the combination itself was ₹68.1 crore (K085).
- In a cloud container check `echo $ENVIRONMENT` before the tests: a value such as "staging" (CI sets none) makes create_app refuse the
  test settings and gives about 15 false errors. Run with `env -u ENVIRONMENT`. The ladder timing tests fail falsely on a busy machine:
  run them last, on their own (KC-2, 24 Dec 2026).
- tests/test_learn_pieces_gold_873.py is a second retrieval guard: it asks bank questions such as MFD-17 ("Is there an exit load, and when
  does it end?") and wants a named page in the first places. Run it with your document in place as well as test_learn_concepts.
- Run tests/test_learn_760_pieces.py with every document in place (about a minute) besides the two retrieval guards: it fails a piece of
  more than 480 words (a long paragraph between two headings). Split the text under a sub-heading; never change the test (KC-1, 24 Dec 2026).
- For every SEBI or court order a document tells, the checker looks for what followed (appeal, settlement, later order) on SEBI's own pages
  and the court's site: K084's Trafiksol case had left out the tribunal's dismissal of the appeal and the lead manager's settlement (KC-3).
- An order is told only from the order itself, never by way of another that quotes it, unless the page says so (the coordinator,
  through KC-2, 26 Dec 2026). Say only what an order that was read says, with its date and stage (interim, adjudication, final, under
  appeal). For a final order not read, say only that SEBI's list shows it and that FinLit has not read it, and nothing on what it decided.
  Earlier orders that a read order records are told as "the order of <date> records ...", with a line that they were not opened. Name no
  person who is not in an order that was read, and treat no allegation as proved. This holds in every section and the stored facts, not
  only the cases section (lead, risks, FAQ, facts).
- Run the retrieval guards with the finished pilots loaded beside your documents (fresh copies from their branches), not alone only: K039
  and K085 each passed alone but together tipped MFD-17 in test_learn_pieces_gold_873, through K085's heading "Fresh money and exit money".
  A heading with "exit", "load", "direct", "regular", "growth" or "IDCW" is worth that run (KC-3, 26 Dec 2026).
- Three faults KC-1's checkers found most often across K040 to K045 (26 Dec 2026), for every lane:
  1. One start date per rule: a rule that joins two duties begun on different dates is split (the ETF exemption from the 10% company
     limit began 5 March 2021, not 1999; redemption limits applied from 31 May 2016 to new schemes and 1 July 2016 to existing ones).
  2. A rule carries its scope: who it applies to and who is left out (the two-tier benchmark from 1 December 2021 is for growth and
     equity oriented schemes; passive-breach timelines leave out index funds, ETFs and overnight funds).
  3. A date is cited only to a source that prints it (26 August 2026 is printed only in Master Circular para 3.8.9).
  Also: every printed total or average a reader sees has its calc; never write that every figure was run in kcalc unless it was.
- Rule dates the audit cannot see (26 Dec 2026), for every checker:
  1. A master circular's footnote ("Inserted vide circular ... dated X") gives the circular's issue date, not the rule's start. Open the
     circular for its own start (KC-3: CIR/CFD/DIL/2/2011 of 16 May 2011 applies to prospectuses filed on or after 15 June 2011). If it
     is not read, date the rule "consolidated" by the text held and keep the circular's date in the instrument.
  2. "With immediate effect", "implement immediately", "from the date of this circular", "from the date of issuance" or no start at all:
     basis "issue", dated by the circular cited as the source. "start" is only for a source that prints a date of its own (KC-2, 26 Dec 2026).
     When the cited source is a later compilation or letter that dates the older circular ("effective from the date of issuance" of the
     circular of 7 August 2009), that date is the source's own: "start", with start_read quoting it (KC-2's K067 r39).
  3. other_dates is not printed: any older start goes in the rule or its instrument (the audit now checks full dates).
  4. Every rule has applies_to, in the words of its source; a changed date is re-read and recorded (old, new, page, quote).
