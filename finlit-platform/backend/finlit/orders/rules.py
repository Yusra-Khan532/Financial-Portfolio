"""Task #885 (FinLit AI plan A8): an order win read from the filing's own words, by rules alone (no outside AI model; plan track F).

What is read: only what FinLit already stores for the filing (feed_items): its exchange category, its subject (title) and its opening text (lead:
the exchange's longer description, or the opening of the PDF with the letter's furniture taken out by finlit/filing_text.py). Nothing is fetched.

What comes out, for each filing the line job (finlit/filing_lines.py, task #793) kinded "Order win":
  value          the order's value as the filing prints it: the number, its unit (crore, lakh, lakh crore, million, billion, or rupees when the
                 filing writes the whole amount), its currency (INR, USD, ... only when the filing names one: "120 crore" with no Rs, INR or ₹
                 keeps a null currency with its reason), the word before it ("over", "about", "up to") and the tax basis ("excluding GST")
                 exactly as written, and the value in rupees crore ONLY for an INR amount, by the arithmetic of the stated unit (1 lakh crore =
                 100,000 crore, 1 lakh = 0.01 crore, 1 million = 0.1 crore, 1 billion = 100 crore). A foreign currency is never converted.
  class          a size class the company itself names ("(significant)", "a 'large' order": Larsen & Toubro's practice), kept as a word. It is
                 never turned into a figure: the value stays null with the reason.
  counterparty   who placed the order, in the filing's words ("from NTPC Limited", "by a leading private sector bank").
  scope          what the order is for ("for supply of 1,000 BOXN wagons").
  period         the execution period as written ("within 24 months", "to be executed by March 2028").
  order book     the company's order book when the same filing states it ("order book stands at Rs 4,000 crore").
Each value carries the quote it came from: the sentence of the subject or the opening text, cut to QUOTE_MAX characters around the words (an
ellipsis marks a cut). Each null carries its reason: the text states nothing ("the subject and opening text state no amount"), FinLit holds only
the subject so far (the row is read again when the opening text arrives), or several amounts are stated and the words do not say which one is the
order's. Never a guess, never an estimate, never a figure from anywhere else.

A filing filed under the order category that is in fact an order FROM a tax, customs or appeal authority (a demand, a penalty, an order-in-appeal)
is kept as status 'not_order' with that reason, so it is never shown as an order win and never read again.

Pure: every function here takes text and returns values; tests/test_order_wins_885.py runs them on real-shaped exchange texts."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..filing_lines import subject_of
from ..filing_text import _sentences

RULES = "orders-1"          # a change of rules reads every stored order win again once (job.TODO_AGAIN)
QUOTE_MAX = 300
SCOPE_MAX = 200
PERIOD_MAX = 120
PARTY_MAX = 120
TITLE_CUT = 140             # feed.rows_from_announcements cuts a long description to 140 characters after "Category: "

_SP = re.compile(r"\s+")

# ------------------------------------------------------------------------------------------------ amounts
_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_UNIT = (r"lakhs?\s*crores?|lacs?\s*crores?|lakh\s*crs?\b\.?|crores?|crs?\b\.?|lakhs?|lacs?|millions?|mn\b|mio\b|billions?|bn\b")
_CUR = r"₹|rs\b\.?|inr\b|usd\b|us\s?\$|\$|eur(?:os?)?\b|€|gbp\b|£|aed\b|sar\b|jpy\b"
# "Rs. 1,234.56 Crores", "INR 128 crore", "₹45 crore", "USD 12.5 million", "Rs. 25,00,00,000/-"
MONEY = re.compile(r"(?P<cur>" + _CUR + r")\s*(?P<num>" + _NUM + r")\s*(?:/-)?\s*(?P<unit>(?:" + _UNIT + r")(?![a-z]))?", re.I)
# "worth 120 crore": an amount in crore or lakh with no currency named (kept, its currency null with the reason)
BARE = re.compile(r"(?<![\w.,])(?P<num>" + _NUM + r")\s*(?P<unit>(?:lakhs?\s*crores?|lacs?\s*crores?|crores?|crs?\b\.?|lakhs?|lacs?)(?![a-z]))", re.I)
TO_CRORE = {"crore": 1.0, "lakh crore": 100_000.0, "lakh": 0.01, "million": 0.1, "billion": 100.0, "rupees": 1e-7}
CURRENCY = {"₹": "INR", "rs": "INR", "inr": "INR", "usd": "USD", "us$": "USD", "$": "USD", "eur": "EUR", "euro": "EUR", "euros": "EUR", "€": "EUR",
            "gbp": "GBP", "£": "GBP", "aed": "AED", "sar": "SAR", "jpy": "JPY"}
QUALIFIER = re.compile(r"\b(over|more than|above|in excess of|exceeding|approximately|approx\.?|about|around|nearly|close to|up to|upto|almost|"
                       r"at least|aggregating(?: to)?|totall?ing)\s*$|(~)\s*$", re.I)
BASIS = re.compile(r"^\s*(?:/-)?\s*(?:\(\s*rupees[^)]{0,100}\)\s*)?[(\[,]?\s*(?:approx\.?\s*)?((?:excluding|exclusive of|inclusive of|including|incl\.?|excl\.?|plus|with|without|\+)\s*"
                   r"(?:applicable\s+|all\s+)?(?:gst|goods and services tax|taxes|tax|duties)(?:\s+(?:and|&)\s+(?:duties|taxes|gst))?)", re.I)
# The words before an amount that tie it to the order (worth, value, aggregating ...) or name the order itself.
ANCHOR = re.compile(r"\b(worth|valu\w*|amount\w*|aggregat\w*|total\w*|consideration|price|cost|sum of|size of|orders?|contracts?|lo[ai]s?|letters? of|"
                    r"awards?|awarded|purchase orders?|work orders?|projects?|tenders?|mandates?|po)\b", re.I)
TOTAL = re.compile(r"\b(total|aggregate|aggregating|cumulative value|in all|combined|together)\b", re.I)
# An amount that is not the order's value: the order book (kept apart), a guarantee or deposit, the company's own size, a running total.
BOOK_WORDS = re.compile(r"(order\s*book|order\s+backlog|backlog|unexecuted\s+orders?|outstanding\s+orders?|orders?\s+in\s+hand|pending\s+orders?)"
                        r"[^.;]{0,60}$", re.I)
NOT_VALUE = re.compile(r"(turnover|revenue|net\s*worth|paid[- ]up|share capital|market cap\w*|penalt\w*|fine of|bank guarantee|performance (?:bank )?"
                       r"guarantee|earnest money|\bemd\b|security deposit|mobili[sz]ation advance|advance of|till date|so far|year[- ]to[- ]date|\bytd\b|"
                       r"cumulative|previous|last year|during the (?:year|quarter)|in fy\s?\d{2,4} so far)[^.;]{0,50}$", re.I)
# A size class the company itself prints (Larsen & Toubro classes its orders this way); kept as the word, never as a figure.
CLASS = re.compile(r"\(\s*(significant|large|major|mega|ultra[- ]mega)\s*\*{0,3}\s*\)"
                   r"|\b(?:bags?|bagged|secures?|secured|wins?|won|receives?|received)\s+(?:an?\s+)?['‘\"“]?(significant|large|major|mega|ultra[- ]mega)['’\"”]?"
                   r"\s+(?:orders?|contracts?)", re.I)

# ------------------------------------------------------------------------------------------------ counterparty, scope, period
_ORD = (r"(?:orders?|contracts?|work\s+orders?|purchase\s+orders?|letters?\s+of\s+(?:award|acceptance|intent)|lo[ai]s?|notification\s+of\s+award|"
        r"mandates?|projects?|tenders?|awarded|received|secured|bagged|won|wins|bags|secures|receives|receipt)")
ORD = re.compile(r"\b" + _ORD + r"\b", re.I)
# one character of the same sentence: not a full stop or a semicolon, except the point of a number ("3.5") and the stop of "Rs.", "No.", "Ltd."
_SAME = r"(?:[^.;]|(?<=\d)\.(?=\d)|(?<=[Rr]s)\.|(?<=[Nn]o)\.|(?<=[Ll]td)\.)"
# who placed it: "from NTPC Limited", "by M/s. Rail Vikas Nigam Limited (RVNL)", "from a leading private sector bank"
PARTY = re.compile(r"(?i:\b" + _ORD + r"\b" + _SAME + r"{0,140}?\b(?:from|by)\s+(?:m/s\.?\s*)?)"
                   r"(?P<cp>(?:the\s+)?(?:[A-Z][\w&.'’/-]*|\([A-Z][\w&.'’ /-]*\))(?:,?\s+(?:(?:of|and|&|de|the)\s+)*(?:[A-Z0-9][\w&.'’/-]*|\([A-Z][\w&.'’ /-]*\))){0,10}"
                   r"|(?i:an?\s+(?:[\w&'’-]+\s+){0,6}?(?:company|customer|client|bank|player|corporation|utility|psu|oem|manufacturer|developer|firm|group|"
                   r"operator|organi[sz]ation|authority|department|ministry|government|agency|entity|conglomerate|undertaking|enterprise|board|"
                   r"institution|insurer|retailer|automaker|refiner|refinery|airline|railway|discom|psus?|navratna|maharatna))\b)")
PARTY_NOT = re.compile(r"^(?:the\s+)?(?:board|company|exchanges?|stock exchanges?|bse|nse|sebi|way|virtue|regulation|listing|management|us|it|its|"
                       r"rs\b|inr|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|monday|tuesday|wednesday|thursday|friday|saturday|sunday)", re.I)
# a capitalised word that ends a name in an all-capitals subject ("ORDER FROM NHAI FOR CONSTRUCTION OF ...")
PARTY_STOP = frozenset("for worth valued valuing amounting aggregating having at to in on dated under towards with through via against inr rs rs. usd "
                       "which who being is are was has have amounting and/or".split())
SCOPE_LEAD = re.compile(r"\b(?:for|towards)\s+", re.I)
SCOPE_NOT = re.compile(r"^(?:an?\s+|the\s+)?(?:total\s+|aggregate\s+|contract\s+|order\s+|gross\s+|net\s+|approximate\s+)?(?:value|amount|sum|consideration|price|"
                       r"cost)\b|^(?:" + _CUR + r")\s*\d|^\d[\d.,]*\s*(?:months?|years?|days?|weeks?)\b|^(?:its|our|their)\b|^(?:the\s+)?(?:quarter|year|period|month|financial year|fy)\b|^(?:a\s+)?period\s+of|"
                       r"^(?:the\s+)?(?:purpose|information|record|dissemination|kind|your|our|reference|compliance|intimation|disclosure|the company|us\b|itself)",
                       re.I)
SCOPE_END = re.compile(r"\s+(?:worth|valued|valuing|amounting|aggregating|having\s+an?|at\s+an?\s+(?:total\s+)?(?:value|cost)|to\s+be\s+(?:executed|completed|"
                       r"supplied|delivered|implemented)|which\s+(?:is|are|will)|within\b|over\s+a\s+period|(?:for|at)\s+an?\s+(?:[\w-]+\s+){0,3}?"
                       r"(?:value|amount|cost|price|consideration)|vide\b|dated\b|under\s+(?:the|regulation)|pursuant|in\s+terms\s+of)\b"
                       r"|\s+(?:from|by)\s+(?:m/s\.?\s*)?(?:the\s+)?[A-Z]|\s*[(,]?\s*(?:of\s+)?(?:" + _CUR + r")\s*\d|\s*[(,]\s*(?:excluding|inclusive|including)\b", re.I)
_TIME = r"\d+(?:\.\d+)?\s*(?:\(\s*[a-z -]+\s*\)\s*)?(?:calendar\s+)?(?:months?|years?|days?|weeks?)"
_DATEISH = (r"(?:(?:\d{1,2}(?:st|nd|rd|th)?\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?\s+(?:\d{1,2}(?:st|nd|rd|th)?,?\s+)?\d{4}"
            r"|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|(?:q[1-4]\s+)?(?:fy|f\.y\.)\s?'?\d{2,4}(?:\s?[-–/]\s?\d{2,4})?)")
_FROM = r"(?:\s+from\s+the\s+(?:date|receipt)\s+of\s+[^.;,]{2,40}?(?=[.;,]|\s+(?:and|for|worth)\b|$))?"
PERIODS = [re.compile(p, re.I) for p in (
    r"\b(?:to\s+be\s+(?:executed|completed|supplied|delivered|implemented|commissioned)|(?:is|are)\s+to\s+be\s+(?:executed|completed)|execution|completion|"
    r"delivery|deliveries|supplies|supply|implementation|tenure|duration|commissioning)\b[^.;]{0,50}?\b(?P<p>(?:within|over|in|by|during|before|till|until|"
    r"upto|up\s+to)\s+(?:a\s+(?:period|span|time|tenure)\s+of\s+|the\s+next\s+)?(?:" + _TIME + "|" + _DATEISH + r")" + _FROM + ")",
    r"\b(?:execution|completion|contract|delivery|project)\s+(?:period|schedule|timeline|tenure|duration)\s*(?:of|is|will\s+be|:|-|–)?\s*(?P<p>(?:about\s+|"
    r"approximately\s+)?(?:" + _TIME + "|" + _DATEISH + r")" + _FROM + ")",
    r"\b(?P<p>over\s+(?:a\s+period\s+of\s+|the\s+next\s+)(?:" + _TIME + r"))",
    r"\b(?P<p>within\s+(?:a\s+period\s+of\s+)?" + _TIME + _FROM + ")",
)]
# an order FROM a tax, customs or appeal authority, filed under the order category (finlit/discovery/signals.py has the wider list)
TAX_ORDER = re.compile(r"\b(commissioner\w*|demand\s+(?:notice|order)s?|tax\s+demand|penalt(?:y|ies)|order[- ]in[- ](?:appeal|original)|appellate|tribunal|"
                       r"cestat|itat|nclat|gstat|show[- ]cause|assessment\s+order|customs\s+duty)\b", re.I)

WHY_SUBJECT_ONLY = "FinLit holds only this filing's subject line so far (its opening text is not stored yet), and the subject states no {what}"
WHY_NOT_STATED = "the filing's subject and opening text state no {what}"


def _clean(s: Optional[str]) -> str:
    return _SP.sub(" ", str(s or "")).strip()


def _num(text: str) -> Optional[float]:
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def unit_of(word: Optional[str]) -> Optional[str]:
    """The stated unit in plain words: crore, lakh crore, lakh, million, billion (None for none)."""
    w = re.sub(r"[\s.]+", " ", (word or "").lower()).strip()
    if not w:
        return None
    if w.startswith(("lakh", "lac")):
        return "lakh crore" if "cr" in w else "lakh"
    if w.startswith("cr"):
        return "crore"
    if w.startswith(("mil", "mn", "mio")):
        return "million"
    if w.startswith(("bil", "bn")):
        return "billion"
    return None


def currency_of(word: Optional[str]) -> Optional[str]:
    w = re.sub(r"[\s.]+", "", (word or "").lower())
    return CURRENCY.get(w)


def in_crore(num: Optional[float], unit: Optional[str], currency: Optional[str]) -> Optional[float]:
    """Rupees crore by the arithmetic of the stated unit, for an INR amount only (a foreign currency is never converted)."""
    if num is None or currency != "INR" or unit not in TO_CRORE:
        return None
    return round(num * TO_CRORE[unit], 6)


def quote_of(sentence: str, start: int, end: int, cap: int = QUOTE_MAX) -> str:
    """The sentence, or the part of it around [start, end) cut at word ends, at most `cap` characters; an ellipsis marks each cut side. Every
    other character is the filing's own."""
    s = sentence
    if len(s) <= cap:
        return s
    room = max(0, cap - (end - start))
    a = max(0, start - room // 2)
    b = min(len(s), end + (room - (start - a)))
    if a > 0:
        sp = s.find(" ", a)
        a = sp + 1 if 0 <= sp < start else a
    if b < len(s):
        sp = s.rfind(" ", end, b)
        b = sp if sp > end else b
    return ("…" if a > 0 else "") + s[a:b].strip() + ("…" if b < len(s) else "")


def segments(title: Optional[str], lead: Optional[str], category: Optional[str] = None) -> List[Tuple[str, str]]:
    """The texts read, in order: the subject (the stored title with the category's own prefix taken off), then the opening text. A title that is
    the exchange's cut of a long description (the description is then the opening text) is left out when the opening text holds it whole; with no
    opening text its last, possibly cut, word is dropped."""
    t, ld, cat = _clean(title), _clean(lead), _clean(category)
    if cat and t.lower().startswith(cat.lower() + ":"):
        t = t[len(cat) + 1:].strip()
    out: List[Tuple[str, str]] = []
    if len(t) >= TITLE_CUT:
        if ld and ld.lower().startswith(t[:120].lower()):
            t = ""
        elif not ld:
            t = t.rsplit(" ", 1)[0]
    if t:
        out.append(("subject", t))
    if ld:
        out.append(("opening text", ld))
    return out


def _sentence_spans(text: str) -> List[Tuple[int, str]]:
    """(offset, sentence) of each sentence of a text (finlit/filing_text.py's cut: not after "Rs.", "No.", "Ltd." or an initial)."""
    out, pos = [], 0
    for s in _sentences(text):
        i = text.find(s, pos)
        if i < 0:
            i = pos
        out.append((i, s))
        pos = i + len(s)
    return out


def _amounts(segs: List[Tuple[str, str]]) -> List[Dict[str, Any]]:
    """Every amount in the texts: its number, unit, currency, what stands before and after it, and its sentence."""
    out: List[Dict[str, Any]] = []
    for src, text in segs:
        for off, sent in _sentence_spans(text):
            taken: List[Tuple[int, int]] = []
            for rx, bare in ((MONEY, False), (BARE, True)):
                for m in rx.finditer(sent):
                    if any(m.start() < b and a < m.end() for a, b in taken):
                        continue
                    num = _num(m.group("num"))
                    unit = unit_of(m.group("unit"))
                    cur = None if bare else currency_of(m.group("cur"))
                    if num is None:
                        continue
                    if unit is None:
                        # the whole amount in rupees ("Rs. 25,00,00,000/-") only when it is plainly one; "Rs 572" alone may be a cut title
                        if cur == "INR" and (m.group("num").count(",") >= 2 or num >= 100_000):
                            unit = "rupees"
                        else:
                            continue
                    taken.append((m.start(), m.end()))
                    before = sent[max(0, m.start() - 70):m.start()]
                    after = sent[m.end():m.end() + 60]
                    out.append({"src": src, "sentence": sent, "start": m.start(), "end": m.end(), "text": m.group(0).strip(), "num": num, "unit": unit,
                                "currency": cur, "bare": bare, "before": before, "after": after})
    return out


def _value_of(a: Dict[str, Any]) -> Dict[str, Any]:
    q = QUALIFIER.search(a["before"].rstrip())
    b = BASIS.search(a["after"])
    return {"value_num": a["num"], "value_unit": a["unit"], "value_currency": a["currency"],
            "value_cr": in_crore(a["num"], a["unit"], a["currency"]),
            "value_qualifier": (q.group(1) or q.group(2)) if q else None, "value_basis": _clean(b.group(1)) if b else None,
            "value_text": a["text"], "value_quote": quote_of(a["sentence"], a["start"], a["end"]), "value_source": a["src"]}


def _key(a: Dict[str, Any]) -> Tuple[Any, ...]:
    return (a["currency"], a["num"], a["unit"])


def _first(rx: re.Pattern, segs: List[Tuple[str, str]], group: str, accept=None) -> Optional[Tuple[str, str, str]]:
    """(value, quote, source) of the first match of `rx` in the sentences of the texts that `accept` keeps (None: none)."""
    for src, text in segs:
        for _off, sent in _sentence_spans(text):
            for m in rx.finditer(sent):
                v = accept(m.group(group)) if accept else _clean(m.group(group))
                if v:
                    return v, quote_of(sent, m.start(group), m.end(group)), src
    return None


def _party(raw: Optional[str]) -> Optional[str]:
    words = _clean(raw).strip(" ,").split(" ")
    keep: List[str] = []
    for w in words:
        if keep and w.lower().strip(",") in PARTY_STOP:
            break
        keep.append(w)
    v = " ".join(keep).strip(" ,;:-")
    while v and v.split(" ")[-1].lower() in ("of", "and", "&", "the", "de"):
        v = v.rsplit(" ", 1)[0] if " " in v else ""
    if v.count("(") > v.count(")"):
        v = v[:v.rfind("(")].strip(" ,")
    if v.endswith(".") and not re.search(r"\b(?:ltd|co|inc|pvt|corp|bhd|llc|plc|[A-Z])\.$", v, re.I):     # the sentence's own full stop
        v = v[:-1]
    if len(v) < 2 or PARTY_NOT.search(v) or not re.search(r"[A-Za-z]{2,}", v):
        return None
    return v[:PARTY_MAX]


# a further "from X" / "by X" in the same sentence ("an order of Rs 120 crore from NTPC and Rs 180 crore from Power Grid"): every one is named
MORE_PARTY = re.compile(r"(?i:\b(?:from|by)\s+(?:m/s\.?\s*)?)" + PARTY.pattern.split(r"(?:m/s\.?\s*)?)", 1)[1])


def _parties(segs: List[Tuple[str, str]]) -> Optional[Tuple[str, str, str]]:
    """(counterparty, quote, source): the first sentence that names who placed the order; when it names more than one, all of them ("; ")."""
    for src, text in segs:
        for _off, sent in _sentence_spans(text):
            for m in PARTY.finditer(sent):
                first = _party(m.group("cp"))
                if not first:
                    continue
                names, end = [first], m.end("cp")
                for m2 in MORE_PARTY.finditer(sent, end):
                    v = _party(m2.group("cp"))
                    if v and v not in names:
                        names.append(v)
                        end = m2.end("cp")
                return "; ".join(names)[:PARTY_MAX * 2], quote_of(sent, m.start("cp"), end), src
    return None


def _scope(segs: List[Tuple[str, str]]) -> Optional[Tuple[str, str, str]]:
    for src, text in segs:
        for _off, sent in _sentence_spans(text):
            for om in ORD.finditer(sent):
                for fm in SCOPE_LEAD.finditer(sent, om.end(), min(len(sent), om.end() + 160)):
                    rest = sent[fm.end():]
                    if SCOPE_NOT.search(rest):
                        continue
                    e = SCOPE_END.search(rest)
                    sc = rest[:e.start()] if e else rest
                    sc = sc.strip(" ,;:-(").rstrip(".")
                    while sc and sc.split(" ")[-1].lower() in ("the", "and", "of", "a", "an", "&", "for", "in", "at"):
                        sc = sc.rsplit(" ", 1)[0] if " " in sc else ""
                    if sc.count("(") > sc.count(")"):
                        sc = sc[:sc.rfind("(")].strip(" ,")
                    if len(re.findall(r"[A-Za-z]{2,}", sc)) < 2:
                        continue
                    if len(sc) > SCOPE_MAX:
                        sc = sc[:SCOPE_MAX - 1].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"
                    start = fm.end()
                    return sc, quote_of(sent, fm.start(), start + len(sc.rstrip("…"))), src
    return None


def parse(category: Optional[str], title: Optional[str], lead: Optional[str] = None) -> Dict[str, Any]:
    """One order-win filing's text -> its stated facts, each with its quote, each blank with its reason. Pure: tested."""
    segs = segments(title, lead, category)
    subject = subject_of(title, category)
    only_subject = not _clean(lead)
    why = (WHY_SUBJECT_ONLY if only_subject else WHY_NOT_STATED).format
    out: Dict[str, Any] = {"status": "order", "status_why": None, "subject": subject[:300] or _clean(category) or "Order win",
                           "text_read": "subject" if only_subject else ("opening text" if segs and segs[0][0] == "opening text" else "subject and opening text")}
    if TAX_ORDER.search(f"{_clean(category)} {subject}"):
        out.update(status="not_order", status_why="the subject names an order from a tax, customs or appeal authority (a demand, a penalty or "
                                                  "an appeal), not an order won from a customer")
    # ---- the value
    amounts = _amounts(segs)
    books = [a for a in amounts if BOOK_WORDS.search(a["before"])]
    cands = [a for a in amounts if a not in books and not NOT_VALUE.search(a["before"]) and (not a["bare"] or ANCHOR.search(a["before"]))]
    value: Dict[str, Any] = {k: None for k in ("value_num", "value_unit", "value_currency", "value_cr", "value_qualifier", "value_basis", "value_text",
                                                "value_quote", "value_source")}
    value_why: Optional[str] = None
    distinct = list(dict.fromkeys(_key(a) for a in cands))
    pick: Optional[Dict[str, Any]] = None
    if len(distinct) == 1:
        pick = cands[0]
    elif distinct:
        totals = list(dict.fromkeys(_key(a) for a in cands if TOTAL.search(a["before"][-40:])))
        anchored = list(dict.fromkeys(_key(a) for a in cands if ANCHOR.search(a["before"][-50:])))
        chosen = totals if len(totals) == 1 else anchored if len(anchored) == 1 else []
        if chosen:
            pick = next(a for a in cands if _key(a) == chosen[0])
        else:
            shown = "; ".join(dict.fromkeys(a["text"] for a in cands))[:200]
            value_why = f"several amounts are stated ({shown}) and the filing's words do not say which one is the order's value"
    cls: Optional[Tuple[str, str]] = None
    for _src, text in segs:                                    # the company's own size class, as a word
        m = CLASS.search(text)
        if m:
            word = (m.group(1) or m.group(2)).lower().replace(" ", "-")
            sent = next((s for o, s in _sentence_spans(text) if o <= m.start() < o + len(s) + 1), text)
            i = sent.lower().find(m.group(0).lower())
            cls = (word, quote_of(sent, max(0, i), max(0, i) + len(m.group(0))))
            break
    if pick:
        value.update(_value_of(pick))
    elif not value_why:
        value_why = (f"the filing names the order's size class ('{cls[0]}') but states no amount; FinLit does not turn a class into a figure"
                     if cls else why(what="amount"))
    out.update(value)
    out["value_why"] = value_why                              # the reason for the whole value when no amount is taken
    # with an amount taken, the reason for each part of it left blank
    out["value_currency_why"] = (None if not pick or value["value_currency"] else
                                 f"the filing states the amount in {value['value_unit']} without naming its currency (Rs, INR, ₹ ...)")
    out["value_cr_why"] = (None if not pick or value["value_cr"] is not None else
                           f"the amount is stated in {value['value_currency']}; FinLit does not convert currencies" if value["value_currency"] else
                           "no currency is named, so the amount is not put in rupees crore")
    out["value_class"], out["value_class_quote"] = (cls if cls else (None, None))
    # ---- the order book stated in the same filing
    if books:
        b = books[0]
        out.update(book_num=b["num"], book_unit=b["unit"], book_currency=b["currency"], book_cr=in_crore(b["num"], b["unit"], b["currency"]),
                   book_text=b["text"], book_quote=quote_of(b["sentence"], b["start"], b["end"]), book_why=None)
    else:
        out.update(book_num=None, book_unit=None, book_currency=None, book_cr=None, book_text=None, book_quote=None,
                   book_why=why(what="order book"))
    # ---- who placed it, what it is for, when it is to be done
    party = _parties(segs)
    out.update(counterparty=party[0] if party else None, counterparty_quote=party[1] if party else None,
               counterparty_why=None if party else why(what="counterparty (who placed the order)"))
    sc = _scope(segs)
    out.update(scope=sc[0] if sc else None, scope_quote=sc[1] if sc else None, scope_why=None if sc else why(what="scope (what the order is for)"))
    per = None
    for rx in PERIODS:
        per = _first(rx, segs, "p", lambda v: _clean(v).strip(" ,;:")[:PERIOD_MAX] or None)
        if per:
            break
    out.update(period=per[0] if per else None, period_quote=per[1] if per else None, period_why=None if per else why(what="execution period"))
    if out["value_num"] is not None and not figures_in_quote(out["value_text"], out["value_quote"]):     # belt and braces: never a figure not quoted
        for k in value:
            out[k] = None
        out.update(value_why="the amount could not be matched to its quote, so it is left out", value_currency_why=None, value_cr_why=None)
    return out


def figures_in_quote(figure: Optional[str], quote: Optional[str]) -> bool:
    """Every number of the figure is printed in its quote (commas ignored)."""
    q = re.sub(r"(?<=\d),(?=\d)", "", quote or "")
    return bool(figure) and all(n.replace(",", "") in q for n in re.findall(r"\d[\d,]*(?:\.\d+)?", figure or ""))
