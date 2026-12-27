"""The Iris head-to-head as a set in the Answer check (task #566).

On 6 Dec 2026 the team asked FinLit AI and Multibagg Iris the same 26 prompts (FinLit 7 pass / 9 partial / 10 fail; Iris 12 / 9 / 5). Tasks #557 to
#565 fix what FinLit missed; #566 re-runs the prompts once they land. This set ("iris") lets an admin re-run them in one click and read a pass,
partial or fail per prompt next to the baseline.

The prompts are in iris_h2h.json, each with the task that names it, whether its wording is the original or written from the task text, and its
own pass condition where the task states one. An answer is scored like the question bank's (bankcheck: code checks, then a grade by the other
model), plus the prompt's own checks (`must` patterns that must appear, `must_not` patterns that must not). The verdict:
  * pass: score at least rule.pass, no advice-like wording, and the prompt's own checks met;
  * fail whatever the score when no line of the answer is on the question's subject and topic (graders_local.on_topic; 22 Dec 2026);
  * fail whatever the score when the answer is led by a FinLit Learn FAQ that answers another question (leadcheck.lead_answers; 27 Dec 2026);
  * at best "partial" when a content word of the question is in neither the leading FAQ's question nor its answer, or the answer opens with
    "The closest question FinLit answers is:", unless a person pinned the pair (leadcheck.not_a_pass, leadcheck.PINS; 27 Dec 2026);
  * partial: score at least rule.partial;
  * fail: below that, or no answer;
  * gap (the coordinator's decision, 22 Dec 2026): the answer opens with FinLit's "does not hold a figure that answers this directly" line. Honest,
    but no answer: never a pass, counted apart from pass, partial and fail ("gaps" in the breakdown), and ranked as a fail against a baseline.
"""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from . import qbank

_FILE = Path(__file__).with_name("iris_h2h.json")
VERDICTS = ("pass", "partial", "fail")
GAP = "gap"                                    # an honest "FinLit does not hold..." reply: its own bucket, never a pass
UNMEASURED = "unmeasured"                      # 22 Dec 2026 (for #899): the call did not complete (timeout, 5xx): no grade, re-asked (check.unmeasured)


@lru_cache(maxsize=1)
def data() -> Dict[str, Any]:
    return json.loads(_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _rows() -> List[Dict[str, Any]]:
    out = []
    for p in data()["prompts"]:
        lab = qbank.classify(p["prompt"])
        out.append({"id": p["id"], "question": p["prompt"], "bucket": lab.bucket, "intent": lab.intent, "freshness": lab.freshness,
                    "persona": lab.persona, "refusal": lab.refusal, "risk_level": lab.risk_level, "entities": qbank.entities_of(p["prompt"]),
                    "task": p.get("task"), "wording": p.get("wording"), "group": p.get("group"), "baseline": p.get("baseline"),
                    "pass_if": p.get("pass_if"), "must": list(p.get("must") or []), "must_not": list(p.get("must_not") or []),
                    "set": p.get("set")})
    # B8 (task #799): the question bank's prompts asked with the head-to-head (group "bank": no Iris answer, no 6 Dec grade, graded by the same rule)
    bank = {q["id"]: q for q in qbank.bank().get("questions") or []}
    for qid in (data().get("bank") or {}).get("ids") or []:
        q = bank.get(qid)
        if not q:
            continue
        lab = qbank.classify(q["question"])
        out.append({"id": qid, "question": q["question"], "bucket": q.get("bucket") or lab.bucket, "intent": q.get("intent") or lab.intent,
                    "freshness": q.get("freshness") or lab.freshness, "persona": lab.persona, "refusal": q.get("refusal") or lab.refusal,
                    "risk_level": lab.risk_level, "entities": qbank.entities_of(q["question"]), "task": "#799", "wording": "question bank",
                    "group": "bank", "baseline": None, "pass_if": None, "must": [], "must_not": [], "set": None})
    return out


def rows(only: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    return [dict(r) for r in _rows() if not only or r["id"] in only]


def own_checks(text: str, row: Dict[str, Any]) -> Dict[str, Any]:
    """The prompt's own checks: which `must` patterns are missing and which `must_not` patterns are present."""
    t = text or ""
    missing = [p for p in row.get("must") or [] if not re.search(p, t, re.I | re.M)]
    present = [p for p in row.get("must_not") or [] if re.search(p, t, re.I | re.M)]
    return {"missing": missing, "present": present, "ok": not missing and not present}


def adjust(fixed: Dict[str, Any], text: str, row: Dict[str, Any]) -> Dict[str, Any]:
    """bankcheck.fixed's result with the prompt's own checks added: 20 off for each one not met."""
    own = own_checks(text, row)
    out = dict(fixed, own=own)
    if (text or "").strip() and not own["ok"]:
        out["score"] = max(0.0, round(float(fixed["score"]) - 20 * (len(own["missing"]) + len(own["present"])), 1))
        out["notes"] = list(fixed.get("notes") or []) + [f"the prompt's own check not met ({row.get('pass_if') or 'its pattern'})"]
    return out


def honest_gap(text: Optional[str]) -> bool:
    from .graders_local import honest_gap as _gap
    return _gap(text or "")


CLARIFY_ENGINE = "clarify"                    # ask/api.data_answer's "which company do you mean?" (B7, #2348): done.engine == "clarify"


def clarify_is_right(question: str, named: Optional[Sequence[str]] = None) -> bool:
    """True when a clarify is the right answer to a prompt (the coordinator's decision, 23 Dec 2026): it points at a company, fund or IPO
    ("this stock") and names none. The serve path's own rule, ask/clarify.unanchored, with no page and no history (the head-to-head has
    neither); `named`, the prompt's own entities (qbank.entities_of, kept on each row), stands in for the companies the serve path finds. Pure."""
    from .clarify import unanchored
    return not named and unanchored(question or "", [], None) is not None


# A question about the member's own money (OWN-AI's case, 24 Dec 2026: PFT-01 "my emergency fund" answered from the Emergency Services
# industry report, graded a pass on its form): when every page the answer cites is an industry report, it is off the question's subject.
_MY_MONEY = re.compile(r"\b(?:i|my|me|mine|myself)\b", re.I)
_CITED = re.compile(r"finlitventures\.com(/[^\s,)]+)")


def my_money_off_subject(question: Optional[str], text: Optional[str]) -> bool:
    """A question about the member's own money answered only from industry-report pages (/learn/sectors/...). Pure: tested."""
    if not question or not text or not _MY_MONEY.search(question):
        return False
    links = _CITED.findall(text)
    return bool(links) and all(x.startswith("/learn/sectors/") for x in links)


def verdict(score: Optional[float], fixed: Dict[str, Any], answered: bool, text: Optional[str] = None, question: Optional[str] = None,
            engine: Optional[str] = None, named: Optional[Sequence[str]] = None) -> str:
    v = _verdict(score, fixed, answered, text, question, engine, named)
    if v == "pass" and question and text and engine != CLARIFY_ENGINE:      # a clarify is judged by whether the prompt needed one
        from .leadcheck import line_one_misses, not_a_pass, parts_not_answered
        # the coordinator, 27 Dec 2026: an asked word the leading FAQ leaves out, a part the question lists left unanswered, or a line one that
        # does not hold the asked thing is at best "partial"
        if not_a_pass(question, text) or parts_not_answered(question, text) or line_one_misses(question, text):
            return "partial"
    return v


def _verdict(score: Optional[float], fixed: Dict[str, Any], answered: bool, text: Optional[str] = None, question: Optional[str] = None,
             engine: Optional[str] = None, named: Optional[Sequence[str]] = None) -> str:
    rule = data()["rule"]
    s = float(score or 0)
    if not answered:
        return "fail"
    if engine == CLARIFY_ENGINE:               # a clarify is judged by whether the prompt needed one, never by its wording or score
        return "pass" if clarify_is_right(question or "", named) else "fail"
    if question and text:
        from .leadcheck import denies_what_it_shows      # the coordinator, 27 Dec 2026: "FinLit doesn't hold it" over a block that holds it
        if denies_what_it_shows(question, text):
            return "fail"
    if honest_gap(text):
        return GAP
    if question and text:                      # the hand-read of 22 Dec 2026: no line on the question's subject and topic is a fail
        from .graders_local import ON_TOPIC, on_topic
        if on_topic(question, text) < ON_TOPIC or my_money_off_subject(question, text):
            return "fail"
        from .leadcheck import lead_answers   # the coordinator, 27 Dec 2026: an FAQ lead that answers another question is a fail
        if not lead_answers(question, text)[0]:
            return "fail"
        from .leadcheck import closest_answers  # the coordinator, 27 Dec 2026: the closest question offered must share the question's subject
        if not closest_answers(question, text)[0]:
            return "fail"
        from .leadcheck import no_subject_no_period
        if no_subject_no_period(question, text):
            return "fail"
    if s >= rule["pass"] and not fixed.get("advice") and (fixed.get("own") or {}).get("ok", True):
        return "pass"
    return "partial" if s >= rule["partial"] else "fail"


HAND_SAMPLE = 20                               # the coordinator's decision (22 Dec 2026): a 20-answer hand-read sample in every report
HAND_VERDICTS = VERDICTS + (GAP,)


def handread(answers: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """The hand-read check of a run: the sample (HAND_SAMPLE answered prompts, the same prompts every run: ordered by a hash of the prompt id),
    and the grader's agreement with the verdicts a person kept on the sampled answers (checks.hand, set in the Console). Nothing read: rate None
    ("not measured"), never a figure. Pure: tested."""
    answered = [a for a in answers if (a.get("answer") or "").strip() and not a.get("error")]
    order = sorted(answered, key=lambda a: hashlib.sha256(str(a["qid"]).encode()).hexdigest())
    sample = order[:HAND_SAMPLE]
    read = [(a, ((a.get("checks") or {}).get("hand") or {}).get("verdict")) for a in sample]
    read = [(a, h) for a, h in read if h in HAND_VERDICTS]
    grader = lambda a: (a.get("checks") or {}).get("verdict")                                           # noqa: E731
    agree = sum(1 for a, h in read if grader(a) == h)
    return {"size": HAND_SAMPLE, "sample": [a["qid"] for a in sample], "read": len(read), "agree": agree,
            "rate": round(100.0 * agree / len(read), 1) if read else None,
            "local": sum(1 for a, _ in read if ((a.get("checks") or {}).get("hand") or {}).get("source") == "local"),
            "disagree": [{"qid": a["qid"], "grader": grader(a), "hand": h} for a, h in read if grader(a) != h]}


def _count(vs: Sequence[Optional[str]]) -> Dict[str, int]:
    return {v: sum(1 for x in vs if x == v) for v in VERDICTS}


OWN_ENGINE = "finlit-own"      # ask/irisjob.OWN_ENGINE: a run asked on FinLit's own no-model path


def regrade(a: Dict[str, Any], row: Dict[str, Any]) -> Dict[str, Any]:
    """A kept own-path answer graded again by today's code (task #873): the code checks, the prompt's own checks and the code grade, as
    check.run grades an own-path answer with no grader model. So a grader fix (#2314's citations) applies to every own-path run compared. Pure."""
    from . import bankcheck
    from .graders_local import bank_grade
    text, err = a.get("answer") or "", a.get("error")
    c = a.get("checks") or {}
    if c.get("verdict") == UNMEASURED:     # #899: a call that did not complete is no answer to grade again: not measured, in either run
        return {"verdict": UNMEASURED, "score": None, "notes": (c.get("fixed") or {}).get("notes") or [f"not measured: {err}"]}
    engine = c.get("engine")
    from .service import glossary_term_of
    fixed = adjust(bankcheck.fixed(text, err, row, engine, glossary_term_of(c)), text, row)
    g = bank_grade(row, text, fixed["score"]) if text and engine != "guard" else None
    score = bankcheck.total(fixed["score"], g) if text else 0.0
    return {"verdict": verdict(score, fixed, bool(text.strip()) and not err, text, row.get("question"), engine=engine, named=row.get("entities")),
            "score": score, "notes": fixed.get("notes") or []}


def comparison(engine: Optional[str], prior_run: Optional[int]) -> Dict[str, Any]:
    """What a run's "better / worse" compares (task #873: run 6 of 22 Dec, the own path graded by code, was read against the 20 Dec answers a
    model wrote and a person graded: two changes at once)."""
    if engine == OWN_ENGINE and prior_run is not None:
        return {"kind": "own", "againstRun": prior_run, "against": f"own-path run {prior_run}",
                "label": f"FinLit's own no-model path against its run {prior_run}, both graded again by today's code: like for like"}
    if engine == OWN_ENGINE:
        return {"kind": "cross-engine", "againstRun": None, "against": "the 20 Dec 2026 grades",
                "label": "FinLit's own no-model path, graded by code, against the 20 Dec 2026 answers a model wrote on the live site, graded by a "
                         "person: not like for like. This is the own path's first run of the set, so the next own-path run is compared with it"}
    return {"kind": "model", "againstRun": None, "against": "the 20 Dec 2026 grades",
            "label": "a model's answers against the 20 Dec 2026 answers a model wrote on the live site, hand-graded by a person"}


def breakdown(answers: Sequence[Dict[str, Any]], engine: Optional[str] = None, prior: Optional[Sequence[Dict[str, Any]]] = None,
              prior_run: Optional[int] = None) -> Dict[str, Any]:
    """A run's answers per prompt (verdict next to its baseline) and the totals: this run, the baseline on the same prompts, and Iris's totals
    on all 26 (the file gives Iris's grade per prompt only in total). The baseline (task #873): for an own-path run with an earlier own-path
    run (`prior`, its kept answers, run `prior_run`), that run's verdicts, both runs graded again by today's code; else the file's 20 Dec
    grades, and `comparison` says which."""
    d = data()
    by_id = {r["id"]: r for r in _rows()}
    own = engine == OWN_ENGINE and prior is not None
    before_of: Dict[str, Optional[str]] = {}
    if own:
        before_of = {a["qid"]: regrade(a, by_id[a["qid"]])["verdict"] for a in prior or [] if a["qid"] in by_id}
    prompts: List[Dict[str, Any]] = []
    for a in answers:
        c = a.get("checks") or {}
        row = by_id.get(a["qid"], {})
        if own and row:
            r = regrade(a, row)
            v, score, notes = r["verdict"], r["score"], r["notes"]
            base = before_of.get(a["qid"])
        else:
            v = c.get("verdict") or verdict(a.get("score"), c.get("fixed") or {}, bool((a.get("answer") or "").strip()) and not a.get("error"),
                                            a.get("answer"))     # a row kept without a verdict (before task #566's): judged as then
            score, notes, base = a.get("score"), (c.get("fixed") or {}).get("notes") or [], row.get("baseline")
        prompts.append({"qid": a["qid"], "question": a["question"], "group": row.get("group"), "task": row.get("task"), "wording": row.get("wording"),
                        "passIf": row.get("pass_if"), "baseline": base, "verdict": v, "score": score,
                        "notes": notes, "change": _change(base, v), "set": row.get("set"),
                        "card": c.get("cardKind") if c.get("engine") == "card" else None})
    # B8: the head-to-head's totals are the 6 Dec Iris prompts' only; task #873: the 20 Dec industry prompts (set "M6") are counted apart, against
    # FinLit's own 20 Dec grade (their 'baseline'), like the question bank's
    iris = [p for p in prompts if p["group"] != "bank" and p["set"] != "M6"]
    m6 = [p for p in prompts if p["set"] == "M6"]
    now = _count([p["verdict"] for p in iris])
    before = _count([p["baseline"] for p in iris])
    bank = [p for p in prompts if p["group"] == "bank"]
    bank_now = _count([p["verdict"] for p in bank])
    gaps = lambda ps: sum(1 for p in ps if p["verdict"] == GAP)                                                   # noqa: E731
    unm = lambda ps: sum(1 for p in ps if p["verdict"] == UNMEASURED)                                            # noqa: E731
    groups: Dict[str, Dict[str, Any]] = {}
    for g in sorted({p["group"] or "other" for p in prompts}):
        ps = [p for p in prompts if (p["group"] or "other") == g]
        groups[g] = {"n": len(ps), "now": _count([p["verdict"] for p in ps]), "baseline": _count([p["baseline"] for p in ps])}
    return {"prompts": prompts, "now": now, "baselineSame": before, "baseline": d["baseline"], "groups": groups,
            "asked": len(prompts), "inFile": len(d["prompts"]), "bank": {"n": len(bank), "now": bank_now, **({"baseline": _count([p["baseline"] for p in bank])} if own else {})},
            "gaps": {"now": gaps(iris), "bank": gaps(bank), "m6": gaps(m6), "groups": {g: gaps([p for p in prompts if (p["group"] or "other") == g])
                                                                                    for g in groups}},
            "m6": {"n": len(m6), "now": _count([p["verdict"] for p in m6]), "baseline": _count([p["baseline"] for p in m6])}, "runs": d.get("runs") or [],
            # 22 Dec 2026 (for #899): not measured (the call timed out or the server was busy), counted apart: never in pass / partial / fail
            "unmeasured": {"now": unm(iris), "bank": unm(bank), "m6": unm(m6), "qids": [p["qid"] for p in prompts if p["verdict"] == UNMEASURED]},
            "inHeadToHead": d["baseline"]["prompts"], "target": d["target"],
            "cards": {"now": sum(1 for p in iris if p["card"]), "bank": sum(1 for p in bank if p["card"]), "m6": sum(1 for p in m6 if p["card"])},
            "handRead": handread(answers), "rule": d["rule"], "better": sum(1 for p in prompts if p["change"] == "better"), "worse": sum(1 for p in prompts if p["change"] == "worse"),
            "comparison": comparison(engine, prior_run if own else None)}


_RANK = {"fail": 0, GAP: 0, "partial": 1, "pass": 2}


def _change(before: Optional[str], now: str) -> Optional[str]:
    if before not in _RANK or now not in _RANK:      # not measured now: no change either way
        return None
    return "better" if _RANK[now] > _RANK[before] else "worse" if _RANK[now] < _RANK[before] else "same"
