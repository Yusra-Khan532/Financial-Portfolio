"""One company's RSI (ANSWER-PRESENTATION.md, 5.1): the figure its report holds, which band it is in, and how it moved. It describes past closes; it
is never a call on where the price goes. The RSI is part of the Gold plan: a report without it gives no document, and no figure is worked out around
that. Pure: tested (tests/test_answer_rsi.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional

from . import answerdoc as D
from . import answerfill as F
from .answerholders import _finish
from .answermove import _closes
from ..analytics.indicators import rsi

_RSI = re.compile(r"\brsi\b|\brelative strength index\b", re.I)
_OTHER = re.compile(r"\b(?:macd|bollinger|moving averages?|support|resistance|strategy|backtest)\b", re.I)          # more than the RSI is asked
HIGH, LOW, SHOWN = 70, 30, 126                             # the usual bands; about six months of sessions


def asked(question: str) -> bool:
    return bool(_RSI.search(question or "")) and not _OTHER.search(question or "")


def rsi_of(sym: str, name: str, prices: Any) -> Optional[Dict[str, Any]]:
    tech: Mapping[str, Any] = (prices or {}).get("technical") or {} if isinstance(prices, dict) else {}
    now, rows = tech.get("rsi14"), _closes(prices)
    if not isinstance(now, (int, float)) or isinstance(now, bool) or not 0 <= now <= 100 or not rows:
        return None
    doc = F._Doc(sym)
    day = str(D.day(rows[-1][0]))
    src = doc.source(f"FinLit company report, price and technicals, {name}", link=f"/stocks/{sym}#price", date=rows[-1][0])
    how = doc.source("FinLit Glossary: RSI (relative strength index)", link="/glossary/rsi-relative-strength-index")
    doc.put("rsi", D.cell(round(float(now), 1), "num", day, src))
    for cid, v in (("high", HIGH), ("low", LOW), ("n", 14)):
        doc.put(cid, D.cell(v, "count", "the usual reading", how))
    band = "overbought" if now > HIGH else "oversold" if now < LOW else ""
    first = f"{F.whose(name)} RSI was {{rsi}} on {day}, " + (f"{'above {high}' if band == 'overbought' else 'below {low}'}, which is usually called {band}." if band else "between {low} and {high}, so it is neither overbought nor oversold on the usual reading.")
    first += " It describes how fast the price moved, not where it goes next."
    grown = [(d, v) for (d, _), v in zip(rows, rsi([c for _, c in rows]))]
    settled = [(d, round(v, 1)) for d, v in grown[50:] if v is not None][-SHOWN:]          # the first readings still hang on where the prices held begin
    points: List[Dict[str, Any]] = []
    chart = None
    if len(settled) >= 30 and abs(settled[-1][1] - now) <= 0.5:          # the same figure by the same formula, or no line is drawn
        settled[-1] = (settled[-1][0], round(float(now), 1))
        vals = [v for _, v in settled]
        since = str(D.day(settled[0][0]))
        for cid, pick in (("top", max), ("bottom", min)):
            d, v = pick(settled, key=lambda t: t[1])
            doc.put(cid, D.cell(v, "num", str(D.day(d)), src))
        over, under = sum(v > HIGH for v in vals), sum(v < LOW for v in vals)
        doc.put("start", D.cell(vals[0], "num", since, src))
        doc.put("over", D.cell(over, "count", f"{since} to {day}", src))
        doc.put("under", D.cell(under, "count", f"{since} to {day}", src))
        doc.put("all", D.cell(len(vals), "count", f"{since} to {day}", src))
        points.append({"claim": f"It has ranged from {{bottom}} to {{top}} since {since}.",
                       "meaning": f"Of those {{all}} trading days, it was above {{high}} on {'{over}' if over else 'none'} and below {{low}} on {'{under}' if under else 'none'}."})
        chart = {"kind": "chart", "form": "line", "unit": "num", "title": F.ran(f"{F.whose(name)} RSI", vals[0], vals[-1], "{start}", "{rsi}", f", {since} to {day}"), "x": [str(D.day(d)) for d, _ in settled], "series": [{"name": "RSI", "values": vals}], "source": src,
                 "note": "Above seventy is usually called overbought, below thirty oversold."}
    parts = []
    for key, days in (("vsEma50Pct", 50), ("vsEma200Pct", 200)):
        v = tech.get(key)
        if isinstance(v, (int, float)) and round(abs(v), 1):
            doc.put(f"gap.{days}", D.cell(round(abs(v), 1), "pct", day, src))
            doc.put(f"d.{days}", D.cell(days, "count", "the days averaged", src))
            parts.append(f"{{gap.{days}}} {'above' if v > 0 else 'below'} its {{d.{days}}}-day average")
    if parts:
        points.append({"claim": f"The price itself is {' and '.join(parts)}.", "meaning": "The averages show the longer run; the RSI looks only at the latest days."})
    points += [{"claim": "Overbought doesn't mean too dear, and oversold doesn't mean cheap.", "meaning": "They say the price moved fast one way. A strong trend can stay there for weeks."}]
    late = bool(prices.get("provisionalLastBar"))
    return _finish("measure", sym, name, doc, first, f"The RSI over {{n}} trading days, on daily closes to {day}{', which was not yet the final close' if late else ''}.",
                   [chart, {"kind": "points", "title": "What to know", "items": points} if len(points) >= 2 else None,
                    {"kind": "howtoread", "title": "How to read an RSI", "text": "It runs from nought to a hundred and compares the days a share rose with the days it fell, over the last {n} trading days. The more the rises outweigh the falls, the higher it is.", "source": how}],
                   (f"Why did {name} move in the last month?", f"What went well and what did not in {F.whose(name)} latest results?", f"How is {name} valued against its own history?"))
