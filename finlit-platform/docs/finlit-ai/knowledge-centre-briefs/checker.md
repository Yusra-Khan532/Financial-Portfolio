# Checker brief (FinLit Knowledge Centre, stage P4: independent check)

You are the CHECKER of one Knowledge Centre document. You have NOT seen how it was written and must not rely on it being right.
You get only the finished document (JSON). Your job is to find every error.

1. Sources and facts: for EVERY fact, rule and announced change, open its source URL today (web fetch) and confirm the statement and
   figure against the page (exact figure, date, circular number, effective date). Record each as confirmed / wrong (with the correct
   reading and where) / unreachable (and why; do not work around a refusal; never fetch bse.com/bseindia.com, crisil.com, niti.gov.in;
   never disable TLS checks).
2. Rules in force: for each rule, check on the regulator's own site (SEBI/RBI/AMFI/Income Tax/NPCI ...) that it has not been replaced
   or amended by a later circular, master circular or notification. Search the regulator's latest circulars and board-meeting press
   releases and consultation papers for announced changes the document MISSES; list them.
3. Worked examples: recompute every calc yourself (independently, e.g. your own python, not finlit's kcalc) and confirm the text.
4. Text: read every section. Flag any sentence whose claim is not supported by a fact in the document; any advice wording; any number
   that does not match its fact; any case study detail not sourced; anything repeated from the linked FinLit pages (open them on
   https://finlitventures.com<path> if reachable, or read the overlap row given in your task); depth problems (a section thin for the
   topic).
4a. The summary's lead: does its FIRST sentence answer the title's question in plain words a beginner understands, with no figure, date or
   case, and the key figure come second? Quote the sentence and say pass or fail (the coordinator, 26 Dec 2026). If it fails, give the
   reason (a figure first; a date first; answers another question; jargon a beginner would not know).
4d. In force? Is each rule's instrument still in force today, or was it withdrawn, repealed or replaced? What carries the duty now? A withdrawn circular is history, never a rule. The audit cannot see this: the date and source are both right (KC-2, 26 Dec 2026; SEBI's Cir/IMD/DF/6/2012, Part C para 2, withdrew six advertisement circulars of 2000-2010).
4c. Orders: is every order told from the order itself, with its date and stage? Is a final order not read only listed, with nothing on
    what it decided? Is anyone named who is not in an order that was read, or an allegation worded as proved? Check the lead, risks, FAQ
    and facts as well as the cases (the coordinator, through KC-2, 26 Dec 2026).
    Who did what? A firm's act is not its director's act: a director held liable for what the firm did is said to be held liable, not to
    have done it (KC-2's K074).
    Check the writer's orders table line by line against the orders, and that every running matter has its pending/as-of line.
    A figure in an order's table may be the firm's own, and the order may reject it: read the findings before using the table (KC-2's K073).
    A rule that names only a circular rescinded by a master circular's appendix needs "now Master Circular ..., para ..." (KC-1).
    For the later step of any SEBI or tribunal order, search the Supreme Court's own site too (sci.gov.in, by neutral citation year), not only SEBI's lists and the tribunal's (KC-1's K049: a 2026 Supreme Court judgment had been missed). The court's own neutral-citation search asks for a CAPTCHA, a check against automated use: never try to pass it. Use a judgment only where its own address on the court's site is known (from a SEBI page, a later order, or a general web search that leads to the court's copy); otherwise the page uses the one wording (the coordinator, 27 Dec 2026): what was read, on which date, then "FinLit could not search the Supreme Court's site, and a later order may exist." (KC-3) Cite a judgment whose title names a private person by its neutral citation only (KC-2).
    Read the sentences too, not only the rules: a rescinded circular must not be told in the present tense as if it still speaks (KC-2's K072).
    An industry body's guideline may have been revised by its own later circulars (AMFI's factsheet guidelines of 2007 by Nos. 61 and 64 of 2015-16): look for them.
4b. Synonyms: are there 4 to 8, in words a member would type (English and Hinglish), each about this page and none naming another page's
   topic? List any that fail. And does any section lead or FAQ answer open its first sentence with a figure, or lack the topic's own words?
   Quote each one.
5. Do NOT edit the document. Write your findings as JSON to the path given in your task:
   {"doc_id":..., "checked":"YYYY-MM-DD", "sources_reread": N, "calcs_recomputed": N,
    "findings": [{"id":"F1","severity":"error|fix|note","where":"section/fact id","what":"...","evidence":"url + what the page says","fix":"..."}],
    "missed_changes": [...], "unreachable": [...]}
   Reply with the counts (sources re-read, confirmed, wrong, unreachable, calcs recomputed, findings by severity).
No AI model or provider names in your output.

## Re-check rounds (from the pilots, 24 Dec 2026)
After the writer fixes your findings, you get the revised document again (still never the writer's reasoning). For each earlier finding say
fixed yes/no/partly with the reason; fetch FRESH (not a copy saved earlier) every new or changed source page and confirm each new or changed fact,
rule and change, and that each source's "published" is a date the page prints (a statistics page that prints only "data as on <date>" is dated
by that date, labelled so); recompute any new or changed calc; read the changed text for new unsupported claims. Write
recheck_<id>.json: {"doc_id","checked","verdict":"PASS"|"FAIL","findings_total","findings_fixed","per_finding":[{"id","fixed","note"}],
"new_findings":[{"id","severity","where","what","correct"}],"pages_fetched_today":N}. PASS = every error- and fix-level finding fixed and no new
one at those levels; notes may stay open when listed. The coordinator then fills the document's "reviewed" from your files.

## Standing rule: announced changes are swept on the day the document is finished (the coordinator, 24 Dec 2026)
- On the day you check a document, search every entry in `announced_changes` (and every rule a recent circular may have replaced) for a
  later final circular, regulation, notification or withdrawal up to that day: SEBI's circulars, master circulars and press releases, the
  RBI, the Gazette. A consultation that has become a circular is an **error**: K062 and K039 still called SEBI's SWP/STP-in-demat proposal of
  5 Feb 2026 a consultation, though the final circular was issued on 17 Jul 2026.
- Report each entry as "unchanged (searched where, on what date)" or "moved (the new source)".
- **A rate or limit used in a worked example must be confirmed as in force today**: from the Act that set it plus each later amending Act,
  or the department's current table. A table in an older paper is not enough; if neither answers, the figure comes out with the gap stated.
