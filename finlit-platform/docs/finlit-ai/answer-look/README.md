# The drawn answer, as a member sees it

Drawn by `frontend/e2e/answer_drawn.mjs` in the real FinLit AI panel, from the answer-format session's filled documents
(`docs/finlit-ai/answer-doc/` on `claude/answer-format`, head abae0eab): 390 px (a phone, the side panel) and 1280 px (a laptop, the full
panel), light and dark, at 1x, colours reduced to keep the files small. Redraw them with
`AD_SHOTS=1 AD_OUT=<folder> node --experimental-strip-types e2e/answer_drawn.mjs` from `frontend/`.

| Answer | Files |
|---|---|
| HDFC Bank, quarterly results | `results-hdfcbank-{390,1280}-{light,dark}.png` |
| Vodafone Idea, quarterly results (a loss) | `results-idea-…` |
| Maruti Suzuki, quarterly results (with what moved the profit) | `results-maruti-…` |
| ITC, quarterly results (a one-off gain) | `results-itc-…` |
| Reliance Industries, quarterly results | `results-reliance-…` |
| A quarter with no year-earlier figures | `results-no-year-earlier-quarter-…` |
| Maruti Suzuki and Tata Motors PV compared | `comparison-maruti-tmpv-…` |
| Reliance Industries, ITC and Vodafone Idea compared (three companies) | `comparison-reliance-itc-idea-…` |
| Why Reliance Industries' share price moved | `move-reliance-…` |
| How Dixon Technologies changed, FY21 to FY26 | `change-dixon-…` |
| "Should I buy Dixon Technologies?" | `advice-dixon-…` |
