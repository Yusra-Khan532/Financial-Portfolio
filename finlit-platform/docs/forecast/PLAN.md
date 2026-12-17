# Revenue and profit forecasting v2: plan

Owner's request (13 Dec 2026, in the chat, word for word where it matters):
- "https://github.com/elfakb/financial-forecasting-scenario-dashboard … Ye use karna" (use this)
- "Baaki jo frontend me graph etc diye hai vo waise hi rakhna hai apan ko" (keep the existing graphs as they are)
- "Continuous line in graph for previous data aur dotted for prediction"
- Bring profit and revenue forecasting to the platform "bahut tagde tarike se" (very strongly); divide into many parts; use many agents; check everything;
  think, then build, "jahan par jo sahi ho" (wherever it is right).
- Also consider https://github.com/microsoft/qlib, https://github.com/shiyu-coder/Kronos and https://github.com/facebook/prophet "if useful".

## What exists today (kept, not replaced)
- `/outlook/:symbol` (Profit & Revenue Forecasting, Gold): the team's weighted-growth model (docs/outlook/METHOD.md), "Our model" and
  "Build your own growth model", two annual charts (reported solid, estimate dashed), tables, takeaways. Task #395 says: preserve every
  existing calculation, method, data source, API and feature.
- Company report section 06: the forecast card (task #215), past CAGR carried on for 1, 3 and 5 years. Since task #724 (14 Dec 2026) a Platinum member sees the Forecast studio's model there instead (revenue, net profit and EPS, with tested ranges; API.md, "Company report").
- A back-test harness (docs/outlook/BACKTEST.md), never shown on the site.
- Data: per company, about 8-10 financial years and 12 quarters (snapshots.financials), from FinEdge.

## What the four repositories give us, and the decision
| Repo | What it is | Decision |
|---|---|---|
| elfakb scenario dashboard | Monthly revenue/expenses/profit with naive, seasonal naive, SARIMA, Prophet, XGBoost; walk-forward validation against a naive baseline; range = forecast +/- 1.96 x walk-forward RMSE; driver-based Worst/Base/Best scenarios (growth, cost ratio, opex inflation). No licence. | USE its ideas, written fresh in our code (no licence, so no code copied): model competition judged by walk-forward tests against a naive baseline, a range from past errors, and a driver-based scenario planner adapted to a listed company's P&L. |
| facebook/prophet (MIT) | Trend + seasonality curve fitting, CPU only, about 1 s a fit; needs several seasons of history; maintenance mode. Its own band was unrealistically narrow on a short test series. | USE as one candidate for the quarterly series, inside the nightly job only. It is shown only where the walk-forward test says it beats the seasonal naive baseline. Its own band is not used; ranges come from measured errors. Added to the image only after Part 1's measured test (it adds about 300 MB). |
| microsoft/qlib (MIT) | Stock-return prediction platform (daily prices, LightGBM etc.). | NOT used for members: it predicts share prices and returns, which the site's rules forbid ("never give a target price or a price prediction"). Its evaluation discipline (rolling, out-of-sample) is copied into Part 1. |
| shiyu-coder/Kronos (MIT) | Transformer that forecasts price candles. | NOT used: price prediction (same rule), needs PyTorch, and it is not about revenue or profit. |

## Line style (owner's rule)
Reported figures: continuous solid line with filled dots. Every estimate: dotted line with hollow dots, joined at the latest reported period.
The range (where measured): a light band around the dotted line. Existing charts keep their layout; only the estimate stroke becomes dotted.

## Parts (one PR each, each live-checked)
1. **Engine and measured test** (backend `finlit/forecast/`, pure): models for annual and quarterly series: naive, drift (past CAGR),
   damped trend, Theta, seasonal naive (quarters), Prophet (quarters, optional), the existing FinLit model (unchanged, compared only), and a
   combination. Walk-forward test on real history of every company with enough data; errors pooled by horizon and company size to give
   80% ranges that held in the past ("calibrated"). Output: `docs/forecast/TEST.md` with the numbers that decide Parts 2-4.
2. **Nightly job and store**: a `forecasts` job in the job registry (window, SLA, resumable, never stopped), tables for each company's
   estimates and the measured accuracy. Prophet joins the image only if Part 1 shows it helps.
3. **API**: estimates with ranges, the model used and its measured accuracy, for annual and quarterly; same plan gate as the Outlook page.
4. **Outlook page**: a third model choice, "Statistical models (tested)", beside "Our model" and "Build your own"; the range band;
   a quarterly view (next 4 quarters); "How accurate has this been": in past tests, how often the reported figure landed in the range.
5. **Scenario planner** (elfakb-style, adapted): Lower, Middle and Higher cases with sliders for revenue growth, operating margin,
   finance costs, depreciation and tax rate; profit built from them; each case a dotted line after the solid history.
6. **Company report card (section 06)**: the range under each figure and a link to the full page.
7. **Words and help** (done 13 Dec: FAQ, page text, glossary; see docs/OUTLOOK.md): glossary, FAQ, methodology, Console accuracy panel for the team. Found in the before-check (13 Dec, live 5e6f6a7):
   the page's "Questions about this page" still describes the model that was replaced ("a forecasting score and an indicative range for the
   next four quarters", "How is the forecasting score built?", "What is the indicative range?", "Can I change the weights?"). Rewrite them
   to match what the page does.
8. **Live check of every part** at 1440 and 390, light and dark, as a signed-in Gold member where needed (FOR THE TEAM where a sign-in is needed).

## Standing rules
Numbers correct and current; every blank says why; describe, never advise (no buy, sell, hold, target, "best", "will grow"); the disclaimer
stays; plans see what they allow; desktop and phone, light and dark; no job stopped or weakened; the existing model and charts unchanged.
