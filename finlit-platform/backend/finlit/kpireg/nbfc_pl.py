"""Task #923 step 1b (A13): an NBFC's or housing finance company's quarterly profit and loss read by rules (no model) from its own results
filing, in Schedule III Division III (Ind AS for NBFCs), every figure tied to the filing's own totals.

Division III fixes the rows: revenue from operations (interest income, dividend, rental, fees and commission, net gain on fair value
changes, net gain on derecognition, sale of services, others) and its total (I), other income (II), total income (I+II), expenses (finance
costs, fees and commission expense, net loss on fair value changes, impairment on financial instruments, cost of materials, employee benefits,
depreciation and amortisation, others) and their total (IV), profit before exceptional items and tax (III-IV), exceptional items, profit
before tax, tax expense (current, deferred, earlier years), profit for the period. The columns and the reading rules are the bank reader's
(kpireg/bank_pl.py: read_format): one figure per column, units read and converted to Rs crore, a column kept only when every printed tie
holds. Ties: total income = revenue from operations + other income; profit before exceptional items = total income - total expenses; profit
before tax = that - exceptional items; profit for the period = profit before tax - tax; tax = current + deferred (+ earlier years) when the
total is not printed as its own line. Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Pattern, Sequence, Tuple

from .bank_pl import _N, Format, read_format

READER = "nbfc-pl-1"


def _p(rx: str) -> Pattern[str]:
    return re.compile(_N + rx, re.I)


LINES: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("revenue_ops", _p(r"total\s+revenue\s+from\s+operations")),
    ("interest_income", _p(r"interest\s+income")),
    ("fee_income", _p(r"fees?\s+and\s+commission\s+income")),
    ("other_income", _p(r"other\s+income")),
    ("total_income", _p(r"total\s+income")),
    ("finance_cost", _p(r"finance\s+costs?")),
    ("impairment", _p(r"impairment\s+(?:on|of)\s+financial\s+instruments|impairment\s+allowance|net\s+loss\s+on\s+impairment")),
    ("employee_cost", _p(r"employee\s+benefits?\s+expenses?")),
    ("depreciation", _p(r"depreciation")),
    ("total_expenses", _p(r"total\s+expenses")),
    ("pbe", _p(r"profit\s*/?\s*\(?\s*(?:loss)?\s*\)?\s+before\s+exceptional\s+items")),
    ("exceptional", _p(r"exceptional\s+items")),
    ("pbt", _p(r"profit\s*/?\s*\(?\s*(?:loss)?\s*\)?\s+before\s+tax")),
    ("current_tax", _p(r"current\s+tax")),
    ("deferred_tax", _p(r"deferred\s+tax")),
    ("earlier_tax", _p(r"(?:tax|taxes)\s+(?:for|of|relating\s+to)\s+(?:earlier|prior)\s+(?:years?|periods?)")),
    ("tax", _p(r"(?:total\s+)?tax\s+expenses?\b")),
    ("pat", _p(r"(?:net\s+)?profit\s*/?\s*\(?\s*(?:loss)?\s*\)?\s+for\s+the\s+(?:period|quarter|year)(?!\s+from\s+discontinued)")),
)
TIES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("total_income = revenue_ops + other_income", "total_income", ("revenue_ops", "other_income")),
    ("pbe = total_income - total_expenses", "pbe", ("total_income", "-total_expenses")),
    ("pbt = pbe - exceptional", "pbt", ("pbe", "-exceptional")),
    ("tax = current + deferred + earlier", "tax", ("current_tax", "deferred_tax", "earlier_tax")),
    ("pat = pbt - tax", "pat", ("pbt", "-tax")),
)
NBFC = Format("NBFC", LINES, re.compile(_N + r"(?:revenue\s+from\s+operations|interest\s+income)", re.I), "pat",
              ("total_income", "total_expenses", "pbt", "pat"), ("exceptional", "earlier_tax"),
              (), TIES, sums=(("tax", ("current_tax", "deferred_tax", "earlier_tax")),))


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """An NBFC results filing's profit and loss (Division III): (rows, checks), rows as kpireg/bank_pl.read gives them. Pure: tested."""
    rows, checks = read_format(pages, filed, NBFC)
    return rows, checks


# FinEdge's Division III fields (the provider's NBFC rows)
FIELDS = {"revenue_ops": "revenueFromOperations", "interest_income": "interestEarned", "fee_income": "feesAndCommissionIncome",
          "other_income": "otherIncome", "total_income": "income", "finance_cost": "financeCosts", "impairment": "impairmentOnFinancialInstruments",
          "employee_cost": "employeeBenefitExpense", "depreciation": "depreciationAndAmortisation", "total_expenses": "expenses",
          "exceptional": "exceptionalItemsBeforeTax", "pbt": "profitBeforeTax", "current_tax": "currentTax", "deferred_tax": "deferredTax",
          "tax": "taxExpense", "pat": "profitLossForPeriod"}


def nbfc_tables(pages: Sequence[Any], known: Optional[Sequence[str]] = None, filed: Optional[date] = None) -> List[Dict[str, Any]]:
    """An NBFC's results filing in RESULTS-READER's table shape (resultsread/pl.py), FinEdge's Division III fields in rupees. Pure: tested."""
    from .bank_pl import tables
    return tables(pages, filed, NBFC, READER, FIELDS, "profitLossForPeriod", known)
