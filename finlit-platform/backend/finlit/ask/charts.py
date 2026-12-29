"""Task #779 (FinLit AI plan D17): charts in answers, drawn from the figures the answer's own tools returned, never from the model's words.

After an answer is written, the tool results it read (memory.tool_results_of: the company cards read first and every tool round) are looked at
for series a chart can show, and at most two charts go to the panel as a `charts` event, each with its source and date:

  get_financials       revenue and net profit by quarter or year (bars, in the statement's unit)
  get_price_history    the closing price (a line; at most 120 points, the last always kept)
  get_ratios           the ratios the question names (ROE, ROCE, margins), else ROE and ROCE, by year (lines, %)
  get_shareholding     promoters, foreign and domestic institutions by quarter (lines, % of shares)

The question decides the order (a price question shows the price first). A series needs at least three periods with a figure; a gap stays a gap
(null), never an invented point. Every value is a number read from the tool's JSON as it was given to the model, so the chart and the answer
always agree with the data FinLit read; nothing is computed except picking every n-th price point for a long series (said on the chart)."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

MAX_CHARTS = 2
MAX_POINTS = 120
MIN_POINTS = 3
SOURCE_PAGE = "FinLit's company page"

_PRICE_Q = re.compile(r"\b(?:price|share price|stock price|trad(?:e|ed|ing)|moved?|movement|fell|rose|rall(?:y|ied)|return|returns|52[- ]week|chart|high|low)\b", re.I)
_FIN_Q = re.compile(r"\b(?:revenue|sales|profit|profits|earnings|results?|income|turnover|growth|grew|quarter|quarterly|annual|yearly)\b", re.I)
_RATIO_Q = re.compile(r"\b(?:roe|roce|return on (?:equity|capital)|margins?|opm|npm|ratios?)\b", re.I)
_OWN_Q = re.compile(r"\b(?:sharehold\w*|promoters?|fii|dii|institution\w*|ownership|holding pattern|stake)\b", re.I)

RATIO_NAMES = {"roe": "ROE", "roce": "ROCE", "roa": "ROA", "operating_margin": "Operating margin", "opm": "Operating margin", "net_margin": "Net margin",
               "npm": "Net margin", "ebitda_margin": "EBITDA margin"}
RATIO_WORDS = [("roe", re.compile(r"\broe\b|return on equity", re.I)), ("roce", re.compile(r"\broce\b|return on capital", re.I)),
               ("operating_margin", re.compile(r"operating margin|\bopm\b|\bmargins?\b", re.I)), ("opm", re.compile(r"operating margin|\bopm\b|\bmargins?\b", re.I)),
               ("net_margin", re.compile(r"net margin|\bnpm\b|profit margin", re.I)), ("npm", re.compile(r"net margin|\bnpm\b|profit margin", re.I))]
OWN_NAMES = {"promoters": "Promoters", "fii": "Foreign institutions (FII)", "dii": "Domestic institutions (DII)"}
REVENUE_KEYS = ("revenue", "sales", "total_income", "net_sales")
PROFIT_KEYS = ("net_profit", "pat", "profit_after_tax")


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if v == v and abs(v) < 1e15 else None      # NaN and absurd values are gaps


def _env(text: Any) -> Optional[Dict[str, Any]]:
    if isinstance(text, list):            # a tool_result's content as blocks
        text = "".join(b.get("text", "") if isinstance(b, dict) else str(getattr(b, "text", "")) for b in text)
    if not isinstance(text, str) or not text.startswith("{"):
        return None
    try:
        env = json.loads(text)
    except ValueError:
        return None
    return env if isinstance(env, dict) and isinstance(env.get("data"), dict) else None


def _enough(values: Sequence[Optional[float]]) -> bool:
    return sum(1 for v in values if v is not None) >= MIN_POINTS


def _sym(data: Dict[str, Any], args: Dict[str, Any]) -> str:
    s = str(data.get("symbol") or args.get("symbol") or "").upper()
    return s if re.fullmatch(r"[A-Z0-9&\-.]{1,20}", s) else ""


def _meta(env: Dict[str, Any], sym: str, what: str) -> Dict[str, Any]:
    return {"source": f"{env.get('source') or SOURCE_PAGE}, {what}", "asOf": str(env.get("asOf") or "")[:10] or None,
            "link": f"/stocks/{sym}" if sym else None}


def financials(env: Dict[str, Any], args: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    d = env["data"]
    pl = d.get("profitAndLoss") or {}
    periods, rows = pl.get("periods") or [], pl.get("rows") or {}
    if not isinstance(periods, list) or not isinstance(rows, dict) or len(periods) < MIN_POINTS:
        return None
    series = []
    for keys, name in ((REVENUE_KEYS, "Revenue"), (PROFIT_KEYS, "Net profit")):
        key = next((k for k in keys if isinstance(rows.get(k), list)), None)
        if key:
            vals = [_num(v) for v in rows[key]][-len(periods):]
            if len(vals) == len(periods) and _enough(vals):
                series.append({"name": "Total income" if key == "total_income" else name, "values": vals})
    if not series:
        return None
    sym, period = _sym(d, args), "quarterly" if d.get("period") == "quarterly" else "yearly"
    unit = str(d.get("unit") or "Cr")
    unit = "₹ Cr" if unit.lower() in ("cr", "crore", "₹ cr", "rs cr", "inr cr") else unit[:12]
    basis = d.get("statementBasis")
    return {"id": f"fin-{sym}-{period}", "kind": "bar", "title": f"{sym}: {' and '.join(s['name'].lower() for s in series).capitalize()}, {period}",
            "unit": unit, "x": [str(p)[:12] for p in periods], "series": series,
            **_meta(env, sym, f"financials ({basis})" if basis else "financials")}


def price(env: Dict[str, Any], args: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    d = env["data"]
    rows = [r for r in (d.get("prices") or []) if isinstance(r, dict) and isinstance(r.get("date"), str)]
    pts = [(r["date"][:10], _num(r.get("close"))) for r in rows]
    if not _enough([v for _, v in pts]):
        return None
    note = None
    if len(pts) > MAX_POINTS:                      # every n-th close, the last always kept: said on the chart
        step = -(-len(pts) // MAX_POINTS)
        kept = pts[::-1][::step][::-1]
        if kept[-1] != pts[-1]:
            kept.append(pts[-1])
        note = f"Every {step}th {'week' if d.get('interval') == 'weekly' else 'trading day'} of {len(pts)} is shown; the last close is always shown."
        pts = kept
    sym = _sym(d, args)
    interval = "weekly" if d.get("interval") == "weekly" else "daily"
    return {"id": f"px-{sym}", "kind": "line", "title": f"{sym}: share price, {interval} close", "unit": "₹", "x": [p for p, _ in pts],
            "series": [{"name": "Close", "values": [v for _, v in pts]}], **_meta(env, sym, f"price history {d.get('from') or ''} to {d.get('to') or ''}".strip()),
            **({"note": note} if note else {})}


def ratios(env: Dict[str, Any], args: Dict[str, Any], question: str) -> Optional[Dict[str, Any]]:
    d = env["data"]
    hist = d.get("history") or {}
    periods, rows = hist.get("periods") or [], hist.get("rows") or {}
    if not isinstance(periods, list) or not isinstance(rows, dict) or len(periods) < MIN_POINTS:
        return None
    wanted = [k for k, rx in RATIO_WORDS if rx.search(question or "") and isinstance(rows.get(k), list)]
    keys = list(dict.fromkeys(wanted or [k for k in ("roe", "roce") if isinstance(rows.get(k), list)]))[:3]
    names_seen = set()
    series = []
    for k in keys:
        name = RATIO_NAMES.get(k, k.upper())
        vals = [_num(v) for v in rows[k]][-len(periods):]
        if name not in names_seen and len(vals) == len(periods) and _enough(vals):
            names_seen.add(name)
            series.append({"name": name, "values": vals})
    if not series:
        return None
    sym = _sym(d, args)
    return {"id": f"ratio-{sym}", "kind": "line", "title": f"{sym}: {', '.join(s['name'] for s in series)} by year", "unit": "%",
            "x": [str(p)[:12] for p in periods], "series": series, **_meta(env, sym, "ratios")}


def shareholding(env: Dict[str, Any], args: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    d = env["data"]
    periods, ser = d.get("periods") or [], d.get("series") or {}
    if not isinstance(periods, list) or not isinstance(ser, dict) or len(periods) < MIN_POINTS:
        return None
    series = []
    for k, name in OWN_NAMES.items():
        vals = [_num(v) for v in (ser.get(k) or [])][-len(periods):]
        if len(vals) == len(periods) and _enough(vals):
            series.append({"name": name, "values": vals})
    if not series:
        return None
    sym = _sym(d, args)
    return {"id": f"own-{sym}", "kind": "line", "title": f"{sym}: shareholding by quarter", "unit": "% of shares", "x": [str(p)[:12] for p in periods],
            "series": series, **_meta(env, sym, "shareholding pattern")}


def _rank(name: str, question: str) -> int:
    order = {"get_financials": 1, "get_price_history": 2, "get_ratios": 3, "get_shareholding": 4}
    hit = {"get_financials": _FIN_Q, "get_price_history": _PRICE_Q, "get_ratios": _RATIO_Q, "get_shareholding": _OWN_Q}[name].search(question or "")
    return order[name] - (10 if hit else 0)


def build(reads: Sequence[Tuple[str, Dict[str, Any], Any]], question: str) -> List[Dict[str, Any]]:
    """At most MAX_CHARTS charts from what the answer read, the ones the question is about first; [] when nothing read makes a chart."""
    found: List[Tuple[int, int, Dict[str, Any]]] = []
    seen = set()
    for i, (name, args, text) in enumerate(reads or []):
        if name not in ("get_financials", "get_price_history", "get_ratios", "get_shareholding"):
            continue
        env = _env(text)
        if env is None:
            continue
        a = args if isinstance(args, dict) else {}
        try:
            c = {"get_financials": lambda: financials(env, a), "get_price_history": lambda: price(env, a),
                 "get_ratios": lambda: ratios(env, a, question), "get_shareholding": lambda: shareholding(env, a)}[name]()
        except Exception:      # a malformed result makes no chart; it never breaks the answer
            c = None
        if c and c["id"] not in seen:
            seen.add(c["id"])
            found.append((_rank(name, question), -i, c))      # the question's own kind first; of the same kind, the latest read
    found.sort(key=lambda x: (x[0], x[1]))
    return [c for _, _, c in found[:MAX_CHARTS]]
