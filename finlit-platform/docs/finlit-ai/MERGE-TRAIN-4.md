# Merge train, lane 4

This branch (`claude/merge-train-4`) and its pull request (#2224) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 14 (corrected, 15 PRs), rebuilt on main `2d5ea04f183f289f06cdc13f8f39bf685fa085f2` (after trains 11-12
landed and #2134, #2128 and #1760 were merged), with #2285 and train 13's 11 PRs first.

- First #2285 `cda94e88811e36cef48f53d2ef390df986cb1fb1` (base `2d5ea04f`; the pypdf security fix for
  CVE-2026-150312, without which pip-audit fails every run), then train 13 in this order (PR, head, merge base): #2235 `62976e5b` (base `dbc0e145`), #2076 `3611e0d9`
  (base `62976e5b`), #2188 `14a893fe`, #2073 `8ae79ee7` (base `dbc0e145`), #2251 `9a0f069e`, #2255 `e5f31b15`,
  #2267 `3ad76a98`, #2249 `4cef86b0` (base `5e9f9048`), #2266 `a1c6bf39` (base `149463cc`), #2263 `29b72f60`
  (base `5e9f9048`), #2153 `25ece7d8` (base `cb14069f`). Tree after these 12: `5fa60c2f2502ac45f691243545b4b53f9cb29d63`
  (matches the coordinator's simulation).
- Method: starting from main `2d5ea04f`, each PR merged with an explicit merge base
  (`git merge-tree --write-tree --merge-base=BASE`), as two-parent merge commits. Every step clean.
- Base: earlier TRAIN 14 builds were pushed at `04884ec0`, `21551207`, `c490c675` and `af5de5f9` (on main
  without #2285); this chain (`4f0d2b07`) landed on `af5de5f9` with a two-parent commit (`68d448a7`, parents
  `af5de5f9` and `4f0d2b07`) whose tree is identical to the chain (`git diff 4f0d2b07 HEAD` was empty),
  so no force push was needed.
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
- Tree after the merges: `b9d28c105fb7e5a0995f5984d62872d96cfa5813` (matches the coordinator's simulation).
- Migration file numbers under `finlit-platform/backend/` are unique.
