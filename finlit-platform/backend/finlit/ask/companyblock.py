"""The company block (WRITER PR 1, the coordinator, 26 Dec 2026, after the evidence measurement: of set 5's twelve answering facts, FinLit held
all twelve and the writer's evidence held none). For each company a question names, FinLit's own figures put beside its company card BEFORE
the writer starts, so a fact FinLit holds is in front of it instead of a tool round away:

- the published brief's About line (what the company does), with its document;
- the last results quarter against the same quarter a year earlier (else the quarter before, said as such), with its basis;
- the industry's headline measures from FinLit's KPI registry (kpireg.company_table: withdrawn and withheld figures are already left out),
  each with both periods, its filing and page, and a one-line plain meaning; measures with no filed value named on ONE line ("not read yet",
  never zero, never the opening of a reply);
- the last dividend, dated;
- the Glossary meaning of each finance term the question names (at most 3).

ONE builder for every user (the coordinator: "two builders would drift"): the outside writer's evidence (ask/api.py) and FinLit's own AI's
fallback (B7) call build() on the same reads. read() makes the reads as the member (their plan applies); build() and render() are pure."""
from __future__ import annotations

import asyncio
import re
import time
from datetime import date
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

ROUTES = ("/api/stocks/{s}", "/api/stocks/{s}/financials", "/api/kpi-registry/company/{s}", "/api/stocks/{s}/brief", "/api/stocks/{s}/events")
PARTS = ("summary", "results", "registry", "brief", "events")    # ROUTES in order
FAILED = object()          # a read that failed or ran out of time: never "not held"
NOT_FOUND = "was not found in FinLit's data"                     # the gateway's 404: the route answered, and holds nothing
UNREAD = {"results": "FinLit's quarterly results page could not be read just now",
          "registry": "FinLit's KPI registry could not be read just now",
          "events": "FinLit's corporate-actions page could not be read just now"}
MAX_MEASURES = 6          # headline measures only (the coordinator: keep the block small)
MAX_NOT_READ = 6          # names on the one "not read yet" line
MAX_TERMS = 3
RESULT_ROWS = (("revenue", "Revenue"), ("operating_profit", "Operating profit"), ("net_profit", "Net profit"))
SOURCE_RESULTS = "FinLit company report, quarterly results"
# The coordinator (27 Dec 2026, #2726): no operating margin for a lender or an insurer, where it means nothing. Matched on the lender and insurer
# industries themselves (NSE's industry and basic industry, FinLit's registry), never on a word: a credit-rating or financial-data company keeps
# its margin.
LENDER_INDUSTRIES = frozenset({
    "banks", "bank", "banking", "private banks", "public banks", "private sector bank", "public sector bank", "other bank", "foreign bank",
    "small finance bank", "finance", "non banking financial company (nbfc)", "nbfc", "housing finance company", "housing finance",
    "microfinance institutions", "microfinance", "financial institution", "finance (nbfc and housing finance)"})
INSURER = re.compile(r"\b(?:insurance|insurer|reinsurance|re-insurance|assurance)\b", re.I)


def no_margin_kind(fields: Sequence[Any]) -> str:
    """"lender", "insurer" or "" from a company's industry fields (industry, basic industry). Pure: tested."""
    words = [" ".join(str(f or "").split()).lower() for f in fields if f]
    if any(w in LENDER_INDUSTRIES for w in words):
        return "lender"
    return "insurer" if any(INSURER.search(w) for w in words) else ""
SOURCE_REGISTRY = "FinLit KPI registry"
SOURCE_GLOSSARY = "FinLit Glossary (finlitventures.com/glossary)"
SOURCE_EVENTS = "FinLit company page, corporate actions"
DIVIDEND_ASK = re.compile(r"\b(?:dividends?|record date|ex[- ]?date|payout)\b", re.I)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


# ------------------------------------------------------------------------------------------------ small pure helpers
def _day(iso: Any) -> str:
    """'22 Oct 2026' from '2026-10-22'; '' when it is not a date. Pure."""
    try:
        d = date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return ""
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None          # NaN is not a figure


def _indian(n: float) -> str:
    """1234567.8 -> '12,34,567.8' (Indian grouping, at most one decimal; whole numbers without one). Pure."""
    neg, n = n < 0, abs(n)
    whole, frac = divmod(round(n, 1), 1)
    s = str(int(whole))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", head)
        s = f"{head},{tail}"
    out = s + (f".{int(round(frac * 10))}" if round(frac, 1) else "")
    return ("-" if neg else "") + out


def _pct(a: float, b: float) -> Optional[float]:
    """The % change, only between two positive figures: a loss against a profit (or the reverse) has no meaningful percent."""
    return round((a / b - 1) * 100, 1) if a is not None and b is not None and a > 0 and b > 0 else None


def _gap(later: Any, earlier: Any) -> Optional[int]:
    """Months between two period ends ('2026-09-30', '2025-12-31': 9), or None."""
    try:
        a, b = date.fromisoformat(str(later)[:10]), date.fromisoformat(str(earlier)[:10])
    except (TypeError, ValueError):
        return None
    return (a.year - b.year) * 12 + a.month - b.month


def _vs(kind: str) -> str:
    return {"year": "the same quarter a year earlier", "quarter": "the quarter before"}.get(kind, "an earlier quarter")


def _cite(doc: Any) -> str:
    """'Investor presentation, filed 22 Oct 2026, p.8' from a registry cell's document. Pure."""
    d = doc if isinstance(doc, dict) else {}
    parts = [str(d.get("kind") or "Company filing")]
    if _day(d.get("filed")):
        parts.append(f"filed {_day(d.get('filed'))}")
    if d.get("page"):
        parts.append(f"p.{d['page']}")
    return ", ".join(parts)


def _words(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


# ------------------------------------------------------------------------------------------------ the parts
def about_of(brief: Any) -> Optional[Dict[str, str]]:
    """The published brief's first About line and its document ('Annual report 2025-26, 15 Jun 2026, p.3'). None when not published. Pure."""
    if not isinstance(brief, dict) or brief.get("state") != "published" or not isinstance(brief.get("brief"), dict):
        return None
    b = brief["brief"]
    docs = b.get("docs") or {}
    for a in b.get("about") or []:
        text = " ".join(str((a or {}).get("text") or "").split()) if isinstance(a, dict) else ""
        if not text:
            continue
        src = []
        for c in a.get("cites") or []:
            if not isinstance(c, dict) or not c.get("doc"):
                continue
            d = docs.get(c["doc"]) or {}
            s = ", ".join(x for x in (str(d.get("title") or c["doc"]), _day(d.get("date"))) if x)
            src.append(s + (f", p.{c['page']}" if c.get("page") else ""))
        return {"text": text, "source": "; ".join(src) or f"FinLit's company brief ({brief.get('symbol') or ''})".strip()}
    return None


def results_of(fin: Any, lender: bool = False, insurer: bool = False) -> Optional[Dict[str, Any]]:
    """The newest quarter against the same quarter a year earlier (else the quarter before, said as such): revenue, operating profit, net
    profit, in Rs crore, with the statement basis; for a company that is not a lender or an insurer, with revenue above zero, the operating margin too (in %, its change in percentage
    points). Each period has its display label ("Sep 2026 quarter") and `against` says which comparison it is ("year" or "quarter"). None when
    no quarter is held. Pure."""
    q = ((fin or {}).get("quarterly") or {}).get("pl") if isinstance(fin, dict) else None
    if not isinstance(q, dict):
        return None
    periods, ends, rows = list(q.get("periods") or []), list(q.get("periodEnds") or []), q.get("rows") or {}
    if not periods or not rows:
        return None
    i = len(periods) - 1
    j, same = None, False
    try:
        last = date.fromisoformat(str(ends[i])[:10])
        for k in range(i - 1, -1, -1):
            e = date.fromisoformat(str(ends[k])[:10])
            if e.year == last.year - 1 and e.month == last.month:
                j, same = k, True
                break
    except (IndexError, TypeError, ValueError):
        pass
    if j is None and i > 0:
        j = i - 1
    kind = "year" if same else ("quarter" if j is not None and _gap(ends[i] if i < len(ends) else None, ends[j] if j < len(ends) else None) == 3
                                else "earlier")
    out_rows = []
    for key, label in RESULT_ROWS:
        vals = rows.get(key) or []
        a = _num(vals[i]) if i < len(vals) else None
        if a is None:
            continue
        b = _num(vals[j]) if j is not None and j < len(vals) else None
        out_rows.append({"key": key, "label": label, "latest": a, "prior": b, "changePct": _pct(a, b) if b is not None else None})
    if not out_rows:
        return None
    by = {r["key"]: r for r in out_rows}
    if not (lender or insurer) and "revenue" in by and "operating_profit" in by and (by["revenue"]["latest"] or 0) > 0:     # no margin on revenue of zero or less
        rv, op = by["revenue"], by["operating_profit"]
        m_now = round(op["latest"] / rv["latest"] * 100, 1)
        m_then = round(op["prior"] / rv["prior"] * 100, 1) if (rv.get("prior") or 0) > 0 and op.get("prior") is not None else None
        out_rows.append({"key": "operating_margin", "label": "Operating margin", "unit": "%", "latest": m_now, "prior": m_then,
                         "changePts": round(m_now - m_then, 1) if m_then is not None else None})
    basis = str(((fin.get("meta") or {}).get("statement")) or "consolidated")
    prior = periods[j] if j is not None else None
    return {"basis": basis, "latest": periods[i], "latestEnd": str(ends[i])[:10] if i < len(ends) else "", "prior": prior,
            "latestLabel": f"{periods[i]} quarter", "priorLabel": f"{prior} quarter" if prior else None,
            "against": kind if prior else None, "lender": lender, "priorKind": kind if prior else None,
            "sameQuarter": same, "rows": out_rows, "unit": str(q.get("unit") or (fin.get("unit") if isinstance(fin, dict) else "") or "Cr"),
            "source": f"{SOURCE_RESULTS} · {basis}, quarter ended {_day(ends[i]) if i < len(ends) else periods[i]}"}


def _withdrawn(sym: str, kpi: str, c: Dict[str, Any]) -> bool:
    """A figure the KPI registry's audit withdrew or withheld (kpireg.service._figure_withdrawn, #2680). The route already leaves those out;
    this is the second lock, so a cached or older route answer never brings one back. False where the registry has no such list."""
    try:
        from ..kpireg import service as KS
        fn = getattr(KS, "_figure_withdrawn", None)
        return bool(fn and fn({"symbol": sym, "kpi": kpi, "period_end": c.get("periodEnd"), "value": _num(c.get("value"))}))
    except Exception:
        return False


def _filed(cells: Any, sym: str = "", kpi: str = "") -> List[Dict[str, Any]]:
    return [c for c in (cells or []) if isinstance(c, dict) and c.get("status") == "filed" and _num(c.get("value")) is not None and c.get("valueText")
            and not _withdrawn(sym, kpi, c)]


def _year_before(cells: List[Dict[str, Any]], latest: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], str]:
    """(the same quarter a year earlier, "year"), else (the newest earlier one, "quarter" when it is the quarter just before, else "earlier"),
    else (None, "")."""
    for c in cells[1:]:
        if _gap(latest.get("periodEnd"), c.get("periodEnd")) == 12:
            return c, "year"
    if len(cells) < 2:
        return None, ""
    return cells[1], "quarter" if _gap(latest.get("periodEnd"), cells[1].get("periodEnd")) == 3 else "earlier"


def named_in(question: str, name: str, mid: str) -> bool:
    """Whether the question names this measure (its name, or its id's words: 'NIM', 'net interest margin', 'ARPU'). Pure."""
    q = (question or "").lower()
    w = _words(q)
    nm = (name or "").lower()
    if nm and re.search(r"\b" + re.escape(nm) + r"\b", q):
        return True
    short = re.sub(r"[^a-z0-9]", "", (mid or "").lower())
    return bool(short) and (short in w or (len(short) >= 3 and short.upper() in (question or "")))


def _plain(industry: str, mid: str) -> Optional[str]:
    """A measure's plain one-line meaning from the meaning data (ask/meaningmatch.py, when it is there), else None."""
    try:
        from . import meaningmatch      # type: ignore[attr-defined]
        return meaningmatch.plain(industry, mid)
    except Exception:
        return None


def measures_of(registry: Any, question: str = "", meant: Optional[str] = None, limit: int = MAX_MEASURES,
                plain: Optional[Callable[[str, str], Optional[str]]] = None) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(the industry's filed headline measures, newest with the same quarter a year earlier, at most `limit`: the one `meant` (the measure the
    question seems to mean, marked {"meant": true}) first, then those the question names; the names of the measures with no filed value).
    Each carries its plain meaning (`plain(industry, id)`, else the meaning data's, else the registry definition) and the definition. From
    /api/kpi-registry/company/<s> (kpireg.company_table), which leaves withdrawn and withheld figures out. Pure."""
    plain = plain or _plain
    if not isinstance(registry, dict):
        return [], []
    defs = [k for k in registry.get("kpis") or [] if isinstance(k, dict) and k.get("id")]
    cells = ((registry.get("company") or {}).get("kpis") or {}) if isinstance(registry.get("company"), dict) else {}
    filled, empty = [], []
    basic = str(registry.get("basicIndustry") or (registry.get("company") or {}).get("basicIndustry") or "")
    for k in defs:
        got = _filed(sorted(cells.get(k["id"]) or [], key=lambda c: str(c.get("periodEnd") or ""), reverse=True),
                     str(registry.get("symbol") or (registry.get("company") or {}).get("symbol") or "").upper(), k["id"])
        if not got:
            applies = k.get("appliesTo") or []
            if not applies or not basic or basic in applies:     # a measure for another kind of company (a two-wheeler count for a car maker) is not named
                empty.append(str(k.get("name") or k["id"]))
            continue
        latest, (prior, kind) = got[0], _year_before(got, got[0])
        side = lambda c: {"quarter": str(c.get("quarter") or ""), "periodEnd": str(c.get("periodEnd") or ""), "valueText": str(c["valueText"]),  # noqa: E731
                          "source": _cite(c.get("document"))}
        definition = " ".join(str(k.get("definition") or "").split())
        filled.append({"id": k["id"], "name": str(k.get("name") or k["id"]), "definition": definition,
                       "meaning": " ".join(str(plain(str(registry.get("industry") or ""), k["id"]) or definition).split()),
                       **({"meant": True} if meant and k["id"] == meant else {}),
                       "unit": str(k.get("unit") or ""), "latest": side(latest), "prior": side(prior) if prior else None, "sameQuarter": kind == "year",
                       "priorKind": kind or None,
                       "_named": named_in(question, str(k.get("name") or ""), k["id"])})
    filled.sort(key=lambda m: (not m.get("meant"), not m["_named"]))   # stable: the registry's order within each group
    for m in filled:
        m.pop("_named", None)
    return filled[:max(1, limit)], empty[:MAX_NOT_READ]


def dividend_of(events: Any, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The last dividend that has gone ex, and the next one still to come, from the corporate actions. The events route's date is the ex-date
    (normalize/events.py reads ex_date first). Pure."""
    acts = (events or {}).get("actions") if isinstance(events, dict) else None
    divs = [a for a in acts or [] if isinstance(a, dict) and "dividend" in str(a.get("type") or "").lower() and a.get("date")]
    if not divs:
        return None
    now = (today or date.today()).isoformat()

    def one(a: Dict[str, Any]) -> Dict[str, str]:
        title = str(a.get("title") or "Dividend").replace("\u00b7", "-")
        fy = f" (for {a['forFY']})" if a.get("forFY") else ""
        return {"text": f"{title}{fy}, ex-date {_day(a['date'])}", "date": str(a["date"])[:10]}
    past = [a for a in divs if str(a["date"])[:10] <= now]
    coming = [a for a in divs if str(a["date"])[:10] > now]
    last = one(max(past, key=lambda x: str(x["date"]))) if past else None
    nxt = one(min(coming, key=lambda x: str(x["date"]))) if coming else None
    return {**(last or {}), "next": nxt, "source": SOURCE_EVENTS} if (last or nxt) else None


_TERMS: Dict[str, Any] = {"idx": None}
# acronyms matched in capitals only, because in lower case they are everyday words (English or Hinglish): "car" is never CAR
CAPS_ONLY = frozenset({"car", "pat", "cap", "mat", "art", "act", "aim", "all", "any", "are", "bet", "bid", "big", "can", "due", "end", "era", "fee",
                       "few", "fit", "for", "fun", "gap", "get", "hit", "hot", "its", "key", "law", "let", "lot", "low", "man", "may", "net", "nil",
                       "not", "now", "odd", "off", "oil", "old", "one", "out", "own", "pay", "per", "put", "raw", "red", "run", "sat", "say", "see",
                       "set", "sip", "tax", "ten", "the", "top", "two", "use", "war", "was", "way", "win", "yes", "yet", "you", "cost", "core",
                       "data", "debt", "fund", "gold", "high", "list", "loan", "long", "mark", "rate", "risk", "sale", "save", "term", "unit",
                       "zero", "cash", "bank", "kya", "hai", "aur", "par", "nav", "ipo"})
PLAIN_WORDS = {"profit", "profits", "revenue", "sales", "price", "prices", "share", "shares", "stock", "stocks", "company", "companies", "business",
               "loan", "loans", "market", "markets", "income", "growth", "debt", "cash", "bank", "banks", "dividend", "dividends", "results",
               "quarter", "quarterly", "investing", "investment", "investments", "investor", "investors", "earnings", "interest", "financial",
               "products", "statement", "statements", "announcement", "announcements", "management", "performance", "industry", "industries",
               "customers", "employees", "exchange", "portfolio", "holdings", "returns", "general", "terms"}


def _keys(t: Dict[str, Any]) -> List[Tuple[str, bool]]:
    """(key, case-sensitive) for one Glossary entry: its name, its name without the bracket, the bracket's own words ("P/E" of "Price-to-earnings
    ratio (P/E)"), and its aliases; kept only when they name a finance term and not a plain word: several words, a mark inside ("P/E", "D/E",
    "52-week"), an acronym (matched in capitals only: "CAR" is never "car"), or one long word that is not an everyday one."""
    name = str(t.get("term") or "")
    raw = [name, re.sub(r"\s*\([^)]*\)", "", name), *re.findall(r"\(([^)]*)\)", name), *(t.get("aliases") or [])]
    out: List[Tuple[str, bool]] = []
    for r in raw:
        r = " ".join(str(r).split())
        if not r:
            continue
        letters = re.sub(r"[^A-Za-z]", "", r)
        if re.fullmatch(r"[A-Z][A-Z0-9&]{1,6}s?", r):                 # an acronym: ROE, EBITDA, REIT, NPA, CAGR
            out.append((r, True))
            if r.lower() not in CAPS_ONLY and len(r) >= 3:            # members type in lower case: "what is ebitda", "roe kya hai"
                out.append((r.lower(), False))
        elif re.search(r"[A-Za-z][/&][A-Za-z]|\d-[a-z]", r) and len(letters) >= 2:
            out.append((r.lower(), False))                            # P/E, D/E, 52-week high
            if re.fullmatch(r"[A-Za-z]/[A-Za-z]", r) and "ratio" in name.lower():
                out.append((f"{letters.lower()} ratio", False))       # "pe ratio", "pb ratio"
        elif len(r.split()) >= 2 and not all(w.lower() in PLAIN_WORDS | {"and", "of", "the", "a", "an", "in", "to", "or"} for w in r.split()):
            out.append((r.lower(), False))
        elif len(r.split()) == 1 and len(letters) >= 8 and r.lower() not in PLAIN_WORDS:
            out.append((r.lower(), False))
    return list(dict.fromkeys(out))


def _term_index() -> List[Tuple[str, bool, Dict[str, Any]]]:
    """(key, case-sensitive, entry), longest first, from the Glossary file (ask/pages.glossary_terms)."""
    if _TERMS["idx"] is None:
        from .pages import glossary_terms
        out = [(k, cs, t) for t in glossary_terms() for k, cs in _keys(t)]
        out.sort(key=lambda x: -len(x[0]))
        _TERMS["idx"] = out
    return _TERMS["idx"]


def terms_of(question: str, limit: int = MAX_TERMS) -> List[Dict[str, str]]:
    """The Glossary entries whose name or alias the question names as whole words, longest match first, each once, at most `limit`. Pure over
    the Glossary file."""
    orig = " ".join((question or "").split())
    low = orig.lower()
    taken: List[Tuple[int, int]] = []
    out: List[Dict[str, str]] = []
    seen = set()
    for key, cs, t in _term_index():
        if key not in (orig if cs else low):          # a plain look first: thousands of keys, a regex only for the few that occur
            continue
        m = re.search(r"(?<![A-Za-z0-9])" + re.escape(key) + r"(?![A-Za-z0-9])", orig if cs else low)
        if not m or any(a < m.end() and m.start() < b for a, b in taken):
            continue
        term = str(t.get("term") or key)
        meaning = " ".join(str(t.get("meaning") or "").split())
        if term in seen or not meaning:
            continue
        taken.append((m.start(), m.end()))
        seen.add(term)
        out.append({"term": term, "meaning": meaning, "source": SOURCE_GLOSSARY})
        if len(out) >= limit:
            break
    return out


# ------------------------------------------------------------------------------------------------ the block
def build(sym: str, summary: Any, fin: Any, registry: Any, brief: Any, events: Any, question: str = "", terms: Any = True,
          failed: Sequence[str] = (), meant: Optional[str] = None, limit: int = MAX_MEASURES,
          plain: Optional[Callable[[str, str], Optional[str]]] = None) -> Optional[Dict[str, Any]]:
    """The company block from the five reads (any may be None or {}), or None when FinLit holds nothing for the company beyond its name.
    `failed` names the parts (PARTS) whose read failed or ran out of time: each is said to be unread just now, never "not held". Pure."""
    prof = ((summary or {}).get("profile") or {}) if isinstance(summary, dict) else {}
    reg_co = (registry.get("company") or {}) if isinstance(registry, dict) and isinstance(registry.get("company"), dict) else {}
    name = str(prof.get("name") or reg_co.get("name") or ((brief or {}).get("name") if isinstance(brief, dict) else "") or "")
    reg = registry if isinstance(registry, dict) else {}
    kind = no_margin_kind((reg.get("industry"), reg.get("basicIndustry"), prof.get("industry"), prof.get("basicIndustry")))
    lender = kind == "lender"
    about, results = about_of(brief), results_of(fin, lender, kind == "insurer")
    measures, not_read = measures_of(registry, question, meant, limit, plain)
    dividend = dividend_of(events)
    asked = bool(DIVIDEND_ASK.search(question or ""))
    unread = [p for p in PARTS if p in failed and p in UNREAD]
    glossary = list(terms) if isinstance(terms, (list, tuple)) else terms_of(question) if terms else []
    if not (about or results or measures or not_read or dividend or asked or unread):
        return None                  # a name alone is no evidence (its card already names it)
    return {"symbol": sym.upper(), "name": name or sym.upper(), "about": about, "results": results, "measures": measures, "notRead": not_read,
            "industry": str((registry or {}).get("industry") or "") if isinstance(registry, dict) else "", "dividend": dividend,
            "dividendAsked": asked and "events" not in unread, "unread": unread, "lender": lender, "insurer": kind == "insurer", "terms": glossary}


def _fig(v: Optional[float]) -> str:
    return _indian(v) if v is not None else "not held"


def render(block: Dict[str, Any]) -> str:
    """The block as the writer reads it: compact lines, every figure with its period and source. Pure."""
    b = block
    lines = [f"<finlit_figures company=\"{b['name']} ({b['symbol']})\">",
             "FinLit's own figures for this company, read before you started. Use them first, with their periods and sources; read more only for "
             "what they do not hold."]
    if b.get("about"):
        lines.append(f"What it does: {b['about']['text']} [{b['about']['source']}]")
    r = b.get("results")
    if r:
        vs = _vs("year" if r.get("sameQuarter") else r.get("priorKind") or "earlier")
        head = f"Results, {r['latest']} quarter against {r['prior']} ({vs}), {r['basis']}, Rs crore:" if r.get("prior") else \
            f"Results, {r['latest']} quarter, {r['basis']}, Rs crore (no earlier quarter held):"
        parts = []
        for x in r["rows"]:
            if x["key"] == "operating_margin":
                ch = f" ({'+' if x['changePts'] >= 0 else ''}{x['changePts']} percentage points)" if x.get("changePts") is not None else ""
                parts.append(f"operating margin {x['latest']}%" + (f" against {x['prior']}%{ch}" if x.get("prior") is not None else ""))
                continue
            ch = f" ({'+' if x['changePct'] >= 0 else ''}{x['changePct']}%)" if x.get("changePct") is not None else ""
            a, p_ = x.get("latest"), x.get("prior")
            if x["key"] in ("operating_profit", "net_profit") and ((a is not None and a < 0) or (p_ is not None and p_ < 0)):
                said = lambda v: "not held" if v is None else (f"a loss of {_indian(-v)}" if v < 0 else f"a profit of {_indian(v)}")  # noqa: E731
                parts.append(f"{x['label'].lower()}: {said(a)}" + (f" against {said(p_)}" if r.get("prior") else ""))
                continue
            parts.append(f"{x['label'].lower()} {_fig(x['latest'])}" + (f" against {_fig(x['prior'])}{ch}" if r.get("prior") else ""))
        lines.append(f"{head} " + "; ".join(parts) + f" [{r['source']}]")
    if b.get("measures"):
        ind = f" ({b['industry']})" if b.get("industry") else ""
        lines.append(f"The industry's measures{ind}, from the company's filings [{SOURCE_REGISTRY}]:")
        for m in b["measures"]:
            lt, pr = m["latest"], m.get("prior")
            fig = f"{lt['valueText']} ({lt['quarter']}) [{lt['source']}]"
            if pr:
                vs = "" if m.get("sameQuarter", True) else ", " + _vs(m.get("priorKind") or "earlier")
                fig += f" against {pr['valueText']} ({pr['quarter']}{vs}) [{pr['source']}]"
            else:
                fig += "; no earlier quarter filed"
            mean = m.get("meaning") or m.get("definition")
            lines.append(f"- {m['name']}" + (" (the measure the question seems to mean)" if m.get("meant") else "") + f": {fig}."
                         + (f" Meaning: {mean}" if mean else ""))
    if b.get("notRead"):
        lines.append(f"Not read from the filings yet (FinLit has no figure; never a zero, and never the opening of the answer): {', '.join(b['notRead'])}.")
    if b.get("dividend"):
        d = b["dividend"]
        if d.get("next"):
            lines.append(f"Next dividend: {d['next']['text']} [{d['source']}].")
        if d.get("text"):
            lines.append(f"Last dividend: {d['text']} [{d['source']}].")
    elif b.get("dividendAsked"):
        lines.append(f"Dividends: FinLit holds no dividend or record date for {b['name']} in its corporate actions; say so, and name the company's "
                     "results filing or the exchange's corporate-actions page as where it is announced.")
    for part in b.get("unread") or []:
        lines.append(f"{UNREAD[part]}: its figures are unknown for this answer, not missing. Say it could not be read just now.")
    for t in b.get("terms") or []:
        lines.append(f"Meaning of {t['term']}: {t['meaning']} [{t['source']}]")
    lines.append("</finlit_figures>")
    return "\n".join(lines)


def render_terms(terms: Sequence[Dict[str, str]]) -> str:
    """The Glossary meanings alone, for a question that names finance terms but no company FinLit holds. Pure."""
    if not terms:
        return ""
    return "\n".join(["<finlit_glossary>"] + [f"Meaning of {t['term']}: {t['meaning']} [{t['source']}]" for t in terms] + ["</finlit_glossary>"])


def late(sym: str) -> str:
    """The line for a company whose block was not read inside the pre-read's time (the coordinator, 27 Dec 2026): the writer reads its figures
    with the tools and writes none from memory. Never says FinLit holds nothing for it. Pure."""
    s = " ".join(str(sym or "").split()).upper()
    return (f"<finlit_figures company=\"{s}\">\nFinLit's own figures for {s} were not read in time for this answer. Read them with the tools "
            f"(the company report and its results) before you write any figure for {s}; write no figure for {s} from memory.\n</finlit_figures>")


def not_held(name: str) -> str:
    """The line for a company the question names that FinLit does not hold, so the writer says so instead of comparing one side."""
    n = " ".join(str(name or "").split())
    return (f"<finlit_figures company=\"{n}\">\nFinLit's data has no listed company under the name {n}. Say so plainly by name; do not compare the "
            f"other company with it as if both were read.\n</finlit_figures>")


# ------------------------------------------------------------------------------------------------ companies named but not held
_COMPARE = re.compile(r"\b(?:vs\.?|versus|against|compared? (?:with|to)|stacks? up (?:against|to|with)|or|and|than|with) "
                      r"((?:[A-Z][\w&.'-]* ?){1,5})")             # on the question with its spaces collapsed to one
WEAK = {"or", "and", "than", "with"}                 # these set two companies side by side only in a comparison
COMPARING = re.compile(r"\b(?:compare|comparison|vs|versus|better|worse|which|bigger|larger|smaller|cheaper|costlier|stronger|weaker|"
                       r"higher|lower|ahead|behind|beat|beats|than)\b", re.I)
PLAIN_PHRASE = frozenset({"growth", "fixed", "deposit", "deposits", "global", "steel", "prices", "price", "union", "budget", "gold", "silver",
                          "rate", "rates", "inflation", "economy", "sector", "sectors", "index", "indices", "market", "markets", "policy", "oil",
                          "crude", "real", "estate", "government", "bond", "bonds", "equity", "equities", "debt", "fund", "funds", "mutual",
                          "interest", "tax", "taxes", "gst", "income", "profit", "profits", "revenue", "sales", "margin", "margins", "demand",
                          "exports", "imports", "rupee", "dollar", "us", "fed", "monsoon", "election", "elections", "war", "tariff", "tariffs",
                          "capex", "the", "of", "and", "in", "on", "new", "old", "world", "india", "indian", "china", "asia", "europe",
                          "savings", "account", "accounts", "insurance", "pension", "loan", "loans", "home", "car", "auto", "it", "banks", "bank",
                          "pharma", "fmcg", "metal", "metals", "power", "energy", "cement", "telecom", "realty", "infra", "infrastructure",
                          "q1", "q2", "q3", "q4", "fy", "results", "quarter", "year", "dividend", "dividends", "shares", "stock", "stocks"})
PERSON_CONTEXT = re.compile(r"\b(?:stake|stakes|owner|owns|owned|promoter|promoters|ceo|cfo|md|chairman|chairperson|founder|founders|"
                            r"family|holding|holdings|shareholding|net worth|richest|son|daughter|wife|husband)\b", re.I)
COMPANY_WORD = re.compile(r"\b(?:ltd|limited|bank|industries|motors|steel|energy|power|pharma|finance|financial|insurance|tech|technologies|"
                          r"systems|enterprises|corporation|corp|group|labs|foods|cement|chemicals|auto|infra|services|holdings)\b", re.I)
NOT_COMPANIES = {"nifty", "sensex", "bank nifty", "india", "indian", "rbi", "sebi", "gold", "silver", "fd", "fds", "the", "its", "it", "us", "usa",
                 "china", "gdp", "inflation", "fmcg", "psu", "psus", "reit", "reits", "etf", "etfs", "sip", "sips", "mutual", "a", "an", "which",
                 "what", "how", "is", "are", "should", "i", "my", "last", "this", "q1", "q2", "q3", "q4", "fy", "cpi", "wpi", "repo", "crude",
                 "brent", "dollar", "rupee", "bitcoin", "nasdaq", "dow", "s&p", "msci", "smallcap", "midcap", "largecap", "peers", "others"}
_TAIL = re.compile(r" (?:in|on|for|over|this|last|these|now|today)\b.*$")


def unheld_names(question: str, held_names: Sequence[str]) -> List[str]:
    """Names of companies the question sets against another ("X vs Y", "X against Y", "how does X stack up against Y") that are none of the
    held companies' names: at most 2, each with a capital letter, never a held name or a part of one. Pure: tested."""
    held = [" ".join(h.lower().split()) for h in held_names if h]
    out: List[str] = []
    q = " ".join((question or "").split())
    comparing = bool(COMPARING.search(q))
    people = bool(PERSON_CONTEXT.search(q))
    for m in _COMPARE.finditer(q):
        word = m.group(0).split(" ", 1)[0].lower()
        if word in WEAK and not comparing:
            continue
        if word == "with" and not re.search(r"\bcompar", q, re.I):
            continue
        cand = _TAIL.sub("", m.group(1).strip()).strip(" ?.,'")
        cand = re.sub(r"(?:'s|’s)$", "", cand)
        if len(cand) < 3 or not cand[0].isupper():
            continue
        low = cand.lower()
        first = low.split()[0]
        if first in NOT_COMPANIES or low in NOT_COMPANIES:
            continue
        if all(w in PLAIN_PHRASE or w in PLAIN_WORDS for w in re.findall(r"[a-z0-9]+", low)):
            continue                 # "Growth", "Fixed Deposit", "Global Steel Prices", "Union Budget": not a company's name
        if people and 2 <= len(cand.split()) <= 3 and not COMPANY_WORD.search(cand):
            continue                 # "Mukesh Ambani's stake": a person, not a company
        if any(low in h or h.startswith(first) or first in h.split() for h in held):
            continue
        if cand not in out:
            out.append(cand)
    return out[:2]


def known_name(name: str, names: Sequence[Tuple[str, str, bool]], symbols: Any) -> bool:
    """Whether the company index knows this name in any form: a symbol, one of its aliases (HUL, L&T, Zomato for Eternal, Tata Motors for both
    of its demerged companies), or the words a listed company's name starts with or holds ("SBI Life", "Apollo": Apollo Tyres and Apollo
    Hospitals, "Jio": Jio Financial Services). Only a name it does not know is said to be missing. Pure: tested."""
    from . import companies
    n = companies.norm(name)
    if not n:
        return True
    if n in companies.ALIASES or name.strip().upper() in (symbols or ()) or n.replace(" ", "").upper() in (symbols or ()):
        return True
    return any(k == n or k.startswith(n + " ") or f" {n} " in f" {k} " for k, _, _ in names or ())


# ------------------------------------------------------------------------------------------------ the reader
async def read(gw: Any, sym: str, question: str = "", terms: bool = True, until: Optional[float] = None) -> Optional[Dict[str, Any]]:
    """The five reads for one company as the member, in parallel, and the block; never raises. A route that answers that it holds nothing
    (the gateway's 404) is not held. A read that fails, or is not done by `until` (time.monotonic(), the cards' own limit, less a margin so the
    block is back before it), is unread just now: the block goes out without it, never later, and never says FinLit holds none."""
    left = None if until is None else max(0.05, until - time.monotonic() - 0.25)

    async def one(path: str) -> Any:
        try:
            return await asyncio.wait_for(gw.json(path.format(s=sym), subject="The company report"), timeout=left)
        except Exception as e:     # noqa: BLE001 (a timeout, the data service down, a plan limit: unread, not missing)
            return None if NOT_FOUND in str(e) else FAILED
    # the Glossary match (a first call loads the Glossary) runs beside the reads, inside the same limit
    glossary = asyncio.ensure_future(asyncio.to_thread(terms_of, question)) if terms else None
    got = await asyncio.gather(*(one(p) for p in ROUTES))
    failed = [part for part, g in zip(PARTS, got) if g is FAILED]
    found: Any = []
    if glossary is not None:
        try:
            found = await asyncio.wait_for(glossary, timeout=None if until is None else max(0.01, until - time.monotonic() - 0.1))
        except Exception:          # not in time: the block goes without the meanings
            found = []
    try:
        return build(sym, *(None if g is FAILED else g for g in got), question=question, terms=found, failed=failed)
    except Exception:
        return None
