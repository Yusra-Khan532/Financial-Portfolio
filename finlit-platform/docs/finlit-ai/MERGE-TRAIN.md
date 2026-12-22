# Merge train

This file is written only by the merge-train helper of the FinLit AI coordinator. It names the batch of pull requests tested together on branch `claude/merge-train` (PR #2190). That pull request exists only to run CI on several PRs merged together; it is never merged.

- Train: 16, stacked on trains 14 and 15 (the chain carries all three)
- Base: main cc79c4479b4b2d2e6a7302fc392e80812de1ac4c. The chain (head b0fdc7f8) was landed on lane 1 (from train 13 v4 head 659e86a) by a tree-identical merge commit, no force push.
- Method: each PR merged with an explicit merge base, as merge commits.
- TRAIN 16's own PRs (last 4 of the chain):
  - #2275 665dc9a18a4389a254d6ab9fc1ab3c209bad1187 (base dbc0e14)
  - #2087 d96caa53fdc6d10a3abd7bd7cecb48d2b98f7d1b (base ab5a45e)
  - #2269 74fa60838b00f64bc02ea2b8ecd68bb062357936 (base cc79c44)
  - #2290 1a67d2be5ef9d6f2c8c950ad9896bb4c786efd26 (base 2d5ea04)
- Carried from train 14 (lines 1-14): #2155 a935d6c, #2160 7e9ecbb, #2092 8190e36, #2088 a89d087, #2234 e939b33, #2093 4b701f9, #2034 6a84cab, #2260 ee8c02c, #2239 09ba64c, #2109 aac75b2, #2250 50009e4, #1855 aa400a6, #2279 959d0ce, #2270 0b94d56; tree e536f48c67702fa2c930b77512e24b02a16ee022 (matches)
- Carried from train 15 (lines 15-18): #2242 eb15795, #2276 4253eb7, #2288 a0b59c3, #2214 009b7cd; tree 6bf06c70556a59075f08d3bb59bce2d65707b69b (matches)
- Skipped (conflict): none; all 22 PR heads matched the given shas
- Final chain tree: 3b9bac03a32bfb4275064d7ce2dfcf86f260f1ee (matches the coordinator's simulation)
- Migration numbers: unique
