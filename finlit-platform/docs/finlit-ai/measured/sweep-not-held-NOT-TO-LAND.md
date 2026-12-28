# The not-held sweep (point 2, 28 Dec 2026), on the held branch at b6cdbda7d

Every fixed "does not hold / doesn't hold / holds no / has no" sentence in finlit/ask/*.py was checked against the Learn pack (docs.jsonl.xz, concepts, deep), the Glossary and the routes.

- 90 sentences have no placeholder.
- About 70 are docstrings, prompts, grader phrases or conditional lines ("no figure for it right now", "no earlier quarter to compare"). Those are true where they fire, so they are left out below.
- The table has the ones that make a standing claim.

| Sentence | file:line | Now | Where held / note |
|---|---|---|---|
| "FinLit does not hold the income-tax slab rates, the standard deductions or the rebate limits" | taxcards.py:44 (old) | **FALSE, fixed** | Learn B82 "Old or new tax regime" holds them for 2026-27. Fixed in #2895 (alone, from main) and on the held branch. |
| "FinLit doesn't hold a comparison of the large economies' growth" (CTY-IN-01) | answergeneral.py (old _PAGE_HOLDS row) | **FALSE, fixed** | Learn "Global growth and China": "The IMF expects 7.0% in 2026-27, the fastest among major economies in its table". Line one now names that page. |
| "FinLit doesn't hold what changed at the last GST Council meeting" (FIS-14, built from the question) | answergeneral.py part line | **FALSE, fixed** | Learn "GST rates and the GST Council": how the Council changes rates and the 56th meeting's changes (3 Sep 2025). Line one names the page. |
| "FinLit doesn't hold the money that flowed into or out of bank shares each month, for foreign investors or for mutual funds" | answertopic.py:727 | **Partly false, fixed** | NSDL FPI flows by sector, each fortnight, are held (/api/flows/sectors, fii-dii), but for financial services as a whole, not banks alone. Mutual funds' flows are not published by sector. |
| "FinLit holds growth for the whole economy, not for farms, factories and services one by one, so it can't say what drove it." | answerseries.py:290 | **FALSE, NOT fixed: a test on main pins it** | Learn "GDP and GVA" › "Latest breakdown" holds growth by sector for Jul–Sep 2026 (manufacturing 9.3%, construction 9.8%, farm and mining weak). Proposed: a howtoread block naming that page. |
| ECO-01 line one "... FinLit doesn't hold what drove it." | answerseries.py:238 | **FALSE, NOT fixed: same test** | Same page; its lead is "Manufacturing and construction grew fastest in Jul–Sep 2026; farm and mining output were weak." Proposed: line one ends "Growth by sector is on FinLit Learn's page "GDP and GVA"." |
| "FinLit holds food as one group. It doesn't hold which foods drove it." | answerseries.py:292 | true | The macro page's cpiDivisions has "Food and beverages" as one division. No Learn page holds India's food items (only China's vegetables). |
| "FinLit doesn't hold India's monthly import bill beside the reserves, so it can't say how many months of imports they cover." | answerseries.py:294 | true | Learn has import cover only for 1991 and 2002 (balance-of-payments crisis page). There is no current import bill. |
| "FinLit doesn't hold each sector's strength against the Nifty" (MKT-16) | answergeneral.py:1998 | true as worded | Sector Rotation ranks against the average industry group. No relative-strength figure against the Nifty. MKT-16 is left for later, per you. |
| "FinLit doesn't hold how much of each company's cost is crude." | answertopic.py:286 | true | Not in Learn or the routes. |
| "FinLit doesn't hold what each trust paid for a unit, so it can't show their payouts side by side." | answertopic.py:433 | true | No REIT/InvIT unit price or distribution per unit in the routes or Learn. |
| "FinLit holds no official series for what villages spend." | answertopic.py:630 | true | Learn's household-products page says the same ("no official rural consumption series"). |
| "FinLit doesn't hold its own P/E of past years" | answervalue.py:191 | true where it fires | Only when fewer than 3 past years are read. |
| "FinLit does not hold industry profits through the last downturn (2020–21)" | cards.py:2134 | true | Nightly industry figures start later. Learn has only some companies' FY21 figures from rating rationales. |
| "F&O expiries: FinLit's calendars do not hold the exchanges' expiry dates" | ladder.py:3618 | true as worded | Learn "Options arithmetic and SEBI's F&O rules" holds the rule (each exchange's expiries on one day, Tuesday or Thursday, from SEBI's 26 May 2025 circular). Could name that page; not changed. |
| "Rig counts: FinLit's calendar does not hold the weekly rig count" | ladder.py:3860 | true | Not in Learn or the routes. |
| "FinLit does not keep analysts' estimates ..." | nodata.py:41 | true | No consensus or estimates anywhere in the backend or Learn. |
| "FinLit doesn't hold which industries domestic institutions bought" | ladder.py:3407 | true | NSDL's DII figure is market-wide; AMFI is by scheme category (flows_sectors.DII_REASON). |
| "FinLit doesn't hold how much of that is pledged." | answerholders.py:243 | true where it fires | Only when the company's pledge figure is missing. |
| "FinLit doesn't hold a US sales figure for the full year" | answerparts.py:270 | true where it fires | When only quarterly US sales are read. |
| "... FinLit doesn't hold them bank by bank here." (M6-6) | answergeneral.py:1201 | true | The Learn PSU bank page gives group figures. |
| NEW-12 "FinLit doesn't hold the economic releases and meetings due this week" | ladder.py:3576 (desk_closed_line) | true by your 27 Dec ruling | Said only while world_desk is off. |

Approval asked: tests/test_answer_series.py:142-143 (on main) pin answerseries.py:238 and :290. They would follow the true sentences, with the reason beside them.
