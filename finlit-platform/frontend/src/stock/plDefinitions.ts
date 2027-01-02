// What each Profit & loss line means on FinLit, in one place. The same definitions apply on the stock page, the quarter results,
// the screener, the ratios and the exports (backend/finlit/normalize/statements.py states them in code).
import type { Glossary } from "../lib/api";
import { num } from "../lib/format";

const g = (key: string, label: string, what: string, read?: string, formula?: string): Glossary => ({ key, label, what, read, formula });

export const PL_INFO: Record<string, Glossary> = {
  revenue: g("pl_revenue", "Revenue", "Money earned from the company's main business (sales of products and services). A bank or lender shows interest earned plus fees.", "Other income is not included.", "Revenue from operations"),
  other_income: g("pl_other_income", "Other income", "Money earned outside the main business, such as interest on deposits or gains on investments.", "It is not part of operating profit. It is added back below, before profit before tax."),
  expenses: g("pl_expenses", "Total expenses", "Every cost the company reports for the period, including interest and depreciation, exactly as in its results. Interest and depreciation are also listed on their own lines below.", "Costs are shown as positive amounts.", "Operating costs + interest + depreciation"),
  operating_profit: g("pl_operating_profit", "Operating profit (EBITDA)", "What the core business earned before interest, depreciation and other income. Same definition on the stock page, quarter results, screener and ratios. For a bank it is income less operating costs, before provisions.", "A company can have a positive operating profit and still lose money after interest and depreciation: compare it with profit before tax.", "Revenue − (Total expenses − Interest − Depreciation)"),
  finance_costs: g("pl_finance_costs", "Interest", "Interest the company paid on its borrowings. Shown as a positive cost."),
  depreciation: g("pl_depreciation", "Depreciation", "The yearly cost of wear on machines, buildings and other assets, and amortisation of intangibles. Shown as a positive cost."),
  profit_before_tax: g("pl_pbt", "Profit before tax", "Profit after every cost and one-off item, before tax. A minus sign means a loss.", undefined, "Operating profit + Other income − Interest − Depreciation + Exceptional items"),
  tax: g("pl_tax", "Tax", "Income tax expense for the period. A minus sign means a tax credit (tax income), for example on past losses."),
  net_profit: g("pl_net_profit", "Net profit", "Profit that belongs to the company's own shareholders, after tax and after the share that belongs to minority holders. A minus sign means a loss.", "EPS is worked out on this same profit.", "Profit before tax − Tax (± share of associates, discontinued operations, minorities)"),
  eps: g("pl_eps", "EPS (₹)", "Net profit for each share. It has the same sign as net profit: a loss gives a negative EPS.", undefined, "Net profit ÷ number of shares"),
};

/** Label shown for a Profit & loss line (the key is stable, the label is the plain-language name). */
export const PL_LABEL: Record<string, string> = { expenses: "Total expenses", operating_profit: "Operating profit (EBITDA)" };

/** One table cell: crore amounts without decimals, EPS with two; both keep their true minus sign. Task #725 (change 5): a statement table keeps one
 *  unit, ₹ crore with Indian grouping (1,10,460), never "1.10 L" beside "83,918" in the same table. */
export const plCell = (key: string, v: number | null | undefined): string => (v == null ? "—" : key === "eps" ? num(v, 2) : num(v, 0));

/** What each balance sheet line means (25 Dec 2026: 05 shows the three statements one below the other, and every row name explains itself). */
export const BS_INFO: Record<string, Glossary> = {
  equity_capital: g("bs_equity_capital", "Equity capital", "The face value of all the shares the company has issued."),
  reserves: g("bs_reserves", "Reserves", "Profits the company has kept over the years, plus money raised above the face value of its shares."),
  total_equity: g("bs_total_equity", "Shareholders' money", "What belongs to the shareholders: equity capital plus reserves.", "It grows when profit is kept in the business and falls after losses, dividends or buybacks."),
  minority_interest: g("bs_minority", "Minority interest", "The part of the group's subsidiaries that belongs to other owners, not to this company's shareholders."),
  borrowings: g("bs_borrowings", "Borrowings", "Loans and bonds the company has to repay, long term and short term."),
  other_liabilities: g("bs_other_liabilities", "Other liabilities", "Everything else the company owes: suppliers, taxes, advances from customers and other dues. For an insurer this is mostly the money kept for policy holders."),
  total_liabilities: g("bs_total_liabilities", "Total owed to others", "Borrowings plus other liabilities.", "Shareholders' money, minority interest and this line add up to total assets."),
  fixed_assets: g("bs_fixed_assets", "Fixed assets", "Land, buildings, machines and other things used to run the business, after depreciation."),
  cwip: g("bs_cwip", "Work in progress on new assets", "Money spent on plants or projects that are not finished yet."),
  investments: g("bs_investments", "Investments", "Shares, bonds, mutual funds and stakes in other companies."),
  inventories: g("bs_inventories", "Inventories", "Raw material, goods being made and goods not sold yet."),
  receivables: g("bs_receivables", "Receivables", "Money customers have still to pay."),
  cash: g("bs_cash", "Cash", "Cash and bank balances."),
  other_assets: g("bs_other_assets", "Other assets", "Everything else the company owns, such as goodwill, licences, deposits, taxes paid in advance and, for a lender, the loans it has given.", undefined, "Total assets less the assets listed above"),
  total_assets: g("bs_total_assets", "Total assets", "Everything the company owns or is owed."),
};
/** What each cash flow line means. */
export const CF_INFO: Record<string, Glossary> = {
  operating: g("cf_operating", "Cash from operations", "Cash the main business brought in during the year.", "Healthy companies turn most of their profit into cash here. For a bank or lender it swings with deposits and loans, so it says little."),
  investing: g("cf_investing", "Cash from investing", "Cash spent on or received from plants, machines, investments and acquisitions.", "A minus sign means money was invested."),
  financing: g("cf_financing", "Cash from financing", "Cash from new loans and shares, less loans repaid, interest and dividends.", "A minus sign means more was paid back than raised."),
  net_cash_flow: g("cf_net", "Net cash flow", "The change in cash over the year: the three lines above added together."),
  capex: g("cf_capex", "Capital expenditure", "Cash spent on plants, machines and other long-term assets. It is part of cash from investing."),
  free_cash_flow: g("cf_fcf", "Free cash flow", "Cash left from operations after capital expenditure.", undefined, "Cash from operations − Capital expenditure"),
  dividends_paid: g("cf_dividends", "Dividends paid", "Cash paid to shareholders as dividends. It is part of cash from financing."),
};
PL_INFO.exceptional_items = g("pl_exceptional", "Exceptional items", "One-off gains or losses, such as the sale of a business or a write-off. A minus sign means a loss.", "They are not expected to repeat, so read profit with and without them.");

/** Lines that are costs. A cost that rises is neither good nor bad by itself (it usually rises with sales), so its change is never coloured green or red. */
export const COST_ROWS = new Set(["expenses", "finance_costs", "depreciation", "tax"]);
