# Merge train, lane 3

This branch (`claude/merge-train-3`) and its pull request (#2210) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 12, stacked on train 11 (#2203, head `52f7f43b3c72601995084fd1c5dbae608f2343f3`).

- Base: the lane moved to train 11 with a two-parent commit (`e254f6bd`, parents
  `269d2467` and `52f7f43b`) whose tree is identical to `52f7f43b` (`git diff 52f7f43b HEAD`
  was empty), so no force push was needed.
- In, in merge order, each PR head checked against the sha below, all merged clean:
  - #2213 `2be8f857135108e9ec5195aa47022f4b86a6bce2`
  - #2271 `f1e0e0144b213aa66163969c0e8088b5ec4e00d3`
  - #2257 `00cfdfd1f54821834df8052ed3e42916994afee1`
  - #2261 `bb290bc2b03dcba0225b935d9149c46d790b7690`
  - #2264 `ef732449f58bf1399b793039c97fdf9527a1dc73`
  - #2252 `51ce837f427fe548057d265c1860d5137be3973d`
  - #2262 `6b1f85b02d28b694553be26f781c042606a4ebdc`
  - #2254 `fdb2292693ef5995be248a1baea9ba13e6869795`
  - #2256 `c0a6b84712f748846a306ffc56ef6f2948a0a104`
  - #2259 `e4222c22054a0c931e8442ae876979d382599dd4`
  - #2272 `eff239085aedb628bec0f8e8346bea52248b2a94`
- Skipped: none
- **Landing:** the stacks #2213→#2271, #2261→#2264 and #2252→#2262 land with MERGE COMMITS,
  not squashes. The rest (#2257, #2254, #2256, #2259, #2272) squash.
- Migration file numbers under `finlit-platform/backend/` are unique.
