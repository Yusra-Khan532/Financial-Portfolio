# A3: the order of the 227 deep reports

Made by `backend/scripts/deep_report_rank.py` from https://finlitventures.com/api/screener/universe (prices of 2026-12-18) and FinLit's classification table (learn/groups.py). The odd ranks are one A3 session's queue, the even ranks the other's (FinLit AI plan, A3); `deep` marks a doc whose deep report is in `backend/finlit/learn/data/deep/`, and `redirect` a sub-industry whose page redirects to its industry, whose report covers it (never written on its own). The order is fixed on the day it was made so the two queues never overlap; re-running it later moves the ranks with prices.

| Rank | Queue | Doc | Name | Level | Companies | Value (₹ Cr) | Status |
|---|---|---|---|---|---|---|---|
| 1 | odd | `A-M-financial-services` | Financial Services | macro | 712 | 1,29,78,453 | deep |
| 2 | even | `A-S-financial-services` | Financial Services | sector | 712 | 1,29,78,453 | deep |
| 3 | odd | `A-M-consumer-discretionary` | Consumer Discretionary | macro | 1500 | 86,11,766 | deep |
| 4 | even | `A-I-financial-services--banks` | Banks | industry | 41 | 61,47,184 | deep |
| 5 | odd | `A-M-industrials` | Industrials | macro | 1117 | 57,85,246 | deep |
| 6 | even | `A-S-capital-goods` | Capital Goods | sector | 936 | 48,67,425 | deep |
| 7 | odd | `A-M-commodities` | Commodities | macro | 578 | 45,70,952 | deep |
| 8 | even | `A-M-healthcare` | Healthcare | macro | 353 | 41,98,249 | deep |
| 9 | odd | `A-S-healthcare` | Healthcare | sector | 353 | 41,98,249 | deep |
| 10 | even | `A-B-financial-services--banks--private-sector-bank` | Private Sector Bank | sub | 19 | 40,00,759 | deep |
| 11 | odd | `A-S-automobile-and-auto-components` | Automobile and Auto Components | sector | 212 | 36,13,545 | deep |
| 12 | even | `A-I-financial-services--finance` | Finance | industry | 568 | 34,15,672 | deep |
| 13 | odd | `A-I-healthcare--pharmaceuticals-biotechnology` | Pharmaceuticals & Biotechnology | industry | 233 | 32,89,356 | deep |
| 14 | even | `A-B-healthcare--pharmaceuticals-biotechnology--pharmaceuticals` | Pharmaceuticals | sub | 222 | 32,27,171 | deep |
| 15 | odd | `A-M-energy` | Energy | macro | 68 | 32,00,794 | deep |
| 16 | even | `A-S-oil-gas-consumable-fuels` | Oil, Gas & Consumable Fuels | sector | 68 | 32,00,794 | deep |
| 17 | odd | `A-M-information-technology` | Information Technology | macro | 308 | 31,03,702 | deep |
| 18 | even | `A-S-information-technology` | Information Technology | sector | 308 | 31,03,702 | deep |
| 19 | odd | `A-M-telecommunication` | Telecommunication | macro | 46 | 29,99,321 | deep |
| 20 | even | `A-S-telecommunication` | Telecommunication | sector | 46 | 29,99,321 | deep |
| 21 | odd | `A-I-telecommunication--telecom-services` | Telecom - Services | industry | 29 | 29,25,045 | deep |
| 22 | even | `A-I-information-technology--it-software` | IT - Software | industry | 162 | 27,82,955 | deep |
| 23 | odd | `A-B-telecommunication--telecom-services--telecom-cellular-fixed-line-services` | Telecom - Cellular & Fixed line services | sub | 10 | 27,75,228 | deep |
| 24 | even | `A-M-fast-moving-consumer-goods` | Fast Moving Consumer Goods | macro | 431 | 27,10,844 | deep |
| 25 | odd | `A-S-fast-moving-consumer-goods` | Fast Moving Consumer Goods | sector | 431 | 27,10,844 | deep |
| 26 | even | `A-B-information-technology--it-software--computers-software-consulting` | Computers - Software & Consulting | sub | 105 | 26,69,796 | deep |
| 27 | odd | `A-I-oil-gas-consumable-fuels--petroleum-products` | Petroleum Products | industry | 24 | 21,82,665 | deep |
| 28 | even | `A-S-metals-mining` | Metals & Mining | sector | 103 | 21,71,776 | deep |
| 29 | odd | `A-B-oil-gas-consumable-fuels--petroleum-products--refineries-marketing` | Refineries & Marketing | sub | 14 | 21,46,453 | deep |
| 30 | even | `A-I-automobile-and-auto-components--automobiles` | Automobiles | industry | 28 | 20,78,242 | deep |
| 31 | odd | `A-S-consumer-services` | Consumer Services | sector | 272 | 20,55,112 | deep |
| 32 | even | `A-I-financial-services--capital-markets` | Capital Markets | industry | 75 | 20,05,308 | deep |
| 33 | odd | `A-B-financial-services--banks--public-sector-bank` | Public Sector Bank | sub | 12 | 19,77,374 | deep |
| 34 | even | `A-M-utilities` | Utilities | macro | 73 | 19,05,690 | deep |
| 35 | odd | `A-I-power--power` | Power | industry | 44 | 18,68,140 | deep |
| 36 | even | `A-S-power` | Power | sector | 44 | 18,68,140 | deep |
| 37 | odd | `A-B-financial-services--finance--non-banking-financial-company` | Non Banking Financial Company (NBFC) | sub | 292 | 18,62,970 | deep |
| 38 | even | `A-I-consumer-durables--consumer-durables` | Consumer Durables | industry | 307 | 16,45,552 | deep |
| 39 | odd | `A-S-consumer-durables` | Consumer Durables | sector | 307 | 16,45,552 | deep |
| 40 | even | `A-I-capital-goods--electrical-equipment` | Electrical Equipment | industry | 137 | 15,86,178 | deep |
| 41 | odd | `A-I-automobile-and-auto-components--auto-components` | Auto Components | industry | 184 | 15,35,302 | deep |
| 42 | even | `A-I-consumer-services--retailing` | Retailing | industry | 87 | 15,03,662 | deep |
| 43 | odd | `A-S-chemicals` | Chemicals | sector | 340 | 14,43,087 | deep |
| 44 | even | `A-B-automobile-and-auto-components--auto-components--auto-components-equipments` | Auto Components & Equipments | sub | 157 | 13,64,085 | deep |
| 45 | odd | `A-I-capital-goods--industrial-products` | Industrial Products | industry | 544 | 13,46,828 | deep |
| 46 | even | `A-M-services` | Services | macro | 601 | 13,11,787 | deep |
| 47 | odd | `A-S-services` | Services | sector | 601 | 13,11,787 | deep |
| 48 | even | `A-B-capital-goods--electrical-equipment--heavy-electrical-equipment` | Heavy Electrical Equipment | sub | 52 | 12,57,196 | deep |
| 49 | odd | `A-I-financial-services--insurance` | Insurance | industry | 13 | 11,98,319 | deep |
| 50 | even | `A-B-automobile-and-auto-components--automobiles--passenger-cars-utility-vehicles` | Passenger Cars & Utility Vehicles | sub | 8 | 11,44,326 | deep |
| 51 | odd | `A-I-chemicals--chemicals-petrochemicals` | Chemicals & Petrochemicals | industry | 275 | 11,20,427 | deep |
| 52 | even | `A-B-financial-services--insurance--life-insurance` | Life Insurance | sub | 6 | 9,61,889 | deep |
| 53 | odd | `A-B-financial-services--capital-markets--exchange-and-data-platform` | Exchange and Data Platform | sub | 4 | 9,53,309 | deep |
| 54 | even | `A-I-capital-goods--aerospace-defense` | Aerospace & Defense | industry | 33 | 9,42,809 | deep |
| 55 | odd | `A-S-construction-materials` | Construction Materials | sector | 72 | 9,31,308 | deep |
| 56 | even | `A-B-automobile-and-auto-components--automobiles--2-3-wheelers` | 2/3 Wheelers | sub | 13 | 9,30,888 | deep |
| 57 | odd | `A-I-construction--construction` | Construction | industry | 180 | 9,17,821 | deep |
| 58 | even | `A-S-construction` | Construction | sector | 180 | 9,17,821 | deep |
| 59 | odd | `A-I-construction-materials--cement-cement-products` | Cement & Cement Products | industry | 46 | 9,17,531 | deep |
| 60 | even | `A-B-construction-materials--cement-cement-products--cement-cement-products` | Cement & Cement Products | sub | 45 | 9,17,458 | redirect |
| 61 | odd | `A-B-construction--construction--civil-construction` | Civil Construction | sub | 176 | 9,13,439 | deep |
| 62 | even | `A-B-capital-goods--aerospace-defense--aerospace-defense` | Aerospace & Defense | sub | 29 | 9,09,441 | redirect |
| 63 | odd | `A-B-power--power--power-generation` | Power Generation | sub | 33 | 9,03,318 | deep |
| 64 | even | `A-I-fast-moving-consumer-goods--diversified-fmcg` | Diversified FMCG | industry | 5 | 8,90,749 | deep |
| 65 | odd | `A-B-fast-moving-consumer-goods--diversified-fmcg--diversified-fmcg` | Diversified FMCG | sub | 4 | 8,90,532 | redirect |
| 66 | even | `A-I-healthcare--healthcare-services` | Healthcare Services | industry | 92 | 8,53,950 | deep |
| 67 | odd | `A-I-metals-mining--ferrous-metals` | Ferrous Metals | industry | 36 | 8,46,121 | deep |
| 68 | even | `A-I-realty--realty` | Realty | industry | 197 | 8,34,175 | deep |
| 69 | odd | `A-S-realty` | Realty | sector | 197 | 8,34,175 | deep |
| 70 | even | `A-B-realty--realty--residential-commercial-projects` | Residential, Commercial Projects | sub | 177 | 8,09,075 | deep |
| 71 | odd | `A-B-metals-mining--ferrous-metals--iron-steel` | Iron & Steel | sub | 14 | 8,02,603 | deep |
| 72 | even | `A-B-consumer-services--retailing--e-retail-e-commerce` | E-Retail/ E- Commerce | sub | 20 | 7,44,636 | deep |
| 73 | odd | `A-B-healthcare--healthcare-services--hospital` | Hospital | sub | 42 | 7,21,040 | deep |
| 74 | even | `A-I-metals-mining--non-ferrous-metals` | Non - Ferrous Metals | industry | 33 | 6,88,068 | deep |
| 75 | odd | `A-I-capital-goods--industrial-manufacturing` | Industrial Manufacturing | industry | 206 | 6,64,552 | deep |
| 76 | even | `A-B-consumer-durables--consumer-durables--gems-jewellery-and-watches` | Gems, Jewellery And Watches | sub | 111 | 6,38,681 | deep |
| 77 | odd | `A-I-services--transport-infrastructure` | Transport Infrastructure | industry | 18 | 6,10,735 | deep |
| 78 | even | `A-B-chemicals--chemicals-petrochemicals--specialty-chemicals` | Specialty Chemicals | sub | 130 | 5,91,198 | deep |
| 79 | odd | `A-I-fast-moving-consumer-goods--food-products` | Food Products | industry | 145 | 5,79,707 | deep |
| 80 | even | `A-B-power--power--integrated-power-utilities` | Integrated Power Utilities | sub | 6 | 5,51,539 | deep |
| 81 | odd | `A-B-services--transport-infrastructure--port-port-services` | Port & Port services | sub | 5 | 5,08,036 | deep |
| 82 | even | `A-I-consumer-services--leisure-services` | Leisure Services | industry | 131 | 4,91,275 | deep |
| 83 | odd | `A-B-financial-services--capital-markets--asset-management-company` | Asset Management Company | sub | 11 | 4,87,225 | deep |
| 84 | even | `A-B-financial-services--finance--holding-company` | Holding Company | sub | 16 | 4,71,306 | deep |
| 85 | odd | `A-I-services--transport-services` | Transport Services | industry | 122 | 4,34,465 | deep |
| 86 | even | `A-I-fast-moving-consumer-goods--agricultural-food-other-products` | Agricultural Food & other Products | industry | 196 | 4,28,684 | deep |
| 87 | odd | `A-B-fast-moving-consumer-goods--food-products--packaged-foods` | Packaged Foods | sub | 55 | 4,27,401 | deep |
| 88 | even | `A-B-financial-services--finance--investment-company` | Investment Company | sub | 69 | 4,18,782 | deep |
| 89 | odd | `A-B-financial-services--capital-markets--stockbroking-allied` | Stockbroking & Allied | sub | 44 | 4,17,200 | deep |
| 90 | even | `A-B-metals-mining--non-ferrous-metals--aluminium` | Aluminium | sub | 20 | 4,10,407 | deep |
| 91 | odd | `A-I-oil-gas-consumable-fuels--oil` | Oil | industry | 23 | 4,05,378 | deep |
| 92 | even | `A-I-fast-moving-consumer-goods--beverages` | Beverages | industry | 35 | 3,94,761 | deep |
| 93 | odd | `A-B-financial-services--finance--financial-institution` | Financial Institution | sub | 9 | 3,63,116 | deep |
| 94 | even | `A-B-oil-gas-consumable-fuels--oil--oil-exploration-production` | Oil Exploration & Production | sub | 6 | 3,59,676 | deep |
| 95 | odd | `A-B-consumer-services--retailing--speciality-retail` | Speciality Retail | sub | 27 | 3,57,271 | deep |
| 96 | even | `A-B-fast-moving-consumer-goods--personal-products--personal-care` | Personal Care | sub | 23 | 3,54,978 | deep |
| 97 | odd | `A-I-fast-moving-consumer-goods--personal-products` | Personal Products | industry | 23 | 3,54,978 | deep |
| 98 | even | `A-I-oil-gas-consumable-fuels--gas` | Gas | industry | 13 | 3,53,311 | deep |
| 99 | odd | `A-I-metals-mining--metals-minerals-trading` | Metals & Minerals Trading | industry | 14 | 3,50,634 | deep |
| 100 | even | `A-B-capital-goods--industrial-products--iron-steel-products` | Iron & Steel Products | sub | 155 | 3,48,930 | deep |
| 101 | odd | `A-B-consumer-durables--consumer-durables--paints` | Paints | sub | 10 | 3,30,360 | deep |
| 102 | even | `A-B-metals-mining--metals-minerals-trading--trading-minerals` | Trading - Minerals | sub | 4 | 3,29,019 | deep |
| 103 | odd | `A-I-capital-goods--agricultural-commercial-construction-vehicles` | Agricultural, Commercial & Construction Vehicles | industry | 16 | 3,27,059 | deep |
| 104 | even | `A-I-textiles--textiles-apparels` | Textiles & Apparels | industry | 369 | 3,23,181 | deep |
| 105 | odd | `A-S-textiles` | Textiles | sector | 369 | 3,23,181 | deep |
| 106 | even | `A-I-chemicals--fertilizers-agrochemicals` | Fertilizers & Agrochemicals | industry | 64 | 3,15,081 | deep |
| 107 | odd | `A-B-capital-goods--electrical-equipment--other-electrical-equipment` | Other Electrical Equipment | sub | 81 | 3,04,438 || deep |
| 108 | even | `A-B-consumer-services--leisure-services--hotels-resorts` | Hotels & Resorts | sub | 76 | 3,02,170 | deep |
| 109 | odd | `A-B-consumer-durables--consumer-durables--household-appliances` | Household Appliances | sub | 26 | 3,01,166 || deep |
| 110 | even | `A-I-information-technology--it-services` | IT - Services | industry | 118 | 2,98,763 | deep |
| 111 | odd | `A-B-information-technology--it-services--it-enabled-services` | IT Enabled Services | sub | 111 | 2,94,262 || deep |
| 112 | even | `A-B-consumer-services--retailing--diversified-retail` | Diversified Retail | sub | 17 | 2,85,585 | deep |
| 113 | odd | `A-I-oil-gas-consumable-fuels--consumable-fuels` | Consumable Fuels | industry | 8 | 2,59,440 || deep |
| 114 | even | `A-I-services--commercial-services-supplies` | Commercial Services & Supplies | industry | 459 | 2,55,751 | deep |
| 115 | odd | `A-B-capital-goods--agricultural-commercial-construction-vehicles--commercial-vehicles` | Commercial Vehicles | sub | 4 | 2,50,488 || deep |
| 116 | even | `A-B-power--power--power-transmission` | Power - Transmission | sub | 1 | 2,48,419 | deep |
| 117 | odd | `A-B-fast-moving-consumer-goods--beverages--breweries-distilleries` | Breweries & Distilleries | sub | 29 | 2,48,044 || deep |
| 118 | even | `A-B-financial-services--insurance--general-insurance` | General Insurance | sub | 6 | 2,34,556 | deep |
| 119 | odd | `A-B-capital-goods--industrial-products--compressors-pumps-diesel-engines` | Compressors, Pumps & Diesel Engines | sub | 15 | 2,30,086 || deep |
| 120 | even | `A-B-metals-mining--non-ferrous-metals--zinc` | Zinc | sub | 2 | 2,27,991 | deep |
| 121 | odd | `A-B-services--transport-services--airline` | Airline | sub | 4 | 2,14,715 || deep |
| 122 | even | `A-I-financial-services--financial-technology` | Financial Technology (Fintech) | industry | 15 | 2,11,971 | deep |
| 123 | odd | `A-B-textiles--textiles-apparels--other-textile-products` | Other Textile Products | sub | 283 | 2,11,604 || deep |
| 124 | even | `A-B-financial-services--financial-technology--financial-technology` | Financial Technology (Fintech) | sub | 14 | 2,08,422 | redirect |
| 125 | odd | `A-B-financial-services--finance--housing-finance-company` | Housing Finance Company | sub | 20 | 2,04,771 || deep |
| 126 | even | `A-B-capital-goods--industrial-products--cables-electricals` | Cables - Electricals | sub | 26 | 2,04,319 | deep |
| 127 | odd | `A-B-fast-moving-consumer-goods--agricultural-food-other-products--edible-oil` | Edible Oil | sub | 40 | 1,90,800 || deep |
| 128 | even | `A-B-chemicals--chemicals-petrochemicals--explosives` | Explosives | sub | 5 | 1,87,370 | deep |
| 129 | odd | `A-B-metals-mining--minerals-mining--industrial-minerals` | Industrial Minerals | sub | 15 | 1,84,698 || deep |
| 130 | even | `A-I-metals-mining--minerals-mining` | Minerals & Mining | industry | 15 | 1,84,698 | deep |
| 131 | odd | `A-B-chemicals--fertilizers-agrochemicals--fertilizers` | Fertilizers | sub | 28 | 1,82,260 || deep |
| 132 | even | `A-B-consumer-durables--consumer-durables--consumer-electronics` | Consumer Electronics | sub | 24 | 1,67,534 | deep |
| 133 | odd | `A-B-oil-gas-consumable-fuels--gas--lpg-cng-png-ln-g-supplier` | LPG/CNG/PNG/LN G Supplier | sub | 9 | 1,65,847 || deep |
| 134 | even | `A-B-chemicals--chemicals-petrochemicals--commodity-chemicals` | Commodity Chemicals | sub | 73 | 1,64,898 | deep |
| 135 | odd | `A-B-automobile-and-auto-components--auto-components--tyres-rubber-products` | Tyres & Rubber Products | sub | 19 | 1,61,133 || deep |
| 136 | even | `A-B-power--power--power-distribution` | Power Distribution | sub | 2 | 1,60,627 | deep |
| 137 | odd | `A-B-services--transport-services--logistics-solution-provider` | Logistics Solution Provider | sub | 87 | 1,53,026 || deep |
| 138 | even | `A-B-fast-moving-consumer-goods--beverages--other-beverages` | Other Beverages | sub | 5 | 1,46,234 | deep |
| 139 | odd | `A-S-media-entertainment-publication` | Media, Entertainment & Publication | sector | 143 | 1,40,200 || deep |
| 140 | even | `A-B-oil-gas-consumable-fuels--gas--gas-transmission-marketing` | Gas Transmission/Marketing | sub | 3 | 1,38,017 | deep |
| 141 | odd | `A-B-telecommunication--telecom-services--telecom-infrastructure` | Telecom - Infrastructure | sub | 10 | 1,37,085 || deep |
| 142 | even | `A-B-fast-moving-consumer-goods--agricultural-food-other-products--tea-coffee` | Tea & Coffee | sub | 27 | 1,33,177 | deep |
| 143 | odd | `A-B-chemicals--fertilizers-agrochemicals--pesticides-agrochemicals` | Pesticides & Agrochemicals | sub | 34 | 1,32,736 || deep |
| 144 | even | `A-B-capital-goods--industrial-products--plastic-products-industrial` | Plastic Products - Industrial | sub | 75 | 1,29,286 | deep |
| 145 | odd | `A-B-capital-goods--industrial-products--other-industrial-products` | Other Industrial Products | sub | 56 | 1,26,610 || deep |
| 146 | even | `A-I-media-entertainment-publication--entertainment` | Entertainment | industry | 88 | 1,21,934 | deep |
| 147 | odd | `A-B-services--commercial-services-supplies--diversified-commercial-services` | Diversified Commercial Services | sub | 169 | 1,19,459 || deep |
| 148 | even | `A-B-capital-goods--industrial-manufacturing--ship-building-allied-services` | Ship Building & Allied Services | sub | 5 | 1,15,756 | deep |
| 149 | odd | `A-B-information-technology--it-software--software-products` | Software Products | sub | 53 | 1,12,460 || deep |
| 150 | even | `A-B-financial-services--banks--other-bank` | Other Bank | sub | 9 | 1,04,843 | deep |
| 151 | odd | `A-B-textiles--textiles-apparels--garments-apparels` | Garments & Apparels | sub | 66 | 1,03,243 || deep |
| 152 | even | `A-B-metals-mining--diversified-metals--diversified-metals` | Diversified Metals | sub | 5 | 1,02,254 | redirect |
| 153 | odd | `A-I-metals-mining--diversified-metals` | Diversified Metals | industry | 5 | 1,02,254 || deep |
| 154 | even | `A-B-consumer-services--retailing--internet-catalogue-retail` | Internet & Catalogue Retail | sub | 10 | 1,00,190 | deep |
| 155 | odd | `A-B-services--transport-infrastructure--airport-airport-services` | Airport & Airport services | sub | 2 | 99,156 || deep |
| 156 | even | `A-I-diversified--diversified` | Diversified | industry | 19 | 97,567 | deep |
| 157 | odd | `A-M-diversified` | Diversified | macro | 19 | 97,567 || deep |
| 158 | even | `A-S-diversified` | Diversified | sector | 19 | 97,567 | deep |
| 159 | odd | `A-B-consumer-services--leisure-services--tour-travel-related-services` | Tour, Travel Related Services | sub | 23 | 90,541 || deep |
| 160 | even | `A-B-diversified--diversified--diversified` | Diversified | sub | 16 | 89,698 | redirect |
| 161 | odd | `A-B-healthcare--healthcare-services--healthcare-service-provider` | Healthcare Service Provider | sub | 38 | 87,504 || deep |
| 162 | even | `A-B-consumer-services--leisure-services--restaurants` | Restaurants | sub | 16 | 85,677 | deep |
| 163 | odd | `A-B-financial-services--capital-markets--depositories-clearing-houses-and-other-intermediaries` | Depositories, Clearing Houses and Other Intermediaries | sub | 4 | 80,459 || deep |
| 164 | even | `A-B-fast-moving-consumer-goods--food-products--dairy-products` | Dairy Products | sub | 17 | 79,107 | deep |
| 165 | odd | `A-B-capital-goods--industrial-products--abrasives-bearings` | Abrasives & Bearings | sub | 8 | 78,601 | deep |
| 166 | even | `A-B-telecommunication--telecom-equipment-accessories--telecom-equipment-accessories` | Telecom - Equipment & Accessories | sub | 17 | 74,276 | redirect |
| 167 | odd | `A-I-telecommunication--telecom-equipment-accessories` | Telecom - Equipment & Accessories | industry | 17 | 74,276 | deep |
| 168 | even | `A-B-financial-services--finance--other-financial-services` | Other Financial Services | sub | 133 | 68,753 | deep |
| 169 | odd | `A-B-capital-goods--industrial-products--castings-forgings` | Castings & Forgings | sub | 28 | 67,332 | deep |
| 170 | even | `A-B-chemicals--chemicals-petrochemicals--industrial-gases` | Industrial Gases | sub | 8 | 63,265 | deep |
| 171 | odd | `A-B-healthcare--pharmaceuticals-biotechnology--biotechnology` | Biotechnology | sub | 6 | 61,798 | deep |
| 172 | even | `A-I-consumer-services--other-consumer-services` | Other Consumer Services | industry | 54 | 60,176 | deep |
| 173 | odd | `A-B-services--commercial-services-supplies--trading-distributors` | Trading & Distributors | sub | 212 | 59,488 | deep |
| 174 | even | `A-B-capital-goods--industrial-products--electrodes-refractories` | Electrodes & Refractories | sub | 15 | 58,674 | deep |
| 175 | odd | `A-B-fast-moving-consumer-goods--agricultural-food-other-products--other-agricultural-products` | Other Agricultural Products | sub | 86 | 54,990 | deep |
| 176 | even | `A-I-healthcare--healthcare-equipment-supplies` | Healthcare Equipment & Supplies | industry | 28 | 54,943 | deep |
| 177 | odd | `A-B-financial-services--capital-markets--financial-products-distributor` | Financial Products Distributor | sub | 5 | 54,604 | deep |
| 178 | even | `A-B-healthcare--healthcare-equipment-supplies--medical-equipment-supplies` | Medical Equipment & Supplies | sub | 26 | 53,976 | deep |
| 179 | odd | `A-B-services--transport-services--shipping` | Shipping | sub | 14 | 52,548 | deep |
| 180 | even | `A-B-consumer-durables--consumer-durables--footwear` | Footwear | sub | 15 | 50,732 | deep |
| 181 | odd | `A-B-oil-gas-consumable-fuels--gas--trading-gas` | Trading - Gas | sub | 1 | 49,447 | deep |
| 182 | even | `A-B-fast-moving-consumer-goods--agricultural-food-other-products--sugar` | Sugar | sub | 39 | 49,362 | deep |
| 183 | odd | `A-B-services--commercial-services-supplies--business-process-outsourcing-knowledge-process-outsourcing` | Business Process Outsourcing (BPO)/ Knowledge Process Outsourcing (KPO) | sub | 18 | 47,177 | deep |
| 184 | even | `A-B-media-entertainment-publication--entertainment--media-entertainment` | Media & Entertainment | sub | 25 | 46,575 | deep |
| 185 | odd | `A-B-capital-goods--agricultural-commercial-construction-vehicles--construction-vehicles` | Construction Vehicles | sub | 5 | 45,691 | deep |
| 186 | even | `A-B-healthcare--healthcare-services--healthcare-research-analytics-technology` | Healthcare Research, Analytics & Technology | sub | 11 | 45,402 | deep |
| 187 | odd | `A-B-consumer-services--other-consumer-services--e-learning` | E-Learning | sub | 11 | 42,743 | deep |
| 188 | even | `A-B-chemicals--chemicals-petrochemicals--carbon-black` | Carbon Black | sub | 2 | 39,768 | deep |
| 189 | odd | `A-B-fast-moving-consumer-goods--food-products--other-food-products` | Other Food Products | sub | 45 | 39,664 | deep |
| 190 | even | `A-B-metals-mining--non-ferrous-metals--copper` | Copper | sub | 4 | 38,471 | deep |
| 191 | odd | `A-I-utilities--other-utilities` | Other Utilities | industry | 29 | 37,551 | deep |
| 192 | even | `A-S-utilities` | Utilities | sector | 29 | 37,551 | deep |
| 193 | odd | `A-B-oil-gas-consumable-fuels--petroleum-products--lubricants` | Lubricants | sub | 10 | 36,212 | deep |
| 194 | even | `A-B-media-entertainment-publication--entertainment--tv-broadcasting-software-production` | TV Broadcasting & Software Production | sub | 20 | 35,233 | deep |
| 195 | odd | `A-B-oil-gas-consumable-fuels--oil--oil-storage-transportation` | Oil Storage & Transportation | sub | 3 | 35,200 | deep |
| 196 | even | `A-I-fast-moving-consumer-goods--household-products` | Household Products | industry | 20 | 32,248 | deep |
| 197 | odd | `A-B-chemicals--chemicals-petrochemicals--petrochemicals` | Petrochemicals | sub | 15 | 31,887 | deep |
| 198 | even | `A-B-consumer-durables--consumer-durables--plywood-boards-laminates` | Plywood Boards/ Laminates | sub | 16 | 31,620 | deep |
| 199 | odd | `A-B-capital-goods--agricultural-commercial-construction-vehicles--tractors` | Tractors | sub | 4 | 30,431 | deep |
| 200 | even | `A-B-fast-moving-consumer-goods--cigarettes-tobacco-products--cigarettes-tobacco-products` | Cigarettes & Tobacco Products | sub | 7 | 29,717 | redirect |
| 201 | odd | `A-I-fast-moving-consumer-goods--cigarettes-tobacco-products` | Cigarettes & Tobacco Products | industry | 7 | 29,717 | deep |
| 202 | even | `A-B-consumer-durables--consumer-durables--ceramics` | Ceramics | sub | 12 | 27,005 | deep |
| 203 | odd | `A-I-forest-materials--paper-forest-jute-products` | Paper, Forest & Jute Products | industry | 63 | 24,781 | deep |
| 204 | even | `A-S-forest-materials` | Forest Materials | sector | 63 | 24,781 | deep |
| 205 | odd | `A-B-media-entertainment-publication--entertainment--film-production-distribution-exhibition` | Film Production, Distribution & Exhibition | sub | 38 | 24,445 | deep |
| 206 | even | `A-B-financial-services--finance--microfinance-institutions` | Microfinance Institutions | sub | 5 | 24,097 | deep |
| 207 | odd | `A-B-fast-moving-consumer-goods--food-products--animal-feed` | Animal Feed | sub | 7 | 22,762 | deep |
| 208 | even | `A-B-forest-materials--paper-forest-jute-products--paper-paper-products` | Paper & Paper Products | sub | 54 | 22,756 | deep |
| 209 | odd | `A-I-information-technology--it-hardware` | IT - Hardware | industry | 28 | 21,984 | deep |
| 210 | even | `A-B-information-technology--it-hardware--computers-hardware-equipments` | Computers Hardware & Equipments | sub | 27 | 21,942 | deep |
| 211 | odd | `A-B-metals-mining--ferrous-metals--sponge-iron` | Sponge Iron | sub | 7 | 20,690 | deep |
| 212 | even | `A-B-consumer-durables--consumer-durables--furniture-home-furnishing` | Furniture, Home Furnishing | sub | 24 | 20,159 | deep |
| 213 | odd | `A-B-consumer-durables--consumer-durables--houseware` | Houseware | sub | 11 | 18,647 | deep |
| 214 | even | `A-B-fast-moving-consumer-goods--household-products--stationary` | Stationary | sub | 9 | 18,481 | deep |
| 215 | odd | `A-B-consumer-durables--consumer-durables--plastic-products-consumer` | Plastic Products - Consumer | sub | 14 | 16,253 | deep |
| 216 | even | `A-B-media-entertainment-publication--entertainment--digital-entertainment` | Digital Entertainment | sub | 4 | 15,615 | deep |
| 217 | odd | `A-I-construction-materials--other-construction-materials` | Other Construction Materials | industry | 26 | 13,777 | deep |
| 218 | even | `A-I-media-entertainment-publication--media` | Media | industry | 44 | 13,507 | deep |
| 219 | odd | `A-B-construction-materials--other-construction-materials--other-construction-materials` | Other Construction Materials | sub | 25 | 12,899 | redirect |
| 220 | even | `A-B-telecommunication--telecom-services--other-telecom-services` | Other Telecom Services | sub | 9 | 12,732 | deep |
| 221 | odd | `A-B-metals-mining--ferrous-metals--ferro-silica-manganese` | Ferro & Silica Manganese | sub | 13 | 9,224 | deep |
| 222 | even | `A-B-consumer-services--leisure-services--amusement-parks-other-recreation` | Amusement Parks/ Other Recreation | sub | 9 | 8,143 | deep |
| 223 | odd | `A-B-consumer-durables--consumer-durables--sanitary-ware` | Sanitary Ware | sub | 3 | 8,009 | deep |
| 224 | even | `A-B-consumer-durables--consumer-durables--granites-marbles` | Granites & Marbles | sub | 10 | 6,353 | deep |
| 225 | odd | `A-B-fast-moving-consumer-goods--food-products--meat-products-including-poultry` | Meat Products including Poultry | sub | 6 | 5,462 | deep |
| 226 | even | `A-I-media-entertainment-publication--printing-publication` | Printing & Publication | industry | 11 | 4,759 | deep |
| 227 | odd | `A-B-media-entertainment-publication--printing-publication--printing-publication` | Printing & Publication | sub | 9 | 1,185 | redirect |

## A3-extra: the NSE groups with no Full report yet (task #862, 20 Dec 2026)

Why: the 227 above are the family-A Learn docs that have a Full report. FinLit's Learn tree holds 63 more NSE groups (61 basic industries
and 2 industries) with a Quick view only, so no deep report was ever planned for them; the public comparison of 20 Dec 2026 showed reports on 37 of
them elsewhere (Coal, Packaging, Railway Wagons, Waste Management, Power Trading, Pharmacy Retail and others). They are ranked here the same way (the
companies `learn/groups.py` places in each, market values from /api/screener/universe of 2026-12-20, made by `backend/scripts/deep_report_rank.py`
with `rank(..., extra=True)`), as ranks 228 and up. Queue `auto`: the pipeline's (A3-auto, `docs/finlit-ai/A3-AUTO.md`), never an A3 session's. Since 21 Dec 2026, 22:08 UTC (the coordinator) every rank here is hand-written by a named session instead: 228-245 A3-even-2, 246-263 data-even, 264-273 A3-odd-2 and 274-282 A12b (`finlit/learn/autowrite/queue.py` SESSION_HOLDS), so the pipeline skips them; the Queue column stays `auto`. A
deep report for one of them also gives the doc its Full report.

| Rank | Queue | Doc | Name | Level | Companies | Value (₹ Cr) | Status |
|---|---|---|---|---|---|---|---|
| 228 | auto | `A-B-capital-goods--industrial-manufacturing--industrial-products` | Industrial Products | sub | 193 | 5,23,903 | deep |
| 229 | auto | `A-B-oil-gas-consumable-fuels--consumable-fuels--coal` | Coal | sub | 4 | 2,55,591 | deep |
| 230 | auto | `A-B-capital-goods--industrial-products--packaging` | Packaging | sub | 102 | 52,346 | deep |
| 231 | auto | `A-B-capital-goods--industrial-products--aluminium-copper-zinc-products` | Aluminium, Copper & Zinc Products | sub | 25 | 25,208 | deep |
| 232 | auto | `A-B-utilities--other-utilities--water-supply-management` | Water Supply & Management | sub | 9 | 22,128 | deep |
| 233 | auto | `A-B-metals-mining--metals-minerals-trading--trading-metals` | Trading - Metals | sub | 10 | 21,455 | deep |
| 234 | auto | `A-B-chemicals--chemicals-petrochemicals--dyes-and-pigments` | Dyes And Pigments | sub | 18 | 20,296 | deep |
| 235 | auto | `A-B-capital-goods--industrial-manufacturing--railway-wagons` | Railway Wagons | sub | 3 | 18,792 | deep |
| 236 | auto | `A-B-consumer-services--retailing--pharmacy-retail` | Pharmacy Retail | sub | 3 | 15,258 | deep |
| 237 | auto | `A-B-services--transport-services--transport-related-services` | Transport Related Services | sub | 3 | 12,086 | deep |
| 238 | auto | `A-B-consumer-services--other-consumer-services--education` | Education | sub | 31 | 11,941 | deep |
| 239 | auto | `A-B-utilities--other-utilities--waste-management` | Waste Management | sub | 16 | 11,292 | deep |
| 240 | auto | `A-B-services--engineering-services--dredging` | Dredging | sub | 2 | 11,124 | deep |
| 241 | auto | `A-I-services--engineering-services` | Engineering Services | industry | 2 | 11,124 | deep |
| 242 | auto | `A-B-fast-moving-consumer-goods--household-products--household-products` | Household Products | sub | 10 | 10,875 | deep |
| 243 | auto | `A-B-metals-mining--non-ferrous-metals--precious-metals` | Precious Metals | sub | 3 | 10,598 | deep |
| 244 | auto | `A-B-capital-goods--industrial-products--rubber` | Rubber | sub | 15 | 9,641 | deep |
| 245 | auto | `A-B-financial-services--capital-markets--ratings` | Ratings | sub | 2 | 9,310 | deep |
| 246 | auto | `A-B-capital-goods--industrial-products--glass-industrial` | Glass - Industrial | sub | 6 | 7,906 | deep |
| 247 | auto | `A-B-textiles--textiles-apparels--trading-textile-products` | Trading - Textile Products | sub | 10 | 7,343 | deep |
| 248 | auto | `A-B-consumer-services--other-consumer-services--other-consumer-services` | Other Consumer Services | sub | 12 | 6,795 | deep |
| 249 | auto | `A-B-consumer-durables--consumer-durables--leather-and-leather-products` | Leather And Leather Products | sub | 11 | 6,746 | deep |
| 250 | auto | `A-B-oil-gas-consumable-fuels--oil--oil-equipment-services` | Oil Equipment & Services | sub | 8 | 6,242 | deep |
| 251 | auto | `A-B-metals-mining--ferrous-metals--pig-iron` | Pig Iron | sub | 1 | 6,132 | deep |
| 252 | auto | `A-B-media-entertainment-publication--media--print-media` | Print Media | sub | 7 | 5,946 | deep |
| 253 | auto | `A-B-services--commercial-services-supplies--consulting-services` | Consulting Services | sub | 35 | 5,400 | deep |
| 254 | auto | `A-B-media-entertainment-publication--media--advertising-media-agencies` | Advertising & Media Agencies | sub | 28 | 4,638 | deep |
| 255 | auto | `A-B-power--power--power-trading` | Power Trading | sub | 1 | 3,964 | deep |
| 256 | auto | `A-B-oil-gas-consumable-fuels--oil--offshore-support-solution-drilling` | Offshore Support Solution Drilling | sub | 5 | 3,934 | deep |
| 257 | auto | `A-B-services--transport-infrastructure--road-assets-toll-annuity-hybrid-annuity` | Road Assets–Toll, Annuity, Hybrid- Annuity | sub | 7 | 3,093 | deep |
| 258 | auto | `A-B-chemicals--chemicals-petrochemicals--trading-chemicals` | Trading - Chemicals | sub | 14 | 3,088 | deep |
| 259 | auto | `A-B-automobile-and-auto-components--automobiles--auto-dealer` | Auto Dealer | sub | 7 | 3,071 | deep |
| 260 | auto | `A-B-financial-services--capital-markets--other-capital-market-related-services` | Other Capital Market related Services | sub | 5 | 2,700 | deep |
| 261 | auto | `A-B-fast-moving-consumer-goods--food-products--seafood` | Seafood | sub | 10 | 2,694 | deep |
| 262 | auto | `A-B-consumer-durables--consumer-durables--diversified-consumer-products` | Diversified consumer products | sub | 3 | 2,293 |  |
| 263 | auto | `A-B-financial-services--insurance--insurance-distributors` | Insurance Distributors | sub | 1 | 1,834 | deep |
| 264 | auto | `A-B-forest-materials--paper-forest-jute-products--jute-jute-products` | Jute & Jute Products | sub | 5 | 1,686 | deep |
| 265 | auto | `A-B-services--transport-services--road-transport` | Road Transport | sub | 12 | 1,649 | deep |
| 266 | auto | `A-B-consumer-durables--consumer-durables--glass-consumer` | Glass - Consumer | sub | 1 | 1,643 | deep |
| 267 | auto | `A-B-automobile-and-auto-components--auto-components--trading-auto-components` | Trading - Auto Components | sub | 2 | 1,554 | deep |
| 268 | auto | `A-B-media-entertainment-publication--media--web-based-media-and-service` | Web based media and service | sub | 4 | 1,339 | deep |
| 269 | auto | `A-B-utilities--other-utilities--multi-utilities` | Multi Utilities | sub | 1 | 1,318 | deep |
| 270 | auto | `A-B-media-entertainment-publication--media--electronic-media` | Electronic Media | sub | 4 | 982 | deep |
| 271 | auto | `A-B-realty--realty--real-estate-related-services` | Real Estate related services | sub | 9 | 864 | deep |
| 272 | auto | `A-B-consumer-services--retailing--distributors` | Distributors | sub | 7 | 723 | deep |
| 273 | auto | `A-B-consumer-services--leisure-services--wellness` | Wellness | sub | 3 | 656 | deep |
| 274 | auto | `A-B-consumer-durables--consumer-durables--leisure-products` | Leisure Products | sub | 6 | 489 | deep |
| 275 | auto | `A-B-capital-goods--agricultural-commercial-construction-vehicles--dealers-commercial-vehicles-tractors-construction-vehicles` | Dealers– Commercial Vehicles, Tractors, Construction Vehicles | sub | 3 | 441 | deep |
| 276 | auto | `A-B-chemicals--chemicals-petrochemicals--printing-inks` | Printing Inks | sub | 1 | 429 | deep |
| 277 | auto | `A-B-services--commercial-services-supplies--data-processing-services` | Data Processing Services | sub | 2 | 260 | deep |
| 278 | auto | `A-B-forest-materials--paper-forest-jute-products--forest-products` | Forest Products | sub | 3 | 238 | deep |
| 279 | auto | `A-B-oil-gas-consumable-fuels--consumable-fuels--trading-coal` | Trading - Coal | sub | 3 | 77 | deep |
| 280 | auto | `A-B-utilities--other-utilities--other-utilities` | Other Utilities | sub | 2 | 60 |  |
| 281 | auto | `A-B-consumer-durables--consumer-durables--cycles` | Cycles | sub | 1 | 56 |  |
| 282 | auto | `A-B-consumer-services--other-consumer-services--food-storage-facilities` | Food Storage Facilities | sub | 1 | 9 |  |

Not ranked, no listed company in FinLit's classification table on 2026-12-20 (a deep report needs its companies' figures; ranked when one lists):
`A-B-financial-services--finance--securitisation` (Securitisation); `A-B-financial-services--insurance--other-insurance-companies` (Other Insurance Companies); `A-B-realty--realty--real-estate-investment-trusts` (Real Estate Investment Trusts (REITs)); `A-B-services--public-services--development-authority` (Development Authority); `A-B-services--public-services--urban-local-bodies` (Urban Local Bodies); `A-B-services--transport-services--railways` (Railways); `A-B-utilities--other-utilities--emergency-services` (Emergency Services); `A-I-services--public-services` (Public Services).
