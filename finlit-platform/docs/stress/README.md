# Filling the Stress Lab company settings

**Since 7 Dec 2026 (Global Desk Part 13a, task #589) the first way is Console > Company exposure.** Add each figure there from the company's stored annual report: the page and the sentence quoted exactly as it is printed. A figure counts only after the quote is found on that page and an administrator accepts it. The Stress Lab then reads the company's newest accepted figures before any row of `industry_exposure.json`: exports (or revenue from outside India), imported and crude-linked raw materials, and crude-linked revenue. "The assumptions behind it" names the report and page. Every change is kept with who, when and why (`docs/WORLD.md` D61–D64). The CSV route below still works for the table's own company rows.

Every company already has working settings: its own industry's row, or the NSE sector's (the page says which, under "The assumptions behind it"). A company row replaces those with figures from the company's own annual report, for the settings where the report says something.

1. Open `company-rows-first-50.csv` (the 50 largest covered companies) in Excel or Google Sheets. Do not rename columns.
2. For each company, for each setting you can find in the annual report, fill the `<setting>_new` cell (a share from 0 to 1, or a percentage like 12%) **and** `<setting>_where_found` (the report and page, for example "Board report p.41"). Fill `annual_report_year` (FY26). Leave a setting blank to keep the industry value.
   - Where to look for each setting: `launch` notes in the handover, summarised in `docs/STRESS.md`.
3. Check the sheet (writes nothing): `python backend/scripts/stress_company_rows.py filled.csv`
4. Load it: `python backend/scripts/stress_company_rows.py filled.csv --write`, then open a pull request with the changed `industry_exposure.json`.

The loader refuses a value with no source, a value outside 0 to 1, a row with no report year, and a row whose shares cannot add up (for example 70% crude and 50% imported materials). The raw-material shares are one mix and the export and crude-linked shares are another: when you fill one share of a mix, the others keep their current value (the `_now` column), they are not reset to 0.

Statements on the site hold only totals (materials, staff, other expenses, interest), not the mix inside them, so these figures cannot be worked out from our own data. They have to be read from the report.
