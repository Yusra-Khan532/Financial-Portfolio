# Wording PR: where it stands (A3-odd-2, 27 Dec 2026, paused by the owner)

**Branch:** `claude/a3-odd2-wording`. The base is TRAIN 36B (e91b7e88) merged with my prepared #2805/#2810, including two local #2810 commits that have not been pushed to #2810: the Jupiter and Texmaco rows (ed7ad014, a13f4544). This branch is a build base, not a PR. It must not be merged as it is.

**Done (commit 0b92f02b):**
- Rules 1–16 and A–D across 268 deep reports, plus the five truth points. See README.md and changes.jsonl here.
- Audit: 0 errors.
- Deep test subset: 2,571 passed.
- Counts, the different-figure list (none) and 40 pairs (seed 909): sent to the coordinator.

**Next, once the coordinator says 36B is on main:**
1. Merge origin/main into #2805, rebuild the pack, push once.
2. Merge #2805 into #2810, with the two local commits, and push once. Tell AI-CONTENT the head.
3. Move 0b92f02b onto main as its own PR, in the train after #2810. Rerun the build scripts on main's reports.
   - The scripts are in the session scratchpad (`words/`: wording2, hand, rule12, build, evfix, changelog). Rerunning needs the paced fetches cached there (served pages, /api/macro, the registry).
   - If the scratchpad is gone, the commit's diff can be cherry-picked instead. Check for conflicts with AI-CONTENT's A-S-metals-mining section-6 fix: merge theirs, don't rewrite it.
4. In pair 33 (industrial minerals, "state-owned"), use "FinLit's notes" instead of "figures".
5. Still to do: look for other builder strings that lost their f-prefix (the VAML share_of_value_pct case), and tell AI-CONTENT what turns up.
