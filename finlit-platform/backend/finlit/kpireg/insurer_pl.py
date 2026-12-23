"""Task #923 step 1b (A13): an insurer's quarterly results read by rules (no model) from its own results filing, in IRDAI's formats for a listed
insurer, every figure tied to the filing's own totals.

IRDAI's format for a life insurer's results has two accounts, one under the other:
- the policyholders' account (the revenue account): gross premium income (first year, renewal, single), net premium income, income from
  investments, other income, transfer of funds from the shareholders' account, their total; commission (net commission), operating expenses
  related to insurance business (employees' remuneration, other operating expenses), expenses of management, provisions for doubtful debts and
  for diminution in the value of investments, goods and services tax on charges, provision for tax, benefits paid, change in actuarial
  liability, their total; the surplus or deficit, and its appropriation (transferred to the shareholders' account, funds for future
  appropriation);
- the shareholders' account (the profit and loss): the transfer from the policyholders' account, total income under the shareholders' account
  (investment income, other income), expenses other than those related to insurance business, transfer of funds to the policyholders' account,
  provisions, profit before tax, provision for tax, profit after tax before and after extraordinary items.
A general (or health) insurer's format has the operating results (gross premiums written, net premium written, premium earned, income from
investments, other income, total income; commission, operating expenses, premium deficiency, incurred claims (claims paid, change in outstanding
claims), total expense; the underwriting result, the operating result and its appropriation) and then the non-operating results (income in
the shareholders' account: the transfer from the policyholders' fund, income from investments, other income; expenses other than those related
to insurance business, provisions, total expenses; profit before extraordinary items, extraordinary items, profit before tax, provision for tax,
profit after tax).

Both accounts print the same words ("Other income", "Provisions for doubtful debts", "Total"), so the reader first marks each line of the
shareholders' account (from its heading to the end of the table) and names a bare "Total" line of the policyholders' account by its place
(before the benefits paid: total income; after them: total expenses). The columns, the units and the keeping rules are the bank reader's
(kpireg/bank_pl.py: read_format): one figure per column, units read and converted to Rs crore, a column kept only when every printed tie holds;
the ties are the format's own sums, each listed in LIFE_TIES and GENERAL_TIES. Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Pattern, Sequence, Tuple

from .bank_pl import _N, Format, read_format, tables

READER = "insurer-pl-1"

_SH_MARK = "SH| "
_S = r"^SH\|" + _N[1:]          # a line of the shareholders' account: the mark, then the optional row number _N allows
_PROFIT = r"(?:net\s+)?profit\s*/?\s*\(?\s*(?:loss)?\s*\)?\s*"


def _p(rx: str) -> Pattern[str]:
    return re.compile(_N + rx, re.I)


def _s(rx: str) -> Pattern[str]:
    return re.compile(_S + rx, re.I)


# ------------------------------------------------------------------------------------------------------------------------------- life
LIFE_LINES: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("gross_premium", _p(r"gross\s+premium\s+income")),
    ("prem_fy", _p(r"first\s+year\s+premiums?")),
    ("prem_renewal", _p(r"renewal\s+premiums?")),
    ("prem_single", _p(r"single\s+premiums?")),
    ("net_premium", _p(r"net\s+premium\s+income")),
    ("inv_income", _p(r"income\s+from\s+investments")),
    ("other_income", _p(r"other\s+income")),
    ("from_sh", _p(r"(?:transfer\s+of\s+funds\s+from|contribution\s+from)\s+(?:the\s+)?shareholders")),
    ("total_income", _p(r"total\s+income\b")),
    ("net_commission", _p(r"net\s+commission")),
    ("commission", _p(r"commissions?\b")),
    ("opex", _p(r"operating\s+expenses\s+related\s+to\s+insurance\s+business")),
    ("employee_cost", _p(r"employees?'?\s*'?s?\s+remuneration")),
    ("other_opex", _p(r"other\s+operating\s+expenses")),
    ("eom", _p(r"expenses\s+of\s+management\b(?!\s+ratio)")),
    ("prov_dd", _p(r"provisions?\s+for\s+doubtful\s+debts")),
    ("prov_dim", _p(r"provisions?\s+for\s+diminution")),
    ("gst", _p(r"goods\s+and\s+services?\s+tax|service\s+tax\s+on")),
    ("ph_tax", _p(r"provisions?\s+for\s+tax")),
    ("benefits", _p(r"benefits\s+paid")),
    ("change_liab", _p(r"change\s+in\s+(?:the\s+)?(?:actuarial|valuation\s+of)\s+liabilit")),
    ("total_expenses", _p(r"total\s+expenses?\b")),
    ("surplus", _p(r"surplus\s*/\s*\(?\s*deficit\b")),
    ("to_sh", _p(r"transferred\s+to\s+(?:the\s+)?shareholders")),
    ("ffa", _p(r"funds?\s+for\s+future\s+appropriations?")),
    ("sh_from_ph", _s(r"transfer\s+from\s+(?:the\s+)?policyholders")),
    ("sh_income", _s(r"total\s+income\s+under\s+(?:the\s+)?shareholders")),
    ("sh_inv", _s(r"investment\s+income|income\s+from\s+investments")),
    ("sh_other", _s(r"other\s+income")),
    ("sh_exp", _s(r"expenses\s+other\s+than\s+those")),
    ("sh_to_ph", _s(r"(?:transfer\s+of\s+funds\s+to|contribution\s+to)\s+(?:the\s+)?policyholders")),
    ("sh_dd", _s(r"provisions?\s+for\s+doubtful\s+debts")),
    ("sh_dim", _s(r"provisions?\s+for\s+diminution")),
    ("pbt", _s(_PROFIT + r"before\s+tax")),
    ("tax", _s(r"provisions?\s+for\s+tax")),
    ("pat_before", _s(_PROFIT + r"after\s+tax\s+and\s+before\s+extraordinary")),
    ("extraordinary", _s(r"extraordinary\s+items")),
    ("pat", _s(_PROFIT + r"after\s+tax\b")),
)
LIFE_TIES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("gross_premium = first year + renewal + single", "gross_premium", ("prem_fy", "prem_renewal", "prem_single")),
    ("total_income = net_premium + investments + other + from shareholders", "total_income", ("net_premium", "inv_income", "other_income", "from_sh")),
    ("opex = employees + other", "opex", ("employee_cost", "other_opex")),
    ("eom = net_commission + opex", "eom", ("net_commission", "opex")),
    ("total_expenses = eom + provisions + gst + tax + benefits + change in liability", "total_expenses",
     ("eom", "prov_dd", "prov_dim", "gst", "ph_tax", "benefits", "change_liab")),
    ("surplus = total_income - total_expenses", "surplus", ("total_income", "-total_expenses")),
    ("surplus = to shareholders + funds for future appropriation", "surplus", ("to_sh", "ffa")),
    ("sh_from_ph = to_sh", "sh_from_ph", ("to_sh",)),
    ("sh_to_ph = from_sh", "sh_to_ph", ("from_sh",)),
    ("sh_income = from policyholders + investment income + other", "sh_income", ("sh_from_ph", "sh_inv", "sh_other")),
    ("pbt = sh_income - expenses - to policyholders - provisions", "pbt", ("sh_income", "-sh_exp", "-sh_to_ph", "-sh_dd", "-sh_dim")),
    ("pat_before = pbt - tax", "pat_before", ("pbt", "-tax")),
    ("pat = pat_before - extraordinary", "pat", ("pat_before", "-extraordinary")),
    ("pat = pbt - tax - extraordinary", "pat", ("pbt", "-tax", "-extraordinary")),
)
LIFE_BLANK_ZERO = ("from_sh", "prov_dd", "prov_dim", "gst", "ph_tax", "ffa", "sh_to_ph", "sh_dd", "sh_dim", "extraordinary")
LIFE = Format("life insurer", LIFE_LINES, re.compile(_N + r"gross\s+premium\s+income", re.I), "pat",
              ("gross_premium", "net_premium", "total_income", "pbt", "pat"), LIFE_BLANK_ZERO, (), LIFE_TIES,
              sums=(("net_commission", ("commission",)),))

# FinEdge's life insurer fields (as a recorded life insurer's quarterly row names them: site-api/backend/tests/fixtures/premium_replay/HDFCLIFE,
# every total there tying as LIFE_TIES does)
LIFE_FIELDS = {"gross_premium": "grossPremiumIncome", "prem_fy": "incomeFirstYearPremium", "prem_renewal": "incomeRenewalPremium",
               "prem_single": "incomeSinglePremium", "net_premium": "netPremiumIncome", "inv_income": "incomeFromInvestmentsNet",
               "other_income": "policyholdersAccountOtherIncome", "from_sh": "transferOfFundsFromShareholdersAccount", "total_income": "income",
               "commission": "commission", "net_commission": "netCommission", "opex": "operatingExpensesRelatedToInsuranceBusiness",
               "employee_cost": "employeesRemunerationAndWelfareExpenses", "other_opex": "otherOperatingExpenses", "eom": "expensesOfManagement",
               "prov_dd": "provisionsForDoubtfulDebtsIncludingBadDebtsWrittenOff", "prov_dim": "provisionsForDiminutionInValueOfInvestments",
               "gst": "goodsAndServiceTaxChargeOnLinkedCharges", "ph_tax": "provisionForTax", "benefits": "benefitsPaidNet",
               "change_liab": "changeInActuarialLiability", "total_expenses": "expenses", "surplus": "netSurplusDeficit",
               "to_sh": "transferredToShareholdersAccount", "ffa": "fundsForFutureAppropriation", "sh_from_ph": "transferFromPolicyholdersAccount",
               "sh_income": "shareholdersAccountIncome", "sh_inv": "investmentIncome", "sh_other": "shareholdersAccountOtherIncome",
               "sh_exp": "expensesOtherThanThoseRelatedToInsuranceBusiness", "sh_to_ph": "transferOfFundsToPolicyholdersAccount",
               "sh_dd": "provisionsForDoubtfulDebtsIncludingWriteOff", "sh_dim": "shareholdersAccountProvisionsForDiminutionInValueOfInvestments",
               "pbt": "profitLossBeforeTax", "tax": "provisionsForTaxes", "pat_before": "profitLossAfterTaxBeforeExtraordinaryItems",
               "extraordinary": "extraordinaryItemsNetOfTaxExpenses", "pat": "profitLossAfterTaxAndExtraordinaryItems"}

# ---------------------------------------------------------------------------------------------------------------------------- general
GENERAL_LINES: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("gross_written", _p(r"gross\s+(?:direct\s+)?premiums?\s+written")),
    ("net_written", _p(r"net\s+premiums?\s+written")),
    ("premium_earned", _p(r"premiums?\s+earned")),
    ("inv_income", _p(r"income\s+from\s+investments")),
    ("other_income", _p(r"other\s+income")),
    ("contribution", _p(r"contribution\s+from\s+(?:the\s+)?shareholders")),
    ("total_income", _p(r"total\s+income\b")),
    ("net_commission", _p(r"net\s+commission|commissions?\s*(?:&|and)\s*brokerage|commissions?\b")),
    ("opex", _p(r"operating\s+expenses\s+related\s+to\s+insurance\s+business")),
    ("employee_cost", _p(r"employees?'?\s*'?s?\s+remuneration")),
    ("other_opex", _p(r"other\s+operating\s+expenses")),
    ("premium_deficiency", _p(r"premium\s+deficiency")),
    ("incurred", _p(r"incurred\s+claims|claims\s+incurred")),
    ("claims_paid", _p(r"claims\s+paid")),
    ("change_os", _p(r"change\s+in\s+outstanding\s+claims")),
    ("total_expenses", _p(r"total\s+expenses?\b")),
    ("underwriting", _p(r"underwriting\s+profit|underwriting\s+result")),
    ("prov_dd", _p(r"provisions?\s+for\s+doubtful\s+debts")),
    ("prov_dim", _p(r"provisions?\s+for\s+diminution")),
    ("operating_profit", _p(r"operating\s+profit|operating\s+result")),
    ("to_pl", _p(r"transfer(?:red)?\s+to\s+(?:the\s+)?(?:profit\s+and\s+loss|shareholders)")),
    ("to_reserves", _p(r"transfer(?:red)?\s+to\s+reserves")),
    ("sh_income", _s(r"income\s+in\s+(?:the\s+)?shareholders|total\s+income\b")),
    ("sh_from_ph", _s(r"transfer\s+from\s+(?:the\s+)?policyholders")),
    ("sh_inv", _s(r"income\s+from\s+investments|investment\s+income")),
    ("sh_other", _s(r"other\s+income")),
    ("sh_exp", _s(r"expenses\s+other\s+than\s+those")),
    ("sh_dd", _s(r"provisions?\s+for\s+doubtful\s+debts")),
    ("sh_dim", _s(r"provisions?\s+for\s+diminution")),
    ("sh_total_exp", _s(r"total\s+expenses?\b|total\s+expense\s*\(\s*s\s*\)")),
    ("pbe", _s(_PROFIT + r"before\s+extraordinary")),
    ("extraordinary", _s(r"extraordinary\s+items")),
    ("pbt", _s(_PROFIT + r"before\s+tax")),
    ("tax", _s(r"provisions?\s+for\s+tax")),
    ("pat", _s(_PROFIT + r"after\s+tax\b")),
)
GENERAL_TIES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("total_income = premium_earned + investments + other + contribution", "total_income",
     ("premium_earned", "inv_income", "other_income", "contribution")),
    ("opex = employees + other", "opex", ("employee_cost", "other_opex")),
    ("incurred = claims paid + change in outstanding", "incurred", ("claims_paid", "change_os")),
    ("total_expenses = commission + opex + premium deficiency + incurred", "total_expenses",
     ("net_commission", "opex", "premium_deficiency", "incurred")),
    ("underwriting = premium_earned - total_expenses", "underwriting", ("premium_earned", "-total_expenses")),
    ("operating_profit = total_income - total_expenses", "operating_profit", ("total_income", "-total_expenses")),
    ("operating_profit = to profit and loss + to reserves", "operating_profit", ("to_pl", "to_reserves")),
    ("sh_from_ph = to_pl", "sh_from_ph", ("to_pl",)),
    ("sh_income = from policyholders + investments + other", "sh_income", ("sh_from_ph", "sh_inv", "sh_other")),
    ("sh_total_exp = expenses + provisions", "sh_total_exp", ("sh_exp", "sh_dd", "sh_dim")),
    ("pbe = sh_income - sh_total_exp", "pbe", ("sh_income", "-sh_total_exp")),
    ("pbt = pbe - extraordinary", "pbt", ("pbe", "-extraordinary")),
    ("pbt = sh_income - sh_total_exp - extraordinary", "pbt", ("sh_income", "-sh_total_exp", "-extraordinary")),
    ("pat = pbt - tax", "pat", ("pbt", "-tax")),
)
GENERAL_BLANK_ZERO = ("contribution", "premium_deficiency", "prov_dd", "prov_dim", "to_reserves", "sh_dd", "sh_dim", "extraordinary")
GENERAL = Format("general insurer", GENERAL_LINES, re.compile(_N + r"gross\s+(?:direct\s+)?premiums?\s+written", re.I), "pat",
                 ("premium_earned", "total_income", "operating_profit", "pbt", "pat"), GENERAL_BLANK_ZERO, (), GENERAL_TIES,
                 sums=(("sh_total_exp", ("sh_exp", "sh_dd", "sh_dim")),))

# FinEdge's general insurer fields: only those a FinLit source already names for a general insurer (premiumEarned: site-api premium_data and
# its tests; operatingProfitOrLoss: normalize/statements.py) and the lines both formats share under one name (profit before and after tax).
# Every other line is tied and kept under the column's "lines", never put in the FinEdge row, until a recorded general insurer row names it.
GENERAL_FIELDS = {"premium_earned": "premiumEarned", "operating_profit": "operatingProfitOrLoss", "pbt": "profitLossBeforeTax",
                  "pat": "profitLossAfterTaxAndExtraordinaryItems"}

_SH_HEAD = re.compile(r"^\s*(?:[a-z]\s*[.)]\s*)?(?:shareholders?'?\s*'?s?\s+(?:a/?c|account)|non[\s-]*operating\s+results?)\b", re.I)
_BARE_TOTAL = re.compile(r"^(\s*(?:\(?\d{1,2}\s*[.)]?\s*)?)total\b(?!\s+(?:income|expenses?|surplus|comprehensive))", re.I)
_RANGE = re.compile(r"\(\s*\d{1,2}\s*to\s*\d{1,2}\s*\)", re.I)      # "(2 to 5)": a formula, not figures
_BENEFITS = re.compile(_N + r"benefits\s+paid", re.I)


def mark(pages: Sequence[Any], fmt: Format) -> List[str]:
    """The pages with each shareholders' account line marked "SH| " (from its heading to the next table's first line, over page breaks), a
    bare "Total" line of the policyholders' account named "Total income" before the benefits paid and "Total expenses" after them, and range
    formulas ("(2 to 5)") taken out. Pure: tested."""
    out: List[str] = []
    sh, benefits = False, False
    for page in pages:
        lines = []
        for ln in str(page or "").splitlines():
            ln = _RANGE.sub(" ", ln)
            if fmt.first.search(ln):
                sh, benefits = False, False
            elif _SH_HEAD.search(ln):
                sh = True
            if not sh:
                if _BENEFITS.search(ln):
                    benefits = True
                ln = _BARE_TOTAL.sub(lambda m: m.group(1) + ("Total expenses" if benefits else "Total income"), ln, count=1)
            lines.append(_SH_MARK + ln if sh and ln.strip() else ln)
        out.append("\n".join(lines))
    return out


def _clean(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    for r in rows:
        r["quote"] = r["quote"].replace(_SH_MARK, "")
    return rows


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """An insurer results filing: (rows, checks), rows as kpireg/bank_pl.read gives them, read in IRDAI's life format and, when that finds no
    table, its general insurer format. Pure: tested."""
    for fmt in (LIFE, GENERAL):
        rows, checks = read_format(mark(pages, fmt), filed, fmt)
        if rows or checks:
            return _clean(rows), checks
    return [], {}


def insurer_tables(pages: Sequence[Any], known: Optional[Sequence[str]] = None, filed: Optional[date] = None) -> List[Dict[str, Any]]:
    """An insurer's results filing in RESULTS-READER's table shape (resultsread/pl.py), FinEdge's insurer fields in rupees: the life format
    first, then the general one. Pure: tested."""
    for fmt, fields in ((LIFE, LIFE_FIELDS), (GENERAL, GENERAL_FIELDS)):
        tabs = tables(mark(pages, fmt), filed, fmt, READER, fields, "profitLossAfterTaxAndExtraordinaryItems", known)
        if tabs:
            for t in tabs:
                for c in t["columns"]:
                    for v in c["lines"].values():
                        if isinstance(v.get("from"), str):
                            v["from"] = v["from"].replace(_SH_MARK, "")
            return tabs
    return []
