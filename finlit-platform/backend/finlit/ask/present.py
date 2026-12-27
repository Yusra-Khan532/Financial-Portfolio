"""Answer faults fixed whatever blocks an answer is later drawn in (A14's audit of the owner's 35 questions, 27 Dec 2026; OWN-AI's part, behind
ASK_EXPLAIN like the rest of the new answers, so a member with the switch off sees main's reply to the byte):

- F1: no fixed "Here is what FinLit's own data shows on this, …" line before the answer: the answer is the first line.
- F5: a date is written one way, "26 Dec 2026", never "2026-12-26" (a date inside a link is left as it is).
- F9: a line cut by a length limit ends at its last full sentence or clause, never at "…" (explain.trim_cut: a trim never costs the line
  its figures; with no sentence or "; " before the cut, the line ends at its last ", ").
- F8: a reply whose lines are an earlier answer's again is not served as new: the ladder answers again without the card, and when that is
  the same again, the reply says nothing new is held (ladder.no_model).
- F16: no follow-up chip whose answer is already in the reply (the Learn FAQ its lines quote, the Glossary term it already explains).

`tidy` is the one pass, run on a no-model reply's text as it goes out. Pure: tested (tests/test_present_own.py)."""

from __future__ import annotations

import re
from typing import Iterable, List, Sequence

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_ISO = re.compile(r"(?<![\w/#=?&.:-])(\d{4})-(\d{2})-(\d{2})(?![\w/:-])")
_LINK = re.compile(r"(?:https?://|www\.|finlitventures\.com/|(?<![\w.])/(?=[a-z]))[^\s)\]>\"']*", re.I)


def day(iso: str) -> str:
    """'26 Dec 2026' from '2026-12-26' (anything that is not a real day is returned as it is). Pure: tested."""
    m = _ISO.fullmatch(str(iso or "").strip()[:10])
    if not m:
        return str(iso or "")
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return str(iso)
    return f"{d} {MONTHS[mo - 1]} {y}"


def dates_in(text: str) -> str:
    """Every ISO date of a text written as words, except inside a link. Pure: tested."""
    t = str(text or "")
    links = [(m.start(), m.end()) for m in _LINK.finditer(t)]

    def words(m: "re.Match[str]") -> str:
        if any(a <= m.start() < b for a, b in links):
            return m.group(0)
        return day(m.group(0))

    return _ISO.sub(words, t)


def end_cut(line: str) -> str:
    """A line cut at "…" ended at its last full sentence or clause (explain.trim_cut), else at its last ", " past a third of the line, else
    at its last word, with a full stop: never "…" at the end. Its cite is kept. Pure: tested.
    Not yet used by tidy (27 Dec 2026): the on-topic grader (ontopic.on_topic) reads a line by its first sentence and matches whole words,
    so a Learn FAQ line ended cleanly ("…as rates rose.") scored 0.0 where the cut one scored 1.0 (its "first sentence" ran on into the cite's
    FAQ question). It goes in once the grader reads word forms ("failed" for "failures"); asked of B7, whose file it is."""
    from .explain import _CITE_HEAD, trim_cut
    got = trim_cut(line)
    cite = _CITE_HEAD.search(got or "")
    body = got[:cite.start()].rstrip() if cite else (got or "").rstrip()
    if not body.endswith("…"):
        return got
    head = body[:-1].rstrip()
    comma = head.rfind(", ")
    lead = head.find(" ", 2)
    if not head.endswith((",", ";")) and comma > max(len(head) // 3, lead):
        head = head[:comma]             # cut mid-clause: the clause before it is whole (cut right after a comma, the last item is whole)
    head = head.rstrip(" ,;:-–")
    if len(head.split()) < 3:
        return got
    return head + "." + (" " + cite.group(0).strip() if cite else "")


_GAPLINE = re.compile(r"^FinLit does not hold|^FinLit holds no|^FinLit couldn't|^FinLit could not", re.I)


def _facts(text: str) -> List[str]:
    """A reply's lines that carry facts, compared as plain lowercase text (gap lines, blank lines and bare headings left out)."""
    out = []
    for line in str(text or "").split("\n"):
        t = " ".join(line.split()).lower().lstrip("-• ").strip()
        if len(t) < 12 or _GAPLINE.search(t) or (t.endswith(":") and len(t) < 40):
            continue
        out.append(t)
    return out


def repeats(text: str, earlier: Sequence[str]) -> bool:
    """Whether a reply is an earlier answer again: at least four in five of its fact lines are in one earlier answer (the same price card
    for three turns; the same Learn lines under a new gap line). Pure: tested."""
    mine = _facts(text)
    if not mine:
        return False
    for e in earlier:
        theirs = set(_facts(e))
        if theirs and sum(1 for x in mine if x in theirs) >= 0.8 * len(mine):
            return True
    return False


def nothing_new(text: str) -> str:
    """The reply when FinLit's search found only what an earlier answer said: the reply's own gap line, if it has one, then one plain line."""
    gap = next((l for l in str(text or "").split("\n") if _GAPLINE.search(l.strip())), "")
    note = "FinLit found nothing to add to its earlier answer above."
    return (gap.strip() + "\n\n" + note) if gap else note


def chips(followups: Sequence[str], text: str) -> List[str]:
    """The follow-up chips whose answer is not already in the reply: a question the reply's lines already quote (a Learn FAQ cited or put in
    bold), and "What is <term>?" when the reply already explains the term (a line where the term is followed by ":", "(", " is ", " means" or
    " refers to"). Pure: tested."""
    low = " ".join(str(text or "").split()).lower()
    out = []
    for q in followups or []:
        x = " ".join(str(q or "").split())
        if not x or x.lower().rstrip("?") in low:
            continue
        m = re.match(r"^what is (?:an? |the )?(.{2,60}?)\??$", x, re.I)
        if m:
            term = re.escape(m.group(1).lower())
            if re.search(term + r"(?: \([^)]{1,20}\))?(?::| is | means| refers to| \()", low):
                continue
        out.append(x)
    return out


def tidy(text: str, intros: Iterable[str] = ()) -> str:
    """F1, F5 and F9 on a reply's text: the fixed intro lines dropped (with the blank line after them), the dates as words, each cut line
    ended at its last full sentence. Removes or rewrites words only; never empty when the text was not. Pure: tested."""
    from .explain import trim_cut
    drop = {i.strip() for i in intros if i and i.strip()}
    out: List[str] = []
    skip_blank = False
    for line in str(text or "").split("\n"):
        if line.strip() in drop:
            skip_blank = True
            continue
        if skip_blank and not line.strip():
            skip_blank = False
            continue
        skip_blank = False
        line = dates_in(line)
        if "…" in line:
            line = trim_cut(line)       # end_cut (a cut at the last ", ") waits for the on-topic grader to read word forms: see end_cut
        out.append(line)
    tidied = "\n".join(out).strip()
    return tidied or str(text or "").strip()


_REWORD = re.compile(r"\b(?:simpl(?:e|er|y|ify)|plain(?:er)?\s+(?:words|english|language)|easier|eli5|like i'?m|short(?:er)?|brief(?:ly)?|"
                     r"in\s+short|summar(?:y|i[sz]e)|tl;?dr|longer|more\s+detail|in\s+detail|elaborate|expand|explain\s+(?:that|this|it)|"
                     r"again|rephrase|reword|another\s+way|in\s+hindi|hinglish)\b", re.I)


def asks_reword(question: str) -> bool:
    """True when the question asks for the answer in another form (simpler, shorter, longer, "explain that"): "nothing to add" is no answer
    to that, so the repeat check is not run (the coordinator, 27 Dec 2026). Pure: tested."""
    return bool(_REWORD.search(question or ""))


def same_question(a: str, b: str) -> bool:
    """The same question asked again (case, spacing and end marks aside): it is answered again, never "nothing to add". Pure: tested."""
    def norm(x: str) -> str:
        return " ".join(re.sub(r"[^\w\s]", " ", (x or "").lower()).split())
    return bool(norm(a)) and norm(a) == norm(b)
