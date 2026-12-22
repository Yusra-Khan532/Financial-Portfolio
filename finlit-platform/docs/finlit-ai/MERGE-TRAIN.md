# Merge train

This file is written only by the merge-train helper of the FinLit AI coordinator. It names the batch of pull requests tested together on branch `claude/merge-train-4` (PR #2224, "TRAIN 10 (never merge)"). That pull request exists only to run CI on several PRs merged together; it is never merged.

- Train: 10
- Base: dbc0e1455040e8b89216536ff1fd33e8f2210f41 (origin/main), reached by a merge commit on top of fd37b292 (TRAIN 8 head) whose tree is exactly main's, so no force push
- In, in merge order:
  - #2198 b7bb2804753591694959b0f221ea73e65e410cb2
  - #2222 c9ee61965ace95cbe94a9239b4a0aec0db1f4412
  - #2074 6066129afedc542f2bf35b86b97260c6d7307232
  - #2231 5c7dc5bc25e084e7d5fbb6457eb881fac53c8a67
  - #2233 391a3d4abe29af994f566bb2394bdefd6c079ef6
  - #2097 d28ae835c398b03ec7d49bc90ed4d7ef827b045c
  - #2240 4de724c9e22b2a63095e8ee5f6c592803a5b903e
  - #2080 b35fa843558495c813d4ebeee7c01f952f86572c
- Skipped (merge conflict, not resolved):
  - #2034 ac4f3cf9610893600579ad3d830417aa7a8ee61d: many files, e.g. .github/workflows/platform-ci.yml, finlit-platform/backend/finlit/api.py, finlit/ask/*; it merges clean on plain main dbc0e145, so the conflict comes from the older merge base that lane 4's train-8 history gives it
- Migration numbers under finlit-platform/backend: unique; this train adds none.
