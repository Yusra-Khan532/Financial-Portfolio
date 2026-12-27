# The measuring tree (local, never pushed as a PR): how to rebuild it

B7, 27 Dec 2026, for WRITER and the coordinator. It gave the 623 run in `measure-623-NOT-TO-LAND.json` (tree 68b779a9d).

## Start

`git worktree add -b local/measure <dir> origin/main` (main at 713d2f5d8).

## Merge order (each `git merge --no-edit`, merges only, never a rebase)

1. `origin/claude/merge-train-4` at e91b7e886: train 36B (#2224's branch; #2224 itself is never merged).
2. `origin/claude/answer-format` at 720cc6c98 (#2732).
3. `origin/claude/a12b-answer-said` at 19f353e0b (#2847). Conflict, see A.
4. `origin/claude/923-fund-answer` at df00210f2 (#2859).
5. `origin/claude/923-own16-nbfc-asset-quality` at 7f2857d9d (#2862, with #2860 and #2852 under it). Conflict, see B.
6. `origin/claude/learn-faq-rows-1` at 473d214ad (#2863). Conflict, see C.
7. `origin/claude/learn-exporting-from-india` at 53bbb7ca2 (#2848, with #2838 and #2801 under it). Conflict, see D.
8. `origin/claude/glossary-names-acronyms` at 8644d3f2c (#2816).
9. `origin/claude/learn-beginner-basics` at 163c31e7c (#2763). It merged as already contained.
10. `claude/general-send` (B7). It was merged at 5df92018e and again at 774914d60, with faq-lead fd6e01a17. Conflict, see E.
11. Train 39: `git fetch origin refs/pull/2210/head`, then merge its first parent, 85cde720b. That is the train 39 tree; 118007ca3 is #2210's head.
12. `origin/claude/answer-general` at c6a910662 (WRITER's joined head; it already holds general-send 774914d60).

Train 40 stays out: it is local to TRAIN4. `claude/learn-faq-rows-2` (#2864, head 1cdb61f89, stacked on faq-rows-1; ALT-12, BND-19, REG-08, BND-16, CBK-13, PRT-04, PRT-18) came after the run: in a rebuild merge it after step 6; not tried here, so any conflicts are unknown. `claude/learn-faq-rows-3` (#2865, head affd3bb21, stacked on faq-rows-2; MAC-06, MAC-11, CMD-13, ETF-04, FIS-08, CMD-05, DEA-19, ESG-09, COM-39, MAC-26, XIM-21) goes after it, likewise untried here. `claude/learn-faq-rows-4` (#2866, head 370d8ceb3, stacked on faq-rows-3; ECO-08, MKT-15, CUR-04, CUR-12, CUR-11, ESG-07) goes after it, likewise untried here. `claude/learn-faq-rows-5` (#2867, head 17848cfc2, stacked on faq-rows-4; first sentences rewritten for CTY-EU-02, PRT-14, TRD-15, REG-01, BNK-17; new rows PRT-01, PRT-08, TRD-05, TRD-07, EDU-09, EDU-21, REG-02, PFT-13, CBK-15) goes after it, untried here. `claude/learn-faq-rows-6` (#2868, head 35355f5a0, stacked on faq-rows-5; PRT-02, PRT-06, PEQ-11, PEQ-13, VCS-11, VCS-19, ALT-18, CUR-13, ALT-11, DEA-10, ECO-06, BND-24) goes after it, untried here. Since each batch stacks on the one before, merging the newest batch brings all of them. AI-CONTENT will settle B93/B67/B91 by merging main once 36B is on main, keeping both sides' rows; then conflict choices C and D fall away.

## Conflict choices (made in this tree only)

- **A.** `ask/answersend.py`, between #2732 and #2847.
  - Import list: keep both `answerrsi` and `answersaid`.
  - `FILLED`: keep #2847's `"management"` and #2732's `"peers"`.
- **B.** `ask/answersend.py`, between #2847 and #2862.
  - Imports: keep both `answerfund` and `answerfacts`.
  - In `build()`: keep both blocks, in this order: #2847's "management" plan first, then #2862's `answerfacts` early return.
- **C.** `learn/data/concepts/B93.json`, between train 36B and faq-rows-1: take faq-rows-1's file whole (`git checkout --theirs`), for its new FAQ rows.
- **D.** `learn/data/concepts/B67.json` and `B91.json`, between faq-rows-1 and #2848's chain: keep faq-rows-1's files (`git checkout --ours`), for their new FAQ rows.
- **E.** `tests/test_explain_reach_own.py` and `tests/test_general_explain_own.py`, between train 36B and general-send: keep train 36B's versions (`--ours`). Both fix the same Glossary examples.

In C and D, the other side's edits to those three content files are left out of the count. AI-CONTENT has been told.

## The run

- Copy `tests/test_zz_bank623.py` from B7's probe. It is local and never committed; it is described in general-send-review files.
- Run it with `ASK_EXPLAIN` on, no model key, on a fresh test database (timescaledb extension, fixture companies only).
- OUT then holds per question: the answer, the grader's checks, and the `event: doc` documents sent.
