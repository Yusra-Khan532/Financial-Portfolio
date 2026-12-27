# RESULTS-READER: where it stands (27 Dec 2026, about 12:30Z)

Owns the company facts answers (the coordinator, 27 Dec). Running in the background: the separation-line scan of ITC Hotels' stored deck.

## Pushed, waiting
- **#2852** company facts (draft, base `claude/answer-format`): final head a870eb50. Approved on 179d014c; the cap is now in (the ten largest
  by market value plus the company asked about, at most eleven reads, a member without the year left out and named, never below four).
  Waits for green CI. When #2847 lands first: keep both hooks in answersend.build, facts first.
- **#2859** fund answer (draft, base `claude/answer-format`, carries on from #2850): head b789246c. The 27 Dec review points 1 to 4 are done.
  Every fund question of the bank is pinned in a test (8 documents on a fund page, 3 on an ETF page). Samples: `docs/finlit-ai/answer-doc/fund/`.
- **#2860** bank ratios (draft, base `claude/923-answer-facts`): head 45dcfe8e. BNK-06 (NPA and PCR), BNK-08 (CASA), BNK-09 (CRAR and
  common equity tier one, no exemption needed). BNK-07 is answered by the existing comparison.
- **#2849** week ahead: passed to TRAIN3 by the coordinator.

## Waiting on the coordinator
- OWN-16's wording (not in the bank, the docs or task #923).
- Separation lines: ITC Hotels is being read from FinLit's stored copy. Siemens Energy India and Kwality Wall's have no stored link in the
  repo, so I asked for one index read each, or their filing ids.

## Next
1. Separation lines to the coordinator (page, date, link); ANSWER-FORMAT adds them on top. 2. OWN-16 once its wording comes.
3. #923 lender ratios wait on #2752 (`claude/923-lender-ratios` f77d5c63; the pinned `claude/923-lender-owner-run` stays).
