"""A company's debt, one measure against its peers, and its P/E against its own past (B3, 22 Dec 2026, items 5, 7 and 6 of B3's no-card list):

  - debt (COM-15 "How much debt does Adani Enterprises have, and can it service it?"): borrowings (this year and the year before), cash and bank
    balances, net debt worked out with its formula, debt to equity and interest coverage; "can it service it" gets the coverage figure and what
    it measures (the FinLit Glossary), nothing more. For a bank or finance company, the honest line (borrowing is its raw material);
  - against its peers (COM-12 "How does ITC's operating margin compare with its peers?"): the one measure for the company and the peers its
    FinLit company report lists, each from its own report; a peer without the figure is named, a lender's cell says why;
  - P/E against its own past (COM-21 "Is Nestle India expensive compared with its own 10-year average P/E?"): the P/E now, the P/E of each
    financial year the report holds (its valuation history, up to ten), their average with the years named, and how far the P/E now is from it.
    Whether that is "expensive" is never said: figures only.

For one company: named in the question, or the page's company when none is named and the question points at it. The years or periods held are
always said. Pure helpers tested in tests/test_value_cards.py.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

from ..report_format import fmt_unit
from . import companies as C
from . import phrase as F

PE_HIST = re.compile(r"\b(?:(?:\d{1,2}|five|ten|fifteen)[- ]year |long[- ]term |historical |its own |own )?average p ?e\b|\bhistorical p ?e\b|"
                     r"\bp ?e (?:band|bands|history)\b|\bpe history\b|\bp ?e (?:against|versus|vs|compared with) (?:its )?(?:own )?(?:past|history)\b")
PEERS = re.compile(r"\b(?:compare\w*|versus|vs|against|relative to|stack up)\b.*\bpeers?\b|\bpeers?\b.*\bcompare\w*\b|\bthan (?:its )?peers\b")
DEBT = re.compile(r"\bhow much (?:debt|borrowings?)\b|\btotal debt\b|\bnet debt\b|\bdebt (?:does|do|has) \w+(?: \w+){0,3} (?:have|got|carry)\b|"
                  r"\bhow much (?:it|the company) owes\b|\bhow (?:indebted|leveraged)\b")
SERVICE = re.compile(r"\bservice (?:it|its debt|the debt|that debt)\b|\brepay\w*\b|\bcan (?:it|they) (?:pay|afford)\b|\binterest (?:burden|cover\w*)\b")
NOT = re.compile(r"\bwhy\b|\bshould\b|\bbuy\b|\bsell\b|\bworth\b|\bsafe\b|\bwill\b|\bforecast\w*\b|\btarget\b|\bgood\b|\bbad\b|\bunder ?valued\b|"
                 r"\bover ?valued\b|\bfair value\b|\bcheap\b|\bnifty\b|\bsensex\b|\bindex\b|\bsector'?s?\b|\bindustry'?s?\b|\bmarket'?s?\b|\bwhich\b|"
                 # a country's or a government's debt is not a company's (B3's check layer, 22 Dec 2026)
                 # ("India" alone is part of many company names, so only India as the subject: "does India have", "India's debt")
                 r"\bgovernment'?s?\b|\bcountry'?s?\b|\bnation'?s?\b|\beconomy'?s?\b|\bsovereign\b|\bfiscal\b|"
                 r"\b(?:does|do|has|have) (?:india|the us|america|china)\b|\b(?:india|the us|america|china)'s (?:debt|borrowing\w*)\b")
# M9 Q3 (the coordinator's train-36 queue): "expensive", "valuation" or "valued" against the company's own history and/or its peers is the P/E
# against both; never a verdict. "Undervalued", "overvalued", "cheap", advice, markets and lists stay out (NOT, ADVICE_V).
VALUE_WORD = re.compile(r"\b(?:expensive|pricey|valuation|valuations|valued)\b")
HISTORY_WORD = re.compile(r"\b(?:its own |own )?(?:history|past|historical)\b|\b(?:its )?(?:own )?(?:long[- ]term |\d{1,2}[- ]year )?average\b")
PEERS_WORD = re.compile(r"\b(?:peers?|competitors?|rivals?)\b")
ADVICE_V = re.compile(r"\b(?:should|buy|sell|worth|which|most|least|target|will|forecast\w*)\b")
# a question that also asks other parts (results, risks, what to watch, news: #2615's facts question) is not this card's: never one part of four
ALSO_ASKS = re.compile(r"\b(?:results?|risks?|watch|news|dividends?|outlook|business|quarter\w*)\b")
POINTS = re.compile(r"\bits?\b|\b(?:the|this) (?:company|stock|bank|business)'?s?\b")   # these asks are a company's: "does it have" is the page's
NUMBERS = {"five": 5, "ten": 10, "fifteen": 15}
MOST_PEERS = 5
MOST_ROWS = 10       # a table holds at most ten rows: the company and nine peers


def norm(question: str) -> str:
    q = (question or "").lower().replace("’", "'").replace("/", " ")
    return " ".join(re.sub(r"[^a-z0-9%&'\- ]+", " ", q).split())


def asks_value(question: str) -> Optional[str]:
    """'pe_history', 'peers' or 'debt' for a question these cards answer, or None. Pure: tested."""
    from .pagecards import wrong_subject
    q = norm(question)
    if not q or len(q) > 200 or NOT.search(q):
        return None
    if F.mine(question) or F.abroad(question) or F.fund(question):
        return None                          # the member's own, another country, a fund (the shared reader, ask/phrase.py)
    if F.how_calculated(question) or F.reversed_rank(question):
        return None                          # "how is it calculated" is the Glossary's; "lowest" declines as "least" does (the coordinator, 26 Dec 2026)
    if (VALUE_WORD.search(q) and (PEERS_WORD.search(q) or HISTORY_WORD.search(q)) and not ADVICE_V.search(q) and not PE_HIST.search(q)
            and not ALSO_ASKS.search(q)
            and not (HISTORY_WORD.search(q) and not PEERS_WORD.search(q) and re.search(r"\bp ?e\b", q))):
        return "valuation" if not wrong_subject(q) else None
    if PE_HIST.search(q):
        return "pe_history" if not wrong_subject(q, history=True) else None
    if wrong_subject(q):
        return None
    if PEERS.search(q):
        from .pagecards import trend_metric
        return "peers" if trend_metric(q) else None
    if DEBT.search(q):
        return "debt"
    return None


def _src(env: Dict[str, Any], what: str) -> str:
    from .pagecards import _updated
    up = _updated(env)
    return f"FinLit company report, {what}" + (f" · updated {up}" if up else "")


def _years(per: Sequence[str]) -> str:
    from .pagecards import _years_text
    return _years_text(list(per))


# ------------------------------------------------------------------------------------------------ debt
def debt_lines(fin: Dict[str, Any], ratios: Dict[str, Any], service: bool) -> List[str]:
    """Borrowings, cash, net debt (formula shown), debt to equity and interest coverage, with the years held; the coverage's meaning when
    servicing is asked. Pure: tested."""
    bs = (((fin or {}).get("yearly") or {}).get("bs")) or {}
    per, rows = bs.get("periods") or [], bs.get("rows") or {}
    basis = str(((fin or {}).get("meta") or {}).get("statement") or "")
    src_b = "FinLit company report, balance sheet" + (f" · {basis}" if basis else "")
    bor = [(p, v) for p, v in zip(per, rows.get("borrowings") or []) if isinstance(v, (int, float))]
    out: List[str] = []
    if bor:
        p, v = bor[-1]
        line = f"- Borrowings: {fmt_unit(float(v), 'Cr')} ({p} balance sheet)"
        if len(bor) > 1:
            line += f"; {fmt_unit(float(bor[-2][1]), 'Cr')} a year earlier ({bor[-2][0]})"
        out.append(line + f" [{src_b}]")
        cash = dict(zip(per, rows.get("cash") or [])).get(p)
        if isinstance(cash, (int, float)):
            net = float(v) - float(cash)
            out.append(f"- Cash and bank balances: {fmt_unit(float(cash), 'Cr')} ({p}) [{src_b}]")
            what = f"net debt {fmt_unit(net, 'Cr')}" if net >= 0 else f"net cash {fmt_unit(-net, 'Cr')}"
            out.append(f"- {what[0].upper() + what[1:]} = borrowings {fmt_unit(float(v), 'Cr')} - cash and bank balances {fmt_unit(float(cash), 'Cr')} "
                       f"({p}); investments are not taken off (the balance sheet gives them as one total, long-term and current together) [{src_b}]")
        out.append(f"- Years held: borrowings for {_years([x for x, _ in bor])} [{src_b}]")
    lat = (ratios or {}).get("latest") or {}
    src_r = _src(ratios, "ratios")
    for k, label in (("debt_to_equity", "Debt to equity"), ("interest_coverage", "Interest coverage")):
        r = lat.get(k) or {}
        if isinstance(r.get("value"), (int, float)):
            out.append(f"- {label}: {fmt_unit(float(r['value']), r.get('unit'))} ({r.get('period') or 'latest'}) [{src_r}]")
    if service and isinstance((lat.get("interest_coverage") or {}).get("value"), (int, float)):
        from .cards import GLOSSARY_SOURCE, term_of
        t = term_of("interest coverage")
        if t and t.get("meaning"):
            out.append(f"- What interest coverage measures: {t['meaning']} [{GLOSSARY_SOURCE}: {t.get('term')}]")
    return out


# ------------------------------------------------------------------------------------------------ P/E against its own past
def pe_lines(ratios: Dict[str, Any], asked_years: Optional[int]) -> List[str]:
    """The P/E now, the P/E of each financial year held (valuation history), their average with the years named and how far the P/E now is from
    it; plainly fewer years than asked. Never whether it is expensive. Pure: tested."""
    vh = (ratios or {}).get("valuationHistory") or {}
    pairs = [(p, v) for p, v in zip(vh.get("periods") or [], (vh.get("rows") or {}).get("pe") or []) if isinstance(v, (int, float)) and v > 0]
    src_v, src_r = _src(ratios, "valuation history"), _src(ratios, "ratios")
    now = ((ratios or {}).get("latest") or {}).get("pe") or {}
    out = []
    if isinstance(now.get("value"), (int, float)):
        out.append(f"- P/E now: {fmt_unit(float(now['value']), 'x')} ({now.get('period') or 'latest'}) [{src_r}]")
    if not pairs:
        return out + [f"- P/E by financial year: FinLit's company report holds none for this company, so no average is worked out [{src_v}]"] if out else []
    by_year = ", ".join(f"{p} {fmt_unit(float(v), 'x')}" for p, v in pairs)
    out.append(f"- P/E by financial year: {by_year} [{src_v}]")
    avg = sum(v for _, v in pairs) / len(pairs)
    line = f"- Average of those {len(pairs)} years ({pairs[0][0]} to {pairs[-1][0]}): {fmt_unit(avg, 'x')}"
    if isinstance(now.get("value"), (int, float)) and avg > 0:
        d = (float(now["value"]) / avg - 1) * 100
        line += f"; the P/E now is {abs(d):.1f}% {'above' if d >= 0 else 'below'} it"
    out.append(line + f" [{src_v}]")
    if asked_years and asked_years > len(pairs):
        out.append(f"- {asked_years} years were asked; FinLit's company report holds {len(pairs)} for this company [{src_v}]")
    return out


def years_asked(question: str) -> Optional[int]:
    m = re.search(r"\b(\d{1,2}|five|ten|fifteen)[- ]year\b", norm(question))
    if not m:
        return None
    return int(m.group(1)) if m.group(1).isdigit() else NUMBERS[m.group(1)]


# ------------------------------------------------------------------------------------------------ against its peers
def peers_table(rows: List[Dict[str, Any]], key: str) -> List[str]:
    """One measure for the company (first) and its peers: a row each; a peer without the figure named under the table; a lender's cell says
    why once. Pure: tested."""
    from .cards import LENDER_LINES
    reasons = set(LENDER_LINES.values())
    lines = ["| Company | " + (rows[0]["figures"].get(key, ("", "", "", ""))[0] or key) + " | Period |", "|---|---|---|"]
    gone, why, srcs = [], {}, []
    for r in rows:
        f = r["figures"].get(key)
        if not f:
            gone.append(r["symbol"])
            continue
        label, shown, period, src = f
        if shown in reasons:
            why.setdefault(shown, []).append(r["symbol"])
            shown = "not shown for a lender"
        lines.append(f"| {r['name']} ({r['symbol']}) | {shown} | {period} |")
        if src not in srcs:
            srcs.append(src)
    for reason, syms in why.items():
        lines.append(f"Not shown for a lender (a bank or finance company): {', '.join(syms)}: {reason.split(': ', 1)[-1]}.")
    if gone:
        lines.append(f"Not shown: {', '.join(gone)} (FinLit's report has no figure for it).")
    lines.append("Source: " + "; ".join(srcs))
    return lines


# The measures the company's peers table shows for each peer, with the unit a company report gives them (the peers section's "figures").
PEER_TABLE_UNITS = {"pe": "x", "roe": "%", "debt_to_equity": "x"}


async def peer_rows(gw: Any, sym: str, syms: Sequence[str], key: str, peers: Any) -> List[Optional[Dict[str, Any]]]:
    """company_figures for the company and each peer; a peer whose own report is not held, or holds no such figure, takes it from the company's
    peers table (the coordinator, 27 Dec 2026: a missing extra never sinks a card), named as the table names it and its date said. A peer the
    table holds no figure for keeps its own row (named under the table). Never a figure the table does not show."""
    from . import cards
    rows = [await cards.company_figures(gw, s, [key]) for s in [sym] + list(syms)]
    table = (peers or {}).get("figures") if isinstance(peers, dict) else None
    named = {str(i.get("symbol") or "").upper(): str(i.get("name") or "").strip() for i in ((peers or {}).get("items") or []) if isinstance(i, dict)}
    if not isinstance(table, dict) or key not in PEER_TABLE_UNITS:
        return rows
    for i, s in enumerate(syms, start=1):
        if rows[i] is not None and key in rows[i]["figures"]:
            continue
        got = table.get(s) if isinstance(table.get(s), dict) else {}
        v = got.get(key)
        name = (rows[i] or {}).get("name") if rows[i] and rows[i].get("name") != s else None
        name = name or named.get(s) or C.display_name(s) or s
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            rows[i] = rows[i] or {"symbol": s, "name": name, "figures": {}, "missing": [key]}
            continue
        when = cards._day_of(got.get("as_of"))
        src = f"FinLit company report, peers table of {sym}"         # one source line; each row's date is in its Period
        rows[i] = {"symbol": s, "name": name, "missing": [],
                   "figures": {key: (cards.LABELS.get(key) or key, cards.fmt_unit(float(v), PEER_TABLE_UNITS[key]), f"as of {when}" if when else "", src)}}
    return rows


NUMBER_WORD = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def poss(name: str) -> str:
    """'Asian Paints'' for a name ending in s, else "Infosys's"-free: 'TCS'' / 'Titan's'. Pure."""
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def short_name(name: str) -> str:
    """'Asian Paints' from 'Asian Paints Ltd' (the first line names the company as a reader would). Pure."""
    return re.sub(r"\s+(?:Ltd\.?|Limited)$", "", (name or "").strip()) or name


def _median(vals: Sequence[float]) -> float:
    v = sorted(vals)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def _num_of(env: Dict[str, Any], key: str) -> Optional[float]:
    x = ((env or {}).get("latest") or {}).get(key) or {}
    v = x.get("value") if isinstance(x, dict) else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


async def valuation_lines(gw: Any, sym: str, name: str = "") -> List[str]:
    """M9 Q3, as the coordinator set it for row 03 (27 Dec 2026): the answer first ("Asian Paints trades at 48.9 times its yearly profit, above
    all four peers shown (23.6 to 40.3 times)", with its own five-year median when FinLit holds its P/E by year), then a table sorted from the
    highest P/E with five-year sales growth and ROE beside it, the peers' median, the dates once under the table, where it stands on growth and
    return on equity beside the same peers, and the limit once, last. Never cheap, expensive or attractive. [] when FinLit holds no P/E."""
    from . import cards
    ratios = await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios")
    pe_now = _num_of(ratios, "pe")
    if pe_now is None or pe_now <= 0:
        return []
    short = short_name(name or C.display_name(sym) or sym)
    try:
        peers = await gw.json(f"/api/stocks/{sym}/peers", subject="The peers")
    except Exception:          # no peers held: the company's own years stand
        peers = None
    # one set with the page (the coordinator, 27 Dec 2026): the company page's "Cheap or expensive?" card counts every peer of the peers answer
    # with a P/E, read from that answer; so does this card, and a peer's own report only fills what the peers answer does not hold
    listed = [s for s in ((peers or {}).get("symbols") or []) if isinstance(s, str) and s.upper() != sym]
    syms = listed[:MOST_ROWS - 1]
    table = (peers or {}).get("figures") if isinstance((peers or {}).get("figures"), dict) else {}
    items = {str(i.get("symbol") or "").upper(): i for i in ((peers or {}).get("items") or []) if isinstance(i, dict)}
    named = {k: str(i.get("name") or "").strip() for k, i in items.items()}
    own = {"symbol": sym, "name": name or short, "pe": pe_now, "growth": _num_of(ratios, "revenue_cagr_5y"), "roe": _num_of(ratios, "roe"), "own": True}
    rows: List[Dict[str, Any]] = [own]
    dates: List[str] = []
    from_table = False
    for s in syms:
        item = items.get(s) or {}
        t = table.get(s) if isinstance(table.get(s), dict) else {}
        held = bool(item) or bool(t)                     # the peers answer speaks of this peer: its P/E and ROE are the page's, even when blank
        r = None if held and ("pe" in item or "pe" in t) and ("roe" in item or "roe" in t) and "sales_cagr" in t else \
            await cards.company_figures(gw, s, ["pe", "roe", "revenue_cagr_5y"])
        figs = (r or {}).get("figures") or {}

        def val(key: str, tkey: str, page: bool) -> Optional[float]:
            nonlocal from_table
            for src in ((item, t) if page else (t,)):
                if tkey in src:
                    v = src.get(tkey)
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        from_table = True
                        return float(v)
                    return None                          # the page shows none: never filled from elsewhere
            return _num(figs[key][1]) if key in figs else None
        row = {"symbol": s, "name": named.get(s) or ((r or {}).get("name") if r and r.get("name") != s else None) or C.display_name(s) or s,
               "pe": val("pe", "pe", True), "growth": val("revenue_cagr_5y", "sales_cagr", False), "roe": val("roe", "roe", True)}
        if row["pe"] is not None and ("pe" in item or "pe" in t) and t.get("as_of"):
            dates.append(str(t["as_of"]))
        rows.append(row)
    peers_pe = [r["pe"] for r in rows[1:] if r["pe"] is not None and r["pe"] > 0]
    for s in listed[MOST_ROWS - 1:]:                      # beyond the table's ten rows: counted, from the peers answer alone, as the page counts them
        item = items.get(s) or {}
        t = table.get(s) if isinstance(table.get(s), dict) else {}
        v = item.get("pe") if "pe" in item else t.get("pe")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            peers_pe.append(float(v))
    more = len(peers_pe) > len([r for r in rows[1:] if r["pe"] is not None and r["pe"] > 0])
    vh = (ratios or {}).get("valuationHistory") or {}
    pairs = [(p, v) for p, v in zip(vh.get("periods") or [], (vh.get("rows") or {}).get("pe") or []) if isinstance(v, (int, float)) and v > 0][-5:]
    parts = []
    if peers_pe:
        k, n = sum(1 for p in peers_pe if pe_now > p), len(peers_pe)
        span = f"{min(peers_pe):.1f} to {max(peers_pe):.1f} times"
        word = NUMBER_WORD.get(n, str(n))
        every = "both" if n == 2 else f"all {word}"
        seen = "with a P/E" if more else "shown"
        rel = (f"above {every} peers {seen}" if k == n else f"below {every} peers {seen}" if k == 0 else f"above {k} of the {word} peers {seen}")
        if n == 1:
            rel = f"{'above' if k else 'below'} the one peer shown"
        parts.append(f"{rel} ({span})")
    if pairs:
        mid = _median([v for _, v in pairs])
        d = (pe_now / mid - 1) * 100
        yrs = "five-year" if len(pairs) == 5 else f"{len(pairs)}-year"
        parts.append(f"{abs(d):.0f}% {'above' if d >= 0 else 'below'} its own {yrs} median ({mid:.1f} times, {pairs[0][0]} to {pairs[-1][0]})")
    lines = [f"{short} trades at {pe_now:.1f} times its yearly profit" + (", " + " and ".join(parts) if parts else "") + "."]
    shown = sorted([r for r in rows if r["pe"] is not None and r["pe"] > 0], key=lambda r: -r["pe"])
    if len(shown) > 1:
        cell = lambda v, unit: f"{v:.1f}{unit}" if v is not None else "not held"          # noqa: E731
        cols = [(k, h, u) for k, h, u in (("growth", "Sales growth, 5 years", "% a year"), ("roe", "ROE", "%")) if any(r[k] is not None for r in shown)]
        head = ["Company", "P/E"] + [h for _, h, _ in cols]
        lines += ["", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        lines += ["| " + " | ".join([str(r["name"]), f"{r['pe']:.1f}×"] + [cell(r[k], u) for k, _, u in cols]) + " |" for r in shown]
        gone = [str(r["name"]) for r in rows[1:] if not (r["pe"] is not None and r["pe"] > 0)]
        if gone:
            lines.append(f"Not shown: {', '.join(gone)} (no P/E held: a loss, or no figure).")
        lines.append(f"Peers' median P/E: {_median(peers_pe):.1f} times, over the {len(peers_pe)} peer{'' if len(peers_pe) == 1 else 's'} with a P/E"
                     + (f"; the table shows the first {NUMBER_WORD.get(len(syms), len(syms))} its report lists." if more else "."))
        when = ""
        if dates:
            days = sorted({cards._day_of(x) for x in dates if cards._day_of(x)})
            when = (f", {days[0]}" if len(days) == 1 else f", {days[0].rsplit(' ', 2)[0]} to {days[-1]}") if days else ""
        what = "; ".join(["P/E: the last 12 months"] + [{"growth": "sales growth: a year, over five years", "roe": "ROE: the last 12 months"}[k]
                                                           for k, _, _ in cols])
        lines.append(f"{what}. {poss(short)} from its company report"
                     + (f"; its peers' from FinLit's peers table of {sym}{when}" if from_table else "; its peers' from their company reports")
                     + f". [{_src(ratios, 'ratios')}" + ("; FinLit company report, peers table]" if from_table else "]"))
        beside = []
        for key, what in (("growth", "its sales grew {v:.1f}% a year over five years"), ("roe", "it earned {v:.1f}% on its shareholders' money")):
            theirs = [r[key] for r in shown if not r.get("own") and r[key] is not None]
            if own[key] is not None and theirs:
                beside.append(what.format(v=own[key]) + f" (peers {min(theirs):.1f}% to {max(theirs):.1f}%)")
        if beside:
            lines.append(f"- Beside the same peers: {'; '.join(beside)}. [FinLit company reports]")
    if not pairs:
        lines.append(f"- No P/E by year is held for {short}, so its own past can't be compared. [{_src(ratios, 'valuation history')}]")
    return lines


def _num(shown: str) -> Optional[float]:
    m = re.search(r"-?\d[\d,]*\.?\d*", shown or "")
    return float(m.group(0).replace(",", "")) if m else None


async def value_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The card, or None: not these asks, not one company, or nothing FinLit holds."""
    kind = asks_value(question)
    if kind is None:
        return None
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if len(found) > 1:
        return None
    if found:
        sym = found[0]
    elif page_symbol and POINTS.search(norm(question)):
        sym = page_symbol.upper()
    else:
        return None
    from . import cards
    from .tools import ToolError
    try:
        stock = await gw.json(f"/api/stocks/{sym}", subject=f"The company {sym}")
    except ToolError:          # read only for the display name: a summary that cannot be read never sinks the card; the company list's name, else the symbol
        stock = None
    name = ((stock or {}).get("profile") or {}).get("name") or C.display_name(sym) or sym     # else FinLit's company list, else the symbol
    pages = [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}]
    q = norm(question)
    if kind == "debt":
        if await cards._is_lender(gw, sym):
            lines = [f"- Borrowings, debt to equity and interest coverage: {cards.LENDER_RATIO_WHY.replace('this ratio', 'these')} [FinLit company report]"]
        else:
            lines = debt_lines(await gw.json(f"/api/stocks/{sym}/financials", subject="The financial statements"),
                               await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios"), bool(SERVICE.search(q)))
        head, sources = f"{name} ({sym}): its debt, from its FinLit company report:", ["get_financials", "get_ratios"]
    elif kind == "pe_history":
        lines = pe_lines(await gw.json(f"/api/stocks/{sym}/ratios", subject="The ratios"), years_asked(question))
        head, sources = f"{name} ({sym}): its P/E now and in earlier years, from its FinLit company report:", ["get_ratios"]
    elif kind == "valuation":           # the answer first (row 03, the coordinator, 27 Dec 2026): no heading line above it
        lines = await valuation_lines(gw, sym, name)
        head, sources = "", ["get_ratios", "get_company_section"]
    else:
        from .pagecards import trend_metric
        key = trend_metric(q) or ""
        peers = await gw.json(f"/api/stocks/{sym}/peers", subject="The peers")
        syms = [s for s in ((peers or {}).get("symbols") or []) if isinstance(s, str) and s.upper() != sym][:MOST_PEERS]
        if not syms:
            return None
        rows = await peer_rows(gw, sym, syms, key, peers)
        if rows[0] is None or key not in rows[0]["figures"]:
            return None                                # the company's own figure is blank: the written answer says why
        rows = [r for r in rows if r is not None]
        lines = peers_table(rows, key)
        head = f"{name} ({sym}) and the peers its FinLit company report lists, side by side from each one's report:"
        sources = ["get_ratios", "get_company_section"]
        pages += [{"to": f"/stocks/{s}", "label": f"{s} company report"} for s in syms[:3]]
    if not lines:
        return None
    return {"kind": "value", "text": "\n".join(([head] if head else []) + lines), "pages": pages[:4], "sources": sources, "shared": False,
            "subject": {"kind": "company", "id": sym}}
