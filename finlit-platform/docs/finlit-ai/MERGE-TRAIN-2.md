# Merge train, lane 2

This branch (`claude/merge-train-2`) and its pull request (#2203) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 17, rebuilt on main `f4ba68d2a500b520fed876e0fcf924635e98cf12`. The first build
(on `0b486cd0`, head `f6061ac4`) went stale when #2277, #2283, #2143 and #2286 merged to
main at 22:00Z.

Each PR was applied in order with an explicit merge base
(`git merge-tree --write-tree --merge-base=BASE CUR HEAD`, then a two-parent `commit-tree`).
The chain ends at `2116544dd8d5530c7a3be03af37834c2037896ad` with tree `3a6a6ecb0a206cfc32d3e7b29d643681ff2616af`, the
coordinator's expected tree. It was landed on the old lane head `f6061ac4` with a two-parent
commit of the same tree (`git diff CHAIN HEAD` empty), so no force push.

In, in order (PR, head, merge base):

- #2296 deploy-gate fix (urgent, before the 02:00Z jobs move): `061cd3d9c9c92c58f6421c591e4ac0348837e70e`, base `cc79c447`
- #2298 batch provider mark: `a44d4086a7e94d205929dd7befbf5dcc81efaf56`, base `393a8158`
- #2181: `a380617144d0a41a7c7506cd89cb125d82cd96b6`, base `cc79c447`
- #2246: `d41245dc70e91728b085f3ad7dd57b72c8da80db`, base `cc79c447`
- #2194: `12db3feb61878f133d916209a1849dd39996470d`, base `6d9f7029`
- #2295: `87566a3097d9333e638aa797612b1096da3f779d`, base `cc79c447`
- #2258: `901c5fdba4f01511d36b6e683db292b294b9577d`, base `cc79c447`
- #2149: `64ec9c7968c9ba76d58c69b6b95f91837eb7a7df`, base `cc79c447`
- #2300: `62ebb673ef4c22f4dedd3387dd74585d062fcdc3`, base `393a8158`
- #2273: `e8eacd32c04038eba76e3cf8eb7faadc3b2fab15`, base `cc79c447`
- #2268: `db988a48509c959f6fbfee36adfa2ddb4b8ce491`, base `cc79c447`

Skipped: none. Every fetched head matched; no conflicts.
