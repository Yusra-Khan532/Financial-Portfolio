"""Task #862 (A3-auto): the 17 sections of a deep report as code-filled blocks and prose slots (docs/finlit-ai/A3-AUTO.md, step a).

    reg = handles.Registry(facts)
    rep = skeleton(facts, reg, doc_id=..., level=..., title=...)     the report: its sections, each a list of blocks
    doc, held = assemble(rep, reg, prose)                             prose {slot id: text} -> a deep report in the pack's shape

A block is either HTML that code made from the fact file (every table, list and figure: `Block.html`) or a prose slot (`Block.slot`): a named
place where the writer writes plain connecting text, with the figures it may use offered as handles. A slot whose prose is missing, or fails
`Registry.check`, keeps its facts-only text (a few sentences code writes from handles) and is listed in `held`, so it is never shown as written
prose (the C3 rule: failing text is held); step c publishes a doc only when nothing is held.

What the code fills, per section (STANDARD.md "Sections"; each table with a caption, the first column naming the rows, a median or total row
starting with its word, so the page's study aids read them right, task #795):
    key       the highlights, 6 to 8 one-fact bullets
    overview  the split by the next level down (adding up to the total, "Not classified" kept) and the group at a glance
    money     the worked example: the largest companies' latest quarter from revenue to net profit
    quarter   the five quarters' sums and the latest quarter company by company
    peer      the peer table with the medians
    profit    five quarters of operating margin and of net profit for the leaders
    bs        debt and returns; the industry's own measures from filings where the fact file holds them
    drivers   five years of revenue and its growth a year
    val       valuation against returns and growth, with the medians
    cos       a fact line for each of the largest companies and the next largest in a table
    faq       questions answered from the figures
    gloss     the terms the report uses
    meth      what the figures cover, their dates and bases, the sources, and "Not covered here, and why"
"""
from __future__ import annotations

import html
import re
from datetime import date
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

from .. import aspects as aspects_mod
from .. import checks, figures, measures
from ...kpireg import report as kpi_report
from .handles import Registry, inr, quarter_label, short_name

# key, title (the group's word goes in {w}), short, access, least words of prose (STANDARD.md "Sections"; scripts/deep_report_audit.py)
SECTIONS: Tuple[Tuple[str, str, str, str, int], ...] = (
    ("key", "Key highlights", "Highlights", "free", 0),
    ("overview", "The {w} today", "Today", "free", 300),
    ("demand", "Demand and market size", "Demand", "paid", 300),
    ("money", "How companies here make money", "Business model", "paid", 300),
    ("quarter", "The latest quarter in numbers", "Quarter", "paid", 300),
    ("peer", "Scale and peers", "Peers", "paid", 150),
    ("profit", "Profitability and margins", "Margins", "paid", 250),
    ("bs", "Balance sheet and quality", "Balance sheets", "paid", 250),
    ("drivers", "Growth drivers", "Drivers", "paid", 400),
    ("policy", "Policy and regulation", "Policy", "paid", 200),
    ("val", "Valuation in context", "Valuation", "paid", 200),
    ("risk", "Risks and who is most exposed", "Risks", "paid", 300),
    ("watch", "What to watch next", "Watch", "paid", 150),
    ("cos", "Company snapshots", "Companies", "paid", 1000),
    ("faq", "Questions people ask", "FAQ", "free", 0),
    ("gloss", "The terms used here", "Terms", "free", 0),
    ("meth", "Method and sources", "Method", "free", 0),
)
# the "Read as" row (scripts/deep_report_lenses.py LENSES; a test keeps them the same)
LENSES = {
    "key": ["all", "long", "active", "analyst", "fund", "new"], "overview": ["new", "long", "analyst", "fund"], "demand": ["long", "analyst", "fund"],
    "money": ["new", "long", "analyst"], "quarter": ["active", "analyst", "fund", "long"], "peer": ["analyst", "fund", "long"],
    "profit": ["long", "analyst", "new"], "bs": ["fund", "long", "analyst"], "drivers": ["long", "analyst", "fund"],
    "policy": ["long", "analyst", "active"], "val": ["long", "fund", "analyst"], "risk": ["long", "fund", "analyst", "active"],
    "watch": ["active", "fund", "long"], "cos": ["long", "fund", "analyst", "active"], "faq": ["new", "all", "long"], "gloss": ["new", "analyst"],
    "meth": ["analyst"],
}
EB = {"macro": "Macro map · Deep report", "sector": "Sector · Deep report", "industry": "Industry · Deep report", "sub": "Sub-industry · Deep report"}
WORD = {"macro": "macro sector", "sector": "sector", "industry": "industry", "sub": "sub-industry"}
PEERS, SNAPSHOTS, TABLE_ROWS = 18, 14, 15
STANDARD = 2        # the report standard the pipeline writes to (docs/learn-deep/STANDARD.md; standard 2: task #871, the 20 Dec member run)
DISCLAIMER = "Describes the companies' financial health from their filings and prices; not a recommendation. Information only, not investment advice."


@dataclass
class Slot:
    id: str
    brief: str                                   # what the writer writes here, in the standard's words
    words: Tuple[int, int]                       # the least and most words
    handles: Tuple[str, ...]                     # the handle prefixes offered (Registry.catalogue)
    fallback: str = ""                           # facts-only prose, in handles, used while the slot is held
    aspects: Tuple[str, ...] = ()                # the aspects this slot is the place for (its writer returns their evidence)
    h3: str = ""                                 # a sub-heading code gives the slot (a driver, a risk, a company)


@dataclass
class Block:
    html: str = ""
    slot: Optional[Slot] = None


@dataclass
class Section:
    key: str
    no: int
    title: str
    short: str
    access: str
    min_words: int
    lead: Slot
    blocks: List[Block] = field(default_factory=list)


@dataclass
class Report:
    doc_id: str
    level: str
    title: str
    path: Optional[str]
    as_of: Optional[str]
    facts_path: str
    sections: List[Section]
    aspects: Dict[str, Dict[str, str]]           # what code accounts for: covered with its evidence, or no data with the reason
    sub: str = ""
    quarters: List[str] = field(default_factory=list)   # the fact file's five quarters (the data period's latest quarter is the last)

    def slots(self) -> List[Slot]:
        out = []
        for s in self.sections:
            out.append(s.lead)
            out += [b.slot for b in s.blocks if b.slot]
        return out


# ------------------------------------------------------------------------------------------------------------------------------ small parts
def esc(t: Any) -> str:
    """Text as HTML, escaped once: a name that arrives already escaped ("Mangalore Refinery &amp; Petrochemicals") is read back first, so
    the page never shows "&amp;" (AI-CONTENT, 24 Dec 2026: the refineries report showed "&amp;amp;")."""
    return html.escape(html.unescape(str(t)), quote=False)


def link(sym: str, name: str) -> str:
    return f'<a class="kd-lk2" href="/stocks/{html.escape(sym, quote=True)}">{esc(name)}</a>'


def table(caption: str, head: Sequence[str], rows: Sequence[Sequence[str]], wide: bool = False) -> str:
    """A table in the reports' own markup; cells are HTML already escaped; the first column names the rows."""
    th = "".join(f"<th{'' if i == 0 else ' class=\"kd-r\"'}>{esc(h)}</th>" for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f"<td{'' if i == 0 else ' class=\"kd-r\"'}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    cls = "kd-t kd-wide" if wide else "kd-t"
    return f'<div class="kd-tw"><table class="{cls}"><caption>{esc(caption)}</caption><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def dash(why: str = "not in FinLit's data") -> str:
    return f'<span title="{html.escape(why, quote=True)}">–</span>'


class Cells:
    """Table cells from handles: a missing figure is a dash that says why."""

    def __init__(self, reg: Registry):
        self.reg = reg

    def __call__(self, hid: str, flt: Optional[str] = None, why: str = "not in FinLit's data") -> str:
        if not self.reg.has(hid):
            return dash(why)
        h = self.reg.handles[hid]
        out = self.reg.fill(hid, flt)
        if h.kind == "change" and flt == "signed" and h.value:
            return f'<span class="{"kd-up" if h.value > 0 else "kd-dn"}">{out}</span>'
        return out

    def num(self, hid: str, flt: Optional[str] = None, why: str = "not in FinLit's data") -> str:
        """The figure without its unit (₹ and Cr), for a column whose header names the unit."""
        if not self.reg.has(hid):
            return dash(why)
        h = self.reg.handles[hid]
        out = self(hid, flt)
        if h.fmt_prefix in ("₹", "−₹"):
            out = out.replace("₹", "", 1).replace(" Cr", "", 1) if out.count(" Cr") else out
        return out


# ------------------------------------------------------------------------------------------------------------------------------ choosing rows
def leaders(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The companies, each once, largest market value first."""
    rows = measures.once(list(facts.get("companies") or []))
    return sorted(rows, key=lambda c: -(c.get("market_cap") or 0))


def full_results(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The results items with five complete quarters, in market value order."""
    cap = {c["symbol"]: c.get("market_cap") or 0 for c in facts.get("companies") or []}
    rs = [r for r in facts.get("results_top") or [] if len(r.get("revenue") or []) == 5 and all(x is not None for x in r["revenue"] + r["net_profit"])]
    return sorted(rs, key=lambda r: -cap.get(r["symbol"], 0))


def _q(facts: Dict[str, Any]) -> List[str]:
    return ((facts.get("aggregate") or {}).get("quarter_sums") or {}).get("quarters") or []


# ------------------------------------------------------------------------------------------------------------------------------ the sections
def _key(f, reg, c, w) -> Tuple[str, Dict[str, str]]:
    """6 to 8 bullets, one fact each with its number and period."""
    items: List[Tuple[str, str]] = []
    L = leaders(f)
    if reg.has("g.total_value"):
        items.append(("Size", f"{c('g.companies')} listed companies worth {c('g.total_value')} on {c('g.date')}."))
    if L and reg.has(f"c.{L[0]['symbol']}.share"):
        s = L[0]["symbol"]
        items.append(("Largest", f"{esc(short_name(L[0]['name']))} holds {c(f'c.{s}.share', 'fixed')} of the {w}'s value (prices of {esc(reg.day)})."))
    if reg.has("g.top5"):
        items.append(("Concentration", f"The five largest hold {c('g.top5')} of the value and the ten largest {c('g.top10')}."))
    if reg.has("q.revenue"):
        rev = "Interest earned" if reg.lender else "Revenue"
        items.append(("Latest quarter", f"{rev} of the {c('q.companies')} companies with five quarters of results "
                                        f"{c('q.revenue_yoy', 'rose')} {c('q.revenue_yoy')} on a year earlier to {c('q.revenue')} in {c('q.label')}."))
        items.append(("Profit", f"Their net profit {measures.BASIS_NET_PROFIT} {c('q.net_profit_yoy', 'rose')} {c('q.net_profit_yoy')} "
                                f"to {c('q.net_profit')}."))
    if reg.has("g.q_grew"):
        items.append(("Spread", f"Net profit grew at {c('g.q_grew')} companies with results for {c('q.label') if reg.has('q.label') else 'the latest quarter'} and fell at {c('g.q_fell')}, each on a year earlier."))
    if reg.has("g.median_pe"):
        items.append(("Valuation", f"The median P/E is {c('g.median_pe')} across the {c('g.with_pe')} companies worth ₹100 Cr or more with a profit "
                                   f"over the last four quarters."))
    if reg.has("g.rose_1y"):
        items.append(("The year", f"{c('g.rose_1y')} of the {c('g.with_ret_1y')} companies worth ₹100 Cr or more rose over the year and "
                                  f"{c('g.fell_1y')} fell."))
    items = items[:8]
    body = '<ol class="kd-kf">' + "".join(f"<li><b>{esc(k)}.</b> <span>{v}</span></li>" for k, v in items) + "</ol>"
    ev = {}
    if reg.has("q.revenue"):
        ev["quarter"] = "companies with five quarters of results"
    if len(items) >= 5 and reg.has("g.total_value"):
        ev["highlights"] = "listed companies worth"   # standard 2 (task #871): the box of the report's main facts, each with its figure
    return body, ev


def _overview(f, reg, c, w, level) -> Tuple[List[Block], Dict[str, str]]:
    a = f.get("aggregate") or {}
    sp = a.get("split") or {}
    blocks: List[Block] = [Block(slot=Slot(
        "overview.intro", f"What the {w} does and who its customers are, its value chain (who supplies, who makes, who sells), its shape (how many "
        f"companies, their combined value, how concentrated) and its operating environment, from the pack's text and the figures. "
        f"{'Name the industry it belongs to and link up to it in words; never repeat the industry report. ' if level == 'sub' else ''}"
        f"{'Compare its parts (the split below) on value, growth and margins. ' if level in ('macro', 'sector') else ''}",
        (300, 420), ("g.", "s.", "p.", "c."),
        fallback=f"The {{{{g.word}}}} counts {{{{g.companies}}}} listed companies worth {{{{g.total_value}}}} on {{{{g.date}}}}. The five largest "
                 f"hold {{{{g.top5}}}} of that value and the ten largest {{{{g.top10}}}}.",
        aspects=("business", "value_chain", "organised") + (("links_up",) if level == "sub" else ())
        + (("sector_standing",) if level == "macro" else ()) + (("industry_compare",) if level == "sector" else ())))]
    ev: Dict[str, str] = {}
    if sp.get("rows"):
        lv = {"macro": "Sector", "sector": "Industry", "industry": "Sub-industry"}.get(level, "Part")
        rows = []
        for i, r in enumerate(sp["rows"], 1):
            rows.append([esc(r["label"]), c(f"s.{i}.companies"), c.num(f"s.{i}.value"), c(f"s.{i}.share"), c(f"s.{i}.median_pe", why="no company with "
                                                                                                                      "a four-quarter profit")])
        rows.append([f"<b>All {esc(w)}</b>", f"<b>{c('g.companies')}</b>", f"<b>{c.num('g.total_value', 'fixed')}</b>", "", f"<b>{c('g.median_pe', 'fixed')}</b>"
                     if reg.has("g.median_pe") else ""])
        cap = f"The {w} by {('NSE basic industry' if lv == 'Sub-industry' else lv.lower())}, prices of {reg.day}"
        blocks.append(Block(html=table(cap, [lv, "Listed", "Market value ₹ Cr", "Share of value", "Median P/E"], rows)))
        ev["sub_split"] = cap
        if level == "macro":
            ev["sector_standing"] = cap
        if level == "sector":
            ev["industry_compare"] = cap
    glance = [
        ["Listed companies", c("g.companies"), c("g.date"), f"every company FinLit's classification places in the {esc(w)}"],
        ["Combined market value", c("g.total_value"), c("g.date"), "the value of all their shares"],
        ["Five largest companies' share", c("g.top5"), c("g.date"), "how concentrated the value is"],
        ["Ten largest companies' share", c("g.top10"), c("g.date"), "the same, for the ten largest"],
        ["Median P/E", c("g.median_pe"), c("g.date"), "market value over the last four quarters' profit, the middle company"],
        ["Median return on equity", c("g.median_roe"), "the last year", "profit as a share of shareholders' money, the middle company"],
        ["Median operating margin", c("g.median_op_margin"), "the last year", f"operating profit as a share of {'total income' if reg.lender else 'revenue'}, the middle company"],
    ]
    if reg.has("q.revenue"):
        glance.append(["Latest quarter's " + ("interest earned" if reg.lender else "revenue"), c("q.revenue"), c("q.label"),
                       f"the {c('q.companies')} companies with five quarters of results, added up"])
    blocks.append(Block(html=table(f"The {w} at a glance", ["Indicator", "Latest", "Date", "What it means"], glance)))
    if reg.has("g.top5"):
        ev["concentration"] = "Five largest companies' share"
    return blocks, ev


def _money(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    R = full_results(f)[:3]
    blocks = [Block(slot=Slot("money.model", f"How the companies of this {w} earn: what they sell, what their main costs are, where the margin "
                              f"comes from; then walk through the worked example below line by line, from revenue to operating profit to net "
                              f"profit, naming the company and quarter.", (300, 420), ("r.", "g.", "p.", "c."),
                              fallback=("{{r.%s.name}} turned {{r.%s.revenue}} of {{r.%s.quarter}} %s into {{r.%s.op_profit}} of operating "
                                        "profit and {{r.%s.net_profit}} of net profit attributable to shareholders.") % (
                                  (R[0]["symbol"],) * 3 + ("interest earned" if reg.lender else "revenue",) + (R[0]["symbol"],) * 2) if R else "",
                              aspects=("model", "unit_economics")))]
    ev = {}
    if R:
        q = quarter_label(R[0]["quarters"][-1])
        first = "Interest earned" if reg.lender else "Revenue"
        lines = [(first, "revenue"), ("Other income", "other_income"), ("Total income", "total_income"), ("Operating profit", "op_profit"),
                 ("Operating margin", "op_margin"), (f"Net profit {measures.BASIS_NET_PROFIT}", "net_profit"),
                 ("Net profit a year earlier", "net_profit_yago"), ("Net profit, change on a year earlier", "net_profit_yoy")]
        rows = []
        for label, k in lines:
            cells = [c(f"r.{r['symbol']}.{k}", "signed" if k.endswith("_yoy") else None) for r in R]
            if all("–</span>" in x for x in cells):
                continue
            rows.append([esc(label)] + cells)
        cap = f"Worked example: from {'income' if reg.lender else 'revenue'} to net profit, {q}"
        blocks.append(Block(html=table(cap, [f"Line, {q}"] + [short_name(r["name"]) for r in R], rows)))
        ev["model"] = cap
    return blocks, ev


def _quarter(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    qs = (f.get("aggregate") or {}).get("quarter_sums") or {}
    qp = qs.get("quarters") or []
    blocks = [Block(slot=Slot("quarter.read", f"The latest quarter's sums and their growth on a year earlier and on the quarter before, with the "
                              f"group they cover named; how many companies grew and fell and which companies are at each end; what explains the "
                              f"spread, in the companies' own words where the pack quotes them (document and date).", (300, 450),
                              ("q.", "g.q_", "r.", "p."),
                              fallback=f"Combined {'interest earned' if reg.lender else 'revenue'} of the {{{{q.companies}}}} companies with five quarters of results {{{{q.revenue_yoy|rose}}}} "
                                       f"{{{{q.revenue_yoy}}}} on a year earlier to {{{{q.revenue}}}} in {{{{q.label}}}}, and their net profit attributable to "
                                       f"shareholders {{{{q.net_profit_yoy|rose}}}} {{{{q.net_profit_yoy}}}} to {{{{q.net_profit}}}}." if qp else "",
                              aspects=("spread", "mgmt_words", "seasonality")))]
    ev: Dict[str, str] = {}
    if len(qp) == 5:
        lender = reg.lender and qs.get("total_income")
        head = ["Quarter", ("Interest earned ₹ Cr" if reg.lender else "Revenue ₹ Cr")] + (["Total income ₹ Cr"] if lender else []) + \
               ["Net profit ₹ Cr", "Operating margin"]
        rows = []
        for i in range(5):
            r = [esc(quarter_label(qp[i])), esc((qs.get("revenue_text") or [""] * 5)[i])]
            if lender:
                r.append(esc((qs.get("total_income_text") or [""] * 5)[i]))
            r.append(esc((qs.get("net_profit_text") or [""] * 5)[i]))
            r.append(f"{qs['op_margin_pct'][i]:.1f}%" if qs.get("op_margin_pct") and qs["op_margin_pct"][i] is not None else dash())
            rows.append(r)
        left = qs.get("left_out") or []
        names = {x["symbol"]: short_name(x.get("name") or x["symbol"]) for x in f.get("companies") or []}
        cap = (f"The {qs.get('companies')} companies with five quarters of results combined, five quarters"
               + (f" ({', '.join(names.get(s, s) for s in left)} left out: inside another company's results)" if left else ""))
        blocks.append(Block(html=table(cap, head, rows)))
        ev["quarter"] = cap
        ev["seasonality"] = cap
    R = full_results(f)[:20]
    if R:
        rows = []
        for r in R:
            s = r["symbol"]
            rows.append([link(s, short_name(r["name"])), c.num(f"r.{s}.revenue"), c(f"r.{s}.revenue_yoy", "signed"), c(f"r.{s}.revenue_qoq", "signed"),
                         c(f"r.{s}.op_margin"), c.num(f"r.{s}.net_profit"), c(f"r.{s}.net_profit_yoy", "signed", why="no profit a year earlier to "
                                                                                                                   "compare with")])
        q = quarter_label(R[0]["quarters"][-1])
        cap = f"{q}, company by company: the {len(R)} largest with five quarters of results"
        rev = "Interest earned ₹ Cr" if reg.lender else "Revenue ₹ Cr"
        blocks.append(Block(html=table(cap, ["Company", rev, "YoY", "QoQ", "Op. margin", "Net profit ₹ Cr", "Profit YoY"], rows, wide=True)))
        ev["spread"] = cap
    return blocks, ev


def _peer(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    L = leaders(f)[:PEERS]
    blocks = [Block(slot=Slot("peer.read", "What the peer table shows: who earns the highest returns, how the leaders differ on margins and "
                              "growth, who gained or lost share of value over the year. Describe only.", (150, 300), ("c.", "g.", "r."),
                              fallback="The table puts the {{g.word}}'s largest companies side by side on {{g.date}}. Across the {{g.companies_100cr}} "
                                       "companies worth {{g.big}} or more, the median return on equity is {{g.median_roe}} and the median operating "
                                       "margin {{g.median_op_margin}}.",
                              aspects=("share_moves",)))]
    ev: Dict[str, str] = {}
    if not L:
        return blocks, ev
    lender = reg.lender
    head = ["Bank" if lender else "Company", "Value ₹ Cr", "Share", "P/E", "P/B", "ROE"] + ([] if lender else ["ROCE"]) + \
           ["Op. margin", "Sales 5-yr", "1 year"]
    rows = []
    for x in L:
        s = x["symbol"]
        r = [link(s, short_name(x["name"])), c.num(f"c.{s}.value"), c(f"c.{s}.share", why="inside another company's value (left out of the sums)"),
             c(f"c.{s}.pe", why="a loss, or under four quarters of profit, over the last four quarters"), c(f"c.{s}.pb"), c(f"c.{s}.roe")]
        if not lender:
            r.append(c(f"c.{s}.roce"))
        r += [c(f"c.{s}.op_margin"), c(f"c.{s}.sales_5y", "signed"), c(f"c.{s}.ret_1y", "signed")]
        rows.append(r)
    med = ["<b>Median, companies worth ₹100 Cr or more</b>", "", "", c("g.median_pe", "fixed"), c("g.median_pb", "fixed"), c("g.median_roe")] + \
          ([] if lender else [c("g.median_roce")]) + [c("g.median_op_margin"), c("g.median_sales_5y", "signed"), c("g.median_ret_1y", "signed")]
    rows.append(med)
    cap = f"The {len(L)} largest companies by market value, FinLit data, {reg.day}"
    blocks.append(Block(html=table(cap, head, rows, wide=True)))
    ev["leaders"] = cap
    return blocks, ev


def _profit(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    R = full_results(f)[:12]
    blocks = [Block(slot=Slot("profit.read", "Operating margin over the five quarters for the leaders: who widened and who narrowed, and why as the "
                              "companies reported it; how margins held when input costs moved (history only); the main input and other costs "
                              "that move margins, with their official price series where the pack gives them.", (250, 400), ("r.", "q.", "p.", "c."),
                              fallback="The combined operating margin of the {{q.companies}} companies with five quarters of results was {{q.op_margin}} in {{q.label}}, against "
                                       "{{q.op_margin_yago}} a year earlier." if reg.has("q.op_margin") else "",
                              aspects=("pricing_power", "inputs", "energy_labour", "margins_5y")))]
    ev: Dict[str, str] = {}
    if R:
        qp = R[0]["quarters"]
        labels = [quarter_label(q) for q in qp]
        rows_m, rows_p = [], []
        for r in R:
            s = r["symbol"]
            if r["quarters"] != qp:
                continue
            om = r.get("op_margin_pct") or [None] * 5
            rows_m.append([link(s, short_name(r["name"]))] + [f"{v:.1f}%" if v is not None else dash() for v in om])
            rows_p.append([link(s, short_name(r["name"]))] + [esc(t) for t in (r.get("net_profit_text") or [""] * 5)])
        base = "total income" if reg.lender else "revenue"
        cap_m = f"Operating margin (operating profit as a share of {base}), five quarters"
        blocks.append(Block(html=table(cap_m, ["Company"] + labels, rows_m, wide=True)))
        blocks.append(Block(html=table(f"Net profit {measures.BASIS_NET_PROFIT}, ₹ Cr, five quarters", ["Company"] + labels, rows_p, wide=True)))
        ev["five_quarters"] = cap_m
    return blocks, ev


def _bs(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    L = leaders(f)[:TABLE_ROWS]
    lender = reg.lender
    blocks = [Block(slot=Slot("bs.read", ("Deposits, loans, bad loans and capital, from the pack's dated figures and the KPIs from filings; what the "
                                          "returns below show about the banks' quality." if lender else
                                          "Debt, returns on capital and cash conversion: which companies carry debt and which are debt-free, what the "
                                          "returns show about quality; capital spending and working capital where the pack or the KPIs give them."),
                              (250, 400), ("c.", "g.", "k.", "p."),
                              fallback="The median debt to equity of the companies worth {{g.big}} or more is {{g.median_debt_equity}} and their "
                                       "median return on capital employed {{g.median_roce}}." if not lender else
                                       "The median return on equity of the banks worth ₹100 Cr or more is {{g.median_roe}}.",
                              aspects=("working_capital", "capex")))]
    ev: Dict[str, str] = {}
    if L:
        # a fact file built before yearly results were stored (pig iron, insurance distributors: results_top without "years") has no
        # year to name: the table says "last year" instead of stopping the whole report (StopIteration, found 22 Dec 2026)
        fy = next(((r.get("years") or [None])[-1] for r in f.get("results_top") or [] if r.get("years")), None)
        rows = []
        for x in L:
            s = x["symbol"]
            if lender:
                rows.append([link(s, short_name(x["name"])), c(f"c.{s}.roe"), c(f"c.{s}.pb"), c(f"c.{s}.div_yield"),
                             c.num(f"r.{s}.net_profit_fy", why="not among the largest 25 with results in the fact file")])
            else:
                rows.append([link(s, short_name(x["name"])), c(f"c.{s}.debt_equity"), c(f"c.{s}.roce"), c(f"c.{s}.roe"), c(f"c.{s}.div_yield"),
                             c.num(f"r.{s}.net_profit_fy", why="not among the largest 25 with results in the fact file")])
        head = (["Bank", "ROE", "P/B", "Dividend yield", f"Net profit {fy or 'last year'} ₹ Cr"] if lender else
                ["Company", "Debt / equity", "ROCE", "ROE", "Dividend yield", f"Net profit {fy or 'last year'} ₹ Cr"])
        cap = f"Balance sheets and returns of the {len(L)} largest, FinLit data, {reg.day}"
        blocks.append(Block(html=table(cap, head, rows, wide=True)))
        ev["debt"] = cap
    sb, sev = _statement_blocks(f, lender)        # the companies' own cash flow, capex and working capital (#2084's statements)
    blocks += sb
    ev.update(sev)
    k = f.get("kpis") or {}
    kb, kev = _kpi_blocks(f, w)
    if kb:
        blocks += kb
        ev.update(kev)
    elif k.get("status") == "ok" and k.get("companies"):
        names = {x["symbol"]: short_name(x.get("name") or x["symbol"]) for x in f.get("companies") or []}
        rows = []
        for co in k["companies"]:
            for v in (co.get("values") or {}).values():
                if v.get("source") != "filing" or not v.get("asPrinted"):
                    continue
                d = v.get("document") or {}
                host = urlparse(d.get("link") or "").hostname or ""
                doc = esc(f"{d.get('kind') or 'filing'}{', page ' + str(d['page']) if d.get('page') else ''}")
                if host and any(host == o or host.endswith("." + o) for o in checks.OFFICIAL):
                    doc = f'<a href="{html.escape(d["link"], quote=True)}" rel="noopener">{doc}</a>'
                elif host and (d.get("link") or "").startswith("https://"):
                    # a filing on the company's own site keeps its link and says where it is: the audit's known official_source warning,
                    # never unlinked to clear it (the coordinator's rule, 23 Dec 2026, #862)
                    doc = f'<a href="{html.escape(d["link"], quote=True)}" rel="noopener">{doc}</a> {esc("(on the company’s own site)")}'
                rows.append([link(co["symbol"], names.get(co["symbol"], co["symbol"])), esc(v.get("label") or v.get("measure")), esc(v["asPrinted"]),
                             esc(v.get("period") or ""), doc])
        if rows:
            cap = f"The {w}'s own measures (KPIs), from the companies' filings"
            blocks.append(Block(html=table(cap, ["Company", "Measure", "Figure", "Period", "Document"], rows[:40], wide=True)))
            ev["kpis"] = cap
    return blocks, ev


def _statement_blocks(f: Dict[str, Any], lender: bool) -> Tuple[List[Block], Dict[str, str]]:
    """The companies' own cash flow, capital spending and working capital, their latest fiscal year, from the statements the fact builder carries
    (results_top[*].statements: FinLit's stored balance sheet and cash flow, #2084) and the figures it worked out from them only. Every figure
    is the fact file's own (the audit traces each); a blank says why. Nothing when no company has its statements in the fact file."""
    rows_cf, rows_wc = [], []
    year = None

    def last(xs: Any) -> Optional[float]:
        return xs[-1] if isinstance(xs, list) and xs and isinstance(xs[-1], (int, float)) else None

    def cell(v: Optional[float], unit: str = "") -> str:
        if v is None:
            return dash("not in the company's stored statements for that year, or withheld (see the fact file's reason)")
        return esc(f"{inr(v)}{unit}") if unit != "%" else esc(f"{v:.1f}%")

    for r in f.get("results_top") or []:
        st = r.get("statements") or {}
        cf, bs, wk = st.get("cash_flow") or {}, st.get("balance_sheet") or {}, st.get("worked_out") or {}
        if not cf.get("years"):
            continue
        y = cf["years"][-1]
        changed = next((p_ for p_ in st.get("periods") or [] if p_.get("year") == y and p_.get("changed")), None)
        ylabel = esc(f"{y} (period to {changed['end']}, not a full year)") if changed else esc(y)
        year = year or y
        name = link(r["symbol"], short_name(r.get("name") or r["symbol"]))
        cr = cf.get("rows") or {}
        row = [name, ylabel, cell(last(cr.get("operating"))), cell(last(cr.get("capex"))), cell(last(cr.get("free_cash_flow"))),
               cell(last(wk.get("capex_to_revenue_pct")), "%")]
        if not lender:
            row.append(cell(last(wk.get("cash_conversion_pct")), "%"))
        rows_cf.append(row)
        if not lender and bs.get("years"):
            br = bs.get("rows") or {}
            rows_wc.append([name, ylabel, cell(last(wk.get("receivable_days")), " days"), cell(last(wk.get("inventory_days")), " days"),
                            cell(last(wk.get("net_debt_cash_only"))), cell(last(br.get("borrowings")))])
    if not rows_cf:
        return [], {}
    blocks, ev = [], {}
    cap = f"Cash flow and capital spending of the largest companies, latest fiscal year ({year}), FinLit's stored statements, ₹ Cr"
    head = ["Company", "Year", "Cash from operations", "Capital spending", "Free cash flow", "Capex / revenue"] + ([] if lender else ["Cash conversion"])
    blocks.append(Block(html=table(cap, head, rows_cf, wide=True)))
    ev["capex"] = cap
    if rows_wc:
        cap2 = f"Working capital and debt of the largest companies, latest fiscal year ({year}), FinLit's stored statements, ₹ Cr"
        blocks.append(Block(html=table(cap2, ["Company", "Year", "Receivable days", "Inventory days", "Net debt (cash only)", "Borrowings"], rows_wc, wide=True)))
        ev["working_capital"] = cap2
    blocks.append(Block(html=("<p>Capital spending is shown as the cash flow statement prints it (spending is negative); capex over revenue is "
                              "worked out from the company's own stored statements only. A bank's cash flow moves with its deposits and loans, so no "
                              "conversion ratio or working capital is shown for it.</p>") if lender else
                        ("<p>Capital spending is shown as the cash flow statement prints it (spending is negative). Cash conversion is cash "
                         "from operations over net profit; receivable and inventory days are the year-end balance as "
                         "days of the year's revenue; net debt (cash only) is borrowings less cash, as the stored balance sheet holds no current investments.</p><p>Each is worked out from the "
                         "company's own stored statements only; a blank says why (a figure the stored statements do not hold, or one withheld as "
                         "not the company's own).</p>")))      # two paragraphs: one was 85 words, over the 75-word cap of #890's Quick view rule
    return blocks, ev


TREND_KPIS = 5                   # the five-quarter tables: KPIs with a filed figure, those every company must print (a regulator's format) first


def _kpi_blocks(f: Dict[str, Any], w: str) -> Tuple[List[Block], Dict[str, str]]:
    """The Industry KPI registry's per-company tables (task #887, kpireg/report.py) when the fact file carries the registry's table: every
    company of the group, one column a KPI for the newest quarter; then each KPI with at least one filed figure over five quarters (those the
    companies must print by the regulator's format first). With nothing filed yet, the one table only (its dashes say why) and no writer slot. Each figure links to its filing's page; each blank is a dash that says why. Then the writer's
    reading of the table (k. handles, each figure linked to its filing). Nothing when the fact file has no registry table (the older list is
    used then)."""
    k = f.get("kpis") or {}
    if not k.get("table") or not k.get("quarters"):
        return [], {}
    names = {x["symbol"]: short_name(x.get("name") or x["symbol"]) for x in f.get("companies") or []}
    order = [x["symbol"] for x in sorted(f.get("companies") or [], key=lambda x: -(x.get("market_cap") or 0))]
    wide = kpi_report.wide_table(k, names, order=order)
    if not wide:
        return [], {}
    blocks = [Block(html=table(*wide, wide=True))]
    cov = k.get("coverage") or {}
    if not cov.get("filled"):
        # nothing filed yet: the one table says why for each company (its dashes carry the reasons); no five-quarter tables of dashes, no
        # writer slot, and the aspect is recorded as no data with the reason (sections._owed), never as covered
        return blocks, {}
    reg = k.get("registry") or []
    filed = {kid for t in k["table"] for kid, lst in (t.get("kpis") or {}).items() if any(x.get("value") is not None for x in lst)}
    must = [x["id"] for x in reg if x.get("requiredByFormat") and x["id"] in filed]
    rest = [x["id"] for x in reg if x["id"] in filed and x["id"] not in must]
    for kid in (must + rest)[:TREND_KPIS]:          # a KPI with at least one filed figure, the regulator's format first
        t = kpi_report.trend_table(k, kid, names, order=order)
        if t:
            blocks.append(Block(html=table(*t, wide=True)))
    blocks.append(Block(slot=Slot("bs.kpis", f"Read the {w}'s own measures in the tables above: what each KPI shows (its definition from the "
                                  "registry), where the companies stand on the newest quarter and how it moved over five quarters, naming the "
                                  "company for each figure. Say how many cells are filed and why the blanks are blank (not due, not found by FinLit yet, not "
                                  "read yet), never a blank as zero. A KPI each company prints on its own basis is read against that company's own past only, never "
                                  "ranked or set against another company's.", (80, 200), ("k.", "c."), aspects=("kpis",), fallback="")))
    # the audit finds the evidence in the section's text: the table's own caption; it is also standard 2's per-company KPI table (task #871)
    return blocks, {"kpis": wide[0], "kpi_table": wide[0]}


def _drivers(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    blocks = [Block(slot=Slot("drivers.intro", "One paragraph naming the four drivers below and the evidence that ties them together.", (40, 90),
                              ("p.", "q.", "g."), fallback=""))]
    for i in range(1, 5):
        blocks.append(Block(slot=Slot(f"drivers.{i}", f"Growth driver {i} of 4: an <h3> title of 2 to 6 words, then 80 to 130 words with its "
                                      f"evidence (the pack's dated official figures, the companies' results, deals and technology where they are the "
                                      f"driver). Write the title on the first line.", (80, 130), ("p.", "r.", "c.", "q."),
                                      aspects=("cycles", "deals", "world", "technology") if i == 1 else ())))
    R = full_results(f)[:12]
    ev: Dict[str, str] = {}
    if R and R[0].get("years"):
        ys = R[0]["years"]
        rows = []
        for r in R:
            if r.get("years") != ys or not r.get("revenue_yearly"):
                continue
            s = r["symbol"]
            rows.append([link(s, short_name(r["name"]))] + [esc(figures.inr(v)) if v is not None else dash() for v in r["revenue_yearly"]] +
                        [c(f"r.{s}.revenue_cagr_4y", "signed")])
        rev = "Interest earned" if reg.lender else "Yearly revenue"
        cap = f"{rev}, ₹ Cr, {ys[0]} to {ys[-1]}"
        blocks.append(Block(html=table(cap, ["Company"] + list(ys) + ["4-yr growth a year"], rows, wide=True)))
        ev["cycles"] = cap
    return blocks, ev


def _policy(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    return [Block(slot=Slot("policy.read", "The dated rules and measures that matter for this group, who they affect, the schemes (PLI and others) "
                            "and the taxes and duties that apply, each with its date and official source, from the pack's text.", (200, 350),
                            ("p.",), aspects=("policy", "schemes", "taxes"))),
            Block(slot=Slot("policy.rows", "The table rows: measure | date | who it affects | source. One row per line, cells split by ' | '; dates "
                            "and figures only as handles from the pack.", (0, 200), ("p.",)))], {}


def _val(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    L = leaders(f)[:TABLE_ROWS]
    blocks = [Block(slot=Slot("val.read", "The medians and ranges, how the leaders' P/E and P/B sit beside their own returns and growth, and how "
                              "many shares rose and fell over the year. Describe only: never cheap, expensive, attractive or undervalued.",
                              (200, 320), ("c.", "g."),
                              fallback="Across the {{g.with_pe}} companies worth {{g.big}} or more with a profit over the last four quarters, the "
                                       "median P/E is {{g.median_pe}} on {{g.date}}; over the year {{g.rose_1y}} of {{g.with_ret_1y}} rose and "
                                       "{{g.fell_1y}} fell." if reg.has("g.median_pe") else "",
                              aspects=("ownership", "flows", "val_history", "index_breadth")))]
    ev: Dict[str, str] = {}
    if L:
        rows = []
        for x in L:
            s = x["symbol"]
            rows.append([link(s, short_name(x["name"])), c(f"c.{s}.pe", why="a loss, or under four quarters of profit, over the last four quarters"),
                         c(f"c.{s}.pb"), c(f"c.{s}.roe"), c(f"c.{s}.profit_5y", "signed"), c(f"c.{s}.div_yield"), c(f"c.{s}.from_high")])
        rows.append(["<b>Median, companies worth ₹100 Cr or more</b>", c("g.median_pe", "fixed"), c("g.median_pb", "fixed"), c("g.median_roe"),
                     c("g.median_profit_5y", "signed"), c("g.median_div_yield", "fixed"), ""])
        cap = f"Valuation against returns and growth, the {len(L)} largest, {reg.day}"
        blocks.append(Block(html=table(cap, ["Company", "P/E", "P/B", "ROE", "Profit 5-yr", "Dividend yield", "Below the year's high"], rows, wide=True)))
        ev["val_history"] = cap
    if reg.has("g.rose_1y") and reg.has("g.with_ret_1y"):
        blocks.append(Block(html=f'<p class="kd-cf">Over the year to {c("g.date")}, {c("g.rose_1y")} of the {c("g.with_ret_1y")} companies '
                                 f'worth {esc(reg.handles["g.big"].text) if reg.has("g.big") else "₹100 Cr"} or more rose and {c("g.fell_1y")} fell; '
                                 f'their median return was {c("g.median_ret_1y", "signed")}.</p>'))
        ev["index_breadth"] = "or more rose and"
    return blocks, ev


def _risk(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    blocks = [Block(slot=Slot("risk.intro", "One paragraph on how the five risks below would show first in the figures.", (30, 80), ("g.",)))]
    for i in range(1, 6):
        blocks.append(Block(slot=Slot(f"risk.{i}", f"Risk {i} of 5: an <h3> title of 2 to 6 words on the first line, then 60 to 90 words: the risk, "
                                      f"why it matters, and which companies are most exposed per the figures (debt, margins, growth).", (60, 90),
                                      ("c.", "r.", "g.", "p."), aspects=("risks", "currency_rates", "esg") if i == 1 else ())))
    return blocks, {}


def _watch(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    return [Block(slot=Slot("watch.read", "The numbers and dates that will show where the group is heading: the next results season, the monthly "
                            "official series, policy dates, insider and SAST disclosures. Never a forecast.", (150, 250), ("q.", "p.", "g."),
                            aspects=("watch", "insider"))),
            Block(slot=Slot("watch.rows", "The table rows: indicator | why it matters | when. One row per line, cells split by ' | '.", (0, 150),
                            ("p.", "q.")))], {}


def _cos(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    L = leaders(f)
    top = L[:SNAPSHOTS]
    # dated in its own sentence: when the snapshots cover the whole group, their number is the group's count (task #834's bare-count rule)
    blocks = [Block(html=f"<p>The {len(top)} largest companies by market value in FinLit's data of {esc(reg.day)}, each with its latest quarter "
                         f"and its ratios: market values and ratios of that day, results as each company reported them.</p>")]
    for x in top:
        s = x["symbol"]
        nm = short_name(x["name"])
        facts_line = [f"{link(s, nm)}: worth {c(f'c.{s}.value')}", f"P/E {c(f'c.{s}.pe')}" if reg.has(f"c.{s}.pe") else "",
                      f"ROE {c(f'c.{s}.roe')}" if reg.has(f"c.{s}.roe") else "",
                      f"one year {c(f'c.{s}.ret_1y', 'signed')}" if reg.has(f"c.{s}.ret_1y") else ""]
        if reg.has(f"r.{s}.revenue"):
            rev = "interest earned" if reg.lender else "revenue"
            facts_line.append(f"{c(f'r.{s}.quarter')} {rev} {c(f'r.{s}.revenue')}"
                              + (f" ({c(f'r.{s}.revenue_yoy', 'signed')} on a year earlier)" if reg.has(f"r.{s}.revenue_yoy") else ""))
            facts_line.append(f"net profit {c(f'r.{s}.net_profit')}")
        blocks.append(Block(html=f"<h3>{esc(nm)}</h3><p class=\"kd-cf\">{'; '.join(x for x in facts_line if x)}.</p>"))  # the link names the company for the P/E check
        blocks.append(Block(slot=Slot(f"cos.{s}", f"{nm}: 70 to 110 words: what it does, its latest quarter, its ratios beside the medians, what "
                                      f"stands out. Only {nm}'s handles and the group's.", (70, 110), (f"c.{s}.", f"r.{s}.", "g.", "p."),
                                      fallback=f"{{{{c.{s}.name}}}} is worth {{{{c.{s}.value}}}} on {{{{g.date}}}}.")))
        blocks.append(Block(html=f'<p><a class="kd-lk2" href="/stocks/{html.escape(s, quote=True)}">{esc(nm)}: the company report</a></p>'))
    rest = [x for x in L[SNAPSHOTS:] if (x.get("market_cap") or 0) >= 10000]
    ev: Dict[str, str] = {}
    if rest:
        rows = [[link(x["symbol"], short_name(x["name"])), c.num(f"c.{x['symbol']}.value"), c(f"c.{x['symbol']}.pe"),
                 c(f"r.{x['symbol']}.revenue_yoy", "signed", why="not among the largest 25 with results in the fact file"),
                 c(f"c.{x['symbol']}.ret_1y", "signed")] for x in rest]
        cap = f"The next largest companies by market value, {reg.day}"
        blocks.append(Block(html=table(cap, ["Company", "Value ₹ Cr", "P/E", "Revenue YoY", "1 year"], rows, wide=True)))
        ev["mid_new"] = ev["named_midsize"] = cap      # standard 2 (task #871): the next companies by value beyond the snapshots, named
    elif len(L) > SNAPSHOTS:
        rows = [[link(x["symbol"], short_name(x["name"])), c.num(f"c.{x['symbol']}.value"), c(f"c.{x['symbol']}.pe"), c(f"c.{x['symbol']}.ret_1y", "signed")]
                for x in L[SNAPSHOTS:SNAPSHOTS + 15]]
        cap = f"The next largest companies, {reg.day}"
        blocks.append(Block(html=table(cap, ["Company", "Value ₹ Cr", "P/E", "1 year"], rows, wide=True)))
        ev["mid_new"] = ev["named_midsize"] = cap
    return blocks, ev


def _faq(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    qa: List[Tuple[str, str]] = []
    L = leaders(f)
    if reg.has("g.total_value"):
        qa.append((f"How big is the {w}?", f"It counts {c('g.companies')} listed companies worth {c('g.total_value')} on {c('g.date')}. The five "
                                          f"largest hold {c('g.top5')} of that value."))
    if L:
        s = L[0]["symbol"]
        qa.append((f"Which is the largest company in the {w}?", f"{esc(short_name(L[0]['name']))}, worth {c(f'c.{s}.value', 'fixed')} on "
                                                                 f"{esc(reg.day)}, {c(f'c.{s}.share', 'fixed')} of the {esc(w)}'s value."))
    if reg.has("q.revenue"):
        qa.append((f"How did the {w} do in {html.unescape(c('q.label'))}?",
                   f"The {c('q.companies')} companies with five quarters of results reported {'interest earned' if reg.lender else 'revenue'} of "
                   f"{c('q.revenue')}, {c('q.revenue_yoy', 'signed')} on a year earlier, and net profit {measures.BASIS_NET_PROFIT} of "
                   f"{c('q.net_profit')}, {c('q.net_profit_yoy', 'signed')}."))
    if reg.has("g.median_pe"):
        qa.append((f"What P/E does the {w} trade at?", f"The median P/E is {c('g.median_pe')}: market value over the last four quarters' profit "
                                                       f"{measures.BASIS_NET_PROFIT}, across the {c('g.with_pe')} companies worth ₹100 Cr or more "
                                                       f"with a profit."))
    if reg.has("g.rose_1y"):
        qa.append(("How many shares rose over the year?", f"{c('g.rose_1y')} of the {c('g.with_ret_1y')} companies worth ₹100 Cr or more rose and "
                                                          f"{c('g.fell_1y')} fell; the median return was {c('g.median_ret_1y', 'signed')}."))
    if reg.has("g.median_roe"):
        qa.append(("How profitable are the companies?", f"The median return on equity is {c('g.median_roe')} and the median operating margin "
                                                       f"{c('g.median_op_margin')}, across the companies worth ₹100 Cr or more."))
    body = "".join(f"<details><summary>{esc(q) if '<' not in q else q}</summary><p>{a}</p></details>" for q, a in qa)
    return [Block(html=body), Block(slot=Slot("faq.more", "Up to two more questions people ask about this group, each answered in 2 to 4 sentences "
                                              "with a figure: the question on its first line, the answer after it.", (0, 160), ("g.", "q.", "c.", "p.")))], {}


TERMS = [
    ("Market value", "the price of one share times the number of shares, in ₹ crore (Cr)."),
    ("Price to earnings (P/E)", f"market value divided by {measures.BASIS_PE}."),
    ("Price to book (P/B)", "market value divided by the shareholders' money on the balance sheet (book value)."),
    ("Return on equity (ROE)", "the year's net profit as a share of the shareholders' money."),
    ("Return on capital employed (ROCE)", "operating profit as a share of the shareholders' money plus borrowings."),
    ("Operating margin", "operating profit as a share of revenue."),
    ("Net profit attributable to shareholders", "the profit that belongs to the company's own shareholders, after minority interests."),
    ("Year on year (YoY)", "against the same quarter a year earlier."),
    ("Quarter on quarter (QoQ)", "against the quarter just before."),
    ("Debt to equity", "borrowings divided by the shareholders' money."),
    ("Dividend yield", "the dividends of the last year as a share of the share price."),
    ("Median", "the middle company when they are put in order; half are above it and half below."),
]
LENDER_TERMS = [
    ("Interest earned", "a bank's interest on its loans and investments, the first line of its results; FinLit's revenue for a bank."),
    ("Operating margin", "a bank's operating profit before provisions as a share of its total income (interest earned plus other income)."),
]


def _gloss(f, reg, c, w) -> Tuple[List[Block], Dict[str, str]]:
    terms = dict(TERMS)
    if reg.lender:
        terms.update(dict(LENDER_TERMS))
        terms.pop("Return on capital employed (ROCE)", None)
    return [Block(html="<dl>" + "".join(f"<dt>{esc(t)}</dt><dd>{esc(d)}</dd>" for t, d in terms.items()) + "</dl>")], {}


SOURCES = [
    ("NSE: company filings and the indices' classification", "https://www.nseindia.com"),
    ("BSE: company filings", "https://www.bseindia.com"),
    ("SEBI: rules for listed companies", "https://www.sebi.gov.in"),
    ("FinLit Ventures: the screener's figures and each company report", "https://finlitventures.com"),
]


def _meth(f, reg, c, w, owed: Dict[str, Tuple[str, str]]) -> Tuple[List[Block], Dict[str, str]]:
    a = f.get("aggregate") or {}
    qs = a.get("quarter_sums") or {}
    names = {x["symbol"]: short_name(x.get("name") or x["symbol"]) for x in f.get("companies") or []}
    p = [f"<p><b>What the figures cover.</b> The {esc(w)} is the {c('g.companies')} listed companies FinLit's classification table (NSE "
         f"Indices) places in it. Market values, P/E, P/B, dividend yields and one-year returns are FinLit data of {c('g.date')}; medians and "
         f"rose and fell counts cover the companies worth ₹100 Cr or more. Ratios (ROE, ROCE, margins, growth) are the latest year's, from the "
         f"companies' financial statements.</p>"]
    if qs.get("quarters"):
        p.append(f"<p><b>The quarter's sums.</b> The {esc(str(qs.get('companies')))} companies with five complete quarters of results, "
                 f"{esc(quarter_label(qs['quarters'][0]))} to {esc(quarter_label(qs['quarters'][-1]))}, added up quarter by quarter. Net profit is "
                 f"consolidated net profit {measures.BASIS_NET_PROFIT}.</p>")
    else:
        p.append(f"<p><b>Net profit</b> is consolidated net profit {measures.BASIS_NET_PROFIT}.</p>")
    p.append(f"<p><b>P/E.</b> Market value divided by {measures.BASIS_PE} ({measures.BASIS_PE_NOTE}); a company with a loss over the last four "
             f"quarters has no P/E.</p>")
    if reg.lender:
        p.append("<p><b>Banks.</b> A bank's revenue here is its interest earned, the first line of its results; fees, commissions and treasury "
                 "income are in other income. Its operating margin is its operating profit before provisions as a share of its total income.</p>")
    for e in a.get("overlap") or []:
        p.append(f"<p><b>Counted once.</b> {esc(names.get(e['leave_out'], e['leave_out']))} is left out of the sums, shares and top-5 and top-10 "
                 f"figures: {esc(e['why'])}</p>")
    lt = a.get("listed_twice") or {}
    if isinstance(lt, dict) and lt:
        p.append("<p><b>Listed twice.</b> " + "; ".join(f"{esc(k)} is the same company as {esc(v)} and is counted once" for k, v in lt.items()) + ".</p>")
    # every linked source carries a date (task #872's audit check, #1945): the day the fact builder read these pages, the fact file's own day
    read = reg.day or "the fact file's day"
    p.append("<p><b>Sources.</b></p><ul>" + "".join(f'<li><a href="{u}" rel="noopener">{esc(t)}</a> (page read {esc(read)})</li>'
                                                    for t, u in SOURCES) + "</ul>")
    if owed:
        p.append("<h4>Not covered here, and why</h4><ul>" + "".join(f"<li><b>{esc(t)}</b> {esc(why)}</li>" for t, why in owed.values()) + "</ul>")
    p.append(f"<p>{esc(DISCLAIMER)}</p>")
    return [Block(html="".join(p))], {}


# ------------------------------------------------------------------------------------------------------------------------------ the report
LEADS = {
    "key": "One sentence of at most 45 words: the one finding a reader of this report most needs, with its figure and period. Start with the "
           "subject, never with 'This report'.",
}
LEAD_FALLBACK = {
    "key": "The {{g.word}} counts {{g.companies}} listed companies worth {{g.total_value}} on {{g.date}}.",
    "overview": "The {{g.word}} counts {{g.companies}} listed companies worth {{g.total_value}} on {{g.date}}.",
    "demand": "Demand for the {{g.word}} is read from the official figures in the team's pack and the companies' results.",
    "money": "The worked example follows one of the largest companies' latest quarter from revenue to net profit.",
    "drivers": "Five years of revenue, company by company, show how the {{g.word}} has grown.",
    "policy": "The dated rules and measures that matter for the {{g.word}}.",
    "risk": "The risks that would show first in the {{g.word}}'s figures, and who is most exposed.",
    "watch": "The numbers and dates that will show where the {{g.word}} is heading.",
    "quarter": "Combined REVWORD of the {{q.companies}} companies with five quarters of results {{q.revenue_yoy|rose}} {{q.revenue_yoy}} to "
               "{{q.revenue}} in {{q.label}}.",
    "peer": "Across the companies worth {{g.big}} or more, the median return on equity is {{g.median_roe}}.",
    "profit": "The combined operating margin was {{q.op_margin}} in {{q.label}}, against {{q.op_margin_yago}} a year earlier.",
    "bs": "The median return on equity of the companies worth {{g.big}} or more is {{g.median_roe}}.",
    "val": "The median P/E is {{g.median_pe}} on {{g.date}} across the {{g.with_pe}} companies worth {{g.big}} or more with a profit.",
    "cos": "The largest company is worth {{g.total_value}} together with the rest of the {{g.word}}'s {{g.companies}} companies.",
    "faq": "Answers from FinLit's figures of {{g.date}}.",
    "gloss": "Plain definitions of the terms this report uses.",
    "meth": "Company figures are FinLit data of {{g.date}} for {{g.companies}} companies.",
}
BUILD = {"key": None, "overview": None, "demand": None, "money": _money, "quarter": _quarter, "peer": _peer, "profit": _profit, "bs": _bs,
         "drivers": _drivers, "policy": _policy, "val": _val, "risk": _risk, "watch": _watch, "cos": _cos, "faq": _faq, "gloss": _gloss}


def _aspect_spec(aid: str) -> Tuple[str, str]:
    """(title, what) of an aspect, from the standard's list (task #871's aspect data included)."""
    from ..aspect_meta import NEW_ASPECTS
    spec = aspects_mod.ASPECTS.get(aid) or NEW_ASPECTS.get(aid) or next((lv[aid] for lv in aspects_mod.LEVEL_ASPECTS.values() if aid in lv), None)
    return (spec[1], spec[2]) if spec else (aid, aid)


NO_FIGURE = ("business", "value_chain", "technology")       # aspects a description covers without a figure (aspects.check)


def one_per_aspect(blocks: List[Block]) -> List[Block]:
    """UPGRADE-PLAN L3 (task #862 step c/f): one writer slot per aspect, so each aspect is written, checked, held and recorded on its own and a
    new aspect is a new slot, never a rewrite. Numbered siblings (drivers.1-4, risk.1-5) take one aspect each; any other slot that carried
    several keeps its id, its fallback and the first aspect, and the rest become slots of their own right after it ('<section>.<aspect>'): the
    least words shared out, so the section's floor stays the same, and each slot's most the old slot's most, so a section can only grow."""
    out: List[Block] = []
    numbered = [b.slot for b in blocks if b.slot and re.fullmatch(r"[a-z]+\.\d+", b.slot.id)]
    for b in blocks:
        sl = b.slot
        if sl is None or len(sl.aspects) <= 1:
            out.append(b)
            continue
        if sl in numbered and len(numbered) >= len(sl.aspects):
            for x, aid in zip(numbered, sl.aspects):           # one aspect each to the numbered siblings, in order
                x.aspects = (aid,)
            out.append(b)
            continue
        first, rest = sl.aspects[0], sl.aspects[1:]
        n = len(sl.aspects)
        # the least is shared out (the section's floor stays the same); the most is NOT divided: each aspect may run to the old slot's most, so
        # splitting only ever adds room (the owner, 21 Dec 2026: 5,000 words is a floor, never a cap; depth from more real facts, never padding)
        lo, hi = max(40, sl.words[0] // n), sl.words[1]
        sec = sl.id.split(".")[0]
        t0, w0 = _aspect_spec(first)
        sl.aspects, sl.words = (first,), (lo, hi)
        sl.brief = f"{sl.brief} This paragraph is the part on {t0.lower()}: {w0}; {lo} to {hi} words."
        out.append(b)
        for aid in rest:
            t, what = _aspect_spec(aid)
            out.append(Block(slot=Slot(f"{sec}.{aid}", f"{t}: {what}. {lo} to {hi} words, every figure with its period, from the handles offered.",
                                       (lo, hi), sl.handles, aspects=(aid,))))
    return out


def _owed(level: str, industry: Optional[str], covered: Dict[str, str], slotted: Sequence[str], facts: Dict[str, Any]) -> Dict[str, Tuple[str, str]]:
    """Every applicable aspect that neither a code-filled block covers nor a slot is the place for: no data, with the reason; plus the family's
    not-applicable aspects, with theirs. {aspect: (title, reason)}."""
    want = aspects_mod.applicable(level, industry, STANDARD)
    out: Dict[str, Tuple[str, str]] = {}
    k = facts.get("kpis") or {}
    for aid, spec in want.items():
        if aid in covered or aid in slotted:
            continue
        if aid in ("kpis", "kpi_table"):
            why = f"the companies' own operating figures from their filings: {re.sub(r'[(][^)]*[)]', '', k.get('status') or 'not in the fact file yet').strip()}."
            if k.get("table"):
                why += " The table of each company's KPIs in the balance sheets section gives each blank's reason."
        else:
            why = f"{spec['what']}: from {spec['source']}, which FinLit's data for this report does not hold yet; the fact builder adds it when FinLit holds it."
        out[aid] = (spec["title"], why)
    titles = {**{a: v[1] for a, v in aspects_mod.ASPECTS.items()}, **{a: v[1] for lv in aspects_mod.LEVEL_ASPECTS.values() for a, v in lv.items()}}
    for aid, why in aspects_mod.not_applicable(level, industry).items():
        out[aid] = (titles.get(aid, aid), why)
    return out


_ONE = re.compile(r'(?<![\d,.₹])(<span class="lv" data-lv="([^"]+)">1</span>|1)(\s+)(listed\s+|other\s+)?companies(\'|’)?(?![\w-])')


def _agree(h: str) -> str:
    """A count of one takes the singular: "the 1 companies with five quarters" read on report 235, where one company had five quarters of
    results (#862, 24 Dec 2026). A live count of one is written fixed, so the night's fill can never print "2 company"; the group's own count
    keeps its live mark (task #834's rule), since a one-company group that gains a listing is a new classification and its report is planned
    again."""
    def one(m: "re.Match[str]") -> str:
        num = m.group(1) if (m.group(2) or "").startswith("a:companies:") else "1"
        return f"{num}{m.group(3)}{m.group(4) or ''}company" + ("’s" if m.group(5) else "")
    return _ONE.sub(one, h or "")


def tree_path(doc_id: Optional[str]) -> Optional[str]:
    """The Learn address (tree slug) of a doc, or None for a doc outside the tree. Every deep report's "path" is this address: the page, live
    checks and links open the report there (#862; a hand-built report went to main with "path": null, coordinator 24 Dec 2026)."""
    from .. import tree          # here, not at the top: the tree is not needed to build a skeleton for a synthetic doc
    return (tree.by_id().get(doc_id or "") or {}).get("slug") or None


def skeleton(facts: Dict[str, Any], reg: Optional[Registry] = None, doc_id: Optional[str] = None, level: Optional[str] = None,
             title: Optional[str] = None, path: Optional[str] = None, facts_path: Optional[str] = None) -> Report:
    reg = reg or Registry(facts)
    g = facts.get("group") or {}
    level = level or g.get("level") or "industry"
    w = WORD.get(level, "industry")
    industry = g.get("industry") or facts.get("industry")
    c = Cells(reg)
    covered: Dict[str, str] = {}      # aspect -> section key (evidence kept in ev_text)
    ev_text: Dict[str, str] = {}
    built: Dict[str, List[Block]] = {}
    key_body, ev = _key(facts, reg, c, w)
    built["key"] = [Block(html=key_body)]
    for a_, e in ev.items():
        covered.setdefault(a_, "key")
        ev_text.setdefault(a_, e)
    ob, ev = _overview(facts, reg, c, w, level)
    built["overview"] = ob
    for a_, e in ev.items():
        covered[a_], ev_text[a_] = "overview", e
    built["demand"] = [Block(slot=Slot("demand.read", f"Where demand for the {w} comes from, by segment and end market, with the dated official "
                                       f"figures the pack gives (market size and growth, exports and imports, capacity and its use).", (300, 450),
                                       ("p.", "q.", "g."), aspects=("end_markets", "market_size", "trade", "capacity"))),
                       Block(slot=Slot("demand.rows", "The table rows: measure | latest | period | what it tells you. One row per line, cells "
                                       "split by ' | '; figures and dates only as handles from the pack.", (0, 200), ("p.",)))]
    for key, fn in BUILD.items():
        if fn is None:
            continue
        blocks, ev = fn(facts, reg, c, w)
        built[key] = blocks
        for a_, e in ev.items():
            if a_ in ("quarter",) and covered.get(a_) == "key":
                covered[a_], ev_text[a_] = key, e
            elif a_ not in covered:
                covered[a_], ev_text[a_] = key, e
    built = {k: one_per_aspect(v) for k, v in built.items()}       # L3: one writer slot per aspect
    slotted = sorted({a_ for bl in built.values() for b in bl if b.slot for a_ in b.slot.aspects})
    owed = _owed(level, industry, covered, slotted, facts)
    built["meth"], _ = _meth(facts, reg, c, w, owed)
    sections = []
    for no, (key, t, short, access, mw) in enumerate(SECTIONS, 1):
        lead = Slot(f"{key}.lead", LEADS.get(key, f"One sentence of at most 45 words for the top of the section '{t.format(w=w)}': its single "
                                                  f"most important fact, with its figure and period. Start with the subject (a company, the "
                                                  f"{w}, the quarter), never with 'This section'."), (8, 45), ("g.", "q.", "c.", "r.", "p.", "s."), fallback=LEAD_FALLBACK.get(key, "").replace("REVWORD", "interest earned" if reg.lender else "revenue"))
        sections.append(Section(key, no, t.format(w=w), short, access, mw, lead, built.get(key, [])))
    asp: Dict[str, Dict[str, str]] = {}
    for a_, sec in covered.items():
        asp[a_] = {"status": "covered", "section": sec, "evidence": ev_text[a_]}
    for a_, (_t, why) in owed.items():
        if a_ not in aspects_mod.not_applicable(level, industry):
            asp[a_] = {"status": "no_data", "reason": why}
    did = doc_id or facts.get("doc_id") or ""
    return Report(did, level, title or g.get("name") or facts.get("industry") or "", tree_path(did) or path or facts.get("path"),
                  facts.get("as_of"), facts_path or f"docs/learn-deep/facts/{doc_id or facts.get('doc_id')}.json", sections, asp,
                  quarters=list(_q(facts)))


# ------------------------------------------------------------------------------------------------------------------------------ assembling
def _evidence(rendered: str, aid: str) -> Optional[str]:
    """The evidence phrase of a written slot's aspect: the opening of its first sentence with a figure (any sentence for an aspect a description
    covers), as the audit reads the section (aspects._text), so it is found there word for word."""
    t = aspects_mod._text(rendered)
    for sent in re.split(r"(?<=[.!?])\s+", t):
        if len(sent) >= 12 and (aid in NO_FIGURE or re.search(r"\d", sent)):
            return sent[:80].strip()
    return None


def _slot_aspects(rep: Report, sections: List[Dict[str, Any]], written: Dict[str, str], held: Dict[str, List[str]]) -> Dict[str, Dict[str, str]]:
    """The report's aspects once the slots are written (L3): each slot's aspect covered by its own text when it passed, with that text's
    evidence; owed when the slot was held, with the reason, which the method's 'Not covered here, and why' list then names word for word."""
    asp = dict(rep.aspects)
    owed: List[Tuple[str, str]] = []
    for s in rep.sections:
        for b in [Block(slot=s.lead)] + list(s.blocks):
            if b.slot is None or not b.slot.aspects:
                continue
            for aid in b.slot.aspects:
                if aid in asp and asp[aid].get("status") == "covered":
                    continue                     # a code-filled block already covers it
                ev = _evidence(written[b.slot.id], aid) if b.slot.id in written else None
                if ev:
                    asp[aid] = {"status": "covered", "section": s.key, "evidence": ev}
                    continue
                why = ("not written yet" if held.get(b.slot.id) == ["not written yet"] else
                       f"held by the checks ({'; '.join(held.get(b.slot.id) or ['no sentence with a figure'])[:160]})")
                reason = f"the writer's text for this part is {why}; the section's code-filled tables and figures stand."
                asp[aid] = {"status": "no_data", "reason": reason}
                owed.append((_aspect_spec(aid)[0], reason))
    if owed:
        meth = next((x for x in sections if x["key"] == "meth"), None)
        if meth is not None:
            items = "".join(f"<li><b>{esc(t)}</b> {esc(why)}</li>" for t, why in owed)
            h = meth["body_html"]
            if "<h4>Not covered here, and why</h4><ul>" in h:
                i = h.index("<h4>Not covered here, and why</h4><ul>") + len("<h4>Not covered here, and why</h4><ul>")
                meth["body_html"] = h[:i] + items + h[i:]
            else:
                j = h.rfind(f"<p>{esc(DISCLAIMER)}</p>")
                block = f"<h4>Not covered here, and why</h4><ul>{items}</ul>"
                meth["body_html"] = (h[:j] + block + h[j:]) if j >= 0 else h + block
    return asp



def _rows_html(reg: Registry, text: str, head: Sequence[str], caption: str) -> str:
    rows = []
    for line in (text or "").splitlines():
        cells = [x.strip() for x in line.split("|")]
        if len(cells) != len(head) or not cells[0]:
            continue
        rows.append([reg.render_text(x) for x in cells])
    return table(caption, head, rows) if rows else ""


ROWS = {"demand.rows": (["Measure", "Latest", "Period", "What it tells you"], "Demand: the dated official figures"),
        "policy.rows": (["Measure", "Date", "Who it affects", "Source"], "The rules that matter"),
        "watch.rows": (["Indicator", "Why it matters", "When"], "What to watch and when")}


def render_slot(reg: Registry, slot: Slot, text: str, split: bool = True) -> str:
    if slot.id in ROWS:
        head, cap = ROWS[slot.id]
        return _rows_html(reg, text, head, cap)
    if slot.id.startswith(("drivers.", "risk.")) and slot.id.split(".")[1].isdigit():
        first, _, rest = (text or "").strip().partition("\n")
        return f"<h3>{esc(first.strip().strip('#').strip())}</h3>{reg.render(rest, split)}" if rest.strip() else ""
    if slot.id == "faq.more":
        out = []
        for chunk in re.split(r"\n\s*\n", (text or "").strip()):
            q, _, a = chunk.strip().partition("\n")
            if q.strip() and a.strip():
                out.append(f"<details><summary>{reg.render_text(q.strip())}</summary><p>{reg.render_text(a.strip())}</p></details>")
        return "".join(out)
    return reg.render(text, split)


def assemble(rep: Report, reg: Registry, prose: Optional[Dict[str, str]] = None,
             check: Optional[Any] = None) -> Tuple[Dict[str, Any], Dict[str, List[str]]]:
    """The deep report in the pack's shape (pack.py; the files in data/deep/). `prose` maps slot ids to the writer's text; a slot whose text is
    missing or fails the check keeps its facts-only text and is listed in `held` with the reasons. `check(slot id, text) -> [reasons]` adds the
    brief's own checks (brief.server_check: only the slot's handles, each company's figure in a sentence about it, the direction words)."""
    prose = prose or {}
    held: Dict[str, List[str]] = {}
    written: Dict[str, str] = {}                 # slot id -> its rendered writer text (the evidence of its aspect)

    def one(slot: Slot, split: bool = True) -> str:
        text = prose.get(slot.id)
        if text is None:
            held[slot.id] = ["not written yet"]
        else:
            why = reg.check(text) + (check(slot.id, text) if check else [])
            if not why:
                written[slot.id] = render_slot(reg, slot, text, split)
                return written[slot.id]
            held[slot.id] = why
        fb = slot.fallback
        if fb and not reg.check(fb) and all(reg.has(m.group(1)) for m in re.finditer(r"\{\{\s*([^}|\s]+)", fb)):
            return reg.render(fb, split)
        return ""

    sections = []
    for s in rep.sections:
        lead_html = _agree(one(s.lead, split=False))          # the one-line answer stays one paragraph
        if lead_html.startswith("<p>") and lead_html.endswith("</p>"):
            lead_html = lead_html[3:-4]
        body = _agree("".join(b.html if b.slot is None else one(b.slot) for b in s.blocks))
        sections.append({"no": s.no, "key": s.key, "title": s.title, "short": s.short, "access": s.access, "layer": "quarterly",
                         "lead": lead_html, "body_html": body, "blocks": [], "lenses": list(LENSES[s.key]),
                         "words": len(re.sub(r"<[^>]+>", " ", re.sub(r"<table[\s\S]*?</table>", " ", body)).split())})
    asp = _slot_aspects(rep, sections, written, held)
    for a_ in asp.values():
        if a_.get("evidence"):
            a_["evidence"] = _agree(a_["evidence"])
    path = tree_path(rep.doc_id) or rep.path          # a doc in the tree always carries its tree address, whatever the skeleton was given
    if not path:
        raise ValueError(f"deep report {rep.doc_id!r} has no path: it is not in the Learn tree and the skeleton was given none")
    doc = {"doc_id": rep.doc_id, "path": path, "title": rep.title, "level": rep.level, "view": "full", "eb": EB.get(rep.level, EB["industry"]),
           "sub": rep.sub, "as_of": rep.as_of, "reviewed": None, "facts": rep.facts_path, "type": "full", "questions": [], "sections": sections,
           "standard": STANDARD, "aspects": asp, "writer": {"by": "a3-auto", "held": sorted(held)},
           # task #862 (the 90-day guard): the period the figures are of and the day the report was written, both shown, never one for the other
           "data_period": {"prices": rep.as_of, "quarter": quarter_label((rep.quarters or [None])[-1]) if rep.quarters else None},
           "written": date.today().isoformat()}
    return doc, held
