# Merge train

This file is written only by the merge-train helper of the FinLit AI coordinator. It names the batch of pull requests tested together on branch `claude/merge-train` (PR #2190, "TRAIN 5 (never merge)"). That pull request exists only to run CI on several PRs merged together; it is never merged.

- Train: 5
- Base: f88902e76b6cda730d8787b881fc859c3f88267f (TRAIN 4 head, PR #2224; fast-forwarded from train 1's 415056e)
- In, in merge order:
  - #2200 4baa55cfba6a1831c1f3df4d6dd4efc77f63a826
  - #2129 d20c36b0c648f9de2707cc6413dd2a672d19821f
  - #2186 3a795ad848d6782b9532fb4d720060bf2740b402
  - #2063 cdbae63e98fd75f01cc39db593d8d385a8f31d9f
  - #2046 d6ef1254eeedc1b47c8f14b325fb0b086642b854
  - #2060 13f5125adb6f1a0e9d906542ff6556cc26555244
  - #2066 b4a88e96f01ee549f3e6766e2e86e30fe44dd438
  - #2067 63d54f16ec93d9f2c3b4b51ad1c4fd9b9d9db8ac
- Skipped (merge conflict, not resolved):
  - #2165 5fcfcc16fc3d7e866b06d97d635ccfc5717ddf3d: .github/workflows/platform-ci.yml
  - #2198 eafb84cb2544dedcc921906bec202e9e16df771f: finlit-platform/backend/finlit/normalize/statements.py
- Migration numbers under finlit-platform/backend: unique; this train adds none.
