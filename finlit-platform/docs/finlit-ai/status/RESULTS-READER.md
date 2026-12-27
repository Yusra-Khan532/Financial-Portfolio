# RESULTS-READER: where it stands (27 Dec 2026, about 11:10Z)

Owns the company facts answers (the coordinator, 27 Dec). Stopped: the list is finished. Nothing running, no further runs or reads.

## Approved (the coordinator, 27 Dec), landing order
1. #2732 (ANSWER-FORMAT's answer contract, `claude/answer-format`)
2. #2847 (A12b's management answer)
3. **#2852** company facts: `claude/923-answer-facts` at a870eb50b. On #2847 landing first: keep both hooks in answersend.build, facts first.
4. **#2860** bank ratios BNK-06/08/09: `claude/923-bank-ratios-answer` at 45dcfe8e (base `claude/923-answer-facts`).
5. **#2862** OWN-16, a finance company's asset quality (draft, not yet approved): `claude/923-own16-nbfc-asset-quality` at 7f2857d9
   (base `claude/923-bank-ratios-answer`). Nothing filed: no document, ANSWER-FORMAT's fallback stays.
6. **#2859** fund answer (carries on from #2850): `claude/923-fund-answer` at 4461b81c0. Samples: `docs/finlit-ai/answer-doc/fund/`.

## Handed over
- Separation lines (Siemens Energy India, Kwality Wall's; ITC Hotels none found) are with ANSWER-FORMAT. Kwality Wall's listed on 16 Feb 2026,
  not on the demerger date (1 Dec 2025).
- #2849 week ahead: with TRAIN3.

## When woken
- Merge main into the branches above once #2732 lands, in the landing order.
- OWN-16: built (#2862); ANSWER-FORMAT routes it to the facts path before its fallback.
- #923 lender ratios still wait on #2752 (`claude/923-lender-ratios` f77d5c63; the pinned `claude/923-lender-owner-run` stays untouched).
