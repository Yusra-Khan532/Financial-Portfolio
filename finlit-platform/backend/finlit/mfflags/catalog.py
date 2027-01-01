"""Task #655: every flag case of the "Mutual Fund Red-Flag Rulebook" (Nishant, 12 Dec 2026), in the document's order.

Each rule says what it applies to, how often its data changes, whether FinLit can work it out today and, when it cannot, which data field is missing
(the task: "If a data field needed for a flag is not available on our platform, list it instead of skipping the flag silently"). The numbers (the
Amber / Red / Watch triggers) are NOT here: they live in the mf_flag_thresholds table (defaults.py holds the starting values), so the team can tune them
without a code change. The engine (engine.py) holds the formulas.

state:
  "live"       worked out every night from data FinLit already stores
  "recording"  needs a history FinLit did not keep; the job records it from the release day, and the rule answers "Not enough history" until the
               window is covered (a change recorded inside the window is already certain, so it can show before the whole window is covered)
  "data"       needs a data field FinLit does not have; `missing` names it. Listed at /api/admin/mf-red-flags and in the done note, never faked
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

SECTIONS: Tuple[Tuple[str, str], ...] = (
    ("G", "Common rules"),
    ("A", "AUM and flows"),
    ("P", "Benchmark and peer performance"),
    ("R", "Risk and risk-adjusted"),
    ("I", "Index fund and ETF"),
    ("C", "Cost"),
    ("E", "Equity portfolio construction"),
    ("D", "Debt fund"),
    ("H", "Hybrid, FoF and other category"),
    ("M", "Fund manager and AMC"),
)

# the data feeds the rulebook's last table names, as FinLit's own words for what is missing
TRI = "Benchmark total return index (TRI) levels: FinLit keeps only price indices, for 5 years, and not as a stored series"
RISK_FREE = "91-day T-bill cut-off yield series (RBI): not stored; a fixed configured rate is used where the rulebook allows"
FOLIOS = "Folio count per scheme: AMFI gives folios per category only; AMC factsheet folio counts are not read"
INVESTORS = "Largest single investor and top-10 investor share of a scheme: not disclosed in the data FinLit reads"
INFLOW_CAPS = "Announcements that an AMC caps or stops lumpsum / SIP inflows into a scheme: not read"
RATINGS = "Credit rating of each debt holding: the portfolio files are read without the rating column"
MATURITY = "Maturity, Macaulay / modified duration and YTM of each debt holding and of the portfolio: not read"
ISSUER_GROUP = "Issuer and business-group map of debt holdings: not stored"
INSTRUMENT_TYPE = "Instrument type of debt holdings (AT1 / perpetual, CE / SO structured obligations, unlisted, unrated): not read"
SIDE_POCKET = "Segregated portfolio (side pocket) events per scheme: not stored"
TURNOVER = "Portfolio turnover ratio per scheme (factsheets): not read"
BER = "Base Expense Ratio (BER) separately from total TER, under the 2026 rules: not stored (only total TER is)"
FEE_TERMS = "Performance-linked expense terms of a scheme: not read"
INDEX_WEIGHTS = "Constituent weights of each scheme's benchmark index: not stored"
STOCK_VOLUME = "3-month average daily traded volume per stock for the days-to-sell test, or AMFI's liquidity stress-test results: not stored"
BENCH_PE = "The benchmark index P/E for each scheme's benchmark: not stored per benchmark"
ASM_GSM = "NSE/BSE ASM and GSM lists and auditor resignations per company: not stored (promoter pledge is, but the rule needs all three)"
DERIVATIVES = "Gross non-hedge derivative positions and unlisted equity, as separate lines of the portfolio files: not read"
SPONSOR = "Which listed companies belong to each AMC's sponsor group: not stored"
HEDGED = "Hedged versus unhedged equity in the portfolio files (derivative offsets): not read"
OVERSEAS_HALT = "Announcements that an AMC stopped fresh inflows because the overseas limit is reached: not read"
EXCHANGE_PRICE = "Exchange price of closed-ended and interval schemes: not read"
INAV = "ETF iNAV (indicative NAV) through the day: not read; only the end-of-day NAV against the close is"
BID_ASK = "ETF bid-ask spread / order book: not read"
INDEX_SERIES = "Daily level of each index fund's / ETF's own index (total return): not stored"
TENURE = "Fund manager start date on each scheme and each manager's earlier record: names only are read, the 'since' date is not kept"
AMC_EVENTS = "AMC sale, merger and scheme merger announcements: not read"
SEBI_ORDERS = "SEBI orders, penalties and settlements naming an AMC, its trustees or a scheme: not read"
SECTOR_THEME = "Which sectors make up each sectoral / thematic fund's theme: not stored (only for the 80% test of sectoral funds)"


@dataclass(frozen=True)
class Rule:
    id: str
    section: str
    title: str
    applies: str                     # the rulebook's "Applies to", in FinLit's words
    cadence: str                     # "daily" (NAV, TER) or "monthly" (portfolio, AUM, folios)
    state: str = "live"              # live | recording | data
    missing: Tuple[str, ...] = ()    # for "data": the fields FinLit lacks; for a partly-covered "live" rule, what it leaves out
    critical: bool = False           # a Critical flag when Red (always shown first)
    dedup: Optional[str] = None      # rules in one group count once, at the worst level
    persistent: bool = False         # a return or risk flag: Red only when it held at 2 of the last 3 month-end checks
    nav: bool = False                # needs NAV history (a fund younger than 1 year gets "Not enough history")


def _r(*a, **k) -> Rule:
    return Rule(*a, **k)


RULES: Tuple[Rule, ...] = (
    _r("G1", "G", "New fund", "All", "daily"),
    # ---------------------------------------------------------------------------------------------- A: AUM and flows
    _r("A1", "A", "Sub-scale fund", "All", "monthly"),
    _r("A2", "A", "Oversized for its segment", "Small cap, mid cap, micro-cap themes", "monthly"),
    _r("A3", "A", "Net outflow, 3 months", "All", "monthly", dedup="outflow"),
    _r("A4", "A", "Net outflow, 6 months", "All", "monthly", dedup="outflow"),
    _r("A5", "A", "Net outflow, 1 year", "All", "monthly", dedup="outflow"),
    _r("A6", "A", "Headline AUM fall", "All", "monthly"),
    _r("A7", "A", "Flows lag the category", "Active funds", "monthly"),
    _r("A8", "A", "Folio exodus", "All", "monthly", "data", (FOLIOS,)),
    _r("A9", "A", "Hot money surge", "Active equity", "monthly"),
    _r("A10", "A", "Investor concentration", "Where disclosed", "monthly", "data", (INVESTORS,)),
    _r("A11", "A", "Capacity signal", "All", "monthly", "data", (INFLOW_CAPS,)),
    # ---------------------------------------------------------------------------------------------- P: performance
    # the point-to-point excess return table: active equity and hybrid against the benchmark TRI, debt against the category median
    _r("PX3M", "P", "Excess return, 3 months", "Active equity, hybrid (vs TRI); debt (vs category median)", "daily", missing=(TRI,), persistent=True, nav=True),
    _r("PX6M", "P", "Excess return, 6 months", "Active equity, hybrid (vs TRI); debt (vs category median)", "daily", missing=(TRI,), persistent=True, nav=True),
    _r("PX1Y", "P", "Excess return, 1 year", "Active equity, hybrid (vs TRI); debt (vs category median)", "daily", missing=(TRI,), persistent=True, nav=True),
    _r("PX3Y", "P", "Excess return, 3 years (CAGR)", "Active equity, hybrid (vs TRI); debt (vs category median)", "daily", missing=(TRI,), persistent=True, nav=True),
    _r("PX5Y", "P", "Excess return, 5 years (CAGR)", "Active equity, hybrid (vs TRI); debt (vs category median)", "daily", missing=(TRI,), persistent=True, nav=True),
    _r("PXY", "P", "Yield gap to the category", "Liquid, overnight, money market", "daily", persistent=True, nav=True),
    _r("P1", "P", "Low category rank", "Active funds", "daily", dedup="rank", persistent=True, nav=True),
    _r("P2", "P", "Rolling 3-year hit-rate", "Active funds", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("P3", "P", "Rolling 1-year hit-rate", "Active funds", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("P4", "P", "Quarterly losing streak", "Active funds", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("P5", "P", "Calendar-year misses", "Active funds", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("P6", "P", "Double underperformance", "Active funds", "daily", "data", (TRI,), dedup="rank", persistent=True, nav=True),
    _r("P7", "P", "Sharp rank slide", "Active funds", "daily", persistent=True, nav=True),
    _r("P8", "P", "Slow recovery", "Active funds", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("P9", "P", "Alpha decay", "Active funds", "daily", "data", (TRI, RISK_FREE), persistent=True, nav=True),
    _r("P10", "P", "Benchmark switch", "All", "daily", "recording"),
    # ---------------------------------------------------------------------------------------------- R: risk
    _r("R1", "R", "High volatility", "All", "daily", persistent=True, nav=True),
    _r("R2", "R", "Volatility jump", "All", "daily", persistent=True, nav=True),
    _r("R3", "R", "Beta out of band", "Diversified equity", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("R4", "R", "Poor Sharpe", "Active funds; not liquid, overnight or money market funds", "daily", dedup="riskadj", persistent=True, nav=True, missing=(RISK_FREE,)),
    _r("R5", "R", "Poor Sortino", "Active equity, hybrid", "daily", dedup="riskadj", persistent=True, nav=True, missing=(RISK_FREE,)),
    _r("R6", "R", "Weak information ratio", "Active equity", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("R7", "R", "Deep drawdown", "All", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("R8", "R", "Bad downside capture", "Equity, hybrid", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("R9", "R", "Lopsided capture", "Equity, hybrid", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("R10", "R", "Closet indexing", "Active equity", "daily", "data", (TRI,), dedup="closet", persistent=True, nav=True),
    _r("R11", "R", "Unrewarded active risk", "Active equity", "daily", "data", (TRI,), persistent=True, nav=True),
    _r("R12", "R", "Negative months", "Equity", "daily", "data", (TRI,), persistent=True, nav=True),
    # ---------------------------------------------------------------------------------------------- I: index funds and ETFs
    _r("I1", "I", "High tracking error", "Index funds, ETFs", "daily", "data", (INDEX_SERIES,), nav=True),
    _r("I2", "I", "Tracking difference above cost", "Index funds, ETFs", "daily", "data", (INDEX_SERIES,), nav=True),
    _r("I3", "I", "Worst tracker on its index", "Index funds, ETFs", "daily", "data", (INDEX_SERIES,), nav=True),
    _r("I4", "I", "Costly tracker", "Index funds, ETFs (peers on the same index)", "daily"),
    _r("I5", "I", "Cash drag", "Equity index funds, equity ETFs", "monthly"),
    _r("I6", "I", "ETF price gap", "ETFs", "daily", "data", (INAV,)),
    _r("I7", "I", "ETF premium spike", "ETFs", "daily", "data", (INAV,)),
    _r("I8", "I", "Thin ETF trading", "ETFs", "daily", missing=("BSE traded value: only NSE's is read, so the figure is NSE's alone",)),
    _r("I9", "I", "Wide ETF spread", "ETFs", "daily", "data", (BID_ASK,)),
    # ---------------------------------------------------------------------------------------------- C: cost
    _r("C1", "C", "Expensive against peers", "Active funds", "daily"),
    _r("C2", "C", "Near the SEBI cap", "All", "daily", "data", (BER,)),
    _r("C3", "C", "Expense ratio rise", "All", "daily", "recording"),
    _r("C4", "C", "Scale not passed on", "Active funds", "daily", "recording"),
    _r("C5", "C", "High distributor commission", "All", "daily"),
    _r("C6", "C", "Heavy exit load", "Open-ended, not ELSS", "daily"),
    _r("C7", "C", "Churning", "Active equity, not arbitrage", "monthly", "data", (TURNOVER,)),
    _r("C8", "C", "Fees eat the alpha", "Active funds", "daily", "data", (TRI,), nav=True),
    _r("C9", "C", "Variable fee structure", "All", "daily", "data", (FEE_TERMS,)),
    # ---------------------------------------------------------------------------------------------- E: equity portfolio
    _r("E1", "E", "Mandate breach", "Active equity (by SEBI category)", "monthly", critical=True, missing=(SECTOR_THEME,)),
    _r("E2", "E", "Style drift", "Active equity", "monthly", "recording"),
    _r("E3", "E", "Top-10 concentration", "Active equity", "monthly"),
    _r("E4", "E", "Single-stock weight", "Active equity", "monthly", critical=True),
    _r("E5", "E", "Sector bet", "Active equity", "monthly", "data", (INDEX_WEIGHTS,)),
    _r("E6", "E", "Too few or too many stocks", "Diversified active equity", "monthly"),
    _r("E7", "E", "Idle cash", "Active equity", "monthly"),
    _r("E8", "E", "Sibling overlap", "Active equity of the same AMC", "monthly", critical=True),
    _r("E9", "E", "Low active share", "Active equity", "monthly", "data", (INDEX_WEIGHTS,), dedup="closet"),
    _r("E10", "E", "Illiquid book", "Small cap, mid cap", "monthly", "data", (STOCK_VOLUME,)),
    _r("E11", "E", "Rich valuation", "Active equity", "monthly", "data", (BENCH_PE,)),
    _r("E12", "E", "Loss-making tail", "Active equity", "monthly"),
    _r("E13", "E", "Weak-stock exposure", "Active equity", "monthly", "data", (ASM_GSM,)),
    _r("E14", "E", "Low stock health", "Active equity", "monthly"),
    _r("E15", "E", "Monthly churn", "Active equity", "monthly"),
    _r("E16", "E", "Unlisted or derivative bets", "Active equity", "monthly", "data", (DERIVATIVES,)),
    _r("E17", "E", "Sponsor-group holdings", "Active equity", "monthly", "data", (SPONSOR,)),
    # ---------------------------------------------------------------------------------------------- D: debt
    _r("D1", "D", "Low credit quality", "Debt, not credit risk", "monthly", "data", (RATINGS,), critical=True, dedup="credit"),
    _r("D2", "D", "Mandate credit floor", "Corporate bond, banking & PSU", "monthly", "data", (RATINGS,), critical=True),
    _r("D3", "D", "Duration out of band", "Debt (by SEBI category)", "monthly", "data", (MATURITY,), critical=True),
    _r("D4", "D", "Duration swing", "Debt, not dynamic bond or gilt", "monthly", "data", (MATURITY,)),
    _r("D5", "D", "Yield outlier", "Debt", "monthly", "data", (MATURITY,)),
    _r("D6", "D", "Rating downgrade", "Debt", "monthly", "data", (RATINGS,), dedup="credit"),
    _r("D7", "D", "Issuer concentration", "Debt", "monthly", "data", (ISSUER_GROUP, RATINGS), critical=True),
    _r("D8", "D", "Group concentration", "Debt", "monthly", "data", (ISSUER_GROUP,)),
    _r("D9", "D", "Perpetual / AT1 bonds", "Debt", "monthly", "data", (INSTRUMENT_TYPE,), critical=True),
    _r("D10", "D", "Liquidity buffer", "Debt", "monthly", "data", (INSTRUMENT_TYPE,), critical=True),
    _r("D11", "D", "Opaque paper", "Debt", "monthly", "data", (INSTRUMENT_TYPE, RATINGS)),
    _r("D12", "D", "NAV shock", "Debt, not gilt, long or dynamic duration", "daily", nav=True),
    _r("D13", "D", "Side pocket", "Debt", "monthly", "data", (SIDE_POCKET,), critical=True),
    _r("D14", "D", "Thin rate cushion", "Debt", "monthly", "data", (MATURITY,)),
    # ---------------------------------------------------------------------------------------------- H: hybrid, FoF, other
    _r("H1", "H", "Asset band breach", "Hybrid (by SEBI category)", "monthly", critical=True),
    _r("H2", "H", "Tax-status drift", "Aggressive hybrid, arbitrage, equity savings, balanced advantage", "monthly", critical=True),
    _r("H3", "H", "Erratic allocation", "Balanced advantage / dynamic asset allocation", "monthly", "data", (HEDGED,)),
    _r("H4", "H", "Arbitrage underdelivers", "Arbitrage", "daily", persistent=True, nav=True),
    _r("H5", "H", "Hidden directional bet", "Arbitrage", "monthly", "data", (HEDGED,)),
    _r("H6", "H", "Asset class too thin", "Multi asset", "monthly"),
    _r("H7", "H", "Layered cost", "FoF", "daily"),
    _r("H8", "H", "Inherited red flag", "FoF", "monthly"),
    _r("H9", "H", "Overseas subscription halt", "International FoF, global funds", "monthly", "data", (OVERSEAS_HALT,)),
    _r("H10", "H", "Exchange discount", "Closed-ended, interval", "daily", "data", (EXCHANGE_PRICE,)),
    _r("H11", "H", "Lock-in", "ELSS, retirement, children's funds", "daily"),
    _r("H12", "H", "Copycat NFO", "New funds", "monthly"),
    # ---------------------------------------------------------------------------------------------- M: manager and AMC
    _r("M1", "M", "Manager change", "All", "monthly", "recording", (TENURE,)),
    _r("M2", "M", "Short tenure", "All", "monthly", "data", (TENURE,)),
    _r("M3", "M", "Stretched manager", "All", "monthly", missing=("Manager names are read for part of the fund houses only, so a count can be lower than the real one",)),
    _r("M4", "M", "Manager carousel", "All", "monthly", "recording"),
    _r("M5", "M", "Weak track record elsewhere", "All", "monthly", missing=("Manager names are read for part of the fund houses only",)),
    _r("M6", "M", "Small or shrinking AMC", "All", "monthly"),
    _r("M7", "M", "Ownership change", "All", "monthly", "data", (AMC_EVENTS,)),
    _r("M8", "M", "Regulatory action", "All", "monthly", "data", (SEBI_ORDERS,), critical=True),
    _r("M9", "M", "Scheme changes", "All", "monthly", "recording"),
    _r("M10", "M", "Cross-scheme credit stress", "All", "monthly", "data", (SIDE_POCKET,)),
    _r("M11", "M", "Inflow restrictions", "All", "monthly", "data", (INFLOW_CAPS,)),
)

BY_ID: Dict[str, Rule] = {r.id: r for r in RULES}
ORDER: Dict[str, int] = {r.id: i for i, r in enumerate(RULES)}
LEVELS = ("red", "amber", "watch")
LEVEL_RANK = {"red": 0, "amber": 1, "watch": 2}

# the rulebook's Critical list, for completeness of the record: a rule is critical when Red (D1: a holding in default or below investment grade)
CRITICAL_AT_RED = frozenset(r.id for r in RULES if r.critical)


def gaps() -> List[dict]:
    """Every rule FinLit cannot fully work out today, with the field it lacks (the task's list "instead of skipping the flag silently")."""
    out = []
    for r in RULES:
        if r.state != "live" or r.missing:
            out.append({"id": r.id, "title": r.title, "state": r.state, "missing": list(r.missing),
                        "note": {"data": "Not worked out: the data field below is not available on FinLit.",
                                 "recording": "Recording began with this release; the rule answers once the window is covered.",
                                 "live": "Worked out, with this limit."}[r.state]})
    return out
