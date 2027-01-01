# Profit and revenue outlook (Gold)

`POST /api/outlook/{symbol}` with `{kind: "profit"|"revenue", horizon: "short"|"mid"|"long", values?: {parameter key: percent a year}, weights?: {parameter key: percent}, normalise?: bool, statement?}`.
Code: `backend/finlit/outlook/` (`model.py` the model, `sector.py` peer values, `inputs.py` stored report shape, `backtest.py` validation harness, `router.py` the API).
Information only, not investment advice. Estimates from the company's own history and its sector, not a prediction.
Method, data rules and what was adapted: [outlook/METHOD.md](outlook/METHOD.md). Back-test: [outlook/BACKTEST.md](outlook/BACKTEST.md).

## Contract
- Gold (and administrators) only; other plans get 403 `plan_required`. Responses are `private, no-store`; cached 10 minutes in Redis by symbol, statement, kind, horizon, weights and values hashes and the stored report version.
- `values` ("Set your own model", task #146, 14 Nov 2026): the user's expected growth rate per input, each set on its own (no total), -50 to +50 percent a year
  (else 422 `invalid_weights`). Any subset; an input left out keeps the company's figure. They replace the computed inputs and the model's weights for the horizon
  combine them; each row then carries `assumed` and `actualPct` (the company's or sector's figure it replaced). The page sends only the inputs moved away from the company's figure.
- `weights` omitted = "Use our model" (the horizon's column). The page no longer sends weights (it did before task #146); the API still accepts them. Otherwise every parameter of the kind, each 0-100, total 100 within 0.01 (else 422 `invalid_weights`), or `normalise: true` to scale them to 100.
- Response: `horizon`, `rate {ratePct, rows[] {label, valuePct, rawPct, capped, status, method, reason}, unavailable, biggest}` (no weights since task #961), `forecast {available, reason, base, years[], rule}`, `history {points[] {period, valueCr, reportedCr, adjusted}}`, `adjustedYears`, `asOf`, `disclaimer`.
- Members do not see the weights (task #660, O8, the owner's decision of 27 Dec 2026): for everyone but an administrator (one previewing a plan counts as that plan) the answer leaves out `weights`, `defaultWeights`, `weightLeftPct` and each row's `weightPct`, `effectiveWeightPct` and `contributionPts` (`router.member_view`); the page then hides the Weight, Weight used and Adds columns, their totals, the "Weights shown" badge and `WEIGHTS_TESTED`. The two answers have separate cache keys. The browser's files hold no copy of the weights.
- The chart, the "how this is built" table and the year table on `/outlook/:symbol` are all drawn from this one response.

## Page (task #722, 14 Dec 2026: the "Forecast studio")
`/outlook/:symbol` is the team's "Forecast studio" design pack, with EPS (code: `frontend/src/forecastStudio/`, every class `.fcs-`, the pack's dark and
light tokens on the site's themes; `pages/Outlook.tsx` only re-exports it). The site's header stays; the pack's top-bar company switcher sits in the
intro (the same search, quick picks and Last searched as the earlier picker). Every figure is the site's own: the pack's demo model (its `model.js`) is
not used.
- Estimate with: **Our statistical model** = the tested estimate of `GET /api/forecast` (revenue: the median of drift, damped trend and Theta; net
  profit: each year's revenue estimate x the company's median net margin of its latest 3 reported years, since 15 Dec 2026, known issue "cz"; before,
  the latest year held flat; EPS: that profit / the latest diluted share count), with its measured 80% range where there is one (`?model=stat`
  opens it, the default); **All five methods, side by side** = the four tested yearly methods (`methods` in the API) and the FinLit growth model (this
  API, `POST /api/outlook`, the horizon's weights: 1 year short, 2-3 mid, 4-5 long); **Your assumptions** = revenue growth, net margin and the change
  in diluted shares typed by the reader (Lower / Middle / Higher start from the tested first year and the company's 3-year share change; Lower and
  Higher move growth by 5 points and the margin by -2 / +1 point, as the scenario planner's cases), worked line by line from the latest reported year,
  with no range.
- Editing a parameter shows its effect at once (the owner's decision of 15 Dec 2026, known issue "cz"): the side column also shows the "Your
  assumptions" boxes under "How the estimate is built" in the other two modes, and typing in one or picking Lower / Middle / Higher switches
  "Estimate with" to Your assumptions; a typed rate in the FinLit growth model's table switches Our statistical model (or Your assumptions) to All five
  methods, where that model's line is drawn. Each switch shows a short note above the tiles ("... Switch back with 'Estimate with'.").
- Up to year 1-5 (FY spans from the company's year-end month), Show revenue / net profit / EPS, Play the years (900 ms a step), the three tiles, the
  chart (the site's range rules: axis from the figures, a range past it clipped and named, the band stops at the first estimate without a range, the
  reason under the chart), How the estimate is built (each method's estimate and its difference from ours), Year to year, Guess the EPS (options a
  round step apart, about 30), How EPS is calculated (with the latest year's check of filed EPS against profit / shares), the year table (EPS and its
  range, Yearly | Quarterly, CSV), the FinLit growth model card (every input with its own figure, your own rate per input, takeaways,
  `WEIGHTS_TESTED`, "What this number assumes" where on), the scenario planner (unchanged), the model card (seven methods by name, this company's own
  check of its latest two years, the accuracy across companies) and Questions (the page's set from `content/pageFaqs.ts`; the layout's copy skips
  /outlook). The plan gate (title and points) is unchanged.

## Page before task #722 (for the record)
Two annual line charts (revenue, profit) above the tables: reported years solid with filled dots, estimate years dotted (`stroke-dasharray="2 5"`, round ends; it was dashed "7 6" until forecasting v2 part 4, by the owner's rule "continuous line for previous data, dotted for prediction") with hollow dots joined at the latest reported year, a "Forecast starts FYxx" divider, tooltip and arrow-key reading, "Show as table", CSV download. With your own growth rates the model's estimate is a second, finer dotted line ("1 6", thinner; it was "2 5").
"Set your own model": one slider per input, its expected growth rate (CAGR, percent a year) from -50% to +50% in tenths of a point, starting at the company's own figure,
which stays under the input's name with how much the horizon's weights count it; an input with no figure shows a dash until it is set. "Combined yearly rate" is the
server's rate; "Reset to the company's figures" clears the user's rates. Profit and revenue each keep their own rates; changing the horizon changes only the weights. No range band is drawn: the model gives one rate, not a range.
The earlier outlook score, group scores and four-quarter range were replaced by this model (see git history).

## Scenario planner (forecasting v2, part 5)
A "what if" card on `/outlook/:symbol`, after the year table, the takeaways and "What this number assumes", before the methodology notes; inside the same Gold gate.
Code: `frontend/src/lib/scenario.ts` (pure arithmetic, tested in `scenario.test.ts`), `components/ScenarioPlanner.tsx` (the card), `charts/ScenarioChart.tsx`
(the chart; `OutlookChart` is unchanged), `styles/scenario.css` (every rule under `ol-sc-`). It reads the company's yearly P&L (`/api/stocks/{symbol}/financials`,
the same basis as the estimate above it); nothing new on the server.
- Starting drivers, from the latest reported year: revenue growth = the 3-year compound growth, else the 1-year change, kept within -50% to +50%
  (the card says which); operating margin = operating profit / revenue; other income and depreciation as shares of revenue (held); finance costs in
  rupees crore, changed by a percent a year (0% in the Middle case; the latest year's own change is shown beside it); tax rate = tax / profit before tax,
  kept within 0% to 35% (25%, with a note, when that year had no profit before tax); the minorities' share = 1 - net profit / (PBT - tax), kept within 0% to 50%, held.
- Each year: revenue = last year x (1 + growth); operating profit = revenue x margin; PBT = operating profit + other income - finance costs - depreciation
  (no exceptional items); tax only on a profit; net profit = (PBT - tax) x (1 - minorities' share).
- Reconcile: the same formula on the latest year's own parts. If it misses the reported net profit by more than 5%, the card says so ("These components add up to X;
  the reported net profit is Y (difference Z%), so the starting point is scaled to the reported figure") and every year's net profit is multiplied by reported / computed.
  If one is a profit and the other a loss, no scenarios are drawn and the card says why.
- Cases (the preset idea of a driver-based scenario dashboard, adapted to a listed company's P&L): Middle = the company's own figures; Lower = growth -5 points,
  margin -2 points, finance costs +10% a year; Higher = growth +5 points, margin +1 point, finance costs -5% a year; tax unchanged. Every driver of every case can be
  moved (slider and number box); "Reset to the company's figures" puts all three back.
- Not shown, with the reason in words: banks and lenders (the site's lender flag), insurers (recognised by name), fewer than two reported years, or a latest year
  without revenue, operating profit, PBT or net profit. A missing other income, finance cost or depreciation is taken as zero and listed.
- Chart: reported years a continuous solid line with filled dots; each case a dotted line (`stroke-dasharray="2 5"`, round ends) with hollow dots, joined at the latest
  reported year; the "Forecast starts FYxx" divider. Wording: "If these assumptions held. Not a prediction or advice."

## Statistical models (tested) (forecasting v2, part 4)
The third choice in step 2 "Estimation model", beside "Our model" and "Build your own growth model" (which behave as before). Inside the same Gold gate.
Data: `GET /api/forecast/{symbol}` (contract: [forecast/API.md](forecast/API.md)), asked for only once the choice is made. Code: `frontend/src/lib/forecast2.ts`
(types, `useForecast`, pure series / band / words / CSV, tested in `forecast2.test.ts`), `components/StatForecast.tsx` (chart card and details tab),
`charts/ForecastChart.tsx` (the chart, a sibling of OutlookChart in the same style), `styles/forecast2.css` (every rule under `ol-st-`).
- Each measure has a Yearly | Quarterly switch, shared by its chart card and its tab. Yearly shows as many estimate years as the forecast period (1, 3 or 5);
  quarterly the last 12 reported quarters and the next 4.
- Chart: reported periods a continuous solid line with filled dots; the estimate dotted ("2 5", round ends) with hollow dots, joined at the latest reported
  period; the range a light band from lo/hi (only where both exist), lighter where `rangeChecked` is false, with the legend note "range not yet checked on
  later results"; the divider, tooltip with estimate and range, arrow keys, "Show as table", CSV.
- A point without a range (too wide to be useful, before the first accuracy run, an estimate of zero or below...) shows its `rangeReason` in the
  tooltip, the table and a line under the chart; the band stops at the last point with a range. A range marked `scaled` carries a small "scaled" tag.
- Details tab: the API's `note` first (e.g. how yearly profit is made), then estimate / range / "range checked on later results" per period, "How accurate has this
  been": the `rangeWindow` sentence, one short line per horizon from `accuracy` ("One year ahead: in past tests on 239 estimates from 82 large companies,
  half were within 6.5% of the reported figure and 79.3% fell inside the range."), the 80% target, the `spread` sentence and `sizeNote`; then the
  `modelLabel`, `method` and `basis`, and the disclaimer. Every `available: false` shows its `reason`.
- The test fixture (`lib/__fixtures__/forecast2Reliance.ts`) is real output of the backend's `service.build_response` on cached reports.

## Honest about how unsure a forecast is (task #961, fix 11, 1 Jan 2027)
- Order on the tiles, the chart's tooltip, the tables and the company report's card: the range, then this company's own past error, then the middle
  figure, smaller. A year without a range has no middle figure. The forecast date and "An estimate from past figures, not advice." show on the chart card.
- Why revenue, net profit and EPS showed one growth rate: net profit is the revenue estimate x one margin and EPS is that profit / one share count, so the
  three move together. Only revenue shows a growth rate now; net profit and EPS say what they follow.
- The latest year held flat (no margin to use) is a stand-in, not a forecast: it is not shown. "Not enough steady history to forecast this."
- No model weights on the page, in its code or in the answers of `POST /api/outlook`: the rows carry each input's own figure, and `rate.biggest` the name
  of the biggest input. What an input adds is left out too, because what it adds over its figure is its weight.
- The founders' limit on the range's width is `RANGE_LIMIT` in `forecast/service.py`: (high - low) / middle for the last year. None until they choose it.

## Words and help (forecasting v2, part 7, 13 Dec 2026)
- The page's "Questions about this page" (`content/pageFaqs.ts` and `scripts/data/page-faqs.json`, the same set) were rewritten: the old six
  described a "forecasting score" and "an indicative range for the next four quarters" that the page no longer has. The nine now cover the
  three models, what "tested" means, the shaded range, profit held flat, quarterly figures, the scenario planner and the figures used.
  `pages/outlookFaq7.test.tsx` keeps them in step.
- "The weights ... have not yet been validated" is replaced by what the walk-forward test measured for the unchanged model and its default
  weights (`WEIGHTS_TESTED` in `lib/outlook.ts`, numbers from the "Key numbers" table of `docs/forecast/TEST.md`; the test reads that table,
  so a new run that changes the numbers fails it until the sentence is updated). The server's own disclaimer no longer names the weights (task #961).
- Glossary: the "FinLit outlook" entry mentions the tested models and the range (edit `backend/finlit/normalize/glossary_data.json`, then
  `backend/scripts/sync_glossary.py`).
