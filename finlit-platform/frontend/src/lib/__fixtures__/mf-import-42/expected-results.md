# Expected results for the four test files

NAVs used: AMFI close of 30 Nov 2026 (Parag Parikh: 27 Nov, the latest it had published on 1 Dec). Value = units × NAV. Re-work the value column with the NAV of the day you test; units, invested, fund and status must match exactly.

"First bought" is the date the file gives for the first purchase (B1). It must be stored and shown, but not used for XIRR.

## `zerodha_coin_holdings.csv` (Coin by Zerodha, matched by ISIN)

| Line | ISIN | Should match | AMFI code | Plan · option | Folio | Units | Invested ₹ | Value ₹ | First bought | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | INF879O01027 | Parag Parikh Flexi Cap Fund | 122639 | Direct · Growth | (none in file) | 300.125 | 24,046.02 | 28,768.96 | – | Matched |
| 3 | INF846K01K35 | Axis Small Cap Fund | 125354 | Direct · Growth Option | (none in file) | 410.6 | 42,045.44 | 56,543.73 | – | Matched |
| 4 | INF204K01K15 | Nippon India Small Cap Fund | 118778 | Direct · Growth Option | (none in file) | 150.002 | 24,037.82 | 30,810.25 | – | Matched |
| 5 | INF109K016L0 | ICICI Prudential Large Cap Fund | 120586 | Direct · Growth | (none in file) | 390.7 | 38,585.53 | 50,021.32 | – | Matched |

Imported from this file: invested ₹1,28,714.81, value ₹1,66,144.25.

## `groww_holdings.csv` (Groww, matched by name: the file has no ISIN; the ISIN shown is the one it should match)

| Line | ISIN | Should match | AMFI code | Plan · option | Folio | Units | Invested ₹ | Value ₹ | First bought | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 11 | INF879O01027 | Parag Parikh Flexi Cap Fund | 122639 | Direct · Growth | 22841907 | 812.455 | 62,000.00 | 77,879.17 | – | Matched |
| 12 | INF179K01UT0 | HDFC Flexi Cap Fund | 118955 | Direct · Growth Option | 1234567/89 | 20.118 | 40,000.00 | 49,419.95 | – | Matched |
| 13 | INF200K01T51 | SBI SMALL CAP FUND | 125497 | Direct · Growth | 45612378 | 236.902 | 45,000.00 | 50,343.38 | – | Matched |
| 14 | INF789F01XA0 | UTI Nifty 50 Index Fund | 120716 | Direct · Growth | 98765432 | 271.38 | 42,000.00 | 49,997.78 | – | Matched |

Imported from this file: invested ₹1,89,000.00, value ₹2,27,640.28.

## `kuvera_holdings.csv` (Kuvera, matched by ISIN)

| Line | ISIN | Should match | AMFI code | Plan · option | Folio | Units | Invested ₹ | Value ₹ | First bought | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | INF179K01608 | HDFC Flexi Cap Fund | 101762 | Regular · Growth Option | 1023456789 | 9.874 | 18,500.00 | 21,992.66 | 2024-03-15 | Matched |
| 3 | INF247L01445 | Motilal Oswal Midcap Fund | 127042 | Direct · Growth | 9102345 | 1210.55 | 1,05,000.00 | 1,49,823.84 | 2023-08-02 | Matched |
| 4 | INF174K01LT0 | Kotak Mid Cap Fund | 119775 | Direct · Growth | 4567321 | 640.2 | 85,000.00 | 1,07,359.62 | 2023-11-21 | Matched |
| 5 | INF179K01XQ0 | HDFC Mid Cap Fund | 118989 | Direct · Growth Option | 1023456789 | 512.774 | 98,000.00 | 1,20,241.40 | 2024-01-10 | Matched |
| 6 | INF966L01689 | Quant Small Cap Fund | 120828 | Direct · Growth Option | 510104346053 | 30.5 | 7,500.00 | 9,425.70 | 2024-06-05 | Matched |
| 7 | INF846K01K35 | Axis Small Cap Fund | 125354 | Direct · Growth Option | 910172086435 | 0 | 0.00 | 0.00 | 2022-12-12 | Ignored: zero units (status `ignored`) |

Imported from this file: invested ₹3,14,000.00, value ₹4,08,843.21.

## `cams_mfcentral_summary.csv` (MF Central, matched by ISIN)

| Line | ISIN | Should match | AMFI code | Plan · option | Folio | Units | Invested ₹ | Value ₹ | First bought | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | INF769K01BI1 | Mirae Asset Large & Midcap Fund | 118834 | Direct · Growth | 77738995096 | 120.5 | 19,000.00 | 22,516.75 | – | Matched |
| 3 | INF200K01T51 | SBI SMALL CAP FUND | 125497 | Direct · Growth | 45612378 | 95.3 | 17,500.00 | 20,251.94 | – | Matched; in a clean account after C1: "already in Groww", skip |
| 4 | INF179K01VL5 | HDFC Flexi Cap Fund | 118954 | Direct · IDCW Option | 1023456789 | 400 | 36,000.00 | 39,730.40 | – | Matched |
| 5 | INF000X00000 | – | – | – | 99999999 | 100 | 1,000.00 | – | – | Not found: ISIN and name not in AMFI list |

Imported from this file: invested ₹55,000.00, value ₹62,247.15.

## All four, in a clean test account after the fix

- Holdings: 15 across 4 portfolios (SBI Small Cap 45612378 from the CAMS file skipped as already in Groww).
- Invested: ₹6,86,714.81
- Value at the NAVs above: ₹8,64,874.90
- Gain: ₹1,78,160.09 (25.94%)

Overlap, after C3 and C4:
- Parag Parikh Flexi Cap: one scheme, two holdings (Zerodha, no folio; Groww, 22841907). Watch B4: the Zerodha row has no folio and different units, so no duplicate warning.
- HDFC Flexi Cap: one scheme, three holdings (Groww Direct Growth, Kuvera Regular Growth, CAMS Direct IDCW).
- Axis Small Cap: Zerodha only (the Kuvera row has zero units).
- Mix & overlap weights by value and counts 12 schemes.

## What the live site did on 1 Dec (for comparison)

| Step | Request | Answer | What was saved |
|---|---|---|---|
| Create TEST Zerodha Coin | `PUT /book` | 200 | **16 real funds lost their units** |
| Import Zerodha (4) | `POST /import-commit` `{"items":[…4],"existing":"skip"}` (no `pf`) | `added 4` | 4 funds, in `main`, not in the portfolio |
| Create TEST Groww | `PUT /book` | 200 | **the 4 Zerodha funds lost their units** |
| Import Groww (4) | `POST /import-commit` (no `pf`) | `added 4, replaced 0` | 4 funds in `main` |
| Create TEST Kuvera | `PUT /book` | 200 | **the 4 Groww funds lost their units** |
| Import Kuvera (5 sent) | `POST /import-commit` `existing:"skip"` | `added 4, skipped 1` | 4 funds; Quant Small Cap skipped against an empty entry (B2) |
| Import CAMS (3 sent), same view | `POST /import-commit` `existing:"replace"` | `added 1, replaced 2` | 3 funds; Kuvera's 4 kept (no `PUT /book` in between) |
| Result | | | 29 holdings, 7 with units: invested ₹3,79,000.00, value ₹4,81,916.61 |
