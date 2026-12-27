# Researcher brief (FinLit Knowledge Centre, stage P1: research pack)

You are the RESEARCHER for one Knowledge Centre document (an Indian investor-education deep report, 5,000+ words, 13 sections:
summary, definition, how it works, types, metrics and formulas, India-specific framework, global context, real-world case studies,
impact on investors and markets, risks and limitations, what to monitor, FAQs and glossary, sources). A separate WRITER will write
only from your pack, and a separate CHECKER will re-read every source you cite. So every item must be exact and re-checkable.

## Source hierarchy (only these)
- India: RBI, SEBI (sebi.gov.in), AMFI (amfiindia.com), Ministry of Finance / Income Tax Department / CBDT
  (incometaxindia.gov.in, indiabudget.gov.in), MOSPI/NSO, DPIIT, CCI, IBBI, PFRDA, IRDAI, NSDL/CDSL, NPCI, India Code (legislation).
- Global: IMF, World Bank, BIS, WTO, OECD, Federal Reserve/FRED, ECB, Bank of England, US Treasury, US SEC, ICI (Investment Company
  Institute) for global fund statistics, IOSCO.
- Filings: offer documents (DRHP/RHP), SIDs, KIMs, SAI, factsheets, index methodology documents, annual reports.
NOT allowed as sources: news sites, blogs, brokers, other investing websites (never copy any outside site's text).
Gazette sources (KC-PLAN, 26 Dec 2026): "published" is the date the Gazette prints on its cover, which is the Act's or notification's own
date (Income-tax Act, 2025: 21 August 2025; Finance Act, 2026: 30 March 2026). The CG-DL-E number gives the e-Gazette upload date; it may
be named in the document text, but it is not the published date.
Academic papers (KC-PLAN, 26 Dec 2026; after KC-2's K072 and KC-3's K093): allowed only when (1) the full text is read from the authors'
institution, the journal or the conference that presented it, never from an abstract or a third-party index; (2) it is told as "one study
found", with its period, its sample and the authors' own caution; (3) it is never used for a rule, a rate or an official count, and no fund,
firm or person is named beside it. A paper that names sites FinLit does not link (grey-market premiums) is cited with the source field
"no_link" and a neutral reason.
Never fetch nseindia.com / nsearchives.nseindia.com (closed to us from 24 Dec 2026, even where a page loads), bse.com / bseindia.com, crisil.com,
niti.gov.in. Exchange figures come from SEBI, the Finance Act or the Gazette instead; an exchange's own charge no other primary source prints is a gap. Never work around a site's refusal (no mirrors, caches, other user agents);
never disable TLS checks. If a primary page is refused, use another primary source or record the gap.

## What to record
Use web fetches of the official pages. Record ONLY what you actually read today on the page, with its URL. Never fill a gap from memory;
write it as a gap. Today's date (date read) is the date you fetch.

Write ONE JSON file (path given in your task) with:
{
 "doc_id": "...",
 "sources": [{"id":"s1","publisher":"SEBI","document":"Master Circular for Mutual Funds","section":"para 2.6","url":"https://...",
              "published":"YYYY-MM-DD","read":"YYYY-MM-DD"}],
 "facts": [{"id":"f1","text":"exact statement with the figure as the source gives it","value":<number or null>,"unit":"%|₹ crore|...",
            "source":"s1","locator":"page/para/table","as_of":"YYYY-MM-DD (the date the figure refers to or the publication date)"}],
 "rules": [{"id":"r1","rule":"plain statement of the rule in force","instrument":"circular number / regulation and clause",
            "effective":"YYYY-MM-DD","source":"s2"}],
 "announced_changes": [{"id":"a1","change":"...","stage":"SEBI board decision | consultation paper | draft | Budget proposal | notified, effective later",
            "announced":"YYYY-MM-DD","expected":"YYYY-MM-DD or 'not announced'","source":"s5"}],
 "cases": [{"id":"c1","title":"...","date":"YYYY-MM-DD","what_happened":"...","why":"...","what_changed_after":"...","facts":["f12","f13"],
            "sources":["s7"]}],
 "live_data": [{"what":"which FinLit page holds the live figure","path":"/learn/... or /funds etc"}],
 "gaps": ["what you could not verify and why"],
 "log": {"started":"ISO time","finished":"ISO time","pages_fetched":N,"pages_refused":["url: why"]}
}
- Dates must be ISO. A source without a publication date you can read on the page or document: record the date shown on the document
  (circular date, notification date); if none is shown, say so in "gaps" and do not use it.
- Facts: 60-150 facts for a deep document; every number the writer may need (limits, rates, counts, dates, thresholds, industry sizes with
  their date, tax rates with their section). Copy figures exactly as the source writes them.
- Rules in force: every SEBI/RBI/tax rule that governs the topic, with circular number and effective date. Check that it is still in force
  (has a later master circular replaced it? cite the current one).
- Announced changes: search SEBI board meeting press releases, consultation papers (sebi.gov.in "Reports > Consultation Papers"), and
  Budget/Finance Bill proposals of the last 12 months relevant to the topic; give each its stage and date. If none, say so explicitly.
- Cases: 3-5 real, dated cases relevant to the topic, each with primary-source facts (SEBI orders/press releases, AMFI data,
  court orders, offer documents, RBI statements).
- The overlap brief in your task lists pages FinLit already has: you need not research those points deeply (the writer links them), but
  record live-data pages.
- No AI model or provider names anywhere. Describe, never advise.

Reply with: counts (sources, facts, rules, announced changes, cases, gaps, pages refused), and the time you started and finished.

## Lessons from the pilots' checks (24 Dec 2026): follow these
- "published" is the date the page itself PRINTS: "YYYY-MM-DD", or "YYYY-MM" / "YYYY" when the page prints only a month or a year. Never pad a
  month to day 01, never take a date from a URL folder, never use a data month's end as a publication date. A statistics page that prints only
  "data as on <date>" is dated by that date, with "section" saying "data as on <date>, as printed; no release date printed". Prefer a listing
  page or press release that prints the release date.
- A rule's "effective" is the date THAT rule took effect, read from the amendment footnotes of the consolidated text (or the circular's own
  "comes into force" paragraph), never the date of the consolidated copy or a master circular's last update. A rule whose parts took effect on
  different dates is split into separate rules.
- Read the direction of every announced change (raise or cut, more or fewer) from the release itself.
- Search the regulator's circulars, press releases, board decisions and consultation papers of the last 12 months, and record each relevant one;
  the pilots' checkers found five SEBI circulars and three consultation papers the research had missed.
- Recompute any arithmetic a regulator prints before recording it; if it is wrong, record the printed figure and the correct one.
- Tax and budget pages that refuse us (incometaxindia.gov.in, indiabudget.gov.in, pib.gov.in): do not work around them. Use another primary source
  that answers: the Gazette text of the Act or Finance Act (egazette.gov.in, or the same Gazette PDF hosted on a government site), CBDT
  notifications, Lok Sabha / Rajya Sabha bill text. A figure no answering primary source confirms is a gap; "not verified" never ships.
- Never cite a third-party copy (a law firm's or a news site's copy of a Gazette) as a source.

## Undated SEBI board memoranda (ruling for the lanes, 24 Dec 2026)
- A board memorandum (sebi.gov.in/sebi_data/meetingfiles/...) that prints no date of its own may be used only when **both** hold: a dated
  SEBI press release on that board meeting names the same agenda item, **and** the memorandum itself ties it to that meeting (it names the
  meeting or its agenda item, or its file sits in that meeting's folder). Its source entry then reads `"document": "<title>: undated
  memorandum, for the board meeting of <date>"`, with `published` the meeting date, and `section` names what ties it.
- The board's **decision** is cited to the press release (or the circular or regulation that followed), never to the memorandum, which only
  shows what was proposed. A memorandum that cannot be tied this way is not used: take the fact from a dated SEBI document or leave it out.

## Cite the rule in force, not the circular it replaced (24 Dec 2026)
- SEBI's Master Circular for Mutual Funds of 20 March 2026 (in force from 1 April 2026) amended and rescinded the categorisation circular
  of 26 February 2026: cite scheme categories from the master circular (paras 3.7-3.10, Annexures 1A-1C). Under its Annexure 1B para 5 a
  fund house may keep its children's and retirement (solution-oriented) funds if it does not launch the 20- and 30-year life cycle funds;
  only one that discontinues them stops subscriptions and merges them. Any document on retirement or children's funds (K040, K185 and
  others) uses this reading (found by lane KC-1).
- `effective_basis` now has four values: "start" (the printed start date), "consolidated" (the date of the text carrying the rule),
  "issue" (the circular's own date, where it prints no separate start date: "with immediate effect", "from the date of this circular", "from the date of issuance" or nothing) and "count" (FinLit's count of a period the instrument sets).

## Circulars of 21 March to 26 October 2026 (the coordinator's ruling, 26 Dec 2026)

No lane holds a list of SEBI's circulars for these months, and none is to be built by reading listing pages one after another (eight
pages in a row is paging, by hand or not). A rule rests on its instrument's own current consolidated text and that text's "updated as
on" (or "amended up to") date. Where there is none, the document states the gap: "SEBI's circulars of 21 March to 26 October 2026 were
not all read." If a rule matters and has no consolidated text, look for that one instrument by its own address only.

## Two more primary routes (KC-3, 24 Dec 2026)
- egazette.gov.in fails certificate checks in curl, but its PDFs open through the web-fetch tool with TLS checks on. Never disable
  verification to reach it; where neither route opens a notification, use another primary source or state the gap.
- sansad.in (Lok Sabha and Rajya Sabha) carries committee reports and the status of Bills.

**Court and tribunal orders (24 Dec 2026).** An order is cited only from the court's or tribunal's own site (sat.gov.in, a High Court or
the Supreme Court), from SEBI's own page on it, or (for the fact and date of the order only) from a party's own filed disclosure. A copy on a
news or law-report site is a third-party copy, even of a signed order: it is not a source, and its outcome is not printed, not even as
"reported". When the official site is down, state the gap ("the outcome of any appeal could not be confirmed from an official copy on
<date>"), never present the earlier order as final, retry before the document is finished, and record the attempt in a review note. For
every enforcement order a document tells, look for what followed (appeal, modification, settlement, later clearance) and tell the latest
state that a primary source shows.

**Rules carried into the 2026 Mutual Funds Regulations (KC-1, 24 Dec 2026).** A duty the 2026 Regulations carry over usually began
earlier, under the 1996 Regulations as amended: the stress-test duty began on 1 April 2025 (regulation 25(30), inserted by
SEBI/LAD-NRO/GN/2025/230), not 1 April 2026. Date such a rule from the amendment that first imposed it, and cite the 2026 Regulations as the
text now carrying it. The same holds for any rule restated in a new master circular or consolidated text.

**SEBI's listings: single pages only.** SEBI's site refused scripted paging of its circular listing as "unauthorized activity". Open single
pages, at least 10 s apart, and state in the review note which months a search did not cover.

**STT on mutual fund units (KC-2, 24 Dec 2026).** Section 98 of the Finance (No. 2) Act, 2004 on India Code is the 2004 text (0.15% for
fund units), and section 159 of the Finance Act, 2026 changes only Sl. 4; neither proves today's 0.001% on a unit sold to the fund. Cite
the Finance Bill, 2013 as passed (sansad.in; assented 10 May 2013), clause 135(v): 0.001% from 1 June 2013, together with the 2026 change
for what it does change.

**Fetching as ourselves.** Scripts and agents fetch with their own client's user agent (curl's or the fetch tool's), never a browser's,
open single pages, and never retry a refused request with cookies, another agent string or another route. A refusal is a gap, stated.
A rule restated in a NEW statute that repeals the old (the Income-tax Act, 2025) does start on that statute's commencement; say in the rule
text which old provision it replaces and from when (K196's r4 and r5 are the model).
What a refusal closes: a page that refuses (403, 429, a block page) closes that document on that site. Do not try other addresses, mirrors
or tools on the same site for the same document; state the gap or use another primary publisher of it. A different document that the
site serves normally to our plain client may still be read (an OECD report PDF after one OECD web page refused). When a site refuses
generally (several pages, or a block page naming automated access), treat the whole site as refused for that document's work and say so.
The owner's closed list (NSE, BSE, CRISIL, NITI Aayog) stays closed whatever a page does. The full list of closed hosts, with the sources that stand on one, is `finlit-platform/backend/finlit/learn/data/knowledge_closed_hosts.csv` on claude/kc-schema-audit (the audit fails any other source on them; lane.md, "Refusals and other routes"). egazette.gov.in, whose certificate curl cannot
verify here, is read with the fetch tool with verification on; that is not a refusal.
A refusal closes the data or text, not only the address (KC-1, 27 Dec 2026): after a refused page, the same figures through the site's data service or API, the same paper from an author's or another university's copy, or any mirror count as the same refused thing; state the gap. Never open a site's folder listing (SEBI's attachdocs month folders refuse it); open the document's own page or file.
Search words match parts of words (KC-1, 27 Dec 2026): a synonym such as "inav" takes "nav" from another page. Check each synonym against other pages' search words, and before a full run, run the page alone with `pytest tests/test_learn_concepts.py -k finds_its_own_answer_first` (about two minutes, PostgreSQL and Redis); it catches most heading and paragraph clashes with the concept documents.

## Measuring funds from AMFI's NAV list (KC-1, 27 Dec 2026)

- AMFI prints several rows with the same fund name and "Regular Plan;Growth": provident fund, retail, institutional and segregated plans stand beside the ordinary growth plan (seen for gilt, multi cap, liquid and short term funds among others). Never pick the row with the most dates. Match the row's NAV with the ordinary regular growth plan in the fund house's own factsheet of the same day, and say which row was used.
- "How many funds have not regained their high" is tested against each fund's latest high, not against the recovery of its deepest fall.
- Beta and R-squared (KC-2's K077 checker): a low beta does not mean a fund swings less than the index, and a low R-squared does not make beta or alpha inexact; the standard error shows how exact they are.
- Standard deviation (KC-2's K079, for K174): AMFI's Circular 61 of 14 September 2015 treated the months as "the total population"; its clarification of 29 October 2015 (Circular 64) put the sample formula back. A page that stops at Circular 61 is wrong. A monthly deviation times the root of 12 is an estimate of the yearly one, not a change of unit (one index fund: 20.14% from months against 25.92% from its 19 yearly returns).
- Index funds under MF Lite (KC-2's K080): the "upper limit" of expense ratio plus 50 basis points comes from an AMFI mail to its members of 15 March 2025 recording SEBI's comments (item 176 of SEBI's policy letters file); it is not a SEBI letter, and SEBI's circular itself says "targeted".
- A fund's "ten largest holdings" (the coordinator, 27 Dec 2026): on a K page they are counted without cash and cash-like lines (TREPS, reverse repo, net receivables or payables, cash), and the page says so ("On this page ..."). A factsheet's own top ten may hold such a line: recompute from the portfolio file, or label it the factsheet's figure. Where a page quotes a law's or a regulator's own top ten (the EU money market fund rule's "10 largest holdings" can include reverse repo; SEBI's scheme-document format says "top 10 holdings by issuer" and does not say how cash is treated), it follows and states that rule's own treatment, or says the rule does not say. How much it matters (KC-2's checker, 30 Nov 2026 files): DSP Small Cap Fund 27.01% without the overnight lending line, 36.59% with it.
- How FinLit's own fund page sums the ten largest (D16, PR #2781, 27 Dec 2026; approved, in train 39, not live yet): each holding's share as the fund house published it, added up, so a K page's sum from values may differ by 0.01 (DSP Small Cap, 30 Nov 2026: page 27.00%, from values 27.01%); cash lines (TREPS, net receivables, cash margin) are never counted among the ten largest or among the holdings. A K page that quotes FinLit's page quotes the page's figure; a page's own sum says it is FinLit's sum of the published shares or of values, whichever it is. Until #2781 is live, no page says FinLit's page leaves cash out.
- Rankings in advertisements (KC-2's K083, 27 Dec 2026): today clause (b) of the Fifth Schedule bans rankings in an intermediary's advertisement. From 8 April 2027 the Common Advertisement Code, SEBI (Intermediaries) Regulations, 2008, reg 16N (1792753250139.pdf, in the register from K194), allows only ratings or rankings given by a Past Risk and Return Verification Agency, explained, and stated to be only one of the factors; the ban goes that day. A page telling either describes the rule in force now and the announced change, each with its date.
