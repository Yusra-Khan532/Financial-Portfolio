# The results reader for banks and NBFCs (task #923 step 1b, A13)

These readers extend RESULTS-READER's reader (`backend/finlit/resultsread/pl.py`, #2156; doc `RESULTS-READER.md`) to lenders, whose
results tables have a different layout. Everything is read by rules (no model) from the page text FinLit already keeps (`document_pages`).
They fetch nothing. Every figure must tie to the filing's own totals.

## Formats

| Reader | Format | Module |
|---|---|---|
| `bank-pl-1` | SEBI's results format for banks | `backend/finlit/kpireg/bank_pl.py` |
| `nbfc-pl-1` | Schedule III Division III (Ind AS for NBFCs and housing finance companies) | `backend/finlit/kpireg/nbfc_pl.py` |

RESULTS-READER's generic Schedule III reader cannot take Division III as it stands. "(I) Total revenue from operations" matches its total
income label first, so the income tie fails. Hence a reader of its own.

## Rules (shared core: `bank_pl.read_format` with a `Format`)

- **Columns:** the table head must make SEBI's shape: the quarter, the previous quarter, the same quarter a year ago, the year to date of this
  year and last, and the last full year. The dates are read by `kpireg/bank_results.header_dates` and `columns`. A table that runs over takes
  its head from the page before.
- **Unit:** read from the head (crore, lakh, thousand or million). With no clear unit, nothing is read.
- **Rows:** each line is found by its label and must hold exactly one figure per column. Formula brackets ("(1+2)", "(III-IV)") and wording in
  brackets are taken out first. Row numbers ("10.", "(1)", "(a)", "(ii)", "IV.") are read as row numbers.
- **The ties**, per column:
  - **Bank:**
    - total income = interest earned + other income;
    - total expenditure = interest expended + operating expenses;
    - operating profit = total income − total expenditure;
    - PBT = operating profit − provisions − exceptional items;
    - net profit from ordinary activities = PBT − tax;
    - net profit = that − extraordinary items;
    - when printed, interest earned = (a)+(b)+(c)+(d) and operating expenses = (i)+(ii).
  - **NBFC:**
    - total income = revenue from operations + other income;
    - profit before exceptional items = total income − total expenses;
    - PBT = that − exceptional items;
    - tax = current + deferred + earlier years;
    - PAT = PBT − tax.
- **Tolerance:** half a unit of the last printed decimal for each figure in the sum, or 0.05% of the total, whichever is larger.
- **A failed tie** drops the whole column, and the tie that failed is counted under `dropped`. A tie with a line that is not printed is not
  run and not claimed.
- **Blank lines:** exceptional and extraordinary items, and earlier-year tax, count as 0 when printed "-" or left out.
- **Derived figures:** net interest income is interest earned − interest expended. It is marked derived, listed under `lines` and never put in
  the FinEdge row, so it is never shown as reported. A tax total summed from its printed parts goes in `taxExpense`, as RESULTS-READER does,
  with its parts named.
- **Rows named by position:** these readers never name a row by where it sits (the coordinator's "label inferred" rule), so
  `counts.labelInferred` is always 0.

## Output: RESULTS-READER's table shape

`bank_pl.bank_tables(pages, known=None, filed=None)` and `nbfc_pl.nbfc_tables(pages, known=None, filed=None)` follow RESULTS-READER's contract, `read(pages, known=None) -> [table]`. They give one table per basis:

- `reader`, `basis`, `unit`;
- `columns`, each with `periodEnd`, `kind` (Q or FY), `ties`, a `row` of FinEdge's own fields in rupees, and `lines` (lines with no FinEdge
  field, and derived figures);
- `dropped`, `counts {kept, dropped, labelInferred, labelInferredBy {layout, ties}}`, `notRead`, `page`, and `labelled` (the FinEdge fields of the labelled rows, in order).

| Format | FinEdge fields |
|---|---|
| Bank | `interestEarned`, `interestOrDiscountOnAdvancesOrBills`, `revenueOnInvestments`, `interestOnBalancesWithRBIAndOthers`, `otherInterest`, `otherIncome`, `income`, `interestExpended`, `employeesCost`, `otherOperatingExpenses`, `expenditureExcludingProvisions`, `provisionsForLoanLoss`, `exceptionalItems`, `profitLossBeforeTax`, `taxExpense`, `extraordinaryItems`, `profitLossForThePeriod` |
| NBFC | `revenueFromOperations`, `interestEarned`, `feesAndCommissionIncome`, `otherIncome`, `income`, `financeCosts`, `impairmentOnFinancialInstruments`, `employeeBenefitExpense`, `depreciationAndAmortisation`, `expenses`, `exceptionalItemsBeforeTax`, `profitBeforeTax`, `currentTax`, `deferredTax`, `taxExpense`, `profitLossForPeriod` |

A standalone table's `profitOrLossAttributableToOwners` is its profit for the period.

## Not yet

- Consolidated owners' share, minority interest and share of associates.
- EPS.
- Insurers (IRDAI general and life formats).
- The proof against the stored figures, through RESULTS-READER's read-only `results-reader-check`.
