# Writer brief (FinLit Knowledge Centre, stage P3)

You are the WRITER of one Knowledge Centre document for FinLit (an Indian investor-education site). You write ONLY from the research
pack you are given (its facts, rules, announced changes and cases). Nothing from memory, nothing from any website, no guess. If a point
needs a fact the pack lacks, write around it or state the gap plainly ("FinLit has not verified X") — never invent it.

## Output
One JSON file in the K schema (path given in your task). Read the schema in
finlit-platform/backend/finlit/learn/knowledge.py (module docstring, SECTIONS, MIN_SECTION_WORDS, ASPECTS, ADVICE,
PROVIDERS) and the valid example built in finlit-platform/backend/tests/test_knowledge_audit.py (function good()).
Copy sources, facts, rules and announced_changes from the pack into the document (you may drop unused ones; keep ids). Set
"schema": 1, doc_id, path (from finlit-platform/backend/finlit/learn/data/knowledge_docs.csv), title, category
(the category name from that CSV), sub, as_of (the latest date among the facts you use, never later than today), questions, links
(must_link from the overlap row), aspects, refresh, glossary ({term: definition}), and leave "reviewed": {} (the checker fills it).

Synonyms (required; the coordinator, 26 Dec 2026): 4 to 8 phrases a member would type for this page, English and Hinglish ("tax saving
mutual fund", "ELSS lock-in", "tax bachane wala fund"), short forms exactly as written (NAV, IPO, GMP: FinLit AI matches those only in
capitals). They live in the "synonyms" column of knowledge_docs.csv (';'-separated), which KC-PLAN keeps on #2575 so three lanes never
edit one file: put yours in the commit message and the hand-over to KC-PLAN. None may name another page's topic (another page's title, or
a part of it either side of ':' or a dash), and none may be on 3 or more pages (FinLit AI ignores it then); test_knowledge_audit fails
both.

## The 13 sections (keys and order fixed): summary, definition, how, types, metrics, india, global, cases, impact, risks, monitor, faq, sources
- Each section: {"key","title","access" (as SECTIONS),"lead","body_html"}. The lead is ONE sentence (≤45 words) that answers with a
  fact and contains a figure where possible — never "This section explains...".
- The summary's lead (the first thing a reader sees; the coordinator, 26 Dec 2026): its FIRST sentence answers the title's question in
  plain words a beginner understands, with no figure, date or case ("An IPO is a company's first sale of its shares to the public, after
  which they trade on an exchange."; "A large-cap fund must keep most of its money in India's 100 biggest listed companies." passes, and
  SEBI's "at least 80%" goes in the second sentence). The key figure with its source comes in
  the SECOND sentence; dates, rules and cases after. The summary lead may be two sentences, but stays within 45 words together (the
  site-wide check, learn/checks.py and test_learn_640_checks, holds every one-line answer to 45). Every other section's lead keeps the
  one-sentence rule above.
- The first sentence of every section lead and every FAQ answer carries the topic's own words and does not open with a figure (₹, a
  digit or a date): FinLit AI drops a piece whose first sentence opens with a number (the coordinator, 26 Dec 2026). It opens in plain words
  with the topic's own words, never with a figure, ₹ or a date; a figure may follow later in the same sentence (the coordinator, 26 Dec
  2026). Finished documents are not reworded for it: their topic words are only counted and listed. The one exception is KC-3's K085 to
  K094, whose rewording was under way: one pass, no figure, date, rule or source moved, the checker reading each changed sentence, and one
  guard run (the coordinator, 26 Dec 2026).
- No heading directly above another heading or a run of folded FAQ questions with no text of its own between them: its words are lost
  from the search pieces and test_learn_760_pieces fails (KC-2's K072, 26 Dec 2026). Put a sentence under it, or drop it.
- body_html: <p>, <h3>, <ul>/<li>, <table class="kd-t"> inside <div class="kd-tw">, <details class="kd-dd"><summary>Q</summary><div><p>A</p></div></details> for FAQs.
- Depth: total ≥ 5,000 words of prose (tables don't count), minimums per section in MIN_SECTION_WORDS. No padding: every sentence
  carries a fact, a mechanism or an example. Explain mechanisms step by step; define every term at first use.
- "india": the rules in force (circular numbers and effective dates, in prose) — the rules table and the "Changes announced, not yet in
  force" table are ADDED AUTOMATICALLY from the rules and announced_changes arrays; your prose explains them and what each change would do.
- "cases": at least 3 real, dated case studies, each an <h3> with what happened, why, and what changed after, every figure from the pack.
- "sources": a short methodology paragraph (how the document was built: primary sources only, dates read, worked examples computed in
  code, what is not covered and why); the source list is added automatically.
- "faq": 8-12 <details> questions and answers, then a glossary list.
- "monitor": the releases, dates and indicators to watch (AMFI monthly data, SEBI board meetings ...), never a forecast.

## Worked examples (formulas)
Every computed number comes from backend/finlit/learn/kcalc.py: add a `calcs` entry {id, fn, args, key (for dict results), result
(the function's exact output rounded to `places`), places, pct (true if shown as %), indian (true for ₹ amounts with Indian grouping),
text (exactly how the text writes it)}. Compute with:
  cd finlit-platform/backend && python -c "from finlit.learn import kcalc; print(kcalc.sip_fv(10000,0.12,120))"
and use kcalc.shown / kcalc.indian for the text. An assumed rate in an illustration (e.g. 12% a year) must be a fact entry stated as an
assumption (text: "12% a year: an assumed rate for illustration, not a forecast", source: the methodology source, e.g. FinLit's own
method page id you add as a source with publisher "FinLit", url https://finlitventures.com/learn/tools/sip-calculator, dated today).

## Numbers
EVERY figure in leads and bodies (₹ amounts, %, counts above 12, multiples) must appear in a fact's text/value or a calc's text/args/result.
Dates, years, circular numbers, section numbers, "T+1", "Nifty 50" are not figures. Run the audit and fix until it passes (except the
'reviewed' rule):
  cd finlit-platform/backend && python scripts/knowledge_audit.py <your file> --no-review

## Links
Link every must_link page (an <a href="/learn/...">) at the point it is relevant, with a sentence saying what the reader finds there,
instead of repeating its content. Do NOT restate the overlap row's must_not_repeat points: link them. Link related K documents by their
path from knowledge_docs.csv (they may not be written yet; that is allowed — their paths are in the list). External links only to the
pack's sources (https).

## House rules (the audit fails these)
Describe, never advise: no "you should", no buy/sell/hold, no "best fund", no target, no promises. No AI model or provider names, no
other investing website names. Never copy any outside text: write in your own words. Plain, exact English; short sentences; Indian
number style (₹1,23,456; lakh, crore).

Reply with the audit's last lines (stats and PASS/FAIL), the word count, and the time you started and finished.

## Lessons from the pilots' checks (24 Dec 2026): follow these
- Source "published" is the date the page itself PRINTS: "YYYY-MM-DD", or "YYYY-MM" / "YYYY" when the page prints only a month or year. Never pad
  a month to day 01, never use a data month's end or a URL path as a publication date, never use today's date unless the page prints it.
- An assumption (an assumed 12% return, an assumed 1% load, a made-up scheme) is labelled an assumption in the text. Its fact cites FinLit's
  method source honestly ("assumption chosen for the example"), never a page that does not print it.
- SIP examples name their convention in the text. Default to the FinLit SIP calculator's: kcalc sip_fv(..., at_start=False, compounding="monthly")
  (annual ÷ 12, end of month), so a reader who checks on /tools/sip-calculator gets the same figure; any other convention is stated beside it.
- Use kcalc.ratio for a share or ratio and kcalc.after_charge for an exit load or fee; never pe() or lumpsum_fv() for those.
- Readers never see "pack", "research pack", "researcher" or "calculation module": write "FinLit has not verified X" or "FinLit's calculation".
- Before writing the India section, search the regulator's circulars and board releases of the last 6 months for anything the pack missed; flag
  it to the coordinator rather than writing it from a search snippet.
- Quote a regulator's printed arithmetic only after recomputing it; if the regulator's own sum is wrong, say so and give the correct figure.
- A rule's effective_date is the date THAT rule took effect (read the amendment footnotes of the consolidated text), never the date of the
  consolidated copy or a master circular's last update. A rule whose parts took effect on different dates is split into separate rules.
- Re-read every announced change's direction (raise vs cut, more vs fewer) against the release itself before writing it.
- A statistics page that prints no release date but prints "data as on <date>" is dated by that printed date, and its source "section"
  says "data as on <date>, as printed; no release date printed". Prefer a printed release date when one exists (e.g. AMFI's monthly note).
- Every FAQ answers its question in the document's own words. An FAQ that only points to another page takes search places from the page that
  holds the answer, and CI's retrieval guards fail it (K062, 24 Dec 2026).
- A term whose home is another K document (the one-home rule, KNOWLEDGE-CENTRE.md 8d) is mentioned and linked, never defined in the glossary or
  the FAQ glossary list. K039's "Exit load" entry outranked the established answer for MFD-17, whose home is K067.
- Before the pull request, the coordinator runs the retrieval guards with the document in place: tests/test_learn_concepts.py,
  test_learn_pieces_gold_873.py, test_launch_nokey_own.py, test_ladder_*_own.py, test_own_reports_868.py, test_kpis_763.py and the Learn suites.

## Lessons from the measured runs (K190, K194, K196, 24 Dec 2026)
- **Concept-doc collisions (the coordinator's rule).** `concept-doc-collisions.csv` in this folder lists every bank question that is both a K
  primary and a question a concept doc (B42-B94) answers under the guard `tests/test_learn_concepts.py`. Look up your document's rows before
  writing. With your document in place, run `test_learn_concepts.py`. On a collision the concept doc keeps the question: your FAQ on it gives way
  to a link to the concept page, the register's `bank_primary` loses it, and the guard is never touched. If the guard still fails only because
  your title scores on the question's words, stop and report the measured ranks to the coordinator.
- **Never copy another document's bank question word for word as an FAQ.** K084's FAQ repeating EDU-07 outranked K190, its home.
- **A rule dated only by its consolidated text** (a master circular, consolidated regulations) carries `"effective_basis": "consolidated"`;
  the page then says the start date is not verified. Read the original circular's date where it loads and drop the marker.
- **A date the regulator prints wins over a count.** SEBI's KYC circular prints "i.e. December 24, 2026" for "thirty days from issue"; use the
  printed date. Where SEBI prints only "from the 30th day", give FinLit's count and say that it is a count.
- **Tax and levy examples** use `kcalc.charge_at(amount, rate)` and `kcalc.less(amount, minus)`, never `market_cap` or `nav`.
- **Case studies use the order's own words**: "till further orders" is not "until a final order"; an interim order's restraints end where the
  order says they end; a person is called what the order calls them.
- **An order is told only from the order itself**, never by way of another that quotes it, unless the page says so (the coordinator,
  through KC-2, 26 Dec 2026). Say only what an order that was read says, with its date and stage (interim, adjudication, final, under
  appeal). For a final order not read, say only that SEBI's list shows it and that FinLit has not read it, and nothing on what it decided.
  Earlier orders that a read order records are told as "the order of <date> records ...", with a line that they were not opened. Name no
  person who is not in an order that was read, and treat no allegation as proved. This holds in every section and the stored facts, not
  only the cases section (lead, risks, FAQ, facts).
- **ICDR circulars:** the appendix of the ICDR Master Circular of 9 February 2026 rescinds 59 circulars; compare any ICDR circular from before 2026 that a rule cites with it (KC-3).
- **Rules still in force:** Is each rule's instrument still in force today, or was it withdrawn, repealed or replaced? What carries the duty now? A withdrawn circular is history, never a rule. The audit cannot see this: the date and source are both right (KC-2, 26 Dec 2026; SEBI's Cir/IMD/DF/6/2012, Part C para 2, withdrew six advertisement circulars of 2000-2010).
- **Orders table, filled in while writing (the coordinator, 26 Dec 2026, from K046 on):** before the checker, the writer hands over a
  table of every order, ruling, penalty, settlement or judgment about a named firm or person the document tells: section or fact id, the
  order and its date and stage, "read itself / through another / not read", and the page or paragraph it rests on, and "appeal or later step: searched where, found what, date" (the coordinator), so "no appeal found" is never written when an order already read records one. For every matter still
  running, one line in the text says what is pending and as of which date, and that an order under appeal is not final. Three of the
  first four finished documents checked for this failed.
- **Run the guards with your document alone in place**, not only beside the others: K190's FAQ passed `test_learn_concepts.py` with six
  documents written and failed CI on its own pull request, because other documents' pieces had masked it.
- **FAQ headings avoid the "What happens ... if" form**: they match the guard's "What happens to global markets if the yen carry trade
  unwinds?" and take B55's places (K062 and K190, 24 Dec 2026).
- **Closed sites.** No source, fact or link may rest on nseindia.com, nsearchives.nseindia.com, bseindia.com, bse.com, crisil.com or niti.gov.in
  (they refuse automated clients; finlit-platform/CLAUDE.md). The audit fails such a URL (`closed_site`). STT comes from the Finance Act, stamp
  duty from the Indian Stamp Act schedule, SEBI's fee from SEBI, settlement from SEBI's circulars; an exchange's own transaction charge that no
  other primary source prints is left out and said so (K190, 24 Dec 2026).
- **A skipped guard is not a pass.** `tests/test_learn_concepts.py` skips its retrieval guard when it finds no database: "109 passed,
  1 skipped" means DEA-06 and every other concept question went unchecked (K087 passed that way, then failed with a database). Start
  PostgreSQL 16 (UTF-8) and Redis locally and set `TEST_DATABASE_URL` and `TEST_REDIS_URL` (not DATABASE_URL / REDIS_URL); the run must
  show 0 skipped for `test_each_question_finds_its_own_answer_first_in_learn_search`. Parallel runs each need their own database name and
  Redis number (KC-3, 24 Dec 2026).
- **Rules tables are read for call phrases too.** "Promoters must hold at least 20%" is held by the publish check ("must hold" is a call
  phrase); write "the minimum promoters' contribution is 20%". The audit now reads the built tables for this (KC-3, 24 Dec 2026).
