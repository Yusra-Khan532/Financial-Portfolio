"""The answer cards in the qualitative shape (ask/answershape.py; the owner, 24 Dec 2026: answers that explain, not bare values). Each function
builds a card kind's Parts from the facts that card already holds (never a new figure, never a new reading), and `shaped` writes them into
the card: the text rendered by answershape.render, the follow-ups as card["followups"] (the panel's chips) and the parts as card["parts"].
Used only with ASK_EXPLAIN on (answershape.enabled), the switch B7's composer uses too, so every answer path moves to the shape together.
A card whose parts do not explain (answershape.problems) is left as it was: the shape never makes an answer worse. Pure: tested
(tests/test_shaped_cards.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

from . import answershape as A


def level_of(card: Optional[Dict[str, Any]]) -> str:
    """The answer level a card reports in its done (the house limits, ask/depth.LIMITS): "standard" only when the shape made it longer than a
    brief answer may be; any other card, shaped or not, stays "brief" (the coordinator, 24 Dec 2026: the level says what the answer is)."""
    from . import shape
    from .depth import LIMITS
    if not card or not card.get("parts"):
        return "brief"
    return "standard" if int(shape.measure(str(card.get("text") or ""))["words"]) > int(LIMITS["brief"]["words"]) else "brief"


def shaped(card: Optional[Dict[str, Any]], parts: Optional[A.Parts], question: str = "", glossary_term: Optional[str] = None,
           undated: bool = False) -> Optional[Dict[str, Any]]:
    """The card with its text in the shape, its follow-ups and its parts; the card unchanged when the parts are missing or do not explain.
    `glossary_term`: a DEFINE_ONLY term's definition card, judged as service.reads_like_advice judges it (the term's own name taken out)."""
    if card is None or parts is None:
        return card
    try:
        text = A.render(parts)
    except ValueError:
        return card
    if A.problems(text, parts.followups, question, glossary_term, undated):
        return card
    return dict(card, text=text, followups=list(parts.followups), parts=parts.as_dict())


# ------------------------------------------------------------------------------------------------ define: one Glossary entry
# Words too general to stand as a follow-up of their own ("share", "price", "account"): an entry named only by one is never suggested
_GENERIC = {"share", "shares", "price", "prices", "account", "accounts", "profit", "profits", "equity", "debt", "company", "stock", "stocks", "bank",
            "banks", "interest", "tax", "taxes", "loan", "loans", "deposit", "deposits", "market", "markets", "revenue", "earnings", "cash", "asset",
            "assets", "fund", "funds", "income", "cost", "costs", "rate", "rates", "return", "returns", "value", "growth", "capital", "money", "ledger"}


_STOP = {"the", "a", "an", "of", "to", "in", "on", "and", "or", "for", "by", "as", "is", "it", "its", "at", "with", "from", "that", "this", "be",
         "are", "was", "can", "how", "much", "more", "less", "than", "each", "per", "one", "all", "not", "into", "over", "after", "before"} | _GENERIC


def _content(text: str) -> set:
    return {w for w in re.findall(r"[a-z][a-z'-]{2,}", (text or "").lower()) if w not in _STOP}


def _clean(e: Dict[str, Any]) -> bool:
    """An entry whose name reads as one thing to ask about ("EPS"), not a pair or a list ("Net interest income and NIM", "Score bands (...)")."""
    term = str(e.get("term") or "")
    return bool(term) and " and " not in term and "," not in term and " vs" not in term.lower()


_NAMES: Dict[int, tuple] = {}


def _names(idx: Dict[str, Dict[str, Any]]) -> tuple:
    """(every entry once, [(name, entry)]) for the names that may stand as a follow-up, read once per Glossary index."""
    key = id(idx)
    if key not in _NAMES:
        every = list({id(v): v for v in idx.values()}.values())
        names: List[tuple] = []
        for e in every:
            if not _clean(e):
                continue
            for k, name in enumerate([e.get("term", ""), *(e.get("aliases") or [])]):
                raw = re.sub(r"\s*\([^)]*\)\s*", " ", str(name)).strip()
                n = raw.lower()
                if len(n) < 3 or n in _GENERIC or " and " in n:
                    continue
                if " " not in n and not (raw.isupper() and len(raw) <= 8) and (k > 0 or len(n) < 6):
                    continue      # one plain word counts only as the entry's own name of 6+ letters ("collateral"); an abbreviation always ("EPS")
                names.append((n, e))
        words = {id(e): _content(" ".join(str(e.get(x) or "") for x in ("term", "meaning"))) for e in every}
        _NAMES.clear()
        _NAMES[key] = (every, names, words)
    return _NAMES[key]


def _mentioned(t: Dict[str, Any], idx: Dict[str, Dict[str, Any]], most: int = 2, fill: bool = True) -> List[Dict[str, Any]]:
    """Other Glossary entries this entry's own words name (its meaning, why and how): its own topic's first, then in the order they come; then
    entries of its topic. A name that is one general word ("share") never counts."""
    own = str(t.get("id") or "")
    topic = t.get("topic")
    words = " ".join(str(t.get(k) or "") for k in ("meaning", "why", "how")).lower()
    every, names, their = _names(idx)
    hits: List[tuple] = []
    seen = {own}
    for n, e in names:                    # (name, entry), each entry's names in its own order: its first name found counts
        eid = str(e.get("id") or "")
        if eid in seen or n not in words:
            continue
        m = re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", words)
        if m:
            hits.append((0 if e.get("topic") == topic else 1, m.start(), -len(n), e))
            seen.add(eid)
    out = [h[3] for h in sorted(hits, key=lambda h: h[:3])][:most]
    if fill and len(out) < most:          # entries of its topic that share the most words with its own (at least one), never a stranger
        mine = _content(words + " " + str(t.get("term") or ""))
        same = []
        for e in every:
            if e.get("topic") != topic or str(e.get("id") or "") in seen or not _clean(e):
                continue
            k = len(mine & their[id(e)])
            if k:
                same.append((-k, str(e.get("term") or ""), e))
        out += [e for _, _, e in sorted(same, key=lambda h: h[:2])][:most - len(out)]
    return out


def _named(term: str) -> str:
    """A term as a question names it: its short form when it has one ("P/E"), else the term with a lower-case first letter unless it is an
    abbreviation ("collateral", "EBITDA", "CASA ratio")."""
    m = re.match(r"^(.+?)\s*\(([^)]{1,40})\)\s*$", (term or "").strip())
    if m:
        before, inside = m.group(1).strip(), m.group(2).strip()
        if re.fullmatch(r"[A-Z][A-Za-z0-9&/.-]{0,9}", inside) and any(c.isupper() for c in inside[1:] + inside[:1]) and len(inside) <= 10:
            return inside                       # "Price-to-earnings ratio (P/E)" -> "P/E"
        term = before                           # "EMI (equated monthly instalment)" -> "EMI"; "duration (interest-rate sensitivity)" -> "duration"
    t = (term or "").strip()
    if len(t) > 1 and t[0].isupper() and t[1].islower():
        return t[0].lower() + t[1:]
    return t


def define_parts(t: Dict[str, Any], idx: Dict[str, Dict[str, Any]], source: str, asked: Sequence[str] = ()) -> Optional[A.Parts]:
    """A Glossary entry as Parts: the lead is its meaning; "What it means" is why it matters; Context is how it is read, its formula and what
    FinLit does with it (the worked example fills a place left empty); the follow-ups ask for the entries its own words name."""
    term = str(t.get("term") or "").strip()
    meaning = " ".join(str(t.get("meaning") or "").split())
    if not term or not meaning:
        return None
    src = f"[{source}: {term}]"
    context: List[str] = []
    if t.get("how"):
        context.append(f"How it is read: {' '.join(str(t['how']).split())} {src}")
    if t.get("formula"):
        context.append(f"Formula: {' '.join(str(t['formula']).split())} {src}")
    ex = t.get("example")
    if ex:      # the worked example always goes in (row 05 of the owner's 35: the most useful line for a beginner); "On FinLit" gives way first
        steps = [" ".join(str(x).split()) for x in ex] if isinstance(ex, list) else [" ".join(str(ex).split())]
        context.append("Example: " + " ".join(steps) + f" {src}")
    if t.get("finlit"):
        context.append(f"On FinLit: {' '.join(str(t['finlit']).split())} {src}")
    why = " ".join(str(t.get("why") or "").split())
    named = [e for e in _mentioned(t, idx, most=2, fill=False)]
    fu = [f"What is {_named(str(e.get('term') or ''))}?" for e in named]
    if t.get("formula"):
        fu.append(f"How is {_named(term)} worked out?")
    if len(fu) < 2:
        fu += [f"What is {_named(str(e.get('term') or ''))}?" for e in _mentioned(t, idx, most=2 - len(fu) + len(named), fill=True)[len(named):]]
    from .advice import advice_intent
    fu = [q for q in fu if not advice_intent(q)]       # a follow-up the question gate would refuse ("How is target price worked out?") is never offered
    missing: Dict[str, str] = {}
    if not why:
        missing["meaning"] = "No note on why it matters is held for this term."
    if not context:
        missing["context"] = "No worked reading is held for this term."
    return A.Parts(lead=f"{term}: {meaning} {src}", lead_points=list(asked), meaning=[why] if why else [], context=context[:3], followups=fu[:3],
                   missing=missing)    # asked: the lines answering the part asked "for" (M9 Q5), with the lead


# ------------------------------------------------------------------------------------------------ breadth: the market's day (MKT-13 and the rest)
BREADTH_SRC = "[FinLit market breadth, Sector Pulse's stocks]"


def breadth_parts(lines: List[str], t: Dict[str, Any], p: Optional[Dict[str, Any]], ad: bool) -> Optional[A.Parts]:
    """The breadth card's lines as Parts (never for "which stocks crossed", whose lines say what is not held). `t` and `p` are the latest
    session's counts and the one before; `lines` are breadth_lines' own, so every figure is the card's. The meaning says what the counts
    describe, worded by their direction only."""
    if not lines:
        return None
    a200, n200 = t.get("a200"), t.get("n200")
    rose, fell = t.get("rose"), t.get("fell")
    fu_ad = "What was today's advance-decline ratio?"
    fu_200, fu_50 = "How many stocks are above their 200-day average?", "How many stocks are above their 50-day average?"
    if ad and isinstance(rose, int) and isinstance(fell, int):
        lead, rest = lines[0], lines[1:]
        if rose > fell:
            meaning = "More stocks rose than fell, so the day's gains were spread across many stocks rather than held by a few."
        elif rose < fell:
            meaning = "More stocks fell than rose, so the day's declines were spread across many stocks rather than held by a few."
        else:
            meaning = "As many stocks rose as fell, so the day was evenly split."
        follow = [fu_200, fu_50]
    else:
        lead, rest = lines[0], lines[1:]
        if not (isinstance(a200, int) and n200):
            return None
        half = "More than half" if a200 * 2 > n200 else ("Fewer than half" if a200 * 2 < n200 else "Exactly half")
        meaning = f"{half} of the stocks counted closed above their 200-day average, the long-run price trend FinLit counts for each stock."
        if p and isinstance(p.get("a200"), int) and p.get("n200"):
            now, then = a200 / n200, p["a200"] / p["n200"]
            meaning += (" That share was higher than the session before." if now > then else
                        " That share was lower than the session before." if now < then else " That share was the same as the session before.")
        follow = [fu_ad, fu_50]
    context = []
    for x in rest:
        x = x[2:] if x.startswith("- ") else x
        context.append(x if "[" in x else f"{x.rstrip('.')}. {BREADTH_SRC}")
    return A.Parts(lead=lead, meaning=[meaning], context=context[:3],
                   missing={} if context else {"context": "No other count is held for this session."}, followups=follow)


# ------------------------------------------------------------------------------------------------ a group's revenue growth (M6-10)
def group_parts(got: List[Dict[str, Any]], shrank: List[Dict[str, Any]], members: set, label: str, span: str, source: str,
                most: int) -> Optional[A.Parts]:
    """groupresults.card's rows as Parts: the fastest grower leads; the meaning says how spread the growth was (how many grew, how many
    shrank, from the rows); Context names the next fastest, the companies that shrank and how many have declared."""
    if len(got) < 2:
        return None
    def nm(r: Dict[str, Any]) -> str:
        return str(r.get("name") or r["symbol"])
    def pct(r: Dict[str, Any]) -> str:
        return f"{float(r['revenueYoY']):+.1f}%".replace("+-", "-")
    top = got[0]
    grew = [r for r in got if float(r["revenueYoY"]) >= 0]
    lead = (f"{nm(top)} grew revenue fastest among the {label} that have declared {span}: {pct(top)} on a year earlier, to "
            f"₹{float(top['revenue']):,.0f} Cr. {source}") if float(top["revenueYoY"]) >= 0 else \
           (f"None of the {len(got)} {label} that have declared {span} grew revenue on a year earlier; {nm(top)} came closest at {pct(top)}. {source}")
    fast10 = sum(1 for r in grew if float(r["revenueYoY"]) >= 10)
    meaning = (f"{len(grew)} of the {len(got)} grew" + (f", {fast10} of them by 10% or more" if fast10 else "") +
               (f", while {len(shrank)} sold less than a year earlier." if shrank else ", and none sold less than a year earlier."))
    context = []
    nxt = [r for r in grew[1:most]]
    if nxt:
        context.append("Next fastest: " + ", ".join(f"{nm(r)} {pct(r)}" for r in nxt) + f". {source}")
    if shrank:
        context.append("Shrank: " + ", ".join(f"{nm(r)} {pct(r)}" for r in shrank) + f". {source}")
    context.append(f"{len(got)} of the {len(members)} {label} FinLit classifies have declared this quarter so far. [FinLit results page]")
    follow = [f"How did {label}' operating margins change in {span.split(' (')[0]}?" if label.endswith("s") else
              f"How did {label}'s operating margins change in {span.split(' (')[0]}?",
              f"What was {nm(top)}'s revenue growth over the last four quarters?"]
    return A.Parts(lead=lead, meaning=[meaning], context=context[:3], followups=follow)


# ------------------------------------------------------------------------------------------------ figures: one company, one measure
def figures_parts(name: str, label: str, shown: str, period: str, src: str, t: Optional[Dict[str, Any]], source: str) -> Optional[A.Parts]:
    """One company's one measure as Parts: the lead is the figure with its period and source; "What it means" says what the measure counts
    (the Glossary's meaning, so nothing is said of the company that FinLit does not hold); Context is how the measure is read and the formula,
    from the same entry; the follow-ups ask for the measure against the company's peers and for the measure's meaning. No entry: no shape."""
    if not t or not shown:
        return None
    term = str(t.get("term") or "")
    gsrc = f"[{source}: {term}]"
    when = f" ({period})" if period and period not in src else ""
    lead = f"{name}'s {label} is {shown}{when}. [{src}]"
    meaning = f"{label} measures this: {' '.join(str(t.get('meaning') or '').split())}"
    context = []
    if t.get("how"):
        context.append(f"How it is read: {' '.join(str(t['how']).split())} {gsrc}")
    if t.get("formula"):
        context.append(f"Formula: {' '.join(str(t['formula']).split())} {gsrc}")
    if t.get("finlit"):
        context.append(f"On FinLit: {' '.join(str(t['finlit']).split())} {gsrc}")
    short = _named(term)
    return A.Parts(lead=lead, meaning=[meaning], context=context[:3], missing={} if context else {"context": "No reading of this measure is held."},
                   followups=[f"How does {name}'s {label} compare with its peers?", f"What is {short}?"])


# ------------------------------------------------------------------------------------------------ a company's latest quarterly results
RESULTS_SRC = "[FinLit company report, quarterly results]"


def results_parts(name: str, sym: str, quarter: str, figures: List[str], quotes: List[str], yoy: Dict[str, Optional[float]]) -> Optional[A.Parts]:
    """The results card as Parts: the lead names the quarter and its figure lines follow it (lead points); "What it means" says, from the
    figures alone, whether sales and profit were higher or lower than a year earlier; Context is the results filing's own words (each checked
    on its page), or the line saying FinLit holds none yet; the follow-ups ask for the company's growth against its peers and its P/E."""
    if not figures or not quarter:
        return None
    pts = [x[2:] if x.startswith("- ") else x for x in figures]
    ended = next((m.group(0) for x in pts if x.startswith("Quarter: ") for m in [re.search(r"\(ended [^)]+\)", x)] if m), "")
    pts = [x for x in pts if not x.startswith("Quarter: ")]
    rev, npf = yoy.get("revenue"), yoy.get("net_profit")
    missing: Dict[str, str] = {}
    meaning: List[str] = []
    if rev is not None and npf is not None:
        word = lambda d: "up" if d >= 0 else "down"         # noqa: E731
        both = ("both sales and profit were higher than a year earlier" if rev >= 0 and npf >= 0 else
                "both sales and profit were lower than a year earlier" if rev < 0 and npf < 0 else
                "sales were higher than a year earlier but profit was lower" if rev >= 0 else "sales were lower than a year earlier but profit was higher")
        meaning.append(f"Revenue was {word(rev)} {abs(rev):.1f}% and net profit {word(npf)} {abs(npf):.1f}% on the same quarter a year earlier: {both}.")
    else:
        missing["meaning"] = "No change on a year earlier is worked out here, as one of the two quarters shows a loss or is not held."
    context = [x[2:] if x.startswith("- ") else x for x in quotes][:3]
    return A.Parts(lead=f"{name} ({sym}): its latest quarterly results, {quarter}{' ' + ended if ended else ''}. {RESULTS_SRC}", lead_points=pts, meaning=meaning,
                   context=context, missing=missing | ({} if context else {"context": "No checked words of this quarter's results filing are held yet."}),
                   followups=[f"How does {name}'s revenue growth compare with its peers?", f"What is {name}'s P/E?"])


# ------------------------------------------------------------------------------------------------ who holds a company: institutions
def holders_parts(name: str, sym: str, own: Dict[str, Any], lines: List[str], question: str) -> Optional[A.Parts]:
    """The holders card as Parts: the lead names the filing, the institutions' lines follow it; "What it means" says, from the year's changes
    alone, whether foreign and domestic institutions own more or less of the company than a year earlier (never why, never what next);
    Context is the other holder groups the filing shows, and the mutual-funds line when asked; the follow-ups ask for the change by quarter and
    the domestic institutions' share."""
    if not lines:
        return None
    latest = {x.get("key"): x for x in (own or {}).get("latest") or [] if isinstance(x, dict)}
    per = (own or {}).get("periods") or []
    as_of = (own or {}).get("asOf") or (per[-1] if per else "")
    if not as_of:
        return None
    src = f"[FinLit shareholding pattern · {as_of} filing]"
    inst = [x for x in lines if not x.startswith("- Mutual funds")]
    mf = [x for x in lines if x.startswith("- Mutual funds")]

    def way(d: Any) -> Optional[str]:
        if not isinstance(d, (int, float)):
            return None
        return "a larger share than" if d >= 0.005 else ("a smaller share than" if d <= -0.005 else "the same share as")
    said = []
    for key, who in (("fii", "foreign institutions"), ("dii", "domestic institutions")):
        w = way((latest.get(key) or {}).get("change1yPts"))
        if w:
            said.append(f"{who} own {w} a year earlier")
    missing: Dict[str, str] = {}
    meaning = [("; ".join(said) + ".")[0].upper() + ("; ".join(said) + ".")[1:]] if said else []
    if not said:
        missing["meaning"] = "No change over a year is held for the institutions in this filing."
    context = [f"{x['label']}: {x['value']:g}% of the shares ({as_of}) {src}" for k, x in latest.items()
               if k not in ("fii", "dii") and isinstance(x.get("value"), (int, float)) and x.get("label")][:2]
    context += [x[2:] for x in mf]
    if not context:
        missing["context"] = "No other holder group is held in this filing."
    return A.Parts(lead=f"{name} ({sym}): what institutions hold, from its shareholding pattern for {as_of}. {src}",
                   lead_points=[x[2:] if x.startswith("- ") else x for x in inst], meaning=meaning, context=context[:3], missing=missing,
                   followups=[f"How did {name}'s FII holding change over the last four quarters?", f"What is the DII holding in {name}?"])


# ------------------------------------------------------------------------------------------------ one company's KPI (the KPI registry)
def kpi_parts(name: str, label: str, cells: List[Dict[str, Any]], definition: str, cite: Any) -> Optional[A.Parts]:
    """One company's one KPI as Parts: the newest filed value leads with its document and page; "What it means" says what the KPI measures
    (the registry's own definition) and whether the newest value is above or below the quarter filed before it (the same KPI, the same
    company: the only comparison the registry allows); Context is the earlier filed quarters; the follow-ups ask for the quarters and the
    company's P/E."""
    if not cells or not definition:
        return None
    newest = cells[0]
    lead = f"{name}'s {label} was {newest['valueText']} in {newest['quarter']}. [{cite(newest)}]"
    meaning = [f"{label} measures this: {' '.join(definition.split())}"]
    if len(cells) > 1 and isinstance(newest.get("value"), (int, float)) and isinstance(cells[1].get("value"), (int, float)):
        a, b = float(newest["value"]), float(cells[1]["value"])
        way = "higher than" if a > b else ("lower than" if a < b else "the same as")
        meaning.append(f"The {newest['quarter']} figure is {way} the {cells[1]['quarter']} figure ({cells[1]['valueText']}).")
    context = [f"{label}, {c['quarter']}: {c['valueText']} [{cite(c)}]" for c in cells[1:4]]
    return A.Parts(lead=lead, meaning=meaning, context=context, missing={} if context else {"context": "No earlier filed quarter is held for this KPI."},
                   followups=[f"What was {name}'s {label} in each of the last four quarters?", f"What is {name}'s P/E?"])


# ------------------------------------------------------------------------------------------------ one sector's IPOs (M6-25)
def ipo_parts(rows: List[Dict[str, Any]], lines: List[str], sector: str, span: str, as_of_text: str, src: str, follow_year: int) -> Optional[A.Parts]:
    """The IPO card as Parts (only when it found issues): the lead names the sector and the span with its source, the issues follow it; "What
    it means" counts, from the records alone, how many trade above and below their issue price at their latest close; Context is the
    listing-day split; the follow-ups ask for the year before and what an issue price is."""
    if not rows or not lines:
        return None
    since = [float(it["sinceIpoPct"]) for it in rows if isinstance(it.get("sinceIpoPct"), (int, float))]
    listing = [float(it["listingPct"]) for it in rows if isinstance(it.get("listingPct"), (int, float))]
    n = len(rows)
    missing: Dict[str, str] = {}
    meaning, context = [], []
    if since:
        up, down = sum(1 for x in since if x > 0), sum(1 for x in since if x < 0)
        meaning.append(f"Of the {len(since)} with a close since listing, {up} {'is' if up == 1 else 'are'} above the issue price at the latest close "
                       f"and {down} below it.")
    else:
        missing["meaning"] = "No close since listing is held yet for these issues."
    if listing:
        up, down = sum(1 for x in listing if x > 0), sum(1 for x in listing if x < 0)
        context.append(f"On listing day, {up} of the {len(listing)} with a listing price listed above the issue price and {down} below. [{src}]")
    else:
        missing["context"] = "No listing-day price is held for these issues."
    pts = [x[2:] if x.startswith("- ") else x for x in lines]
    return A.Parts(lead=f"{n} IPO{'s' if n != 1 else ''} in {sector} {span}, newest first, as of {as_of_text}. [{src}]", lead_points=pts,
                   meaning=meaning, context=context, missing=missing,
                   followups=[f"Which {sector} IPOs listed in {follow_year}?", "What is issue price?"])


# ------------------------------------------------------------------------------------------------ two Glossary entries side by side
def _clause(text: str, most: int = 16) -> str:
    """The first clause of a meaning, for a short lead: up to its first comma or semicolon once 6 words are in, else its first `most` words."""
    words = " ".join(str(text or "").split()).split(" ")
    depth = 0
    for i, w in enumerate(words[:most]):
        depth += w.count("(") - w.count(")")
        if depth > 0:
            continue                                             # never cut inside a parenthesis ("(one month, one year)")
        if w.endswith(".") and not re.search(r"\d\.$|\b[A-Z]\.$", w):
            return " ".join(words[:i + 1]).rstrip(".")          # the first sentence ends first
        if i >= 5 and w.endswith((",", ";")):
            return " ".join(words[:i + 1]).rstrip(",;")
    cut = words[:most]
    while cut and sum(x.count("(") - x.count(")") for x in cut) > 0:
        cut = cut[:-1]                                           # no open parenthesis left at the end
    return " ".join(cut).rstrip(",;.")


def _lower_name(term: str) -> str:
    """A term in the middle of a sentence: "backwardation", but "SME IPO" and "NRO account" keep their capitals."""
    t = (term or "").strip()
    return t[0].lower() + t[1:] if len(t) > 1 and t[0].isupper() and t[1].islower() else t


def terms_parts(ts: List[Dict[str, Any]], table: List[str], source: str, first: Any) -> Optional[A.Parts]:
    """Two Glossary entries compared as Parts: the lead sets each one's first clause side by side (a short, direct line); the table keeps what
    each is (and the formula); "What it means" is why each matters; Context is how each is read; the follow-ups ask for each one alone. Two
    entries only: three or four stay as today's table. The table loses its why and how rows, which the parts now say once."""
    if len(ts) != 2 or not all(t.get("meaning") for t in ts):
        return None
    a, b = ts
    na, nb = str(a.get("term") or ""), str(b.get("term") or "")
    src = f"[{source}]"
    def says(name: str, meaning: str) -> str:              # "Contango is a futures market in which ..." (a sentence, never a "Term:" label)
        c = _clause(meaning)
        c = c[0].lower() + c[1:] if c.split(" ")[0] in ("A", "An", "The") else c
        return f"{name} is {c}" if c.split(" ")[0].lower() in ("a", "an", "the") else f"{name}: {c}"
    lead = f"{says(na, str(a['meaning']))}, while {says(_lower_name(nb), str(b['meaning']))}. {src}"
    keep = [x for x in table if x.startswith(("| |", "|---", "| What it is |", "| Formula |"))]
    meaning = [f"{n}: {first(str(t['why']), 1)}" for n, t in ((na, a), (nb, b)) if t.get("why")]          # one sentence each: a brief answer
    context = [f"{n}, how it is read: {first(str(t['how']), 1)} [{source}: {n}]" for n, t in ((na, a), (nb, b)) if t.get("how")]
    return A.Parts(lead=lead, table=keep, meaning=meaning, context=context,
                   missing=({} if meaning else {"meaning": "No note on why they matter is held for these terms."}) |
                           ({} if context else {"context": "No worked reading is held for these terms."}),
                   followups=[f"What is {_named(na)}?", f"What is {_named(nb)}?"])


# ------------------------------------------------------------------------------------------------ a calculation on the member's own figures
_CALC_SKIP = re.compile(r"^(?:Formula|Assumes|This works|With |Using )", re.I)


def calc_parts(lines: List[str], question: str, idx: Dict[str, Dict[str, Any]], term_of: Any) -> Optional[A.Parts]:
    """The calculator card as Parts: the result leads (its own source line); "What it means" is the calculator's own reading of the result (its
    first plain line: the total paid, the gain spread over the years); Context is the formula, the assumption and the note that it is not a
    forecast, each with the calculator as source; the follow-ups ask what the measure is and how it is worked out. Never a new figure."""
    if not lines or "[" not in lines[0]:
        return None
    pts = [x[2:] if x.startswith("- ") else x for x in lines[1:]]
    plain = [x for x in pts if not _CALC_SKIP.match(x)]
    rest = [x for x in pts if _CALC_SKIP.match(x)]
    if not plain:
        return None
    src = "[FinLit calculator]"
    toks = re.findall(r"[A-Za-z0-9][A-Za-z0-9/&'-]*", question or "")
    hits = []                                    # Glossary names the question holds: one with a formula first, then the longest, then the first
    for size in (3, 2, 1):
        for i in range(len(toks) - size + 1):
            cand = " ".join(toks[i:i + size])
            if size == 1 and (len(cand) < 3 or cand.lower() in _GENERIC or cand.lower() in _STOP):
                continue
            t = term_of(cand)
            if t and _clean(t):
                hits.append((0 if t.get("formula") else 1, -size, i, t))
    term = sorted(hits, key=lambda h: h[:3])[0][3] if hits else None
    if not term:
        return None
    named = _named(str(term.get("term") or ""))
    follow = [f"What is {named}?"] + ([f"How is {named} worked out?"] if term.get("formula") else [])
    if len(follow) < 2:
        return None
    context = [x if "[" in x else f"{x.rstrip('.')}. {src}" for x in rest][:3]
    return A.Parts(lead=lines[0], meaning=[plain[0]], context=context, missing={} if context else {"context": "No formula line is held."},
                   followups=follow)
