"""Sector Pulse (/sectors) and Sector Rotation (/sectors/rotation) as the approved preview of 17 Dec 2026 draws them (task #753).

The two pages run the preview's own page code (frontend/src/sectorPages/engine.js, ported from docs/design/sector-pages-753/pack/reference/source/app1.js
to app4.js). That code reads ONE data model, D1..D7 plus META, which the preview shipped as a sample (data1.json .. data7.json; D5 = data5a + data5b,
D6 = data6a + 6b + 6c). `build(rel, extra)` makes exactly that model from the live sector release the nightly job writes: the same keys, the same tuple
positions and the same meaning, so the ported page shows live numbers. GET /api/sectors/pages serves it (finlit/sector_api.py, Gold tier).

    D1  sectors.rows (one tuple of 29 per NSE sector with a reading, in the board's order: this order IS the sector index `secIdx` used everywhere),
        sectors.{extra, tooFew, counted, ranked, weeks, tailDates}, mood (sectors per state at each weekly close), results (the latest quarter by
        industry), flags (standout stocks), wl (the member's watchlist: left empty, the browser fills it)
    D2  top {secIdx: its 12 strongest stocks over 6 months}, pf (the member's portfolio: left empty)
    D3  sub {secIdx: its industries with counted stocks}, ind (one tuple of 19 per industry with a reading), breadth (market breadth over the year)
    D4  topPeer (peer codes of D2.top, one string per sector), pfPeer and wlPeer (the member's: left empty)
    D5  [secIdx] the stock panel of a sector (top 10, bottom 5, sub-industries, standouts)
    D6  one stock panel per industry, keyed by slug at position 0
    D7  company display name -> NSE symbol, for every company the model names
    META  last, market, tooFew, quarter, quarterMonths

The member's own holdings (D1.wl, D2.pf, D4.pfPeer, D4.wlPeer) are never in this answer: it is the same for every Gold reader, and the browser adds them
from GET /api/sectors/pages/holdings (`who`). Any figure the release cannot give is null, never invented.

Data fixes made here (pack 05, part 1 A), each with a test in tests/test_sector_pages753.py:
  D-01  one counted figure: `universe.counted_in_groups_with_reading` of the Industries board (see `counted_figure`).
  D-02/D-03  a sector whose name differs from another only in letter case or spacing and has 0 counted stocks ("CHEMICALS" beside "Chemicals") is
        dropped everywhere (rows, too small, rotation), never listed as too small; the ranked sectors are renumbered 1..N with no tie (`renumber`).
        The root cause is fixed in finlit_technicals/industries.py (canonical_names); this guard covers a release written before that fix.
  D-06  weekly date labels are the week's last trading session, and a label on a Saturday or Sunday (a special session) reads as the Friday before.
  D-11  display names with commas: "Oil, Gas & Consumable Fuels", "Media, Entertainment & Publication", "Paper, Forest & Jute Products".
  D-12  "of N" is the number of ranked sectors after the drop.
  D-04  (a last broad bounce dated 15 Apr 2025 for Healthcare) is an open team question: the date is shown as the data has it, no hand fix.
Company names are the companies' own (NSE's list of companies, as the release carries them) without "Ltd"/"Limited", never made from tickers (F-02).

Describes past prices and filings; nothing here is advice. No numpy or pandas: the website process only reads JSON.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import sector_data as sd
from .sector_history import week_ends

VERSION = 1
WEEKS = 27              # weekly closes in each row's state squares and stocks-rising line (the preview: 26 squares and the current week)
TAIL = 8                # weekly closes in the rotation tail
TOP_N = 12              # "Inside a sector: its strongest stocks"
FX_TOP, FX_BOT = 10, 5  # an opened row's stock list: the top 10 and the bottom 5 (all of them at 15 or fewer)
SUB_MIN = 5             # a sub-industry needs 5 or more stocks for a reading

STATE = {"thrust_cap": "D", "thrust_c": "U", "confirmed": "R", "fading": "L", "washout": "B", "neutral": "N"}
BOX = {"ahead_gaining": "AG", "ahead_slowing": "AS", "behind_gaining": "BG", "behind_slipping": "BS"}     # "middle" (near the average) has no box
PEER = {"Leader": "A", "In line": "I", "Laggard": "G"}
SIZE = {"Large": "L", "Mid": "M", "Small": "S", "Micro": "X"}
VS = {"Ahead": "A", "In line": "I", "Behind": "B"}
TIER = {2: "F", 1: "E"}  # leader flag tiers: Full flag (shown as Strong), Early flag (Early)
# D-11: NSE writes these three without their commas; one display name everywhere (the preview's NAMEFIX, now made on the server)
DISPLAY = {"Oil Gas & Consumable Fuels": "Oil, Gas & Consumable Fuels", "Media Entertainment & Publication": "Media, Entertainment & Publication",
           "Paper Forest & Jute Products": "Paper, Forest & Jute Products"}


# ------------------------------------------------------------------------------------------------ small helpers
def name_key(name: Any) -> str:
    """Letter case, spacing and commas left out: "CHEMICALS" = "Chemicals"; "Oil, Gas & Consumable Fuels" = "Oil Gas & Consumable Fuels"."""
    return " ".join(str(name or "").replace(",", " ").split()).casefold()


def display(name: Any) -> Optional[str]:
    if name is None:
        return None
    n = " ".join(str(name).split())
    return DISPLAY.get(n, n)


def friday(d: Any) -> Optional[str]:
    """D-06: a weekly label is the week's last trading session; one on a Saturday or Sunday (a special session) reads as the Friday before."""
    if not d:
        return None
    try:
        x = date.fromisoformat(str(d)[:10])
    except ValueError:
        return None
    wd = x.weekday()
    return (x - timedelta(days=wd - 4)).isoformat() if wd >= 5 else x.isoformat()


def num(v: Any, dec: Optional[int] = 1) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v or v in (float("inf"), float("-inf")):
        return None
    return round(float(v), dec) if dec is not None else v


def whole(v: Any) -> Optional[int]:
    """A score on the -100..+100 or 0..100 scale as a whole number, halves away from zero (as the scores themselves are shown)."""
    x = num(v, None)
    if x is None:
        return None
    return int(abs(x) + 0.5) * (1 if x >= 0 else -1)


def _med(xs: Sequence[float]) -> Optional[float]:
    return round(median(xs), 1) if xs else None


_LTD = re.compile(r"[\s,]+(?:ltd\.?|limited)\.?$", re.I)
# Send-back of 18 Dec 2026 (point 5, "SKY GOLD AND DIAMONDS" on Sector Rotation's Today): a name the data writes all in capitals reads in title case, as
# the site's one display helper writes it (frontend/src/lib/displayName.ts, task #542): the short forms the market writes in capitals stay so, and
# "of", "and" and "the" inside a name read lower case. ABBREV is that helper's list word for word (tests/test_sector_pages753.py checks they match).
ABBREV = frozenset(("SBI ICICI HDFC UTI IDFC LIC DSP HSBC PGIM PPFAS JM WOC NJ BOI ETF ETFS PSU IT ITI ELSS IDCW FMCG ESG MNC US NRI CPSE PSE BFSI AMC "
                    "ITC NHPC NTPC SRF LNG ONGC GAIL IRCTC NMDC BHEL PI KPR CMS ABB MRF UPL ACC BEL BPCL HPCL IOC IGL MGL NCC RBL HCL TCS AU "
                    "ESAB RHI CG KEI JSW JK SKF ZF TTK EID GE TD T&D IPCA SBFC CSB PB DLF PVR IRB MOIL NBCC SJVN RVNL IRFC HUDCO REC PFC BSE CDSL MCX CAMS HAL BDL GRSE DCB IIFL LG "
                    "MIM BLW KFIN NSE CESC GMR IEX LTIM TVS DOMS PNB IDBI UCO BOB AIA VIP KNR PNC EPL PTC GHCL TTML ZEE NLC MMTC KIMS SAIL INOX ICRA CRISIL NIIT MTAR "
                    "LT BSES CCL GNFC GSFC GSPL KEC NOCIL PCBL RITES SIS TBO IREDA").split())
_SHOUT = re.compile(r"[A-Z]{3}")
_INNER_SMALL = re.compile(r"(?<=\S)(\s+)(Of|And|The)(?=\s)")
_CAP_AFTER = re.compile(r"(^|[-(&./])([a-z])")


def _word_case(w: str) -> str:
    bare = re.sub(r"[().,]", "", w)
    if bare in ABBREV or re.search(r"\d", bare) or not re.search(r"[AEIOUY]", bare):   # a short form, "3M", or a word with no vowel ("KDDL", "TVS")
        return w
    return _CAP_AFTER.sub(lambda m: m.group(1) + m.group(2).upper(), w.lower())


def name_case(n: str) -> str:
    """'SKY GOLD AND DIAMONDS' -> 'Sky Gold and Diamonds', 'HDFC BANK' -> 'HDFC Bank', '3M INDIA' -> '3M India', 'KDDL' stays (one word, and no vowel);
    'Bank Of Maharashtra' -> 'Bank of Maharashtra'. Beyond displayName.ts, a word with a digit or no vowel keeps its capitals, and a one-word name too.
    A name with any lower-case letter is the company's own spelling and keeps it (only an inner Of / And / The is lowered)."""
    if n == n.upper() and _SHOUT.search(n) and " " in n:          # one word in capitals ("KDDL", "IFCI") is a name the market writes so (F-02)
        n = " ".join(_word_case(w) for w in n.split(" "))
    return _INNER_SMALL.sub(lambda m: m.group(1) + m.group(2).lower(), n)
_SPACED_HYPHEN = re.compile(r"(?<=\w) - (?=\w)")


def company_name(raw: Any, symbol: str) -> str:
    """The company's own name as NSE's list of companies writes it (the release carries it for every stock), without "Ltd"/"Limited": "Tourism Finance
    Corporation of India Limited" -> "Tourism Finance Corporation of India", "KDDL Limited" -> "KDDL", "IFCI Limited" -> "IFCI". F-02: the live page
    title-cased tickers ("Kddl", "Ifci", "Nhpc"); a name is never made from a ticker here, and NSE's spaced hyphen is closed up ("Kolte - Patil
    Developers" -> "Kolte-Patil Developers"). No name on file at all: the ticker as it is."""
    n = " ".join(str(raw or "").split())
    n = _LTD.sub("", n).strip()
    n = _SPACED_HYPHEN.sub("-", n)
    return name_case(n) if n else (symbol or "").upper()


def _read(path: Path) -> Optional[Dict[str, Any]]:
    v = sd.read_json(path)
    return v if isinstance(v, dict) else None


def _rows(d: Optional[Dict[str, Any]], key: str = "rows") -> List[Dict[str, Any]]:
    return [r for r in (d or {}).get(key) or [] if isinstance(r, dict)]


def _page(base: Path, slug: Any) -> Optional[Dict[str, Any]]:
    s = str(slug or "")
    return _read(base / "sectors" / f"{s}.json") if sd.SLUG.match(s) else None


def counted_figure(iboard: Dict[str, Any]) -> Optional[int]:
    """D-01: the ONE counted figure for the latest close, everywhere on both pages. The Industries board's `universe.counted_in_groups_with_reading` (the
    stocks of the groups with a reading, which every breadth bar counts), the same figure /api/sectors/breadth answers as `counted` (finlit/breadth.py
    counted_now, the owner's decision of 9 Dec 2026). Not the board's `stocks_counted`: that counts every stock that meets the rules, those of the groups
    too small for a reading included (live 15 Dec 2026: 1,240 against 1,208), so the help text and the header disagreed."""
    u = iboard.get("universe") or {}
    n = u.get("counted_in_groups_with_reading")
    if isinstance(n, int):
        return n
    rows = _rows(iboard)
    return sum(int(r.get("stocks_counted") or 0) for r in rows) if rows else None


def duplicates(groups: Iterable[Tuple[str, Optional[int]]]) -> set:
    """D-02/D-03: the names to drop. `groups` is every (name, counted stocks) the release lists in any place (rows, too small, rotation). A name whose
    spelling differs from another listed name only in letter case or spacing, and that has no counted stock, is a stray duplicate ("CHEMICALS" with 0
    beside "Chemicals"): dropped. When every spelling of a key has 0, the one written as most are kept (the canonical spelling) and the rest dropped."""
    seen: Dict[str, Dict[str, int]] = {}
    for name, n in groups:
        if not name:
            continue
        by = seen.setdefault(" ".join(str(name).split()).casefold(), {})
        by[name] = max(by.get(name, 0), int(n or 0))
    drop = set()
    for by in seen.values():
        if len(by) < 2:
            continue
        zero = [s for s, n in by.items() if n == 0]
        if len(zero) == len(by):          # none counted: keep one spelling (not the capitals one), drop the others
            keep = min(by, key=lambda s: (s.isupper(), s))
            zero = [s for s in zero if s != keep]
        drop.update(zero)
    return drop


def renumber(ranks: Dict[str, Optional[int]]) -> Dict[str, int]:
    """D-03 / D-12: the rotation ranks of the groups kept, renumbered 1..N in the order of the given rank (ties by name), so a dropped duplicate leaves
    no gap and no tie. A group with no rank stays unranked. The 1- and 4-week rank changes stay as the release gives them."""
    have = sorted(((r, k) for k, r in ranks.items() if isinstance(r, int)), key=lambda t: (t[0], t[1]))
    return {k: i + 1 for i, (_, k) in enumerate(have)}


def _flag_tier(lf: Any) -> Any:
    if isinstance(lf, dict):
        return TIER.get(lf.get("tier_code"), "E")
    return "E" if lf else 0


def _peer_code(word: Any) -> str:
    w = str(word or "")
    for k, c in PEER.items():
        if w.startswith(k):
            return c
    return "-"


# ------------------------------------------------------------------------------------------------ the calendar of weekly closes
class Weeks:
    """The weekly closes every row is read at: the last session of each calendar week in the release's history (sector_history.week_ends), the latest
    WEEKS of them. `labels` are those dates as the page shows them (D-06)."""

    def __init__(self, pages: Iterable[Dict[str, Any]], n: int = WEEKS):
        dates = sorted({d for p in pages for d in ((p.get("history") or {}).get("dates") or []) if isinstance(d, str)})
        ends = week_ends(dates)[-n:] if dates else []
        self.dates = [dates[i] for i in ends]
        self.labels = [friday(d) for d in self.dates]

    def series(self, page: Optional[Dict[str, Any]]) -> Tuple[str, List[Optional[int]]]:
        """(one state letter per weekly close, '-' where the group had no reading; the share of its stocks above their medium trend, whole numbers)."""
        h = (page or {}).get("history") or {}
        at = {d: i for i, d in enumerate(h.get("dates") or [])}
        codes, above = h.get("state_code") or [], h.get("above_20") or []
        wk, ri = [], []
        for d in self.dates:
            i = at.get(d)
            c = codes[i] if i is not None and i < len(codes) else None
            v = above[i] if i is not None and i < len(above) else None
            wk.append(STATE.get(c, "-") if isinstance(c, str) else "-")
            x = num(v, None)
            ri.append(None if x is None else int(x + 0.5))
        return "".join(wk), ri


# ------------------------------------------------------------------------------------------------ stocks inside a group
class Stocks:
    """What the release and the database say about each stock, by NSE symbol (the `extra` the route reads; every part may be missing)."""

    def __init__(self, extra: Dict[str, Any], summary: Dict[str, Dict[str, Any]], names: Dict[str, str]):
        self.prism: Dict[str, Any] = extra.get("prism") or {}         # symbol -> {"final", "st", "lt"} (stored Prism report)
        self.peer: Optional[Dict[str, Any]] = extra.get("peer")       # symbol -> 'Leader' | 'In line' | 'Laggard' | None (the weekly record), or None
        self.basic: Optional[Dict[str, Any]] = extra.get("basic")     # symbol -> NSE basic industry (the sub-industry), or None when not read
        self.mcap: Dict[str, Any] = extra.get("mcap") or {}           # symbol -> market value, Rs crore
        self.db_names: Dict[str, str] = extra.get("names") or {}      # symbol -> the company list's name (used only when the release has none)
        self.summary = summary
        self.names = names
        self.d7: Dict[str, str] = {}

    def name(self, sym: str, raw: Any = None) -> str:
        n = company_name(raw or self.names.get(sym) or self.db_names.get(sym), sym)
        self.d7[n] = sym
        return n

    def peer_word(self, sym: str, s: Dict[str, Any]) -> Any:
        if self.peer is not None and sym in self.peer:
            return self.peer.get(sym)
        return s.get("peer_label") if s.get("peer_label") is not None else (self.summary.get(sym) or {}).get("peer_label")

    def size(self, sym: str) -> Optional[str]:
        from .sizes import size_of
        return SIZE.get(size_of(self.mcap.get(sym)) or "")

    def scores(self, sym: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
        """(Prism Fundamental 0..100, short-term and long-term technical -100..+100). Technicals from the release's summary line (the nightly scores),
        else the stored Prism report's; Prism Fundamental only from a rated stored report."""
        p = self.prism.get(sym) or {}
        line = self.summary.get(sym) or {}
        st = line.get("st") if num(line.get("st"), None) is not None else p.get("st")
        lt = line.get("lt") if num(line.get("lt"), None) is not None else p.get("lt")
        return whole(p.get("final")), whole(st), whole(lt)

    def ret(self, s: Dict[str, Any]) -> Optional[float]:
        return num(s.get("return_6m_pct"))


def _ranked(stocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Best 6-month return first; a stock with no return goes last (D-08), ties by the release's own 6-month rank."""
    return sorted(stocks, key=lambda s: (num(s.get("return_6m_pct")) is None, -(num(s.get("return_6m_pct")) or 0.0), s.get("rank_6m") or 10 ** 6))


def panel(page: Dict[str, Any], st: Stocks, scores: bool) -> Dict[str, Any]:
    """An opened row's stock panel (D5 for a sector, D6 for an industry): the counted stocks by 6-month return, the middle stock, the sub-industries
    with 5 or more stocks, how many smaller ones there are, the stocks with no NSE sub-industry yet. `scores` adds Prism and the technicals (D5)."""
    stocks = [s for s in page.get("stocks") or [] if isinstance(s, dict) and s.get("symbol")]
    order = _ranked(stocks)
    n = len(order)

    def row(s: Dict[str, Any]) -> list:
        sym = str(s["symbol"]).upper()
        r = [st.name(sym, s.get("name")), st.ret(s), st.size(sym), s.get("quarter") if isinstance(s.get("quarter"), int) else None,
             _peer_code(st.peer_word(sym, s)), _flag_tier(s.get("leader_flag"))]
        return r + list(st.scores(sym)) if scores else r

    top = [row(s) for s in order[:FX_TOP]]
    bot = [row(s) for s in (order[max(FX_TOP, n - FX_BOT):] if n <= FX_TOP + FX_BOT else order[-FX_BOT:])]
    med = _med([v for v in (st.ret(s) for s in stocks) if v is not None])
    subs: Dict[str, List[Dict[str, Any]]] = {}
    none: List[list] = []
    if st.basic is not None:                                  # the sub-industries are known only when the classification was read
        for s in order:
            sym = str(s["symbol"]).upper()
            b = st.basic.get(sym)
            if b:
                subs.setdefault(str(b), []).append(s)
            else:
                none.append([st.name(sym, s.get("name")), st.ret(s)])
    read, small = [], [0, 0]
    for b, ss in subs.items():
        if len(ss) < SUB_MIN:
            small[0] += 1
            small[1] += len(ss)
            continue
        rets = [(st.ret(s), s) for s in ss if st.ret(s) is not None]
        best = max(rets, key=lambda t: t[0]) if rets else (None, None)
        worst = min(rets, key=lambda t: t[0]) if rets else (None, None)
        nm = lambda s: st.name(str(s["symbol"]).upper(), s.get("name")) if s else None     # noqa: E731
        read.append([b, len(ss), _med([r for r, _ in rets]), sum(1 for s in ss if s.get("quarter") == 1),
                     nm(best[1]), best[0], nm(worst[1]), worst[0]])
    read.sort(key=lambda x: (x[2] is None, -(x[2] or 0.0), x[0]))
    return {"med": med, "n": n, "top": top, "bot": bot, "sub": read, "small": small, "none": none, "noneN": len(none)}


# ------------------------------------------------------------------------------------------------ the model
def _rot_by_slug(m: Optional[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {str(r.get("slug")): r for r in _rows(m) if r.get("slug")}


def _rot(row: Dict[str, Any], rmap: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """A group's rotation figures: its row of the rotation map (corner, previous corner, since, best and worst rank, tail), else the short block the
    board row carries."""
    return rmap.get(str(row.get("slug"))) or row.get("rotation") or {}


def _quarter_words(q: Optional[Dict[str, Any]]) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """(q 'Jul to Sep 2026', fq 'Q2 FY27', META.quarter 'Jul–Sep 2026 (Q2 FY27)', META.quarterMonths 'Jul–Sep 2026') from results.quarter_info."""
    if not q or not q.get("label"):
        return None, None, None, None
    months = str(q["label"]).replace(" to ", "\u2013")
    fq = q.get("fiscal")
    return q["label"], fq, (f"{months} ({fq})" if fq else months), months


def _breadth(b: Optional[Dict[str, Any]], counted: Optional[int], last: Optional[str], iboard: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[float]]:
    """D3.breadth and META.market.monthAgoPct from /api/sectors/breadth's payload (finlit/breadth.py: the counts of the nightly breadth job).
    days: one row per weekly close of the year [date, counted, above 20-day, above 50-day, above 200-day, with 200 sessions, rose, fell, new 1-year
    highs, new 1-year lows]; sizes: [band, counted, above 20-day, above 50-day, above 200-day, with 200 sessions, rose, new highs, new lows]."""
    if not b or not b.get("days"):
        # Before the first breadth count: the latest close only, from the release's own groups (the same stocks the breadth job counts). The 200-day
        # figures and the day's moves are not in the release: null.
        rows = _rows(iboard)
        a = lambda k: sum(int(round(int(r.get("stocks_counted") or 0) * (num((r.get("breadth") or {}).get(k)) or 0) / 100)) for r in rows)   # noqa: E731
        day = [last, counted, a("above_20"), a("above_50"), None, None, None, None, None, None] if last and rows else None
        return {"asof": last, "counted": counted, "month_ago": None, "days": [day] if day else [], "sizes": []}, None
    days = [d for d in b["days"] if isinstance(d, dict) and d.get("d")]
    ends = week_ends([d["d"] for d in days])
    cols = ("n", "a20", "a50", "a200", "n200", "rose", "fell", "hi52", "lo52")
    out_days = [[friday(days[i]["d"])] + [days[i].get(k) for k in cols] for i in ends]
    sizes = [[s.get("band")] + [s.get(k) for k in ("n", "a20", "a50", "a200", "n200", "rose", "hi52", "lo52")] for s in b.get("sizes") or [] if isinstance(s, dict)]
    ago = None
    ma = b.get("month_ago")
    hit = next((d for d in days if d["d"] == ma), None) if ma else None
    if hit and hit.get("n"):
        ago = round(100.0 * (hit.get("a20") or 0) / hit["n"], 1)
    # D-01: `counted` is the one figure (counted_figure), the same the breadth route answers; the days keep the counts the breadth job measured
    return {"asof": b.get("as_of") or last, "counted": counted, "month_ago": ma, "days": out_days, "sizes": sizes}, ago


def build(rel: Optional[Path], extra: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The whole model of both pages from one release folder; None when the release has no Sectors view or no Industries board.

    `extra` holds what only the database knows, each part optional (the route reads them; finlit/sector_api.py `_pages_extra`):
      breadth  /api/sectors/breadth's payload (finlit/breadth.payload)     results  {"quarter": results.quarter_info, "industries": result_verdicts.industries}
      prism    {symbol: {"final", "st", "lt"}}                             peer     {symbol: 'Leader'|'In line'|'Laggard'|None} (the weekly record)
      basic    {symbol: NSE basic industry}                                mcap     {symbol: market value, Rs crore}
      names    {symbol: the company list's name}                           listed   {sector name: listed stocks} for the sectors too small for a reading
    """
    if rel is None:
        return None
    extra = extra or {}
    lvl = rel / sd.LEVELS_DIR
    sboard, iboard = _read(lvl / "sectors" / "_board.json"), _read(rel / "sectors" / "_board.json")
    if not sboard or not iboard:
        return None
    smap, imap = _rot_by_slug(_read(lvl / "rotation" / "_map.json")), _rot_by_slug(_read(rel / "rotation" / "_map.json"))
    summary = {str(x.get("symbol")).upper(): x for x in ((_read(rel / "_summary.json") or {}).get("stocks") or []) if isinstance(x, dict) and x.get("symbol") and not x.get("error")}

    # ---- D-02/D-03: stray duplicate sectors (and industries) out of every list
    srows_all, stoo_all = _rows(sboard), _rows(sboard, "too_few_stocks")
    sdrop = duplicates([(r.get("name"), r.get("stocks_counted")) for r in srows_all + stoo_all]
                       + [(r.get("name"), r.get("stocks_counted")) for r in smap.values()])
    srows = [r for r in srows_all if r.get("name") not in sdrop and sd.SLUG.match(str(r.get("slug") or ""))]
    stoo = [r for r in stoo_all if r.get("name") not in sdrop]
    irows_all, itoo_all = _rows(iboard), _rows(iboard, "too_few_stocks")
    idrop = duplicates([(r.get("name"), r.get("stocks_counted")) for r in irows_all + itoo_all] + [(r.get("name"), r.get("stocks_counted")) for r in imap.values()])
    irows = [r for r in irows_all if r.get("name") not in idrop and sd.SLUG.match(str(r.get("slug") or ""))]
    itoo = [r for r in itoo_all if r.get("name") not in idrop]

    spages = {r["slug"]: _page(lvl, r["slug"]) or {} for r in srows}
    ipages = {r["slug"]: _page(rel, r["slug"]) or {} for r in irows}
    names: Dict[str, str] = {}
    for p in list(spages.values()) + list(ipages.values()):
        for s in (p.get("stocks") or []) + (p.get("not_counted") or []):
            if isinstance(s, dict) and s.get("symbol") and s.get("name"):
                names.setdefault(str(s["symbol"]).upper(), s["name"])
    st = Stocks(extra, summary, names)
    weeks = Weeks(list(spages.values()) + list(ipages.values()))
    counted = counted_figure(iboard)
    last = str(sboard.get("date") or iboard.get("date") or "")[:10] or None

    # ---- the sector order: the board's own (state group, then the share above the longer trend); its position is secIdx everywhere
    sec_idx = {name_key(r["name"]): i for i, r in enumerate(srows)}
    srank = renumber({r["slug"]: _rot(r, smap).get("rank") for r in srows})
    irank = renumber({r["slug"]: _rot(r, imap).get("rank") for r in irows})
    tail_dates: List[str] = []
    for r in srows:
        t = [x.get("date") for x in (_rot(r, smap).get("tail") or []) if isinstance(x, dict)]
        if len(t) > len(tail_dates):
            tail_dates = t
    tail_dates = [friday(d) for d in tail_dates[-TAIL:]]

    def common(r: Dict[str, Any], page: Dict[str, Any]) -> list:
        b = r.get("breadth") or {}
        t = r.get("last_thrust") or {}
        return [STATE.get(r.get("state_code") or "", "N"), r.get("stocks_counted"), r.get("stocks_listed"), num(b.get("above_9")), num(b.get("above_20")),
                num(b.get("above_50")), num(r.get("index_vs_52w_high")), t.get("sessions_ago"), t.get("type")]

    sec_rows, sub, top, top_peer, d5 = [], {}, {}, [], []
    for i, r in enumerate(srows):
        page = spages[r["slug"]]
        ro = _rot(r, smap)
        wk, ri = weeks.series(page)
        tail = [[num(x.get("strength")), num(x.get("change"))] for x in (ro.get("tail") or []) if isinstance(x, dict)][-TAIL:]
        hl = num(r.get("higher_low_share"))
        inds = [display(x) for x in r.get("industries") or []]
        name = display(r["name"])
        sec_rows.append([name, r["slug"], display(r.get("sector") or r["name"]), *common(r, page), (r.get("last_thrust") or {}).get("date"), hl, wk, ri,
                         BOX.get(ro.get("corner") or ""), BOX.get(ro.get("previous_corner") or ""), friday(ro.get("corner_since")), ro.get("weeks_in_corner"),
                         srank.get(r["slug"]), ro.get("rank_change_1w"), ro.get("rank_change_4w"), ro.get("rank_best_26w"), ro.get("rank_worst_26w"),
                         num(ro.get("strength_pts")), num(ro.get("change_pts")), tail, "|".join(x for x in inds if x)])
        # D3.sub: its industries with their counted stocks, largest first
        canon = {name_key(x): x for x in inds if x}
        stocks = [s for s in page.get("stocks") or [] if isinstance(s, dict) and s.get("symbol")]
        per: Dict[str, int] = {}
        for s in stocks:
            k = canon.get(name_key(s.get("industry")), display(s.get("industry")) or "")
            per[k] = per.get(k, 0) + 1
        ind_list = sorted(([k, n] for k, n in per.items() if k), key=lambda x: (-x[1], x[0]))
        listed, cnt = r.get("stocks_listed"), r.get("stocks_counted")
        # [industries, counted, listed stocks left out, sentence]: the page writes its own sentences from its numbers (pack 04 §12, D-15), so none is sent
        sub[str(i)] = [ind_list, cnt, (listed - cnt) if isinstance(listed, int) and isinstance(cnt, int) else None, None]
        # D2.top: its 12 strongest stocks over 6 months [name, its industry's index in D3.sub, 6-month return, the release's own peer label (first
        # letter, kept for the shape: the page reads D4.topPeer), size, Prism Fundamental, short-term, long-term]
        pos = {x[0]: k for k, x in enumerate(ind_list)}
        rows_t, peers_t = [], []
        for s in _ranked(stocks)[:TOP_N]:
            sym = str(s["symbol"]).upper()
            own = s.get("peer_label") or (summary.get(sym) or {}).get("peer_label")
            rows_t.append([st.name(sym, s.get("name")), pos.get(canon.get(name_key(s.get("industry")), display(s.get("industry")) or "")), st.ret(s),
                           (str(own)[:1] if own else ""), st.size(sym), *st.scores(sym)])
            peers_t.append(_peer_code(st.peer_word(sym, s)))
        top[str(i)] = rows_t
        top_peer.append("".join(peers_t))
        d5.append(panel(page, st, scores=True))

    # ---- standout stocks of the Sectors view [name, secIdx, tier, sessions ago], latest first
    flags = []
    for f in _rows(sboard, "leader_flags"):
        i = sec_idx.get(name_key(f.get("group")))
        if i is None or not f.get("symbol"):
            continue
        sym = str(f["symbol"]).upper()
        flags.append([st.name(sym, f.get("name")), i, TIER.get(f.get("tier_code"), "E"), f.get("sessions_ago")])
    flags.sort(key=lambda x: (x[3] if isinstance(x[3], int) else 10 ** 6))

    # ---- the market's mood: sectors per state at each weekly close [date, D, U, R, L, B, N]
    mood = []
    for k, lbl in enumerate(weeks.labels):
        letters = [row[14][k] for row in sec_rows if k < len(row[14])]
        mood.append([lbl] + [letters.count(c) for c in "DURLBN"])

    # ---- industries: D3.ind.rows and D6
    sec_name = {name_key(r["name"]): display(r["name"]) for r in srows + stoo}
    ind_rows, d6 = [], []
    iflags: Dict[str, List[list]] = {}
    for f in _rows(iboard, "leader_flags"):
        if f.get("symbol") and f.get("group_slug"):
            sym = str(f["symbol"]).upper()
            iflags.setdefault(str(f["group_slug"]), []).append([st.name(sym, f.get("name")), TIER.get(f.get("tier_code"), "E"), f.get("sessions_ago")])
    for r in irows:
        page = ipages[r["slug"]]
        ro = _rot(r, imap)
        wk, _ri = weeks.series(page)
        ind_rows.append([display(r["name"]), r["slug"], sec_name.get(name_key(r.get("sector")), display(r.get("sector"))), *common(r, page), wk,
                         BOX.get(ro.get("corner") or ""), ro.get("weeks_in_corner"), irank.get(r["slug"]), ro.get("rank_change_4w"),
                         num(ro.get("strength_pts")), num(ro.get("change_pts"))])
        p = panel(page, st, scores=False)
        d6.append([r["slug"], display(r["name"]), p["n"], p["med"], p["top"], p["bot"], p["sub"], p["small"], p["none"],
                   sorted(iflags.get(r["slug"], []), key=lambda x: (x[2] if isinstance(x[2], int) else 10 ** 6))])

    # ---- results: the latest quarter by industry [industry, companies with figures, typical revenue and profit growth, vs the market]
    res = extra.get("results") or {}
    q, fq, quarter, months = _quarter_words(res.get("quarter"))
    inds = [x for x in res.get("industries") or [] if isinstance(x, dict) and x.get("name") and (x.get("withNumbers") or 0) > 0]
    mkt = (inds[0].get("market") or {}) if inds else {}
    results = {"q": q, "fq": fq, "mkt": [num(mkt.get("medianRevenueYoY")), num(mkt.get("medianProfitYoY"))],
               "ind": [[display(x["name"]), x.get("withNumbers"), num(x.get("medianRevenueYoY")), num(x.get("medianProfitYoY")), VS.get(x.get("vsMarket") or "")]
                       for x in inds]}

    breadth, month_ago_pct = _breadth(extra.get("breadth"), counted, last, iboard)
    m = sboard.get("market") or iboard.get("market") or {}
    listed_small = {name_key(k): v for k, v in (extra.get("listed") or {}).items()}
    return {
        "v": VERSION,
        "D1": {"sectors": {"rows": sec_rows, "extra": [], "tooFew": [[display(r.get("name")), r.get("stocks_counted")] for r in stoo],
                           "counted": counted, "ranked": len(srank), "weeks": weeks.labels, "tailDates": tail_dates},
               "mood": mood, "results": results, "flags": flags, "wl": []},
        "D2": {"pf": [], "top": top},
        "D3": {"sub": sub, "ind": {"rows": ind_rows, "tooFew": [[display(r.get("name")), r.get("stocks_counted")] for r in itoo], "ranked": len(irank)},
               "breadth": breadth},
        "D4": {"pfPeer": [], "wlPeer": [], "topPeer": top_peer},
        "D5": d5,
        "D6": d6,
        "D7": dict(sorted(st.d7.items(), key=lambda kv: kv[0].lower())),
        "META": {"last": last,
                 "market": {"nifty": num(m.get("nifty50"), 2), "avg": num(m.get("nifty50_200d_average"), 2), "pct": num(m.get("pct_vs_200d")),
                            "date": str(m.get("date"))[:10] if m.get("date") else None, "monthAgoPct": month_ago_pct},
                 "tooFew": [[display(r.get("name")), r.get("stocks_counted"), listed_small.get(name_key(r.get("name")))] for r in stoo],
                 "quarter": quarter, "quarterMonths": months,
                 # send-back of 18 Dec 2026: the database parts that could not be read for this model (the route reads them again a minute later);
                 # with "prism" here a company with no score says "Prism not loaded", not "Not rated"
                 "notRead": [k for k in (extra.get("notRead") or []) if isinstance(k, str)]},
    }


def symbols(rel: Optional[Path]) -> List[str]:
    """Every NSE symbol the model can name (the counted stocks of every sector and industry page, and the standout stocks): the route reads their
    scores, peer labels, sub-industries and sizes from the database in one go."""
    if rel is None:
        return []
    out = set()
    for base in (rel / sd.LEVELS_DIR, rel):
        board = _read(base / "sectors" / "_board.json") or {}
        for f in _rows(board, "leader_flags"):
            if f.get("symbol"):
                out.add(str(f["symbol"]).upper())
        for r in _rows(board):
            for s in (_page(base, r.get("slug")) or {}).get("stocks") or []:
                if isinstance(s, dict) and s.get("symbol"):
                    out.add(str(s["symbol"]).upper())
    return sorted(out)


# ------------------------------------------------------------------------------------------------ the member's shares
def lookup(rel: Optional[Path], model: Dict[str, Any]) -> Dict[str, Any]:
    """What GET /api/sectors/pages/holdings needs, worked out once per model: each symbol's company name and sector (from the release's sector pages,
    counted and not counted), and the sector index of every sector name (the D1 order)."""
    idx = {name_key(r[0]): i for i, r in enumerate(model["D1"]["sectors"]["rows"])}
    sym_sec: Dict[str, str] = {}
    names: Dict[str, str] = {}
    own_peer: Dict[str, Any] = {}
    if rel is not None:
        for base, sector_level in ((rel / sd.LEVELS_DIR, True), (rel, False)):
            board = _read(base / "sectors" / "_board.json") or {}
            for r in _rows(board):
                page = _page(base, r.get("slug")) or {}
                for s in (page.get("stocks") or []) + (page.get("not_counted") or []):
                    if not isinstance(s, dict) or not s.get("symbol"):
                        continue
                    sym = str(s["symbol"]).upper()
                    if s.get("name"):
                        names.setdefault(sym, s["name"])
                    if sector_level:
                        sym_sec.setdefault(sym, r.get("name"))
                    if s.get("peer_label") is not None:
                        own_peer.setdefault(sym, s.get("peer_label"))
    return {"idx": idx, "sym_sec": sym_sec, "names": names, "peer": own_peer}


def who(syms: List[str], look: Dict[str, Any], classes: Dict[str, Tuple[Any, Any]], db_names: Dict[str, str], peer: Optional[Dict[str, Any]]) -> Dict[str, list]:
    """{SYMBOL: [display company name, secIdx or null, peer code]} for the member's shares. The sector is the stock's NSE sector (the release's sector page
    it is listed on, else NSE's classification file); null when it has none or its sector is too small for a reading. Peer code 'A' Leader, 'I' In line,
    'G' Laggard, '-' no label: the weekly record's label (the one the company report shows), else the release's own."""
    out: Dict[str, list] = {}
    for sym in syms:
        sec = look["sym_sec"].get(sym) or (classes.get(sym) or (None, None))[1]
        i = look["idx"].get(name_key(sec)) if sec else None
        word = peer.get(sym) if peer is not None and sym in peer else look["peer"].get(sym)
        out[sym] = [company_name(look["names"].get(sym) or db_names.get(sym), sym), i, _peer_code(word)]
    return out
