"""How a group of stocks moved over a period (B3, 26 Dec 2026; the coordinator's share-out of the owner's no-path questions: M9 Q6, "How have IT
stocks done over the last three months?", which nothing answered).

The group, as the coordinator set it:
- a sector's stocks are its sector INDEX's members (NIFTY IT for "IT stocks"), because the whole NSE sector holds hundreds of small, thinly traded
  names; a sector with no index FinLit keeps is its members inside the Nifty 500 (NSE's industry or sector); an index named is that index. The
  card says which list was used.
- one query, under a statement time limit, reads each member's daily closes over the period from price_daily (the report's daily series: a split
  or bonus rewrites the past rows, and candles.adjust() divides the days before a recorded split or bonus still in the provider's series), so both
  ends are on the same adjusted basis; the sector index's own levels come from FinLit's index history.
- line 1 is the GROUP, never a winner: the index's change over the same dates, how many of the members compared rose and fell, and the median.
  The top and bottom five follow as a table, each with its first and last close and their dates.
- a move beyond ±40%, or a single-day step over 20%, is marked "check: a demerger or other corporate action can do this" (a demerger is not
  covered by the split and bonus adjustment). A member whose prices start late or are missing is named apart, never ranked.
- it says that this is past price change only, and that dividends are not included. Never a forecast, never advice.
Pure helpers tested in tests/test_price_moves_q6.py.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import day_text
from . import answershape as A
from . import phrase as F

log = logging.getLogger("finlit.ask.pricemoves")

TIMEOUT_MS = 4000
BIG_MOVE = 40.0
BIG_STEP = 0.20
LATE_DAYS = 7
SHOWN = 5
NAMED = 15

# The member list (index_members code) and the index's own levels (/api/indices code) for each sector index FinLit keeps.
LEVELS = {"NIFTY50": "NIF50", "NIFTYNEXT50": "NIFNEX50", "NIFTY100": "NIF100", "NIFTY200": "NIF200", "NIFTY500": "NIF500",
          "NIFTYMIDCAP150": "NIFMID150", "NIFTYMIDCAP100": "NIFMID100", "NIFTYSMALLCAP250": "NIFSMA250", "NIFTYSMALLCAP100": "NIFSMA100",
          "NIFTYMIDSMALL400": "NIFMID400", "NIFTYLARGEMID250": "NIFLAR250", "NIFTYBANK": "NIFBAN", "NIFTYMIDCAP50": "NIFMID50",
          "NIFTYMIDCAPSELECT": "NIFMIDSEL2", "NIFTYSMALLCAP50": "NIFSMA50", "NIFTYMICROCAP250": "NIFMIC250", "NIFTYIT": "NIFIT", "NIFTYFMCG": "NIFFMC",
          "NIFTYPHARMA": "NIFPHA", "NIFTYAUTO": "NIFAUT", "NIFTYFINSERVICE": "NIFFINSER", "NIFTYPVTBANK": "NIFPRIBAN", "NIFTYPSUBANK": "NIFPSUBAN",
          "NIFTYENERGY": "NIFENE", "NIFTYOILGAS": "NIFOILGAS", "NIFTYCONSUMERDURABLES": "NIFCONDUR", "NIFTYHEALTHCARE": "NIFHEAIND",
          "NIFTYINFRA": "NIFINF", "NIFTYMANUFACTURING": "NIFINDMAN", "NIFTYREALTY": "NIFREA", "NIFTYMEDIA": "NIFMED", "NIFTYMETAL": "NIFMET",
          "NIFTYCOMMODITIES": "NIFCOM"}
# A sector as members write it -> its sector index (the longer names first)
SECTOR_INDEX = (
    (r"private (?:sector )?banks?", "NIFTYPVTBANK"), (r"psu banks?|public sector banks?|government banks?", "NIFTYPSUBANK"),
    (r"oil (?:and|&) gas", "NIFTYOILGAS"), (r"consumer durables?", "NIFTYCONSUMERDURABLES"), (r"financial services?|finance", "NIFTYFINSERVICE"),
    (r"pharma(?:ceuticals?)?|drug ?makers?", "NIFTYPHARMA"),
    (r"auto(?:mobiles?)?|carmakers?|car makers?", "NIFTYAUTO"), (r"fmcg|consumer staples", "NIFTYFMCG"), (r"banks?|banking", "NIFTYBANK"),
    (r"metals?|steel", "NIFTYMETAL"), (r"realty|real estate", "NIFTYREALTY"), (r"energy", "NIFTYENERGY"), (r"media", "NIFTYMEDIA"),
    (r"health ?care|hospitals?", "NIFTYHEALTHCARE"), (r"infra(?:structure)?", "NIFTYINFRA"), (r"manufacturing", "NIFTYMANUFACTURING"),
    (r"commodit(?:y|ies)", "NIFTYCOMMODITIES"),
)
IT = re.compile(r"\bIT\b|\b[Ii]nformation [Tt]echnology\b|\b[Ss]oftware (?:stocks|shares|companies)\b|\b[Tt]ech(?:nology)? (?:stocks|shares|companies)\b")
GROUP = re.compile(r"\b(?:stocks|shares|companies|names|scrips|counters)\b", re.I)
MOVE = re.compile(r"\b(?:perform\w*|did|done|doing|moved?|moves|movement|returns?|returned|gained|gains?|fell|fall(?:en)?|rose|risen|rise|up|down|"
                  r"change[ds]?|best|worst|gainers|losers|rall(?:y|ied)|slid|dropped|drop)\b", re.I)
NOT_THIS = re.compile(r"\b(?:should|buy|sell|will|would|forecast\w*|predict\w*|expect\w*|target|next|dividends?|debt|profit|revenue|results?|"
                      r"p/?e|valuation|my portfolio)\b", re.I)
MONTHS = re.compile(r"\b(?:(?:last|past|previous|over the)\s+)?(one|two|three|six|nine|twelve|1|2|3|6|9|12)\s+months?\b|\b(?:last|past|previous)\s+"
                    r"(month|quarter|year|12 months)\b|\b(?:over|in)\s+(?:the\s+)?(?:last|past)\s+(month|quarter|year)\b", re.I)
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "six": 6, "nine": 9, "twelve": 12, "month": 1, "quarter": 3, "year": 12, "12 months": 12}
SINCE = re.compile(r"\bsince\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?(?:\s+(20\d\d))?\b", re.I)
THIS_YEAR = re.compile(r"\bthis year\b|\byear to date\b|\bytd\b|\bso far this year\b|\bsince the start of (?:the|this) year\b", re.I)
WEEKS = re.compile(r"\b(?:last|past|previous|over the)\s+(?:(one|two|three|four|1|2|3|4)\s+)?weeks?\b", re.I)
MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def period_of(question: str, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The period a question names: {"months": n} | {"days": n} | {"since": date}, with "said" (the words the card repeats); None when it names
    none. "since April" is 1 April of the latest year not after today; "this year" is 1 January. Pure: tested."""
    if today is None:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    q = question or ""
    m = SINCE.search(q)
    if m:
        mon = MON[m.group(1).lower()[:3]]
        year = int(m.group(2)) if m.group(2) else (today.year if mon <= today.month else today.year - 1)
        d = date(year, mon, 1)
        return {"months": 0, "days": 0, "since": d, "said": f"since {d.day} {d:%B %Y}", "opener": f"Since {d.day} {d:%B %Y}"}
    if THIS_YEAR.search(q):
        d = date(today.year, 1, 1)
        return {"months": 0, "days": 0, "since": d, "said": f"this year (since 1 January {today.year})",
                "opener": f"This year (since 1 January {today.year})"}
    m = WEEKS.search(q)
    if m:
        n = int(m.group(1)) if m.group(1) and m.group(1).isdigit() else WORDS.get((m.group(1) or "one").lower(), 1)
        return {"months": 0, "days": 7 * n, "since": None, "said": f"the last {'week' if n == 1 else f'{n} weeks'}"}
    m = MONTHS.search(q)
    if m:
        w = next(g for g in m.groups() if g).lower()
        n = int(w) if w.isdigit() else WORDS[w]
        return {"months": n, "days": 0, "since": None, "said": "the last month" if n == 1 else f"the last {n} months"}
    return None

SQL = ("WITH mem AS (SELECT m.symbol FROM index_members m LEFT JOIN company_classification cc ON cc.symbol = m.symbol "
       "WHERE m.index_code = $1 AND ($3::text[] IS NULL OR cc.industry = ANY($3::text[]) OR cc.sector = ANY($3::text[]))), "
       "lastd AS (SELECT max(p.day) AS d1 FROM price_daily p JOIN mem ON mem.symbol = p.symbol WHERE p.day > CURRENT_DATE - 15), "
       "per AS (SELECT COALESCE($5::date, ((SELECT d1 FROM lastd) - make_interval(months => $2, days => $4))::date) AS st, (SELECT d1 FROM lastd) AS d1) "
       "SELECT mem.symbol, c.name, z.d0, z.c0, z.d1, z.c1, z.step, (SELECT d1 FROM per) AS asof, (SELECT st FROM per) AS start "
       "FROM mem LEFT JOIN companies c ON c.symbol = mem.symbol "
       "LEFT JOIN LATERAL (SELECT "
       "CASE WHEN $6 THEN max(w.day) FILTER (WHERE w.day < (SELECT st FROM per)) ELSE min(w.day) FILTER (WHERE w.day >= (SELECT st FROM per)) END AS d0, "
       "CASE WHEN $6 THEN (array_agg(w.close ORDER BY w.day DESC) FILTER (WHERE w.day < (SELECT st FROM per)))[1] "
       "ELSE (array_agg(w.close ORDER BY w.day) FILTER (WHERE w.day >= (SELECT st FROM per)))[1] END AS c0, "
       "max(w.day) AS d1, (array_agg(w.close ORDER BY w.day DESC))[1] AS c1, "
       "max(abs(w.close / NULLIF(w.prev, 0) - 1)) FILTER (WHERE w.day >= (SELECT st FROM per)) AS step "
       "FROM (SELECT day, close, lag(close) OVER (ORDER BY day) AS prev FROM price_daily WHERE symbol = mem.symbol "
       "AND day BETWEEN (SELECT st FROM per) - 15 AND (SELECT d1 FROM per)) w) z ON true ORDER BY mem.symbol")
# $6: measured from the last close BEFORE the period ("this year" from 31 December, "since April" from 31 March), as every other site does;
# a span ("the last 3 months") from the first close in it.


ALIAS = {"Aerospace & Defense": r"defen[cs]e|aerospace", "Cement & Cement Products": r"cement", "Telecom - Services": r"telecoms?"}
_SKIP = {"and", "other", "products", "product", "services", "service", "related", "allied", "equipment", "equipments"}


def _taxonomy_names() -> List[Tuple[str, str, Optional[re.Pattern]]]:
    """NSE's sector and industry names (level, name, its alias pattern or None), the longer first."""
    from .. import taxonomy as T
    names = set()
    for v in T.tree().values():
        if isinstance(v, list):
            for r in v:
                if isinstance(r, dict):
                    for lvl in ("industry", "sector"):
                        if r.get(lvl):
                            names.add((lvl, r[lvl]))
    out = []
    for lvl, name in names:
        if name in ALIAS:
            out.append((lvl, name, re.compile(r"\b(?:" + ALIAS[name] + r")\b", re.I)))
            continue
        out.append((lvl, name, None))              # matched by its word list in resolve(): no pattern
    return sorted(out, key=lambda x: (-len(x[1]), x[0] != "industry"))


POSSESSED = re.compile(r"\b(?:stocks|shares|companies|names)'s?\s+([a-z]+)", re.I)
PRICE_WORDS = {"share", "shares", "stock", "price", "prices"}
# Common ways of asking that the shared reader does not strip (kept here, so ask/phrase.py stays the same file in every branch)
EXTRA_FILLER = {"performing", "performers", "gainers", "losers", "gaining", "losing", "among", "are", "were", "the", "of", "top", "best", "worst",
                "which", "biggest", "major"}
OF_WORDS = ("stocks of ", "shares of ")
OF_TAIL = {"companies", "company", "firms", "makers", "sector", "industry"}
OF_STOP = {"over", "in", "during", "since", "this", "last", "past", "so", "do", "did", "done", "doing", "move", "moved", "go", "went", "fare",
           "fared", "fall", "fell", "rise", "rose", "slid", "drop", "dropped", "gain", "gained", "gaining", "rally", "rallied", "performed",
           "perform", "performing"}
OF_NOT = {"the", "last", "past", "this", "previous", "recent", "year", "month"}
VERSUS_WORDS = ("compared to ", "compared with ", "against ", "versus ", "vs ", "vs. ", "than ", "relative to ")
VERSUS_STOP = {"over", "during", "since", "this", "last", "past", "in"}
MAX_WORDS = 6


def _words_after(q: str, starts: Sequence[str], stop: set) -> Optional[str]:
    """The words after the first of `starts` in the question (spaces already collapsed), up to a stop word or a mark, at most MAX_WORDS, lower
    case; None when none of `starts` is there. A plain scan: no pattern runs over free text. Pure: tested."""
    low = q.lower()
    at = min((low.find(x) + len(x) for x in starts if x in low), default=-1)
    if at < 0:
        return None
    out: List[str] = []
    for w in low[at:].split(" ")[:MAX_WORDS + 2]:
        bare = w.strip(",?.!;:")
        if not bare or bare in stop:
            break
        out.append(bare)
        if bare != w:
            break                                    # a mark ends the phrase
    return " ".join(out[:MAX_WORDS])


def of_form(q: str) -> Optional[str]:
    """"stocks / shares of X [companies]": X, or None. Pure: tested."""
    x = _words_after(q, OF_WORDS, OF_STOP)
    if not x:
        return None
    ws = [w for w in x.split() if w != "the"] if x.split()[0] == "the" else x.split()
    if not ws or ws[0] in OF_NOT:
        return None
    if ws[-1] in OF_TAIL:
        ws = ws[:-1]
    return " ".join(ws) or None


RAISED_PRICES = re.compile(r"\b(?:raised|raise|cut|hiked|hike|increased|reduced|lowered)\s+(?:their\s+|its\s+|product\s+)?prices\b", re.I)
NOT_PRICE = re.compile(r"\b(?:deposits?|employees?|headcount|exports?|imports?|orders?|staff|hiring|capex|production|output|volumes?)\b", re.I)


def _words_of(text: str) -> List[str]:
    ws = [w for w in re.findall(r"[a-z0-9]+", text.lower().replace("&", " and ")) if w not in _SKIP and len(w) > 1]
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in dict.fromkeys(ws)]


def resolve(phrase: str) -> Optional[Dict[str, Any]]:
    """The list a subject phrase names EXACTLY (an index, a sector with its index, or an NSE sector or industry), or None when any word is left
    over ("US tech", "small cap IT", "Tata Steel", "IT and pharma"). Pure: tested."""
    from .ladder import _index_names
    from ..screener.catalog import INDEX_LISTS
    p = " ".join(phrase.split()).lower()
    if not p:
        return None
    for rx, code in _index_names():
        m = rx.fullmatch(p)
        if m:
            return {"code": code, "names": None, "levels": LEVELS.get(code), "index": INDEX_LISTS[code][0],
                    "label": f"the {INDEX_LISTS[code][0]} index's members today (companies that left it in the period are not counted)"}
    sector = "NIFTYIT" if re.fullmatch(r"it|information technology|software|tech(?:nology)?", p) else next(
        (c for rx, c in SECTOR_INDEX if re.fullmatch(r"(?:" + rx + r")(?: sector| industry)?", p)), None)
    if sector:
        return {"code": sector, "names": None, "levels": LEVELS.get(sector), "index": INDEX_LISTS[sector][0],
                "label": (f"the {INDEX_LISTS[sector][0]} index's members today, FinLit's list for this sector (companies that left it in the period "
                          "are not counted)")}
    p = re.sub(r" (?:sector|industry)$", "", p)
    want = _words_of(p)
    for lvl, name, _rx in _taxonomy_names():
        if (name in ALIAS and re.fullmatch(r"(?:" + ALIAS[name] + r")", p)) or (want and _words_of(name) == want):
            return {"code": "NIFTY500", "names": [name], "levels": None, "index": None,
                    "label": f"the NIFTY 500 members in NSE's {lvl} {name} (no sector index is kept for it)"}
    return None


def asks_price_moves(question: str) -> Optional[Dict[str, Any]]:
    """{"code", "names", "label", "levels", "index", "period", "months"} for a question asking how ONE group of stocks moved over a period,
    the group read from the whole subject phrase (the coordinator's rule, as B7's: never a word inside it); None otherwise: a word left over,
    two groups, "my", a company's other measure ("companies' deposits"), a forecast or advice. A company named is checked by the card itself
    (companies.find needs FinLit's list). Pure: tested."""
    q = " ".join((question or "")[:300].split())
    if not q or not F.NOUN.search(q) or not MOVE.search(q) or NOT_THIS.search(q) or NOT_PRICE.search(q):
        return None
    if F.mine(q) or F.abroad(q) or F.fund(q) or F.other_measures(q, ["price"]):
        return None                          # the member's own, another country, a fund, or another measure (the shared reader, ask/phrase.py)
    if F.reversed_rank(q) or F.how_calculated(q):
        return None                          # "fell the least" is never answered with the moves ranked; "how is it calculated" is the Glossary's
    if any(w.lower() not in PRICE_WORDS for w in POSSESSED.findall(q)):
        return None
    period = period_of(q)
    if not period:
        return None
    if RAISED_PRICES.search(q):
        return None                          # "IT companies raised prices": their products' prices, not their shares
    versus = None
    vs_words = _words_after(q, VERSUS_WORDS, VERSUS_STOP)
    if vs_words and vs_words.startswith("the "):
        vs_words = vs_words[4:]
    if vs_words and not F.NOUN.search(vs_words):
        versus = resolve(vs_words)
        if not versus or versus.get("names") or not versus.get("levels"):
            return None                      # compared with something that is not an index FinLit holds levels for: no card
    of = of_form(q)
    raw = [of] if of else F.subject_phrases(q)

    def strip(p: str) -> str:
        ws = p.split()
        while ws and (ws[0] in EXTRA_FILLER or ws[0] in F.FILLER):
            ws.pop(0)
        return " ".join(ws)
    phrases = [x for x in (strip(p) for p in raw) if x]
    if not phrases:
        return None
    got = [resolve(x) for x in phrases]
    if any(g is None for g in got) or len({g["code"] + str(g["names"]) for g in got}) != 1:
        return None                          # a word left over, or two groups
    if versus and versus["code"] == got[0]["code"]:
        versus = None
    return dict(got[0], period=period, months=period["months"], versus=versus, why=bool(re.search(r"\bwhy\b|\bwhat (?:drove|caused)\b|\breasons?\b", q, re.I)))


def _pct(a: float, b: float) -> float:
    return (b / a - 1) * 100


def _sign(v: float) -> str:
    return f"{v:+.1f}%".replace("-", "−")


def _day(d: Any) -> str:
    return day_text(d) if isinstance(d, date) else str(d or "not dated")


def compare(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Members compared over the same two sessions (the group's first and last close: the most common first and last day held), and the rest
    named apart (no prices in the period, a first close after the group's, a last close before it). Pure: tested."""
    from collections import Counter
    start = next((r.get("start") for r in rows if r.get("start")), None)
    asof = next((r.get("asof") for r in rows if r.get("asof")), None)
    held = [r for r in rows if isinstance(r.get("c0"), (int, float)) and isinstance(r.get("c1"), (int, float)) and r.get("c0")
            and r.get("d0") is not None and r.get("d1") is not None and r.get("d0") != r.get("d1")]
    g0 = Counter(r["d0"] for r in held).most_common(1)[0][0] if held else None
    g1 = Counter(r["d1"] for r in held).most_common(1)[0][0] if held else None
    moved, none, late = [], [], []
    for r in rows:
        name = str(r.get("name") or r.get("symbol"))
        if r not in held:
            none.append(name)
            continue
        if r["d0"] != g0:
            late.append(f"{name} (first close {_day(r['d0'])})")
            continue
        if r["d1"] != g1:
            late.append(f"{name} (last close {_day(r['d1'])})")
            continue
        chg = _pct(float(r["c0"]), float(r["c1"]))
        step = float(r["step"]) if isinstance(r.get("step"), (int, float)) else 0.0
        moved.append({"symbol": r.get("symbol"), "name": name, "c0": float(r["c0"]), "c1": float(r["c1"]), "d0": r["d0"], "d1": r["d1"], "chg": chg,
                      "mark": abs(chg) > BIG_MOVE or step > BIG_STEP})
    short = bool(start and g0 and isinstance(g0, date) and (g0 - start).days > LATE_DAYS)      # g0 before the start (a "since" period) is never short
    return {"start": start, "asof": asof, "g0": g0, "g1": g1, "short": short, "moved": moved, "none": none, "late": late}


def index_change(hist: Any, first: Optional[date], last: Optional[date]) -> Optional[Tuple[str, float, str, float]]:
    """(first session, its level, last session, its level) of the index on exactly the group's two sessions, or None when either is not held.
    Pure: tested."""
    rows = {str(r["d"])[:10]: float(r["c"]) for r in ((hist or {}).get("rows") or []) if isinstance(r, dict) and r.get("d")
            and isinstance(r.get("c"), (int, float))}
    if not first or not last:
        return None
    a, b = first.isoformat(), last.isoformat()
    if a not in rows or b not in rows or a == b:
        return None
    return a, rows[a], b, rows[b]


def card_parts(ask: Dict[str, Any], got: Dict[str, Any], idx: Optional[Tuple[str, float, str, float]]) -> A.Parts:
    """The card's parts. Pure: tested."""
    moved = got["moved"]
    per = ask["period"]
    said = per["said"]
    g0, g1 = got.get("g0"), got.get("g1")
    start, asof = got["start"], got["asof"]
    dates = f"{_day(g0)} to {_day(g1)}" if g0 and g1 else (f"{_day(start)} to {_day(asof)}" if start and asof else "the dates held")
    total = len(moved) + len(got["none"]) + len(got["late"])
    src = f"[FinLit daily prices, to {_day(g1 or asof)}]"
    up = sum(1 for m in moved if m["chg"] > 0)
    down = sum(1 for m in moved if m["chg"] < 0)
    med = median([m["chg"] for m in moved]) if moved else None
    idx_txt = ""
    if idx and ask.get("index"):
        idx_txt = (f"the {ask['index']} index moved {_sign(_pct(idx[1], idx[3]))} (from {idx[1]:,.2f} to {idx[3]:,.2f} on the same two sessions) "
                   "[FinLit index history]; ")
    elif ask.get("index"):
        idx_txt = f"the {ask['index']} index's levels for these two sessions are not held; "
    out = got["none"] + got["late"]
    named = [x for x in got["late"]] + [f"{x} (no prices held)" for x in got["none"]]
    left = (f" ({len(out)} left out: {'; '.join(named)})" if 0 < len(out) <= 3 else f" ({len(out)} left out, named below)" if out else "")
    if moved:
        lead = (f"{per.get('opener') or 'Over ' + said} ({dates}), {idx_txt}of its {total} members FinLit compared {len(moved)}{left}: {up} rose and {down} fell, the "
                f"median change {_sign(med)}. {src}")
    else:
        lead = f"{per.get('opener') or 'Over ' + said} ({dates}), {idx_txt}FinLit holds no prices to compare for its {total} members. {src}"
    points = []
    if ask.get("why"):
        points.append("Why they moved: FinLit holds the price moves, not the reasons for them, so it reads none in; the moves themselves are "
                      f"below. {src}")
    vs = ask.get("versus")
    if vs:
        vi = ask.get("versus_change")
        points.append(f"Against the {vs['index']} index: it moved {_sign(_pct(vi[1], vi[3]))} over the same two sessions ({vi[1]:,.2f} to {vi[3]:,.2f}). "
                      "[FinLit index history]" if vi else f"Against the {vs['index']} index: its levels for these two sessions are not held.")
    points.append(f"The list: {ask['label']}.")
    if got.get("short"):
        points.append(f"FinLit's daily prices for these companies start on {_day(g0)}, after the period's start ({_day(start)}), so the period "
                      f"shown starts there. {src}")
    points += [
              "These are past price changes only, adjusted for splits and bonuses; dividends are not included, and they say nothing about what "
              f"comes next. {src}"]
    if got["late"]:
        points.append("Not compared, not the same two sessions: " + ("; ".join(got["late"]) if len(got["late"]) <= NAMED else f"{len(got['late'])} companies") + ".")
    if got["none"]:
        points.append("Not compared, no prices held for the period: " + (", ".join(got["none"]) if len(got["none"]) <= NAMED
                                                                          else f"{len(got['none'])} companies") + ".")
    table: List[str] = []
    if moved:
        ranked = sorted(moved, key=lambda m: -m["chg"])
        shown = ranked if len(ranked) <= 2 * SHOWN else ranked[:SHOWN] + ranked[-SHOWN:]
        head = "All compared, by price change:" if len(shown) == len(ranked) else f"The top {SHOWN} and bottom {SHOWN} of the {len(ranked)}, by price change:"
        table = [head, "| # | Company | First close | Last close | Change |", "|---|---|---|---|---|"]
        for m in shown:
            n = ranked.index(m) + 1
            table.append(f"| {n} | {m['name']}{' †' if m['mark'] else ''} | ₹{m['c0']:,.2f} ({_day(m['d0'])}) | ₹{m['c1']:,.2f} ({_day(m['d1'])}) | "
                         f"{_sign(m['chg'])} |")
        table.append(f"Source: FinLit daily prices, adjusted for splits and bonuses, {dates}; dividends are not included.")
        if any(m["mark"] for m in shown):
            table.append("† A move beyond ±40%, or a single-day step over 20%: check: a demerger or other corporate action can do this.")
    meaning = ["A price change over a period describes what happened between two closes; it leaves out dividends and says nothing about what "
               f"comes next. {src}",
               "The median is the middle member's change: half the members compared moved more than it, half less."]
    context = [f"Every member, and the index, is compared over the same two sessions, {dates}; a member whose first or last close falls on "
               f"another day is named apart, not counted in the median. {src}"]
    months = per.get("months") or 0
    return A.Parts(lead=lead, lead_points=points, table=table, meaning=meaning, context=context,
                   followups=[f"How did the same stocks move over the last {12 if months != 12 else 6} months?",
                              "Which sector moved the most over the same months?"])


async def read(conn: Any, ask: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The one query, under a statement time limit."""
    async with conn.transaction():
        await conn.execute(f"SET LOCAL statement_timeout = {int(TIMEOUT_MS)}")
        await conn.execute("SET LOCAL plan_cache_mode = force_custom_plan")   # each company's compressed days found by its own segment (store.py)
        per = ask["period"]
        rs = await conn.fetch(SQL, ask["code"], int(per.get("months") or 0), ask.get("names"), int(per.get("days") or 0), per.get("since"),
                              per.get("since") is not None)
    return [dict(r) for r in rs]


async def price_moves_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask; no member list held)."""
    ask = asks_price_moves(question)
    if not ask:
        return None
    from . import companies as C
    names, symbols = await C.load(gw)
    if C.find(question, names, symbols, limit=1):
        return None                          # one company's shares: never answered with its sector's list
    try:
        rows = await read(conn, ask)
    except Exception as e:                   # the time limit or a failed read: said honestly, nothing guessed
        log.warning("ask cards: the price moves were not read (%s)", type(e).__name__)
        return {"kind": "pricemoves", "text": f"FinLit could not compare the prices of {ask['label']} just now (the read did not finish in time); "
                "nothing is guessed. Ask again in a little while. [FinLit daily prices]", "pages": [], "sources": ["get_stock_quote"], "shared": False}
    if not rows:
        return None
    got = compare(rows)
    idx = None
    if ask.get("levels"):
        from .tools import ToolError
        try:
            idx = index_change(await gw.json(f"/api/indices/{ask['levels']}/history", {"years": 2}, subject="FinLit's index history"),
                               got["g0"], got["g1"])
        except ToolError:
            idx = None
    if ask.get("versus"):
        from .tools import ToolError
        try:
            ask = dict(ask, versus_change=index_change(await gw.json(f"/api/indices/{ask['versus']['levels']}/history", {"years": 2},
                                                                     subject="FinLit's index history"), got["g0"], got["g1"]))
        except ToolError:
            ask = dict(ask, versus_change=None)
    parts = card_parts(ask, got, idx)
    card = {"kind": "pricemoves", "text": A.render(parts), "pages": [{"to": "/indices", "label": "Indices"}], "sources": ["get_stock_quote"],
            "shared": False}
    if A.enabled():
        card.update(followups=parts.followups, parts=parts.as_dict())
    return card
