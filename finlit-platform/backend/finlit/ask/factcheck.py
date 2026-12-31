"""The correctness test (task #617; the owner, 7 Dec 2026: Multibagg's weekly test against a fixed set, "we are fail in lot of things"). The
Answer check's other sets score the shape and the wording; this one scores whether the answer is RIGHT.

- Live gold ("facts" set): about 60 questions on the 20 largest companies (their latest yearly revenue and net profit, ROE, P/E, promoter holding,
  and the latest quarter's revenue growth year on year), each with its right answer read from FinLit's own data at the moment of the run, through
  the same website routes FinLit AI reads, so the test never goes stale and needs no hand-kept answers.
- IndFin-Bench ("indfin" set): the Indian filings benchmark (100 questions over BSE/NSE companies, FY23 to FY26; CC-BY-NC-4.0, evaluation only),
  downloaded at the time of the run and never kept in the code.
- Scoring: the figures in the answer are read with Indian units (Rs, ₹, crore, lakh crore, %, x) and compared with the gold within a tolerance
  (amounts 2%, percentages 0.6 point, P/E 10% as the price moves during a day); a question with a written gold answer is judged by Claude against
  it (correct, partial, wrong). correct = 100, partial = 50, wrong or missing = 0."""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import json
import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple
from ..normalize.common import quarter_back
from ..ai import ledger   # task #780 (plan F0): every outside call measured

log = logging.getLogger("finlit.ask.factcheck")

LARGEST = ("RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "BHARTIARTL", "ITC", "SBIN", "LT", "HINDUNILVR", "BAJFINANCE", "KOTAKBANK",
           "AXISBANK", "MARUTI", "SUNPHARMA", "TITAN", "NTPC", "ULTRACEMCO", "ASIANPAINT", "WIPRO")


# ---------------------------------------------------------------------------------------------------- reading figures in an answer
_NUM = r"(?<![\w.])[-−–]?\d{1,3}(?:,\d{2,3})*(?:\.\d+)?(?![\d,])|(?<![\w.])[-−–]?\d+(?:\.\d+)?(?![\d,])"
AMOUNT = re.compile(r"(?:₹|rs\.?|inr)?\s*(" + _NUM + r")\s*(lakh crores?|lakh cr|lk cr|crores?|cr\b|bn\b|billion|million|mn\b|lakhs?\b)", re.I)
PERCENT = re.compile(r"(" + _NUM + r")\s*(?:%|per ?cent|pct\b)", re.I)
TIMES = re.compile(r"(?:p/?e(?: ratio)?(?: of| is| at| was|:)?\s*)(" + _NUM + r")|(" + _NUM + r")\s*(?:x|times)\b", re.I)


def _f(s: str) -> float:
    return float(s.replace(",", "").replace("−", "-").replace("–", "-"))


def amounts_crore(text: str) -> List[float]:
    """Every rupee amount in the answer, in crore (1 lakh crore = 1,00,000 crore; 1 billion = 100 crore; 1 million = 0.1 crore; 1 lakh = 0.01
    crore). Pure: tested."""
    out = []
    for m in AMOUNT.finditer(text or ""):
        v, unit = _f(m.group(1)), m.group(2).lower()
        if ("lakh" in unit and ("cr" in unit)) or unit == "lk cr":
            out.append(v * 100_000)
        elif unit in ("bn", "billion"):
            out.append(v * 100)
        elif unit in ("million", "mn"):
            out.append(v / 10)
        elif unit.startswith("lakh"):
            out.append(v / 100)
        else:
            out.append(v)
    return out


def percents(text: str) -> List[float]:
    return [_f(m.group(1)) for m in PERCENT.finditer(text or "")]


def multiples(text: str) -> List[float]:
    return [_f(m.group(1) or m.group(2)) for m in TIMES.finditer(text or "")]


def matches(kind: str, gold: float, text: str) -> bool:
    """Whether the answer states the gold figure within its tolerance. Pure: tested."""
    if kind == "amount":
        return any(abs(v - gold) <= max(1.0, abs(gold) * 0.02) for v in amounts_crore(text))
    if kind == "percent":
        return any(abs(v - gold) <= 0.6 for v in percents(text))
    if kind == "multiple":
        return any(abs(v - gold) <= max(0.5, abs(gold) * 0.10) for v in multiples(text))
    return False


# ---------------------------------------------------------------------------------------------------- live gold from FinLit's own data
def _last(xs: Sequence[Any]) -> Tuple[int, Optional[float]]:
    for i in range(len(xs) - 1, -1, -1):
        if isinstance(xs[i], (int, float)) and not isinstance(xs[i], bool):
            return i, float(xs[i])
    return -1, None


def gold_rows(sym: str, fin: Dict[str, Any], ratios: Dict[str, Any], own: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The questions about one company, each with its gold from FinLit's figures (the same routes FinLit AI reads). A figure FinLit does not hold
    makes no question. Pure: tested."""
    out: List[Dict[str, Any]] = []
    yearly = ((fin.get("yearly") or {}).get("pl") or {})
    periods, rows = yearly.get("periods") or [], yearly.get("rows") or {}
    for key, name in (("revenue", "revenue"), ("net_profit", "net profit")):
        i, v = _last(rows.get(key) or [])
        if v is not None and i < len(periods):
            out.append({"id": f"{sym}-{key}-fy", "question": f"What was {sym}'s {name} in {periods[i]}?", "kind": "amount", "gold": round(v, 1),
                        "goldText": f"₹{v:,.0f} crore ({periods[i]})"})
    q = ((fin.get("quarterly") or {}).get("pl") or {})
    qp, qr = q.get("periods") or [], (q.get("rows") or {}).get("revenue") or []
    i, v = _last(qr)
    j = quarter_back(q.get("periodEnds"), qp, i) if v is not None else None      # the quarter a year earlier, by its end
    if v is not None and j is not None and j < len(qr) and isinstance(qr[j], (int, float)) and qr[j] > 0 and v > 0:   # tasks #789, #940: no growth on a revenue of zero or below
        g = (v / float(qr[j]) - 1) * 100
        out.append({"id": f"{sym}-revenue-yoy", "question": f"By how much did {sym}'s revenue grow year on year in {qp[i]}?", "kind": "percent",
                    "gold": round(g, 1), "goldText": f"{g:.1f}% year on year ({qp[i]} against {qp[j]})"})
    latest = ratios.get("latest") or {}
    for key, name, kind in (("roe", "return on equity (ROE)", "percent"), ("pe", "P/E ratio", "multiple")):
        v = (latest.get(key) or {}).get("value")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append({"id": f"{sym}-{key}", "question": f"What is {sym}'s {name}?", "kind": kind, "gold": round(float(v), 2),
                        "goldText": f"{float(v):.2f}{'%' if kind == 'percent' else 'x'}"})
    for entry in own.get("latest") or []:
        label = str((entry or {}).get("label") or (entry or {}).get("category") or (entry or {}).get("key") or "").lower()
        v = (entry or {}).get("value", (entry or {}).get("pct"))
        if "promoter" in label and isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append({"id": f"{sym}-promoter", "question": f"What is the promoter holding in {sym}?", "kind": "percent", "gold": round(float(v), 2),
                        "goldText": f"{float(v):.2f}%"})
            break
    return out


async def live_rows(get, symbols: Sequence[str] = LARGEST) -> List[Dict[str, Any]]:
    """The facts set, read now: `get(path)` answers a website route as JSON (the Answer check's own signed-in client), or None."""
    out: List[Dict[str, Any]] = []
    for sym in symbols:
        fin, rat, own = await get(f"/api/stocks/{sym}/financials"), await get(f"/api/stocks/{sym}/ratios"), await get(f"/api/stocks/{sym}/ownership")
        out += gold_rows(sym, fin or {}, rat or {}, own or {})
    return out


# ---------------------------------------------------------------------------------------------------- IndFin-Bench
INDFIN_URL = "https://huggingface.co/datasets/cofacto/IndFin-Bench/resolve/main/IndFin-Bench.csv"   # public, not gated (checked 7 Dec 2026)


async def fetch_indfin(client: Any) -> List[Dict[str, Any]]:
    """IndFin-Bench, read at the time of the run (CC-BY-NC-4.0, evaluation only: never kept in the code, never put in a prompt or a cache)."""
    import csv
    import io
    r = await client.get(INDFIN_URL, follow_redirects=True, timeout=30.0)
    r.raise_for_status()
    return indfin_rows(list(csv.DictReader(io.StringIO(r.text))))


def indfin_rows(raw: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """IndFin-Bench rows as the check's questions: whatever the file calls them, a question and its gold answer. Pure: tested."""
    out = []
    for i, r in enumerate(raw):
        q = r.get("Question") or r.get("question")
        a = r.get("Atomic_Fact") or r.get("answer")
        if q and a:
            n = r.get("Question_Num") or str(i + 1)
            out.append({"id": f"indfin-{n}", "question": str(q).strip()[:480], "kind": "judge", "gold": None, "goldText": str(a).strip()[:1500],
                        "tier": r.get("Complexity_Category")})
    return out


JUDGE = ("You check one answer from FinLit AI against the right answer. Question: {question}\nRight answer: {gold}\nFinLit AI's answer:\n{answer}\n\n"
         "Is FinLit AI's answer right? Figures may be rounded or in other units (crore, lakh crore, %) but must agree; extra correct detail is fine. "
         'Reply with JSON only: {{"verdict": "correct" | "partial" | "wrong" | "missing", "why": "<one sentence>"}}')
POINTS = {"correct": 100.0, "partial": 50.0, "wrong": 0.0, "missing": 0.0}


@_ai_feature("factcheck")   # task #794 (F2): its outside AI calls follow this feature's mode
async def judge(client: Any, model: str, row: Dict[str, Any], answer: str) -> Dict[str, Any]:
    try:
        msg = await ledger.anthropic(client, "fact-check", route="ask:factcheck", model=model, max_tokens=200, messages=[{"role": "user", "content": JUDGE.format(
            question=row["question"], gold=row["goldText"], answer=(answer or "")[:6000])}])
        text = "".join(getattr(b, "text", "") for b in msg.content)
        v = json.loads(text[text.find("{"): text.rfind("}") + 1])
        verdict = v.get("verdict") if v.get("verdict") in POINTS else "wrong"
        return {"verdict": verdict, "why": str(v.get("why") or "")[:300]}
    except Exception:
        log.warning("factcheck: the judge failed on %s", row.get("id"), exc_info=True)
        return {"verdict": "unjudged", "why": "the judge could not be asked"}


async def score(row: Dict[str, Any], answer: str, error: Optional[str], client: Any = None, model: str = "claude-haiku-5-5") -> Dict[str, Any]:
    """One answer's correctness: the figure matched in the text (live gold), else the judge (a written gold answer)."""
    if error or not (answer or "").strip():
        return {"score": 0.0, "verdict": "missing", "why": error or "no answer", "gold": row.get("goldText")}
    if row["kind"] in ("amount", "percent", "multiple"):
        ok = matches(row["kind"], float(row["gold"]), answer)
        return {"score": 100.0 if ok else 0.0, "verdict": "correct" if ok else "wrong", "gold": row["goldText"],
                "why": "the answer states the right figure" if ok else f"the answer does not state {row['goldText']}"}
    if client is None:                # plan F3 (NO-API.md row 14): no judge model, so the right answer's figures are looked for by code
        from .graders_local import fact_judge
        j = fact_judge(row, answer)
        return {"score": POINTS.get(j["verdict"], 0.0), **j, "gold": row.get("goldText")}
    j = await judge(client, model, row, answer)
    return {"score": POINTS.get(j["verdict"], 0.0), **j, "gold": row.get("goldText")}


def summary(results: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Share right, partly right and wrong, overall and by kind of figure. Pure: tested."""
    def tally(rs):
        n = len(rs)
        return {"n": n, "correctPct": round(100 * sum(1 for r in rs if r["verdict"] == "correct") / n, 1) if n else None,
                "partialPct": round(100 * sum(1 for r in rs if r["verdict"] == "partial") / n, 1) if n else None,
                "score": round(sum(r["score"] for r in rs) / n, 1) if n else None}
    kinds = sorted({r.get("kind") or "judge" for r in results})
    return {"overall": tally(list(results)), "byKind": {k: tally([r for r in results if (r.get("kind") or "judge") == k]) for k in kinds}}
