"""Task #764 (plan A5): mark the price-moved figures of a deep report as live figures (finlit/learn/figures.py).

    python scripts/deep_report_live.py <report.json> [--facts <facts.json>] [--write] [--report <out.txt>]

For every number in the report's HTML (leads, sections, blocks) it looks for the figure it is, in the fact file the report names:
  - in a table row: the row's company (its link or its name in the first cell) and the column's measure (P/E, P/B, market value, return ...);
  - in prose: the companies the sentence names (links and names), else the company the section is describing (the numbered company in
    "Companies"), and the group (the fact file's aggregate).
A number is marked only when exactly one price-moved figure (figures.COMPANY / figures.GROUP) writes it, with a matching unit, and no other figure
of the same companies (ROE, growth, results) writes the same text; a return written without a sign takes its direction word (rose/fell, up/down)
as a word mark. The date the figures are of ("17 Dec 2026") is marked in the sentences that hold a marked figure or name the valuation.

What it cannot decide it lists for a person (--report): a number that one price-moved figure and another figure both write, a return with no
direction word, and a sentence that compares price-moved figures (highest, lowest, largest, below book ...), whose claim can turn false when the
figures move. Read-only unless --write; --write keeps the report as JSON exactly as before, with the marks added.

--fresh (task #766): takes every mark out first (each keeps the text it shows) and marks the report again, for a report whose words or fact file
changed after it was marked (a mark is never left reading a field the standard no longer uses, such as the stored P/E).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.learn import figures   # noqa: E402

NUM = re.compile(r"(?<![\w.,])([+\-−])?(\d{1,3}(?:,\d{2})*(?:,\d{3})|\d+)(?:\.(\d+))?(?![\w])")
DIRECTION = {"rose": "rose/fell", "fell": "rose/fell", "gained": "gained/lost", "lost": "gained/lost", "up": "up/down", "down": "up/down",
             "risen": "risen/fallen", "fallen": "risen/fallen", "rise": "rise/fall", "fall": "rise/fall", "higher": "higher/lower", "lower": "higher/lower",
             "gain": "gain/fall"}
SIGNED = {"return_1y", "ret_3m", "ret_6m", "median_return_1y"}
COMPARE = re.compile(r"\b(highest|lowest|largest|smallest|biggest|most|least|fastest|slowest|cheapest|dearest|only|second|third|top|bottom|"
                     r"below (?:their |its )?book|above (?:their |its )?book|more than|less than|half|twice|double|range|runs from|led by|"
                     r"in order|ahead of|behind|premium|discount)\b", re.I)
FREEZE = re.compile(r"\b(?:highest|lowest|cheapest|dearest|most expensive|least expensive|runs? from|ranges? from|range from|"
                    r"below (?:its|their) book|above (?:its|their) book|is the largest (?:by value )?at|\d+(?:st|nd|rd|th)-largest [^.]{0,20}at|"
                    r"steepest|smallest fall|largest fall|run down to)\b", re.I)
ORDER = re.compile(r"\bin order\b|largest [^.]{0,40}by market value", re.I)       # the day a list was chosen stays as written
DATE_WORDS = re.compile(r"\b(market value|worth|trades?|traded|P/E|P/B|valuation|ratios?|FinLit data|dividend yield|52-week|over the year|median)\b", re.I)

# a measure's unit as written: the text right after (or ₹ right before) the number
UNIT_OF = {"market_cap": "cr", "total_value_cr": "cr", "share_of_value_pct": "%", "top5_share_pct": "%", "top10_share_pct": "%", "pe_ttm": "x", "pb": "x",
           "median_pe_ttm": "x", "median_pb": "x", "dividend_yield": "%", "median_dividend_yield": "%", "return_1y": "%", "ret_3m": "%", "ret_6m": "%",
           "median_return_1y": "%", "pct_from_high": "%", "companies": "n", "companies_100cr_plus": "n", "rose_1y": "n", "fell_1y": "n",
           "with_return_1y": "n", "with_pe_ttm": "n", "with_pb": "n", "below_book": "n"}
# the words that name a price-moved measure next to its figure (they settle a figure another measure also writes)
FIELD_WORDS = {"share_of_value_pct": r"of (?:the group|that value|its value|the group's value|the industry|the industry's value)|alone|share",
               "return_1y": r"stock|shares?\b|over (?:the|a) year|1-year|one[- ]year|in a year",
               "ret_3m": r"three months|3 months|3-month", "ret_6m": r"six months|6 months|6-month", "pct_from_high": r"52-week|its high|below (?:its|the) high",
               "dividend_yield": r"dividend yield|yield", "pe_ttm": r"P/E|earnings", "pb": r"P/B|book", "market_cap": r"worth|value|valued|\bat\b|from|to",
               "total_value_cr": r"worth|value|together", "top5_share_pct": r"five largest|largest five|top five|largest 5",
               "top10_share_pct": r"ten largest|largest ten|top ten|largest 10", "median_pe_ttm": r"median(?:[^.]|\.(?=\d)){0,40}(?:P/E|earnings)|(?:P/E|earnings)(?:[^.]|\.(?=\d)){0,30}median",
               "median_pb": r"median(?:[^.]|\.(?=\d)){0,40}(?:P/B|book)|(?:P/B|book)(?:[^.]|\.(?=\d)){0,30}median", "median_dividend_yield": r"median(?:[^.]|\.(?=\d)){0,40}yield",
               "median_return_1y": r"median(?:[^.]|\.(?=\d)){0,100}(?:return|year|moved)"}
MARKET_NEAR = re.compile(r"worth|market value|P/E|P/B|earnings|book|dividend|stock|52-week|median|value", re.I)
# a table column's measure, from its header words
COLUMN = [(re.compile(r"^p/?e\b", re.I), "pe_ttm"), (re.compile(r"^p/?b\b", re.I), "pb"), (re.compile(r"market (?:value|cap)|^value\b", re.I), "market_cap"),
          (re.compile(r"share of|^share$", re.I), "share_of_value_pct"), (re.compile(r"dividend", re.I), "dividend_yield"),
          (re.compile(r"1[- ]?(?:yr|year) return|return,? 1 ?y|price,? 1 ?y|1-year|^1 year$", re.I), "return_1y"),
          (re.compile(r"3[- ]?(?:month|m)", re.I), "ret_3m"), (re.compile(r"6[- ]?(?:month|m)", re.I), "ret_6m"),
          (re.compile(r"52[- ]?w|from (?:its )?high|below high", re.I), "pct_from_high")]
# words that make a multiple a debt, cover or size ratio, never a P/E or P/B
NOT_PRICE_AFTER = re.compile(r"\s?(?:×|x\b|times)\s+(?:(?:its|the|their|of|that of|annual|net|gross|operating|yearly)\s+){0,3}"
                             r"(?:debt|EBITDA|operating profit|interest|equity|sales|revenues?|assets|deposits|loans?|premiums?|capacity|"
                             r"bigger|larger|smaller|higher|lower|more|the size|as (?:big|large|much))", re.I)
NOT_PRICE_BEFORE = re.compile(r"(?:debt|EBITDA|interest cover|coverage|leverage|debt to equity|gearing)\b[^.;×]{0,30}$", re.I)
LEVEL_WORD = r"(macro[- ]sector|sub-industry|basic industry|sector|industry)"
LEVEL_NAME = {"macro sector": "macro", "macro-sector": "macro", "sub industry": "sub", "sub-industry": "sub", "sector": "sector", "industry": "industry"}
OTHER = ("roe", "roce", "debt_to_equity", "sales_cagr", "profit_cagr", "operating_margin")


def unit_after(text: str, end: int, start: int) -> str:
    after, before = text[end:end + 12].lower(), text[max(0, start - 2):start]
    if re.match(r"\s?(?:lakh\s?cr|lakh crore)", after):
        return "lakh"
    if re.match(r"\s?(?:cr\b|crore)", after) or "₹" in before:
        return "cr"
    if re.match(r"\s?%", after):
        return "%"
    if re.match(r"\s?(?:×|x\b|times)", after):
        return "x"
    if re.match(r"\s?(?:points?|pp|bps)", after):
        return "pt"
    return "n"


class Facts:
    def __init__(self, f: Dict[str, Any]):
        self.f = f
        self.by_symbol = {c["symbol"]: c for c in f["companies"]}
        self.results = {r["symbol"]: r for r in f.get("results_top") or []}
        names = []
        for c in f["companies"]:
            for n in self.names_of(c["name"]):
                names.append((n, c["symbol"]))
        names.sort(key=lambda x: -len(x[0]))
        self.names = names

    @staticmethod
    def names_of(name: str) -> List[str]:
        n = re.sub(r"\s+(?:Ltd\.?|Limited)$", "", name or "", flags=re.I).strip()
        out = {n, n.replace(" Of ", " of "), n.replace(" And ", " and ")}
        out |= {x.replace("&", "&amp;") for x in out if "&" in x}     # task #776: the text keeps entities as written ("Larsen &amp; Toubro")
        return [x for x in out if len(x) >= 4 or re.fullmatch(r"[A-Z]{3}", x)]     # NCC, ABB, ITC: a capitalised word, matched whole

    def companies_in(self, text: str, h: str) -> List[str]:
        out: List[str] = []
        for sym in re.findall(r'href="/stocks/([^"/?#]+)"', h):
            sym = html.unescape(sym)
            if sym in self.by_symbol and sym not in out:
                out.append(sym)
        for n, sym in self.names:     # task #824: a name of two words or more matches in any case ("Ls Industries" written "LS Industries")
            if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text, re.I if len(n.split()) > 1 else 0) and sym not in out:
                out.append(sym)
        return out

    def market(self, sym: Optional[str]) -> Dict[str, Any]:
        if sym is None:
            return {k: self.f["aggregate"].get(k) for k in figures.GROUP if k in self.f["aggregate"]}
        c = self.by_symbol[sym]
        return {k: c.get(k) for k in figures.COMPANY}

    def other(self, sym: Optional[str]) -> List[float]:
        """Every figure of this company (or the group) that is not price-moved: a number that one of these also writes is not marked."""
        vals: List[float] = []
        if sym is None:
            a = self.f["aggregate"]
            vals += [v for k, v in a.items() if k not in figures.GROUP and isinstance(v, (int, float))]
            qs = a.get("quarter_sums") or {}
            for k, v in qs.items():
                if isinstance(v, list):
                    vals += [x for x in v if isinstance(x, (int, float))]
                elif isinstance(v, (int, float)):
                    vals.append(v)
            return vals
        c = self.by_symbol[sym]
        vals += [c.get(k) for k in OTHER if isinstance(c.get(k), (int, float))]
        r = self.results.get(sym) or {}
        for k, v in r.items():
            if k in figures.COMPANY or k in UNIT_OF:     # the results entry repeats price-moved measures (pe_ttm): not another figure
                continue
            if isinstance(v, list):
                vals += [x for x in v if isinstance(x, (int, float))]
            elif isinstance(v, (int, float)):
                vals.append(v)
        return vals


def fmt_of(sign: Optional[str], whole: str, frac: Optional[str], unit: str) -> str:
    dec = len(frac or "")
    return f"{dec}{'g' if ',' in whole else ''}{'s' if sign else ''}{'l' if unit == 'lakh' else ''}"


def same(v: Any, written: str, fmt: str, signed_field: bool) -> bool:
    if not isinstance(v, (int, float)):
        return False
    try:
        signed = figures.spec_of(fmt)[2]
    except ValueError:
        return False
    if not signed and v < 0 and not signed_field:
        return False
    return figures.written(v, fmt) == written


class Marker:
    def __init__(self, facts: Facts):
        self.facts = facts
        self.flags: List[str] = []
        self.frozen: List[str] = []
        self.count = 0

    def candidates(self, ents: List[Optional[str]], sign, whole, frac, unit) -> Tuple[List[Tuple[Optional[str], str, str]], bool]:
        fmt = fmt_of(sign, whole, frac, unit)
        written = ("−" if sign in ("-", "−") else "+" if sign == "+" else "") + whole + (("." + frac) if frac else "")
        hits, clash = [], False
        if unit == "n":         # counts (companies, banks with results) are left as written: most are results or listing counts
            return [], False
        for e in ents:
            for k, v in self.facts.market(e).items():
                want_unit = UNIT_OF.get(k)
                if unit == "lakh" and want_unit != "cr":
                    continue
                if unit != "lakh" and want_unit != unit:
                    continue
                if same(v, written, fmt, k in SIGNED):
                    hits.append((e, k, fmt))
        for e in {h[0] for h in hits}:      # another figure of the same company (or the group) writing the same text
            for v in self.facts.other(e):
                if unit in ("%", "x") and same(v, written, fmt, True):
                    clash = True
        return hits, clash

    def other_group(self, text: str, start: int) -> bool:
        """A median named for another level ("the industry median" in a sector report) is that group's figure, not this one's."""
        own = LEVEL_NAME.get((self.facts.f.get("group") or {}).get("word") or "")
        before = text[max(0, start - 90):start]
        named = [LEVEL_NAME[w.lower().replace("-", " ").replace("basic industry", "sub industry")]
                 for w in re.findall(LEVEL_WORD + r"(?:'s)?\s+(?:own\s+)?median", before, re.I)] + \
                [LEVEL_NAME[w.lower().replace("-", " ").replace("basic industry", "sub industry")]
                 for w in re.findall(r"median[^.]{0,30}?\b(?:of|for|across|in)\s+(?:the|its|each|every|that|this)?\s*" + LEVEL_WORD, before, re.I)]
        return bool(own and named and named[-1] != own)

    def other_writes(self, ents, sign, whole, frac, unit) -> bool:
        fmt = fmt_of(sign, whole, frac, unit)
        written = ("−" if sign in ("-", "−") else "+" if sign == "+" else "") + whole + (("." + frac) if frac else "")
        return any(same(v, written, fmt, True) for e in ents for v in self.facts.other(e))

    def key(self, ent: Optional[str], field: str, fmt: str) -> str:
        return f"c:{ent}:{field}:{fmt}" if ent else f"a:{field}:{fmt}"

    def mark_segment(self, h: str, where: str, ents: List[Optional[str]], col_field: Optional[str] = None) -> str:
        """Mark the numbers of one HTML piece (a sentence's span of a paragraph, or one table cell)."""
        text, pos = text_map(h)
        out, last = [], 0
        for m in NUM.finditer(text):
            sign, whole, frac = m.group(1), m.group(2), m.group(3)
            if re.match(r"^(?:19|20)\d\d$", whole) and not frac:
                continue
            unit = unit_after(text, m.end(), m.start())
            hits, clash = self.candidates(ents, sign, whole, frac, unit)
            if col_field:
                hits = [x for x in hits if x[1] == col_field]
            else:   # prose: the measure's own words must stand next to the figure (a results figure can write the same number by chance)
                near = text[max(0, m.start() - 60):m.end() + 35]
                whole_before = text[:m.end() + 35]      # a multiple (×): P/E or P/B named anywhere earlier in the sentence
                xs = [x for x in hits if UNIT_OF.get(x[1]) == "x"]
                if xs:      # a multiple is a P/E or P/B only when its own words name it, never a debt or cover ratio
                    lead = re.split(r"[;:]|, (?=[a-z])|\. (?=[A-Z])", text[max(0, m.start() - 50):m.start()])[-1]
                    if NOT_PRICE_AFTER.match(text[m.end():m.end() + 45]) or \
                            (NOT_PRICE_BEFORE.search(lead) and not re.search(r"book|P/B|P/E|earnings", lead, re.I)):
                        xs = []
                    xs = [x for x in xs if re.search(r"book|P/B" if x[1].endswith("pb") else r"P/E|earnings|trades? at|traded at|valued at|\bat\b",
                                                     whole_before, re.I)]
                if len(xs) > 1:     # P/E and P/B of the same figure: "book" beside it says P/B
                    pb = bool(re.search(r"book|P/B", text[m.end():m.end() + 25], re.I))
                    xs = [x for x in xs if x[1].endswith("pb") == pb]
                hits = xs + [x for x in hits if UNIT_OF.get(x[1]) != "x" and FIELD_WORDS.get(x[1])
                             and re.search(FIELD_WORDS[x[1]], whole_before if x[1].startswith("median") else near, re.I)]
            hits = list(dict.fromkeys(hits))
            if not col_field and any(x[1].startswith("median") for x in hits) and self.other_group(text, m.start()):
                hits = [x for x in hits if not x[1].startswith("median")]
            if len(hits) > 1 and any(h[0] is None for h in hits) and any(h[0] is not None for h in hits):
                med = bool(re.search(r"median", text[max(0, m.start() - 60):m.end() + 35], re.I))      # a company's figure or the group's median
                hits = [h for h in hits if (h[0] is None) == med]
            if col_field:
                clash = False       # a table column names its measure
            if not hits and unit in ("%", "x", "cr", "lakh"):
                loose, _ = self.candidates(ents, sign, whole, frac, unit)
                if loose and not col_field and len(MARKET_NEAR.findall(text)) and not self.other_writes(ents, sign, whole, frac, unit):
                    self.flags.append(f"{where}: {m.group(0)}{unit} may be {loose[:2]} (no measure word beside it): check")
            if len(hits) != 1:
                if len(hits) > 1:
                    self.flags.append(f"{where}: {m.group(0)}{unit} fits {len(hits)} figures {hits}: not marked")
                continue
            if clash and len(hits) == 1 and FIELD_WORDS.get(hits[0][1]) and \
                    re.search(FIELD_WORDS[hits[0][1]], text[max(0, m.start() - 45):m.end() + 30], re.I):
                clash = False         # the words around it name the price-moved measure ("worth", "of the group", "the stock rose ... over the year")
            if clash:
                self.flags.append(f"{where}: {m.group(0)}{unit} is {hits[0][:2]} but another figure writes it too: not marked")
                continue
            ent, field, fmt = hits[0]
            a, b = pos[m.start()], pos[m.end() - 1] + 1
            if pos[m.end() - 1] - pos[m.start()] != m.end() - 1 - m.start():
                self.flags.append(f"{where}: {m.group(0)} crosses a tag: not marked")
                continue
            out.append(h[last:a])
            out.append(f'<span class="lv" data-lv="{html.escape(self.key(ent, field, fmt), quote=True)}">{h[a:b]}</span>')
            last = b
            self.count += 1
            if field in SIGNED and not sign:
                self.pending_word.append((a, self.key(ent, field, fmt)))
        out.append(h[last:])
        return "".join(out)


def text_map(h: str) -> Tuple[str, List[int]]:
    """The text of an HTML piece (tags removed, entities kept as written) and, for each text character, its index in the HTML."""
    text, pos, i = [], [], 0
    while i < len(h):
        if h[i] == "<":
            j = h.find(">", i)
            if j < 0:
                break
            i = j + 1
            text.append(" ")
            pos.append(i - 1)
            continue
        text.append(h[i])
        pos.append(i)
        i += 1
    return "".join(text), pos


# a sentence ends at ". ", ": " or "; ", never at the ";" that closes an entity ("Larsen &amp; Toubro": task #824)
SENT = re.compile(r"(?:(?<=[.:])|(?<=;)(?<!&amp;)(?<!&lt;)(?<!&gt;)(?<!&quot;)(?<!&#39;)(?<!&nbsp;))\s+(?=[A-Z0-9“\"(])")


def mark_prose(h: str, where: str, facts: Facts, marker: Marker, section_company: Optional[str]) -> str:
    """Mark a paragraph sentence by sentence; then the direction words of unsigned returns and the figures' date."""
    text, pos = text_map(h)
    bounds, start = [], 0
    for m in SENT.finditer(text):
        bounds.append((start, m.start()))
        start = m.end()
    bounds.append((start, len(text)))
    out, last = [], 0
    for a, b in bounds:
        if a >= b:
            continue
        ha, hb = pos[a], (pos[b - 1] + 1)
        while hb < len(h) and h[hb] != "<" and False:
            hb += 1
        sent_h = h[ha:hb]
        sent_t = text[a:b]
        ents: List[Optional[str]] = facts.companies_in(sent_t, sent_h)
        if not ents and section_company:
            ents = [section_company]
        ents = ents + [None]
        marker.pending_word = []
        n0 = marker.count
        new = marker.mark_segment(sent_h, f"{where} «{sent_t.strip()[:70]}»", ents)
        new = mark_counts(new, facts, marker)
        new = add_words(new, marker, where, sent_t)
        if marker.count > n0 and FREEZE.search(sent_t):
            # a claim that ranks companies on a price-moved figure (highest, lowest, runs from ... to, below book) could turn false as prices
            # move: its figures stay as written, dated, so the sentence is true of the day it names
            marker.count -= len(re.findall(r'<span class="lv" data-lv="(?!w:|d")', new))
            new = re.sub(r'<span class="lv" data-lv="[^"]+">([^<]*)</span>', r"\1", new)
            d = figures.day(facts.f.get("as_of"))
            if d not in sent_t:
                new = re.sub(r"([.;]?)(\s*)$", f" (prices of {d})" + r"\1\2", new, count=1)
            marker.frozen.append(f"{where}: «{sent_t.strip()[:160]}»")
        elif (marker.count > n0 or DATE_WORDS.search(sent_t)) and not ORDER.search(sent_t):
            new = mark_date(new, facts.f.get("as_of"))
        if marker.count > n0 and COMPARE.search(sent_t) and not FREEZE.search(sent_t):
            marker.flags.append(f"{where}: compares live figures, check the claim: «{sent_t.strip()[:200]}»")
        if marker.count == n0 and re.search(r"\b(?:Twenty|Fifteen|Ten|Eleven|Twelve|Thirteen|Fourteen|Sixteen|Seventeen|Eighteen|Nineteen|"
                                            r"Five|Six|Seven|Eight|Nine|Four|Three|Two)\b(?:[^.]|\.(?=\d)){0,40}\b(?:below|above|rose|fell|trade)", sent_t, re.I):
            marker.flags.append(f"{where}: a count in words next to a price-moved measure: «{sent_t.strip()[:160]}»")
        out.append(h[last:ha])
        out.append(new)
        last = hb
    out.append(h[last:])
    return "".join(out)


# the one-year rose/fell counts ("7 of the 19 rose and 12 fell", "24 bank stocks rose and 16 fell", "27 fell and 5 rose", "24 of those 81 rose
# while 57 fell"): a number right before "rose"/"fell" (or before "of the N ... rose") is the count of risers or fallers, and the N of "of the N" /
# "of those N" the companies counted; each is marked only when it is the group's own count
NUMBER = r"(?<![\w.,:/\"=#>&;-])(\d+)(?![\w.,%×])"
BETWEEN = r"(?: of (?:the|those) \d+)?(?: (?:[a-z]+ )?(?:stocks|shares|companies))?"     # "7 of the 19 rose", "24 bank stocks rose"
ROSE = re.compile(NUMBER + r"(?=" + BETWEEN + r",? (?:rose|rising)\b)")
FELL = re.compile(NUMBER + r"(?=" + BETWEEN + r",? (?:fell|falling)\b)")
TOTAL = re.compile(r"(?:(?<=\bof the )|(?<=\bof those )|(?<=\bOf ))(\d+)(?![\w.,%×])(?=[^.<]{0,60}\b(?:rose|fell|rising|falling)\b)")
TOTAL_AFTER = re.compile(r"(?<=\b(?:rose|fell)\b)([^.<]{0,30}?\bof the )(\d+)(?![\w.,%×])")


def mark_counts(h: str, facts: Facts, marker: Marker) -> str:
    if not re.search(r"\b(?:rose|fell|rising|falling)\b", h):
        return h
    a = facts.f["aggregate"]
    out = h
    for rx, key in ((TOTAL, "with_return_1y"), (TOTAL_AFTER, "with_return_1y"), (ROSE, "rose_1y"), (FELL, "fell_1y")):
        want = a.get(key)
        if want is None:
            continue

        def sub(m: re.Match, key=key, want=want) -> str:
            head, n = (m.group(1), m.group(2)) if m.re.groups == 2 else ("", m.group(1))
            if int(n) != want:
                return m.group(0)
            marker.count += 1
            return f'{head}<span class="lv" data-lv="a:{key}:0">{n}</span>'
        # only in text, never inside a tag or a mark already made
        parts = re.split(r"(<span class=\"lv\"[^>]*>[^<]*</span>|<[^>]+>)", out)
        out = "".join(p if p.startswith("<") else rx.sub(sub, p) for p in parts)
    return out


def add_words(h: str, marker: Marker, where: str, sent_t: str) -> str:
    """The direction word before each unsigned return the sentence marked (the nearest before it, within 40 characters of text)."""
    for key in [k for _a, k in marker.pending_word]:
        mark = f'<span class="lv" data-lv="{html.escape(key, quote=True)}">'
        i = h.find(mark)
        if i < 0:
            continue
        before = h[max(0, i - 120):i]
        words = list(re.finditer(r"(?<![\w>])(rose|fell|gained|lost|up|down|risen|fallen|rise|fall|higher|lower|gain)(?=[\s,])", before))
        if not words:
            marker.flags.append(f"{where}: a return with no direction word before it ({key}): «{sent_t.strip()[:120]}»")
            continue
        w = words[-1]
        if len(re.sub(r"<[^>]+>", "", before[w.end():])) > 40:
            marker.flags.append(f"{where}: a return whose direction word is far ({key}): «{sent_t.strip()[:120]}»")
            continue
        parts = key.split(":")
        wkey = "w:" + ":".join(parts[:-1]) + ":" + DIRECTION[w.group(1).lower()]
        j = max(0, i - 120) + w.start()
        h = h[:j] + f'<span class="lv" data-lv="{html.escape(wkey, quote=True)}">{w.group(1)}</span>' + h[j + len(w.group(1)):]
    return h


def mark_date(h: str, as_of: Optional[str]) -> str:
    if not as_of:
        return h
    d = figures.day(as_of)
    # task #776: never inside "(prices of …)": that date says the day a sentence kept as written is of, and must not move with the night
    return re.sub(r"(?<![\w\">])(?<!prices of )" + re.escape(d) + r"(?![\w<])", f'<span class="lv" data-lv="d">{d}</span>', h)


def mark_table(h: str, where: str, facts: Facts, marker: Marker) -> str:
    """Each row's cells by the row's company and the column's measure; a caption or header date is the figures' date."""
    def table(m: re.Match) -> str:
        t = m.group(0)
        head = re.search(r"<tr>([\s\S]*?)</tr>", t)
        cols = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", head.group(1))] if head else []
        fields = []
        for c in cols:
            f = None
            for rx, k in COLUMN:
                if rx.search(c):
                    f = k
                    break
            fields.append(f)
        if cols and cols[0] in ("Indicator", "Measure", "Figure", "Item"):
            return indicator_table(t, cols, where, facts, marker)
        if not any(fields) or (cols and cols[0] not in ("Company", "Bank", "Group", "Sub-industry")):
            return t

        def row(r: re.Match) -> str:
            tr = r.group(0)
            cells = list(re.finditer(r"(<t[hd][^>]*>)([\s\S]*?)(</t[hd]>)", tr))
            if not cells or cells[0].group(1).startswith("<th"):
                return tr           # the header row
            first_t, _ = text_map(cells[0].group(2))
            ents = facts.companies_in(first_t, cells[0].group(2))
            ent: List[Optional[str]] = [ents[0]] if len(ents) == 1 else [None] if re.search(r"median|all|group|total", first_t, re.I) else []
            if not ent:
                return tr
            out, last = [], 0
            for i, c in enumerate(cells):
                f = fields[i] if i < len(fields) else None
                if f is None or i == 0:
                    continue
                if ent[0] is None:
                    f = {"pe_ttm": "median_pe_ttm", "pb": "median_pb", "dividend_yield": "median_dividend_yield", "return_1y": "median_return_1y",
                         "market_cap": "total_value_cr"}.get(f)
                    if f is None:
                        continue
                marker.pending_word = []
                new = marker.mark_segment(c.group(2), f"{where} table «{first_t.strip()[:30]}» {cols[i] if i < len(cols) else ''}", ent, f)
                out.append(tr[last:c.start(2)])
                out.append(new)
                last = c.end(2)
            out.append(tr[last:])
            return "".join(out)
        body = re.sub(r"<tr>[\s\S]*?</tr>", row, t)
        return re.sub(r"(<caption>[\s\S]*?</caption>)", lambda c: mark_date(c.group(1), facts.f.get("as_of")), body)
    return re.sub(r"<table[\s\S]*?</table>", table, h)


# an "Indicator | Latest | Date" table's rows that hold a price-moved group figure, by the row's label
ROW = [(re.compile(r"^combined market value", re.I), ("total_value_cr",)), (re.compile(r"^median p/e", re.I), ("median_pe_ttm",)),
       (re.compile(r"^median p/b", re.I), ("median_pb",)), (re.compile(r"^median (?:1-year|one-year)", re.I), ("median_return_1y",)),
       (re.compile(r"^(?:share of the (?:five|largest five)|five largest, ten largest)", re.I), ("top5_share_pct", "top10_share_pct")),
       (re.compile(r"^share of the (?:ten|largest ten)", re.I), ("top10_share_pct",))]


def indicator_table(t: str, cols: List[str], where: str, facts: Facts, marker: Marker) -> str:
    """Rows whose label names a price-moved group figure: its value cell is marked, and its date cell is the figures' date."""
    vi = next((i for i, c in enumerate(cols) if c in ("Latest", "Value", "Figure", "With figures")), None)
    di = next((i for i, c in enumerate(cols) if c in ("Date", "When", "Period")), None)
    if vi is None:
        return t

    def row(r: re.Match) -> str:
        tr = r.group(0)
        cells = list(re.finditer(r"(<t[hd][^>]*>)([\s\S]*?)(</t[hd]>)", tr))
        if not cells or cells[0].group(1).startswith("<th") or len(cells) <= vi:
            return tr
        label = html.unescape(re.sub(r"<[^>]+>", "", cells[0].group(2))).strip()
        fields = next((fs for rx, fs in ROW if rx.search(label)), None)
        if not fields:
            return tr
        n0 = marker.count
        out, last = [], 0
        for i, c in enumerate(cells):
            new = None
            if i == vi:
                for f in fields:
                    marker.pending_word = []
                    new = marker.mark_segment(new if new is not None else c.group(2), f"{where} table «{label[:30]}»", [None], f)
            elif i == di:
                new = c.group(2)
            if new is None:
                continue
            out.append(tr[last:c.start(2)])
            out.append(new if i != di else ("§DATE§" + new))
            last = c.end(2)
        out.append(tr[last:])
        res = "".join(out)
        if marker.count > n0:
            res = re.sub(r"§DATE§([\s\S]*?)(?=</t[hd]>)", lambda x: mark_date(x.group(1), facts.f.get("as_of")), res)
        return res.replace("§DATE§", "")
    return re.sub(r"<tr>[\s\S]*?</tr>", row, t)


def section_company_of(text: str, facts: Facts) -> Optional[str]:
    ents = facts.companies_in(text, "")
    return ents[0] if ents else None


def mark_html(h: str, where: str, facts: Facts, marker: Marker, companies_section: bool) -> str:
    h = mark_table(h, where, facts, marker)
    h = re.sub(r"(<td[^>]*>)([\s\S]*?)(</td>)", lambda c: c.group(1) + mark_counts(c.group(2), facts, marker) + c.group(3), h)
    # prose: each paragraph and list item outside tables (a table's text is done above)
    parts = re.split(r"(<table[\s\S]*?</table>)", h)
    out = []
    current: Optional[str] = None
    for p in parts:
        if p.startswith("<table"):
            out.append(p)
            continue

        def para(m: re.Match) -> str:
            nonlocal current
            inner = m.group(2)
            t, _ = text_map(inner)
            if companies_section:
                head = re.match(r"\s*(?:<[^>]+>\s*)*(\d+)\.\s", t) or re.search(r"<h[34][^>]*>", m.group(0))
                if head:
                    c = section_company_of(t[:80], facts)
                    if c:
                        current = c
            return m.group(1) + mark_prose(inner, where, facts, marker, current if companies_section else None) + m.group(3)
        out.append(re.sub(r"(<(?:p|li|h3|h4|dd|summary|div class=\"[^\"]*\")[^>]*>)([\s\S]*?)(</(?:p|li|h3|h4|dd|summary|div)>)", para, p))
    return "".join(out)


def unmark(h: str) -> str:
    """The HTML with every live figure mark taken out, the text it shows kept."""
    return re.sub(r'<span class="lv" data-lv="[^"]*">([^<]*)</span>', r"\1", h or "")


def unmark_report(rep: Dict[str, Any]) -> Dict[str, Any]:
    for s in rep["sections"]:
        for k in ("lead", "body_html"):
            if s.get(k):
                s[k] = unmark(s[k])
        for b in s.get("blocks") or []:
            if b.get("html"):
                b["html"] = unmark(b["html"])
    return rep


def mark_report(rep: Dict[str, Any], facts: Facts) -> Tuple[Dict[str, Any], Marker]:
    marker = Marker(facts)
    marker.pending_word = []
    for s in rep["sections"]:
        where = s["key"]
        cos = s["key"] == "cos"
        if s.get("lead"):
            s["lead"] = mark_prose(s["lead"], f"{where}/lead", facts, marker, None)
        s["body_html"] = mark_html(s.get("body_html") or "", where, facts, marker, cos)
        for b in s.get("blocks") or []:
            if b.get("html"):
                b["html"] = mark_html(b["html"], f"{where}/{b.get('id')}", facts, marker, False)
    return rep, marker


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--facts")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", dest="out")
    ap.add_argument("--fresh", action="store_true", help="take the marks out first and mark again")
    a = ap.parse_args()
    rp = Path(a.report)
    rep = json.loads(rp.read_text(encoding="utf-8"))
    fp = Path(a.facts) if a.facts else Path(__file__).resolve().parents[2] / rep["facts"]
    facts = Facts(json.loads(fp.read_text(encoding="utf-8")))
    if a.fresh:
        rep = unmark_report(rep)
    elif any('class="lv"' in (s.get("lead") or "") + (s.get("body_html") or "") for s in rep["sections"]):
        # task #766: marking a marked report again nests marks; --fresh takes them out first (hand-placed marks are then placed again by hand)
        sys.exit(f"{rp.name} is already marked: run with --fresh to mark it again, or edit its marks by hand")
    rep, marker = mark_report(rep, facts)
    lines = ([f"{rp.name}: {marker.count} figures marked; {len(marker.frozen)} ranking sentences kept as written and dated; "
              f"{len(marker.flags)} for a person to read"] + marker.flags + ["kept as written:"] + marker.frozen)
    if a.out:
        Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:1]))
    if a.write:
        rp.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
