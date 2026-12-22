"""Task #563: FinLit AI's index and rupee series and a small risk engine (docs/ASK-AI.md "Index prices and the risk engine").

The 6 Dec 2026 head-to-head (prompts T4, N5, N6): FinLit AI could not work out a portfolio's beta (it had no Nifty 50 return series) or the Nifty IT
vs USD/INR correlation (it had no rupee series). Two read-only tools, each reading the website's own routes as the member (ask/gateway.py):

    get_market_series(series, lookback, frequency)          daily or weekly levels of the Nifty 50, any sector or other index FinLit carries
                                                            (/api/indices/{code}/history: FinEdge's daily closes) and USD/INR (/api/macro/usdinr/daily:
                                                            the FBIL reference rate the macro job keeps); each series' change and volatility over the
                                                            window, their correlations, and each one's beta against the first
    portfolio_risk(holdings, compare_with?, benchmark, ...)  for given weights: the portfolio's beta and volatility, each holding's beta, volatility,
                                                            correlation and share of the portfolio's variance, the correlation matrix, and (with
                                                            compare_with) how beta and volatility differ between two sets of weights

Share prices: /api/stocks/{symbol}/price (NSE daily closes, adjusted for splits and bonuses; three years on daily candles with grain=daily).

Every result states its lookback, frequency, the dates it covers and its as-of date (the last date every series shares). The tools describe how the
given weights behaved; they never suggest weights. The sums are plain and checked by hand in tests/test_ask_563.py: simple close-to-close returns on
the dates every series shares; sample (n - 1) variances and covariances; volatility annualised by the square root of 252 (daily) or 52 (weekly);
beta = cov(holding, benchmark) / var(benchmark); a portfolio's beta = the weighted sum of its holdings' betas (the same as the beta of its return
series, weights held fixed); a holding's share of variance = weight x cov(holding, portfolio) / var(portfolio), the shares adding up to 100%."""

from __future__ import annotations

import asyncio
import math
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway, ToolError
from ..mcp.schema import ArgError, clean_symbol
from ..mcp.tools import Out, Tool

LOOKBACK = {"6m": 183, "1y": 365, "2y": 730, "3y": 1095}
LOOKBACK_WORDS = {"6m": "6 months", "1y": "1 year", "2y": "2 years", "3y": "3 years"}
ANNUAL = {"daily": 252, "weekly": 52}
MIN_RETURNS = {"daily": 60, "weekly": 26}
MAX_HOLDINGS = 12
# Task #867 (the owner's check of 22 Dec 2026): the member's own portfolio was read as five names and its risk "cannot be measured yet" (no
# quantities saved). Their own portfolio is measured on up to 25 shares (the largest by value), and with no quantities saved each share is weighted
# equally and said so: every share's own beta and volatility are still its own, and the portfolio's figures are for that equal mix.
MY_MAX_HOLDINGS = 25
USDINR = "USDINR"
CODE = re.compile(r"^[A-Z0-9]{2,24}$")
SOURCE = ("FinLit's market data: NSE daily closes for shares (adjusted for splits and bonuses), FinLit's index data for index levels (price "
          "indices: dividends not included), and the FBIL reference rate for USD/INR as published by the RBI")
DESCRIBE_ONLY = ("These figures describe how the given series and weights moved over the lookback. They are not a forecast and not a suggestion of "
                 "weights.")
METHOD = ("Returns are simple close-to-close returns on the dates every series shares. Volatility is the sample standard deviation of those returns, "
          "annualised by the square root of {ann} ({freq} returns). Beta = covariance with the benchmark / the benchmark's variance. Correlations are of "
          "the same returns.")
FX_TIMING = ("USD/INR is the FBIL reference rate, set at about 1:30 pm IST each working day, so its day is not the same moment as a market close; "
             "a day either side lacks is left out.")


# ------------------------------------------------------------------------------------------------ which series a name means
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def _aliases() -> Dict[str, str]:
    from ..indices import DHAN_INDEX
    out: Dict[str, str] = {}
    for code, (_id, dhan, name) in DHAN_INDEX.items():
        for n in (code, dhan, name):
            out.setdefault(_norm(n), code)
    for n in ("usdinr", "usd/inr", "inr", "rupee", "dollar", "usd", "dollarrupee", "rupeedollar", "usdinrrate", "fbil"):
        out[_norm(n)] = USDINR
    out.update({"nifty": "NIF50", "nifty50": "NIF50", "banknifty": "NIFBAN", "niftybank": "NIFBAN", "sensex": "SNSXSENSEX", "bsesensex": "SNSXSENSEX",
                "niftyit": "NIFIT", "it": "NIFIT", "niftypsubank": "NIFPSUBAN", "psubank": "NIFPSUBAN", "niftyprivatebank": "NIFPRIBAN",
                "niftyfinancialservices": "NIFFINSER", "finnifty": "NIFFINSER", "nifty500": "NIF500", "niftyfmcg": "NIFFMC", "niftypharma": "NIFPHA",
                "niftyauto": "NIFAUT", "niftymetal": "NIFMET", "niftyrealty": "NIFREA", "niftyenergy": "NIFENE", "niftymidcap100": "NIFMID100",
                "niftysmallcap100": "NIFSMA100", "indiavix": "INDVIX"})
    return out


_ALIAS: Optional[Dict[str, str]] = None


def series_code(name: str) -> str:
    """An index code (NIF50, NIFIT ...), USDINR, or an error saying which names are understood. A code FinLit's list does not name is passed
    to the index route as it is (it answers 'not found' when FinLit has no such index)."""
    global _ALIAS
    if _ALIAS is None:
        _ALIAS = _aliases()
    raw = str(name or "").strip()
    hit = _ALIAS.get(_norm(raw))
    if hit:
        return hit
    up = raw.upper().replace(" ", "")
    if CODE.fullmatch(up):
        return up
    raise ArgError(f"'{raw[:40]}' is not an index or series FinLit knows. Use an index code or name (NIF50 or Nifty 50, NIFIT or Nifty IT, NIFBAN, "
                   "NIFPSUBAN, NIFFMC, NIFPHA, NIFAUT, NIFMET, SNSXSENSEX ...) or USDINR.")


# ------------------------------------------------------------------------------------------------ reading the series
Levels = Dict[str, float]      # ISO date -> close


async def _index(gw: Gateway, code: str, years: int) -> Tuple[str, Levels, str]:
    if code == USDINR:
        d = await gw.json("/api/macro/usdinr/daily", {"years": years}, subject="FinLit's daily USD/INR series")
        return "USD/INR", {r["d"]: float(r["c"]) for r in d.get("rows") or [] if r.get("c") is not None}, "₹ per US$ (FBIL reference rate)"
    d = await gw.json(f"/api/indices/{code}/history", {"years": years}, subject=f"The index {code}")
    return str(d.get("name") or code), {r["d"]: float(r["c"]) for r in d.get("rows") or [] if r.get("c") is not None}, "index points (price index)"


async def _stock(gw: Gateway, sym: str, days: int) -> Tuple[Levels, str]:
    params = {"range": "1Y"} if days <= 366 else {"range": "3Y", "grain": "daily"}
    p = await gw.json(f"/api/stocks/{sym}/price", params, subject=f"The share price of {sym}")
    s = (p or {}).get("series") or {}
    t, c = s.get("t") or [], s.get("c") or []
    lv = {d: float(v) for d, v in zip(t, c) if v is not None}
    if p and p.get("provisionalLastBar") and t:        # today's live price is not a close
        lv.pop(t[-1], None)
    if not lv:
        raise ToolError(f"No price history is stored for {sym}.")
    return lv, str((p or {}).get("grain") or "daily")


# ------------------------------------------------------------------------------------------------ the sums (pure; checked by hand in the tests)
def weekly(lv: Levels) -> Dict[Tuple[int, int], Tuple[str, float]]:
    """ISO week -> (its last date, that day's close)."""
    out: Dict[Tuple[int, int], Tuple[str, float]] = {}
    for d in sorted(lv):
        y, w, _ = date.fromisoformat(d).isocalendar()
        out[(y, w)] = (d, lv[d])
    return out


def align(series: List[Levels], frequency: str, days: int) -> Tuple[List[str], List[List[float]]]:
    """The dates (daily) or weeks (weekly, each labelled by the first series' last day of that week) that every series shares, inside `days`
    calendar days back from the last of them, and each series' closes on them."""
    if frequency == "weekly":
        weeks = [weekly(s) for s in series]
        keys = sorted(set.intersection(*[set(w) for w in weeks]))
        if not keys:
            return [], [[] for _ in series]
        labels = [weeks[0][k][0] for k in keys]
        start = (date.fromisoformat(labels[-1]) - timedelta(days=days)).isoformat()
        keep = [i for i, d in enumerate(labels) if d >= start]
        return [labels[i] for i in keep], [[w[keys[i]][1] for i in keep] for w in weeks]
    common = sorted(set.intersection(*[set(s) for s in series]))
    if not common:
        return [], [[] for _ in series]
    start = (date.fromisoformat(common[-1]) - timedelta(days=days)).isoformat()
    dates = [d for d in common if d >= start]
    return dates, [[s[d] for d in dates] for s in series]


def returns(levels: List[float]) -> List[float]:
    return [levels[i] / levels[i - 1] - 1 for i in range(1, len(levels))]


def cov(a: List[float], b: List[float]) -> float:
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (n - 1)


def matrix(rets: List[List[float]]) -> List[List[float]]:
    k = len(rets)
    m = [[0.0] * k for _ in range(k)]
    for i in range(k):
        for j in range(i, k):
            m[i][j] = m[j][i] = cov(rets[i], rets[j])
    return m


def corr(c: List[List[float]], i: int, j: int) -> Optional[float]:
    den = math.sqrt(c[i][i] * c[j][j])
    return c[i][j] / den if den > 0 else None


def vol_pct(var: float, frequency: str) -> float:
    return math.sqrt(max(var, 0.0) * ANNUAL[frequency]) * 100


def portfolio(w: List[float], c: List[List[float]], bench: int) -> Dict[str, Any]:
    """Weights w (fractions summing to 1, one per series; 0 for a series not held) against the covariance matrix c: the portfolio's variance, beta,
    correlation with the benchmark and each series' share of the variance (weight x cov(series, portfolio) / var(portfolio))."""
    k = len(w)
    cw = [sum(c[i][j] * w[j] for j in range(k)) for i in range(k)]          # cov(series i, portfolio)
    var_p = sum(w[i] * cw[i] for i in range(k))
    var_m = c[bench][bench]
    betas = [c[i][bench] / var_m if var_m > 0 else None for i in range(k)]
    beta = sum(w[i] * betas[i] for i in range(k) if w[i]) if var_m > 0 else None
    corr_m = cw[bench] / math.sqrt(var_p * var_m) if var_p > 0 and var_m > 0 else None
    shares = [w[i] * cw[i] / var_p * 100 if var_p > 0 else None for i in range(k)]
    return {"var": var_p, "beta": beta, "betas": betas, "corrBench": corr_m, "shares": shares}


def r(x: Optional[float], nd: int = 2) -> Optional[float]:
    return None if x is None or not math.isfinite(x) else round(x, nd) + 0.0      # + 0.0: never "-0.0"


def _f3(x: Optional[float]) -> str:
    return "n/a" if r(x, 3) is None else f"{r(x, 3):.3f}"


def _day(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.day} {x.strftime('%b %Y')}"


def basis(lookback: str, frequency: str, dates: List[str], bench: Optional[str] = None) -> Dict[str, Any]:
    out = {"lookback": LOOKBACK_WORDS[lookback], "frequency": frequency, "from": dates[0], "to": dates[-1], "asOf": _day(dates[-1]),
           "returns": len(dates) - 1, "returnType": f"simple {frequency} close-to-close returns",
           "annualised": f"volatility x square root of {ANNUAL[frequency]}",
           "says": f"{LOOKBACK_WORDS[lookback]} of {frequency} returns, {_day(dates[0])} to {_day(dates[-1])} ({len(dates) - 1} returns), as of {_day(dates[-1])}"}
    if bench:
        out["benchmark"] = bench
    return out


# ------------------------------------------------------------------------------------------------ get_market_series
async def get_market_series(gw: Gateway, a: Dict[str, Any]) -> Out:
    codes = []
    for x in a["series"]:
        c = series_code(x)
        if c not in codes:
            codes.append(c)
    lookback, freq = a["lookback"], a["frequency"]
    days = LOOKBACK[lookback]
    years = 1 if days <= 366 else 3
    got = await asyncio.gather(*[_index(gw, c, years) for c in codes])
    names = [g[0] for g in got]
    notes = [DESCRIBE_ONLY, METHOD.format(ann=ANNUAL[freq], freq=freq)]
    if USDINR in codes:
        notes.append(FX_TIMING)
    dates, lv = align([g[1] for g in got], freq, days)
    if len(dates) - 1 < MIN_RETURNS[freq]:
        raise ToolError(f"These series share only {max(0, len(dates) - 1)} {freq} returns in the last {LOOKBACK_WORDS[lookback]} (at least "
                        f"{MIN_RETURNS[freq]} are needed for a reliable figure)." + (" FinLit's daily USD/INR series may still be filling." if USDINR in codes else ""))
    rets = [returns(x) for x in lv]
    c = matrix(rets)
    rows = []
    for i, code in enumerate(codes):
        x = lv[i]
        peak, dd = x[0], 0.0
        for v in x:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1)
        row = {"series": names[i], "code": code, "unit": got[i][2], "firstLevel": r(x[0], 4 if code == USDINR else 2), "lastLevel": r(x[-1], 4 if code == USDINR else 2),
               "changePct": r((x[-1] / x[0] - 1) * 100), "volatilityPct": r(vol_pct(c[i][i], freq)), "worstFallPct": r(dd * 100),
               "ownLastDate": max(got[i][1])}
        if i and c[0][0] > 0:
            row["betaVsFirst"] = r(c[i][0] / c[0][0])
            row["correlationWithFirst"] = r(corr(c, i, 0))
        rows.append(row)
    data: Dict[str, Any] = {"basis": basis(lookback, freq, dates), "series": rows}
    if len(codes) > 1:
        data["correlations"] = {"labels": names, "matrix": [[r(corr(c, i, j)) for j in range(len(codes))] for i in range(len(codes))]}
    if a.get("include_levels"):
        per = max(10, 240 // len(codes))
        data["levels"] = {"dates": dates[-per:], **{names[i]: [r(v, 4) for v in lv[i][-per:]] for i in range(len(codes))}}
        if len(dates) > per:
            notes.append(f"levels: the latest {per} of {len(dates)} {freq} closes are listed; every figure above uses all of them.")
    if any(max(got[i][1]) != dates[-1] for i in range(len(codes))):
        notes.append("A series has a later day than the as-of date (ownLastDate); the figures stop at the last day every series shares.")
    routes = sorted({"/api/macro/usdinr/daily" if code == USDINR else f"/api/indices/{code}/history" for code in codes})
    return Out(data, as_of=dates[-1], source=SOURCE, routes=routes, notes=notes)


# ------------------------------------------------------------------------------------------------ portfolio_risk
def _weights(items: List[Dict[str, Any]], what: str) -> Tuple[Dict[str, float], Dict[str, str], List[str]]:
    """{series key: weight in percent}, {key: what it is}, notes. A key is 'S:<symbol>' for a share or 'I:<code>' for an index."""
    if not items:
        raise ArgError(f"{what} needs at least one holding.")
    w: Dict[str, float] = {}
    kind: Dict[str, str] = {}
    for h in items:
        if bool(h.get("symbol")) == bool(h.get("index")):
            raise ArgError("Each holding names either a symbol (a listed share) or an index, not both.")
        if "weight" not in h:
            raise ArgError("Each holding needs its weight in percent.")
        if h.get("symbol"):
            key = "S:" + clean_symbol(h["symbol"])
        else:
            code = series_code(h["index"])
            if code == USDINR:
                raise ArgError("USD/INR is not a holding; add it with also_correlate.")
            key = "I:" + code
        w[key] = w.get(key, 0.0) + float(h["weight"])
        kind[key] = key[2:]
    notes: List[str] = []
    total = sum(w.values())
    if abs(total - 100) > 0.5:
        if all(v >= 0 for v in w.values()) and total > 0:
            notes.append(f"The weights of {what} added up to {total:g}%, so each was scaled by the same factor to make 100%.")
            w = {k: v * 100 / total for k, v in w.items()}
        else:
            raise ArgError(f"The weights of {what} add up to {total:g}%. With a negative weight they must add up to 100.")
    return w, kind, notes


def _block(p: Dict[str, Any], freq: str) -> Dict[str, Any]:
    return {"beta": r(p["beta"]), "volatilityPct": r(vol_pct(p["var"], freq)), "correlationWithBenchmark": r(p["corrBench"])}


async def my_weights(gw: Gateway) -> Tuple[List[Dict[str, Any]], List[str]]:
    """The member's own Equity portfolio as weights: each share's saved quantity x its latest price (/api/me/state, /api/portfolio/overview),
    as a share of the total. A share with no quantity or no price is left out and named; none at all is said, never guessed."""
    from .tools import _my_holdings
    held = await _my_holdings(gw)
    if not held:
        raise ToolError("The member has no shares in their Equity portfolio on FinLit yet (Workspace > Equity portfolio).")
    ov = await gw.json("/api/portfolio/overview", method="POST", body={"symbols": [h["symbol"] for h in held]}, subject="Your Equity portfolio")
    px = {r.get("symbol"): r.get("price") for r in (ov or {}).get("holdings") or []}
    priced = [h["symbol"] for h in held if isinstance(px.get(h["symbol"]), (int, float)) and px[h["symbol"]] > 0]
    value = {h["symbol"]: h["quantity"] * px[h["symbol"]] for h in held if h.get("quantity") and h["symbol"] in priced}
    if value:
        notes = ["Weights are the member's saved quantities x the latest price on FinLit, as a share of the total."]
        left = [h["symbol"] for h in held if h["symbol"] not in value]
        if left:
            notes.append(f"Left out (no quantity or no price saved): {', '.join(left)}.")
    elif priced:
        value = {s: 1.0 for s in priced}
        notes = [f"No quantities are saved in the member's Equity portfolio, so each of its {len(priced)} shares is weighted equally. The portfolio's "
                 "figures are for that equal mix, not the member's own amounts; each share's beta and volatility are its own."]
        left = [h["symbol"] for h in held if h["symbol"] not in value]
        if left:
            notes.append(f"Left out (no price on FinLit): {', '.join(left)}.")
    else:
        raise ToolError("No prices are held for the shares in the member's Equity portfolio, so its risk cannot be worked out.")
    total = sum(value.values())
    if len(value) > MY_MAX_HOLDINGS:
        notes.append(f"The {MY_MAX_HOLDINGS} largest of the {len(value)} holdings by value are used, re-weighted to 100%."
                     if len(set(value.values())) > 1 else f"The first {MY_MAX_HOLDINGS} of the {len(value)} holdings are used, re-weighted to 100%.")
    return [{"symbol": s, "weight": v / total * 100} for s, v in sorted(value.items(), key=lambda x: -x[1])][:MY_MAX_HOLDINGS], notes


# Task #867 (the coordinator's conditions for the equal mix, 22 Dec 2026): when the member's own portfolio was weighted equally, the answer itself says
# so in one line (not only the tool's notes), and gives no "Stance:" line: a reading of an equal mix is not a reading of their portfolio.
EQUAL_NOTE = "weighted equally"
EQUAL_LABEL = "Equal weights, not your own amounts: no quantities are saved in your Equity portfolio, so each share counts the same."
_EQUAL_SAID = re.compile(r"\bequal(?:ly)?[- ]weight|\bweighted equally\b|\bequal weights?\b", re.I)
_STANCE = re.compile(r"^\s*(?:[-•*]\s+)?(?:\*\*|__)?\s*stance\s*:", re.I)


def equal_mix_said(text: str, reads: List[Tuple[str, Dict[str, Any], Any]]) -> str:
    """The answer of a portfolio_risk read that weighted the member's shares equally: the label after its lead line when it does not say so, and no
    "Stance:" line. Any other answer is returned as it is. Pure: tested."""
    if not text or not any(name == "portfolio_risk" and EQUAL_NOTE in str(res or "") for name, _a, res in reads):
        return text
    lines = [x for x in text.split("\n") if not _STANCE.match(x)]
    if not _EQUAL_SAID.search(text):
        lead = next((i for i, x in enumerate(lines) if x.strip()), 0)
        lines[lead + 1:lead + 1] = ["", EQUAL_LABEL]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).rstrip()


async def portfolio_risk(gw: Gateway, a: Dict[str, Any]) -> Out:
    mine_notes: List[str] = []
    if a.get("use_my_portfolio"):
        if a.get("holdings"):
            raise ArgError("Give either holdings or use_my_portfolio, not both.")
        a = {**a, "holdings": None}
        a["holdings"], mine_notes = await my_weights(gw)
    elif not a.get("holdings"):
        raise ArgError("Give the holdings and their weights, or use_my_portfolio: true for the member's own Equity portfolio.")
    w1, kinds, notes = _weights(a["holdings"], "holdings")
    notes = mine_notes + notes
    w2: Optional[Dict[str, float]] = None
    if a.get("compare_with"):
        w2, k2, n2 = _weights(a["compare_with"], "compare_with")
        kinds.update(k2)
        notes += n2
    bench = series_code(a["benchmark"])
    if bench == USDINR:
        raise ArgError("The benchmark is an index (for example NIF50); USD/INR can be added with also_correlate.")
    extras = []
    for x in a.get("also_correlate") or []:
        c = series_code(x)
        if c != bench and ("I:" + c) not in kinds and c not in extras:
            extras.append(c)
    keys = list(dict.fromkeys([*w1, *(w2 or {})]))
    most = MY_MAX_HOLDINGS if a.get("use_my_portfolio") else MAX_HOLDINGS
    if len([k for k in keys if k.startswith("S:")]) > most:
        raise ArgError(f"At most {most} shares at a time.")
    bench_key = "I:" + bench
    order = [k for k in keys if k != bench_key] + [bench_key] + ["X:" + e for e in extras]
    lookback, freq = a["lookback"], a["frequency"]
    days = LOOKBACK[lookback]
    years = 1 if days <= 366 else 3

    async def load(k: str) -> Tuple[str, Levels, str]:
        if k.startswith("S:"):
            lv, grain = await _stock(gw, k[2:], days)
            return k[2:], lv, grain
        name, lv, _unit = await _index(gw, k[2:], years)
        return name, lv, "daily"
    got = await asyncio.gather(*[load(k) for k in order])
    if freq == "daily" and any(g[2] != "daily" for g in got):
        freq = "weekly"
        notes.append("Daily share prices were not available for the whole lookback for every holding, so weekly returns are used.")
    names = [g[0] for g in got]
    dates, lv = align([g[1] for g in got], freq, days)
    n_ret = len(dates) - 1
    if n_ret < MIN_RETURNS[freq]:
        short = [names[i] for i in range(len(order)) if len(got[i][1]) < MIN_RETURNS[freq] * (5 if freq == "weekly" else 1)]
        raise ToolError(f"These holdings and the benchmark share only {max(0, n_ret)} {freq} returns in the last {LOOKBACK_WORDS[lookback]}; at least "
                        f"{MIN_RETURNS[freq]} are needed." + (f" Short histories: {', '.join(short)} (a recent listing or a gap in its prices)." if short else ""))
    want_start = (date.fromisoformat(dates[-1]) - timedelta(days=days)).isoformat()
    slack = 10 if freq == "daily" else 14
    late = [f"{names[i]} (from {_day(min(got[i][1]))})" for i in range(len(order))
            if (date.fromisoformat(min(got[i][1])) - date.fromisoformat(want_start)).days > slack]
    if (date.fromisoformat(dates[0]) - date.fromisoformat(want_start)).days > slack:
        notes.append(f"The window starts on {_day(dates[0])}, later than a full {LOOKBACK_WORDS[lookback]}, because not every series has prices that far back"
                     + (f": {', '.join(late)}." if late else "."))
    rets = [returns(x) for x in lv]
    jumps = [names[i] for i in range(len(order)) if order[i].startswith("S:") and any(abs(x) > 0.4 for x in rets[i])]
    if jumps:
        notes.append(f"{', '.join(jumps)}: a single {freq} move of more than 40% is in the window; it is used as stored (FinLit's prices are adjusted for splits and bonuses).")
    c = matrix(rets)
    bi = order.index(bench_key)

    def vec(w: Dict[str, float]) -> List[float]:
        return [w.get(k, 0.0) / 100 for k in order]
    p1 = portfolio(vec(w1), c, bi)
    holdings = []
    for i, k in enumerate(order):
        if k not in w1 and (not w2 or k not in w2):
            continue
        row = {"holding": names[i], "kind": "share" if k.startswith("S:") else "index", "weightPct": r(w1.get(k, 0.0)),
               "beta": r(p1["betas"][i], 3), "volatilityPct": r(vol_pct(c[i][i], freq)), "correlationWithBenchmark": r(corr(c, i, bi)),
               "shareOfVariancePct": r(p1["shares"][i]) if k in w1 else None, "lastClose": r(lv[i][-1])}
        if w2 is not None:
            row["compareWeightPct"] = r(w2.get(k, 0.0))
        holdings.append(row)
    bench_name = names[bi]
    pf = _block(p1, freq)
    terms = [(w1[k] / 100, p1["betas"][order.index(k)]) for k in order if k in w1]
    pf["betaWorking"] = " + ".join(f"{w:.4g} x {_f3(b)}" for w, b in terms) + f" = {_f3(p1['beta'])}"
    data: Dict[str, Any] = {"basis": basis(lookback, freq, dates, f"{bench_name} ({bench}, price index)"), "portfolio": pf,
                            "benchmark": {"name": bench_name, "volatilityPct": r(vol_pct(c[bi][bi], freq)), "beta": 1.0,
                                          "changePct": r((lv[bi][-1] / lv[bi][0] - 1) * 100)},
                            "holdings": holdings}
    if w2 is not None:
        p2 = portfolio(vec(w2), c, bi)
        cmp_block = _block(p2, freq)
        terms2 = [(w2[k] / 100, p2["betas"][order.index(k)]) for k in order if k in w2]
        cmp_block["betaWorking"] = " + ".join(f"{w:.4g} x {_f3(b)}" for w, b in terms2) + f" = {_f3(p2['beta'])}"
        cmp_block["shareOfVariancePct"] = {names[i]: r(p2["shares"][i]) for i, k in enumerate(order) if k in w2}
        data["compareWith"] = cmp_block
        data["difference"] = {"beta": r(p2["beta"] - p1["beta"], 3), "volatilityPctPoints": r(vol_pct(p2["var"], freq) - vol_pct(p1["var"], freq)),
                              "says": "compare_with minus holdings, on the same dates and returns"}
    data["correlations"] = {"labels": names, "matrix": [[r(corr(c, i, j)) for j in range(len(order))] for i in range(len(order))]}
    if extras:
        v1, also = vec(w1), []
        for e in extras:
            i = order.index("X:" + e)
            cov_p = sum(v1[j] * c[i][j] for j in range(len(order)))
            also.append({"series": names[i], "code": e, "betaVsBenchmark": r(c[i][bi] / c[bi][bi], 3) if c[bi][bi] > 0 else None,
                         "volatilityPct": r(vol_pct(c[i][i], freq)),
                         "correlationWithPortfolio": r(cov_p / math.sqrt(p1["var"] * c[i][i])) if p1["var"] > 0 and c[i][i] > 0 else None})
        data["alsoCorrelated"] = also
        if USDINR in extras:
            notes.append(FX_TIMING)
    notes = [DESCRIBE_ONLY, METHOD.format(ann=ANNUAL[freq], freq=freq),
             f"Weights are held fixed for the whole window (as if reset every {'day' if freq == 'daily' else 'week'}). The portfolio's beta is the weighted "
             "sum of the holdings' betas (betaWorking). shareOfVariancePct: weight x the holding's covariance with the portfolio / the portfolio's "
             "variance; the shares add up to 100%, and a negative share means the holding offset part of the others' swings.",
             "An index as a holding stands for the index's own basket: with a negative weight on its members it describes the index with less of "
             "them (for example the Nifty 50 with 5% moved from IT into banks).", *notes]
    routes = sorted({f"/api/stocks/{k[2:]}/price" if k.startswith("S:") else ("/api/macro/usdinr/daily" if k[2:] == USDINR else f"/api/indices/{k[2:]}/history")
                     for k in order})
    return Out(data, as_of=dates[-1], source=SOURCE, routes=routes, notes=notes)


# ------------------------------------------------------------------------------------------------ the tool list
_LOOK = {"type": "string", "enum": list(LOOKBACK), "default": "1y", "description": "How far back: 6m, 1y, 2y or 3y"}
_FREQ = {"type": "string", "enum": ["daily", "weekly"], "default": "daily", "description": "daily or weekly returns"}
_HOLDING = {"type": "object", "properties": {
    "symbol": {"type": "string", "maxLength": 40, "description": "NSE symbol of a listed share, for example HDFCBANK"},
    "index": {"type": "string", "maxLength": 40, "description": "Or an index code or name, for example NIF50 (Nifty 50)"},
    "weight": {"type": "number", "minimum": -100, "maximum": 100, "description": "Weight in percent (negative only to take a share out of an index held)"}}}
_HOLDINGS = {"type": "array", "minItems": 1, "maxItems": MAX_HOLDINGS + 2, "items": _HOLDING}
_SERIES = {"type": "string", "maxLength": 40, "description": "An index code or name (NIF50, NIFIT, NIFBAN, NIFPSUBAN, NIFFMC, NIFPHA, NIFAUT, NIFMET, NIF500, "
           "SNSXSENSEX ...) or USDINR"}

TOOLS = [
    Tool("get_market_series", "Index and USD/INR series",
         "Daily or weekly levels of the Nifty 50, sector indices (Nifty IT, Bank, PSU Bank, FMCG, Pharma, Auto, Metal ...), other NSE and BSE indices, "
         "and USD/INR (the FBIL reference rate), up to 3 years: each series' change, volatility and worst fall over the window, their correlations, "
         "and each one's beta against the first series listed, with the lookback, frequency and as-of date. Use it for questions such as the "
         "correlation of Nifty IT with USD/INR or how volatile an index has been.",
         {"series": {"type": "array", "minItems": 1, "maxItems": 6, "items": _SERIES, "description": "1 to 6 series; the first is the one the others' betas are against"},
          "lookback": _LOOK, "frequency": _FREQ,
          "include_levels": {"type": "boolean", "default": False, "description": "Also list the closes (the latest about 240 values in all)"}},
         get_market_series, ["series"]),
    Tool("portfolio_risk", "Portfolio risk",
         "For a portfolio given as weights: its beta against an index (default the Nifty 50), its volatility, each holding's beta, volatility, "
         "correlation and share of the portfolio's variance, and the correlation matrix, always with the lookback, frequency and as-of date. "
         "With compare_with, the same for a second set of weights and the difference in beta and volatility (for example 'move 5% from TCS into SBI'). "
         "A holding may be an index (for example NIF50 at 100% with -1.67% TCS and +1.67% SBIN describes the Nifty 50 with that change). Use it for "
         "beta, volatility, correlation or risk-contribution questions about named shares, or the member's own portfolio (use_my_portfolio: its "
         "saved quantities x latest prices). It describes; it never suggests weights.",
         {"holdings": dict(_HOLDINGS, description="The holdings and their weights in percent (adding up to 100; positive weights that do not are scaled)"),
          "use_my_portfolio": {"type": "boolean", "default": False, "description": "Use the member's own Equity portfolio instead of holdings"},
          "compare_with": dict(_HOLDINGS, description="Optional: a second set of weights to compare (before and after a change)"),
          "benchmark": {"type": "string", "maxLength": 40, "default": "NIF50", "description": "The index beta is measured against (default NIF50, the Nifty 50)"},
          "also_correlate": {"type": "array", "maxItems": 4, "items": _SERIES, "description": "Optional: indices or USDINR to add to the correlation matrix"},
          "lookback": _LOOK, "frequency": _FREQ},
         portfolio_risk),
]
DOING = {"get_market_series": "Reading index and rupee prices", "portfolio_risk": "Working out the portfolio's risk"}
