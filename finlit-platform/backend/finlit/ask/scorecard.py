"""Task #761 (FinLit AI plan, docs/finlit-ai/PLAN.md "The scorecard"): the eight measures of FinLit AI on one page, Console > FinLit AI.

Every claim that FinLit AI is better is one of these numbers. Each is read from what FinLit already records, with its date and where it comes from;
a measure FinLit does not record yet says so and why, never a guess:

  1. untraced   figures without a source: the share of answer lines with a figure but no source mark (ask/shape.py measure()), counted on every fresh
                answer since this task (Redis ask:served:<day>) and in the newest answer check run; a proxy until step B4 traces each figure to its tool
  2. correct    correct figures: the newest correctness runs (task #617, ask_check_runs qset facts and indfin), the share judged correct
  3. pagehit    page hit at 6: the weekly retrieval test (task #623, mf_meta run:eval-doc-search), the best way and each way's share
  4. h2h        head-to-head: the newest Iris set run (task #566, ask/irisjob.py public()), FinLit's passes against the other AI's on 6 Dec
  5. fresh      freshness: minutes from a filing reaching FinLit (feed_items.created_at) to its pages being searchable (document_pages.passages_at)
  6. coverage   coverage: deep documents (Learn deep reports today; company documents are step A4) and the Learn pieces' companies; first
                line: documents live and fresh by kind, each within its own refresh rule (UPGRADE-PLAN 5c, target 600 by 31 Jan 2027)
  7. cost       cost: rupees per fresh answer (ask_cost_log, at the FBIL reference rate) and the share of answers served without a model
  8. speed      speed: seconds to the first words of a fresh answer (ask_cost_log.first_seconds, since this task) and to the whole answer
  9. unanswered task #771 (plan B7, never a dead end): questions that ended with no answer (target 0), and every failure and fallback by reason
                and by the rung that answered instead (Redis ask:failed:<day>, ask/ladder.py), with the newest daily drill (ask:drill:last,
                ask/drill.py: the question bank with every outside engine off)
  10. actions   task #775 (plan D16): requests read as an action and questions asked back (ask:served), and every proposal's outcome by kind
                (ask_actions: done, undone, cancelled, failed, waiting); met when no confirmed action failed
  11. recheck   task #867: the newest run of the Answer check's set "recheck" (ask/recheck867.py): the owner's recheck checks that need no member's
                own data, each graded by code; met when a whole run passes every check, with the checks left to the owner named on the row

One measure that cannot be read never hides the others: each is worked out on its own and a fault is said plainly on its row.
"""
from __future__ import annotations

import json
import logging
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Sequence, Tuple

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from .. import finedge_end
from ..auth.routes import NO_STORE, Ctx, admin_ctx

log = logging.getLogger("finlit.ask.scorecard")
admin = APIRouter(prefix="/api/admin/ai-scorecard", tags=["admin"])

WINDOW_DAYS = 7                  # cost, speed, figures and served counts: the last 7 days (India time)
FRESH_DAYS = 30                  # freshness: filings that reached FinLit in the last 30 days
SERVED_KEY = "ask:served:{day}"  # ask/api.py served(): how each answer was served, and the figure lines of fresh answers
SERVED_PATHS = ("fresh", "cached", "computed", "guard", "refusal", "fallback")
NO_MODEL = ("cached", "computed", "guard", "refusal", "fallback")   # served without asking a model: no model cost (task #771: the ladder's no-model rungs)
TARGETS = {
    "untraced": "0 figures without a source",
    "correct": "above 95% correct (FinLit set)",
    "pagehit": "above 56% of questions with the right page in the first 6",
    "h2h": "more passes than the other AI on all 26 prompts",
    "fresh": "under 1 hour from filing to answer",
    "coverage": "every listed company with data has a deep document",
    "cost": "most answers at no model cost",
    "speed": "first words under 2 s for answer cards",
    "feed": f"every announcement of every listed company, counted daily, after FinEdge ends ({finedge_end.LAST_DAY_TEXT})",
    "unanswered": "0 questions without an answer",
    "families": "every data family FinLit holds: FinLit AI reads it, a document carries it, it is fresh",
    "actions": "every action a member confirms is carried out (0 failed); asking back only when a question reads two ways",
    "recheck": "every check of the owner's recheck that needs no member data passes after each deploy (Answer check, set \"recheck\")",
}
NAMES = {"untraced": "Figures without a source", "correct": "Correct figures", "pagehit": "Right page in the first 6", "h2h": "Head-to-head",
         "fresh": "Freshness", "coverage": "Coverage", "cost": "Cost", "speed": "Speed",
         "feed": "Filing feed", "unanswered": "Unanswered", "families": "Everything covered",
         "actions": "Actions and asking back", "recheck": "Owner recheck"}
STATUS = ("met", "short", "partial", "not_measured", "error")   # met the target / measured, below it / part measured / not recorded yet / not read


def row(key: str, status: str, value: str, lines: Sequence[str] = (), as_of: Optional[str] = None, source: str = "",
        numbers: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    assert status in STATUS, status
    return {"key": key, "name": NAMES[key], "target": TARGETS[key], "status": status, "value": value, "lines": [l for l in lines if l],
            "asOf": as_of, "source": source, "numbers": numbers or {}}


def pct(a: float, b: float) -> Optional[float]:
    return round(100.0 * a / b, 1) if b else None


def quantile(xs: Sequence[float], q: float) -> Optional[float]:
    """The q-th quantile (0..1) by the nearest rank; None for no values. Pure: tested."""
    v = sorted(x for x in xs if x is not None)
    if not v:
        return None
    i = max(0, min(len(v) - 1, math.ceil(q * len(v)) - 1))
    return v[i]


def days_back(today: date, n: int) -> List[str]:
    return [(today - timedelta(days=i)).isoformat() for i in range(n)]


def ist_today() -> date:
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


async def served_totals(redis: Any, today: date, n: int = WINDOW_DAYS) -> Tuple[Dict[str, int], int]:
    """The served counters of the last n days added up, and on how many of those days anything was counted."""
    total: Dict[str, int] = {}
    days = 0
    for d in days_back(today, n):
        raw = await redis.hgetall(SERVED_KEY.format(day=d))
        if not raw:
            continue
        days += 1
        for k, v in raw.items():
            k = k.decode() if isinstance(k, bytes) else str(k)
            total[k] = total.get(k, 0) + int(v)
    return total, days


# ------------------------------------------------------------------------------------------------------------------ the measures, one by one
def untraced_row(served: Dict[str, int], served_days: int, check: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Measure 1. Pure: tested."""
    lines: List[str] = []
    live_fig, live_cited = served.get("figures", 0), served.get("cited", 0)
    status, value = "not_measured", "Not counted yet"
    nums: Dict[str, Any] = {}
    if served.get("fresh"):
        miss = max(0, live_fig - live_cited)
        nums.update(liveFigures=live_fig, liveUncited=miss, liveAnswers=served["fresh"])
        value = (f"{miss} of {live_fig} lines with a figure had no source mark" if live_fig else "No answer line carried a figure")
        lines.append(f"Fresh answers, last {served_days} day{'s' if served_days != 1 else ''} counted: {served['fresh']}.")
        status = "met" if miss == 0 else "short"
    else:
        lines.append("Fresh answers are counted from this release on (none counted yet).")
    if check:
        miss = max(0, check["figures"] - check["cited"])
        nums.update(checkRun=check["id"], checkFigures=check["figures"], checkUncited=miss)
        lines.append(f"Newest answer check (run {check['id']}, {check['qset']}, {check['day']}): {miss} of {check['figures']} lines with a figure had no source mark.")
        if status == "not_measured":
            status, value = ("met" if miss == 0 else "short"), f"{miss} of {check['figures']} lines with a figure had no source mark (answer check)"
    lines.append("A source mark is counted, not yet traced to the figure it backs: step B4 traces each figure to the data the answer read.")
    if status == "met":
        status = "partial"           # the target is about traced figures; a mark is only the first half until B4
    return row("untraced", status, value, lines, (check or {}).get("day"), "Each fresh answer's figure lines (ask/shape.py) and the Console's answer check", nums)


def correct_row(runs: Dict[str, Optional[Dict[str, Any]]]) -> Dict[str, Any]:
    """Measure 2: runs = {"facts": {...}, "indfin": {...}} the newest finished run of each with its summary. Pure: tested."""
    lines: List[str] = []
    nums: Dict[str, Any] = {}
    facts, indfin = runs.get("facts"), runs.get("indfin")
    for name, r in (("FinLit's own figures", facts), ("IndFin-Bench", indfin)):
        if not r:
            lines.append(f"{name}: no finished run yet (Console > FinLit AI > Answer check starts one).")
            continue
        o = r["summary"]["overall"]
        nums[r["qset"]] = {"run": r["id"], "n": o["n"], "correctPct": o["correctPct"], "partialPct": o.get("partialPct"), "day": r["day"]}
        lines.append(f"{name}: {o['correctPct']}% correct of {o['n']} ({r['day']}, run {r['id']}, {r['model'] or r['engine']}).")
    lines.append("The test runs when it is started in the Console; it has no schedule yet.")
    if not facts:
        return row("correct", "not_measured", "No correctness run yet" if not indfin else f"IndFin-Bench {nums['indfin']['correctPct']}% (no FinLit run)",
                   lines, (indfin or {}).get("day"), "The correctness test (task #617)", nums)
    c = nums["facts"]["correctPct"]
    return row("correct", "met" if c is not None and c > 95 else "short", f"{c}% correct (FinLit set, {nums['facts']['n']} questions)", lines, facts["day"],
               "The correctness test (task #617)", nums)


MODE_NAMES = {"keywords": "keywords", "both": "keywords + meaning", "funnel": "funnel", "reranked": "funnel + re-ranked", "own": "our vectors",
              "own-funnel": "our vectors + funnel", "own-reranked": "our vectors + funnel + re-ranked"}


def pagehit_row(run: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Measure 3, from the weekly retrieval test's last result. Pure: tested."""
    src = "The weekly retrieval test on a frozen question set (task #623; our vectors since task #759)"
    if not run or not run.get("summary"):
        why = (run or {}).get("reason") or "the weekly retrieval test has not run yet"
        return row("pagehit", "not_measured", "Not measured yet", [why[:1].upper() + why[1:] + "."], (run or {}).get("at"), src)
    modes = {m: s for m, s in run["summary"].items() if isinstance(s, dict) and s.get("asked")}
    if not modes:
        return row("pagehit", "not_measured", "No question was asked in the last run", [], run.get("at"), src)
    best = max(modes, key=lambda m: (modes[m].get("within6Pct") or 0))
    b = modes[best]
    lines = [f"{MODE_NAMES.get(m, m)}: {s.get('within6Pct')}% in the first 6, {s.get('firstPct')}% first ({s['asked']} questions)." for m, s in modes.items()]
    prev = run.get("previous") or {}
    pb = ((prev.get("summary") or {}).get(best) or {}).get("within6Pct") if isinstance(prev, dict) else None
    if pb is not None:
        lines.append(f"The run before: {pb}% for {MODE_NAMES.get(best, best)}.")
    w = b.get("within6Pct")
    return row("pagehit", "met" if w is not None and w > 56 else "short", f"{w}% ({MODE_NAMES.get(best, best)}, {b['asked']} questions)", lines,
               str(run.get("at") or "")[:10] or None, src, {"best": best, "within6Pct": w, "modes": modes})


def member_run_lines(runs: Sequence[Dict[str, Any]]) -> List[str]:
    """Task #873: the owner's member runs after 6 Dec (iris_h2h.json 'runs'), one line each, as graded on the day. Pure: tested."""
    out = []
    for r in runs or []:
        if r.get("date") == "2026-12-06":
            continue                                          # the 6 Dec run is the baseline's own lines
        fin, oth = r.get("finlit") or {}, r.get("iris") or {}
        if "pass" in fin:
            out.append(f"Member run {r['date']} ({r.get('set')}): FinLit {fin.get('pass')} pass, {fin.get('partial')} partial, {fin.get('fail')} fail; "
                       f"the other AI {oth.get('pass')}, {oth.get('partial')}, {oth.get('fail')}.")
        else:
            keys = [k for k in ("answered", "figures", "sourced", "current") if k in fin]
            out.append(f"Member run {r['date']} ({r.get('set')}), YES of {r.get('prompts')} on " + ", ".join(keys) + ": FinLit "
                       + " / ".join(str(fin[k]) for k in keys) + "; the other AI " + " / ".join(str(oth.get(k)) for k in keys) + ".")
    return out


def h2h_row(pub: Optional[Dict[str, Any]], baseline: Dict[str, Any], runs: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """Measure 4: pub is ask/irisjob.py public(); baseline the 6 Dec counts of iris_h2h.json; runs its member runs since (task #873). Pure: tested."""
    src = "The head-to-head set (task #566), FinLit's answers judged against each prompt's pass rule"
    other = baseline.get("iris") or {}
    total = int(baseline.get("prompts") or 26)
    if not pub or not pub.get("run"):
        return row("h2h", "not_measured", "No head-to-head run yet",
                   [f"The other AI on {baseline.get('date')}: {other.get('pass')} passes of {total}."] + member_run_lines(runs), None, src)
    now = (pub.get("totals") or {}).get("now") or {}
    bank = (pub.get("totals") or {}).get("bank") or {}
    m6 = (pub.get("totals") or {}).get("m6") or {}
    m9 = (pub.get("totals") or {}).get("m9") or {}            # task #796: the 25 Dec member-run questions, on their own line
    gaps = (pub.get("totals") or {}).get("gaps") or {}       # honest "FinLit does not hold..." replies (22 Dec 2026): counted apart, never a pass
    # B8 (task #799): the run also asks the question bank's prompts; the head-to-head counts only the 6 Dec Iris prompts (task #873: and not the
    # 20 Dec industry prompts, counted on their own line)
    asked = max(0, int(pub["run"].get("asked") or 0) - int(bank.get("n") or 0) - int(m6.get("n") or 0) - int(m9.get("n") or 0))
    in_set = int((pub.get("set") or {}).get("prompts") or 0)
    lines = [f"FinLit now: {now.get('pass', 0)} pass, {now.get('partial', 0)} partial, {now.get('fail', 0)} fail of the {asked} prompts asked "
             f"(run {pub['run']['id']}, {str(pub['run'].get('finishedAt') or '')[:10]}).",
             f"The other AI on {baseline.get('date')}: {other.get('pass')} pass, {other.get('partial')} partial, {other.get('fail')} fail of {total}.",
             f"FinLit on {baseline.get('date')}: {(baseline.get('finlit') or {}).get('pass')} pass of {total}."]
    if gaps.get("now"):
        lines.insert(1, f"{gaps['now']} more said FinLit does not hold the figure: an honest gap, counted apart and never a pass.")
    if in_set < total:
        lines.append(f"{total - in_set} of the {total} prompts are not in FinLit's set yet (the team's file is not in the repository), so the whole "
                     "comparison is not measured.")
    if bank.get("n"):
        bn = bank.get("now") or {}
        lines.append(f"With them, {bank['n']} question-bank prompts (no Iris answer; same pass rule): {bn.get('pass', 0)} pass, "
                     f"{bn.get('partial', 0)} partial, {bn.get('fail', 0)} fail"
                     + (f" and {gaps['bank']} honest gap{'' if gaps['bank'] == 1 else 's'}." if gaps.get("bank") else "."))
    if m6.get("n"):
        mn, mb = m6.get("now") or {}, m6.get("baseline") or {}
        m6_gaps = f", {gaps['m6']} honest gap{'' if gaps['m6'] == 1 else 's'}" if gaps.get("m6") else ""
        lines.append(f"The 20 Dec industry prompts (task #873), {m6['n']} asked: {mn.get('pass', 0)} pass, {mn.get('partial', 0)} partial, "
                     f"{mn.get('fail', 0)} fail{m6_gaps} (FinLit on 20 Dec: {mb.get('pass', 0)}, "
                     f"{mb.get('partial', 0)}, {mb.get('fail', 0)}).")
    if m9.get("n"):
        ex, base = m9.get("explains") or {}, m9.get("baseline") or {}
        graded = (f"{ex['total']} of 50 on the ten points over {ex['answers']} answers" if ex.get("answers") else "none graded yet")
        moved = m9.get("change")
        since = (f", {abs(moved)} {'up' if moved > 0 else 'down'} on the run before" if moved else ", the same as the run before" if moved == 0 else "")
        lines.append(f"The 25 Dec member-run questions (task #796), {m9['n']} asked: {graded}{since if ex.get('answers') else ''} "
                     f"(on 25 Dec: FinLit {base.get('finlit')}, the other AI {base.get('iris')}).")
    cardn = (pub.get("totals") or {}).get("cards") or {}         # the own path tries the card first, as a member's question does (22 Dec 2026)
    if sum(int(cardn.get(k) or 0) for k in ("now", "bank", "m6")):
        lines.append(f"{sum(int(cardn.get(k) or 0) for k in ('now', 'bank', 'm6'))} of the answers were given by an answer card (FinLit's documents "
                     "and data, no model), as a member gets them.")
    hand = (pub.get("totals") or {}).get("handRead") or {}       # the hand-read check (22 Dec 2026): how far a person agrees with the grader
    if hand.get("sample"):
        if not hand.get("read"):
            lines.append(f"Hand-read check: none of the {len(hand['sample'])} sampled answers read yet, so the grader's agreement is not measured "
                         "for this run.")
        else:
            lines.append(f"Hand-read check: the grader agrees with a person on {hand.get('agree', 0)} of {hand['read']} sampled answers "
                         f"({hand.get('rate')}%)" + (f"; {hand['local']} of the reads are local (a test database before the live run)." if hand.get("local")
                                                     else "."))
    lines += member_run_lines(runs)
    passes = int(now.get("pass") or 0)
    if in_set >= total and asked >= total:
        status = "met" if passes > int(other.get("pass") or 0) else "short"
    else:
        status = "partial"
    return row("h2h", status, f"{passes} passes of {asked} asked (the other AI: {other.get('pass')} of {total})", lines,
               str(pub["run"].get("finishedAt") or "")[:10] or None, src, {"pass": passes, "asked": asked, "inSet": in_set, "otherPass": other.get("pass")})


def fresh_row(minutes: Sequence[float], waiting: int, days: int = FRESH_DAYS) -> Dict[str, Any]:
    """Measure 5: minutes from a filing reaching FinLit to its pages being searchable, for the filings read in the window; waiting = filings read
    whose pages are not searchable yet. Pure: tested."""
    src = "Filings reaching FinLit (feed) and their pages made searchable (document pages)"
    if not minutes:
        return row("fresh", "not_measured", "No filing read in the window", [f"Filings read in the last {days} days: none with both times kept."], None, src,
                   {"waiting": waiting})
    med, p90 = quantile(minutes, 0.5), quantile(minutes, 0.9)
    under = sum(1 for m in minutes if m <= 60)
    share = pct(under, len(minutes))
    lines = [f"{len(minutes)} filings read in the last {days} days: half searchable within {fmt_minutes(med)}, 9 in 10 within {fmt_minutes(p90)}.",
             f"{under} of {len(minutes)} ({share}%) within an hour.",
             f"{waiting} filing{'s' if waiting != 1 else ''} read but not searchable yet." if waiting else "",
             "Only the filings FinLit reads are counted (presentations, transcripts, annual reports, results); a filing never read is not in this number."]
    return row("fresh", "met" if med is not None and med <= 60 else "short", f"Half within {fmt_minutes(med)}; {share}% within an hour", lines, None, src,
               {"n": len(minutes), "medianMin": med, "p90Min": p90, "withinHourPct": share, "waiting": waiting})


def feed_row(summary: Dict[str, Any]) -> Dict[str, Any]:
    """Task #773 (plan C0): the announcements counted each day from FinEdge, the FinLit Data platform and FinLit's own store, and the verdict
    on the switch (finlit/filingfeed.py). Pure: tested."""
    src = "The filing-feed check: FinEdge and the platform asked for the day's announcements every evening hour; FinLit's stored filings"
    days = summary.get("days") or []
    if not days:
        return row("feed", "not_measured", "Not counted yet", ["The filing-feed check has not run yet (it runs every hour from 16:00 IST)."], None, src)
    lines = []
    for d in days[:3]:
        part = []
        for key, name in (("finedge", "FinEdge"), ("platform", "the platform"), ("exchange", "NSE's own list"), ("stored", "FinLit stored")):
            x = d.get(key) or {}
            if x.get("status") == "ok":
                delay = f", half within {fmt_minutes(x['delayMedianMin'])}" if x.get("delayMedianMin") is not None else ""
                part.append(f"{name} {x.get('announcements', 0):,} ({x.get('companies', 0):,} companies{delay})")
            elif x.get("status"):
                part.append(f"{name}: {x['status']}")
        lines.append(f"{d['day']}: " + "; ".join(part) + (f"; FinEdge only: {d['finedgeOnly']:,}" if d.get("finedgeOnly") else "") + ".")
    v = summary.get("verdict") or {}
    lines.append(v.get("text") or "")
    status = {"complete": "met", "short": "short"}.get(v.get("state"), "partial")
    top = days[0]
    best = max((top.get(k) or {}).get("announcements", 0) for k in ("finedge", "platform", "stored"))
    return row("feed", status, f"{best:,} announcements on {top['day']}", lines, top["day"], src, {"verdict": v.get("state"), "sharePct": v.get("sharePct")})


def fmt_minutes(m: Optional[float]) -> str:
    if m is None:
        return "—"
    if m < 90:
        return f"{round(m)} min"
    if m < 48 * 60:
        return f"{round(m / 60, 1)} h"
    return f"{round(m / 1440, 1)} days"


# UPGRADE-PLAN section 4 / 5c (the owner, 20 Dec 2026): documents live AND fresh, each kind within its own refresh rule, counted here and not
# claimed. 600 by 31 Jan 2027 (the 227 industry reports and the top 500 company documents would pass it); about 2,500 once A4 covers every
# listed company with data.
DOCS_TARGET = 600
DOCS_TARGET_BY = "31 Jan 2027"
LEARN_SYNC_H = 30          # learn-docs re-syncs every Learn document nightly (its SLA, jobs/registry.py)
COMPANY_DOC_H = 30         # company-docs rebuilds each company's document nightly (its SLA; STALE_HOURS 20 only makes it due again)
DOC_KINDS: Tuple[Tuple[str, str, str], ...] = (
    ("industry", "Industry deep reports", f"live with a current Full report, re-synced within {LEARN_SYNC_H} h, and no written figure moved "
                                          "without a published rewrite"),
    ("company", "Company documents (A4)", f"built within {COMPANY_DOC_H} h"),
    ("economy", "Economy documents", f"live, re-synced within {LEARN_SYNC_H} h, and the macro job within its data window"),
    ("index", "Index documents", f"live, re-synced within {LEARN_SYNC_H} h, and the indices job within its data window"),
    ("tool", "Tool documents", f"live and re-synced within {LEARN_SYNC_H} h (their text changes with the tool)"),
    ("scheme", "Scheme documents (A6)", "not built yet: the schemes table and tool exist, no document family"),
    ("world", "World documents (A7)", "not built yet"),
)


def docs_live(counts: Dict[str, Optional[Dict[str, int]]]) -> Tuple[str, Dict[str, Any]]:
    """The 5c measure: documents live and fresh, by kind. `counts[kind]` is {"live": n, "fresh": m}, or None for a kind not built (or a table not
    there yet). Returns the coverage row's line and its numbers. Pure: tested."""
    by_kind: Dict[str, Any] = {}
    parts = []
    for key, name, rule in DOC_KINDS:
        c = counts.get(key)
        if c is None:
            by_kind[key] = {"live": None, "fresh": None, "rule": rule}
            parts.append(f"{name}: not built yet")
            continue
        by_kind[key] = {"live": int(c.get("live") or 0), "fresh": int(c.get("fresh") or 0), "rule": rule}
        parts.append(f"{name}: {by_kind[key]['fresh']} fresh of {by_kind[key]['live']} live")
    fresh = sum(v["fresh"] or 0 for v in by_kind.values())
    live = sum(v["live"] or 0 for v in by_kind.values())
    line = (f"Documents live and fresh, each within its own refresh rule (UPGRADE-PLAN 5c): {fresh} of the target {DOCS_TARGET} by "
            f"{DOCS_TARGET_BY}" + (" (met)" if fresh >= DOCS_TARGET else f" ({DOCS_TARGET - fresh} short)") + ". " + "; ".join(parts) + ".")
    return line, {"fresh": fresh, "live": live, "target": DOCS_TARGET, "targetBy": DOCS_TARGET_BY, "met": fresh >= DOCS_TARGET, "byKind": by_kind}


def coverage_row(deep_industries: int, full_industries: int, deep_companies: int, companies: Optional[int], piece_companies: Optional[int],
                 aspects: Optional[List[Dict[str, Any]]] = None, docs: Optional[Dict[str, Optional[Dict[str, int]]]] = None) -> Dict[str, Any]:
    """Measure 6. Pure: tested. `aspects` (task #777, plan A11): each deep document's aspect coverage (learn/aspects.py). `docs`: the 5c count of
    documents live and fresh by kind (docs_live), when it could be read."""
    asp = aspects or []
    full_cov = sum(1 for a in asp if a.get("coverage_pct") == 100.0)
    gaps = sorted(asp, key=lambda a: a.get("coverage_pct") or 0)[:3]
    lines = [f"Industry Full reports written to the deep standard: {deep_industries} of {full_industries}.",
             (f"Aspect coverage (every aspect at every level, plan A11): {full_cov} of {len(asp)} deep documents at 100%; the lowest: " +
              "; ".join(f"{a['doc_id']} {a.get('coverage_pct')}% (no data yet: {', '.join(a.get('no_data') or []) or 'none'})" for a in gaps) + ".")
             if asp else "",
             f"Companies with a deep document: {deep_companies}" + (f" of {companies} listed companies with data." if companies else ".") +
             " Company documents are step A4 of the plan.",
             f"Companies named in the Learn pieces FinLit AI searches: {piece_companies}." if piece_companies is not None else ""]
    docs_line, docs_nums = docs_live(docs) if docs is not None else ("", None)
    if docs_line:
        lines.insert(0, docs_line)
    status = "met" if companies and deep_companies >= companies else "short"
    return row("coverage", status, f"{deep_companies} companies, {deep_industries} industries with a deep document", lines, None,
               "The Learn library (deep reports, docs/learn-deep) and its AI pieces",
               {"deepIndustries": deep_industries, "fullIndustries": full_industries, "deepCompanies": deep_companies, "companies": companies,
                "pieceCompanies": piece_companies, "aspects": asp, **({"docsLiveFresh": docs_nums} if docs_nums else {})})


def cost_row(answers: int, cost_usd: float, inr_per_usd: Optional[float], rate_day: Optional[str], served: Dict[str, int], served_days: int) -> Dict[str, Any]:
    """Measure 7. Pure: tested."""
    src = "One row per fresh answer (the cost table) and the served counters; rupees at FBIL's reference rate"
    lines: List[str] = []
    nums: Dict[str, Any] = {"answers": answers, "costUsd": round(cost_usd, 6), "inrPerUsd": inr_per_usd}
    per = cost_usd / answers if answers else None
    if per is not None:
        nums["perAnswerUsd"] = round(per, 6)
        rupees = f"₹{per * inr_per_usd:.2f}" if inr_per_usd else None
        lines.append(f"{answers} fresh answers in the last {WINDOW_DAYS} days cost ${cost_usd:.2f}" + (f" (₹{cost_usd * inr_per_usd:,.0f})" if inr_per_usd else "") +
                     f": {rupees or f'${per:.4f}'} an answer.")
        if inr_per_usd:
            nums["perAnswerInr"] = round(per * inr_per_usd, 2)
            lines.append(f"₹{inr_per_usd:.2f} a dollar (FBIL reference rate of {rate_day}).")
        else:
            lines.append("The rupee rate could not be read, so the cost is in dollars.")
    else:
        lines.append(f"No fresh answer in the last {WINDOW_DAYS} days.")
    total = sum(served.get(p, 0) for p in SERVED_PATHS)
    free = sum(served.get(p, 0) for p in NO_MODEL)
    if total:
        share = pct(free, total)
        nums.update(served=total, noModel=free, noModelPct=share)
        lines.append(f"Served without a model: {free} of {total} ({share}%): " +
                     ", ".join(f"{served.get(p, 0)} {w}" for p, w in (("cached", "repeats"), ("computed", "worked out from FinLit's data"),
                                                                     ("guard", "guard replies"), ("refusal", "advice declined"),
                                                                     ("fallback", "from FinLit's data when no model could answer"))) + ".")
        if served.get("card"):       # task #767 (plan B3): answer cards, counted inside "computed"
            nums.update(cards=served["card"], cardPct=pct(served["card"], total))
            lines.append(f"Answer cards (step B3): {served['card']} of the {served.get('computed', 0)} worked out from FinLit's data, "
                         f"{nums['cardPct']}% of all answers served.")
        lines.append("The listed questions answer in the browser and are not counted here.")
        status = "met" if free * 2 > total else "short"
    else:
        lines.append("How answers are served is counted from this release on (none counted yet).")
        status = "partial" if per is not None else "not_measured"
    value = (f"{'₹%.2f' % nums['perAnswerInr'] if 'perAnswerInr' in nums else '$%.4f' % per} an answer" if per is not None else "No fresh answer") + \
            (f"; {nums['noModelPct']}% without a model" if total else "")
    return row("cost", status, value, lines, None, src, nums)


def card_line(cards: int, card_ms: int) -> Tuple[str, Dict[str, Any]]:
    """Task #767: the answer cards of the window and their average seconds from the question to the card (the whole card is sent at once)."""
    if not cards:
        return "Answer cards (step B3) are timed from their release on (none yet); their target is first words under 2 s.", {}
    avg = round(card_ms / cards / 1000.0, 2)
    return (f"Answer cards (step B3): {cards} in the last {WINDOW_DAYS} days, {avg} s on average from the question to the whole card "
            f"(target: under 2 s)."), {"cards": cards, "cardSeconds": avg}


def speed_row(first: Sequence[float], whole: Sequence[float], cards: int = 0, card_ms: int = 0) -> Dict[str, Any]:
    """Measure 8: seconds to the first words and to the whole answer, fresh answers of the window; and the answer cards' time. Pure: tested."""
    src = "One row per fresh answer (the cost table): seconds to the first words (since this task) and to the end"
    lines: List[str] = []
    nums: Dict[str, Any] = {}
    if whole:
        nums.update(wholeMedian=quantile(whole, 0.5), wholeP90=quantile(whole, 0.9), n=len(whole))
        lines.append(f"Whole answer: half within {nums['wholeMedian']} s, 9 in 10 within {nums['wholeP90']} s ({len(whole)} answers, last {WINDOW_DAYS} days).")
    if not first:
        lines.append("The first words are timed from this release on (none timed yet).")
        cl, cn = card_line(cards, card_ms)
        lines.append(cl)
        nums.update(cn)
        return row("speed", "not_measured" if not whole else "partial", f"Whole answer: half within {nums['wholeMedian']} s" if whole else "Not timed yet",
                   lines, None, src, nums)
    med, p90 = quantile(first, 0.5), quantile(first, 0.9)
    under = sum(1 for s in first if s <= 2)
    nums.update(firstMedian=med, firstP90=p90, firstN=len(first), firstUnder2Pct=pct(under, len(first)))
    lines.insert(0, f"First words: half within {med} s, 9 in 10 within {p90} s; {nums['firstUnder2Pct']}% under 2 s ({len(first)} answers).")
    cl, cn = card_line(cards, card_ms)
    lines.append(cl)
    nums.update(cn)
    lines.append("The 2 s target is set for answer cards (step B3); here it is read on every fresh answer too.")
    return row("speed", "met" if med is not None and med <= 2 else "short", f"First words: half within {med} s", lines, None, src, nums)


RUNG_WORDS = {"standin": "the stand-in engine", "retry": "the same engine asked again", "engine": "the engine (allowance settled later)",
              "data": "FinLit's own data, no model", "have": "what FinLit has on this", "none": "no answer"}


# Task #775 (plan D16, "Open: a scorecard row for actions and clarifications"): what FinLit AI did from the chat in the last 7 days. The requests read
# as an action and the questions asked back are counted per day (ask:served "action" and "clarify"); each proposal and its outcome is a row of
# ask_actions (proposed, done, cancelled, failed, undone). Met when no action a member confirmed failed.
ACTION_KINDS = {"watch_add": "add to a watchlist", "watch_remove": "remove from a watchlist", "alert_set": "set an alert", "screen_save": "save a screen"}


def actions_row(served: Dict[str, int], served_days: int, outcomes: Dict[str, Dict[str, int]], days: int = WINDOW_DAYS) -> Dict[str, Any]:
    """`outcomes`: {kind: {status: n}} from ask_actions in the window. Pure: tested."""
    src = "ask_actions (each proposal and its outcome) and the daily served counts (ask:served action, clarify)"
    by_status: Dict[str, int] = {}
    for st in outcomes.values():
        for k, n in st.items():
            by_status[k] = by_status.get(k, 0) + int(n)
    proposals = sum(by_status.values())
    asked, back = served.get("action", 0), served.get("clarify", 0)
    if not proposals and not asked and not back:
        return row("actions", "not_measured", f"No action or asking back in the last {days} days",
                   ["Nothing was asked of FinLit AI as an action (add to a watchlist, set an alert, save a screen) and no question was asked back."],
                   None, src, {"proposals": 0, "asked": 0, "clarify": 0})
    done, failed = by_status.get("done", 0), by_status.get("failed", 0)
    confirmed = done + failed + by_status.get("undone", 0)
    lines = [f"Requests read as an action: {asked}; questions asked back (a business group or a period that reads two ways): {back}"
             + (f" ({served_days} day{'s' if served_days != 1 else ''} counted)." if served_days else ".")]
    for kind in ACTION_KINDS:
        st = outcomes.get(kind) or {}
        if sum(st.values()):
            parts = [f"{st[k]} {k}" for k in ("done", "undone", "cancelled", "failed", "proposed") if st.get(k)]
            lines.append(f"{ACTION_KINDS[kind].capitalize()}: {', '.join(parts)}.")
    if by_status.get("proposed"):
        lines.append(f"Still waiting for the member's press: {by_status['proposed']}.")
    value = f"{done} of {confirmed} confirmed actions carried out" if confirmed else f"{proposals} proposed, none confirmed yet"
    value += f"; {back} question{'s' if back != 1 else ''} asked back"
    return row("actions", "short" if failed else "met" if confirmed else "partial", value, lines, None, src,
               {"proposals": proposals, "confirmed": confirmed, "done": done, "failed": failed, "undone": by_status.get("undone", 0),
                "cancelled": by_status.get("cancelled", 0), "waiting": by_status.get("proposed", 0), "asked": asked, "clarify": back})


def recheck_row(run: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """`run`: the newest "recheck" run's breakdown (ask/recheck867.breakdown) with its id and day, or None. Pure: tested."""
    from . import recheck867
    src = "ask_check_runs and ask_check_answers, set \"recheck\" (ask/recheck867.py: each answer graded by code against the recheck prompt's rule)"
    owner = f"Left to the owner's signed-in check: {', '.join(recheck867.MEMBER_ONLY)} (their own watchlists, portfolio, pages and past chats)."
    if not run:
        return row("recheck", "not_measured", "No owner recheck run yet",
                   ["Start one in Console > FinLit AI > Answer check: questions \"Owner recheck (#867)\"; it asks "
                    f"{len(recheck867.SET_ROWS)} questions as the administrator and uses no member's allowance.", owner], None, src, {"run": None})
    by = run.get("byCheck") or {}
    failed = [c for c in recheck867.LABELS if by.get(c) == "FAIL"]
    n, met = len(by), sum(1 for v in by.values() if v == "PASS")
    asked, total = int(run.get("asked") or 0), len(recheck867.SET_ROWS)
    lines = []
    if failed:
        first = {}
        for f in run.get("fails") or []:
            first.setdefault(f.get("check"), f.get("why") or "")
        lines.append("Fails: " + "; ".join(f"{c} ({recheck867.LABELS[c]}): {first.get(c, '')}" for c in failed) + ".")
    if run.get("unmeasured"):
        lines.append(f"{run['unmeasured']} answer{'s' if run['unmeasured'] != 1 else ''} not measured (the call did not complete); re-run to measure.")
    if asked < total:
        lines.append(f"{asked} of the set's {total} questions asked in this run.")
    lines.append(owner)
    status = "short" if failed else "partial" if (asked < total or run.get("unmeasured")) else "met"
    return row("recheck", status, f"{met} of {n} checks pass (run {run.get('id')}, {asked} questions)", lines, run.get("day"), src,
               {"run": run.get("id"), "asked": asked, "checks": n, "passed": met, "failed": failed, "unmeasured": int(run.get("unmeasured") or 0)})


async def _recheck_run(conn: Any) -> Optional[Dict[str, Any]]:
    from . import recheck867
    r = await conn.fetchrow("SELECT id, finished_at FROM ask_check_runs WHERE qset = 'recheck' AND status IN ('done', 'stopped') AND done > 0 "
                            "ORDER BY id DESC LIMIT 1")
    if not r:
        return None
    answers = []
    for a in await conn.fetch("SELECT qid, question, checks FROM ask_check_answers WHERE run_id = $1 ORDER BY at", r["id"]):
        c = a["checks"]
        answers.append({"qid": a["qid"], "question": a["question"], "checks": json.loads(c) if isinstance(c, str) else (c or {})})
    out = recheck867.breakdown(answers)
    out.update(id=r["id"], day=r["finished_at"].date().isoformat() if r["finished_at"] else None)
    return out


async def _action_outcomes(conn: Any, days: int = WINDOW_DAYS) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    for r in await conn.fetch("SELECT kind, status, count(*) AS n FROM ask_actions WHERE created_at >= now() - make_interval(days => $1) "
                              "GROUP BY kind, status", days):
        out.setdefault(r["kind"], {})[r["status"]] = int(r["n"])
    return out


def unanswered_row(failed: Dict[str, int], failed_days: int, drill: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Measure 9 (task #771): questions left without an answer (rung "none", target 0), every failure and fallback by reason and rung over the
    window, and the newest drill (the question bank with every outside engine off). Pure: tested."""
    from .ladder import REASONS
    src = "Every failure and fallback of FinLit AI, counted by reason and rung (Redis ask:failed:<day>), and the daily drill (ask:drill:last)"
    lines: List[str] = []
    total, dead = int(failed.get("total", 0)), int(failed.get("rung:none", 0))
    nums: Dict[str, Any] = {"failures": total, "deadEnds": dead, "days": failed_days,
                            "byRung": {k[5:]: int(v) for k, v in failed.items() if k.startswith("rung:")},
                            "byReason": {k[7:]: int(v) for k, v in failed.items() if k.startswith("reason:")}}
    if total:
        lines.append(f"{total} questions in the last {WINDOW_DAYS} days did not come from the first engine as asked; {dead} ended without an answer.")
        lines.append("Answered instead by: " + ", ".join(f"{RUNG_WORDS.get(k, k)} {v}" for k, v in sorted(nums["byRung"].items(), key=lambda x: -x[1])) + ".")
        lines.append("Why: " + "; ".join(f"{REASONS.get(k, k)} {v}" for k, v in sorted(nums["byReason"].items(), key=lambda x: -x[1])) + ".")
    elif failed_days:
        lines.append(f"No failure in the last {WINDOW_DAYS} days: every question was answered by the first engine.")
    else:
        lines.append("Failures are counted from this release on (none counted yet).")
    as_of = None
    if isinstance(drill, dict) and drill.get("asked"):
        nums["drill"] = {k: drill.get(k) for k in ("day", "asked", "useful", "usefulPct", "byRung", "workingNotes", "seconds", "peakMb")}
        as_of = drill.get("day")
        lines.append(f"Drill of {drill.get('day')} (every outside engine off, no API cost): {drill.get('useful')} of {drill.get('asked')} questions "
                     f"({drill.get('usefulPct')}%) still got an answer from FinLit's data: " +
                     ", ".join(f"{RUNG_WORDS.get(k, k)} {v}" for k, v in (drill.get("byRung") or {}).items()) + ".")
        cor = drill.get("correct") if isinstance(drill.get("correct"), dict) else None
        if cor and cor.get("overlap"):          # task #794 (F2): the no-model answers against outside mode, by the bank's own code checks
            nums["drill"]["correct"] = cor
            lines.append(f"Correctness with outside AI off: {cor['local']} against {cor['outside']} with it on, on the {cor['overlap']} questions both "
                         f"answered (bank code checks, run {cor.get('outsideRun')}); a gap of {cor['gap']} points (a feature switches to local within 5).")
        elif cor and cor.get("localAll") is not None:
            lines.append(f"Correctness with outside AI off: {cor['localAll']} of 100 by the bank's code checks; no outside-mode answer of the same "
                         "questions to compare yet (Console > Answer check, question bank).")
        if drill.get("outsideCallsRefused"):
            lines.append(f"{drill['outsideCallsRefused']} outside AI calls were refused during the drill (target 0: a no-model rung tried an outside host).")
    else:
        lines.append("The daily drill (job ai-never-dead-end) has not run yet.")
    # Task #866: never a working note or planning text as an answer (target 0 shown). A reply that was only a note fell to the next rung
    # (reason working_note above); planning sentences cut from a whole answer are counted apart (not failures).
    notes_fell = int(failed.get("reason:working_note", 0))
    cut_n, cut_answers = int(failed.get("notes_cut", 0)), int(failed.get("notes_cut_answers", 0))
    drill_notes = int(drill.get("workingNotes") or 0) if isinstance(drill, dict) and drill.get("asked") else 0
    nums["workingNotes"] = {"fellToNextRung": notes_fell, "sentencesCut": cut_n, "answersCut": cut_answers, "drillShown": drill_notes}
    if notes_fell or cut_n or drill_notes or failed_days:
        lines.append(f"Working notes (target 0 shown): {notes_fell} replies were only a working note, a plan or a timeout message and fell to the "
                     f"next rung; {cut_n} planning sentences were cut from {cut_answers} answers"
                     + (f"; {drill_notes} drill answers still held one." if isinstance(drill, dict) and drill.get("asked") else "."))
    drill_dead = int((drill or {}).get("byRung", {}).get("none", 0)) if isinstance(drill, dict) else 0
    if dead or drill_dead or drill_notes:
        status = "short"
    elif total or failed_days or nums.get("drill"):
        status = "met" if nums.get("drill") else "partial"
    else:
        status = "not_measured"
    value = f"{dead} without an answer" + (f" of {total} failures" if total else "") + (f"; drill {drill.get('usefulPct')}% answered" if nums.get("drill") else "")
    return row("unanswered", status, value, lines, as_of, src, nums)


# ------------------------------------------------------------------------------------------------------------------ reading the stores
async def _check_figures(conn) -> Optional[Dict[str, Any]]:
    r = await conn.fetchrow("SELECT id, qset, finished_at FROM ask_check_runs WHERE status IN ('done', 'stopped') AND done > 0 "
                            "AND coalesce(qset, 'fixed') IN ('fixed', 'bank', 'iris') ORDER BY id DESC LIMIT 1")
    if not r:
        return None
    rows = await conn.fetch("SELECT answer FROM ask_check_answers WHERE run_id = $1", r["id"])
    fig, cited = check_marks([a["answer"] for a in rows])
    return {"id": r["id"], "qset": r["qset"] or "fixed", "day": r["finished_at"].date().isoformat() if r["finished_at"] else None,
            "figures": fig, "cited": cited}


def check_marks(answers: Sequence[Optional[str]]) -> Tuple[int, int]:
    """(lines with a figure, those with a source mark) over an answer check's answers, counted from the answers' own text by the rule that counts
    the live answers (ask/shape.py measure()). The 21 Dec 2026 fix (task #762, B4): the bank and Iris sets keep the bank checker's measures
    (ask/bankcheck.py measures(): "cited" is one yes or no for the whole answer, no "citedFigures"), so reading "citedFigures" from the stored
    checks counted every figure line of those runs as unmarked ("663 of 663", Iris run of 19 Dec). Pure: tested."""
    from .shape import measure
    fig = cited = 0
    for text in answers:
        if text:
            m = measure(text)
            fig += m["figures"]
            cited += m["citedFigures"]
    return fig, cited


async def _correct_runs(conn) -> Dict[str, Optional[Dict[str, Any]]]:
    from . import factcheck
    out: Dict[str, Optional[Dict[str, Any]]] = {}
    for qset in ("facts", "indfin"):
        r = await conn.fetchrow("SELECT id, qset, engine, model, finished_at FROM ask_check_runs WHERE qset = $1 AND status IN ('done', 'stopped') "
                                "AND done > 0 ORDER BY id DESC LIMIT 1", qset)
        if not r:
            out[qset] = None
            continue
        res = []
        for a in await conn.fetch("SELECT kind, checks FROM ask_check_answers WHERE run_id = $1", r["id"]):
            c = json.loads(a["checks"]) if isinstance(a["checks"], str) else (a["checks"] or {})
            f = (c or {}).get("fact")
            if isinstance(f, dict) and f.get("verdict"):
                res.append({**f, "kind": a["kind"]})
        out[qset] = {"id": r["id"], "qset": qset, "engine": r["engine"], "model": r["model"],
                     "day": r["finished_at"].date().isoformat() if r["finished_at"] else None, "summary": factcheck.summary(res)}
    return out


async def _pagehit(conn) -> Optional[Dict[str, Any]]:
    raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = 'run:eval-doc-search'")
    if raw is None:
        return None
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


async def _fresh(conn, days: int = FRESH_DAYS) -> Tuple[List[float], int]:
    rows = await conn.fetch(
        "SELECT extract(epoch FROM (d.passages_at - f.first_at)) / 60.0 AS minutes FROM document_pages d "
        "JOIN (SELECT link, min(created_at) AS first_at FROM feed_items WHERE link IS NOT NULL AND created_at >= now() - make_interval(days => $1) "
        "GROUP BY link) f ON f.link = d.link WHERE d.passages_at IS NOT NULL AND d.passages_at >= f.first_at", days)
    waiting = await conn.fetchval(
        "SELECT count(*) FROM document_pages d WHERE d.passages_at IS NULL AND EXISTS (SELECT 1 FROM feed_items f WHERE f.link = d.link "
        "AND f.created_at >= now() - make_interval(days => $1))", days)
    return [float(r["minutes"]) for r in rows if r["minutes"] is not None], int(waiting or 0)


def deep_aspects() -> List[Dict[str, Any]]:
    """Task #777: each deep document's aspect coverage, read from its file (no database work)."""
    from ..learn import aspects, pack
    out = []
    for doc_id in pack.deep_ids():
        try:
            _, cov = aspects.of_doc(pack.doc(doc_id, "full") or {})
        except Exception:   # noqa: BLE001  a file that cannot be read shows as no coverage, never breaks the scorecard
            cov = {"coverage_pct": None, "no_data": []}
        out.append({"doc_id": doc_id, "coverage_pct": cov.get("coverage_pct"), "covered": cov.get("covered"),
                    "applicable": cov.get("applicable"), "no_data": cov.get("no_data") or []})
    return out


async def _coverage(conn) -> Tuple[int, int, int, Optional[int], Optional[int]]:
    from ..learn import pack
    deep = len(pack.deep_ids())
    full = await conn.fetchval("SELECT count(*) FROM doc WHERE status = 'live' AND has_full_report") or 0
    companies = await conn.fetchval("SELECT count(*) FROM companies") if await conn.fetchval("SELECT to_regclass('companies') IS NOT NULL") else None
    pieces = None
    if await conn.fetchval("SELECT to_regclass('ai_piece') IS NOT NULL"):
        pieces = await conn.fetchval("SELECT count(DISTINCT s) FROM ai_piece, unnest(symbols) AS s")
    docs = 0
    if await conn.fetchval("SELECT to_regclass('company_docs') IS NOT NULL"):     # task #807 (A4): one document per listed company
        docs = int(await conn.fetchval("SELECT count(*) FROM company_docs") or 0)
    return deep, int(full), docs, (int(companies) if companies is not None else None), (int(pieces) if pieces is not None else None)


async def _docs_live(conn) -> Dict[str, Optional[Dict[str, int]]]:
    """The 5c counts (docs_live), read-only: each kind's live documents and those fresh within its own rule. A table not there yet reads as
    None (not built)."""
    from ..learn import pack
    from . import coverage as cov
    async def has(t: str) -> bool:
        return bool(await conn.fetchval("SELECT to_regclass($1) IS NOT NULL", t))
    out: Dict[str, Optional[Dict[str, int]]] = {"scheme": None, "world": None}       # no document family yet (A6, A7)
    if await has("doc"):
        # fresh: re-synced within LEARN_SYNC_H, and no written figure moved (doc_facts) without a published rewrite since (doc_rewrite)
        r = await conn.fetchrow(
            "SELECT count(*) AS live, count(*) FILTER (WHERE d.updated_at > now() - make_interval(hours => $2) AND NOT EXISTS ("
            "SELECT 1 FROM doc_facts f WHERE f.doc_id = d.doc_id AND f.moved_at IS NOT NULL AND NOT EXISTS (SELECT 1 FROM doc_rewrite r "
            "WHERE r.doc_id = f.doc_id AND r.status = 'published' AND r.published_at >= f.moved_at))) AS fresh FROM doc d "
            "WHERE d.doc_id = ANY($1::text[]) AND d.status = 'live' AND d.has_full_report AND EXISTS (SELECT 1 FROM doc_section s "
            "WHERE s.doc_id = d.doc_id AND s.view = 'full' AND s.is_current AND NOT s.held)", list(pack.deep_ids()), LEARN_SYNC_H)
        out["industry"] = {"live": int(r["live"]), "fresh": int(r["fresh"])}
        windows = {f.key: f.fresh_hours for f in cov.FAMILIES}
        runs = await cov._runs(conn, ["macro", "indices"])
        now = datetime.now(timezone.utc)
        for kind, fam, job in (("economy", "B", "macro"), ("index", "C", "indices"), ("tool", "D", None)):
            r = await conn.fetchrow("SELECT count(*) AS live, count(*) FILTER (WHERE d.updated_at > now() - make_interval(hours => $2)) AS fresh "
                                    "FROM doc d WHERE d.family = $1 AND d.status = 'live'", fam, LEARN_SYNC_H)
            fresh = int(r["fresh"])
            if job:                      # the data behind the document must be inside its own window too (ask/coverage.py)
                at = runs.get(job)
                hours = windows.get("economy" if job == "macro" else "indices", 36.0)
                if at is None or (now - at).total_seconds() > hours * 3600:
                    fresh = 0
            out[kind] = {"live": int(r["live"]), "fresh": fresh}
    else:
        out.update({"industry": None, "economy": None, "index": None, "tool": None})
    if await has("company_docs"):
        r = await conn.fetchrow("SELECT count(*) AS live, count(*) FILTER (WHERE built_at > now() - make_interval(hours => $1)) AS fresh "
                                "FROM company_docs", COMPANY_DOC_H)
        out["company"] = {"live": int(r["live"]), "fresh": int(r["fresh"])}
    else:
        out["company"] = None
    return out


async def _costs(conn, today: date) -> Tuple[int, float, List[float], List[float]]:
    since = today - timedelta(days=WINDOW_DAYS - 1)
    r = await conn.fetchrow("SELECT count(*) AS n, coalesce(sum(cost_usd), 0) AS cost FROM ask_cost_log WHERE day >= $1", since)
    rows = await conn.fetch("SELECT seconds, first_seconds FROM ask_cost_log WHERE day >= $1", since)
    whole = [round(float(x["seconds"]), 2) for x in rows if x["seconds"] is not None]          # real columns: 1.4 comes back as 1.3999999
    first = [round(float(x["first_seconds"]), 2) for x in rows if x["first_seconds"] is not None]
    return int(r["n"]), float(r["cost"] or 0), first, whole


async def _inr(app) -> Tuple[Optional[float], Optional[str]]:
    from .. import global_markets
    data = await global_markets.data(app)
    for r in data.get("rows") or []:
        if r.get("key") == "usdinr" and r.get("last"):
            return float(r["last"]), r.get("asOf") or r.get("as_of")
    return None, None


async def build(app) -> Dict[str, Any]:
    """The eight rows, in the plan's order, then the filing feed's daily count (task #773), the data families covered (plan A8, task #823) and the
    actions and asking back from the chat (plan D16, task #775). Each is read on its own; a fault says so on its row."""
    store = app.state.store
    today = ist_today()
    rows: List[Dict[str, Any]] = []

    async def safe(key: str, make: Callable[[], Awaitable[Dict[str, Any]]]) -> None:
        try:
            rows.append(await make())
        except Exception as e:      # one store not answering never hides the other measures
            log.warning("ai scorecard: %s could not be read (%s)", key, type(e).__name__)
            rows.append(row(key, "error", "Could not be read just now", [f"{type(e).__name__}: the store did not answer; the other rows are unaffected."]))

    served: Dict[str, int] = {}
    served_days = 0
    try:
        served, served_days = await served_totals(store.redis, today)
    except Exception:
        log.warning("ai scorecard: the served counters could not be read", exc_info=True)

    async def m_untraced() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            return untraced_row(served, served_days, await _check_figures(conn))

    async def m_correct() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            return correct_row(await _correct_runs(conn))

    async def m_pagehit() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            return pagehit_row(await _pagehit(conn))

    async def m_h2h() -> Dict[str, Any]:
        from . import irischeck, irisjob
        return h2h_row(await irisjob.public(store.pool), irischeck.data()["baseline"], irischeck.data().get("runs") or [])

    async def m_fresh() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            minutes, waiting = await _fresh(conn)
        return fresh_row(minutes, waiting)

    async def m_coverage() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            try:
                docs = await _docs_live(conn)
            except Exception:   # noqa: BLE001  the 5c count is one line of the row: a fault leaves it out, never the row
                log.warning("scorecard: the documents live and fresh count could not be read", exc_info=True)
                docs = None
            r = coverage_row(*await _coverage(conn), aspects=deep_aspects(), docs=docs)
        try:                                    # task #806 (A12b): the unlisted companies counted on the same row; never hides the row
            from ..unlisted.store import coverage as unlisted_coverage, coverage_lines
            u = await unlisted_coverage(store.pool)
            r["lines"] = r["lines"] + coverage_lines(u)
            r["numbers"]["unlisted"] = {k: u[k] for k in ("companies", "figures", "companies_with_figures", "documents", "newest_period_end")}
        except Exception:
            log.warning("ai scorecard: the unlisted companies could not be counted", exc_info=True)
        return r

    costs: Dict[str, Any] = {}

    async def m_cost() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            n, usd, first, whole = await _costs(conn, today)
        costs.update(first=first, whole=whole)
        try:
            rate, rate_day = await _inr(app)
        except Exception:
            rate, rate_day = None, None
        return cost_row(n, usd, rate, rate_day, served, served_days)

    async def m_speed() -> Dict[str, Any]:
        if "whole" not in costs:
            async with store.pool.acquire() as conn:
                _, _, first, whole = await _costs(conn, today)
            costs.update(first=first, whole=whole)
        return speed_row(costs["first"], costs["whole"], served.get("card", 0), served.get("card_ms", 0))

    async def m_feed() -> Dict[str, Any]:
        from .. import filingfeed
        async with store.pool.acquire() as conn:
            return feed_row(await filingfeed.summary(conn, today))

    async def m_unanswered() -> Dict[str, Any]:
        from . import drill, ladder
        failed, days = await ladder.totals(store.redis, days_back(today, WINDOW_DAYS))
        return unanswered_row(failed, days, await drill.last(store.redis))

    async def m_families() -> Dict[str, Any]:
        from . import coverage
        async with store.pool.acquire() as conn:
            r = coverage.scorecard_row(await coverage.build(conn))
            try:
                r["numbers"]["lastMonthly"] = await coverage.previous(conn)
            except Exception:       # before migration 303 the monthly store is not there yet; the live table still shows
                r["numbers"]["lastMonthly"] = None
        return r

    async def m_actions() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            return actions_row(served, served_days, await _action_outcomes(conn))

    async def m_recheck() -> Dict[str, Any]:
        async with store.pool.acquire() as conn:
            return recheck_row(await _recheck_run(conn))

    for key, make in (("untraced", m_untraced), ("correct", m_correct), ("pagehit", m_pagehit), ("h2h", m_h2h), ("fresh", m_fresh),
                      ("coverage", m_coverage), ("cost", m_cost), ("speed", m_speed), ("feed", m_feed), ("unanswered", m_unanswered), ("families", m_families),
                      ("actions", m_actions), ("recheck", m_recheck)):
        await safe(key, make)
    counts = {s: sum(1 for r in rows if r["status"] == s) for s in STATUS}
    return {"rows": rows, "counts": counts, "today": today.isoformat(), "windowDays": WINDOW_DAYS, "freshDays": FRESH_DAYS,
            "builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "plan": "docs/finlit-ai/PLAN.md"}


@admin.get("")
async def get_scorecard(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    try:
        body = await build(request.app)
    except Exception:
        log.exception("ai scorecard: not built")
        return Response(content=json.dumps({"status": "unavailable", "detail": "The scorecard could not be put together just now."}), status_code=503,
                        media_type="application/json", headers=NO_STORE)
    return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)
