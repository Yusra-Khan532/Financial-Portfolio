# AI-CONTENT: where the work stands (paused 27 Dec 2026, 09:10 UTC)

The owner paused this session to save the shared usage limit. Nothing is dropped.

## Pushed, not yet merged
- #2839 B50/B53 (f2ca6a977): train 41.
- #2838 page 1, B103 (e04955dd6): approved, TRAIN3.
- #2816 Glossary (8644d3f2c): approved, TRAIN4. The SGB entry is removed whole; it comes back only from a permitted RBI source (the Retail Direct portal's own FAQ).
- #2823 short answers (4426c9df9): for TRAIN3. B43's Floating Rate Savings Bonds rest on the portal's FAQ alone.
- Metals fix, its own PR on main (branch claude/learn-metals-unfilled-share, ca7d201d4): approved, squash first in train 41. Its full suite was stopped by the pause. Only its own test and the guard below were run (green).
- #2848 page 2, B104 (this branch): approved at this content, squash after #2838 and the metals PR. It adds:
  - the B104 smartphone-share fix (67%);
  - tests/test_learn_no_unfilled_placeholder.py, the guard over every member-readable text, proven red on 9c40239b and on main;
  - the metals commit, cherry-picked.

  Its full suite was stopped by the pause. Only the B104, guard and metals tests were run (green). Leave it a draft until #2838 is in; then retarget it to main and mark it ready.

## Next, in order
1. Rerun the full suites for the metals PR and #2848. Send both heads to the coordinator; the metals head also goes to TRAIN3.
2. The coordinator's page texts of 27 Dec 09:02, one small PR from held text only:
   - BNK-14 (UPI figures in crore, RBI source line);
   - CMD-03;
   - CBK-03 (order; March 2027 meeting or drop);
   - REG-01;
   - TRD-14 (iron condor max loss, with formula and example; Nifty lot 65 from the Dhan instrument fixture);
   - BND-10 (only if held text says);
   - MFD-04;
   - MAC-24;
   - FIS-01 (name the target);
   - minus signs and "crore" in economy FAQs.
3. Errata rows after #2810's rows land:
   - the A-list period and name rows;
   - Info Edge and Redington (stored figures are the shareholders' share; the "matches neither" sentences go);
   - GMR Airports (basis stated, difference not explained by a held filing);
   - DLF net cash as printed (₹15,084 Cr);
   - the Coal India sub-line;
   - the rest wait for data-even's answers.
4. Then WRITER's content table, the chart block PR, and pages 3 to 5.

Fetching: one self-named agent (FinLitLearnBot via the fetch script) for every read. Closed hosts: nseindia.com and nsearchives, www.rbi.org.in (from 23 Dec 12:58 UTC), rbidocs, pib.gov.in, indiabudget.gov.in, incometaxindia.gov.in, imf.org and data.imf.org, content.dgft.gov.in.
