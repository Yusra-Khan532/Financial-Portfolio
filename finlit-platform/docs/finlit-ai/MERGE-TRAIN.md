# Merge train

This file is written only by the merge-train helper of the FinLit AI coordinator. It names the batch of pull requests tested together on branch `claude/merge-train` (PR #2190, "TRAIN 13 (never merge)"). That pull request exists only to run CI on several PRs merged together; it is never merged.

- Train: 13 v3, rebuilt on main 2d5ea04f for freshness (same PRs and shas as v2; #2242 still held out)
- Base: main 2d5ea04f183f289f06cdc13f8f39bf685fa085f2. The chain (head 110b60ee) was landed on lane 1 (from v2 head 54f2ec7) by a tree-identical merge commit, no force push.
- Method: each PR merged with an explicit merge base, as merge commits.
- In, in merge order (merge base):
  - #2235 62976e5b2b77b453e0dfe4b913a235a04203a81d (dbc0e14)
  - #2076 3611e0d9d055d53a804232ba9774c3919d411df2 (62976e5, stacked on #2235)
  - #2188 14a893feab8d076f336b15f007dc71c150b15901 (dbc0e14)
  - #2073 8ae79ee750a73d03179f9986f6dfb8d5562c11cf (dbc0e14)
  - #2251 9a0f069efc10fbb490eefd828b3925e3b5f0717d (5e9f904)
  - #2255 e5f31b15f03ef6c9fce9970b3cb426b407e779dd (5e9f904)
  - #2267 3ad76a983ccd39e131d1ebe2b59b2d18d47e18a2 (5e9f904)
  - #2249 4cef86b0798929063b79f9daf947610a354b3b39 (5e9f904)
  - #2266 a1c6bf39acab2e4836e37d0e8eaa6436d34f5e41 (149463c)
  - #2263 29b72f60834ce2b8601f7585a1387eca3a6e80d3 (5e9f904)
  - #2153 25ece7d8fab5af58b7bc06ef19f2cf1a0ae97282 (cb14069)
- Held out: #2242 b955bceaedada09fe0b4f7f46a22b83d45e67348 (its change to security checks waits for the owner's decision)
- Skipped (conflict): none
- Tree after the merges: a9023078d9fdc1374bd72daeae0c724c85084624 (matches the coordinator's simulation)
