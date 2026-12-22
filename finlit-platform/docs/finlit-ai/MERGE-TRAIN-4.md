# Merge train, lane 4

This branch (`claude/merge-train-4`) and its pull request (#2224) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 14 (corrected, 15 PRs), stacked on train 13 (lane 1, #2190, head `54f2ec7bcdb5293df767576197ec0defac2cf4ac`).

- Method: starting from `54f2ec7b`, each PR merged with an explicit merge base
  (`git merge-tree --write-tree --merge-base=BASE`), as two-parent merge commits. Every step clean.
- Base: the first TRAIN 14 (with #2276) was pushed at `04884ec0`, the corrected one (without #2276)
  at `21551207`; the chain with #2275's new head (`e254d16f`) landed on it with a two-parent commit
  (`3c1f9432`, parents `21551207` and `e254d16f`) whose tree is identical to the chain
  (`git diff e254d16f HEAD` was empty), so no force push was needed.
- In, in merge order (PR, head, merge base), each head checked against `refs/pull/N/head`:
  - #2155 `a935d6c2369a546fe02c0798856fb72207e7e4af`, base `f1e0e014`
  - #2160 `7e9ecbbd97471038ed998fe0e825b6068c20741f`, base `a935d6c2` (stacked on #2155)
  - #2092 `8190e365ec57589d796f964b4e423fba0d0108da`, base `4bc05283`
  - #2088 `a89d0875c3ed3364afd5ce4453db78185c62b220`, base `c9ad454a`
  - #2234 `e939b33cce81cd5ee894f8d3ccf5ee38e0cb2b51`, base `a89d0875` (stacked on #2088)
  - #2093 `4b701f99a2fa655bbf245ace64d029f544a5cec0`, base `dbc0e145`
  - #2034 `6a84cab70adab58ea0803d781f46736429348aad`, base `dbc0e145`
  - #2260 `ee8c02c9c75a50d1b062b59ce6dec71f56a534e2`, base `00cfdfd1`
  - #2239 `09ba64c2a76586eba8489043d3ab6caa0b1de1e0`, base `5e9f9048`
  - #2109 `aac75b238b40ef3a9e12ac08f98858bea6e8c2f9`, base `5e9f9048`
  - #2250 `50009e403d018214796e7155748b503a6bee1a9e`, base `5e9f9048`
  - #1855 `aa400a6b3aaa55757c963d7f166b6d5efbbd8fe0`, base `5e9f9048`
  - #2275 `f2bc9537fe21251b2e3ee25b90cbea53fc39aa8e`, base `dbc0e145` (the urgent restore script; new head, it also restores the deleted daily prices; replaces `90e55332`)
  - #2279 `959d0cea2b8a54b422a7403a55cef232b69328bd`, base `7671241f` (member-facing launch fix)
  - #2270 `0b94d56bd02d9dfd48eeef63abdbf212179f0575`, base `0df27bc7` (off-topic guard, added last; train 14 closes here)
- Skipped: none
- Taken out: #2276 `d5d6ab36`, after A3-odd-2's review found wrong lender margins in it.
- Tree after the merges: `33d4059facbdb85ddbab48eda4bdb7db917d64dc` (matches the coordinator's simulation).
- Migration file numbers under `finlit-platform/backend/` are unique.
