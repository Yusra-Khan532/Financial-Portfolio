# Merge train, lane 2

This branch (`claude/merge-train-2`) and its pull request (#2203) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 11, stacked on train 10 (#2224, head `c5cb02cb7955b64bb9edc1cf1453eb81e0330187`).

- Base: the lane moved to train 10 with a two-parent commit (`2dbf7232`, parents
  `d2620293` and `c5cb02cb`) whose tree is identical to `c5cb02cb` (`git diff c5cb02cb HEAD`
  was empty), so no force push was needed.
- In, in merge order (B3's stack). **These land with MERGE COMMITS, not squashes: it is a stack.**
  - #2220 `fa4ef4d9e2bad5b95b9a7bf896a03b146c9f6c0f`
  - #2229 `b94f9d1eeb87a5c4f4e81a88d4fbe8c552276b77`
  - #2236 `b77d02e6fa1ed91fc2172e3d7cd5320ea65d9efc`
  - #2237 `4752e10d91bc74e5f91dfb73d95c3f1f779bc4ac`
  - #2238 `83b707b9446ba414316f67a082dc29ea35714f87`
  - #2241 `df3c0890b262eafaa243851aaa94d0ad6522799b`
  - #2243 `c302fdeb281d0868189ea635d24f642b4b407cc0`
  - #2244 `da49ae26820dddfdfbba829c2cec74d09e147db2`
  - #2245 `abc734a57463e921f5dad674e785d8e7882c2f2a`
  - #2247 `5531db9c61a1d5d80c41f1477e5ca67261545515`
  - #2265 `7a11e373518b4de83e29060c503a55a2f5a0d679`
- Skipped: none
