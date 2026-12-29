"""Task #868 (FinLit AI, B3): answers use FinLit's own deep reports and KPI facts first.

Seen on 20 Dec 2026 (the owner's member run, M6): asked for the combined profit of India's banks, FinLit AI said no combined figure exists while
FinLit's own Banks report states ₹1,22,534 Cr for the 24 largest banks (Jul-Sep 2026); CASA, PSU bank NPAs, IT companies' geography and auto market
shares ended without figures. The figures were on FinLit, but the answer did not reach them before searching the web.

Two parts, no model and no outside service:

1. A card (cards.library_card): a question asking an industry's combined figure ("the combined net profit of banks last quarter", "total revenue
   of IT companies") is answered from the "Key highlights" section of that industry's FinLit Learn Full report, the bullets that hold the measure
   asked, each line with the doc, the section and its as-of date. The bullets are the report's own sentences (written from its fact file,
   docs/learn-deep/STANDARD.md), never figures summed here. Only for the industries whose Full report has that section; a question naming one
   company, or not asking a combined figure, gets no card.
2. A read before the model (ask/api.py prepare): a question about one industry that asks a combined figure, a peer table or one of the industry's
   KPIs (CASA, NPA, NIM, attrition, deal wins, geography, EBITDA per tonne, volumes, market share, ...) reads that industry's Learn doc first
   (read_finlit_page, page learn_docs: the doc's sections, the parts of its Full report that answer the question, and its KPI table from the
   companies' filings, ask/kpis.py), with a note to take sums, peer tables and KPI rows from it, cite the doc, section and date, and search the
   web only for what it does not hold.
"""
from __future__ import annotations

import html as htmllib
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

# The industries with a deep Full report (backend/finlit/learn/data/deep/), by the words people use for them. A question is about one of these
# only when exactly one matches.
INDUSTRIES: Tuple[Tuple[str, str, re.Pattern], ...] = tuple((doc_id, name, re.compile(p, re.I)) for doc_id, name, p in (
    ("A-I-financial-services--banks", "Banks",
     # WRITER PR 1 (26 Dec 2026): a bank product a saver holds ("a bank fixed deposit", "bank FD rates", "a savings account") is not the banking
     # industry: Q23 (a REIT's payouts against a bank FD) read the Banks report
     r"\b(?:banks?|banking|bankers?|lenders?|psu banks?|public sector banks?|private (?:sector )?banks?|state[- ]run banks?|state banks?)\b"
     r"(?!\s+(?:fixed\s+deposits?|fds?|f\.d\.|term\s+deposits?|recurring\s+deposits?|rds?|savings|accounts?|deposit\s+rates?|interest\s+rates?|locker))"),
    ("A-I-information-technology--it-software", "IT - Software",
     r"\b(?:it (?:services|companies|firms|sector|industry|majors|stocks|names|players)|software (?:services|companies|exporters|firms)|indian it|"
     r"tech services|it outsourc\w*)\b"),
    ("A-I-automobile-and-auto-components--automobiles", "Automobiles",
     r"\b(?:auto(?:mobile)?s?(?: (?:sector|industry|companies|makers|stocks|volumes|sales))?|automakers?|carmakers?|car makers?|"
     r"passenger vehicles?|pvs?|two[- ]wheelers?|2ws?|tractors?|commercial vehicles?|cvs?|vehicle (?:sales|volumes|makers))\b"),
    ("A-I-construction-materials--cement-cement-products", "Cement & Cement Products", r"\bcement(?:s| makers?| companies| sector| industry)?\b"),
    ("A-I-healthcare--pharmaceuticals-biotechnology", "Pharmaceuticals & Biotechnology",
     r"\b(?:pharma(?:ceuticals?)?(?: (?:companies|sector|industry|stocks|exporters|makers))?|drug ?makers?|generics? makers?|biotech)\b"),
))

# 21 Dec 2026 (the owner's signed-in check: "Why did textile profits jump?" leaned on press with FinLit's Textiles doc unread): every other
# industry with a FinLit Learn doc, by the words people use for it. Its doc is read before the model for a question about the industry that names
# no company (the doc's sections and the parts of its report that answer it); the combined-figure card stays the five deep reports'.
WIDE: Tuple[Tuple[str, str, re.Pattern], ...] = tuple((doc_id, name, re.compile(p, re.I)) for doc_id, name, p in (
    ("A-I-textiles--textiles-apparels", "Textiles & Apparels",
     r"\b(?:textiles?|apparels?|garments?|yarns?|spinning mills?|denim|readymade garments?|home textiles?)\b"),
    ("A-I-chemicals--chemicals-petrochemicals", "Chemicals & Petrochemicals",
     r"\b(?:chemicals? (?:companies|sector|industry|makers|stocks|exporters)|speciality chemicals?|specialty chemicals?|petrochemicals?)\b"),
    ("A-I-chemicals--fertilizers-agrochemicals", "Fertilizers & Agrochemicals", r"\b(?:fertili[sz]ers?|agro ?chemicals?|crop protection)\b"),
    ("A-I-metals-mining--ferrous-metals", "Ferrous Metals",
     r"\b(?:steel(?: (?:companies|sector|industry|makers|producers|mills|prices|stocks|demand|output))?|steelmakers?|ferrous metals?)\b"),
    ("A-I-metals-mining--non-ferrous-metals", "Non - Ferrous Metals", r"\b(?:alumin(?:i)?um|copper|zinc|non[- ]ferrous(?: metals?)?)\b"),
    ("A-I-realty--realty", "Realty", r"\b(?:real estate|realty|property developers?|housing developers?|home sales)\b"),
    ("A-I-power--power", "Power",
     r"\b(?:power (?:sector|companies|utilities|stocks|producers|generation|demand)|electricity (?:demand|generation|utilities)|discoms?|"
     r"thermal power|power plants?)\b"),
    ("A-I-telecommunication--telecom-services", "Telecom - Services",
     r"\b(?:telecom(?: (?:sector|companies|operators|industry|stocks|tariffs?))?|telcos?|mobile operators?|arpu)\b"),
    ("A-I-financial-services--insurance", "Insurance",
     r"\b(?:insurers?|insurance (?:companies|sector|industry|stocks)|life insurers?|general insurers?)\b"),
    ("A-I-financial-services--finance", "Finance",
     r"\b(?:nbfcs?|non[- ]bank(?:ing)? (?:lenders?|finance companies)|housing finance companies|hfcs?|microfinance(?: lenders?)?)\b"),
    ("A-I-oil-gas-consumable-fuels--petroleum-products", "Petroleum Products",
     r"\b(?:oil marketing companies|omcs?|refiners?|refining margins?|petroleum products|fuel retailers?)\b"),
    ("A-I-oil-gas-consumable-fuels--gas", "Gas", r"\b(?:city gas(?: distribution)?|cgd|gas distribution|gas utilities)\b"),
    ("A-I-consumer-durables--consumer-durables", "Consumer Durables", r"\b(?:consumer durables?|white goods|appliance makers?)\b"),
    ("A-I-healthcare--healthcare-services", "Healthcare Services",
     r"\b(?:hospitals?(?: (?:companies|sector|chains|stocks))?|hospital chains?|healthcare services|diagnostics? (?:companies|chains|labs))\b"),
    ("A-I-capital-goods--aerospace-defense", "Aerospace & Defense",
     r"\b(?:defen[cs]e (?:companies|sector|stocks|manufacturers|psus?|makers|orders)|aerospace)\b"),
    ("A-I-consumer-services--retailing", "Retailing", r"\b(?:retailers?|retail(?:ing)? (?:sector|companies|chains|stocks)|quick commerce)\b"),
    ("A-I-forest-materials--paper-forest-jute-products", "Paper, Forest & Jute Products", r"\b(?:paper (?:mills?|companies|industry|makers)|jute)\b"),
    ("A-I-capital-goods--electrical-equipment", "Electrical Equipment", r"\b(?:electrical equipment|power equipment|transformer makers?)\b"),
    ("A-I-fast-moving-consumer-goods--beverages", "Beverages", r"\b(?:beverages?|liquor|alcobev|breweries|brewers)\b"),
    ("A-I-fast-moving-consumer-goods--cigarettes-tobacco-products", "Cigarettes & Tobacco Products", r"\b(?:cigarettes?|tobacco)\b"),
    ("A-I-services--transport-services", "Transport Services",
     r"\b(?:airlines?|aviation (?:sector|industry|companies)|logistics (?:companies|sector|industry)|shipping (?:companies|lines))\b"),
))
# What a question about an industry with no company named asks of it (why, how it is doing, its figures): its doc is read first.
SECTOR_ASK = re.compile(r"\b(?:why|what drove|driv\w*|reasons?|behind|jump\w*|surg\w*|soar\w*|fell|fall\w*|drop\w*|declin\w*|ris(?:e|es|ing|en)|rose|"
                        r"slump\w*|outlook|trends?|doing|perform\w*|demand|margins?|profits?|earnings|sales|revenues?|growth|exports?|imports?|"
                        r"prices?|capacity|orders?|state of|happening|how (?:is|are|was|were|has|have|did|do|does)|"
                        # WRITER PR 1 (26 Dec 2026): "Explain the aerospace and defence sector and the companies in it" (O2) reads the same doc as
                        # "Explain India's defence and aerospace sector: the listed companies, what drives their orders" (Q7)
                        r"explain\w*|overview|tell me about|introduc\w*|(?:listed|key|main|major|leading) (?:companies|players|names)|"
                        r"companies in (?:it|this|the (?:sector|industry)))\b", re.I)


# The industry word used for the group ("banks", "bank profits", "the steel sector"), not inside one company's name ("HDFC Bank", "Tata Steel").
GROUP_NEXT = re.compile(r"\s+(?:sector|industry|industries|companies|firms|stocks|shares|players|names|makers|producers|profits?|margins?|sales|"
                        r"revenues?|earnings|lending|credit|deposits|exports?|imports?|volumes?|demand|prices?|output|capacity|orders?|mills?)\b", re.I)


def as_group(question: str, rx: re.Pattern) -> bool:
    """The industry's word is used for the group: plural, or followed by a group or measure word. Pure: tested."""
    q = " ".join((question or "").split())
    for m in rx.finditer(q):
        w = m.group(0)
        if w.lower().endswith("s") or " " in w.strip() or GROUP_NEXT.match(q, m.end()):
            return True
    return False


# A combined figure of the industry, not one company's.
SUM = re.compile(r"\b(?:combined|total|together|aggregate|overall|collective(?:ly)?|sum(?:med)?|altogether|all (?:the )?(?:listed )?\w+ (?:together|combined)|"
                 r"(?:industry|sector)(?:'s|-wide| wide| as a whole))\b", re.I)
# The measures the Key highlights bullets state, by the bullet's own label (its bold first words) and the words a question uses for them.
MEASURES: Tuple[Tuple[str, re.Pattern], ...] = tuple((label, re.compile(p, re.I)) for label, p in (
    ("profit", r"\b(?:net )?profits?\b|\bearn(?:ed|ings|s)?\b|\bpat\b|\bbottom line\b"),
    ("income", r"\brevenues?\b|(?<!net interest )\bincome\b|\bsales\b|\bturnover\b|\binterest earned\b|\btop line\b"),
    # M6-07 (B3, 23 Dec 2026): a bank's net interest income is not its income line (interest earned, total income): its own measure
    ("nii", r"\bnet interest income\b|\bnii\b"),
    ("size", r"\bmarket (?:value|cap(?:itali[sz]ation)?)\b|\bworth\b|\bhow (?:big|large)\b|\bsize\b"),
    ("loans", r"\bloans?\b|\bcredit\b|\bdeposits?\b|\badvances\b"),
    ("npa", r"\bnpas?\b|\bnon[- ]performing\b|\basset quality\b|\bbad loans\b"),
))
# What a Key highlights bullet must state to answer each measure: the measure's words in its label or its text, and a rupee figure (or, for NPAs,
# a percentage). Reports name their bullets in their own words ("Profit.", "Sales up, profit down.", "The quarter in rupees."), so the text decides.
STATES: Dict[str, re.Pattern] = {k: re.compile(p, re.I) for k, p in {
    "profit": r"\bnet profit\b|\bprofits?\b.*₹|₹.*\bprofits?\b",
    "income": r"\brevenue\b|\bsales\b|\bsold\b|\btook in\b|\binterest earned\b|\btotal income\b",
    "size": r"\bworth\b|\bmarket value\b",
    "loans": r"\bcredit\b|\bdeposits?\b|\bloans?\b",
    "npa": r"\bnpas?\b|\bnon[- ]performing\b",
    "nii": r"\bnet interest income\b|\bnii\b",
}.items()}
# A measure asked that the Key highlights do not state, said plainly beside what they do state (M6-07).
NOT_HELD = {"profit": "Combined net profit", "income": "Combined income", "size": "Combined market value", "loans": "Combined loans and deposits",
            "npa": "Combined NPAs", "nii": "Combined net interest income"}
NOT_HELD_WHY = {"nii": "; the report states the banks' interest earned and total income, which are not net interest income"}
FIGURE = re.compile(r"₹\s?[\d,]+(?:\.\d+)?\s?(?:lakh )?Cr\b")

# A peer table or a KPI row of the industry: the read before the model (part 2).
PEER = re.compile(r"\b(?:which|top|largest|biggest|smallest|leaders?|leading|rank(?:ed|ing|s)?|compare|comparison|versus|vs\.?|fastest|slowest|"
                  r"highest|lowest|best|worst|most|least|gain(?:ed|ers|ing)?|lost|losers?|among|peers?|each|every|all|list)\b", re.I)
KPI = re.compile(r"\b(?:casa|current account|savings account|deposits?|advances|loan growth|credit growth|gnpa|nnpa|npas?|non[- ]performing|"
                 r"gross npa|net npa|nim|net interest (?:margin|income)|nii|credit cost|pcr|provision coverage|car|crar|cet ?1|capital adequacy|"
                 r"slippages?|roa|attrition|headcount|deal wins?|tcv|utili[sz]ation|constant[- ]currency|cc growth|geograph\w*|north america|"
                 r"europe|bfsi|verticals?|revenue mix|segment mix|ebitda per (?:tonne|ton)|per tonne|realisations?|realizations?|capacity|"
                 r"volumes?|dispatches|market shares?|ev share|ev penetration|asp|average selling price|us (?:sales|revenue|generics)|"
                 r"anda|r&d|research and development|exports?|margins?)\b", re.I)
COMPANY_HINT = re.compile(r"\b(?:ltd|limited|inc)\b", re.I)

NOTE = ("FinLit's own report first (task #868): the question is about {name}. FinLit's Learn doc on it was read before you started (read_finlit_page, "
        "{slug}): its sections, the parts of its Full report that answer the question and its KPI table from the companies' filings. Take the "
        "industry's combined figures, its peer tables and its KPI rows from there, citing the doc, the section and the as-of date, and say which "
        "companies a sum covers. For a figure or a reason, the companies' own filings and FinLit's results data come before press reports; search "
        "the web only for what that doc and the filings do not hold, name each such source, and never write about what could not be checked in "
        "the first person.")


def industry_of(question: str) -> Optional[Tuple[str, str]]:
    """(doc_id, name) of the one deep-report industry the question names, else None (none, or two). Pure: tested."""
    q = " ".join((question or "").split())
    hits = [(d, n) for d, n, rx in INDUSTRIES if rx.search(q)]
    return hits[0] if len(hits) == 1 else None


def any_industry_of(question: str) -> Optional[Tuple[str, str]]:
    """(doc_id, name) of the one industry with a Learn doc the question names, deep report or not, else None (none, or two). Pure: tested."""
    q = " ".join((question or "").split())
    hits = {(d, n) for d, n, rx in INDUSTRIES + WIDE if rx.search(q)}
    return hits.pop() if len(hits) == 1 else None


def measures_asked(question: str) -> List[str]:
    return [label for label, rx in MEASURES if rx.search(question or "")]


def asks_sum(question: str) -> Optional[Tuple[str, str, List[str]]]:
    """(doc_id, name, measures) when the question asks an industry's combined figure of a measure the Key highlights state. Pure: tested."""
    q = " ".join((question or "").split())
    ind = industry_of(q)
    if ind is None or not SUM.search(q) or COMPANY_HINT.search(q):
        return None
    ms = measures_asked(q)
    return (ind[0], ind[1], ms) if ms else None


_MEMBERS: Dict[str, str] = {}


def members() -> Dict[str, str]:
    """symbol -> doc_id: the companies each deep report links to (its /stocks/<symbol> links), read once from the packaged reports."""
    if not _MEMBERS:
        import json
        from pathlib import Path
        names = {d: n for d, n, _ in INDUSTRIES}
        for f in sorted((Path(__file__).resolve().parents[1] / "learn" / "data" / "deep").glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if d.get("doc_id") in names:
                for sym in set(re.findall(r"/stocks/([A-Z][A-Z0-9&-]{1,19})\b", json.dumps(d))):
                    _MEMBERS.setdefault(sym, d["doc_id"])
        _MEMBERS.setdefault("", "")          # read once, even when no report is packaged
    return _MEMBERS


def wants_report(question: str, named: Sequence[str] = ()) -> Optional[Tuple[str, str]]:
    """(doc_id, name) when a question about one deep-report industry asks a combined figure, a peer table or one of its KPIs: its Learn doc is read
    before the model. A question naming companies but no industry ("TCS and HCLTech's revenue by geography") counts when it asks a KPI and every
    company it names is in the same report. 21 Dec 2026: any industry with a Learn doc (WIDE), and a "why" or "how is it doing" question about an
    industry with no company named, read its doc first too. Pure over the packaged reports: tested."""
    q = " ".join((question or "").split())
    one = any_industry_of(q)                # exactly one industry named, deep report or not
    rx_of = {d: rx for d, _, rx in INDUSTRIES + WIDE}
    wide = one if one is not None and as_group(q, rx_of[one[0]]) else None
    if not named and not COMPANY_HINT.search(q) and wide is not None and wide[0] not in {d for d, _, _ in INDUSTRIES} \
            and (SECTOR_ASK.search(q) or SUM.search(q) or PEER.search(q) or KPI.search(q)):
        return wide                        # 21 Dec 2026: an industry without a deep report, asked about with no company named
    ind = industry_of(q)
    if ind is not None and one == ind and not named and not COMPANY_HINT.search(q) and as_group(q, rx_of[ind[0]]) and SECTOR_ASK.search(q):
        return ind                         # 21 Dec 2026: "why did bank profits jump?" reads the Banks report first too
    known = {members().get(str(s).upper()) for s in named if s} - {None, ""}
    if len(known) > 1 or (ind is not None and known and ind[0] not in known):
        return None                        # companies of two industries ("TCS and HDFC Bank"): no one report answers it
    if ind is None:
        docs = {members().get(str(s).upper()) for s in named if s}
        if len(docs) == 1 and None not in docs and "" not in docs and KPI.search(q):
            d = docs.pop()
            return d, next(n for i, n, _ in INDUSTRIES if i == d)
        return None
    return ind if (SUM.search(q) or PEER.search(q) or KPI.search(q)) else None


def _plain(fragment: str) -> str:
    """Plain text: inline tags (a live value's span, bold, italics, links) leave no space of their own, other tags one; the spaces a live value
    keeps round itself ("₹ 27,75,974 Cr on 17 Dec 2026 ;") are closed up. Pure: tested."""
    t = re.sub(r"</(?:b|strong)>", " ", fragment or "", flags=re.I)          # a bullet's bold label ends with a space before its text
    t = re.sub(r"</?(?:span|b|strong|i|em|a|abbr|sup|sub)\b[^>]*>", "", t, flags=re.I)
    t = " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", t)).split())
    return re.sub(r"\s+([;,.:)%])", r"\1", re.sub(r"₹\s+(?=\d)", "₹", re.sub(r"\(\s+", "(", t)))


def bullets(body_html: str) -> List[Tuple[str, str]]:
    """The Key highlights bullets as (label, sentence): the bold first words ("Profit.") and the bullet's whole text. Pure: tested."""
    out: List[Tuple[str, str]] = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", body_html or "", re.I | re.S):
        m = re.match(r"\s*<b>(.*?)</b>", li, re.I | re.S)
        label = _plain(m.group(1)).rstrip(".:").strip().lower() if m else ""
        out.append((label, _plain(li)))
    return out


def pick(rows: Sequence[Tuple[str, str]], measures: Sequence[str], most: int = 1) -> List[str]:
    """The bullets that state the measures asked (the measure's words and a rupee figure; NPAs a percentage), in the report's order, at most
    `most` per measure and each once. Pure: tested."""
    out: List[str] = []
    for m in measures:
        rx, n = STATES.get(m), 0
        for _, text in rows:
            if rx is None or n >= most or not rx.search(text):
                continue
            if not (FIGURE.search(text) or (m == "npa" and "%" in text)):
                continue
            n += 1
            if text not in out:
                out.append(text)
    return [t for _, t in rows if t in out]


def cite(name: str, section: str, as_of: Any) -> str:
    from ..learn.search import cite_of
    return cite_of(name, section, "", as_of)


async def sums_card(conn: Any, question: str, levels: Sequence[str]) -> Optional[Dict[str, Any]]:
    """The card of an industry's combined figure (part 1), or None. Reads the doc's current Full report Key highlights section."""
    ask = asks_sum(question)
    if ask is None:
        return None
    doc_id, name, measures = ask
    row = await conn.fetchrow(
        "SELECT s.title, s.as_of, s.answer_line, s.body_html, s.access, d.slug, d.name FROM doc_section s JOIN doc d ON d.doc_id = s.doc_id "
        "WHERE s.doc_id = $1 AND s.view = 'full' AND s.section_key = 'key' AND s.is_current AND NOT coalesce(s.held, false) "
        "AND s.access = ANY($2::text[]) AND d.status = 'live' LIMIT 1", doc_id, list(levels))
    if row is None:
        return None
    rows = bullets(row["body_html"] or "")
    lines = pick(rows, measures)
    if not lines:
        return None
    missing = [m for m in measures if not pick(rows, [m])]
    c = cite(row["name"] or name, row["title"], row["as_of"])
    text = [f"{row['title']}: {row['name'] or name} (FinLit Learn, Full report)"]
    lead = _plain(row["answer_line"] or "")
    if lead:
        text.append(f"{lead} [{c}]")
    text += [f"- {x} [{c}]" for x in lines]
    text += [f"- {NOT_HELD.get(m, m)}: not held in the {row['name'] or name} report's Key highlights{NOT_HELD_WHY.get(m, '')}. [{c}]" for m in missing]
    link = {"to": f"{row['slug']}?view=full#key", "label": f"Learn: {row['name'] or name}"[:60]}
    return {"kind": "sums", "text": "\n".join(text), "pages": [link], "sources": ["read_finlit_page"], "shared": True, "access": row["access"],
            "subject": {"kind": "sector", "id": re.sub(r"[^a-z0-9-]+", "-", (row["name"] or name).lower()).strip("-")[:80]}}


def preread(question: str, slugs: Dict[str, str], named: Sequence[str] = ()) -> Optional[Tuple[Tuple[str, Dict[str, Any]], str]]:
    """((tool, args), note) of the Learn doc read before the model (part 2), or None. `slugs` maps a doc_id to its published address; `named` are
    the companies the question names (symbols)."""
    ind = wants_report(question, named)
    if ind is None or not slugs.get(ind[0]):
        return None
    slug = slugs[ind[0]]
    return ("read_finlit_page", {"page": "learn_docs", "id": slug, "query": " ".join((question or "").split())[:80]}), NOTE.format(name=ind[1], slug=slug)


def slugs_of(tree_slugs: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    """doc_id -> address of the deep-report industries, from the Learn tree (learn/tree.by_slug()). Pure: tested."""
    ids = {d for d, _, _ in INDUSTRIES + WIDE}
    return {v["doc_id"]: k for k, v in tree_slugs.items() if v.get("doc_id") in ids and not v.get("canonical")}
