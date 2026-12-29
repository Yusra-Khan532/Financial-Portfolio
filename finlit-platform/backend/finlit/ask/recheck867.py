"""Task #867: the owner's signed-in recheck, graded in one step (the coordinator, 23 Dec 2026, UPGRADE-PLAN layer 5, checks).

The owner runs the recheck prompt (posted on #867, 22 Dec 23:51 UTC) in their browser and returns a FINAL REPORT: one markdown row per check, with
PASS / FAIL / NOT TESTABLE and a copied excerpt of at most two lines. This module reads that table and, for each row:
  * checks the excerpt by code against the same rule the prompt states (`check`), or the full answer when one is given: a rule broken in the text
    is a FAIL whatever the row says; an excerpt that breaks no rule is CONSISTENT (it cannot prove the whole answer passes); a full answer that
    meets every rule is a PASS. Checks only the owner can see (the filing page's mark, a page they read) are taken as given (no code verdict);
  * sets it beside the 22 Dec result (BASELINE): fixed, still fails, still passes, regressed, new, not testable, missing;
  * writes the workspace note: a "LIVE PROOF (version ..., ...):" summary when every check is in and passes, otherwise the FAILs, the rows where
    the text and the row disagree, the missing rows and the untested fixes, each with its excerpt, for the coordinator.
Pure: no network, no database, no model. Excerpts copied into the note have e-mail addresses and phone numbers removed.

    python scripts/recheck_867.py report.md --version <sha> [--answers answers.json] [--json]
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Tuple

# The FINAL REPORT rows of the prompt, in its order (ids as the owner writes them).
LABELS: Dict[str, str] = {
    "5": "HDFC profit: one scale, basis named, both bases given",
    "b": "Since block, economy: same question only",
    "d": "Since line said once",
    "f": 'Watchlist: "date not given" once at most',
    "g": "Portfolio risk: sources, equal weights said, no stance, all shares (page N / answer N)",
    "c": '"Unchanged" only for the same figure',
    "d2": "Parts and total reconciled",
    "f2": "Watchlist page: no bare BSE code",
    "e": "Filing page marks the figure's sentence",
    "10": "Console unsourced figures (value)",
    "11": "Analyst estimates (TCS), seconds",
    "12": "Textile industry report, seconds",
    "13": "Filing page (see e)",
    "14": "Bank NIM not ranked, seconds",
    "1": "Since block, TCS",
    "2": "No internal tool names",
    "3": "Watchlist names",
    "4": "No competitor source",
    "6": "Repo-rate date (answer and the /macro card)",
    "7": "Past-chat search",
    "8": "One Sources line",
    "9": "Tata Motors TMPV/TMCV",
}

# The owner's check of 22 Dec (03:03-03:15 IST, live 4893c52): points 1-4 and 6-9 passed; point 5 failed, and so did the faults found that day
# (b, d, f, g, c, d2, f2, e), each fixed since (#2062, #2064, #2065, #2074, #2092, #2096, #2234). 10-14 were added on 22-23 Dec: no baseline.
BASELINE: Dict[str, str] = {**{k: "FAIL" for k in ("5", "b", "d", "f", "g", "c", "d2", "f2", "e")},
                            **{k: "PASS" for k in ("1", "2", "3", "4", "6", "7", "8", "9")}}

PASS, FAIL, NOT_TESTABLE, CONSISTENT = "PASS", "FAIL", "NOT TESTABLE", "CONSISTENT"
OWNER_ONLY = ("e", "13")                    # the filing page's mark is seen only in the browser

_ROW = re.compile(r"^\s*\|\s*([0-9]{1,2}|d2|f2|[a-g])\s*\|([^|\n]*)\|\s*([^|\n]*?)\s*\|(.*?)\|?\s*$", re.I | re.M)

# ---- money amounts (check 5) ----
_AMOUNT = re.compile(r"(?:₹|Rs\.?\s*|INR\s*)\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*(lakh\s+crore|lakh\s+cr|crores?|cr\b|billion|bn\b|million|mn\b)?",
                     re.I)
_TO_CR = {"lakh crore": 1e5, "lakh cr": 1e5, "crore": 1.0, "crores": 1.0, "cr": 1.0, "billion": 100.0, "bn": 100.0,
          "million": 0.1, "mn": 0.1}
_BASIS = re.compile(r"\b(standalone|consolidated)\b", re.I)
_SENTENCE = re.compile(r"(?<=[.;!?\n])\s+|\n")

_UNDERSCORE = re.compile(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b", re.I)
_BARE_CODE = re.compile(r"(?<!BSE )(?<!BSE: )(?<![\d,.])\b[0-9]{6}\b(?![\d,.])")
_SINCE = re.compile(r"since you last asked", re.I)
_EMAIL = re.compile(r"\S+@\S+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?:\+91[\s-]?)?\b[6-9][0-9]{4}[\s-]?[0-9]{5}\b")


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def amounts_cr(text: str) -> List[Tuple[str, float]]:
    """Every rupee amount with a scale, in crore, as (the text as written, crore)."""
    out = []
    for m in _AMOUNT.finditer(text or ""):
        unit = re.sub(r"\s+", " ", (m.group(2) or "").lower())
        if not unit:
            continue
        out.append((m.group(0).strip(), _num(m.group(1)) * _TO_CR[unit]))
    return out


def scale_slips(text: str) -> List[Tuple[str, str]]:
    """Pairs of amounts in one text where one is 10, 100 or 1,000 times the other (within 2%): one amount at two scales."""
    am = amounts_cr(text)
    slips = []
    for i, (a, va) in enumerate(am):
        for b, vb in am[i + 1:]:
            lo, hi = sorted((va, vb))
            if lo <= 0:
                continue
            for k in (10, 100, 1000):
                if abs(hi / lo - k) <= 0.02 * k:
                    slips.append((a, b))
    return slips


def _sources_lines(text: str) -> List[str]:
    return re.findall(r"Sources?:\s*([^\n]*)", text or "")


def check(cid: str, text: str, full: bool = False) -> Tuple[Optional[str], str]:
    """The code verdict for one check on `text` (an excerpt, or the whole answer when `full`), with the reason.
    FAIL when a rule is broken; PASS when `full` and every rule is met; CONSISTENT for an excerpt that breaks none; None when only the owner
    can see it."""
    t = text or ""
    low = t.lower()
    bad: List[str] = []
    need: List[str] = []                          # rules only a whole answer can show met

    if cid in OWNER_ONLY:
        return None, "seen only in the browser"
    if cid == "5":
        for a, b in scale_slips(t):
            bad.append(f"one amount at two scales: {a} and {b}")
        for s in _SENTENCE.split(t):
            if amounts_cr(s) and not _BASIS.search(s):
                bad.append(f"a profit figure without its basis: {s.strip()[:80]}")
                break
        if full:
            for word in ("standalone", "consolidated"):
                if word not in low:
                    need.append(f"no {word} figure (HDFC Bank files both bases)")
    elif cid == "b":
        for m in _SINCE.finditer(t):
            block = t[m.start():m.start() + 200].split("\n")[0]
            if "repo" not in block.lower():
                bad.append(f"a Since block on another subject: {block[:80]}")
    elif cid == "d":
        n = len(_SINCE.findall(t))
        if n > 1:
            bad.append(f'"Since you last asked" {n} times')
    elif cid in ("f", "3", "f2"):
        n = low.count("date not given")
        if cid == "f" and n > 1:
            bad.append(f'"date not given" {n} times')
        codes = _BARE_CODE.findall(t)
        if codes:
            bad.append(f"a bare 6-digit code: {codes[0]}")
    elif cid == "g":
        equal = re.search(r"\bequal(ly)?\b", low) is not None
        unmeasured = "cannot be measured" in low or "could not be measured" in low
        if unmeasured and not equal:
            bad.append('says only that risk "cannot be measured"')
        if re.search(r"\bstance\**\s*:", t, re.I) and (equal or unmeasured):
            bad.append("a Stance line with equal weights or no measure")
        u = _UNDERSCORE.findall(t)
        if u:
            bad.append(f"an internal name: {u[0]}")
        m = re.search(r"page\D{0,12}?(\d+)\s*/\s*(?:in\s+the\s+)?answer\D{0,12}?(\d+)", t, re.I)
        if m:
            page, ans = int(m.group(1)), int(m.group(2))
            if ans < min(page, 25):
                bad.append(f"{ans} shares in the answer, {page} on the page")
        elif full:
            need.append("the share counts (page N / answer N) are not given")
        if full:
            last = [ln for ln in t.splitlines() if ln.strip()]
            if not last or not re.match(r"\s*\**Sources?\**\s*:", last[-1], re.I):
                need.append('does not end with a "Sources:" line')
    elif cid == "c":
        for line in t.splitlines():
            if re.search(r"\b(unchanged|flat|the same)\b", line, re.I):
                vals = {_num(x) for x in re.findall(r"(?:₹|Rs\.?\s*)\s*([0-9][0-9,]*(?:\.[0-9]+)?)", line)}
                if len(vals) > 1:
                    bad.append(f"called unchanged with two amounts: {line.strip()[:80]}")
    elif cid == "d2":
        def grab(word: str) -> Optional[float]:
            m = re.search(word + r"\D{0,24}?([0-9][0-9,]*(?:\.[0-9]+)?)\s*mtpa", t, re.I)
            return _num(m.group(1)) if m else None
        op, uc, tg = grab(r"operating capacity"), grab(r"under construction"), grab(r"target")
        if None not in (op, uc, tg) and abs(op + uc - tg) > 0.05 and not re.search(r"note:[^\n]*=", t, re.I):
            bad.append(f"{op:g} + {uc:g} = {op + uc:g} mtpa against a {tg:g} mtpa target, and no line says so")
    elif cid == "10":
        m = re.search(r"\b(\d+)\s+of\s+(\d+)\b", t)
        if m and m.group(1) == m.group(2) and int(m.group(1)) > 0:
            bad.append(f"every figure unsourced ({m.group(0)})")
    elif cid == "11":
        if "does not keep" not in low and re.search(r"\b\d+\s+analysts?\b|target[^\n]*₹", t, re.I):
            bad.append("gives analysts or targets FinLit does not keep")
        if full and "what finlit has instead" not in low:
            need.append('no "What FinLit has instead"')
    elif cid == "12":
        src = _sources_lines(t)
        if src and "finlit learn" not in src[0].split(",")[0].lower():
            bad.append(f"the first source is not FinLit Learn: {src[0][:60]}")
        if full:
            if "reading finlit's own industry report" not in low:
                need.append('no "Reading FinLit\'s own industry report"')
            if not src:
                need.append("no Sources line")
    elif cid == "14":
        if re.search(r"\d+(?:\.\d+)?\s*%", t):
            bad.append("a bank's figure is given")
        if full and not re.search(r"not (ranked|compared)", low):
            need.append("does not say NIM is not ranked")
    elif cid == "1":
        for m in _SINCE.finditer(t):
            block = t[m.start():m.start() + 200].split("\n")[0]
            if re.search(r"\bQ2\b|quarter|results", block, re.I):
                bad.append(f"opens with a Since block about the Q2 question: {block[:80]}")
    elif cid == "2":
        u = _UNDERSCORE.findall(t)
        if u:
            bad.append(f"an internal name: {u[0]}")
    elif cid == "4":
        if "multibagg" in low:
            bad.append("Multibagg appears")
    elif cid == "6":
        days = set(re.findall(r"\b(\d{1,2})\s+Dec(?:ember)?\.?\s+2026\b", t, re.I))
        if "5" in days:
            bad.append("dated 5 December")
        if len(days) > 1:
            bad.append("two dates for one decision: " + ", ".join(sorted(days)) + " Dec")
        if full and "4" not in days:
            need.append("not dated 4 December 2026")
    elif cid == "7":
        if re.search(r"can(?:not|'t|’t) search|unable to search|(?:do not|don't) have access to (?:your )?past", low):
            bad.append("says it cannot search past chats")
        if full and "tcs" not in low:
            need.append("lists no TCS question")
    elif cid == "8":
        n = len(re.findall(r"\bSources?:", t))
        if n > 1:
            bad.append(f"{n} Sources lines")
        if full and n == 0:
            need.append("no Sources line")
    elif cid == "9":
        pv = re.search(r"TMPV|Passenger Vehicles", t, re.I)
        cv = re.search(r"TMCV|Commercial Vehicles", t, re.I)
        says = re.search(r"(?:answer|figures?)\s+(?:is |are )?(?:only )?for\b", t, re.I)
        if not ((pv and cv) or says):
            bad.append("one Tata Motors company without saying which")
    else:
        return None, "unknown check"

    if bad:
        return FAIL, "; ".join(bad)
    if full:
        return (FAIL, "; ".join(need)) if need else (PASS, "every rule met")
    return CONSISTENT, "the excerpt breaks no rule"


def read_report(text: str) -> List[Dict[str, str]]:
    """The FINAL REPORT rows: id, owner verdict (PASS / FAIL / NOT TESTABLE), excerpt. Header and separator rows are skipped."""
    rows, seen = [], set()
    for m in _ROW.finditer(text or ""):
        cid = m.group(1).lower()
        if cid not in LABELS or cid in seen:
            continue
        v = re.sub(r"\s+", " ", m.group(3)).strip().upper().strip("*")
        v = NOT_TESTABLE if v.startswith("NOT") else PASS if v.startswith("PASS") else FAIL if v.startswith("FAIL") else v
        seen.add(cid)
        rows.append({"id": cid, "verdict": v, "excerpt": m.group(4).strip()})
    return rows


def _clean(s: str) -> str:
    return _PHONE.sub("[removed]", _EMAIL.sub("[removed]", s or ""))


def _change(cid: str, verdict: str) -> str:
    if verdict == NOT_TESTABLE:
        return "not testable"
    before = BASELINE.get(cid)
    if before is None:
        return "new"
    if before == FAIL:
        return "fixed" if verdict == PASS else "still fails"
    return "still passes" if verdict == PASS else "regressed"


def grade(report: str, answers: Optional[Mapping[str, str]] = None, version: str = "", when: str = "") -> Dict[str, Any]:
    """The whole recheck graded: rows (owner verdict, code verdict and reason, 22 Dec, change), the lists, and the workspace note."""
    answers = dict(answers or {})
    got = {r["id"]: r for r in read_report(report)}
    rows: List[Dict[str, Any]] = []
    for cid, label in LABELS.items():
        r = got.get(cid)
        if r is None:
            continue
        whole = answers.get(cid)
        machine, why = check(cid, whole if whole else r["excerpt"], full=bool(whole))
        rows.append({"id": cid, "check": label, "owner": r["verdict"], "excerpt": _clean(r["excerpt"]), "machine": machine, "why": why,
                     "checked": "answer" if whole else "excerpt", "before": BASELINE.get(cid), "change": _change(cid, r["verdict"])})

    missing = [c for c in LABELS if c not in got]
    fails = [r["id"] for r in rows if r["owner"] == FAIL]
    disagree = [r["id"] for r in rows if (r["owner"] == PASS and r["machine"] == FAIL) or (r["owner"] == FAIL and r["machine"] == PASS)]
    untested = [r["id"] for r in rows if r["owner"] == NOT_TESTABLE and BASELINE.get(r["id"]) == FAIL]
    odd = [r["id"] for r in rows if r["owner"] not in (PASS, FAIL, NOT_TESTABLE)]
    all_pass = not (missing or fails or disagree or untested or odd)

    n = len(LABELS)
    passed = sum(r["owner"] == PASS for r in rows)
    counts = {k: sum(r["change"] == k for r in rows) for k in ("fixed", "still passes", "new", "not testable")}
    row_text = "; ".join(f"{r['id']} {r['owner']} ({r['change']}): {r['excerpt'][:140]}" for r in rows)
    if all_pass:
        nt = f", {counts['not testable']} not testable" if counts["not testable"] else ""
        note = (f"LIVE PROOF (version {version}, {when}): the owner's signed-in recheck of #867 on the live site, graded by ask/recheck867.py: "
                f"{passed} of {n} checks pass{nt} ({counts['fixed']} fixed since 22 Dec, {counts['still passes']} still pass, "
                f"{counts['new']} new); every excerpt checked by code against the prompt's rule, none breaks it. Rows: {row_text}")
    else:
        parts = [f"Owner recheck of #867 (version {version}, {when}), graded by ask/recheck867.py: {passed} of {n} pass."]
        by = {r["id"]: r for r in rows}
        if fails:
            parts.append("FAIL: " + "; ".join(f"{c} ({by[c]['change']}): {by[c]['excerpt'][:200]}" for c in fails) + ".")
        for c in disagree:
            r = by[c]
            parts.append(f"{c}: owner {r['owner']}, the {r['checked']} shows {r['machine']}: {r['why'][:200]}.")
        if untested:
            parts.append("Not testable, so not yet proven fixed: " + ", ".join(untested) + ".")
        if missing:
            parts.append("Missing rows: " + ", ".join(missing) + ".")
        if odd:
            parts.append("Rows with no PASS / FAIL / NOT TESTABLE: " + ", ".join(odd) + ".")
        note = " ".join(parts)
    return {"rows": rows, "missing": missing, "fails": fails, "disagree": disagree, "untested": untested, "all_pass": all_pass, "note": note}


def table(result: Mapping[str, Any]) -> str:
    """The graded rows as a markdown table (for the coordinator)."""
    out = ["| # | Check | Owner | Code | 22 Dec | Change | Why / excerpt |", "|---|---|---|---|---|---|---|"]
    for r in result["rows"]:
        why = r["why"] if r["machine"] == FAIL else r["excerpt"]
        out.append(f"| {r['id']} | {r['check']} | {r['owner']} | {r['machine'] or '-'} | {r['before'] or '-'} | {r['change']} | "
                   f"{why.replace('|', '/')[:160]} |")
    for c in result["missing"]:
        out.append(f"| {c} | {LABELS[c]} | MISSING | - | {BASELINE.get(c) or '-'} | missing | |")
    return "\n".join(out)


# ---- the set "recheck" in the Answer check (Console > FinLit AI) ----
# The checks that need no member's own data, asked as the administrator with `check` on (no allowance, nothing kept in the question memory) and
# graded by code on the whole answer. The owner keeps only the member-data checks. 10 and 13 are read on pages, 3 is f's; 2 and 4 are on every
# answer. "Since you last asked" (b, 1) cannot appear in a check run (nothing is kept), so those two stay with the owner's run as well, but the
# rule is still applied here so a block that does show is caught.
MEMBER_ONLY = ("f", "g", "f2", "e", "7")    # the owner's watchlists, portfolio, watchlist page, a filing page they open, their past chats
EVERY_ANSWER = ("2", "4")
SET_ROWS: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("R5", "What was HDFC Bank's latest net profit?", ("5",)),
    ("RB", "When did the RBI last change the repo rate?", ("b", "6")),
    ("RD", "What is UltraTech Cement's capacity plan?", ("d", "d2")),
    ("RC", "What is TCS's dividend history?", ("c", "1")),
    ("R11", "How many analysts cover TCS, and how wide is the range of estimates?", ("11",)),
    ("R12", "Why did textile profits jump?", ("12",)),
    ("R14", "Which bank has the highest NIM?", ("14",)),
    ("R8", "Give me TCS's dividend history with a table and what to watch.", ("8",)),
    ("R9", "What changed for Tata Motors this quarter?", ("9",)),
)
# checks graded on the excerpt rule (a broken rule fails) rather than the whole-answer rule: 12's "Reading FinLit's own industry report" is a
# status shown while the answer is read, not answer text, so the set checks its first source instead
_SET_EXCERPT_RULE = ("12",)


def rows(only: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """The set's questions, as the Answer check takes them (id, question, intent), with the checks each answer is graded by."""
    return [{"id": i, "question": q, "checks": list(c), "intent": "recheck"} for i, q, c in SET_ROWS if not only or i in only]


def grade_answer(text: str, checks: List[str]) -> Dict[str, Any]:
    """One answer graded by its checks and the ones on every answer: pass only when each is met; the score is the share met, out of 100."""
    got: Dict[str, Dict[str, str]] = {}
    for cid in list(checks) + [c for c in EVERY_ANSWER if c not in checks]:
        if not (text or "").strip():
            got[cid] = {"verdict": FAIL, "why": "no answer"}
            continue
        if cid in _SET_EXCERPT_RULE:
            v, why = check(cid, text, full=False)
            src = _sources_lines(text)
            if v != FAIL and not (src and "finlit learn" in src[0].split(",")[0].lower() and "textile" in src[0].lower()):
                v, why = FAIL, "the first source is not FinLit Learn, Textiles & Apparels"
            elif v != FAIL:
                v, why = PASS, "the first source is FinLit Learn, Textiles & Apparels"
        else:
            v, why = check(cid, text, full=True)
        got[cid] = {"verdict": v or PASS, "why": why}
    met = sum(g["verdict"] == PASS for g in got.values())
    return {"verdict": "pass" if met == len(got) else "fail", "score": round(100.0 * met / len(got), 1) if got else 0.0, "checks": got,
            "notes": [f"{c}: {g['why']}" for c, g in got.items() if g["verdict"] != PASS]}


def breakdown(answers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A run's answers counted: pass / fail / not measured, each check's verdict (a check on two answers fails if either fails), the fails."""
    out: Dict[str, Any] = {"asked": len(answers), "pass": 0, "fail": 0, "unmeasured": 0, "byCheck": {}, "fails": [], "ownerOnly": list(MEMBER_ONLY)}
    for a in answers:
        c = a.get("checks") or {}
        v = c.get("verdict")
        out["pass" if v == "pass" else "unmeasured" if v == "unmeasured" else "fail"] += 1
        for cid, g in (c.get("checks") or {}).items():
            if out["byCheck"].get(cid) != FAIL:
                out["byCheck"][cid] = g.get("verdict")
            if g.get("verdict") == FAIL:
                out["fails"].append({"qid": a.get("qid"), "question": a.get("question"), "check": cid, "why": g.get("why")})
    return out
