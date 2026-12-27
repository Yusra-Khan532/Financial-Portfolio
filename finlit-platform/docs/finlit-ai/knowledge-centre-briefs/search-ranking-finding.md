# Knowledge Centre search ranking: finding of 27 December 2026 (KC-PLAN)

Decision (the coordinator, 27 Dec 2026): **no ranking change now.** The MFD-17 question goes to the owner once, with any like it, when
phase two is ready to merge; it blocks nothing before that. Until then K065, K067, K074 and K075 stay "written, waiting for search".

## What was measured

PostgreSQL and Redis, one run at a time, each run asserting the K files loaded ("loaded" line in every result file). Tests:
test_learn_640, test_learn_760_pieces, test_learn_pieces_844, test_learn_concepts, test_learn_pieces_gold_873,
test_learn_faq_heading_entities, test_ask_873_cite, test_ladder_all_named_own, test_unlisted_806, and the measuring test
test_zz_kcplan_measure.py (all in `search-measurement-2026-12-27/`, with the variant code as `search_variants.diff` and checksums in
`SHA256SUMS`).

- Variants: V0 today's ranking; V4 at most two K pieces in the first places; V5 word rarity from a reference set without the K pages;
  V45 both; title-once (a page title counted once per page).
- Sets: none (0 K files, 32,627 pieces); all (25 K files, 2,167 K pieces); grow (199 K files with stand-ins, 13,599 K pieces).

## Results

| set | V0 | V4 | V5 | V45 | title-once |
|---|---|---|---|---|---|
| none | 198 passed | - | - | 198 passed | 2 failed |
| all (25 K) | 2 failed | 2 failed | 2 failed | 1 failed | 1-2 failed |
| grow (199 K) | 3 failed | - | 3 failed | 3 failed | 3 failed |

Time per search (ms, this 2 GB machine): V0 323; V4 142; V45 294; V45 at 199 pages 470. Keep timing beside ranking in any repeat.

1. **MFD-17**, "Is there an exit load, and when does it end?" (guard test test_learn_pieces_gold_873, expects "Asset Management
   Company"): fails in every variant with K pages in place, as Gold reader and visitor, at 25 and at 199 K pages; passes with none.
   K067 "Exit Load, Redemption and Settlement" was written for that question (its primary in knowledge_docs.csv) and takes the first
   places; V45 brings the AMC page back only to third and fourth. The guard is not touched; whether it accepts K067 is the owner's call.
2. **MFD-05** (K065, growth vs IDCW) and **MFD-13** (K075, rolling vs point-to-point): the K page ranks just behind B91 "Mutual fund
   basics". B91 documents both questions word for word under "Questions people ask" and answers them:
   - "What is the difference between growth and IDCW options?": "In the growth option gains stay in the fund and show up in the NAV; in
     the IDCW option ... the fund pays out part of its assets, and the NAV falls by the amount paid".
   - "What is the difference between point-to-point and rolling returns?": a point-to-point return runs from one start date to one end
     date; rolling returns work out the same-length return from every start date in a period.
   So the first answer a reader gets is right; the failure is that the newer, fuller K page is not first.
3. At 199 pages every variant leaves 3 failures (640 ranks, concepts, gold 873). No variant is worth shipping before the MFD-17 ruling.

## Next

After the owner's ruling: re-measure V0 and V45 (and V4 for its timing) on the K set written by then and on the 199 stand-ins, with the
same tests and the loaded-line guard.

## Waiting for search (updated 27 Dec 2026, 02:35 UTC)

- MFD-17 (guard, expects "Asset Management Company"): K067, K070, K071 and K074 each come ahead of it alone. One question for the owner.
- B91 documents the question word for word under "Questions people ask" and comes first; the K page written for it comes after:
  K064 "What is the difference between direct and regular plans?", K065 "What is the difference between growth and IDCW options?",
  K071 "What does the riskometer mean?", K075 "What is the difference between point-to-point and rolling returns?" (checked in
  concepts/B91.json `ai_answers`). The reader gets a right first answer.
- No text is changed for any of these.

## B94 and the size of the library (KC-1's joint run, 27 Dec 2026, 02:45 UTC)

KC-1's joint run of 20 K documents (K039-K053 and the five other pilots, on #2575 0174b9a3): 2,458 passed, 1 failed, 0 skipped. The
failure is the guard test_learn_concepts.py::test_each_question_finds_its_own_answer_first_in_learn_search, B94's "What do delta,
gamma, theta and vega tell me about an option?" (wants B94 in 3 of the first 6; it has the first two; its third, B94#faq~4, is pushed
out by a paid-view FAQ of the amusement parks page; no K page is in the six). Cause: a word's weight falls as more pieces hold it.
"option" is in 102 pieces without K pages and 204 with the 20; taking out K047, K048, K196, K040, K190 or K050-K053 brings it to
191-196 and the test passes; K045 alone (198) does not. The line is near 197 pieces, and pages on options will cross it whoever writes
them. My 199-document measurement fails the same test in every variant. Ruling (KC-PLAN): the text ("growth option") is not reworded;
the pages are pushed with the failure written in commit and PR, are not counted, and wait with MFD-17 and the B91 cases for the owner.

## The variant batch on the 46 real pages (27 Dec 2026, 05:05 UTC)

Measured read-only on the 46 written K pages (loaded line checked), the same ten test files as before, against no K pages:

| Variant | Failed | Guard enough (of 89) | Gold (of 8) | Learn first right (of 233) | Bank first changed (596/27/43) |
|---|---|---|---|---|---|
| no K pages | 0 | 89 | 8 | 168 | – |
| V0 (today's ranking) | 2 (concepts, gold) | 83 | 6 | 168 | 152 / 4 / 6 |
| V6 (adjacent word pairs) | 3 (+ weekly retrieval 844) | 72 | 6 | 105 | 302 / 17 / 24 |
| V7 spread, near 0.05 | 4 (+ two in test_learn_760_pieces) | 84 | 6 | 168 | 152 / 4 / 6 |
| V7 spread, near 0.10 | 4 (the same) | 84 | 6 | 168 | 153 / 4 / 6 |
| V56 (V5 with V6) | 3 | 72 | 6 | 105 | 298 / – / – |
| V57 (V5 with V7, 0.05) | 4 (the same as V7) | 84 | 6 | 168 | 141 / 2 / 6 |

- V6 and V56 are out: 63 Learn questions lose their right first answer, and the weekly retrieval test fails.
- V7 and V57 are out as they stand: the spread's cap of four places per page drops TCS's full paid piece, and two tests of the guard
  file test_learn_760_pieces fail (`assert any(p["heading"] == "Tata Consultancy Services" and p["view"] == "full" ...)`). The guard
  files are not changed. Its one gain is B94 (delta, gamma, theta, vega) back to 3 places.
- The named cases: NAV (B91) has K047 at places 3 and 5 under V0, V6 and V7, and gets 4 places only under V57; compounding (B90) keeps
  4 places with K079 at 5 under V0, V6 and V7, and drops to 3 under V57; Japan (B55) has K194 and K190 at 4 and 5 and keeps 4 places
  under V0 and V7 (3 under V6); "Is Japan finally out of deflation?" falls to 2 under V6 (K088 at 4 and 5).
- What no variant cures: B91's direct/regular (K064), growth/IDCW (K065), rolling returns (K075), riskometer (K071) and NAV (K047);
  each K page answers its question. The gold failures are MFD-17 in both plans, where K076 "Exit Load, Redemption and Settlement" now
  comes first, on subject.
- Timing: V0 108 ms a guard question, 168 a Learn question, 69 a bank question; V7 0.05 the same. The V7 0.10, V56 and V57 timings
  are not reliable (audit runs shared the machine).
- Candidates scanned (pieces matching any word of a guard question): 10,230 on average without K, 11,716 with the 46 (max 29,094 and
  32,380), up 15%.

## The 162 changed first results under V0 (read by an independent reader, list in the measurement scratch)

- 135 now open a K page: **58 on subject, 77 not on subject.** Of the 77, the old first result was on subject only 8 times.
- 27 others: 8 better, 12 the same, 7 worse.
- 61 of the 77 wrong winners are short FAQ pieces; 8 definition, 7 sources, 1 summary. A sources piece should never come first.
- The pages that most often win off subject: K196 18 (rent or buy, Sovereign Gold Bond, loss carry-forward), K081 5, K069 5, K041 4,
  K194 4, K095 3, K088 3. They win on question words ("what happens", "how reliable", "tell") or a noun in another sense (curve,
  forward, sovereign, distributions). Examples: "soft landing" → K091's retail subscription FAQ; "put-call ratio" → K081's turnover
  ratio FAQ; "Phillips curve" → K088's book-building curve.
- 28 of the 58 on-subject wins are a K FAQ whose question repeats the bank's question word for word.
