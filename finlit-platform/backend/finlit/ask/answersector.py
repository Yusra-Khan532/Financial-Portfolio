"""A sector explained (ANSWER-PRESENTATION.md, 4): what its companies do, how the work passes between them, who the listed ones are, what drives it,
its main risks and what to watch, from FinLit's own deep report on it, at the sections the member's plan opens. Every sentence is the report's own
with each figure a cell; a sentence that cannot be carried whole is left out. Pure: tested (tests/test_answer_sector.py)."""
from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..learn import pack
from . import answerdoc as D
from . import answerfill as F
from . import companywords as W

# how a question names a sector -> the report that covers it; the narrower names first
REPORTS: Tuple[Tuple["re.Pattern[str]", str, str], ...] = tuple((re.compile(rf"\b(?:{rx})\b", re.I), doc, name) for rx, doc, name in (
    (r"defen[cs]e|aerospace", "A-I-capital-goods--aerospace-defense", "aerospace and defence"),
    (r"auto(?:mobile)? (?:components?|parts|ancillar\w+)", "A-I-automobile-and-auto-components--auto-components", "auto components"),
    (r"auto|automobiles?|car makers?|carmakers?|two.wheelers?", "A-I-automobile-and-auto-components--automobiles", "automobiles"),
    (r"nbfcs?", "A-I-financial-services--finance", "finance company"),
    (r"insurance|insurers?", "A-I-financial-services--insurance", "insurance"),
    (r"capital markets?|brokers?|exchanges", "A-I-financial-services--capital-markets", "capital markets"),
    (r"bank(?:s|ing)?", "A-I-financial-services--banks", "banking"),
    (r"pharma\w*", "A-I-healthcare--pharmaceuticals-biotechnology", "pharmaceuticals"),
    (r"hospitals?|healthcare services", "A-I-healthcare--healthcare-services", "healthcare services"),
    (r"healthcare", "A-S-healthcare", "healthcare"),
    (r"cement", "A-I-construction-materials--cement-cement-products", "cement"),
    (r"steel", "A-I-metals-mining--ferrous-metals", "steel"),
    (r"metals?|mining", "A-S-metals-mining", "metals and mining"),
    (r"paints?", "A-B-consumer-durables--consumer-durables--paints", "paints"),
    (r"consumer durables?", "A-S-consumer-durables", "consumer durables"),
    (r"fmcg|consumer goods", "A-S-fast-moving-consumer-goods", "FMCG"),
    (r"fertili[sz]ers?|agrochemicals?", "A-I-chemicals--fertilizers-agrochemicals", "fertilisers and agrochemicals"),
    (r"chemicals?", "A-S-chemicals", "chemicals"),
    (r"textiles?|apparels?|garments?", "A-S-textiles", "textiles"),
    (r"telecom\w*", "A-I-telecommunication--telecom-services", "telecom"),
    (r"power|electricity", "A-S-power", "power"),
    (r"real estate|realty|property", "A-S-realty", "real estate"),
    (r"oil(?: (?:and|&) gas)?", "A-S-oil-gas-consumable-fuels", "oil, gas and fuels"),
    (r"railway wagons?|wagons?", "A-B-capital-goods--industrial-manufacturing--railway-wagons", "railway wagons"),
    (r"capital goods", "A-S-capital-goods", "capital goods"),
    (r"construction|infrastructure", "A-S-construction", "construction"),
    (r"airlines?|aviation", "A-B-services--transport-services--airline", "airlines"),
    (r"hotels?", "A-B-consumer-services--leisure-services--hotels-resorts", "hotels"),
    (r"retail(?:ing|ers?)?", "A-I-consumer-services--retailing", "retailing"),
    (r"software|(?-i:IT)|information technology", "A-I-information-technology--it-software", "IT software")))
_WHOLE = re.compile(r"\b(?:sectors?|industry|industries)\b", re.I)
_EXPLAINS = re.compile(r"\b(?:explain|tell me about|overview|describe|understand|introduc\w+|what (?:is|are|does)|how does|what drives|main risks?|key risks?)\b", re.I)
_OTHER = re.compile(r"\b(?:should|buy|sell|invest(?:ing)? in|best|top|performance|performing|doing|moved?|moving|fell|rose|today|week|month|results?|outlook|forecast|valu\w+|p/?e|compare\w*|versus|vs|"
                    r"my|market share|npas?|quarter|growing|grew|growth|concentrated|exposed|weak|strength|flows?|fiis?|diis?|mutual funds?|etfs?|value chain)\b", re.I)
WORDS_EACH = 42                     # one point
MOST_NAMES = 8


def asked(question: str) -> Optional[Tuple[str, str]]:
    """(the report, the sector's plain name) for a question that wants the whole sector explained, or None."""
    q = question or ""
    if not _WHOLE.search(q) or not _EXPLAINS.search(q) or _OTHER.search(q):
        return None
    from .ladder import _DEPENDS_ASKED, branch_rules
    if branch_rules() and _DEPENDS_ASKED.search(q):
        return None                                        # what it depends on is its drivers, not the whole sector (#2923, the coordinator)
    hits = [(doc, name) for rx, doc, name in REPORTS if rx.search(q)]
    if len(hits) > 1 and hits[1][0] in ("A-I-automobile-and-auto-components--automobiles", "A-S-healthcare", "A-S-chemicals", "A-S-consumer-durables"):
        hits = hits[:1] + hits[2:]                         # "auto components" also reads as "auto"
    return hits[0] if len(hits) == 1 else None             # two sectors in one question: a comparison, not this


def _paras(body: str) -> List[Tuple[str, List[str]]]:
    """(the heading a paragraph stands under or opens with, its sentences)."""
    out: List[Tuple[str, List[str]]] = []
    head = ""
    for tag, inner in re.findall(r"<(h3|p)\b[^>]*>(.*?)</\1>", body, re.S):
        if tag == "h3":
            head = _heading(inner)
            continue
        m = re.match(r"\s*<b>(.*?)</b>\s*(.*)", inner, re.S)
        own, rest = (_heading(m[1]), m[2]) if m else (head, inner)
        sents = W._split(W._flat(rest))
        if sents:
            out.append((own, [s.replace("\u27e6", "").replace("\u27e7", "") for s in sents]))
        head = ""
    return out


def _heading(raw: str) -> str:
    return re.sub(r"^\d+[.)]\s*", "", _text(raw)).rstrip(".:")


def _text(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split()).replace(" ,", ",")


class _Report:
    def __init__(self, doc_id: str, levels: Sequence[str]) -> None:
        d = pack.doc(doc_id, "full") or {}
        self.id = doc_id
        self.title, self.path, self.as_of = d.get("title") or "", d.get("path") or "", str(d.get("as_of"))[:10]
        self.open = {s["key"]: s for s in d.get("sections") or [] if s.get("access") in levels}
        self.doc = F._Doc("")
        self.n = 0

    def body(self, key: str) -> str:
        return (self.open.get(key) or {}).get("body_html") or ""

    def source(self, key: str) -> str:
        title = str(self.open[key].get("title") or "")
        return self.doc.source(f"FinLit Learn: {self.title}, {title[:1].lower() + title[1:]}", date=self.as_of, link=f"{self.path}?view=full" if "?" not in self.path else self.path)

    def line(self, key: str, sentence: str) -> str:
        """The sentence with its figures as cells, or '' when it cannot be carried: a cause it gives, or a figure left in the words."""
        sentence = re.sub(r"^The median P/E of ([\d.]+) ?\u00d7 means [^.;]*\.$", r"At the middle company the share price is \1 times a year's profit.", sentence)
        if D.CAUSAL.search(sentence) or re.search(r"\bthis report\b|\bFinLit\b|\bthe pack\b|\bclassification\b|\bteam's\b", sentence):
            return ""
        m = D._PERIOD.search(sentence)
        self.n += 1
        told = W.as_cells(self.doc, sentence.replace(" times a year's profit", "\u00d7 a year's profit"), m.group(0) if m else f"report of {D.day(self.as_of)}", self.source(key), f"t{self.n}.")
        for cid in D.refs(told):                           # "83.7\u00d7" is read out as "83.7 times"; the figure stays as the report prints it
            c = self.doc.cells[cid]
            if str(c["value"]).endswith("\u00d7"):
                self.doc.cells[cid] = D.cell(str(c["value"]).rstrip("\u00d7 "), "text", c["period"], c["source"])
                told = told.replace("{" + cid + "}", "{" + cid + "} times")
        return told

    def short(self, key: str, sentences: Sequence[str], most: int) -> str:
        """The first sentences that can be carried, up to a number of words; it stops at the first that cannot, so that none stands without the one before it."""
        out = ""
        for s in sentences:
            told = self.line(key, s)
            if not told or D.words_in(f"{out} {told}", self.doc.cells) > most:
                break
            out = f"{out} {told}".strip()
        return out

    def headed(self, key: str, most: int = 4) -> List[Tuple[str, str]]:
        """The section's own headings with their first sentences: ("Order timing and one buyer", "The ministry buys most of ..."); a section written
        without headings gives its paragraphs' first sentences."""
        out = []
        for head, sents in _paras(self.body(key)):
            told = "" if re.search(r"\b(?:stand out|for each)\b", " ".join(sents[:2])) and not head else self.short(key, sents, WORDS_EACH)
            if told and not D.typed_figure(head) and not re.search(r"\bhistory\b|\bpast cycles?\b|\byearly figures\b", head, re.I):
                out.append((head, told))
        return ([x for x in out if x[0]] or out)[:most]

    def opening(self, sents: Sequence[str]) -> Tuple[str, int]:
        """(what the sector is, in one or two sentences; how many sentences that took). A long list after a colon is left for the next block."""
        clean = [re.sub(r", as FinLit groups it,", "", s).replace("is FinLit's group for", "is the group of") for s in sents[:2]]
        if not clean:
            return "", 0
        one = clean[0]
        if len(one.split()) > 34 and ": " in one:
            one = one.split(": ", 1)[0] + "."
        told = self.line("overview", one)
        if not told or len(told.split()) > 42:
            return "", 0
        if len(told.split()) < 12 and len(clean) > 1:
            more = self.line("overview", clean[1])
            if more and D.words_in(f"{told} {more}", self.doc.cells) <= 42:
                return f"{told} {more}", 2
        return told, 1


def _low(head: str) -> str:
    """A heading inside a sentence: "US price erosion" and "GST" keep their capitals."""
    first = head.split()[0]
    return head if len(first) > 1 and first.isupper() or re.match(r"[A-Z]+[a-z]*[A-Z]", first) else head[0].lower() + head[1:]


def _point(head: str, told: str) -> str:
    return f"{head.replace(': ', ', ')}: {told}" if head else told


def _bare(text: str, name: str) -> str:
    """What a company does, without its name again: the row starts with it."""
    left = re.sub(r"^\([A-Z&]{2,10}\) ", "", text.removeprefix(name).lstrip(" ,"))
    left = re.sub(r"^is state-owned and ", "state-owned; ", left)
    left = re.sub(r"^is (?=an? |the |one |[A-Z])", "", left)
    left = re.sub(r"^(of the [^,]{3,40}), is (?=an? |the )", r"\1, ", left)
    return left[:1].upper() + left[1:] if left != text and left else text


def _kept(does: Any) -> Optional[Dict[str, Any]]:
    return {"quarters": [], "title": "company snapshots", **does} if does else None


def _snapshot_line(r: _Report, name: str, body: str) -> Optional[Dict[str, Any]]:
    """What the report's snapshot opens with, up to its first figure: "The largest bank by interest earned and loans, majority-owned by the government"."""
    first = re.sub(r"\s*\([^)]*\)", "", _text(body)).split(". ")[0]
    line = re.split(r",? (?:and )?(?:about )?worth \u20b9|,? with \d|; |: |,? \d", first)[0].rstrip(" ,.")
    line = re.sub(r",? about$", "", line)
    named = body.lstrip().startswith(("<b>", "<p><b>")) or re.match(r"(?:The|An?|India's|Makes|Sells|Runs|Builds) ", line)          # its bold opening, or a sentence that says what it is
    if not named or not 3 <= len(line.split()) <= 24 or re.search(r"\d", line) or D.CAUSAL.search(line) or re.search(r" (?:and|with|of|in|at|by|the|a|to|about)$", line):
        return None
    sec = r.open["cos"]
    return {"text": line + ".", "name": name, "quarters": [], "title": str(sec.get("title") or "company snapshots"), "report": r.title, "date": r.as_of, "link": f"{r.path}?view=full"}


def _companies(r: _Report, levels: Sequence[str]) -> Tuple[List[Tuple[str, str, Optional[Dict[str, Any]]]], Dict[str, str]]:
    """The listed companies the open parts of the report name, in its order, each with what it does where a report says it."""
    seen: Dict[str, str] = {}
    snaps = W._snapshots(r.body("cos"))                    # the report's own snapshots, which it sets in order of value; else the companies its open parts name
    for sym, name, _ in snaps if len(snaps) >= 5 else ():
        seen.setdefault(sym, name)
    for key in ("key", "overview", "cos"):
        for sym, name in re.findall(r'<a [^>]*href="/stocks/([A-Z0-9&_-]+)"[^>]*>(.*?)</a>', html.unescape(r.body(key))):
            said = re.sub(r"^Open the (.+) company report$", r"\1", _text(name))
            if not re.search(r"\b(?:open|report)\b", said, re.I):          # a link's own words ("Open the company report") are no company's name
                seen.setdefault(sym, said)
    out: List[Tuple[str, str, Optional[Dict[str, Any]]]] = []
    for sym, name in list(seen.items())[:MOST_NAMES + SPARE]:
        try:
            out.append((sym, name, _kept(W.company_words(sym, levels).get("does"))))
        except Exception:                                  # noqa: BLE001 (one report that cannot be read leaves that company's line out)
            out.append((sym, name, None))
    bodies = {s: (n, b) for s, n, b in snaps}
    out = [(s, n, d or (_snapshot_line(r, *bodies[s]) if s in bodies else None)) for s, n, d in out]
    return out, {name: f"/stocks/{sym}" for sym, name in list(seen.items())[:MOST_NAMES + SPARE]}


def _watch(r: _Report) -> List[Dict[str, Any]]:
    """The first rows of the report's own list: what to watch, why, and when it comes."""
    table = re.search(r"<tbody>(.*?)</tbody>", r.body("watch"), re.S)
    out: List[Dict[str, Any]] = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table[1], re.S) if table else []:
        c = [_text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(c) < 3:
            continue
        said = r.line("watch", f"{c[0]}: {c[1][:1].lower() + c[1][1:]}, {c[2][:1].lower() + c[2][1:] if not re.match(r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', c[2]) else c[2]}.")
        if said:
            out.append({"measure": said, "source": r.source("watch")})
        if len(out) == 3:
            break
    return out


_Q = r"(?:Jan|Apr|Jul|Oct)\u2013(?:Mar|Jun|Sep|Dec) \d{4}"
_SIZE = re.compile(r"\b(\d+) listed (?!compan(?:y|ies) in five)[^.]{0,130}?worth \u20b9 ?([\d,]+) Cr(?: together)?(?: on (\d{1,2} \w{3} \d{4})| \( (\d{1,2} \w{3} \d{4}) ?\))")
_NO_PROFIT = r"(?:(?!profit|loss|deposits|credit)[^;])"
_GROWTH = tuple(re.compile(rx) for rx in (
    rf"\b(?:[Rr]evenue|sold|took in|interest earned)\b{_NO_PROFIT}{{0,90}}?\u20b9[\d,]+ Cr{_NO_PROFIT}{{0,60}}?\b(?:(up) ([\d.]+%) on a year earlier|()([\d.]+%) more than a year earlier)",
    r"\u20b9[\d,]+ Cr of revenue in " + _Q + r", (up) ([\d.]+%) on a year earlier",
    r"\b[Rr]evenue of the \d+ [^.;]{0,70}?\b(rose) ([\d.]+%) to \u20b9"))
_MARGIN = re.compile(r"\b(?:combined )?operating margin (?:was|of) ([\d.]+%)(?:(?= in (" + _Q + r"))|(?=,? against [\d.]+% (?:a year earlier|in )))")


SHOWN = 6
SPARE = 2                       # so many more are read, for one whose business no report describes
_WORDS = {3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight"}


def _ends(quarter: str) -> str:
    """"Jul-Sep 2026" -> "2026-09-28": near enough to its last day to set two quarters, or a quarter and a date, in order."""
    return f"{quarter[-4:]}-{ {'Mar': '03', 'Jun': '06', 'Sep': '09', 'Dec': '12'}[quarter[4:7]]}-28"


def _figures(r: _Report) -> Dict[str, str]:
    """How large the sector is, how fast its companies' sales grew and what they kept, each a cell with its date, from the report's highlights."""
    text, out = _text(r.body("key")), {}
    quarters = re.findall(_Q, text)
    over = [x for x in quarters if _ends(x) <= r.as_of]        # the newest quarter that was over when the report was written
    q = max(over, key=_ends) if over else ""
    m = _SIZE.search(text)
    if m:
        src, day = r.source("key"), m[3] or m[4]
        r.doc.cells["size.n"] = D.cell(m[1], "text", f"on {day}", src)
        r.doc.cells["size.value"] = D.cell(f"\u20b9{m[2]} crore", "text", f"on {day}", src)
        out["size"] = "{size.n} listed companies are worth {size.value}"
    for s in W._split(text):
        if q not in s:
            continue
        g = next((g for g in (rx.search(s) for rx in _GROWTH) if g), None)
        if g and "growth" not in out:
            r.doc.cells["size.growth"] = D.cell(next(x for x in g.groups() if x and x.endswith("%")), "text", f"{q} against a year earlier", r.source("key"))
            out["growth"] = "{size.growth}"
        k = _MARGIN.search(s)
        if k and "margin" not in out and k[2] in (None, q):
            r.doc.cells["size.margin"] = D.cell(k[1], "text", q, r.source("key"))
            out["margin"] = "{size.margin}"
    return {**out, "quarter": q, "what": "revenue" if "financial-services" in r.id else "sales"}


def _sized(f: Dict[str, str], cells: Dict[str, Any]) -> List[str]:
    """The figures in a sentence, longest first."""
    grew = f"{f['what']} grew {f['growth']} in {f['quarter']}" if "growth" in f else ""
    kept = f"the operating margin was {f['margin']}" if "margin" in f else ""
    out = []
    if "size" in f:
        out += [f"The sector's {f['size']}; {grew}{', at ' + ('an ' if D.said(f['margin'], cells).startswith(('8', '11.', '18')) else 'a ') + f['margin'] + ' operating margin' if kept else ''}." if grew else "", f"The sector's {f['size']}; {grew}." if grew else "", f"The sector's {f['size']}."]
    elif grew:
        out += [f"The sector's {grew}{', at ' + ('an ' if D.said(f['margin'], cells).startswith(('8', '11.', '18')) else 'a ') + f['margin'] + ' operating margin' if kept else ''}.", f"The sector's {grew}."]
    return [t for t in out if t]


def _short_sentences(text: str) -> str:
    """A long list of the report's, told in shorter sentences: the same words, cut where it has a semicolon."""
    out = []
    for s in W._split(text):
        parts = s.split("; ")
        m = re.match(r"((?:Its|The) [\w ]{0,20}companies) (build|make|sell|run|provide|produce) ", s)
        if len(s.split()) <= 34 or len(parts) < 2:
            out.append(s)
        elif len(parts) == 2 and not parts[1].startswith(("and ", "or ")):
            out += [parts[0] + ".", parts[1][0].upper() + parts[1][1:]]
        elif len(parts) >= 4 and m:
            half = len(parts) // 2
            out += ["; ".join(parts[:half - 1] + [f"and {parts[half - 1]}"]) + ".", f"They also {'make' if m[2] == 'build' else m[2]} " + "; ".join(parts[half:])]
        else:
            out.append(s)
    return " ".join(out)


_WORTH = re.compile(r"\b[Ww]orth \u20b9 ?([\d,]+) Cr\b|\bAt \u20b9 ?([\d,]+) Cr it is the\b")
_ROW_GROWTH = re.compile(r"\b[Rr]evenue (?:was |of )?\u20b9[\d,]+ Cr \(([+\u2212][\d.]+%)|\b[Rr]evenue (rose|fell) ([\d.]+%) to|\b[Rr]evenue was \u20b9[\d,]+ Cr, (up|down) ([\d.]+%)")
_ROW_MARGIN = re.compile(r"\boperating margin (?:of |was )?([\d.]+%)|\b(?:an?|at an?) ([\d.]+%) (?:operating )?margin")


def _numbers(r: _Report, text: str, sym: str, quarter: str) -> Dict[str, str]:
    """One company's market value, sales growth and margin from its snapshot, each only where the snapshot gives it for this very quarter."""
    out, k = {}, "n" + re.sub(r"[^a-z0-9]", "", sym.lower())
    day = re.search(r"\d{1,2} \w{3} \d{4}", text)
    m = _WORTH.search(text)
    if m:
        r.doc.cells[f"{k}.v"] = D.cell(f"\u20b9{m[1] or m[2]} crore", "text", f"on {day[0]}" if day else f"report of {D.day(r.as_of)}", r.source("cos"))
        out["value"], out["_"] = f"{k}.v", (m[1] or m[2]).replace(",", "")
    if quarter and re.search(rf"\bQuarters are {re.escape(quarter)} unless stated", _text(r.body("cos"))) and quarter not in text:
        text = f"{quarter} {text}"
    at = text.find(quarter) if quarter else -1
    if at < 0:
        return out
    later = re.search(rf"\b(?:{_Q}|FY\d\d)\b", text[at + len(quarter):])
    part = text[at:at + len(quarter) + (later.start() if later else len(text))]
    g, o = _ROW_GROWTH.search(part), _ROW_MARGIN.search(part)
    if g:
        r.doc.cells[f"{k}.g"] = D.cell((g[1] or (g[3] or g[5] if (g[2] or g[4]) in ("rose", "up") else f"{g[2] or g[4]} {g[3] or g[5]}")).lstrip("+"), "text", f"{quarter} against a year earlier", r.source("cos"))
        out["growth"] = f"{k}.g"
    if o:
        r.doc.cells[f"{k}.m"] = D.cell(o[1] or o[2], "text", quarter, r.source("cos"))
        out["margin"] = f"{k}.m"
    return out


# companies every reader will look for in a sector, and that the exchange's classes put elsewhere
ELSEWHERE = {"A-I-capital-goods--aerospace-defense": ("Mazagon Dock and Cochin Shipyard are in FinLit's shipbuilding report.", "A-B-capital-goods--industrial-manufacturing--ship-building-allied-services")}

ELSEWHERE_LINKS = {"Mazagon Dock": "/stocks/MAZDOCK", "Cochin Shipyard": "/stocks/COCHINSHIP"}


def _largest(r: _Report, rows: Sequence[Dict[str, Any]], got: Sequence[Dict[str, str]], named: Sequence[str] = ()) -> bool:
    """Whether the report proves that no listed company outside these rows is worth more than the smallest of them: it says its snapshots are the
    largest by value, and none of the snapshots left out is worth more, but for those `named` as left out under the table."""
    body = r.body("cos")
    if not re.search(r"\blargest listed companies by (?:market )?value\b", _text(body)[:400]):
        return False
    shown, least = {x["cells"]["name"]["text"] for x in rows}, min(float(g["_"]) for g in got)
    for _, name, text in W._snapshots(body):
        m = _WORTH.search(_text(text))
        if name not in shown and name not in named and (not m or float((m[1] or m[2]).replace(",", "")) > least):
            return False
    return True


_SWINGS = re.compile(r"\b(?:revenue swings with (?:orders|deliveries)|quarter was weak after a strong year)\b")
_JOINED = re.compile(r"\b(bought|merged) ([A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,3}) (?:in ((?:\w{3} )?20\d\d)|from (\d{1,2} \w{3} 20\d\d))")
SWING = 50.0


def _swung(r: _Report, rows: Sequence[Dict[str, Any]], snaps: Dict[str, str], companies: Sequence[Tuple[str, str, Any]]) -> str:
    """Under the table, for each company whose sales moved by more than half in the quarter: what its snapshot says of it, else that nothing is held."""
    said, none = [], []
    for x in rows:
        c = r.doc.cells.get((x["cells"].get("growth") or {}).get("cell") or "")
        v = re.search(r"[\d.]+", str((c or {}).get("value") or ""))
        if not v or float(v[0]) <= SWING:
            continue
        name = x["cells"]["name"]["text"]
        text = snaps.get(next((s for s, w, _ in companies if w == name), ""), "")
        m, j = _SWINGS.search(text), _JOINED.search(text)
        if j:                                              # a business joined in the year: its sales are in the newer quarter only
            said.append(f"{name} {j[1]} {j[2]} {'in ' + j[3] if j[3] else 'from ' + j[4]}, so its sales are not like for like.")
        else:
            (said if m else none).append(f"{F.whose(name)} {m[0]}." if m else name)
    if none:
        said.append(f"One quarter's sales can swing a lot, as at {none[0] if len(none) == 1 else ', '.join(none[:-1]) + ' and ' + none[-1]}.")
    return " ".join(said)


def _years(r: _Report) -> Optional[Dict[str, Any]]:
    """A driver the report gives three years or more of, as bars; the years between that it doesn't give are named, never filled. `at` is each
    bar's place on the time axis, in years from the first."""
    for head, sents in _paras(r.body("drivers")):
        for s in sents:
            m = re.search(r"from \u20b9([\d,]+) Cr in FY(\d\d) to \u20b9([\d,]+) Cr in FY(\d\d) and (?:a record )?\u20b9([\d,]+) Cr in FY(\d\d)", s)
            if m and head and len(head.split()) <= 3 and int(m[2]) < int(m[4]) < int(m[6]):
                ys = [int(m[i]) for i in (2, 4, 6)]
                gap = [f"FY{a + 1} to FY{b - 1}" if b - a > 2 else f"FY{a + 1}" for a, b in zip(ys, ys[1:]) if b - a > 1]
                src = r.source("drivers")
                for cid, i in (("ch.first", 1), ("ch.last", 5)):
                    r.doc.put(cid, D.cell(float(m[i].replace(",", "")), "inr_cr", f"FY{m[i + 1]}", src))
                return {"kind": "chart", "form": "bar", "unit": "inr_cr", "title": F.ran(head, float(m[1].replace(",", "")), float(m[5].replace(",", "")), "{ch.first}", "{ch.last}", f", FY{ys[0]} to FY{ys[-1]}"), "x": [f"FY{y}" for y in ys], "at": [y - ys[0] for y in ys],
                        "series": [{"name": head, "values": [float(m[i].replace(",", "")) for i in (1, 3, 5)]}], "source": src, "sources": [src],
                        **({"note": f"{' and '.join(gap)} {'are' if 'to' in gap[0] or len(gap) > 1 else 'is'} not held."} if gap else {})}
    return None


@D.finished
def sector(question: str, levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    """The document, or None: no sector is asked for as a whole, or its report's opening can't be told."""
    hit = asked(question)
    if hit is None:
        return None
    r, name = _Report(hit[0], levels), hit[1]
    paras = _paras(r.body("overview"))
    if not paras:
        return None
    first, taken = r.opening(paras[0][1])
    if not first:
        return None
    risks, drivers = r.headed("risk"), r.headed("drivers")
    heads = [_low(h) for h, _ in risks if h and ": " not in h and " and " not in h and not re.match(r"(?:One|Two)\b", h)] or [_low(h) for h, _ in risks if h]
    size = _figures(r)
    chief = next((_low(h) for h, _ in risks if h and ": " not in h and not re.match(r"(?:One|Two)\b", h) and not re.search(r"\b(?:slow|fall|rise|fail|drop)$", h)), heads[0] if heads else "")          # one risk alone may hold an "and"
    tries = [f"{first} {t} One of the main risks is {chief}." for t in _sized(size, r.doc.cells)[:1]] if heads else []
    tries += [f"{first} {t} A main risk is {chief}." for t in _sized(size, r.doc.cells)] if heads else []
    tries += [f"{first} {t}" for t in _sized(size, r.doc.cells)]
    tries += [f"{first} Among its main risks are {heads[0]} and {heads[1]}."] if len(heads) > 1 else []
    tries += [f"{first} One of its main risks is {heads[0]}."] if heads else []
    verdict = next((t for t in tries if D.words_in(t, r.doc.cells) <= F.VERDICT_WORDS), first)
    rest = r.short("overview", paras[0][1][taken:], 110)
    blocks: List[Dict[str, Any]] = [{"kind": "verdict", "text": verdict, "source": r.source("overview")}, {"kind": "scope", "text": f"From FinLit's report on {name}, {D.day(r.as_of)}." + (" Growth and margin are of the companies whose results it adds up." if "{size.growth}" in verdict else "")}]
    if rest:
        told = W._split(_short_sentences(rest))            # two sentences at first sight, the rest one press away
        blocks.append({"kind": "definition", "term": "What these companies do", "text": " ".join(told[:2]), **({"detail": " ".join(told[2:])} if len(told) > 2 else {}), "source": r.source("overview")})
    chain = next(((h, s) for h, s in paras[1:] if re.search(r"\bchain\b|\bhow (?:it|the)\b|\bwho\b|\bparts?\b|\bkinds?\b", h, re.I)), None)
    if chain:
        told = r.short("overview", chain[1], 105)
        if told:
            blocks.append({"kind": "howtoread", "title": chain[0], "text": told, "source": r.source("overview")})
    companies, links = _companies(r, levels)
    if not any(t in verdict for t in ("{size.growth}", "{size.value}")) and size.get("size"):       # line one had no room for them: they are told straight after it
        blocks[1]["text"] += f" The sector's {size['size']}."
    snaps = {s: _text(t) for s, _, t in W._snapshots(r.body("cos"))}
    held = {sym: _numbers(r, snaps[sym], sym, size["quarter"]) for sym, _, _ in companies if sym in snaps}
    rows: List[Dict[str, Any]] = []
    unknown: List[Tuple[str, Dict[str, str]]] = []
    for sym, who, does in companies:
        text = W.carried(r.doc, does, f"c{re.sub(r'[^a-z0-9]', '', sym.lower())}.") if does else ""
        if len(rows) == MOST_NAMES:
            break
        if not text and (held.get(sym) or {}).get("value"):          # large enough to be named here, though no report says what it makes: named under the table, never left out in silence
            unknown.append((who, held[sym]))
        elif text and "{" not in text:
            rows.append({"cells": {"name": {"text": who}, "does": {"text": _bare(text, does["name"])}}, "good": "none", "_": held.get(sym) or {}})
            W.sourced(r.doc, does)
    got = [x.pop("_") for x in rows]
    if len(rows) >= 3:
        columns = [{"key": "name", "label": "Company", "type": "text", "priority": 1}, {"key": "does", "label": "What it does", "type": "text", "priority": 1}]
        title = "The listed companies its report names first"
        if re.search(r"\blargest (?:listed (?:\w+ )?companies )?by (?:market )?value\b", _text(r.body("cos"))[:400]):
            title = "Large listed companies its report covers"
        if all("value" in g for g in got):
            order = sorted(range(len(rows)), key=lambda i: -float(got[i]["_"]))
            rows, got = [rows[i] for i in order], [got[i] for i in order]
            count = _WORDS.get(len(rows), str(len(rows)))
            unknown = [(w, g) for w, g in unknown if float(g["_"]) > float(got[-1]["_"])]
            title = "The largest listed companies, by market value" if _largest(r, rows, got, [w for w, _ in unknown]) else f"{count} of its listed companies, largest first"
        for key, label, priority in (("value", "Market value", 2), ("growth", f"Sales growth, {size['quarter']}", 1), ("margin", f"Operating margin, {size['quarter']}", 3)):
            if sum(key in g for g in got) * 4 >= len(rows) * 3 and not (key == "margin" and hit[0].endswith(("--banks", "--finance", "--insurance"))):
                columns.append({"key": key, "label": label, "type": "number", "priority": priority})
                for x, g in zip(rows, got):
                    x["cells"][key] = {"cell": g[key]} if key in g else {"blank": "not held"}
        beside = ELSEWHERE.get(hit[0])
        note = " ".join([*(f"{w} ({{{g['value']}}}) is left out: FinLit doesn't hold what it makes." for w, g in unknown), *([beside[0]] if beside else [])])
        for x in rows[SHOWN:]:                             # six at first sight, the rest one press away
            x["detail"] = True
        swung = _swung(r, rows, snaps, companies) if any(c["key"] == "growth" for c in columns) else ""
        noted = " ".join(t for t in (swung, note) if t)
        table = {"kind": "table", "title": title, "columns": columns, **({"note": noted} if noted else {}), "rows": rows, "source": r.source("overview")}
        blocks.insert(2, table)                            # the companies come first, then what they do
        if beside:
            other = pack.doc(beside[1], "full") or {}
            aside = r.doc.source(f"FinLit Learn: {other.get('title')}", date=str(other.get("as_of"))[:10], link=f"{other.get('path')}?view=full")
            table["sources"] = [r.source("overview"), aside]
    if len(drivers) >= 2 and len(risks) >= 2:
        blocks.append({"kind": "twosides", "left": {"title": "What drives it", "points": [_point(*d) for d in drivers]}, "right": {"title": "The main risks", "points": [_point(*x) for x in risks]}, "source": r.source("risk")})
    chart = _years(r) if "drivers" in r.open else None
    if chart:
        blocks.append(chart)
    watch = _watch(r)
    if watch:
        blocks.append({"kind": "watch", "items": watch})
    if not {"drivers", "risk"} & set(r.open):
        blocks.append({"kind": "nothold", "text": "What drives these companies and their main risks are in the full report, in sections your plan doesn't open."})
    used = {i for b in blocks for i in D._cell_ids(b)}
    cells = {k: c for k, c in r.doc.cells.items() if k in used}
    told_by = {c["source"] for c in cells.values()} | {b["source"] for b in blocks if b.get("source")} | {i["source"] for i in watch} | {W.sourced(r.doc, d) for _, w, d in companies if d and any(x["cells"]["name"]["text"] == w for x in rows)}
    if len(rows) >= 3 and hit[0] in ELSEWHERE:
        told_by.add(aside)
    if drivers:
        told_by.add(r.source("drivers"))
    shown = str(blocks)
    blocks += [{"kind": "sources", "items": [s for s in r.doc.sources if s["id"] in told_by]},
               {"kind": "followups", "items": [{"text": f"How were {F.whose(w)} latest results?"} for _, w, _ in companies[:2]] + [{"text": f"Compare {companies[0][1]} and {companies[1][1]}"}] if len(companies) > 1 else [{"text": "What is a P/E ratio?"}, {"text": "What is market value?"}]}]
    links = {n: to for n, to in {**links, **ELSEWHERE_LINKS}.items() if n in shown}
    return D.with_sources({"v": D.VERSION, "type": "sector", "subject": {"kind": "market", "id": re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"), "name": name[0].upper() + name[1:]}, "private": False, "cells": cells, "blocks": blocks, **({"links": links} if links else {})})
