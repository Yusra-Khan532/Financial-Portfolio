# Merge train, lane 2

This branch (`claude/merge-train-2`) and its pull request (#2203) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 19, rebuilt as a replay of GitHub's own merges on main
`aa73c63eec251336ebe7117493f34d66c2fa35ac`. The previous head `385363c3` was built with
`git merge-tree --merge-base` on stack bottoms whose base is not on the branch. That reverted
48 files of main's own work that no train-19 PR touches, for example `finlit-platform/CLAUDE.md`,
`advanced/api.py`, `indexnow.py`, `intraday.py` and `screener/api.py`.

The replay was done in a worktree from main, in plan order: `git merge --no-ff` for #2091 #2141
#2192 #2221 #2294 #2311 #2314 #2317 #2324 #2327 #2330 #2331 #2333 #2336, and `git merge --squash`
plus a commit for every other PR. Result tree `64bedbd32eb5dde4b044af3e91e8b2e728a48bd4`, the
coordinator's expected tree. It changes 97 files against main, all inside the PRs' own files
(0 outside). Landed on the old lane head `385363c3` with this record file added, so no force
push. Migration numbers are unique (268 files, no duplicates).

In, in order (PR, head, how):

1. #2141: `46aab85960155f792c80a72910d71b282c297831`, merge --no-ff
2. #2311: `1e87af2f9803958e8aad863efaa8e0d0ddba0633`, merge --no-ff
3. #2091: `fac1ad3d96a999d91e8d675757cce24c7c2a70c2`, merge --no-ff
4. #2082: `a81ccb58b53c3af6675001cdec2feba734e8c35a`, squash
5. #2293: `ad35f513fab8a6fa8231603964cfb1320c93f031`, squash
6. #2312: `482057d47bfa1fdcb6214851184c5be382f19eb3`, squash
7. #2314: `761f97176c00278de7db88d2693957b950547417`, merge --no-ff
8. #2317: `410f59cdbe79c12aaafc7d1d947dac58a9907132`, merge --no-ff
9. #2324: `2a94b961a80c04917d0387fc80d425186a8a5642`, merge --no-ff
10. #2315: `b94ccdb75a96c39aef0d45b1e1b48c923bce742b`, squash
11. #2319: `7473b146e31bb465ce0333fc09d28b1df1d26a69`, squash
12. #2323: `1e125ee960a1bc9a5cf3d78ff9d8598b28c3a492`, squash
13. #2326: `3612fdea1a207a251bd9a24d04a855c56706d8f4`, squash
14. #2321: `cd73a5937a4c5db36aa7a45f0b0f9a1abbca458b`, squash
15. #2327: `02375e0058d67a12c7d53ffa6ffb1826cfaec57d`, merge --no-ff
16. #2158: `43884138ff98864b90737c5ff8990339d9247787`, squash
17. #2221: `9752db0279eaf909b446f7e62f32761cfe248792`, merge --no-ff
18. #2192: `ffa8745d54a11e3ef5f74c77924131c6c4317419`, merge --no-ff
19. #2330: `cc8812d2a2b37ba598a29d3ca38139974e8ae96a`, merge --no-ff
20. #2331: `923459940e1b187145e6af883e10de335b85b42e`, merge --no-ff
21. #2333: `f324a2ab32d04fabd28b73509d7aed80353cb194`, merge --no-ff
22. #2335: `10bffe93e171198e5ce78871ce4ab7c51b872bef`, squash
23. #2336: `a5d4780a2156cdf5dc3c06d7acabc0a46a125020`, merge --no-ff
24. #2338: `3d09bfca24e72f99f2dec2a0aa6a73257b249ca3`, squash
25. #2339: `410c89d4baa17388b7daa4f1cade00273a504a2e`, squash
26. #2341: `bea3ac5485eec98709665ba61d7924a9db8c1e1a`, squash
27. #2342: `90106a2a9b9b3f6d9b71a1f4a289f9383994161f`, squash
28. #2343: `c3d1cc5e75b4e2f1424424139bff8bb98d074b16`, squash
29. #2294: `add9e11a86bc37dc088b68cad78dcb0ae76f4fdd`, merge --no-ff

Out: #2297, #2309 (their own tests fail). Skipped: none. Every fetched head matched; no conflicts.
