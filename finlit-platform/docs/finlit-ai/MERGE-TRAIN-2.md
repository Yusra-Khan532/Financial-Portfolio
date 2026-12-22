# Merge train, lane 2

This branch (`claude/merge-train-2`) and its pull request (#2203) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run
(a stacked second lane beside lane 1, `claude/merge-train`, #2190). The pull request is CI
only and must never be merged. Each train rebuilds this branch from its base; this file is
the only thing the lane authors.

## Current train

Train 2 (stacked on lane 1's train 1)

- Base: `dfbbb903c571bde6f54103f47651b8943e810096` (head of `claude/merge-train`, lane 1 train 1)
- In, in merge order:
  - #2165 `1ab10e28bcc4c13d9f720804852244343fe149f2`
  - #2121 `2d63f436bdc112e6d36b4d1c6ea9352c09ed4dc7`
  - #2179 `c06f2003306acd34f7e6eaac740b513ab0279f7f`
  - #2170 `6aac15d419ac0f801fa281aa670d0b679fecc53b`
  - #2177 `aa373b6a654cd6070032d8d54f0668737fc6796b`
  - #2175 `35fe378aa7129014ae23288d89442fae44e82134`
  - #2173 `950901402cd7ea561f51ba0ee45102413969284f`
  - #2161 `282d9699c0ecd8490d4e44896a698d97446d7e82`
  - #2106 `3c55c252327fe5695f4f7d8a00a899b688954064`
  - #2130 `ae8dea02d3a2c6874a9b3689aa0aa50aa950521d`
- Skipped: none
