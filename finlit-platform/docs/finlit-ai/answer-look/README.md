# The drawn answer, one of each kind

Six answers as a member sees them on a laptop (1280 px, light), drawn by `frontend/e2e/answer_drawn.mjs` in the real FinLit AI panel from the
answer-format session's documents (`docs/finlit-ai/answer-doc/` on `claude/answer-format`, head c806760c), at 1x with reduced colours.
The rest (every document at 390 and 1280 px, light and dark) is drawn on demand:

    cd frontend && AD_SHOTS=1 AD_OUT=<folder> node --experimental-strip-types e2e/answer_drawn.mjs

| Kind | File |
|---|---|
| Quarterly results | `results-hdfcbank-1280-light.png` |
| A comparison of three companies | `comparison-reliance-itc-idea-1280-light.png` |
| How a company changed over five years | `change-dixon-1280-light.png` |
| A company overview | `overview-titan-1280-light.png` |
| Why a share price moved | `move-reliance-1280-light.png` |
| A market report | `report-crude-oil-1280-light.png` |

## `ce8c00fd1/`: the coordinator's six, at phone and laptop width

The answer-format session's documents at head ce8c00fd1 (PR #2732), drawn at 390 px (phone) and 1280 px (laptop), light and dark, at 1x with
reduced colours (128): `results-idea`, `results-hdfcbank`, `sector-defence`, `report-bank-owners`, `measure-dixon-margin`,
`overview-dixon-free`. Each file is `<document>-<width>-<theme>.png`.
