# The results reader for banks, NBFCs and insurers (task #923 step 1b, A13)

These readers extend RESULTS-READER's reader (`backend/finlit/resultsread/pl.py`, #2156; doc `RESULTS-READER.md`) to lenders, whose
results tables have a different layout. Everything is read by rules (no model) from the page text FinLit already keeps (`document_pages`).
They fetch nothing. Every figure must tie to the filing's own totals.

## Formats

| Reader | Format | Module |
|---|---|---|
| `bank-pl-1` | SEBI's results format for banks | `backend/finlit/kpireg/bank_pl.py` |
| `nbfc-pl-1` | Schedule III Division III (Ind AS for NBFCs and housing finance companies) | `backend/finlit/kpireg/nbfc_pl.py` |
| `insurer-pl-1` | IRDAI's formats for a listed insurer's results: life (policyholders' and shareholders' accounts) and general or health (operating and non-operating results) | `backend/finlit/kpireg/insurer_pl.py` |

The store picks the reader by the company's NSE industry: Banks, Finance, Insurance; any other company is read by `pl.read`. A Finance or
Insurance company whose filing has no table in its format (a holding company, a broker, a claims administrator) is read by `pl.read` too.
Each of these industries' filings carries its own reader version (`resultsread/store.py`: `reader_for`), so a new version of one reader reads
only that industry's filings again.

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
  - **Insurer, life:**
    - gross premium = first year + renewal + single;
    - total income = net premium + income from investments + other income + transfer from shareholders;
    - operating expenses = employees + other;
    - expenses of management = net commission + operating expenses;
    - total expenses = expenses of management + provisions + GST on charges + provision for tax + benefits paid + change in actuarial liability;
    - surplus = total income − total expenses = transferred to shareholders + funds for future appropriation;
    - the shareholders' transfer from policyholders = the policyholders' transfer to shareholders, and the other way round;
    - shareholders' income = transfer from policyholders + investment income + other income;
    - PBT = shareholders' income − other expenses − transfer to policyholders − provisions;
    - PAT = PBT − tax − extraordinary items.
  - **Insurer, general:**
    - total income = premium earned + income from investments + other income + contribution from shareholders;
    - operating expenses = employees + other;
    - incurred claims = claims paid + change in outstanding claims;
    - total expense = commission + operating expenses + premium deficiency + incurred claims;
    - underwriting result = premium earned − total expense;
    - operating result = total income − total expense = transfer to profit and loss + transfer to reserves;
    - the shareholders' transfer from policyholders = that transfer;
    - shareholders' income = transfer + income from investments + other income;
    - total expenses = other expenses + provisions;
    - PBT = shareholders' income − total expenses − extraordinary items;
    - PAT = PBT − tax.
  - **The two accounts of an insurer** print the same words ("Other income", "Provisions for doubtful debts", "Total"). The reader marks each
    line of the shareholders' account, from its heading ("Shareholders' A/c", "Non-operating results") to the next table, over page breaks.
    It names a bare "Total" line of the policyholders' account by its place: before the benefits paid, total income; after them, total
    expenses. Range formulas such as "(2 to 5)" are taken out.
- **Tolerance:** half a unit of the last printed decimal for each figure in the sum, or 0.05% of the total, whichever is larger.
- **A failed tie** drops the whole column, and the tie that failed is counted under `dropped`. A tie with a line that is not printed is not
  run and not claimed.
- **Blank lines:** exceptional and extraordinary items, and earlier-year tax, count as 0 when printed "-" or left out. An insurer's
  provisions, GST on charges, transfers between the accounts, funds for future appropriation, premium deficiency and transfer to reserves
  count as 0 the same way.
- **Derived figures:** net interest income is interest earned − interest expended. It is marked derived, listed under `lines` and never put in
  the FinEdge row, so it is never shown as reported. A tax total summed from its printed parts goes in `taxExpense`, as RESULTS-READER does,
  with its parts named.
- **Rows named by position:** these readers never name a row by where it sits (the coordinator's "label inferred" rule), so
  `counts.labelInferred` is always 0.

## Output: RESULTS-READER's table shape

`bank_pl.bank_tables(pages, known=None, filed=None)`, `nbfc_pl.nbfc_tables(pages, known=None, filed=None)` and
`insurer_pl.insurer_tables(pages, known=None, filed=None)` follow RESULTS-READER's contract, `read(pages, known=None) -> [table]`. They give one table per basis:

- `reader`, `basis`, `unit`;
- `columns`, each with `periodEnd`, `kind` (Q or FY), `ties`, a `row` of FinEdge's own fields in rupees, and `lines` (lines with no FinEdge
  field, and derived figures);
- `dropped`, `counts {kept, dropped, labelInferred, labelInferredBy {layout, ties}}`, `notRead`, `page`, and `labelled` (the FinEdge fields of the labelled rows, in order).

| Format | FinEdge fields |
|---|---|
| Bank | `interestEarned`, `interestOrDiscountOnAdvancesOrBills`, `revenueOnInvestments`, `interestOnBalancesWithRBIAndOthers`, `otherInterest`, `otherIncome`, `income`, `interestExpended`, `employeesCost`, `otherOperatingExpenses`, `expenditureExcludingProvisions`, `provisionsForLoanLoss`, `exceptionalItems`, `profitLossBeforeTax`, `taxExpense`, `extraordinaryItems`, `profitLossForThePeriod` |
| NBFC | `revenueFromOperations`, `interestEarned`, `feesAndCommissionIncome`, `otherIncome`, `income`, `financeCosts`, `impairmentOnFinancialInstruments`, `employeeBenefitExpense`, `depreciationAndAmortisation`, `expenses`, `exceptionalItemsBeforeTax`, `profitBeforeTax`, `currentTax`, `deferredTax`, `taxExpense`, `profitLossForPeriod` |

| Insurer, life | `grossPremiumIncome`, `incomeFirstYearPremium`, `incomeRenewalPremium`, `incomeSinglePremium`, `netPremiumIncome`, `incomeFromInvestmentsNet`, `policyholdersAccountOtherIncome`, `transferOfFundsFromShareholdersAccount`, `income`, `commission`, `netCommission`, `operatingExpensesRelatedToInsuranceBusiness`, `employeesRemunerationAndWelfareExpenses`, `otherOperatingExpenses`, `expensesOfManagement`, `provisionsForDoubtfulDebtsIncludingBadDebtsWrittenOff`, `provisionsForDiminutionInValueOfInvestments`, `goodsAndServiceTaxChargeOnLinkedCharges`, `provisionForTax`, `benefitsPaidNet`, `changeInActuarialLiability`, `expenses`, `netSurplusDeficit`, `transferredToShareholdersAccount`, `fundsForFutureAppropriation`, `transferFromPolicyholdersAccount`, `shareholdersAccountIncome`, `investmentIncome`, `shareholdersAccountOtherIncome`, `expensesOtherThanThoseRelatedToInsuranceBusiness`, `transferOfFundsToPolicyholdersAccount`, `provisionsForDoubtfulDebtsIncludingWriteOff`, `shareholdersAccountProvisionsForDiminutionInValueOfInvestments`, `profitLossBeforeTax`, `provisionsForTaxes`, `profitLossAfterTaxBeforeExtraordinaryItems`, `extraordinaryItemsNetOfTaxExpenses`, `profitLossAfterTaxAndExtraordinaryItems` |
| Insurer, general | `premiumEarned`, `operatingProfitOrLoss`, `profitLossBeforeTax`, `profitLossAfterTaxAndExtraordinaryItems` |

The life fields are the ones a recorded life insurer's FinEdge quarterly row uses, and every total in that row ties as the life ties do. A
general insurer's other lines (premiums written, claims, commission, the underwriting result and the rest) are tied and kept under `lines`.
They go into the FinEdge row only once a recorded general insurer's row names their fields.

A standalone table's `profitOrLossAttributableToOwners` is its profit for the period (an insurer's: its profit after tax and extraordinary
items).

## Not yet

- Consolidated owners' share, minority interest and share of associates.
- EPS.
- A general insurer's FinEdge field names beyond the four above.
- The proof against the stored figures, through RESULTS-READER's read-only `results-reader-check`.
