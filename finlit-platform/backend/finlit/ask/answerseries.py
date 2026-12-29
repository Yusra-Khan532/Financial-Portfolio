"""A figure that is read again and again, as a document: its newest reading with the date, the change from the one before and from a year ago, how it
has moved, what it measures and when the next is due. India's economy (/api/macro), the rupee (/api/macro/usdinr/daily), the Nifty 50 and Sensex
(/api/indices) and MCX gold (/api/commodity-prices/history). What FinLit does not hold (months of imports covered, what drove GDP) is said, not
guessed. Describes, never advises. Pure: tested; `reads()` names what the caller has to read."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F

Points = List[Tuple[dt.date, float]]

_NOW = r"\b(?:now|today|current(?:ly)?|latest|last (?:month|quarter)|at the moment|since \d{4}|this (?:month|quarter|year))\b"
_NOT = re.compile(r"\b(?:should|will|would|if|forecast\w*|predict\w*|expect\w*|next|affect\w*|impact\w*|help\w*|hurt\w*|mean(?:s|t)?|buy|sell|invest\w*|stocks?|shares?|companies|sectors?|banks?|funds?|"
                  r"loans?|emi|why|versus|vs\.?|us|u\.s\.|american?|china\w*|chinese|uk|euro\w*|japan\w*|fed|world|global)\b", re.I)
_WHAT: Tuple[Tuple[str, str], ...] = (
    ("both", r"\binflation\b.*\brepo\b|\brepo\b.*\binflation\b"),
    ("repo", r"\brepo rate\b"), ("gdp", r"\bgdp\b"), ("iip", r"\bindustrial (?:production|output)\b|\biip\b"),
    ("wpi", r"\bwpi\b|\bwholesale (?:price )?inflation\b"), ("cpi", r"\bcpi\b|\b(?:retail|consumer price) inflation\b|\binflation rate\b|\bindia'?s? inflation\b"),
    ("unemployment", r"\bunemployment rate\b"), ("fx_reserves", r"\b(?:foreign exchange|forex|fx) reserves\b"),
    ("usdinr", r"\b(?:dollar[- /]rupee|rupee[- /]dollar|usd[- /]?inr)\b.*\brate\b|\busd[- /]?inr\b"),
    ("gold", r"\bgold (?:price|rate)\b.*\b(?:rupees?|10 ?g(?:rams?)?|\u20b9)\b"),
)
INDEX = {"NIF50": ("Nifty 50", r"\bnifty(?: ?50)?\b(?! (?:bank|it|next|midcap|smallcap|auto|pharma|fmcg|metal))"), "SNSXSENSEX": ("Sensex", r"\bsensex\b")}


def asked(question: str) -> Optional[Dict[str, Any]]:
    """{"key", "since"} for one of the series; {"key": "index", "codes"} or {"key": "returns", "code", "years", "ytd"} for an index; else None."""
    q = " ".join((question or "").split())
    if not q or len(q) > 200:
        return None
    if re.search(INDEX["NIF50"][1] + "|" + INDEX["SNSXSENSEX"][1], q, re.I):
        from .ladder import index_ask                       # the same reading of an index question as the text answer's
        got = index_ask(q)
        if not got or not set(got.get("codes") or [got.get("code")]) <= set(INDEX):
            return None
        return {"key": "index", "codes": got["codes"]} if got["kind"] == "level" else {"key": "returns", "code": got["code"], "years": got["years"], "ytd": got["ytd"]}
    if _NOT.search(q) or not re.search(_NOW, q, re.I):
        return None
    key = next((k for k, rx in _WHAT if re.search(rx, q, re.I)), None)
    m = re.search(r"\bsince ((?:19|20)\d{2})\b", q, re.I)
    return {"key": key, "since": int(m.group(1)) if m else None} if key else None


def reads(ask: Dict[str, Any], today: dt.date) -> List[Tuple[str, str, Optional[Dict[str, Any]]]]:
    """(name, path, params) of what the document is made from."""
    k = ask["key"]
    if k == "index":
        return [("level", "/api/indices", None)] + [(c, f"/api/indices/{c}/history", {"years": 2}) for c in ask["codes"][:2]]
    if k == "returns":
        return [(ask["code"], f"/api/indices/{ask['code']}/history", {"years": min(30, max([1, *ask["years"]]) + 1)})]
    if k == "usdinr":
        return [("usdinr", "/api/macro/usdinr/daily", {"years": 3})]
    if k == "gold":
        return [("gold", "/api/commodity-prices/history", {"code": "gold", "range": "3Y"})]
    return [("macro", "/api/macro", None), *([("due", "/api/world/calendar", {"from": today.isoformat(), "to": (today + dt.timedelta(days=60)).isoformat()})] if k in DUE else [])]


# ------------------------------------------------------------------------------------------------ dates and readings
DUE = {"cpi": ("in-cpi", "The next inflation figure"), "wpi": ("in-wpi", "The next wholesale inflation figure"), "gdp": ("in-gdp", "The next GDP figure"), "iip": ("in-iip", "The next industrial production figure"),
       "repo": ("in-rbi-policy", "The RBI's next decision"), "fx_reserves": ("in-reserves", "The next reserves figure")}


def day(d: dt.date) -> str:
    return f"{d.day} {d:%b %Y}"


def label(d: dt.date, freq: str) -> str:
    if freq == "Q":                                        # "Q2 FY27": April starts the financial year
        q = {6: 1, 9: 2, 12: 3, 3: 4}.get(d.month)
        return f"Q{q} FY{(d.year + (1 if d.month >= 4 else 0)) % 100:02d}" if q else f"{d:%b %Y}"
    return f"{d:%b %Y}" if freq == "M" else day(d)


def points(rows: Any) -> Points:
    out: Dict[dt.date, float] = {}
    for r in rows or []:
        d, v = (r.get("d"), r.get("c")) if isinstance(r, dict) else (r[0], r[1]) if isinstance(r, (list, tuple)) and len(r) >= 2 else (None, None)
        try:
            out[dt.date.fromisoformat(str(d)[:10])] = float(v)          # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
    return sorted(out.items())


def back(d: dt.date, years: int) -> dt.date:
    try:
        return d.replace(year=d.year - years)
    except ValueError:
        return d.replace(year=d.year - years, day=28)


def before(pts: Points, d: dt.date, within: int = 7) -> Optional[Tuple[dt.date, float]]:
    """The last reading on or before a day, when it is no more than so many days older."""
    got = [p for p in pts if p[0] <= d]
    return got[-1] if got and (d - got[-1][0]).days <= within else None


def thinned(pts: Points) -> Points:
    """The last reading of each month: a daily line of two years drawn in as many points as anybody can tell apart."""
    out: Dict[Tuple[int, int], Tuple[dt.date, float]] = {}
    for d, v in pts:
        out[(d.year, d.month)] = (d, v)
    return sorted(out.values())


# ------------------------------------------------------------------------------------------------ building it
class _Series:
    def __init__(self, ask: Dict[str, Any], today: dt.date) -> None:
        self.ask, self.today, self.doc, self.blocks = ask, today, F._Doc(), []
        self.src = ""
        self.later: Optional[Tuple[str, Sequence[str], List[List[str]]]] = None     # a table told after the verdict

    def put(self, cid: str, v: float, unit: str, period: str) -> str:
        self.doc.put(cid, D.cell(round(v, 4), unit, period, self.src))
        return cid

    def table(self, title: str, heads: Sequence[str], rows: Sequence[Sequence[Any]], note: str = "", blank: str = "No reading from that day") -> None:
        """A cell's id where the entry is one, else words."""
        cols = [{"key": f"c{i}", "label": h, "type": "text" if i == 0 or h in ("When", "From") else "number", "priority": 1 if i < 2 else 2} for i, h in enumerate(heads)]
        body = [{"good": "none", "cells": {f"c{i}": ({"cell": x} if x in self.doc.cells else {"text": x} if x else {"blank": blank}) for i, x in enumerate(r)}} for r in rows]
        if len(body) >= 2:
            self.blocks.append({"kind": "table", "title": title, "columns": cols, "rows": body, **({"note": note} if note else {})})

    def line(self, title: str, unit: str, freq: str, series: Sequence[Tuple[str, Points]], note: str = "", ran: str = "", around: Tuple[str, str] = ("", "")) -> None:
        """`ran`: the one line's name as a subject, for a title that says where it began and where it stands (`around`: what stands before and after each figure)."""
        xs = sorted({d for _, p in series for d, _ in p})
        if len(xs) >= 3 and all(len(p) >= 3 for _, p in series):
            if ran:
                (d0, v0), (d1, v1) = series[0][1][0], series[0][1][-1]
                self.put("ch.first", v0, unit, label(d0, freq))
                self.put("ch.last", v1, unit, label(d1, freq))
                a, b = (self.words(c, v, label(d, freq)) for c, d, v in (("ch.first", d0, v0), ("ch.last", d1, v1)))
                if self.ask["key"] in ("gdp", "iip") and (v0 < 0) != (v1 < 0):          # beside a fall, growth is called growth
                    a, b = (t if v < 0 else "growth of " + t for t, v in ((a, v0), (b, v1)))
                title = F.ran(ran, v0, v1, a.join(around), b.join(around), f", {label(d0, freq)} to {label(d1, freq)}")
            self.blocks.append({"kind": "chart", "form": "line", "unit": unit, "title": title, "x": [label(d, freq) for d in xs],
                                "series": [{"name": n, "values": [dict(p).get(d) for d in xs]} for n, p in series], "source": self.src, **({"note": note} if note else {})})

    def words(self, cid: str, v: float, period: str) -> str:
        """A reading inside a sentence, where one below zero is never a bare minus: growth is "a fall of 0.9%", inflation "0.5% below zero"."""
        key = self.ask["key"]
        if v < 0:
            self.put(cid + ".size", abs(v), self.doc.cells[cid]["unit"], period)
        if key in ("gdp", "iip") and v < 0:
            return f"a fall of {{{cid}.size}}"
        return f"{{{cid}.size}} below zero" if v < 0 else f"{{{cid}}}"

    def out(self, name: str, follow: Sequence[str]) -> Dict[str, Any]:
        self.blocks += [{"kind": "sources", "items": self.doc.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]
        return {"v": D.VERSION, "type": "figure", "subject": {"kind": "concept", "id": self.ask["key"], "name": name}, "private": False, "cells": self.doc.cells, "blocks": self.blocks}


LONG = {10: "ten", 15: "fifteen", 20: "twenty"}


def moved(now: float, then: float, places: int = 2) -> str:
    a, b = round(now, places), round(then, places)
    return "up from" if a > b else "down from" if a < b else "the same as"


# what a reading is, said once: its name in a sentence, its name as a subject, what it measures, how many readings the line shows
ABOUT: Dict[str, Dict[str, Any]] = {
    "cpi": {"say": "India's CPI inflation", "name": "CPI inflation, India", "what": "It is how much more households pay for the same basket of goods and services than in the same month a year earlier.", "n": 24, "head": "CPI inflation, each month",
            "how": ("Lower inflation doesn't mean lower prices.", "It means that prices rose more slowly."), "follow": ("What is the RBI repo rate now, and when did it last change?", "Chart India's inflation and repo rate since 2014.")},
    "wpi": {"say": "India's wholesale (WPI) inflation", "name": "WPI inflation, India", "what": "It is how much more producers and traders pay for goods than in the same month a year earlier.", "n": 24, "head": "WPI inflation, each month",
            "how": ("It is not what households pay.", "It covers goods only, and counts fuel and factory goods for much more than household prices do."), "follow": ("What was India's CPI inflation last month?", "What is the difference between CPI and WPI?")},
    "gdp": {"say": "India's economy grew", "name": "GDP growth, India", "what": "It is how much more the country produced than in the same quarter a year earlier, with the rise in prices taken out.", "n": 12, "head": "GDP growth, each quarter",
            "how": ("It is measured against the same season.", "Festivals, harvests and the monsoon fall at the same time each year, so the quarter before would mislead."), "follow": ("What was India's industrial production (IIP) growth last month?", "What is GDP?")},
    "iip": {"say": "India's industrial production growth", "name": "Industrial production (IIP), India", "what": "It is how much more mines, factories and power plants produced than in the same month a year earlier.", "n": 24, "head": "Industrial production growth, each month",
            "how": ("One month can mislead.", "It can swing with holidays, or with a weak month a year earlier, so several months together say more."), "follow": ("What was India's GDP growth last quarter?", "What was India's CPI inflation last month?")},
    "unemployment": {"say": "India's unemployment rate", "name": "Unemployment rate, India", "what": "It is the share of people aged {age} and above who want work and have none.", "n": 24, "head": "Unemployment rate, each month",
                     "how": ("People who aren't looking for work are not counted.", "So the rate can fall when people stop looking, and not only when they find work."), "follow": ("What was India's GDP growth last quarter?", "What was India's CPI inflation last month?")},
    "fx_reserves": {"say": "India's foreign exchange reserves", "name": "Foreign exchange reserves, India", "what": "They are the foreign currency, gold and other foreign assets that the RBI holds.", "n": 52, "head": "Foreign exchange reserves, in US$ billion",
                    "how": ("They change for two reasons.", "The RBI buys or sells dollars, and the gold and other currencies it holds change in value."), "follow": ("What is the dollar-rupee rate today?", "What is the RBI repo rate now, and when did it last change?")},
}
PARTS = {"iip": (("iip_mining", "Mining"), ("iip_mfg", "Factories"), ("iip_elec", "Electricity"), ("iip_capital", "Machinery and equipment (capital goods)"), ("iip_infra", "Goods for building and infrastructure"),
                 ("iip_durables", "Household goods that last, such as fridges"), ("iip_nondurables", "Everyday household goods, such as soap")), "wpi": (("wpi_primary", "Raw goods, such as crops and minerals"), ("wpi_fuel", "Fuel and power"), ("wpi_mfg", "Factory goods"))}


ONE = ("gdp", "iip", "unemployment")                       # published with one decimal, so shown with one


def _extreme(v: float, hi: float, lo: float) -> str:
    """The newest reading itself is the highest or the lowest shown: said in words, never as a second row with the same figure."""
    return "" if hi == lo else "highest" if v == hi else "lowest" if v == lo else ""


def _next(s: _Series, got: Any) -> Optional[Dict[str, str]]:
    """When the next reading is due, from FinLit's economic calendar; said as not held when the calendar has no date."""
    code, what = DUE.get(s.ask["key"], ("", ""))
    for e in sorted((got or {}).get("events") or [], key=lambda e: str(e.get("day"))):
        if e.get("country") == "IN" and e.get("code") == code and not e.get("actual") and str(e.get("day")) >= s.today.isoformat():
            return {"claim": f"{what} is due on {day(dt.date.fromisoformat(e['day']))}.", "meaning": "The date is from FinLit's economic calendar and can change.",
                    "source": s.doc.source("FinLit economic calendar", words=what, link="/world/calendar")}
    return None


# ECO-01 (the coordinator, 28 Dec 2026, approved): growth by sector IS held, on FinLit Learn's "GDP and GVA" page (its "Latest breakdown" table,
# from MoSPI's press note). When that table is for the headline's own quarter, line one gives its sector figures and a "Growth by sector" block
# shows the rows; when the quarters differ, line one only names the page and the block says which quarter it is. Growth by sector is not a
# cause: never "driven by".
SECTOR_PAGE = ("B07", "GDP and GVA", "/learn/economy/gdp-and-gva")
_QTR = re.compile(r"Growth,\s(?:Jan|Apr|Jul|Oct)–(Mar|Jun|Sep|Dec)\s(\d{4})")
_NOT_SECTOR = re.compile(r"\b(?:GDP|GVA|GFCF|Investment|Consumption|Exports?|Imports?)\b")
_MON = {"Mar": 3, "Jun": 6, "Sep": 9, "Dec": 12}


def learn_sectors() -> Optional[Tuple[dt.date, List[Tuple[str, float]], str]]:
    """(the quarter's last month, [(sector, growth %)] in the page's order, its source line) from the Learn page, or None."""
    from ..learn import pack
    try:
        doc = pack.doc(SECTOR_PAGE[0])
    except Exception:
        return None
    sec = next((x for x in (doc or {}).get("sections") or [] if isinstance(x, dict) and x.get("key") == "brk"), None)
    html = str((sec or {}).get("body_html") or "")
    m = _QTR.search(html)
    if not m:
        return None
    rows: List[Tuple[str, float]] = []
    for tr in html.split("<tr>")[1:]:
        cells = [re.sub(r"<[^<>]{0,300}>", "", c).strip() for c in re.findall(r"<td[^<>]{0,60}>(.{0,600}?)</td>", tr)]
        got = re.fullmatch(r"(-?\d{1,2}(?:\.\d{1,2})?)%", cells[1]) if len(cells) == 2 else None
        if got and cells[0] and not _NOT_SECTOR.search(cells[0]):
            rows.append((cells[0], float(got.group(1))))
    said = re.search(r"Source:\s(?:<[^<>]{0,300}>)?([^<>]{3,80})", html)
    return (dt.date(int(m.group(2)), _MON[m.group(1)], 28), rows, said.group(1).strip() if said else "MoSPI") if rows else None


def _sectors(s: _Series, d: dt.date, unit: str) -> Tuple[str, Optional[str]]:
    """Line one's sector sentence (or a pointer to the page) and the not-held line to keep, if the page is not there."""
    got = learn_sectors()
    if not got:
        return " FinLit doesn't hold what drove it.", "FinLit holds growth for the whole economy, not for farms, factories and services one by one, so it can't say what drove it."
    qd, rows, said = got
    page = f"FinLit Learn's page \"{SECTOR_PAGE[1]}\" (finlitventures.com{SECTOR_PAGE[2]})"
    own, s.src = s.src, s.doc.source(f"FinLit Learn: {SECTOR_PAGE[1]} ({said})", link=SECTOR_PAGE[2])
    period = label(qd, "Q")
    cids = [s.put(f"sec{n}", v, unit, period) for n, (_, v) in enumerate(rows)]
    same = period == label(d, "Q")
    s.later = (f"Growth by sector, {period}" + ("" if same else f" (the quarter {SECTOR_PAGE[1]} holds, not the latest reading's)"),
               ("Sector", "Change on a year earlier"), [[name, c] for (name, _), c in zip(rows, cids)])
    s.src = own
    if not same:
        return f" Growth by sector, for {period}, is on {page}.", None

    def grew(n: int) -> str:
        return f"{rows[n][0].lower() if rows[n][0][1:2].islower() else rows[n][0]} {'shrank' if rows[n][1] < 0 else 'grew'} {{{cids[n]}}}"
    if len(rows) >= 3:
        hi = max(range(len(rows)), key=lambda n: rows[n][1])
        lo = min(range(len(rows)), key=lambda n: rows[n][1])
        return f" By sector, {grew(hi)}, the fastest; {grew(lo)}, the slowest.", None
    return " By sector, " + " and ".join(grew(n) if k == 0 else grew(n).replace(" grew ", " ", 1) for k, n in enumerate(range(len(rows)))) + ".", None


def _macro(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    key, page = s.ask["key"], data.get("macro") or {}
    a, line = ABOUT[key], (page.get("series") or {}).get(key) or {}
    pts, freq = points(line.get("points")), "D" if key == "fx_reserves" else line.get("freq") or "M"
    if len(pts) < 3:
        return None
    unit, places = "num" if key == "fx_reserves" else "pct" if key in ONE else "pct2", 1 if key in ONE else 2
    pts = [(t, round(x, places)) for t, x in pts]
    (d, v), (pd, pv) = pts[-1], pts[-2]
    s.src = s.doc.source(f"{line.get('source') or 'Official release'}: {line.get('label') or a['name']}, on FinLit's India economy page", link="/macro", date=day(d) if freq == "D" else None)
    year = before(pts, back(d, 1), 10)
    s.put("now", v, unit, label(d, freq))
    s.put("prev", pv, unit, label(pd, freq))
    if year:
        s.put("year", year[1], unit, label(year[0], freq))
    if key == "unemployment":
        s.put("age", 15, "count", "the survey's own definition")
    old, ago = s.words("prev", pv, label(pd, freq)), s.words("year", year[1], label(year[0], freq)) if year else ""
    was = f"{moved(v, pv)} {old} in {label(pd, freq)}" + (f" and {moved(v, year[1])} {ago} a year earlier" if year else "")
    if year and moved(v, pv) == moved(v, year[1]) and v != pv:
        was = f"{moved(v, pv)} {old} in {label(pd, freq)} and {ago} a year earlier"
    if year and v == year[1]:                              # the same figure is not said twice
        was = f"the same as in {label(pd, freq)} and a year earlier" if v == pv else f"{moved(v, pv)} {old} in {label(pd, freq)} and the same as a year earlier"
    elif v == pv:
        was = f"the same as in {label(pd, freq)}" + (f" and {moved(v, year[1])} {ago} a year earlier" if year else "")
    if key in ("gdp", "iip"):
        said = ("shrank" if key == "gdp" else "fell") if v < 0 else "grew"
        if v < 0:
            s.put("size", abs(v), unit, label(d, freq))
        span, down = ("quarter", "shrunk") if key == "gdp" else ("month", "fallen")
        weak = ""
        if year and year[1] < 0:                           # a fall a year earlier makes this reading look stronger, or shows a second fall
            s.put("ysize", abs(year[1]), unit, label(year[0], freq))
            weak = f", when it had {'also ' if v < 0 else ''}{down} {{ysize}}"
            was = f"{moved(v, pv)} {{prev}} in {label(pd, freq)}"
        after = f" {'That change' if v < 0 else 'That growth'} is {was}."
        if pv < 0:                                         # a fall is told as one, never as a minus in a sentence
            s.put("psize", abs(pv), unit, label(pd, freq))
            after = f" In {label(pd, freq)} it had {down} {{psize}}" + (", and a year earlier it had grown {year}." if year and not weak else ".")
        text = f"India's {'economy' if key == 'gdp' else 'industrial production'} {said} {{{'size' if v < 0 else 'now'}}} in {label(d, freq)} against the same {span} a year earlier{weak}.{after}"
        nothold_gdp = None
        if key == "gdp":
            said_sec, nothold_gdp = _sectors(s, d, unit)
            text += said_sec
    elif key == "fx_reserves":
        text = f"India's foreign exchange reserves were US${{now}} billion on {day(d)}, {moved(v, pv)} US${{prev}} billion on {day(pd)}" + (f" and {moved(v, year[1])} US${{year}} billion a year earlier" if year else "") + "; FinLit can't say how many months of imports they cover."
    else:
        text = f"{a['say']} was {s.words('now', v, label(d, freq))} in {label(d, freq)}, {was}."
    parts = []
    for k, name in PARTS.get(key, ()):
        got = dict(points(((page.get("series") or {}).get(k) or {}).get("points"))).get(d)
        if got is not None:
            parts.append((got, [name, s.put(k, got, unit, label(d, freq))]))
    if key == "cpi":
        for n, x in enumerate(page.get("cpiDivisions") or []):
            got = dict(points(x.get("points"))).get(d)
            if got is not None and x.get("label"):
                parts.append((got, [str(x["label"]), s.put(f"part{n}", got, unit, label(d, freq))]))
    parts.sort(key=lambda p: -p[0])
    food = next(((g, r[1]) for g, r in parts if re.search(r"\bfood\b", r[0], re.I)), None) if key == "cpi" else None
    if food and food[0]:
        s.put("food", abs(food[0]), unit, label(d, freq))
        text = f"{text[:-1]}; food prices {'rose' if food[0] > 0 else 'fell'} {{food}}."
    s.blocks.append({"kind": "verdict", "text": text})
    seen = pts[-a["n"]:]
    hi, lo = max(seen, key=lambda p: p[1]), min(seen, key=lambda p: p[1])
    top = _extreme(v, hi[1], lo[1])
    whole = len(seen) == len(pts)                          # the line starts where FinLit's record does: the extreme is of what is held, not of all time
    since = f"{'FinLit holds, ' if whole else ''}since {label(seen[0][0], 'M' if freq == 'D' and whole else freq)}"
    s.blocks.append({"kind": "scope", "text": f"{a['what']} The figures are the official ones." + (f" The latest is the {top} {since}." if top else "")})
    rows: List[List[str]] = [["Latest", "now", label(d, freq)], ["The one before", "prev", label(pd, freq)], *([["A year earlier", "year", label(year[0], freq)]] if year and (year not in (hi, lo) or year[1] == v) else []),
                             *[[f"{w} {since}", s.put(k, p[1], unit, label(p[0], freq)), label(p[0], freq)] for w, k, p in (("Highest", "hi", hi), ("Lowest", "lo", lo)) if p[1] != v or hi[1] == lo[1]]]
    s.table("The latest beside earlier readings", ("Reading", "Reserves, US$ billion" if key == "fx_reserves" else a["name"].split(",")[0], "When"), rows)
    s.line(a["head"], unit, freq, [(a["name"].split(",")[0], seen)], "The line starts away from zero, so small changes look larger." if key == "fx_reserves" else "", ran=a["name"].split(",")[0], around=("US$", " billion") if key == "fx_reserves" else ("", ""))
    if len(parts) >= 2:
        two = any(r[1] in ("iip_mining", "iip_mfg", "iip_elec") for _, r in parts) and any(r[1] in ("iip_capital", "iip_infra", "iip_durables", "iip_nondurables") for _, r in parts)
        s.table(f"What rose fastest in {label(d, freq)}" if key != "iip" or v > 0 and parts[0][0] > 0 else f"The parts in {label(d, freq)}", ("Part", "Change on a year earlier"), [r for _, r in parts[:8 if key == "iip" else 6]],
                "This shows output in two ways, by who made it and by the kind of goods, so the rows overlap." if two else "")
        body = s.blocks[-1]["rows"]                        # past six, the part that moved most like the whole tells the least: the detailed answer has it
        for i in sorted(range(1, len(body) - 1), key=lambda i: abs(parts[i][0] - v))[:max(0, len(body) - F.SHORT_ROWS)]:
            body[i]["detail"] = True
    if s.later:
        s.table(*s.later)
    items: List[Dict[str, Any]] = [{"claim": a["how"][0], "meaning": a["how"][1], "source": s.src}]
    if key == "cpi":                                       # no target is told: FinLit has not read the notification that sets it
        repo = [p for p in points(((page.get("series") or {}).get("repo") or {}).get("points")) if p[0] <= d]
        if repo:
            s.put("repo", repo[-1][1], "pct2", label(repo[-1][0], "M"))
            gap = "above" if v > repo[-1][1] else "below" if v < repo[-1][1] else "the same as"
            items.insert(0, {"claim": f"It was {gap} the repo rate, which stood at {{repo}} then.", "meaning": "The repo rate is what banks pay to borrow from the RBI. When prices rise faster than that, the rate doesn't make up for them.", "source": s.src})
    if key == "gdp":
        nom = dict(points(((page.get("series") or {}).get("gdp_nominal") or {}).get("points"))).get(d)
        if nom is not None:
            s.put("nominal", nom, "pct2", label(d, freq))
            items.insert(0, {"claim": f"Before taking out the rise in prices, growth was {s.words('nominal', nom, label(d, freq))}.", "meaning": "The gap between the two is roughly how much prices rose across the economy.", "source": s.src})
    due = _next(s, data.get("due"))
    if due:
        items.append(due)
    s.blocks.append({"kind": "points", "title": "What to know", "items": items if len(items) >= 2 else [*items, {"claim": "One reading is not a trend.", "meaning": "The line above shows whether it has been moving one way or swinging.", "source": s.src}]})
    if key == "gdp" and nothold_gdp:
        s.blocks.append({"kind": "nothold", "text": nothold_gdp})
    if food:
        s.blocks.append({"kind": "nothold", "text": "FinLit holds food as one group. It doesn't hold which foods drove it."})
    if key == "fx_reserves":
        s.blocks.append({"kind": "nothold", "text": "FinLit doesn't hold India's monthly import bill beside the reserves, so it can't say how many months of imports they cover."})
    return s.out(a["name"], a["follow"])


def _steps(dec: Sequence[Dict[str, Any]], today: dt.date, months: int = 60) -> Points:
    """The rate at each month's end, from its changes: flat between them, so the line ends at the rate line one gives. Never before the first change held."""
    out: Points = []
    d = today
    for _ in range(months):
        rate = next((float(x["rate"]) for x in reversed(dec) if x["date"] <= d.isoformat()), None)
        if rate is None:
            break
        out.append((d, rate))
        d = d.replace(day=1) - dt.timedelta(days=1)
    return out[::-1]


def _repo(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    page = data.get("macro") or {}
    dec = sorted((x for x in page.get("decisions") or [] if x.get("date") and isinstance(x.get("rate"), (int, float)) and x.get("bp")), key=lambda x: x["date"])
    if len(dec) < 3:
        return None
    last, when = dec[-1], dt.date.fromisoformat(dec[-1]["date"])
    s.src = s.doc.source("RBI policy statements, on FinLit's India economy page", link="/macro", date=day(when))
    s.put("now", last["rate"], "pct2", f"from {day(when)}")
    s.put("was", last["rate"] - last["bp"] / 100, "pct2", f"before {day(when)}")
    s.blocks.append({"kind": "verdict", "text": f"The RBI's repo rate is {{now}}. It last changed on {day(when)}, when the RBI {'raised' if last['bp'] > 0 else 'cut'} it from {{was}}."})
    s.blocks.append({"kind": "scope", "text": "The repo rate is what banks pay to borrow from the RBI for a short time. Many home loan rates move with it."})
    rows = []
    for n, x in enumerate(reversed(dec[-6:])):
        d = dt.date.fromisoformat(x["date"])
        rows.append([day(d), s.put(f"r{n}", x["rate"], "pct2", f"from {day(d)}"), s.put(f"c{n}", abs(x["bp"]) / 100, "pp2", day(d)), "Rise" if x["bp"] > 0 else "Cut"])
    s.table("The latest changes, newest first", ("Date", "Rate after it", "Size", "Which way"), rows, "Meetings at which the rate stayed the same are not listed.")
    s.line("Repo rate at each month's end", "pct2", "M", [("Repo rate", _steps(dec, s.today))], "Each point is the rate at the month's end; the last is today's.", ran="The repo rate")
    items = [{"claim": "A higher repo rate makes loans dearer.", "meaning": "Banks pass it on to borrowers over the following months, and pay savers more on new deposits.", "source": s.src}]
    cpi = points(((page.get("series") or {}).get("cpi") or {}).get("points"))
    if cpi:
        s.put("cpi", cpi[-1][1], "pct2", label(cpi[-1][0], "M"))
        items.append({"claim": f"Inflation was {{cpi}} in {label(cpi[-1][0], 'M')}.", "meaning": "The RBI sets the rate mainly to keep inflation near its target.", "source": s.src})
    due = _next(s, data.get("due"))
    if due:
        items.append(due)
    s.blocks.append({"kind": "points", "title": "What to know", "items": items})
    return s.out("RBI repo rate", ("What was India's CPI inflation last month?", "Chart India's inflation and repo rate since 2014."))


def _both(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    page = (data.get("macro") or {}).get("series") or {}
    start = dt.date(s.ask.get("since") or s.today.year - 10, 1, 1)
    cpi, repo = ([p for p in points((page.get(k) or {}).get("points")) if p[0] >= start] for k in ("cpi", "repo"))
    if len(cpi) < 12 or len(repo) < 12:
        return None
    s.src = s.doc.source("MoSPI (inflation) and RBI (repo rate), on FinLit's India economy page", link="/macro")
    M = lambda d: label(d, "M")          # noqa: E731
    rows = []
    for k, name, p in (("c", "CPI inflation", cpi), ("r", "Repo rate", repo)):
        hi, lo = max(p, key=lambda x: x[1]), min(p, key=lambda x: x[1])
        rows.append([name, s.put(k + "now", p[-1][1], "pct2", M(p[-1][0])), f"{{{s.put(k + 'hi', hi[1], 'pct2', M(hi[0]))}}} ({M(hi[0])})", f"{{{s.put(k + 'lo', lo[1], 'pct2', M(lo[0]))}}} ({M(lo[0])})"])
        s.ask[k] = (p, hi, lo)
    first = max(cpi[0][0], repo[0][0])
    _, chi, clo = s.ask.pop("c")
    s.ask.pop("r")
    s.blocks.append({"kind": "verdict", "text": f"India's inflation was {{cnow}} in {M(cpi[-1][0])}, with the repo rate at {{rnow}}{'' if repo[-1][0] == cpi[-1][0] else ' in ' + M(repo[-1][0])}. Since {M(cpi[0][0])}, inflation has been as high as {{chi}} ({M(chi[0])}) and as low as {{clo}} ({M(clo[0])})."})
    late = first.year > start.year or first.month > 2
    s.blocks.append({"kind": "scope", "text": "Inflation is the rise in household prices over a year. The repo rate is what banks pay to borrow from the RBI, at each month's end." + (f" FinLit holds both from {M(first)}." if late else "")})
    at = dict(repo)
    pair = [(d, at[d] - v) for d, v in cpi if d in at]
    under = [d for d, g in pair if g < 0]
    s.put("months", len(under), "count", f"since {M(first)}")
    s.put("all", len(pair), "count", f"since {M(first)}")
    s.line(f"Inflation was above the repo rate in {{months}} of {{all}} months since {M(first)}", "pct2", "M", [("CPI inflation", cpi), ("Repo rate", repo)])
    s.table(f"Now, and the range since {M(cpi[0][0])}", ("Measure", "Latest", "Highest", "Lowest"), rows)
    s.blocks.append({"kind": "points", "title": "What the lines show", "items": [
        {"claim": "Inflation was above the repo rate in {months} of {all} months.", "meaning": "In those months the rate didn't make up for the rise in prices.", "source": s.src},
        {"claim": "Inflation moves every month; the repo rate moves in steps.", "meaning": "The RBI changes it only at its meetings, and looks at where prices are heading as well as at the last figure.", "source": s.src}]})
    return s.out("Inflation and the repo rate, India", ("What is the RBI repo rate now, and when did it last change?", "What was India's CPI inflation last month?"))


# ------------------------------------------------------------------------------------------------ prices read each day
def _daily(s: _Series, pts: Points, unit: str, name: str, lead: str, scope: str, col: str, title: str, items: List[Tuple[str, str]], follow: Sequence[str], months: int = 24, note: str = "", costs: str = "") -> Optional[Dict[str, Any]]:
    if len(pts) < 20:
        return None
    (d, v), (pd, pv) = pts[-1], pts[-2]
    s.put("now", v, unit, day(d))
    s.put("prev", pv, unit, day(pd))
    year = before(pts, back(d, 1))
    if year:
        s.put("year", year[1], unit, day(year[0]))
        s.put("chg", abs(v / year[1] - 1) * 100, "pct", f"{day(year[0])} to {day(d)}")
    last = [p for p in pts if p[0] >= (year[0] if year else back(d, 1))]          # the year's own first day is in it: nothing is lower than the lowest
    hi, lo = max(last, key=lambda p: p[1]), min(last, key=lambda p: p[1])
    top = _extreme(v, hi[1], lo[1]) if year else ""
    s.blocks.append({"kind": "verdict", "text": lead.format(day=day(d), was=f"{moved(v, pv)} {{prev}} on {day(pd)}" + (f". A year earlier it was {{year}}, so {costs} {{chg}} {'more' if v >= year[1] else 'less'}" if year else "") + (f". The latest is the {top} in a year" if top else ""))})
    s.blocks.append({"kind": "scope", "text": scope})
    s.table("The latest beside earlier readings", ("Reading", col, "When"), [["Latest", "now", day(d)], ["The day before", "prev", day(pd)], *([["A year earlier", "year", day(year[0])]] if year and (year not in (hi, lo) or year[1] == v) else []),          # that day is then the highest or lowest row, told once
            *[[f"{w} in a year", s.put(k, p[1], unit, day(p[0])), day(p[0])] for w, k, p in (("Highest", "hi", hi), ("Lowest", "lo", lo)) if (p[1] != v or not top)]])
    s.line(title, unit, "M", [(name, thinned(pts)[-months - 1:])], ("Each point is the month's last reading." + (f" {note}" if note else "")), ran=title)
    s.blocks.append({"kind": "points", "title": "What to know", "items": [{"claim": c, "meaning": m, "source": s.src} for c, m in items]})
    return s.out(name, follow)


def _rupee(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    got = data.get("usdinr") or {}
    s.src = s.doc.source("FBIL reference rate, published by the RBI, on FinLit's India economy page", link="/macro")
    doc = _daily(s, points(got.get("rows")), "inr", "Rupees for one US dollar", "One US dollar cost {{now}} on {day}, {was}.",
                  "This is the official reference rate, set once each working day. A bank or card charges more than this when you buy dollars.", "Rupees for a dollar", "A US dollar",
                  [("A higher figure means a weaker rupee.", "It takes more rupees to buy the same dollar."), ("A weaker rupee cuts both ways.", "Oil, foreign travel and study cost more, and companies that earn in dollars get more rupees for them.")],
                  ("How large are India's foreign exchange reserves now?", "How much will rupee depreciation add to my US education or travel costs?"), costs="a dollar costs")
    for b in (doc or {}).get("blocks") or []:              # a dollar that costs more is a weaker rupee, and the rupee is what was asked about
        if b["kind"] == "chart":
            b["title"] = re.sub(r"^A US dollar went (up|down) from (\S+) to ([^,]+),", lambda m: f"The rupee {'weakened' if m[1] == 'up' else 'strengthened'} from {m[2]} to {m[3]} a dollar,", b["title"])
    return doc


def _gold(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    got = data.get("gold") or {}
    pts = points([(c.get("day"), str(c.get("close") or "").replace(",", "")) for c in got.get("candles") or []])
    if "gram" not in str(got.get("unit")):
        return None
    ten = [(d, v * (1 if re.search(r"\b10 ?g", str(got["unit"])) else 10)) for d, v in pts]
    s.src = s.doc.source("MCX gold futures, day's close, stored by FinLit", link="/premium/markets")
    for cid, n in (("ten", 10), ("purity", 995), ("whole", 1000), ("fine", 24), ("jewel", 22)):
        s.put(cid, n, "count", "the contract's terms" if cid != "jewel" else "usual for jewellery")
    return _daily(s, ten, "inr0", "Gold, 10 grams", "Gold closed at {{now}} for {{ten}} grams on {day}, {was}.",
                  "This is the price of the nearest gold contract on MCX, India's commodity exchange, before GST. It is for gold of {purity} parts in {whole}, close to {fine} carat.", "Rupees for ten grams", "The price of ten grams of gold",
                  [("A jeweller's price is different.", "GST and making charges come on top, and jewellery is usually {jewel} carat, which has less gold in it."), ("Two things move it.", "The world price is in dollars, so the price here also rises when the rupee weakens. The import duty is part of it too."),
                   ("The contract changes every so often.", "Each point is the price of the contract nearest to its end, and one contract can cost a little more than the last.")], ("What is the dollar-rupee rate today?", "What is a sovereign gold bond?"), costs="ten grams cost")


def _levels(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    feed = {str(x.get("code")): x for x in (data.get("level") or {}).get("items") or [] if isinstance(x, dict)}
    s.src = s.doc.source("FinLit index prices and history", link="/premium/markets")
    said, rows, charts, dates = [], [], [], []
    live = bool((data.get("level") or {}).get("marketOpen"))
    for n, code in enumerate(s.ask["codes"][:2]):
        x, pts = feed.get(code) or {}, points((data.get(code) or {}).get("rows"))
        if not isinstance(x.get("close"), (int, float)) or not x.get("date") or not isinstance(x.get("changePct"), (int, float)):
            return None
        d, name = dt.date.fromisoformat(str(x["date"])[:10]), INDEX[code][0]
        dates.append(d)
        s.put(f"now{n}", x["close"], "pts2", day(d))
        s.put(f"day{n}", abs(x["changePct"]), "pct2", day(d))
        way = "up" if x["changePct"] > 0 else "down" if x["changePct"] < 0 else "level"
        said.append([f"{'The' if not n else 'the'} {name} {'stood' if live else 'closed'} at {{now{n}}}" + (f" on {day(d)}" if not n else "") if not n else f"the {name} at {{now{n}}}", f"{way} {{day{n}}}" if way != "level" else "level with the day before"])
        year = before(pts, back(d, 1))
        yid = ""
        if year:
            s.doc.put(f"yr{n}", D.cell(round((x["close"] / year[1] - 1) * 100, 4), "pct", f"{day(year[0])} to {day(d)}", s.src, signed=True))
            yid = f"yr{n}"
        s.doc.put(f"chg{n}", D.cell(x["changePct"], "pct2", day(d), s.src, signed=True))
        rows.append([name, f"now{n}", f"chg{n}", yid])
        if year:                                           # from the very close the table's change is counted from, to the very level line one gives
            drawn = [year, *(p for p in thinned([p for p in pts if year[0] < p[0] < d]) if (p[0].year, p[0].month) not in ((year[0].year, year[0].month), (d.year, d.month))), (d, float(x["close"]))]
            charts.append((name, [(m, round(v / drawn[0][1] * 100, 2)) for m, v in drawn]))          # the first point drawn is the hundred
    if len(set(dates)) > 1:                                # one index's last close is older than the other's
        for n, t in enumerate(dates):
            said[n][0] += (f" on {day(t)}" if n else "") + (", the last close FinLit holds" if t == min(dates) else "")
    said = [", ".join(t) for t in said]
    s.blocks.append({"kind": "verdict", "text": (f"In trading now on {day(dates[0])}, {said[0][0].lower() + said[0][1:].replace(f' on {day(dates[0])}', '')}" if live else said[0]) + "".join(f", and {t}" for t in said[1:]) + "."})
    s.blocks.append({"kind": "scope", "text": ("The market is open, so these levels are still moving." if live else "These are the levels at the last close FinLit holds.") + " An index level leaves out dividends."})
    if len(rows) >= 2:
        s.table("Where they stand", ("Index", "Level", "On the day", "Over a year"), rows)
    else:
        pts, d = points((data.get(s.ask["codes"][0]) or {}).get("rows")), dates[0]
        last = [p for p in pts if p[0] >= back(d, 1)]
        if last:
            hi, lo = max(last, key=lambda p: p[1]), min(last, key=lambda p: p[1])
            s.table("Beside the past year", ("Reading", "Level", "When"), [["Latest", "now0", day(d)], ["Highest close in a year", s.put("hi", hi[1], "pts2", day(hi[0])), day(hi[0])], ["Lowest close in a year", s.put("lo", lo[1], "pts2", day(lo[0])), day(lo[0])]])
    if charts and all(len(p) >= 3 for _, p in charts):
        ways = [(name, p[-1][1] - p[0][1]) for name, p in charts]
        s.line(F.both_ran(f"The {ways[0][0]}", ways[0][1], f"the {ways[1][0]}", ways[1][1], "over the past year") if len(ways) == 2 else f"The {ways[0][0]} {'rose' if ways[0][1] > 0 else 'fell' if ways[0][1] < 0 else 'held steady'} over the past year", "pts2", "M", charts, "Each line starts at a hundred a year ago, so different levels can be compared. The points between are each month's last close.")
    s.blocks.append({"kind": "points", "title": "What to know", "items": [{"claim": "The level itself says little.", "meaning": "What tells you something is how much it has changed, in percent.", "source": s.src},
                     {"claim": "The two usually move together.", "meaning": "The Nifty 50 holds fifty large companies and the Sensex thirty, and most of the thirty are in both.", "source": s.src}]})
    return s.out(" and ".join(INDEX[c][0] for c in s.ask["codes"][:2]), ("How much has the Nifty returned this year, and over 3, 5 and 10 years?", "Is the Nifty 50 expensive now compared with its own history?"))


def _returns(s: _Series, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    code = s.ask["code"]
    pts, name = points((data.get(code) or {}).get("rows")), INDEX[code][0]
    if len(pts) < 200:
        return None
    d, v = pts[-1]
    s.src = s.doc.source("FinLit index history, daily closes", link="/premium/markets")
    s.put("now", v, "pts2", day(d))
    rows, lead, short = [], [], []
    spans: List[Tuple[str, str, dt.date, int]] = ([("ytd", "This year so far", dt.date(d.year - 1, 12, 31), 0)] if s.ask["ytd"] else []) + [(f"y{n}", "One year" if n == 1 else f"{n} years", back(d, n), n) for n in s.ask["years"]]
    for cid, what, start, n in spans:
        base = before(pts, start)
        if not base:
            short.append(n)
            continue
        tot = v / base[1] - 1
        s.doc.put(cid, D.cell(round(tot * 100, 4), "pct", f"{day(base[0])} to {day(d)}", s.src, signed=True))
        rate = ""
        if n > 1:
            s.doc.put(cid + "a", D.cell(round(((1 + tot) ** (1 / n) - 1) * 100, 4), "pct", f"{day(base[0])} to {day(d)}, a year", s.src, signed=True))
            s.put(cid + "s", abs(((1 + tot) ** (1 / n) - 1) * 100), "pct", f"{day(base[0])} to {day(d)}, a year")
            rate = cid + "a"
        elif n == 1:                                       # over one year the two are the same
            rate = cid
        if n > 1:
            lead.append((n, f"{{{cid}s}} a year over {n} years", tot >= 0))
        elif not n:
            s.put("ytds", abs(tot * 100), "pct", f"{day(base[0])} to {day(d)}")
            lead.append((0, f"{'gained' if tot >= 0 else 'lost'} {{ytds}} this year", tot >= 0))
        rows.append([what, cid, rate, day(base[0])])
    if not rows:
        return None
    year = [x for x in lead if not x[0]]
    long_up, long_down = ([t for n, t, up in lead if n and up is w] for w in (True, False))
    bits = ([year[0][1]] if year else []) + ([f"risen {', '.join(long_up[:-1]) + ' and ' + long_up[-1] if len(long_up) > 1 else long_up[0]}"] if long_up else []) + ([f"fallen {' and '.join(long_down)}"] if long_down else [])
    s.blocks.append({"kind": "verdict", "text": f"The {name} has " + (", and ".join(bits) if bits else "a level of {now}") + (f"; FinLit's daily closes for the {name} start on {day(pts[0][0])}, so {' and '.join(LONG.get(n) or F.NUMBERS[n] for n in short if n in LONG or n < len(F.NUMBERS)) or 'the longest'} years {'is' if len(short) == 1 else 'are'}n't held" if short else "") + "."})
    s.blocks.append({"kind": "scope", "text": f"These are changes in the index's level to its close on {day(d)}, without dividends, so a fund that follows it would have earned a little more before its costs."})
    s.table(f"The {name}'s price return to {day(d)}", ("Period", "In all", "A year", "From"), rows, blank="Under a year")
    longest = back(d, max([1, *[n for n in s.ask["years"] if n not in short]]))
    shown = [p for p in pts if p[0] >= longest]
    s.line(f"The {name} at each month's end", "pts2", "M", [(name, thinned(shown))], "Each point is the month's last close.", ran=f"The {name}")
    s.blocks.append({"kind": "points", "title": "What to know", "items": [{"claim": "The yearly figure is an average path.", "meaning": "No single year has to look like it, and some of the years in between can be falls.", "source": s.src},
                     {"claim": "The start date matters.", "meaning": "A period that begins just after a fall looks better than one that begins at a high.", "source": s.src}]})
    return s.out(name, ("Is the Nifty 50 expensive now compared with its own history?", "Where did the Nifty 50 and Sensex close today?"))


MADE: Dict[str, Callable[[_Series, Dict[str, Any]], Optional[Dict[str, Any]]]] = {"repo": _repo, "both": _both, "usdinr": _rupee, "gold": _gold, "index": _levels, "returns": _returns}


@D.finished
def document(ask: Dict[str, Any], data: Dict[str, Any], today: dt.date) -> Optional[Dict[str, Any]]:
    return MADE.get(ask["key"], _macro)(_Series(dict(ask), today), data)
