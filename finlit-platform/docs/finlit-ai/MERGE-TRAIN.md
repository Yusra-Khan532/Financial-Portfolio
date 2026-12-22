# Merge train

This file is written only by the merge-train helper of the FinLit AI coordinator. It names the batch of pull requests tested together on branch `claude/merge-train` (PR #2190, "TRAIN 13 (never merge)"). That pull request exists only to run CI on several PRs merged together; it is never merged.

- Train: 13 v2 (rebuilt without #2242)
- Base: TRAIN 12 head 219706d7048b911ffa58960367b70065d018cd67 (#2210), main at build dbc0e1455040e8b89216536ff1fd33e8f2210f41. Lane 1 (from train 13 v1 head b809b5f) was brought to train 12's tree by a tree-identical merge commit, no force push.
- Method: each PR merged with an explicit merge base (main's for most, the dependency's head for a stacked one), as merge commits.
- In, in merge order:
  - #2235 62976e5b2b77b453e0dfe4b913a235a04203a81d
  - #2076 3611e0d9d055d53a804232ba9774c3919d411df2 (stacked on #2235; merge base 62976e5)
  - #2188 14a893feab8d076f336b15f007dc71c150b15901
  - #2073 8ae79ee750a73d03179f9986f6dfb8d5562c11cf
  - #2251 9a0f069efc10fbb490eefd828b3925e3b5f0717d
  - #2255 e5f31b15f03ef6c9fce9970b3cb426b407e779dd
  - #2267 3ad76a983ccd39e131d1ebe2b59b2d18d47e18a2
  - #2249 4cef86b0798929063b79f9daf947610a354b3b39
  - #2266 a1c6bf39acab2e4836e37d0e8eaa6436d34f5e41
  - #2263 29b72f60834ce2b8601f7585a1387eca3a6e80d3
  - #2153 25ece7d8fab5af58b7bc06ef19f2cf1a0ae97282
- Held out: #2242 b955bceaedada09fe0b4f7f46a22b83d45e67348 (its change to security checks waits for the owner's decision)
- Skipped (conflict): none
- Tree after the merges: e009188abeaa98713fd3a9ab0617d31e1640ac93 (matches the coordinator's simulation)
