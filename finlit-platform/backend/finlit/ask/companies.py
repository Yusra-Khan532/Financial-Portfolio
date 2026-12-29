"""Which listed companies a question names ("prism score of jsw steels?", "How is TCS doing?"), so their company cards are read before the model starts:
whatever the wording, the answer starts from what the company page shows, in one round.

Conservative on purpose (a wrong company would be worse than none; the model can still search):
  - a company's name, without Ltd / Limited / the trailing words of its legal name, appears in the question as whole words (a plural is fine: "steels");
  - or its NSE symbol is written in capitals ("TCS", "M&M") or contains a digit;
  - longer names win over shorter ones inside them ("Tata Motors" over "Tata"), and at most `limit` companies are taken.
The company list is the website's own search index (the same names and symbols as the search box), kept in memory for an hour."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Dict, List, Optional, Tuple, Sequence

from ..mcp.gateway import Gateway, ToolError
from . import answerdoc, fundnames

TTL = 3600.0
_cache: Dict[str, object] = {"at": 0.0, "names": [], "symbols": set(), "codes": {}}
_TAIL = re.compile(r"\b(limited|ltd|the|corporation|corp|company|inc|plc)\b\.?", re.I)    # never "india": "Coal India" must not become "coal"
_WORD = re.compile(r"[a-z0-9&]+")


# Words that also describe whole groups of companies ("indian banks", "life insurance companies"): a LOOSE match (a plural, or a short name) must
# have at least one word outside this list, so "indian banks" never becomes the company Indian Bank. An exact full name still matches ("coal india").
COMMON = set("""indian india national state bank banks life insurance general power steel oil gas energy finance financial capital auto metal metals cement
pharma chemical chemicals textile textiles sugar paper tea coal gold silver sun star new global united central union city first max money housing home
infra infrastructure industries industrial engineering electric electricals construction realty estate investment investments services tech technologies
software systems solutions products foods agro paints tyres motors ports airlines hotels hospital hospitals healthcare health bharat hindustan of & co""".split())
# Task #573 (the 7 Dec live test, prompt S2): "HDFC Bank's net interest margin bridge" also read Bridge Securities (530249), because "bridge" is the
# first word only one listed company starts with (the task #255 rule). These are ordinary words people write in questions; as a company's one-word
# short name they count only when written with a capital letter inside a sentence ("How did Persistent do?"), never "persistent margin pressure" or
# "margin bridge". A company's full name ("bridge securities") and its NSE symbol in capitals still match as before.
ORDINARY = set("""accent accuracy action advanced advent affordable alkali alliance ambassador ambitious amiable anthem armour arrowhead artefact artificial
aspire austere available avatar avenue beacon benchmark bridge brilliant broach butterfly caliber campus candour canopy career carnation celebrity channel
charms choice chrome citadel citizen coffee command commercial committed competent complete comrade consecutive container control corona corporate cranes
crayons crimson cryogenic cubical current decipher decorous destiny devoted diamond diffusion dollar dredging eighty elevate elixir embassy empire empower
encash encode encompass endurance engineers enterprise entertainment equilateral esprit esquire esteem euphoria excellent explicit falcon family fascinate
fertilizers fervent fortune foundry fourth fruition garden garment gateway gemstone generic genomic glance goblin goodluck gourmet grandma graphite gravity
happiest harmony hemisphere heritage hercules hexagon highness highway humming hybrid identical incredible infinity inflame influx informed inland
innovators insecticides insolation inspire integrity intense interactive interiors invigorated ironwood jungle keynote keystone knowledge lactose latent
leading leapfrog liberty lovable luxury maestros magnanimous magnum maiden makers marathon marble marine market marvel mercantile metropolis millennium
mobilise moving multipurpose mystic nectar network nouveau nucleus nurture oceanic omnipotent onward orchid panacea panache panorama panther patron
peninsula pentagon peoples permanent persistent pervasive phantom photon platinum positron prestige prince priority prospect prudent prudential pulsar
punctual purity pyramid quantum quasar radiant recode refractory regent renaissance resonance resourceful response responsive restaurant retina robust
rubicon safari safety saffron sapphire scooters seasons service shining signature signet singer smarten snowman solitaire sovereign sparkle spectra square
stallion stellar storage strides string studio sturdy summit switching sylvan synergy systematic thinking thrive tomorrow tourism transformers transport
travel travels trinity triumph unified unique unison valley vantage vertex vibrant victory virtuoso waterways wealth wheels womens wonder workmates
worldwide""".split())
# Task #628 (the team's chatbot review of 8 Dec 2026, issue 6): "Explain options Greeks …" linked "DELTACORP company report", because Delta Corp's
# whole name, legal ending dropped, is the one word "delta". A company whose WHOLE name is one ordinary word now follows the same rule as a short
# name: it counts only when written as a name inside a sentence. These are such one-word names in the live company list (8 Dec 2026).
ORDINARY |= set("""coastal cupid ethos flora frontline janus kaiser maharashtra midwest odyssey phosphate premier skipper symphony trident urban
vision""".split())
# The words of finance itself (option Greeks, a fund's alpha and beta) are written with capitals in a question ("Delta, Gamma, Theta"), so as a
# company's one-word name they count only with the company's ending beside them ("Delta Corp") or as the NSE symbol in capitals (DELTACORP).
CONCEPT_WORDS = set("delta gamma theta vega rho alpha beta sigma omega kappa lambda".split())
# 27 Dec 2026: "all-time high" read All Time Plastics, "Samsung Electronics" Electronics Mart, "JP Morgan" Morgan Ventures and "under pressure" Pressure
# Sensitive Systems. These are the short names (a company's first word or two, as index_from makes them) that are an everyday phrase, a place or
# another company's name, so nobody means the company by them, capitals or not. The company is read when its full name or its symbol is written.
# Listed from the live company list (5,745 names) against the words FinLit's own pages use in lower case.
PHRASES = frozenset(p.strip() for p in """electronics, pressure, morgan, amalgamated, shoppers, amines, caprolactam, all time, one point, one global, five star, high energy,
new markets, new light, state trading, steel exchange, national standard, national securities, standard capital, standard engineering, premium capital, capital small,
capital trade, integrated capital, prime capital, premier capital, worth investment, investment trust, lead financial, hybrid financial, asset reconstruction,
housing development, tourism finance, corporate merchant, money masters, wealth first, share india, team india, india green, india lease, india motor, india tourism,
indian card, indian link, indian renewable, ind renewable, ind bank, south india, south indian, western india, western overseas, north eastern, mid india, mid east, east west,
east coast, west coast, euro india, silicon valley, global defence, global pet, global ocean, international travel, international data, international combustion,
storage technologies, future supply, future market, future lifestyle, travel food, total transport, transport of, container of, dredging of, automobile of,
automobile products, popular vehicles, transformers &, fertilizers &, travels &, interiors &, amines &, ultramarine &, source industries, source natural, link pharma,
union quality, quality power, true green, times green, real eco, eco friendly, organic recycling, agri tech, crop life, city crops, oil country, deep health, looks health,
healthy life, family care, kids medical, safety controls, horizon industrial, generic engineering, fourth generation, universal office, unified data, network people,
moving media, media matrix, focus business, city online, channel nine, cell point, career point, inter state, prime property, modern shares, blue water, blue cloud,
energy mission, premier energy, silver touch, real touch, raw edge, square four, gold rock""".split(","))
_ENDING = r"\s+(?:corp|corporation|ltd|limited|inc)\b\.?"


def written_with_ending(question: str, word: str) -> bool:
    """Task #628: `word` followed by a company's ending ("Delta Corp", "delta corp ltd")."""
    return bool(re.search(r"\b" + re.escape(word) + _ENDING, question or "", re.I))


def written_as_name(question: str, word: str) -> bool:
    """Task #573: `word` is written with a capital letter and not at the start of the question or of a sentence ("How did Persistent do?")."""
    for m in re.finditer(r"\b" + re.escape(word) + r"\b", question or "", re.I):
        tok = m.group(0)
        before = (question[:m.start()]).rstrip()
        if tok[:1].isupper() and before and before[-1] not in ".!?:;\n\"'(":
            return True
    return False


_SAME = {"pharmaceutical": "pharma", "pharmaceuticals": "pharma", "and": "&"}     # words people shorten ("Sun Pharma", "Adani Ports & SEZ")


# Task #255: the short names people use for the best-known companies ("what does Reliance's presentation say", "tvs ki ppt"). Each is the company the
# market means by that word; used only when its symbol is in the company list, after the full names (a longer name, e.g. "reliance power", wins).
ALIASES = {"reliance": "RELIANCE", "ril": "RELIANCE", "tvs": "TVSMOTOR", "tvs motors": "TVSMOTOR", "hul": "HINDUNILVR", "l&t": "LT", "larsen": "LT",
           "sbi": "SBIN", "airtel": "BHARTIARTL", "m&m": "M&M", "mahindra": "M&M", "infy": "INFY", "kotak": "KOTAKBANK", "maruti": "MARUTI",
           "nestle": "NESTLEIND", "bajaj finance": "BAJFINANCE", "bajaj auto": "BAJAJ-AUTO", "hdfc bank": "HDFCBANK", "hcl tech": "HCLTECH", "hcltech": "HCLTECH", "icici bank": "ICICIBANK",
           "axis bank": "AXISBANK", "itc": "ITC", "tcs": "TCS", "wipro": "WIPRO", "ongc": "ONGC", "ntpc": "NTPC", "bel": "BEL", "hal": "HAL",
           "bhel": "BHEL", "irctc": "IRCTC", "zomato": "ETERNAL", "eternal": "ETERNAL", "paytm": "PAYTM", "nykaa": "NYKAA", "titan": "TITAN",
           "asian paints": "ASIANPAINT", "ultratech": "ULTRACEMCO", "jsw steel": "JSWSTEEL", "tata steel": "TATASTEEL", "tata motors": ("TMPV", "TMCV"),
           "sun pharma": "SUNPHARMA", "dr reddy": "DRREDDY", "dr reddys": "DRREDDY", "adani ports": "ADANIPORTS", "adani green": "ADANIGREEN",
           # task #279 (20 Nov 2026, "why is icici low on last quarter" asked on HCLTECH's page): the one word the market uses for the bank of a
           # group of listed companies; a longer name in the question ("icici prudential", "hdfc life") still wins
           "icici prudential life": "ICICIPRULI", "icici pru life": "ICICIPRULI", "icici prudential amc": "ICICIAMC", "hdfc amc": "HDFCAMC", "icici": "ICICIBANK", "hdfc": "HDFCBANK", "pnb": "PNB", "lic": "LICI", "dixon": "DIXON", "idfc first": "IDFCFIRSTB",
           # B8 (task #799, the Iris head-to-head Q7 "Compare Jaguar Land Rover's guidance with its actual results ..." was answered with no
           # company read): Jaguar Land Rover is not listed itself; since the Tata Motors demerger it is a subsidiary of Tata Motors Passenger
           # Vehicles (NSE: TMPV), whose results and calls report it
           "jaguar land rover": "TMPV", "land rover": "TMPV", "jlr": "TMPV"}

# A name a listed company no longer carries, which people still use: the answer says once that it is the same company (the coordinator, 28 Dec 2026)
FORMER = {"zomato": ("ETERNAL", "Zomato")}


def former(question: str) -> Dict[str, str]:
    """{symbol: the old name the question uses}, for a company that has changed its name. Pure: tested."""
    q = f" {norm(question)} "
    return {sym: old for name, (sym, old) in FORMER.items() if re.search(rf" {re.escape(name)}(?:'?s)? ", q)}


# Task #867 (the owner's signed-in check of 21 Dec 2026): "What changed for Tata Motors this quarter?" was answered for Tata Motors Commercial
# Vehicles alone, without saying so, because "tata motors" pointed at TMCV only. A name that the market now uses for two listed companies after a
# demerger reads both (ALIASES gives both symbols), and the note asks the answer to say which company each figure is for, or to cover both.
DEMERGED = {"tata motors": "Since the Tata Motors demerger, \"Tata Motors\" is two listed companies: Tata Motors Passenger Vehicles (TMPV, which "
                           "owns Jaguar Land Rover) and Tata Motors Commercial Vehicles (TMCV, trucks and buses). The question does not say which. "
                           "Cover both, each in its own part, or say which one the answer is for; name the company beside every figure."}


def alias_symbols(value) -> tuple:
    """An ALIASES value as a tuple of symbols (one, or each company of a demerged name)."""
    return value if isinstance(value, tuple) else (value,)


def demerger_note(question: str) -> str:
    """The note for a name that means two listed companies since a demerger, when the question uses it and names neither company. Pure: tested."""
    q = f" {norm(question)} "
    out = []
    for name, text in DEMERGED.items():
        if f" {name} " in q and not any(w in q for w in (" passenger ", " commercial ", " tmpv ", " tmcv ", " jlr ", " jaguar ", " truck")):
            out.append(text)
    return "\n".join(out)


def norm(text: str) -> str:
    """Lower case words with punctuation dropped: 'Larsen & Toubro Ltd.' -> 'larsen & toubro ltd'; 'Sun Pharmaceutical' -> 'sun pharma'."""
    return " ".join(_SAME.get(w, w) for w in _WORD.findall((text or "").lower()))


def name_key(name: str) -> str:
    """The name as people write it: legal endings dropped ('JSW Steel Ltd' -> 'jsw steel', 'Reliance Industries Limited' -> 'reliance industries')."""
    key = norm(_TAIL.sub(" ", name or ""))
    one_word = " " not in key
    return key if (len(key) >= 5 if one_word else len(key) >= 4) else ""      # a one-word name needs 5 letters ("wipro", "titan")


def distinctive(key: str) -> bool:
    return any(w not in COMMON for w in key.split())


# 27 Dec 2026: a rights entitlement or a partly paid share is listed beside its company ("Ola Electric Mobility Ltd-RE"): the same company, so it
# never makes the company's short name ("ola electric") one of two
_BESIDE = re.compile(r"[-\s](?:RE|PP)\d*\s*$")


def beside(sym: str, name: str) -> bool:
    return bool(re.search(r"-(?:RE|PP)\d*$", sym) or _BESIDE.search(name))


def as_title(question: str, key: str) -> bool:
    """Both words of a two-word name written with a capital ("Go Fashion results"), wherever it stands."""
    return bool(re.search(r"\b" + r"\s+".join(f"{w[0].upper()}(?i:{re.escape(w[1:])})" for w in key.split()) + r"\b", question or ""))


def index_from(rows: List[list]) -> Tuple[List[Tuple[str, str, bool]], set]:
    """(name key, symbol, loose) longest first; `loose` marks a short name (the first two words), matched only when distinctive."""
    names: List[Tuple[str, str, bool]] = []
    short: Dict[str, set] = {}
    main = {name_key(str(r[1] or "")) for r in rows if not beside(str(r[0]).upper(), str(r[1] or ""))}
    for r in rows:
        sym, name = str(r[0]).upper(), str(r[1] or "")
        key = name_key(name)
        if key:
            names.append((key, sym, False))
            w = key.split()
            if beside(sym, name) and name_key(_BESIDE.sub("", name)) in main:
                continue
            # a first word of two letters only where nothing but "india" is left out ("go fashion"), and then it has to be written as a name (find)
            if len(w) > 2 and (len(w[0]) >= 3 or len(w[0]) == 2 and w[2:] == ["india"]):              # "maruti suzuki india" is written "maruti suzuki"; "adani ports & special ..." "adani ports"
                short.setdefault(" ".join(w[:2]), set()).add(sym)
    full = {k for k, _, _ in names}
    names += [(k, next(iter(v)), True) for k, v in short.items() if len(v) == 1 and k not in full and len(k) >= 8]   # only when no other company starts the same way
    # Task #255: a distinctive first word only one listed company starts with ("sansera" for Sansera Engineering), as a loose name
    first: Dict[str, set] = {}
    for key, sym, _ in list(names):
        w = key.split()
        if len(w) >= 2:
            first.setdefault(w[0], set()).add(sym)
    taken_keys = {k for k, _, _ in names}
    names += [(w, next(iter(v)), True) for w, v in first.items() if len(v) == 1 and len(w) >= 6 and w not in COMMON and w not in taken_keys]
    # a company whose short name is a phrase is also read by its whole name without "india" at the end ("transformers and rectifiers")
    whole = {k for k, _, loose in names if not loose}
    names += [(k, sym, False) for key, sym, loose in list(names) if not loose and key.endswith(" india") and any(key.startswith(p + " ") for p in PHRASES)
              and len((k := re.sub(r"(?: of)? india$", "", key)).split()) > 2 and k not in whole]
    names.sort(key=lambda x: -len(x[0]))              # longest first, so "tata motors" is tried before "tata"
    return names, {str(r[0]).upper() for r in rows}


async def load(gw: Gateway) -> Tuple[List[Tuple[str, str, bool]], set]:
    if time.monotonic() - float(_cache["at"]) < TTL and _cache["names"]:
        return _cache["names"], _cache["symbols"]     # type: ignore[return-value]
    idx = await gw.json("/api/stocks/search-index", subject="The company list")
    names, symbols = index_from(idx.get("rows") or [])
    _cache.update(at=time.monotonic(), names=names, symbols=symbols, codes=codes_from(idx.get("rows") or []))
    answerdoc.know_names({str(r[0]): str(r[1] or "") for r in idx.get("rows") or [] if len(r) > 1})
    return names, symbols


async def ensure(pool, seconds: float = 2.0) -> bool:
    """FinLit's company-name index loaded in this process, for a grader that judges a Glossary definition (service.reads_like_advice with a
    glossary_term; B3's read of #2540: a grading process that never answered, check.run's or a regrade hours later, had no list, so the
    definition scored as advice). Read from the companies table within `seconds`; only the names are filled (load() still refreshes the rest).
    True when an index is there. Never raises."""
    if _cache.get("names"):
        return True
    try:
        async def read():
            async with pool.acquire() as conn:
                return await conn.fetch("SELECT symbol, name FROM companies")
        rows = await asyncio.wait_for(read(), timeout=seconds)
        names, symbols = index_from([[r["symbol"], r["name"]] for r in rows])
        if names:
            _cache.update(names=names, symbols=symbols)
        return bool(names)
    except Exception:
        logging.getLogger("finlit.ask.companies").warning("ask companies: the company list was not read for grading", exc_info=True)
        return False


def codes_from(rows: List[list]) -> Dict[str, Tuple[str, str]]:
    """Task #867 (point 3): every code a member may have saved (the symbol, the BSE code) -> (symbol, name), from the search index's rows
    [symbol, name, bse, ready]. A symbol wins over another company's BSE code. Pure: tested."""
    out: Dict[str, Tuple[str, str]] = {}
    for r in rows:
        if len(r) > 2 and r[2] and str(r[1] or "").strip():
            out.setdefault(str(r[2]).strip().upper(), (str(r[0]).upper(), str(r[1]).strip()))
    for r in rows:
        if r and str(r[1] if len(r) > 1 else "").strip():
            out[str(r[0]).upper()] = (str(r[0]).upper(), str(r[1]).strip())
    return out


async def names_of(gw: Gateway, codes: Sequence[str]) -> Dict[str, Tuple[str, str]]:
    """(symbol, name) for each saved code FinLit's company list knows (a symbol or a BSE code); a code it does not know is left out."""
    await load(gw)
    known: Dict[str, Tuple[str, str]] = _cache.get("codes") or {}       # type: ignore[assignment]
    return {c: known[str(c).strip().upper()] for c in codes if str(c).strip().upper() in known}


# OWN-AI (the owner's member run M9/M10, 25 Dec 2026): a company is named only when the question means it.
# - A name made only of common words ("indian bank", "central bank of india") after "a", "an", "any", "every", ... is any such bank (M9 Q5:
#   "how should I read it for an Indian bank versus an IT company?" was answered with the company Indian Bank).
# - A short or one-word name that goes on as another proper name ("Embassy Office Parks"), or has REIT, InvIT, Fund, Trust or ETF beside it, is
#   that instrument (M10 Q23: "Embassy Office Parks REIT's payouts" was answered with Embassy Developments).
_ANY = re.compile(r"\b(?:a|an|any|every|each|another|such|no|one|typical|average)\s+$", re.I)
_INSTRUMENT = re.compile(r"^(?:\W+\w+){0,3}?\W+(?:reits?|invits?|fund|funds|trust|etfs?)\b", re.I)
_NAME_GOES_ON = re.compile(r"^[ \t]+(?-i:[A-Z])[a-z]+")


def meant(question: str, key: str, short: bool, loose: bool = False) -> bool:
    """False when every place the name `key` (a name key, as name_key gives it) stands in the question is not the company: a common-word name
    after a word meaning any one of a kind; a short or one-word name with REIT, InvIT, Fund, Trust or ETF beside it; a loose short name (a
    company's own first word, "Embassy") that goes on as another proper name. A whole name stays ("Titan Company"). Pure: tested."""
    words = key.split()
    pat = re.compile(r"\b" + r"\W+".join(re.escape(w) for w in words) + r"(?:'s|s)?\b", re.I)
    spots = list(pat.finditer(question or ""))
    if not spots:
        return True                                      # matched on the normalised form only: as before
    generic = all(w in COMMON for w in words)
    for m in spots:
        before, after = question[:m.start()], question[m.end():]
        if generic and _ANY.search(before):
            continue
        if (short and _INSTRUMENT.match(after)) or (loose and _NAME_GOES_ON.match(after)):
            continue
        return True
    return False


# 27 Dec 2026: "compare HDFC Life, SBI Life and ICICI Prudential Life" was read as ICICI Bank. A group's one word is its bank only where no other
# business of the group, and no fund scheme, follows it.
# The fund schemes are read by fundnames.py, for every group (28 Dec 2026): they are taken out of the question before any company is looked for.
_GROUP_ELSE = re.compile(r"\b(?:icici|hdfc|sbi|kotak|axis)\s+(?:prudential|lombard|securities|life|ergo|amc|asset management|mutual|credila)\b", re.I)


def find(question: str, names: List[Tuple[str, str, bool]], symbols: set, limit: int = 2) -> List[str]:
    question = fundnames.without(question or "")           # "HDFC Flexi Cap", "Bajaj Finserv ELSS": a fund, never the group's company
    q = norm(question)
    words = q.split()
    singular = " ".join(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words)   # "jsw steels" -> "jsw steel"
    exact, plural = f" {q} ", f" {singular} "
    found: List[str] = []
    taken: List[str] = []
    for key, sym, loose in names:
        if len(found) >= limit:
            break
        needle = f" {key} "
        hit = (needle in exact and not loose) or ((needle in plural or needle in exact) and distinctive(key))
        one = " " not in key
        if loose and key in PHRASES:
            hit = False                                  # "all-time high", "Samsung Electronics", "South India": the phrase, not the company
        if hit and one and key in CONCEPT_WORDS and not written_with_ending(question, key):    # task #628: option Greeks are not Delta Corp
            hit = False
        elif hit and (loose or one) and key in ORDINARY and not written_as_name(question, key) and not written_with_ending(question, key):
            hit = False                                  # task #573: "margin bridge" is not Bridge Securities; task #628: a one-word whole name too
        if hit and loose and len(key.split()[0]) == 2 and not as_title(question, key):
            hit = False                                  # "go fashion shopping": the words, not Go Fashion (India)
        if hit and not meant(question, key, loose or one, loose):
            hit = False                                  # M9 Q5 "an Indian bank", M10 Q23 "Embassy Office Parks REIT": not the company
        if hit and key == "prudential" and " icici prudential " in exact and exact.count(" prudential ") == exact.count(" icici prudential "):
            hit = False                                  # ICICI Prudential is no Prudential Mouli
        if hit and not any(key in t for t in taken) and sym not in found:
            found.append(sym)
            taken.append(key)
    for alias, val in sorted(ALIASES.items(), key=lambda x: -len(x[0])):
        if len(found) >= limit:
            break
        english = " " not in alias and (f" {alias} on " in exact or f" {alias} upon " in exact)   # "reliance on imports" is the English word, not
        #                                                       the company; a two-word name ("HCL Tech on growth") is never the English word
        if english or not (f" {alias} " in exact or f" {alias} " in plural) or any(alias in t for t in taken):
            continue
        if alias in ("icici", "hdfc") and exact.count(f" {alias} ") == sum(m.group(0).lower().startswith(alias) for m in _GROUP_ELSE.finditer(q)):
            continue
        for sym in alias_symbols(val):                         # task #867: a demerged name gives each of its companies
            if len(found) < limit and sym in symbols and sym not in found:
                found.append(sym)
                if alias not in taken:
                    taken.append(alias)
    for tok in re.findall(r"[A-Za-z0-9&]+", question or ""):
        if len(found) >= limit:
            break
        up = tok.upper()
        if up in symbols and up not in found and len(up) >= 2 and (tok.isupper() or any(c.isdigit() for c in tok)):
            found.append(up)
    return found


async def named_in(gw: Gateway, question: str, limit: int = 2, skip: Optional[str] = None) -> List[str]:
    """The symbols of the companies the question names (not counting `skip`, the page's own company). An unreadable list means none: the model searches."""
    try:
        names, symbols = await load(gw)
    except ToolError:
        return []
    if group_word(question, names) or find(question, names, symbols, 1):          # a name that reads as a company: a fund's, if the fund list has it
        await fundnames.settle(gw, question)
    most = limit + (1 if skip else 0)
    found = find(question, names, symbols, most)
    if any(_exchange(question, s) or _tax(question, s) for s in found):          # an exchange or a tax took a company's place: read on for the companies
        found = [s for s in find(question, names, symbols, most + 3) if not _exchange(question, s) and not _tax(question, s)]
    if found:                                              # a state or city in an economy question is a place (#2900, switch on only)
        from . import ladder
        rule = getattr(ladder, "place_as_place", None)
        if rule:
            found = [s for s in found if not rule(question, s, [k for k, sym, *_ in names if sym == s])]
    return [s for s in found if s != skip][:limit]


# "TCS" is also the tax collected at source: on money sent abroad, a tour, a car. A word of such a payment, of income tax or of claiming it back beside
# TCS means the tax; "apply" or "charged" alone says nothing. The company stands wherever its shares, figures or doings do
_PAID_ON = (r"(?:(?:an? |my |the |any |your )?(?:foreign|overseas|international) (?:tours?|travel|trips?|holidays?|remittances?|transfers?|education|stud(?:y|ies)|spend\w*|payments?|packages?|cards?)|"
            r"(?:sending |transferring )?(?:the |my )?money (?:sent |to be sent )?(?:abroad|overseas|outside india)|(?:buying |purchas\w+ (?:of )?|sales? of |selling )?(?:an? |my |the |any )?(?:\w+ )?(?:cars?|vehicles?|suvs?)|"
            r"(?:an? |the |my )?tours?(?: packages?)?|remit\w*)\b")
_TAX = re.compile(r"\bLRS\b|\bliberali[sz]ed remittance\b|\bremittances?\b|\bcollected at source\b|\bTDS\b|\bincome[- ]tax\b(?! (?:notices?|demands?|cases?|disputes?|raids?|orders?|expenses?))|"
                  r"\b(?:send\w*|sent|transfer\w*|remit\w*)\b.{0,30}\b(?:abroad|overseas|outside india)\b|"
                  r"\bTCS rates?(?= (?:on|for|in|under|of)\b|\W*$)|\bTCS (?:thresholds?|certificates?)\b|\bTCS\b.{0,20}\brefund\w*|\brefund\w*\b.{0,20}\bTCS\b|"
                  r"\bclaim\w*\b.{0,15}\bTCS\b|\bget\b.{0,10}\bTCS\b.{0,10}\bback\b|\bTCS\b.{0,25}\bclaim\w* (?:it )?back\b|"
                  r"\bTCS (?:(?:is|be|gets?|will|to) ){0,2}(?:charged |collected |levied |deducted |paid |payable |due |appl(?:y|ies|icable) )?(?:on|for|to|when|if) " + _PAID_ON +
                  r"|\b(?:I|we|buyers?|travellers?)\b.{0,25}\bpay\w*\b.{0,15}\bTCS\b(?! for)|\bhow much TCS (?:will|would|do|should|must|can|is|applies|on|to)\b", re.I)
_TCS_ITSELF = re.compile(r"\bTCS(?:'s|\u2019s)|\btata consultancy\b|\bTCS (?:ltd|limited|shares?|stock|results?|profits?|sales|revenue|earnings|dividends?|margins?|q[1-4]|quarter\w*|market cap\w*|valuation|"
                         r"p/?e|employees|management|ipo|buybacks?|spend\w*|costs?|fees)\b|\b(?:shares?|stock|results?|profits?|revenue|earnings|margins?|management) (?:of|at|in) TCS\b|"
                         r"\b(?:do|does|did|has|had|have|will|would|can|could|should) TCS (?:pay|paid|earn\w*|collect|spend|spent|send|sent|transfer|remit|make|made|have|report\w*|claim\w*|get|got|buy|sell|hire|bill|charge)\b", re.I)


def _tax(question: str, symbol: str) -> bool:
    """Whether "TCS" in a question is the tax collected at source, not Tata Consultancy Services (PFT-24, 28 Dec 2026). Pure: tested."""
    q = question or ""
    return symbol == "TCS" and bool(_TAX.search(q)) and not _TCS_ITSELF.search(q)


def _exchange(question: str, symbol: str) -> bool:
    """Whether the question means a listed exchange as the exchange ("futures on MCX"), not as the company: ladder.exchange_as_exchange is the one
    rule for it (CMD-21, 28 Dec 2026). Until that rule is in ladder.py the company stands, as before."""
    from . import ladder
    rule = getattr(ladder, "exchange_as_exchange", None)
    return bool(rule and rule(question, symbol))


# Task #279: the business groups people name with one word ("adani group debt", "tata results", "icici"): several listed companies start with it, so
# no single company is picked, but the question is about that group, not the page's company. A curated list: an open rule took ordinary words
# ("best", "quality", "real", "prime", "net") for companies, and FinLit's own "prism" for Prism Johnson.
GROUPS = set("""icici hdfc tata adani bajaj birla aditya reliance mahindra godrej jindal kotak bharti vedanta piramal muthoot kirloskar torrent zydus
shriram cholamandalam lodha oswal apollo dalmia hero hinduja murugappa ambuja jsw lupin cipla wipro infosys sbi lic idfc bandhan rattanindia
indiabulls emami dabur marico usha raymond""".split())


def group_word(question: str, names: List[Tuple[str, str, bool]], skip: Optional[str] = None) -> Optional[str]:
    """Task #279: a business group's name ("icici", "tata", "adani", "bajaj") that starts the names of two or more listed companies: the question is
    about a company, just not one named precisely enough to pick. Not when that word starts the page company's own name (on Tata Steel's page,
    "tata" is that company). None when there is no such word."""
    first: Dict[str, set] = {}
    for key, sym, _ in names:
        w = key.split()
        if w and w[0] in GROUPS:
            first.setdefault(w[0], set()).add(sym)
    own = {k.split()[0] for k, sym, _ in names if sym == skip and k}
    for w in norm(fundnames.without(question)).split():
        if len(first.get(w, ())) >= 2 and w not in own:
            return w
    return None


async def other_group(gw: Gateway, question: str, skip: Optional[str] = None) -> Optional[str]:
    """group_word against the company list; None when the list cannot be read. A fund named in the question is another subject than the page's
    company too: its name is given."""
    fund = fundnames.named(question)
    if fund:
        return fund[0]
    try:
        names, _ = await load(gw)
    except ToolError:
        return None
    return group_word(question, names, skip)


_STRONG = re.compile(r"\b(this|that|the same) (company|stock|share|firm|business|page|one)\b|\bhere\b", re.I)
_WEAK = re.compile(r"\b(its|it'?s|it|this)\b", re.I)


def points_at_page(question: str, strong_only: bool = False) -> bool:
    """Task #279: the question points at the company of the page. Strong: "this company", "this stock", "here". Weak (also): "its margins", "how is
    it doing", which in a follow-up mean the company the conversation is about."""
    q = question or ""
    return bool(_STRONG.search(q)) or (not strong_only and bool(_WEAK.search(q)))
