"""Task #775 (FinLit AI plan D16): actions from chat, each one confirmed by the member with a button, never done silently.

Until now every FinLit AI tool only read. A member can now ask the chat to:
  - add companies to a watchlist, or take them off ("add TCS and Infosys to my watchlist", "remove Wipro from my IT watchlist");
  - set an alert on the existing alert engine ("alert me when TCS falls below 3,500", "notify me if Reliance moves 5% in a day",
    "tell me when HDFC Bank's results are due", "alert me on any new filing by Infosys");
  - save a screen the answer ran (the screener filters the model used in `screen_stocks`), as a saved screen of the Stock screener.

How it stays safe:
  - The question is read by rules here (no model, nothing counted, nothing cached). The server only PROPOSES: an `action` event with what would
    change, in words. Nothing changes until the member presses the button in the panel.
  - The button calls the site's OWN routes from the member's browser (PUT /api/me/watchlist through the watchlist store, POST /api/alerts,
    the saved screens store and PUT /api/me/screens), with the member's session and CSRF token: the same plan limits, the same checks, the same
    lists the pages show. A watchlist is saved whole by the browser, so a write from the server could be overwritten by an older copy there;
    that is why the server never writes the member's lists itself.
  - Every proposal and what the member did with it is one row of `ask_actions` (migration 274): kind, the details shown, proposed / done /
    cancelled / failed / undone. Scoped to the member, deleted with the account, kept 180 days.
  - Alerts are checked here first against the plan (alertengine.allowed): a metric outside the plan is said with the plan that has it, and no
    button is offered. The current value is read so the card can say where the measure stands now and whether the condition is already met.

Describe, never advise: an alert or a watchlist is the member's own choice; the words never say a level is good, cheap or a target."""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .. import alertengine as eng
from ..mcp.gateway import Gateway, ToolError
from . import companies

log = logging.getLogger("finlit.ask.actions")

RETENTION_DAYS = 180
KINDS = ("watch_add", "watch_remove", "alert_set", "screen_save")
NOTE = "Nothing changes until you press the button."

# The question is cut to single spaces before these are read (detect), so each pattern uses one literal space: no two optional spaces next to each
# other, which keeps every match linear in the question's length (at most 300 characters).
_WATCH = r"watch(?:-| )?lists?"
# "how do I add a stock to my watchlist?" is a question about the site, answered as before; "can you add TCS ..." and "please add ..." are asks
_HELP = re.compile(r"^(?:how|what|why|where|when|which|who|whose|is|are|does|did|do i|do you|can i|could i|should|would i|will)\b", re.I)
_POLITE = re.compile(r"^(?:(?:please|pls|kindly) )?(?:can|could|would|will) you\b|^(?:please|pls|kindly)\b", re.I)
_LIST = r"(?P<list>(?:[A-Za-z0-9&'\-]+ ){0,4}?)"
_NAMED = r"(?: (?:called|named|list) [\"“']?(?P<named>[^\"”'?.!]{1,28}))?"
_ADD = re.compile(r"\b(?:add|put|include|save|keep|place|pin|move) (?P<what>.+?) (?:to|in|into|on|onto|under) (?:(?:my|the|a|an) )?" + _LIST + _WATCH + _NAMED, re.I)
_REMOVE = re.compile(r"\b(?:remove|delete|drop|take|unwatch|clear) (?P<what>.+?) (?:out of|off of|off|from|out from) (?:all )?(?:(?:my|the) )?(?:all )?"
                     + _LIST + _WATCH + _NAMED, re.I)
_STRONG_LEAD = re.compile(r"\b(?:alert|notify|ping|warn)\s+me\b|\bset\s+(?:up\s+)?(?:an?\s+|my\s+|the\s+)?(?:price\s+)?alerts?\b|"
                          r"\b(?:create|add|make|put)\s+(?:an?\s+)?(?:price\s+)?alert\b|^\s*(?:price\s+)?alert\b", re.I)
_WEAK_LEAD = re.compile(r"\b(?:tell|remind|inform|message|email|mail)\s+me\s+(?:\d{1,2}\s+days?\s+)?(?:when|if|once|whenever|as\s+soon\s+as|the\s+moment|before)\b", re.I)
_THIS = re.compile(r"^\s*(?:this|it|this\s+(?:company|stock|share|one)|that(?:\s+(?:company|stock|share|one))?|the\s+(?:company|stock|share))\s*$", re.I)
_SAVE_SCREEN = re.compile(r"\bsave (?:(?:this|the|that|my|these) )?(?:screen|screener|filters?|search)\b", re.I)

# The alert's condition. Below / above are plain; "crosses", "reaches", "hits" take the side from where the measure stands now.
_BELOW = re.compile(r"\b(?:below|under|beneath|less\s+than|lower\s+than|falls?|falling|fell|drops?|dropping|dips?|declines?|slips?|sinks?|goes\s+down|comes\s+down|"
                    r"crash(?:es)?|tanks?|down)\b", re.I)
_ABOVE = re.compile(r"\b(?:above|over|more\s+than|higher\s+than|greater\s+than|exceeds?|rises?|rising|rose|climbs?|jumps?|gains?|goes\s+up|"
                    r"surges?|breaks?\s+out|up)\b", re.I)
_CROSS = re.compile(r"\b(?:cross(?:es)?|reach(?:es)?|hits?|touch(?:es)?|at|to|is|becomes?|trades?\s+at|moves?)\b", re.I)
_DAY = re.compile(r"\b(?:in\s+a\s+(?:single\s+)?day|in\s+one\s+day|today|intraday|a\s+day|daily|in\s+a\s+session|day)\b", re.I)
_EITHER = re.compile(r"\b(?:moves?|swings?|either\s+way|any\s+direction|up\s+or\s+down)\b", re.I)
_RESULTS = re.compile(r"\b(?:results?|earnings|quarterly\s+numbers|q[1-4]\s+numbers)\b", re.I)
_FILING = re.compile(r"\b(?:filings?|announcements?|announces?|files|disclosures?|corporate\s+announcements?)\b", re.I)
_NUM = re.compile(r"(?<![A-Za-z0-9])(?:₹|rs\.?\s*|inr\s*)?(-?\d{1,3}(?:,\d{2,3})+|-?\d+)(?:\.(\d+))?\s*(%|percent|per\s*cent|k\b|cr\b|crores?\b|x\b|×)?", re.I)
_DAYS = re.compile(r"\b(\d{1,2})\s*days?\b", re.I)
# The measure, by its words; the price when none is named. Each maps to an alert engine metric (alertengine.METRICS).
METRIC_WORDS: List[Tuple[str, "re.Pattern[str]"]] = [
    ("prism_final", re.compile(r"\bprism\b", re.I)),
    ("pe", re.compile(r"\bp\s*/\s*e\b|\bpe\b|\bpe\s+ratio\b|price[\s-]+to[\s-]+earnings", re.I)),
    ("pb", re.compile(r"\bp\s*/\s*b\b|\bpb\b|price[\s-]+to[\s-]+book", re.I)),
    ("rsi14", re.compile(r"\brsi\b", re.I)),
    ("dividend_yield", re.compile(r"\bdividend\s+yield\b", re.I)),
    ("market_cap", re.compile(r"\bmarket\s+(?:cap|capitali[sz]ation|value)\b|\bm-?cap\b", re.I)),
    ("roe", re.compile(r"\broe\b|return\s+on\s+equity", re.I)),
    ("roce", re.compile(r"\broce\b|return\s+on\s+capital", re.I)),
    ("debt_to_equity", re.compile(r"\bdebt[\s-]+to[\s-]+equity\b|\bd\s*/\s*e\b", re.I)),
]
DEFAULT_RESULT_DAYS = 7


@dataclass
class Intent:
    kind: str                          # one of KINDS
    what: str = ""                     # the companies as written ("TCS and Infosys", "this")
    list_name: Optional[str] = None    # a watchlist named in the question ("IT")
    metric: Optional[str] = None       # alert: alertengine metric
    op: Optional[str] = None           # alert: above | below | event | cross (the side read from the current value)
    value: Optional[float] = None      # alert: the level, in the metric's unit
    missing: List[str] = field(default_factory=list)   # what the question did not say ("value")


def _is_command(q: str) -> bool:
    return not _HELP.search(q) or bool(_POLITE.search(q))


def _list_name(m: "re.Match[str]") -> Optional[str]:
    named = (m.group("named") or "").strip()
    if named:
        return named[:28]
    raw = re.sub(r"\b(?:my|the|a|an|all|own|main|default|stock|stocks|share|shares|company)\b", " ", m.group("list") or "", flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" -'")
    return raw[:28] or None


def _number(raw: "re.Match[str]") -> Tuple[float, str]:
    whole = raw.group(1).replace(",", "")
    v = float(whole + ("." + raw.group(2) if raw.group(2) else ""))
    unit = (raw.group(3) or "").lower().replace(" ", "")
    if unit == "k":
        v *= 1000
    return v, ("%" if unit in ("%", "percent", "percent") or unit.startswith("per") else "cr" if unit.startswith("cr") else unit)


def _numbers(q: str) -> List[Tuple[int, float, str]]:
    """(position, value, unit) of every amount in the question; the digits inside a name ("3M India", "Q2", "RSI 14") are not amounts."""
    out = []
    for m in _NUM.finditer(q):
        before = q[max(0, m.start() - 4):m.start()].lower()
        if re.search(r"\bq$|\bfy$|rsi\s*\($|rsi\s*$", before) and not m.group(3):
            continue
        out.append((m.start(), *_number(m)))
    return out


def detect(question: str) -> Optional[Intent]:
    """The action the question asks for, or None for an ordinary question (answered exactly as before)."""
    q = " ".join((question or "").split())
    if not q or len(q) > 300:
        return None
    m = _REMOVE.search(q)
    if m and _is_command(q):
        return Intent("watch_remove", what=m.group("what").strip(), list_name=_list_name(m))
    m = _ADD.search(q)
    if m and _is_command(q):
        return Intent("watch_add", what=m.group("what").strip(), list_name=_list_name(m))
    if _SAVE_SCREEN.search(q) and _is_command(q):
        return Intent("screen_save")
    if (_STRONG_LEAD.search(q) or _WEAK_LEAD.search(q)) and _is_command(q):
        return _alert(q)
    return None


def _alert(q: str) -> Intent:
    nums = _numbers(q)
    metric = next((k for k, rx in METRIC_WORDS if rx.search(q)), None)
    if not nums and _RESULTS.search(q) and metric is None:
        days = _DAYS.search(q)
        return Intent("alert_set", metric="result_soon", op="event", value=float(min(60, max(1, int(days.group(1))))) if days else float(DEFAULT_RESULT_DAYS))
    if _RESULTS.search(q) and _DAYS.search(q) and metric is None:
        return Intent("alert_set", metric="result_soon", op="event", value=float(min(60, max(1, int(_DAYS.search(q).group(1))))))
    if not nums and _FILING.search(q) and metric is None:
        return Intent("alert_set", metric="new_filing", op="event")
    below, above = _BELOW.search(q), _ABOVE.search(q)
    # where the condition starts: the amount after the direction word is the level ("when RSI(14) goes below 30" is 30)
    start = min([x.start() for x in (below, above, _CROSS.search(q)) if x] or [0])
    after = [n for n in nums if n[0] >= start] or nums
    if not after:
        return Intent("alert_set", metric=metric or "price", op="below" if below and not above else "above" if above and not below else "cross", missing=["value"])
    _, value, unit = after[0]
    if unit == "%" and metric is None:              # a move in a day ("falls 5% in a day", "moves 5%")
        if _EITHER.search(q) and not (below and not above) and not (above and not below):
            return Intent("alert_set", metric="move_abs", op="above", value=abs(value))
        if below and not above:
            return Intent("alert_set", metric="change_pct", op="below", value=-abs(value))
        if above and not below:
            return Intent("alert_set", metric="change_pct", op="above", value=abs(value))
        return Intent("alert_set", metric="move_abs", op="above", value=abs(value))
    op = "below" if below and not above else "above" if above and not below else "cross"
    if below and above:                              # both kinds of word: the one nearest before the amount decides ("goes up ... falls below 30")
        lo = [x.start() for x in _BELOW.finditer(q) if x.start() < after[0][0]]
        hi = [x.start() for x in _ABOVE.finditer(q) if x.start() < after[0][0]]
        op = "below" if (max(lo) if lo else -1) > (max(hi) if hi else -1) else "above"
    return Intent("alert_set", metric=metric or "price", op=op, value=value)


def _target_symbols(intent: Intent, question: str) -> str:
    """The words to look for companies in: the 'what' of a watchlist ask; for an alert, the question without its measure and amounts."""
    if intent.kind in ("watch_add", "watch_remove"):
        return intent.what
    t = _NUM.sub(" ", question)
    for _, rx in METRIC_WORDS:
        t = rx.sub(" ", t)
    return t


async def companies_in(gw: Gateway, text: str, limit: int = 5) -> List[str]:
    """Symbols named in `text` (companies.find: names, short names, symbols in capitals); in a command a lower-case symbol written alone counts
    too ("add tcs to my watchlist"), as does a whole name in any case."""
    try:
        names, symbols = await companies.load(gw)
    except ToolError:
        return []
    found = companies.find(text, names, symbols, limit)
    for tok in re.findall(r"[A-Za-z0-9&\-]+", text or ""):
        up = tok.upper()
        if len(found) >= limit:
            break
        if up in symbols and up not in found and len(up) >= 3 and up.lower() not in companies.COMMON and up.lower() not in companies.ORDINARY \
                and up.lower() not in {"and", "the", "add", "put", "from", "into", "list", "watch", "alert", "price", "when", "below", "above", "remove"}:
            found.append(up)
    return sorted(found, key=lambda sym: _where(text, sym, names))


def _where(text: str, sym: str, names: List[Tuple[str, str, bool]]) -> int:
    """Where a company is written in the text, so "TCS and Wipro" stay in that order."""
    low, flat = (text or "").lower(), companies.norm(text)
    spots = [low.find(sym.lower())] + [flat.find(k) for k, s, _ in names if s == sym] + \
            [flat.find(a) for a, s in companies.ALIASES.items() if s == sym]
    spots = [x for x in spots if x >= 0]
    return min(spots) if spots else 10_000


async def names_of(pool, symbols: List[str]) -> Dict[str, str]:
    """Each company's name as the site shows it, legal ending dropped ('Tata Consultancy Services')."""
    if not symbols:
        return {}
    try:
        async with pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", symbols)
    except Exception:
        return {}
    return {r["symbol"]: short_name(r["name"]) for r in rows if r["name"]}


def short_name(name: str) -> str:
    n = re.sub(r"\s+(?:Limited|Ltd\.?|Corporation|Corp\.?)\s*$", "", (name or "").strip(), flags=re.I).strip()
    return n or name


def who(sym: str, names: Dict[str, str]) -> str:
    n = names.get(sym)
    if not n:
        return sym
    return n if n.upper() == sym else f"{n} ({sym})"     # "Wipro", not "Wipro (WIPRO)"


def joined(items: List[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def fmt_value(metric: str, v: Optional[float]) -> str:
    if v is None:
        return ""
    unit = eng.METRICS[metric]["unit"]
    n = f"{abs(v):,.2f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{abs(v):,.0f}"
    sign = "-" if v < 0 else ""
    if unit == "₹":
        return f"₹{sign}{n}"
    if unit == "Cr":
        return f"₹{sign}{n} Cr"
    return f"{sign}{n}{'' if not unit else unit if unit in ('%', '×') else ' ' + unit}"


def condition_text(metric: str, op: str, value: Optional[float]) -> str:
    """'the price falls below ₹3,500', 'the day's move is 5% or more either way', 'results are due within 7 days'."""
    label = eng.METRICS[metric]["label"]
    if metric == "result_soon":
        return f"its results are due within {int(value or DEFAULT_RESULT_DAYS)} days"
    if metric == "new_filing":
        return "it makes a new filing"
    if metric == "move_abs":
        return f"the price moves {fmt_value('change_pct', value)} or more in a day, either way"
    if metric == "change_pct":
        return f"the price {'falls' if op == 'below' else 'rises'} {fmt_value('change_pct', abs(value or 0))} or more in a day"
    the = "the price" if metric == "price" else f"the {label}" if label[:1].islower() else label
    return f"{the} {'falls below' if op == 'below' else 'rises above'} {fmt_value(metric, value)}"


async def record(pool, user_id: str, kind: str, detail: Dict[str, Any]) -> str:
    """One row per proposal (proposed); the member's old rows beyond 180 days go on the same write. Never blocks the reply."""
    aid = uuid.uuid4().hex
    try:
        async with pool.acquire() as conn:
            await conn.execute("INSERT INTO ask_actions (id, user_id, kind, detail) VALUES ($1, $2, $3, $4::jsonb)", aid, user_id, kind,
                               json.dumps(detail, default=str)[:4000])
            await conn.execute("DELETE FROM ask_actions WHERE user_id = $1 AND created_at < now() - make_interval(days => $2)", user_id, RETENTION_DAYS)
    except Exception:
        log.exception("ask actions: the proposal could not be kept")
    return aid


OUTCOMES = ("done", "cancelled", "failed", "undone")


async def outcome(pool, user_id: str, aid: str, status: str, code: Optional[str]) -> bool:
    async with pool.acquire() as conn:
        r = await conn.execute("UPDATE ask_actions SET status = $3, code = $4, decided_at = now() WHERE id = $1 AND user_id = $2",
                               aid, user_id, status, (code or None))
    return r.endswith(" 1")


async def summary(pool, days: int) -> Dict[str, Any]:
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT kind, status, count(*) AS n FROM ask_actions WHERE created_at > now() - make_interval(days => $1) "
                                "GROUP BY kind, status ORDER BY kind, status", days)
    return {"days": days, "rows": [{"kind": r["kind"], "status": r["status"], "n": r["n"]} for r in rows]}


# ------------------------------------------------------------------------------------------------ the proposals
def reply(text: str, *, action: Optional[Dict[str, Any]] = None, clarify: Optional[Dict[str, Any]] = None,
          pages: Optional[List[Dict[str, str]]] = None, symbol: Optional[str] = None) -> Dict[str, Any]:
    return {"text": text, "action": action, "clarify": clarify, "pages": pages or [], "symbol": symbol}


def _options_for(question: str, word: str, picks: List[Tuple[str, str]]) -> List[Dict[str, str]]:
    """The same ask with the company named in full, one per company: tapping one sends it."""
    out = []
    for sym, name in picks:
        rx = re.compile(r"\b" + re.escape(word) + r"\b", re.I)
        ask = rx.sub(name, question, count=1) if rx.search(question) else f"{question.rstrip(' ?.!')} ({name})"
        out.append({"label": f"{name} ({sym})" if name.upper() != sym else sym, "ask": ask[:1000]})
    return out


async def watch(intent: Intent, *, gw: Gateway, pool, user_id: str, question: str, page_symbol: Optional[str]) -> Dict[str, Any]:
    from . import clarify   # here: clarify reads this module's helpers
    adding = intent.kind == "watch_add"
    syms: List[str] = []
    if _THIS.match(intent.what or "") and page_symbol:
        syms = [page_symbol]
    else:
        syms = await companies_in(gw, intent.what, 5)
    if not syms:
        ask_back = await clarify.company_options(gw, pool, intent.what, question)
        if ask_back:
            return reply(ask_back["text"], clarify=ask_back)
        hint = "add TCS and Infosys to my watchlist" if adding else "remove Wipro from my watchlist"
        return reply(f"Which company should be {'added' if adding else 'taken off'}? FinLit AI could not find a listed company in “{intent.what[:60]}”. "
                     f"Name it as the search box knows it, for example “{hint}”.", pages=[{"to": "/watchlist", "label": "Open your watchlists"}])
    names = await names_of(pool, syms)
    listed = joined([who(s, names) for s in syms])
    where = f"your watchlist “{intent.list_name}”" if intent.list_name else "your watchlist"
    text = (f"Add {listed} to {where}?" if adding else f"Take {listed} off {where if intent.list_name else 'your watchlists'}?")
    action = {"kind": intent.kind, "title": "Add to watchlist" if adding else "Remove from watchlist",
              "text": text, "symbols": syms, "names": {s: names.get(s, s) for s in syms},
              "list": {"name": intent.list_name} if intent.list_name else None,
              "confirm": "Add to watchlist" if adding else "Remove", "note": NOTE}
    action["id"] = await record(pool, user_id, intent.kind, {k: action[k] for k in ("symbols", "list")})
    return reply(text, action=action, pages=[{"to": "/watchlist", "label": "Open your watchlists"}], symbol=syms[0] if len(syms) == 1 else None)


async def alert(intent: Intent, *, gw: Gateway, pool, ctx, question: str, page_symbol: Optional[str]) -> Dict[str, Any]:
    from . import clarify
    syms = await companies_in(gw, _target_symbols(intent, question), 3)
    if not syms and page_symbol:
        syms = [page_symbol]
    if not syms:
        ask_back = await clarify.company_options(gw, pool, _target_symbols(intent, question), question)
        if ask_back:
            return reply(ask_back["text"], clarify=ask_back)
        return reply("Which company is the alert for? Name it with the condition, for example “alert me when TCS falls below 3,500” or "
                     "“tell me when Infosys's results are due”.", pages=[{"to": "/alerts", "label": "Open your alerts"}])
    names = await names_of(pool, syms)
    if len(syms) > 1:                                  # one alert is for one company: which one?
        opts = [{"label": who(s, names), "ask": re.sub(r"\s+", " ", _only(question, s, syms, names))[:1000]} for s in syms]
        return reply("Which company is this alert for?", clarify={"question": "Which company is this alert for?", "options": opts, "skip": None})
    sym = syms[0]
    metric = intent.metric or "price"
    meta = eng.METRICS[metric]
    plan = getattr(ctx, "plan", "basic") or "basic"
    if not eng.allowed(plan, metric):
        from ..auth.entitlements import part_of
        return reply(f"Alerts on the {meta['label']} are part of {part_of(meta['tier'])}. The price, day-move, 52-week and results-due alerts are on "
                     f"every plan.", pages=[{"to": "/plans", "label": "See the plans"}], symbol=sym)
    current: Optional[float] = None
    if intent.op != "event":
        try:
            async with pool.acquire() as conn:
                current = await eng.current_value(conn, sym, metric)
        except Exception:
            current = None
    if "value" in intent.missing:
        t, c = _value_options(sym, names, metric, intent.op, current, question)
        return reply(t, clarify=c, symbol=sym)
    op = intent.op or "above"
    if op == "cross":                                   # "when TCS hits 4,000": the side from where it stands now
        if current is None:
            return reply(f"Should the alert fire when {who(sym, names)}'s {'price' if metric == 'price' else meta['label']} rises above "
                         f"{fmt_value(metric, intent.value)} or falls below it?",
                         clarify={"question": "Which way?", "skip": None, "options": [
                             {"label": f"Rises above {fmt_value(metric, intent.value)}", "ask": f"alert me when {sym} {'' if metric == 'price' else meta['label'] + ' '}rises above {intent.value:g}"},
                             {"label": f"Falls below {fmt_value(metric, intent.value)}", "ask": f"alert me when {sym} {'' if metric == 'price' else meta['label'] + ' '}falls below {intent.value:g}"}]},
                         symbol=sym)
        op = "above" if (intent.value or 0) > current else "below"
    if op not in meta["ops"]:
        op = meta["ops"][0]
    cond = condition_text(metric, op, intent.value)
    now_line = ""
    met = False
    if current is not None and op in ("above", "below") and intent.value is not None:
        met = current >= intent.value if op == "above" else current <= intent.value
        now_line = f" It is {fmt_value(metric, current)} now" + (", so the condition is already met: the alert fires at the next check." if met else ".")
    text = f"Set an alert on {who(sym, names)}: tell you when {cond}?{now_line}"
    body = {"symbol": sym, "metric": metric, "op": op, "value": intent.value if op != "event" or metric == "result_soon" else None,
            "channels": ["app"], "repeat": "once", "note": "Set from FinLit AI"}
    if metric == "new_filing":
        body["value"] = None
    action = {"kind": "alert_set", "title": "Set an alert", "text": text, "symbols": [sym], "names": {sym: names.get(sym, sym)},
              "alert": body, "current": current, "met": met, "confirm": "Set alert", "note": NOTE}
    action["id"] = await record(pool, ctx.user_id, "alert_set", {"alert": body})
    return reply(text, action=action, pages=[{"to": "/alerts", "label": "Open your alerts"}], symbol=sym)


def _only(question: str, keep: str, syms: List[str], names: Dict[str, str]) -> str:
    """The alert question with only one of the companies it named ("alert me when TCS or Infosys falls below 3,000" -> one per company)."""
    out = question
    for s in syms:
        if s == keep:
            continue
        for w in {s, names.get(s, s), names.get(s, s).split()[0]}:
            out = re.sub(r"\b" + re.escape(w) + r"\b", " ", out, flags=re.I)
    out = re.sub(r"\b(?:and|or|,)\s*(?=\b(?:falls?|drops?|rises?|goes|crosses|hits|reaches|is|moves?)\b)", " ", out, flags=re.I)
    return out if keep in out.upper() or names.get(keep, keep).split()[0].lower() in out.lower() else f"{out} ({keep})"


def _value_options(sym: str, names: Dict[str, str], metric: str, op: Optional[str], current: Optional[float], question: str) -> Tuple[str, Dict[str, Any]]:
    """An alert without a level: one tap picks one. For the price, 5% and 10% either side of where it is now, plus results and filings."""
    label = "price" if metric == "price" else eng.METRICS[metric]["label"]
    opts: List[Dict[str, str]] = []
    if metric == "price" and current:
        for pct, side in ((5, "below"), (10, "below"), (5, "above"), (10, "above")):
            if op in ("below", "above") and side != op:
                continue
            lvl = round(current * (1 - pct / 100) if side == "below" else current * (1 + pct / 100), 2 if current < 100 else 0)
            opts.append({"label": f"{'Falls' if side == 'below' else 'Rises'} {pct}% to {fmt_value('price', lvl)}",
                         "ask": f"alert me when {sym} {'falls below' if side == 'below' else 'rises above'} {lvl:g}"})
    if metric == "price":
        opts += [{"label": "Moves 5% in a day", "ask": f"alert me when {sym} moves 5% in a day"},
                 {"label": "Results due within 7 days", "ask": f"alert me when {sym} results are due"}]
    text = (f"At what level should the alert on {who(sym, names)}'s {label} fire?"
            + (f" It is {fmt_value(metric, current)} now." if current is not None else "")
            + " Pick one, or write it, for example “alert me when " + sym + (" falls below 3,500”." if metric == "price" else " " + label + " goes below 20”."))
    return text, {"question": f"Which alert on {sym}?", "options": opts[:6], "skip": None}


# ---- save a screen: the filters the answer's own screen_stocks call used (never the model's words)
CAP_RANGES = {"Large": {"min": 75000}, "Mid": {"min": 25000, "max": 75000}, "Small": {"min": 10000, "max": 25000}, "Micro": {"max": 10000}}
_LABELS = {"market_cap": "market cap", "price": "price", "pe": "P/E", "pb": "P/B", "roe": "ROE", "roce": "ROCE", "operating_margin": "operating margin",
           "debt_to_equity": "debt to equity", "dividend_yield": "dividend yield", "sales_cagr": "sales growth", "profit_cagr": "profit growth",
           "return_1y": "1-year return", "return_1m": "1-month return", "change_pct": "day change"}


def screen_from_calls(calls: Any) -> Optional[Dict[str, Any]]:
    """The last screen_stocks call of an answer, as the Stock screener's saved state ({ranges, sectors, bands}) with a name made of its filters.
    None when the answer ran no screen, or the screen had nothing the screener can keep."""
    last = None
    for c in calls or []:
        try:
            name, args = c[0], c[1]
        except Exception:
            continue
        if name == "screen_stocks" and isinstance(args, dict):
            last = args
    if last is None:
        return None
    ranges: Dict[str, Dict[str, float]] = {}
    for k, v in (last.get("filters") or {}).items():
        if not isinstance(v, dict) or not re.fullmatch(r"[a-z0-9_]{1,30}", str(k)):
            continue
        r = {kk: float(vv) for kk, vv in v.items() if kk in ("min", "max") and isinstance(vv, (int, float)) and not isinstance(vv, bool)}
        if r:
            ranges[k] = r
    cap = last.get("cap")
    if isinstance(cap, str) and cap in CAP_RANGES and "market_cap" not in ranges:
        ranges["market_cap"] = {kk: float(vv) for kk, vv in CAP_RANGES[cap].items()}
    sector = last.get("sector")
    sectors = [sector.strip()[:80]] if isinstance(sector, str) and sector.strip() else []
    if not ranges and not sectors:
        return None
    parts = []
    for k, r in ranges.items():
        lab = _LABELS.get(k, k.replace("_", " "))
        if "min" in r and "max" in r:
            parts.append(f"{lab} {r['min']:g}-{r['max']:g}")
        elif "min" in r:
            parts.append(f"{lab} > {r['min']:g}")
        else:
            parts.append(f"{lab} < {r['max']:g}")
    if sectors:
        parts.insert(0, sectors[0])
    name = ", ".join(parts)
    name = (name[:37].rstrip(" ,") + "…") if len(name) > 38 else name
    left_out = [x for x in ("index", "query", "industry") if last.get(x)]     # task #895: the NSE industry filter (classification) is not a saved-screen field
    return {"name": name[:40] or "FinLit AI screen", "state": {"ranges": ranges, "sectors": sectors, "bands": []}, "leftOut": left_out}


async def screen_action(pool, user_id: str, screen: Dict[str, Any]) -> Dict[str, Any]:
    note = NOTE + (" The index filter is not part of a saved screen, so it is left out." if "index" in screen.get("leftOut", []) else "")
    note += " The NSE industry filter is not part of a saved screen, so it is left out." if "industry" in screen.get("leftOut", []) else ""
    action = {"kind": "screen_save", "title": "Save this screen", "text": f"Save this screen as “{screen['name']}” in your saved screens?",
              "screen": {"name": screen["name"], "state": screen["state"]}, "confirm": "Save screen", "note": note}
    action["id"] = await record(pool, user_id, "screen_save", {"screen": action["screen"]})
    return action


SAVE_SCREEN_HELP = ("FinLit AI saves the screen an answer ran. Ask for one first, for example “companies with ROE above 20% and debt to equity below "
                    "0.5”; under the answer, press “Save screen”. You can also build and save screens on the Stock screener.")


async def propose(intent: Intent, *, gw: Gateway, pool, ctx, question: str, page_symbol: Optional[str]) -> Dict[str, Any]:
    if intent.kind in ("watch_add", "watch_remove"):
        return await watch(intent, gw=gw, pool=pool, user_id=ctx.user_id, question=question, page_symbol=page_symbol)
    if intent.kind == "alert_set":
        return await alert(intent, gw=gw, pool=pool, ctx=ctx, question=question, page_symbol=page_symbol)
    return reply(SAVE_SCREEN_HELP, pages=[{"to": "/screener", "label": "Open the Stock screener"}])
