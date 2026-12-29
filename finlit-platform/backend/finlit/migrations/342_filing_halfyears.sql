-- Task #923: SME half-year results stored beside the quarters. A company on the SME platform files half-yearly (SEBI LODR Reg 33); the results
-- reader reads its H1 (six months to 30 September) and H2 (six months to 31 March) columns (resultsread/pl.py, half_columns), kept here as
-- statement 'pl_halfyear', never 'pl_quarterly', so the quarterly path (which reads 'pl_quarterly' only) never takes a half year for a quarter.
-- A half year ends on 30 September or 31 March. Forward only, and safe to run again.
ALTER TABLE filing_statement_rows DROP CONSTRAINT IF EXISTS filing_statement_rows_statement_check;
ALTER TABLE filing_statement_rows ADD CONSTRAINT filing_statement_rows_statement_check
    CHECK (statement IN ('pl_quarterly', 'pl_halfyear', 'bs', 'cf'));
ALTER TABLE filing_statement_rows DROP CONSTRAINT IF EXISTS filing_statement_rows_halfyear_end;
ALTER TABLE filing_statement_rows ADD CONSTRAINT filing_statement_rows_halfyear_end
    CHECK (statement <> 'pl_halfyear' OR (extract(month FROM period_end), extract(day FROM period_end)) IN ((9, 30), (3, 31)));
