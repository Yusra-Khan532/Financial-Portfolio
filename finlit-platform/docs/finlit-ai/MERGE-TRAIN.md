# Merge train

This file is written only by the merge-train helper of the FinLit AI coordinator. It names the batch of pull requests tested together on branch `claude/merge-train` (PR #2190). That pull request exists only to run CI on several PRs merged together; it is never merged.

- Train: 9
- Base: fd37b2922225b80b69917d2cda70d38f5b277449 (TRAIN 8 head; fast-forwarded from train 5's 3d99a68)
- In, in merge order:
  - #2213 76e9189e5c3b1c0785f9fdfd616931a6db13895f
  - #2198 b7bb2804753591694959b0f221ea73e65e410cb2
  - #2222 c9ee61965ace95cbe94a9239b4a0aec0db1f4412
  - #2074 6066129afedc542f2bf35b86b97260c6d7307232
  - #2231 5c7dc5bc25e084e7d5fbb6457eb881fac53c8a67
  - #2233 391a3d4abe29af994f566bb2394bdefd6c079ef6
  - #2097 d28ae835c398b03ec7d49bc90ed4d7ef827b045c
  - #2240 4de724c9e22b2a63095e8ee5f6c592803a5b903e
- Skipped (merge conflict, not resolved):
  - #2235 db7b72481b10639ca9201c6c04ed0f8beab11fa0: finlit-platform/docs/finlit-ai/A3-AUTO.md
  - #2188 7b9f6b13a487543e12133196ca68fbb29e657a88: finlit-platform/backend/tests/test_learn_640.py, finlit-platform/docs/finlit-ai/PLAN.md
- Migration numbers under finlit-platform/backend: unique; this train adds none.
