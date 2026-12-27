"""Our own composer's words for an answer document, place by place (ANSWER-PRESENTATION.md 5.4: "Our composer writes the same fields when the
writer is off or a line fails its check"). The filler (ask/answerfill.py) leaves a plain line from code in every place; this module replies only
where it says more: the verdict leads with the measure the member asked (when it is not net profit, which the filler's verdict leads with) and
puts the other side in the same breath, a table row's "What it means" reads an industry measure's own move (for bad loans and costs, up is not
stronger), and the filler's finding on an industry measure is said with its figures and what the move means. The findings themselves, and every
figure, are the filler's (ANSWER-FORMAT and B7, 27 Dec 2026: the filler computes, the composer words).

    replies(doc, question="") -> [{slot, text}]      slot as answerwords.requests gives it; a figure is "{cell id}", never typed

Every line is checked here before it is offered (answerwords.fill checks it again): the cells it names are the place's own, it is within the
place's word limit, it types no figure, its direction words agree with the cells beside them (a quarter-on-quarter cell with the quarter
before), it carries no signed change inside a sentence and no cause, and no advice or judgement word. A line
that fails is not offered, so the filler's line stands. First type: the results of a quarter (bank, other company, loss). Pure: tested
(tests/test_composer_words.py), on invented companies only."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerwords as W
from .answerfill import UP_IS_STRONGER, UP_IS_WEAKER

MONEY = ("rev", "op", "np", "npc", "eps")
MARGINS = frozenset({"opm", "nim", "ebitda_margin", "gross_margin", "vnb_margin"})
# what an industry measure's move means, up and down (the registry's definitions in plain words; no verdict on the company)
MEANS: Dict[str, Tuple[str, str]] = {
    "casa": ("A larger share of deposits came from low-cost current and savings accounts.",
             "A smaller share of deposits came from low-cost current and savings accounts."),
    "nim": ("The bank kept more from each rupee lent after paying for its deposits.",
            "The bank kept less from each rupee lent after paying for its deposits."),
    "gnpa": ("A larger share of its loans has stopped being repaid.", "A smaller share of its loans is not being repaid."),
    "nnpa": ("More of its bad loans is left once the money set aside is taken off.", "Less of its bad loans is left once the money set aside is taken off."),
    "pcr": ("It has set aside money against a larger share of its bad loans.", "It has set aside money against a smaller share of its bad loans."),
    "credit_cost": ("Loan losses cost it more, as a share of its loans.", "Loan losses cost it less, as a share of its loans."),
    "car": ("Its capital cushion against losses is thicker.", "Its capital cushion against losses is thinner."),
    "cet1": ("Its core equity cushion against losses is thicker.", "Its core equity cushion against losses is thinner."),
    "roa": ("Each rupee of its assets earned more profit.", "Each rupee of its assets earned less profit."),
    "roe": ("The shareholders' money in it earned more.", "The shareholders' money in it earned less."),
    "opm": ("More of each rupee of sales was left after running costs.", "Less of each rupee of sales was left after running costs."),
}
# the measure a question asks for, when the meaning match (#2718) is not there to read it: (pattern, row key), the first that is held wins
ASKED: Tuple[Tuple[str, str], ...] = (
    (r"\bbad loans?\b|\bnpas?\b|\bgross npa\b|\bnon[- ]performing\b|\basset quality\b", "gnpa"),
    (r"\bnet npa\b", "nnpa"), (r"\bcasa\b|\bcheap deposits?\b|\blow[- ]cost deposits?\b|\bcurrent and savings\b", "casa"),
    (r"\bnim\b|\bnet interest margin\b|\blending margin\b|\bspread\b", "nim"), (r"\bcoverage\b|\bpcr\b|\bset aside\b", "pcr"),
    (r"\bcredit cost\b|\bloan loss\w*\b|\bprovision\w*\b", "credit_cost"), (r"\bcapital adequacy\b|\bcar\b|\bcrar\b|\bcapital\b", "car"),
    (r"\bcet ?1\b|\bcore equity\b", "cet1"), (r"\broa\b|\breturn on assets\b", "roa"), (r"\broe\b|\breturn on equity\b", "roe"),
    (r"\bmargins?\b|\bprofitability\b", "opm"), (r"\bmargins?\b", "nim"), (r"\bmargins?\b", "ebitda_margin"),
    (r"\brevenue\b|\bsales\b|\bturnover\b|\btop ?line\b|\bbikri\b", "rev"), (r"\boperating profit\b|\bebitda\b|\bcore earnings\b", "op"),
    (r"\beps\b|\bper share\b", "eps"), (r"\bprofit\w*\b|\bearn\w*\b|\bmunafa\b|\bkamai\b|\bbottom ?line\b|\bpat\b|\bloss\w*\b", "np"),
)
_UP = frozenset("rose grew up higher more larger thicker widened wider increased rise climbed".split())
_DOWN = frozenset("fell down lower less smaller thinner narrowed narrower decreased fall dropped".split())
_LOSS_UP = frozenset({"narrowed", "narrower"})        # a loss that narrowed is the line going up
_LOSS_DOWN = frozenset({"widened", "wider"})


# ------------------------------------------------------------------------------------------------ reading the document
class _Doc:
    def __init__(self, doc: Dict[str, Any]) -> None:
        self.doc, self.cells = doc, doc.get("cells") or {}
        self.name = str((doc.get("subject") or {}).get("name") or "The company")
        table = next((b for b in doc.get("blocks") or [] if b.get("kind") == "table"), None)
        self.rows: List[Dict[str, Any]] = []
        for r in (table or {}).get("rows") or []:
            c = r.get("cells") or {}
            cid = str((c.get("now") or {}).get("cell") or "")
            if cid.endswith(".now"):
                self.rows.append({"key": cid[:-4], "label": str((c.get("name") or {}).get("text") or "")})
        self.period = str((self.cells.get("np.now") or self.cells.get("rev.now") or {}).get("period") or "")
        span = str((self.cells.get("np.chg") or self.cells.get("rev.chg") or {}).get("period") or "")
        self.vs = "a year earlier" if _year_apart(span) else "in the quarter before" if span else ""
        self.lender = any(r["key"] in ("nim", "casa", "gnpa", "nnpa", "pcr", "credit_cost", "car", "cet1") for r in self.rows) or \
            any("after interest" in r["label"] for r in self.rows)

    def num(self, cid: str) -> Optional[float]:
        v = (self.cells.get(cid) or {}).get("value")
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

    def pair(self, k: str) -> Tuple[Optional[float], Optional[float]]:
        return self.num(f"{k}.now"), self.num(f"{k}.then")

    def up(self, k: str) -> Optional[bool]:
        a, b = self.pair(k)
        return None if a is None or b is None or a == b else a > b

    def stronger(self, k: str) -> Optional[bool]:
        """Whether the later figure is the stronger one; None for a one-off, an unknown measure or no change."""
        u = self.up(k)
        if u is None:
            return None
        if k in MONEY or k in UP_IS_STRONGER or k == "opm":
            return u
        if k in UP_IS_WEAKER:
            return not u
        return None

    def label(self, k: str) -> str:
        lab = next((r["label"] for r in self.rows if r["key"] == k), k)
        lab = re.sub(r"\s*\((?:after interest)\)", "", lab)
        return lab if lab[:2].isupper() else lab[:1].lower() + lab[1:]


def _year_apart(span: str) -> bool:
    years = re.findall(r"\b(?:19|20)\d{2}\b", span)
    months = re.findall(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*", span)
    return len(years) == 2 and len(months) == 2 and months[0] == months[1] and int(years[0]) - int(years[1]) == 1


def asked_key(d: _Doc, question: str) -> Optional[str]:
    """The row the question asks for, when it is held with an earlier figure: the meaning match first (where it is installed), then ASKED."""
    q = " ".join((question or "").lower().split())
    if not q:
        return None
    held = {r["key"] for r in d.rows if d.up(r["key"]) is not None or (d.num(f"{r['key']}.now") is not None and d.num(f"{r['key']}.then") is not None)}
    try:
        from . import meaningmatch as MM          # #2718; not on every branch
        for ind in MM.written():
            got = MM.match(q, ind, drop=d.name.lower().split())["id"]
            key = {"revenue": "rev", "operating_profit": "op", "net_profit": "np", "eps": "eps"}.get(str(got), got)
            if key in held:
                return key
    except ImportError:
        pass
    return next((k for rx, k in ASKED if k in held and re.search(rx, q)), None)


# ------------------------------------------------------------------------------------------------ the phrases, from the figures
def moved(d: _Doc, k: str) -> Optional[Tuple[str, str]]:
    """How a row moved, in two parts so a period can go between them, its figures named by their cells and never a signed change inside the
    sentence (ANSWER-FORMAT, 27 Dec 2026): ("rose {rev.by} to {rev.now}", ", from {rev.then} a year earlier"); a loss: ("made a {np.now}",
    ", wider than the {np.then} a year earlier"). None when there is nothing to set it against."""
    a, b = d.pair(k)
    if a is None or b is None:
        return None
    if k in MONEY and (a < 0 or b < 0):
        if k == "eps":
            return None
        made = "had an operating" if k == "op" else "made a"
        if a < 0 and b < 0:
            how = "wider than" if a < b else "narrower than" if a > b else "the same as"
            return (f"{made} {{{k}.now}}", f", {how} the {{{k}.then}} {d.vs}")
        return (f"turned to {'an operating' if k == 'op' else 'a'} {{{k}.now}}", f", from a profit of {{{k}.then}} {d.vs}") if a < 0 else \
            (f"turned to {'an operating' if k == 'op' else 'a'} profit of {{{k}.now}}", f", from a {{{k}.then}} {d.vs}")
    if a == b:
        return (f"was {{{k}.now}}", f", as {d.vs}")
    verb = ("widened" if a > b else "narrowed") if k in MARGINS else ("rose" if a > b else "fell")
    by = f" {{{k}.by}}" if f"{k}.by" in d.cells else ""
    return (f"{verb}{by} to {{{k}.now}}", f", from {{{k}.then}} {d.vs}")


def _pos(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def _subject(d: _Doc, k: str, own: bool = False, point: bool = False) -> str:
    """Who moved: the company itself for a loss line ("Tarang Telecom made a loss of ..."), else the company's measure."""
    a, b = d.pair(k)
    if k in MONEY and a is not None and b is not None and (a < 0 or b < 0):
        return d.name if own else "The company" if point else "it"
    lab = d.label(k)
    return f"{_pos(d.name)} {lab}" if own else lab[:1].upper() + lab[1:] if point else f"its {lab}"


def verdict(d: _Doc, question: str = "") -> Optional[str]:
    """The answer to what was asked when the question asks for a measure other than net profit (the filler's verdict leads with net profit
    and stands otherwise): that measure leads, and net profit, or the first line moving the other way, follows in the same breath."""
    lead = asked_key(d, question)
    if lead is None or lead == "np" or not d.period:
        return None
    how = moved(d, lead)
    if how is None:
        return None
    first = f"{_subject(d, lead, own=True)} {how[0]} in the {d.period} quarter{how[1]}"
    good = d.stronger(lead)
    held = {r["key"] for r in d.rows}
    industry = [r["key"] for r in d.rows if r["key"] not in MONEY and r["key"] != "opm"]
    money = [k for k in ("np", "rev", "op", "opm") if k in held]
    order = [k for k in money[:1] + industry + money[1:] if k != lead and k not in ("npc", "eps", "exc", "disc")]
    other = next((k for k in order if good is not None and d.stronger(k) is not None and d.stronger(k) != good), None)
    link = (", but " if good else ", even though ") if other is not None else ", and "
    if other is None:
        other = "np" if "np" in held and lead != "np" and d.stronger("np") is not None else None
    tail = moved(d, other) if other is not None else None
    if tail is None:
        return first + "."
    return first + link + f"{_subject(d, other)} {tail[0]}."


def means(d: _Doc, k: str) -> Optional[str]:
    """A row's "What it means" from its own move (MEANS), for the measures whose meaning is written; None leaves the filler's line."""
    up = d.up(k)
    if k not in MEANS or up is None:
        return None
    return MEANS[k][0 if up else 1]


_FINDING = re.compile(r"^[^.]{1,80}\. It moved (?:up|down) by \{(?P<k>[a-z0-9_]+)\.by\}, while (?P<rest>.{1,120})\.$")


def point(d: _Doc, now: str) -> Optional[str]:
    """The filler's finding on an industry measure ("Gross NPA weakened. It moved up by {gnpa.by}, while interest earned rose {rev.by}.") said
    with its figures and what the move means: "Gross NPA rose {gnpa.by} to {gnpa.now}, while interest earned rose {rev.by}: a larger share of
    its loans has stopped being repaid." The pairing is the filler's; any other finding keeps the filler's words."""
    m = _FINDING.match(" ".join((now or "").split()))
    if not m or m.group("k") not in MEANS:
        return None
    k = m.group("k")
    how, meaning = moved(d, k), means(d, k)
    if how is None or meaning is None:
        return None
    return f"{_subject(d, k, point=True)} {how[0]}, while {m.group('rest')}: {meaning[:1].lower()}{meaning[1:]}"


# ------------------------------------------------------------------------------------------------ the checks on each line
def _judged(text: str) -> bool:
    from .answershape import _JUDGE
    from .explain import JUDGEMENT
    plain = re.sub(r"\{[^{}]*\}", " ", text)
    return bool(JUDGEMENT.search(plain) or _JUDGE.search(plain))


def agrees(text: str, d: _Doc, own: Optional[str] = None) -> bool:
    """Each clause's direction words agree with the cells it names (or, for a line naming no cell, with `own`, the row it is about). A clause
    naming cells of two rows is judged by the first."""
    named = D.refs(text)
    marked = D.REF.sub(lambda m: f" cellref{named.index(m.group(1))} ", text)          # a cell's id has dots: mark it before splitting
    for clause in re.split(r"[;:,.]|\bbut\b|\beven though\b|\band\b", marked):
        ws = [w for w in re.findall(r"[a-z]+", clause.lower()) if not w.startswith("cellref")]
        ids = [named[int(n)] for n in re.findall(r"cellref(\d+)", clause)] or ([f"{own}.now"] if own else [])
        if not ids:
            continue
        k, quarter = ids[0].split(".")[0], ids[0].split(".")[-1] in ("prev", "qby", "qchg")
        a, b = d.num(f"{k}.now"), d.num(f"{k}.prev" if quarter else f"{k}.then")
        up = None if a is None or b is None or a == b else a > b
        loss = k in MONEY and a is not None and b is not None and a < 0 and b < 0      # wider / narrower then speak of the loss
        ups, downs = ((_UP - _LOSS_DOWN) | _LOSS_UP, (_DOWN - _LOSS_UP) | _LOSS_DOWN) if loss else (_UP, _DOWN)
        says_up, says_down = any(w in ups for w in ws), any(w in downs for w in ws)
        if says_up and says_down:
            return False
        if (says_up and up is not True) or (says_down and up is not False):
            return False
    return True


def _sound(text: Optional[str], ask: Dict[str, Any], d: _Doc, own: Optional[str] = None) -> bool:
    if not text or text == ask.get("now"):
        return False
    allowed = {c["id"] for c in ask.get("cells") or []}
    signed = any((d.cells.get(r) or {}).get("signed") for r in D.refs(text))
    return (D.words_in(text, d.cells) <= ask["limit"] and set(D.refs(text)) <= allowed and not D.typed_figure(D.REF.sub(" ", text))
            and not signed and not D.CAUSAL.search(text) and agrees(text, d, own) and not _judged(text))


# ------------------------------------------------------------------------------------------------ the replies
def _row_of(doc: Dict[str, Any], slot: str) -> Optional[str]:
    """The row key a table, point or watch slot is about, from the place's own cells."""
    parts = slot.split(".")
    b = doc["blocks"][int(parts[1])]
    if b.get("kind") == "table":
        cid = str(((b["rows"][int(parts[3])].get("cells") or {}).get("now") or {}).get("cell") or "")
        return cid.split(".")[0] if cid else None
    if b.get("kind") == "twosides":
        refs = D.refs(b[parts[2]]["points"][int(parts[4])])
        return refs[0].split(".")[0] if refs else None
    if b.get("kind") == "watch":
        refs = D.refs(b["items"][int(parts[3])].get("measure") or "")
        return refs[0].split(".")[0] if refs else None
    return None


def replies(doc: Dict[str, Any], question: str = "") -> List[Dict[str, str]]:
    """The composer's line for each place where it says more than the filler's, each checked; nothing for the rest."""
    if not isinstance(doc, dict) or doc.get("type") != "results":
        return []
    d = _Doc(doc)
    out: List[Dict[str, str]] = []
    for ask in W.requests(doc, question):
        slot, kind = ask["slot"], ask["block"]
        text, own = None, None
        if kind == "verdict":
            text = verdict(d, question)
        elif kind == "table" and slot.endswith(".means.text"):
            own = _row_of(doc, slot)
            text = means(d, own) if own else None
        elif kind == "twosides":
            own = _row_of(doc, slot)
            text = point(d, ask["now"])
        if _sound(text, ask, d, own):
            out.append({"slot": slot, "text": str(text)})
    return out


def compose(doc: Dict[str, Any], question: str = "") -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    """The document with the composer's lines in (answerwords.fill), and the lines fill refused, if any."""
    return W.fill(doc, replies(doc, question))


__all__: Sequence[str] = ("replies", "compose", "verdict", "means", "point", "moved", "agrees", "asked_key")
