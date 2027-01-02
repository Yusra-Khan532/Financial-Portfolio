"""Task #751 (A1, the change spec of 16 Dec 2026): the "AI summary - SWOT" card on every mutual fund page.

What the spec asks, and how this file does it:
- **Written once per fund and kept** (`mf_ai_swot`, migration 255) by the mf-swot job; **never on a page view**: GET /api/mf/{code}/ai-swot only
  reads the stored row (and a payout option reads its Growth option's row, as its returns do on the page).
- **Written again only when the fund's data refreshes**: `fp` is a fingerprint of the inputs that change when the data does (the month of its
  returns, its size, expense ratio, exit load, managers, category, the date of its holdings disclosure) and of the prompt version. NAVs move
  every day, so the daily return figures are not part of it: a fund is written at most about once a month, with the date of its figures shown.
- **The cheapest fast model** (claude-haiku-5-5; MF_SWOT_MODEL changes it), one short call per fund, within a daily cap (MF_SWOT_PER_DAY,
  MF_SWOT_USD_PER_DAY); its cost is kept per fund and in the AI cost log (feature "mf-swot").
- **Input: only what the fund page shows**: category, plan, fund house, returns over 1, 3 and 5 years, the similar-fund medians the page compares
  them with ("At a glance"), volatility, the largest fall, the expense ratio, exit load, fund size, managers, and the holdings (count, top 10
  share, the five largest, the largest sectors). The Mutual Fund Score, its parts and rank are left out: they are Gold only, and this card is the
  same for every visitor (decision D-07 in docs/design/change-spec-751/CHECKLIST.md).
- **Nothing invented, nothing advised**: every line passes the guard before it is kept: no advice or prediction word (the portfolio SWOT's list,
  swot/words.py, plus will / expect / likely / forecast / outlook ...), no figure that is not in the input (swot/words.invented), one short line.
  A reply whose blocks lose every line is written once more with the problems named; if a block is still empty the fund is marked failed and
  its card stays hidden (tried again a day later, at most MAX_TRIES times for the same data).

Information only, not investment advice.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .ai_modes import feature as _ai_feature   # OWN-AI (24 Dec 2026): the job's own AI mode, "mf_swot"
from .swot import words as w

log = logging.getLogger("finlit.mf_ai_swot")
router = APIRouter()

PROMPT_VERSION = "mf-swot-1"
MODEL_DEFAULT = "claude-haiku-5-5"   # MF_SWOT_MODEL changes it: the cheapest fast model in the site's list (ask/engine.py CLAUDE_MODELS)
MAX_TOKENS = 600                     # four blocks of two short lines: about 150 tokens of JSON
MAX_WORDS = 12                       # one line on the card (two blocks a row on a laptop: about 80 characters)
PER_BLOCK = 2
PER_DAY = 2500                       # MF_SWOT_PER_DAY: funds written a day (the first fill of about 5,000 schemes takes two nights)
USD_PER_DAY = 3.0                    # MF_SWOT_USD_PER_DAY
MAX_TRIES = 3                        # for the same data; new data starts again
IST = timezone(timedelta(hours=5, minutes=30))
BLOCKS = ("s", "w", "o", "t")
BLOCK_NAME = {"s": "Strengths", "w": "Weaknesses", "o": "Opportunities", "t": "Threats"}
FOOTER = "AI-generated from fund data. Information only, not investment advice."
RULES = "rules"                      # the model name of a summary written by the rules (the no-model way): cost 0
TITLE, RULES_TITLE = "AI summary - SWOT", "Fund summary - SWOT"   # a card no model wrote is not called an AI summary
RULES_FOOTER = "Written by FinLit's rules from fund data. Information only, not investment advice."
NOT_WRITTEN = "No AI summary has been written for this fund yet."

# Predictions are not allowed either (A1.9: "descriptive of past data only ... no predictions"); advice words come from swot/words.ADVICE.
PREDICT = re.compile(r"\b(will|would|expect\w*|likely|unlikely|forecast\w*|outlook|predict\w*|going to|set to|poised|potential(?:ly)?|could|may|might|"
                     r"future|upside|downside|guarantee\w*|safe)\b", re.I)

PROMPT = """You write the "AI summary - SWOT" card of one Indian mutual fund's page on FinLit, an investor-education website.

INPUT (the fund page's own figures, JSON):
{data}

RULES
1. Use only the INPUT. Never invent, estimate or work out a number. Quote a figure exactly as the INPUT writes it, or use no figure.
2. Describe the past only. No advice and no predictions. Never write: buy, sell, hold, exit (except "exit load"), switch, add, avoid, reduce,
   accumulate, recommend, target, best, should, will, would, could, may, might, expect, likely, potential, forecast, outlook, future, safe.
3. Strengths and Weaknesses: what the figures show, against the similar-fund medians where the INPUT gives them (returns, largest fall,
   expense ratio), and the fund's size and cost.
4. Opportunities: features of the fund that the data shows and that an investor may want to look into (a low cost, a long record, a wide spread
   of holdings). Threats: risks the past data shows (a few holdings or one sector carrying much of the fund, a deep past fall, high volatility,
   an exit load, a small fund size). Both describe the data, never the future.
5. At most 2 points per block. Each point is one short line of at most 10 words: plain English, no fund name, no markdown.
6. A block may hold one point when the data supports only one.

Reply with JSON only, no other text: {{"s": ["..."], "w": ["..."], "o": ["..."], "t": ["..."]}}"""

RETRY = """Your last reply broke these rules: {problems}. Write the four blocks again, following every rule. Reply with JSON only."""


# ---------------------------------------------------------------------------------------------------- the input (what the fund page shows)
def _pct(v: Any, dp: int = 2) -> Optional[str]:
    try:
        return None if v is None else f"{float(v):.{dp}f}%"
    except (TypeError, ValueError):
        return None


def _fact(f: Any) -> Optional[str]:
    """A fact of /api/mf/{code}/facts as the page prints it ({value, ...}), or None when it is unavailable."""
    if not isinstance(f, dict) or "value" not in f or f.get("value") in (None, ""):
        return None
    v = f["value"]
    if isinstance(v, list):
        return ", ".join(str(x.get("name") if isinstance(x, dict) else x) for x in v if x) or None
    return str(v)


def build_input(row: Dict[str, Any], facts: Optional[Dict[str, Any]], portfolio: Optional[Dict[str, Any]], peers: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The model's whole input for one fund, from the same rows and answers the fund page reads. Pure: tested."""
    f = (facts or {}).get("facts", facts) or {}
    plan = row.get("plan")
    ter = f.get("terDirect") if plan == "Direct" else f.get("terRegular")
    data: Dict[str, Any] = {"category": row.get("category"), "plan": plan, "fundHouse": row.get("amc")}
    ret = {k: _pct(row.get(c)) for k, c in (("1 year", "r1y"), ("3 years, a year", "r3y"), ("5 years, a year", "r5y"))}
    ret = {k: v for k, v in ret.items() if v}
    if ret:
        data["returns"] = {**ret, "asOf": str(row.get("metrics_date") or "") or None}
    if peers and peers.get("n"):
        med = {k: v for k, v in (("3 years, a year", _pct(peers.get("r3y"))), ("5 years, a year", _pct(peers.get("r5y"))),
                                 ("expense ratio", _pct(peers.get("ter"))), ("largest month-end fall over 3 years", _pct(peers.get("fall")))) if v}
        if med:
            data["similarFundMedians"] = {**med, "fundsCompared": peers.get("n"), "comparedWith": f"funds of the same category and {plan} plan"}
    risk = {k: v for k, v in (("volatility, 1 year", _pct(row.get("vol1y"))), ("volatility, 3 years", _pct(row.get("vol3y"))),
                              ("largest fall", _pct(row.get("mdd"))), ("largest month-end fall over 3 years", _pct(row.get("mdd3y_m")))) if v}
    if risk:
        data["risk"] = risk
    cost = {k: v for k, v in (("expense ratio, this plan", _fact(ter)), ("exit load", _fact(f.get("exitLoad")))) if v}
    if cost:
        data["cost"] = cost
    if _fact(f.get("aum")):
        data["fundSize"] = _fact(f.get("aum"))
    if _fact(f.get("managers")):
        data["managers"] = _fact(f.get("managers"))
    if portfolio and portfolio.get("holdings"):
        hs = [h for h in portfolio["holdings"] if h.get("pct") is not None and h.get("assetClass") != "cash"]
        hs.sort(key=lambda h: -float(h["pct"]))
        sm = portfolio.get("summary") or {}
        data["holdings"] = {"asOf": portfolio.get("asOf"), "count": sm.get("count"), "top10Share": _pct(sm.get("top10Pct")),
                            "largest": [f"{h['name']} {_pct(h['pct'])}" for h in hs[:5]],
                            "largestSectors": [f"{s['sector']} {_pct(s['pct'])}" for s in (sm.get("sectors") or [])[:3] if s.get("sector")]}
    return data


def fingerprint(data: Dict[str, Any], model: str) -> str:
    """What makes the summary out of date: the inputs that change when the fund's data refreshes, not the daily NAV moves. Pure: tested."""
    ret = data.get("returns") or {}
    keep = {"v": PROMPT_VERSION, "model": model, "month": str(ret.get("asOf") or "")[:7], "category": data.get("category"), "plan": data.get("plan"),
            "cost": data.get("cost"), "size": data.get("fundSize"), "managers": data.get("managers"),
            "holdings": (data.get("holdings") or {}).get("asOf"), "hasReturns": sorted(k for k in ret if k != "asOf")}
    return hashlib.sha1(json.dumps(keep, sort_keys=True, default=str).encode(), usedforsecurity=False).hexdigest()[:20]   # a change marker, not security


# ---------------------------------------------------------------------------------------------------- the guard
def check_line(text: str, ok: set) -> List[str]:
    """Why a line may not be shown (empty when it may). Pure: tested."""
    t = (text or "").strip()
    if not t:
        return ["empty"]
    out = []
    adv = w.advice_words(t)
    if adv:
        out.append("advice word " + ", ".join(adv))
    pre = sorted({m.group(0).lower() for m in PREDICT.finditer(t)})
    if pre:
        out.append("prediction word " + ", ".join(pre))
    bad = w.invented(t, ok)
    if bad:
        out.append("figure not in the input " + ", ".join(bad))
    if len(t.split()) > MAX_WORDS:
        out.append(f"longer than {MAX_WORDS} words")
    if "**" in t or "\n" in t:
        out.append("markdown or a line break")
    return out


def parse(text: str) -> Optional[Dict[str, List[str]]]:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        got = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(got, dict):
        return None
    return {k: [str(x).strip() for x in (got.get(k) or []) if isinstance(x, (str, int, float))] for k in BLOCKS}


def guard(got: Dict[str, List[str]], data: Dict[str, Any]) -> Tuple[Dict[str, List[str]], List[str]]:
    """The lines that pass, at most two a block, and the problems of those that did not. Pure: tested."""
    ok = w.allowed_numbers(data)
    kept: Dict[str, List[str]] = {}
    problems: List[str] = []
    for k in BLOCKS:
        kept[k] = []
        for line in got.get(k, []):
            why = check_line(line, ok)
            if why:
                problems.append(f'{BLOCK_NAME[k]} "{line[:80]}": {"; ".join(why)}')
            elif len(kept[k]) < PER_BLOCK:
                kept[k].append(line.rstrip(".").strip())
    return kept, problems


# ---------------------------------------------------------------------------------------------------- writing one fund
async def write_one(client: Any, model: str, data: Dict[str, Any], pool: Any = None) -> Tuple[str, Optional[Dict[str, Any]], Dict[str, Any], int]:
    """(status, body, checks, cost in micro-dollars) for one fund: one call, and one more only when a block lost every line."""
    from .ai import costlog
    from .ask.engine import cost
    prompt = PROMPT.format(data=json.dumps(data, ensure_ascii=False, indent=1))
    messages: List[Dict[str, Any]] = [{"role": "user", "content": prompt}]
    micro, dropped, kept = 0, [], None
    for attempt in range(2):
        msg = await client.messages.create(model=model, max_tokens=MAX_TOKENS, messages=messages)
        usage = costlog.anthropic_usage(msg)
        micro += int(round(cost(model, usage) * 1e6))
        await costlog.log_call("mf-swot", "claude", model, usage, pool)
        text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
        got = parse(text)
        from .ai import pairs      # task #782 (plan F1): each reply kept as a training pair (public fund data), with the guard's verdict
        lesson_ok = got is not None and all(guard(got, data)[0][k] for k in BLOCKS)
        pairs.keep("mf-swot", model, prompt if attempt == 0 else json.dumps(messages, ensure_ascii=False), text, "passed" if lesson_ok else "failed",
                   {"attempt": attempt + 1}, {"fund": data.get("code") or data.get("name"), "promptVersion": "mf-swot"})
        if got is None:
            dropped.append("the reply was not the JSON asked for")
            problems = ["reply with the JSON object only"]
        else:
            kept, problems = guard(got, data)
            dropped += problems
            if all(kept[k] for k in BLOCKS):
                return "ok", {**kept, "asOf": (data.get("returns") or {}).get("asOf"), "holdingsAsOf": (data.get("holdings") or {}).get("asOf")}, \
                    {"dropped": dropped, "tries": attempt + 1}, micro
        if attempt == 0:
            messages += [{"role": "assistant", "content": text or "{}"}, {"role": "user", "content": RETRY.format(problems="; ".join(problems[:8]) or "a block was empty")}]
    empty = [BLOCK_NAME[k] for k in BLOCKS if not (kept or {}).get(k)]
    return "failed", None, {"dropped": dropped, "reason": "no line survived the checks in " + ", ".join(empty) if kept else "no usable reply"}, micro


# ---------------------------------------------------------------------------------------------------- the no-model way (the rules)
# OWN-AI (the coordinator, 24 Dec 2026): since 22 Dec the global switch ai_outside is off, and the job ran under no feature of its own, so every
# fund's call was refused at the network guard and counted a failed try: no new card, and each fund given up after MAX_TRIES. The job now has
# its own mode (ai_modes "mf_swot") and, in local mode or with no key, writes the four blocks by rules from the same input the model reads:
# each line compares a figure with its similar-fund median where the page shows one, or states it, and passes the same guard as the model's.
_FIRST = re.compile(r"^\s*([-−]?)\s*₹?\s*(\d[\d,]*(?:\.\d+)?)")
# an exit load is stated only when its text gives one: it does not open with "nil" (nil, none, 0%, not applicable) and it names a rate above zero
# ("Entry: Nil; Exit: Nil" and "Please refer to the SID" name none). A text that opens with "Nil" and then gives conditions is left out.
NO_LOAD = re.compile(r"\s*(?:(?:nil|none|n\.?a\.?|not applicable|no (?:exit )?load)\b|0(?:\.0+)?\s*%?(?![\d.]))", re.I)
A_RATE = re.compile(r"(?<![\d.])(?:[1-9]\d*(?:\.\d+)?|0?\.\d*[1-9]\d*)\s*%")


def _num(v: Any) -> Optional[float]:
    """The figure a value starts with, as the page prints it: "0.68% a year" is 0.68, "-31.20%" is -31.2. None when it starts with none."""
    m = _FIRST.match(str(v)) if v is not None else None
    return None if m is None else float(m.group(2).replace(",", "")) * (-1 if m.group(1) else 1)


def has_exit_load(text: Any) -> bool:
    """Whether an exit load's own words name a load above zero. Pure: tested."""
    t = str(text or "")
    return bool(t) and not NO_LOAD.match(t) and bool(A_RATE.search(t))


def rule_lines(data: Dict[str, Any]) -> Dict[str, List[str]]:
    """The four blocks from the fund page's own figures, with no model: at most PER_BLOCK lines each, every figure quoted as the input writes it.
    A figure is not both a strength and a weakness; a share of 0% or above 100% and a fall of 0.00% are not stated. A block the figures cannot
    fill is left empty (the fund then has no card). Pure: tested."""
    ret, med = data.get("returns") or {}, data.get("similarFundMedians") or {}
    risk, cost, hold = data.get("risk") or {}, data.get("cost") or {}, data.get("holdings") or {}
    out: Dict[str, List[str]] = {k: [] for k in BLOCKS}
    compared = set()                                             # the returns already read against the median
    for key, name in (("3 years, a year", "Three-year"), ("5 years, a year", "Five-year")):
        mine, peer = _num(ret.get(key)), _num(med.get(key))
        if mine is not None and peer is not None and mine != peer:
            side = "s" if mine > peer else "w"
            compared.add(key)
            out[side].append(f"{name} return {ret[key]} a year, {'above' if side == 's' else 'below'} the {med[key]} similar-fund median")
    ter, ter_med = cost.get("expense ratio, this plan"), med.get("expense ratio")
    low_cost = None
    if _num(ter) is not None and _num(ter_med) is not None and _num(ter) != _num(ter_med):
        side = "s" if _num(ter) < _num(ter_med) else "w"
        out[side].append(f"Expense ratio {ter}, {'below' if side == 's' else 'above'} the {ter_med} similar-fund median")
        if side == "s":
            low_cost = f"A low cost: expense ratio {ter} for this plan"
    fall, fall_med = risk.get("largest month-end fall over 3 years"), med.get("largest month-end fall over 3 years")
    if _num(fall) and _num(fall_med) is not None and abs(_num(fall)) != abs(_num(fall_med)):
        side = "s" if abs(_num(fall)) < abs(_num(fall_med)) else "w"
        out[side].append(f"Largest 3-year month-end fall {fall.lstrip('-')}, {'smaller' if side == 's' else 'deeper'} than the similar-fund median")
    if ret.get("5 years, a year"):
        out["o"].append("A record of returns over five years")
    spread = f"Holdings spread over {hold['count']} securities" if (_num(hold.get("count")) or 0) >= 30 else None
    if spread:
        out["o"].append(spread)
    top10 = _num(hold.get("top10Share"))
    if top10 is not None and 0 < top10 < 40:
        out["o"].append(f"Top 10 holdings make up {hold['top10Share']} of the fund")
    elif top10 is not None and 50 <= top10 <= 100:
        out["t"].append(f"Top 10 holdings make up {hold['top10Share']} of the fund")
    sectors = hold.get("largestSectors") or []
    if sectors:
        name, _, share = str(sectors[0]).rpartition(" ")
        if name and _num(share) is not None and 25 <= _num(share) <= 100:
            out["t"].append(f"Securities listed abroad make up {share} of the portfolio" if name == "Listed abroad" else f"{name} makes up {share} of the portfolio")
    deepest = f"Largest fall of {str(risk['largest fall']).lstrip('-')} from a peak" if _num(risk.get("largest fall")) else None
    if deepest:
        out["t"].append(deepest)
    if _num(risk.get("volatility, 3 years")):
        out["t"].append(f"Volatility of {risk['volatility, 3 years']} over three years")
    if has_exit_load(cost.get("exit load")):
        out["t"].append("An exit load applies on early redemption")
    # with no similar-fund median (a category with too few funds, a new fund): the figures alone, as the page states them
    size, crore = data.get("fundSize"), None
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*crore", str(size or ""), re.I)
    if m:
        crore = _num(m.group(1))
    if not out["s"]:
        for key, name, tail in (("5 years, a year", "Five-year", " a year"), ("3 years, a year", "Three-year", " a year"), ("1 year", "One-year", "")):
            if key not in compared and (_num(ret.get(key)) or 0) > 0:
                out["s"].append(f"{name} return of {ret[key]}{tail}")
                break
        if crore is not None and crore >= 5000:
            out["s"].append(f"A large fund: {size} under management")
        if not out["s"] and spread and len(out["o"]) > 1:          # a wide spread of holdings, as a strength; Opportunities keeps another line
            out["s"].append(spread)
            out["o"].remove(spread)
    if not out["w"]:
        if _num(ter) is not None and _num(ter) >= 1.5 and not low_cost:
            out["w"].append(f"Expense ratio of {ter} for this plan")
        for key, name, tail in (("1 year", "One-year", ""), ("3 years, a year", "Three-year", " a year")):
            if key not in compared and (_num(ret.get(key)) or 0) < 0:
                out["w"].append(f"{name} return of {ret[key]}{tail}")
        if not out["w"] and deepest:                               # the deepest past fall, as a weakness rather than a threat
            out["w"].append(deepest)
            out["t"].remove(deepest)
    if crore is not None and crore < 500:
        out["t"].append(f"A small fund: {size} under management")
    if low_cost:                                                   # last: Strengths states the same figure
        out["o"].append(low_cost)
    if not out["o"] and ret.get("3 years, a year"):
        out["o"].append("A record of returns over three years")
    return {k: v[:PER_BLOCK] for k, v in out.items()}


def write_by_rules(data: Dict[str, Any]) -> Tuple[str, Optional[Dict[str, Any]], Dict[str, Any], int]:
    """(status, body, checks, cost 0) for one fund with no model: the rule lines, through the same guard as a model's reply. Pure: tested."""
    kept, problems = guard(rule_lines(data), data)
    if all(kept[k] for k in BLOCKS):
        return "ok", {**kept, "by": RULES, "asOf": (data.get("returns") or {}).get("asOf"), "holdingsAsOf": (data.get("holdings") or {}).get("asOf")}, \
            {"dropped": problems, "tries": 1, "by": RULES}, 0
    empty = [BLOCK_NAME[k] for k in BLOCKS if not kept[k]]
    return "failed", None, {"dropped": problems, "by": RULES, "reason": "the figures fill no line in " + ", ".join(empty)}, 0


# ---------------------------------------------------------------------------------------------------- the job
FUNDS = """
SELECT s.code, s.name, s.amc, s.category, s.plan, s.r1y, s.r3y, s.r5y, s.vol1y, s.vol3y, s.mdd, s.mdd3y_m, s.metrics_date, s.aum_lakh
  FROM mf_schemes s
 WHERE s.active AND s.option_class = 'Growth' AND s.nav IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM etf_funds e WHERE e.isin IN (s.isin, s.isin_reinvest))
 ORDER BY s.aum_lakh DESC NULLS LAST, s.code
"""


def settings_of(env: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    e = os.environ if env is None else env

    def num(name: str, default: float) -> float:
        try:
            return float(e.get(name, "") or default)
        except ValueError:
            return default
    return {"model": (e.get("MF_SWOT_MODEL") or "").strip() or MODEL_DEFAULT, "per_day": int(num("MF_SWOT_PER_DAY", PER_DAY)),
            "usd_per_day": num("MF_SWOT_USD_PER_DAY", USD_PER_DAY)}


async def spent_today(conn: Any) -> Tuple[int, int]:
    """Funds written (or tried) and micro-dollars spent since midnight IST."""
    start = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    r = await conn.fetchrow("SELECT count(*) AS n, coalesce(sum(cost_micro), 0) AS c FROM mf_ai_swot WHERE made_at >= $1", start)
    return int(r["n"]), int(r["c"])


def due(old: Optional[Dict[str, Any]], fp: str, now: datetime) -> bool:
    """Whether a fund is to be written now: never written, its data changed, or it failed for this data under MAX_TRIES and a day ago. Pure: tested."""
    if old is None or old["fp"] != fp:
        return True
    if old["status"] == "ok":
        return False
    return int(old["tries"] or 0) < MAX_TRIES and old["made_at"] < now - timedelta(days=1)


async def _inputs(pool: Any, row: Dict[str, Any], peers_all: Dict[str, Any]) -> Dict[str, Any]:
    from . import disclosure, portfolios
    from .mf import classify
    try:
        facts = await disclosure.get_facts(pool, int(row["code"]))
    except Exception:
        log.warning("facts unavailable for %s", row["code"], exc_info=True)
        facts = None
    try:
        pf = await portfolios.get_portfolio(pool, int(row["code"]))
    except Exception:
        log.warning("portfolio unavailable for %s", row["code"], exc_info=True)
        pf = None
    ckey = classify(row["category"] or "")[1]
    return build_input(row, facts, pf, peers_all.get(f"{ckey}|{row['plan']}"))


def enough(data: Dict[str, Any]) -> bool:
    """A summary needs returns or holdings to say anything (a fund launched last week has neither: no card). Pure: tested."""
    return bool(data.get("returns") or data.get("holdings"))


@_ai_feature("mf_swot")
async def run(store: Any, key: str, max_minutes: float = 20.0, limit: int = 200, env: Optional[Dict[str, str]] = None, client: Any = None) -> Dict[str, Any]:
    """The mf-swot job: the largest funds first, each written when it has no current summary, within today's caps; resumable (each run continues).
    Its AI mode (ai_modes "mf_swot"): outside, with a key, the model writes; local, or no key, the rules write (cost 0); off, nothing new is
    written and the stored cards are still served. The rules never overwrite the model's card for the same data. `limit` bounds the funds sent to
    the model in one run; the rules cost nothing, so their run goes on to the day's cap (MF_SWOT_PER_DAY) within the same max_minutes."""
    from . import ai_modes
    started = time.monotonic()
    s = settings_of(env)
    mode = ai_modes.mode_of("mf_swot")
    by_rules = mode != "outside" or not key
    res: Dict[str, Any] = {"model": RULES if by_rules else s["model"], "mode": mode, "written": 0, "failed": 0, "current": 0, "tooLittleData": 0, "costUsd": 0.0}
    if mode == "off":
        return {**res, "status": "skipped", "detail": "The fund SWOT is switched off (Console > FinLit AI modes): no summary is written; the stored cards are still served."}
    if not by_rules and client is None:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=key, max_retries=2, timeout=60.0)
    from .mf import _meta
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(FUNDS)]
        old = {r["code"]: dict(r) for r in await conn.fetch("SELECT code, fp, status, tries, made_at FROM mf_ai_swot")}
        peers_all = ((await _meta(conn, "dashboard")) or {}).get("peers") or {}
    now = datetime.now(timezone.utc)
    done = 0
    for row in rows:
        if done >= limit and not by_rules:
            res["stopped"] = "limit"
            break
        if time.monotonic() - started > max_minutes * 60:
            res["stopped"] = "time"
            break
        data = await _inputs(store.pool, row, peers_all)
        if not enough(data):
            res["tooLittleData"] += 1
            continue
        fp = fingerprint(data, RULES if by_rules else s["model"])
        was = old.get(row["code"])
        # by the rules, only a card the model did write for this data is kept: a fund the model failed on (1,167 of them by 2 Jan 2027, every call
        # refused since outside AI went off) is written now, not counted as current until its data changes
        kept = by_rules and was is not None and was["status"] == "ok" and was["fp"] == fingerprint(data, s["model"])
        if kept or not due(was, fp, now):
            res["current"] += 1             # current for this writer, or (by the rules) the model's card for the same data is kept
            continue
        async with store.pool.acquire() as conn:
            n, c = await spent_today(conn)
        if n >= s["per_day"] or c >= s["usd_per_day"] * 1e6:
            res["stopped"] = f"today's cap ({n} funds, ${c / 1e6:.2f})"
            break
        try:
            status, body, checks, micro = write_by_rules(data) if by_rules else await write_one(client, s["model"], data, store.pool)
        except Exception as exc:
            log.warning("fund summary failed for %s: %s", row["code"], type(exc).__name__)
            status, body, checks, micro = "failed", None, {"reason": type(exc).__name__}, 0
        same = was is not None and was["fp"] == fp
        async with store.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO mf_ai_swot (code, fp, status, body, checks, model, prompt, tries, cost_micro, made_at) "
                "VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, 1, $8, now()) ON CONFLICT (code) DO UPDATE SET fp = EXCLUDED.fp, status = EXCLUDED.status, "
                # a failed try for new data keeps the last good summary on the page until the new one is written (it is dated)
                "body = CASE WHEN EXCLUDED.status = 'ok' THEN EXCLUDED.body ELSE mf_ai_swot.body END, "
                "checks = EXCLUDED.checks, model = EXCLUDED.model, prompt = EXCLUDED.prompt, cost_micro = mf_ai_swot.cost_micro + EXCLUDED.cost_micro, "
                "made_at = now(), tries = CASE WHEN $9 THEN mf_ai_swot.tries + 1 ELSE 1 END",
                row["code"], fp, status, json.dumps(body) if body else None, json.dumps(checks), res["model"], PROMPT_VERSION, micro, same)
        done += 1
        res["written" if status == "ok" else "failed"] += 1
        if status == "failed":           # why, counted: readable at /api/mf/status (run:write-mf-swot)
            why = str(checks.get("reason") or "unknown")[:80]
            res.setdefault("failedBecause", {})[why] = res.setdefault("failedBecause", {}).get(why, 0) + 1
        res["costUsd"] = round(res["costUsd"] + micro / 1e6, 4)
    async with store.pool.acquire() as conn:
        res["totals"] = {k: int(v) for k, v in dict(await conn.fetchrow(
            "SELECT count(*) FILTER (WHERE body IS NOT NULL) AS shown, count(*) FILTER (WHERE status = 'failed') AS failed FROM mf_ai_swot")).items()}
    res["funds"] = len(rows)
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


# ---------------------------------------------------------------------------------------------------- the page's read (never writes)
def view(r: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The card's answer from a stored row: the four blocks, the date of the figures and the footer; or why there is no card. Pure: tested."""
    body = r.get("body") if r else None
    if isinstance(body, str):
        body = json.loads(body)
    if not body or not all(body.get(k) for k in BLOCKS):
        return {"unavailable": NOT_WRITTEN}
    return {"strengths": body["s"][:PER_BLOCK], "weaknesses": body["w"][:PER_BLOCK], "opportunities": body["o"][:PER_BLOCK], "threats": body["t"][:PER_BLOCK],
            "asOf": body.get("asOf"), "holdingsAsOf": body.get("holdingsAsOf"), **({"title": RULES_TITLE, "footer": RULES_FOOTER} if body.get("by") == RULES else {"title": TITLE, "footer": FOOTER})}


@router.get("/api/mf/{code}/ai-swot")
async def ai_swot_route(request: Request, code: str) -> Response:
    """The stored SWOT of a fund (a payout option shows its Growth option's, the same plan). Reads only: the model is never called here.
    The same answer for every visitor (no score in it), cached like the rest of the fund page."""
    from .mf import GROWTH_SIBLING_SQL, cached_json, fail
    try:
        c = int(code)
    except ValueError:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")
    if not 0 < c < 10**7:
        raise fail(404, "not_found", "No mutual fund scheme has this code.")

    async def build():
        async with request.app.state.store.pool.acquire() as conn:
            known = await conn.fetchrow("SELECT code, option_class FROM mf_schemes WHERE code = $1", c)
            if known is None:
                raise fail(404, "not_found", "No mutual fund scheme has this code.")
            read = c
            if known["option_class"] != "Growth":
                sib = await conn.fetchrow(GROWTH_SIBLING_SQL, [c])
                read = sib["code"] if sib else c
            r = await conn.fetchrow("SELECT body FROM mf_ai_swot WHERE code = $1", read)
        return {"code": c, **view(dict(r) if r else None)}
    return await cached_json(request, "aiswot", str(c), build)
