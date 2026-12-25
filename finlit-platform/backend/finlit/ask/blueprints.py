"""Answer blueprints (the founder, 25 Nov 2026: "work on the structure, answer structure ... at the end we need perfect things"; the model stays
Haiku for cost). A small model follows one concrete shape far better than many abstract rules, so each kind of question gets its own shape: the
lead line, the section titles in order, and what each section holds. The shape goes in the note with the question (after the cached prefix, so the
cache stays warm and it costs nothing), and only when the answer style "ask_answer_v2" is switched on (Console > Data health > Features).

`kind_of(question, kinds, bank)` picks one blueprint; `blueprint(kind)` is its text. Pure functions; no model, no reads.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence

# ------------------------------------------------------------------------------------------------ what shape a question needs
_GREETING = re.compile(r"^\s*(hi|hello|hey|namaste|thanks|thank you|ok|okay|good (?:morning|evening|afternoon))\b[\s!.?]*$", re.I)
_DEFINE = re.compile(r"\b(what (?:is|are|does)|meaning of|define|definition|explain|kya (?:hai|hota)|matlab|how (?:is|do you) (?:calculate|compute)d?)\b", re.I)
_HOWTO = re.compile(r"\b(how (?:do|can|to) (?:i|you|we)|where (?:do|can) i|steps? to|how does finlit|use the|set up|add (?:a|my)|create (?:a|an))\b", re.I)
_METRIC = (r"(?:current |latest |today'?s )?(?:price|share price|stock price|market cap|p/?e|pe ratio|p/?b|roe|roce|dividend yield|nav|eps|book value|"
           r"debt to equity|52[- ]week (?:high|low))")
_LOOKUP = re.compile(r"\b(what(?:'s| is| was) (?:the )?(?:[\w&.-]+(?:'s|s')? ){0,4}?" + _METRIC + r"\b|price of|share price|stock price|\bnav of|market cap of|"
                     r"when (?:is|are|was|were) .{0,40}(?:results?|agm|dividend|record date|ex[- ]date|listing))", re.I)
# Task #601 (owner, 7 Dec 2026: "whatever the comparing things, that should be shown into table format"): one detector for every wording that compares
# two or more things, in English and Hinglish. "how is auto ancillary different from automobile companies" was read as an explanation, so it was answered
# in sections with no table. "different types of funds" is not a comparison (it lists kinds), so a bare "different" never counts.
COMPARE_CUE = (r"vs\.?|versus|compare[ds]?|comparing|comparison|compared (?:to|with)|differences? (?:between|in|of)|different (?:from|than|to)|"
               r"\bdiffer(?:s|ed)?\b|how (?:does|do|is|are|did) .{1,60}?\bdiffer|distinguish|contrast|similarit(?:y|ies)|better than|worse than|"
               r"or\b[^?]{1,40}\bwhich|which (?:is|one is|of (?:them|the two|these) is) (?:better|cheaper|safer|bigger|riskier|costlier)|which is better|"
               r"pros and cons of .{1,60}?\b(?:and|vs|or)\b|farak|fark|antar|\bya\b[^?]{1,40}\b(?:kaun|konsa|kaunsa|kya behtar)")
_COMPARE = re.compile(r"\b(?:" + COMPARE_CUE + r")", re.I)


# One thing against its own past ("TCS's valuation compared to its history", "Nifty P/E vs its 10-year average") is a valuation or history question,
# answered by its own shape, not a comparison of two things.
_SELF = re.compile(r"\b(?:compared (?:to|with)|vs\.?|versus|against) (?:its|their|his|her|the stock's|the company's) (?:own )?(?:\d+-year )?"
                   r"(?:history|historical|past|average|median|range|record|long-term|usual|levels?)\b", re.I)


def is_comparison(question: str) -> bool:
    """Task #601: the question compares two or more things (companies, funds, sectors, products, ideas, taxes ...)."""
    q = question or ""
    return bool(_COMPARE.search(q)) and not _SELF.search(q)
_RESULTS = re.compile(r"\b(results?|quarter|q[1-4]\b|q[1-4]fy|earnings|profit (?:this|last) quarter|nat(?:i)?ja)\b", re.I)
_MOVE = re.compile(r"\b(why (?:did|is|are|was|were|has|have) .{0,50}\b(?:fall|fell|falling|drop|dropped|down|crash|crashed|rise|rose|rising|up|jump|jumped|"
                   r"rally|rallied|surge|surged|gain|gained)|kyun (?:gira|badha|upar|neeche))\b", re.I)
_RISK = re.compile(r"\b(red ?flags?|risks?|concerns?|issues?|problems?|worr(?:y|ies)|warning signs?|weak(?:ness|nesses)?|challenges?|headwinds?)\b", re.I)
_HEALTH = re.compile(r"\b(health|healthy|how (?:is|are) .{0,40}(?:doing|performing|placed)|fundamentals?|analy[sz]e|analysis|overview|review|assess|good company|"
                     r"strong|in good shape|outlook|prospects?)\b", re.I)
_VALUE = re.compile(r"\b(valuation|valued|expensive|cheap|over-?valued|under-?valued|p/?e|price to earnings|p/?b|ev/?ebitda|fair value|intrinsic)\b", re.I)
_MINE = re.compile(r"\b(my (?:holdings?|portfolio|shares|stocks|funds|watchlists?|investments?)|mere (?:shares|stocks|funds))\b", re.I)


def kind_of(question: str, kinds: Sequence[str] = (), bank: bool = False) -> Optional[str]:
    """The blueprint for this question, or None when the question needs no particular shape (anything outside markets)."""
    q = (question or "").strip()
    if not q:
        return None
    if _GREETING.match(q):
        return "greeting"
    if _HOWTO.search(q) and not {"company", "financials", "funds"} & set(kinds):
        return "howto"                                   # "how do I add a stock to my watchlist?" is a how-to, not about their lists
    if _MINE.search(q):
        return "mine"
    if _MOVE.search(q):
        return "move"
    if is_comparison(q):                                 # task #601: every comparison, with a table; figures when companies or funds are compared
        return "compare" if ("company" in kinds or "funds" in kinds) else "compare_concept"
    if "company" in kinds or "financials" in kinds:
        if _RISK.search(q):
            return "bank_risk" if bank else "risks"
        if _LOOKUP.search(q) and not _HEALTH.search(q):
            return "lookup"
        if _VALUE.search(q):
            return "valuation"
        if _RESULTS.search(q):
            return "bank_results" if bank else "results"
        return "bank" if bank else "company"
    if "funds" in kinds:
        return "lookup" if _LOOKUP.search(q) and not _HEALTH.search(q) else "fund"
    if any(k == "sectors" or k.startswith("sector:") for k in kinds):
        return "sector"
    if "economy" in kinds:
        return "lookup" if _LOOKUP.search(q) else "economy"
    if "news" in kinds:
        return "news"
    if "concept" in kinds or "valuation" in kinds or "regulation" in kinds or _DEFINE.search(q):
        return "howto" if _HOWTO.search(q) else "concept"
    if _HOWTO.search(q):
        return "howto"
    return None


# ------------------------------------------------------------------------------------------------ the shapes
# Each: the lead line, then the sections in order (title: what goes in it). "Stance" only where the question asks for a reading (service.stance_note).
_SECTIONED = "Write it as: one lead line, then the numbered sections below in this order (leave out a section only when nothing was read for it; never add other sections than these and the closing parts below):"
# The owner, 7 Dec 2026 (ask/depth.py): at the Detailed level the sections below come first and the answer adds the ones a complete answer needs.
_SECTIONED_DEEP = ("Write it as: one lead line, then \"Key takeaways\" (3 to 5 points), then the numbered sections below in this order, then any "
                   "other section a complete answer to this question needs (for example what management said against what it delivered, risks, "
                   "what to watch next); leave out a section only when nothing was read for it:")
_POINTS = {"brief": "One or two points", "standard": "Two to five points", "deep": "Three to six points"}
SHAPES: Dict[str, Dict[str, object]] = {
    "company": {"lead": "how the company is doing now, in one line, with its most telling figure",
                "sections": [("Growth", "revenue and profit growth, year on year, latest year and latest quarter"),
                             ("Profitability", "margins and return on capital (ROE or ROCE), with the year before"),
                             ("Balance sheet and cash", "debt against equity, cash flow from operations, any pledge"),
                             ("Valuation", "P/E or P/B against its own five-year range or its peers")]},
    "bank": {"lead": "how the bank is doing now, in one line, with its most telling figure",
             "sections": [("Business growth", "advances and deposit growth, CASA ratio"),
                          ("Asset quality", "GNPA, NNPA, provision coverage, credit cost, each with the quarter before"),
                          ("Margins and costs", "net interest margin, cost-to-income, ROA"),
                          ("Capital", "capital adequacy (CRAR or CET1)")]},
    "results": {"lead": "the quarter in one line: revenue and profit growth year on year",
                "sections": [("Revenue and profit", "this quarter against the same quarter last year and the quarter before"),
                             ("Margins", "operating margin and its change"),
                             ("What management said", "guidance, orders, demand, from the call or the presentation"),
                             ("One-offs", "exceptional items or anything that makes the quarter not comparable")]},
    "bank_results": {"lead": "the quarter in one line: net interest income and profit growth year on year",
                     "sections": [("Income and profit", "net interest income, other income, net profit, year on year"),
                                  ("Asset quality", "GNPA, NNPA, slippages, credit cost against the quarter before"),
                                  ("Margins and growth", "NIM, advances and deposit growth"),
                                  ("What management said", "guidance from the call or the presentation")]},
    "risks": {"lead": "the main thing to watch, in one line",
              "sections": [("What the results and call show", "what fell, slowed or was flagged, with figures"),
                           ("Debt and cash flow", "borrowings, interest cover, operating cash flow against profit"),
                           ("Ownership", "promoter holding and pledge changes, large holders selling"),
                           ("What FinLit Prism flags", "the weakest of its parts and the company card's watch-outs")]},
    "bank_risk": {"lead": "the main thing to watch, in one line",
                  "sections": [("Asset quality", "GNPA, NNPA, slippages, unsecured or stressed books"),
                               ("Margins and funding", "NIM pressure, deposit growth against loan growth, cost of funds"),
                               ("Capital", "capital adequacy and any capital raising"),
                               ("What FinLit Prism flags", "the weakest of its parts and the company card's watch-outs")]},
    "valuation": {"lead": "where the valuation stands, in one line, with the main multiple",
                  "sections": [("Current multiples", "P/E, P/B or EV/EBITDA now"),
                               ("Against its own history", "the same multiples against the five-year median or range"),
                               ("Against peers", "the same multiple for two or three NSE peers"),
                               ("What the price assumes", "the growth that today's price builds in, from FinLit's reading")]},
    # Task #601: a comparison is one table first (a row per measure or aspect, a column per thing compared), then at most two short sections.
    "compare": {"lead": "the main difference between them, in one line",
                "table": "one row per measure, for companies: revenue growth (year on year), net profit growth, operating margin, ROE or ROCE, debt to "
                         "equity, P/E; for funds: 1, 3 and 5-year return, expense ratio, worst fall, fund size; every figure with its period, "
                         "for example \"| ROE (FY26) | 18.2% | 12.4% |\"; one line under the table: \"Sources: ...\"",
                "sections": [("What stands out", "the one or two differences that matter most, described, never advised"),
                             ("What to keep in mind", "what makes them hard to compare (size, business mix, a one-off), if anything")]},
    "compare_concept": {"lead": "how they differ, in one line",
                        "table": "4 to 8 rows, one per aspect that matters for this question, for example what it is, how it earns or works, who uses "
                                 "or buys it, what drives it, risks, costs or tax, liquidity, Indian examples",
                        "sections": [("Simple example", "one everyday Indian example that shows the difference"),
                                     ("What it means for an investor", "how the difference shows up in returns, risk or cost, described, never advised")]},
    "fund": {"lead": "what the fund is and how it has done, in one line",
             "sections": [("Returns", "1, 3 and 5-year returns against its category and benchmark"),
                          ("Risk", "volatility or worst fall, against the category"),
                          ("Costs", "expense ratio, exit load"),
                          ("Portfolio", "top holdings or sectors, fund size")]},
    "sector": {"lead": "where the sector stands, in one line",
               "sections": [("Where it stands", "FinLit's Sector Pulse state and Sector Rotation box, with dates"),
                            ("Leaders and laggards", "the companies doing best and worst in it, with one figure each"),
                            ("What is driving it", "the news or policy behind it, with the date")]},
    "economy": {"lead": "the latest reading, in one line, with its date",
                "sections": [("Latest figures", "the reading and the one before it"),
                             ("The trend", "the last few readings or the year"),
                             ("What RBI or the government said", "the policy view, with the date"),
                             ("What it means for markets", "described, never advised")]},
    "move": {"lead": "what moved and by how much, in one line, with the date",
             "sections": [("The move", "the price change and the day, from FinLit's prices"),
                          ("The trigger", "the filing or news behind it, with its date and source"),
                          ("The context", "how the sector and the Nifty did that day")]},
    "news": {"lead": "the news in one line, with its date",
             "sections": [("What happened", "the facts, with dates and sources"),
                          ("Why it matters", "the figures it touches, described")]},
    # The owner, 7 Dec 2026: a concept asked for more than a line (ask/depth.py, Standard or Detailed) is explained in full.
    "concept_full": {"lead": "what it is, in one plain line",
                     "sections": [("What it is", "the idea in everyday words, and why it exists"),
                                  ("How it is worked out", "the formula in plain text, then one worked Indian example with figures"),
                                  ("How to read it", "what a high or a low value says, typical ranges, and its limits"),
                                  ("Related ideas", "the two or three terms it is often confused with or used alongside")]},
    "mine": {"lead": "the overall picture of their holdings, in one line",
             "sections": [("Overall", "value, change, the number of holdings"),
                          ("Biggest moves", "the holdings that moved most, with figures"),
                          ("What is new", "results, filings or rating changes since they last looked")]},
}
_SHORT = {
    "lookup": "Answer in one sentence: the figure, its date or period, its source in square brackets, and a few words on what it means. No sections, no lead line.",
    "concept": "Answer in two or three short sentences: what it is, how it is worked out, and how to read it (one Indian example if it helps). No sections, no figures about a specific company.",
    "howto": "Answer in two to four short numbered steps naming the FinLit page and the buttons as the site shows them. No sections.",
    "greeting": "Answer in one short friendly sentence and offer two questions you can answer.",
}


def blueprint(kind: Optional[str], level: str = "standard") -> str:
    """The shape, as plain lines for the note with the question; empty for None. `level` (ask/depth.py) sets how many points each section takes
    and, at Detailed, adds key takeaways and the sections a complete answer needs."""
    if not kind:
        return ""
    if kind == "concept" and level in ("standard", "deep"):
        kind = "concept_full"
    elif kind in _SHORT:
        return "Answer shape: " + _SHORT[kind]
    s = SHAPES[kind]
    lines = [f"Answer shape: {_SECTIONED_DEEP if level == 'deep' else _SECTIONED}",
             f"- Lead line (at most 30 words): {s['lead']}, with the period and the basis (quarter or year; consolidated or standalone) when it holds a figure."]
    if s.get("table"):                                       # task #601: the comparison table, right after the lead line
        lines.append(f"- Then {TABLE_RULE} Rows: {s['table']}.")
    for i, (title, what) in enumerate(s["sections"], 1):    # type: ignore[arg-type]
        lines.append(f"- {i}. {title}: {what}. {_POINTS.get(level, _POINTS['standard'])}, each one fact with its figure, what it compares with, "
                     "the reason where it matters, and [source, date], then what the figure means in a few plain words.")
    if s.get("extra"):
        lines.append(f"- {s['extra']}")
    lines.append(close(len(s["sections"]), level, compare=bool(s.get("table"))))     # type: ignore[arg-type]
    lines.append("- Use these section titles as written. A point you could not read a figure for is left out, never filled with a guess. "
                 + _OWN_PARTS)
    return "\n".join(lines)


# W2 (docs/finlit-ai/ANSWER-PIPELINE.md S3, the ten habits, 25 Dec 2026): the close every sectioned answer shares, in the house parts the
# graders read ("What it means", "Context", "What to watch"), numbered on from the last section, then one next question. A
# comparison keeps its table and at most two sections (task #601), so it gets the other side and the next question only.
_MEANING = ("\"What it means\" (what these figures say together, and the method behind them in two to four sentences from FinLit Learn or the "
            "Glossary, named: how this kind of business earns, how to read the measure)")
_CONTEXT = ("\"Context\" (the trend, peers or industry, and the other side: after good news the weaker figure or risk read, after bad news the "
            "strength)")
_WATCH = "\"What to watch\" (one or two measures and the dated event that will show them, never a price level)"
_REASON_LINE = "a part with nothing read for it is one line starting \"No ...\" or \"FinLit holds no ...\" saying why"
_NO_NEXT = "No next-question line after the parts: the panel offers the next questions."


def close(sections: int, level: str = "standard", compare: bool = False) -> str:
    """The closing house parts, numbered on from the shape's last section. B7's review (24 Dec 2026): below Detailed the shape's sections are all
    there is, so the headings are given with their numbers ("5. What it means" after four sections); at Detailed, key takeaways and any other
    section a complete answer needs change the count, so the rule is said in words, as it is for a comparison (task #601). The question's own parts (_OWN_PARTS) can change the count
    too, which "numbered on from the last section" covers."""
    names = ("What it means", "Context") if compare else ("What it means", "Context", "What to watch")
    if level == "deep" or compare:          # a comparison keeps "N.": its shape never says "3. " (task #601, tests/test_ask_601.py)
        heads = "numbered on from the last section (\"N. " + "\", \"N. ".join(names) + "\")"
    else:
        heads = ("numbered on from the last section: " + ", ".join(f"\"{sections + i}. {n}\"" for i, n in enumerate(names, 1))
                 + " (or on from the last section the answer has)")
    if compare:
        return ("- In \"What stands out\", give each side its strength and its weaker figure, never one side only. Then two parts, " + heads
                + ": What it means, one point on what the table says together, and Context, one point on the trend or the industry with its "
                "source in square brackets; " + _REASON_LINE + ". " + _NO_NEXT)
    return (f"- Then the closing parts, {heads}, each a heading written exactly so: {_MEANING}, {_CONTEXT} and {_WATCH}. At most two points "
            f"for What it means and What to watch, three for Context; {_REASON_LINE}. {_NO_NEXT}")


# W2 habit 3: the question's own shape as headings
_OWN_PARTS = ("When the question names its own parts (\"what went well and what did not\", \"the growth and the risks\", \"why did it fall and "
              "what next\"), those parts are the section titles instead, in the question's order, and what the sections above hold goes "
              "under them; the closing parts stay.")


# Task #601: how a comparison table is written (the panel draws "| ... |" lines as a table: components/AnswerText.tsx). One place, used by the
# question bank's note for every comparison and by the comparison shapes.
TABLE_RULE = ("one comparison table: a header line \"| Aspect | <first> | <second> |\" (one column for each thing compared, 2 to 4, named as the "
              "member would know them), then \"|---|---|---|\", then one line per row \"| <aspect> | <cell> | <cell> |\"; every cell at most 12 words, "
              "a figure with its period; the same measures, period and currency for every column; nothing else in the table.")


def kinds_list() -> List[str]:
    return sorted([*SHAPES, *_SHORT])
