"""Whose borrowings fell (or rose) the most across an index (B3, 26 Dec 2026; the coordinator's queue, from WRITER's check of the owner's 35
questions: Q15, "Which Nifty 50 companies cut debt the most in the last three years?", which nothing answered).

One query reads, for every member of the index FinLit keeps today, its stored yearly balance sheet (the "financials" section, consolidated where
stored, else standalone; only the balance-sheet part is taken out inside Postgres) with its NSE industry: no per-company read, no job, no cache,
and a statement time limit (the honest "not available just now" line when it runs over).

Rules, as the coordinator set them:
- Debt is total borrowings (normalize/statements._debt: loans, bonds and debentures, subordinated debt; lease liabilities are not in it); net debt
  (borrowings less cash) is a second column when cash is held for both years.
- Start and finish come from the same statement and are N full years apart (N = 1 to 5, three when not said); the finish is the latest year most
  members hold. A company with a different year end (Dec, Jun) is compared with its own year N earlier, its year end printed; one whose year end
  changed, or that lacks either year, is named as left out, never ranked.
- A borrowings line in one year but not the other is not ranked, and is named apart ("lists no borrowings for FY26 (₹X Cr in FY23)"); none in
  either year counts as compared, with no debt in both.
- Banks, NBFCs and insurers (NSE's industries Banks, Finance, Insurance) are left out, with the reason in one line, named when 15 or fewer.
- A change above 90%, or total assets that moved by more than half, gets a mark: "check the filing: a demerger or a changed basis can do this".
- Line 1 answers: the company with the largest change in rupees, from what to what, how many were compared, and the balance sheets' date. Then the
  top ten that really moved that way (fewer said as fewer), one line on the largest move the other way, and what it means: a fall can come from
  repayment or a demerger; FinLit does not hold the cause. Never "better", "safer" or "stronger".
Pure helpers tested in tests/test_debt_change_q15.py.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..report_format import day_text
from . import answershape as A
from . import phrase as F

log = logging.getLogger("finlit.ask.debtcard")

DEBT = re.compile(r"\b(?:debt|debts|borrowings?|loans?|leverage)\b", re.I)
FELL = re.compile(r"\b(?:cut|cuts|cutting|reduced?|reduces|reducing|reduction|lowered|lower(?:ed)? (?:their|its)|fell|fall(?:en|s)?|dropped|paid (?:down|off)|"
                  r"repaid|deleverag\w*|decreas\w*|brought down|shed|shrank|slashed|kam (?:kiya|kiye|kar\w*|hua|hue))\b", re.I)
ROSE = re.compile(r"\b(?:rose|rise|risen|rises|rising|increas\w*|added|raised|took on|taken on|grew|grown|piled up|jumped|went up)\b", re.I)
MOST = re.compile(r"\b(?:most|biggest|largest|highest|top|maximum|which|whose|who|sabse|kis|kaun)\b", re.I)
# The coordinator's read (26 Dec 2026): bad debts, debt news and debt funds are not borrowings; a price move after news is a price question;
# a negation ("did not cut") is not this card; a period other than 1 to 5 full years ("this year", "in 10 years") is never answered with 3.
NOT_DEBT = re.compile(r"\bbad debts?\b|\bdebt (?:news|funds?|mutual funds?|markets?|recovery|collection)\b|\b(?:stocks?|shares?|prices?)\s+"
                      r"(?:fell|rose|dropped|gained|jumped|slid|crashed)\b|\b(?:not|never|didn't|did not|haven't|have not|hasn't|has not|failed to)\b", re.I)
# the question's spaces are collapsed first (asks_debt_change), so plain single spaces and bounded words, no whitespace quantifiers
PERIODISH = re.compile(r"\b(?:this|last|past|previous|in|over|within) (?:the )?(?:(?:\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|a|few) )?"
                       r"(?:years?|months?|quarters?|decades?)\b|\bthis year\b|\bytd\b|\bsince \w{1,20}\b|\bdecade\b", re.I)
NOT_THIS = re.compile(r"\b(?:should|buy|sell|will|forecast\w*|next year|target|my portfolio|ratio|to equity|per share)\b", re.I)
# A lender's loans are the other side of its balance sheet (the coordinator, 26 Dec 2026): "Which Nifty 500 banks' loans grew the most?" asks a
# loan book, not borrowings, and is not this card.
LENDING = re.compile(r"\b(?:banks?|banking|nbfcs?|lenders?|lending|loan books?|gross loans|advances|home loans?|gold loans?|housing finance|"
                     r"microfinance|deposits?|credit growth)\b", re.I)
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "a": 1}
SPAN = re.compile(r"\b(?:(?:last|past|previous|pichhle|pichle)\s+(one|two|three|four|five|[1-5])\s+(?:financial\s+|fiscal\s+)?(?:years?|saal)|(one|two|three|four|five|[1-5])[- ]years?|"
                  r"(?:last|past|previous)\s+(year)|(?:in|over)\s+(a)\s+year)\b", re.I)
DEFAULT_YEARS = 3
LENDERS = {"Banks": "bank", "Finance": "NBFC", "Insurance": "insurer"}
TOP = 10
NAMED = 15
BIG_PCT = 90.0
ASSETS_MOVED = 0.5
TIMEOUT_MS = 4000
MARK = "†"

# One query: the members, their names and NSE industry, and the balance-sheet part of one stored "financials" section each (consolidated first).
# The statement is chosen first (a key lookup), and only that one stored section is parsed: one JSON per member, each parsed and dropped in turn
# inside Postgres, and only its balance-sheet part (about 1 KB) sent back.
SQL = ("SELECT m.symbol, c.name, cc.industry, st.statement, (s.body::jsonb) #> '{yearly,bs}' AS bs FROM index_members m "
       "LEFT JOIN companies c ON c.symbol = m.symbol LEFT JOIN company_classification cc ON cc.symbol = m.symbol "
       "LEFT JOIN LATERAL (SELECT x.statement FROM snapshots x WHERE x.section = 'financials' AND x.symbol = m.symbol "
       "ORDER BY (x.statement = 'consolidated') DESC LIMIT 1) st ON true "
       "LEFT JOIN snapshots s ON s.symbol = m.symbol AND s.statement = st.statement AND s.section = 'financials' "
       "WHERE m.index_code = $1 ORDER BY m.symbol")


def asks_debt_change(question: str) -> Optional[Tuple[str, str, int, str]]:
    """(index code, index label, years, "fell" or "rose") for a question asking whose debt fell or rose the most across an index FinLit keeps;
    None otherwise. Pure: tested."""
    from .ladder import _index_names
    from ..screener.catalog import INDEX_LISTS
    q = " ".join((question or "")[:300].split())
    if not q or not DEBT.search(q) or not MOST.search(q) or NOT_THIS.search(q) or NOT_DEBT.search(q):
        return None
    if F.reversed_rank(q) or F.how_calculated(q):
        return None                          # "cut debt the least" is never answered with those that cut it the most (the coordinator, 26 Dec 2026)
    if LENDING.search(re.sub(r"\bnifty\s+(?:bank|private bank|psu bank|financial services)\b|\bbank\s+nifty\b", " ", q, flags=re.I)):
        return None
    fell, rose = FELL.search(q), ROSE.search(q)
    if not fell and not rose:
        return None
    way = "fell" if fell and (not rose or fell.start() <= rose.start()) else "rose"
    if F.mine(q) or F.abroad(q) or F.fund(q) or set(F.measures(q)) - {"debt"}:
        return None                          # the member's own, another country, a fund, or another measure: net debt, debt to equity, working capital
    codes = list(dict.fromkeys(c for rx, c in _index_names() for m in [rx.search(q)] if m and not any(
        m.start() >= o.start() and m.end() <= o.end() and len(o.group(0)) > len(m.group(0)) for rx2, _c in _index_names() for o in [rx2.search(q)] if o)))
    if len(codes) != 1:
        return None                          # no index, or two ("Nifty 50 and Nifty Next 50"): never one of them silently
    code = codes[0]
    m = SPAN.search(q)
    if not m and PERIODISH.search(q):
        return None                          # a period it cannot read as 1 to 5 full years: never silently three
    years = DEFAULT_YEARS
    if m:
        w = next(g for g in m.groups() if g)
        years = 1 if w.lower() in ("year", "a") else int(w) if w.isdigit() else WORDS[w.lower()]
    return code, INDEX_LISTS[code][0], years, way


def _label(n: int) -> str:
    return f"FY{n % 100:02d}"


def _fy(p: Any) -> Optional[int]:
    m = re.fullmatch(r"FY(\d{2})", str(p or ""))
    return int(m.group(1)) if m else None


def _cr(v: float) -> str:
    return f"₹{v:,.0f} Cr" if v >= 0 else f"−₹{-v:,.0f} Cr"


def _end(s: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def _names(items: Sequence[str]) -> str:
    return ", ".join(items)


def compare(rows: Sequence[Dict[str, Any]], years: int) -> Dict[str, Any]:
    """Every member sorted into compared (with the change), left out (lenders, a year missing, a changed year end) or apart (borrowings in one
    year only). Pure: tested."""
    lenders: List[str] = []
    missing: List[str] = []
    changed_end: List[str] = []
    unknown: List[str] = []
    apart: List[str] = []
    none_both: List[str] = []
    moved: List[Dict[str, Any]] = []
    latest = Counter()
    sheets = {}
    for r in rows:
        name = str(r.get("name") or r.get("symbol"))
        if r.get("industry") in LENDERS:
            lenders.append(name)
            continue
        if not r.get("industry"):                # an unclassified NBFC must never be ranked as an ordinary borrower
            unknown.append(name)
            continue
        bs = r.get("bs") if isinstance(r.get("bs"), dict) else None
        per = [p for p in (bs or {}).get("periods") or []]
        nums = [n for n in map(_fy, per) if n is not None]
        if nums:
            latest[max(nums)] += 1
        sheets[r.get("symbol")] = (r, name, bs)
    finish = latest.most_common(1)[0][0] if latest else None
    for sym, (r, name, bs) in sheets.items():
        if finish is None or not bs:
            missing.append(f"{name} (no balance sheet held)")
            continue
        per = list(bs.get("periods") or [])
        ends = list(bs.get("periodEnds") or [])
        rws = bs.get("rows") or {}
        f_lab, s_lab = _label(finish), _label(finish - years)
        if f_lab not in per or s_lab not in per:
            gone = [x for x in (s_lab, f_lab) if x not in per]
            missing.append(f"{name} ({' and '.join(gone)} not held)")
            continue
        i0, i1 = per.index(s_lab), per.index(f_lab)
        e0 = _end(ends[i0]) if i0 < len(ends) else None
        e1 = _end(ends[i1]) if i1 < len(ends) else None
        if not e0 or not e1 or e0.month != e1.month or abs((e1 - e0).days - 365.25 * years) > 20:
            why = ("not held" if not e0 or not e1 else f"moved from {e0:%b} to {e1:%b}" if e0.month != e1.month
                   else f"{e0:%d %b %Y} to {e1:%d %b %Y} is not {years} year{'s' if years != 1 else ''}")
            changed_end.append(f"{name} (year end {why})")
            continue

        def at(key: str, i: int) -> Optional[float]:
            vals = rws.get(key) or []
            v = vals[i] if i < len(vals) else None
            return float(v) if isinstance(v, (int, float)) else None
        b0, b1 = at("borrowings", i0), at("borrowings", i1)
        if b0 is None and b1 is None:
            none_both.append(name)
            continue
        if b0 is None or b1 is None:
            have, lab_have, lab_none = (b0, s_lab, f_lab) if b1 is None else (b1, f_lab, s_lab)
            apart.append(f"{name} lists no borrowings for {lab_none} ({_cr(have)} in {lab_have})")
            continue
        c0, c1 = at("cash", i0), at("cash", i1)
        t0, t1 = at("total_assets", i0), at("total_assets", i1)
        pct = (b1 - b0) / b0 * 100 if b0 > 0 else None
        mark = (pct is not None and abs(pct) > BIG_PCT) or (t0 is not None and t1 is not None and t0 > 0 and abs(t1 - t0) / t0 > ASSETS_MOVED)
        moved.append({"symbol": sym, "name": name, "statement": r.get("statement") or "", "b0": b0, "b1": b1, "change": b1 - b0, "pct": pct,
                      "nd0": b0 - c0 if c0 is not None else None, "nd1": b1 - c1 if c1 is not None else None, "end": e1, "start_end": e0,
                      "mark": mark})
    return {"finish": finish, "lenders": lenders, "unknown": unknown, "missing": missing, "changed_end": changed_end, "apart": apart,
            "none_both": none_both, "moved": moved}


def card_parts(label: str, total: int, years: int, way: str, got: Dict[str, Any], gloss: Optional[Dict[str, Dict[str, Any]]] = None) -> A.Parts:
    """The card's parts from compare()'s result. Pure: tested."""
    gloss = gloss or {}
    finish = got["finish"]
    s_lab, f_lab = _label(finish - years), _label(finish)
    moved = got["moved"]
    compared = len(moved) + len(got["none_both"])
    down = sorted([m for m in moved if m["change"] < 0], key=lambda m: m["change"])
    up = sorted([m for m in moved if m["change"] > 0], key=lambda m: -m["change"])
    ranked, other = (down, up) if way == "fell" else (up, down)
    # "fell" and "rose", never "cut" or "raised": a fall can come from a demerger, and the cause is not held (the coordinator, 26 Dec 2026)
    verb, other_verb = ("fell", "rose") if way == "fell" else ("rose", "fell")
    ends = Counter(m["end"] for m in moved)
    when = ends.most_common(1)[0][0] if ends else None
    src = f"[FinLit company reports, balance sheets{f' to {day_text(when)}' if when else ''}]"
    of = f"Of the {total} companies in the {label} today, FinLit compared {compared}"
    span = f"over {years} year{'s' if years != 1 else ''}, {s_lab} to {f_lab}"
    if ranked:
        t = ranked[0]
        lead = (f"{of}: {t['name']}'s total borrowings {verb} the most {span}, by {_cr(abs(t['change']))}, from {_cr(t['b0'])} ({s_lab}) "
                f"to {_cr(t['b1'])} ({f_lab})" + (" (marked: check the filing: a demerger or a changed basis can do this)" if t["mark"] else "")
                + f". {src}")
    else:
        lead = f"{of}: no company's total borrowings {verb} {span}. {src}"
    points: List[str] = []
    if got["lenders"]:
        n = len(got["lenders"])
        why = "borrowing is the raw material of their business, so their debt is not compared this way"
        points.append(f"Left out: {_names(got['lenders'])} (banks, NBFCs and insurers: {why})." if n <= NAMED
                      else f"Left out: {n} banks, NBFCs and insurers ({why}).")
    for key, head in (("unknown", "Not compared, industry not held (so a lender cannot be told apart)"), ("missing", "Not compared, a year not held"),
                      ("changed_end", "Not compared, the year end changed")):
        items = got[key]
        if items:
            points.append(f"{head}: {_names(items)}." if len(items) <= NAMED else f"{head}: {len(items)} companies.")
    if got["apart"]:
        points.append("Not ranked: " + ("; ".join(got["apart"]) if len(got["apart"]) <= NAMED else f"{len(got['apart'])} companies list borrowings "
                                        "in one of the two years only") + ".")
    if got["none_both"]:
        n = len(got["none_both"])
        points.append(f"No borrowings in either year: {_names(got['none_both']) if n <= NAMED else f'{n} companies'} (counted as compared).")
    if other:
        o = other[0]
        points.append(f"{other_verb.capitalize()} the most: {o['name']}'s total borrowings, by {_cr(abs(o['change']))}, from {_cr(o['b0'])} ({s_lab}) to "
                      f"{_cr(o['b1'])} ({f_lab}). {src}")
    table: List[str] = []
    if ranked:
        shown = ranked[:TOP]
        with_nd = any(m["nd0"] is not None and m["nd1"] is not None for m in shown)
        odd = any(m["end"].month != 3 for m in shown)
        word = "fell" if way == "fell" else "rose"
        table.append(f"The {len(shown)} whose total borrowings {word} the most in rupees"
                     + (f" (only {len(ranked)} {word})" if len(ranked) < TOP else "") + ":")
        table.append(f"| # | Company | Borrowings {s_lab} | Borrowings {f_lab} | Change | Change (%) |" + (" Net debt, start → finish |" if with_nd else "")
                     + (" Year end |" if odd else ""))
        table.append("|---|---|---|---|---|---|" + ("---|" if with_nd else "") + ("---|" if odd else ""))
        for i, m in enumerate(shown, 1):
            pct = f"{m['pct']:+.1f}%".replace("-", "−") if m["pct"] is not None else "not worked out (none at the start)"
            nd = (f" {_cr(m['nd0'])} → {_cr(m['nd1'])} |" if m["nd0"] is not None and m["nd1"] is not None else " not held |") if with_nd else ""
            table.append(f"| {i} | {m['name']}{' ' + MARK if m['mark'] else ''} | {_cr(m['b0'])} | {_cr(m['b1'])} | {_cr(m['change'])} | {pct} |{nd}"
                         + (f" {m['end']:%d %b} |" if odd else ""))
        table.append(f"Source: FinLit company reports, balance sheets (consolidated where stored, else standalone; the same statement for both "
                     f"years), {s_lab} and {f_lab}. Total borrowings counts loans, bonds and debentures and subordinated debt; lease liabilities "
                     "are not included." + (" A company with another year end is compared with its own year end " f"{years} year"
                                            f"{'s' if years != 1 else ''} earlier." if odd else ""))
        if any(m["mark"] for m in shown):
            table.append(f"{MARK} A change above 90%, or total assets that moved by more than half: check the filing: a demerger or a changed "
                         "basis can do this.")
    nd = gloss.get("netdebt") or {}
    meaning = [("A fall in borrowings can come from repaying loans, or from a demerger that moves debt to another company; a rise from new "
                "loans or bonds, or from buying a business. FinLit does not hold the cause for these companies. [FinLit company reports]")]
    if nd.get("meaning"):
        meaning.append(f"Net debt: {nd['meaning']} [FinLit Glossary: {nd.get('term')}]")
    context = [f"The members are the {label}'s list today, from NSE Indices' published constituents; a company that joined or left in between "
               "is compared on today's list. [FinLit index lists]"]
    yrs = f"{years} year{'s' if years != 1 else ''}"
    fu = (f"Which {label} companies' debt rose the most in the last {yrs}?" if way == "fell"
          else f"Which {label} companies cut debt the most in the last {yrs}?")
    other_n = 5 if years != 5 else 1
    return A.Parts(lead=lead, lead_points=points, table=table, meaning=meaning, context=context,
                   followups=[fu, f"Which {label} companies cut debt the most in the last {other_n} year{'s' if other_n != 1 else ''}?"])


async def read(conn: Any, code: str) -> List[Dict[str, Any]]:
    """The one query, under a statement time limit."""
    import json
    async with conn.transaction():
        await conn.execute(f"SET LOCAL statement_timeout = {int(TIMEOUT_MS)}")
        rs = await conn.fetch(SQL, code)
    out = []
    for r in rs:
        bs = r["bs"]
        if isinstance(bs, str):
            try:
                bs = json.loads(bs)
            except ValueError:
                bs = None
        out.append({"symbol": r["symbol"], "name": r["name"], "industry": r["industry"], "statement": r["statement"], "bs": bs})
    return out


async def debt_card(conn: Any, question: str, gw: Any = None) -> Optional[Dict[str, Any]]:
    """The card, or None (another ask; one company named: "Did Reliance cut debt the most?" is not this card's; no member list held)."""
    ask = asks_debt_change(question)
    if not ask:
        return None
    if gw is not None:
        from . import companies as C
        names, symbols = await C.load(gw)
        if C.find(question, names, symbols, limit=1):
            return None
    code, label, years, way = ask
    try:
        rows = await read(conn, code)
    except Exception as e:                   # the time limit or a read that failed: said honestly, nothing guessed
        log.warning("ask cards: the debt comparison was not read (%s)", type(e).__name__)
        text = (f"FinLit could not compare the borrowings of the {label}'s companies just now (the read did not finish in time); nothing is "
                "guessed. Ask again in a little while. [FinLit company reports]")
        return {"kind": "debtchange", "text": text, "pages": [], "sources": ["get_financials"], "shared": False}
    if not rows:
        return None
    from .cards import glossary_index
    got = compare(rows, years)
    if got["finish"] is None:
        return None
    parts = card_parts(label, len(rows), years, way, got, glossary_index())
    card = {"kind": "debtchange", "text": A.render(parts), "pages": [{"to": "/screener", "label": "Screener"}],
            "sources": ["get_financials"], "shared": False}
    if A.enabled():
        card.update(followups=parts.followups, parts=parts.as_dict())
    return card
