# 07 · Market breadth and heatmap options (complete lists)

These are the options added in this rework. Build them exactly; keys are the ones the preview uses (index keys from `/api/indices`, sectors and industries from `/api/sectors` / the screener universe).

## Where they are

- **06 The market → "Breadth of [ ▾ ]"** (`#bScope`): 114 choices. Shows rising / unchanged / falling counts, a plain sentence, size-weighted move (companies above ₹100 Cr, weighted by market value) and the typical (median) stock for the chosen group.
- **11 Heatmap → scope [ ▾ ]** (`#hmScope`): 115 choices (adds the two "Yours" views at the top). Tiles = members of the chosen index / sector / industry; held stocks get a ring and dot.
- **11 Heatmap → sort [ ▾ ]** (`#hmSort`): `gain` Biggest gain first, `fall` Biggest fall first, `az` A to Z, `mcap` Market value.
- **11 Heatmap → Grid | List**; expanded view shows every member. Grid shows up to 120 tiles in place (sectors and industries: the 100 largest by market value), List shows 12 rows + "See all".

## Rules

1. Index membership: `/api/markets/members` has lists for 33 indices. The preview builds Nifty 100, Nifty 200, Nifty 500, LargeMidcap 250 and MidSmallcap 400 from their parts (`app1.js → IDXM`). The other 246 indices in `/api/indices` have no member list yet, so they are not offered — see 05, data fix D-07.
2. Sector and industry membership comes from the screener universe (`sec`, `ind` fields).
3. Counts in the label (e.g. "Nifty 50 (50)") are the member count with a price today.
4. The preview keeps these choices for the visit only. On live, remember them per user like the other choices (suggested keys `bScope`, `hmScope`, `hmSort`, `hmView`).
5. Phone: the scope picker is full width; sort and Grid/List share the second row.

## Breadth of — all options

**Top of list:** `all` — All listed companies

**Broad market** (7)

| Value (key) | Label shown |
|---|---|
| `idx:NIFTY50` | Nifty 50 (50) |
| `idx:NIFTYNEXT50` | Nifty Next 50 (50) |
| `idx:NIFTY100` | Nifty 100 (100) |
| `idx:NIFTY200` | Nifty 200 (200) |
| `idx:NIFTY500` | Nifty 500 (498) |
| `idx:NIFTYLARGEMID250` | Nifty LargeMidcap 250 (249) |
| `idx:NIFTYMIDSMALL400` | Nifty MidSmallcap 400 (398) |

**Mid and small** (8)

| Value (key) | Label shown |
|---|---|
| `idx:NIFTYMIDCAP50` | Nifty Midcap 50 (50) |
| `idx:NIFTYMIDCAP100` | Nifty Midcap 100 (100) |
| `idx:NIFTYMIDCAP150` | Nifty Midcap 150 (149) |
| `idx:NIFTYMIDCAPSELECT` | Nifty Midcap Select (25) |
| `idx:NIFTYSMALLCAP50` | Nifty Smallcap 50 (50) |
| `idx:NIFTYSMALLCAP100` | Nifty Smallcap 100 (100) |
| `idx:NIFTYSMALLCAP250` | Nifty Smallcap 250 (249) |
| `idx:NIFTYMICROCAP250` | Nifty Microcap 250 (250) |

**Sector and theme indices** (18)

| Value (key) | Label shown |
|---|---|
| `idx:NIFTYBANK` | Nifty Bank (14) |
| `idx:NIFTYPVTBANK` | Nifty Private Bank (10) |
| `idx:NIFTYPSUBANK` | Nifty PSU Bank (12) |
| `idx:NIFTYFINSERVICE` | Nifty Financial Services (20) |
| `idx:NIFTYIT` | Nifty IT (10) |
| `idx:NIFTYAUTO` | Nifty Auto (15) |
| `idx:NIFTYPHARMA` | Nifty Pharma (20) |
| `idx:NIFTYHEALTHCARE` | Nifty Healthcare (20) |
| `idx:NIFTYFMCG` | Nifty FMCG (15) |
| `idx:NIFTYMETAL` | Nifty Metal (15) |
| `idx:NIFTYENERGY` | Nifty Energy (40) |
| `idx:NIFTYOILGAS` | Nifty Oil & Gas (15) |
| `idx:NIFTYREALTY` | Nifty Realty (10) |
| `idx:NIFTYMEDIA` | Nifty Media (10) |
| `idx:NIFTYCONSUMERDURABLES` | Nifty Consumer Durables (14) |
| `idx:NIFTYCOMMODITIES` | Nifty Commodities (30) |
| `idx:NIFTYINFRA` | Nifty Infrastructure (30) |
| `idx:NIFTYMANUFACTURING` | Nifty India Manufacturing (77) |

**NSE sectors (22)** (22)

| Value (key) | Label shown |
|---|---|
| `sec:Automobile and Auto Components` | Automobile and Auto Components |
| `sec:Capital Goods` | Capital Goods |
| `sec:Chemicals` | Chemicals |
| `sec:Construction` | Construction |
| `sec:Construction Materials` | Construction Materials |
| `sec:Consumer Durables` | Consumer Durables |
| `sec:Consumer Services` | Consumer Services |
| `sec:Diversified` | Diversified |
| `sec:Fast Moving Consumer Goods` | Fast Moving Consumer Goods |
| `sec:Financial Services` | Financial Services |
| `sec:Forest Materials` | Forest Materials |
| `sec:Healthcare` | Healthcare |
| `sec:Information Technology` | Information Technology |
| `sec:Media, Entertainment & Publication` | Media, Entertainment & Publication |
| `sec:Metals & Mining` | Metals & Mining |
| `sec:Oil, Gas & Consumable Fuels` | Oil, Gas & Consumable Fuels |
| `sec:Power` | Power |
| `sec:Realty` | Realty |
| `sec:Services` | Services |
| `sec:Telecommunication` | Telecommunication |
| `sec:Textiles` | Textiles |
| `sec:Utilities` | Utilities |

**NSE industries (58)** (58)

| Value (key) | Label shown |
|---|---|
| `ind:Aerospace & Defense` | Aerospace & Defense |
| `ind:Agricultural Food & other Products` | Agricultural Food & other Products |
| `ind:Agricultural, Commercial & Construction Vehicles` | Agricultural, Commercial & Construction Vehicles |
| `ind:Auto Components` | Auto Components |
| `ind:Automobiles` | Automobiles |
| `ind:Banks` | Banks |
| `ind:Beverages` | Beverages |
| `ind:Capital Markets` | Capital Markets |
| `ind:Cement & Cement Products` | Cement & Cement Products |
| `ind:Chemicals & Petrochemicals` | Chemicals & Petrochemicals |
| `ind:Cigarettes & Tobacco Products` | Cigarettes & Tobacco Products |
| `ind:Commercial Services & Supplies` | Commercial Services & Supplies |
| `ind:Construction` | Construction |
| `ind:Consumable Fuels` | Consumable Fuels |
| `ind:Consumer Durables` | Consumer Durables |
| `ind:Diversified` | Diversified |
| `ind:Diversified FMCG` | Diversified FMCG |
| `ind:Diversified Metals` | Diversified Metals |
| `ind:Electrical Equipment` | Electrical Equipment |
| `ind:Engineering Services` | Engineering Services |
| `ind:Entertainment` | Entertainment |
| `ind:Ferrous Metals` | Ferrous Metals |
| `ind:Fertilizers & Agrochemicals` | Fertilizers & Agrochemicals |
| `ind:Finance` | Finance |
| `ind:Financial Technology (Fintech)` | Financial Technology (Fintech) |
| `ind:Food Products` | Food Products |
| `ind:Gas` | Gas |
| `ind:Healthcare Equipment & Supplies` | Healthcare Equipment & Supplies |
| `ind:Healthcare Services` | Healthcare Services |
| `ind:Household Products` | Household Products |
| `ind:IT - Hardware` | IT - Hardware |
| `ind:IT - Services` | IT - Services |
| `ind:IT - Software` | IT - Software |
| `ind:Industrial Manufacturing` | Industrial Manufacturing |
| `ind:Industrial Products` | Industrial Products |
| `ind:Insurance` | Insurance |
| `ind:Leisure Services` | Leisure Services |
| `ind:Media` | Media |
| `ind:Metals & Minerals Trading` | Metals & Minerals Trading |
| `ind:Minerals & Mining` | Minerals & Mining |
| `ind:Non - Ferrous Metals` | Non - Ferrous Metals |
| `ind:Oil` | Oil |
| `ind:Other Construction Materials` | Other Construction Materials |
| `ind:Other Consumer Services` | Other Consumer Services |
| `ind:Other Utilities` | Other Utilities |
| `ind:Paper, Forest & Jute Products` | Paper, Forest & Jute Products |
| `ind:Personal Products` | Personal Products |
| `ind:Petroleum Products` | Petroleum Products |
| `ind:Pharmaceuticals & Biotechnology` | Pharmaceuticals & Biotechnology |
| `ind:Power` | Power |
| `ind:Printing & Publication` | Printing & Publication |
| `ind:Realty` | Realty |
| `ind:Retailing` | Retailing |
| `ind:Telecom - Equipment & Accessories` | Telecom - Equipment & Accessories |
| `ind:Telecom - Services` | Telecom - Services |
| `ind:Textiles & Apparels` | Textiles & Apparels |
| `ind:Transport Infrastructure` | Transport Infrastructure |
| `ind:Transport Services` | Transport Services |

## Heatmap scope — all options

**Yours** (2)

| Value (key) | Label shown |
|---|---|
| `mine` | My shares (114) |
| `wl` | My watchlist (4) |

**Broad market** (7)

| Value (key) | Label shown |
|---|---|
| `idx:NIFTY50` | Nifty 50 (50) |
| `idx:NIFTYNEXT50` | Nifty Next 50 (50) |
| `idx:NIFTY100` | Nifty 100 (100) |
| `idx:NIFTY200` | Nifty 200 (200) |
| `idx:NIFTY500` | Nifty 500 (498) |
| `idx:NIFTYLARGEMID250` | Nifty LargeMidcap 250 (249) |
| `idx:NIFTYMIDSMALL400` | Nifty MidSmallcap 400 (398) |

**Mid and small** (8)

| Value (key) | Label shown |
|---|---|
| `idx:NIFTYMIDCAP50` | Nifty Midcap 50 (50) |
| `idx:NIFTYMIDCAP100` | Nifty Midcap 100 (100) |
| `idx:NIFTYMIDCAP150` | Nifty Midcap 150 (149) |
| `idx:NIFTYMIDCAPSELECT` | Nifty Midcap Select (25) |
| `idx:NIFTYSMALLCAP50` | Nifty Smallcap 50 (50) |
| `idx:NIFTYSMALLCAP100` | Nifty Smallcap 100 (100) |
| `idx:NIFTYSMALLCAP250` | Nifty Smallcap 250 (249) |
| `idx:NIFTYMICROCAP250` | Nifty Microcap 250 (250) |

**Sector and theme indices** (18)

| Value (key) | Label shown |
|---|---|
| `idx:NIFTYBANK` | Nifty Bank (14) |
| `idx:NIFTYPVTBANK` | Nifty Private Bank (10) |
| `idx:NIFTYPSUBANK` | Nifty PSU Bank (12) |
| `idx:NIFTYFINSERVICE` | Nifty Financial Services (20) |
| `idx:NIFTYIT` | Nifty IT (10) |
| `idx:NIFTYAUTO` | Nifty Auto (15) |
| `idx:NIFTYPHARMA` | Nifty Pharma (20) |
| `idx:NIFTYHEALTHCARE` | Nifty Healthcare (20) |
| `idx:NIFTYFMCG` | Nifty FMCG (15) |
| `idx:NIFTYMETAL` | Nifty Metal (15) |
| `idx:NIFTYENERGY` | Nifty Energy (40) |
| `idx:NIFTYOILGAS` | Nifty Oil & Gas (15) |
| `idx:NIFTYREALTY` | Nifty Realty (10) |
| `idx:NIFTYMEDIA` | Nifty Media (10) |
| `idx:NIFTYCONSUMERDURABLES` | Nifty Consumer Durables (14) |
| `idx:NIFTYCOMMODITIES` | Nifty Commodities (30) |
| `idx:NIFTYINFRA` | Nifty Infrastructure (30) |
| `idx:NIFTYMANUFACTURING` | Nifty India Manufacturing (77) |

**NSE sectors (22)** (22)

| Value (key) | Label shown |
|---|---|
| `sec:Automobile and Auto Components` | Automobile and Auto Components |
| `sec:Capital Goods` | Capital Goods |
| `sec:Chemicals` | Chemicals |
| `sec:Construction` | Construction |
| `sec:Construction Materials` | Construction Materials |
| `sec:Consumer Durables` | Consumer Durables |
| `sec:Consumer Services` | Consumer Services |
| `sec:Diversified` | Diversified |
| `sec:Fast Moving Consumer Goods` | Fast Moving Consumer Goods |
| `sec:Financial Services` | Financial Services |
| `sec:Forest Materials` | Forest Materials |
| `sec:Healthcare` | Healthcare |
| `sec:Information Technology` | Information Technology |
| `sec:Media, Entertainment & Publication` | Media, Entertainment & Publication |
| `sec:Metals & Mining` | Metals & Mining |
| `sec:Oil, Gas & Consumable Fuels` | Oil, Gas & Consumable Fuels |
| `sec:Power` | Power |
| `sec:Realty` | Realty |
| `sec:Services` | Services |
| `sec:Telecommunication` | Telecommunication |
| `sec:Textiles` | Textiles |
| `sec:Utilities` | Utilities |

**NSE industries (58)** (58)

| Value (key) | Label shown |
|---|---|
| `ind:Aerospace & Defense` | Aerospace & Defense |
| `ind:Agricultural Food & other Products` | Agricultural Food & other Products |
| `ind:Agricultural, Commercial & Construction Vehicles` | Agricultural, Commercial & Construction Vehicles |
| `ind:Auto Components` | Auto Components |
| `ind:Automobiles` | Automobiles |
| `ind:Banks` | Banks |
| `ind:Beverages` | Beverages |
| `ind:Capital Markets` | Capital Markets |
| `ind:Cement & Cement Products` | Cement & Cement Products |
| `ind:Chemicals & Petrochemicals` | Chemicals & Petrochemicals |
| `ind:Cigarettes & Tobacco Products` | Cigarettes & Tobacco Products |
| `ind:Commercial Services & Supplies` | Commercial Services & Supplies |
| `ind:Construction` | Construction |
| `ind:Consumable Fuels` | Consumable Fuels |
| `ind:Consumer Durables` | Consumer Durables |
| `ind:Diversified` | Diversified |
| `ind:Diversified FMCG` | Diversified FMCG |
| `ind:Diversified Metals` | Diversified Metals |
| `ind:Electrical Equipment` | Electrical Equipment |
| `ind:Engineering Services` | Engineering Services |
| `ind:Entertainment` | Entertainment |
| `ind:Ferrous Metals` | Ferrous Metals |
| `ind:Fertilizers & Agrochemicals` | Fertilizers & Agrochemicals |
| `ind:Finance` | Finance |
| `ind:Financial Technology (Fintech)` | Financial Technology (Fintech) |
| `ind:Food Products` | Food Products |
| `ind:Gas` | Gas |
| `ind:Healthcare Equipment & Supplies` | Healthcare Equipment & Supplies |
| `ind:Healthcare Services` | Healthcare Services |
| `ind:Household Products` | Household Products |
| `ind:IT - Hardware` | IT - Hardware |
| `ind:IT - Services` | IT - Services |
| `ind:IT - Software` | IT - Software |
| `ind:Industrial Manufacturing` | Industrial Manufacturing |
| `ind:Industrial Products` | Industrial Products |
| `ind:Insurance` | Insurance |
| `ind:Leisure Services` | Leisure Services |
| `ind:Media` | Media |
| `ind:Metals & Minerals Trading` | Metals & Minerals Trading |
| `ind:Minerals & Mining` | Minerals & Mining |
| `ind:Non - Ferrous Metals` | Non - Ferrous Metals |
| `ind:Oil` | Oil |
| `ind:Other Construction Materials` | Other Construction Materials |
| `ind:Other Consumer Services` | Other Consumer Services |
| `ind:Other Utilities` | Other Utilities |
| `ind:Paper, Forest & Jute Products` | Paper, Forest & Jute Products |
| `ind:Personal Products` | Personal Products |
| `ind:Petroleum Products` | Petroleum Products |
| `ind:Pharmaceuticals & Biotechnology` | Pharmaceuticals & Biotechnology |
| `ind:Power` | Power |
| `ind:Printing & Publication` | Printing & Publication |
| `ind:Realty` | Realty |
| `ind:Retailing` | Retailing |
| `ind:Telecom - Equipment & Accessories` | Telecom - Equipment & Accessories |
| `ind:Telecom - Services` | Telecom - Services |
| `ind:Textiles & Apparels` | Textiles & Apparels |
| `ind:Transport Infrastructure` | Transport Infrastructure |
| `ind:Transport Services` | Transport Services |

## Heatmap sort

| Value | Label |
|---|---|
| `gain` | Biggest gain first |
| `fall` | Biggest fall first |
| `az` | A to Z |
| `mcap` | Market value |