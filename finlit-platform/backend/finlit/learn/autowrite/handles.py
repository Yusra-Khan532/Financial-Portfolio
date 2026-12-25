"""Task #862 (A3-auto): the figures a writer may use, each one traced to the fact file.

A writer (our own open model, plan F6) never types a number. Where its prose needs a figure it writes a handle, `{{c.MARUTI.pe}}`, and code fills
it from the fact file. So a figure in the prose is always the fact file's own, written the way the code-filled tables write it, and a figure that
moves with share prices carries its live mark (plan A5, `learn/figures.py`) so the nightly figures keep it current.

    reg = Registry(facts)
    reg.catalogue(["g.", "q."])              -> [(id, text, meaning)] the handles a slot offers its writer
    reg.check(prose)                         -> [errors]: a digit outside a handle, an unknown handle, an advice word, a bad filter
    reg.render(prose)                        -> HTML paragraphs with every handle filled

Handles and their filters:
    {{id}}           the figure as written: "₹4,31,287 Cr", "22.2×", "19.8%". A level keeps its sign (a loss is "−₹1,234 Cr"); a change
                     (growth, a return) is written without its sign, so the words around it say which way
    {{id|signed}}    a change with its sign: "+30.5%", "−88.1%"
    {{id|rose}}      the word that follows a change's sign: rose/fell; also |up (up/down), |grew (grew/fell), |higher (higher/lower),
                     |widened (widened/narrowed), |gain (gain/loss), |above (above/below), |rise (rise/fall)
    {{id|fixed}}     a live figure written as of the fact file's day, never moved by the nightly figures

A sentence that ranks companies on a price-moved figure ("the highest", "runs from") would turn false as prices move (STANDARD.md, "Live
figures"): its live figures are written fixed and the sentence says the day it is of, "(prices of 17 Dec 2026)", as scripts/deep_report_live.py
does for a hand-written report.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .. import checks, figures, measures, sources

HANDLE = re.compile(r"\{\{\s*([A-Za-z0-9_.&\-/]+?)\s*(?:\|\s*([a-z]+)\s*)?\}\}")
WORDS: Dict[str, Tuple[str, str]] = {"rose": ("rose", "fell"), "up": ("up", "down"), "grew": ("grew", "fell"), "higher": ("higher", "lower"),
                                     "widened": ("widened", "narrowed"), "gain": ("gain", "loss"), "above": ("above", "below"),
                                     "rise": ("rise", "fall")}
FILTERS = set(WORDS) | {"signed", "fixed"}
# scripts/deep_report_live.py FREEZE and COMPARE (a test keeps them the same): a sentence that ranks or compares companies on a price-moved figure
FREEZE = re.compile(r"\b(?:highest|lowest|cheapest|dearest|most expensive|least expensive|runs? from|ranges? from|range from|"
                    r"below (?:its|their) book|above (?:its|their) book|is the largest (?:by value )?at|\d+(?:st|nd|rd|th)-largest [^.]{0,20}at|"
                    r"steepest|smallest fall|largest fall|run down to)\b", re.I)
COMPARE = re.compile(r"\b(highest|lowest|largest|smallest|biggest|most|least|fastest|slowest|cheapest|dearest|only|second|third|top|bottom|"
                     r"below (?:their |its )?book|above (?:their |its )?book|more than|less than|half|twice|double|range|runs from|led by|"
                     r"in order|ahead of|behind|premium|discount)\b", re.I)
def _esc(t: str) -> str:
    """Text as HTML, escaped once: a name or a writer's text that arrives already escaped ("&amp;") is read back first, so the page never
    shows a literal entity (AI-CONTENT, 24 Dec 2026: the refineries report showed "Mangalore Refinery &amp;amp; Petrochemicals")."""
    return html.escape(html.unescape(t or ""), quote=False)


_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"      # as scripts/deep_report_audit.py's MONTH
# STANDARD.md "Valuation in context" and the working rules: describe, never advise (checks.CALLS covers the calls themselves)
JUDGE = re.compile(r"\b(cheap(?:er|est)?|expensive|attractive(?:ly)?|undervalued|overvalued|bargain|multibagger|top picks?|must[- ]own|"
                   r"best (?:stock|share|company|bet|buy)s?|target(?:s|ed)?|recommend(?:s|ed|ation)?|"
                   # 23 Dec 2026 (the CPU dry run wrote "reasonable returns", "robust"): verdicts, not figures (STANDARD.md, no rating words);
                   # words the standard itself uses to describe (strong or weak quarters, a stable share) stay allowed
                   r"reasonabl[ey]|healthy|robust|solid|impressive(?:ly)?|stellar|remarkabl[ey]|excellent|un-?favou?rabl[ey]|favou?rabl[ey]|"
                   r"concerning|worrying|disappointing|encouraging|promising)\b", re.I)
QMONTHS = {"Mar": "Jan–Mar", "Jun": "Apr–Jun", "Sep": "Jul–Sep", "Dec": "Oct–Dec"}
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
# a figure in the pack text (the team's analyst-written pack v44, which the fact file carries): a date first, else a number with its unit
PACK_FIG = re.compile(r"\b\d{1,2}\s" + MONTH + r"\s(?:19|20)\d\d\b|\b" + MONTH + r"\s(?:19|20)\d\d\b|\bFY\s?\d{2}(?:\d{2})?(?:[-–/]\d{2})?\b|"
                      r"(?<![\w.])[−\-+]?(?:₹\s?)?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|×|x\b|lakh crore|lakh|crore|Cr\b|bn\b|billion|mn\b|million|"
                      r"pp\b|bps\b|basis points|times\b|MW\b|GW\b|GWh\b|tonnes?\b|mt\b|MT\b))?(?:[a-z]+\b)?")


def quarter_label(q: Optional[str]) -> str:
    """'Sep 2026' -> 'Jul–Sep 2026' (the fact file names a quarter by its last month)."""
    m = re.match(r"^([A-Z][a-z]{2}) (\d{4})$", q or "")
    return f"{QMONTHS.get(m.group(1), m.group(1))} {m.group(2)}" if m else str(q or "")


def short_name(name: str) -> str:
    n = re.sub(r"\s+(?:Ltd\.?|Limited)$", "", (name or "").strip(), flags=re.I)
    return re.sub(r"^The\s+", "", n, flags=re.I)


def num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def inr(v: float, dec: int = 0) -> str:
    """Indian grouping with the sign: −1,234 (scripts/deep_report_facts.inr)."""
    return ("−" if v < 0 and round(abs(v), dec) else "") + figures.inr(v, dec)


def _signed(body: str, v: float) -> str:
    return body if not v or body.strip("0.%×") == "" else ("−" if v < 0 else "+") + body


@dataclass
class Handle:
    id: str
    value: Optional[float]          # the signed value (None for a word or a label)
    text: str                       # as written, plain text
    meaning: str
    kind: str = "level"             # level | change | label
    mark: Optional[str] = None      # the live figure key when the figure moves with share prices
    fmt_prefix: str = ""            # around the marked number: "₹" ... " Cr"
    fmt_suffix: str = ""
    body: str = ""                  # the marked number alone
    src: Optional[Dict[str, Any]] = None   # the document the figure is printed in (learn/sources.py, task #890): linked to its page
    alone: bool = False             # a KPI each company prints on its own basis: never ranked or compared across companies (#887)

    def html(self, flt: Optional[str] = None, freeze: bool = False) -> str:
        """The figure as HTML; a figure with a source is wrapped with it (a link to the document's page, else its name and date), a word
        filter never is (it writes a word, not the figure)."""
        out = self._html(flt, freeze)
        return sources.mark(out, self.src) if self.src and flt not in WORDS else out

    def _html(self, flt: Optional[str] = None, freeze: bool = False) -> str:
        if flt in WORDS:
            words = WORDS[flt]
            if self.value is None:
                raise ValueError(f"{self.id} has no sign for |{flt}")
            word = words[0] if self.value > 0 else words[1]
            if self.mark and not freeze and self.mark.split(":")[0] in ("c", "a"):
                key = "w:" + ":".join(self.mark.split(":")[:-1]) + ":" + "/".join(words)
                if figures.check_key(key):
                    return f'<span class="lv" data-lv="{html.escape(key, quote=True)}">{word}</span>'
            return word
        if flt == "signed":
            if self.kind != "change" or self.value is None:
                raise ValueError(f"{self.id} is not a change; |signed applies to growth and returns")
            if self.mark and not freeze:
                key = self.mark if self.mark.endswith("s") else self.mark + "s"
                body = figures.written(self.value, key.split(":")[-1])
                if figures.check_key(key):
                    return (f'{html.escape(self.fmt_prefix)}<span class="lv" data-lv="{html.escape(key, quote=True)}">{html.escape(body)}</span>'
                            f'{html.escape(self.fmt_suffix)}')
            return html.escape(_signed(self.text, self.value))
        if self.mark and not freeze and flt != "fixed":
            return (f'{html.escape(self.fmt_prefix)}<span class="lv" data-lv="{html.escape(self.mark, quote=True)}">{_esc(self.body)}</span>'
                    f'{html.escape(self.fmt_suffix)}')
        return _esc(self.text)


KIND_OF = {"Results filing": "results", "Investor presentation": "presentation", "Call transcript": "call", "Annual report": "annual_report"}


def kpi_src(name: str, v: Dict[str, Any]) -> Dict[str, Any]:
    """A KPI's source in learn/sources.py's shape, from the registry's document (kind, filed, page, link); sources.check refuses one that
    would mislead, and the figure is then written unmarked."""
    d = v.get("document") or {}
    kind = d.get("kind") or "filing"
    return {"doc": f"{name}, {kind.lower()} for {v.get('period') or 'the quarter'}", "url": d.get("link"), "page": d.get("page"),
            "date": str(d.get("filed") or "")[:10], "kind": KIND_OF.get(kind, "filing")}


PARA_WORDS = 70                                         # the longest written paragraph, in words (the Quick view's openings, task #890)


def split_long(para: str, most: int = PARA_WORDS) -> List[str]:
    """One paragraph as paragraphs of at most `most` words each, cut only at a sentence break (a handle's dots never end a sentence; a single
    longer sentence stays whole)."""
    if len(para.split()) <= most:
        return [para]
    found = list(HANDLE.finditer(para))
    tmp, last = "", 0
    for k, m in enumerate(found):
        tmp += para[last:m.start()] + f"\x00{k}\x00"
        last = m.end()
    tmp += para[last:]
    sents = [x for x in re.findall(r"(?:[^.!?]|[.!?](?=\d))+(?:[.!?]+(?!\d)|$)", tmp) if x.strip()] or [tmp]
    out: List[str] = []
    cur: List[str] = []
    n = 0
    for sent in sents:
        w = len(sent.split())
        if cur and n + w > most:
            out.append(" ".join(cur))
            cur, n = [], 0
        cur.append(sent.strip())
        n += w
    if cur:
        out.append(" ".join(cur))
    back = lambda t: re.sub(r"\x00(\d+)\x00", lambda m: found[int(m.group(1))].group(0), t)   # noqa: E731
    return [back(c) for c in out]


@dataclass
class Registry:
    facts: Dict[str, Any]
    handles: Dict[str, Handle] = field(default_factory=dict)

    def __post_init__(self) -> None:
        f = self.facts
        rows = f.get("companies") or []
        self.figs = {"as_of": f.get("as_of"), "group": figures.group_of(rows), "companies": figures.companies_of(rows)}
        self.day = figures.day(f.get("as_of"))
        self.lender = measures.is_lender(f.get("industry") or "") or bool((f.get("measures") or {}).get("lender"))
        self._group()
        self._quarter()
        self._split()
        for c in rows:
            self._company(c)
        for r in f.get("results_top") or []:
            self._results(r)
        self._kpis()
        self._pack()

    # ------------------------------------------------------------------------------------------------------------------ adding handles
    def add(self, h: Handle) -> Handle:
        self.handles[h.id] = h
        return h

    def _fig(self, hid: str, v: Any, meaning: str, unit: str, dec: int = 1, kind: str = "level", mark: Optional[str] = None,
             text: Optional[str] = None) -> Optional[Handle]:
        """A figure handle. `unit`: 'cr' (₹ … Cr), 'pct', 'x' (×), 'ratio', 'count'. A live `mark` is kept only when the night's fill writes the
        fact file's own figure exactly (figures.text_for), so the audit's live check and its number check both hold."""
        x = num(v)
        if x is None:
            return None
        body = text if text is not None else (inr(abs(x) if kind == "change" else x, dec) if unit == "cr" else
                                              f"{(abs(x) if kind == 'change' else x):.{dec}f}" if unit != "count" else str(int(round(x))))
        if unit != "cr" and unit != "count" and kind != "change" and x < 0:
            body = "−" + body.lstrip("-")
        pre, suf = {"cr": ("₹", " Cr"), "pct": ("", "%"), "x": ("", "×")}.get(unit, ("", ""))
        if unit == "cr" and body.startswith("−"):
            pre, body = "−₹", body[1:]
        live = None
        if mark:
            # a count is a whole number: its live key has no decimals (a:companies:0 writes "3"; a:companies:1 wrote "3.0", which never matched
            # the printed "3", so every count lost its live mark and stood bare in the report, #862 / #834, 24 Dec 2026)
            key = f"{mark}:{0 if unit == 'count' else dec}{'g' if unit == 'cr' else ''}"
            try:
                now = figures.text_for(key, self.figs)
            except (ValueError, KeyError, TypeError):
                now = None
            if figures.check_key(key) and now is not None and now == body.lstrip("−") and (x >= 0 or kind == "change"):
                live = key
        return self.add(Handle(hid, x, pre + body + suf, meaning, kind, live, pre, suf, body))

    def _label(self, hid: str, text: Any, meaning: str) -> Optional[Handle]:
        if text in (None, ""):
            return None
        return self.add(Handle(hid, None, str(text), meaning, "label"))

    # ------------------------------------------------------------------------------------------------------------------ the fact file
    def _group(self) -> None:
        a = self.facts.get("aggregate") or {}
        g = self.facts.get("group") or {}
        word = g.get("word") or "industry"
        self.add(Handle("g.date", None, self.day, "the date the market figures are of", "label", "d", body=self.day))
        self._label("g.name", g.get("name") or self.facts.get("industry"), f"the {word}'s name")
        self._label("g.word", word, "what the group is called: macro sector, sector, industry or sub-industry")
        scope = "companies worth ₹100 Cr or more"
        if "₹100 Cr" in (a.get("scope") or ""):         # the fact file's own words for the size line its medians and counts use
            self.add(Handle("g.big", 100.0, "₹100 Cr", "the size line the medians and rose/fell counts use: companies worth this or more", "label"))
        F = self._fig
        F("g.companies", a.get("companies"), f"listed companies in the {word}", "count", mark="a:companies")
        F("g.companies_100cr", a.get("companies_100cr_plus"), f"companies worth ₹100 Cr or more (the medians cover these)", "count",
          mark="a:companies_100cr_plus")
        F("g.total_value", a.get("total_value_cr"), f"combined market value of the {word}", "cr", 0, mark="a:total_value_cr",
          text=a.get("total_value_text"))
        F("g.top5", a.get("top5_share_pct"), "share of the combined value held by the five largest", "pct", mark="a:top5_share_pct")
        F("g.top10", a.get("top10_share_pct"), "share of the combined value held by the ten largest", "pct", mark="a:top10_share_pct")
        F("g.median_pe", a.get("median_pe_ttm"), f"median P/E (last four quarters' profit) of the {scope} with a profit", "x",
          mark="a:median_pe_ttm")
        F("g.with_pe", a.get("with_pe_ttm"), "companies the median P/E covers", "count", mark="a:with_pe_ttm")
        F("g.median_pb", a.get("median_pb"), f"median price to book of the {scope}", "x", mark="a:median_pb")
        F("g.median_roe", a.get("median_roe"), f"median return on equity of the {scope}", "pct")
        F("g.median_roce", a.get("median_roce"), f"median return on capital employed of the {scope}", "pct")
        F("g.median_op_margin", a.get("median_operating_margin"), f"median operating margin of the {scope}", "pct")
        F("g.median_sales_5y", a.get("median_sales_cagr"), f"median five-year sales growth a year of the {scope}", "pct", kind="change")
        F("g.median_profit_5y", a.get("median_profit_cagr"), f"median five-year profit growth a year of the {scope}", "pct", kind="change")
        F("g.median_ret_1y", a.get("median_return_1y"), f"median one-year share price return of the {scope}", "pct", kind="change",
          mark="a:median_return_1y")
        F("g.median_div_yield", a.get("median_dividend_yield"), f"median dividend yield of the {scope}", "pct", mark="a:median_dividend_yield")
        F("g.median_debt_equity", a.get("median_debt_to_equity"), f"median debt to equity of the {scope}", "ratio", 1)
        F("g.rose_1y", a.get("rose_1y"), "companies whose shares rose over the year", "count", mark="a:rose_1y")
        F("g.fell_1y", a.get("fell_1y"), "companies whose shares fell over the year", "count", mark="a:fell_1y")
        F("g.with_ret_1y", a.get("with_return_1y"), "companies with a one-year return", "count", mark="a:with_return_1y")
        F("g.q_grew", a.get("quarter_profit_grew"), "companies whose latest-quarter net profit grew on a year earlier", "count")
        F("g.q_fell", a.get("quarter_profit_fell"), "companies whose latest-quarter net profit fell on a year earlier", "count")
        F("g.q_in_loss", a.get("quarter_in_loss"), "companies with a net loss in the latest quarter", "count")

    def _quarter(self) -> None:
        qs = (self.facts.get("aggregate") or {}).get("quarter_sums") or {}
        qp = qs.get("quarters") or []
        if len(qp) < 5:
            return
        word = (self.facts.get("group") or {}).get("word") or "industry"
        n = qs.get("companies")
        self._label("q.label", quarter_label(qp[-1]), "the latest quarter")
        self._label("q.label_yago", quarter_label(qp[0]), "the same quarter a year earlier")
        self._label("q.label_qago", quarter_label(qp[-2]), "the quarter before")
        rev = "interest earned" if self.lender else "revenue"
        F = self._fig
        F("q.companies", n, "companies the quarter's sums add up (five quarters of results)", "count")
        for i, tag in ((-1, ""), (0, "_yago"), (-2, "_qago")):
            F(f"q.revenue{tag}", (qs.get("revenue") or [None] * 5)[i], f"combined {rev} of the {n} companies, {quarter_label(qp[i])}", "cr", 0,
              text=(qs.get("revenue_text") or [None] * 5)[i])
            F(f"q.net_profit{tag}", (qs.get("net_profit") or [None] * 5)[i],
              f"combined net profit {measures.BASIS_NET_PROFIT}, {quarter_label(qp[i])}", "cr", 0, text=(qs.get("net_profit_text") or [None] * 5)[i])
            if qs.get("op_margin_pct"):
                F(f"q.op_margin{tag}", qs["op_margin_pct"][i], f"combined operating margin, {quarter_label(qp[i])}", "pct")
            if qs.get("total_income"):
                F(f"q.total_income{tag}", qs["total_income"][i], f"combined total income, {quarter_label(qp[i])}", "cr", 0,
                  text=(qs.get("total_income_text") or [None] * 5)[i])
        F("q.revenue_yoy", qs.get("revenue_yoy_pct"), f"change in combined {rev} on a year earlier", "pct", kind="change")
        F("q.revenue_qoq", qs.get("revenue_qoq_pct"), f"change in combined {rev} on the quarter before", "pct", kind="change")
        F("q.net_profit_yoy", qs.get("net_profit_yoy_pct"), "change in combined net profit on a year earlier", "pct", kind="change")
        F("q.net_profit_qoq", qs.get("net_profit_qoq_pct"), "change in combined net profit on the quarter before", "pct", kind="change")
        F("q.total_income_yoy", qs.get("total_income_yoy_pct"), "change in combined total income on a year earlier", "pct", kind="change")

    def _split(self) -> None:
        sp = (self.facts.get("aggregate") or {}).get("split") or {}
        for i, r in enumerate(sp.get("rows") or [], 1):
            self._label(f"s.{i}.label", r.get("label"), "a part of the group (the split's row)")
            self._fig(f"s.{i}.companies", r.get("companies"), f"listed companies in {r.get('label')}", "count")
            self._fig(f"s.{i}.value", r.get("value_cr"), f"combined market value of {r.get('label')}", "cr", 0, text=r.get("value_text"))
            self._fig(f"s.{i}.share", r.get("share_of_value_pct"), f"{r.get('label')}'s share of the group's value", "pct")
            self._fig(f"s.{i}.median_pe", r.get("median_pe_ttm"), f"median P/E of {r.get('label')}", "x")

    def _company(self, c: Dict[str, Any]) -> None:
        s = c.get("symbol")
        if not s:
            return
        nm = short_name(c.get("name") or s)
        p = f"c.{s}."
        self._label(p + "name", nm, "the company's name")
        self._label(p + "basic_industry", c.get("basic_industry") or c.get("sector"), f"{nm}'s basic industry (NSE)")
        F = self._fig
        F(p + "value", c.get("market_cap"), f"{nm}'s market value", "cr", 0, mark=f"c:{s}:market_cap", text=c.get("market_cap_text"))
        F(p + "share", c.get("share_of_value_pct"), f"{nm}'s share of the group's value", "pct", mark=f"c:{s}:share_of_value_pct")
        F(p + "pe", c.get("pe_ttm"), f"{nm}'s P/E (market value over the last four quarters' profit {measures.BASIS_NET_PROFIT})", "x",
          mark=f"c:{s}:pe_ttm")
        F(p + "pb", c.get("pb"), f"{nm}'s price to book", "x", 2, mark=f"c:{s}:pb")
        F(p + "roe", c.get("roe"), f"{nm}'s return on equity", "pct")
        F(p + "roce", c.get("roce"), f"{nm}'s return on capital employed", "pct")
        F(p + "op_margin", c.get("operating_margin"), f"{nm}'s operating margin (the year)", "pct")
        F(p + "sales_5y", c.get("sales_cagr"), f"{nm}'s five-year sales growth a year", "pct", kind="change")
        F(p + "profit_5y", c.get("profit_cagr"), f"{nm}'s five-year profit growth a year", "pct", kind="change")
        F(p + "ret_1y", c.get("return_1y"), f"{nm}'s one-year share price return", "pct", kind="change", mark=f"c:{s}:return_1y")
        F(p + "ret_6m", c.get("ret_6m"), f"{nm}'s six-month share price return", "pct", kind="change", mark=f"c:{s}:ret_6m")
        F(p + "ret_3m", c.get("ret_3m"), f"{nm}'s three-month share price return", "pct", kind="change", mark=f"c:{s}:ret_3m")
        F(p + "from_high", c.get("pct_from_high"), f"how far {nm}'s share price is below its 52-week high", "pct", mark=f"c:{s}:pct_from_high")
        F(p + "div_yield", c.get("dividend_yield"), f"{nm}'s dividend yield", "pct", 2, mark=f"c:{s}:dividend_yield")
        F(p + "debt_equity", c.get("debt_to_equity"), f"{nm}'s debt to equity", "ratio", 2)

    def _kpis(self) -> None:
        """k.<SYMBOL>.<kpi>: each company's own KPI as its filing prints it (the Industry KPI registry, task #887, and the KPI reader of
        task #763), newest quarter, with the document and page it is printed in as its source. A KPI not filed has no handle (its blank and
        reason stay in the code-filled table)."""
        k = self.facts.get("kpis") or {}
        names = {c.get("symbol"): short_name(c.get("name") or c.get("symbol") or "") for c in self.facts.get("companies") or []}
        own = {x.get("id") for x in k.get("registry") or [] if x.get("comparableAcrossCompanies") is False}
        for co in k.get("companies") or []:
            s = co.get("symbol")
            if not s:
                continue
            nm = names.get(s) or s
            for kid, v in (co.get("values") or {}).items():
                if v.get("source") != "filing" or num(v.get("value")) is None or not v.get("asPrinted"):
                    continue
                d = v.get("document") or {}
                kind = d.get("kind") or "filing"
                h = self.add(Handle(f"k.{s}.{kid}", num(v["value"]), str(v["asPrinted"]),
                                    f"{nm}'s {v.get('label') or kid}, {v.get('period') or 'latest quarter'}, as printed in its {kind.lower()}"
                                    + (f" ({v['basis']})" if v.get("basis") else ""), "level"))
                # the figure's source must be the document it is printed in (sources.matched: the cell's own src, A13 #1975, only when its file
                # is the document's file and both pass the check; otherwise unmarked, never linked to another page)
                h.src = sources.matched(v.get("src"), d.get("link"), kpi_src(nm, v))
                if kid in own:
                    h.alone = True
                    h.meaning += "; printed on its own basis, so read against its own past, never against another company's"

    def _results(self, r: Dict[str, Any]) -> None:
        s = r.get("symbol")
        qp = r.get("quarters") or []
        if not s or len(qp) < 2:
            return
        nm = short_name(r.get("name") or s)
        lender = bool(r.get("lender")) or self.lender
        rev = "interest earned" if lender else "revenue"
        p = f"r.{s}."
        self._label(p + "quarter", quarter_label(qp[-1]), f"{nm}'s latest quarter")
        self._label(p + "quarter_yago", quarter_label(qp[0]) if len(qp) >= 5 else None, f"{nm}'s same quarter a year earlier")
        F = self._fig

        def at(k: str, i: int) -> Any:
            xs = r.get(k) or []
            return xs[i] if -len(xs) <= i < len(xs) else None

        for i, tag in ((-1, ""), (0, "_yago")):
            if tag and len(qp) < 5:
                continue
            ql = quarter_label(qp[i])
            F(p + "revenue" + tag, at("revenue", i), f"{nm}'s {rev}, {ql}", "cr", 0, text=at("revenue_text", i))
            F(p + "op_profit" + tag, at("operating_profit", i), f"{nm}'s operating profit, {ql}", "cr", 0)
            F(p + "op_margin" + tag, at("op_margin_pct", i), f"{nm}'s operating margin, {ql}", "pct")
            F(p + "net_profit" + tag, at("net_profit", i), f"{nm}'s net profit {measures.BASIS_NET_PROFIT}, {ql}", "cr", 0,
              text=at("net_profit_text", i))
            F(p + "other_income" + tag, at("other_income", i), f"{nm}'s other income, {ql}", "cr", 0, text=at("other_income_text", i))
            F(p + "total_income" + tag, at("total_income", i), f"{nm}'s total income, {ql}", "cr", 0, text=at("total_income_text", i))
        F(p + "op_margin_qago", at("op_margin_pct", -2), f"{nm}'s operating margin, {quarter_label(qp[-2])}", "pct")
        F(p + "revenue_yoy", r.get("revenue_yoy_pct"), f"change in {nm}'s {rev} on a year earlier", "pct", kind="change")
        F(p + "revenue_qoq", r.get("revenue_qoq_pct"), f"change in {nm}'s {rev} on the quarter before", "pct", kind="change")
        F(p + "net_profit_yoy", r.get("net_profit_yoy_pct"), f"change in {nm}'s net profit on a year earlier", "pct", kind="change")
        F(p + "total_income_yoy", r.get("total_income_yoy_pct"), f"change in {nm}'s total income on a year earlier", "pct", kind="change")
        ys = r.get("years") or []
        if ys:
            self._label(p + "fy", ys[-1], "the last financial year")
            self._label(p + "fy_first", ys[0], "the first of the five financial years")
            F(p + "revenue_fy", (r.get("revenue_yearly") or [None])[-1], f"{nm}'s {rev}, {ys[-1]}", "cr", 0)
            F(p + "revenue_fy_first", (r.get("revenue_yearly") or [None])[0], f"{nm}'s {rev}, {ys[0]}", "cr", 0)
            F(p + "net_profit_fy", (r.get("net_profit_yearly") or [None])[-1], f"{nm}'s net profit, {ys[-1]}", "cr", 0)
            F(p + "revenue_cagr_4y", r.get("revenue_cagr_4y_pct"), f"{nm}'s {rev} growth a year over four years to {ys[-1]}", "pct",
              kind="change")

    def _pack(self) -> None:
        """Every figure of the team's pack text (dated official figures and the companies' own statements), as written there."""
        pk = self.facts.get("pack") or {}
        for view in ("quick", "full"):
            for s in (pk.get(view) or {}).get("sections") or []:
                t = re.sub(r"\s+", " ", f"{s.get('lead') or ''} {s.get('text') or ''}").strip()
                for n, m in enumerate(PACK_FIG.finditer(t), 1):
                    tok = m.group(0).strip()
                    if not re.search(r"\d", tok):
                        continue
                    ctx = t[max(0, m.start() - 90):m.end() + 60]
                    hid = f"p.{view}.{s.get('key')}.{n}"
                    self.add(Handle(hid, None, tok, f"from the team's pack ({s.get('title')}): …{ctx}…", "label"))

    # ------------------------------------------------------------------------------------------------------------------ using them
    def catalogue(self, prefixes: Iterable[str]) -> List[Tuple[str, str, str]]:
        """(id, text, meaning) of every handle whose id starts with one of the prefixes: the list a slot's brief offers its writer."""
        pre = tuple(prefixes)
        return [(h.id, h.text, h.meaning) for h in self.handles.values() if h.id.startswith(pre)]

    def check(self, prose: str) -> List[str]:
        """Why a writer's prose cannot be used: a digit outside a handle (it could be an invented number), an unknown handle or filter, a filter
        the figure cannot take, a call or a judgement word, or markup (the writer writes plain text; code makes the HTML)."""
        out: List[str] = []
        for m in HANDLE.finditer(prose or ""):
            hid, flt = m.group(1), m.group(2)
            h = self.handles.get(hid)
            if h is None:
                out.append(f"unknown handle {{{{{hid}}}}}")
                continue
            if flt and flt not in FILTERS:
                out.append(f"unknown filter |{flt} on {hid}")
            elif flt in WORDS and h.value is None:
                out.append(f"{hid} has no sign for |{flt}")
            elif flt == "signed" and h.kind != "change":
                out.append(f"|signed on {hid}, which is not a change")
        bare = HANDLE.sub(" ", prose or "")
        from ...world.offload.deep_writer import bare_figures       # one rule on the runner and here: names with a digit, the labels' years
        labels = [h.text for h in self.handles.values() if h.kind == "label"]
        for tok in bare_figures(prose or "", labels):
            out.append(f"a figure typed by the writer, not a handle: {tok!r}")
        if "{{" in bare or "}}" in bare:
            out.append("a broken handle (unmatched braces)")
        if re.search(r"<[a-zA-Z/][^>]*>", bare):
            out.append("markup in the prose (the writer writes plain text)")
        out += [f"{i.rule}: {i.what}" for i in checks.check_words("prose", bare)]
        out += [f"judgement word: {m.group(0)!r} (describe, never advise)" for m in JUDGE.finditer(bare)]
        if not any(o.startswith(("unknown handle", "unknown filter", "|signed on")) or "has no sign" in o for o in out):
            from ...ask.consistency import unchanged_mismatch     # one rule with the answer check (#862, 24 Dec 2026: AI-CONTENT's scan)
            shown = html.unescape(re.sub(r"<[^>]+>", "", self.render_text(re.sub(r"\n\s*\n", " ", prose or ""))))
            out += [f"says unchanged (flat, steady, held) of two different figures: {pair}" for pair in unchanged_mismatch(shown)]
        return out

    def render_text(self, prose: str) -> str:
        """One paragraph of prose with its handles filled (no <p>). Live figures in a ranking or comparing sentence are written fixed and the
        sentence says the day it is of."""
        found = list(HANDLE.finditer(prose or ""))
        tmp, k = "", 0
        last = 0
        for m in found:                       # each handle as \x00<n>\x00, so the dots inside an id never end a sentence
            tmp += (prose or "")[last:m.start()] + f"\x00{k}\x00"
            k, last = k + 1, m.end()
        tmp += (prose or "")[last:]
        out = []
        for sent in re.findall(r"(?:[^.!?]|[.!?](?=\d))+(?:[.!?]+(?!\d)|$)", tmp) or [tmp]:
            words = re.sub(r"\x00\d+\x00", "x", sent)
            freeze = bool(FREEZE.search(words) or COMPARE.search(words))
            froze = False
            parts = []
            for piece in re.split(r"(\x00\d+\x00)", sent):
                if not (piece.startswith("\x00") and piece.endswith("\x00") and len(piece) > 2):
                    parts.append(_esc(piece))
                    continue
                m = found[int(piece.strip("\x00"))]
                h = self.handles[m.group(1)]
                if freeze and h.mark and h.mark != "d":
                    froze = True
                parts.append(_esc(h.text) if (freeze and h.mark == "d") else
                             h.html(m.group(2), freeze=freeze or (m.group(2) == "fixed")))
            s = "".join(parts)
            if froze and self.day not in html.unescape(re.sub(r"<[^>]+>", "", s)):
                s = re.sub(r"([.!?]?)(\s*)$", f" (prices of {self.day})" + r"\1\2", s, count=1)
            elif self.bare_group_count(s):
                s = re.sub(r"([.!?]?)(\s*)$", f" (FinLit's data of {self.day})" + r"\1\2", s, count=1)
            out.append(s)
        return "".join(out).strip()

    def bare_group_count(self, sentence_html: str) -> bool:
        """True when a written sentence prints the group's own count of listed companies (followed by "companies" or the group's noun) neither
        as its live mark nor dated: the count moves when a listing stops trading, so the sentence is dated instead (task #834's rule, the
        audit's bare_counts, which A3-odd makes an error; #862, 24 Dec 2026). A count of a part that happens to equal the group's is dated too:
        the reader cannot tell them apart."""
        g = self.handles.get("g.companies")
        if not g or not g.value:
            return False
        plain = html.unescape(re.sub(r'<span class="lv" data-lv="(?!d")[^"]+">[^<]*</span>', "LIVE", sentence_html))
        plain = re.sub(r"<[^>]+>", "", plain)
        n = int(g.value)
        if not re.search(r"(?<![\d,.₹])(?:" + re.escape(f"{n:,}") + "|" + re.escape(str(n)) + r")(?![\d,.])(?!\s+of\b)\s+(?:listed\s+)?"
                         r"(?:[a-z&-]+\s+){0,3}?(?:compan(?:y|ies)|banks?|lenders?|makers?|insurers?|exchanges?)\b"
                         r"(?!\s+(?:worth|with|that|whose|in\s+the\s+quarter))", plain, re.I):
            return False
        return not re.search(r"\b(?:data|prices|figures) of\b|\bon \d{1,2} " + _MONTH + r"\b|\b\d{1,2} " + _MONTH + r" \d{4}\b", plain, re.I)

    def render(self, prose: str, split: bool = True) -> str:
        """Prose (paragraphs split by a blank line) as HTML paragraphs. A paragraph longer than PARA_WORDS is split again at its sentence
        breaks (split=False keeps it whole, for a one-line answer): the Quick view shows each section's opening paragraphs only, so a long
        opening paragraph would push it past its 8-12 minutes (task #890, tests/test_report_quickview_890.py)."""
        paras = [p.strip() for p in re.split(r"\n\s*\n", prose or "") if p.strip()]
        if split:
            paras = [c for p in paras for c in split_long(p)]
        return "".join(f"<p>{self.render_text(p)}</p>" for p in paras)

    def fill(self, hid: str, flt: Optional[str] = None) -> str:
        """One handle's HTML, for the code-filled tables and lists."""
        return self.handles[hid].html(flt)

    def has(self, hid: str) -> bool:
        return hid in self.handles
