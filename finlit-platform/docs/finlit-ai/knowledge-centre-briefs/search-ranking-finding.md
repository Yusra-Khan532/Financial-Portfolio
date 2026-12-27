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
