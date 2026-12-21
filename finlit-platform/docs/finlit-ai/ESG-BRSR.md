# ESG figures from the BRSR (task #888)

A3-auto's coverage measure of 21 Dec 2026 found ESG missing from 192 of 205 deep reports. FinLit now reads the **Business Responsibility and
Sustainability Report (BRSR)** printed in each company's own annual report, by rules with no model. Every figure has its report, page and year.

## Where the figures come from

SEBI requires a BRSR in a fixed format from the 1,000 largest listed companies, and since FY23 most print it inside the annual report. FinLit
keeps annual reports for about the 500 largest companies (the doc-history job), so those are the companies it can read. Every other company is
named with its reason, never counted as 0.

## The reader (`backend/finlit/kpireg/brsr.py`, reader `brsr-1`)

| Measure | BRSR row | Unit kept |
|---|---|---|
| `energy_gj` | Total energy consumption (A+B+C+D+E+F) | GJ (from TJ, MJ, MWh, kWh, GWh, PJ) |
| `energy_re_gj` | Total energy consumed from renewable sources (A+B+C) | GJ |
| `energy_intensity` | Energy intensity per rupee of turnover | as printed (the company's own unit, kept in its quote) |
| `scope1_t`, `scope2_t` | Total Scope 1 / Scope 2 emissions | tCO2e (from thousand or million tonnes) |
| `water_withdrawal_kl`, `water_consumption_kl` | Total volume of water withdrawal / consumption | kL (from megalitres, litres, m³) |
| `employees`, `employees_women_pct` | Total employees (D + E): total, men, %, women, % | count, % |
| `waste_t` | Total (A+B+C+D+E+F+G+H) of the waste table | tonnes (from thousand or million tonnes, kg) |
| `ltifr_employees`, `ltifr_workers` | Lost Time Injury Frequency Rate, employees and workers rows | per one million person-hours |
| `fatalities_employees`, `fatalities_workers` | No. of fatalities, employees and workers rows (whole numbers only) | count |
| `msme_sourcing_pct`, `india_sourcing_pct` | Input material sourced directly from MSMEs / small producers; from within India | % of purchases |

The rules:
- **Columns:** the two year columns come from the table head ("FY 2025-26 (Current Financial Year)", "2025-26", "FY26"). The employees table
  is "as at the end of" one year.
- **Rows:** the label must start the line. The formula and notes in brackets, and the unit words, are taken out. Then the row must hold exactly
  two figures, one for each year.
- **Units:** the unit is read from the row, else from the 15 lines above it, and converted explicitly. A figure whose unit is not clear is
  dropped and counted. A unit word inside a longer one ("litres" in "kilo litres") never counts twice.
- **Checks:**
  - renewable energy never above the total;
  - the employees row kept only when men and women add up to the total;
  - every figure zero or more;
  - a repeat with a different figure drops both.

## Storage and the job

- **Storage:** the KPI registry's tables (migration 324): `kpi_rule_values` with reader `brsr-1` and kind 'Annual report', and
  `kpi_rule_reads`. No other reader reads an annual report into them. No new migration.
- **Job:** `brsr` (light, priority 66, every 60 minutes while an annual report waits). It reads 120 reports a run within 10 minutes, and only the
  pages that look like a BRSR leave the database. Measured 21 Dec 2026: 158.7 MB for 120 reports of 331 pages.

## Where it is shown

- **`GET /api/industry-facts/esg?level=&name=`** (public, cached 15 minutes) uses the newest year most of the industry's companies printed. For
  each measure it gives:
  - the companies that printed it;
  - their sum (energy, emissions, water, employees) or median (intensity, the women's share, the renewable share, which is worked out from two
    figures of the same report);
  - each company's figure, with its report, page and quote.

  Every other company is named with its reason: an older year read, a report kept but not readable by rules, or no report kept.
- **The fact file's `esg` block** (`scripts/deep_report_facts.py`). For an existing file, run `--refresh esg`.

## Limits, said plainly

- Only kept annual reports are read, about the 500 largest companies.
- A BRSR filed apart from the annual report is not kept by doc-history today.
- Rows outside the list above (water discharge, air emissions other than GHG, complaints, CSR) are not read yet.

Describes, never advises; the disclaimer travels with the route's answer.
