# RESULTS-READER: where it stands (27 Dec 2026, about 10:30Z)

Owns the company facts answers (the coordinator, 27 Dec). Nothing running in the background.

## Pushed, waiting
- **#2852** company facts, 13 questions (draft, base `claude/answer-format`): `claude/923-answer-facts` at 9793bd22. Review A-E done and
  ANSWER-FORMAT's two hook points done; waiting for the coordinator's "one more read". Samples: `claude/923-answer-facts-samples` d2b64628.
  Open ruling: the peer group's 4-12 member cap (71 of 190 industries; 9% of companies).
  When #2847 (A12b's management answer) lands first: answersend.build keeps both hooks, facts first (trial merge green).
- **#2849** week ahead: green at b9114b24; approved for train 41; head given to the coordinator (TRAIN3 not awake).
- **Fund answer** (taken over from D16): `claude/923-fund-answer` at 4ccd9155 (D16's branch and #2850 untouched). Two funds compared
  (MFD-06), COM-33 with a named company, the plan test, samples moved to answer-doc/fund/. Asked the coordinator: new PR or #2850.

## Local, not pushed
- **BNK-08/09** on `claude/923-bank-ratios-answer` (stacked on #2852), commit 0059918b: waits for ANSWER-FORMAT to let "CET1" and
  "Tier 1/2" through answerdoc.typed_figure. Then: merge their head, run tests/test_answer*.py, push, report.

## Next
1. BNK-08/09 as above. 2. A12b's COM-10/17/29 and BNK-10: nothing to build (#2847 routes all four). 3. #923 lender ratios wait on #2752.
