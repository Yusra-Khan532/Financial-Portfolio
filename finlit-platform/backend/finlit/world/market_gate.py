"""The Global Desk's market gate (task #646, docs/WORLD.md D109-D112): only world news that moves a market FinLit can name, and reaches at least
one Indian sector or listed share, enters the desk.

The owner, 10 Dec 2026: "We only want that the news that affects the market ... global impacting news should be there, by which we can understand
that which sector can be affected, and ... which shares could be affected." Before this, every story the clusterer formed reached the feed, and
importance v1 gave any official release 25 of 100 for being official, so routine ministry notices (visits, greetings, ceremonies) sat high.

decide(story, reach) is one function with a reason for every decision, read in this order (the rules: world/gate_data.py):

  1. a routine notice (NOTICES: a visit, a ceremony, an award, an official's appointment, a greeting, a speech, a scheme or MoU without a money
     figure, culture and sport, a parliamentary question, enforcement paperwork) is dropped even when it names India, unless it also carries a
     market event (and the HARD notices are dropped even then: "Jaiswal trade deal" is cricket)
  2. kept when it matches a world driver of Part 10 (story_drivers at the card's 0.6) that has a Part 9 channel rule into Indian sectors
  3. kept when it reports a market event of Part 2's taxonomy (EVENTS: a rate decision, inflation, GDP or jobs data, a tariff or trade measure,
     sanctions on oil or a major economy, an OPEC+ decision, a commodity supply shock or price move, a market move, an Indian regulator's rule,
     a drug-regulator action, a default, a currency intervention, an Indian listing ...) whose drivers or sector words reach Indian sectors
  4. kept when it names an Indian listed company (its NSE sector and its share), or a global peer mapped to Indian sectors (PEERS) with a
     result, guidance, deal or output in the headline
  5. otherwise dropped: no market link

The decision (kept, the reason in plain words, the sectors and shares it reaches with how, the event, the notice) is stored on the story in the
desk's shared copy (stories_view.collect), worked out on read like importance, so a rule change applies at the next read with no job and no
migration (D109). Describes; never advises.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from . import gate_data as G

STRENGTH_W = {"strong": 1.0, "moderate": 0.75, "weak": 0.5}
EVENT_W = 0.75          # a sector reached through an event's sector words or a regulator
COMPANY_W = 1.0         # the sector of a company the story names
PEER_W = 0.75           # a sector a global peer is read against
SHOW_SECTORS = 6
SHOW_SHARES = 6
_WORD = re.compile(r"[^\W_]+", re.U)
_SPEAKER = re.compile(r"^[A-Z][\w.'\- ]{2,40}: ")      # the ECB's "Philip R. Lane: Interview with Le Monde"
SPEAKER_SOURCES = frozenset(("ecb-press",))
CB_SOURCES = frozenset(("fed-press", "rbi-press", "ecb-press", "boe-news", "boj-whatsnew"))   # a central bank's own release
COUNTRY_US = ("us", "u s", "united states", "america", "american", "americans", "washington", "trump", "wall street")
COUNTRY_IN = ("india", "indian", "indians", "sensex", "nifty", "rbi", "sebi", "rupee", "dalal street", "new delhi", "delhi", "mumbai",
              "union cabinet", "gift nifty", "nse", "bse", "d street")
CURRENCY_WORDS = ("rupee", "rupees", "dollar", "usd", "currency", "exchange rate", "exchange rates", "forex", "interbank", "open market")
# An Indian publisher's listing story is about an Indian listing unless it names a foreign market ("DeepSeek weighs $250 billion IPO").
FOREIGN_LISTING = ("hong kong", "nasdaq", "nyse", "wall street", "us listing", "u s listing", "london listing", "people say", "shanghai", "shenzhen",
                   "star market", "deepseek", "tokyo")


_TICKER = re.compile(r"\(?\b(?:NASDAQ|NYSE|NYSEARCA|AMEX|NSE|BSE|LSE|TSX|ASX|OTC|HKEX|TSE)\s*:\s*[A-Z0-9.\-]{1,12}\b\)?")


def words(text: str) -> str:
    return " ".join(_WORD.findall((text or "").lower()))


def padded_words(texts: Iterable[str]) -> str:
    """The headlines' words, lower case, one space apart and padded, so a phrase is found only as whole words."""
    return " " + " ".join(words(t) for t in texts) + " "


def _norm(phrases: Iterable[str]) -> Tuple[str, ...]:
    return tuple(dict.fromkeys(p for p in (words(x) if not x.startswith("@") else x for x in phrases) if p))


@lru_cache(maxsize=1)
def compiled() -> Dict[str, Any]:
    """The rule lists with every phrase in the headline's own form (lower case words), read once."""
    notices = [(code, label, _norm(ph), exempt) for code, label, ph, exempt in G.NOTICES]
    events = []
    for e in G.EVENTS:
        events.append({**e, "any": _norm(e["any"]), "ctx": _norm(e.get("ctx") or ()), "need": tuple(e.get("need") or ()),
                       "avoid": _norm(e.get("avoid") or ())})
    pairs = lambda rows: tuple((_norm(ws), v) for ws, v in rows)    # noqa: E731
    return {"notices": notices, "events": events, "launch": _norm(G.LAUNCH_WORDS), "scheme": _norm(G.SCHEME_WORDS), "mou": _norm(G.MOU_WORDS),
            "officials": _norm(G.KEEP_OFFICIALS), "cb": _norm(G.CB_WORDS), "cb_driver": pairs(G.CB_DRIVER), "market": pairs(G.MARKET_DRIVERS),
            "commodity": pairs(G.COMMODITY_DRIVERS), "sector_words": pairs(G.SECTOR_WORDS), "regulators": pairs(G.REGULATOR_SECTORS),
            "peer_events": _norm(G.PEER_EVENTS), "us_data": _norm(G.US_DATA_CUES), "c_hypo": _norm(G.COMMENTARY_HYPO),
            "driver_avoid": {k: _norm(v) for k, v in G.DRIVER_AVOID.items()}, "us": _norm(COUNTRY_US), "in": _norm(COUNTRY_IN), "geo": _norm(G.GEO_MARKET_WORDS), "peer_weak": _norm(G.PEER_WEAK_EVENTS),
            "ai_strong": _norm(G.AI_STRONG_WORDS), "ai_chip": _norm(G.AI_CHIP_WORDS), "ai_chip_pair": _norm(G.AI_CHIP_PAIR),
            "ai_dc": _norm(G.AI_DC_WORDS), "ai_dc_pair": _norm(G.AI_DC_PAIR), "ai_share": _norm(G.AI_SHARE_WORDS),
            "foreign_rupee": _norm(G.FOREIGN_RUPEE_WORDS), "corp": _norm(G.CORP_CUES), "foreign_listing": _norm(FOREIGN_LISTING),
            "major": _norm(G.MAJOR_ECONOMIES), "currency": _norm(CURRENCY_WORDS), "move": _norm(G.MOVE_WORDS),
            "peer_shares": _norm(G.PEER_SHARE_WORDS), "peer_avoid": _norm(G.PEER_AVOID), "c_strong": _norm(G.COMMENTARY_STRONG), "value_moves": _norm(G.VALUE_MOVES),
            "peer_chip_pair": _norm(G.PEER_CHIP_PAIR + G.AI_CHIP_PAIR), "cb_event": _norm(G.CB_EVENT_WORDS), "major_cb": _norm(G.MAJOR_CBS), "enso": _norm(("el nino", "el niño", "la nina", "la niña")),
            "forecasters": _norm(G.FORECASTERS), "forecast_words": _norm(G.FORECAST_WORDS),
            "peer_name_avoid": {k: _norm(v) for k, v in G.PEER_NAME_AVOID.items()}}


def has(padded: str, phrase: str) -> bool:
    return f" {phrase} " in padded


def any_of(padded: str, phrases: Iterable[str]) -> List[str]:
    return [p for p in phrases if f" {p} " in padded]


# ------------------------------------------------------------------------------------------------ the NSE taxonomy
@lru_cache(maxsize=1)
def _taxonomy() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
    """(any NSE code -> its node, sector name -> sector code), from NSE's classification that ships with the code."""
    from .channels import nodes
    ns = nodes()
    by_name = {n["name"].lower(): c for c, n in ns.items() if n["level"] == "sector"}
    return ns, by_name


def sector_of(code: Any) -> Optional[Tuple[str, str]]:
    """(sector code, sector name) of any NSE sector, industry or basic-industry code."""
    n = _taxonomy()[0].get(str(code or ""))
    return (n["sectorCode"], n["sector"]) if n else None


def node_name(code: str) -> str:
    n = _taxonomy()[0].get(code)
    return n["name"] if n else code


@lru_cache(maxsize=1)
def _symbol_sectors() -> Dict[str, str]:
    """NSE symbol -> its NSE sector code, from the classification Sector Pulse groups by (finlit_technicals/data/nse_industries.json)."""
    try:
        from ..sector_api import _nse_classes
        by_name = _taxonomy()[1]
        return {sym: by_name[sec.lower()] for sym, (_ind, sec) in _nse_classes().items() if sec and sec.lower() in by_name}
    except Exception:   # the file ships with the code; without it a share shows without its sector
        return {}


def share_sector(e: Mapping[str, Any]) -> Optional[str]:
    if e.get("industry"):
        s = sector_of(e["industry"])
        if s:
            return s[0]
    return _symbol_sectors().get(str(e.get("id", ""))[3:])


@lru_cache(maxsize=1)
def driver_names() -> Dict[str, str]:
    from .entity_data import DRIVERS
    return {d["code"]: d["name"] for d in DRIVERS}


@lru_cache(maxsize=1)
def seed_reach() -> Dict[str, Dict[str, str]]:
    """Each driver's NSE sectors and the strongest rule's strength, from Part 9's seeded rules (the tests, the proof and a database without rules)."""
    from .channels import nodes, seed_rules
    ns = nodes()
    out: Dict[str, Dict[str, str]] = {}
    for r in seed_rules():
        n = ns.get(r.get("nse_code") or "")
        if n and n["level"] == r["level"]:
            cur = out.setdefault(r["driver"], {})
            sc = n["sectorCode"]
            if STRENGTH_W.get(r["strength"], 0.5) > STRENGTH_W.get(cur.get(sc, ""), 0.0):
                cur[sc] = r["strength"]
    return out


# ------------------------------------------------------------------------------------------------ what the headline says
def _ctx_ok(tok: str, padded: str, flags: Mapping[str, Any]) -> bool:
    return flags.get(tok, False) if tok.startswith("@") else has(padded, tok)


_OTHER_MARKETS = ("stocks", "equities", "gold", "bonds", "treasuries", "yields", "dollar", "rupee", "oil", "sensex", "nifty")


def notice_of(padded: str, raw: Sequence[str], sources: Sequence[str], company: bool) -> Optional[Tuple[str, str, bool]]:
    """(code, the reason's words, hard) of the first routine-notice rule the headline meets, or None."""
    c = compiled()
    money = any(G.MONEY.search(t or "") for t in raw)
    if any_of(padded, c["officials"]):
        return None
    for code, label, phrases, exempt in c["notices"]:
        if exempt and company:
            continue
        if code == "scheme":
            hit = bool(any_of(padded, c["launch"]) and any_of(padded, c["scheme"])) and not money
        elif code == "mou":
            hit = bool(any_of(padded, c["mou"])) and not money
        elif code == "quote-page":
            hit = bool(any_of(padded, phrases)) or any(G.QUOTE_PAGE.match(t or "") for t in raw[:1])
        elif code == "crypto":
            # a crypto item, unless the headline is about another market too ("sticky inflation and a hawkish Fed hit stocks, gold and bitcoin")
            hit = bool(any_of(padded, phrases)) and not any_of(padded, _OTHER_MARKETS)
        elif code == "screener":
            hit = bool(any_of(padded, phrases)) or any(G.SCREENER.search(t or "") for t in raw[:1])
        elif code == "speech":
            hit = bool(any_of(padded, phrases)) or (bool(set(sources) & SPEAKER_SOURCES) and any(_SPEAKER.match(t or "") for t in raw[:1]))
        elif code == "opinion":
            hit = bool(any_of(padded, phrases)) or any(G.OPINION_HEAD.match(t or "") for t in raw[:1])
        elif code == "commentary":
            # a question counts only when it has no market move word ("Is the AI bubble about to burst?"; "Why is Caterpillar stock down?" is news)
            ask = any("?" in (t or "") for t in raw[:1]) and not any_of(padded, c["move"])
            hit = bool(any_of(padded, phrases)) or ask or any(G.COMMENTARY_HEAD.match(t or "") for t in raw[:1])
        else:
            hit = bool(any_of(padded, phrases))
        if hit:
            return code, label, code in G.HARD
    return None


def share_move(padded: str) -> bool:
    """A share's move in the headline: a share word with a move word within the next four words ("Nvidia shares fall", "stock gives back its
    bump"); "Arctic Wolf shares more details" and "shares of China's NEV exports" are not."""
    c = compiled()
    ws = padded.split()
    moves = set(w for w in c["move"] if " " not in w)
    multi = [w for w in c["move"] if " " in w]
    for i, w in enumerate(ws):
        if w in ("shares", "stock", "stocks"):
            nxt = ws[i + 1:i + 6]
            if any(x in moves for x in nxt) or any(f" {m} " in " " + " ".join(nxt) + " " for m in multi):
                return True
    return False


def ai_market(padded: str, raw: Sequence[str]) -> bool:
    """Part 10's AI capex driver is market news only with market substance (task #646): a spending or earnings word or a money figure, a chip
    word beside an export or supply word, a data-centre word beside a power or building word, or a share word beside a move word."""
    c = compiled()
    if any_of(padded, c["ai_strong"]) or any(G.MONEY.search(t or "") for t in raw):
        return True
    if any_of(padded, c["ai_chip"]) and any_of(padded, c["ai_chip_pair"]):
        return True
    if any_of(padded, c["ai_dc"]) and any_of(padded, c["ai_dc_pair"]):
        return True
    return bool(any_of(padded, c["ai_share"]) and any_of(padded, c["move"]))


def _driver_sets(pairs, padded: str) -> List[str]:
    out: List[str] = []
    for ws, drivers in pairs:
        if any_of(padded, ws):
            out += [d for d in drivers if d not in out]
    return out


def _sector_words(padded: str) -> List[str]:
    out: List[str] = []
    for ws, code in compiled()["sector_words"]:
        if any_of(padded, ws) and code not in out:
            out.append(code)
    return out


_NOUNS = ("stocks", "shares", "stock", "index", "indices", "sector", "counters", "names", "pack", "space")


def _sector_nouns(padded: str) -> List[str]:
    """The sectors a headline names right before a share word ("textile stock", "PSU Bank Stock Rally", "consumer durables shares tumble")."""
    out: List[str] = []
    for ws, code in compiled()["sector_words"]:
        if code not in out and any(f" {w} {n} " in padded for w in ws for n in _NOUNS):
            out.append(code)
    return out


def events_of(padded: str, raw: Sequence[str], flags: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """The market events the headline reports, each with the drivers and the NSE codes it reaches through."""
    c = compiled()
    out = []
    country = ("IN" if flags.get("@india_named") else "US" if flags.get("@us") else "IN" if flags.get("@india") else flags.get("@outlet_cty") or "")
    country = country if country in ("IN", "US") else ""
    for e in c["events"]:
        hit = any_of(padded, e["any"])
        if not hit:
            continue
        if e["ctx"] and not any(_ctx_ok(t, padded, flags) for t in e["ctx"]):
            continue
        if e["need"] and not all(_ctx_ok(t, padded, flags) for t in e["need"]):
            continue
        if e["avoid"] and any_of(padded, e["avoid"]):
            continue
        drivers: List[str] = list(e.get("drivers") or ())
        codes: List[str] = list(e.get("sectors") or ())
        code = e["code"]
        if code == "cb-rate-decision":
            if not any_of(padded, c["major_cb"]) and not flags.get("@cb_source"):
                continue                     # another central bank's decision reaches India only from its own release (MAJOR_CBS)
            drivers = _driver_sets(c["cb_driver"], padded) or list(G.CB_OTHER)
        elif code in G.DATA_DRIVERS:
            m = G.DATA_DRIVERS[code]
            cty = country
            if not cty and not flags.get("@major") and not flags.get("@other") and flags.get("@outlet_cty") == "" \
                    and any_of(padded, c["us_data"]):
                cty = "US"                   # no country named, an outlet of no known country, a US data word (US_DATA_CUES)
            if not cty and not flags.get("@major"):
                continue                     # another economy's data reaches India only when it is a large one (MAJOR_ECONOMIES)
            drivers = list(m.get(cty) or m[""])
        elif code == "market-move":
            drivers = _driver_sets(c["market"], padded) or list(G.MARKET_OTHER)
        elif e.get("commodity"):
            drivers = _driver_sets(c["commodity"], padded)
        elif e.get("regulator"):
            codes = [code_ for ws, code_ in c["regulators"] if any_of(padded, ws)]
        if e.get("sector_noun"):
            codes, drivers = _sector_nouns(padded), []
        elif e.get("sector_many"):
            words_ = _sector_words(padded)
            codes, drivers = (words_ if len(words_) >= 2 else []), []
        if e.get("product"):
            words_ = _sector_words(padded)
            if words_:
                codes, drivers = words_, []
        if code == G.AI_DRIVER and not ai_market(padded, raw):
            continue                         # AI news without market substance (ai_market), as for Part 10's AI driver
        if not (drivers or codes):
            continue
        out.append({"code": code, "name": e["name"], "official": bool(e.get("official")), "drivers": drivers, "codes": codes, "words": hit[:3]})
    return out


# ------------------------------------------------------------------------------------------------ the decision
def _ent(e: Mapping[str, Any]) -> Dict[str, Any]:
    codes = e.get("codes") or {}
    return {"id": str(e.get("id") or ""), "kind": e.get("kind"), "country": e.get("country"), "name": e.get("name") or "",
            "industry": e.get("industry") or codes.get("industry"), "india": list(e.get("india") or codes.get("india") or ())}


def _join(names: Sequence[str], n: int = 4) -> str:
    more = len(names) - n
    return "; ".join(names[:n]) + (f" and {more} more" if more > 0 else "")


def decide(titles: Sequence[str], entities: Sequence[Mapping[str, Any]] = (), tagged: Sequence[Mapping[str, Any]] = (),
           reach: Optional[Mapping[str, Mapping[str, str]]] = None, sources: Sequence[str] = (), official: bool = False,
           india_outlet: bool = False, outlet_country: str = "", names: Optional["NameIndex"] = None, outlet_domain: str = "") -> Dict[str, Any]:
    """The gate's decision for one story (or one wire item): kept or dropped, the reason, and what it reaches.

    titles      the lead headline first, then the other English headlines of the story
    entities    Part 2's names linked in it (id, kind, country, and for an Indian company its NSE industry)
    tagged      Part 10's drivers for it at the card's threshold ({code, score}), strongest first
    reach       driver -> {NSE sector code: the strongest rule's strength} from Part 9's active rules (seed_reach() without a database)
    sources     the register ids of its reports (the lead's first)
    official    an official release anchors it
    india_outlet  an Indian outlet or publisher leads it
    outlet_country  the lead outlet's or publisher's country (ISO alpha-2), when known
    names       the Indian listed companies by the first words of their names (NameIndex), to find a company Part 2's careful matcher leaves out
                ("Trident shares jump", "Aurionpro wins order"); read only beside a company event's words
    outlet_domain  the lead report's outlet's web address (host), when known: an item of a commentary outlet (COMMENTARY_OUTLETS) is read as
                commentary
    """
    reach = seed_reach() if reach is None else reach
    raw = [_TICKER.sub(" ", t) for t in titles if t]       # "(NASDAQ:TSLA)" names a share's exchange, not a market move
    padded = padded_words(raw)
    c = compiled()
    ents = [_ent(e) for e in entities]
    corp_cue = bool(any_of(padded, c["corp"]))
    # A company Part 2 links counts only beside a company event's words; the name index adds one Part 2 does not link, on the same terms.
    shares_e = [e for e in ents if e["kind"] == "company" and e["id"].startswith("co:")] if corp_cue else []
    if corp_cue and names is not None:
        have = {e["id"] for e in shares_e}
        shares_e += [_ent(e) for e in names.find(raw[:1]) if e["id"] not in have]
    peers_e = [e for e in ents if e["id"] in G.PEERS and not any_of(padded, c["peer_name_avoid"].get(e["id"], ()))]
    money = any(G.MONEY.search(t or "") for t in raw)
    sized = any(G.MOVE_FIGURE.search(t or "") for t in raw)
    named_sectors = [e for e in ents if e["kind"] == "sector"]
    india_named = bool(any_of(padded, c["in"])) or any(e["id"] in ("cty:IN", "cur:INR") or (e["country"] == "IN" and e["kind"] not in ("place",))
                                                       for e in ents)
    foreign_named = bool(any_of(padded, c["foreign_listing"])) or any(
        e["kind"] in ("country", "company") and e["country"] not in (None, "", "IN") for e in ents)
    # India named by more than the word "rupee" (Pakistan's and Sri Lanka's currencies are rupees too)
    india_strict = any(p != "rupee" for p in any_of(padded, c["in"])) or any(
        e["id"] == "cty:IN" or (e["country"] == "IN" and e["kind"] not in ("place", "currency") and e["id"] != "cur:INR") for e in ents)
    other_country = any(e["kind"] == "country" and e["id"] not in ("cty:IN", "cty:US") for e in ents)
    us = bool(any_of(padded, c["us"])) or any(e["id"] == "cty:US" for e in ents)
    flags = {"@india": india_named or india_outlet, "@india_named": india_named, "@india_ipo": india_named or (india_outlet and not foreign_named),
             "@us": us, "@num": any(G.NUMBER.search(t) for t in raw), "@major": bool(any_of(padded, c["major"])),
             "@cb": bool(any_of(padded, c["cb"])) or any(e["kind"] == "central_bank" for e in ents) or bool(set(sources) & CB_SOURCES),
             "@cb_source": bool(set(sources) & CB_SOURCES),
             # a data story with no country named is read as its outlet's country's, unless another country is named ("Australia unveils ...")
             "@outlet_cty": "" if other_country else (outlet_country or "").upper(), "@other": other_country}
    strong = [w for w in any_of(padded, c["peer_events"]) if w not in c["peer_weak"]]
    if any_of(padded, c["forecasters"]) and any_of(padded, c["forecast_words"]):
        peers_e = [e for e in peers_e if e["id"] not in G.BANK_PEERS]     # the bank is the analyst here, not the story
    weak_ok = bool(any_of(padded, c["peer_weak"])) and (money or (sized and bool(any_of(padded, c["move"]))))
    # a value move in money is a share move too ("Nvidia set to erase $952 billion jump")
    chips = bool(any_of(padded, c["ai_chip"]) and any_of(padded, c["peer_chip_pair"]))
    peer_event = bool(strong) or weak_ok or share_move(padded) or (money and bool(any_of(padded, c["value_moves"]))) or chips
    if (any_of(padded, c["peer_avoid"]) or any(G.FAR_YEAR.search(t or "") for t in raw)) and not (sized and share_move(padded)):
        peer_event = False                   # a layoff, a hearing or a far-off target is not a peer's market event (PEER_AVOID, FAR_YEAR)
    company = bool(shares_e) or (bool(peers_e) and peer_event)
    events = events_of(padded, raw, flags)
    # A routine notice is read from the lead headline: one explainer among a story's twelve reports does not make the story a notice.
    notice = notice_of(padded_words(raw[:1]), raw[:1], sources, company)
    srcs = set(s for s in sources if s)
    if not notice and srcs and srcs <= G.FEDREG_SOURCES and any((t or "").startswith(G.FEDREG_REMEDY_PREFIXES) for t in raw[:1]) and not india_named:
        notice = ("foreign-remedy", "a US trade-remedy or patent notice on another country's goods", True)
    if (not notice or not notice[2]) and srcs and srcs <= G.PEER_ONLY_SOURCES and not (peers_e and peer_event):    # over a soft notice too
        notice = ("press-release", "a company press release or filing that names no global peer of an Indian sector", True)
    # Another country's rupee (Pakistan's, Sri Lanka's) is not India's: Part 10's rupee driver and the rupee's market move are left out.
    foreign_rupee = not india_strict and (((outlet_country or "").upper() in G.FOREIGN_RUPEE_COUNTRIES and bool(any_of(padded, c["currency"])))
                                          or bool(any_of(padded, c["foreign_rupee"])))
    if foreign_rupee and not notice and not company:
        notice = ("foreign-currency", "another country's rupee or currency market", True)
    # A war or security report that Part 10 reads only as a geopolitical shock reaches a market when it names one (GEO_MARKET_WORDS).
    if tagged and all(t.get("code") == "geopolitical-shock" for t in tagged) and not any_of(padded, c["geo"]):
        tagged = []
    # Part 10's AI capex driver reaches a market only with market substance (ai_market), like the geopolitical one.
    if not ai_market(padded, raw):
        tagged = [t for t in tagged if t.get("code") != G.AI_DRIVER]
    # a campaign or a hardship story is not the driver's data (DRIVER_AVOID)
    tagged = [t for t in tagged if not any_of(padded, c["driver_avoid"].get(t.get("code"), ()))]
    # India's own economy drivers reach a story about India only (INDIA_ONLY_DRIVERS).
    if not flags["@india"]:
        # El Nino and La Nina are the monsoon's risk wherever they are reported
        keep = {"monsoon"} if any_of(padded, c["enso"]) else set()
        tagged = [t for t in tagged if t.get("code") not in G.INDIA_ONLY_DRIVERS or t.get("code") in keep]
    if (not notice or not notice[2]) and any(G.VIDEO.search(t or "") for t in raw[:1]):
        notice = ("video", "a video or live page", True)
    base = {"rules": G.VERSION, "notice": None, "event": None, "events": [], "drivers": [], "sectors": [], "shares": [], "officialEvent": False, "move": 0.0}

    # A commentary, preview or explainer stays only beside a market figure or a fresh market event (COMMENTARY_KEEPS); otherwise it is dropped
    # even beside a market event's words ("What to expect from the Fed" is not the decision; "Fed cuts rates: what it means" is).
    lead = padded_words(raw[:1])
    host = (outlet_domain or "").lower().removeprefix("www.")
    if host and any(host == d or host.endswith("." + d) for d in G.COMMENTARY_OUTLETS) and (not notice or not notice[2]) \
            and not any(G.NEWS_TICKER.search(t or "") for t in raw[:1]):
        notice = ("commentary", "a commentary, preview or explainer without a market figure", False, "outlet")
    # a central bank's meeting or decision named in the headline is a fresh market event; "What to expect from the Fed" alone is not
    cb_event = flags["@cb"] and bool(any_of(lead, c["cb_event"]))
    sized = any(G.MOVE_FIGURE.search(t or "") for t in raw[:1])
    forecast = bool(any_of(lead, c["forecasters"]) and any_of(lead, c["forecast_words"]))
    # an Indian company's news stays for its own checks; a broker's call on India's market is the desk's own news ("Macquarie sees Nifty at 29,000")
    if forecast and not sized and not shares_e and not india_named and (not notice or not notice[2]):
        notice = ("forecast", "a bank's or analyst's forecast or call", True)
    elif notice and not notice[2] and any_of(lead, c["c_hypo"]):
        # a hypothetical or a trading plan, as commentary or a question: only the size of a move keeps it (COMMENTARY_HYPO)
        notice = None if sized else ("commentary", "a commentary, preview or explainer without a market figure", True)
    elif notice and notice[0] == "commentary":
        if len(notice) > 3:                  # a commentary outlet: a market figure, a fresh event or a share move keeps it
            fresh = sized or cb_event or share_move(lead) or any(ev["code"] in G.COMMENTARY_KEEPS for ev in events)
        elif any_of(lead, c["c_strong"]) or any(G.COMMENTARY_STRONG_HEAD.match(t or "") for t in raw[:1]):
            fresh = sized or cb_event or any(ev["code"] in G.COMMENTARY_DATA for ev in events)
        else:
            fresh = (sized or cb_event or any(ev["code"] in G.COMMENTARY_KEEPS for ev in events)
                     or any(G.MONEY.search(t or "") for t in raw[:1]))
        notice = None if fresh else (notice[0], notice[1], True)
    # A household angle on another country's news is left out always; on India's, unless the story reports a market event (a soft notice).
    if notice and notice[0] == "household" and not flags["@india"]:
        notice = (notice[0], notice[1], True)
    if notice and (notice[2] or not events):
        why = f"{notice[1]}, no market event" if not events else f"{notice[1]}"
        return {**base, "kept": False, "code": "notice", "notice": notice[0], "reason": f"dropped: {why}"}

    sectors: Dict[str, Dict[str, Any]] = {}

    def add(code: str, weight: float, via: str, why: str) -> None:
        s = sector_of(code)
        if not s:
            return
        cur = sectors.get(s[0])
        if cur is None or weight > cur["weight"]:
            sectors[s[0]] = {"code": s[0], "name": s[1], "weight": weight, "via": via, "why": why,
                             "industry": node_name(code) if code != s[0] else None}

    paths: List[str] = []
    names = driver_names()
    # 2. Part 10's drivers with Part 9's channel rules
    drivers_used = []
    for t in tagged:
        d = t.get("code")
        if d in reach and reach[d]:
            drivers_used.append(d)
            for sc, strength in reach[d].items():
                add(sc, STRENGTH_W.get(strength, 0.5) * min(1.0, float(t.get("score") or 1.0) + 0.2), "driver", names.get(d, d))
    if drivers_used:
        reached = [x["name"] for x in _order(sectors, padded)]
        paths.append(f"driver {_join([names.get(d, d) for d in drivers_used], 2)} → {_join(reached)}")
    # 3. market events
    ev_used = []
    for ev in events:
        before = set(sectors)
        for d in ev["drivers"]:
            for sc, strength in (reach.get(d) or {}).items():
                add(sc, STRENGTH_W.get(strength, 0.5), "event", ev["name"])
        for code in ev["codes"]:
            add(code, EVENT_W, "event", ev["name"])
        if set(sectors) - before or ev["drivers"] or ev["codes"]:
            ev_used.append(ev)
    if ev_used and not drivers_used:
        ev = ev_used[0]
        reached = [x["name"] for x in _order(sectors, padded)]
        if reached:
            paths.append(f"market event: {ev['name']} → {_join(reached)}")
    # 4. companies and peers
    shares = []
    for e in shares_e:
        sc = share_sector(e)
        if sc:
            add(sc, COMPANY_W, "company", e["name"])
        sym = e["id"][3:]
        if sym and sym not in [x["symbol"] for x in shares]:
            s = sector_of(sc) if sc else None
            shares.append({"symbol": sym, "name": e["name"], "sector": s[1] if s else None, "via": "named"})
    if shares:
        paths.append("listed " + ("company" if len(shares) == 1 else "companies") + " named: " + _join([x["name"] for x in shares], 3))
    peer_used = []
    if peer_event:
        for e in peers_e:
            peer_used.append(e["name"])
            for sc in G.PEERS[e["id"]]:
                add(sc, PEER_W, "peer", e["name"])
            for sym in e["india"]:
                if sym not in [x["symbol"] for x in shares]:
                    s = sector_of(_symbol_sectors().get(sym, "")) if _symbol_sectors().get(sym) else None
                    shares.append({"symbol": sym, "name": sym, "sector": s[1] if s else None, "via": f"listed in India by {e['name']}"})
        if peer_used:
            paths.append("global peer " + _join(peer_used, 2) + " → " + _join(sorted({sectors[k]["name"] for k in sectors if sectors[k]["via"] == "peer"})))
    # a sector the story itself names (an NSE sector or industry entity) counts once another path holds
    if sectors or shares:
        for e in named_sectors:
            code = (e.get("id") or "")[4:]
            add(code, COMPANY_W, "named", e["name"])

    if not (sectors or shares):
        why = "names no world driver, market event or listed company that reaches an Indian sector"
        if events:
            why = f"{events[0]['name']}, but nothing that reaches an Indian sector"
        elif peers_e:
            why = f"names {peers_e[0]['name']} without a result, deal or output"
        return {**base, "kept": False, "code": "none", "reason": f"dropped: no market link ({why})"}

    ordered = _order(sectors, padded)
    first = paths[0] if paths else "reaches " + _join([s["name"] for s in ordered])
    via = "driver" if drivers_used else "event" if ev_used else "company" if shares_e else "peer"
    off_event = bool(official and any(ev["official"] for ev in ev_used))
    return {**base, "kept": True, "code": via, "reason": f"kept: {first}",
            "event": {"code": ev_used[0]["code"], "name": ev_used[0]["name"], "type": G.PART15_TYPE.get(ev_used[0]["code"], ev_used[0]["code"])} if ev_used else None,
            "events": [{"code": ev["code"], "name": ev["name"]} for ev in ev_used],
            "drivers": drivers_used, "sectors": [{k: v for k, v in s.items()} for s in ordered], "shares": shares,
            "officialEvent": off_event, "peers": peer_used,
            "move": move_of(ev_used, [t for t in tagged if t.get("code") in drivers_used], bool(shares or peer_used), raw, padded),
            "sized": sized_move(raw, padded)}


def _order(sectors: Mapping[str, Mapping[str, Any]], padded: str) -> List[Mapping[str, Any]]:
    """The sectors strongest first (task #646): a sector the headline names itself ("chipmakers", "steel") leads, then the rule's strength,
    so a China chip-curbs story shows IT and electronics before a tariff's textiles."""
    direct = {s[0] for s in (sector_of(code) for code in _sector_words(padded)) if s}
    return sorted(sectors.values(), key=lambda s: (s["code"] not in direct, -s["weight"], s["code"]))


_FIGURE = re.compile(r"\d[\d,.]*\s?(?:%|per\s?cent|pts|points|bps|basis points)|(?:₹|\$|€|£|rs\.?\s?)\s?\d", re.I)


def move_of(events: Sequence[Mapping[str, Any]], tagged: Sequence[Mapping[str, Any]], company: bool, raw: Sequence[str], padded: str) -> float:
    """Importance v2's market-move share, 0 to 1 (D111): the strongest of the events reported (MOVE_POWER), a world driver alone (its match
    score times MOVE_DRIVER) and a company's own news (MOVE_COMPANY), plus MOVE_FIGURE_BONUS when a headline gives the size of a move."""
    m = max([G.MOVE_POWER.get(str(ev.get("code")), 0.6) for ev in events]
            + [G.MOVE_DRIVER * min(1.0, float(t.get("score") or 0.0)) for t in tagged] + ([G.MOVE_COMPANY] if company else []) + [0.0])
    return round(min(1.0, m + (G.MOVE_FIGURE_BONUS if sized_move(raw, padded) and m else 0.0)), 2)


def sized_move(raw: Sequence[str], padded: str) -> bool:
    """A headline gives the size of a market move: a figure beside a move word ("Rupee rises 2%", "Dow drops 1,500 points")."""
    return any(_FIGURE.search(t or "") for t in raw) and bool(any_of(padded, compiled()["move"]))


def reaches_text(d: Mapping[str, Any]) -> Optional[str]:
    """"Reaches: Oil, Gas & Consumable Fuels; Chemicals · Shares: Reliance Industries" for the facts line, or None."""
    if not d.get("kept"):
        return None
    parts = []
    if d.get("sectors"):
        parts.append("Reaches " + _join([s["name"] for s in d["sectors"]], SHOW_SECTORS))
    if d.get("shares"):
        parts.append("Shares: " + _join([s["name"] for s in d["shares"]], SHOW_SHARES))
    return " · ".join(parts) or None


def summary(decisions: Iterable[Tuple[str, Mapping[str, Any]]]) -> Dict[str, Any]:
    """Counts of (source, decision) pairs: kept and dropped by source, dropped by reason code."""
    by_source: Dict[str, Dict[str, int]] = {}
    by_reason: Dict[str, int] = {}
    for src, d in decisions:
        row = by_source.setdefault(src or "unknown", {"kept": 0, "dropped": 0})
        row["kept" if d.get("kept") else "dropped"] += 1
        if not d.get("kept"):
            key = d.get("notice") or d.get("code") or "none"
            by_reason[key] = by_reason.get(key, 0) + 1
    return {"bySource": by_source, "byReason": by_reason}


def _title_case(toks: Sequence[Any]) -> bool:
    """A headline with nearly every longer word capitalised ("Rupee Gains Against Dollar For 301st Consecutive Day")."""
    long_ = [t for t in toks if len(t.core) > 3 and t.core[:1].isalpha()]
    return len(long_) >= 3 and sum(t.core[:1].isupper() for t in long_) >= 0.75 * len(long_)


class NameIndex:
    """Indian listed companies by the first one to three words of their names, for headlines that write a company short ("Trident shares jump 19%",
    "TPG sells stake in Aster DM", "Aurionpro wins ₹150 crore order"). Part 2's matcher links a company by its full name or a curated short name
    and leaves an everyday or shortened one out on purpose; the gate reads these only in a headline that also has a company event's words
    (CORP_CUES), and only for a key that belongs to one company. A one-word key must be at least four letters, written with a capital, and not a
    word common to company names ("Tata", "Indian", "Central" alone match nothing; "Central Bank" does)."""

    def __init__(self, companies: Iterable[Mapping[str, Any]]):
        from .entities import _LEAD_THE, _TRAIL_INDIA, _strip_suffix, alnum_len, generic_words, tokens
        rows = [dict(r) for r in companies if str(r.get("id") or "").startswith("co:") and r.get("name")]
        generic = generic_words(r["name"] for r in rows)
        keys: Dict[Tuple[str, ...], List[Dict[str, Any]]] = {}
        for r in rows:
            name = _TRAIL_INDIA.sub("", _LEAD_THE.sub("", r["name"])).strip()
            toks = [t for t in _strip_suffix(tokens(name))]
            for k in range(1, min(3, len(toks)) + 1):
                key = tuple(t.norm for t in toks[:k])
                if k == 1 and (key[0] in generic or alnum_len(toks[0].core) < 4):
                    continue
                if key[-1] in ("of", "and", "the", "&"):
                    continue
                keys.setdefault(key, []).append(r)
        self.keys = {k: v[0] for k, v in keys.items() if len({x["id"] for x in v}) == 1}
        # An NSE symbol written in capitals ("UPL's rejig plan"), three letters or more, unless it is an everyday short form (G.NOT_SYMBOLS).
        self.symbols = {r["id"][3:]: r for r in rows if len(r["id"]) >= 6 and r["id"][3:].isalpha() and r["id"][3:] not in G.NOT_SYMBOLS}
        self._tokens = tokens

    def __len__(self) -> int:
        return len(self.keys)

    # A short name counts only as the subject or object of a company event: the word right after it ("Trident shares", "Aurionpro wins",
    # "Mphasis Q2") or the words right before it ("stake in Aster DM", "shares of Aurionpro"). "Quantum Mutual Fund", "Aditya Mishra as CEO" and
    # "Against Dollar" are not.
    AFTER = frozenset(("shares", "share", "stock", "stocks", "scrip", "q1", "q2", "q3", "q4", "results", "wins", "bags", "secures", "raises",
                       "ipo", "board", "posts", "reports", "order", "orders", "inks", "signs", "acquires", "buys", "sells", "shareholders", "mcap",
                       "m", "net", "profit", "revenue", "rallies", "surges", "jumps", "slumps", "falls", "plunges", "tumbles", "gains", "hits",
                       "approves", "announces", "rejig", "demerger", "merger", "stake", "block", "ofs", "qip", "listing", "lists", "debuts",
                       "launches", "plans", "unit", "arm", "subsidiary", "ceo", "md", "chairman", "promoter", "promoters"))
    BEFORE2 = frozenset((("stake", "in"), ("shares", "of"), ("stake", "of"), ("stock", "of"), ("order", "from"), ("deal", "with")))
    BEFORE1 = frozenset(("buys", "acquire", "acquires", "acquired", "sells"))

    # In a headline written in Title Case every word starts with a capital, so a one-word key needs a share word right after it.
    AFTER_TITLE = frozenset(("shares", "stock", "q1", "q2", "q3", "q4", "ipo", "results"))

    def _beside_cue(self, toks: Sequence[Any], i: int, k: int) -> bool:
        if k == 1 and toks[i].norm in G.HEADLINE_WORDS:
            return False
        if k == 1 and i > 0 and toks[i - 1].core[:1].isupper() and not toks[i - 1].core.isupper():
            return False                 # a surname after a first name ("Vijay Kedia raises questions"), not a company
        if k == 1 and _title_case(toks):
            return i + 1 < len(toks) and toks[i + 1].norm in self.AFTER_TITLE
        if i + k < len(toks) and toks[i + k].norm in self.AFTER:
            return True
        before = tuple(t.norm for t in toks[max(0, i - 2):i])
        return (len(before) == 2 and before in self.BEFORE2) or (bool(before) and before[-1] in self.BEFORE1)

    def find(self, titles: Sequence[str]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for t in titles:
            toks = self._tokens(t or "")
            i = 0
            while i < len(toks):
                hit = None
                for k in (3, 2, 1):
                    if i + k > len(toks) or not toks[i].core[:1].isupper():
                        continue
                    r = self.keys.get(tuple(x.norm for x in toks[i:i + k]))
                    if r is not None and not self._beside_cue(toks, i, k):
                        r = None
                    if r is None and k == 1 and toks[i].core.isupper():
                        r = self.symbols.get(toks[i].core)
                    if r is not None:
                        hit = (k, r)
                        break
                if hit:
                    if hit[1]["id"] not in [x["id"] for x in out]:
                        out.append({**hit[1], "kind": "company", "country": "IN"})
                    i += hit[0]
                else:
                    i += 1
        return out


def slim(d: Mapping[str, Any]) -> Dict[str, Any]:
    """The decision as the desk's shared copy keeps it on a story (at most 8 sectors and 8 shares)."""
    keep = ("kept", "code", "reason", "notice", "event", "drivers", "officialEvent", "move", "sized", "rules", "learned", "ruleReason")
    out = {k: d.get(k) for k in keep}
    out["sectors"] = [{k: x.get(k) for k in ("code", "name", "weight", "via", "why", "industry", "href")} for x in (d.get("sectors") or ())[:8]]
    out["shares"] = [{k: x.get(k) for k in ("symbol", "name", "sector", "via", "href")} for x in (d.get("shares") or ())[:8]]
    out["reasonLabel"] = REASON_LABEL.get(str(d.get("notice") or d.get("code") or ""), "") if not d.get("kept") else None
    return out


def with_links(d: Dict[str, Any], groups: Any = None) -> Dict[str, Any]:
    """Adds each reached sector's and share's address: the sector's Sector Pulse page where the live board has its group
    (channels.pulse_link), else the desk filtered on that sector (/world?reach=CODE); a share's company page (/stocks/SYMBOL)."""
    from .channels import pulse_link
    for x in d.get("sectors") or ():
        n = _taxonomy()[0].get(x["code"])
        p = pulse_link(n, groups) if n and groups else None
        x["href"] = f"/sectors/{p['slug']}{'?show=sectors' if p.get('show') == 'sectors' else ''}" if p and p.get("slug") else f"/world?reach={x['code']}"
    for x in d.get("shares") or ():
        x["href"] = f"/stocks/{x['symbol']}"
    return d


# A lead outlet the outlet list does not know is read by its country domain (D109): a ".pk" domain is Pakistan's, a ".in" domain India's.
_TLD = {"in": "IN", "pk": "PK", "lk": "LK", "np": "NP", "bd": "BD", "uk": "GB", "au": "AU", "sg": "SG", "jp": "JP", "cn": "CN", "hk": "HK"}


def tld_country(domain: Any) -> str:
    host = str(domain or "").lower().rstrip(".")
    return _TLD.get(host.rsplit(".", 1)[-1], "") if "." in host else ""


REASON_LABEL: Dict[str, str] = {code: label for code, label, _p, _e in G.NOTICES}
REASON_LABEL["none"] = "no market link"
REASON_LABEL["foreign-remedy"] = "a US trade-remedy or patent notice on another country's goods"
REASON_LABEL["press-release"] = "a company press release or filing without a global peer"
REASON_LABEL["foreign-currency"] = "another country's rupee or currency market"
REASON_LABEL["forecast"] = "a bank's or analyst's forecast or call"
REASON_LABEL["learned"] = "the learned check: reads like headlines judged not market-moving"   # world/gate_model.py (task #646 stage 2)


__all__ = ["decide", "slim", "with_links", "tld_country", "move_of", "NameIndex", "seed_reach", "reaches_text", "summary", "events_of", "notice_of", "padded_words", "REASON_LABEL"]
