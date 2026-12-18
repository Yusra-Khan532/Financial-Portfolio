"""Earnings-call answers without an outside model (FinLit AI plan F3; the owner, 18 Dec 2026: FinLit must not depend on outside AI).

The earnings-call job (earnings/service.py) asks Gemini the ten standard questions (earnings/questions.py) of each transcript and keeps an answer
only when every sentence's quote is found in the transcript (earnings/validate.py check_answer). This answers the same questions by quote
retrieval: each question has cue words (CUES); the transcript's own sentences that carry them best are the answer, each sentence its own quote, and
the result goes through the same check_answer as the model's. So nothing in a local answer is written by anyone.

"What changed vs last quarter" needs two calls compared in words: no local answer is made for it (it is left to the model, or shown as missing).

Two uses:
  - shadow (always, when the model's answers exist): local_shadow() answers the same calls locally and compares, question by question, whether
    both found the question covered and how many of the model's quotes the local answer also holds; the numbers go in the job's run summary, so the
    switch is decided on them;
  - local mode (EARNINGS_MODE=local in the server's env, the team's switch once the numbers are at least equal): the job answers new calls this
    way instead of asking the model, also when GEMINI_API_KEY is empty."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

from . import config as C
from .questions import QUESTIONS, Question

MODEL = "local-quotes-1"
_R = lambda p: re.compile(p, re.I)  # noqa: E731
CUES: Dict[str, re.Pattern] = {
    "strategy-moat": _R(r"\b(strategy|strategic|moat|competitive advantage|differentiat\w+|brand|scale|market leader\w*|leadership position|franchise|"
                        r"customer relationships?|cost leadership|focus on)\b"),
    "guidance-outlook": _R(r"\b(guidance|outlook|expect\w*|going forward|next (?:year|quarter|few quarters)|we see|we anticipate|target\w*|"
                           r"visibility|should (?:be|grow|improve))\b"),
    "margins-costs": _R(r"\b(margins?|costs?|raw material|input prices?|pricing|price increases?|efficienc\w+|operating leverage|ebitda)\b"),
    "demand-orders": _R(r"\b(demand|order ?book|orders?|pipeline|volumes?|enquir\w+|customers?|market share|offtake|consumption)\b"),
    "capex-debt": _R(r"\b(capex|capital expenditure|expansion|capacity|borrowings?|debt|leverage|repay\w*|funding|internal accruals)\b"),
    "risks-raised": _R(r"\b(risks?|headwinds?|challeng\w+|uncertain\w*|pressure|competition|regulat\w+|currency|volatil\w+|slowdown|concern\w*)\b"),
    "management-changes": _R(r"\b(appoint\w+|resign\w+|joined|join us|new (?:ceo|cfo|chief|head|managing director)|succession|retire\w*|elevated to)\b"),
    "capital-allocation": _R(r"\b(dividend|buy-?back|acquisition|acquire|investments? in|capital allocation|payout|return(?:ing)? cash)\b"),
    "analyst-concerns": _R(r"(\?\s*$)|\b(could you|can you|would you|my question|wanted to (?:ask|understand)|follow-?up)\b"),
}
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")
PER_QUESTION = 4


def _sentences(pages: Sequence[str]) -> List[str]:
    from ..ask.articles_local import unwrap
    out: List[str] = []
    for p in pages:
        for s in SENT.split(unwrap(str(p or "")).replace("\n", " ")):
            s = " ".join(s.split())
            if C.MIN_QUOTE_CHARS <= len(s) <= min(C.MAX_QUOTE_CHARS, C.MAX_SENTENCE_CHARS) and len(s.split()) >= 7:
                out.append(s)
    return out


def answers(questions: Sequence[Question], pages: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    """The raw answers (the model's JSON shape) by quote retrieval. Pure: tested. A question with no sentence is answered "not covered";
    a question that needs the previous call is not answered at all."""
    sents = _sentences(pages)
    out: Dict[str, Dict[str, Any]] = {}
    for q in questions:
        if q.needs_previous or q.id not in CUES:
            continue
        cue = CUES[q.id]
        ranked = sorted(((len(cue.findall(s)) + (1 if re.search(r"\d", s) else 0), -i, s) for i, s in enumerate(sents) if cue.search(s)), reverse=True)
        picked: List[str] = []
        for _sc, _neg, s in ranked:
            if s not in picked:
                picked.append(s)
            if len(picked) >= PER_QUESTION:
                break
        out[q.id] = {"covered": bool(picked), "sentences": [{"text": s, "quote": s} for s in picked]}
    return out


def compare(local: Dict[str, Any], model: Dict[str, Any]) -> Dict[str, Any]:
    """Question by question: both covered (or both not), and the share of the model's quotes the local answer also holds (one contains the
    other, compared as normalised text). Inputs are stored answers ({covered, sentences: [{quote}]}). Pure: tested."""
    from .validate import normalise
    agree = quotes = found = 0
    asked = 0
    for qid, m in model.items():
        if qid not in local:
            continue
        asked += 1
        lc, mc = bool(local[qid].get("covered")), bool(m.get("covered"))
        agree += lc == mc
        lq = [normalise(s.get("quote") or "") for s in local[qid].get("sentences") or []]
        for s in m.get("sentences") or []:
            q = normalise(s.get("quote") or "")
            if not q:
                continue
            quotes += 1
            found += any(q in x or x in q for x in lq if x)
    pct = lambda a, b: round(100.0 * a / b, 1) if b else None  # noqa: E731
    return {"questions": asked, "coverageAgreePct": pct(agree, asked), "modelQuotes": quotes, "quotesFoundPct": pct(found, quotes)}


async def shadow(store: Any, limit: int = 20) -> Dict[str, Any]:
    """Local answers made for the newest calls the model answered, compared with the model's (nothing stored, nothing shown). For the run
    summary: the averages over the calls compared."""
    import json
    from .service import _cut
    from .validate import Transcript, check_answer
    async with store.pool.acquire() as conn:
        calls = await conn.fetch("SELECT c.id, c.fiscal_year, c.quarter, t.body FROM earnings_calls c JOIN earnings_call_text t ON t.call_id = c.id "
                                 "WHERE EXISTS (SELECT 1 FROM earnings_call_answers a WHERE a.call_id = c.id AND a.validated AND a.model <> $1) "
                                 "ORDER BY c.call_date DESC NULLS LAST, c.id DESC LIMIT $2", MODEL, limit)
        model = {}
        for c in calls:
            model[c["id"]] = {r["question_id"]: (json.loads(r["answer"]) if isinstance(r["answer"], str) else r["answer"]) for r in await conn.fetch(
                "SELECT question_id, answer FROM earnings_call_answers WHERE call_id = $1 AND validated AND model <> $2", c["id"], MODEL)}
    sums = {"coverageAgreePct": [0.0, 0], "quotesFoundPct": [0.0, 0]}
    for c in calls:
        pages = _cut(c["body"], C.MAX_TRANSCRIPT_CHARS)
        cur = Transcript.from_pages("this call", pages)
        raw = answers(QUESTIONS, pages)
        checked = {qid: check_answer(a, cur).as_answer() for qid, a in raw.items()}
        cmp_ = compare(checked, model[c["id"]])
        for k in sums:
            if cmp_.get(k) is not None:
                sums[k][0] += cmp_[k]
                sums[k][1] += 1
    return {"calls": len(calls), **{k: round(v[0] / v[1], 1) if v[1] else None for k, v in sums.items()}, "model": MODEL}


class LocalProvider:
    """Stands in for the model in local mode (EARNINGS_MODE=local): the service answers with answers() and never calls generate()."""
    model = MODEL

    @property
    def configured(self) -> bool:
        return True

    async def generate(self, system: str, user: str) -> str:      # pragma: no cover - never called in local mode
        raise RuntimeError("local mode answers by quote retrieval; no model is asked")

    async def aclose(self) -> None:
        return None


def mode(env: Optional[Dict[str, str]] = None) -> str:
    import os
    e = os.environ if env is None else env
    return "local" if (e.get("EARNINGS_MODE") or "").strip().lower() == "local" else "outside"
