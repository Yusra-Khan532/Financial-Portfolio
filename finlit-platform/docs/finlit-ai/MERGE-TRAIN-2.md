# Merge train, lane 2

This branch (`claude/merge-train-2`) and its pull request (#2203) exist only so the FinLit AI
coordinator can test batches of other pull requests together against main in one CI run.
The pull request is CI only and must never be merged. This file is the only thing the lane
authors.

## Current train

TRAIN 19, rebuilt on main `aa73c63eec251336ebe7117493f34d66c2fa35ac` with four new heads from
OWN-AI's fixes: #2330 `cc8812d2`, #2331 `92345994`, #2333 `f324a2ab`, #2336 `a5d4780a`.
The previous build on the same main (head `ad6681ba`) would have stopped at "#2330 head moved".
Earlier: the build on `bf3d5ecc` (head `8d7bc288`) went green, but main then moved with backend
changes; the first build (31 PRs) failed bandit, so #2317 and #2324 have fixed heads, and
#2297 and #2309 are out.

Each PR was applied in order with `git merge-tree --write-tree`, using the explicit merge base
given (or git's own base where it says auto), then a two-parent `commit-tree`. Trees matched the
coordinator's simulation: after #2315 `c344770a`, after #2331 `646e9b70`, final
`4c1dd12e48085a5a3ae1f85908d062261b303a03` (chain `5200030e1e4dfa54e417e26b176d70cc0a299d9a`). It was landed on the
old lane head `ad6681ba` with a two-parent commit of the same tree (`git diff CHAIN HEAD`
empty), so no force push. Migration numbers are unique (268 files, no duplicates).

In, in order (PR, head, merge base):

1. #2141: `46aab85960155f792c80a72910d71b282c297831`, base `359b6d5c`
2. #2311: `1e87af2f9803958e8aad863efaa8e0d0ddba0633`, base `auto`
3. #2091: `fac1ad3d96a999d91e8d675757cce24c7c2a70c2`, base `0b486cd0`
4. #2082: `a81ccb58b53c3af6675001cdec2feba734e8c35a`, base `0b486cd0`
5. #2293: `ad35f513fab8a6fa8231603964cfb1320c93f031`, base `cc79c447`
6. #2312: `482057d47bfa1fdcb6214851184c5be382f19eb3`, base `3c3ee539`
7. #2314: `761f97176c00278de7db88d2693957b950547417`, base `3c3ee539`
8. #2317: `410f59cdbe79c12aaafc7d1d947dac58a9907132`, base `761f9717`
9. #2324: `2a94b961a80c04917d0387fc80d425186a8a5642`, base `410f59cd`
10. #2315: `b94ccdb75a96c39aef0d45b1e1b48c923bce742b`, base `359b6d5c`
11. #2319: `7473b146e31bb465ce0333fc09d28b1df1d26a69`, base `3c3ee539`
12. #2323: `1e125ee960a1bc9a5cf3d78ff9d8598b28c3a492`, base `3c3ee539`
13. #2326: `3612fdea1a207a251bd9a24d04a855c56706d8f4`, base `3c3ee539`
14. #2321: `cd73a5937a4c5db36aa7a45f0b0f9a1abbca458b`, base `3c3ee539`
15. #2327: `02375e0058d67a12c7d53ffa6ffb1826cfaec57d`, base `3c3ee539`
16. #2158: `43884138ff98864b90737c5ff8990339d9247787`, base `e194d17c`
17. #2221: `9752db0279eaf909b446f7e62f32761cfe248792`, base `236e3637`
18. #2192: `ffa8745d54a11e3ef5f74c77924131c6c4317419`, base `9752db02`
19. #2330: `cc8812d2a2b37ba598a29d3ca38139974e8ae96a`, base `ffa8745d`
20. #2331: `923459940e1b187145e6af883e10de335b85b42e`, base `cc8812d2`
21. #2333: `f324a2ab32d04fabd28b73509d7aed80353cb194`, base `92345994`
22. #2335: `10bffe93e171198e5ce78871ce4ab7c51b872bef`, base `236e3637`
23. #2336: `a5d4780a2156cdf5dc3c06d7acabc0a46a125020`, base `f324a2ab`
24. #2338: `3d09bfca24e72f99f2dec2a0aa6a73257b249ca3`, base `236e3637`
25. #2339: `410c89d4baa17388b7daa4f1cade00273a504a2e`, base `236e3637`
26. #2341: `bea3ac5485eec98709665ba61d7924a9db8c1e1a`, base `02375e00`
27. #2342: `90106a2a9b9b3f6d9b71a1f4a289f9383994161f`, base `3c3ee539`
28. #2343: `c3d1cc5e75b4e2f1424424139bff8bb98d074b16`, base `236e3637`
29. #2294: `add9e11a86bc37dc088b68cad78dcb0ae76f4fdd`, base `236e3637`

Out: #2297, #2309 (their own tests fail). Skipped: none. Every fetched head matched; no conflicts.
