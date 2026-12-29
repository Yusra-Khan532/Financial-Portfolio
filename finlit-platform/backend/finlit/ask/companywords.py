"""What FinLit's own industry reports say about one company (the coordinator, 27 Dec 2026): what it does in one line, and whole sentences about it
from the report's company snapshots, results, margins, balance sheet, risks and what to watch, each with its report, section, date and link.

    company_words(symbol, levels) -> {"does": {...} | None, "said": [{text, section, title, report, date, link, quarters, live}]}

Rules: a sentence is the report's own, whole, and about this company alone (its snapshot, or a sentence that opens with its name and links no other
company); one that holds a figure that moves with the share price (class "lv") is left out, as the written value is of the day the report was written;
"does" may lose a tail about value ("..., and is worth ..."), never a word of what it says before it; a held section is never read, and a section is
read only at the access levels the member's plan opens (learn/search.access_levels; the snapshots are "paid"), so nobody is told what their plan
does not show. The reports are read one at a time when a company is asked for; only the list of which report covers which company is kept.
Pure over the report files: tested (tests/test_company_words.py)."""
from __future__ import annotations

import html
import re
from functools import lru_cache
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..learn import pack
from . import answerdoc as D

SECTIONS = ("cos", "quarter", "profit", "bs", "money", "drivers", "policy", "risk", "watch")
_H3 = re.compile(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|\Z)", re.S)
_LINK = re.compile(r'<a [^>]*href="/stocks/([^"#?]+)[^"]*"[^>]*>(.*?)</a>', re.S)
_LIVE = re.compile(r'<span class="lv"[^>]*>(.*?)</span>', re.S)
_OPEN = re.compile(r"^\s*(?:Open (?:the|its)|Its company report|See (?:the|its)|Full figures)\b.{0,90}\breport\b", re.I)
_LABEL = re.compile(r"^(?:What it (?:does|is|makes|sells)|The business|Business)\s*[.:]\s*", re.I)
_ENDS = re.compile(r"(?<!\bLtd)(?<!\bCo)(?<!\bInc)(?<!\bNo)(?<!\bRs)(?<!\bSt)(?<!\bDr)(?<!\bMr)(?<!\bvs)(?<=[.!?])\s+(?=[A-Z\u20b9\u201c0-9])")
_QUARTER = re.compile(r"\b(Jan|Apr|Jul|Oct)[\u2013-](Mar|Jun|Sep|Dec) (20\d\d)\b")
# where a line about the business turns to its value, its size or its source
_TAIL = re.compile(r"(?:[,;]\s*|\s+)(?:and\s+)?(?:it\s+)?(?:(?:is|was|are)\s+)?worth\b.*$|[,;]?\s*(?:as|by|in|from) (?:FinLit's|the) (?:report|Quick view)\b[^,;]*|"
                   r"[,;]\s*(?:and\s+)?(?:it is\s+)?the (?:sub-industry|sector|industry|group|macro sector)'s (?:\w+[ -]){0,3}(?:largest|biggest|smallest)\b.*$|"
                   r"[,;]?\s*(?:and (?:is )?)?(?:the|one of the|one of \w+) [^,;]{0,60}\b(?:here|of the (?:group|sector|sub-industry|industry))\b.*$|"
                   r"[,;]?\s*\(?(?:as|by|in|from)? ?the (?:team's|pack's) [\w' ]+\)?|\s*\((?:company website|annual report[^)]*)\)|"
                   r"[,;]?\s*and is (?:the|India's) \w+(?: \w+)? company by value.*$|[,;]?\s*FinLit's [\w ]*(?:report|pack|review) (?:says|notes|states)|"
                   r"[,;]?\s*(?:the Quick view (?:states|says|notes)|FinLit's (?:report|Quick view)(?: of [\w ]+)? (?:states|says))\b", re.I)
_NOT_BUSINESS = re.compile(r"\b(?:FinLit|sources?|here|classif\w+|this group|the (?:group|sector|macro sector)\b(?! of)|sub-industry|lost money|small company|revenue|sales (?:rose|fell|grew)|profit|loss(?:es)?|margins?|shares? (?:rose|fell|moved)|market value|worth|snapshot|quarters?|yearly|"
                           r"do(?:es)? not|not describe|Quick view|P/E|NSE class\w*)\b", re.I)
_BUSINESS = re.compile(r"\b(?:mak(?:e|es|er|ers|ing)|sell(?:s|er|ing)?|produc\w+|manufactur\w+|provid\w+|suppl\w+|runs?|running|operat\w+|build\w*|own(?:s|er|ing)?|publish\w*|lend\w*|insur\w+|"
                       r"bank\w*|trad(?:es|er|ing)|distribut\w+|develop\w*|design\w*|offers?|mines?|miner|mining|refin\w+|generat\w+|transmi\w+|invest\w*|holds?|holding|manag\w+|retail\w*|chain|"
                       r"brands?|service\w*|arm|hotels?|hospitals?|hospital|platform|exchange|broker\w*|carr(?:y|ies)|ships?|shipping|yard|agency|contractor|software|exports?|import\w*|process\w*|"
                       r"spins?|weaves?|grows?|earns?|rents?|leas\w+|constructs?|explor\w+|drills?|teach\w*|trains?|school\w*|restaurants?|airline|port|ports|utility|dealer|packag\w+|assembl\w+|"
                       r"describes itself|calls itself|unit|subsidiary)\b", re.I)
_PRAISE = re.compile(r"\b(?:leading|best|premier|renowned|world.class|finest|trusted)\b", re.I)


def _flat(body: str) -> str:
    """Words without tags; a live figure keeps its place as a mark, so its sentence is known."""
    text = re.sub(r"<table.*?</table>", " ", body, flags=re.S)
    text = _LIVE.sub(lambda m: "\u27e6" + m.group(1) + "\u27e7", text)
    text = re.sub(r"</(?:p|li|h\d|div|dt|dd)>", "\n", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def _split(text: str) -> List[str]:
    out = []
    for para in text.split("\n"):
        out += [s.strip() for s in _ENDS.split(" ".join(para.split())) if s.strip()]
    return out


def _symbol(raw: str) -> str:
    return html.unescape(raw).upper().rstrip(",.;:)")


def _snapshots(body: str) -> List[Tuple[str, str, str]]:
    """(symbol, name, the snapshot's own HTML) for each company of the "cos" section: the company its heading links, else the one its last "open
    the company report" link and its live figures name."""
    out = []
    for head, text in _H3.findall(body):
        name = html.unescape(re.sub(r"<[^>]+>", "", head)).split(" \u00b7 ")[0].strip()
        name = re.sub(r"^\d{1,3}\. ", "", re.sub(r"\s*\((?!India\b)[^)]*\)$", "", name))
        m = _LINK.search(head)
        links = [(s, t) for s, t in _LINK.findall(text)]
        opens = {_symbol(s) for s, t in links if "report" in t.lower()}
        live = {_symbol(s) for s in re.findall(r'data-lv="c:([^":]+):', text)}
        # with no link in the heading, everything that names a company must name the same one: a part about several is nobody's snapshot
        only = opens | live
        sym = _symbol(m.group(1)) if m else next(iter(only)) if len(only) == 1 else ""
        if sym and name and not re.match(r"(?:The (?:next|other|rest|water|largest|smaller|unlisted)|Unlisted|Other|Beyond)\b", name) and " in more detail" not in name:
            out.append((sym, name, text))
    return out


@lru_cache(maxsize=1)
def _seed_index() -> Dict[str, Tuple[str, ...]]:
    out: Dict[str, List[str]] = {}
    for doc_id, path in pack._deep_files().items():
        for sym in _linked(path.read_text(encoding="utf-8")):
            out.setdefault(sym, []).append(doc_id)
    return {k: tuple(v) for k, v in out.items()}


def _linked(raw: str) -> set:
    return {_symbol(s) for s in re.findall(r"/stocks/([^\"'\\\s<>?#/]+)", raw)}


@lru_cache(maxsize=4)
def _laid_index(digest: str) -> Dict[str, Tuple[str, ...]]:
    """The same for the reports the nightly run has published over the repo's, by their digest."""
    out: Dict[str, List[str]] = {}
    for doc_id, d in pack.OVERLAY.items():
        for sym in _linked(" ".join(str(s.get("body_html") or "") for s in d.get("sections") or [])):
            out.setdefault(sym, []).append(doc_id)
    return {k: tuple(v) for k, v in out.items()}


_LEVEL = {"A-B": 0, "A-I": 1, "A-S": 2, "A-M": 3}


def reports_of(symbol: str) -> List[str]:
    """The reports that link this company, the narrowest group first."""
    held = set(_seed_index().get(symbol, ())) | set(_laid_index(pack.overlay_digest()).get(symbol, ()))
    return sorted(held, key=lambda i: (_LEVEL.get(i[:3], 9), i))


def business_line(text: str, name: str) -> str:
    """What the company does, from the opening of its snapshot: "A maker of plywood, worth ..." becomes "Century Plyboards is a maker of plywood.";
    '' when the opening does not say, or says it with a figure or in praise."""
    for s in _split(text)[:2]:
        said = re.sub(r",? worth \u20b9\u27e6[^\u27e7]*\u27e7 Cr, (?=(?:is|was|makes|sells|runs|provides)\b)", " ", _LABEL.sub("", s))
        said = re.sub(r" and (?:a (?:third|quarter|half)|the largest company)[^,;.]*\b(?:group|sector)\b[^,;.]*,", ",", said)
        said = _TAIL.sub("", said).strip(" ,;.")
        if not said or "\u27e6" in said or _NOT_BUSINESS.search(said) or _PRAISE.search(said) or _QUARTER.search(said) or D.typed_figure(said) or not _BUSINESS.search(said) or not 3 <= len(said.split()) <= 45:
            continue
        if re.search(r"\b(?:that|which|and|or|is|the|of|by|in|to|with|a|an)$", said):
            continue
        first = said.split()[0]
        if re.match(r"(?:An?|The)\b", said) and not re.match(r"^(?:An?|The) .{0,40}?\b(?:is|was|makes|sells|runs)\b", said):
            said = f"{name} is {said[0].lower() + said[1:]}"
        elif re.match(r"(?:India|[A-Z][a-z]+)(?:'s|\u2019s) (?:largest|second|third|oldest|biggest|only|state)", said):
            said = f"{name} is {said}"
        elif re.fullmatch(r"It|The company", first):
            said = name + said[len(first):]
        elif re.fullmatch(r"[A-Z][a-z]+s,?", first) and first.lower().rstrip(",") in _VERBS:
            said = f"{name} {said[0].lower() + said[1:]}"
        elif not re.search(r"\b(?:is|are|was|makes?|sells?|runs?|provides?|" + "|".join(_VERBS) + r")\b", said):
            continue
        if not said.lower().startswith(re.sub(r"^The ", "", name).split()[0].lower()) and not said.startswith("The " + name.split()[0]):
            continue                                                    # a line that opens with something else does not stand alone
        return said + "."
    return ""


_VERBS = ("makes sells runs provides produces publishes builds owns operates supplies offers distributes manufactures develops designs mines refines generates transmits lends insures "
          "invests holds manages retails trades exports imports processes spins weaves grows earns rents leases constructs explores drills teaches trains carries ships packages assembles "
          "collects transports brews distils bottles prints buys arranges lets hires installs moves imports breeds hatches crushes mills casts forges tests treats stores delivers serves "
          "handles finances writes broadcasts creates organises organizes licenses franchises").split()


def _names(d: Dict[str, Any], symbol: str, name: str) -> List[str]:
    """What this company is called in the report: its heading, the words linked to its page, and its first word when no other company starts with it."""
    texts: Dict[str, set] = {}
    for s in d.get("sections") or []:
        for raw, t in _LINK.findall(str(s.get("body_html") or "")):
            t = html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
            if "report" not in t.lower() and len(t) > 2:
                texts.setdefault(_symbol(raw), set()).add(t)
    mine = {name, *texts.get(symbol, set())} - {""}
    heads = {n for _, n, _ in _snapshots(next((str(s.get("body_html") or "") for s in d.get("sections") or [] if s.get("key") == "cos"), ""))}
    others = {t.split()[0].lower() for k, v in texts.items() if k != symbol for t in v} | {n.split()[0].lower() for n in heads if n != name}
    pair = re.fullmatch(r"([A-Z])\w+ (?:&|and) ([A-Z])\w+", name)          # "Larsen & Toubro" is written "L&T" too
    if pair:
        mine.add(f"{pair[1]}&{pair[2]}")
    first = name.split()[0] if name else ""
    if len(first) >= 4 and first.lower() not in others and first.lower() not in _COMMON:
        mine.add(first)
    return sorted(mine, key=len, reverse=True)


_COMMON = frozenset("india indian national bharat general united first asian global modern standard international royal star sun home food steel power gold super new city state bank union central".split())


def _about(sentence: str, names: Sequence[str]) -> bool:
    """A sentence that opens with the company's name, and not with a longer name that starts the same way."""
    n = next((n for n in names if sentence.startswith(n)), "")
    return bool(n) and bool(re.match(r"(?:'s\b|\u2019s\b|'|,)|\s+(?:\(|[a-z0-9\u20b9])", sentence[len(n):]))


_THIN = re.compile(r"(?:'s|\u2019s) (?:was|were|is|are|fell|rose|held|has|had|went|ran|stayed|peaked|also)\b|^.{3,50}? \(\d|\bthe team's\b|\bhere\b|\b(?:this|the) (?:group|sum|total)\b|\bthe \d+ companies\b|"
                   r"\bfact file\b|\bthis report\b|\b(?:above|below)[.,]|\bfar the largest\b|\bcarr(?:y|ies) the (?:most|least)\b", re.I)


def _others(d: Dict[str, Any], symbol: str, names: Sequence[str]) -> Any:
    """A pattern of every other company the report names, by its full name or the words it is linked by."""
    texts = set()
    for s in d.get("sections") or []:
        for raw, t in _LINK.findall(str(s.get("body_html") or "")):
            t = html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
            if _symbol(raw) != symbol and "report" not in t.lower() and len(t) > 2:
                texts |= {t, t.split()[0]} if len(t.split()[0]) > 4 and t.split()[0].lower() not in _COMMON else {t}
    mine = " ".join(names)
    texts = {t for t in texts if t not in mine}
    return re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, texts), key=len, reverse=True)) + r")\b") if texts else None


def _alone(sentence: str, name: str) -> str:
    """A snapshot's sentence that can stand by itself: "Its other income fell" is told with the company's name."""
    s = re.sub(r"^Its\b", _whose(name), sentence)
    return re.sub(r"^(?:It|The company)\b(?!')", name, s)


def _whose(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def _shown(d: Dict[str, Any], levels: Sequence[str]) -> List[Dict[str, Any]]:
    return [s for s in d.get("sections") or [] if s.get("key") in SECTIONS and not s.get("held") and s.get("access") in levels]


_TONNES = re.compile(r"(?<![\d,.])(\d{1,3}(?:,\d{3})+)((?:, | and | to )(\d{1,3}(?:,\d{3})+))? thousand tonnes\b")


def _millions(m: "re.Match[str]") -> str:
    """"33,000 and 35,200 thousand tonnes" as people say it: "33 and 35.2 million tonnes", the same amounts."""
    def of(n: str) -> str:
        return f"{int(n.replace(',', '')) / 1000:.3f}".rstrip("0").rstrip(".")
    return of(m[1]) + (m[2].replace(m[3], of(m[3])) if m[2] else "") + " million tonnes"


def company_words(symbol: str, levels: Sequence[str] = ("free",)) -> Dict[str, Any]:
    """See the module. {"does": None, "said": [], "beside": []} when no report the member may read is about the company."""
    does: Optional[Dict[str, Any]] = None
    said: List[Dict[str, Any]] = []
    beside: List[Dict[str, Any]] = []                 # sentences that name it with others: "Contract manufacturers such as Dixon, Amber and PG ..."
    facts: List[Dict[str, Any]] = []                  # what the report's opening says of it by name: read for its figures, never told as a sentence
    makes: Optional[Dict[str, Any]] = None
    brands: Optional[Dict[str, Any]] = None
    seen: set = set()
    for doc_id in reports_of(symbol):
        d = pack.doc(doc_id, "full")
        if not d or not re.fullmatch(r"/learn/[\w/-]+", str(d.get("path") or "")):
            continue
        parts = _shown(d, levels)
        cos = next((s for s in d.get("sections") or [] if s.get("key") == "cos"), None)
        mine = [(n, h) for s, n, h in _snapshots(str((cos or {}).get("body_html") or "")) if s == symbol]
        base = {"report": str(d.get("title") or ""), "date": str(d.get("as_of") or "")[:10], "link": f"{d['path']}?view=full"}
        names = _names(d, symbol, mine[0][0] if mine else "")
        others = _others(d, symbol, names)
        whole = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, names)) + r")(?!\w)") if names else None
        for s in [s for s in d.get("sections") or [] if s.get("key") in ("key", "overview", "faq") and not s.get("held") and s.get("access") in levels] if whole else ():
            for x in _split(_flat(str(s.get("body_html") or ""))):
                if whole.search(x) and "\u27e6" not in x and not (others and others.search(x)):
                    facts.append({"text": x, "section": s["key"], "title": str(s.get("title") or ""), "quarters": [f"{a}\u2013{b} {y}" for a, b, y in _QUARTER.findall(x)], **base})
        for s in [s for s in d.get("sections") or [] if s.get("key") in ("overview", "faq") and not s.get("held") and s.get("access") in levels] if not makes else ():               # its line stands in a section this plan doesn't open: what an open one says it makes
            for name in sorted(names, key=len, reverse=True):
                m = re.search(rf"(?:^|[.:;] |\?\s*){re.escape(name)}(?: \(India\))? ((?:(?:makes|sells|runs|builds) [a-z]|owns the [A-Z]|earns most of its )[^.;:\u20b9\d\u27e6]{{12,140}}?)(?=, and [A-Z]|[.;])", _flat(str(s.get("body_html") or "")))
                if m:
                    makes = {"text": f"{name} {m[1]}.", "section": s["key"], "title": str(s.get("title") or ""), "name": name, **base}
                    break
                m = re.search(rf"(?<!\w){re.escape(name)} \(([A-Z][a-z]+(?:, [A-Z][a-z]+)* and [A-Z][a-z]+)\)", _flat(str(s.get("body_html") or ""))) if not brands else None
                if m:                                      # "Eternal (Zomato and Blinkit)": the names it is known by, when no sentence says what it does
                    brands = {"text": f"{name} is the company behind {m[1]}.", "section": s["key"], "title": str(s.get("title") or ""), "name": name, **base}
        for s in parts:
            key = s["key"]
            if key == "cos":
                got = [_alone(x, n) for n, h in mine for x in _split(_flat(h))]
                if mine:
                    line = business_line(_flat(mine[0][1]), mine[0][0])
                    # the narrowest report's line, unless a wider one says clearly more ("is the largest private bank" says little)
                    if line and len(line.split()) <= 30 and (does is None or len(does["text"].split()) < 9 < len(line.split())):
                        does = {"text": line, "section": key, "title": str(s.get("title") or ""), "name": mine[0][0], **base}
            else:
                got = [x for x in _split(_flat(str(s.get("body_html") or ""))) if _about(x, names)]
            told: List[str] = []                                        # a snapshot's sentence with no quarter of its own is about the one named before it
            for x in got:
                own = [f"{a}\u2013{b} {y}" for a, b, y in _QUARTER.findall(x)]
                told = own or (told if key == "cos" and not re.search(r"\bFY\d\d\b", x) else [])
                if "\u27e6" in x or _OPEN.match(x) or x in seen or not 5 <= len(x.split()) <= 60 or not x.endswith((".", "!")) or "FinLit's sources do" in x or _THIN.search(x) or (others and others.search(x)):
                    continue
                seen.add(x)
                said.append({"text": x, "section": key, "title": str(s.get("title") or ""), "quarters": told, **base})
            for x in _split(_flat(str(s.get("body_html") or ""))) if key != "cos" and whole else ():
                if whole.search(x) and x not in seen and "\u27e6" not in x and not _OPEN.match(x) and 8 <= len(x.split()) <= 45 and x.endswith(".") and "FinLit's sources do" not in x and \
                        not re.search(r"\bthe team's\b|\bhere\b|\b(?:this|the) group\b|\bthis report\b|\b(?:above|below)[.,]|\bFinLit's report of\b", x):
                    seen.add(x)
                    beside.append({"text": x, "section": key, "title": str(s.get("title") or ""), "quarters": [f"{a}\u2013{b} {y}" for a, b, y in _QUARTER.findall(x)], **base})
    makes = makes or brands
    pair = re.fullmatch(r"([A-Z])\w+ (?:&|and) ([A-Z])\w+", does["name"]) if does else None
    if pair and does:                                 # one name for one company: "L&T" is told as "Larsen & Toubro"
        for s in said + beside + facts:
            s["text"] = re.sub(rf"\b{pair[1]}&{pair[2]}\b(?! [A-Z])", does["name"], s["text"])
    for w in [*said, *beside, *facts, *([does] if does else []), *([makes] if makes else [])]:
        w["text"] = _TONNES.sub(_millions, w["text"])
    return {"does": does, "said": said, "beside": beside, "facts": facts, **({"makes": makes} if makes and does is None else {})}


_OF_SEVERAL = re.compile(r"(?:\((?P<a>[^()]{3,160})\)|\u2014 (?P<b>[^\u2014.;]{3,160}) \u2014)(?: and [^.;()]{3,40} \([^()]{3,160}\),?)? (?P<verb>lend|earn|sell|make|run|build) (?P<rest>[a-z][^.;:()\u20b9\d\u27e6]{15,140})(?=[.;])")


def one_of_several(symbol: str, levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    """What a report says of the company and a few others together, told of this one: "The largest \u2014 HDFC Bank, ICICI Bank, Kotak and Axis \u2014 lend
    across homes, cars ..." is "HDFC Bank lends across homes, cars ...". Only a sentence that lists them by name and says one thing of them all."""
    for doc_id in reports_of(symbol):
        for view in ("quick", "full"):
            d = pack.doc(doc_id, view)
            if not d or not re.fullmatch(r"/learn/[\w/-]+", str(d.get("path") or "")):
                continue
            names = sorted(_names(pack.doc(doc_id, "full") or d, symbol, ""), key=len, reverse=True)
            for s in d.get("sections") or []:
                if s.get("key") not in ("what", "overview") or s.get("held") or s.get("access") not in levels:
                    continue
                for x in _split(_flat(str(s.get("body_html") or ""))):
                    m = _OF_SEVERAL.search(x)
                    listed = [t.strip() for t in re.split(r", | and ", (m["a"] or m["b"]))] if m else []
                    name = next((n for n in names if n in listed), "")
                    if m and name and len(listed) >= 2 and not re.search(r"^up\b|\b(?:some|others?|each|both|they|their)\b", m["rest"]):          # one thing said of them all, or nothing
                        return {"text": f"{name} {m['verb']}s {m['rest']}.", "name": name, "section": s["key"], "title": str(s.get("title") or ""), "report": str(d.get("title") or ""),
                                "date": str(d.get("as_of") or "")[:10], "link": d["path"] + ("?view=full" if view == "full" else "")}
    return None


# ------------------------------------------------------------------------------------------------ into an answer document
_SPAN = {"03": "Jan\u2013Mar", "06": "Apr\u2013Jun", "09": "Jul\u2013Sep", "12": "Oct\u2013Dec"}
_CUE = re.compile(r"\b(?:after (?:a|an|the|\u20b9|smaller|larger|higher|lower|its)|because|due to|owing to|as (?:its|the|higher|lower)|on (?:higher|lower|weaker|stronger|refining|better)|cited|named|linked to|"
                  r"includes?|included|excluding|excise|moderated|held a one-off|follows)", re.I)
_TOPIC = {"profit": re.compile(r"\b(?:profit|loss|lost|margin|earned)\b", re.I), "sales": re.compile(r"\b(?:revenue|sales|demand|sold)\b", re.I)}
_FIGURE = re.compile(r"[\u20b9$]?[+\u2212-]?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|\u00d7|(?:lakh )?Cr\b|crore\b|lakh\b|million\b|billion\b|bn\b|Mt\b|points?\b|times\b))?")


def quarter_name(end: Any) -> str:
    """"Jul-Sep 2026" from a quarter's end, as the reports write it."""
    iso = str(end)[:10]
    return f"{_SPAN[iso[5:7]]} {iso[:4]}" if iso[5:7] in _SPAN else ""


def behind(words: Any, end: Any, topics: Sequence[str] = ("profit", "sales"), most: int = 2) -> List[Dict[str, Any]]:
    """The sentences that say what lies behind this very quarter's result, those on the first topic first; never one about another quarter, and
    never two that rest on the same figures."""
    q = quarter_name(end)
    out: List[Dict[str, Any]] = []
    held = [w for w in (words or {}).get("said") or [] if q and w["quarters"] and w["quarters"][0] == q and w["section"] in ("cos", "quarter", "profit", "money", "risk") and _CUE.search(w["text"])]
    name = str(((words or {}).get("does") or {}).get("name") or "").split(" ")[0]          # what the company said of its own business, told in a sector's drivers
    held += [w for w in (words or {}).get("beside") or [] if q and name and w["quarters"][:1] == [q] and w["section"] == "drivers" and re.search(rf", {re.escape(name)} said on \d", w["text"])]

    def rank(w: Dict[str, Any]) -> Tuple[int, bool, int, int]:
        t = next((i for i, k in enumerate(topics) if _TOPIC[k].search(w["text"])), len(topics))
        return t, bool(re.search(r"\bFY\d\d\b", w["text"])), -len(_CUE.findall(w["text"])), len(w["text"])
    seen: set = set()
    if told_since([w["text"] for k in ("said", "beside") for w in (words or {}).get(k) or []])[0]:          # its margins are not set side by side across the duty
        held, most = [w for w in held if not re.search(r"\bmargins?\b", w["text"])], 1          # and the duty is told once
    for w in sorted(held, key=rank):
        figs = set(re.findall(r"\d[\d,.]*\d", _QUARTER.sub("", w["text"])))
        if rank(w)[0] == len(topics) or (figs and len(figs & seen) * 2 > len(figs)):
            continue
        seen |= figs
        out.append(w)
    return out[:most]


_GAIN = re.compile(r"\b(?:included|includes|excluding|without) an? (?:non-operating |larger |smaller )?((?:fair-value |investment )?gain)\b", re.I)


# a duty that sits inside the sales a company reports: from then on its sales and its margin count something they did not count before
_DUTY = r"(?:excise|duty|duties|cess)"
_INSIDE = re.compile(rf"\brevenue includes (?:the )?[^.;]{{0,40}}\b{_DUTY}\b|\b{_DUTY}\b[^.;]{{0,80}}\b(?:sits |is )?(?:inside|included in)\b[^.;]{{0,40}}\b(?:revenue|sales)\b", re.I)
_SINCE = re.compile(rf"\b{_DUTY}\b(?: duty)?(?: began on| of| from| since) (\d{{1,2}} [A-Z][a-z]{{2}} \d{{4}})")


def told_since(texts: Sequence[str]) -> Tuple[str, str]:
    """("2026-02-01", "1 Feb 2026"): the day a duty came into the sales a company reports, by what is told of that company; ('', '') when nothing
    says so. Both halves must be told: that the duty is inside its sales, and since when."""
    if not any(_INSIDE.search(t) for t in texts):
        return "", ""
    days = {m[1] for t in texts for m in [_SINCE.search(t)] if m}
    if len(days) != 1:                                     # two days told: which one is the duty's is not guessed
        return "", ""
    said = days.pop()
    d, m, y = said.split()
    return (f"{y}-{D.MONTHS.index(m) + 1:02d}-{int(d):02d}", said) if m in D.MONTHS else ("", "")


@lru_cache(maxsize=4096)
def _counted(symbol: str, digest: str) -> Tuple[str, str]:
    words = company_words(symbol, ("free", "paid"))
    return told_since([w["text"] for w in [*words["said"], *words["beside"]]])


def counted(symbol: str) -> Tuple[str, str]:
    """The same for a company on FinLit's list. It says how a figure on the page is to be read, so it does not hang on the member's plan: a margin
    that fell on paper must not be told to anyone as a margin that fell."""
    return _counted(symbol, pack.overlay_digest()) if symbol else ("", "")


_NET = re.compile(r"(?<!cigarette )\b(?:net revenue(?:, after [^,;]{3,40}, of| was| of)?|revenue net of excise at) \u20b9([\d,]+) Cr(?: \((?P<s>[+\u2212-])(?P<a>[\d.]+)%\)|, (?P<w>up|down) (?P<about>about )?(?P<b>[\d.]+)%)")


def net_revenue(words: Any, end: Any) -> Optional[Tuple[float, Optional[float], Dict[str, Any]]]:
    """(Rs crore, the change on a year earlier in percent or None, the sentence): what the company put its sales at after the duty it collects, for
    this very quarter. A change given only roughly is left out."""
    q = quarter_name(end)
    for w in [*((words or {}).get("said") or []), *((words or {}).get("beside") or [])]:
        m = _NET.search(w["text"]) if w["quarters"] == [q] else None
        if m and "revenue" in w["text"][:m.start()]:           # beside the revenue that counts the duty
            size = None if m["about"] else float(m["a"] or m["b"])
            return float(m[1].replace(",", "")), None if size is None else -size if m["s"] in ("-", "\u2212") or m["w"] == "down" else size, w
    return None


def gains(words: Any) -> Dict[str, Tuple[str, Dict[str, Any]]]:
    """{"Jul-Sep 2025": ("a fair-value gain", the sentence)}: the quarters whose profit a report says held a gain on an investment."""
    out: Dict[str, Tuple[str, Dict[str, Any]]] = {}
    for w in [*((words or {}).get("said") or []), *((words or {}).get("beside") or [])]:
        m = _GAIN.search(w["text"])
        if m and len(w["quarters"]) == 1 and re.search(r"\bprofit\b", w["text"], re.I) and ("fair-value" in m[1] or w["quarters"][0] not in out):
            if w["quarters"][0] not in out or "fair-value" not in out[w["quarters"][0]][0]:
                out[w["quarters"][0]] = (f"a{'n' if m[1][0] in 'iI' else ''} {m[1].lower()}", w)
    return out


_AFTER = (re.compile(r"\bnet profit\b(?:[^.;]|\.(?=\d))*?\b(rose|grew|jumped|fell|dropped|declined)\b(?:[^.;]|\.(?=\d))*?\b(after (?:[^.;,]|[.,](?=\d))+)", re.I), re.compile(r"\bmade a (loss) (after (?:[^.;,]|[.,](?=\d))+)", re.I))


_GOOD_FOR_PROFIT = r"\b(?:[\w-]+ ){0,3}?(?:incomes?|sales|demand|margins?|volumes?|revenue|gains?|profits?|orders|prices realised)\b"
_LESS = re.compile(r"\b(?:lower|weaker|smaller|slower|falling|fewer|reduced)\b " + _GOOD_FOR_PROFIT, re.I)
_MORE = re.compile(r"\b(?:higher|stronger|larger|better|faster|record|rising)\b " + _GOOD_FOR_PROFIT, re.I)


def against(text: str, went: str) -> bool:
    """Whether words point the other way from the result they would stand beside: "lower treasury income" beside a profit that rose, "higher sales"
    beside one that fell. Such words are never given as its reason."""
    less, more = bool(_LESS.search(text or "")), bool(_MORE.search(text or ""))
    return less and not more if went == "up" else more and not less


# a reason a company names belongs to the line it can move: these stand outside the running costs, so they never move an operating margin ...
_OUTSIDE = re.compile(r"\binvestments?\b|\bfair[- ]value\b|\btreasury\b|\bother income\b|\bforeign exchange\b|\bexchange loss|\bexceptional\b|\bone-(?:time|off)\b|\btax(?:es)?\b|"
                      r"\b(?:finance|interest|borrowing) costs?\b|\bdepreciation\b|\bassociates?\b|\bjoint ventures?\b", re.I)
# ... and only these move what a company sells
_SELLS = re.compile(r"\bdemand\b|\bvolumes?\b|\borders?\b|\bsales\b|\btariffs?\b|\bprice (?:cuts?|rises?|increases?)\b|\bselling prices?\b|\bmonsoon\b|\bseason\w*\b|\bexports?\b|\bdestocking\b|"
                    r"\boversupply\b|\bshipments?\b|\bstores?\b", re.I)


def touching(text: str, measure: str) -> str:
    """The parts of a reason ("commodity costs and losses on its investments") that can move the measure asked of: "margin" (operating margin or
    profit), "sales" or "profit" (every part). '' when none can: a true reason for one line is a wrong one for another."""
    if measure == "profit":
        return text
    parts = re.split(r",? and |, ", text)
    keep = [p for p in parts if (not _OUTSIDE.search(p) if measure == "margin" else _SELLS.search(p))]
    if len(keep) == len(parts):
        return text
    return ", ".join(keep[:-1]) + (" and " if len(keep) > 1 else "") + keep[-1] if keep else ""


_MARGIN_NAMED = re.compile(r"(\b[Mm]argins?\b(?:[^.;]|\.\d)*(?:;|, and) (?:the company|it) (?:named|cited) )([^.;]+)")


def aside(text: str) -> str:
    """A report's sentence that sets reasons beside an operating margin, with those that cannot move it told apart: "... the company named commodity
    costs, and losses on its investments, which are not part of that margin"."""
    m = _MARGIN_NAMED.search(text)
    kept = touching(m[2], "margin") if m else ""
    if not m or not kept or kept == m[2] or not m[2].startswith(kept):
        return text
    rest = re.sub(r"^,? and |^, ", "", m[2][len(kept):])
    are = "are" if re.search(r"\b(?:losses|gains|costs|taxes)\b", rest) else "is"
    return f"{text[:m.end(1)]}{kept}, and {rest}, which {are} not part of that margin{text[m.end():]}"


def cause(doc: Any, words: Any, end: Any, went: str, stem: str = "why", measure: str = "profit") -> str:
    """What a report says the quarter's net profit came after, as words that follow the result in the same sentence: "after a smaller fair-value
    gain on its stake than a year earlier". `went`: "up", "down" or "loss", as FinLit's own figure has it; '' when no report says one that way.
    `measure`: what the question asks of; a reason for the net profit is then told only as far as it can move that."""
    if measure != "profit":
        return _stated(doc, words, quarter_name(end), went, stem, measure)
    for w in behind(words, end, ("profit",), 3):
        for rx in _AFTER:
            m = rx.search(w["text"])
            if m and {"rose": "up", "grew": "up", "jumped": "up", "loss": "loss"}.get(m[1].lower(), "down") == went and len(m[2].split()) <= 20 and not against(m[2], went):
                told = carried(doc, {**w, "text": m[2]}, f"{stem}.")
                if told:
                    return told
    return _stated(doc, words, quarter_name(end), went, stem)


# what a company said lies behind its quarter, where no report puts it as "net profit fell after ...": (the way profit went, what is read, how it is told)
_STATED = (("down", re.compile(r"\bAfter (the [^,.;]{3,50}), (?:[A-Z][\w&.-]*(?: [A-Z][\w&.-]*)*)(?:'s|\u2019s|') ([a-z][\w -]{2,40} profit) fell (\d[\d.]*%)"), "as its {2} fell {3} after {1}"),
           ("up", re.compile(r"\bsaid (?:its )?([a-z][\w -]{2,40} (?:earnings|profit|EBITDA)) rose (\d[\d.]*%)(?: to [^,.;]*?Cr)? (on [a-z][\w -]{3,40}?)(?=[,.;])"), "and the company said its {1} rose {2} {3}"),
           ("down", re.compile(r"\b(?:cited|named) ((?:higher |lower )?[a-z][^.;,\d]{5,110}?)(?=[.;]|, and )"), "and the company named {1}"))


def _stated(doc: Any, words: Any, quarter: str, went: str, stem: str, measure: str = "profit") -> str:
    """The reason the company gave for this very quarter, told only as strongly as the report tells it; '' when none is held."""
    name = str(((words or {}).get("does") or {}).get("name") or "").split(" ")[0]
    own = [w for w in (words or {}).get("said") or [] if w["quarters"][:1] == [quarter]]
    named = [w for w in (words or {}).get("beside") or [] if w["quarters"][:1] == [quarter] and name and re.search(rf", {re.escape(name)}\b", w["text"])]
    for way, rx, told in _STATED:
        if way != ("down" if went == "loss" else went) or measure != "profit" and "named" not in told:
            continue
        hits = [(w, m) for w in (own if "named" in told else own + named) for m in [rx.search(w["text"])] if m]
        for w, m in sorted(hits, key=lambda h: (len(h[1][0]), h[0]["date"])):
            if "{2}" in told and way == "down" and name not in m[0]:
                continue
            text = re.sub(r"\{(\d)\}", lambda g: touching(m[int(g[1])], measure) if "named" in told else m[int(g[1])], told)
            if text.endswith("named "):
                continue
            if len(text.split()) <= 24 and not D.CAUSAL.search(text) and not against(text, went):
                out = carried(doc, {**w, "text": text}, f"{stem}.")
                if out:
                    return out
    return ""


# what a report sets beside a quarter's sales or its result, where no report gives the reason for the profit itself: (how it is told, what is read)
_LIES = (("sales", re.compile(r"\b([A-Z][a-z]+(?:'s|\u2019s) net order value) rose (\d[\d.]*%)"), "{1} rose {2}"),
         ("sales", re.compile(r"\bAUM (?:grew|rose) (\d[\d.]*%)"), "the loans it manages (AUM) grew {1}"),
         ("against", re.compile(r"\bthe bank reported (lower treasury income)\b"), "it also reported {1}"),          # against a profit that rose: told after what moved it, never as its reason
         ("loss", re.compile(r"\blost \u20b9[\d,]+ Cr (after depreciation and interest)\b"), "{1}"))


def lies(doc: Any, words: Any, end: Any, went: str, shown: str, stem: str = "lies") -> Tuple[str, str]:
    """(kind, words) of what lies beside the quarter: "sales" (what grew with them), "against" or "loss" (said of the result). A sentence with no
    quarter of its own counts only when it prints this quarter's own net profit (`shown`, "20,700"); ('', '') when no report says one."""
    quarter, last = quarter_name(end), D.day(str(end)[:10])
    name = str(((words or {}).get("does") or {}).get("name") or "")
    own = [*((words or {}).get("said") or []), *((words or {}).get("beside") or []), *((words or {}).get("facts") or [])]
    for kind, rx, told in _LIES:
        if went != ("loss" if kind == "loss" else "up"):
            continue
        for w in sorted(own, key=lambda w: (len(w["text"]), w["date"])):
            m = rx.search(w["text"])
            mine = w in ((words or {}).get("said") or []) or bool(name) and re.search(rf"\b{re.escape(name.split(' ')[0])}\b", w["text"])
            dated = bool(shown) and re.search(rf"(?<![\d,]){re.escape(shown)}(?![\d,]|\.\d)", w["text"]) if kind != "sales" else w["quarters"] == [quarter] or bool(last) and str(last) in w["text"]
            if not (m and mine and dated):
                continue
            out = carried(doc, {**w, "text": re.sub(r"\{(\d)\}", lambda g: m[int(g[1])], told), "quarters": [quarter]}, f"{stem}.")          # type: ignore[index]
            if out:
                return kind, out
    return "", ""


_APART = re.compile(r"\bprofit (?:excluding|without) a (?:non-operating )?(?:fair-value |one-time |one-off )gain (rose|fell) (\d[\d.]*%)")


def apart(doc: Any, words: Any, end: Any, went: str) -> str:
    """", or 54% without a one-time gain": what the company said its profit did without a gain that does not come back, for the same sentence as the result."""
    for w in behind(words, end, ("profit",), 3):
        m = _APART.search(w["text"])
        if m and m[1] == {"up": "rose", "down": "fell"}.get(went):
            return carried(doc, {**w, "text": f"or {m[2]} without a one-time gain"}, "apart.")
    return ""


def risks(words: Any, most: int = 2) -> List[Dict[str, Any]]:
    """What the report's risk section says of this company by name, newest quarter's first."""
    held = [w for w in (words or {}).get("said") or [] if w["section"] == "risk" and not D.CAUSAL.search(w["text"]) and not re.search(r"\bmost exposed\b|\bnot exposed\b|\bless so\b|\bmoved less\b", w["text"]) and len(w["text"].split()) <= 34]
    out: List[Dict[str, Any]] = []
    for w in sorted(held, key=lambda w: (not re.search(r"\b(?:exposed|depends?|rel(?:y|ies)|most of|only|thin)\b", w["text"]), len(w["text"]))):
        mine = set(re.findall(r"\b[A-Za-z]{5,}\b", w["text"]))
        if all(len(mine & set(re.findall(r"\b[A-Za-z]{5,}\b", o["text"]))) < 5 for o in out):        # the same thing is not told twice
            out.append(w)
    return out[:most]


def topics_of(w: Dict[str, Any]) -> List[str]:
    return [k for k, rx in _TOPIC.items() if rx.search(w["text"])]


def sourced(doc: Any, w: Dict[str, Any]) -> str:
    """The report's section as a source of an answer document."""
    return doc.source(f"FinLit Learn: {w['report']}, {w['title'][0].lower() + w['title'][1:]}" if w["title"] else f"FinLit Learn: {w['report']}", words=w.get("text") or "", date=w["date"], link=w["link"])


def carried(doc: Any, w: Dict[str, Any], stem: str) -> str:
    """A report's sentence for a place where figures are cells: each of its figures becomes one, as printed, with its period and the report as its
    source. '' when one of them cannot be told apart from the words."""
    doc.told = sourced(doc, w)
    return as_cells(doc, aside(w["text"]), (w["quarters"] or [f"report of {D.day(w['date'])}"])[0], doc.told, stem)


def told(doc: Any, title: str, held: Sequence[Tuple[str, Dict[str, Any]]], stem: str = "say") -> Optional[Dict[str, Any]]:
    """What FinLit's own reports say, as the answer's own words with their source: never in quotation marks, which are for a company's filing.
    `held`: (a company's name to put first, or '', the sentence)."""
    items = []
    for n, (who, w) in enumerate(held):
        line = carried(doc, w, f"{stem}{n}.")
        if line:
            whole = f"{who}: {line}" if who and not w["text"].startswith(who.split()[0]) else line
            items.append({"line": whole, **D.claimed(whole, doc.cells, f"{who}, in FinLit's report" if who else "How FinLit's report puts it"), "about": "report", "source": sourced(doc, w)})
    if not items:
        return None
    if len(items) == 1:
        return {"kind": "howtoread", "title": title, "text": items[0]["line"], "source": items[0]["source"]}
    if len({i["claim"] for i in items}) < len(items):      # the same lead twice says nothing
        for n, i in enumerate(items):
            if any(o["claim"] == i["claim"] for o in items[:n]):
                i["claim"] = "The same report adds." if [o["source"] for o in items[:n]] == [i["source"]] * n else "Another of its reports adds."
    return {"kind": "points", "title": title, "items": [{k: v for k, v in i.items() if k != "line"} for i in items]}


_DATED = re.compile(r"\bFY\s?\d|\b(?:19|20)\d\d\b", re.I)


def _when(words: str, a: int, z: int, period: str) -> str:
    """The period the figure at words[a:z] belongs to: the one it is tied to ("22.0% in Jul-Sep 2026"), else the last one named before it, else the
    sentence's own. A figure given only as the earlier one of a pair says so, and never carries the later one's date."""
    dates = [m for m in D._PERIOD.finditer(words) if _DATED.search(m.group(0))]
    own = next((m for m in dates if m.start() >= z and re.fullmatch(r"\)?,? (?:(?:in|for|at|on|by|of|during|at the end of) )?(?:the )?", words[z:m.start()])), None)
    if own:
        return own.group(0)
    past = [m for m in dates if m.end() <= a and not re.match(r"\d{1,2}\s", m.group(0))]
    base = past[-1].group(0) if past else period
    if re.match(r"\)? (?:a year (?:earlier|before|ago)|the year before)\b", words[z:]):
        return f"a year before {base}"
    if re.search(r"\b(?:from|against|down from|up from) $", words[:a]):
        return f"the earlier figure beside {base}"
    return base


def as_cells(doc: Any, words: str, period: str, src: str, stem: str) -> str:
    """A sentence with each figure in it made a cell, as printed, on its own period; '' when a figure is left over."""
    keep: List[str] = []
    text = D._PERIOD.sub(lambda m: keep.append(m.group(0)) or f"\x00{chr(0xE000 + len(keep) - 1)}\x00", words)
    made: Dict[str, Any] = {}
    spans = [m.span() for m in _FIGURE.finditer(D._PERIOD.sub(lambda m: "\x00" * len(m.group(0)), words))]          # the same figures, where they stand in the sentence

    def cell(m: "re.Match[str]") -> str:
        cid = f"{stem}{len(made)}"
        made[cid] = D.cell(re.sub(r"\bCr\b", "crore", m.group(0)), "text", _when(words, *spans[len(made)], period), src)
        return "{" + cid + "}"
    text = _FIGURE.sub(cell, text)
    text = re.sub("\x00(.)\x00", lambda m: keep[ord(m.group(1)) - 0xE000], text)
    if D.typed_figure(text):
        return ""
    doc.cells.update(made)
    return text
